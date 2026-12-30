"""The language-model step, behind a small interface.

The validator only depends on `LLMClient`. That keeps it testable without an
API key and makes the model swappable: the tests use `ScriptedClient`, a real
run uses `AnthropicClient`.

The model is asked for JSON and its answer is parsed strictly. Anything that
does not parse into a valid `LLMAssessment` raises, and the validator turns
that into a drop. A malformed answer is never read as a pass.
"""

from __future__ import annotations

import json
from typing import Protocol

from .models import Article, LLMAssessment, Move, Sentiment

PROMPT = """You check whether news explains a stock's price move.

Ticker: {ticker}
Move: {direction}

Articles, newest first:
{articles}

Is there a recent, company-specific catalyst that explains this move
(earnings, regulatory decision, merger, contract, guidance, analyst action)?
Market roundups, sector moves and articles that only describe the price
action do not count.

Answer with JSON only:
{{
  "sentiment": "positive" | "negative" | "irrelevant",
  "confidence": 0-100,
  "catalyst_type": "short label, or none",
  "reason": "one sentence",
  "warning_flags": ["dilution", "short_report", ...]
}}"""


class LLMError(Exception):
    pass


class LLMClient(Protocol):
    def complete(self, prompt: str) -> str: ...


def build_prompt(move: Move, articles: list[Article]) -> str:
    lines = [
        f"- [{a.published:%Y-%m-%d %H:%M}] {a.source}: {a.headline}\n  {a.summary}"
        for a in articles
    ]
    return PROMPT.format(
        ticker=move.ticker,
        direction=move.direction.value,
        articles="\n".join(lines),
    )


def parse_assessment(raw: str) -> LLMAssessment:
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise LLMError("no JSON object in model output")
    try:
        data = json.loads(raw[start : end + 1])
        sentiment = Sentiment(str(data["sentiment"]).lower())
        confidence = int(data["confidence"])
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        raise LLMError(f"invalid model output: {exc}") from exc
    if not 0 <= confidence <= 100:
        raise LLMError(f"confidence out of range: {confidence}")
    flags = data.get("warning_flags") or []
    return LLMAssessment(
        sentiment=sentiment,
        confidence=confidence,
        catalyst_type=str(data.get("catalyst_type", "none")),
        reason=str(data.get("reason", "")),
        warning_flags=tuple(str(f) for f in flags),
    )


class ScriptedClient:
    """Returns a fixed answer. Used in tests and the offline demo."""

    def __init__(self, answer: str):
        self.answer = answer
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer


class AnthropicClient:
    """Real model call. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""

    def __init__(self, model: str, max_tokens: int = 400):
        import anthropic

        self._client = anthropic.Anthropic()
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, prompt: str) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in response.content if block.type == "text")
