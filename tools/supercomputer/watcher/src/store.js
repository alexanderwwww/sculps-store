// Durable Object SQLite storage for the watcher. `sql(query, ...args)` returns an array of row objects: in the Durable
// Object it is ctx.storage.sql.exec(...).toArray(), in the tests node:sqlite. One statement per call.
export const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)",
  "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, source TEXT, asset TEXT, side TEXT, usd REAL, wallet TEXT, nickname TEXT, dir INTEGER, p0 REAL, r60 REAL, r300 REAL, r900 REAL, r3600 REAL, done INTEGER DEFAULT 0, json TEXT)",
  "CREATE INDEX IF NOT EXISTS events_ts ON events(ts)",
  "CREATE INDEX IF NOT EXISTS events_wallet ON events(wallet)",
  "CREATE TABLE IF NOT EXISTS wallets (address TEXT PRIMARY KEY, json TEXT)",
  "CREATE TABLE IF NOT EXISTS stats (key TEXT PRIMARY KEY, json TEXT)",
  "CREATE TABLE IF NOT EXISTS thresholds (key TEXT PRIMARY KEY, json TEXT)",
  "CREATE TABLE IF NOT EXISTS prices (asset TEXT, sec INTEGER, price REAL, PRIMARY KEY (asset, sec))",
];
export const HCOL = { 60: "r60", 300: "r300", 900: "r900", 3600: "r3600" };

export class Store {
  constructor(sql) { this.sql = sql; for (const s of SCHEMA) sql(s); }
  get(k, d = null) { const r = this.sql("SELECT v FROM meta WHERE k = ?", k)[0]; if (!r) return d; try { return JSON.parse(r.v); } catch { return d; } }
  set(k, v) { this.sql("INSERT INTO meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", k, JSON.stringify(v)); }

  addEvent(e, dir, p0) {
    this.sql("INSERT INTO events (ts, source, asset, side, usd, wallet, nickname, dir, p0, json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
      e.ts, e.source, e.asset, e.side, e.sizeUsd ?? null, e.wallet, e.nickname, dir, p0 ?? null, JSON.stringify(e));
    return this.sql("SELECT last_insert_rowid() AS id")[0].id;
  }
  setOutcome(id, h, retBps, bit) {
    const col = HCOL[h]; if (!col) return;
    this.sql(`UPDATE events SET ${col} = ?, done = done | ? WHERE id = ?`, retBps, bit, id);
  }
  events({ since = 0, after = 0, limit = 200, asset = null, source = null, wallet = null, order = "asc" } = {}) {
    const w = ["ts > ?", "id > ?"], a = [since, after];
    if (asset) { w.push("asset = ?"); a.push(String(asset).toUpperCase()); }
    if (source) { w.push("source = ?"); a.push(source); }
    if (wallet) { w.push("wallet = ?"); a.push(wallet); }
    const rows = this.sql(`SELECT * FROM events WHERE ${w.join(" AND ")} ORDER BY id ${order === "desc" ? "DESC" : "ASC"} LIMIT ?`, ...a, Math.min(1000, Math.max(1, limit)));
    return rows.map(rowToEvent);
  }
  countsBySource(sinceTs = 0) {
    return Object.fromEntries(this.sql("SELECT source, COUNT(*) AS n, SUM(usd) AS usd FROM events WHERE ts > ? GROUP BY source", sinceTs).map((r) => [r.source, { events: r.n, usd: Math.round(r.usd || 0) }]));
  }
  totalEvents() { return this.sql("SELECT COUNT(*) AS n FROM events")[0].n; }
  settledCounts() {
    return Object.fromEntries(Object.entries(HCOL).map(([h, c]) => [h, this.sql(`SELECT COUNT(*) AS n FROM events WHERE ${c} IS NOT NULL`)[0].n]));
  }
  // Retention: the newest maxRows events and nothing older than maxDays. Wallets, nicknames and scores are kept.
  prune({ maxRows = 50000, maxDays = 14, now = Date.now() } = {}) {
    this.sql("DELETE FROM events WHERE ts < ?", now - maxDays * 86400e3);
    const r = this.sql("SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET ?", maxRows)[0];
    if (r) this.sql("DELETE FROM events WHERE id <= ?", r.id);
  }

  putWallet(r) { this.sql("INSERT INTO wallets (address, json) VALUES (?, ?) ON CONFLICT(address) DO UPDATE SET json = excluded.json", r.address, JSON.stringify(r)); }
  wallets() { return this.sql("SELECT json FROM wallets").map((r) => JSON.parse(r.json)); }
  putStat(k, v) { this.sql("INSERT INTO stats (key, json) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET json = excluded.json", k, JSON.stringify(v)); }
  stats() { return Object.fromEntries(this.sql("SELECT key, json FROM stats").map((r) => [r.key, JSON.parse(r.json)])); }
  putThreshold(k, arr) { this.sql("INSERT INTO thresholds (key, json) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET json = excluded.json", k, JSON.stringify(arr)); }
  thresholds() { return Object.fromEntries(this.sql("SELECT key, json FROM thresholds").map((r) => [r.key, JSON.parse(r.json)])); }
  putPrice(asset, sec, price) { this.sql("INSERT OR REPLACE INTO prices (asset, sec, price) VALUES (?, ?, ?)", asset, sec, price); }
  prices(sinceSec) { return this.sql("SELECT asset, sec, price FROM prices WHERE sec >= ? ORDER BY sec ASC", sinceSec); }
  prunePrices(beforeSec) { this.sql("DELETE FROM prices WHERE sec < ?", beforeSec); }
}

export function rowToEvent(r) {
  const e = JSON.parse(r.json);
  e.id = r.id;
  e.outcome = {};
  for (const [h, c] of Object.entries(HCOL)) if (r[c] != null) e.outcome[h] = { retBps: Math.round(r[c] * 10) / 10, hit: r[c] > 0 };
  return e;
}
