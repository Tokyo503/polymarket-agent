"""Daily comparison of all agents, as Markdown (posted to a GitHub issue by the workflow).

    python report.py            # prints the report for every state/*.json
"""
import glob
import json
import os
from datetime import datetime, timedelta, timezone

import config
import profiles
from dashboard import scoreboard
import opportunity_log


def stats(s):
    deep = [a for a in s["analyses"] if "est_prob" in a]
    deep_cost = sum(a.get("cost", 0) for a in deep)
    days = sorted(s.get("daily_spend", {}).items())[-3:]
    burn = sum(v for _, v in days) / len(days) if days else 0.0
    closed = s["closed"]
    pos_value = sum(p["shares"] * p.get("mark", p["entry_price"]) for p in s["positions"])
    equity = s["cash"] + pos_value
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    since = datetime.now(timezone.utc) - timedelta(days=1)
    return {
        "status": s["status"], "equity": equity, "pnl": equity - config.STARTING_BALANCE, "cash": s["cash"],
        "api_total": s["api_cost_total"], "api_today": s.get("daily_spend", {}).get(today, 0.0),
        "searches": s["searches_total"], "deep": len(deep),
        "cost_per_deep": deep_cost / len(deep) if deep else None,
        "screen_cost": s["api_cost_total"] - deep_cost,
        "burn_per_day": burn, "days_left": (s["cash"] / burn) if burn > 0 else None,
        "open": len(s["positions"]), "arb_open": sum(1 for p in s["positions"] if p.get("kind") == "arb"),
        "closed": len(closed), "wins": sum(1 for c in closed if c["result"] == "WIN"),
        "realized": sum(c["pnl"] for c in closed),
        "new_trades_24h": sum(1 for p in s["positions"] + closed
                              if datetime.fromisoformat(p["opened_at"]) > since),
        "score": scoreboard(s), "cycles": s["cycles"],
        "last_errors": [l for l in s["log"][-30:] if "failed" in l or "rejected" in l][-2:],
    }


def money(x):
    return "—" if x is None else f"${x:,.2f}"


def build():
    states = {}
    mock = os.environ.get("REPORT_MOCK") == "1"
    for path in sorted(glob.glob("state/*.json")):
        if path.endswith(".mock.json") != mock:
            continue
        with open(path) as f:
            states[os.path.basename(path).split(".")[0]] = json.load(f)
    if not states:
        return "No agent state yet."
    retired = {n: s for n, s in states.items() if n not in profiles.ACTIVE}
    states = {n: s for n, s in states.items() if n in profiles.ACTIVE or n not in profiles.PROFILES}
    st = {n: stats(s) for n, s in states.items()}
    names = list(st)
    if not names:
        return "No active agent state yet."
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    L = [f"## تقرير الوكلاء اليومي — {now}", ""]
    alive = {"alive": "يعمل", "dead": "أطفأ نفسه"}
    rows = [
        ("الحالة", lambda x: alive.get(x["status"], x["status"])),
        ("القيمة الإجمالية", lambda x: money(x["equity"])),
        ("الربح/الخسارة", lambda x: f"{x['pnl']:+.2f}$"),
        ("صفقات مفتوحة (منها مراجحة)", lambda x: f"{x['open']} ({x['arb_open']})"),
        ("صفقات جديدة آخر 24 ساعة", lambda x: str(x["new_trades_24h"])),
        ("مغلقة / رابحة", lambda x: f"{x['closed']} / {x['wins']}"),
        ("تكلفة Claude اليوم", lambda x: money(x["api_today"])),
        ("تكلفة Claude الإجمالية", lambda x: money(x["api_total"])),
        ("تحليلات عميقة", lambda x: str(x["deep"])),
        ("متوسط تكلفة التحليل العميق", lambda x: money(x["cost_per_deep"])),
        ("معدل الإنفاق اليومي (آخر 3 أيام)", lambda x: money(x["burn_per_day"])),
        ("أيام متبقية بهذا المعدل", lambda x: "—" if x["days_left"] is None else f"{x['days_left']:.0f}"),
    ]
    L.append("| | " + " | ".join(f"**{n}**" for n in names) + " |")
    L.append("|---" * (len(names) + 1) + "|")
    for label, fn in rows:
        L.append(f"| {label} | " + " | ".join(fn(st[n]) for n in names) + " |")
    L.append("")
    L.append("### دقة التوقعات (Brier، الأقل أفضل)")
    any_score = False
    for n in names:
        sc = st[n]["score"]
        if sc:
            any_score = True
            L.append(f"- **{n}** ({sc['n']} سوقًا محسومًا): السوق {sc['market']:.4f} · "
                     f"عينة واحدة {sc['single']:.4f} · الوسيط {sc['ensemble']:.4f}")
    if not any_score:
        L.append("- لم يُحسم بعد أي سوق حلله الوكلاء.")
    L.append("")
    op = opportunity_log.summary(7)
    L.append("### فرص المراجحة (آخر 7 أيام)")
    if op["scans"]:
        gap = "—" if op["median_scan_gap_h"] is None else f"{op['median_scan_gap_h']:.1f} ساعة"
        L.append(f"- فحوصات: {op['scans']} (الفاصل المعتاد بينها {gap})")
        L.append(f"- فرص رُصدت ثم اختفت: {op['closed']} (منها صالحة للتداول {op['usable_closed']})، "
                 f"ومفتوحة الآن: {op['open_now']} (صالحة {op['usable_open_now']})")
        L.append(f"- حسب النوع: مجموع أسعار {op['by_kind']['negrisk']} · تسلسل تواريخ/عتبات {op['by_kind']['ladder']}")
        if op["closed"]:
            L.append(f"- عمر الفرصة المعتاد: بين {op['median_life_min_h']:.1f} و{op['median_life_max_h']:.1f} ساعة "
                     f"({op['seen_once']} منها ظهرت في فحص واحد فقط)")
        if op.get("usable_median_life_max_h") is not None:
            L.append(f"- الفرص الصالحة للتداول تعيش عادةً بين {op['usable_median_life_min_h']:.1f} و"
                     f"{op['usable_median_life_max_h']:.1f} ساعة (الصغيرة تختفي بسرعة، والصالحة تبقى أطول)")
    else:
        L.append("- لا فحوصات مسجلة بعد.")
    L.append("")
    L.append("### الإعدادات")
    for n in names:
        L.append(f"- **{n}**: {profiles.PROFILES.get(n, {}).get('about', '')}")
    errs = [(n, e) for n in names for e in st[n]["last_errors"]]
    if errs:
        L.append("")
        L.append("### آخر الأخطاء")
        for n, e in errs[-4:]:
            L.append(f"- `{n}`: {e[26:][:220]}")
    if retired:
        L.append("")
        L.append("### وكلاء متوقفون (يكملون تسوية صفقاتهم المفتوحة فقط)")
        for n, s in retired.items():
            x = stats(s)
            L.append(f"- **{n}** (أُوقف {profiles.RETIRED_ON.get(n, '')}): {money(x['equity'])} "
                     f"({x['pnl']:+.2f}$)، {x['deep']} تحليلًا، {x['closed'] + x['open']} صفقات، "
                     f"تكلفة Claude {money(x['api_total'])}")
    L.append("")
    L.append("أموال افتراضية فقط. اللوحات التفصيلية: ملفات `state/*.html` في فرع `agent-state`.")
    return "\n".join(L)


if __name__ == "__main__":
    print(build())
