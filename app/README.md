# Market Desk

Live stocks, live forex, and a guide that follows four trading strategies and tells you what to do with your money:
**buy, sell, hold or wait**, how much, and when. It never places orders and never asks for a broker login.

## What you see

- **Your next move.** The most urgent instruction across the strategies you follow, with a live countdown to when
  it happens.
- **Your money.** Type what you have; it is split equally across the strategies you pick, and every instruction is
  sized to it (shares for stocks, lots for forex). With borrowing off (the default) no instruction uses more than
  your money.
- **Guide.** One card per instruction, most urgent first:
  - **Do it now / Scheduled**: buy or sell, how much, the stop, and the exact time.
  - **Get ready**: what happens if today closes near the current price, or when a set price is crossed.
  - **Holding**: what the rules own now and what ends it.
  - **Waiting**: what has to happen first, and how far the price is from it.

  "Why" on each card opens the conditions behind it and what can go wrong.
- **Stocks** and **Forex.** Live prices with today's line (forex: the last 24 hours), refreshed every few seconds.
  Badges show what the guide says about a ticker; pick one for a full chart with the guide's trigger and stop lines.
  The stock watch list is yours to edit.

Times show in your device's time zone (change it in Settings).

## The four strategies

The rule files in `rules/` are byte-for-byte copies of the contest strategies in
`.claude/skills/trader/engine/strategies/`. The guide runs them bar by bar on the latest prices; an instruction
appears only when a rule file would act. There is no other logic and no fifth strategy.

1. **Settlement-Day FX Timing**: USD/JPY around the Tokyo 09:55 fixing on settlement days, EUR/USD short in the
   London morning, each only while its safety switch is on.
2. **Three-Average Trend**: QQQ, a third of the money for each of its 50-, 150- and 200-day averages the price is
   above.
3. **Close-Location Swing**: S&P 500 and Japan bought after a weak close, gold after a strong close; out within
   2 days.
4. **Opening-Range Breakout**: S&P 500 and DAX, the first 5-minute close outside the first 30 minutes' range.

Settings switch strategies 3 and 4 between **Stock app** (SPY, EWJ, GLD; SPY 5-minute) and the **Original**
index and gold contracts (needs Node.js for Dukascopy prices).

## Run it on your phone (free, Streamlit Community Cloud)

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Create app -> repository `my-second-project`, branch `main`, main file path `app/streamlit_app.py` -> Deploy.
3. Open the link on your phone and add it to your home screen.

## Run it on a computer

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Data

Yahoo Finance (stocks, ETFs, forex) and Dukascopy 5-minute prices for strategy 1 where Node.js is available.
Prices run from a few seconds to a few minutes behind the market. Nothing is stored: the app shows only what is
live now.
