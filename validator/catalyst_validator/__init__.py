"""Checks whether news explains a stock's price move before anything trades on it."""

from .llm import AnthropicClient, LLMClient, ScriptedClient
from .models import Article, Direction, Freshness, Gate, Move, Sentiment, Verdict
from .validator import CatalystValidator, ValidatorConfig

__all__ = [
    "AnthropicClient",
    "Article",
    "CatalystValidator",
    "Direction",
    "Freshness",
    "Gate",
    "LLMClient",
    "Move",
    "ScriptedClient",
    "Sentiment",
    "ValidatorConfig",
    "Verdict",
]
