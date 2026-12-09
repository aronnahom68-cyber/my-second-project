# Writing a strategy for judge.py

A strategy is one Python file with `DATA` and `on_bar(ctx)`. The judge replays every bar in time order; each time a
bar closes it calls `on_bar(ctx)`. The strategy sees only closed bars and answers with orders. (Full rules: the
docstring at the top of `engine/judge.py`.)

```python
NAME = "My strategy"                 # optional, shown in reports
DATA = [("QQQ", "D1")]               # (market, timeframe) pairs to load: files data/QQQ_D1.csv
SIZE_TIMES = 1.0                     # convention: one number that scales every size

def start(ctx):                      # optional, runs once before the first bar (warm-up state from history)
    ...

def on_bar(ctx):
    if not ctx.new_bar("QQQ", "D1"):
        return
    b = ctx.bars("QQQ", "D1")
    ...
```

Timeframes: `M1 M5 M15 M30 H1 H4 D1`. A strategy may read several markets/timeframes but can only trade a market on
the fastest timeframe it reads, and the bars must line up with 17:00 New York.

## ctx

| Member | Meaning |
| --- | --- |
| `ctx.now` | Current moment, pandas Timestamp in UTC. A bar has just closed. |
| `ctx.equity` | Account value in USD, open trades included. |
| `ctx.balance` | Account value without open trades. |
| `ctx.bars(m, tf)` | Closed bars, oldest first, numpy arrays: `.time .open .high .low .close .volume`; `len(b)`; `b.frame(n)` gives a DataFrame (slower). `b.close[-1]` is the bar that just closed. Read-only. |
| `ctx.new_bar(m, tf)` | True if a bar of that market/timeframe just closed. |
| `ctx.price(m)` | Last bid price. |
| `ctx.positions(m=None)` | Open `Trade`s: `.market .side (+1/-1) .units .entry .entry_time .entry_ns .stop .tag .is_long`. |
| `ctx.orders(m=None)` | Waiting `Order`s. |
| `ctx.buy(m, risk_pct=, size_pct=, stop=, expire_bars=, tag=)` | Long market order, filled at the next bar's open. Give ONE of `risk_pct` (percent of the account lost if the stop is hit; needs `stop`) or `size_pct` (trade value as percent of the account: 100 = 1x, 300 = 3x). |
| `ctx.sell(...)` | Same, short. |
| `ctx.close(x=None)` | Close one Trade, all of a market (`"EURUSD"`), or everything, at the next open. |
| `ctx.cancel(x=None)` | Cancel waiting orders. |
| `ctx.state` | A dict kept between calls: your memory. |

## Fill and cost rules (know them; they shape results)

- Market orders only, filled at the **next bar's open**. No limit or stop-entry orders, no take-profit orders: code
  a target as "close when the close passes X" (it fills at the next open).
- Prices are **bid**. A buy pays bid + spread; a sell gets the bid. The spread is paid once per trade.
- A stop fills at its price when a later bar touches it, or at the open if the bar gaps past it.
- Exits before entries at the same moment. Size uses the account value at fill time.
- Leverage capped at 1:30 total at entry (an order that would exceed it is cut; `orders_cut_by_leverage_cap`).
- Commission per lot (round trip, charged at entry); overnight financing at 17:00 New York each weekday held,
  triple on Wednesday (FX, metals) or Friday (indices). All in `data/markets.csv`.
- Daily account value recorded at 17:00 New York; max drawdown is measured on those values.
- Score = Calmar = CAGR / max drawdown; 0 if not profitable; needs >= 10 trades a year to be ranked.

## Commands

```bash
python judge.py info  --data DIR
python judge.py check STRATEGY --data DIR                 # future-bar + late-start + determinism tests
python judge.py run   STRATEGY --data DIR [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--out results] [--no-log]
```
`--to` uses only bars closed by that date; `--from` opens a fresh $10,000 account that day (earlier bars are history).
Output: `OUT/<strategy file name>/summary.json, equity_daily.csv, trades.csv`. Each run also appends to
`judge_log.csv` unless `--no-log`.

## Price file format

`<MARKET>_<TF>.csv` (or `.parquet`) in the data folder, next to `markets.csv`:
```
time,open,high,low,close,volume
2012-01-11 22:00:00,1.27062,1.2708,1.27058,1.27079,62.2
```
`time` = the moment the bar OPENS, UTC. Daily bars run 17:00-17:00 New York (stamped 21:00 or 22:00 UTC); a stock
or ETF trading day is stamped 17:00 New York of the day before. Strategies on non-USD markets also need
`fx_daily.csv` (`date,EUR,JPY,...`: USD value of one unit at 17:00 New York).

A market not in `markets.csv` cannot be traded: add a row (spread_fixed or spread_pct, commission_usd_per_lot,
lot_size, financing_long/short_pct_per_day, triple_day) using your broker's real costs.

## Common mistakes
- Using `b.close[-1]` and also trading "at the close": you trade at the next open. Plan for gaps.
- Sizing from today's close when the fill is tomorrow's open (Gemini's flaw): check the size after a gap.
- Forgetting time zones and DST for session times: convert with `ctx.now.tz_convert("America/New_York")`.
- Warm-up: return early until `len(b)` covers your longest lookback.
- Not resetting per-day state in `ctx.state` when the day changes.
- Anything that reads a future bar is caught by `check`; fix it, never ignore it.
