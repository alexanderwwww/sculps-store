// Stand-in exchanges for the X simulation: Hyperliquid (page + public info API), TradingView paper (chart, order ticket,
// positions, Pine Editor), Kraken's public futures API, Yahoo NQ candles, and a YouTube page that stays in front.
// Every page copies the WORDS and attributes X's cursor code uses on the real sites (hltrade.py, papertrade.py, pine_install.py);
// the selectors marked "to verify" there are exactly the ones these pages invent.
import http from "node:http";
export const ALEX = "0x654a6c36ac8f61057b8bc0f8cf1508210f9f259a";
export function makeExchange() {
  const X = { bars: {}, nq: [], book: {}, pos: {}, orders: [], next: 100, fillAfterMs: 2500, dropTpsl: false, whales: {}, equity: 1000, tv: { equity: 100000, pos: [], price: 25890.25, pineError: false, pine: null, onChart: false, layoutSaved: false }, log: [], trusted: 0 };
  X.reset = () => { X.pos = {}; X.orders = []; X.tv.pos = []; X.log = []; };
  const ord = (o) => ({ coin: o.coin, side: o.side, limitPx: String(o.px), sz: String(o.left), origSz: String(o.sz), oid: o.oid, reduceOnly: !!o.reduce, isTrigger: !!o.trigger, triggerPx: o.trigger ? String(o.px) : "0", orderType: o.trigger ? (o.kind === "tp" ? "Take Profit Market" : "Stop Market") : "Limit" });
  X.fill = (o) => { o.state = "filled"; o.left = 0; const s = o.side === "B" ? 1 : -1; X.pos[o.coin] = (X.pos[o.coin] || 0) + s * o.sz; X.entry = X.entry || {}; X.entry[o.coin] = o.px;
    for (const c of o.children || []) c.state = X.dropTpsl ? "canceled" : "open"; X.log.push(["filled", o.coin, o.sz, o.px]); };
  X.order = (b) => { // from the stand-in page's Confirm button
    const [bid, ask] = X.book[b.coin] || [0, 0]; const buy = b.side === "long";
    if (b.kind === "market" && !b.book) { X.log.push(["lost", b]); return { ok: true }; } // 24 Nov ACE: an undrawn page priced nothing; the order never reached the exchange
    if (b.kind === "stop") { const o = { coin: b.coin, side: buy ? "B" : "A", px: +b.px, sz: +b.sz, left: +b.sz, oid: X.next++, state: "open", children: [], reduce: !!b.reduce, trigger: true, kind: "sl" };
      if (!o.reduce) return { error: "stand-in: X only sends reduce-only stops" }; X.orders.push(o); X.log.push(["order", b]); return { ok: true, oid: o.oid }; }
    if (b.kind === "limit" && b.tif === "ALO" && (buy ? +b.px >= ask : +b.px <= bid)) return { error: "Post only order would have immediately matched" };
    if (+b.sz * +(b.px || ask) < 10) return { error: "Order must have minimum value of $10" };
    const o = { coin: b.coin, side: buy ? "B" : "A", px: +(b.px || (buy ? ask : bid)), sz: +b.sz, left: +b.sz, oid: X.next++, state: "open", children: [], reduce: !!b.reduce };
    if (b.tp) o.children.push({ coin: b.coin, side: buy ? "A" : "B", px: +b.tp, sz: +b.sz, left: +b.sz, oid: X.next++, reduce: true, trigger: true, kind: "tp", state: "waiting" });
    if (b.sl) o.children.push({ coin: b.coin, side: buy ? "A" : "B", px: +b.sl, sz: +b.sz, left: +b.sz, oid: X.next++, reduce: true, trigger: true, kind: "sl", state: "waiting" });
    X.orders.push(o, ...o.children); X.log.push(["order", b]);
    if (b.kind === "market") X.fill(o); else if (!b.reduce) setTimeout(() => { if (o.state === "open") X.fill(o); }, X.fillAfterMs); // a reduce-only take profit rests until the test fills it
    return { ok: true, oid: o.oid };
  };
  X.info = (q) => {
    const u = (q.user || "").toLowerCase();
    if (q.type === "candleSnapshot") { const r = q.req; return ((X.bars[r.coin] || {})[r.interval] || []).filter((b) => b[0] >= r.startTime && b[0] <= r.endTime).map((b) => ({ t: b[0], o: String(b[1]), h: String(b[2]), l: String(b[3]), c: String(b[4]), v: String(b[5]) })); }
    if (q.type === "l2Book") { const [b, a] = X.book[q.coin]; return { levels: [[{ px: String(b), sz: "1", n: 1 }], [{ px: String(a), sz: "1", n: 1 }]] }; }
    const inDex = (coin) => (q.dex ? coin.startsWith(q.dex + ":") : !coin.includes(":")); // HIP-3: "xyz:XYZ100" is listed only with dex "xyz" (read on the real API 24 Nov)
    if (q.type === "meta" && q.dex === "xyz") return { universe: [{ name: "xyz:XYZ100", szDecimals: 4, maxLeverage: 30 }, { name: "xyz:SP500", szDecimals: 3, maxLeverage: 50 }], collateralToken: 0 };
    if (q.type === "meta") return { universe: [{ name: "BTC", szDecimals: 5, maxLeverage: 40 }, { name: "ETH", szDecimals: 4, maxLeverage: 25 }, { name: "SOL", szDecimals: 2, maxLeverage: 20 }] };
    if (q.type === "metaAndAssetCtxs") return [{ universe: [{ name: "BTC" }, { name: "ETH" }, { name: "SOL" }] }, [{ funding: "0.00001", openInterest: "1000" }, { funding: "0.00001", openInterest: "1000" }, { funding: "0.00001", openInterest: "1000" }]];
    if (q.type === "userFees") return { userAddRate: "0.00015", userCrossRate: "0.00045" };
    if (q.type === "userAbstraction") return "unifiedAccount";
    if (q.type === "spotClearinghouseState") return { balances: u === ALEX ? [{ coin: "USDC", total: String(X.equity) }] : [] };
    if (q.type === "clearinghouseState") {
      if (u !== ALEX && X.wsz && X.wsz[u]) return { assetPositions: Object.entries(X.wsz[u]).filter(([, q]) => q).map(([coin, q]) => ({ position: { coin, szi: String(q), positionValue: String(Math.abs(q) * 1000) } })), marginSummary: { accountValue: "0", totalMarginUsed: "0" } }; // whale_copy's wallets: real sizes
      if (u !== ALEX) return { assetPositions: Object.entries(X.whales[u] || {}).map(([coin, v]) => ({ position: { coin, szi: String(v > 0 ? 1 : -1), positionValue: String(Math.abs(v)) } })), marginSummary: { accountValue: "0", totalMarginUsed: "0" } };
      return { assetPositions: Object.entries(X.pos).filter(([c, z]) => z && inDex(c)).map(([coin, szi]) => ({ position: { coin, szi: String(szi), entryPx: String((X.entry || {})[coin] || 0), positionValue: "0", liquidationPx: (X.liq || {})[coin] != null ? String(X.liq[coin]) : null } })), marginSummary: { accountValue: "0", totalMarginUsed: "0" } };
    }
    if (q.type === "frontendOpenOrders") return u === ALEX ? X.orders.filter((o) => o.state === "open" && inDex(o.coin)).map(ord) : [];
    if (q.type === "orderStatus") { const o = X.orders.find((x) => x.oid === +q.oid); return o ? { status: "order", order: { status: o.state, order: { origSz: String(o.sz), sz: String(o.left) } } } : { status: "unknownOid" }; }
    if (q.type === "userFillsByTime") return (X.fills || []).filter((f) => f.time >= q.startTime);
    if (q.type === "fundingHistory") return [];
    return { error: "stand-in: unknown info " + q.type };
  };
  X.cancel = (coin) => { let n = 0; for (const o of X.orders) if (o.coin === coin && o.state === "open" && !o.reduce) { o.state = "canceled"; n++; for (const c of o.children || []) if (c.state === "waiting") c.state = "canceled"; } return n; };
  X.close = (coin) => { X.pos[coin] = 0; for (const o of X.orders) if (o.coin === coin && o.reduce && o.state === "open") o.state = "canceled"; X.log.push(["closed", coin]); };
  return X;
}

