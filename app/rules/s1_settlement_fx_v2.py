"""
Claude's strategy, version 2: three forex trades by the clock and the calendar.

Version 2 keeps every rule of the contest file (s1_settlement_fx.py, unchanged) and changes only these numbers,
found by a search of 69,120 versions (chosen on 2012-2020, tested once on 2021-2026 with real bid/ask prices):
    yen_buy:    9:25 instead of 9:30 (still out at 9:55)
    yen_short:  out at 10:15 instead of 10:30, full weight instead of half
    euro_short: in at 9:30 instead of 9:00 London (still out at 13:00)
    stops:      0.3% (yen) and 0.7% (euro) instead of 0.5% and 1%
    size:       scaled so the 2012-2017 max drawdown is 34%; all open trades capped at 20x the account

Markets: USDJPY and EURUSD. The code reads 5-minute bars to get the prices, but
the strategy itself needs no chart, no indicator and no chart pattern.
Every trade is opened at a fixed time and closed at a fixed time on the same day:

    Trade 1 (yen_buy):     buy USDJPY at 9:25 Tokyo time, close it at 9:55
    Trade 2 (yen_short):   sell USDJPY short at 9:55 Tokyo time, close it at 10:15
    Trade 3 (euro_short):  sell EURUSD short at 9:30 London time, close it at 13:00

The idea behind trades 1 and 2: at 9:55 Tokyo time, Japanese banks fix the
dollar rate of the day (the "fixing"). On the 5th, 10th, 15th, 20th, 25th and
30th of the month, Japanese companies pay their bills, and more of them need
dollars. On those days the dollar tends to rise against the yen before 9:55
and to fall back after. Trade 3 follows a similar habit of the euro: it tends
to weaken against the dollar during European office hours.

    When:       trades 1 and 2 only on those six dates (the date in Tokyo). If
                the date falls on a Saturday or Sunday, they are taken on the
                Friday before. In the code these days are called "settlement
                days". Trade 3 is taken every day from Monday to Friday.
    Entry:      at the entry time, at the open of the 5-minute bar.
    Stop loss:  0.3% away from the price for trades 1 and 2, 0.7% for trade 3.
    Exit:       at the exit time, if the stop loss was not hit before. No
                take-profit target. Nothing is held overnight.

The safety switch. An edge like this can stop working. So for each of the
three trades, the strategy keeps a record on paper: what every past signal
would have made after costs, whether the trade was really taken or not. A
trade is taken only while the sum of its last paper results is above zero:
the last 140 signals for trades 1 and 2, the last 500 for trade 3. When the
sum is not above zero, that trade is switched off. It is still recorded on
paper, and it is switched on again when the sum is back above zero. A trade
that does not have that many past signals yet is always taken.

Trade size. The three trades are sized to carry about the same risk: the more
a trade's result usually moves in a day, the smaller the trade. All three carry
the same risk. With SIZE_TIMES = 1.0, for every $10,000 in the account this is
about 1.5 lots for trade 1, 1.3 lots for trade 2 and 0.6 lots for trade 3
(15x, 13.2x and 6.6x the account).

A few more rules:

    - A trade is skipped if a 5-minute bar is missing in the hour before the
      entry, or if the pair has fewer than 600 bars of history.
    - The stop loss is measured from the last closed price before the entry.
    - The strategy has its own limit: all open trades together are worth at
      most LIMIT_PCT percent of the account. An order that would pass the limit
      is made smaller, and the word "cut" is added to its tag.
    - Tokyo has no summer time. London time follows the summer time of the UK,
      so trade 3 always starts at 9:00 on a London clock.
    - The paper record is built again from the price history every time the
      strategy starts, so a new account decides in the same way as an old one.
"""
import math

import numpy as np
import pandas as pd

NAME = "Claude v2: three forex trades by the clock and the calendar"

TF = "M5"                   # the code reads 5-minute bars

