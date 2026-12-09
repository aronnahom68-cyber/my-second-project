# Using the strategies in a school stock game (DECA, paper money)

Written 9 Dec 2026. Check your game's own rules first: which securities are allowed, short selling, margin, how
fast orders fill (many games delay quotes or fill at the next price), commissions and any minimum number of trades.

| Strategy | Fits a stock-only game? | How to run it |
| --- | --- | --- |
| Grok (Nasdaq above three averages) | Yes, the best fit | Trades QQQ, an ordinary ETF, with no leverage. Hold QQQ while it is above all three of its moving averages; otherwise sell and hold cash. Checked once a day, so delayed orders matter little. |
| Gemini (buy dips, buy gold strength) | Partly | Uses S&P 500, Nikkei and gold contracts. Use ETFs in their place: SPY (S&P 500), a Japan ETF (Nikkei), GLD (gold). It ran at about 2.3x leverage; without leverage its gains and losses are much smaller than in the backtests. |
| ChatGPT (opening range breakout) | Poor fit | Needs 5-minute bars and exact timing right after the open; delayed quotes or orders break it. |
| Claude (forex clock trades) | No | Stock games do not offer forex. |

Things to keep in mind:
- Games are usually ranked by total return, not by return per unit of drawdown. The steadiest strategy (what
  `/trade` favours) is not always the one that wins a short game.
- Grok spends long stretches in cash and may not trade for weeks; Gemini trades more often and swings more.
- Get today's signals with `/trade` or `python3 scripts/signals.py grok --account <game cash> --fetch` (and
  `gemini`), then enter the orders yourself in the game. Nothing here places orders.

Paper money, but still: this is what the rules say, not financial advice.
