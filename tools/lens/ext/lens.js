/* lens engine: reads the candles under the glass (chartread's core: the chart's own candles, feeds, 429 backoff, saved copies, pattern
   memory), names what is happening, draws the look-alikes' path as candles on his chart's own grid, reads the whales live, and calls
   LONG/SHORT only where a setup beat chance after fees on held-out data. Everything else: NO TRADE with the measured reason. */
(function (root) {
  "use strict";
  const LENS_BUILD = 3;
  /*PATHEVAL*/const PATHEVAL = {"method":"chartread alignAll (Pearson>=0.9, causal), the median path's direction vs the test set's majority direction, newest 20% of each series (Dukascopy NAS100 / XAUUSD, Binance BTCUSDT), Holm per window length","Ns":[30,60,100],"byN":{"30":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795618200000,"windows":401,"h":{"10":{"n":272,"coverage":0.6783,"hit":0.5,"base":0.5237,"p":0.8004,"mae":1.9128,"mae0":1.892,"pass":false,"holm":1},"20":{"n":272,"coverage":0.6783,"hit":0.4743,"base":0.5062,"p":0.8676,"mae":2.8654,"mae0":2.7518,"pass":false,"holm":1}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795582800000,"windows":174,"h":{"10":{"n":124,"coverage":0.7126,"hit":0.4677,"base":0.5,"p":0.7905,"mae":2.2183,"mae0":2.1845,"pass":false,"holm":1},"20":{"n":124,"coverage":0.7126,"hit":0.4274,"base":0.5115,"p":0.9753,"mae":3.035,"mae0":2.9743,"pass":false,"holm":1}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1793160000000,"windows":291,"h":{"10":{"n":212,"coverage":0.7285,"hit":0.4717,"base":0.5223,"p":0.9387,"mae":2.3005,"mae0":2.2786,"pass":false,"holm":1},"20":{"n":212,"coverage":0.7285,"hit":0.5613,"base":0.5155,"p":0.1024,"mae":3.1667,"mae0":3.1743,"pass":false,"holm":1}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1792008000000,"windows":82,"h":{"10":{"n":62,"coverage":0.7561,"hit":0.4677,"base":0.5488,"p":0.9204,"mae":2.4056,"mae0":2.3792,"pass":false,"holm":1},"20":{"n":62,"coverage":0.7561,"hit":0.4677,"base":0.5976,"p":0.9859,"mae":3.0225,"mae0":3.0332,"pass":false,"holm":1}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795620900000,"windows":401,"h":{"10":{"n":279,"coverage":0.6975,"hit":0.4982,"base":0.5075,"p":0.6445,"mae":1.6483,"mae0":1.5877,"pass":false,"holm":1},"20":{"n":279,"coverage":0.6958,"hit":0.5018,"base":0.5287,"p":0.8314,"mae":2.3828,"mae0":2.3221,"pass":false,"holm":1}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795597200000,"windows":181,"h":{"10":{"n":126,"coverage":0.6961,"hit":0.5238,"base":0.5028,"p":0.3508,"mae":2.1131,"mae0":2.0934,"pass":false,"holm":1},"20":{"n":126,"coverage":0.6961,"hit":0.5,"base":0.5249,"p":0.7417,"mae":2.8184,"mae0":2.8258,"pass":false,"holm":1}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1793106000000,"windows":294,"h":{"10":{"n":202,"coverage":0.6871,"hit":0.5099,"base":0.5748,"p":0.9732,"mae":1.5513,"mae0":1.5331,"pass":false,"holm":1},"20":{"n":202,"coverage":0.6871,"hit":0.5149,"base":0.517,"p":0.5527,"mae":2.5094,"mae0":2.4961,"pass":false,"holm":1}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1792036800000,"windows":79,"h":{"10":{"n":54,"coverage":0.6835,"hit":0.4444,"base":0.6076,"p":0.9948,"mae":1.573,"mae0":1.5712,"pass":false,"holm":0.9948},"20":{"n":54,"coverage":0.6835,"hit":0.5,"base":0.557,"p":0.8364,"mae":2.566,"mae0":2.4877,"pass":false,"holm":1}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795686600000,"windows":55,"h":{"10":{"n":43,"coverage":0.7818,"hit":0.4884,"base":0.5091,"p":0.6643,"mae":2.6375,"mae0":2.6022,"pass":false,"holm":1},"20":{"n":43,"coverage":0.7818,"hit":0.4186,"base":0.5636,"p":0.9805,"mae":2.9303,"mae0":2.8196,"pass":false,"holm":1}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795648500000,"windows":55,"h":{"10":{"n":35,"coverage":0.6364,"hit":0.4857,"base":0.5273,"p":0.7462,"mae":2.0266,"mae0":1.9856,"pass":false,"holm":1},"20":{"n":35,"coverage":0.6364,"hit":0.4571,"base":0.5273,"p":0.8414,"mae":3.3674,"mae0":3.3051,"pass":false,"holm":1}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1795496400000,"windows":55,"h":{"10":{"n":31,"coverage":0.5636,"hit":0.5484,"base":0.6,"p":0.7806,"mae":1.9372,"mae0":1.9519,"pass":false,"holm":1},"20":{"n":31,"coverage":0.5636,"hit":0.6452,"base":0.5273,"p":0.1279,"mae":2.88,"mae0":2.9362,"pass":false,"holm":1}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1794888000000,"windows":55,"h":{"10":{"n":36,"coverage":0.6545,"hit":0.5,"base":0.5091,"p":0.6088,"mae":1.9262,"mae0":1.8789,"pass":false,"holm":1},"20":{"n":35,"coverage":0.6364,"hit":0.5429,"base":0.5091,"p":0.4094,"mae":2.3139,"mae0":2.2257,"pass":false,"holm":1}}}},"passed":[]},"60":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795618200000,"windows":251,"h":{"10":{"n":146,"coverage":0.5817,"hit":0.4726,"base":0.5418,"p":0.9607,"mae":1.7384,"mae0":1.7186,"holm":1,"pass":false},"20":{"n":146,"coverage":0.5817,"hit":0.4315,"base":0.506,"p":0.9702,"mae":2.3143,"mae0":2.2112,"holm":1,"pass":false}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795495500000,"windows":108,"h":{"10":{"n":66,"coverage":0.6111,"hit":0.6061,"base":0.5,"p":0.0544,"mae":1.6184,"mae0":1.6283,"holm":1,"pass":false},"20":{"n":67,"coverage":0.6204,"hit":0.4179,"base":0.5278,"p":0.9728,"mae":2.4073,"mae0":2.3252,"holm":1,"pass":false}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1793084400000,"windows":182,"h":{"10":{"n":121,"coverage":0.6648,"hit":0.595,"base":0.5879,"p":0.4755,"mae":2.2924,"mae0":2.3193,"holm":1,"pass":false},"20":{"n":121,"coverage":0.6648,"hit":0.4793,"base":0.5495,"p":0.9493,"mae":2.8277,"mae0":2.7857,"holm":1,"pass":false}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1790971200000,"windows":51,"h":{"10":{"n":24,"coverage":0.4706,"hit":0.5,"base":0.5686,"p":0.8123,"mae":2.0672,"mae0":2.0455,"holm":1,"pass":false},"20":{"n":24,"coverage":0.4706,"hit":0.4583,"base":0.6078,"p":0.9547,"mae":3.0991,"mae0":3.0934,"holm":1,"pass":false}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795620900000,"windows":251,"h":{"10":{"n":141,"coverage":0.5618,"hit":0.4681,"base":0.51,"p":0.8597,"mae":1.6096,"mae0":1.5186,"holm":1,"pass":false},"20":{"n":140,"coverage":0.5578,"hit":0.5286,"base":0.5418,"p":0.656,"mae":2.3409,"mae0":2.2835,"holm":1,"pass":false}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795561200000,"windows":113,"h":{"10":{"n":65,"coverage":0.5752,"hit":0.5846,"base":0.5575,"p":0.3782,"mae":1.8644,"mae0":1.8414,"holm":1,"pass":false},"20":{"n":65,"coverage":0.5752,"hit":0.5538,"base":0.5221,"p":0.3498,"mae":2.5115,"mae0":2.5242,"holm":1,"pass":false}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1793070000000,"windows":184,"h":{"10":{"n":116,"coverage":0.6304,"hit":0.5603,"base":0.5924,"p":0.7878,"mae":1.7812,"mae0":1.8309,"holm":1,"pass":false},"20":{"n":117,"coverage":0.6359,"hit":0.5897,"base":0.6196,"p":0.7772,"mae":2.3476,"mae0":2.3945,"holm":1,"pass":false}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1790856000000,"windows":49,"h":{"10":{"n":36,"coverage":0.7347,"hit":0.4722,"base":0.5102,"p":0.7331,"mae":1.8416,"mae0":1.8463,"holm":1,"pass":false},"20":{"n":37,"coverage":0.7551,"hit":0.5676,"base":0.5306,"p":0.389,"mae":2.8178,"mae0":2.8922,"holm":1,"pass":false}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795677600000,"windows":34,"h":{"10":{"n":20,"coverage":0.5882,"hit":0.65,"base":0.5588,"p":0.2782,"mae":1.3156,"mae0":1.3596,"holm":1,"pass":false},"20":{"n":20,"coverage":0.5882,"hit":0.45,"base":0.6471,"p":0.979,"mae":2.1266,"mae0":2.1227,"holm":0.979,"pass":false}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795621500000,"windows":34,"h":{"10":{"n":17,"coverage":0.5,"hit":0.4118,"base":0.5294,"p":0.8878,"mae":3.1073,"mae0":3.0016,"pass":false,"holm":null},"20":{"n":17,"coverage":0.5,"hit":0.5294,"base":0.5588,"p":0.6893,"mae":3.5713,"mae0":3.5095,"pass":false,"holm":null}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1795388400000,"windows":34,"h":{"10":{"n":15,"coverage":0.4412,"hit":0.4,"base":0.5294,"p":0.8968,"mae":1.322,"mae0":1.2286,"pass":false,"holm":null},"20":{"n":15,"coverage":0.4412,"hit":0.8,"base":0.5294,"p":0.03,"mae":2.28,"mae0":2.2816,"pass":false,"holm":null}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1794456000000,"windows":34,"h":{"10":{"n":20,"coverage":0.5882,"hit":0.45,"base":0.5294,"p":0.8252,"mae":1.8249,"mae0":1.7335,"holm":1,"pass":false},"20":{"n":20,"coverage":0.5882,"hit":0.5,"base":0.5588,"p":0.7756,"mae":2.4954,"mae0":2.3432,"holm":1,"pass":false}}}},"passed":[]},"100":{"built":"2026-11-30","cells":{"NQ 5m":{"series":"duka_NAS100_5m","test_from":1786538400000,"to":1795594200000,"windows":167,"h":{"10":{"n":94,"coverage":0.5629,"hit":0.4894,"base":0.503,"p":0.6433,"mae":2.108,"mae0":2.0038,"pass":false,"holm":1},"20":{"n":93,"coverage":0.5569,"hit":0.4839,"base":0.503,"p":0.6817,"mae":3.1334,"mae0":2.9854,"pass":false,"holm":1}}},"NQ 15m":{"series":"duka_NAS100_15m","test_from":1783709100000,"to":1795453200000,"windows":72,"h":{"10":{"n":38,"coverage":0.5278,"hit":0.4211,"base":0.5139,"p":0.9046,"mae":1.7365,"mae0":1.7131,"pass":false,"holm":1},"20":{"n":38,"coverage":0.5278,"hit":0.4211,"base":0.5833,"p":0.9853,"mae":2.4293,"mae0":2.2811,"pass":false,"holm":1}}},"NQ 1h":{"series":"duka_NAS100_1h","test_from":1704978000000,"to":1792609200000,"windows":121,"h":{"10":{"n":78,"coverage":0.6446,"hit":0.5897,"base":0.5455,"p":0.2516,"mae":2.3409,"mae0":2.3772,"pass":false,"holm":1},"20":{"n":79,"coverage":0.6529,"hit":0.6456,"base":0.5455,"p":0.0461,"mae":3.2603,"mae0":3.3167,"pass":false,"holm":0.6456}}},"NQ 4h":{"series":"duka_NAS100_4h","test_from":1701360000000,"to":1790236800000,"windows":34,"h":{"10":{"n":22,"coverage":0.6471,"hit":0.4545,"base":0.5,"p":0.7383,"mae":2.8664,"mae0":2.7687,"pass":false,"holm":1},"20":{"n":22,"coverage":0.6471,"hit":0.5,"base":0.5,"p":0.5841,"mae":3.3123,"mae0":3.3155,"pass":false,"holm":1}}},"GOLD 5m":{"series":"duka_XAUUSD_5m","test_from":1786929900000,"to":1795596900000,"windows":167,"h":{"10":{"n":96,"coverage":0.5749,"hit":0.5208,"base":0.515,"p":0.4953,"mae":1.6772,"mae0":1.5825,"pass":false,"holm":1},"20":{"n":96,"coverage":0.5749,"hit":0.4792,"base":0.5269,"p":0.8508,"mae":2.4605,"mae0":2.3359,"pass":false,"holm":1}}},"GOLD 15m":{"series":"duka_XAUUSD_15m","test_from":1783675800000,"to":1795485600000,"windows":75,"h":{"10":{"n":48,"coverage":0.64,"hit":0.3542,"base":0.5733,"p":0.9993,"mae":1.9269,"mae0":1.7506,"pass":false,"holm":0.9993},"20":{"n":48,"coverage":0.64,"hit":0.4375,"base":0.52,"p":0.9012,"mae":2.5867,"mae0":2.413,"pass":false,"holm":1}}},"GOLD 1h":{"series":"duka_XAUUSD_1h","test_from":1712311200000,"to":1792447200000,"windows":122,"h":{"10":{"n":78,"coverage":0.6393,"hit":0.5256,"base":0.5492,"p":0.7033,"mae":1.7611,"mae0":1.7636,"pass":false,"holm":1},"20":{"n":78,"coverage":0.6393,"hit":0.5769,"base":0.541,"p":0.3013,"mae":2.2738,"mae0":2.2482,"pass":false,"holm":1}}},"GOLD 4h":{"series":"duka_XAUUSD_4h","test_from":1712606400000,"to":1790856000000,"windows":33,"h":{"10":{"n":18,"coverage":0.5455,"hit":0.4444,"base":0.5455,"p":0.8636,"mae":2.175,"mae0":1.9386,"pass":false,"holm":null},"20":{"n":18,"coverage":0.5455,"hit":0.3333,"base":0.6061,"p":0.9951,"mae":2.3951,"mae0":2.1595,"pass":false,"holm":null}}},"BTC 5m":{"series":"binance_BTCUSDT_5m","test_from":1785561000000,"to":1795641600000,"windows":21,"h":{"10":{"n":13,"coverage":0.619,"hit":0.7692,"base":0.8095,"p":0.776,"mae":1.3788,"mae0":1.524,"pass":false,"holm":null},"20":{"n":13,"coverage":0.619,"hit":0.4615,"base":0.8095,"p":0.9991,"mae":2.402,"mae0":2.3815,"pass":false,"holm":null}}},"BTC 15m":{"series":"binance_BTCUSDT_15m","test_from":1746570600000,"to":1795513500000,"windows":21,"h":{"10":{"n":11,"coverage":0.5238,"hit":0.4545,"base":0.5714,"p":0.8614,"mae":0.972,"mae0":0.8921,"pass":false,"holm":null},"20":{"n":11,"coverage":0.5238,"hit":0.6364,"base":0.5714,"p":0.4544,"mae":2.404,"mae0":2.3877,"pass":false,"holm":null}}},"BTC 1h":{"series":"binance_BTCUSDT_1h","test_from":1745301600000,"to":1794956400000,"windows":21,"h":{"10":{"n":11,"coverage":0.5238,"hit":0.4545,"base":0.619,"p":0.9222,"mae":1.9664,"mae0":1.884,"pass":false,"holm":null},"20":{"n":11,"coverage":0.5238,"hit":0.5455,"base":0.5238,"p":0.5642,"mae":2.5557,"mae0":2.2693,"pass":false,"holm":null}}},"BTC 4h":{"series":"binance_BTCUSDT_4h","test_from":1740211200000,"to":1792728000000,"windows":21,"h":{"10":{"n":10,"coverage":0.4762,"hit":0.3,"base":0.5714,"p":0.9803,"mae":1.1377,"mae0":0.9319,"pass":false,"holm":null},"20":{"n":10,"coverage":0.4762,"hit":0.8,"base":0.5714,"p":0.1255,"mae":1.2812,"mae0":1.4465,"pass":false,"holm":null}}}},"passed":[]}}};/*END*/
  const CR = () => root.ChartRead, LP = () => root.LensPath, LS = () => root.LensSetups;
  const EDGE = 16, MIN = 60e3;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const athens = (t, withDate) => new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit", ...(withDate ? { day: "numeric", month: "short" } : {}) }).format(new Date(t));
  const fmt = x => CR().fmt(x);
  const money = x => x >= 1e9 ? `$${(x / 1e9).toFixed(2)}B` : x >= 1e6 ? `$${(x / 1e6).toFixed(1)}M` : x >= 1e3 ? `$${(x / 1e3).toFixed(0)}K` : `$${Math.round(x)}`;

  /* ------------------------------------------------------------------ his chart's grid, in the glass's own pixels */
  /* tv: the chart object's probe (pane, time runs, bar spacing, visible price range, last candle). Returns null when the page has none. */
  function grid(tv, rect) {
    if (!tv || tv.error || !tv.pane || !Array.isArray(tv.times) || tv.times.length < 4 || !(tv.barSpacing > 0) || !tv.price) return null;
    const P = tv.pane, bs = tv.barSpacing, runs = tv.times, centers = new Map();
    for (let k = 0; k < runs.length; k++) { const t = runs[k][1]; if (t == null) continue; const x1 = k + 1 < runs.length ? runs[k + 1][0] : runs[k][0] + bs; centers.set(t * 1000, P.left + (runs[k][0] + x1) / 2 - rect.x); }
    const yOf = p => P.top + (tv.price.to - p) / (tv.price.to - tv.price.from) * P.height - rect.y;
    const pOf = y => tv.price.to - (y + rect.y - P.top) / P.height * (tv.price.to - tv.price.from);
    const xOfT = t => centers.has(t) ? centers.get(t) : null;
    return { bs, xOfT, yOf, pOf, pane: { left: P.left - rect.x, top: P.top - rect.y, width: P.width, height: P.height }, centers, lastBar: tv.lastBar ? tv.lastBar * 1000 : null };
  }

  /* ------------------------------------------------------------------ what is happening, named (descriptions; none of these calls a trade) */
  function liquidation(bars, atr) {
    // a forced move: one of the last 6 closed candles 3x ATR or more on 3x the median volume of the 50 before it (volume where the feed has it)
    const n = bars.length; if (n < 60) return null;
    for (let i = n - 1; i >= n - 6; i--) { const b = bars[i], rng = b.h - b.l;
      const vols = bars.slice(i - 50, i).map(x => x.v || 0).filter(v => v > 0).sort((x, y) => x - y), mv = vols.length >= 30 ? vols[vols.length >> 1] : 0;
      if (rng >= 3 * atr && (mv ? (b.v || 0) >= 3 * mv : true)) return { t: b.t, x: rng / atr, vol: mv ? (b.v || 0) / mv : null, dir: b.c >= b.o ? 1 : -1 }; }
    return null;
  }
  function tags(res) {
    const out = [], c = res.ctx || {}, crt = res.crt, a = res.analysis, closed = res.used.slice(0, res.live ? -1 : undefined);
    const liq = liquidation(closed, a.atr);
    if (liq) out.push({ k: "liquidation", tone: liq.dir > 0 ? "up" : "down", t: `Liquidation cascade: a ${liq.x.toFixed(1)}× ATR ${liq.dir > 0 ? "up" : "down"} candle${liq.vol ? ` on ${liq.vol.toFixed(1)}× volume` : ""} at ${athens(liq.t)}` });
    if (crt && (crt.state === "swept-high" || crt.state === "swept-low")) out.push({ k: "sweep", tone: crt.state === "swept-high" ? "down" : "up", t: `Liquidity sweep (manipulation): took the ${crt.ref} ${crt.side === "high" ? "high" : "low"} ${fmt(crt.side === "high" ? crt.hi : crt.lo)} and came back inside` });
    else if (crt && crt.state === "both") out.push({ k: "sweep", tone: "flat", t: `Both sides of the ${crt.ref} range swept (stop hunt both ways)` });
    if (c.failed) out.push({ k: "failed", tone: c.failed > 0 ? "up" : "down", t: `Failed breakout ${c.failed > 0 ? "down" : "up"} (manipulation): price is back through the swing ${c.failed > 0 ? "low" : "high"}` });
    if (crt && (crt.state === "broke-high" || crt.state === "broke-low")) out.push({ k: "breakout", tone: crt.state === "broke-high" ? "up" : "down", t: `Breakout ${crt.state === "broke-high" ? "above the " + crt.ref + " high " + fmt(crt.hi) : "below the " + crt.ref + " low " + fmt(crt.lo)}, holding` });
    if (c.choch) out.push({ k: "choch", tone: c.choch > 0 ? "up" : "down", t: `Change of character: structure turned ${c.choch > 0 ? "up" : "down"}` });
    else if (c.bos) out.push({ k: "bos", tone: c.bos > 0 ? "up" : "down", t: `Break of structure ${c.bos > 0 ? "up" : "down"}` });
    if (crt && crt.state === "inside" && c.atrPct != null && c.atrPct < 0.35) out.push({ k: "range", tone: "flat", t: `Range: inside the ${crt.ref} candle, quiet (ATR in its bottom third)` });
    const tr = res.trends || [], up = tr.filter(x => x.dir > 0).length, dn = tr.filter(x => x.dir < 0).length;
    const trend = { up, dn, n: tr.length, dir: up >= dn + 2 ? 1 : dn >= up + 2 ? -1 : 0 };
    trend.t = trend.dir > 0 ? `Uptrend on ${up} of ${tr.length} timeframes` : trend.dir < 0 ? `Downtrend on ${dn} of ${tr.length} timeframes` : `No clear trend (${up} up, ${dn} down of ${tr.length})`;
    if (!out.length) out.push({ k: "trend", tone: trend.dir > 0 ? "up" : trend.dir < 0 ? "down" : "flat", t: trend.t });
    return { list: out, trend };
  }

  /* ------------------------------------------------------------------ the tested BTC short setups, live on Hyperliquid's candles */
  async function hlCandles(rpc, coin, iv, start) {
    const r = await rpc("fetch", { url: "https://api.hyperliquid.xyz/info", method: "POST", body: JSON.stringify({ type: "candleSnapshot", req: { coin, interval: iv, startTime: start } }) });
    return (r || []).map(x => ({ t: x.t, o: +x.o, h: +x.h, l: +x.l, c: +x.c, v: +x.v }));
  }
  async function btcSetups(rpc, now = Date.now()) {
    const S = LS(), DAY = S.DAY;
    const [daily, k15, k5, m1] = await Promise.all([hlCandles(rpc, "BTC", "1d", now - 120 * DAY), hlCandles(rpc, "BTC", "15m", now - 40 * 3600e3),
      hlCandles(rpc, "BTC", "5m", now - 6 * 3600e3), hlCandles(rpc, "BTC", "1m", now - 7 * 3600e3)]);
    if (daily.length < 55 || k15.length < 30 || !m1.length) throw new Error("Hyperliquid gave too few BTC candles");
    const price = m1[m1.length - 1].c, wk = daily.find(d => d.t === S.weekStart(now)), dClosed = daily.filter(d => d.t + DAY <= now);
    const reg = S.regime(dClosed, now, price, wk ? wk.o : null), win = S.alexWindow(now);
    const c15 = k15.filter(b => b.t + 15 * MIN <= now), c5 = k5.filter(b => b.t + 5 * MIN <= now), c1 = m1.filter(b => b.t + MIN <= now);
    const out = { at: now, price, regime: reg, window: win, fired: null, notes: [] };
    // R1: the newest signal, if its retest candle is the last closed one (or the trade it opened is still running)
    const s1 = S.r1Signals(c15).pop(), r2 = S.r2Signals(c1, c5, true).pop();
    const status = (sig, rule, holdMin) => {
      const p = S.plan(rule, sig, rule === "R2" ? (c1.find(b => b.t >= sig.t) || {}).o : null); if (!p.ok) return { rule, sig, plan: p, state: "refused" };
      const after = c1.filter(b => b.t >= sig.t);
      for (const b of after) { if (b.h >= p.stop) return { rule, sig, plan: p, state: "stopped", at: b.t }; if (p.target != null && b.l <= p.target) return { rule, sig, plan: p, state: "target", at: b.t }; }
      return { rule, sig, plan: p, state: now < sig.t + holdMin * MIN ? "open" : "timed out" };
    };
    if (s1 && now - s1.t <= 360 * MIN) {
      const r = S.regime(dClosed, s1.t, (c1.filter(b => b.t < s1.t).pop() || { c: price }).c, wk ? wk.o : null), w = S.alexWindow(s1.t);
      const st = status(s1, "R1", 360); st.gate = { regime: !!(r && r.e), window: w.on, size: w.size };
      if (st.gate.regime && st.gate.window && st.state === "open") out.fired = st; else out.notes.push(st);
    }
    if (r2 && now - r2.t <= 120 * MIN) {
      const st = status(r2, "R2", 120); st.gate = { regime: !!(reg && reg.b) };
      if (st.gate.regime && st.state === "open" && !out.fired) out.fired = st; else out.notes.push(st);
    }
    // what would trigger next (armed), in Hyperliquid prices
    const last16 = c15.slice(-16), hi = Math.max(...last16.map(b => b.h)), lo = Math.min(...last16.map(b => b.l)), hpct = (hi - lo) / lo * 100;
    out.armed = {
      R1: reg && reg.e ? (hpct >= 0.4 && hpct <= 3 ? `R1 armed: a 15m close under ${fmt(lo)}, then a red 15m retest that tags it and closes back under, inside 15:00-19:00 or 22:00-01:00 Athens (Mon-Fri)` : `R1: the last 4h range is ${hpct.toFixed(2)}% (tested 0.4-3%)`) : "R1 off: BTC is not under this week's open and its 20-day average (regime e)",
      R2: reg && reg.b ? `R2 armed: Mon-Fri 16:30 Athens, short the first 1m close under the 16:30 5m candle's low (out after 2 h)` : "R2 off: BTC daily is not under its 50-day average with the 20 under the 50 (regime b)",
    };
    return out;
  }

  /* ------------------------------------------------------------------ the read */
  /* the measured record of the path for this market, timeframe, path length (h 10 or 20) and window length (nearest N measured) */
  function evalCell(g, tf, H, N = 60) {
    if (!PATHEVAL || !PATHEVAL.byN) return null;
    const n = PATHEVAL.Ns.reduce((a, b) => Math.abs(b - N) < Math.abs(a - N) ? b : a), c = PATHEVAL.byN[n].cells[`${g} ${tf}`]; if (!c) return null;
    const h = H <= 14 ? 10 : 20, v = c.h[h]; return v ? { ...v, h, N: n, key: `${g} ${tf}`, windows: c.windows } : null;
  }
  function mount(ctx) {
    const doc = document, app = doc.getElementById("app");
    const st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);
    // a clean glass: one slim bar at the bottom (market, call, what is happening); the details open from the ⓘ on the rim
    app.innerHTML = `<canvas class="cv"></canvas><div class="card"><div class="l1"><span class="nm">lens</span><span class="tf"></span><span class="callp"></span><span class="chips"></span></div><div class="tags"></div></div>
      <div class="det"><div class="call"></div><div class="tagsall"></div><div class="path"></div><div class="wh"></div><div class="su"></div><div class="foot"></div></div><div class="msg"></div>`;
    const cv = app.querySelector(".cv"), card = app.querySelector(".card"), det = app.querySelector(".det"), msg = app.querySelector(".msg");
    const S = { page: ctx.page, rect: ctx.rect, res: null, path: null, token: null, moving: false, setups: null, whales: null, err: null, reads: 0 };
    const page0 = CR().fromPage(ctx.page);
    S.text = page0.symbol || ""; S.venue = page0.venue; S.tf = page0.tf; S.tfHow = page0.tfHow;
    const api = { S, on, run, draw, get last() { return S.res ? { res: S.res, path: S.path, setups: S.setups, whales: S.whales, call: S.call, tags: S.tags, stat: S.stat, H: S.H, g: S.g, err: S.err, reads: S.reads, drawn: S.drawn } : S.err ? { err: S.err, reads: S.reads } : null; } };
    root.__lens = api;
    function on(d) {
      if (d.type === "rect") { S.rect = d.rect; draw(); if (!d.live) run(); }
      else if (d.type === "moving") { S.moving = d.on; app.classList.toggle("moving", d.on); }
      else if (d.type === "geom") { if (d.page && d.page.tv && S.page.tv && !d.page.tv.error) S.page = { ...S.page, tv: { ...S.page.tv, ...d.page.tv, bars: S.page.tv.bars, daily: S.page.tv.daily } }; if (d.rect) S.rect = d.rect; draw(); }
      else if (d.type === "page") { S.page = d.page; if (d.rect) S.rect = d.rect; run(); }
      else if (d.type === "details") { app.classList.toggle("open", !!d.on); }
    }
    async function run() {
      const my = Symbol(); S.token = my; S.err = null;
      if (!S.text) { S.err = "lens cannot tell which market this chart shows."; return paintErr(S.err); }
      if (!S.tf) { S.err = "lens cannot read this chart's timeframe, and it never guesses one."; return paintErr(S.err); }
      msg.textContent = `Reading ${S.text} ${S.tf}…`; msg.className = "msg on";
      try {
        const tv = S.page.tv && !S.page.tv.error ? S.page.tv : null, g0 = grid(tv, S.rect);
        // the candles under the glass: from its left rim to the last candle (at least 20, at most 200)
        let sel = { x: S.rect.x + EDGE, y: S.rect.y, w: S.rect.w - 2 * EDGE, h: S.rect.h, vw: 0, vh: 0 };
        if (g0 && g0.lastBar != null) { const lx = g0.xOfT(g0.lastBar); if (lx != null && sel.x - S.rect.x > lx - 20 * g0.bs) sel = { ...sel, x: S.rect.x + lx - 30 * g0.bs }; }
        const state = { text: S.text, venue: S.venue, tf: S.tf, tfHow: S.tfHow, sm: CR().mapSelection(tv, sel, null) };
        const rctx = { rpc: ctx.rpc, mem: ctx.mem, page: S.page };
        const res = await CR().read(rctx, state);
        if (S.token !== my) return;
        S.res = res; S.reads++;
        const closed = res.used.slice(0, res.live ? -1 : undefined), lastC = closed[closed.length - 1];
        // how many candles fit between the last closed one and the glass's right rim, on his chart's own spacing
        const g1 = grid(tv, S.rect); let H = 20;
        if (g1) { const lx = g1.xOfT(lastC.t); if (lx != null) H = Math.floor((S.rect.w - EDGE - 6 - lx) / g1.bs); }
        S.H = Math.max(0, Math.min(50, H));
        S.path = S.H >= 3 ? LP().predictPath(CR().memBars, res.found.matches, res.N, S.H, lastC.c, res.analysis.atr) : null;
        S.lastClosed = lastC; S.g = res.group; S.stat = res.group ? evalCell(res.group, res.tf, S.H, res.N) : null;
        S.tags = tags(res);
        S.call = { side: res.analysis.call.side, reason: res.analysis.call.reason, from: "chartread's tested rules" };
        draw(); paint();
        // the whales and the tested BTC setups (live, both): painted when they answer
        const coin = res.group === "BTC" ? "BTC" : res.group === "NQ" ? "xyz:XYZ100" : res.group === "GOLD" ? "xyz:GOLD" : null;
        const jobs = [];
        if (coin) jobs.push(ctx.rpc("whales", { coin }).then(w => { if (S.token === my) { S.whales = w; paint(); } }).catch(e => { if (S.token === my) { S.whales = { err: String(e.message || e) }; paint(); } }));
        if (res.group === "BTC" && res.live) jobs.push(btcSetups(ctx.rpc).then(x => { if (S.token !== my) return; S.setups = x;
          if (x.fired) { const k = lastC.c / x.price, p = x.fired.plan, T = LS().TESTED[x.fired.rule];
            S.call = { side: "SHORT", rule: x.fired.rule, entry: p.entry * k, stop: p.stop * k, target: p.target != null ? p.target * k : null, exitAt: x.fired.sig.t + p.exitAfterMin * MIN, k,
              reason: `${x.fired.rule} ${T.name} fired ${athens(x.fired.sig.t)} Athens. Tested: +${T.oos.r.toFixed(2)}R a trade on ${T.oos.n} unseen trades (all ${T.all.n}: +${T.all.r.toFixed(2)}R, ${Math.round(T.all.win * 100)}% wins).`, from: "edge-lab bear shorts" }; }
          draw(); paint(); }).catch(e => { if (S.token === my) { S.setups = { err: String(e.message || e) }; paint(); } }));
        await Promise.all(jobs);
        msg.className = "msg";
      } catch (e) { if (S.token === my) { S.err = String(e.message || e); paintErr(S.err); } }
    }
    function paintErr(t) { msg.className = "msg on err"; msg.textContent = t; card.style.display = "none"; }
    function paint() {
      const r = S.res; if (!r) return; card.style.display = ""; msg.className = "msg";
      const small = S.rect.w < 330, c = S.call, stale = r.stale ? " · stale candles" : "";
      card.querySelector(".nm").textContent = r.name || S.text; card.querySelector(".tf").textContent = r.tf;
      card.querySelector(".callp").innerHTML = `<b class="side ${c.side === "SHORT" ? "d" : c.side === "LONG" ? "u" : "n"}">${esc(c.side)}</b>${esc(stale)}`;
      card.querySelector(".chips").innerHTML = small ? "" : (r.trends || []).map(t => `<i class="${t.dir > 0 ? "u" : t.dir < 0 ? "d" : "f"}" title="${esc(t.tf + ": " + t.text)}">${esc(t.tf === "1d" ? "1D" : t.tf)}${t.dir > 0 ? "↑" : t.dir < 0 ? "↓" : "→"}</i>`).join("");
      const t0 = S.tags.list[0];
      // when no path is drawn, the bar says why in two words (the full reason is in the details)
      const nop = !S.path ? (S.H < 3 ? "no room for a path" : `no path: ${r.found.matches.length} look-alike${r.found.matches.length === 1 ? "" : "s"}`) : "";
      card.querySelector(".tags").innerHTML = `<span class="tag ${t0.tone}">${esc(t0.t)}</span>${S.tags.list.length > 1 ? `<span class="more">+${S.tags.list.length - 1}</span>` : ""}${nop ? `<span class="more">· ${esc(nop)}</span>` : ""}`;
      // the details (ⓘ on the rim)
      det.querySelector(".call").innerHTML = c.side === "SHORT" || c.side === "LONG"
        ? `<b class="side ${c.side === "SHORT" ? "d" : "u"}">${c.side}</b> ${fmt(c.entry)} · stop ${fmt(c.stop)}${c.target != null ? " · target " + fmt(c.target) : ""}${c.exitAt ? " · out by " + athens(c.exitAt) + " Athens" : ""}<div class="why">${esc(c.reason)}</div>`
        : `<b class="side n">NO TRADE</b><div class="why">${esc(c.reason)}</div>`;
      det.querySelector(".tagsall").innerHTML = [...S.tags.list, ...(S.tags.list[0].k === "trend" ? [] : [{ t: S.tags.trend.t, tone: S.tags.trend.dir > 0 ? "up" : S.tags.trend.dir < 0 ? "down" : "flat" }])].map(x => `<div class="tag ${x.tone}">${esc(x.t)}</div>`).join("");
      const p = S.path, s = S.stat; let ptxt;
      if (S.H < 3) ptxt = `Drag the glass right, over the empty space after the last candle, to see the path.`;
      else if (!p) ptxt = `No path: ${r.found.matches.length} past chart${r.found.matches.length === 1 ? "" : "s"} line up with these ${r.N} candles at 90%+ (needs 8). Choppy stretches rarely repeat.`;
      else { const mv = (p.steps[p.steps.length - 1].c / S.lastClosed.c - 1) * 100;
        ptxt = `Path: the median of ${p.n} past charts that line up with these ${r.N} candles (90%+), next ${S.H} candles ${mv >= 0 ? "+" : ""}${mv.toFixed(2)}%; ${Math.round(p.upShare * 100)}% of them ended up. The blue band is where the middle half went.`; }
      const stat = s ? ` Measured on ${s.n} unseen ${s.key} charts (${s.N}-candle windows, ${s.h} candles ahead): its direction was right ${(s.hit * 100).toFixed(0)}% vs ${(s.base * 100).toFixed(0)}% by chance${s.pass ? " — it beats chance." : " — not better than chance, so the path is a picture, not a call."}`
        : r.group ? "" : " This market is not tested: the path is a picture, not a call.";
      det.querySelector(".path").textContent = ptxt + (p ? stat : "");
      const w = S.whales;
      det.querySelector(".wh").innerHTML = !w ? (r.group ? "Whales: reading Hyperliquid…" : "")
        : w.err ? `Whales: Hyperliquid did not answer (${esc(w.err.slice(0, 60))})`
        : w.longUsd + w.shortUsd < 250e3 ? `Whales: the ${w.of} best wallets on Hyperliquid hold almost nothing in ${esc(w.coin.replace("xyz:", ""))} right now (${money(w.longUsd + w.shortUsd)} in total).`
        : `Whales — the ${w.of} best wallets on Hyperliquid (made money all-time, this month and this week; ${w.hft} market makers left out): <b class="d">short ${money(w.shortUsd)}</b> (${w.nShort}) vs <b class="u">long ${money(w.longUsd)}</b> (${w.nLong}) in ${esc(w.coin.replace("xyz:", ""))}${w.top && w.top[0] ? `; biggest ${w.top[0].a.slice(0, 8)}… ${w.top[0].size > 0 ? "long" : "short"} ${money(w.top[0].usd)} from ${fmt(w.top[0].entry)}` : ""}. Shown, not part of the call: no tested record yet.`;
      const su = S.setups;
      det.querySelector(".su").innerHTML = !su ? "" : su.err ? `BTC setups: ${esc(su.err)}` : su.fired ? "" : `BTC tested setups: ${esc(su.armed.R1)}. ${esc(su.armed.R2)}.`;
      const foot = [`lens build ${ctx.shell.build} · engine ${LENS_BUILD}`, `${athens(Date.now())} Athens`, esc(r.labelShort || "")];
      if (ctx.update && ctx.update.shell > ctx.shell.build) foot.unshift(`<a href="${esc(ctx.update.zip)}" target="_blank">new lens build ${ctx.update.shell}: download</a>`);
      det.querySelector(".foot").innerHTML = foot.filter(Boolean).join(" · ");
      card.classList.toggle("small", small);
    }
    function draw() {
      const W = Math.round(S.rect.w), Hh = Math.round(S.rect.h), dpr = devicePixelRatio || 1;
      cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + "px"; cv.style.height = Hh + "px";
      const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, Hh);
      S.drawn = null;
      const p = S.path, r = S.res; if (!r) return;
      if (!p) {   // withheld: said on the glass itself, on the empty side where the path would be (never a blank glass)
        const tv0 = S.page.tv && !S.page.tv.error ? S.page.tv : null, g0 = grid(tv0, S.rect), lx = g0 && S.lastClosed ? g0.xOfT(S.lastClosed.t) : null;
        const cb = card.getBoundingClientRect(), bot = cb.height ? cb.top - 8 : Hh - EDGE, L0 = lx != null ? Math.max(EDGE + 8, lx + 10) : W * 0.55, R0 = W - EDGE - 8;
        const n = r.found.matches.length, lines = S.H < 3 ? ["No room for a path:", "drag the glass right,", "over the empty space"] : [n ? `No path: only ${n} look-alike${n === 1 ? "" : "s"}` : "No path: no look-alikes", `(needs 8 at 90%+)`];
        g.font = "600 12px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; const tw = Math.max(...lines.map(t => g.measureText(t).width)), bw = Math.min(R0 - L0, tw + 20), bh = lines.length * 16 + 12;
        const bx = L0 + Math.max(0, (R0 - L0 - bw) / 2), by = Math.max(EDGE + 8, Math.min(bot - bh, (lx != null && g0 ? g0.yOf(S.lastClosed.c) : Hh / 2) - bh / 2));
        g.fillStyle = "rgba(255,255,255,.86)"; g.strokeStyle = "rgba(0,0,0,.12)"; g.beginPath(); g.roundRect ? g.roundRect(bx, by, bw, bh, 10) : g.rect(bx, by, bw, bh); g.fill(); g.stroke();
        g.fillStyle = "#3a3a3c"; lines.forEach((t, k) => { const w0 = g.measureText(t).width; g.fillText(t, bx + (bw - w0) / 2, by + 20 + k * 16, bw - 8); });
        S.drawn = { mode: "message", text: lines.join(" "), box: { x: bx, y: by, w: bw, h: bh } };
        return;
      }
      const tv = S.page.tv && !S.page.tv.error ? S.page.tv : null, gr = grid(tv, S.rect);
      let xOf, yOf, bs, mode;
      const x0 = gr ? gr.xOfT(S.lastClosed.t) : null;
      if (gr && x0 != null) { bs = gr.bs; xOf = k => x0 + k * bs; yOf = gr.yOf; mode = "chart"; }
      else {   // no chart object: drawn to its own scale in the right part of the glass, said on the card
        const steps = p.steps, lo = Math.min(...steps.map(s => Math.min(s.l, s.lo)), S.lastClosed.c), hi = Math.max(...steps.map(s => Math.max(s.h, s.hi)), S.lastClosed.c);
        const L = W * 0.45, Rr = W - EDGE - 10, T = Hh * 0.35, B = Hh - EDGE - 10; bs = (Rr - L) / (steps.length + 1);
        xOf = k => L + k * bs; yOf = v => B - (v - lo) / (hi - lo || 1) * (B - T); mode = "own scale";
      }
      // the spread of the look-alikes (middle half), then the median candles
      // the card goes to whichever end of the glass the path is not at (never over the drawn candles)
      const ys = p.steps.map(s => yOf(s.c)), midY = ys.slice().sort((a, b) => a - b)[ys.length >> 1], atTop = midY > Hh * 0.55;
      card.classList.toggle("top", atTop); det.classList.toggle("down", atTop);
      const cb = card.getBoundingClientRect(), bottom = atTop ? Hh - EDGE : cb.height ? cb.top - 4 : Hh - EDGE, topY = atTop && cb.height ? cb.bottom + 4 : EDGE - 2;
      g.save(); g.beginPath(); g.roundRect ? g.roundRect(EDGE - 2, topY, W - 2 * EDGE + 4, bottom - topY, 14) : g.rect(EDGE, topY, W - 2 * EDGE, bottom - topY); g.clip();
      const st = p.steps;
      g.beginPath(); g.moveTo(xOf(0), yOf(S.lastClosed.c)); st.forEach((s, k) => g.lineTo(xOf(k + 1), yOf(s.hi))); for (let k = st.length - 1; k >= 0; k--) g.lineTo(xOf(k + 1), yOf(st[k].lo)); g.closePath();
      const gb = g.createLinearGradient(xOf(0), 0, xOf(st.length), 0); gb.addColorStop(0, "rgba(10,132,255,.20)"); gb.addColorStop(1, "rgba(10,132,255,.06)"); g.fillStyle = gb; g.fill();
      const cw = Math.max(3, Math.min(16, bs * 0.7));
      st.forEach((s, k) => { const x = xOf(k + 1), up = s.c >= s.o, col = up ? [48, 209, 88] : [255, 69, 58], a = Math.max(0.35, 0.95 - k * 0.012);
        g.strokeStyle = `rgba(${col},${a})`; g.lineWidth = 1; g.beginPath(); g.moveTo(Math.round(x) + 0.5, yOf(s.h)); g.lineTo(Math.round(x) + 0.5, yOf(s.l)); g.stroke();
        const y1 = yOf(Math.max(s.o, s.c)), y2 = yOf(Math.min(s.o, s.c)), hgt = Math.max(1, y2 - y1);
        g.fillStyle = `rgba(${col},${a * 0.45})`; g.fillRect(x - cw / 2, y1, cw, hgt); g.strokeRect(Math.round(x - cw / 2) + 0.5, Math.round(y1) + 0.5, Math.round(cw), Math.round(hgt)); });
      // the median line through the closes, glowing
      g.shadowColor = "rgba(10,132,255,.55)"; g.shadowBlur = 6; g.strokeStyle = "rgba(10,132,255,.85)"; g.lineWidth = 1.4; g.setLineDash([4, 3]);
      g.beginPath(); g.moveTo(xOf(0), yOf(S.lastClosed.c)); st.forEach((s, k) => g.lineTo(xOf(k + 1), yOf(s.c))); g.stroke(); g.setLineDash([]); g.shadowBlur = 0;
      g.fillStyle = "#0a84ff"; g.beginPath(); g.arc(xOf(0), yOf(S.lastClosed.c), 3, 0, 7); g.fill();
      // the call's levels, when there is one
      const c = S.call;
      if (c && (c.side === "SHORT" || c.side === "LONG")) for (const [v, lab, col] of [[c.entry, "entry", "#0a84ff"], [c.stop, "stop", "#ff453a"], [c.target, "target", "#30d158"]]) {
        if (v == null) continue; const y = yOf(v); g.strokeStyle = col; g.setLineDash([6, 4]); g.beginPath(); g.moveTo(xOf(0), y); g.lineTo(W - EDGE, y); g.stroke(); g.setLineDash([]);
        g.font = "600 10px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; g.fillStyle = col; g.fillText(`${lab} ${fmt(v)}`, W - EDGE - 6 - g.measureText(`${lab} ${fmt(v)}`).width, y - 3); }
      // the end label
      const last = st[st.length - 1], mv = (last.c / S.lastClosed.c - 1) * 100, lx0 = xOf(st.length) + 6, ly = Math.max(topY + 14, Math.min(bottom - 6, yOf(last.c)));
      const label = `${mv >= 0 ? "+" : ""}${mv.toFixed(2)}% · ${st.length} candles${mode === "own scale" ? " · own scale" : ""}`;
      g.font = "600 10.5px -apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif"; const tw = g.measureText(label).width, lx = Math.max(EDGE + 6, Math.min(lx0, W - EDGE - 10 - tw));
      g.fillStyle = "rgba(255,255,255,.88)"; g.beginPath(); (g.roundRect ? g.roundRect(lx - 5, ly - 12, tw + 10, 17, 8.5) : g.rect(lx - 5, ly - 12, tw + 10, 17)); g.fill();
      g.fillStyle = mv >= 0 ? "#1f9a46" : "#d70015"; g.fillText(label, lx, ly);
      g.restore();
      S.drawn = { mode, n: st.length, x0: xOf(0), x1: xOf(st.length), bs, yLast: yOf(S.lastClosed.c), firstX: xOf(1) };
    }
    run();
    return api;
  }
  const CSS = `
    *{box-sizing:border-box}body{font:12px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif;color:#1d1d1f}
    .cv{position:absolute;left:0;top:0;transition:opacity .25s}.moving .cv{opacity:.25}
    .card{position:absolute;left:${EDGE + 4}px;right:${EDGE + 4}px;bottom:${EDGE + 4}px;padding:6px 9px 6px;border-radius:12px;
      background:rgba(255,255,255,.80);box-shadow:0 2px 10px rgba(0,0,0,.10),inset 0 1px 0 rgba(255,255,255,.9),0 0 0 .5px rgba(0,0,0,.10);animation:in .5s cubic-bezier(.22,1,.36,1) both}
    .card.top{bottom:auto;top:${EDGE + 4}px}.det.down{top:${EDGE + 64}px;bottom:${EDGE + 4}px}
    @keyframes in{from{opacity:0;transform:translateY(6px) scale(.98)}to{opacity:1;transform:none}}
    .l1{display:flex;align-items:center;gap:6px;white-space:nowrap;overflow:hidden}.nm{font-weight:700;font-size:13px}.tf{font-weight:600;color:#6e6e73}
    .callp .side{font-size:11px;padding:1px 6px;border-radius:6px;background:rgba(0,0,0,.06)}.callp .side.d{background:rgba(255,69,58,.14)}.callp .side.u{background:rgba(48,209,88,.15)}
    .chips{display:flex;gap:3px;margin-left:auto}.chips i{font-style:normal;font-size:10px;font-weight:600;padding:1px 4px;border-radius:5px;background:rgba(0,0,0,.05)}
    .chips .u,.u{color:#1f9a46}.chips .d,.d{color:#d70015}.chips .f{color:#6e6e73}
    .tags{margin-top:4px;display:flex;gap:5px;align-items:center;white-space:nowrap;overflow:hidden}.more{font-size:10.5px;color:#6e6e73;flex:none}
    .tag{font-size:11px;font-weight:600;padding:1px 7px;border-radius:7px;overflow:hidden;text-overflow:ellipsis;min-width:0;display:block}
    .tag.up{background:rgba(48,209,88,.15);color:#1a7f3c}.tag.down{background:rgba(255,69,58,.14);color:#c4001a}.tag.flat{background:rgba(0,0,0,.06);color:#3a3a3c}
    .side{font-size:13px;letter-spacing:.02em;font-weight:700}.side.n{color:#3a3a3c}.side.d{color:#d70015}.side.u{color:#1f9a46}
    .det{position:absolute;left:${EDGE + 4}px;right:${EDGE + 4}px;top:${EDGE + 4}px;bottom:${EDGE + 64}px;overflow:auto;padding:9px 11px;border-radius:13px;background:rgba(255,255,255,.93);
      box-shadow:0 6px 24px rgba(0,0,0,.16),0 0 0 .5px rgba(0,0,0,.10);opacity:0;transform:translateY(8px) scale(.98);transition:opacity .3s,transform .4s cubic-bezier(.22,1,.36,1);pointer-events:none}
    .open .det{opacity:1;transform:none}.det>div{margin-bottom:6px}.det .tagsall{display:flex;flex-direction:column;gap:3px}.det .tag{white-space:normal;width:fit-content}
    .why{font-size:11px;color:#48484a;margin-top:1px}.path,.wh,.su{font-size:11px;color:#3a3a3c}.wh b{font-weight:700}
    .foot{font-size:9.5px;color:#8e8e93}.foot a{color:#0a84ff}
    .msg{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);padding:7px 14px;border-radius:999px;background:rgba(28,28,30,.62);color:#fff;font-size:12px;font-weight:500;
      white-space:nowrap;opacity:0;transition:opacity .3s;pointer-events:none;max-width:calc(100% - 40px);overflow:hidden;text-overflow:ellipsis}
    .msg.on{opacity:1}.msg.err{white-space:normal;text-align:center;border-radius:14px;background:rgba(215,0,21,.78)}`;
  const API = { LENS_BUILD, PATHEVAL, mount, grid, tags, liquidation, btcSetups, evalCell };
  root.Lens = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);
