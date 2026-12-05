"""Free forecaster: pacing gate, screener parsing, no-key behaviour. Offline. Run: python tests/test_freecast.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import agent  # noqa: E402
import brain_free  # noqa: E402
import config  # noqa: E402
import profiles  # noqa: E402

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


def test_gate_waits_an_hour():
    s = {"analyses": [], "free_last_think": (NOW - timedelta(minutes=20)).isoformat()}
    assert "waiting" in agent.free_gate(s, NOW)
    s["free_last_think"] = (NOW - timedelta(minutes=config.FREE_MIN_GAP_MIN + 1)).isoformat()
    assert agent.free_gate(s, NOW) == ""


def test_gate_daily_limit_counts_deep_analyses_only():
    at = NOW.isoformat()
    s = {"analyses": [{"at": at, "screened_out": True}] * 50}
    assert agent.free_gate(s, NOW) == ""
    s["analyses"] += [{"at": at}] * config.FREE_MAX_ESTIMATES_PER_DAY
    assert "limit" in agent.free_gate(s, NOW)


def test_parse_scores_keeps_known_ids_and_clamps():
    txt = 'sure {"scores": [{"id": "1", "score": 14}, {"id": "9", "score": 7}, {"id": "2", "score": "x"}]}'
    assert brain_free.parse_scores(txt, {"1", "2"}) == {"1": 10}
    assert brain_free.parse_scores("no json", {"1"}) == {}


def test_no_keys_means_not_available():
    old = {k: os.environ.pop(k, None) for k in ("GEMINI_FREE_API_KEY", "GROQ_API_KEY")}
    try:
        assert not brain_free.available()
    finally:
        for k, v in old.items():
            if v is not None:
                os.environ[k] = v


def test_groq_fallback_is_never_traded():
    b = brain_free.FreeBrain()
    b.gemini_key, b.groq_key = "", "x"
    b._groq = lambda system, prompt: '{"probability": 0.9, "confidence": "high", "reasoning": "r"}'
    est, cost, searches = b.estimate({"question": "q", "end_date": "2026-12-31", "description": "d"})
    assert est["confidence"] == "low" and cost == 0.0 and searches == 0


def test_profile_is_blind_free_and_skips_arbitrage():
    p = profiles.PROFILES["freecast"]
    assert p["FREE_BRAIN"] and p["BLIND"] and p["ARB_ENABLED"] is False
    assert "freecast" in profiles.ACTIVE


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