const HL_PAGE = (coin) => `<!doctype html><html><head><meta charset=utf-8><title>${coin} | Hyperliquid (STAND-IN)</title><style>
body{margin:0;background:#0f1a1f;color:#eee;font:14px sans-serif;width:1920px;height:1080px;overflow:hidden}
#chart{position:absolute;left:0;top:40px;width:1440px;height:600px;background:#0b1418}
#ticket{position:absolute;left:1480px;top:40px;width:420px;display:flex;flex-direction:column;gap:8px}
#ticket input[type=text]{width:300px;padding:6px}button,span.t{cursor:pointer;padding:6px 10px;background:#1d2b31;border:0;color:#eee}
#bottom{position:absolute;left:0;top:700px;width:1440px}.hide{display:none}#lev{position:absolute;left:1820px;top:44px}
.card{position:fixed;left:700px;top:300px;width:420px;padding:20px;background:#1d2b31;z-index:50}</style></head><body>
<div id=chart>${coin} chart (stand-in)<div>Order Book</div><div>Trades</div><div>Price</div><div id=ob></div></div><button id=lev>3x</button>
<div id=ticket><div><button id=buy>Buy / Long</button> <button id=sell>Sell / Short</button></div>
<div><span class=t id=tm>Market</span> <span class=t id=tl>Limit</span> <div id=tpro style="display:inline-block"><div style="display:inline-block"><div style="display:inline-block">Pro</div><svg width=8 height=8></svg></div></div></div>
<div id=prom class=hide style="margin-left:250px"><div>Scale</div><div>Stop Limit</div><div>Stop Market</div><div>Take Limit</div><div>Take Market</div><div>TWAP</div></div><div>Available to Trade <b id=av>0</b> USDC</div>
<div id=pbox class=hide><div><span id=pxl>Price (USDC)</span> <input type=text id=px></div><div id=tifbox>TIF <span class=t id=tif>GTC</span><div id=tifm class=hide><span class=t>GTC</span> <span class=t>IOC</span> <span class=t>ALO</span></div></div></div>
<div><div>Size <input type=text id=sz></div></div>
<label><input type=checkbox id=tpsl> <span>Take Profit / Stop Loss</span></label> <label><input type=checkbox id=ro> <span>Reduce Only</span></label>
<div id=tpbox class=hide><div><label for=tp>TP Price</label> <input type=text id=tp></div><div><label for=sl>SL Price</label> <input type=text id=sl></div></div>
<button id=place>Place Order</button><div id=msg></div><div>Current Position <span id=cur>0</span> ${coin}</div><button id=probe>probe</button></div>
<div id=bottom><span class=t id=tpos>Positions</span> <span class=t id=tord>Open Orders</span>
<table id=postab><tbody id=pos></tbody></table><table id=ordtab class=hide><tbody id=ord></tbody></table></div>
<script>
const C=${JSON.stringify(coin)};let side='long',kind='market',tif='GTC';const $=(i)=>document.getElementById(i);const E={px:$('px'),sz:$('sz'),tp:$('tp'),sl:$('sl')}; // held by reference: X tags the boxes with its own ids, as it does on the real page
$('buy').onclick=()=>side='long';$('sell').onclick=()=>side='short';
$('tm').onclick=()=>{kind='market';$('pbox').classList.add('hide')};$('tl').onclick=()=>{kind='limit';$('pxl').textContent='Price (USDC)';$('tifbox').classList.remove('hide');$('pbox').classList.remove('hide')};
$('tpro').onclick=()=>$('prom').classList.toggle('hide');for(const m of $('prom').children)m.onclick=()=>{$('prom').classList.add('hide');if(m.textContent==='Stop Market'){kind='stop';$('pxl').textContent='Trigger Price (USDC)';$('tifbox').classList.add('hide');$('pbox').classList.remove('hide')}};
let BOOK=null;const draw=()=>{$('ob').innerHTML=BOOK?[3,2,1,0].map(k=>'<div>'+(BOOK[1]+k).toLocaleString('en-US')+'</div><div>1.5</div>').join('')+[0,1,2,3].map(k=>'<div>'+(BOOK[0]-k).toLocaleString('en-US')+'</div><div>2.5</div>').join(''):'';requestAnimationFrame(draw)};requestAnimationFrame(draw); // drawn only on animation frames, like the real page
$('tif').onclick=()=>$('tifm').classList.toggle('hide');for(const s of $('tifm').children)s.onclick=()=>{tif=s.textContent;$('tif').textContent=tif;$('tifm').classList.add('hide')};
$('tpsl').onchange=()=>$('tpbox').classList.toggle('hide',!$('tpsl').checked);
$('lev').onclick=()=>{const d=document.createElement('div');d.className='card';d.innerHTML='<div>Adjust Leverage<div><input type=text value=3></div><button>Confirm</button></div>';document.body.appendChild(d);d.querySelector('button').onclick=()=>{$('lev').textContent=d.querySelector('input').value+'x';d.remove()}};
$('probe').onclick=(e)=>fetch('/sim/probe?trusted='+e.isTrusted,{method:'POST'});
$('place').onclick=()=>{const card=document.createElement('div');card.className='card';card.setAttribute('class','card modal');
 card.innerHTML='<div>Confirm Order</div><p>'+kind+' '+side+' '+E.sz.value+' '+C+'</p><button>×</button> <button>'+(side==='long'?'Buy / Long':'Sell / Short')+'</button>';document.body.appendChild(card);
 const bs=card.querySelectorAll('button');bs[0].onclick=()=>card.remove();
 bs[1].onclick=async()=>{card.remove();const r=await (await fetch('/sim/order',{method:'POST',body:JSON.stringify({coin:C,side,kind,tif,px:kind!=='market'?E.px.value:null,sz:E.sz.value,tp:$('tpsl').checked?E.tp.value:null,sl:$('tpsl').checked?E.sl.value:null,reduce:$('ro').checked,book:$('ob').children.length})})).json();$('msg').textContent=r.error||'Order placed'}};
$('tpos').onclick=()=>{$('postab').classList.remove('hide');$('ordtab').classList.add('hide')};$('tord').onclick=()=>{$('ordtab').classList.remove('hide');$('postab').classList.add('hide')};
async function poll(){try{const s=await (await fetch('/sim/state?coin='+encodeURIComponent(C))).json();BOOK=s.book;$('av').textContent=s.equity;$('cur').textContent=s.pos[C]||0;
 $('pos').innerHTML='<tr><th>Coin</th><th>Size</th><th>Close</th></tr>'+Object.entries(s.pos).filter(([,q])=>q).map(([c,q])=>'<tr><td>'+c.split(':').pop()+'</td><td>'+q+'</td><td><span class=t data-c="'+c+'">Market</span></td></tr>').join('');
 $('ord').innerHTML='<tr><th>Coin</th><th>Type</th><th>Price</th><th></th></tr>'+s.orders.map(o=>'<tr><td>'+o.coin.split(':').pop()+'</td><td>'+o.orderType+'</td><td>'+o.limitPx+'</td><td><span class=t data-o="'+o.oid+'">Cancel</span></td></tr>').join('');
 for(const m of $('pos').querySelectorAll('[data-c]'))m.onclick=()=>{const d=document.createElement('div');d.className='card';d.setAttribute('role','dialog');d.innerHTML='<div>Market Close '+m.dataset.c+'</div><button>Market Close</button>';document.body.appendChild(d);d.querySelector('button').onclick=async()=>{d.remove();await fetch('/sim/close?coin='+m.dataset.c,{method:'POST'})}};
 for(const m of $('ord').querySelectorAll('[data-o]'))m.onclick=()=>fetch('/sim/cancel?oid='+m.dataset.o,{method:'POST'});}catch(e){}setTimeout(poll,400)}poll();
</script></body></html>`;

