"""Sum-of-prices arbitrage in multi-outcome (negRisk) events. No AI, no API cost.

In a negRisk event exactly one outcome resolves YES. So:
  * buy YES on every outcome: costs sum(ask_i) + fees, pays exactly $1
  * buy NO  on every outcome: costs sum(1 - bid_i) + fees, pays exactly $(n - 1)
If the all-in cost is below the payout, the basket locks in a profit at resolution
(barring disputes or rule surprises - which is why baskets are size-capped).
"""
import json
from datetime import datetime, timedelta, timezone

import requests

import config
from polymarket import taker_fee_per_share

EVENTS = "https://gamma-api.polymarket.com/events"
BOOKS = "https://clob.polymarket.com/books"


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _leg(m):
    fs = m.get("feeSchedule") or {}
    try:
        yes_token, no_token = json.loads(m.get("clobTokenIds") or "[]")[:2]
    except ValueError:
        return None
    return {"market_id": str(m["id"]), "title": m.get("groupItemTitle") or m.get("question", ""),
            "question": m.get("question", ""), "bid": _f(m.get("bestBid")), "ask": _f(m.get("bestAsk")),
            "yes_token": yes_token, "no_token": no_token,
            "fee_rate": _f(fs.get("rate")) or 0.0 if m.get("feesEnabled") else 0.0,
            "fee_exp": _f(fs.get("exponent")) or 1.0}


def fetch_events(max_events=None):
    from polymarket import _cached
    max_events = max_events or config.ARB_SCAN_EVENTS
    return _cached(f"events_{max_events}", lambda: _fetch_events(max_events))


def _get_events(params):
    r = requests.get(EVENTS, params={"limit": 100, "active": "true", "closed": "false", **params}, timeout=30)
    r.raise_for_status()
    return r.json()


def _fetch_events(max_events):
    """Union of (a) the biggest events by 24h volume and (b) every event resolving within
    ARB_MAX_DAYS, paged by end date (the API rejects offsets past ~2000)."""
    by_id = {}
    for offset in range(0, 2000, 100):                      # (a)
        page = _get_events({"offset": offset, "order": "volume24hr", "ascending": "false"})
        by_id.update((str(e["id"]), e) for e in page)
        if len(page) < 100:
            break
    now = datetime.now(timezone.utc)                       # (b)
    end_max = (now + timedelta(days=config.ARB_MAX_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cursor, seen = now - timedelta(days=1), set()
    for _ in range(max(1, max_events // 100)):
        page = _get_events({"order": "endDate", "ascending": "true", "end_date_max": end_max,
                            "end_date_min": cursor.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "exclude_tag_id": config.ARB_EXCLUDE_TAG_IDS})
        if not page:
            break
        new = [e for e in page if str(e["id"]) not in seen]
        if not new:  # more than 100 events share this end date: step past it
            cursor += timedelta(minutes=10)
            continue
        seen |= {str(e["id"]) for e in new}
        by_id.update((str(e["id"]), e) for e in new)
        if len(page) < 100:
            break
        cursor = max(datetime.fromisoformat(e["endDate"].replace("Z", "+00:00")) for e in new if e.get("endDate"))
    return list(by_id.values())


def eligible(e):
    """Only complete, plain negRisk events: every outcome listed, open and tradable."""
    if not e.get("negRisk") or e.get("negRiskAugmented"):
        return None
    ms = e.get("markets") or []
    if len(ms) < 2 or any(m.get("closed") or not m.get("active") or not m.get("acceptingOrders", True)
                          for m in ms):
        return None
    legs = [_leg(m) for m in ms]
    if any(l is None or l["bid"] is None or l["ask"] is None for l in legs):
        return None
    end = e.get("endDate")
    try:
        days = (datetime.fromisoformat(end.replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds() / 86400
    except (AttributeError, ValueError):
        return None
    return legs, days


def quote(legs, side):
    """All-in cost per basket, payout, and per-leg prices for one side, from top-of-book quotes."""
    n = len(legs)
    if side == "YES":
        prices = [l["ask"] for l in legs]
        payout = 1.0
    else:
        prices = [1 - l["bid"] for l in legs]
        payout = n - 1.0
    fees = sum(taker_fee_per_share(l, p) for l, p in zip(legs, prices))
    cost = sum(prices) + fees
    return cost, payout, prices, fees


def _book_depth(token_ids):
    """Best ask (price, size) for each token from the CLOB order book."""
    r = requests.post(BOOKS, json=[{"token_id": t} for t in token_ids], timeout=30)
    r.raise_for_status()
    depth = {}
    for b in r.json():
        asks = [(float(a["price"]), float(a["size"])) for a in b.get("asks", [])]
        depth[b["asset_id"]] = min(asks) if asks else (None, 0.0)
    return depth


def scan(min_profit_pct=None, check_depth=True, max_events=None):
    min_profit_pct = config.ARB_MIN_PROFIT_PCT if min_profit_pct is None else min_profit_pct
    found, stats = [], {"events": 0, "eligible": 0}
    for e in fetch_events(max_events):
        stats["events"] += 1
        el = eligible(e)
        if not el:
            continue
        legs, days = el
        stats["eligible"] += 1
        for side in ("YES", "NO"):
            cost, payout, prices, fees = quote(legs, side)
            profit_pct = (payout - cost) / cost
            if profit_pct < min_profit_pct:
                continue
            opp = {"event_id": str(e["id"]), "event": e.get("title", ""), "slug": e.get("slug", ""),
                   "side": side, "n_legs": len(legs), "cost": round(cost, 4), "fees": round(fees, 4),
                   "payout": payout, "profit_pct": round(profit_pct, 4), "days_to_end": round(days, 1),
                   "legs": [{"market_id": l["market_id"], "title": l["title"], "price": round(p, 4)}
                            for l, p in zip(legs, prices)]}
            if check_depth:
                toks = [l["yes_token"] if side == "YES" else l["no_token"] for l in legs]
                try:
                    depth = _book_depth(toks)
                except Exception:
                    depth = {}
                sizes = [depth.get(t, (None, 0.0))[1] for t in toks]
                opp["max_baskets_top_of_book"] = round(min(sizes), 2) if sizes else 0.0
            found.append(opp)
    found.sort(key=lambda o: -o["profit_pct"])
    return found, stats


if __name__ == "__main__":
    opps, st = scan(min_profit_pct=0.0)
    print(f"{st['events']} events, {st['eligible']} complete negRisk events, {len(opps)} with cost < payout")
    for o in opps[:20]:
        print(f"{o['profit_pct']:+.2%} {o['side']:3} {o['n_legs']:>2} legs  {o['days_to_end']:>6}d  "
              f"depth {o.get('max_baskets_top_of_book')}  {o['event'][:60]}")
