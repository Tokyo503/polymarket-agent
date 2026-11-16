## تقرير الوكلاء اليومي — 2026-11-16 22:15 UTC

| | **blind** | **single** |
|---|---|---|
| الحالة | يعمل | يعمل |
| القيمة الإجمالية | $50.00 | $47.51 |
| الربح/الخسارة | +0.00$ | -2.49$ |
| صفقات مفتوحة (منها مراجحة) | 0 (0) | 0 (0) |
| صفقات جديدة آخر 24 ساعة | 0 | 0 |
| مغلقة / رابحة | 0 / 0 | 0 / 0 |
| تكلفة Claude اليوم | $0.00 | $0.00 |
| تكلفة Claude الإجمالية | $0.00 | $2.49 |
| تحليلات عميقة | 0 | 13 |
| متوسط تكلفة التحليل العميق | — | $0.19 |
| معدل الإنفاق اليومي (آخر 3 أيام) | $0.00 | $0.70 |
| أيام متبقية بهذا المعدل | — | 68 |

### دقة التوقعات (Brier، الأقل أفضل)
- **single** (3 سوقًا محسومًا): السوق 0.1202 · عينة واحدة 0.1342 · الوسيط 0.1342

### الإعدادات
- **blind**: أعمى: يقدّر الاحتمال دون أن يرى سعر السوق، تحليل واحد لكل سوق
- **single**: تحليل واحد من Claude لكل سوق (الأرخص)

### آخر الأخطاء
- `blind`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `blind`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `single`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `single`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u

### وكلاء متوقفون (النتيجة النهائية)
- **ensemble** (أُوقف 2026-11-15): $42.82 (-7.18$)، 14 تحليلًا، 0 صفقات، تكلفة Claude $7.18
- **geo** (أُوقف 2026-11-15): $48.61 (-1.39$)، 8 تحليلًا، 0 صفقات، تكلفة Claude $1.39

أموال افتراضية فقط. اللوحات التفصيلية: ملفات `state/*.html` في فرع `agent-state`.
