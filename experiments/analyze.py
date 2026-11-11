"""Experiments on resolved markets + a live arbitrage scan. Writes experiments/RESULTS.md and results.json.

    python experiments/analyze.py
"""
import json
import math
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

HERE = os.path.dirname(__file__)
SLIPPAGE = 0.01          # assume we pay 1 cent above the quoted price
BUCKETS = [(0, .05), (.05, .15), (.15, .30), (.30, .50), (.50, .70), (.70, .85), (.85, .95), (.95, 1.0001)]


def fee(m, price):
    return m["fee_rate"] * (price * (1 - price)) ** m["fee_exp"]


def bet(m, p, side):
    """Profit per $1 staked, buying `side` at quoted YES price p plus slippage and taker fee."""
    px = min(0.995, (p if side == "YES" else 1 - p) + SLIPPAGE)
    cost = px + fee(m, px)
    win = m["outcome"] == (1 if side == "YES" else 0)
    return (1.0 if win else 0.0) / cost - 1


def summarize(returns):
    n = len(returns)
    if n == 0:
        return {"n": 0}
    mean = sum(returns) / n
    sd = math.sqrt(sum((r - mean) ** 2 for r in returns) / (n - 1)) if n > 1 else 0
    se = sd / math.sqrt(n) if n else 0
    return {"n": n, "roi": mean, "ci_low": mean - 1.96 * se, "ci_high": mean + 1.96 * se,
            "win_rate": sum(1 for r in returns if r > 0) / n}


def calibration(ms, key):
    rows = []
    for lo, hi in BUCKETS:
        sel = [m for m in ms if m.get(key) is not None and lo <= m[key] < hi]
        if not sel:
            continue
        n = len(sel)
        price = sum(m[key] for m in sel) / n
        rate = sum(m["outcome"] for m in sel) / n
        se = math.sqrt(max(rate * (1 - rate), 1e-9) / n)
        rows.append({"bucket": f"{lo:.2f}-{min(hi, 1):.2f}", "n": n, "avg_price": price,
                     "yes_rate": rate, "gap": rate - price, "se": se})
    return rows


def brier(ms, key):
    sel = [m for m in ms if m.get(key) is not None]
    return (sum((m[key] - m["outcome"]) ** 2 for m in sel) / len(sel), len(sel)) if sel else (None, 0)


STRATEGIES = {
    "longshot_yes":  ("Buy YES on longshots (<15%)", lambda p, m: "YES" if p < .15 else None),
    "longshot_no":   ("Buy NO on longshots (<15%)", lambda p, m: "NO" if p < .15 else None),
    "favorite_yes":  ("Buy YES on favorites (>85%)", lambda p, m: "YES" if p > .85 else None),
    "favorite_no":   ("Buy NO on favorites (>85%)", lambda p, m: "NO" if p > .85 else None),
    "coinflip_yes":  ("Buy YES on 40-60% markets", lambda p, m: "YES" if .4 <= p <= .6 else None),
    "random_side":   ("Random side, agent price range 5-95% (the cost hurdle)",
                      lambda p, m: random.Random(m["id"]).choice(["YES", "NO"]) if .05 <= p <= .95 else None),
}


def run_strategies(ms, key):
    out = {}
    for name, (label, rule) in STRATEGIES.items():
        rets, by_cat = [], defaultdict(list)
        for m in ms:
            p = m.get(key)
            if p is None:
                continue
            side = rule(p, m)
            if side:
                r = bet(m, p, side)
                rets.append(r)
                by_cat[m["category"]].append(r)
        out[name] = {"label": label, **summarize(rets),
                     "by_category": {c: summarize(v) for c, v in by_cat.items() if len(v) >= 20}}
    # momentum / reversal between T-7d and T-1d, entered at T-1d
    for name, label, sign in (("momentum", "Momentum: price rose >10pt in the last week -> buy YES (fell -> NO)", 1),
                              ("reversal", "Reversal: price rose >10pt -> buy NO (fell -> YES)", -1)):
        rets = []
        for m in ms:
            if m.get("p_1d") is None or m.get("p_7d") is None:
                continue
            move = m["p_1d"] - m["p_7d"]
            if abs(move) > .10 and .03 < m["p_1d"] < .97:
                side = "YES" if move * sign > 0 else "NO"
                rets.append(bet(m, m["p_1d"], side))
        if key == "p_1d":
            out[name] = {"label": label, **summarize(rets), "by_category": {}}
    return out


def fee_table(ms):
    rows = []
    for p in (.1, .3, .5, .7, .9):
        for rate in sorted({m["fee_rate"] for m in ms}):
            f = rate * p * (1 - p)
            rows.append({"price": p, "rate": rate, "fee_per_share": f, "share_of_8pt_edge": f / .08})
    return rows


def fmt_pct(x):
    return "—" if x is None else f"{x:+.1%}"


def main():
    data = json.load(open(os.path.join(HERE, "data", "resolved.json")))
    ms = data["markets"]
    cats = sorted({m["category"] for m in ms})
    res = {"collected_at": data["collected_at"], "n_markets": len(ms),
           "by_category_count": {c: sum(1 for m in ms if m["category"] == c) for c in cats}}
    res["calibration"] = {k: calibration(ms, k) for k in ("p_1d", "p_7d")}
    res["calibration_nonsports"] = {k: calibration([m for m in ms if m["category"] != "sports"], k)
                                    for k in ("p_1d", "p_7d")}
    res["brier"] = {c: {k: brier([m for m in ms if m["category"] == c], k) for k in ("p_1d", "p_7d")}
                    for c in cats + ["ALL"]}
    res["brier"]["ALL"] = {k: brier(ms, k) for k in ("p_1d", "p_7d")}
    res["strategies"] = {k: run_strategies(ms, k) for k in ("p_7d", "p_1d")}
    res["fees"] = fee_table(ms)
    res["fee_enabled_share"] = sum(1 for m in ms if m["fee_rate"] > 0) / len(ms)

    try:
        import arbitrage
        opps, st = arbitrage.scan(min_profit_pct=0.0)
        res["arbitrage_live"] = {"stats": st, "opportunities": opps[:15]}
    except Exception as e:
        res["arbitrage_live"] = {"error": str(e)}

    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    write_md(res)
    print(open(os.path.join(HERE, "RESULTS.md")).read())


