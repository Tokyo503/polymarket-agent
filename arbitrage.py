"""Riskless-basket arbitrage on Polymarket. No AI, no API cost.

1. Sum of prices, in multi-outcome (negRisk) events where exactly one outcome resolves YES:
   * buy YES on every outcome: costs sum(ask_i) + fees, pays exactly $1
   * buy NO  on every outcome: costs sum(1 - bid_i) + fees, pays exactly $(n - 1)
2. Ladders: markets that differ only in a date or a threshold must be ordered.
   "X by Nov 15" can never be likelier than "X by Nov 30"; "BTC reaches 95k" never likelier
   than "BTC reaches 90k". If the market prices the stricter one higher, buy YES on the looser
   one and NO on the stricter one: at least one leg always pays $1 (sometimes both).
If the all-in cost is below the guaranteed payout, the basket locks in a profit at resolution
(barring disputes or rule surprises - which is why baskets are size-capped).

The list of candidate groups (the "universe") changes slowly, so it is rebuilt at most once
a day; every run only re-prices it from the CLOB order books.
"""
import json
import os
import re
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


UNIVERSE_FILE = os.environ.get("ARB_UNIVERSE_FILE") or os.path.join("state", "cache", "universe.json")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RE = re.compile(rf"\b({MONTHS})\s+\d{{1,2}}(?:,\s*\d{{4}})?", re.I)
NUM_RE = re.compile(r"[$€£]?\d[\d,]*(?:\.\d+)?\s?(?:[kmbt](?![a-z])|%)?", re.I)
# Whole words only: a substring test once found "under" inside the team name "Thunder".
UP_RE = re.compile(r"\b(above|over|greater than|more than|reach(?:es)?|hit|at least|exceeds?|higher)\b|↑|≥", re.I)
DOWN_RE = re.compile(r"\b(below|under|less than|dips?|falls?|drops?|lower)\b|↓|≤", re.I)
SPORTS_TAGS = {"sports", "games", "nba", "nfl", "mlb", "nhl", "soccer", "basketball", "football", "tennis",
               "esports", "ufc", "boxing", "cricket", "golf", "f1"}


def _template(question):
    return NUM_RE.sub("<N>", DATE_RE.sub("<D>", question)).strip().lower()


def _parse_date(text, market_end):
    """Date named in the title, with the year taken from the market's own end date (titles often
    omit it). The result must sit within 3 days of that end date, or the leg is rejected."""
    m = DATE_RE.search(text or "")
    if not m or not market_end:
        return None
    try:
        end = datetime.fromisoformat(market_end.replace("Z", "+00:00"))
    except ValueError:
        return None
    s = re.sub(r",\s*\d{4}$", "", m.group(0)).strip()
    for year in (end.year, end.year - 1, end.year + 1):
        try:
            d = datetime.strptime(f"{s} {year}", "%B %d %Y").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
        if abs((d - end).total_seconds()) <= 3 * 86400:
            return d.timestamp()
    return None


def _parse_num(text):
    m = NUM_RE.search((text or "").replace("↑", "").replace("↓", ""))
    if not m:
        return None
    s = m.group(0).lower().replace(",", "").replace("$", "").replace("€", "").replace("£", "").strip()
    mult = {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}.get(s[-1:], 1)
    try:
        return float(s.rstrip("kmbt%").strip()) * mult
    except ValueError:
        return None


def _ladder_groups(e):
    """Groups of markets in one event that differ only by a date or a number, with direction:
    +1 = probability must rise with the value, -1 = must fall."""
    tags = {(x.get("slug") or "").lower() for x in e.get("tags") or []}
    if tags & SPORTS_TAGS or " vs" in (e.get("title") or "").lower():
        return []  # spreads, totals and handicaps have sign conventions a template cannot read safely
    ms = [m for m in e.get("markets") or [] if m.get("active") and not m.get("closed")]
    groups = {}
    for m in ms:
        groups.setdefault(_template(m.get("question", "")), []).append(m)
    out = []
    for tmpl, members in groups.items():
        if len(members) < 2 or ("<d>" in tmpl) == ("<n>" in tmpl):
            continue  # need exactly one kind of varying part
        kind = "date" if "<d>" in tmpl else "number"
        if kind == "date":
            if " by <d>" in tmpl or "before <d>" in tmpl:
                direction = 1
            elif "through <d>" in tmpl or "until <d>" in tmpl:
                direction = -1
            else:
                continue  # "on <date>" style questions are not cumulative
            vals = [_parse_date(m.get("groupItemTitle") or m["question"], m.get("endDate")) or
                    _parse_date(m["question"], m.get("endDate")) for m in members]
        else:
            if tmpl.count("<n>") != 1 or "-<n>" in tmpl or "(<n>" in tmpl:
                continue  # signed numbers (spreads, handicaps) are ambiguous
            words = tmpl + " " + " ".join((m.get("groupItemTitle") or "") for m in members)
            up, down = bool(UP_RE.search(words)), bool(DOWN_RE.search(words))
            if up == down:
                continue
            direction = -1 if up else 1
            vals = [_parse_num(m.get("groupItemTitle") or "") or _parse_num(m["question"]) for m in members]
        legs = []
        for m, v in zip(members, vals):
            leg = _leg(m)
            if leg is None or v is None:
                break
            leg["value"] = v
            leg["end"] = m.get("endDate")
            legs.append(leg)
        else:
            if len({l["value"] for l in legs}) == len(legs):
                out.append({"kind": "ladder", "direction": direction, "value_kind": kind,
                            "template": tmpl, "legs": sorted(legs, key=lambda l: l["value"])})
    return out


