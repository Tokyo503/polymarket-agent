"""Free forecaster (2026-12-05): the blind agent's job on free AI tiers instead of Claude.

  - Estimate: Gemini on a key from a Google AI Studio project WITHOUT billing (secret GEMINI_FREE_API_KEY), with
    Google Search grounding so the forecast can read fresh news. A project without billing cannot be charged.
  - Screen (and the estimate's fallback): Groq's free tier (secret GROQ_API_KEY, gpt-oss-120b). A fallback estimate
    has no web search, so its confidence is forced to "low" and it is recorded but never traded.
  - Every call costs $0, so nothing is charged to the agent's balance. Rate limits are kept by agent.py
    (FREE_MIN_GAP_MIN between thinking cycles, FREE_MAX_ESTIMATES_PER_DAY).
Paper money only, like every agent here. Stdlib + requests only.
"""
import json
import os
import re
from datetime import datetime, timezone

import requests

import config
from brain import SCREEN_SYSTEM, SYSTEM_BLIND, _extract_json

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
# Groq's Cloudflare refuses the default python User-Agent (403 "error code: 1010").
UA = "polymarket-agent/1.0 (+https://github.com/Tokyo503/polymarket-agent)"


def keys():
    """(gemini_key, groq_key); empty strings when a secret is not set."""
    return (os.environ.get("GEMINI_FREE_API_KEY", "").strip(), os.environ.get("GROQ_API_KEY", "").strip())


def available():
    return any(keys())


def parse_scores(text, ids):
    """Screener text -> {id: 0..10} for known ids only. Pure."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return {}
    items = d.get("scores", []) if isinstance(d, dict) else []
    out = {}
    for it in items if isinstance(items, list) else []:
        try:
            i, sc = str(it["id"]), int(it["score"])
        except (KeyError, TypeError, ValueError):
            continue
        if i in ids:
            out[i] = max(0, min(10, sc))
    return out


class FreeBrain:
    def __init__(self):
        self.gemini_key, self.groq_key = keys()
        self.model = os.environ.get("GEMINI_FREE_MODEL", "").strip() or config.FREE_GEMINI_MODEL
        self.groq_model = config.FREE_GROQ_MODEL

    # --- providers -------------------------------------------------------------------------------------------
    def _gemini(self, system, prompt, search):
        if not self.gemini_key:
            return None
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4096}}
        if search:
            body["tools"] = [{"google_search": {}}]
        r = requests.post(GEMINI_URL.format(model=self.model), json=body, timeout=120,
                          headers={"x-goog-api-key": self.gemini_key, "User-Agent": UA})
        if r.status_code != 200:
            print(f"  [free] gemini HTTP {r.status_code}: {r.text[:160]}")
            return None
        try:
            parts = r.json()["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, ValueError):
            return None
        return "".join(p.get("text", "") for p in parts).strip() or None

    def _groq(self, system, prompt):
        if not self.groq_key:
            return None
        r = requests.post(GROQ_URL, timeout=120,
                          headers={"Authorization": f"Bearer {self.groq_key}", "User-Agent": UA},
                          json={"model": self.groq_model, "temperature": 0.2, "max_tokens": 4096,
                                "reasoning_effort": "low",
                                "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": prompt}]})
        if r.status_code != 200:
            print(f"  [free] groq HTTP {r.status_code}: {r.text[:160]}")
            return None
        try:
            return (r.json()["choices"][0]["message"].get("content") or "").strip() or None
        except (KeyError, IndexError, ValueError):
            return None

    # --- the brain interface agent.py uses (same as ClaudeBrain) ---------------------------------------------
    def screen(self, markets):
        lines = "\n".join(f"{m['id']} | YES {m['yes_price']:.2f} | closes {m['end_date'][:10]} | "
                          f"{','.join(m['tags'][:4])} | {m['question']}" for m in markets)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        prompt = (f"Today: {now}\nid | price | closes | tags | question\n{lines}\n\n"
                  'Answer with one JSON object only: {"scores": [{"id": "<id>", "score": <0-10>}, ...]}')
        text = self._groq(SCREEN_SYSTEM, prompt) or self._gemini(SCREEN_SYSTEM, prompt, search=False)
        return parse_scores(text, {m["id"] for m in markets}), 0.0

    def estimate(self, m, samples=None):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        # blind: the price is never shown, so the forecast cannot anchor on it
        prompt = (f"Current time: {now}\n\nQuestion: {m['question']}\nCloses: {m['end_date']}\n\n"
                  f"Resolution rules:\n{m['description'][:3000]}")
        text = self._gemini(SYSTEM_BLIND, prompt, search=True)
        est = _extract_json(text or "")
        if est:
            est["reasoning"] = "[gemini+search] " + est["reasoning"]
            return est, 0.0, 1
        text = self._groq(SYSTEM_BLIND + "\nYou cannot search the web: rely on base rates and what you know.",
                          prompt)
        est = _extract_json(text or "")
        if est:
            est["confidence"] = "low"   # no fresh news: recorded for the accuracy score, never traded
            est["reasoning"] = "[groq, no search] " + est["reasoning"]
        return est, 0.0, 0
