// TEST STAND-IN for the signed-in Kraken Prop trade page. NOT Kraken. Built from:
//  - the REAL signed-out pro.kraken.com order form DOM (proof/real-*.html, 2026-11-21): data-testids buy-tab / sell-tab /
//    market-order-tab / limit-order-tab / quantity-label / quantity-input, label[aria-label="TP/SL"] checkbox, the
//    "TP/SL Simple" select, attachedOrders.0/1.price "Take profit at" / "Stop loss at", "Select deviation type" selects,
//    "Estimated P&L: +$a / -$b", flexlayout bottom tabs that select on pointer down, and the futures form's Long/Short tabs;
//  - Alex's screenshots of his Prop page: Market/Limit/Trigger, Quantity with a USD toggle, TP/SL with Simple/Risk-Reward,
//    Take profit / Stop loss price fields with "Entry distance %", green "Long (buy) GOLD" / red "Short (sell) GOLD",
//    Positions table with UP&L.
// Things nobody has seen signed in (the confirmation dialog, the close button's exact text, where Equity and
// "Available to trade" are printed) are written as the cursor expects them; STATUS.md lists them as unproven.
// It reproduces one real quirk found live: until the quantity field gets keystrokes, Kraken recomputes the quantity
// from "Total USD" on every price tick, so a bare value setter loses the typed quantity.
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";

const M = location.pathname.match(/\/trade\/([a-z0-9]+)-usd/i); const BASE = (M ? M[1] : "gold").toUpperCase();
const START = { GOLD: 3513.4, BTC: 60620.4, ETH: 3020.5, SOL: 141.2 }[BASE] || 100;
const LEV = { GOLD: 5, BTC: 10, ETH: 5 }[BASE] || 2;
const STEP = BASE === "BTC" ? "0.00001" : "0.0001";
const Q = new URLSearchParams(location.search);
const fake = window.__fake = { orders: [], closes: [], price: START, equity: +(Q.get("equity") || 5000), available: +(Q.get("available") || 4950),
  staleLoss: Q.get("staleLoss") === "1", confirm: Q.get("confirm") || "yes", dialogBase: Q.get("dialogBase") || BASE, events: [] };
const f2 = (v) => (+v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fp = (v) => (+v).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const usd = (v) => `${v < 0 ? "-" : "+"}$${f2(Math.abs(v))}`;

function Select({ label, value, options, onChange }) {
  const [open, setOpen] = useState(false);
  return <div className="sel"><button type="button" aria-label={label ? `${label} ${value}` : "Select deviation type"} aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}><span><span>{value}</span></span></button>
    {open && <div role="listbox" className="lb">{options.map((o) => <div role="option" key={o} aria-selected={o === value} onClick={() => { onChange(o); setOpen(false); }}>{o}</div>)}</div>}</div>;
}
function Field({ id, label, name, value, onChange, unit, disabled, step, onKeyDown, testid, labelTestid }) {
  return <div className="fld" data-ds-component="Input"><label htmlFor={id} data-testid={labelTestid}>{label}</label>
    <input id={id} name={name} type="text" inputMode="numeric" autoComplete="off" step={step} disabled={disabled} data-testid={testid} value={value} onChange={(e) => onChange && onChange(e.target.value)} onKeyDown={onKeyDown} />{unit && <span className="unit">{unit}</span>}</div>;
}

