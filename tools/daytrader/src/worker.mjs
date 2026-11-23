const SCREEN_HTML = `<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>PnL screen</title>
<style>:root{--bg:#07070c;--card:#12121c;--txt:#f4f3ff;--dim:#8c89b8;--up:#2ee07a;--dn:#ff4d5e;--gold:#ffc94a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:600 2vw/1.2 -apple-system,BlinkMacSystemFont,"SF Pro Display",Inter,sans-serif;height:100vh;display:grid;grid-template-rows:auto 1fr auto}
header{display:flex;justify-content:space-between;align-items:baseline;padding:1.2vw 2vw;color:var(--dim)}header b{color:var(--txt);font-size:2.4vw;letter-spacing:.04em}
main{display:grid;grid-template-columns:1fr 1fr;gap:1.6vw;padding:0 2vw}
.card{background:var(--card);border-radius:1.6vw;padding:2vw;display:flex;flex-direction:column;gap:1vw;border:1px solid #23233a}
.name{font-size:1.6vw;color:var(--dim);text-transform:uppercase;letter-spacing:.12em}
.big{font-size:7vw;font-weight:800;letter-spacing:-.03em;line-height:1}
.row{display:flex;justify-content:space-between;font-size:1.9vw}.row span{color:var(--dim)}
.up{color:var(--up)}.dn{color:var(--dn)}.gold{color:var(--gold)}
.bar{height:1.2vw;border-radius:1vw;background:#23233a;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--dn),var(--gold),var(--up))}
.pos{font-size:1.5vw;color:var(--txt);min-height:2vw}footer{padding:1vw 2vw;color:var(--dim);font-size:1.2vw;text-align:right}
@media (max-width:800px){body{font-size:4vw}main{grid-template-columns:1fr}.big{font-size:14vw}.row{font-size:4vw}.name{font-size:3.4vw}}</style></head><body>
<header><b>SUPERCOMPUTER · PnL</b><span id=clock></span></header>
<main>
<section class=card><div class=name>TradingView · paper</div><div class=big id=tvPnl>—</div><div class=row><span>today</span><b id=tvToday>—</b></div>
<div class=row><span>equity</span><b id=tvEq>—</b></div><div class=row><span>open now</span><b id=tvUn>—</b></div><div class=pos id=tvPos></div></section>
<section class=card><div class=name>Kraken · prop eval</div><div class=big id=krEq>—</div><div class=row><span>to the $5,600 goal</span><b id=krGoal>—</b></div>
<div class=bar><i id=krBar style="width:0"></i></div><div class=row><span>room above $4,850</span><b id=krRoom>—</b></div><div class=pos id=krPos></div></section>
</main><footer id=foot>waiting for the first read…</footer>
<script>
const $=(i)=>document.getElementById(i), f=(n,d=2)=>(n<0?"−":"")+"$"+Math.abs(n).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d}), cls=(e,n)=>{e.className=n>0?"up":n<0?"dn":""};
function tick(){ $("clock").textContent=new Date().toLocaleTimeString("en-GB",{timeZone:"Europe/Athens",hour:"2-digit",minute:"2-digit",second:"2-digit"})+" Athens"; }
async function load(){ try{ const j=await (await fetch("/pnl",{cache:"no-store"})).json(); const t=j.tv||{}, k=j.kraken||{};
 if(t.equity!=null){ const total=t.equity-100000; $("tvPnl").textContent=f(total,0); $("tvPnl").className="big "+(total>=0?"up":"dn");
  $("tvEq").textContent=f(t.equity); $("tvUn").textContent=f(t.unrealized||0); cls($("tvUn"),t.unrealized||0);
  const today=t.realized!=null&&j.tvDayStart!=null?(t.realized-j.tvDayStart)+(t.unrealized||0):null; $("tvToday").textContent=today==null?"—":f(today); if(today!=null)cls($("tvToday"),today);
  $("tvPos").textContent=(t.positions||[]).join("  ·  ")||"no open position"; }
 if(k.equity!=null){ $("krEq").textContent=f(k.equity); $("krEq").className="big "+(k.equity>=5000?"up":"gold");
  $("krGoal").textContent=f(5600-k.equity); const pct=Math.max(0,Math.min(100,(k.equity-4850)/(5600-4850)*100)); $("krBar").style.width=pct+"%";
  $("krRoom").textContent=f(k.equity-4850); cls($("krRoom"),k.equity-4850-50); $("krPos").textContent=(k.positions||[]).join("  ·  ")||"no open position"; }
 $("foot").textContent="updated "+Math.round((Date.now()-(j.at||0))/1000)+" s ago · read live from your tabs";
 }catch(e){ $("foot").textContent="no data yet"; } }
tick(); setInterval(tick,1000); load(); setInterval(load,5000);
</script></body></html>`;
import { tick, fresh, todayBars, WATCH, RULES } from "./engine.mjs";
import PAGE from "./page.html";
import FIVEPAGE from "./five.html";
import { fiveTick, freshFive } from "./five.mjs";
import { kalshiTick, freshK } from "./kalshi.mjs";
import { polyTick, freshP } from "./poly.mjs";
import { topAccounts, positionsOf, flowsBetween, aggregate, BATCH, houseAction, houseEvents } from "./big.mjs";

const COINS = { BTC: "BTC-USD", ETH: "ETH-USD", SOL: "SOL-USD" };
async function candles(coin){ const r=await fetch(`https://api.exchange.coinbase.com/products/${COINS[coin]}/candles?granularity=60`,{headers:{"user-agent":"daytrader"}}); if(!r.ok) throw new Error("coinbase "+r.status); return (await r.json()).map(([t,l,h,o,c])=>({t,o,c,h,l})).sort((a,b)=>a.t-b.t); }
async function ticker(coin){ const r=await fetch(`https://api.exchange.coinbase.com/products/${COINS[coin]}/ticker`,{headers:{"user-agent":"daytrader"}}); const j=await r.json(); return +j.price; }
async function runPoly(env){
  const all=(await env.KV.get("poly","json"))||{}; const now=Math.floor(Date.now()/1000); const start=Math.floor(now/300)*300;
  const getJSON=u=>fetch(u,{headers:{"user-agent":"daytrader"}}).then(r=>r.json());
  await Promise.all(Object.keys(COINS).map(async k=>{ const s=all[k]||freshP(); try{
    const [cs,px]=await Promise.all([candles(k),ticker(k)]); const c=cs.slice(-61);
    const rets=c.slice(1).map((x,i)=>Math.log(x.c/c[i].c)); const vol=Math.sqrt(rets.reduce((a,r)=>a+r*r,0)/Math.max(1,rets.length));
    if(s.openFor!==start){ const oc=cs.find(x=>x.t===start); const pc=cs.find(x=>x.t===start-60); if(oc){ s.openFor=start; s.openPx=oc.o; } else if(pc){ s.openFor=start; s.openPx=pc.c; } else if(now-start<20){ s.openFor=start; s.openPx=px; } }
    const p5=c.length>5?c[c.length-6].c:px;
    const gp=(await env.KV.get("grok_pick","json"))||{}; const grok=(gp.at&&now-gp.at<300)?gp[k]:null; s.grok=grok; await polyTick(k,s,{grok,getJSON,price:px,openPrice:s.openFor===start?s.openPx:null,vol1m:vol,move5:(px-p5)/p5,nowSec:now}); s.px=px; s.err=null; }catch(e){ s.err=String(e.message||e); } s.last=now; all[k]=s; }));
  await env.KV.put("poly",JSON.stringify(all)); return all; }
