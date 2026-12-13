# Market Desk

Live stocks, live forex, and a guide that follows four trading strategies and tells you what to do with your money:
**buy, sell, hold or wait**, how much, and when. It remembers what you bought and skipped, so it can tell you when
to sell what you own. It never places orders and never asks for a broker login.

## Terms

The first time someone opens the app, it asks them to agree to the Terms of Service and Privacy Policy
(`app/core/legal.py`), or not use it. The agreement is remembered in their browser. Links to both are at the
bottom of every page. Change `VERSION` in `legal.py` whenever either text changes, and everyone is asked again.

- **13 to 17:** they choose "13 to 17" and hand the phone to a parent or guardian, who reads the Parental Consent
  Terms, types their name and gives permission. Under 13 can't use it.
- **You (the owner) skip all of this:** add `OWNER_KEY = "a long secret"` in the app's Settings -> Secrets, then
  open your app once as `https://<your-app>.streamlit.app/?owner=<that secret>`. That browser remembers it (the
  secret is removed from the address bar). Do it once on each phone or computer you use.

## What you see

- **Your next move.** The most urgent instruction across the strategies you follow, with a live countdown to when
  it happens, drawn over a moving ribbon of light and the price's last hours.
- **Your money.** Type any amount from $1 (`$250`, `1,250.50`, `10k` and `1m` all work) or tap a preset. It is
  split equally across the strategies you pick, and every instruction is sized to it. With **fractional shares**
  on (the default) small amounts still get a buy, such as "Buy $0.33 of SPY"; with it off, an amount too small for
  one share gets "Not enough for 1 share of SPY". Forex shows lots, or units below 0.01 lots. With borrowing off
  (the default) no instruction uses more than your money.
- **Today and market hours.** The top shows today's date and when US stocks and forex next open or close, with the
  day and date. Every time in the app shows its day and date too.
- **Coming up.** Above the cards, the next buys and sells grouped by day (Today, Tomorrow, Monday December 14...).
- **Guide.** One card per instruction, most urgent first:
  - **Do it now / Scheduled**: buy or sell, how much, the stop, and the exact time.
  - **Get ready**: what happens if today closes near the current price, or when a set price is crossed.
  - **Holding**: what the rules own now and what ends it.
  - **Waiting**: what has to happen first, and how far the price is from it.

  The filter above the cards shows one strategy at a time: **Forex · Claude**, **Trend · Grok**,
  **Swing · Gemini** or **Breakout · ChatGPT** (the AIs that wrote each strategy in the contest).

  "Why" on each card opens the conditions behind it and what can go wrong. Buy and sell cards have
  **I bought it** and **Skip**; tap one so the guide knows what you did. Skipped cards leave the guide (undo them in
  Mine). The guide only tells you to sell something you bought: short trades ("Sell short": sell first, buy back
  later) are hidden unless you switch on **Settings → Show short trades**; then their button says **I shorted it**.
  Positions the strategies took before you started stay off the guide unless you say you own one (in Mine).
- **Moving around.** The Guide / Stocks / Forex / Mine / Ask bar stays at the top of the screen while you scroll, and
  the app reopens on the view and filter you used last. On the Guide, cards you can act on come first; strategies
  that are only waiting fold into **Waiting for the right moment**. A trade paused by its safety switch is explained
  under the cards.
- **Mine.** Your portfolio: its value (your money plus profit or loss), the total profit or loss, what's open now and what you sold. Then what you own, with your profit or loss, and what to do with each one: hold, sell, or buy back. It also
  shows what you closed, a log of everything you told it, and **Add a trade** for trades you made on your own.
  **Download my trades (spreadsheet)** saves every trade with prices, dates and profit or loss as a CSV file.
- **Find any stock.** At the top of Stocks and Forex, type a name or ticker (Apple, TSLA, Coca-Cola, bitcoin) to
  see it live with its chart. **Add to watch list**, or **I bought it** to put it in your portfolio.
- **Stocks** and **Forex.** Live prices with today's line (forex: the last 24 hours), refreshed every few seconds.
  Badges show what the guide says about a ticker; pick one for a full chart with the guide's trigger and stop lines
  and the price you bought at. The stock watch list is yours to edit.
- **Ask.** An assistant for anything about the market, your trades or the strategies, such as "What should I do
  now?" or "What moved the market today?". It sees your money, the guide's cards and what you own, looks up live
  prices and searches the news. It can't place trades.

Times show in your device's time zone (change it in Settings). The motion stops if your device asks for reduced
motion.

## Memory: it keeps track while the app is closed

Everything you tell it (bought, skipped, sold, your settings) is saved in your browser on this device. When you come
back, even days later, the guide runs the strategies over what happened since and tells you what to do with each
thing you own: **"Hold your 10 shares of SPY"**, **"Sell your 0.21 lots of EUR/USD"**, or, if the rules sold while
you were away, **"Sell your 10 shares of EWJ"** with when that market next opens.

- **Calendar reminders.** In Mine, **Add N reminders to my calendar** downloads a calendar file with the scheduled
  buys, sells and decisions on screen, each with an alarm 10 minutes before and one on time. Your phone alerts you
  even if you never open the app. Download it again when new instructions appear.
- **Backup.** Memory is per browser and per device. In Mine, **Download backup** saves it as a file; restoring that
  file loads it on another phone or computer. Clearing the browser's site data erases it, so keep a backup.
- **Forget everything** in Mine clears it.

## The assistant (optional key)

Without a key, Ask answers from the guide itself: what to do now, what you own, and how each strategy works. For the
full assistant, add an Anthropic API key (create one at https://console.anthropic.com):

- **Streamlit Community Cloud:** your app -> Settings -> Secrets, add `ANTHROPIC_API_KEY = "sk-ant-..."`, save.
- **On a computer:** `export ANTHROPIC_API_KEY=sk-ant-...` before `streamlit run`.

Each question is billed to that key, usually a few cents.

## The four strategies

The rule files in `rules/` are byte-for-byte copies of the contest strategies in
`.claude/skills/trader/engine/strategies/`, except `s1_settlement_fx_v2.py` (below), which the guide uses for
strategy 1. The guide runs them bar by bar on the latest prices; an instruction appears only when a rule file would
act. There is no other logic and no fifth strategy.

1. **Settlement-Day FX Timing v2**: USD/JPY around the Tokyo 09:55 fixing on settlement days (buy 09:25-09:55, short
   09:55-10:15), EUR/USD short 09:30-13:00 London, stops 0.3% / 0.7%, each only while its safety switch is on.
   Version 2 is the contest file with new times, stops and sizes from a search of 69,120 versions, picked on
   2012-2020 and tested once on 2021-2026 with real bid/ask prices. The contest file `s1_settlement_fx.py` is kept
   unchanged.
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
3. Optional: add `ANTHROPIC_API_KEY` in the app's Settings -> Secrets for the full assistant.
4. Open the link on your phone and add it to your home screen.

## Run it on a computer

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Data

Yahoo Finance (stocks, ETFs, forex) and Dukascopy 5-minute prices for strategy 1 where Node.js is available.
Prices run from a few seconds to a few minutes behind the market. The app shows only what is live now; the only
thing it keeps is your own memory, in your browser.
