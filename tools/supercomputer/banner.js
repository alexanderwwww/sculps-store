// TRADING TIME banner (Alex 24 Nov 2026: "do a timer for when we trade, make it obvious like TRADING TIME"). Injected into every
// trading tab by pnlfeed.py; ticks by itself every second in Athens time. Windows come from schedule.py.
((W, NQ) => {
  const id = 'sc-time'; let b = document.getElementById(id);
  if (!b) { b = document.createElement('div'); b.id = id; document.body.appendChild(b);
    b.style.cssText = 'position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:2147483001;pointer-events:none;text-align:center;padding:10px 34px 12px;border-radius:20px;font-family:Pricedown,Impact,Inter,sans-serif;box-shadow:0 10px 40px rgba(0,0,0,.35);transition:background .4s';
    const st = document.createElement('style'); st.textContent = '@keyframes scPulse{0%,100%{opacity:1}50%{opacity:.55}}'; document.head.appendChild(st); }
  const M = (s) => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };
  const athens = () => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Athens', weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(x => [x.type, x.value]));
    const wd = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 }[p.weekday]; return wd * 86400 + (+p.hour) * 3600 + (+p.minute) * 60 + (+p.second); };
  const WEEK = 7 * 86400;
  const sessions = []; for (let d = 0; d < 5; d++) for (const [a, e, name, f] of W) { const s = d * 86400 + M(a) * 60; let en = d * 86400 + M(e) * 60; if (en <= s) en += 86400; sessions.push({ s, en, name, f }); }
  const hms = (x) => { const h = Math.floor(x / 3600), m = Math.floor(x % 3600 / 60), s = x % 60; return (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0'); };
  const tick = () => { const t = athens(); let cur = null, next = null, best = 1e9;
    for (const x of sessions) { for (const k of [0, WEEK, -WEEK]) { const s = x.s + k, en = x.en + k; if (t >= s && t < en) cur = { ...x, left: en - t }; if (s > t && s - t < best) { best = s - t; next = { ...x, in: s - t }; } } }
    const nqS = M(NQ[0]) * 60, nqE = M(NQ[1]) * 60, day = t % 86400, wd = Math.floor(t / 86400), nq = wd < 5 && day >= nqS && day < nqE;
    if (cur) { const big = cur.f >= 1;
      b.style.background = big ? '#0f8a3c' : '#14532d'; b.style.color = '#fff';
      b.innerHTML = `<div style="font-size:${big ? 64 : 50}px;line-height:1;letter-spacing:.03em;color:#5fff8f;text-shadow:3px 3px 0 #000;animation:scPulse 1.6s infinite">${cur.name}</div>` +
        `<div style="font:800 22px Inter,sans-serif;margin-top:6px">${nq ? 'NASDAQ 9:45 CANDLE NOW · ' : ''}${big ? 'FULL SIZE' : 'HALF SIZE'} · ENDS IN ${hms(cur.left)}</div>`;
    } else if (next) { const soon = next.in <= 900;
      b.style.background = soon ? '#7a5b00' : 'rgba(10,10,18,.88)'; b.style.color = '#f4f3ff';
      const dn = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'][Math.floor(next.s % WEEK / 86400)];
      const at = String(Math.floor(next.s % 86400 / 3600)).padStart(2, '0') + ':' + String(Math.floor(next.s % 3600 / 60)).padStart(2, '0');
      b.innerHTML = `<div style="font:800 18px Inter,sans-serif;letter-spacing:.16em;color:${soon ? '#ffd23f' : '#9aa0b4'}">${wd >= 5 ? 'WEEKEND · NO REAL TRADES · ' : 'NO TRADES NOW · '}NEXT: ${next.name} ${dn} ${at}</div>` +
        `<div style="font-size:52px;line-height:1.05;color:${soon ? '#ffd23f' : '#fff'};text-shadow:3px 3px 0 #000">${soon ? 'GET READY ' : 'IN '}${hms(next.in)}</div>`;
    } };
  if (window.__scTime) clearInterval(window.__scTime); tick(); window.__scTime = setInterval(tick, 1000); return 'ok';
})(__WIN__, __NQ__)
