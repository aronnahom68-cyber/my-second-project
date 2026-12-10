"""ChatGPT's strategy: opening range breakout on the S&P 500 and the DAX.

Markets: US500 (S&P 500) and DE40 (DAX), on the 5-minute chart. It buys and it
sells short, and it holds one trade at a time.

The opening range is the first 30 minutes after the market opens: 9:30 in
New York for the S&P 500, 9:00 in Frankfurt for the DAX.

    Entry:      the first 5-minute bar that closes outside the range, up to 90
                minutes after the open. A close above the range is a buy, a
                close below is a short. The trade is made at the open of the
                next 5-minute bar. One try a day in each market.
    Stop loss:  the other side of the range.
    Exit:       two and a half hours after the open, if the stop loss was not
                hit before. No take-profit target.

It trades only on days when the first 30 minutes were strong:

    - the breakout goes in the same direction as the first 30 minutes
    - the first 30 minutes moved at least half of their range from open to close
    - the range, as a percentage of the price, is at least as wide as usual
      (the middle value of the previous 20 opening ranges)
    - the range is at least 20 times the spread

Trade size depends on the account value, the distance to the stop loss and the
sizing settings below.
"""
import numpy as np
import pandas as pd

NAME = "ChatGPT: opening range breakout (ORB)"
DATA = [("US500", "M5"), ("DE40", "M5")]
SESSIONS = (("US500", "America/New_York", 570, 0.00006),
            ("DE40", "Europe/Berlin", 540, 0.00003))
RANGE_MINUTES, ENTRY_END, EXIT_MINUTES = 30, 90, 150
# Position size: every size number below is multiplied by SIZE_TIMES. With 2.03, the max drawdown on the
# training years (2012 to 2020) equals the S&P 500's: 34.0%. Use a lower number to trade smaller.
SIZE_TIMES = 2.03
MIN_SPREADS, RISK_PCT, MAX_SIZE_PCT = 20.0, 2.5 * SIZE_TIMES, 1000.0 * SIZE_TIMES
ACTIVITY_DAYS = 20


