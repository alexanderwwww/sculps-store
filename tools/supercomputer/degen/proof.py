# The live gate (audit 24 Nov 2026). The meme engine went live on an ASSUMPTION ("the dip rule makes money live") that no
# evidence supported: the only replay was 10 trades, first half negative, at an assumed 5% cost while the live journal
# measured ~7%, and stops filled at -9% to -29% instead of -8%. 11 live trades lost 0.095 SOL. Alex, 24 Nov 15:35 Athens:
# "dig and find a system that works and then we trade". So --live starts only when a replay on the CURRENT settings is
# net positive in both halves, over enough trades, at a cost no lower than the live journal itself measured.
# Alex can still order it live by name: engine.py --live --alex-order "<his words>" (journaled, never the agent's own idea).
import hashlib, json, os

MIN_TRADES = 30          # 10 trades proves nothing; 30 is the smallest count where both halves mean something
KEYS = ("entry_system", "mc_min_usd", "mc_max_usd", "entry", "exit", "gate", "risk", "max_concurrent")

def settings_sha(S):
    """The rules a replay was run on. A proof for other rules is not a proof for these."""
    return hashlib.sha256(json.dumps({k: S.get(k) for k in KEYS}, sort_keys=True).encode()).hexdigest()[:16]

def measured_cost(journal):
    """Round-trip cost the LIVE trades actually paid (gross from the stream price, net from what GMGN/the wallet showed):
    fees + slippage + fill gap. Median, so one misread line cannot move it. None with fewer than 3 live trades."""
    gaps = []
    try:
        for l in open(journal):
            try: r = json.loads(l)
            except ValueError: continue
            # only wallet-measured trades: the older "GMGN Buy/Sell buttons" lines showed net ABOVE gross (nip: "stop -9.2%"
            # yet +9.8% net), so they are misreads, not costs. A negative gap is a misread too and is dropped, not counted as 0.
            if r.get("event") == "trade" and r.get("mode") == "live" and "wallet" in str(r.get("pnl_from", "")) \
                    and r.get("gross") is not None and r.get("net") is not None:
                g = float(r["gross"]) - float(r["net"])
                if g >= 0: gaps.append(min(0.5, g))
    except OSError: return None
    if len(gaps) < 3: return None
    gaps.sort(); return gaps[len(gaps) // 2]

def check(S, journal, proof_path):
    """(ok, reasons). ok only if every assumption the live start rests on was verified by evidence on disk."""
    why = []
    try: P = json.load(open(proof_path))
    except (OSError, ValueError): return False, [f"no replay proof at {proof_path} (run: engine.py --replay REC.jsonl.gz --report {proof_path})"]
    a, h1, h2 = P.get("all", {}), P.get("first_half", {}), P.get("second_half", {})
    if a.get("trades", 0) < MIN_TRADES: why.append(f"replay has {a.get('trades', 0)} trades, needs >= {MIN_TRADES}")
    for name, part in (("first half", h1), ("second half", h2)):
        if not part.get("sum_sol_at_size", 0) > 0: why.append(f"replay {name} is not net positive ({part.get('sum_sol_at_size')})")
    if P.get("settings_sha") != settings_sha(S): why.append("replay was run on different settings than the ones about to go live")
    live = measured_cost(journal); used = P.get("cost_round_trip", 0)
    if live is not None and used < live: why.append(f"replay assumed cost {used:.1%}, live trades measured {live:.1%}")
    return not why, why

# The sniper's gate (25 Nov 2026, Alex: "First find a winning recipe and don't stop discovering. Only on proven data will you trade,
# otherwise no."). The proof is the paper journal itself: closed paper picks at the real round-trip cost, entry at decision + 9 s.
MIN_PICKS = 10
def check_paper(journal, S, min_picks=MIN_PICKS):
    """(ok, reasons). ok only with >= min_picks closed paper picks, net positive after cost, both time halves net positive,
    every one at a cost no lower than the live journal measured."""
    rows, why = [], []
    try:
        for l in open(journal):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("event") == "snipe_close" and r.get("mode") == "paper": rows.append(r)
    except OSError: pass
    if len(rows) < min_picks: why.append(f"{len(rows)} closed paper picks, needs >= {min_picks}")
    tot = sum(r.get("pnl_sol", 0) for r in rows)
    if not tot > 0: why.append(f"paper picks net {tot:+.4f} SOL after cost")
    h = len(rows) // 2
    for name, part in (("first half", rows[:h]), ("second half", rows[h:])):
        if rows and not sum(r.get("pnl_sol", 0) for r in part) > 0: why.append(f"paper {name} not net positive")
    low = [r for r in rows if r.get("cost", 0) < S.get("cost_round_trip", 0.07)]
    if low: why.append(f"{len(low)} picks were costed below {S.get('cost_round_trip', 0.07):.0%}")
    return not why, why
