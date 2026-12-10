"""Grok's strategy: the Nasdaq 100 with three moving averages.

It trades QQQ, the Nasdaq 100 ETF, on the daily chart. It uses three moving
averages of the closing price: 50, 150 and 200 days. Each average controls a
third of the account:

    Price above all three averages:  100% invested
    Price above two of them:          67% invested
    Price above one of them:          33% invested
    Price below all three:             0% invested, and it waits

So every time the price closes below one of the averages, a third of the
account is sold. Every time it closes back above one, a third is bought again.

The check is made once a day, at the close. The trade is made at the open of
the next day.

It only buys. No short selling, no stop loss, no take profit. It is never more
than 100% invested, so there is no leverage.
"""
import numpy as np

NAME = "Nasdaq: three averages, a third of the account each"

# QQQ is the Nasdaq 100 ETF: no leverage and no overnight financing, which suits a strategy that holds for months.
DATA = [("QQQ", "D1")]

WINDOWS = (50, 150, 200)
# Position size: SIZE_TIMES multiplies the size. With 1.0 the account is 33%, 67% or 100% invested, never more:
# no leverage.
SIZE_TIMES = 1.0
SIZE_PCT = 100 * SIZE_TIMES / len(WINDOWS)


def on_bar(ctx):
    if not ctx.new_bar("QQQ", "D1"):
        return
    b = ctx.bars("QQQ", "D1")
    if len(b) < max(WINDOWS):
        return

    price = b.close[-1]
    slices = sum(1 for window in WINDOWS if price > b.close[-window:].mean())
    held = ctx.positions("QQQ")
    if slices == sum(int(trade.tag) for trade in held):
        return
    for trade in held:              # The judge can only close a whole trade,
        ctx.close(trade)            # so the position is closed and the new amount is bought at the same open.
    if slices:
        ctx.buy("QQQ", size_pct=SIZE_PCT * slices, tag=str(slices))
