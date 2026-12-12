// FULL SIMULATION of the degen scalper (AGENTS.md rule 0: the whole job, the way it runs on Alex's machine, nothing real
// touched). The daytrader worker's own code runs in Miniflare on 127.0.0.1 (the agent line); the current Supercomputer
// extension build runs in Chromium on that local line; a YouTube stand-in stays IN FRONT the whole time; GMGN is a stand-in
// token page on 127.0.0.1 (test/gmgn-standin.mjs). `python3 degen/engine.py --replay <recorded stream> --live` runs the REAL
// engine and the REAL cursor code (degen/gmgn.py) on a recorded-format stream with known coins (test/scenario.py):
//   signal -> buy click in a BACKGROUND tab -> real-time exit on the stream -> GTA pop-up on the front tab -> journal line,
//   only on a valid dip (the law), two positions at once in two tabs, and the refusals: a spike with no dip, dev sold
//   (stream), DEV 30% on the GMGN page (gate), daily stop.
//   node degen/test/sim.mjs
import { chromium } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { workerBundle, DO } from "../../cursor/test/worker-bundle.mjs";
import { gmgnStandin } from "./gmgn-standin.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), DG = join(HERE, ".."), SC = join(DG, ".."), CUR = join(SC, "cursor");
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const sleep = (ms) => new Promise((z) => setTimeout(z, ms));
const tmp = mkdtempSync(join(tmpdir(), "sim-degen-"));

// 1. the line (the real worker code), 2. the stand-ins
const mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: await workerBundle({ build: "857" }), compatibilityDate: "2026-09-15", durableObjects: DO, port: 0, host: "127.0.0.1" }));
const AG = new URL("agent", (await mf.ready).href).href.replace(/\/$/, "");
const cmd = async (c, wait = 20) => (await fetch(`${AG}/cmd?wait=${wait}`, { method: "POST", body: JSON.stringify(c) })).json();
const MINTS = JSON.parse(execFileSync("python3", [join(HERE, "scenario.py"), join(tmp, "stream.jsonl.gz")]).toString());
const G = gmgnStandin({ meta: { [MINTS.GATEBAD]: { DEV: 30 }, [MINTS.GOOD1]: { pnl: 0.05 }, [MINTS.GOOD2]: { pnl: -0.06 } } }); const port = await G.ready;
const BASE = `http://127.0.0.1:${port}`;

// 3. the extension, built as the release is, on the local line; Chromium with Chrome's real background behaviour
const ext = join(tmp, "ext");
execFileSync("node", [join(CUR, "build.mjs"), ext, "--test"], { env: { ...process.env, CU_BUILD: "857", CU_LINE_BASE: AG, CU_UPDATE_URL: "" }, stdio: "inherit" });
const ctx = await chromium.launchPersistentContext(join(tmp, "profile"), { channel: "chromium", headless: !process.env.DISPLAY, viewport: { width: 1920, height: 1080 },
  ignoreDefaultArgs: ["--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"], args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const front = ctx.pages()[0] || (await ctx.newPage());
await front.addInitScript(() => { window.__popN = []; /* the toast stack container is added in the same task as its first toast (observer runs after), so it is skipped: a toast is its own node; toast.py writes PAID / STOPPED */ new MutationObserver((ms) => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1 && n.id !== "__toastStack" && /PAID|STOPPED/.test(n.textContent || "")) window.__popN.push(n); }).observe(document, { childList: true, subtree: true }); });
await front.goto(`http://localhost:${port}/youtube`);
for (let i = 0; i < 60 && !((await (await fetch(`${AG}/results`)).json()).live || {}).bg; i++) await sleep(250);
const tabs = async () => (await cmd({ type: "tabs" })).result?.tabs || [];
const frontTitle = async () => { const a = (await tabs()).filter((t) => t.active); return a.length === 1 ? a[0].title : `${a.length} active`; };
ok((await frontTitle()) === "youtube", "YouTube stand-in is the tab in front before the run");

