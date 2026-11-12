"""Static Arabic dashboard regenerated after every cycle."""
from html import escape

import config
import ledger


def _spark(hist):
    vals = [v for _, v in hist] or [config.STARTING_BALANCE]
    if len(vals) == 1:
        vals = vals * 2
    lo, hi = min(vals + [config.STARTING_BALANCE]), max(vals + [config.STARTING_BALANCE])
    span = (hi - lo) or 1
    w, h = 600, 120
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - (v - lo) / span * h:.1f}" for i, v in enumerate(vals))
    base = h - (config.STARTING_BALANCE - lo) / span * h
    return (f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" class="spark">'
            f'<line x1="0" x2="{w}" y1="{base:.1f}" y2="{base:.1f}" class="base"/>'
            f'<polyline points="{pts}" class="line"/></svg>')


def _avg_cost(s):
    deep = [a for a in s["analyses"] if "est_prob" in a]
    return f"${sum(a.get('cost', 0) for a in deep) / len(deep):.3f}" if deep else "—"


def scoreboard(s):
    """Brier score (lower is better) of market price vs first sample vs ensemble median."""
    done = [a for a in s["analyses"] if "outcome" in a and a.get("samples")]
    if not done:
        return None
    b = lambda p, o: (p - o) ** 2
    n = len(done)
    return {"n": n,
            "market": sum(b(a["yes_price"], a["outcome"]) for a in done) / n,
            "single": sum(b(a["samples"][0], a["outcome"]) for a in done) / n,
            "ensemble": sum(b(a["est_prob"], a["outcome"]) for a in done) / n}


def render(s, mock=False, free=False):
    eq = ledger.equity(s)
    pnl = eq - config.STARTING_BALANCE
    closed = s["closed"]
    wins = sum(1 for c in closed if c["result"] == "WIN")
    status = {"alive": "يعمل", "dead": "أطفأ نفسه"}[s["status"]]
    e = lambda x: escape(str(x))

    pos_rows = "".join(
        f"<tr><td><a href='{e(p['url'])}'>{'[مراجحة] ' if p.get('kind') == 'arb' else ''}{e(p['question'])}</a></td><td>{e(p['side'])}</td>"
        f"<td>${p['stake']:.2f}</td><td>{p['entry_price']:.3f}</td><td>{p.get('mark', p['entry_price']):.3f}</td>"
        f"<td>{p['edge']:+.1%}</td></tr><tr class='why'><td colspan='6'>{e(p['reasoning'])}</td></tr>"
        for p in s["positions"]) or "<tr><td colspan='6'>لا صفقات مفتوحة</td></tr>"
    closed_rows = "".join(
        f"<tr><td>{e(c['question'])}</td><td>{e(c['side'])}</td><td>{e(c['result'])}</td>"
        f"<td class='{'pos' if c['pnl'] >= 0 else 'neg'}'>{c['pnl']:+.2f}</td></tr>"
        for c in reversed(closed[-50:])) or "<tr><td colspan='4'>لا شيء بعد</td></tr>"
    an_rows = "".join(
        f"<tr><td><a href='{e(a['url'])}'>{e(a['question'])}</a></td><td>{a['yes_price']:.2f}</td>"
        f"<td>{a.get('est_prob', 0):.2f}</td><td>{e(a.get('confidence', '-'))}</td>"
        f"<td>{a.get('edge', 0):+.1%}</td><td>{'✓' if a.get('traded') else ''}</td><td>${a['cost']:.3f}</td></tr>"
        for a in reversed([a for a in s["analyses"] if not a.get("screened_out")][-40:])) or "<tr><td colspan='7'>لا تحليلات بعد</td></tr>"
    sb = scoreboard(s)
    score_html = ("<p class='sub'>لا توجد أسواق محللة انتهت بعد. تظهر المقارنة عند حسم أول سوق.</p>" if not sb else
                  f"<div class='tw'><table><tr><th>الطريقة</th><th>Brier (أقل = أفضل)</th></tr>"
                  f"<tr><td>سعر السوق</td><td>{sb['market']:.4f}</td></tr>"
                  f"<tr><td>Claude — عينة واحدة</td><td>{sb['single']:.4f}</td></tr>"
                  f"<tr><td>Claude — وسيط {config.ENSEMBLE_SAMPLES} عينات</td><td>{sb['ensemble']:.4f}</td></tr>"
                  f"</table></div><p class='sub'>عدد الأسواق المحسومة: {sb['n']}</p>")
    log = escape("\n".join(reversed(s["log"][-60:])))

    html = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>وكيل التداول التجريبي</title>
