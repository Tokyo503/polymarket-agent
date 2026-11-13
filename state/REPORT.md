## تقرير الوكلاء اليومي — 2026-11-13 12:16 UTC

| | **ensemble** | **geo** | **single** |
|---|---|---|---|
| الحالة | يعمل | يعمل | يعمل |
| القيمة الإجمالية | $45.92 | $49.46 | $49.12 |
| الربح/الخسارة | -4.08$ | -0.54$ | -0.88$ |
| صفقات مفتوحة (منها مراجحة) | 0 (0) | 0 (0) | 0 (0) |
| صفقات جديدة آخر 24 ساعة | 0 | 0 | 0 |
| مغلقة / رابحة | 0 / 0 | 0 / 0 | 0 / 0 |
| تكلفة Claude اليوم | $1.99 | $0.54 | $0.49 |
| تكلفة Claude الإجمالية | $4.08 | $0.54 | $0.88 |
| تحليلات عميقة | 8 | 3 | 5 |
| متوسط تكلفة التحليل العميق | $0.51 | $0.18 | $0.18 |
| معدل الإنفاق اليومي (آخر 3 أيام) | $2.04 | $0.27 | $0.44 |
| أيام متبقية بهذا المعدل | 23 | 182 | 111 |

### دقة التوقعات (Brier، الأقل أفضل)
- **ensemble** (1 سوقًا محسومًا): السوق 0.1892 · عينة واحدة 0.2025 · الوسيط 0.2116
- **single** (1 سوقًا محسومًا): السوق 0.1892 · عينة واحدة 0.2025 · الوسيط 0.2025

### الإعدادات
- **ensemble**: وسيط 3 تحليلات مستقلة لكل سوق
- **geo**: الجيوسياسة فقط: أسواق بلا رسوم، تحليل واحد لكل سوق
- **single**: تحليل واحد من Claude لكل سوق (الأرخص)

### آخر الأخطاء
- `geo`:  screening failed: AuthenticationError: Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}, 'request_id': 'req_011CgxTjDT6vaYcoo1sBJvyr'}
- `geo`:  the Anthropic API rejected ANTHROPIC_API_KEY: check the secret holds the full sk-ant-api03-... key, with no spaces, and that the key is active and has credit
- `single`:  screening failed: AuthenticationError: Error code: 401 - {'type': 'error', 'error': {'type': 'authentication_error', 'message': 'invalid x-api-key'}, 'request_id': 'req_011CgxTiupTQAkNRer5V5dhY'}
- `single`:  the Anthropic API rejected ANTHROPIC_API_KEY: check the secret holds the full sk-ant-api03-... key, with no spaces, and that the key is active and has credit

أموال افتراضية فقط. اللوحات التفصيلية: ملفات `state/*.html` في فرع `agent-state`.
