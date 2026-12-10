# Playbook: trading the four strategies with real money

How each strategy works, exactly as its code in `engine/strategies/` says, and how to carry it out at a broker:
which instrument, when, how big in dollars and lots, where the stop goes, when to get out. Every size here comes
from the strategy's own formula, at the contest's size (`SIZE_TIMES`). For the size right now, on live prices, run
`scripts/live.py <strategy> --account <dollars>`.

Times are New York unless said. "x the account" = position value / account value (1x = no leverage).

---

## Claude - three forex trades set by the clock (`claude.py`)

**Markets:** USDJPY and EURUSD, spot forex (a forex or CFD broker). Reads 5-minute bars.

| Trade | Direction | Opens | Closes | Days | Size | Stop |
| --- | --- | --- | --- | --- | --- | --- |
| `yen_buy` | BUY USDJPY | 09:30 Tokyo | 09:55 Tokyo | settlement days only | 17.2x the account | 0.5% below entry |
| `yen_short` | SELL USDJPY | 09:55 Tokyo | 10:30 Tokyo | settlement days only | 7.2x | 0.5% above entry |
| `euro_short` | SELL EURUSD | 09:00 London | 13:00 London | every weekday | 6.5x | 1.0% above entry |

- **Settlement days** ("gotobi"): the 5th, 10th, 15th, 20th, 25th and 30th of the month, and the Friday before when
  one of those falls on a weekend. Japanese companies settle dollar bills on these dates; the 09:55 Tokyo fixing
  pushes USDJPY up before it and lets it fall after.
- **In New York time:** 09:30 / 09:55 / 10:30 Tokyo = 19:30 / 19:55 / 20:30 the evening before (20:30 / 20:55 /
  21:30 while New York is on summer time). 09:00-13:00 London = 04:00-08:00 (03:00-07:00 or 05:00-09:00 for the
  few weeks a year when London and New York change clocks on different dates).
- **Safety switch:** each trade keeps a record of what every past signal would have made after costs. A trade is
  taken only while the sum of its last 140 results (`yen_buy`, `yen_short`) or 500 (`euro_short`) is above zero.
  It switches itself back on. `live.py` shows which trades are ON.
- **Other checks:** no trade if any 5-minute bar of the hour before is missing. All open Claude trades together are
  kept under 22.6x the account.
- **Exits:** only two - the stop, or the clock. No profit target. Never hold past the close time.
- **Sizing formula:** size % = weight x 629 x 2.26 x 10 / daily move (bp): weights 1, 0.5, 1; daily moves 8.28,
  9.89, 21.98 bp. One USDJPY lot = 100,000 US dollars; one EURUSD lot = 100,000 euros.

| Account | `yen_buy` | `yen_short` | `euro_short` (EURUSD at 1.09) | Loss if the stop is hit |
| --- | --- | --- | --- | --- |
| $100 | $1,717 = 0.017 lots | $719 = 0.007 lots | $647 = 0.006 lots | $8.60 / $3.60 / $6.50 |
| $1,000 | $17,170 = 0.17 lots | $7,190 = 0.07 lots | $6,470 = 0.06 lots | $86 / $36 / $65 |
| $10,000 | $171,700 = 1.72 lots | $71,900 = 0.72 lots | $64,700 = 0.59 lots | $860 / $360 / $650 |

- **Small accounts:** most brokers' smallest trade is 0.01 lots. Below about $140 (`yen_short`) or $170
  (`euro_short`) rounding up to 0.01 makes the trade bigger than the rules, and the losses with it.
- **How to place it:** at the open time, a market order with the stop attached. The code measures the stop from
  the last price just before entry (the close of the 5-minute bar before): x (1 - 0.005) for the buy, x (1 + 0.005)
  for `yen_short`, x (1 + 0.010) for `euro_short`. Set an alarm for the close time and close
  with a market order. If you miss the open by more than a few minutes, skip that day: the code only enters on the
  entry bar.
- **Broker needs:** leverage of at least 1:20 on majors (EU/UK retail limit is 1:30, US 1:50), a raw spread near
  0.1 pip on EURUSD and 0.1 pip on USDJPY (or a tight spread plus about $3.50 commission per lot per round trip). The edge
  per trade is small: wider spreads eat it first.

---

## Gemini - buy weak closes in stock indices, strong closes in gold (`gemini.py`)

**Markets:** US500 (S&P 500), JP225 (Nikkei 225), XAUUSD (gold) - index and gold CFDs. Daily bars that run 17:00
to 17:00 New York. One decision a day, at 17:00; orders fill at the reopen (about 18:00 New York).

**IBS** (where the day closed inside its range) = (close - low) / (high - low): 0 = at the low, 1 = at the high.

