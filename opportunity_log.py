"""How long do arbitrage gaps last? Every scan records each gap it sees (after fees, any size).

A gap is 'open' while consecutive scans keep seeing it. When a scan no longer sees it, it is
closed with two lifetimes:
  lived_at_least = last seen - first seen                (both observed)
  lived_at_most  = first scan that missed it - first seen
The gap between them is the scan interval, so more frequent scans tighten the estimate.
Shared by all agents (one file), because the market is the same for everyone.
"""
import json
import os
from datetime import datetime, timezone

PATH = os.path.join("state", "cache", "opportunities.json")


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load():
    if os.path.exists(PATH):
        with open(PATH) as f:
            return json.load(f)
    return {"scans": [], "open": {}, "closed": []}


def record(opps, usable_keys=()):
    """Call once per scan with every gap found (profit >= 0 after fees)."""
    log, now = load(), _now()
    if log["scans"] and log["scans"][-1] == now:
        return log
    log["scans"] = (log["scans"] + [now])[-2000:]
    seen = set()
    for o in opps:
        k = o["key"]
        seen.add(k)
        e = log["open"].get(k)
        if e is None:
            e = log["open"][k] = {"key": k, "kind": o["kind"], "event": o["event"][:80], "first": now,
                                  "max_profit": o["profit_pct"], "max_depth": o["max_baskets_top_of_book"],
                                  "days_to_end": o["days_to_end"], "usable": False, "scans": 0}
        e["last"] = now
        e["scans"] += 1
        e["max_profit"] = max(e["max_profit"], o["profit_pct"])
        e["max_depth"] = max(e["max_depth"], o["max_baskets_top_of_book"])
        e["usable"] = e["usable"] or k in usable_keys
    for k in [k for k in log["open"] if k not in seen]:
        e = log["open"].pop(k)
        e["closed"] = now
        e["lived_at_least_h"] = round((_ts(e["last"]) - _ts(e["first"])) / 3600, 2)
        e["lived_at_most_h"] = round((_ts(now) - _ts(e["first"])) / 3600, 2)
        log["closed"] = (log["closed"] + [e])[-3000:]
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w") as f:
        json.dump(log, f)
    return log


def _ts(s):
    return datetime.fromisoformat(s).timestamp()


def summary(days=7):
    log = load()
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    closed = [e for e in log["closed"] if _ts(e["closed"]) > cutoff]
    scans = [s for s in log["scans"] if _ts(s) > cutoff]
    gaps = sorted((_ts(b) - _ts(a)) / 3600 for a, b in zip(scans, scans[1:]))

    def med(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None

    return {"days": days, "scans": len(scans), "median_scan_gap_h": med(gaps),
            "open_now": len(log["open"]), "usable_open_now": sum(1 for e in log["open"].values() if e["usable"]),
            "closed": len(closed), "usable_closed": sum(1 for e in closed if e["usable"]),
            "median_life_min_h": med([e["lived_at_least_h"] for e in closed]),
            "median_life_max_h": med([e["lived_at_most_h"] for e in closed]),
            "seen_once": sum(1 for e in closed if e["scans"] == 1),
            # Only lifetimes measured between scans <= 15 min apart are trustworthy: with hours between
            # scans the upper bound is the scan gap, not the gap's life (this misled a 2026-12-03 reading).
            "precise_big_n": len(precise := [e for e in closed if e["max_profit"] >= 0.01
                                             and e["lived_at_most_h"] - e["lived_at_least_h"] <= 0.25]),
            "precise_big_median_life_h": med([e["lived_at_most_h"] for e in precise]),
            "by_kind": {k: sum(1 for e in closed + list(log["open"].values()) if e["kind"] == k)
                        for k in ("negrisk", "ladder")}}