def _negrisk_group(e):
    if not e.get("negRisk") or e.get("negRiskAugmented"):
        return None
    ms = e.get("markets") or []
    # Outcomes that already resolved NO (a candidate who dropped out, a range that is no longer
    # possible) pay nothing whichever way the event ends, so the basket is the outcomes still open.
    # Any other closed market (resolved YES, or not cleanly 0/1) means the event is settled or odd.
    open_ms, resolved_no = [], 0
    for m in ms:
        if m.get("closed"):
            if _closed_no(m):
                resolved_no += 1
                continue
            return None
        if not m.get("active") or not m.get("acceptingOrders", True):
            return None
        open_ms.append(m)
    if len(open_ms) < 2:
        return None
    legs = [_leg(m) for m in open_ms]
    if any(l is None for l in legs):
        return None
    return {"kind": "negrisk", "legs": legs, "resolved_no": resolved_no}


def _closed_no(m):
    """True only for a closed market whose final price is a clean NO (YES <= 1c)."""
    try:
        yes = float(json.loads(m.get("outcomePrices") or "[]")[0])
    except (ValueError, TypeError, IndexError):
        return False
    return yes <= 0.01


def _norm_question(q):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s$%.,<>≥≤↑↓-]", "", (q or "").lower())).strip()


def _duplicate_groups(events):
    """The same question listed in two different events. Same normalised question, end dates within
    a day of each other and near-identical resolution rules, or the pair is not trusted."""
    import difflib
    by_q = {}
    for e in events:
        tags = {(x.get("slug") or "").lower() for x in e.get("tags") or []}
        if tags & SPORTS_TAGS or " vs" in (e.get("title") or "").lower():
            continue  # generic match questions ("Games Total: O/U 2.5") repeat across different games
        for m in e.get("markets") or []:
            if not m.get("active") or m.get("closed"):
                continue
            by_q.setdefault(_norm_question(m.get("question")), []).append((e, m))
    out = []
    for q, items in by_q.items():
        evs = {str(e["id"]) for e, _ in items}
        if len(evs) != 2 or len(q) < 15:
            continue  # a real duplicate is one question listed twice; more copies means a generic template
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (e1, m1), (e2, m2) = items[i], items[j]
                if str(e1["id"]) == str(e2["id"]):
                    continue
                d1, d2 = _days(m1.get("endDate")), _days(m2.get("endDate"))
                if d1 is None or d2 is None or abs(d1 - d2) > 1:
                    continue
                r = difflib.SequenceMatcher(None, m1.get("description") or "", m2.get("description") or "").ratio()
                if r < 0.95:
                    continue
                l1, l2 = _leg(m1), _leg(m2)
                if l1 and l2:
                    l1["end"], l2["end"] = m1.get("endDate"), m2.get("endDate")
                    out.append({"kind": "duplicate", "event_id": str(e1["id"]), "event": e1.get("title", ""),
                                "slug": e1.get("slug", ""), "end": m1.get("endDate"),
                                "other_event": e2.get("title", ""), "legs": [l1, l2]})
    return out


def build_universe(max_events=None):
    groups = []
    events = fetch_events(max_events)
    groups += _duplicate_groups(events)
    for e in events:
        base = {"event_id": str(e["id"]), "event": e.get("title", ""), "slug": e.get("slug", ""),
                "end": e.get("endDate")}
        g = _negrisk_group(e)
        if g:
            groups.append({**base, **g})
        elif not e.get("negRisk"):
            groups += [{**base, **lg} for lg in _ladder_groups(e)]
    return {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "groups": groups}