async function runKalshi(env){
  const all=(await env.KV.get("kalshi","json"))||{}; const now=Math.floor(Date.now()/1000);
  const getJSON=u=>fetch(u,{headers:{"user-agent":"daytrader"}}).then(r=>r.json());
  await Promise.all(Object.keys(COINS).map(async k=>{ const s=all[k]||freshK(); try{
    const [cs,px]=await Promise.all([candles(k),ticker(k)]); const c=cs.slice(-61);
    const rets=c.slice(1).map((x,i)=>Math.log(x.c/c[i].c)); const vol=Math.sqrt(rets.reduce((a,r)=>a+r*r,0)/Math.max(1,rets.length));
    const p5=c.length>5?c[c.length-6].c:px; await kalshiTick(k,s,{getJSON,price:px,vol1m:vol,move5:(px-p5)/p5,nowSec:now}); s.px=px; s.err=null; }catch(e){ s.err=String(e.message||e); } s.last=now; all[k]=s; }));
  await env.KV.put("kalshi",JSON.stringify(all)); return all; }
// Insider watch (Alex 2026-11-22: "watch him always on long positions"). The list is read live from the office's published
// proof file (rule 36). Every minute: each Hyperliquid wallet's account value and positions; a change of $5M+ or a dead
// wallet coming back to life is recorded as an event. Information only, never an entry.
const INSIDERS_URL = "https://supercomputer-office.gardenbuddystore.workers.dev/supercomputer/engine/proof/insider-wallets.json";
async function hlInfo(body){ const r=await fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)}); if(!r.ok) throw new Error("hl "+r.status); return r.json(); }
async function runInsiders(env){
  let list=(await env.KV.get("ins_list","json"))||null;
  if(!list||Date.now()-list.at>3600e3){ try{ const j=await (await fetch(INSIDERS_URL)).json(); list={at:Date.now(),w:(j.wallets||[]).filter(w=>w.address&&w.chain==="hyperliquid").map(w=>({a:w.address,label:String(w.label||"").slice(0,80)}))}; await env.KV.put("ins_list",JSON.stringify(list)); }catch(e){ if(!list) return; } }
  const last=(await env.KV.get("ins_last","json"))||{}, events=(await env.KV.get("ins_events","json"))||[];
  // Alex: "he changed wallet ... scan the market for those people". Any Hyperliquid wallet the 24/7 watcher saw fill $1M+
  // is checked once; if it holds $25M+ it joins the watch as "new big", with how fresh the wallet is.
  const big=(await env.KV.get("ins_big","json"))||[]; let after=+(await env.KV.get("ins_after"))||0;
  try{
    const ev=await (await fetch(`https://supercomputer-watcher.gardenbuddystore.workers.dev/events?source=hyperliquid&after=${after}&limit=200`)).json();
    const seen=new Set([...list.w.map(w=>w.a),...big.map(w=>w.a)]); const cand=[];
    for(const e of ev.events||[]){ after=Math.max(after,+e.id||0); if(e.sizeUsd>=1e6&&e.wallet&&!seen.has(e.wallet)&&!cand.includes(e.wallet)) cand.push(e.wallet); }
    await env.KV.put("ins_after",String(after));
    for(const a of cand.slice(0,8)){ try{
      const c=await hlInfo({type:"clearinghouseState",user:a}); const ps=(c.assetPositions||[]).map(p=>p.position).filter(q=>+q.positionValue>0);
      const tot=ps.reduce((t,q)=>t+(+q.positionValue),0); if(tot<25e6) continue;
      let fresh=""; try{ const l=await hlInfo({type:"userNonFundingLedgerUpdates",user:a,startTime:Date.now()-30*86400e3}); const dep=l.find(x=>x.delta&&x.delta.type==="deposit"); if(dep) fresh=` · deposit ${Math.round((Date.now()-dep.time)/86400e3)}d ago`; }catch(e){}
      const top=ps.sort((x,y)=>y.positionValue-x.positionValue).slice(0,3).map(q=>`${+q.szi>0?"LONG":"SHORT"} ${q.coin} $${(q.positionValue/1e6).toFixed(1)}M`).join(", ");
      big.unshift({a,label:`new big wallet${fresh}`,at:Date.now()}); events.unshift({at:Date.now(),a,label:"new big wallet",m:`${top} (account $${(c.marginSummary.accountValue/1e6).toFixed(1)}M${fresh})`});
    }catch(e){} }
  }catch(e){}
  await env.KV.put("ins_big",JSON.stringify(big.slice(0,25)));
  for(const w of [...list.w,...big.slice(0,25)]){ try{
    const c=await hlInfo({type:"clearinghouseState",user:w.a});
    const pos={}; for(const p of c.assetPositions||[]){ const q=p.position; pos[q.coin]={side:+q.szi>0?"long":"short",usd:Math.round(+q.positionValue)}; }
    const now={value:Math.round(+c.marginSummary.accountValue),pos}, before=last[w.a];
    if(before){
      const say=(m)=>events.unshift({at:Date.now(),a:w.a,label:w.label,m});
      if(before.value<1e6&&now.value>=1e6) say(`funded again: account $${(now.value/1e6).toFixed(1)}M`);
      for(const k of new Set([...Object.keys(before.pos),...Object.keys(now.pos)])){
        const b=before.pos[k]||{usd:0,side:null}, n=now.pos[k]||{usd:0,side:null};
        const bs=b.side==="short"?-b.usd:b.usd, ns=n.side==="short"?-n.usd:n.usd;
        if(Math.abs(ns-bs)>=5e6) say(`${k}: ${b.side?`${b.side} $${(b.usd/1e6).toFixed(1)}M`:"none"} -> ${n.side?`${n.side} $${(n.usd/1e6).toFixed(1)}M`:"closed"}`);
      }
    }
    last[w.a]=now;
  }catch(e){} }
  await env.KV.put("ins_last",JSON.stringify(last)); await env.KV.put("ins_events",JSON.stringify(events.slice(0,50)));
}
// Big money for the office RADAR room (tools/amethystus): the top 100 Hyperliquid accounts by account value (leaderboard,
// re-read every 6 h as a stream), 20 of them read per minute (each every 5 min), flows = changes of $2M+. Info only.
async function runBig(env){
  let lb=await env.KV.get("bp_lb","json");
  if(!lb||Date.now()-lb.at>6*3600e3){ try{ const r=await fetch("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"); if(!r.ok) throw new Error("lb "+r.status); const w=await topAccounts(r.body); if(w.length){ lb={at:Date.now(),w}; await env.KV.put("bp_lb",JSON.stringify(lb)); } }catch(e){ if(!lb) return; } }
  const acc=(await env.KV.get("bp_acc","json"))||{}; let flows=(await env.KV.get("bp_flows","json"))||[];
  let i=+(await env.KV.get("bp_i"))||0; if(i>=lb.w.length) i=0;
  const batch=lb.w.slice(i,i+BATCH); await env.KV.put("bp_i",String((i+BATCH)%lb.w.length)); const now=Date.now();
  await Promise.all(batch.map(async x=>{ try{ const c=await hlInfo({type:"clearinghouseState",user:x.a}); const p=positionsOf(c); const before=acc[x.a]; if(before) flows=flowsBetween(x.a,before.p,p,now).concat(flows); acc[x.a]={at:now,v:Math.round(+(c.marginSummary&&c.marginSummary.accountValue)||x.v),p}; }catch(e){} }));
  const keep=new Set(lb.w.map(x=>x.a)); for(const a of Object.keys(acc)) if(!keep.has(a)) delete acc[a];
  flows=flows.sort((a,b)=>b.at-a.at).slice(0,60);
  await env.KV.put("bp_acc",JSON.stringify(acc)); await env.KV.put("bp_flows",JSON.stringify(flows));
  await env.KV.put("bp_out",JSON.stringify(aggregate(acc,flows,{at:now,leaderboardAt:lb.at,accounts:lb.w.length})));
}
// Named wallets (Alex 2026-11-22: "name him Ninja … show me when they enter, like dev buy / dev sell"). Every minute
// each named wallet's new Hyperliquid fills become signals with exact side, size and price; the widget and the office read
// GET /signals?after=<ms>. Names live in KV "sig_named" (editable), Ninja is the default.
const NAMED_DEFAULT = [{ a: "0x1f250df59a777d61cb8bd043c12970f3afe4f925", name: "Ninja" }];
// Tiers (Alex: "give the others names like Tier A, Tier B, Tier C, depending on how good they are, Tier S"): the top 40
// leaderboard accounts by value are graded every 6 h on their own all-time Hyperliquid PnL (info "portfolio"), 10 per
// minute. S >= $100M, A >= $25M, B >= $5M, C > $0; losers are not named. The 15 best join Ninja in "sig_named".
function tierOf(pnl){ return pnl>=100e6?"S":pnl>=25e6?"A":pnl>=5e6?"B":pnl>0?"C":null; }
function namedFrom(graded, ninja=NAMED_DEFAULT, n=15){
  const out=[...ninja], seen=new Set(ninja.map(x=>x.a)), count={};
  for(const g of [...graded].filter(g=>tierOf(g.pnl)&&!seen.has(g.a)).sort((x,y)=>y.pnl-x.pnl).slice(0,n)){ const t=tierOf(g.pnl); count[t]=(count[t]||0)+1; out.push({a:g.a,name:`Tier ${t} #${count[t]}`,tier:t,pnl:Math.round(g.pnl),month:Math.round(g.month||0)}); }
  return out;
}
async function runTiers(env){
  const lb=await env.KV.get("bp_lb","json"); if(!lb||!lb.w) return;
  let st=(await env.KV.get("tier_state","json"))||{at:0,todo:[],graded:[]};
  if(!st.todo.length&&Date.now()-st.at<6*3600e3) return;
  if(!st.todo.length){ st={at:0,todo:lb.w.slice(0,40).map(x=>x.a),graded:[]}; }
  for(const a of st.todo.splice(0,10)){ try{ const pf=Object.fromEntries(await hlInfo({type:"portfolio",user:a})); const last=(k)=>{ const h=pf[k]&&pf[k].pnlHistory; return h&&h.length?+h[h.length-1][1]:0; }; st.graded.push({a,pnl:last("allTime"),month:last("month")}); }catch(e){} }
  if(!st.todo.length){ st.at=Date.now(); await env.KV.put("sig_named",JSON.stringify(namedFrom(st.graded))); }
  await env.KV.put("tier_state",JSON.stringify(st));
}
async function runSignals(env){
  const named=(await env.KV.get("sig_named","json"))||NAMED_DEFAULT; const since=(await env.KV.get("sig_since","json"))||{}; const sig=(await env.KV.get("signals","json"))||[];
  for(const w of named){ try{
    const from=since[w.a]||Date.now()-5*60e3;
    const fills=(await hlInfo({type:"userFillsByTime",user:w.a,startTime:from+1,aggregateByTime:true}))||[];
    if(!fills.length) continue;
    const groups={}; for(const f of fills){ const k=`${f.coin}|${f.dir}`; const g=(groups[k]||={coin:f.coin,dir:f.dir,sz:0,n:0,t:0,pnl:0}); g.sz+=+f.sz; g.n+=(+f.sz)*(+f.px); g.t=Math.max(g.t,f.time); g.pnl+=+(f.closedPnl||0); }
    let pos=null; try{ const c=await hlInfo({type:"clearinghouseState",user:w.a}); pos=(c.assetPositions||[]).map(p=>p.position).map(q=>({coin:q.coin,side:+q.szi>0?"long":"short",sz:Math.abs(+q.szi),entry:+q.entryPx,liq:q.liquidationPx?+q.liquidationPx:null,usd:Math.round(+q.positionValue)})); }catch(e){}
    // only perps (spot pairs are "@123") and only moves that matter: Ninja $100K+, tier wallets $500K+
    const minUsd=w.name==="Ninja"?1e5:5e5;
    for(const g of Object.values(groups)){ if(String(g.coin).startsWith("@")||g.n<minUsd) continue; const px=g.n/g.sz; const p=pos&&pos.find(x=>x.coin===g.coin);
      sig.unshift({at:g.t,name:w.name,a:w.a,coin:g.coin,dir:g.dir,sz:+g.sz.toFixed(4),px:Math.round(px*100)/100,usd:Math.round(g.n),pnl:Math.round(g.pnl),now:p||null}); }
    since[w.a]=Math.max(...fills.map(f=>f.time));
  }catch(e){} }
  sig.sort((x,y)=>y.at-x.at);
  await env.KV.put("sig_since",JSON.stringify(since)); await env.KV.put("signals",JSON.stringify(sig.slice(0,100)));
}
async function runFive(env){
  const all=(await env.KV.get("five3","json"))||{}; const now=Math.floor(Date.now()/1000);
  await Promise.all(Object.keys(COINS).map(async k=>{ const s=all[k]||freshFive(); try{ const [cs,px]=await Promise.all([candles(k),ticker(k)]); const c=cs.filter(x=>x.t+60<=now).slice(-70); const live=Math.floor(now/60)*60; if(px>0&&(!c.length||c.at(-1).t<live)) c.push({t:live,o:c.at(-1)?.c??px,c:px,h:px,l:px}); fiveTick(s,c,now); s.err=null; }catch(e){ s.err=String(e.message||e); } all[k]=s; }));
  await env.KV.put("five3",JSON.stringify(all)); return all; }

