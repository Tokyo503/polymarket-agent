"""Collect resolved Polymarket binary markets with their prices 1 and 7 days before resolution.

    python experiments/collect.py --days 120 --max 3000
Writes experiments/data/resolved.json (cached; re-run to refresh).
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

GAMMA = "https://gamma-api.polymarket.com/markets"
HISTORY = "https://clob.polymarket.com/prices-history"
OUT = os.path.join(os.path.dirname(__file__), "data", "resolved.json")


def ts(s):
    s = s.replace("Z", "+00:00").replace(" ", "T")
    if "+" not in s[10:]:
        s += "+00:00"
    return datetime.fromisoformat(s)


def get_json(url, params, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def fetch_markets(days, max_markets, min_volume, tag_id=None, category=None, end_before=None):
    now = datetime.now(timezone.utc)
    out, seen = [], set()
    end_max = end_before or now - timedelta(days=1)
    end_min = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pages = 0
    skipped_days = 0
    while len(seen) < max_markets and pages < 400:
        pages += 1
        # page by sliding the end-date window: the API rejects large offsets
        try:
            raw = get_json(GAMMA, {
                "limit": 100, "closed": "true", "order": "endDate", "ascending": "false",
                "volume_num_min": min_volume, "include_tag": "true", "end_date_min": end_min,
                "end_date_max": end_max.strftime("%Y-%m-%dT%H:%M:%SZ"),
                **({"tag_id": tag_id} if tag_id else {})})
        except requests.RequestException:
            skipped_days += 1
            if skipped_days > 15:
                print("  too many server errors; stopping this category", file=sys.stderr)
                break
            print(f"  server error near {end_max:%Y-%m-%d}; skipping one day back", file=sys.stderr)
            end_max -= timedelta(days=1)
            continue
        if not raw:
            break
        page = [m for m in raw if str(m["id"]) not in seen]
        if not page:  # >100 markets share this close time: step past it
            end_max -= timedelta(minutes=10)
            continue
        seen |= {str(m["id"]) for m in page}
        end_max = min(ts(m["endDate"]) for m in page if m.get("endDate"))
        for m in page:
            try:
                outcomes = json.loads(m.get("outcomes") or "[]")
                prices = [float(p) for p in json.loads(m.get("outcomePrices") or "[]")]
                tokens = json.loads(m.get("clobTokenIds") or "[]")
            except ValueError:
                continue
            if outcomes != ["Yes", "No"] or prices not in ([1.0, 0.0], [0.0, 1.0]) or not tokens:
                continue
            if not m.get("endDate"):
                continue
            fs = m.get("feeSchedule") or {}
            tags = {(t.get("slug") or "").lower() for t in m.get("tags") or []}
            cat = category or next((c for c in ("sports", "crypto", "weather", "politics", "geopolitics",
                                                "economy", "finance", "tech") if c in tags), "other")
            out.append({"id": str(m["id"]), "question": m.get("question", ""), "category": cat,
                        "tags": sorted({(t.get("slug") or "").lower() for t in m.get("tags") or []}),
                        "neg_risk": bool(m.get("negRisk")), "volume": float(m.get("volumeNum") or 0),
                        "start": m.get("startDate"), "end_date": m["endDate"],
                        "closed_at": m.get("closedTime") or m["endDate"], "outcome": int(prices[0] == 1.0),
                        "fee_rate": float(fs.get("rate") or 0) if m.get("feesEnabled") else 0.0,
                        "fee_exp": float(fs.get("exponent") or 1), "yes_token": tokens[0]})
        print(f"  page {pages}: {len(seen)} seen, {len(out)} usable, back to {end_max:%Y-%m-%d}", file=sys.stderr)
    return out


def add_prices(m):
    """Price at fixed horizons before the SCHEDULED end date - never relative to the actual
    resolution time, which would leak the outcome (a YES that resolves early would be observed
    just before its news). A horizon only counts if the market was still open then."""
    try:
        if "end_date" not in m:  # older cache entries: look the scheduled end date up
            g = get_json(f"{GAMMA}/{m['id']}", {})
            m["end_date"] = g["endDate"]
            m["closed_at"] = g.get("closedTime") or g["endDate"]
        end, closed = ts(m["end_date"]), ts(m["closed_at"])
        hist = get_json(HISTORY, {"market": m["yes_token"], "fidelity": 60,
                                  "startTs": int((end - timedelta(days=8)).timestamp()),
                                  "endTs": int(end.timestamp())}).get("history", [])
    except Exception:
        return m
    for label, d in (("p_1d", 1), ("p_7d", 7)):
        cut = end - timedelta(days=d)
        m[label] = None
        if closed <= cut + timedelta(hours=1):  # already resolved (or about to) at the horizon
            continue
        before = [h["p"] for h in hist if h["t"] <= cut.timestamp()]
        near = [h for h in hist if cut.timestamp() - 43200 <= h["t"] <= cut.timestamp()]
        if before and near:
            m[label] = before[-1]
    return m


CATEGORY_TAGS = {"politics": 2, "crypto": 21, "economy": 100328, "geopolitics": 100265,
                 "tech": 1401, "finance": 120}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=120)
    ap.add_argument("--max", type=int, default=3000)
    ap.add_argument("--min-volume", type=float, default=10000)
    ap.add_argument("--cat-days", type=int, default=240)
    ap.add_argument("--cat-max", type=int, default=1500)
    ap.add_argument("--reprice", action="store_true", help="recompute horizon prices for the cached markets")
    ap.add_argument("--backfill", help="category name: add older markets of this category to the existing file")
    ap.add_argument("--end-before", help="with --backfill: only markets closing before this date (YYYY-MM-DD)")
    a = ap.parse_args()
    if a.reprice:
        data = json.load(open(OUT))
        with ThreadPoolExecutor(8) as ex:
            data["markets"] = list(ex.map(add_prices, data["markets"]))
        data["repriced_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open(OUT, "w") as f:
            json.dump(data, f)
        ms = data["markets"]
        print(f"repriced {len(ms)}: {sum(1 for m in ms if m.get('p_1d') is not None)} with T-1d, "
              f"{sum(1 for m in ms if m.get('p_7d') is not None)} with T-7d", file=sys.stderr)
        return
    if a.backfill:
        existing = json.load(open(OUT))
        end = ts(a.end_before + "T00:00:00Z") if a.end_before else None
        new = fetch_markets(a.cat_days, a.cat_max, a.min_volume, tag_id=CATEGORY_TAGS[a.backfill],
                            category=a.backfill, end_before=end)
        known = {m["id"] for m in existing["markets"]}
        new = [m for m in new if m["id"] not in known]
        print(f"fetching price history for {len(new)} new {a.backfill} markets...", file=sys.stderr)
        with ThreadPoolExecutor(8) as ex:
            new = list(ex.map(add_prices, new))
        existing["markets"] += new
        with open(OUT, "w") as f:
            json.dump(existing, f)
        print(f"saved: added {len(new)} markets", file=sys.stderr)
        return
    ms = fetch_markets(a.days, a.max, a.min_volume)
    by_id = {m["id"]: m for m in ms}
    # the firehose is mostly daily sports: pull each other category on its own, further back
    for cat, tag_id in CATEGORY_TAGS.items():
        print(f"category {cat}", file=sys.stderr)
        for m in fetch_markets(a.cat_days, a.cat_max, a.min_volume, tag_id=tag_id, category=cat):
            by_id[m["id"]] = m
    ms = list(by_id.values())
    print(f"fetching price history for {len(ms)} markets...", file=sys.stderr)
    with ThreadPoolExecutor(8) as ex:
        ms = list(ex.map(add_prices, ms))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "params": vars(a), "markets": ms}, f)
    print(f"saved {len(ms)} markets, {sum(1 for m in ms if m.get('p_1d') is not None)} with a T-1d price, "
          f"{sum(1 for m in ms if m.get('p_7d') is not None)} with a T-7d price -> {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