# The three trades, one per line. Each line has nine values, in this order:
#   1. tag:         the name of the trade (the judge writes it in the list of trades)
#   2. pair:        the currency pair
#   3. side:        +1 = buy, -1 = sell short
#   4. clock:       the city whose time is used
#   5. entry time:  (hour, minute)
#   6. exit time:   (hour, minute)
#   7. size weight: 1.0 = normal weight, 0.5 = half the weight
#   8. daily move:  how much the trade's result usually moves in a day (its standard deviation on 2012 to 2020),
#                   in basis points, measured on 2012 to 2017. 1 basis point = 0.01%. The bigger, the smaller the trade.
#   9. settlement:  True = only on settlement days (the 5th, 10th, 15th, 20th, 25th, 30th), False = every weekday
TRADES = [
    ("yen_buy", "USDJPY", +1, "Tokyo", (9, 25), (9, 55), 1.0, 9.21, True),
    ("yen_short", "USDJPY", -1, "Tokyo", (9, 55), (10, 15), 1.0, 10.44, True),
    ("euro_short", "EURUSD", -1, "London", (9, 30), (13, 0), 1.0, 20.73, False),
]

# Position size: every size number below is multiplied by SIZE_TIMES. With 1.0, the max drawdown on the
# training years (2012 to 2017, real bid/ask prices) is 34%, the S&P 500's. Use a lower number to trade smaller.
SIZE_TIMES = 1.0

# The size of a trade, in percent of the account, is:  size weight x SIZE x 10 / daily move
# 1377 gives a max drawdown of 34% on 2012 to 2017.
# With the numbers of this file, that is about 1.5, 1.3 and 0.6 lots for every $10,000 (trades 1, 2 and 3).
SIZE = 1377.0 * SIZE_TIMES

# The strategy's own limit: all open trades together, in percent of the account.
LIMIT_PCT = 2000.0 * SIZE_TIMES       # 20x the account, the cap used in the test

# The stop loss, in percent away from the last closed price. A quick trade lasts up to 65 minutes
# (trades 1 and 2: 30 and 20 minutes) and gets 0.3%. A slower trade (trade 3: 3.5 hours) gets 0.7%.
STOP_QUICK_PCT = 0.3
STOP_SLOW_PCT = 0.7
QUICK_MINUTES = 65

# The safety switch: how many past signals are summed. False = a trade taken every weekday (trade 3): 500.
# True = a trade taken on settlement days only (trades 1 and 2): 140.
SWITCH = {False: 500, True: 140}

# London changes its clock in summer, so the code looks up London time by this name.
# Tokyo never changes its clock: it is always 9 hours ahead of UTC, so it needs no name.
LONDON = "Europe/London"

# Lengths of time in nanoseconds (the bars are stamped in nanoseconds).
MINUTE_NS = 60 * 1_000_000_000
HOUR_NS = 60 * MINUTE_NS
DAY_NS = 24 * HOUR_NS
BAR_NS = 5 * MINUTE_NS

BARS_BEFORE = 12            # the 12 bars of the hour before the entry must all be there
WARMUP_BARS = 600           # no trade before the pair has 600 closed bars (about two days of prices)
SETTLEMENT_DATES = (5, 10, 15, 20, 25, 30)      # trades 1 and 2: on these dates, or on the Friday before a weekend one

# The contest's costs for these pairs, the same as in data/markets.csv. The paper record of the safety switch
# needs them, because paper results are counted after costs.
SPREAD = {"USDJPY": 0.001, "EURUSD": 0.00001}                         # the spread, in price units
COMMISSION = 3.5 / 100000.0                                           # US dollars per unit ($3.50 per lot of 100,000)
DOLLAR_FIRST = ("USDJPY",)                                            # one unit of these pairs is one US dollar

# The price files the judge has to load: the 5-minute bars of every pair that is traded.
DATA = []
for row in TRADES:
    if (row[1], TF) not in DATA:
        DATA.append((row[1], TF))
BY_TAG = {row[0]: row for row in TRADES}                              # to find the line of a trade by its tag


def minute_of(hour_minute):
    """(hour, minute) -> minutes since midnight. Example: (9, 30) -> 570."""
    return hour_minute[0] * 60 + hour_minute[1]


def length_of(row):
    """Minutes from the entry time to the exit time of a trade."""
    return minute_of(row[5]) - minute_of(row[4])


def cost_bp(pair, price):
    """The cost of one whole trade, in basis points of its value: the spread once, and the commission."""
    if pair in DOLLAR_FIRST:
        return SPREAD[pair] / price * 1e4 + COMMISSION * 1e4            # USDJPY: a unit is worth one US dollar
    return (SPREAD[pair] + COMMISSION) / price * 1e4                    # EURUSD: a unit is worth its price in dollars


