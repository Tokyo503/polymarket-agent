"""Paper-trading Polymarket agent: earn your keep or shut yourself down.

    python agent.py              # one cycle
    python agent.py --loop       # a cycle every CYCLE_MINUTES until the agent dies
    python agent.py --mock       # pipeline test with fake estimates and no API calls (separate state file)
    python agent.py --focus politics,economy   # only these market categories
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone

import requests

import alerts
import arbitrage
import config
import dashboard
import ledger
import opportunity_log
import polymarket
from ledger import log

CONF_RANK = {"low": 0, "medium": 1, "high": 2}
MIN_STAKE = 0.50
ANALYSIS_RESERVE = 0.40   # cash kept aside so the agent can afford its next thought


def _resolved(m):
    """None if still open, else True/False for YES."""
    if m and m["closed"] and (m["yes_price"] >= 0.99 or m["yes_price"] <= 0.01):
        return m["yes_price"] >= 0.99
    return None


def settle_and_mark(s):
    still_open = []
    for p in s["positions"]:
        legs = p["legs"] if p.get("kind") == "arb" else [{"market_id": p["market_id"], "side": p["side"]}]
        try:
            ms = [polymarket.get(l["market_id"]) for l in legs]
        except Exception as e:  # network hiccup: keep the position, try next cycle
            log(s, f"could not refresh {p.get('question', p.get('event'))[:40]}: {e}")
            still_open.append(p)
            continue
        if any(m is None for m in ms):
            still_open.append(p)
            continue
        outcomes = [_resolved(m) for m in ms]
        if all(o is not None for o in outcomes):
            # per share (or per basket): $1 for every leg whose side won
            per_share = sum(1.0 for l, o in zip(legs, outcomes) if o == (l["side"] == "YES"))
            payout = p["shares"] * per_share
            s["cash"] += payout
            pnl = payout - p["stake"]
            p.update(closed_at=ledger.now(), payout=round(payout, 4), pnl=round(pnl, 4),
                     result="WIN" if pnl >= 0 else "LOSS")
            s["closed"].append(p)
            log(s, f"SETTLED {p['result']} {p.get('kind', 'bet')} {p['side']} "
                   f"'{p.get('question', p.get('event', ''))[:60]}' pnl {pnl:+.2f}")
            alerts.add(s.get("profile", "?"), f"حُسمت صفقة **{p.get('question', p.get('event', ''))[:70]}**: "
                                              f"{'ربح' if pnl >= 0 else 'خسارة'} {pnl:+.2f}$ (المبلغ {p['stake']:.2f}$)")
        else:
            p["mark"] = sum(m["yes_price"] if l["side"] == "YES" else 1 - m["yes_price"]
                            for l, m in zip(legs, ms))
            still_open.append(p)
    s["positions"] = still_open


def check_basket_coverage(s):
    """A sum-of-prices basket is riskless only while it holds every outcome. Polymarket can add
    outcomes to an event later (a new candidate, a new range); then the basket no longer covers
    everything. Alert once per position when that happens."""
    for p in s["positions"]:
        if p.get("arb_kind") != "negrisk" or p.get("coverage_alerted"):
            continue
        try:
            e = requests.get(f"https://gamma-api.polymarket.com/events/{p['event_id']}", timeout=30).json()
        except Exception:
            continue
        held = {l["market_id"] for l in p["legs"]}
        extra = []
        for m in e.get("markets") or []:
            if str(m["id"]) in held:
                continue
            try:
                yes_price = float(json.loads(m.get("outcomePrices") or "[]")[0])
            except (ValueError, IndexError, TypeError):
                yes_price = None
            if not (m.get("closed") and yes_price == 0.0):  # an outcome already resolved NO is harmless
                extra.append(m.get("groupItemTitle") or m.get("question", "?"))
        if extra or e.get("negRiskAugmented"):
            p["coverage_alerted"] = ledger.now()
            log(s, f"COVERAGE BROKEN on '{p['event'][:50]}': new outcomes {extra[:5]}")
            alerts.add(s.get("profile", "?"),
                       f"تحذير: حدث **{p['event'][:70]}** أضاف خيارات جديدة ({'، '.join(extra[:5])}). "
                       f"صفقة المراجحة عليه ({p['stake']:.2f}$) لم تعد مضمونة.")


def run_arbitrage(s):
    """Free money check: no Claude calls, so it runs even when the thinking budget is spent."""
    if not config.ARB_ENABLED:
        return
    try:
        opps, st = arbitrage.scan(min_profit_pct=0.0)
    except Exception as e:
        log(s, f"arbitrage scan failed: {type(e).__name__}: {e}")
        return

    def annualized(o):
        return (1 + o["profit_pct"]) ** (365 / max(o["days_to_end"], 1)) - 1

    held = {p.get("arb_key") or p.get("event_id") for p in s["positions"]}
    held_markets = {l["market_id"] for p in s["positions"] for l in p.get("legs", [])}
    usable, suspicious = [], []
    for o in opps:
        if o["profit_pct"] > config.ARB_MAX_PROFIT_PCT:
            suspicious.append(o)
        elif (o["profit_pct"] >= config.ARB_MIN_PROFIT_PCT and 0 < o["days_to_end"] <= config.ARB_MAX_DAYS
              and annualized(o) >= config.ARB_MIN_ANNUALIZED
              and o["max_baskets_top_of_book"] >= config.ARB_MIN_DEPTH_BASKETS
              and o["key"] not in held and o["event_id"] not in held
              and not held_markets & {l["market_id"] for l in o["legs"]}):
            usable.append(o)
    opportunity_log.record(opps, {o["key"] for o in usable})
    log(s, f"arbitrage: {st['negrisk']} multi-outcome events + {st['ladders']} ladders "
           f"({st['ladder_pairs']} pairs), {len(opps)} gaps >= 0%, {len(usable)} usable")
    for o in suspicious[:3]:
        log(s, f"SUSPICIOUS gap {o['profit_pct']:+.1%} on '{o['event'][:50]}' ({o['kind']}): not traded, "
               f"likely a parsing or rules surprise")
    for o in usable:
        budget = min(config.ARB_MAX_PCT * ledger.equity(s), s["cash"] - ANALYSIS_RESERVE,
                     o["max_baskets_top_of_book"] * o["cost"])
        if budget < MIN_STAKE:
            break
        baskets = budget / o["cost"]
        s["cash"] -= budget
        what = ("Sum-of-prices arbitrage" if o["kind"] == "negrisk" else
                "Ladder arbitrage (" + " + ".join(f"{l['side']} {l['title']}" for l in o["legs"]) + ")")
        s["positions"].append({
            "kind": "arb", "arb_kind": o["kind"], "arb_key": o["key"], "event_id": o["event_id"],
            "event": o["event"], "question": o["event"],
            "url": f"https://polymarket.com/event/{o['slug']}", "side": o["side"],
            "legs": [{"market_id": l["market_id"], "side": l["side"], "title": l["title"]} for l in o["legs"]],
            "stake": round(budget, 2), "shares": round(baskets, 4), "entry_price": o["cost"],
            "edge": o["profit_pct"], "est_prob": None, "end_date": None, "opened_at": ledger.now(),
            "reasoning": f"{what}: {o['n_legs']} legs cost {o['cost']:.4f} incl. {o['fees']:.4f} fees, "
                         f"pay at least {o['payout']:.0f} at resolution "
                         f"({o['profit_pct']:+.2%}, {o['days_to_end']} days)."})
        log(s, f"ARB {o['kind']} ${budget:.2f} on '{o['event'][:50]}' locks {o['profit_pct']:+.2%} "
               f"in {o['days_to_end']}d")
        kind_ar = {"negrisk": "مجموع أسعار", "ladder": "تسلسل", "duplicate": "سؤال مكرر"}[o["kind"]]
        alerts.add(s.get("profile", "?"),
                   f"صفقة مراجحة جديدة ({kind_ar}) على **{o['event'][:70]}**: {budget:.2f}$، ربح مقفل "
                   f"{o['profit_pct']:+.2%} خلال {o['days_to_end']:.0f} يومًا. الأرجل: "
                   + "، ".join(f"{l['side']} {l['title'][:30]}" for l in o["legs"][:4])
                   + f" — https://polymarket.com/event/{o['slug']}")


def evaluate_forecasts(s, limit=20):
    """Once analysed markets resolve, score market price vs single sample vs ensemble median (Brier)."""
    now = datetime.now(timezone.utc)
    todo = [a for a in s["analyses"] if "est_prob" in a and "outcome" not in a and a.get("end_date")
            and datetime.fromisoformat(a["end_date"].replace("Z", "+00:00")) < now][:limit]
    for a in todo:
        try:
            o = _resolved(polymarket.get(a["market_id"]))
        except Exception:
            continue
        if o is not None:
            a["outcome"] = 1 if o else 0


def candidates(s, markets):
    held = {p["market_id"] for p in s["positions"] if "market_id" in p}
    held |= {l["market_id"] for p in s["positions"] for l in p.get("legs", [])}
    now = datetime.now(timezone.utc)
    screen_cutoff = now - timedelta(hours=config.REANALYZE_AFTER_HOURS)
    deep_cutoff = now - timedelta(days=config.REANALYZE_MAX_DAYS)
    # screened-out markets: skip for a day. Deep-analysed markets: skip until the price
    # moves REANALYZE_MIN_MOVE from where it was at the last analysis (or the memory expires).
    recent, last_deep_price = set(), {}
    for a in s["analyses"]:
        at = datetime.fromisoformat(a["at"])
        if a.get("screened_out"):
            if at > screen_cutoff:
                recent.add(a["market_id"])
        elif at > deep_cutoff:
            last_deep_price[a["market_id"]] = a["yes_price"]
    lo, hi = config.PRICE_RANGE
    inc, exc = set(config.INCLUDE_TAGS), set(config.EXCLUDE_TAGS)
    out = []
    for m in markets:
        tags = set(m["tags"])
        if (inc and not tags & inc) or tags & exc:
            continue
        d = polymarket.days_to_end(m)
        last = last_deep_price.get(m["id"])
        if last is not None and abs(m["yes_price"] - last) < config.REANALYZE_MIN_MOVE:
            continue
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


def free_gate(s, now=None):
    """Free forecaster pacing: '' when it may think now, else why not. Pure apart from reading s."""
    now = now or datetime.now(timezone.utc)
    last = s.get("free_last_think")
    if last and now - datetime.fromisoformat(last) < timedelta(minutes=config.FREE_MIN_GAP_MIN):
        return "free forecaster: thought less than an hour ago, waiting"
    today = now.strftime("%Y-%m-%d")
    done = sum(1 for a in s["analyses"] if not a.get("screened_out") and a["at"][:10] == today)
    if done >= config.FREE_MAX_ESTIMATES_PER_DAY:
        return f"free forecaster: daily limit of {config.FREE_MAX_ESTIMATES_PER_DAY} analyses reached"
    return ""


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

    evaluate_forecasts(s)
    check_basket_coverage(s)
    run_arbitrage(s)
    if brain is None:  # free mode
        return

    if getattr(config, "FREE_BRAIN", False):
        wait = free_gate(s)
        if wait:
            print(wait)
            return
        s["free_last_think"] = ledger.now()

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
        if "credit balance" in str(e):
            log(s, "the Anthropic account is out of credit: top up at console.anthropic.com/settings/billing "
                   "(arbitrage and position tracking keep running meanwhile)")
        if type(e).__name__ == "AuthenticationError":
            log(s, "the Anthropic API rejected ANTHROPIC_API_KEY: check the secret holds the full "
                   "sk-ant-api03-... key, with no spaces, and that the key is active and has credit")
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
        rec.update(est_prob=est["probability"], confidence=est["confidence"], end_date=m["end_date"],
                   samples=est.get("samples"), spread=est.get("spread"),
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
    ap.add_argument("--profile", help="run one of the agents in profiles.py (own state file and settings)")
    ap.add_argument("--settle-only", action="store_true",
                    help="only settle and re-price open positions (for retired agents)")
    ap.add_argument("--free", action="store_true",
                    help="no Claude calls: arbitrage and position tracking only (automatic without ANTHROPIC_API_KEY)")
    args = ap.parse_args()
    if args.profile:
        import profiles
        profiles.apply(args.profile, config)
        os.makedirs("state", exist_ok=True)
    if args.focus:
        config.INCLUDE_TAGS = [x.strip().lower() for x in args.focus.split(",") if x.strip()]
    if args.exclude is not None:
        config.EXCLUDE_TAGS = [x.strip().lower() for x in args.exclude.split(",") if x.strip()]
    if args.mock:
        from brain import MockBrain
        brain = MockBrain()
        if args.profile:
            config.STATE_FILE = config.STATE_FILE.replace(".json", ".mock.json")
            config.DASHBOARD_FILE = config.DASHBOARD_FILE.replace(".html", ".mock.html")
        else:
            config.STATE_FILE, config.DASHBOARD_FILE = "state.mock.json", "dashboard.mock.html"
    elif getattr(config, "FREE_BRAIN", False) and not args.free:
        from brain_free import FreeBrain, available
        brain = FreeBrain() if available() else None
        if brain is None:
            print("freecast: GEMINI_FREE_API_KEY / GROQ_API_KEY not set, so it only tracks positions")
    elif args.free or getattr(config, "FREE", False) or not os.environ.get("ANTHROPIC_API_KEY"):
        brain = None
        print("free mode: no ANTHROPIC_API_KEY (or --free), so arbitrage and position tracking only")
    else:
        from brain import ClaudeBrain
        brain = ClaudeBrain()

    while True:
        s = ledger.load()
        if s["status"] == "dead":
            print("Agent is shut down. Delete state.json to start a new life.")
            return
        try:
            if args.settle_only:
                settle_and_mark(s)
            else:
                cycle(s, brain)
        finally:
            s.setdefault("equity_history", []).append([ledger.now(), round(ledger.equity(s), 4)])
            s["equity_history"] = s["equity_history"][-2000:]
            ledger.save(s)
            dashboard.render(s, mock=args.mock, free=brain is None)
        print(f"equity ${ledger.equity(s):.2f}  cash ${s['cash']:.2f}  api spent ${s['api_cost_total']:.2f}")
        if not args.loop or s["status"] == "dead":
            return
        time.sleep(config.CYCLE_MINUTES * 60)


if __name__ == "__main__":
    main()
