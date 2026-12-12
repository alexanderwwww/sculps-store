// TEST STAND-IN for the signed-in Kraken Prop futures trade page, for the X simulation (x/test/sim.mjs). NOT Kraken.
// The order form keeps every word and data-testid of the REAL pro.kraken.com form read on 21-22 Nov (cursor/STATUS.md,
// cursor/test/prop-page.jsx): Long/Short tabs (buy-tab / sell-tab), Market / Limit / Trigger (market-order-tab,
// limit-order-tab), "Limit price USD", "Quantity BTC" (quantity-input) with the live quirk that "Total USD" recomputes the
// quantity on every tick until the quantity box gets keystrokes, the "TP/SL" checkbox, its Simple / Risk/Reward mode,
// "Take profit at" / "Stop loss at" with their "Entry distance %" twins, "Estimated P&L: +$a / -$b", the green
// "Long (buy) BTC" / red "Short (sell) BTC" button, flexlayout bottom tabs that select on POINTER DOWN, the balance as a
// header button ("5,000.00 USD") and "Available to trade". What is added here because the generic cursor reads it back:
// a LIMIT order rests on the Orders table until the market trades through it (fillAfter ms, or never with nofill=1), with
// its own Cancel; after a fill the TP and SL rest on the Orders table as reduce-only trigger orders; a confirmation dialog;
// the position's Close and its confirmation. Not seen on the real signed-in page (to verify on the first live run):
// the Orders table's columns, how TP/SL show after a fill, the confirmation's exact words.
//   query: equity, available, tab (orders|positions), mode (Simple|Risk-Reward), confirm (yes|no), dialogBase, staleLoss=1,
//          fillAfter (ms, default 2500), nofill=1, still=1 (no random price walk)
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";

const M = location.pathname.match(/\/trade\/([a-z0-9]+)-usd/i); const BASE = (M ? M[1] : "btc").toUpperCase();
const START = { GOLD: 3513.4, BTC: 60620.4, ETH: 3020.5, SOL: 141.2 }[BASE] || 100;
const Q = new URLSearchParams(location.search);
const fake = window.__fake = { orders: [], placed: [], cancels: [], closes: [], price: START, equity: +(Q.get("equity") || 5000), available: +(Q.get("available") || 4950),
  staleLoss: Q.get("staleLoss") === "1", confirm: Q.get("confirm") || "yes", dialogBase: Q.get("dialogBase") || BASE, events: [], fillAfter: +(Q.get("fillAfter") || 2500), nofill: Q.get("nofill") === "1" };
const f2 = (v) => (+v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fp = (v) => (+v).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const usd = (v) => `${v < 0 ? "-" : "+"}$${f2(Math.abs(v))}`;
const n = (s) => +String(s).replace(/,/g, "");

function Select({ value, options, onChange }) {
  const [open, setOpen] = useState(false);
  return <div className="sel"><button type="button" aria-label="Select deviation type" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}><span><span>{value}</span></span></button>
    {open && <div role="listbox" className="lb">{options.map((o) => <div role="option" key={o} aria-selected={o === value} onClick={() => { onChange(o); setOpen(false); }}>{o}</div>)}</div>}</div>;
}
function Field({ id, label, name, value, onChange, unit, disabled, onKeyDown, testid, labelTestid }) {
  return <div className="fld" data-ds-component="Input"><label htmlFor={id} data-testid={labelTestid}>{label}</label>
    <input id={id} name={name} type="text" inputMode="numeric" autoComplete="off" disabled={disabled} data-testid={testid} value={value} onChange={(e) => onChange && onChange(e.target.value)} onKeyDown={onKeyDown} />{unit && <span className="unit">{unit}</span>}</div>;
}