def minutes_from_utc(ctx, now_ns):
    """How many minutes Tokyo and London are ahead of UTC at this moment.
    London changes with summer time, so this is looked up again every hour."""
    hour = now_ns // HOUR_NS
    memo = ctx.state.get("clock")
    if memo is None or memo[0] != hour:
        stamp = pd.Timestamp(now_ns, tz="UTC")
        london = int(stamp.tz_convert(LONDON).utcoffset().total_seconds() // 60)
        memo = (hour, {"Tokyo": 9 * 60, "London": london})
        ctx.state["clock"] = memo
    return memo[1]


def wall_clock(now_ns, minutes_ahead):
    """The date and time on a local clock that is this many minutes ahead of UTC
    -> (day number, weekday with 0 = Monday, minute of the day). Day number 0 is 1 January 1970."""
    local = now_ns + minutes_ahead * MINUTE_NS
    day = local // DAY_NS
    return day, (day + 3) % 7, (local - day * DAY_NS) // MINUTE_NS      # 1 January 1970 was a Thursday


def utc_of(day, minute, clock):
    """The opposite of wall_clock: the UTC moment, in nanoseconds, of this minute of this local day."""
    local = day * DAY_NS + minute * MINUTE_NS
    if clock == "Tokyo":
        return local - 9 * HOUR_NS
    return int(pd.Timestamp(local).tz_localize(LONDON).value)


def settlement_day(day):
    """True on the 5th, 10th, 15th, 20th, 25th or 30th of a month, and on a Friday when one of these dates falls on
    the Saturday or Sunday after it."""
    def date_of(number):
        return int(str(np.datetime64(int(number), "D"))[8:10])          # the day of the month, 1 to 31
    if date_of(day) in SETTLEMENT_DATES:
        return True
    friday = (day + 3) % 7 == 4
    return friday and (date_of(day + 1) in SETTLEMENT_DATES or date_of(day + 2) in SETTLEMENT_DATES)


def ready(bars, now_ns):
    """True if the pair has 600 closed bars and none of the 12 bars of the last hour is missing."""
    if len(bars) < WARMUP_BARS:
        return False
    stamps = bars.time[-BARS_BEFORE:].astype("int64")
    want = now_ns - BAR_NS * np.arange(BARS_BEFORE, 0, -1)
    return bool(np.array_equal(stamps, want))


def paper_result(bars, pair, side, entry_ns, exit_ns):
    """What one past day of one trade would have made on paper -> (was it a signal, result in basis points or None).

    The day is a signal if the 12 bars of the hour before the entry are all there, the entry bar is there, and
    the pair had at least 600 bars before it. The result is the price move from the open of the entry bar to
    the open of the first bar at or after the exit time, in the direction of the trade, minus the costs. The
    stop loss is not counted. (True, None) means: a signal whose exit bar has not come yet."""
    time = bars.time
    n = len(time)
    i = int(np.searchsorted(time, np.datetime64(entry_ns, "ns")))      # the bar that starts at the entry time
    if i >= n or i < WARMUP_BARS or int(time[i].astype("int64")) != entry_ns:
        return False, None                                # no entry bar, or too little history: not a signal
    stamps = time[i - BARS_BEFORE:i].astype("int64")
    if not np.array_equal(stamps, entry_ns - BAR_NS * np.arange(BARS_BEFORE, 0, -1)):
        return False, None                                # a bar is missing in the hour before: not a signal
    j = int(np.searchsorted(time, np.datetime64(exit_ns, "ns")))       # the first bar at or after the exit time
    if j >= n:
        return True, None                                 # a signal, but its exit bar has not come yet
    price_in, price_out = float(bars.open[i]), float(bars.open[j])
    if not (math.isfinite(price_in) and math.isfinite(price_out) and price_in > 0 and price_out > 0):
        return False, None                                # a price is missing or broken: not a signal
    # The move in basis points, in the direction of the trade, minus the costs.
    return True, side * 1e4 * math.log(price_out / price_in) - cost_bp(pair, price_in)


def past_results(ctx, row, today):
    """The paper results of every past signal of this trade, oldest first. The safety switch reads this list.

    The list is kept in ctx.state and brought up to date from the price history alone, one day after the other,
    starting at the first bar of the file. So a new account gets the same list as an old one."""
    tag, pair, side, clock, entry, exit_, _, _, settlement_only = row
    bars = ctx.bars(pair, TF)
    book = ctx.state.setdefault("paper", {})
    memo = book.get(tag)
    if memo is None:                                      # the first time: start at the first day of the price file
        first_day = int(bars.time[0].astype("int64")) // DAY_NS - 1
        memo = book[tag] = {"results": [], "next": first_day}
    day = memo["next"]
    while day < today:                                    # every day that is not in the list yet
        # Monday to Friday only, and for trades 1 and 2 settlement days only.
        if (day + 3) % 7 <= 4 and (not settlement_only or settlement_day(day)):
            signal, value = paper_result(bars, pair, side, utc_of(day, minute_of(entry), clock),
                                         utc_of(day, minute_of(exit_), clock))
            if signal and value is None:
                break                                     # its exit bar has not come: look again next time
            if signal:
                memo["results"].append(value)
        day += 1
    memo["next"] = day
    return memo["results"]


def is_due(trade, now_ns):
    """True when the clock is at or after the exit time of this open trade."""
    row = BY_TAG.get(trade.tag.split(" ")[0])                           # the tag without the word "cut"
    return row is not None and now_ns >= trade.entry_ns + length_of(row) * MINUTE_NS


def value_in_use(ctx, now_ns):
    """The value of the open trades that stay open, plus the orders still waiting, in percent of the account.
    A trade that is being closed at this bar is left out. One unit of USDJPY is one US dollar."""
    equity = ctx.equity
    if equity <= 0:
        return float("inf")
    total = 0.0
    for trade in ctx.positions():
        if is_due(trade, now_ns):
            continue                                      # it is being closed now: not counted
        price = 1.0 if trade.market in DOLLAR_FIRST else float(ctx.price(trade.market))
        total += trade.units * price
    used = total / equity * 100.0
    for order in ctx.orders():
        used += order.size_pct or 0.0
    return used


def on_bar(ctx):
    """The judge calls this function every time a 5-minute bar closes."""
    now_ns = int(ctx.now.value)

    # 1. Exits: a trade is closed when the clock is at or after its exit time.
    for trade in ctx.positions():
        if is_due(trade, now_ns):
            ctx.close(trade)

    # 2. Entries: at the entry minute of a trade, on the clock of its city, Monday to Friday.
    ahead = minutes_from_utc(ctx, now_ns)
    used = None
    for row in TRADES:
        # units = the size weight, sd_bp = the daily move in basis points (values 7 and 8 of the line).
        tag, pair, side, clock, entry, _, units, sd_bp, settlement_only = row
        day, weekday, minute = wall_clock(now_ns, ahead[clock])
        if weekday > 4 or minute != minute_of(entry):
            continue                                      # a weekend, or not the entry minute of this trade
        if settlement_only and not settlement_day(day):
            continue                                      # trades 1 and 2: not a settlement day
        bars = ctx.bars(pair, TF)
        if not ready(bars, now_ns):
            continue                                      # a bar is missing in the last hour, or too little history

        # The safety switch: once the trade has enough paper results (140, or 500 for trade 3), it is skipped
        # unless the sum of the last 140 (or 500) is above zero.
        results = past_results(ctx, row, day)
        count = SWITCH[settlement_only]
        if len(results) >= count and not sum(results[-count:]) > 0:
            continue

        # The size of the trade in percent of the account, and the strategy's own limit on all open trades together.
        size = units * SIZE * 10.0 / sd_bp
        if used is None:
            used = value_in_use(ctx, now_ns)
        room = LIMIT_PCT - used                           # what is left under the limit
        if room <= 0:
            continue
        if size > room:
            size, tag = room, tag + " cut"                # the order is made smaller to fit under the limit
        used += size

        last = float(bars.close[-1])                      # the last closed price: the stop loss is measured from it
        if not (math.isfinite(last) and last > 0):
            continue                                      # no usable price: no order (the judge would stop the run)
        stop_pct = STOP_QUICK_PCT if length_of(row) <= QUICK_MINUTES else STOP_SLOW_PCT

        # The order: at the market price, valid for one bar only, with its stop loss.
        if side > 0:
            ctx.buy(pair, size_pct=size, stop=last * (1.0 - stop_pct / 100.0), expire_bars=1, tag=tag)
        else:
            ctx.sell(pair, size_pct=size, stop=last * (1.0 + stop_pct / 100.0), expire_bars=1, tag=tag)