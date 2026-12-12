# READ-ONLY probe of the bot laptop's TradingView page with the Tradovate (Lucid) broker connected, before the futures venue
#   presses anything (rule 12: read the page, never guess). It clicks NOTHING unless --ticket is given; --ticket presses only
#   the order panel's side control so the ticket shows (no order is sent by that), reads it, and leaves it open.
#   python3 x/tvfut_probe.py [--ticket]    -> prints a summary; the full dump goes to $X_TMP/tvfut-probe.json
# What it reports: the page's broker and account words, every page_words key of accounts.lucid and how many controls each
#   candidate matches (the venue uses only a candidate that matches exactly ONE), the tables' headers, the captions with
#   numbers (balance), the chart's symbol via TradingViewApi, and the contract the venue would trade today.
import json, os, re, sys, time, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, tvfut

def main(argv):
    S = core.settings(); v = tvfut.LucidTV(S, press=False); W = v.W; out = {"at": core.athens().strftime("%Y-%m-%d %H:%M"), "host": v.host}
    try: out["ping"] = v.wake()
    except Exception as e: print(f"the TradingView tab does not answer on {v.host}: {e}"); return 2
    body = v.pg.read("body", max=60000); out["body_head"] = body[:4000]
    out["panel"] = v.panel()
    out["chart"] = v.chart_symbol()
    if "--ticket" in argv:
        try: v.open_ticket("buy"); time.sleep(1.0); out["opened_ticket"] = True
        except Exception as e: out["opened_ticket"] = f"could not open the ticket: {e}"
    js = r"""JSON.stringify((() => {
      const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
      const txt = (e) => (e.innerText || e.textContent || e.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().slice(0, 80);
      const d = (e) => ({tag: e.tagName.toLowerCase(), text: txt(e), aria: e.getAttribute('aria-label'), name: e.getAttribute('data-name'), qa: e.getAttribute('data-qa-id'),
                          role: e.getAttribute('role'), type: e.getAttribute('type'), value: 'value' in e && e.tagName !== 'BUTTON' ? String(e.value).slice(0, 40) : undefined,
                          checked: e.type === 'checkbox' ? e.checked : undefined});
      const panel = document.querySelector('[data-name=order-panel]');
      return {
        named: [...document.querySelectorAll('[data-name],[data-qa-id]')].filter(shown).slice(0, 600).map(d),
        inputs: [...document.querySelectorAll('input,select,textarea')].filter(shown).map(d),
        dialogs: [...document.querySelectorAll('[role=dialog],[role=alertdialog]')].filter(shown).map((x) => txt(x)),
        order_panel: panel ? {text: (panel.innerText || '').slice(0, 2000), controls: [...panel.querySelectorAll('button,[role=button],[role=tab],[role=switch],input,label,span')].filter(shown).slice(0, 300).map(d)} : null,
      };
    })())"""
    try: out["dom"] = v.ev(js, "read the page's controls", 30)
    except Exception as e: out["dom"] = {"error": str(e)}
    try: out["tables"] = v.pg.tables()
    except Exception as e: out["tables"] = {"error": str(e)}
    try: out["values"] = v.pg.values()
    except Exception as e: out["values"] = {"error": str(e)}
    words = {}
    for k, val in W.items():
        if k.startswith("_") or k in ("broker", "paper_broker", "ticket", "dialog") or not isinstance(val, (list, str)): continue
        if not any(isinstance(c, str) and c.startswith("css:") for c in (val if isinstance(val, list) else [val])) and k not in (
                "open_panel", "market_tab", "buy_button", "sell_button", "place", "quantity", "tp_switch", "sl_switch", "tp_price", "sl_price"): continue
        try: words[k] = v.find(k, within=W["ticket"] if k not in ("open_panel", "dialog_any") else None)
        except Exception as e: words[k] = {"error": str(e)}
    out["page_words"] = words
    day = dt.datetime.fromtimestamp(core.now_s(), tvfut.NY).date()
    out["contracts_today"] = {r: tvfut.contract(v.acct, r, day) for r in ("MGC", "MNQ")}
    p = core.tmp("tvfut-probe.json"); json.dump(out, open(p, "w"), indent=1, default=str)
    core.journal("futures", "probe", host=v.host, panel=out["panel"], chart=out["chart"], found={k: bool(x and x.get("n") == 1) for k, x in words.items()},
                 tables=[t.get("headers") for t in (out["tables"].get("tables") or [])] if isinstance(out["tables"], dict) else None, file=p)
    print(f"page {out['ping'].get('url')} build {out['ping'].get('build')}")
    print(f"broker shown: {out['panel']['broker']} | account {out['panel']['account_id']} shown: {out['panel']['account']} | Paper Trading connected: {out['panel']['paper']}")
    print(f"chart: {out['chart']} | would trade: {out['contracts_today']}")
    for k, x in words.items(): print(f"  {k:<22} {'FOUND ' + repr(x.get('sel')) + ' ' + repr((x.get('text') or '')[:50]) if x and x.get('n') == 1 else 'not found'}")
    for t in (out["tables"].get("tables") or []) if isinstance(out["tables"], dict) else []: print(f"  table: {t.get('headers')} ({len(t.get('rows') or [])} rows)")
    print(f"full dump: {p}")
    return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
