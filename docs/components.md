# Components

Simplified excerpts. They show the structure of each component, not the production code, and all thresholds are placeholders.

## Screener

Runs on a schedule during market hours. Pulls the day's biggest gainers and losers, computes the move since the open and keeps names that pass basic filters.

```python
class Screener:
    def __init__(self, market_data, store, config):
        self.market_data = market_data
        self.store = store
        self.cfg = config

    def run_once(self, now):
        if now < self.cfg.first_scan_after_open:
            return []                     # the first minutes after the open are noise
        candidates = []
        for quote in self.market_data.top_movers(limit=self.cfg.max_per_side):
            move = quote.change_since_open()
            if abs(move) < self.cfg.early_warning_level:
                continue
            if quote.price < self.cfg.min_price:
                continue
            if quote.projected_daily_volume(now) < self.cfg.volume_multiple * quote.avg_volume_20d:
                continue
            if self.store.recently_seen(quote.ticker):
                continue
            candidates.append(self.store.save_candidate(quote, move, now))
        return candidates
```

Projected volume extrapolates today's volume to a full session, so a move on thin volume is filtered out early in the day instead of only at the close.

## Execution

Takes a validated candidate and decides whether, and how big, to trade. Every guard is a separate check that can only say no.

```python
GUARDS = [
    gate_passed,              # validator said pass
    sentiment_matches_move,   # long only on positive news, short only on negative
    not_a_gap_reversal,       # opening gaps behave differently from intraday momentum
    shortable_if_short,       # broker must be able to borrow the stock
    below_position_limit,     # cap on concurrent positions
    not_already_extended,     # skip if the price ran too far past the entry level
]

def execute(candidate, verdict, broker, account, cfg):
    for guard in GUARDS:
        ok, reason = guard(candidate, verdict, broker, account, cfg)
        if not ok:
            log_skip(candidate, reason)
            return None

    size = position_size(
        equity=account.equity,
        risk_per_trade=cfg.risk_per_trade,
        stop_distance=cfg.stop_distance,
        cap=cfg.max_share_of_equity,
    )
    entry = entry_order(candidate, cfg)       # waits for the move to confirm
    return broker.submit_bracket(entry, size, exits=cfg.exits)
```

Position size is risk-based: the stop distance and the share of equity you are willing to lose on one trade determine the size, with a hard cap per position.

## Broker interface

```python
class Broker(Protocol):
    def submit_order(self, order: Order) -> str: ...
    def submit_bracket(self, entry: Order, qty: int, exits: Exits) -> str: ...
    def wait_for_fill(self, order_id: str, timeout_s: float) -> Fill | None: ...
    def open_positions(self) -> list[Position]: ...
    def is_shortable(self, ticker: str) -> bool: ...
    def account(self) -> Account: ...
    def close_all(self) -> None: ...
```

There is one adapter per broker. The live adapter wraps an event-loop based SDK; one early bug was that the loop was never pumped, so fills were never reported even though orders filled. The fix is in the adapter, and nothing above it had to change.

## Telemetry

Runs next to the live system, writes only to its own tables, never places orders.

```python
def discovery_sweep(universe, snapshots, log, levels, now):
    for ticker, snap in snapshots(universe):          # batched, whole listed universe
        move = snap.change_since_open()
        for level in levels:
            if abs(move) >= level and not log.crossed(ticker, level, now.date()):
                log.record_crossing(ticker, level, now, snap.price)

def end_of_day_compare(log, screener_store, official_bars, day):
    """Which crossings did the screener miss, and how late was it on the rest?"""
    for crossing in log.crossings(day):
        if not official_bars.confirms(crossing):
            crossing.mark_false()
            continue
        seen = screener_store.first_seen(crossing.ticker, day)
        crossing.mark(missed=seen is None, delay=None if seen is None else seen - crossing.time)
```
