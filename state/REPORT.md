## تقرير الوكلاء اليومي — 2026-11-13 02:42 UTC

| | **ensemble** | **geo** | **single** |
|---|---|---|---|
| الحالة | يعمل | يعمل | يعمل |
| القيمة الإجمالية | $46.91 | $49.80 | $49.28 |
| الربح/الخسارة | -3.09$ | -0.20$ | -0.72$ |
| صفقات مفتوحة (منها مراجحة) | 0 (0) | 0 (0) | 0 (0) |
| صفقات جديدة آخر 24 ساعة | 0 | 0 | 0 |
| مغلقة / رابحة | 0 / 0 | 0 / 0 | 0 / 0 |
| تكلفة Claude اليوم | $0.99 | $0.20 | $0.32 |
| تكلفة Claude الإجمالية | $3.09 | $0.20 | $0.72 |
| تحليلات عميقة | 6 | 1 | 4 |
| متوسط تكلفة التحليل العميق | $0.51 | $0.20 | $0.18 |
| معدل الإنفاق اليومي (آخر 3 أيام) | $1.54 | $0.10 | $0.36 |
| أيام متبقية بهذا المعدل | 30 | 500 | 138 |

### دقة التوقعات (Brier، الأقل أفضل)
- لم يُحسم بعد أي سوق حلله الوكلاء.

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
