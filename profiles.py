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
        "about": "وسيط 3 تحليلات مستقلة لكل سوق (مقلَّص: سوق واحد لكل دورة وحد 1.50$ يوميًا)",
        "ENSEMBLE_SAMPLES": 3,
        "ANALYZE_PER_CYCLE": 1,
        "MAX_API_SPEND_PER_DAY": 1.50,
    },
    "geo": {
        "about": "الجيوسياسة فقط: أسواق بلا رسوم، تحليل واحد لكل سوق",
        "ENSEMBLE_SAMPLES": 1,
        "INCLUDE_TAGS": ["geopolitics"],
        "EXCLUDE_TAGS": [],
    },
    "blind": {
        "about": "أعمى: يقدّر الاحتمال دون أن يرى سعر السوق، تحليل واحد لكل سوق",
        "ENSEMBLE_SAMPLES": 1,
        "BLIND": True,
    },
    "freecast": {
        "about": "متوقِّع مجاني: Gemini المجاني مع بحث Google (احتياطي Groq)، أعمى عن السعر، بلا مراجحة، حتى 20 تحليلًا يوميًا",
        "FREE_BRAIN": True,
        "BLIND": True,
        "ENSEMBLE_SAMPLES": 1,
        "ANALYZE_PER_CYCLE": 1,
        "ARB_ENABLED": False,
    },
    "arb": {
        "about": "مجاني بالكامل: صيد المراجحة فقط، بدون Claude",
        "FREE": True,
    },
}

# Agents the workflow runs. The others keep their saved state as history.
ACTIVE = ["arb", "freecast"]   # freecast thinks only when its free keys are set; otherwise it just waits
RETIRED_ON = {"ensemble": "2026-11-15", "geo": "2026-11-15", "single": "2026-11-19", "blind": "2026-11-19"}

# Applies to every profile unless the profile sets its own value.
COMMON = {
    "MAX_API_SPEND_PER_DAY": 3.00,   # single, geo, blind $3 each + ensemble $1.50 = at most $10.50/day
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
