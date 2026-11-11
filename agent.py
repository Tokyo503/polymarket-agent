"""Paper-trading Polymarket agent: earn your keep or shut yourself down.

    python agent.py              # one cycle
    python agent.py --loop       # a cycle every CYCLE_MINUTES until the agent dies
    python agent.py --mock       # pipeline test with fake estimates and no API calls (separate state file)
    python agent.py --focus politics,economy   # only these market categories
"""
import argparse
import time
from datetime import datetime, timedelta, timezone

import config
import dashboard
import ledger
import polymarket
from ledger import log

CONF_RANK = {"low": 0, "medium": 1, "high": 2}
MIN_STAKE = 0.50
ANALYSIS_RESERVE = 0.40   # cash kept aside so the agent can afford its next thought


def settle_and_mark(s):
    still_open = []
    for p in s["positions"]:
        try:
            m = polymarket.get(p["market_id"])
        except Exception as e:  # network hiccup: keep the position, try next cycle
            log(s, f"could not refresh {p['market_id']}: {e}")
            still_open.append(p)
            continue
        if m is None:
            still_open.append(p)
            continue
        yes = m["yes_price"]
        if m["closed"] and (yes >= 0.99 or yes <= 0.01):
            won = (yes >= 0.99) == (p["side"] == "YES")
            payout = p["shares"] if won else 0.0
            s["cash"] += payout
            p.update(closed_at=ledger.now(), payout=payout, pnl=payout - p["stake"],
                     result="WIN" if won else "LOSS")
            s["closed"].append(p)
            log(s, f"SETTLED {p['result']} {p['side']} '{p['question'][:60]}' pnl {p['pnl']:+.2f}")
        else:
            p["mark"] = yes if p["side"] == "YES" else 1 - yes
            still_open.append(p)
    s["positions"] = still_open


def candidates(s, markets):
    held = {p["market_id"] for p in s["positions"]}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=config.REANALYZE_AFTER_HOURS)
    recent = {a["market_id"] for a in s["analyses"]
              if datetime.fromisoformat(a["at"]) > cutoff}
    lo, hi = config.PRICE_RANGE
    inc, exc = set(config.INCLUDE_TAGS), set(config.EXCLUDE_TAGS)
    out = []
    for m in markets:
        tags = set(m["tags"])
        if (inc and not tags & inc) or tags & exc:
            continue
        d = polymarket.days_to_end(m)
        if (m["id"] in held or m["id"] in recent or d is None
                or not (config.MIN_DAYS_TO_END <= d <= config.MAX_DAYS_TO_END)
                or not (lo <= m["yes_price"] <= hi)
                or m["liquidity"] < config.MIN_LIQUIDITY
                or m["volume_24h"] < config.MIN_VOLUME_24H
                or m["best_bid"] is None or m["best_ask"] is None
                or m["best_ask"] - m["best_bid"] > config.MAX_SPREAD):
            continue
        out.append(m)
    return out


def spent_today(s):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return s.setdefault("daily_spend", {}).get(today, 0.0)