function App() {
  const [price, setPrice] = useState(START);
  const [side, setSide] = useState("buy"); const [type, setType] = useState("limit");
  const [qty, setQty] = useState("0"); const [total, setTotal] = useState("5"); const driver = useRef("total");
  const [tpsl, setTpsl] = useState(false); const [mode, setMode] = useState(Q.get("mode") || "Risk-Reward");
  const [dev1, setDev1] = useState(Q.get("dev") || "Price USD"); const [dev2, setDev2] = useState("Price USD");
  const [tp, setTp] = useState(""); const [sl, setSl] = useState(""); const [tpPct, setTpPct] = useState(""); const [slPct, setSlPct] = useState("");
  const [dialog, setDialog] = useState(null); const [positions, setPositions] = useState([]); const [tab, setTab] = useState(Q.get("tab") || "orders");
  const [equity, setEquity] = useState(fake.equity);
  useEffect(() => { const t = setInterval(() => { const p = +(fake.price + (Math.random() - 0.5) * (START * 0.00004)).toFixed(1); fake.price = p; setPrice(p); }, 1000); return () => clearInterval(t); }, []);
  useEffect(() => { if (driver.current === "total" && +total > 0) setQty((+total / price).toFixed(STEP.length - 2)); else setTotal(((+qty || 0) * price).toFixed(2)); }, [price]);
  useEffect(() => { document.title = `${fp(price)} | ${BASE} Kraken Prop`; fake.positions = positions; }, [price, positions]);
  fake.closePosition = (exitPrice) => setPositions((ps) => { const p = ps[0]; if (!p) return ps; const px = exitPrice ?? fake.price; fake.price = px; setPrice(px); const pnl = (px - p.entry) * p.size * (p.side === "Long" ? 1 : -1); fake.closes.push({ ...p, exit: px, pnl }); setEquity((e) => e + pnl); return []; });
  fake.setPrice = (p) => { fake.price = p; setPrice(p); };
  fake.state = () => ({ side, type, qty, total, tpsl, mode, tp, sl, dev1, tab });
  const q = +qty || 0; const qPnl = fake.staleLoss ? q * 0.5 : q; // staleLoss=1: Kraken prices an older quantity
  const tpN = +String(tp).replace(/,/g, ""), slN = +String(sl).replace(/,/g, "");
  const dir = side === "buy" ? 1 : -1;
  const pnl = tpsl && q > 0 && tpN > 0 && slN > 0 ? [usd((tpN - price) * dir * qPnl), usd((slN - price) * dir * qPnl)] : ["-", "-"];
  const submit = (e) => {
    e.preventDefault();
    if (!(q > 0)) return;
    const order = { side, type, qty: q, tp: tpN || null, sl: slN || null, tpsl, price, at: Date.now() };
    if (fake.confirm === "no") return place(order);
    setDialog(order);
  };
  const place = (o) => { fake.orders.push(o); setDialog(null); setTimeout(() => setPositions((ps) => [...ps, { market: BASE, side: o.side === "buy" ? "Long" : "Short", size: o.qty, entry: fake.price }]), 700); };
  const pickTab = (t) => (e) => { if (e.button === 0) setTab(t); };
  const upnl = (p) => (price - p.entry) * p.size * (p.side === "Long" ? 1 : -1);
  const eqNow = equity + positions.reduce((s, p) => s + upnl(p), 0);
  return <div className="app">
    <header><b>{BASE}</b><span className="px">{fp(price)}</span><span data-testid="leverage" className="lev">{BASE} {LEV}x</span>
      <span className="acct"><button type="button" className="bal">{f2(eqNow).replace("$", "")} USD</button><span><span>Available to trade</span><span>${f2(fake.available)}</span></span>
        <a href="/prop/account/TEST123/withdraw" className="danger">Withdraw</a><button type="button" className="danger">Settings</button></span></header>
    <main><canvas id="chart" /></main>
    <aside><div data-layout-path="/ts1/t0"><div role="tabpanel">
      <form noValidate onSubmit={submit}>
        <div role="tablist" className="seg"><button type="button" role="tab" aria-selected={side === "buy"} data-testid="buy-tab" onClick={() => setSide("buy")}>Long</button>
          <button type="button" role="tab" aria-selected={side === "sell"} data-testid="sell-tab" onClick={() => setSide("sell")}>Short</button></div>
        <div role="tablist" aria-label="Order type" className="types">
          <button type="button" role="tab" aria-selected={type === "market"} data-testid="market-order-tab" onClick={() => setType("market")}>Market</button>
          <button type="button" role="tab" aria-selected={type === "limit"} data-testid="limit-order-tab" onClick={() => setType("limit")}>Limit</button>
          <button type="button" role="tab" aria-selected={type === "trigger"} onClick={() => setType("trigger")}>Trigger</button></div>
        <Field id="price-5" label={type === "market" ? "Market price USD" : "Limit price USD"} name="price" value={fp(price)} disabled={type === "market"} unit="USD" />
        <div data-testid="quantity-wrapper"><Field id="volume-6" label={`Quantity ${BASE}`} labelTestid="quantity-label" testid="quantity-input" name="volume" step={STEP} value={qty} unit={BASE}
          onKeyDown={() => { driver.current = "qty"; }} onChange={(v) => { setQty(v); setTotal(((+v || 0) * price).toFixed(2)); }} /></div>
        <Field id="volumeInQuote-7" label="Total USD" name="volumeInQuote" value={total} unit="USD" onKeyDown={() => { driver.current = "total"; }} onChange={(v) => { setTotal(v); setQty(((+v || 0) / price).toFixed(STEP.length - 2)); }} />
        <span><label aria-label="TP/SL" data-testid="checkbox-label" className="cb"><input type="checkbox" aria-label="TP/SL" data-testid="checkbox-input" checked={tpsl} onChange={(e) => setTpsl(e.target.checked)} /><span>TP/SL</span></label></span>
        {tpsl && <div className="tpsl">
          <div role="tablist" aria-label="TP/SL mode">{["Simple", "Risk/Reward"].map((m) => <button key={m} type="button" role="tab" aria-selected={String(mode === m || (m === "Risk/Reward" && mode === "Risk-Reward"))} onClick={() => setMode(m)}>{m}</button>)}</div>
          {mode === "Simple" ? <>
            <div className="pair"><Field id="attachedOrders.0.price-8" label="Take profit at" name="attachedOrders.0.price" value={tp} onChange={setTp} step="0.1" /><Select value={dev1} options={["Price USD", "Entry distance %"]} onChange={setDev1} /></div>
            <Field id="tpdist" label="Entry distance %" name="tpDistance" value={tpPct} onChange={setTpPct} />
            <div className="pair"><Field id="attachedOrders.1.price-9" label="Stop loss at" name="attachedOrders.1.price" value={sl} onChange={setSl} step="0.1" /><Select value={dev2} options={["Price USD", "Entry distance %"]} onChange={setDev2} /></div>
            <Field id="sldist" label="Entry distance %" name="slDistance" value={slPct} onChange={setSlPct} />
          </> : <div className="rr">Risk-Reward 1 : 2</div>}
          <div className="pnl"><span>Estimated P&amp;L:</span><div><span>{pnl[0]}</span><span>/</span><span>{pnl[1]}</span></div></div>
        </div>}
        <button type="submit" className={`go ${side}`} disabled={!(q > 0)}>{side === "buy" ? `Long (buy) ${BASE}` : `Short (sell) ${BASE}`}</button>
      </form></div></div></aside>
    <section className="bottom">
      <div className="tabs" data-layout-path="/c0/ts1/tabstrip">
        {["orders", "positions"].map((t, i) => <div key={t} data-layout-path={`/c0/ts1/tb${i}`} className={`flexlayout__tab_button flexlayout__tab_button--${tab === t ? "selected" : "unselected"}`} onPointerDown={pickTab(t)}><div><div>{t === "orders" ? "Orders" : "Positions"}</div></div></div>)}
      </div>
      {tab === "positions" ? (positions.length ? <table><thead><tr><th>Market</th><th>Side</th><th>Size</th><th>Entry price</th><th>Mark price</th><th>UP&amp;L</th><th></th></tr></thead>
        <tbody>{positions.map((p, i) => <tr key={i}><td>{p.market}</td><td>{p.side}</td><td>{p.size}</td><td>{fp(p.entry)}</td><td>{fp(price)}</td><td className={upnl(p) >= 0 ? "g" : "r"}>{usd(upnl(p))}</td>
          <td><button type="button" onClick={() => { fake.events.push("close-pressed"); setDialog({ close: p }); }}>Close</button></td></tr>)}</tbody></table>
        : <div className="empty">No open positions</div>) : <div className="empty">No open orders</div>}
    </section>
    {dialog && <div role="dialog" className="dlg"><div className="dlgbox">
      {dialog.close ? <><h3>Close position</h3><p>Market close {dialog.close.size} {dialog.close.market}</p>
        <div><button type="button" onClick={() => setDialog(null)}>Cancel</button><button type="button" className="ok" onClick={() => { fake.closePosition(); setDialog(null); }}>Close position</button></div></>
      : <><h3>Confirm order</h3><p>{dialog.side === "buy" ? "Long (buy)" : "Short (sell)"} {dialog.qty} {fake.dialogBase} at market · TP {tp} · SL {sl}</p>
        <div><button type="button" onClick={() => { fake.events.push("confirm-cancelled"); setDialog(null); }}>Cancel</button><button type="button" className="ok" onClick={() => place(dialog)}>Confirm</button></div></>}
    </div></div>}
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);

