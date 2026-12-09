# The four contest strategies

Source: https://github.com/Revelio-Trading/ai-trading-contest (MIT), the code from the Revelio Trading video
"Four AIs compete to build the best trading strategy". Four AIs each built a strategy on 2012-2020 prices; the
strategies were then run on 1 Jan 2021 to 27 Nov 2026, prices they never received. Score = Calmar ratio
(return a year / max drawdown). Every account starts at $10,000. All numbers below are the contest's own, after
its costs; they cannot be reproduced without the same price data (see `data.md`).

**Not financial advice. A backtest is not a promise.**

## Scoreboard

| | Build 2012-2020: return/yr, max DD, Calmar | Unseen 2021-2026: end value, return/yr, max DD, Calmar | Trades (unseen) |
| --- | --- | --- | --- |
| **Claude** | +58.8%, 34.0%, 1.73 | $57,981, +34.7%, 22.7%, **1.53 (1st)** | 2,039 |
| **Grok** | +11.4%, 18.6%, 0.61 | $20,811, +13.2%, 14.3%, **0.92 (2nd)** | 130 |
| **Gemini** | +41.8%, 34.0%, 1.23 | $85,956, +43.9%, 55.9%, **0.79 (3rd)** | 713 |
| S&P 500 buy & hold | +12.6%, 34.0%, 0.37 | $19,437, +11.9%, 25.3%, 0.47 (4th) | - |
| **ChatGPT** | +14.7%, 34.0%, 0.43 | $20,619, +13.0%, 38.8%, **0.34 (5th)** | 619 |

Unseen-years detail (from `contest-RESULTS.md`):

| | Claude | Grok | Gemini | ChatGPT | S&P 500 |
| --- | --- | --- | --- | --- | --- |
| Sharpe | 1.43 | 1.00 | 1.08 | 0.55 | 0.83 |
| Sortino | 3.40 | 1.96 | 2.25 | 0.92 | 1.36 |
| Volatility a year | 22.8% | 13.4% | 41.5% | 30.6% | 14.9% |
| Worst month | -9.1% | -6.7% | -23.2% | -19.9% | -9.1% |
| Worst year | +10.9% (2026) | -11.8% (2022) | -30.0% (2022) | -1.1% (2025) | -19.4% (2022) |
| Longest time below a high | 586 days | 549 days | 792 days | 594 days | 745 days |
| Win rate | 55.1% | 49.2% | 59.2% | 53.5% | - |

Sizing: Claude, Gemini and ChatGPT were scaled (`SIZE_TIMES` 2.26, 2.29, 2.03) so their build-period max drawdown
equals the S&P 500's 34.0%, which makes them comparable. Grok runs at 1.0: never more than 100% invested.

---

## 1. Claude - three forex trades by the clock and the calendar (`engine/strategies/claude.py`)

**Markets / timeframe:** USDJPY, EURUSD; 5-minute bars used only to read prices. No indicators.

**Rules**
- *Trade 1, yen_buy:* buy USDJPY at 09:30 Tokyo, close 09:55.
- *Trade 2, yen_short:* short USDJPY at 09:55 Tokyo, close 10:30. Half the risk weight.
- Trades 1-2 only on Japanese settlement days ("gotobi"): the 5th, 10th, 15th, 20th, 25th, 30th, or the Friday
  before when one falls on a weekend.
- *Trade 3, euro_short:* short EURUSD at 09:00 London (follows UK summer time), close 13:00, every weekday.
- Stop loss: 0.5% from the last close for trades 1-2, 1% for trade 3. No take-profit. Nothing held overnight.
- **Safety switch:** each trade keeps a paper record of every past signal after costs; it is taken only while the
  sum of the last 140 (trades 1-2) or 500 (trade 3) paper results is above zero. Switched back on automatically.
- Size: inverse to each trade's usual daily move (risk parity): `weight x 629 x SIZE_TIMES x 10 / daily_move_bp`.
  About 1.7 / 0.7 / 0.6 lots per $10,000 at `SIZE_TIMES = 2.26`. Own cap on total exposure.
- Skips a trade if any 5-minute bar is missing in the hour before entry.

**Why it might work:** at 09:55 Tokyo, Japanese banks set the day's dollar "fixing". On gotobi days importers must
buy dollars to pay bills, pushing USDJPY up into the fix and letting it fall back after. The euro tends to drift
lower against the dollar in European morning hours. These are flow effects, not chart patterns: a real reason.

**Weaknesses / lessons**
- The edge per trade is tiny. Doubling commission: unseen +24.0%/yr, 29.7% DD, Calmar 0.81. Spread and commission
  both doubled: +21.4%, 31.5%, 0.68. It stops making money at about 4x the contest costs. **Broker costs decide it.**
- One of the three trades stopped working in 2022; the safety switch paused it. Edges fade; build a switch in.
- At its own chosen size (`SIZE_TIMES = 1.0`) the unseen result was +14.7%/yr, 10.3% DD, Calmar 1.43: most of the
  headline return is leverage.
- Needs clean intraday bid data and exact time-zone handling (Tokyo has no DST, London does).

