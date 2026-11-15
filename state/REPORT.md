## تقرير الوكلاء اليومي — 2026-11-15 02:40 UTC

| | **blind** | **ensemble** | **geo** | **single** |
|---|---|---|---|---|
| الحالة | يعمل | يعمل | يعمل | يعمل |
| القيمة الإجمالية | $50.00 | $42.82 | $48.61 | $47.51 |
| الربح/الخسارة | +0.00$ | -7.18$ | -1.39$ | -2.49$ |
| صفقات مفتوحة (منها مراجحة) | 0 (0) | 0 (0) | 0 (0) | 0 (0) |
| صفقات جديدة آخر 24 ساعة | 0 | 0 | 0 | 0 |
| مغلقة / رابحة | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| تكلفة Claude اليوم | $0.00 | $0.43 | $0.00 | $0.33 |
| تكلفة Claude الإجمالية | $0.00 | $7.18 | $1.39 | $2.49 |
| تحليلات عميقة | 0 | 14 | 8 | 13 |
| متوسط تكلفة التحليل العميق | — | $0.51 | $0.17 | $0.19 |
| معدل الإنفاق اليومي (آخر 3 أيام) | $0.00 | $1.69 | $0.46 | $0.70 |
| أيام متبقية بهذا المعدل | — | 25 | 105 | 68 |

### دقة التوقعات (Brier، الأقل أفضل)
- **ensemble** (3 سوقًا محسومًا): السوق 0.1202 · عينة واحدة 0.1274 · الوسيط 0.1304
- **single** (3 سوقًا محسومًا): السوق 0.1202 · عينة واحدة 0.1342 · الوسيط 0.1342

### الإعدادات
- **blind**: أعمى: يقدّر الاحتمال دون أن يرى سعر السوق، تحليل واحد لكل سوق
- **ensemble**: وسيط 3 تحليلات مستقلة لكل سوق (مقلَّص: سوق واحد لكل دورة وحد 1.50$ يوميًا)
- **geo**: الجيوسياسة فقط: أسواق بلا رسوم، تحليل واحد لكل سوق
- **single**: تحليل واحد من Claude لكل سوق (الأرخص)

### آخر الأخطاء
- `ensemble`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `geo`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `geo`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u
- `single`:  screening failed: BadRequestError: Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to u

أموال افتراضية فقط. اللوحات التفصيلية: ملفات `state/*.html` في فرع `agent-state`.
