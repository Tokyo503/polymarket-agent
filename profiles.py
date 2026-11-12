"""Agents that run side by side, each with its own $50 virtual account.

They differ in one setting each, so after a few weeks the daily report shows which choice
forecasts better and survives longer. Every agent also gets its own daily spending cap.
"""

PROFILES = {
    "single": {
        "about": "تحليل واحد من Claude لكل سوق (الأرخص)",
        "ENSEMBLE_SAMPLES": 1,
    },
    "ensemble": {
        "about": "وسيط 3 تحليلات مستقلة لكل سوق",
        "ENSEMBLE_SAMPLES": 3,
    },
    "geo": {
        "about": "الجيوسياسة فقط: أسواق بلا رسوم، تحليل واحد لكل سوق",
        "ENSEMBLE_SAMPLES": 1,
        "INCLUDE_TAGS": ["geopolitics"],
        "EXCLUDE_TAGS": [],
    },
}

# Applies to every profile unless the profile sets its own value.
COMMON = {
    "MAX_API_SPEND_PER_DAY": 3.00,   # 3 agents x $3 = at most $9/day in total
}


def apply(name, config):
    if name not in PROFILES:
        raise SystemExit(f"unknown profile {name!r}; choose from {', '.join(PROFILES)}")
    for k, v in {**COMMON, **PROFILES[name]}.items():
        if k != "about":
            setattr(config, k, v)
    config.STATE_FILE = f"state/{name}.json"
    config.DASHBOARD_FILE = f"state/{name}.html"
    config.PROFILE = name
