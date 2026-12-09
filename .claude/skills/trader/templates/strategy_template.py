"""<Strategy name>: <one line>.

Market / timeframe: <e.g. US500 daily>
Idea: <why this edge might exist - the flow, premium or habit behind it>

Rules (mechanical: two people reading them place the same trades)
    Entry:      <...>
    Exit:       <...>
    Stop loss:  <...>
    Size:       <...>
    No trade:   <when it stays flat>

Build period: <e.g. 2012-2020>.  Unseen period: <e.g. 2021 onward>, run once at the end.
Variants tried on the build period: <n> (keep this honest).
Not financial advice.

Example below: a long-only trend filter (close above its 200-day average) with an ATR stop. Replace it.
"""
import numpy as np

NAME = "Template: close above the 200-day average"
MARKET, TF = "US500", "D1"
DATA = [(MARKET, TF)]

TREND_DAYS = 200           # few, round parameters
ATR_DAYS = 20
STOP_ATR = 3.0
RISK_PCT_BASE = 1.0        # percent of the account lost if the stop is hit
SIZE_TIMES = 1.0           # scales every size; pick it from the drawdown you can stand
RISK_PCT = RISK_PCT_BASE * SIZE_TIMES
MAX_SIZE_PCT = 100.0 * SIZE_TIMES   # never more than 1x the account at this setting


def atr(b, n):
    prev = b.close[-n - 1:-1]
    tr = np.maximum(b.high[-n:], prev) - np.minimum(b.low[-n:], prev)
    return float(tr.mean())


def on_bar(ctx):
    if not ctx.new_bar(MARKET, TF):
        return
    b = ctx.bars(MARKET, TF)
    if len(b) < max(TREND_DAYS, ATR_DAYS + 1):
        return                                   # warm-up

    close = float(b.close[-1])
    trend_up = close > float(b.close[-TREND_DAYS:].mean())
    held = ctx.positions(MARKET)

    if held:
        if not trend_up:
            ctx.close(MARKET)                    # exit at the next open
        return
    if ctx.orders(MARKET) or not trend_up:
        return

    stop = close - STOP_ATR * atr(b, ATR_DAYS)
    if stop <= 0:
        return
    # Size from risk, then cap it. The fill is at the NEXT open: after a gap the real risk differs.
    size = min(MAX_SIZE_PCT, RISK_PCT / ((close - stop) / close))
    ctx.buy(MARKET, size_pct=size, stop=stop, tag="trend")