const TV_PAGE = (X) => `<!doctype html><html><head><meta charset=utf-8><title>NAS100USD | TradingView (STAND-IN)</title><style>
body{margin:0;background:#fff;color:#111;font:14px sans-serif;width:1920px;height:1080px}.hide{display:none}#panel{position:absolute;left:1500px;top:60px;width:380px}
td{display:block}button,[role=button],span.t{cursor:pointer;padding:5px 9px;border:1px solid #ccc;display:inline-block}#legend{position:absolute;left:10px;top:40px}
[role=dialog]{position:fixed;left:700px;top:300px;background:#eee;padding:20px;z-index:9}</style></head><body>
<div>NAS100USD</div><div id=legend data-name=legend>NAS100USD · 5 · OANDA</div>
<div><div>Equity</div><div id=eq>${X.tv.equity.toLocaleString("en-US", { minimumFractionDigits: 2 })}</div></div>
<button id=trade>Trade</button>
<div id=panel class=hide><div role=button data-name=side-control-sell id=sb>${X.tv.price.toFixed(2)} Sell</div> <div role=button data-name=side-control-buy id=bb>${(X.tv.price + 0.5).toFixed(2)} Buy</div>
<div><span class=t id=mk>Market</span> <span class=t>Limit</span></div><input inputmode=decimal aria-label="% balance" id=pct>
<div><input type=checkbox role=switch id=s1> Take profit <input inputmode=decimal id=tp></div><div><input type=checkbox role=switch id=s2> Stop loss <input inputmode=decimal id=sl></div>
<button data-name=place-and-modify-button id=go>Buy 0 NAS100USD</button></div>
<div style="position:absolute;top:700px"><span class=t id=tp_tab>Positions</span> <span class=t id=pe_tab>Pine Editor</span>
<table><tbody id=rows></tbody></table>
<div id=pine class=hide><textarea class=inputarea id=code></textarea><button id=save>Save</button> <button id=add>Add to chart</button><div class=pine-console id=con></div></div></div>
<script>
const $=(i)=>document.getElementById(i);let side='long';const P=${X.tv.price};
window.TradingViewApi={activeChart:()=>({symbol:()=>'OANDA:NAS100USD',createMultipointShape:async()=>'box1'})};
window.monaco={editor:{getModels:()=>[{setValue:(v)=>{$('code').value=v}}]}};
$('trade').onclick=()=>$('panel').classList.remove('hide');
$('sb').onclick=()=>{side='short';upd()};$('bb').onclick=()=>{side='long';upd()};
const units=()=>{const p=parseFloat($('pct').value)||0;return Math.round(p*${X.tv.equity}/100/P*1e4)/1e4};
function upd(){$('go').textContent=(side==='long'?'Buy ':'Sell ')+units()+' NAS100USD MKT'}
$('pct').addEventListener('input',upd);
$('go').onclick=async()=>{await fetch('/tv/order',{method:'POST',body:JSON.stringify({side,units:units(),tp:$('s1').checked?$('tp').value:null,sl:$('s2').checked?$('sl').value:null})});rows()};
$('tp_tab').onclick=()=>{$('pine').classList.add('hide');rows()};$('pe_tab').onclick=()=>$('pine').classList.remove('hide');
$('save').onclick=()=>{const d=document.createElement('div');d.setAttribute('role','dialog');d.innerHTML='<div>Save script</div><div>Script name</div><input id=nm><button>Save</button>';document.body.appendChild(d);
 d.querySelector('button').onclick=async()=>{await fetch('/tv/pine',{method:'POST',body:JSON.stringify({name:d.querySelector('input').value,src:$('code').value})});d.remove()}};
$('add').onclick=async()=>{const r=await (await fetch('/tv/add',{method:'POST'})).json();if(r.error){$('con').innerHTML='<div>'+r.error+'</div>'}else{$('con').innerHTML='';$('legend').textContent+=' · X Scalper'}};
document.addEventListener('keydown',(e)=>{if(e.ctrlKey&&e.key==='s'){e.preventDefault();fetch('/tv/layout',{method:'POST'})}});
async function rows(){const s=await (await fetch('/tv/state')).json();$('rows').innerHTML=s.pos.map(p=>'<tr><td>OANDA:NAS100USD</td><td>'+(p.side==='long'?'Long':'Short')+'</td><td>'+p.units+'</td><td>'+p.px.toLocaleString('en-US',{minimumFractionDigits:2})+'</td><td>'+p.tp+'</td><td>'+p.sl+'</td><td><button>Close</button></td></tr>').join('');
 for(const b of $('rows').querySelectorAll('button'))b.onclick=async()=>{await fetch('/tv/close',{method:'POST'});rows()};$('legend').textContent='NAS100USD · 5 · OANDA'+(s.onChart?' · X Scalper':'')}
rows();setInterval(rows,1000);
</script></body></html>`;

