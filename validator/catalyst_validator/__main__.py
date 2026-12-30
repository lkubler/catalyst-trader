"""Run the validator on an example file.

    python -m catalyst_validator examples/earnings_beat.json
    python -m catalyst_validator examples/earnings_beat.json --live

Without --live the model answer stored in the example file is used, so this
runs offline and without an API key.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from .llm import AnthropicClient, ScriptedClient
from .models import Article, Direction, Move
from .validator import CatalystValidator


def load_example(path: Path) -> tuple[Move, list[Article], datetime, str]:
    data = json.loads(path.read_text())
    now = datetime.fromisoformat(data["now"])
    move = Move(data["ticker"], Direction(data["direction"]), now)
    articles = [
        Article(a["headline"], a["summary"], a["source"], datetime.fromisoformat(a["published"]))
        for a in data["articles"]
    ]
    return move, articles, now, json.dumps(data.get("model_answer", {}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("example", type=Path)
    parser.add_argument("--live", action="store_true", help="call the real model")
    parser.add_argument("--model", default="claude-haiku-4-5")
    args = parser.parse_args()

    move, articles, now, stored_answer = load_example(args.example)
    llm = AnthropicClient(args.model) if args.live else ScriptedClient(stored_answer)
    verdict = CatalystValidator(llm).validate(move, articles, now)

    print(f"{verdict.ticker}: {verdict.gate.value.upper()}")
    print(f"  sentiment   {verdict.sentiment.value} ({verdict.confidence})")
    print(f"  freshness   {verdict.freshness.value}")
    print(f"  catalyst    {verdict.catalyst_type}")
    print(f"  articles    {verdict.articles_used} of {len(articles)} after pre-filter")
    if verdict.reason:
        print(f"  reason      {verdict.reason}")
    for reason in verdict.drop_reasons:
        print(f"  dropped     {reason}")


if __name__ == "__main__":
    main()
