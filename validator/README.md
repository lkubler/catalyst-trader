# catalyst-validator

Decides whether news explains a stock's price move. It is the gate between the screener and any order in [catalyst-trader](../), extracted here as a standalone module.

```
articles ──► pre-filter ──► freshness ──► LLM ──► hard rules ──► pass / drop
             drop roundups   newest one    JSON     code, not
             and screens     too old?      answer   the model
             keep newest N   → drop
```

## Run it

```sh
pip install -e ".[dev]"
pytest
python -m catalyst_validator examples/earnings_beat.json
```

```
EXMP: PASS
  sentiment   positive (86)
  freshness   recent
  catalyst    earnings
  articles    1 of 2 after pre-filter
  reason      Record quarter and raised guidance, released this morning.
```

The examples include the model's answer, so this runs offline. To call the real model:

```sh
pip install -e ".[live]"
export ANTHROPIC_API_KEY=...
python -m catalyst_validator examples/earnings_beat.json --live
```

## What it checks

1. **Pre-filter.** Market roundups ("10 stocks moving today") and style screens ("3 stocks that pass the quality screen") mention a stock *because* it moved, so they can never explain the move. They are dropped in plain Python before any API call.
2. **Freshness.** If the newest remaining article is too old, the result is a drop and the model is not called.
3. **Model.** The model gets the remaining articles and returns JSON: sentiment, confidence, catalyst type, warning flags. The answer is parsed strictly; anything malformed is a drop.
4. **Hard rules**, in code:
   - no catalyst → drop
   - sentiment contradicts the direction of the move → drop (good news does not explain a falling price)
   - confidence below the minimum → drop
   - blocking warning flags such as dilution → drop for longs

All thresholds live in `ValidatorConfig` and the defaults are examples, not the values used in production.

## Use it in code

```python
from datetime import datetime
from catalyst_validator import CatalystValidator, AnthropicClient, Move, Direction

validator = CatalystValidator(AnthropicClient("claude-haiku-4-5"))
verdict = validator.validate(Move("EXMP", Direction.UP, now), articles, now)

if verdict.gate.value == "pass":
    ...
```

`CatalystValidator` only depends on an object with a `complete(prompt) -> str` method, so any model client works, and tests use `ScriptedClient`.

## Layout

```
catalyst_validator/
  models.py      data types
  prefilter.py   generic-article filter and freshness
  llm.py         prompt, strict JSON parsing, model clients
  validator.py   the gate and its hard rules
  __main__.py    command-line demo
examples/        three cases: a real catalyst, roundups only, news that contradicts the move
tests/           every rule above, no API key needed
```