// the chart: candles like the design reference (decoration only)
requestAnimationFrame(function draw() {
  const c = document.getElementById("chart"); if (!c) return requestAnimationFrame(draw);
  const r = c.getBoundingClientRect(); c.width = r.width * 2; c.height = r.height * 2; const g = c.getContext("2d"); g.scale(2, 2);
  let s = 7; const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const n = 90, w = r.width / n; let v = 0; const pts = [];
  for (let i = 0; i < n; i++) { const t = i / n; const drift = Math.sin(t * 5.2 + 1.1) * 0.9 - Math.cos(t * 2.4) * 0.6; const o = v; v = drift + (rnd() - 0.5) * 0.35; pts.push([o, v, Math.max(o, v) + rnd() * 0.12, Math.min(o, v) - rnd() * 0.12]); }
  const lo = Math.min(...pts.map((p) => p[3])), hi = Math.max(...pts.map((p) => p[2])); const y = (x) => 30 + (1 - (x - lo) / (hi - lo)) * (r.height - 60);
  g.strokeStyle = "rgba(255,255,255,.04)"; for (let i = 1; i < 6; i++) { g.beginPath(); g.moveTo(0, (r.height / 6) * i); g.lineTo(r.width, (r.height / 6) * i); g.stroke(); }
  pts.forEach(([o, cl, h, l], i) => { const up = cl >= o; g.strokeStyle = g.fillStyle = up ? "#2ebd85" : "#e5484d"; const x = i * w + w / 2; g.beginPath(); g.moveTo(x, y(h)); g.lineTo(x, y(l)); g.stroke(); g.fillRect(x - w * 0.32, Math.min(y(o), y(cl)), w * 0.64, Math.max(1, Math.abs(y(o) - y(cl)))); });
});