let OID = 1;
function App() {
  const [price, setPrice] = useState(START);
  const [side, setSide] = useState("buy"); const [type, setType] = useState("market");
  const [limitPx, setLimitPx] = useState(""); const limitTyped = useRef(false);
  const [qty, setQty] = useState("0"); const [total, setTotal] = useState("5"); const driver = useRef("total");
  const [tpsl, setTpsl] = useState(false); const [mode, setMode] = useState(Q.get("mode") || "Risk-Reward");
  const [dev1, setDev1] = useState(Q.get("dev") || "Price USD"); const [dev2, setDev2] = useState("Price USD");
  const [tp, setTp] = useState(""); const [sl, setSl] = useState(""); const [tpPct, setTpPct] = useState(""); const [slPct, setSlPct] = useState("");
  const [dialog, setDialog] = useState(null); const [positions, setPositions] = useState([]); const [orders, setOrders] = useState([]); const [tab, setTab] = useState(Q.get("tab") || "orders");
  const [equity, setEquity] = useState(fake.equity);
  useEffect(() => { if (Q.get("still") === "1") return; const t = setInterval(() => { const p = +(fake.price + (Math.random() - 0.5) * (START * 0.00002)).toFixed(1); fake.price = p; setPrice(p); }, 1000); return () => clearInterval(t); }, []);
  useEffect(() => { if (driver.current === "total" && +total > 0) setQty((+total / price).toFixed(4)); else setTotal(((+qty || 0) * price).toFixed(2)); if (!limitTyped.current) setLimitPx(fp(price)); }, [price]);
  useEffect(() => { document.title = `${fp(price)} | ${BASE} Kraken Prop`; fake.positions = positions; fake.openOrders = orders; }, [price, positions, orders]);
  // a resting limit fills when the market trades through it (fillAfter ms after it rests, unless nofill)
  const fill = (o) => {
    setOrders((os) => {
      if (!os.some((x) => x.oid === o.oid)) return os; // cancelled first
      const rest = os.filter((x) => x.oid !== o.oid), out = o.side === "buy" ? "sell" : "buy";
      const kids = o.tpsl ? [{ oid: OID++, market: BASE, type: "Take profit", side: out, size: o.qty, price: o.tp, reduceOnly: true }, { oid: OID++, market: BASE, type: "Stop loss", side: out, size: o.qty, price: o.sl, reduceOnly: true }] : [];
      return [...rest, ...kids];
    });
    setPositions((ps) => [...ps, { market: BASE, side: o.side === "buy" ? "Long" : "Short", size: o.qty, entry: o.px }]);
    fake.events.push(`filled ${o.oid}`);
  };
  fake.fillNow = () => setOrders((os) => { const o = os.find((x) => x.type === "Limit"); if (o) setTimeout(() => fill(o), 0); return os; });
  fake.closePosition = (exitPrice) => { setPositions((ps) => { const p = ps[0]; if (!p) return ps; const px = exitPrice ?? fake.price; const pnl = (px - p.entry) * p.size * (p.side === "Long" ? 1 : -1); fake.closes.push({ ...p, exit: px, pnl }); setEquity((e) => e + pnl); return []; }); setOrders((os) => os.filter((x) => !x.reduceOnly)); };
  fake.setPrice = (p) => { fake.price = p; setPrice(p); };
  fake.dropTpsl = () => setOrders((os) => os.filter((x) => !x.reduceOnly));
  fake.state = () => ({ side, type, qty, total, tpsl, mode, tp, sl, dev1, tab, limitPx });
  const q = +qty || 0; const qPnl = fake.staleLoss ? q * 0.5 : q; // staleLoss=1: the page prices an older quantity
  const tpN = n(tp), slN = n(sl), ref = type === "limit" ? n(limitPx) : price;
  const dir = side === "buy" ? 1 : -1;
  const pnl = tpsl && q > 0 && tpN > 0 && slN > 0 && mode === "Simple" ? [usd((tpN - ref) * dir * qPnl), usd((slN - ref) * dir * qPnl)] : ["-", "-"];
  const submit = (e) => {
    e.preventDefault();
    if (!(q > 0)) return;
    const order = { oid: OID++, side, type, qty: q, px: type === "limit" ? n(limitPx) : price, tp: tpsl && mode === "Simple" ? tpN || null : null, sl: tpsl && mode === "Simple" ? slN || null : null, tpsl, at: Date.now() };
    if (fake.confirm === "no") return place(order);
    setDialog(order);
  };
  const place = (o) => {
    fake.placed.push(o); setDialog(null);
    const marketable = o.type === "market" || (o.side === "buy" ? o.px >= fake.price : o.px <= fake.price);
    if (marketable) { o.px = fake.price; setTimeout(() => fill({ ...o, oid: -1 }), 0); setOrders((os) => [...os, { ...o, oid: -1, market: BASE, type: "Limit", price: o.px, size: o.qty }]); return; }
    setOrders((os) => [...os, { ...o, market: BASE, type: "Limit", price: o.px, size: o.qty }]);
    if (!fake.nofill) setTimeout(() => fill(o), fake.fillAfter);
  };
  const pickTab = (t) => (e) => { if (e.button === 0) setTab(t); };
  const upnl = (p) => (price - p.entry) * p.size * (p.side === "Long" ? 1 : -1);
  const eqNow = equity + positions.reduce((s, p) => s + upnl(p), 0);
  return <div className="app">
    <header><b>{BASE}</b><span className="px">{fp(price)}</span><span data-testid="leverage" className="lev">{BASE} 10x</span>
      <span className="acct"><button type="button" className="bal">{f2(eqNow)} USD</button><span><span>Available to trade</span><span>${f2(fake.available)}</span></span>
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
        {type === "market" ? <Field id="price-5" label="Market price USD" name="price" value={fp(price)} disabled unit="USD" />
          : <Field id="price-5" label="Limit price USD" name="price" value={limitPx} unit="USD" onKeyDown={() => { limitTyped.current = true; }} onChange={(v) => { limitTyped.current = true; setLimitPx(v); }} />}
        <div data-testid="quantity-wrapper"><Field id="volume-6" label={`Quantity ${BASE}`} labelTestid="quantity-label" testid="quantity-input" name="volume" value={qty} unit={BASE}
          onKeyDown={() => { driver.current = "qty"; }} onChange={(v) => { setQty(v); setTotal(((+v || 0) * price).toFixed(2)); }} /></div>
        <Field id="volumeInQuote-7" label="Total USD" name="volumeInQuote" value={total} unit="USD" onKeyDown={() => { driver.current = "total"; }} onChange={(v) => { setTotal(v); setQty(((+v || 0) / price).toFixed(4)); }} />
        <span><label aria-label="TP/SL" data-testid="checkbox-label" className="cb"><input type="checkbox" aria-label="TP/SL" data-testid="checkbox-input" checked={tpsl} onChange={(e) => setTpsl(e.target.checked)} /><span>TP/SL</span></label></span>
        {tpsl && <div className="tpsl">
          <div role="tablist" aria-label="TP/SL mode">{["Simple", "Risk/Reward"].map((m) => <button key={m} type="button" role="tab" aria-selected={String(mode === m || (m === "Risk/Reward" && mode === "Risk-Reward"))} onClick={() => setMode(m)}>{m}</button>)}</div>
          {mode === "Simple" ? <>
            <div className="pair"><Field id="attachedOrders.0.price-8" label="Take profit at" name="attachedOrders.0.price" value={tp} onChange={setTp} /><Select value={dev1} options={["Price USD", "Entry distance %"]} onChange={setDev1} /></div>
            <Field id="tpdist" label="Entry distance %" name="tpDistance" value={tpPct} onChange={setTpPct} />
            <div className="pair"><Field id="attachedOrders.1.price-9" label="Stop loss at" name="attachedOrders.1.price" value={sl} onChange={setSl} /><Select value={dev2} options={["Price USD", "Entry distance %"]} onChange={setDev2} /></div>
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
        : <div className="empty">No open positions</div>)
      : (orders.length ? <table><thead><tr><th>Market</th><th>Type</th><th>Side</th><th>Size</th><th>Price</th><th>Reduce only</th><th></th></tr></thead>
        <tbody>{orders.map((o) => <tr key={o.oid}><td>{o.market}</td><td>{o.type}</td><td>{o.side === "buy" ? "Buy" : "Sell"}</td><td>{o.size}</td><td>{fp(o.price)}</td><td>{o.reduceOnly ? "Yes" : "No"}</td>
          <td><button type="button" onClick={() => { fake.cancels.push(o.oid); setOrders((os) => os.filter((x) => x.oid !== o.oid)); }}>Cancel</button></td></tr>)}</tbody></table>
        : <div className="empty">No open orders</div>)}
    </section>
    {dialog && <div role="dialog" className="dlg"><div className="dlgbox">
      {dialog.close ? <><h3>Close position</h3><p>Market close {dialog.close.size} {dialog.close.market}</p>
        <div><button type="button" onClick={() => setDialog(null)}>Cancel</button><button type="button" className="ok" onClick={() => { fake.closePosition(); setDialog(null); }}>Close position</button></div></>
      : <><h3>Confirm order</h3><p>{dialog.side === "buy" ? "Long (buy)" : "Short (sell)"} {dialog.qty} {fake.dialogBase} {dialog.type === "limit" ? `limit ${fp(dialog.px)}` : "at market"} · TP {tp} · SL {sl}</p>
        <div><button type="button" onClick={() => { fake.events.push("confirm-cancelled"); setDialog(null); }}>Cancel</button><button type="button" className="ok" onClick={() => place(dialog)}>Confirm</button></div></>}
    </div></div>}
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);
