"""
Gemini's strategy: buy the dip on stock indices, buy strength on gold.

Markets: US500 (S&P 500), JP225 (Nikkei 225) and XAUUSD (gold), on the daily
chart. It only buys, and it holds one trade at a time in each market.

Every day it looks at where the price closes inside the day's range. In the
code this number is called "ibs": 0 is a close at the low of the day, 1 is a
close at the high.

    S&P 500 and Nikkei:  buy when the day closes in the bottom 20% of its range
                         sell when a day closes in the upper half, or after 2 daily bars

    Gold, the opposite:  buy when the day closes in the top 20% of its range
                         sell when a day closes in the lower half, or after 2 daily bars

The check is made once a day, at the close. The trade is made at the next available daily open.
Every trade also has a stop loss, which can close it earlier. The stop
is placed below the signal day's close, at a distance of 2.5 times the
20-day ATR. ATR measures recent daily price movement, including gaps.

The same stop-loss and sizing rules apply to all three markets.
Trade size depends on the account value, the distance to the stop,
and the sizing settings below.

It only buys. No short selling and no take-profit target.
"""
import numpy as np

NAME = "Symmetric Daily IBS Swing (US500, JP225, XAUUSD)"

EQUITIES = ("US500", "JP225")
MOMENTUM = ("XAUUSD",)
MARKETS = EQUITIES + MOMENTUM
DATA = [(m, "D1") for m in MARKETS]

IBS_EDGE = 0.20
IBS_MID = 0.50
MAX_HOLD_BARS = 2
ATR_BARS = 20
STOP_ATR = 2.5
# Position size: every size number below is multiplied by SIZE_TIMES. With 2.29, the max drawdown on the
# training years (2012 to 2020) equals the S&P 500's: 34.0%. Use a lower number to trade smaller.
SIZE_TIMES = 2.29
RISK_PCT = 3.5 * SIZE_TIMES
MAX_SIZE_PCT = 300.0 * SIZE_TIMES


def _atr(b, n):
    prev_close = b.close[-n - 1:-1]
    tr = np.maximum(b.high[-n:], prev_close) - np.minimum(b.low[-n:], prev_close)
    return float(tr.mean())


def _bars_held(b, trade):
    entry_dt64 = np.datetime64(trade.entry_time.tz_localize(None), "ns")
    return int(np.sum(b.time >= entry_dt64))


def on_bar(ctx):
    min_bars = ATR_BARS + 1

    for m in MARKETS:
        if not ctx.new_bar(m, "D1"):
            continue
        b = ctx.bars(m, "D1")
        if len(b) < min_bars:
            continue

        high = float(b.high[-1])
        low = float(b.low[-1])
        close = float(b.close[-1])
        bar_range = high - low
        if bar_range <= 0.0:
            continue

        ibs = (close - low) / bar_range
        is_momentum = m in MOMENTUM

        trades = ctx.positions(m)
        if trades:
            for t in trades:
                held = _bars_held(b, t)
                if is_momentum:
                    should_exit = (ibs < IBS_MID) or (held >= MAX_HOLD_BARS)
                else:
                    should_exit = (ibs > IBS_MID) or (held >= MAX_HOLD_BARS)
                if should_exit:
                    ctx.close(t)
            continue

        if ctx.orders(m):
            continue

        trigger = (ibs > 1.0 - IBS_EDGE) if is_momentum else (ibs < IBS_EDGE)
        if not trigger:
            continue

        atr = _atr(b, ATR_BARS)
        if atr <= 0.0:
            continue

        stop_dist = STOP_ATR * atr
        stop_px = close - stop_dist
        if stop_px <= 0.0:
            continue

        # Note from Revelio Trading.
        # Gemini limits the size of a trade (MAX_SIZE_PCT), but it checks the limit with today's closing price, and
        # the trade is opened at tomorrow's open. If the market opens much lower, close to the stop loss, the trade
        # is much bigger than the limit. An example happened on 8 Aug 2017 with the Nikkei.
        # A trade that big is dangerous. If the price jumps below the stop loss, the loss is much bigger than planned.
        # I think this is a mistake, and I would not personally code it like this. But it is not a bug, and it does not
        # make the test unfair, so for the sake of the contest I left it as Gemini wrote it.
        implied_size_pct = RISK_PCT / (stop_dist / close)
        if implied_size_pct <= MAX_SIZE_PCT:
            ctx.buy(m, risk_pct=RISK_PCT, stop=stop_px, tag="mom" if is_momentum else "reb")
        else:
            ctx.buy(m, size_pct=MAX_SIZE_PCT, stop=stop_px, tag="mom" if is_momentum else "reb")