def opening_range(b, index, opening_utc):
    """The opening range: the first six 5-minute bars after the open. No range if a bar is missing or broken."""
    expected = opening_utc + np.arange(RANGE_MINUTES // 5) * np.timedelta64(5, "m")
    end = index + len(expected)
    if len(b.time[index:end]) != len(expected) or not np.array_equal(b.time[index:end], expected):
        return None
    for values in (b.open[index:end], b.high[index:end], b.low[index:end], b.close[index:end]):
        if not np.all(np.isfinite(values)) or np.any(values <= 0):
            return None
    if (np.any(b.high[index:end] < np.maximum(b.open[index:end], b.close[index:end]))
            or np.any(b.low[index:end] > np.minimum(b.open[index:end], b.close[index:end]))
            or np.any(b.high[index:end] < b.low[index:end])):
        return None
    high, low = float(np.max(b.high[index:end])), float(np.min(b.low[index:end]))
    final_close = float(b.close[end-1])
    body = float(final_close - b.open[index])
    width = high - low
    # Zero-width complete ranges are valid history but cannot qualify to trade.
    return high, low, end, final_close, body, width / final_close


def start(ctx):
    """Runs once at the start. It collects the last 20 opening ranges from the bars before today.
    They are needed for one of the filters: today's range must be at least as wide as usual, and "usual"
    is the middle value of the previous 20 ranges.
    """
    histories = {}
    for market, zone, opening_minute, _ in SESSIONS:
        b = ctx.bars(market, "M5")
        history = []
        if len(b):
            local = pd.DatetimeIndex(b.time).tz_localize("UTC").tz_convert(zone)
            minutes = local.hour * 60 + local.minute
            today_utc = ctx.now.tz_convert(zone).normalize().tz_convert("UTC").tz_localize(None).to_datetime64()
            candidates = np.flatnonzero(
                (minutes == opening_minute) & (local.weekday < 5)
                & (local.second == 0) & (local.microsecond == 0) & (local.nanosecond == 0)
                & (b.time < today_utc)
            )
            for index in candidates[::-1]:
                result = opening_range(b, int(index), b.time[index])
                if result is not None:
                    history.append(result[-1])
                    if len(history) == ACTIVITY_DAYS:
                        break
            history.reverse()
        histories[market] = history
    ctx.state["activity_history"] = histories


def on_bar(ctx):
    now = ctx.now
    clocks = []
    # For both markets: close the trade when its time is up, and cancel an order that is too late.
    for market, zone, opening_minute, spread_fraction in SESSIONS:
        local = now.tz_convert(zone)
        day = local.date()
        elapsed = local.hour * 60 + local.minute - opening_minute
        clocks.append((market, zone, opening_minute, spread_fraction, local, day, elapsed))
        for trade in ctx.positions(market):
            if (trade.entry_time.tz_convert(zone).date() != day
                    or elapsed >= EXIT_MINUTES or elapsed < 0
                    or local.weekday() >= 5):
                ctx.close(trade)
        if elapsed >= ENTRY_END + 5 or elapsed < 0 or local.weekday() >= 5:
            ctx.cancel(market)

    histories = ctx.state["activity_history"]
    for market, zone, opening_minute, spread_fraction, local, day, elapsed in clocks:
        if local.weekday() >= 5:
            continue
        state = ctx.state.get(market)
        if state is None or state["day"] != day:
            state = {"day": day, "attempted": False, "collected": False,
                     "eligible": False, "range": None, "prior_median": None}
            ctx.state[market] = state

        # Once a day, 30 minutes after the open: measure today's opening range and add it to the list of the
        # last 20. This is done every day, also on days with no trade, so the list stays complete.
        # If one of the six bars is missing, there is no range today and no trade.
        if not state["collected"] and elapsed >= RANGE_MINUTES:
            state["collected"] = True
            b = ctx.bars(market, "M5")
            opening = local.normalize() + pd.Timedelta(minutes=opening_minute)
            opening_utc = opening.tz_convert("UTC").tz_localize(None).to_datetime64()
            index = int(np.searchsorted(b.time, opening_utc))
            result = opening_range(b, index, opening_utc)
            if result is not None:
                high, low, end, final_close, body, activity = result
                history = histories[market]
                # "Usual" is worked out from the previous 20 ranges, before today's range is added to the list.
                if len(history) == ACTIVITY_DAYS:
                    state["prior_median"] = float(np.median(history))
                history.append(activity)
                if len(history) > ACTIVITY_DAYS:
                    del history[:-ACTIVITY_DAYS]
                width = high - low
                state["range"] = (high, low, end)
                state["direction"] = 1 if body > 0 else -1
                state["eligible"] = (
                    width > 0
                    and width >= MIN_SPREADS * final_close * spread_fraction
                    and abs(body) >= 0.5 * width
                    and state["prior_median"] is not None
                    and activity >= state["prior_median"]
                )

        if not (RANGE_MINUTES < elapsed <= ENTRY_END) or not ctx.new_bar(market, "M5"):
            continue
        if state["attempted"] or not state["eligible"]:
            continue
        b = ctx.bars(market, "M5")
        high, low, index = state["range"]
        # This is a small safety check for the first day of a backtest: if the test starts after the
        # breakout already happened, the strategy does not jump in late. No trade that day.
        breaks = np.flatnonzero((b.close[index:] > high) | (b.close[index:] < low))
        if len(breaks) == 0:
            continue
        first = index + int(breaks[0])
        state["attempted"] = True
        if first != len(b) - 1 or ctx.positions() or ctx.orders() or ctx.equity <= 0:
            continue
        price = float(b.close[-1])
        side = 1 if price > high else -1
        if side != state["direction"]:
            continue
        sp = price * spread_fraction
        expected_entry = price + sp if side > 0 else price
        stop = low if side > 0 else high + sp
        distance = side * (expected_entry - stop)
        if distance <= 0 or stop <= 0:
            continue
        size = min(MAX_SIZE_PCT, RISK_PCT * expected_entry / distance)
        order = ctx.buy if side > 0 else ctx.sell
        order(market, size_pct=size, stop=stop, expire_bars=1,
              tag="opening range breakout")
