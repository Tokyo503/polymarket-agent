"""Claude estimates the true probability of a market, using web search for fresh news."""
import json
import os
import re
from datetime import datetime, timezone

import anthropic
from pydantic import BaseModel

import config

SYSTEM = """You are a calibrated forecaster working for a small trading agent that pays for every
one of your calls out of its own balance. If its balance hits zero it is shut down, so wasted
trades and overconfidence kill it.

For the prediction market you are given:
1. Search the web for the latest relevant news, data, polls, odds or official statements.
2. Estimate the probability that the market resolves YES, following its exact resolution rules.
3. The market price is usually well informed. Only move far from it when you found concrete,
   recent evidence the market seems to be missing. "No strong evidence" means stay close to the price.

Finish with one JSON object on its own, and nothing after it:
{"probability": <0..1>, "confidence": "low"|"medium"|"high", "reasoning": "<2-4 sentences citing the key evidence>"}"""


def _client():
    key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip().strip('"').strip("'")
    if key and (not key.startswith("sk-ant-") or len(key) < 60):
        # never print the key itself; its shape is enough to diagnose a wrong paste
        print(f"warning: ANTHROPIC_API_KEY does not look like an API key "
              f"(starts with {key[:7]!r}..., length {len(key)}); expected the full sk-ant-... key (100+ "
              f"characters) shown once when it is created at console.anthropic.com/settings/keys")
    if not key:
        raise SystemExit("Set ANTHROPIC_API_KEY first (or run with --mock to test without it).")
    # Explicit base_url: the official API, not whatever the shell environment points at.
    return anthropic.Anthropic(base_url="https://api.anthropic.com", api_key=key, max_retries=3)


def cost_of(usage):
    c = (usage.input_tokens * config.PRICE_INPUT_PER_MTOK
         + usage.output_tokens * config.PRICE_OUTPUT_PER_MTOK
         + (usage.cache_read_input_tokens or 0) * config.PRICE_CACHE_READ_PER_MTOK
         + (usage.cache_creation_input_tokens or 0) * config.PRICE_CACHE_WRITE_PER_MTOK) / 1e6
    stu = getattr(usage, "server_tool_use", None)
    searches = (getattr(stu, "web_search_requests", 0) or 0) if stu else 0
    return c + searches * config.PRICE_PER_WEB_SEARCH, searches


# Blind mode: Claude never sees the market price, so it cannot anchor on it.
SYSTEM_BLIND = """You are a calibrated forecaster working for a small trading agent that pays for every
one of your calls out of its own balance. If its balance hits zero it is shut down, so
overconfidence kills it.

For the question you are given:
1. Search the web for the latest relevant news, data, polls, base rates or official statements.
   Do not look up prediction-market or betting prices for this question: form your own view.
2. Estimate the probability that it resolves YES, following its exact resolution rules.
3. Start from a base rate for this kind of event, then adjust for the specific evidence.

Finish with one JSON object on its own, and nothing after it:
{"probability": <0..1>, "confidence": "low"|"medium"|"high", "reasoning": "<2-4 sentences citing the key evidence>"}"""


SCREEN_SYSTEM = """You triage prediction markets for a trading agent that pays for every deep analysis.
Score each market 0-10 for how likely careful web research could reveal that its price is wrong by
more than 8 percentage points. Score high when: the outcome depends on checkable facts, schedules,
data releases, polls or official statements; news may have moved recently; the market is niche.
Score low when: it is a coin flip, pure sports/game outcome, heavily traded and efficient, or
depends on unknowable private decisions. Be stingy: most markets deserve 0-4."""


class ScreenScore(BaseModel):
    id: str
    score: int


class ScreenResult(BaseModel):
    scores: list[ScreenScore]


def screen_cost(usage):
    return (usage.input_tokens * config.SCREEN_PRICE_INPUT_PER_MTOK
            + usage.output_tokens * config.SCREEN_PRICE_OUTPUT_PER_MTOK) / 1e6


def _extract_json(text):
    for match in reversed(list(re.finditer(r"\{[^{}]*\"probability\"[^{}]*\}", text, re.S))):
        try:
            d = json.loads(match.group(0))
            p = float(d["probability"])
            if 0 <= p <= 1:
                return {"probability": p,
                        "confidence": str(d.get("confidence", "low")).lower(),
                        "reasoning": str(d.get("reasoning", ""))[:800]}
        except (ValueError, KeyError, TypeError):
            continue
    return None


