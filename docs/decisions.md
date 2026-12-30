# Design decisions

## The model reads, code decides

A language model is good at reading a press release and telling an earnings beat from a market roundup. It is not good at applying the same rule the same way every time. So the model only produces a structured assessment (sentiment, confidence, catalyst type, warning flags), and every rule that must hold is enforced afterwards in code:

- stale news is dropped before the model is even asked
- good news never justifies a short, bad news never justifies a long
- certain warning flags block a long regardless of how confident the model is
- an answer that does not parse is a drop, never a pass

This also makes the gate testable. The [validator tests](../validator/tests/) cover every one of these rules without an API key.

## Rules instead of an agent team

The original design had a small team of LLM agents (analyst, risk manager, trader) negotiating each trade. It was replaced by a rule-based executor before going live:

- the same input always gives the same order, so a bug can be reproduced
- every guard is one function with one test
- no model call sits between the decision and the order, which matters when the price moves while you wait

The model stayed where it is actually needed: reading text.

## Paper first, with a fixed bar for going live

Every change to the trading logic runs on a paper account first. Before it starts, the change gets a written spec: what is measured, how many qualifying trades are needed before reading the result, and what counts as a pass. The result is read once that sample size is reached, not earlier and not by looking at the curve every day.

This is slower, and it means some ideas get dropped. One example: a pilot that tested whether options could capture the right tail of these moves ran on paper until it reached its sample size, and failed clearly. It never touched real money. The write-up is in [market-research-notes](https://github.com/lkubler/market-research-notes).

## Telemetry that never trades

New ideas first run as pure measurement next to the live system. The discovery scanner is an example: it sweeps the whole listed universe every minute and logs when each stock first crosses the levels the screener cares about. At the end of the day it checks every crossing against official consolidated data and reports which moves the screener missed or saw too late.

It can be wrong, slow or crash without any effect on trading. It only gets promoted into the live path after it has shown, on enough days, that it adds something.

## Brokers are swappable

The strategy never imports a broker SDK. It talks to one small interface (submit order, wait for fill, positions, shortability, account). Paper trading started on one broker; live trading runs on another. Switching meant writing one new adapter, not touching the strategy, and the old adapter is still used for paper runs.

## Flat at the end of every day

The thesis is about continuation within the same session, so the system closes everything before the close and cancels unfilled orders shortly before that. It also skips trading entirely on early-close days, which used to break the end-of-day logic.
