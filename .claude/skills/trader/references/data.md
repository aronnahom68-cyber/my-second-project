# Price data

The skill ships with no price data (the contest author could not redistribute theirs). Get it yourself:

| Need | Source | How |
| --- | --- | --- |
| Daily stocks/ETFs/indices (QQQ, SPY, ^GSPC, ^N225, GC=F) | Yahoo Finance | `pip install yfinance pandas`, then `python scripts/fetch_daily.py QQQ` (or `--as US500` to rename). Plain prices, no dividends. |
| Intraday FX, indices, gold as **bid** prices (M1 -> M5) | Dukascopy (the contest's source) | Their historical data export, or the open-source `dukascopy-node` CLI (`npx dukascopy-node -i usdjpy -from 2012-01-01 -to 2026-11-28 -t m1 -f csv`). Then `python scripts/convert_dukascopy.py FILE --as USDJPY --data DIR` (add `--daily` for a 17:00-New-York daily file). `-t m5` downloads 5-minute bars directly. Index names: `USA500.IDX/USD` = US500, `DEU.IDX/EUR` = DE40, `JPN.IDX/JPY` = JP225. |
| Recent intraday (last ~60 days) for quick tests of M5 strategies | Yahoo Finance | `python scripts/fetch_intraday.py EURUSD=X --as EURUSD` (also `JPY=X` -> USDJPY, `^GSPC` -> US500, `^GDAXI` -> DE40). Mid/last prices, not bid; cash indices only in exchange hours. |
| `fx_daily.csv` (USD value of EUR, JPY, ... at 17:00 NY) | From the same FX data | One row per day: `date,EUR,JPY`. EUR = EURUSD close; JPY = 1 / USDJPY close. |

Contest file needs: Claude `EURUSD_M5, USDJPY_M5, fx_daily`; Grok `QQQ_D1`; Gemini `US500_D1, JP225_D1,
XAUUSD_D1, fx_daily`; ChatGPT `US500_M5, DE40_M5, fx_daily`. Grok's is the easiest to try (one daily file).

Even with the right format, another download or other cleaning choices give somewhat different numbers than the
contest's. Say so when comparing.

Cloud sandboxes often block these hosts. If a download fails there, give the user the exact commands to run on
their own computer, and use `scripts/make_synthetic.py` only to test that the code runs.
