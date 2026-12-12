# WHALE SPY: the proven wallets (btc-whales proven.json + the S/A tiers in tiers.json) and Alex's own insider watch list
# (x/insiders.json: add any address, one line). Public clearinghouseState only. Every change of a position worth more than
# whales.alert_min_usd is journaled as an alert; the net of the proven wallets per coin is the veto: no trade against >= $1M.
import json, os, time
import core, marketdata as M

def wallets(S):
    W = S["whales"]; out = {}
    try:
        for w in json.load(open(core.rootpath(W["proven_file"])))["wallets"]: out[w["a"].lower()] = dict(src="proven", name=w.get("name"))
    except Exception: pass
    try:
        for w in json.load(open(core.rootpath(W["tiers_file"])))["whales"]:
            if w.get("tier") in ("S", "A"): out.setdefault(w["a"].lower(), dict(src=f"tier {w['tier']}", name=None))
    except Exception: pass
    return out

def insiders(S):
    try: return {w["address"].lower(): dict(src="insider", name=w.get("name")) for w in json.load(open(core.rootpath(S["whales"]["insiders_file"])))["wallets"] if w.get("address")}
    except Exception: return {}

def read(addr):
    c = M.info({"type": "clearinghouseState", "user": addr}); out = {}
    for p in c.get("assetPositions", []):
        q = float(p["position"]["szi"]); v = float(p["position"].get("positionValue") or 0)
        if q: out[p["position"]["coin"]] = round(v if q > 0 else -v, 2)
    return out

class Spy:
    """tick(): read every watched wallet, journal changes, keep net $ per coin of the proven set for the veto."""
    def __init__(s, S):
        s.S = S; s.last = {}; s.net = None; s.at = 0; s.path = core.tmp("x-whales.json")
        try: d = json.load(open(s.path)); s.last = d["last"]; s.net = d["net"]; s.at = d["at"]
        except Exception: pass
    def tick(s, force=False):
        if not force and 0 <= core.now_s() - s.at < s.S["whales"]["every_s"]: return None
        proven = wallets(s.S); ins = insiders(s.S); net = {}; alerts = 0; read_ok = 0
        for a, meta in {**proven, **ins}.items():
            try: pos = read(a); read_ok += 1
            except Exception: continue
            old = s.last.get(a, {})
            for coin in set(pos) | set(old):
                dv = pos.get(coin, 0) - old.get(coin, 0)
                if a in s.last and abs(dv) >= s.S["whales"]["alert_min_usd"]:
                    core.journal("whales", "alert", wallet=a, src=meta["src"], name=meta.get("name"), coin=coin, change_usd=round(dv), now_usd=pos.get(coin, 0)); alerts += 1
            s.last[a] = pos
            if a in proven:
                for coin, v in pos.items(): net[coin] = net.get(coin, 0) + v
        if read_ok == 0: return core.status("whales", "no wallet readable (veto fails closed)")
        s.net = net; s.at = core.now_s()
        json.dump(dict(last=s.last, net=s.net, at=s.at), open(s.path, "w"))
        return core.status("whales", f"{read_ok} wallets, BTC net {net.get('BTC', 0) / 1e6:+.1f}M, {alerts} alerts")
    def veto(s, coin, side):
        """(ok, why). Fails closed: no fresh read = no trade."""
        if s.net is None or abs(core.now_s() - s.at) > 3 * s.S["whales"]["every_s"] + 60: return False, "whale read missing or stale (fails closed)"
        v = s.net.get(coin, 0); lim = s.S["whales"]["veto_usd"]
        if (side > 0 and v <= -lim) or (side < 0 and v >= lim): return False, f"proven whales are {v / 1e6:+.1f}M on {coin}, against the trade"
        return True, f"proven whales {v / 1e6:+.1f}M on {coin}"