## 2. Grok - Nasdaq 100 above three moving averages (`engine/strategies/grok.py`)

**Market / timeframe:** QQQ (Nasdaq 100 ETF), daily.

**Rules**
- Moving averages of the close: 50, 150, 200 days. Each controls one third of the account.
- Close above all three = 100% invested; two = 67%; one = 33%; none = 0% (cash).
- Checked at the close, traded at the next open. Long only, no stop, no short, no leverage.
- Implementation detail: the judge can only close whole trades, so on every change it closes and re-buys the new
  size; each change counts as a trade.

**Why it might work:** trend-following / time-series momentum on a broad index. It stays in during long bull runs
and steps out in stages during prolonged declines, cutting the worst of bear markets.

**Weaknesses / lessons**
- Lowest return of the leaders, but the smallest drawdown (14.3% unseen vs 25.3% for the S&P 500) and the only one
  with no leverage - the simplest strategy to actually live with.
- Whipsaws in choppy markets (49.2% win rate); 2022 was its worst year (-11.8%).
- Too few trades for strong statistics (130 in six years). Price only: dividends are ignored on both sides.

## 3. Gemini - buy the dip on indices, buy strength on gold (`engine/strategies/gemini.py`)

**Markets / timeframe:** US500, JP225 (Nikkei), XAUUSD (gold); daily. Long only, one trade per market.

**Rules**
- IBS (internal bar strength) = (close - low) / (high - low): 0 = closed at the low, 1 = at the high.
- Indices: buy next open when IBS < 0.20; exit at the next open after a day with IBS > 0.50, or after 2 bars.
- Gold (flipped, momentum): buy when IBS > 0.80; exit when IBS < 0.50, or after 2 bars.
- Stop loss: 2.5 x the 20-day ATR below the signal close. Size: 3.5% risk x `SIZE_TIMES` (2.29), capped at
  300% x `SIZE_TIMES` of the account.

**Why it might work:** short-term mean reversion in stock indices (weak closes tend to bounce) is a well-known,
long-lived effect; gold has tended to show short-term continuation instead.

**Weaknesses / lessons**
- Highest unseen return (+43.9%/yr, $85,956) but a 55.9% max drawdown and a -30% year (2022): Calmar 0.79. At half
  size (`SIZE_TIMES = 1.145`): +22.0%/yr, 31.4% DD, Calmar 0.70. The return is bought with leverage.
- Build-period results leaned on one extreme year: +150.6% in 2020, per the video's year-by-year table. One huge
  year carrying the total is a warning sign.
- **Sizing bug:** the size cap is checked at today's close but filled at tomorrow's open. After a big gap down the
  position can be far larger than the cap (it happened on the Nikkei, 8 Aug 2017). If you use this strategy,
  recompute size at the fill price or cap risk with a gap assumption.

## 4. ChatGPT - opening range breakout (`engine/strategies/chatgpt.py`)

**Markets / timeframe:** US500 (from 09:30 New York) and DE40 / DAX (from 09:00 Frankfurt); 5-minute bars.
Long and short, one trade at a time.

**Rules**
- Opening range = the first 30 minutes (six 5-minute bars).
- Entry: the first 5-minute close outside the range, within 90 minutes of the open, at the next bar's open. One
  attempt per market per day. Only in the direction the first 30 minutes moved.
- Filters: the 30-minute body is at least half the range; the range (as % of price) is at least the median of the
  previous 20 ranges; the range is at least 20 spreads.
- Stop: the other side of the range. Exit: 150 minutes after the open. No target.
- Size: 2.5% risk x `SIZE_TIMES` (2.03), capped at 1000% x `SIZE_TIMES`.

**Why it might work:** strong opens sometimes trend for the morning as orders arrive.

**Weaknesses / lessons**
- Last place: Calmar 0.34 unseen, below simply holding the S&P 500 (0.47), with a 38.8% max drawdown.
- ORB is one of the most published, most traded intraday ideas: any edge is likely arbitraged away, and the wide
  stop (the whole range) plus a fixed time exit gives a poor payoff per unit of risk.
- Lesson: popularity is not evidence. A famous pattern with no structural reason behind it rarely survives costs.

---

## What the contest teaches

1. **The winner had a reason.** Claude's trades follow a known payment flow. Rules with a cause outlast rules found
   by searching charts.
2. **Rank by risk-adjusted return, not return.** Gemini made the most money and still lost to Claude and Grok: a
   56% drawdown is not survivable for most people.
3. **Leverage is a dial, not an edge.** Every leveraged result can be scaled down; Calmar barely changes, the
   drawdown does. Pick the size from the drawdown you can stand.
4. **Costs decide small edges.** Always test at 2x your broker's costs.
5. **Simple can win.** Grok's three moving averages, unleveraged, placed 2nd.
6. **Unseen data is the only score.** Claude, Gemini and ChatGPT all had a lower Calmar on the unseen years than on
   their build years. Only Grok, the simplest and least fitted, improved (0.61 to 0.92).
7. **Edges fade.** Monitor live results against the backtest and have a rule to switch off (like Claude's).
