# Four AIs, four trading strategies

This is the code from a video on my YouTube channel, Revelio Trading.

Four AIs (ChatGPT, Claude, Gemini and Grok) each built a trading strategy on price data from 2012 to 2020.
The strategies were then run on January 2021 to November 2026, years of prices the AIs never received.
The winner is the strategy with the best Calmar ratio in those years.

**This is not financial advice.** Everything here is a backtest. A backtest is not a promise. Three of the four
strategies use leverage, and you can lose money fast. Read "Assumptions and limits" before you trade any of it.

## What is in this repository

| File | What it is |
| --- | --- |
| `strategies/claude.py` | Claude's strategy: three trades by the clock, on USDJPY and EURUSD. |
| `strategies/grok.py` | Grok's strategy: the Nasdaq 100 ETF above three moving averages. |
| `strategies/gemini.py` | Gemini's strategy: buy the dip on the S&P 500 and the Nikkei, buy strength on gold. |
| `strategies/chatgpt.py` | ChatGPT's strategy: opening range breakout on the S&P 500 and the DAX. |
| `judge.py` | The backtest program. All four strategies were tested with it. |
| `data/markets.csv` | The trading costs of every market. |

This repository lets you read the four strategies and see exactly how they were tested. The price data is **not**
in it, so you cannot reproduce the results from this repository alone. See "Price data" below.

## The four strategies

**Claude** trades the clock and the calendar, with no indicator. On Japanese payment days (the 5th, 10th, 15th,
20th, 25th and 30th of the month, or the Friday before when one of them falls on a weekend) it buys USDJPY at 9:30
Tokyo time, closes at 9:55 and goes short until 10:30. Every weekday it goes short EURUSD at 9:00 London time and
closes at 13:00. Stop loss: 0.5% on the two yen trades, 1% on the euro trade. A safety switch pauses a trade while
the sum of its last results on paper is negative.

**Grok** holds QQQ, the Nasdaq 100 ETF, on the daily chart. The account is split into three parts: one is invested
while the close is above the 50-day average, one above the 150-day average, one above the 200-day average. So it is
0%, 33%, 67% or 100% invested, never more. No stop loss, no short selling, no leverage.

**Gemini** trades the daily chart. On the S&P 500 and the Nikkei it buys at the next open when the day closes in the
bottom fifth of its range. It sells at the next open when a day closes in the upper half of its range, or after two
days. On gold the rule is flipped: it buys when the day closes in the top fifth. Stop loss: 2.5 times the 20-day
average true range.

**ChatGPT** day-trades the S&P 500 and the DAX on 5-minute bars. The first 30 minutes after the market opens are the
opening range. It trades the first 5-minute close outside the range, only in the direction of those first 30 minutes,
with the stop loss on the other side of the range. The trade is closed two and a half hours after the open.

The exact rules are in each file.

## Results

Every account starts with $10,000.

**Training years, 2012 to 2020** (the AIs had this data)

| | Ending account value | Return a year | Max drawdown | Calmar | Trades |
| --- | --- | --- | --- | --- | --- |
| Claude | $633,789 | +58.8% | 34.0% | 1.73 | 3,493 |
| Gemini | $229,104 | +41.8% | 34.0% | 1.23 | 921 |
| Grok | $26,220 | +11.4% | 18.6% | 0.61 | 187 |
| ChatGPT | $34,170 | +14.7% | 34.0% | 0.43 | 747 |
| S&P 500, bought and held | $29,007 | +12.6% | 34.0% | 0.37 | |

**Unseen years, 1 January 2021 to 27 November 2026** (the AIs never received this data)

| Place | | Ending account value | Return a year | Max drawdown | Calmar | Trades |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Claude | $57,981 | +34.7% | 22.7% | 1.53 | 2,039 |
| 2 | Grok | $20,811 | +13.2% | 14.3% | 0.92 | 130 |
| 3 | Gemini | $85,956 | +43.9% | 55.9% | 0.79 | 713 |
| 4 | S&P 500, bought and held | $19,437 | +11.9% | 25.3% | 0.47 | |
| 5 | ChatGPT | $20,619 | +13.0% | 38.8% | 0.34 | 619 |