def load_universe(max_age_hours=None, force=False):
    max_age_hours = config.ARB_UNIVERSE_MAX_AGE_H if max_age_hours is None else max_age_hours
    if not force and os.path.exists(UNIVERSE_FILE):
        with open(UNIVERSE_FILE) as f:
            u = json.load(f)
        age = datetime.now(timezone.utc) - datetime.fromisoformat(u["built_at"])
        if age < timedelta(hours=max_age_hours):
            return u
    u = build_universe()
    os.makedirs(os.path.dirname(UNIVERSE_FILE), exist_ok=True)
    with open(UNIVERSE_FILE, "w") as f:
        json.dump(u, f)
    return u


def fetch_books(token_ids):
    """Best bid/ask with sizes for each YES token, straight from the CLOB (500 per request)."""
    out = {}
    ids = list(dict.fromkeys(token_ids))
    for i in range(0, len(ids), 500):
        r = requests.post(BOOKS, json=[{"token_id": t} for t in ids[i:i + 500]], timeout=30)
        r.raise_for_status()
        for b in r.json():
            bids = [(float(x["price"]), float(x["size"])) for x in b.get("bids", [])]
            asks = [(float(x["price"]), float(x["size"])) for x in b.get("asks", [])]
            out[b["asset_id"]] = {"bid": max(bids) if bids else None, "ask": min(asks) if asks else None}
    return out