export function serve(X, kind) {
  const body = (q) => new Promise((z) => { let d = ""; q.on("data", (c) => (d += c)); q.on("end", () => { try { z(JSON.parse(d || "{}")); } catch { z({}); } }); });
  const srv = http.createServer(async (q, r) => {
    const u = new URL(q.url, "http://x"), J = (o) => { r.setHeader("content-type", "application/json"); r.end(JSON.stringify(o)); }, H = (h) => { r.setHeader("content-type", "text/html"); r.end(h); };
    if (u.pathname === "/info") return J(X.info(await body(q)));
    if (u.pathname === "/sim/order") return J(X.order(await body(q)));
    if (u.pathname === "/sim/cancel") { const o = X.orders.find((x) => x.oid === +u.searchParams.get("oid")); if (o && o.state === "open") { o.state = "canceled"; for (const c of o.children || []) if (c.state === "waiting") c.state = "canceled"; } return J({ ok: !!o }); }
    if (u.pathname === "/sim/close") { X.close(u.searchParams.get("coin")); return J({ ok: true }); }
    if (u.pathname === "/sim/probe") { if (u.searchParams.get("trusted") === "true") X.trusted++; X.probes = (X.probes || 0) + 1; return J({ ok: true }); }
    if (u.pathname === "/sim/state") return J({ book: X.bookDead ? null : X.book[u.searchParams.get("coin")] || null, equity: X.equity, pos: X.pos, orders: X.orders.filter((o) => o.state === "open").map((o) => ({ coin: o.coin, oid: o.oid, limitPx: String(o.px), orderType: o.trigger ? (o.kind === "tp" ? "Take Profit Market" : "Stop Market") : "Limit" })) });
    if (u.pathname.startsWith("/trade/")) return H(HL_PAGE(u.pathname.split("/")[2] || "BTC"));
    if (u.pathname.startsWith("/chart/")) return H(TV_PAGE(X));
    if (u.pathname === "/tv/state") return J({ pos: X.tv.pos, onChart: X.tv.onChart });
    if (u.pathname === "/tv/order") { const b = await body(q); X.tv.pos.push({ side: b.side, units: b.units, px: X.tv.price, tp: b.tp, sl: b.sl }); X.log.push(["tv order", b]); return J({ ok: true }); }
    if (u.pathname === "/tv/close") { X.tv.pos = []; X.log.push(["tv close"]); return J({ ok: true }); }
    if (u.pathname === "/tv/pine") { X.tv.pine = await body(q); return J({ ok: true }); }
    if (u.pathname === "/tv/add") { if (X.tv.pineError) return J({ error: "line 23: Undeclared identifier 'k_est'" }); if (!X.tv.pine) return J({ error: "Script is not saved" }); X.tv.onChart = true; return J({ ok: true }); }
    if (u.pathname === "/tv/layout") { X.tv.layoutSaved = true; return J({ ok: true }); }
    if (u.pathname === "/derivatives/api/v3/instruments") return J({ instruments: [ // the shape read live on 24 Nov: perpetual = flexible_futures without lastTradingTime, base/quote named
      { symbol: "PF_XBTUSD", type: "flexible_futures", base: "BTC", quote: "USD", pair: "BTC:USD", tradeable: true, contractValueTradePrecision: 4, tickSize: 1, contractSize: 1, marginLevels: [{ initialMargin: 0.02 }], feeScheduleUid: "f1" },
      { symbol: "FF_XBTUSD_261225", type: "flexible_futures", base: "BTC", quote: "USD", tradeable: true, lastTradingTime: "2026-12-25T16:00:00Z", contractValueTradePrecision: 4, tickSize: 1, contractSize: 1, marginLevels: [{ initialMargin: 0.02 }], feeScheduleUid: "f1" },
      { symbol: "PF_ETHUSD", type: "flexible_futures", base: "ETH", quote: "USD", pair: "ETH:USD", tradeable: true, contractValueTradePrecision: 3, tickSize: 0.1, contractSize: 1, marginLevels: [{ initialMargin: 0.02 }], feeScheduleUid: "f1" }] });
    if (u.pathname === "/derivatives/api/v3/feeschedules") return J({ feeSchedules: [{ uid: "f1", name: "Prop tier", tiers: [{ usdVolume: 0, makerFee: 0.02, takerFee: 0.05 }] }] });
    if (u.pathname.startsWith("/derivatives/api/v3/tickers/")) return J({ ticker: { symbol: u.pathname.split("/").pop(), pair: "XBT:USD", markPrice: X.kraken?.mark ?? 60620.4, bid: X.kraken?.bid ?? 60620, ask: X.kraken?.ask ?? 60621 } });
    if (u.pathname.startsWith("/v8/finance/chart/")) { const B = X.nq; return J({ chart: { result: [{ timestamp: B.map((b) => b[0] / 1000), indicators: { quote: [{ open: B.map((b) => b[1]), high: B.map((b) => b[2]), low: B.map((b) => b[3]), close: B.map((b) => b[4]), volume: B.map((b) => b[5]) }] } }] } }); }
    if (u.pathname.startsWith("/youtube")) return H(`<title>youtube</title><h1>YouTube (stand-in)</h1><video></video>`);
    r.statusCode = 404; r.end("stand-in: " + u.pathname);
  }).listen(0, "127.0.0.1");
  return new Promise((z) => srv.once("listening", () => z({ srv, port: srv.address().port })));
}