<style>
:root{{--bg:#f7f7f5;--card:#fff;--fg:#1d1d1b;--mute:#6b6b66;--line:#e4e4df;--pos:#17803d;--neg:#c0392b;--acc:#2b59c3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--card:#1f1f1d;--fg:#ececea;--mute:#9a9a94;--line:#33332f;--pos:#4cc777;--neg:#ef6b5b;--acc:#7aa2ff}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 system-ui,sans-serif;padding:16px}}
main{{max-width:1000px;margin:auto}} h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:16px;margin:28px 0 8px}}
.sub{{color:var(--mute);font-size:13px}} .warn{{background:#c0392b22;border:1px solid var(--neg);padding:8px 12px;border-radius:8px;margin:12px 0}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:16px 0}}
.k{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}}
.k b{{display:block;font-size:20px;font-variant-numeric:tabular-nums}} .k span{{color:var(--mute);font-size:12px}}
.pos{{color:var(--pos)}} .neg{{color:var(--neg)}}
.spark{{width:100%;height:120px;background:var(--card);border:1px solid var(--line);border-radius:10px}}
.spark .line{{fill:none;stroke:var(--acc);stroke-width:2;vector-effect:non-scaling-stroke}}
.spark .base{{stroke:var(--mute);stroke-dasharray:4 4;vector-effect:non-scaling-stroke}}
.tw{{overflow-x:auto}} table{{width:100%;border-collapse:collapse;background:var(--card);font-size:13px}}
td,th{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:start;vertical-align:top}}
th{{color:var(--mute);font-weight:600}} tr.why td{{color:var(--mute);font-size:12px}} a{{color:var(--acc)}}
pre{{background:var(--card);border:1px solid var(--line);padding:10px;border-radius:10px;font-size:12px;overflow-x:auto;direction:ltr;text-align:left}}
</style></head><body><main>
<h1>وكيل Polymarket التجريبي — {e(s.get('profile', 'default'))} {'(اختبار وهمي)' if mock else ''}</h1>
<div class="sub">أموال افتراضية فقط · القاعدة: اكسب تكلفتك أو أطفئ نفسك · آخر تحديث {e(ledger.now())}</div>
<div class="sub">الفئات: {e(', '.join(config.INCLUDE_TAGS) or 'الكل')} · مستبعد: {e(', '.join(config.EXCLUDE_TAGS) or 'لا شيء')}</div>
{'<div class="warn">بيانات وهمية لاختبار النظام فقط، وليست توقعات حقيقية.</div>' if mock else ''}
{'<div class="warn">الوضع المجاني: بدون مفتاح Claude، يعمل الوكيل على المراجحة ومتابعة الصفقات فقط.</div>' if free else ''}
<div class="kpis">
<div class="k"><span>الحالة</span><b>{status}</b></div>
<div class="k"><span>القيمة الإجمالية</span><b>${eq:.2f}</b></div>
<div class="k"><span>الربح/الخسارة</span><b class="{'pos' if pnl >= 0 else 'neg'}">{pnl:+.2f}</b></div>
<div class="k"><span>النقد</span><b>${s['cash']:.2f}</b></div>
<div class="k"><span>تكلفة التفكير (API)</span><b>${s['api_cost_total']:.2f}</b></div>
<div class="k"><span>إنفاق اليوم / الحد</span><b>${s.get('daily_spend', {}).get(ledger.now()[:10], 0):.2f} / ${config.MAX_API_SPEND_PER_DAY:.0f}</b></div>
<div class="k"><span>متوسط تكلفة التحليل العميق</span><b>{_avg_cost(s)}</b></div>
<div class="k"><span>صفقات مغلقة / رابحة</span><b>{len(closed)} / {wins}</b></div>
</div>
{_spark(s.get('equity_history', []))}
<div class="sub">الخط المتقطع = رأس المال الابتدائي ${config.STARTING_BALANCE:.0f}</div>
<h2>الصفقات المفتوحة</h2><div class="tw"><table><tr><th>السوق</th><th>الجهة</th><th>المبلغ</th><th>سعر الدخول</th><th>السعر الحالي</th><th>الفرق المتوقع</th></tr>{pos_rows}</table></div>
<h2>آخر التحليلات</h2><div class="tw"><table><tr><th>السوق</th><th>سعر السوق</th><th>تقدير الوكيل</th><th>الثقة</th><th>أفضل فرق</th><th>تداول</th><th>التكلفة</th></tr>{an_rows}</table></div>
<h2>مقارنة دقة التوقعات</h2>{score_html}
<h2>الصفقات المغلقة</h2><div class="tw"><table><tr><th>السوق</th><th>الجهة</th><th>النتيجة</th><th>الربح</th></tr>{closed_rows}</table></div>
<h2>السجل</h2><pre>{log}</pre>
</main></body></html>"""
    with open(config.DASHBOARD_FILE, "w") as f:
        f.write(html)