// The learner (Alex 2026-11-22: "keep learning, never stop, your machine should always run; find a way to save credits").
// Runs in the cron, no Claude involved: every whale open burst >= $1M becomes a forward test (same side, entered at the
// live price when seen), and every 2 hours a random-side test and a trend-side test start as the bar to beat. Each test
// runs three stop/target pairs to the end on real 5m candles with taker fees both ways. GET /learn is the scoreboard.
const LEARN_VARS = [[0.01, 0.02], [0.02, 0.04], [0.03, 0.06]], LEARN_COST = 0.0011, LEARN_COINS = ["BTC", "ETH", "SOL", "XRP"];
async function runLearn(env) {
  const lk = +(await env.KV.get("learn_lock")) || 0; if (Date.now() - lk < 60e3) return (await env.KV.get("learn", "json")) || { open: [], done: [] }; await env.KV.put("learn_lock", String(Date.now()));
  const L = (await env.KV.get("learn", "json")) || { since: Date.now(), lastBase: 0, open: [], done: [] }, now = Date.now();
  const mids = await hlInfo({ type: "allMids" }); const add = (src, coin, side, note) => { const e = +mids[coin]; if (e) L.open.push({ src, coin, side, at: now, e, note, v: LEARN_VARS.map(([sp, tp]) => ({ sp, tp })) }); };
  const sig = (await env.KV.get("signals", "json")) || []; L.seen ||= []; // tracked by key, not by time: late fills are not skipped
  for (const g of sig.filter((x) => x.at > L.since - 3600e3 && /^Open (Long|Short)$/.test(x.dir) && x.usd >= 1e6 && !String(x.coin).startsWith("@")).reverse()) {
    const key = `${g.a}|${g.coin}|${g.dir}|${g.at}`; if (L.seen.includes(key)) continue; L.seen.push(key);
    add(g.name, g.coin, /Long/.test(g.dir) ? "long" : "short", `${g.name} ${g.dir} $${(g.usd / 1e6).toFixed(1)}M @${g.px}`); }
  L.seen = L.seen.slice(-400);
  if (now - L.lastBase > 2 * 3600e3) { L.lastBase = now;
    const coin = LEARN_COINS[Math.floor(Math.random() * LEARN_COINS.length)]; add("random", coin, Math.random() < 0.5 ? "long" : "short", "random side");
    const d = await hlInfo({ type: "candleSnapshot", req: { coin, interval: "1d", startTime: now - 8 * 864e5, endTime: now } }).catch(() => []);
    if (d && d.length > 6) add("trend 7d", coin, +d[d.length - 1].c < +d[d.length - 8 > 0 ? d.length - 8 : 0].c ? "short" : "long", "side of the 7-day move"); }
  // Alex's ideas, trained forever (22 Nov 2026): "the top shows a long red candle" (short) and the sweep of the lows that
  // snaps back (long), checked on every new closed 5m candle of BTC, ETH and SOL
  L.lastIdea ||= {};
  for (const coin of ["BTC", "ETH", "SOL"]) { try {
    const c = (await hlInfo({ type: "candleSnapshot", req: { coin, interval: "5m", startTime: now - 3 * 3600e3, endTime: now } })) || [];
    const C = c.filter((x) => x.T < now).map((x) => ({ t: x.t, o: +x.o, h: +x.h, l: +x.l, c: +x.c })); if (C.length < 30) continue;
    const k = C[C.length - 1]; if (L.lastIdea[coin] === k.t) continue; L.lastIdea[coin] = k.t;
    const prev = C.slice(-13, -1), avg = prev.reduce((t, x) => t + Math.abs(x.c - x.o), 0) / prev.length, top = Math.max(...C.slice(-13).map((x) => x.h));
    if (k.c < k.o && k.o - k.c >= 2.5 * avg && k.c - k.l <= (k.h - k.l) / 3 && k.h >= top - top * 0.0007) add("top-candle", coin, "short", "long red 5m candle at the 1h high");
    const low = Math.min(...C.slice(-25, -1).map((x) => x.l));
    if (k.l < low && k.c > low) add("sweep-long", coin, "long", "5m swept the 2h low and closed back above");
  } catch {} }
  const byCoin = {}; for (const t of L.open) (byCoin[t.coin] ||= []).push(t);
  for (const [coin, list] of Object.entries(byCoin)) {
    const from = Math.min(...list.map((t) => t.chk || t.at));
    const c = (await hlInfo({ type: "candleSnapshot", req: { coin, interval: "5m", startTime: from, endTime: now } }).catch(() => [])) || [];
    for (const t of list) { const s = t.side === "long" ? 1 : -1;
      for (const v of t.v) { if (v.r !== undefined) continue; const stop = t.e * (1 - s * v.sp), tgt = t.e * (1 + s * v.tp);
        for (const k of c) { if (t.chk ? k.t + 3e5 <= t.chk : k.t < t.at) continue; // never score on prices from before the entry const h = +k.h, l = +k.l;
          if ((s === 1 && l <= stop) || (s === -1 && h >= stop)) { v.r = +(-1 - LEARN_COST / v.sp).toFixed(3); v.end = k.t; break; }
          if ((s === 1 && h >= tgt) || (s === -1 && l <= tgt)) { v.r = +(v.tp / v.sp - LEARN_COST / v.sp).toFixed(3); v.end = k.t; break; } }
        if (v.r === undefined && c.length && now - t.at > 7 * 864e5) { const last = [...c].reverse().find((k) => k.t <= t.at + 7 * 864e5) || c[c.length - 1], m = +last.c;
          if (Number.isFinite(m)) { const lo = -1 - LEARN_COST / v.sp, hi = v.tp / v.sp - LEARN_COST / v.sp; v.r = +Math.min(hi, Math.max(lo, (s * (m - t.e) / t.e) / v.sp - LEARN_COST / v.sp)).toFixed(3); v.end = now; v.expired = true; } } }
      t.chk = c.length ? c[c.length - 1].t : t.chk; }
  }
  L.done = [...L.open.filter((t) => t.v.every((v) => v.r !== undefined)), ...L.done].slice(0, 400); L.open = L.open.filter((t) => t.v.some((v) => v.r === undefined)).slice(-800);
  await env.KV.put("learn", JSON.stringify(L)); return L;
}
// The price machine (Alex, 23 Nov 2026: "predict the price, and as the Bitcoin days flow, you will see if your formula is correct,
// and you're gonna keep correcting the formula … but we need a good call to enter. I don't want to lose money.")
// Every hour, for BTC/ETH/SOL: a probability that price is higher in 4 hours, from trend, momentum, place in the 24h range, whale
// flow and the hour. 4 hours later it checks itself and corrects its weights (online logistic regression). It only calls GOOD when it
// is confident AND its own recent confident calls have been right at least 60% of the time over 50+ checks. First run learns 60 days back.
const PRED_COINS = ["BTC", "ETH", "SOL"], PRED_H = 4, PRED_LR = 0.03;
function predFeat(C, i, whale) { // C: 1h candles [t,o,h,l,c]; i: index of the last closed candle
  const c = C[i][4], r = (k) => (c / C[i - k][4] - 1) * 100, day = C.slice(i - 23, i + 1), hi = Math.max(...day.map((x) => x[2])), lo = Math.min(...day.map((x) => x[3]));
  const hr = new Date(C[i][0] + 3600e3).getUTCHours(), cl = (x) => Math.max(-3, Math.min(3, x));
  return [1, cl(r(1)), cl(r(4) / 2), cl(r(24) / 4), hi > lo ? ((c - lo) / (hi - lo)) * 2 - 1 : 0, cl(whale), Math.sin((hr / 24) * 2 * Math.PI), Math.cos((hr / 24) * 2 * Math.PI)];
}
const sigm = (z) => 1 / (1 + Math.exp(-z)), dot = (w, x) => w.reduce((t, v, k) => t + v * x[k], 0);
function predUpdate(m, x, y) { const p = sigm(dot(m.w, x)); for (let k = 0; k < m.w.length; k++) m.w[k] += PRED_LR * (y - p) * x[k]; }
function predStats(log) {
  const n = log.length, acc = (a) => (a.length ? a.filter((q) => (q.p > 0.5) === !!q.y).length / a.length : null), conf = log.filter((q) => Math.abs(q.p - 0.5) >= 0.12);
  const c100 = conf.slice(0, 100), edge = c100.length ? c100.reduce((t, q) => t + (q.p > 0.5 ? 1 : -1) * q.move, 0) / c100.length - 0.1 : null;
  return { checked: n, hit: acc(log), confident: conf.length, confidentHit: acc(c100), edgePctAfterFees: edge === null ? null : +edge.toFixed(3), trendHit: n ? log.filter((q) => q.tr === q.y).length / n : null };
}
async function runPredict(env) {
  const P = (await env.KV.get("predict", "json")) || { m: {}, pend: [], log: {}, calls: [] }, now = Date.now();
  const hourKey = Math.floor(now / 3600e3); if (P.hour === hourKey) return P; P.hour = hourKey;
  const sig = (await env.KV.get("signals", "json")) || [];
  for (const coin of PRED_COINS) { try {
    const C = ((await hlInfo({ type: "candleSnapshot", req: { coin, interval: "1h", startTime: now - 62 * 86400e3, endTime: now } })) || []).filter((x) => x.T < now).map((x) => [x.t, +x.o, +x.h, +x.l, +x.c]);
    if (C.length < 60) continue; const last = C.length - 1;
    const m = (P.m[coin] ||= { w: [0, 0, 0, 0, 0, 0, 0, 0], trained: 0 }); const log = (P.log[coin] ||= []);
    if (!m.trained) { // walk forward over the history: predict first, then learn, so the record it starts with is honest
      for (let i = 30; i + PRED_H <= last; i++) { const x = predFeat(C, i, 0), p = sigm(dot(m.w, x)), y = C[i + PRED_H][4] > C[i][4] ? 1 : 0;
        if (i > 200) log.unshift({ at: C[i][0] + 3600e3, p: +p.toFixed(3), y, tr: x[3] > 0 ? 1 : 0, move: +((C[i + PRED_H][4] / C[i][4] - 1) * 100).toFixed(2), bt: 1 }); predUpdate(m, x, y); }
      m.trained = last; }
    // grade the predictions whose 4 hours are over, and learn from them
    for (const q of P.pend.filter((q) => q.coin === coin && now - q.at >= PRED_H * 3600e3)) {
      const k = C.findIndex((x) => x[0] >= q.at + PRED_H * 3600e3 - 3600e3); if (k < 0) continue;
      const y = C[k][4] > q.e ? 1 : 0; predUpdate(m, q.x, y); log.unshift({ at: q.at, p: q.p, y, tr: q.x[3] > 0 ? 1 : 0, move: +((C[k][4] / q.e - 1) * 100).toFixed(2) }); q.done = 1;
    }
    log.splice(1500);
    const wh = sig.filter((s) => s.coin === coin && now - s.at < 2 * 3600e3).reduce((t, s) => t + (/Open Long|Close Short/.test(s.dir) ? 1 : -1) * s.usd, 0) / 5e6;
    const x = predFeat(C, last, wh), p = sigm(dot(m.w, x)), st = predStats(log);
    const good = Math.abs(p - 0.5) >= 0.12 && st.confident >= 50 && (st.confidentHit || 0) >= 0.6 && (st.edgePctAfterFees || 0) > 0.1;
    P.pend.push({ coin, at: C[last][0] + 3600e3, e: C[last][4], x, p });
    P.calls = [{ coin, at: now, price: C[last][4], up4h: +p.toFixed(3), side: p > 0.5 ? "long" : "short", good, whale: +wh.toFixed(2) }, ...(P.calls || []).filter((c) => c.coin !== coin)];
  } catch (e) {} }
  P.pend = P.pend.filter((q) => !q.done && now - q.at < 12 * 3600e3);
  await env.KV.put("predict", JSON.stringify(P)); return P;
}
function predictBoard(P) {
  return { calls: P.calls || [], stats: Object.fromEntries(Object.entries(P.log || {}).map(([c, l]) => [c, predStats(l)])), weights: Object.fromEntries(Object.entries(P.m || {}).map(([c, m]) => [c, m.w.map((v) => +v.toFixed(3))])),
    features: ["bias", "ret1h", "ret4h/2", "ret24h/4", "place in 24h range", "whale flow 2h ($5M units)", "hour sin", "hour cos"], recent: Object.fromEntries(Object.entries(P.log || {}).map(([c, l]) => [c, l.slice(0, 6)])) };
}
function learnBoard(L) {
  const by = {}; for (const t of L.done) { const src = /^(random|trend)/.test(t.src) ? t.src : t.src.startsWith("Ninja") ? "Ninja" : t.src.replace(/ #\d+$/, "");
    for (const v of t.v) { const k = `${src} | stop ${v.sp * 100}% / target ${v.tp * 100}%`; const b = (by[k] ||= { n: 0, win: 0, r: 0 }); b.n++; b.win += v.r > 0; b.r += v.r; } }
  const board = Object.entries(by).map(([k, b]) => ({ test: k, trades: b.n, win: Math.round((100 * b.win) / b.n) + "%", netR: +(b.r / b.n).toFixed(2) })).sort((a, b) => a.test.localeCompare(b.test));
  return { since: L.done.length ? new Date(Math.min(...L.done.map((t) => t.at))).toISOString() : null, open: L.open.length, closed: L.done.length, board, last: L.done.slice(0, 8).map((t) => ({ src: t.src, coin: t.coin, side: t.side, note: t.note, r: t.v.map((v) => v.r) })) };
}

const KEY = "state";
async function load(env) { return (await env.KV.get(KEY, "json")) || fresh(); }
const save = (env, s) => env.KV.put(KEY, JSON.stringify(s));

async function fetchBars(sym) {
  const r = await fetch(`https://query1.finance.yahoo.com/v8/finance/chart/${sym}?interval=5m&range=1d`, { headers: { "user-agent": "Mozilla/5.0" } });
  if (!r.ok) throw new Error("yahoo " + r.status);
  const bars = todayBars(await r.json());
  // drop the bar still forming (younger than 5 minutes)
  const now = Date.now() / 1000;
  return bars.filter(b => b.t + 300 <= now);
}

// Grok: model picked from the account's own /v1/models list, never hard-coded.
async function grokFor(env) {
  const key = await env.KV.get("xai_key");
  if (!key) return null;
  let model = await env.KV.get("xai_model");
  if (!model) {
    const r = await fetch("https://api.x.ai/v1/models", { headers: { authorization: `Bearer ${key}` } });
    const j = await r.json();
    const ids = (j.data || []).map(m => m.id).filter(id => /grok/i.test(id) && !/image|vision|imagine/i.test(id));
    model = ids.sort().reverse()[0];
    if (!model) throw new Error("no Grok model on this key");
    await env.KV.put("xai_model", model);
  }
  return async (t, bias) => {
    const r = await fetch("https://api.x.ai/v1/chat/completions", {
      method: "POST", headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
      body: JSON.stringify({ model, temperature: 0.2, messages: [
        { role: "system", content: "You are the risk desk on a paper day-trading account. Claude's engine found an opening-range breakout. Use what you know about today's news, earnings and X sentiment to catch a bad trade. Reply JSON only: {\"verdict\":\"TAKE\"|\"SKIP\",\"why\":\"one short sentence\"}" },
        { role: "user", content: JSON.stringify({ trade: t, marketBias: bias, time: new Date().toISOString() }) }] })
    });
    const j = await r.json();
    const txt = j.choices?.[0]?.message?.content || "";
    const m = txt.match(/\{[\s\S]*\}/);
    return m ? JSON.parse(m[0]) : { verdict: "TAKE", why: txt.slice(0, 120) };
  };
}

async function run(env) {
  const s = await load(env);
  let grok = null, grokErr = null;
  try { grok = await grokFor(env); } catch (e) { grokErr = e.message; }
  await tick(s, fetchBars, Math.floor(Date.now() / 1000), grok);
  s.grok = grok ? "on" : grokErr ? "error: " + grokErr : "off";
  await save(env, s);
  return s;
}

const json = (d, st = 200) => new Response(JSON.stringify(d), { status: st, headers: { "content-type": "application/json" } });

// Storage: one Durable Object (SQLite) shaped like KV, so no extra Cloudflare permission is needed.
export class Store {
  constructor(state) { this.st = state.storage; }
  async fetch(req) {
    const { op, key, val } = await req.json();
    if (op === "get") return new Response(JSON.stringify({ v: (await this.st.get(key)) ?? null }));
    if (op === "put") { await this.st.put(key, val); return new Response("{}"); }
    if (op === "del") { await this.st.delete(key); return new Response("{}"); }
    return new Response("{}", { status: 400 });
  }
}
// The agent line (Alex 2026-11-22: "no bugs, fix all, sharp machine"). Its own Durable Object, so every step is atomic.
// Tabs hold a WebSocket to it and commands are PUSHED the moment they arrive: a background tab answers at once (Chrome runs
// a hidden tab's timers about once a minute, so polling alone left commands to expire). Tabs without a socket still poll.
// A command goes to the newest build of its host (latest connection on a tie), once, and is dropped after its ttl (30 s).
// A running Durable Object keeps its old code after a deploy (proven 2026-11-22), so every change to this class bumps
// LINE_VER and the line lives in the object named for that version.
const LINE_VER = 6;
export class Line {
  constructor(state) { this.state = state; this.st = state.storage; try { state.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong")); } catch {} }
  async j(k, d) { const v = await this.st.get(k); return v === undefined ? d : v; }
  pick(host) { // the newest build's socket for this host, latest connection on a tie
    let best = null, bb = null;
    for (const ws of this.state.getWebSockets(host)) { if (ws.readyState !== 1) continue; const a = ws.deserializeAttachment() || {}; if (!bb || a.build > bb.build || (a.build === bb.build && a.at > bb.at)) { best = ws; bb = a; } }
    return best;
  }
  async deliver(host) { // push live queued commands down the socket; a sent command stays queued until its result
    // arrives (a socket can accept a send and be dead) and is sent again after 5 s; the tab runs each id once
    const ws = this.pick(host); if (!ws) return 0; const now = Date.now();
    const q = await this.j("q", []), keep = []; let n = 0;
    for (const c of q) { if (now - c.at >= (c.ttl || 30) * 1000) continue;
      if (c.host === host && !(c.sent > now - 5e3)) { try { ws.send(JSON.stringify(c)); c.sent = now; n++; } catch {} }
      keep.push(c); }
    await this.st.put("q", keep); if (keep.some((c) => c.sent)) await this.st.setAlarm(Date.now() + 6e3); return n;
  }
  async alarm() { const q = await this.j("q", []); for (const h of new Set(q.map((c) => c.host))) await this.deliver(h); } // resend what got no answer
  async fetch(req) {
    if (req.headers.get("Upgrade") === "websocket") {
      const u = new URL(req.url), host = u.searchParams.get("host"), build = +u.searchParams.get("build") || 0;
      if (!host) return new Response("host required", { status: 400 });
      const pair = new WebSocketPair(), [client, server] = Object.values(pair);
      this.state.acceptWebSocket(server, [host]); server.serializeAttachment({ host, build, at: Date.now() });
      await this.st.put("seen:" + host, Date.now()); await this.deliver(host);
      return new Response(null, { status: 101, webSocket: client });
    }
    const { op, host, build, val } = await req.json(), now = Date.now();
    if (op === "ver") return Response.json({ ver: LINE_VER });
    if (op === "push") { const q = await this.j("q", []); q.push(val); await this.st.put("q", q.slice(-50)); const pushed = await this.deliver(val.host); return Response.json({ ok: true, pushed: pushed > 0 }); }
    if (op === "next") {
      const mx = await this.j("max:" + host, { build: 0, at: 0 }), stale = now - mx.at > 25e3; // less than a command's ttl
      if (build < mx.build && !stale) return Response.json({ c: null, older: true });
      await this.st.put("max:" + host, { build: stale ? build : Math.max(build, mx.build), at: now }); await this.st.put("seen:" + host, now);
      const q = await this.j("q", []), live = q.filter((c) => now - c.at < (c.ttl || 30) * 1000), i = live.findIndex((c) => c.host === host && !(c.sent > now - 5e3));
      const c = i >= 0 ? live.splice(i, 1)[0] : null; if (c || live.length !== q.length) await this.st.put("q", live);
      return Response.json({ c });
    }
    if (op === "result") { await this.result(val); return Response.json({ ok: true }); }
    if (op === "results") {
      const live = {}; for (const ws of this.state.getWebSockets()) { const a = ws.deserializeAttachment() || {}; (live[a.host] = live[a.host] || []).push(a.build); }
      return Response.json({ results: await this.j("r", []), live, seen: await this.j("seen:pro.kraken.com", 0), seenTV: await this.j("seen:www.tradingview.com", 0), seenHL: await this.j("seen:app.hyperliquid.xyz", 0) });
    }
    return Response.json({ error: "unknown op " + op }, { status: 400 });
  }
  async result(val) { const r = await this.j("r", []); if (val && val.id && r.some((x) => x.id === val.id)) return; r.unshift(val); await this.st.put("r", r.slice(0, 40));
    if (val && val.id) { const q = await this.j("q", []), k = q.filter((c) => c.id !== val.id); if (k.length !== q.length) await this.st.put("q", k); } }
  async webSocketMessage(ws, msg) {
    const a = ws.deserializeAttachment() || {}; await this.st.put("seen:" + a.host, Date.now());
    let v = null; try { v = JSON.parse(msg); } catch {} if (v && v.id) await this.result({ at: Date.now(), ...v });
  }
  async webSocketClose(ws, code) { try { ws.close(code === 1005 || code === 1006 ? 1000 : code); } catch {} const a = ws.deserializeAttachment() || {}; if (a.host) await this.deliver(a.host); }
  async webSocketError() {}
}

function kv(env) {
  const stub = env.STORE.get(env.STORE.idFromName("main"));
  const call = b => stub.fetch("https://store/", { method: "POST", body: JSON.stringify(b) }).then(r => r.json());
  return {
    get: async (key, type) => { const { v } = await call({ op: "get", key }); return v == null ? null : type === "json" ? JSON.parse(v) : v; },
    put: (key, val) => call({ op: "put", key, val }),
    delete: key => call({ op: "del", key }),
  };
}
const withKV = env => (env.KV ? env : { ...env, KV: kv(env) });

export default {
  async scheduled(e, env0, ctx) { const env = withKV(env0); ctx.waitUntil((async()=>{ for(let i=0;i<6;i++){ try{ await runPoly(env); }catch(e){} if(i<5) await new Promise(r=>setTimeout(r,9000)); } })()); ctx.waitUntil(runFive(env)); ctx.waitUntil(runInsiders(env).catch(()=>{})); ctx.waitUntil(runSignals(env).catch(()=>{})); ctx.waitUntil(runTiers(env).catch(()=>{})); ctx.waitUntil(runBig(env).catch(()=>{})); if (new Date(e.scheduledTime).getUTCMinutes() % 5 === 0) ctx.waitUntil(runLearn(env).catch(()=>{})); ctx.waitUntil(runPredict(env).catch(()=>{})); if (new Date(e.scheduledTime).getUTCMinutes() % 5 === 0) ctx.waitUntil(run(env)); },
  async fetch(req, env0) {
    const env = withKV(env0);
    const u = new URL(req.url);
    if (u.pathname === "/") return new Response(PAGE, { headers: { "content-type": "text/html; charset=utf-8" } });
    if (u.pathname === "/api/state") { const s = await load(env); s.hasGrok = !!(await env.KV.get("xai_key")); s.rules = RULES; s.watch = WATCH; return json(s); }
    if (u.pathname === "/five") return new Response(FIVEPAGE, { headers: { "content-type": "text/html; charset=utf-8" } });
    if (u.pathname === "/api/five") return json((await env.KV.get("five3","json"))||{});
    if (u.pathname.startsWith("/agent/")) { const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "content-type": "application/json" };
      if (req.method === "OPTIONS") return new Response(null, { headers: cors });
      const line = env0.LINE.get(env0.LINE.idFromName("line-" + LINE_VER)), L = (b) => line.fetch("https://line/", { method: "POST", body: JSON.stringify(b) }).then((r) => r.json());
      // tabs stay connected to the line object they joined until they reload, so after an update the previous object still
      // holds live sockets: commands go there too when the new one has none for that host, and results are merged
      const prev = env0.LINE.get(env0.LINE.idFromName("line-" + (LINE_VER - 1))), P = (b) => prev.fetch("https://line/", { method: "POST", body: JSON.stringify(b) }).then((r) => r.json()).catch(() => ({}));
      const out = (d) => new Response(JSON.stringify(d), { headers: cors });
      if (u.pathname === "/agent/cmd" && req.method === "POST") { const c = { ...JSON.parse(await req.text()), id: Date.now().toString(36) + Math.random().toString(36).slice(2, 5), at: Date.now() }; c.host = c.host || "pro.kraken.com"; const r = await L({ op: "push", val: c }); if (!r.pushed) await P({ op: "push", val: c }); return out(c); }
      if (u.pathname === "/agent/next") { if (!u.searchParams.get("host")) return out(null); const { c } = await L({ op: "next", host: u.searchParams.get("host"), build: +u.searchParams.get("build") || 0 }); return out(c); }
      if (u.pathname === "/agent/result" && req.method === "POST") { await L({ op: "result", val: { at: Date.now(), ...JSON.parse(await req.text()) } }); return out({}); }
      if (u.pathname === "/agent/results") { const [a, b] = await Promise.all([L({ op: "results" }), P({ op: "results" })]); const seen = new Set(), res = [...(a.results || []), ...(b.results || [])].sort((x, y) => (y.at || 0) - (x.at || 0)).filter((x) => !x.id || (!seen.has(x.id) && seen.add(x.id)));
        const live = { ...(b.live || {}) }; for (const [h, v] of Object.entries(a.live || {})) live[h] = [...(live[h] || []), ...v];
        return out({ ...a, results: res.slice(0, 40), live, seen: Math.max(a.seen || 0, b.seen || 0), seenTV: Math.max(a.seenTV || 0, b.seenTV || 0), seenHL: Math.max(a.seenHL || 0, b.seenHL || 0) }); }
      if (u.pathname === "/agent/ver") return out(await L({ op: "ver" }));
      if (u.pathname === "/agent/ws") return line.fetch(new Request("https://line/ws" + u.search, req));
      return new Response("{}", { status: 404, headers: cors }); }
    // Armed orders for the office (Alex 2026-11-22: "set it at 62" / "lets try"). The office polls, fires once when the
    // price condition is met, and reports back. Open CORS (rule 34).
    if (u.pathname.startsWith("/office/orders")) { const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "content-type": "application/json" };
      if (req.method === "OPTIONS") return new Response(null, { headers: cors });
      const list = (await env.KV.get("office_orders", "json")) || [];
      if (u.pathname === "/office/orders" && req.method === "POST") { const o = JSON.parse(await req.text()); if (o.cancel) { const l2 = list.map(x => x.id === o.cancel ? { ...x, state: "cancelled", at2: Date.now() } : x); await env.KV.put("office_orders", JSON.stringify(l2)); return new Response(JSON.stringify(l2), { headers: cors }); }
        const o2 = { id: o.id || `o${Date.now().toString(36)}`, state: "armed", at: Date.now(), ...o }; list.unshift(o2); await env.KV.put("office_orders", JSON.stringify(list.slice(0, 20))); return new Response(JSON.stringify(o2), { headers: cors }); }
      if (u.pathname === "/office/orders/fired" && req.method === "POST") { const f = JSON.parse(await req.text()); const l2 = list.map(x => x.id === f.id && x.state === "armed" ? { ...x, state: "fired", firedAt: Date.now(), firedPrice: f.price } : x); await env.KV.put("office_orders", JSON.stringify(l2)); return new Response(JSON.stringify(l2.find(x => x.id === f.id) || {}), { headers: cors }); }
      return new Response(JSON.stringify(list), { headers: cors }); }
    if (u.pathname === "/predict") { const P = u.searchParams.get("run") ? await runPredict(env) : (await env.KV.get("predict","json")) || {}; return new Response(JSON.stringify(predictBoard(P), null, 1), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } }); }
    if (u.pathname === "/learn") { const L = u.searchParams.get("run") ? await runLearn(env) : (await env.KV.get("learn","json")) || { open: [], done: [] }; return new Response(JSON.stringify(learnBoard(L), null, 1), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } }); }
    // SYMBIOTE feed for the office (Alex, 23 Nov 2026: "upload one small crystal that is the symbiote … a purple glowing crystal
    // that comes from the ground … make your meme coin people throw calls"). memeauto.py posts every coin it sees, the filter's
    // verdict, every buy and every result; the radar room reads it. Last 60 events + running counts. No keys (rule 34).
    // BIG PnL SCREEN for the TV across the room (Alex 23 Nov: "make one big screen of my PnL … for each trading screen,
    // TradingView and Kraken"). pnlfeed.py posts what it reads off his own tabs every ~20 s; /screen shows it, huge.
    if (u.pathname === "/pnl" && req.method === "POST") {
      let b; try { b = JSON.parse(await req.text()); } catch { return new Response("bad json", { status: 400 }); }
      const P = (await env.KV.get("pnl", "json")) || {}; const day = new Date(Date.now() + 2 * 3600e3).toISOString().slice(0, 10);
      if (b.tv && b.tv.realized != null && (P.tvDay !== day || P.tvDayStart == null)) { P.tvDay = day; P.tvDayStart = b.tv.realized; }
      if (b.tv) P.tv = b.tv; if (b.kraken) P.kraken = b.kraken; P.at = Date.now();
      await env.KV.put("pnl", JSON.stringify(P)); return new Response(JSON.stringify({ ok: true }), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } });
    }
    if (u.pathname === "/pnl") return new Response(JSON.stringify((await env.KV.get("pnl", "json")) || {}), { headers: { "access-control-allow-origin": "*", "content-type": "application/json", "cache-control": "no-store" } });
    if (u.pathname === "/screen") return new Response(SCREEN_HTML, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
    if (u.pathname === "/memes" && req.method === "POST") {
      let e; try { e = JSON.parse(await req.text()); } catch { return new Response("bad json", { status: 400 }); }
      const M = (await env.KV.get("memes", "json")) || { events: [], stats: { seen: 0, refused: 0, calls: 0, buys: 0, wins: 0, losses: 0, net: 0 } };
      const k = String(e.kind || "").slice(0, 12), ev = { at: Date.now(), kind: k, sym: String(e.sym || "").slice(0, 12), text: String(e.text || "").slice(0, 80), chg: Number.isFinite(+e.chg) ? +e.chg : null };
      M.events = [ev, ...M.events].slice(0, 60);
      if (k === "seen") M.stats.seen++; if (k === "refused") M.stats.refused++; if (k === "call") M.stats.calls++; if (k === "buy") M.stats.buys++;
      if (k === "result" && ev.chg != null) { if (ev.chg > 0) M.stats.wins++; else M.stats.losses++; M.stats.net = +(M.stats.net + ev.chg).toFixed(2); }
      await env.KV.put("memes", JSON.stringify(M)); return new Response(JSON.stringify({ ok: true }), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } });
    }
    if (u.pathname === "/memes") { const M = (await env.KV.get("memes", "json")) || { events: [], stats: {} }; return new Response(JSON.stringify({ now: Date.now(), ...M }), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } }); }
    if (u.pathname === "/signals") { const after=+u.searchParams.get("after")||0; const list=((await env.KV.get("signals","json"))||[]).filter(x=>x.at>after&&!String(x.coin).startsWith("@")&&x.usd>=(x.name==="Ninja"?1e5:5e5)); return new Response(JSON.stringify({now:Date.now(),signals:list}),{headers:{"access-control-allow-origin":"*","content-type":"application/json"}}); }
    if (u.pathname === "/insiders") return new Response(JSON.stringify({ list: (await env.KV.get("ins_list","json")), now: (await env.KV.get("ins_last","json")), events: (await env.KV.get("ins_events","json"))||[] }), { headers: { "access-control-allow-origin": "*", "content-type": "application/json" } });
    if (u.pathname === "/bigpositions") return new Response((await env.KV.get("bp_out"))||JSON.stringify({at:null,longs:[],shorts:[],coins:[],wallets:[],flows:[],totals:{long:0,short:0}}), { headers: { "access-control-allow-origin": "*", "content-type": "application/json", "cache-control": "no-store" } });
    // The couple's buttons (Alex's office screen and Perla's phone link): a tiny shared queue, visual only. Open CORS (rule 34).
    if (u.pathname.startsWith("/house/")) { const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "content-type": "application/json", "cache-control": "no-store" };
      if (req.method === "OPTIONS") return new Response(null, { headers: cors });
      const list = (await env.KV.get("house_ev", "json")) || [];
      if (u.pathname === "/house/action" && req.method === "POST") { let b = {}; try { b = JSON.parse(await req.text()); } catch (e) {} const r = houseAction(list, b); if (r.error) return new Response(JSON.stringify(r), { status: 400, headers: cors }); await env.KV.put("house_ev", JSON.stringify(r.list)); return new Response(JSON.stringify({ ok: true, event: r.ev, now: Date.now() }), { headers: cors }); }
      if (u.pathname === "/house/events") return new Response(JSON.stringify(houseEvents(list, +u.searchParams.get("after") || 0)), { headers: cors });
      return new Response(JSON.stringify({ error: "not found" }), { status: 404, headers: cors }); }
    if (u.pathname === "/diag") { const cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*" };
      if (req.method === "OPTIONS") return new Response(null, { headers: cors });
      if (req.method === "POST") { const list = (await env.KV.get("diag", "json")) || []; list.unshift(JSON.parse(await req.text())); await env.KV.put("diag", JSON.stringify(list.slice(0, 10))); return new Response("{}", { headers: cors }); }
      return new Response(JSON.stringify((await env.KV.get("diag", "json")) || []), { headers: { ...cors, "content-type": "application/json" } }); }
    if (u.pathname === "/api/px") { const out={}; await Promise.all(Object.keys(COINS).map(async k=>{ try{ out[k]=await ticker(k); }catch(e){} })); return json(out); }
    if (u.pathname === "/grok/brief") { const all=(await env.KV.get("poly","json"))||{}; const now=Math.floor(Date.now()/1000); const out={time_utc:new Date().toISOString(), round_ends_in_s:300-(now%300), coins:{}};
      for (const [k,v] of Object.entries(all)) out.coins[k]={price:v.px??null,price_to_beat:v.market?.strike??null,up_ask:v.market?.yesAsk??null,down_ask:v.market?.noAsk??null,open_bet:(v.open||[]).map(b=>({side:b.side==="yes"?"up":"down",bought:b.price,bid_now:b.bid??null})),balance:v.balance,last_10:(v.bets||[]).slice(-10).map(b=>({side:b.side==="yes"?"up":"down",pnl:b.pnl}))};
      return json(out); }
    if (u.pathname === "/grok/pick") { const pick={at:Math.floor(Date.now()/1000)}; for (const k of ["BTC","ETH","SOL"]) { const v=(u.searchParams.get(k.toLowerCase())||"").toLowerCase(); if (["up","down","skip","sell"].includes(v)) pick[k]=v; } await env.KV.put("grok_pick",JSON.stringify(pick)); return json({ok:true,received:pick,note:"Bot will act on these within 10 seconds."}); }
    if (u.pathname === "/api/poly") return json((await env.KV.get("poly","json"))||{});
    if (u.pathname === "/api/poly/run" && req.method==="POST") return json(await runPoly(env));
    if (u.pathname === "/api/poly/reset" && req.method==="POST") { const all={}; for (const k of Object.keys(COINS)) all[k]=freshP(); await env.KV.put("poly",JSON.stringify(all)); return json(all); }
    if (u.pathname === "/api/poly/toggle" && req.method==="POST") { const all=(await env.KV.get("poly","json"))||{}; const on=!Object.values(all).some(s=>s.on===false); for (const k of Object.keys(COINS)) { all[k]=all[k]||freshP(); all[k].on=!on; } await env.KV.put("poly",JSON.stringify(all)); return json(all); }
    if (u.pathname === "/api/kalshi") return json((await env.KV.get("kalshi","json"))||{});
    if (u.pathname === "/api/kalshi/run" && req.method==="POST") return json(await runKalshi(env));
    if (u.pathname === "/api/kalshi/reset" && req.method==="POST") { const all={}; for (const k of Object.keys(COINS)) all[k]=freshK(); await env.KV.put("kalshi",JSON.stringify(all)); return json(all); }
    if (u.pathname === "/api/kalshi/toggle" && req.method==="POST") { const all=(await env.KV.get("kalshi","json"))||{}; const on=!Object.values(all).some(s=>s.on===false); for (const k of Object.keys(COINS)) { all[k]=all[k]||freshK(); all[k].on=!on; } await env.KV.put("kalshi",JSON.stringify(all)); return json(all); }
    if (u.pathname === "/api/live") { const out={}; await Promise.all(Object.keys(COINS).map(async k=>{ try{ const c=(await candles(k)).slice(-90); out[k]={candles:c.map(x=>[x.t,x.o,x.c]), price:await ticker(k)}; }catch(e){ out[k]={error:String(e.message||e)}; } })); return json(out); }
    if (u.pathname === "/api/five/toggle" && req.method==="POST") { const all=(await env.KV.get("five3","json"))||{}; const on=!Object.values(all).some(s=>s.on===false); for (const k of Object.keys(COINS)) { all[k]=all[k]||freshFive(); all[k].on=!on; } await env.KV.put("five3",JSON.stringify(all)); return json(all); }
    if (u.pathname === "/api/five/run" && req.method==="POST") { try { return json(await runFive(env)); } catch (e) { return json({ error: String(e.message||e) }, 500); } }
    if (u.pathname === "/api/five/reset" && req.method==="POST") { const all={}; for (const k of Object.keys(COINS)) all[k]=freshFive(); await env.KV.put("five3",JSON.stringify(all)); return json(all); }
    if (req.method !== "POST") return json({ error: "not found" }, 404);
    if (u.pathname === "/api/run") return json(await run(env));
    if (u.pathname === "/api/toggle") { const s = await load(env); s.on = !s.on; await save(env, s); return json(s); }
    if (u.pathname === "/api/reset") { await save(env, fresh()); return json(fresh()); }
    if (u.pathname === "/api/grok") { const { key } = await req.json(); await env.KV.delete("xai_model"); if (key) await env.KV.put("xai_key", key.trim()); else await env.KV.delete("xai_key"); return json({ ok: true }); }
    return json({ error: "not found" }, 404);
  }
};