| Market | Buy at the next open when | Sell at the next open when (whichever first) |
| --- | --- | --- |
| US500, JP225 | IBS < 0.20 (closed near the day's low) | IBS > 0.50 at a close, or 2 days held |
| XAUUSD | IBS > 0.80 (closed near the day's high) | IBS < 0.50 at a close, or 2 days held |

- Long only. One position per market at a time; up to three at once.
- **Stop:** entry-day close - 2.5 x ATR (ATR = the average daily range of the last 20 days, gaps included).
- **Size:** the loss at the stop is 8.0% of the account (3.5% x 2.29). Position value = 8.0% / stop distance %,
  capped at 6.9x the account. So: x the account = 3.2 / (ATR as % of price). ATR 1% -> 3.2x; ATR 2% -> 1.6x;
  ATR 0.5% -> 6.4x.

| Account | ATR 1% of price | ATR 2% | Loss at the stop |
| --- | --- | --- | --- |
| $100 | $321 position | $160 | $8.02 |
| $1,000 | $3,206 | $1,603 | $80.15 |
| $10,000 | $32,060 | $16,030 | $801.50 |

  Units to order = position value / price (JP225 is priced in yen: divide by the yen price x USD per yen).
  Example: $1,000 account, US500 at 7,277, ATR 1% -> $3,206 / 7,277 = 0.44 units.
- **How to place it:** check just before 17:00 New York (`live.py gemini` shows the IBS lines at the live price);
  if the close gives a buy, buy at the reopen with the stop attached. Exit by the rule at a close, as a market
  order at the next reopen. With all three open, up to about 24% of the account is at risk at once.
- **Broker needs:** index and gold CFDs with small minimum sizes (0.01-0.1 units) and overnight financing you know.
  Holding over the weekend means a gap risk past the stop.

---

## Grok - the Nasdaq 100 above three moving averages (`grok.py`)

**Market:** QQQ (the Nasdaq 100 ETF) - any stock broker. Daily bars. No leverage, no shorting, no stop.

- Each day at the close, count how many of three averages of the closing price QQQ is above: 50, 150 and 200 days.
- Hold one third of the account in QQQ for each: 3 -> 100%, 2 -> 67%, 1 -> 33%, 0 -> all cash.
- When the count changes, trade at the next open (09:30) to the new amount. Nothing else.
- A close above an average means above the average of the last N closes **including today's**. So the level to
  beat today = the average of the previous N-1 closes (`live.py grok` prints the three levels).

| Account | One third | QQQ shares per third (QQQ at $650) |
| --- | --- | --- |
| $100 | $33 | 0.05 (fractional shares needed) |
| $1,000 | $333 | 0.51 |
| $10,000 | $3,333 | 5.13 |

- **How to place it:** after 16:00 check the count; if it changed, place a market-on-open order for the difference
  (the code closes and reopens the whole position; buying or selling only the difference gives the same holding).
- Fits stock-only accounts, school stock games and custodial accounts.

---

## ChatGPT - opening-range breakout (`chatgpt.py`)

**Markets:** US500 (cash session opens 09:30 New York) and DE40 (DAX, opens 09:00 Frankfurt = 03:00 New York).
Index CFDs, 5-minute bars. One try per market per day.

1. **The range:** high and low of the first 30 minutes (six 5-minute bars).
2. **Filters, all needed:** the 30 minutes moved from open to close at least half the range (a clear direction);
   the range, as % of price, is at least the median of the last 20 days' ranges; the range is at least 20 spreads.
3. **Entry:** the first 5-minute **close** outside the range, within 90 minutes of the open, only in the direction
   of the first 30 minutes. If the first close outside is the other way, no trade that day. Market order at the
   next bar's open. Only one ChatGPT trade open at a time (across both markets).
4. **Stop:** the other side of the range. **Exit:** 150 minutes after the open (12:00 for US500, 05:30 New York for
   DE40), or the stop.
5. **Size:** the loss at the stop is 5.1% of the account (2.5% x 2.03); position value = 5.1% / stop distance %,
   capped at 20.3x. A range 0.5% wide -> about 10x the account.

| Account | Range 0.5% wide | Range 1% wide | Loss at the stop |
| --- | --- | --- | --- |
| $100 | $1,015 position | $508 | $5.08 |
| $1,000 | $10,150 | $5,075 | $50.75 |
| $10,000 | $101,500 | $50,750 | $507.50 |

- **How to place it:** be at the screen from the open to 90 minutes after. `live.py chatgpt` shows the range, the
  trigger price and the window. Enter after the 5-minute candle closes beyond the line, stop on the far side, close
  at the exit time.

---

## Running two at once: Claude + Gemini in one account (`claude_and_gemini.py`)

Both strategies trade the same account, each at its full size, each managing only its own trades. They trade
different markets and different hours, so they rarely clash; when both are in, exposure is Claude's size plus
Gemini's (often 8-20x together). Size each trade from the whole account value. `live.py both` shows both desks.

---

## Who can trade what (United States)

- Forex (Claude) and margin need an account holder aged 18+. US retail forex leverage is capped at 1:50 on majors.
- Index and gold CFDs (Gemini, ChatGPT) are not offered to US residents. US equivalents: micro futures (MES for the
  S&P 500, MGC for gold; Nikkei futures are larger) or, without leverage, ETFs (SPY, a Japan ETF, GLD) - with ETFs
  the size is capped at what the account holds, so the strategy's size does not fit.
- Under 18: a custodial (UTMA/UGMA) account can hold stocks and ETFs, no margin, no forex: Grok's QQQ fits.

## Habits that keep the rules intact

- Take every signal the rules give; skipping the ones that feel bad changes the strategy.
- Use the code's exact times, stops and exits. Moving a stop or holding past the exit is a different strategy.
- Keep a log: date, trade, planned size, fill, exit, result. Compare fills with the plan every week.
- Decide in advance the size of drop at which you cut the size in half (for example, a fall of a quarter of the
  account) and keep to it.