class ClaudeBrain:
    def __init__(self):
        self.client = _client()

    def screen(self, markets):
        """Cheap first pass: returns ({market_id: score}, cost)."""
        lines = "\n".join(f"{m['id']} | YES {m['yes_price']:.2f} | closes {m['end_date'][:10]} | "
                          f"{','.join(m['tags'][:4])} | {m['question']}" for m in markets)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        resp = self.client.messages.parse(
            model=config.SCREEN_MODEL,
            max_tokens=4000,
            system=SCREEN_SYSTEM,
            messages=[{"role": "user", "content": f"Today: {now}\nid | price | closes | tags | question\n{lines}"}],
            output_config={"effort": "low"},
            output_format=ScreenResult,
        )
        cost = screen_cost(resp.usage)
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            return {}, cost
        return {s.id: max(0, min(10, s.score)) for s in resp.parsed_output.scores}, cost

    def estimate(self, m, samples=None):
        """Median of several independent forecasts. Returns (estimate, cost, searches)."""
        samples = samples or config.ENSEMBLE_SAMPLES
        results, cost, searches = [], 0.0, 0
        for _ in range(samples):
            est, c, s = self._estimate_once(m)
            cost += c
            searches += s
            if est:
                results.append(est)
        return combine(results), cost, searches

    def _estimate_once(self, m):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        blind = getattr(config, "BLIND", False)
        price_line = ("" if blind else
                      f"Current YES price: {m['yes_price']:.3f} (bid {m['best_bid']}, ask {m['best_ask']})\n")
        prompt = (f"Current time: {now}\n\nQuestion: {m['question']}\nCloses: {m['end_date']}\n"
                  f"{price_line}\nResolution rules:\n{m['description']}")
        messages = [{"role": "user", "content": prompt}]
        total_cost, total_searches, text = 0.0, 0, ""
        for _ in range(4):  # resume on pause_turn
            resp = self.client.beta.messages.create(
                model=config.MODEL,
                max_tokens=16000,
                system=SYSTEM_BLIND if blind else SYSTEM,
                messages=messages,
                tools=[{"type": "web_search_20260209", "name": "web_search",
                        "max_uses": config.WEB_SEARCH_MAX_USES}],
                output_config={"effort": config.EFFORT},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            c, s = cost_of(resp.usage)
            total_cost += c
            total_searches += s
            text = "".join(b.text for b in resp.content if b.type == "text")
            if resp.stop_reason == "pause_turn":
                messages = messages + [{"role": "assistant", "content": resp.content}]
                continue
            if resp.stop_reason == "refusal":
                return None, total_cost, total_searches
            break
        return _extract_json(text), total_cost, total_searches


def combine(results):
    """Median probability; confidence drops when the samples disagree."""
    if not results:
        return None
    ps = sorted(r["probability"] for r in results)
    n = len(ps)
    median = ps[n // 2] if n % 2 else (ps[n // 2 - 1] + ps[n // 2]) / 2
    rank = {"low": 0, "medium": 1, "high": 2}
    conf = sorted((rank.get(r["confidence"], 0) for r in results))[n // 2]
    spread = ps[-1] - ps[0]
    if spread > 0.15:
        conf = min(conf, 0)  # samples disagree strongly: don't trust the median
    elif spread > 0.08:
        conf = min(conf, 1)
    closest = min(results, key=lambda r: abs(r["probability"] - median))
    return {"probability": median, "confidence": ["low", "medium", "high"][conf],
            "reasoning": closest["reasoning"], "samples": [round(p, 3) for p in
                                                            (r["probability"] for r in results)],
            "spread": round(spread, 3)}


class MockBrain:
    """Pipeline test only: no API calls, no cost, never finds an edge except by construction."""

    def screen(self, markets):
        return {m["id"]: (8 if int(m["id"]) % 3 == 0 else 3) for m in markets}, 0.0

    def estimate(self, m, samples=None):
        base = min(0.99, m["yes_price"] + (0.12 if int(m["id"]) % 5 == 0 else 0.01))
        res = [{"probability": min(0.99, base + d), "confidence": "medium",
                "reasoning": "MOCK estimate for testing the pipeline - not a real forecast."}
               for d in (-0.01, 0.0, 0.02)[:samples or config.ENSEMBLE_SAMPLES]]
        return combine(res), 0.0, 0