- **Calmar ratio** = return a year divided by max drawdown. It is the score of the contest.
- **Ending account value** includes trades that are still open on the last day.
- **The S&P 500 line** is the index bought and held: price only, with no dividends and no costs.

## How the test works

`judge.py` replays the market bar by bar. Each time a bar closes, it calls the strategy. The strategy sees only bars
that have closed, and answers with orders.

- Every order is a market order. It is filled at the open of the next bar.
- A stop loss is filled at its price when a later bar reaches it, or at the open if a bar opens beyond it.
- Prices are bid prices. A buy pays the spread on top.
- The size of a trade is a percentage of the account value at the moment it is filled.
- Leverage is capped at 1:30 when a trade is opened.
- The account value is recorded every day at 17:00 New York. Max drawdown is measured on those daily values.

The full list of rules is at the top of `judge.py`.

### Trading costs

| Market | Spread | Commission | Overnight financing |
| --- | --- | --- | --- |
| EURUSD, USDJPY | 0.1 pip | $3.50 per lot (100,000 units) | 0.004% of the trade value a day |
| S&P 500 (US500) | 0.006% of the price | none | 0.01% a day |
| DAX (DE40) | 0.003% of the price | none | 0.01% a day |
| Nikkei (JP225) | 0.006% of the price | none | 0.01% a day |
| Gold (XAUUSD) | 0.002% of the price | $3 per lot (100 ounces) | 0.01% a day |
| QQQ | 0.003% of the price | none | none |

**The commission is for the whole round trip**: opening and closing together, not per side. It is charged once, when
the trade opens. $3.50 is what I pay at my broker. Many brokers charge about twice as much: see "Assumptions and
limits" for what that does to the winning strategy.

Financing is charged at 17:00 New York on every weekday a trade is held, and three times on one weekday to cover the
weekend (Wednesday for forex and gold, Friday for indices). All costs are in `data/markets.csv`.

In that file, the column `lot_size` is the number of units in one lot. The judge uses it only to work out the
commission, so it is 0 for the markets that have no commission per lot.

### Position size

Each strategy file has one line, `SIZE_TIMES`, that multiplies every size in the file.

- For Claude, Gemini and ChatGPT I set it so that the max drawdown on the training years equals the S&P 500's: 34.0%.
  That makes the three comparable.
- For Grok it is 1.0: the account is at most 100% invested.

To trade smaller, use a lower number. Two examples from the unseen years:

| | Return a year | Max drawdown | Calmar |
| --- | --- | --- | --- |
| Gemini at half size (`SIZE_TIMES = 1.145`) | +22.0% | 31.4% | 0.70 |
| Claude at the size it chose itself (`SIZE_TIMES = 1.0`) | +14.7% | 10.3% | 1.43 |

## Run it

You need Python 3 with the packages numpy and pandas (`pip install numpy pandas`). I tested with Python 3.13,
numpy 2.3 and pandas 2.2.

Nothing runs right after the download: the price files are not in this repository. First put them in the `data`
folder, next to `markets.csv` (see "Price data" below). Then:

```
python judge.py info
python judge.py run strategies/grok.py --to 2021-01-01
python judge.py run strategies/grok.py --from 2021-01-01 --to 2026-11-28
python judge.py check strategies/grok.py
```

- `info` lists the price files it finds and the costs.
- `run` backtests one strategy and writes `summary.json`, `equity_daily.csv` and `trades.csv` to `results/`.
- `--to 2021-01-01` uses only the bars up to the end of 2020: the training years.
- `--from 2021-01-01 --to 2026-11-28` opens a new $10,000 account on 1 January 2021 and stops after 27 November
  2026: the unseen years. Earlier bars are history only.
- `check` cuts the data at three dates and tests that the strategy gives the same orders. It catches a strategy that
  reads future bars by mistake.

## Price data

I cannot redistribute the price data. These were my sources:

- **Dukascopy**: forex, gold and the stock indices, as bid prices.
- **Yahoo Finance**: QQQ, daily. The download button on Yahoo's website now needs a paid plan, but there are other
  ways to get the same daily prices.

