"""Read-only access to Polymarket's public Gamma API. No wallet, no real orders."""
import json
import os
import time
from datetime import datetime, timezone

import requests

GAMMA = "https://gamma-api.polymarket.com/markets"
PAGE = 100


def _parse(m):
    try:
        outcomes = json.loads(m.get("outcomes") or "[]")
        prices = [float(p) for p in json.loads(m.get("outcomePrices") or "[]")]
    except (ValueError, TypeError):
        return None
    if outcomes != ["Yes", "No"] or len(prices) != 2:
        return None
    bid, ask = m.get("bestBid"), m.get("bestAsk")
    return {
        "id": str(m["id"]),
        "question": m.get("question", ""),
        "description": (m.get("description") or "")[:1500],
        "slug": m.get("slug", ""),
        "event_slug": (m.get("events") or [{}])[0].get("slug", ""),
        "end_date": m.get("endDate"),
        "yes_price": prices[0],
        "best_bid": float(bid) if bid is not None else None,
        "best_ask": float(ask) if ask is not None else None,
        "liquidity": float(m.get("liquidityNum") or 0),
        "volume_24h": float(m.get("volume24hr") or 0),
        "closed": bool(m.get("closed")),
        "uma_status": m.get("umaResolutionStatus"),
        # Taker fee per share = rate * (p * (1 - p)) ** exponent  (docs.polymarket.com/trading/fees)
        "fee_rate": float((m.get("feeSchedule") or {}).get("rate") or 0) if m.get("feesEnabled") else 0.0,
        "fee_exp": float((m.get("feeSchedule") or {}).get("exponent") or 1),
        "tags": sorted({(t.get("slug") or "").lower() for t in (m.get("tags") or []) if t.get("slug")}),
    }


def _cached(name, fn, max_age_s=900):
    """Share one market scan between agents run back to back (set SCAN_CACHE_DIR to enable)."""
    d = os.environ.get("SCAN_CACHE_DIR")
    if not d:
        return fn()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + ".json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < max_age_s:
        with open(path) as f:
            return json.load(f)
    data = fn()
    with open(path, "w") as f:
        json.dump(data, f)
    return data


def scan(limit):
    return _cached(f"markets_{limit}", lambda: _scan(limit))


def _scan(limit):
    out = []
    for offset in range(0, limit, PAGE):
        r = requests.get(GAMMA, params={
            "limit": PAGE, "offset": offset, "active": "true", "closed": "false",
            "order": "volume24hr", "ascending": "false", "include_tag": "true"}, timeout=30)
        r.raise_for_status()
        page = r.json()
        out += [p for p in map(_parse, page) if p]
        if len(page) < PAGE:
            break
    return out


def get(market_id):
    r = requests.get(f"{GAMMA}/{market_id}", timeout=30)
    r.raise_for_status()
    return _parse(r.json())


def days_to_end(m):
    try:
        end = datetime.fromisoformat(m["end_date"].replace("Z", "+00:00"))
    except (TypeError, ValueError, AttributeError):
        return None
    return (end - datetime.now(timezone.utc)).total_seconds() / 86400


def url(m):
    return f"https://polymarket.com/event/{m.get('event_slug') or m.get('slug')}"


def taker_fee_per_share(m, price):
    return m.get("fee_rate", 0.0) * (price * (1 - price)) ** m.get("fee_exp", 1.0)