// 4. the engine: the recorded stream, the real cursor code, sim settings (3 tabs, 0.01 SOL typed in the Amount box, a tiny daily stop)
const S = JSON.parse(readFileSync(join(DG, "settings.json"), "utf8")); S.max_concurrent = 3; S.daily_loss_sol = 0.00003; S.pick = 0.01; S.entry.filters = "full"; S.gate.holders_min = 60; S.entry.min_move_x_cost = 1; S.entry.min_buy_share60 = 0; // the scenario tests the hands, not the selectivity (that is measured on the live recording)
const SF = join(tmp, "settings.json"); writeFileSync(SF, JSON.stringify(S)); const JR = join(tmp, "journal.jsonl");
// the engine opens its own GMGN tab (one per slot, background) once, warm, and switches coin inside the page
const fronts = new Set(); let watching = true;
(async () => { while (watching) { try { fronts.add(await frontTitle()); } catch {} await sleep(400); } })(); // who is in front, all run long
const t0 = Date.now();
const run = await new Promise((z) => {
  const p = spawn("python3", [join(DG, "engine.py"), "--replay", join(tmp, "stream.jsonl.gz"), "--live", "--settings", SF, "--journal", JR],
    { env: { ...process.env, AGENT_LINE: AG, DEGEN_GMGN_BASE: BASE, DEGEN_TMP: tmp, DEGEN_LOCK: join(tmp, "gmgn-trade.lock") } });
  let out = ""; p.stdout.on("data", (d) => { out += d; if (process.env.V) process.stdout.write(d); }); p.stderr.on("data", (d) => { out += d; if (process.env.V) process.stdout.write(d); });
  p.on("close", (rc) => z({ rc, out }));
});
watching = false; await sleep(500);
const secs = ((Date.now() - t0) / 1000).toFixed(0);
const J = existsSync(JR) ? readFileSync(JR, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : [];
const trades = J.filter((r) => r.event === "trade"), refused = J.filter((r) => r.event === "refused");
const by = (n) => trades.find((r) => r.mint === MINTS[n]);
const orders = G.orders, buys = orders.filter((o) => o.side === "buy"), sells = orders.filter((o) => o.side === "sell");
console.log(`engine ran ${secs} s (rc ${run.rc}); orders on the stand-in: ${orders.map((o) => `${o.side} ${o.ca.slice(0, 7)} ${o.sol ?? o.pct + "%"}`).join(", ")}`);
if (run.rc !== 0 || process.env.V) console.log(run.out.split("\n").slice(-60).join("\n"));
ok(run.rc === 0, "the engine finished the recorded stream");
ok(/GMGN wallet balance before the buy: 1\.234 SOL/.test(run.out), "the wallet's SOL was read from the page and logged before the buy (1.234 SOL)");
ok(!existsSync(join(tmp, "gmgn-trade.lock")) && /daily_stop/.test(readFileSync(JR, "utf8")), "the shared GMGN lock is released after the clicks; the daily stop is written to the journal");
ok(!!buys.find((o) => o.ca === MINTS.GOOD1) && !!buys.find((o) => o.ca === MINTS.GOOD2), "GOOD1 and GOOD2: the valid dip pressed Buy on GMGN");
ok(trades.every((r) => r.in && r.in.dip && r.in.dip.depth >= 0.08 && r.in.dip.now_off > 0), `the law: every buy was on a valid dip under its peak (${trades.map((r) => r.in && r.in.dip && (100 * r.in.dip.now_off).toFixed(0) + "% under the peak").join(", ")})`);
ok(buys.length > 0 && buys.every((o) => Math.abs(o.sol - 0.01) < 1e-9), `every buy is 0.01 SOL, typed in the Amount box (${buys.map((o) => o.sol).join(", ")})`);
ok(!orders.find((o) => o.ca === MINTS.SPIKE), "SPIKE (a green run that never pulls back): never bought");
ok(by("GOOD1") && /take profit|X Scalper TP/.test(by("GOOD1").out) && by("GOOD1").net > 0, `GOOD1 sold on the stream in real time: ${by("GOOD1") && by("GOOD1").out}`);
ok(by("GOOD2") && /stop|sellers|X Scalper|trail|sell burst|biggest buyer/.test(by("GOOD2").out) && by("GOOD2").net < 0, `GOOD2 cut on the dump: ${by("GOOD2") && by("GOOD2").out}`);
ok(sells.filter((o) => o.ca === MINTS.GOOD1 || o.ca === MINTS.GOOD2).length >= 2 && sells.every((o) => o.pct === 100) && sells.every((o) => o.held === 0) && buys.length === sells.length, "every close pressed Sell 100% and left nothing held");
const g1 = by("GOOD1"), g2 = by("GOOD2");
const oi = (side, n) => orders.findIndex((o) => o.side === side && o.ca === MINTS[n]);
ok(g1 && g2 && g1.entry_at <= g2.at && g2.entry_at <= g1.at && oi("buy", "GOOD2") < oi("sell", "GOOD1") && oi("buy", "GOOD1") < oi("sell", "GOOD2"), `two positions open at the same time (GOOD1 ${g1 && g1.entry_at}-${g1 && g1.at}, GOOD2 ${g2 && g2.entry_at}-${g2 && g2.at})`);
ok(!orders.find((o) => o.ca === MINTS.RUGDEV), "RUGDEV (its creator sold 1.5 SOL): never bought, refused on the stream");
ok(!buys.find((o) => o.ca === MINTS.GATEBAD) && refused.some((r) => r.mint === MINTS.GATEBAD && /dev > 5%/.test(r.why)), `GATEBAD: refused at the GMGN gate (${(refused.find((r) => r.mint === MINTS.GATEBAD) || {}).why})`);
ok(!orders.find((o) => o.ca === MINTS.LATE1), "LATE1 after the daily stop: never bought");
const rep = JSON.parse(run.out.slice(run.out.indexOf("{\n")));
ok((rep.refusals["daily stop"] || 0) > 0, `the daily stop refused entries ${rep.refusals["daily stop"] || 0} times after the day went below -${S.daily_loss_sol} SOL`);
ok(trades.every((r) => r.pnl_from === "GMGN Buy/Sell buttons" && r.buy_usd > 0 && r.sell_usd != null), `P&L from the amounts GMGN showed on the buttons pressed (${trades.map((r) => `$${r.buy_usd} -> $${r.sell_usd}`).join(", ")})`);
ok(trades.every((r) => typeof r.pnl_wallet_sol === "number" && r.wallet_before > 0), `the wallet's SOL was read before the buy and after the sell on every trade (${trades.map((r) => `${r.wallet_before} -> ${r.wallet_after}: ${r.pnl_wallet_sol}`).join(", ")}); with 3 slots on one wallet the buttons stay the P&L`);
const lb = trades.map((r) => r.lat_buy_s && r.lat_buy_s.holding), ls = trades.map((r) => r.lat_sell_s && r.lat_sell_s.to_click);
ok(lb.every((x) => x != null && x <= 8) && ls.every((x) => x != null && x <= 4), `speed: signal to holding ${lb.join(" / ")} s (in-page coin switch + gate + clicks on the warm tab), exit decision to Sell click ${ls.join(" / ")} s`);
ok(/GMGN tab \d+ warm in/.test(run.out), `each slot's tab was loaded once, at the start (warm-up): ${(run.out.match(/GMGN tab \d+ warm in [\d.]+ s/g) || []).join(", ")}`);
{ // the in-page coin switch (GMGN's Next.js router, no reload) on a warm tab the engine left: the real cursor code, timed
  const wt = JSON.parse(readFileSync(join(tmp, "degen-tabs.json"), "utf8"))[0];
  const py = `import sys, time, json; sys.path.insert(0, ${JSON.stringify(DG)}); import gmgn\nsl = gmgn.Slot(${wt}, print); sl.ca = "x"; t = time.time(); sl.goto(${JSON.stringify(MINTS.LATE1)}); print(json.dumps({"s": round(time.time() - t, 2), "ready": sl.ready(${JSON.stringify(MINTS.LATE1)}), "routed": "routed" in sl.T}))`;
  const out = execFileSync("python3", ["-c", py], { env: { ...process.env, AGENT_LINE: AG, DEGEN_GMGN_BASE: BASE, DEGEN_TMP: tmp } }).toString().trim().split("\n").pop();
  const R = JSON.parse(out); const href = (await tabs()).find((t) => t.id === wt)?.url || "";
  ok(R.routed && R.ready[0] && R.s <= 5 && href.endsWith(MINTS.LATE1), `in-page coin switch on the warm tab: ${R.s} s to the new coin's panel and holders (${R.ready[1]}), no reload, tab now on ${href.slice(-12)}`);
}
ok(/decision to Sell click/.test(run.out) && trades.every((r) => r.fill_px > 0 && typeof r.drift_sig_to_hold === "number"), `every buy journals the real fill (SOL / tokens) and how far the price moved from the signal (${trades.map((r) => r.drift_sig_to_hold).join(", ")})`);
ok(refused.filter((r) => r.mint === MINTS.GATEBAD).length === 1, `GATEBAD tried once, then rested (refused ${refused.filter((r) => r.mint === MINTS.GATEBAD).length}x; it was retried every second before)`);
ok(trades.length >= 2 && trades.length === sells.length && trades.every((r) => r.at && r.in && r.out && typeof r.pnl_sol === "number"), `one journal line per trade (${trades.length}), with the why in and the why out`);
await sleep(1500); const pops = await front.evaluate(() => window.__popN.map((n) => n.textContent)); // read after the count-up finished
ok(pops.length === trades.length && pops.every((t) => /[+−][\d.]+ SOL · [+−]\$[\d,.]+/.test(t)) && pops.some((t) => /PAID/.test(t)) && pops.some((t) => /STOPPED/.test(t)), `GTA pop-up with SOL and $ on the tab in front for each close: ${JSON.stringify(pops.map((t) => t.slice(0, 60)))}`);
ok([...fronts].every((t) => t === "youtube"), `YouTube stayed in front for the whole run (seen in front: ${[...fronts].join(", ")})`);
const gm = (await tabs()).filter((t) => (t.url || "").startsWith(BASE)); const listed = JSON.parse(readFileSync(join(tmp, "degen-tabs.json"), "utf8"));
ok(gm.length >= 1 && gm.length <= S.max_concurrent && gm.every((t) => !t.active) && gm.map((t) => t.id).sort().join() === [...listed].sort().join(), `GMGN tabs: ${gm.length} warm background tab(s), one per slot, exactly the ones the engine lists (${listed}); none left over`);
// 5. inspector round 5: the live-money paths (test/live_paths.py, mode "live", the real cursor code on the same stand-ins)
{ const env = { ...process.env, AGENT_LINE: AG, DEGEN_GMGN_BASE: BASE, DEGEN_TMP: tmp, DEGEN_LOCK: join(tmp, "gmgn-trade.lock"), DEGEN_SELL_S: "12", SIM_SETTINGS: SF };
  // spawn, not execFileSync: the line and the stand-in are served by THIS node process, a blocking call would starve them
  const out = await new Promise((z) => { const p = spawn("python3", [join(HERE, "live_paths.py")], { env }); let o = ""; p.stdout.on("data", (d) => (o += d)); p.stderr.on("data", (d) => (o += d)); p.on("close", () => z(o)); });
  if (process.env.V) console.log(out);
  const line = out.split("\n").find((l) => l.startsWith("RESULT ")); const P = line ? JSON.parse(line.slice(7)) : {};
  if (!line) console.log(out.split("\n").slice(-30).join("\n"));
  const L = P.late_fill || {}, F = P.sell_fail || {}, X = P.restart || {}, T = P.stops || {};
  ok(L.engine_watches && L.tokens > 0 && L.held_after_exit === 0, `a buy that lands 36 s after the click (past the 30 s wait) is watched and sold: ${JSON.stringify(L)}`);
  ok(F.state === "open" && F.slot_busy === true && F.free_slot_is_its_tab === false && F.held_on_gmgn > 0 && (F.journal || []).includes("sell_failed"), `a sell that keeps failing: still open, its tab stays reserved for it (no other buy drives that tab): ${JSON.stringify(F)}`);
  ok((X.saved_before || []).length > 0 && X.slot && (X.watched_after || []).length === X.saved_before.length && X.held_on_gmgn_after === 0 && (X.closed_row || []).some((o) => /restart/.test(o || "")), `a restart with a live position open: watched again, its exit sold it: ${JSON.stringify(X)}`);
  ok(/kill switch/.test(T.kill_switch || "") && /daily stop/.test(T.daily_floor || "") && T.after === null, `the stop file and the daily floor stop new buys: ${JSON.stringify(T)}`);
  for (const [why, env2] of [["no lines set", {}], ["a real line", { AGENT_LINE: "https://example.invalid/agent", DEGEN_GMGN_BASE: BASE }]]) {
    const e2 = { ...process.env, DEGEN_TMP: tmp }; delete e2.AGENT_LINE; delete e2.DEGEN_GMGN_BASE; Object.assign(e2, env2); let rc = 0, o2 = "";
    try { o2 = execFileSync("python3", [join(DG, "engine.py"), "--replay", join(tmp, "stream.jsonl.gz"), "--live", "--settings", SF, "--journal", join(tmp, "refuse.jsonl")], { env: e2, timeout: 60000 }).toString(); } catch (e) { rc = e.status; o2 = String(e.stdout || ""); }
    ok(rc === 2 && /SIM REFUSED/.test(o2), `--replay --live refuses without 127.0.0.1 stand-ins (${why}): rc ${rc}`);
  }
}
await ctx.close(); G.srv.close(); await mf.dispose();
if (!process.env.KEEP) rmSync(tmp, { recursive: true, force: true }); else console.log("kept", tmp);
console.log(fails.length ? `\n${fails.length} FAILED` : "\nall checks passed"); process.exit(fails.length ? 1 : 0);