def _days(end):
    try:
        return (datetime.fromisoformat(end.replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds() / 86400
    except (AttributeError, ValueError):
        return None


def _negrisk_opps(g, books):
    q = [books.get(l["yes_token"]) for l in g["legs"]]
    if any(b is None or b["bid"] is None or b["ask"] is None for b in q):
        return []
    n, out = len(g["legs"]), []
    for side in ("YES", "NO"):
        if side == "YES":
            prices = [b["ask"][0] for b in q]
            sizes = [b["ask"][1] for b in q]
            payout = 1.0
        else:
            prices = [1 - b["bid"][0] for b in q]
            sizes = [b["bid"][1] for b in q]
            payout = n - 1.0
        fees = sum(taker_fee_per_share(l, p) for l, p in zip(g["legs"], prices))
        cost = sum(prices) + fees
        out.append({"key": f"nr:{g['event_id']}:{side}", "kind": "negrisk", "side": side, "cost": cost,
                    "fees": fees, "payout": payout, "depth": min(sizes),
                    "legs": [{"market_id": l["market_id"], "title": l["title"], "side": side, "price": p}
                             for l, p in zip(g["legs"], prices)],
                    "days_to_end": _days(g.get("end"))})
    return out


def _direction_agrees(g, books):
    """Sanity check on our reading of the ladder: across all pairs, the market's own mid prices
    must mostly order the legs the way we claim. If most pairs disagree, our direction (or the
    whole 'ladder') is wrong - a real arbitrage is a rare exception, not the majority."""
    mids = []
    for l in g["legs"]:
        b = books.get(l["yes_token"])
        if not b or b["bid"] is None or b["ask"] is None:
            return False
        mids.append((b["bid"][0] + b["ask"][0]) / 2)
    agree = disagree = 0
    for i in range(len(mids)):
        for j in range(i + 1, len(mids)):
            d = (mids[j] - mids[i]) * g["direction"]
            if abs(d) < 0.01:
                continue
            agree, disagree = agree + (d > 0), disagree + (d < 0)
    return agree + disagree > 0 and disagree <= 0.2 * (agree + disagree)


def _ladder_opps(g, books):
    """For each pair where the looser leg (B) must be at least as likely as the stricter (A):
    buy YES on B at its ask and NO on A at 1 - A's bid; worth >= $1 whatever happens."""
    legs, out = g["legs"], []
    if not _direction_agrees(g, books):
        return out
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            lo, hi = legs[i], legs[j]
            strict, loose = (lo, hi) if g["direction"] == 1 else (hi, lo)
            bs, bl = books.get(strict["yes_token"]), books.get(loose["yes_token"])
            if not bs or not bl or bs["bid"] is None or bl["ask"] is None:
                continue
            p_yes, p_no = bl["ask"][0], 1 - bs["bid"][0]
            if p_yes + p_no >= 1.0:  # quick reject before fees
                continue
            fees = taker_fee_per_share(loose, p_yes) + taker_fee_per_share(strict, p_no)
            ends = [d for d in (_days(strict.get("end")), _days(loose.get("end"))) if d is not None]
            out.append({"key": f"ld:{strict['market_id']}:{loose['market_id']}", "kind": "ladder",
                        "side": "MIX", "cost": p_yes + p_no + fees, "fees": fees, "payout": 1.0,
                        "depth": min(bl["ask"][1], bs["bid"][1]),
                        "legs": [{"market_id": loose["market_id"], "title": loose["title"], "side": "YES",
                                  "price": p_yes},
                                 {"market_id": strict["market_id"], "title": strict["title"], "side": "NO",
                                  "price": p_no}],
                        "days_to_end": max(ends) if ends else None})
    return out


def _duplicate_opps(g, books):
    """Same question in two events: buy YES where it is cheap and NO where YES is dear.
    Exactly one of the two legs pays $1, whatever happens."""
    a, b = g["legs"]
    out = []
    for yes_leg, no_leg in ((a, b), (b, a)):
        by, bn = books.get(yes_leg["yes_token"]), books.get(no_leg["yes_token"])
        if not by or not bn or by["ask"] is None or bn["bid"] is None:
            continue
        p_yes, p_no = by["ask"][0], 1 - bn["bid"][0]
        if p_yes + p_no >= 1.0:
            continue
        fees = taker_fee_per_share(yes_leg, p_yes) + taker_fee_per_share(no_leg, p_no)
        ends = [d for d in (_days(yes_leg.get("end")), _days(no_leg.get("end"))) if d is not None]
        out.append({"key": f"dup:{yes_leg['market_id']}:{no_leg['market_id']}", "kind": "duplicate",
                    "side": "MIX", "cost": p_yes + p_no + fees, "fees": fees, "payout": 1.0,
                    "depth": min(by["ask"][1], bn["bid"][1]),
                    "legs": [{"market_id": yes_leg["market_id"], "title": yes_leg["question"][:60], "side": "YES",
                              "price": p_yes},
                             {"market_id": no_leg["market_id"], "title": no_leg["question"][:60], "side": "NO",
                              "price": p_no}],
                    "days_to_end": max(ends) if ends else None})
    return out


def scan(min_profit_pct=None, check_depth=True, max_events=None, universe=None):
    """Price every group in the universe and return baskets whose cost is below the guaranteed payout."""
    min_profit_pct = config.ARB_MIN_PROFIT_PCT if min_profit_pct is None else min_profit_pct
    u = universe or load_universe()
    groups = u["groups"]
    books = fetch_books([l["yes_token"] for g in groups for l in g["legs"]])
    found = []
    for g in groups:
        opps = {"negrisk": _negrisk_opps, "ladder": _ladder_opps, "duplicate": _duplicate_opps}[g["kind"]](g, books)
        for o in opps:
            profit_pct = (o["payout"] - o["cost"]) / o["cost"]
            if profit_pct < min_profit_pct or o["days_to_end"] is None:
                continue
            o.update(event_id=g["event_id"], event=g["event"], slug=g["slug"], n_legs=len(o["legs"]),
                     profit_pct=round(profit_pct, 4), cost=round(o["cost"], 4), fees=round(o["fees"], 4),
                     days_to_end=round(o["days_to_end"], 1), max_baskets_top_of_book=round(o.pop("depth"), 2))
            found.append(o)
    found.sort(key=lambda o: -o["profit_pct"])
    stats = {"groups": len(groups), "negrisk": sum(1 for g in groups if g["kind"] == "negrisk"),
             "ladders": sum(1 for g in groups if g["kind"] == "ladder"),
             "duplicates": sum(1 for g in groups if g["kind"] == "duplicate"),
             "ladder_pairs": sum(len(g["legs"]) * (len(g["legs"]) - 1) // 2 for g in groups if g["kind"] == "ladder"),
             "universe_built": u["built_at"], "eligible": len(groups), "events": len(groups)}
    return found, stats


if __name__ == "__main__":
    u = load_universe(force=True)
    opps, st = scan(min_profit_pct=-0.01, universe=u)
    print(st)
    for o in opps[:25]:
        print(f"{o['profit_pct']:+.2%} {o['kind']:7} {o['side']:3} {o['days_to_end']:>6}d "
              f"depth {o['max_baskets_top_of_book']:>8}  {o['event'][:50]} | "
              + " + ".join(f"{l['side']} {l['title']}@{l['price']:.3f}" for l in o['legs'][:3]))
