# catalyst-trader

An intraday trading system for US stocks. It looks for stocks that move sharply on company news and trades the assumption that complex or high-impact news takes longer to be fully priced in, because not every market participant finds and understands it at the same speed. A language model reads the news; plain code makes every decision.

This repository documents how the system is built. The strategy itself (thresholds, exits, position sizing, prompts) stays private, so most components are shown as simplified excerpts. One component, the [news validator](validator/), is included as a complete, tested module that runs offline.

Research done on and around this system lives in [market-research-notes](https://github.com/lkubler/market-research-notes).

## The idea

News does not reach every market participant at once, and it is not understood at once either. Institutions with dedicated desks read a filing within minutes; many retail traders find the same story hours later, often through the price move itself. A simple headline is usually priced quickly. A complex or high-impact one, such as a major contract, a regulatory decision or a guidance change, leaves more room for misjudgment, and the repricing may happen in stages. The system's hypothesis is that part of the intraday move after such news comes from this delay, and that it can be traded.

That only makes sense if there is real news behind the move. Many large moves have no company-specific cause and reverse. So the system looks for large intraday moves, checks whether a fresh, company-specific catalyst explains them, and trades only when both line up.

## Architecture

```
                 ┌────────────────────────────────────────────┐
  market data ──►│ Screener                                   │  periodic, market-wide
                 │ biggest movers, liquidity and volume check │
                 └───────────────┬────────────────────────────┘
                                 │ candidate crosses early-warning level
                                 ▼
  news API ─────►┌────────────────────────────────────────────┐
                 │ Catalyst validator          (validator/)   │  runs in the background
                 │ pre-filter → freshness → LLM → hard rules  │
                 └───────────────┬────────────────────────────┘
                                 │ pass, and sentiment matches direction
                                 ▼
                 ┌────────────────────────────────────────────┐
                 │ Execution                                  │  rule-based guards,
                 │ entry only once the move is confirmed      │  risk-based sizing
                 └───────────────┬────────────────────────────┘
                                 ▼
                 ┌────────────────────────────────────────────┐
                 │ Broker interface                           │  paper and live broker
                 │ orders, positions, shortability, fills     │  behind one interface
                 └────────────────────────────────────────────┘

  alongside:  telemetry (never trades) · database · daily report · end-of-day flat
```

**Two stages before a trade.** The screener flags a candidate once it crosses an early-warning level. Validation starts right away in the background, so by the time the move reaches the confirmation level the news check is already done. Only then is an order placed.

**Every position is closed the same day.** The thesis is about intraday continuation, so nothing is held overnight.

## Components

| Component | What it does | In this repo |
|---|---|---|
| Screener | Polls the biggest gainers and losers, checks price, liquidity and projected volume, stores candidates | [excerpt](docs/components.md#screener) |
| Catalyst validator | Decides whether news explains the move | [full module](validator/) |
| Execution | Trade guards, position sizing, entry and exit orders | [excerpt](docs/components.md#execution) |
| Broker interface | One interface over a paper broker and a live broker | [excerpt](docs/components.md#broker-interface) |
| Telemetry | Measures the live pipeline without trading, e.g. how many moves the screener missed or saw late | [excerpt](docs/components.md#telemetry) |

## Design decisions

The reasons behind the shape of the system are in [docs/decisions.md](docs/decisions.md). In short:

- **The model reads, code decides.** Every rule that must always hold is enforced in code after the model has answered.
- **Rules instead of an agent team.** The first plan had several LLM agents negotiating each trade. A rule-based executor turned out to be easier to test, cheaper and fully reproducible.
- **Paper first, with a fixed bar for going live.** Changes run on a paper account until a pre-defined sample size is reached.
- **Telemetry that never trades.** New ideas run next to the live system as pure measurement before they can touch an order.
- **Brokers are swappable.** The strategy talks to one interface, so moving from the paper broker to the live broker changed no strategy code.

## Tech

Python 3.12 · Alpaca and Interactive Brokers APIs · Finnhub news · Claude (Anthropic API) · SQLite / PostgreSQL via SQLAlchemy · APScheduler · pytest

## Try the validator

```sh
cd validator
pip install -e ".[dev]"
pytest
python -m catalyst_validator examples/earnings_beat.json
```

Runs offline using stored model answers. Add `--live` and set `ANTHROPIC_API_KEY` to call the real model.

## License

MIT
