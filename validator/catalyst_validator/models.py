"""Data types passed between the validator's stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Direction(str, Enum):
    UP = "up"
    DOWN = "down"


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    IRRELEVANT = "irrelevant"


class Freshness(str, Enum):
    FRESH = "fresh"
    RECENT = "recent"
    STALE = "stale"


class Gate(str, Enum):
    PASS = "pass"
    DROP = "drop"


@dataclass(frozen=True)
class Article:
    headline: str
    summary: str
    source: str
    published: datetime


@dataclass(frozen=True)
class Move:
    """A price move the screener flagged and wants explained."""

    ticker: str
    direction: Direction
    observed_at: datetime


@dataclass(frozen=True)
class LLMAssessment:
    """What the language model returns, already parsed and type-checked."""

    sentiment: Sentiment
    confidence: int
    catalyst_type: str
    reason: str
    warning_flags: tuple[str, ...] = ()


@dataclass
class Verdict:
    ticker: str
    gate: Gate
    sentiment: Sentiment
    confidence: int
    freshness: Freshness
    catalyst_type: str = "none"
    reason: str = ""
    drop_reasons: list[str] = field(default_factory=list)
    articles_used: int = 0
