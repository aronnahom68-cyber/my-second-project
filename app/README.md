# Market Desk

Live stocks and forex in separate tabs, and live BUY / SELL signals from exactly four rule-based strategies.
It shows signals only: it never places orders.

| Tab | What it shows |
| --- | --- |
| Stocks | Your watchlist: price, change, day range, data time; candlestick charts (today, 5 days, 6 months, 2 years). |
| Forex | The same for currency pairs. |
| Signals | Every active BUY / SELL: ticker and name, which strategy, price and data time, when it was first seen, the conditions met, entry, stop, target (only if the strategy has one), size for your money, and why it could fail. Also the positions the rules hold and what each strategy is watching. |
| Monitor | Active BUY and SELL signals, recently triggered ones, invalidated ones, history by strategy. |
| Performance | Each strategy's record since the app began tracking it: signals, trades, wins, losses, win rate, return, max drawdown, average gain and loss. Costs and your slippage included. Nothing before tracking is counted. |
| Backtest | Any strategy over any period: costs x1 / x2 / x4 plus slippage; results by year, by market condition and by market. |
| Strategies | The four strategies in plain words, their rule files, and a look-ahead check. |

## The four strategies

The rule files in `rules/` are byte-for-byte copies of the contest strategies in
`.claude/skills/trader/engine/strategies/`. Every signal comes from running one of them bar by bar on the latest
prices. There is no other signal logic and no fifth strategy.

1. **Settlement-Day FX Timing** - USDJPY around the Tokyo 09:55 fixing on settlement days, EURUSD short in the London morning.
2. **Three-Average Trend** - QQQ, a third of the money per moving average (50, 150, 200 days) the price is above.
3. **Close-Location Swing** - S&P 500 and Japan bought after a weak close, gold after a strong close; out within 2 days.
4. **Opening-Range Breakout** - S&P 500 and DAX: trade the first 5-minute close outside the first 30 minutes' range.

Strategies 3 and 4 have a stock-app mode (SPY, EWJ, GLD; SPY 5-minute) and the original CFD markets (needs Node.js).

## Run it on your phone (free, Streamlit Community Cloud)

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Create app -> repository `my-second-project`, branch `main`, main file path `app/streamlit_app.py` -> Deploy.
3. Open the link it gives you on your phone and add it to your home screen.

The app sleeps when nobody opens it for a while; the signal log is kept only while the app is running.

## Run it on a computer

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```
With Node.js installed, Strategy 1's safety switch and the original CFD markets use Dukascopy prices.

## Data

Yahoo Finance (stocks, ETFs, forex; can lag a few minutes), and Dukascopy 5-minute bid prices where Node.js is
available. Every signal shows its data time.
