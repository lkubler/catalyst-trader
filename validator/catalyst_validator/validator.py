"""The gate: news in, pass or drop out.

Order of operations:

1. Pre-filter: drop generic coverage, keep the newest few articles.
2. Freshness: how old is the newest remaining article?
3. Model: is there a company-specific catalyst, and which way does it point?
4. Hard rules: checks in code that the model cannot override.

Step 4 is the point. The model is good at reading a press release and bad at
being consistently strict, so every rule that must always hold lives in code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .llm import LLMClient, LLMError, build_prompt, parse_assessment
from .models import Article, Direction, Freshness, Gate, Move, Sentiment, Verdict
from .prefilter import freshness, select_articles


@dataclass
class ValidatorConfig:
    # Example values. Tune them on your own data.
    max_articles: int = 5
    fresh_within: timedelta = timedelta(hours=4)
    recent_within: timedelta = timedelta(hours=12)
    min_confidence: int = 60
    blocking_flags: frozenset[str] = field(
        default_factory=lambda: frozenset({"dilution", "short_report"})
    )


class CatalystValidator:
    def __init__(self, llm: LLMClient, config: ValidatorConfig | None = None):
        self.llm = llm
        self.config = config or ValidatorConfig()

    def validate(self, move: Move, articles: list[Article], now: datetime) -> Verdict:
        cfg = self.config
        selected = select_articles(articles, cfg.max_articles)
        fresh = freshness(selected, now, cfg.fresh_within, cfg.recent_within)

        if not selected:
            return self._drop(move, fresh, ["no company-specific news"])
        if fresh is Freshness.STALE:
            # Old news cannot explain a move happening now. Skip the model.
            return self._drop(move, fresh, ["news is stale"], articles_used=len(selected))

        try:
            assessment = parse_assessment(self.llm.complete(build_prompt(move, selected)))
        except LLMError as exc:
            return self._drop(move, fresh, [f"model output rejected: {exc}"], len(selected))

        verdict = Verdict(
            ticker=move.ticker,
            gate=Gate.PASS,
            sentiment=assessment.sentiment,
            confidence=assessment.confidence,
            freshness=fresh,
            catalyst_type=assessment.catalyst_type,
            reason=assessment.reason,
            articles_used=len(selected),
        )
        verdict.drop_reasons = self._hard_rules(move, verdict, assessment.warning_flags)
        if verdict.drop_reasons:
            verdict.gate = Gate.DROP
        return verdict

    def _hard_rules(self, move: Move, v: Verdict, flags: tuple[str, ...]) -> list[str]:
        reasons = []
        if v.sentiment is Sentiment.IRRELEVANT:
            reasons.append("no catalyst found")
        expected = Sentiment.POSITIVE if move.direction is Direction.UP else Sentiment.NEGATIVE
        if v.sentiment is not Sentiment.IRRELEVANT and v.sentiment is not expected:
            reasons.append("news contradicts the direction of the move")
        if v.confidence < self.config.min_confidence:
            reasons.append(f"confidence {v.confidence} below {self.config.min_confidence}")
        blocking = sorted(set(flags) & self.config.blocking_flags)
        if blocking and move.direction is Direction.UP:
            reasons.append("blocking flags: " + ", ".join(blocking))
        return reasons

    @staticmethod
    def _drop(move: Move, fresh: Freshness, reasons: list[str], articles_used: int = 0) -> Verdict:
        return Verdict(
            ticker=move.ticker,
            gate=Gate.DROP,
            sentiment=Sentiment.IRRELEVANT,
            confidence=0,
            freshness=fresh,
            drop_reasons=reasons,
            articles_used=articles_used,
        )
