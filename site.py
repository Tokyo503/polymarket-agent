"""Builds index.html (the public dashboard page) from the comparison report and agent dashboards.

    python site.py > index.html
"""
import glob
import html
import os

import markdown

import profiles
import report

body = markdown.markdown(report.build(), extensions=["tables"])
links = []
for path in sorted(glob.glob("state/*.html")):
    name = os.path.basename(path)[:-5]
    if name.endswith(".mock"):
        continue
    status = "يعمل" if name in profiles.ACTIVE else "متوقف"
    links.append(f'<a class="chip" href="state/{html.escape(name)}.html">{html.escape(name)} · {status}</a>')

print(f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>وكيل المراجحة</title>
<meta http-equiv="refresh" content="300">
<style>
:root{{--bg:#f7f7f5;--card:#fff;--fg:#1d1d1b;--mute:#6b6b66;--line:#e4e4df;--acc:#2b59c3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--card:#1f1f1d;--fg:#ececea;--mute:#9a9a94;--line:#33332f;--acc:#7aa2ff}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.65 system-ui,sans-serif;padding:16px}}
main{{max-width:900px;margin:auto}} h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:18px}} h3{{font-size:16px;margin-top:24px}}
.sub{{color:var(--mute);font-size:13px;margin-bottom:12px}} a{{color:var(--acc)}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 20px}}
.chip{{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;text-decoration:none}}
.tw{{overflow-x:auto}} table{{border-collapse:collapse;background:var(--card);font-size:14px;min-width:100%}}
td,th{{border-bottom:1px solid var(--line);padding:6px 10px;text-align:start}}
code{{background:var(--card);padding:0 4px;border-radius:4px}}
</style></head><body><main>
<h1>وكيل المراجحة على Polymarket</h1>
<div class="sub">أموال افتراضية فقط · تتحدث الصفحة تلقائيًا كل 5 دقائق</div>
<div class="chips">{''.join(links)}</div>
<div class="tw">{body}</div>
</main></body></html>""")