**Without the price files you can read the strategies and the judge. You cannot run them, and you cannot reproduce
the results in the tables above.** For that you need the files below, in the format below.

I also cleaned the downloaded data before I built the price files: I removed the bars from the weekend and one
short block of clearly wrong prices in the Nikkei (26 August 2025). So the right file format is not enough to get
exactly the same numbers. Another download, or other choices in the preparation, can give different results.

| Strategy | Files it needs in `data/` |
| --- | --- |
| Claude | `EURUSD_M5.csv`, `USDJPY_M5.csv`, `fx_daily.csv` |
| Grok | `QQQ_D1.csv` |
| Gemini | `US500_D1.csv`, `JP225_D1.csv`, `XAUUSD_D1.csv`, `fx_daily.csv` |
| ChatGPT | `US500_M5.csv`, `DE40_M5.csv`, `fx_daily.csv` |

**A price file** is named `<MARKET>_<TIMEFRAME>.csv`, for example `QQQ_D1.csv` or `EURUSD_M5.csv`. The name must
be exactly this, whatever your data source calls the market: rename your file if you need to. The easiest strategy
to try is Grok's, because it needs one file only. A price file looks like this:

```
time,open,high,low,close,volume
2012-01-11 22:00:00,1.27062,1.2708,1.27058,1.27079,62.2
2012-01-11 22:05:00,1.2708,1.27099,1.27075,1.27079,76.42
```

- `time` is the moment the bar **opens**, in UTC.
- I built the 5-minute and the daily files from Dukascopy's 1-minute bid bars. At Dukascopy the indices are called
  `USA500.IDX/USD` (US500), `DEU.IDX/EUR` (DE40) and `JPN.IDX/JPY` (JP225).
- A daily bar runs from 17:00 New York to 17:00 New York the next day, as on most MetaTrader charts. So its time
  stamp is 22:00 UTC in winter and 21:00 UTC in summer.
- For QQQ, the bar of a trading day is stamped 17:00 New York of the day before, like the other daily files. The
  prices are plain prices, without dividends.

**`fx_daily.csv`** turns results in yen and euros into US dollars. It has one row per day:

```
date,EUR,JPY
2012-01-02,1.29335,0.01300661
```

Each number is the value of one euro or one yen in US dollars at 17:00 New York on that day. The judge uses a day's
value from the next day on. The file must start before the first trade.

## Assumptions and limits

Know these before you trust the numbers.

1. **Costs.** One fixed spread per market, the same at every hour and in every year. No slippage: a stop loss is
   filled at its price, unless the market opens beyond it. Real spreads can be wider at some moments.
2. **The commission.** The test uses $3.50 per lot for the round trip on forex. With twice that commission, Claude's
   strategy still made +24.0% a year in the unseen years, with a max drawdown of 29.7% and a Calmar ratio of 0.81.
   With the spread and the commission both doubled: +21.4%, 31.5%, 0.68. It stops making money when the costs are
   about four times the ones used here. Claude's edge is small on each trade, so check what your own broker charges.
3. **No dividends.** The S&P 500 line and QQQ are price only. With dividends, both would be a little higher.
4. **What the AIs knew.** They never got the prices after 2020, and they had no internet access. But they were
   trained on text written after 2020, so they knew roughly what happened in the world.
5. **Fitted on the training years.** Each strategy and its size were chosen with the data from 2012 to 2020. The
   training results are the ones a strategy was built to look good on. Only the unseen years count.
6. **Gemini's size after a gap.** Gemini checks its own size limit with the closing price, but the order is filled at
   the next open. After a big gap down the trade can be much larger than that limit. There is a note in the file.
   In one rare case (a day with no price range) a Gemini trade also lasts three days, not two.
7. **Edges fade.** One of Claude's three trades stopped working in 2022, and its safety switch paused it.
8. **What the judge is.** It was built for this contest. It supports market orders with a stop loss, and a strategy
   must trade all its markets on one timeframe.

## Questions

Please ask in the comments of the video.

## Licence

MIT. See `LICENSE`.