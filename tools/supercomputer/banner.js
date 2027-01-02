// GTA trading-time timer (Alex 24 Nov 2026: "do a timer for when we trade … make it obvious"; "no, more like GTA"; "it's also
// crypto, not just day trading"). One row per market (CRYPTO, NASDAQ), Pricedown with a black outline like the GTA HUD.
// Injected into every trading tab by pnlfeed.py and ticks by itself every second in Athens time. Windows come from schedule.py.
((MK, NQ) => {
  const id = 'sc-time'; let b = document.getElementById(id);
  if (!b) { b = document.createElement('div'); b.id = id; document.body.appendChild(b);
    b.style.cssText = 'position:fixed;z-index:2147483001;pointer-events:none;text-align:left;';
    // placed on each site's empty space, never on its buttons or price scale (Alex 24 Nov: "you don't see anything, it must be somewhere else")
    const POS = { 'www.tradingview.com': 'left:64px;top:118px', 'pro.kraken.com': 'left:60px;top:300px', 'app.hyperliquid.xyz': 'left:80px;top:300px', 'gmgn.ai': 'left:330px;top:450px' }; // left side on every site (Alex 24 Nov)
    b.style.cssText += (POS[location.hostname] || 'left:80px;top:120px') + ';font-family:Pricedown,Impact,sans-serif;line-height:.95';
    const st = document.createElement('style');
    st.textContent = '#sc-time,#sc-time *{font-family:Pricedown,Impact,sans-serif!important}@keyframes scPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.06)}}#sc-time .o{-webkit-text-stroke:1px #000;paint-order:stroke fill;text-shadow:2px 2px 0 #000}#sc-time .b{-webkit-text-stroke:1.5px #000;text-shadow:2px 2px 0 #000}';
    document.head.appendChild(st); }
  const M = (s) => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };
  const athens = () => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Athens', weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value]));
    return { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 }[p.weekday] * 86400 + (+p.hour) * 3600 + (+p.minute) * 60 + (+p.second); };
  const WEEK = 7 * 86400, DN = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'];
  const S = {}; for (const k in MK) { S[k] = []; for (let d = 0; d < 5; d++) for (const [a, e, name, f] of MK[k]) { const s = d * 86400 + M(a) * 60; let en = d * 86400 + M(e) * 60; if (en <= s) en += 86400; S[k].push({ s, en, name, f }); } }
  const hms = (x) => { const h = Math.floor(x / 3600), m = Math.floor(x % 3600 / 60), s = x % 60; return (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0'); };
  const hm = (x) => String(Math.floor(x % 86400 / 3600)).padStart(2, '0') + ':' + String(Math.floor(x % 3600 / 60)).padStart(2, '0');
  const tick = () => { const t = athens(), day = t % 86400, wd = Math.floor(t / 86400); let html = '';
    for (const k in S) { let cur = null, next = null;
      for (const x of S[k]) for (const o of [0, WEEK, -WEEK]) { const s = x.s + o, en = x.en + o;
        if (t >= s && t < en) cur = { ...x, left: en - t }; if (s > t && (!next || s - t < next.in)) next = { ...x, at: s, in: s - t }; }
      const nq = k === 'NASDAQ' && wd < 5 && day >= M(NQ[0]) * 60 && day < M(NQ[1]) * 60;
      if (cur) html += `<div style="margin-bottom:4px"><div class="o b" style="font-size:34px;color:#5fd35f;animation:scPulse 1.4s infinite;transform-origin:left">${nq ? 'NASDAQ 9:45 CANDLE' : cur.name}</div>` +
        `<div class="o" style="font-size:22px;color:#fff">${cur.f < 1 ? 'HALF SIZE · ' : ''}${hms(cur.left)} LEFT</div></div>`;
      else if (next) { const soon = next.in <= 900;
        html += `<div style="margin-bottom:4px;opacity:${soon ? 1 : .92}"><div class="o" style="font-size:${soon ? 30 : 22}px;color:${soon ? '#ffd23f' : '#fff'}">${soon ? 'GET READY · ' : ''}${k} IN</div>` +
          `<div class="o" style="font-size:${soon ? 26 : 20}px;color:${soon ? '#ffd23f' : '#c9c9c9'}">${hms(next.in)}</div></div>`; } }
    b.innerHTML = html; };
  if (window.__scTime) clearInterval(window.__scTime); tick(); window.__scTime = setInterval(tick, 1000); return 'ok';
})(__MK__, __NQ__)
