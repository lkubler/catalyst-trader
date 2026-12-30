import json
from datetime import datetime, timedelta

import pytest

from catalyst_validator import (
    Article,
    CatalystValidator,
    Direction,
    Freshness,
    Gate,
    Move,
    ScriptedClient,
    Sentiment,
)
from catalyst_validator.llm import LLMError, parse_assessment
from catalyst_validator.prefilter import is_generic, select_articles

NOW = datetime(2026, 3, 12, 12, 0)


def article(headline="Example Corp beats estimates", hours_ago=1.0):
    return Article(headline, "summary", "PressRelease", NOW - timedelta(hours=hours_ago))


def answer(sentiment="positive", confidence=80, flags=()):
    return json.dumps(
        {
            "sentiment": sentiment,
            "confidence": confidence,
            "catalyst_type": "earnings",
            "reason": "test",
            "warning_flags": list(flags),
        }
    )


def run(direction=Direction.UP, articles=None, model=None):
    llm = ScriptedClient(model if model is not None else answer())
    move = Move("EXMP", direction, NOW)
    verdict = CatalystValidator(llm).validate(move, articles or [article()], NOW)
    return verdict, llm


# --- pre-filter ---------------------------------------------------------------


def test_roundups_and_screens_are_generic():
    assert is_generic(article("10 stocks moving in today's session"))
    assert is_generic(article("3 picks that pass the quality screen"))
    assert not is_generic(article("Example Corp raises guidance"))


def test_select_keeps_newest_specific_articles():
    articles = [article(f"Company news {i}", hours_ago=i) for i in range(8)]
    articles.append(article("Top movers this morning", hours_ago=0))
    selected = select_articles(articles, limit=3)
    assert [a.headline for a in selected] == ["Company news 0", "Company news 1", "Company news 2"]


# --- gate ---------------------------------------------------------------------


def test_fresh_matching_catalyst_passes():
    verdict, _ = run()
    assert verdict.gate is Gate.PASS
    assert verdict.freshness is Freshness.FRESH
    assert verdict.drop_reasons == []


def test_only_generic_news_drops_without_calling_the_model():
    verdict, llm = run(articles=[article("Market movers: tech rallies")])
    assert verdict.gate is Gate.DROP
    assert llm.prompts == []


def test_stale_news_drops_without_calling_the_model():
    verdict, llm = run(articles=[article(hours_ago=30)])
    assert verdict.gate is Gate.DROP
    assert verdict.freshness is Freshness.STALE
    assert llm.prompts == []


def test_good_news_does_not_explain_a_falling_price():
    verdict, _ = run(direction=Direction.DOWN, model=answer("positive"))
    assert verdict.gate is Gate.DROP
    assert "contradicts" in verdict.drop_reasons[0]


def test_bad_news_explains_a_falling_price():
    verdict, _ = run(direction=Direction.DOWN, model=answer("negative"))
    assert verdict.gate is Gate.PASS


def test_irrelevant_news_drops():
    verdict, _ = run(model=answer("irrelevant"))
    assert verdict.gate is Gate.DROP


def test_low_confidence_drops():
    verdict, _ = run(model=answer(confidence=40))
    assert verdict.gate is Gate.DROP


def test_dilution_blocks_long_but_not_short():
    up, _ = run(Direction.UP, model=answer("positive", flags=["dilution"]))
    down, _ = run(Direction.DOWN, model=answer("negative", flags=["dilution"]))
    assert up.gate is Gate.DROP
    assert down.gate is Gate.PASS


def test_malformed_model_output_drops_instead_of_passing():
    verdict, _ = run(model="Sure! It looks bullish to me.")
    assert verdict.gate is Gate.DROP
    assert "model output rejected" in verdict.drop_reasons[0]


# --- parsing ------------------------------------------------------------------


def test_parse_tolerates_text_around_the_json():
    parsed = parse_assessment("Here you go:\n" + answer() + "\nHope that helps.")
    assert parsed.sentiment is Sentiment.POSITIVE


@pytest.mark.parametrize(
    "raw",
    [
        '{"sentiment": "bullish", "confidence": 80}',
        '{"sentiment": "positive", "confidence": 150}',
        '{"sentiment": "positive"}',
        "no json here",
    ],
)
def test_parse_rejects_invalid_output(raw):
    with pytest.raises(LLMError):
        parse_assessment(raw)
