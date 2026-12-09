# Test: all four strategies, 1 Jan to 9 Dec 2026

Run on 9 Dec 2026 with this skill. Each strategy started a new $10,000 account on 2026-01-01 (earlier bars were
history only), at the contest's sizes (`SIZE_TIMES`) and costs. Not financial advice.

Data: Dukascopy 5-minute **bid** bars (the contest's source) via `npx dukascopy-node -t m5`, converted with
`scripts/convert_dukascopy.py`: EURUSD and USDJPY from 2024-01-01 (so Claude's safety switch has ~500 past signals),
US500, DE40, JP225 and gold from 2025-10-01 (JP225, US500 and gold as 17:00-New-York daily bars for Gemini).
QQQ daily from Yahoo (as in the contest). `fx_daily.csv` from the FX closes at 17:00 New York.

| Place | Strategy | End value | Return | Max drawdown | Calmar* | Trades | Return/yr at 2x costs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Gemini (IBS dip-buying) | $17,462 | +74.6% | 27.9% | 2.91 | 108 | +72.7% |
| 2 | Claude (forex clock trades) | $11,026 | +10.3% | 20.8% | 0.53 | 318 | +1.2% |
| - | QQQ buy and hold | $10,641 | +6.4% | 19.9% | 0.34 | - | - |
| - | S&P 500 buy and hold | $10,598 | +6.0% | 11.2% | 0.57 | - | - |
| 3 | Grok (Nasdaq three averages) | $10,302 | +3.0% | 10.9% | 0.31 | 39 | (no commission) |
| 4 | ChatGPT (opening range breakout) | $10,298 | +3.0% | 21.1% | 0.15 | 105 | -1.3% |

*Calmar = yearly return / max drawdown, the contest's score: by Calmar the order is Gemini, S&P 500, Claude, QQQ,
Grok, ChatGPT.

Correction: a first run of this test gave Grok +9.5% (24 trades). Its QQQ file started in June 2025, fewer than the
200 trading days its longest average needs, so its first months were not its rules. With QQQ from 2012 it makes
+3.0% (39 trades). `scripts/pick.py` now downloads enough history and warns when there is too little.

Monthly (strategy account):
- Gemini: Jan +30%, Feb +5%, Mar +24%, Apr +3%, May -3%, Jun +23%, Jul -3%, Aug 0%, Sep -4%, Oct -6%, Nov -6%, Dec +2%.
  By market: JP225 +$4,103, US500 +$4,019, gold -$660.
- Claude: by trade euro_short +$1,060 (245), yen_short +$168 (66), yen_buy -$203 (7: its safety switch kept it off).
- ChatGPT: Jan -19%, May +19%, Oct +14%; DE40 +$686, US500 -$388.

Cross-check: the contest's RESULTS.md gives Claude's 2026 (to 27 Nov, continuing account) as +10.9%; this run
gives +10.3% (new account, to 9 Dec).

Limits: one year is a short sample. Gemini made most of its gain in the first half and lost money from September;
Claude's edge nearly vanished at 2x costs (+1.2%/yr), so broker costs decide it. Three of the four use leverage.
The 1 Dec to 9 Dec part of the year is partial.
