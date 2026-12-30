"""Cheap checks that run before any LLM call.

Most news about a stock that just moved is not about the company at all:
"10 stocks moving in today's session", "3 growth stocks that pass our screen".
These articles mention the ticker because it moved, so they can never explain
why it moved. Dropping them in plain Python saves an API call and keeps the
model from mistaking the coverage for the cause.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .models import Article, Freshness

ROUNDUP_PATTERNS = (
    "stocks moving",
    "stocks to watch",
    "top movers",
    "market movers",
    "midday movers",
    "best stocks",
    "worst stocks",
)

SCREEN_PATTERNS = (
    "passes the",
    "quality screen",
    "value screen",
    "growth screen",
    "meets criteria",
)


def is_generic(article: Article) -> bool:
    headline = article.headline.lower()
    return any(p in headline for p in ROUNDUP_PATTERNS + SCREEN_PATTERNS)


def select_articles(articles: list[Article], limit: int) -> list[Article]:
    """Drop generic coverage and keep the newest `limit` articles."""
    specific = [a for a in articles if not is_generic(a)]
    specific.sort(key=lambda a: a.published, reverse=True)
    return specific[:limit]


def freshness(
    articles: list[Article],
    now: datetime,
    fresh_within: timedelta,
    recent_within: timedelta,
) -> Freshness:
    """Age of the newest article. No articles counts as stale."""
    if not articles:
        return Freshness.STALE
    age = now - max(a.published for a in articles)
    if age <= fresh_within:
        return Freshness.FRESH
    if age <= recent_within:
        return Freshness.RECENT
    return Freshness.STALE