def charge(s, cost, searches=0):
    """The agent pays for its own thinking."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    s["cash"] -= cost
    s["api_cost_total"] += cost
    s["searches_total"] += searches
    d = s.setdefault("daily_spend", {})
    d[today] = d.get(today, 0.0) + cost
    for k in sorted(d)[:-14]:
        del d[k]


def deep_budget(s):
    if spent_today(s) >= config.MAX_API_SPEND_PER_DAY:
        return 0
    if ledger.equity(s) < config.SURVIVAL_EQUITY_PCT * config.STARTING_BALANCE:
        return 1
    return config.ANALYZE_PER_CYCLE


def decide(s, m, est):
    """Return a trade dict or None. Buying at the ask, so the spread counts against the edge."""
    p = est["probability"]
    yes_px, no_px = m["best_ask"], 1 - m["best_bid"]
    # all-in cost per share: ask price + Polymarket taker fee
    yes_cost = yes_px + polymarket.taker_fee_per_share(m, yes_px)
    no_cost = no_px + polymarket.taker_fee_per_share(m, no_px)
    edge_yes, edge_no = p - yes_cost, (1 - p) - no_cost
    side, price, edge, prob = (("YES", yes_cost, edge_yes, p) if edge_yes >= edge_no
                               else ("NO", no_cost, edge_no, 1 - p))
    if edge <= config.MIN_EDGE or CONF_RANK.get(est["confidence"], 0) < CONF_RANK[config.MIN_CONFIDENCE]:
        return None, edge
    eq = ledger.equity(s)
    kelly = (prob - price) / (1 - price)
    stake = min(config.MAX_POSITION_PCT * eq, kelly / 4 * eq, s["cash"] - ANALYSIS_RESERVE)
    if stake < MIN_STAKE:
        return None, edge
    return {"market_id": m["id"], "question": m["question"], "url": polymarket.url(m),
            "side": side, "entry_price": round(price, 4), "fee_rate": m.get("fee_rate", 0.0), "stake": round(stake, 2),
            "shares": round(stake / price, 4), "est_prob": round(prob, 3), "edge": round(edge, 3),
            "end_date": m["end_date"], "opened_at": ledger.now(),
            "reasoning": est["reasoning"]}, edge


def cycle(s, brain):
    s["cycles"] += 1
    settle_and_mark(s)

    if ledger.equity(s) <= ANALYSIS_RESERVE and not s["positions"]:
        s["status"] = "dead"
        log(s, "Balance exhausted. Shutting myself down.")
        return
    if s["cash"] < ANALYSIS_RESERVE + MIN_STAKE:
        log(s, f"cash ${s['cash']:.2f} too low to think; waiting for open positions to settle")
        return

    budget = deep_budget(s)
    if budget == 0:
        log(s, f"daily thinking budget ${config.MAX_API_SPEND_PER_DAY:.2f} used up; only tracking positions today")
        return

    markets = polymarket.scan(config.SCAN_LIMIT)
    cands = candidates(s, markets)
    log(s, f"cycle {s['cycles']}: scanned {len(markets)} binary markets, {len(cands)} pass filters"
           + (" [survival mode]" if budget < config.ANALYZE_PER_CYCLE else ""))
    if not cands:
        return

    batch = cands[:config.SCREEN_BATCH]
    try:
        scores, cost = brain.screen(batch)
    except Exception as e:
        log(s, f"screening failed: {type(e).__name__}: {e}")
        return
    charge(s, cost)
    picks = sorted((m for m in batch if scores.get(m["id"], 0) >= config.SKIP_SCREEN_SCORE_BELOW),
                   key=lambda m: -scores[m["id"]])[:budget]
    now = ledger.now()
    for m in batch:  # markets the screener rejected are not re-screened for a day
        if m not in picks:
            s["analyses"].append({"at": now, "market_id": m["id"], "question": m["question"],
                                  "url": polymarket.url(m), "yes_price": m["yes_price"],
                                  "cost": 0.0, "screen_score": scores.get(m["id"], 0), "screened_out": True})
    log(s, f"screened {len(batch)} markets for ${cost:.4f}; {len(picks)} worth a deep look")

    for m in picks:
        if s["cash"] < ANALYSIS_RESERVE + MIN_STAKE or spent_today(s) >= config.MAX_API_SPEND_PER_DAY:
            break
        try:
            est, cost, searches = brain.estimate(m)
        except Exception as e:
            log(s, f"analysis failed for '{m['question'][:50]}': {type(e).__name__}: {e}")
            break
        charge(s, cost, searches)
        rec = {"at": ledger.now(), "market_id": m["id"], "question": m["question"],
               "url": polymarket.url(m), "yes_price": m["yes_price"], "cost": round(cost, 4),
               "screen_score": scores.get(m["id"])}
        if est is None:
            rec["note"] = "no usable estimate"
            s["analyses"].append(rec)
            log(s, f"no estimate for '{m['question'][:60]}' (cost ${cost:.3f})")
            continue
        trade, edge = decide(s, m, est)
        rec.update(est_prob=est["probability"], confidence=est["confidence"],
                   edge=round(edge, 3), reasoning=est["reasoning"], traded=bool(trade))
        s["analyses"].append(rec)
        if trade:
            s["cash"] -= trade["stake"]
            s["positions"].append(trade)
            log(s, f"BUY {trade['side']} ${trade['stake']:.2f} @ {trade['entry_price']:.3f} "
                   f"'{m['question'][:60]}' edge {edge:+.1%} (thought cost ${cost:.3f})")
        else:
            log(s, f"pass '{m['question'][:60]}' market {m['yes_price']:.2f} vs mine "
                   f"{est['probability']:.2f} ({est['confidence']}), best edge {edge:+.1%}, cost ${cost:.3f}")
    s["analyses"] = s["analyses"][-3000:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--focus", help="only these Polymarket tags, comma separated, e.g. politics,economy")
    ap.add_argument("--exclude", help="skip these tags, comma separated (replaces the default)")
    args = ap.parse_args()
    if args.focus:
        config.INCLUDE_TAGS = [x.strip().lower() for x in args.focus.split(",") if x.strip()]
    if args.exclude is not None:
        config.EXCLUDE_TAGS = [x.strip().lower() for x in args.exclude.split(",") if x.strip()]
    if args.mock:
        from brain import MockBrain
        brain = MockBrain()
        config.STATE_FILE, config.DASHBOARD_FILE = "state.mock.json", "dashboard.mock.html"
    else:
        from brain import ClaudeBrain
        brain = ClaudeBrain()

    while True:
        s = ledger.load()
        if s["status"] == "dead":
            print("Agent is shut down. Delete state.json to start a new life.")
            return
        try:
            cycle(s, brain)
        finally:
            s.setdefault("equity_history", []).append([ledger.now(), round(ledger.equity(s), 4)])
            s["equity_history"] = s["equity_history"][-2000:]
            ledger.save(s)
            dashboard.render(s, mock=args.mock)
        print(f"equity ${ledger.equity(s):.2f}  cash ${s['cash']:.2f}  api spent ${s['api_cost_total']:.2f}")
        if not args.loop or s["status"] == "dead":
            return
        time.sleep(config.CYCLE_MINUTES * 60)


if __name__ == "__main__":
    main()