def write_md(r):
    L = []
    a = L.append
    a("# Experiment results\n")
    a(f"Data collected {r['collected_at']} from Polymarket's public APIs: {r['n_markets']} resolved Yes/No markets "
      f"(volume >= $10k). Categories: " + ", ".join(f"{c} {n}" for c, n in r["by_category_count"].items()) + ".\n")
    a("Prices are taken 1 and 7 days before each market's *scheduled* end date, and only if the market was "
      "still open at that moment. (A first version measured from the actual resolution time; that leaked the "
      "outcome - a YES that resolves early was observed right before its news - and showed a fake +8-point "
      "YES edge. It is gone after the fix.)\n")
    a(f"Every return below is per $1 staked, after a 1-cent slippage assumption and the market's real taker fee "
      f"({r['fee_enabled_share']:.0%} of these markets charge one). 95% confidence intervals in brackets.\n")

    a("## 1. Is the market calibrated? (price vs how often YES actually happened)\n")
    for k, title in (("p_7d", "7 days before resolution"), ("p_1d", "1 day before resolution")):
        for scope, rows in (("all", r["calibration"][k]), ("excluding sports", r["calibration_nonsports"][k])):
            a(f"**{title} — {scope}**\n")
            a("| price bucket | n | avg price | YES rate | gap |\n|---|---|---|---|---|")
            for x in rows:
                a(f"| {x['bucket']} | {x['n']} | {x['avg_price']:.3f} | {x['yes_rate']:.3f} | "
                  f"{x['gap']:+.3f} ± {1.96 * x['se']:.3f} |")
            a("")

    a("## 2. Market accuracy by category (Brier score, lower = more accurate)\n")
    a("| category | T-7d Brier (n) | T-1d Brier (n) |\n|---|---|---|")
    for c, v in r["brier"].items():
        f = lambda t: "—" if t[0] is None else f"{t[0]:.4f} ({t[1]})"
        a(f"| {c} | {f(v['p_7d'])} | {f(v['p_1d'])} |")
    a("")

    a("## 3. Simple strategies, no AI (what the AI has to beat)\n")
    for k, title in (("p_7d", "Entered 7 days before resolution"), ("p_1d", "Entered 1 day before resolution")):
        a(f"**{title}**\n")
        a("| strategy | bets | win rate | ROI per $1 [95% CI] |\n|---|---|---|---|")
        for name, s in r["strategies"][k].items():
            if s["n"] == 0:
                a(f"| {s['label']} | 0 | — | — |")
                continue
            a(f"| {s['label']} | {s['n']} | {s['win_rate']:.0%} | {fmt_pct(s['roi'])} "
              f"[{fmt_pct(s['ci_low'])}, {fmt_pct(s['ci_high'])}] |")
        a("")
        for name, s in r["strategies"][k].items():
            if s.get("by_category"):
                a(f"<details><summary>{s['label']} by category</summary>\n")
                a("| category | bets | ROI [95% CI] |\n|---|---|---|")
                for c, v in sorted(s["by_category"].items()):
                    a(f"| {c} | {v['n']} | {fmt_pct(v['roi'])} [{fmt_pct(v['ci_low'])}, {fmt_pct(v['ci_high'])}] |")
                a("\n</details>\n")

    a("## 4. How much of an 8-point edge do fees eat?\n")
    a("| price | fee rate | fee per share | share of an 8-pt edge |\n|---|---|---|---|")
    for x in r["fees"]:
        if x["rate"] > 0:
            a(f"| {x['price']:.1f} | {x['rate']:.2f} | {x['fee_per_share']:.4f} | {x['share_of_8pt_edge']:.0%} |")
    a("")

    a("## 5. Sum-of-prices arbitrage, live scan\n")
    al = r["arbitrage_live"]
    if "error" in al:
        a(f"Scan failed: {al['error']}\n")
    else:
        st = al["stats"]
        a(f"{st['events']} active events scanned, {st['eligible']} complete multi-outcome events, "
          f"{len(al['opportunities'])} with all-in cost below payout right now.\n")
        if al["opportunities"]:
            a("| event | side | legs | profit after fees | days to resolution | baskets at top of book |\n|---|---|---|---|---|---|")
            for o in al["opportunities"]:
                a(f"| {o['event'][:60]} | {o['side']} | {o['n_legs']} | {o['profit_pct']:+.2%} | "
                  f"{o['days_to_end']} | {o.get('max_baskets_top_of_book')} |")
        a("")

    a("## 6. Single forecast vs ensemble median\n")
    a("Cannot be backtested honestly: Claude's web search would find the already-known outcomes of resolved "
      "markets. The agent therefore records every sample live and scores market price vs first sample vs "
      "median once each analysed market resolves (dashboard: \"مقارنة دقة التوقعات\").\n")
    with open(os.path.join(HERE, "RESULTS.md"), "w") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
