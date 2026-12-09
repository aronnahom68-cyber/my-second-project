# Full results on the unseen years

The README has the ranking. This page has more numbers of the same test: 1 January 2021 to 27 November 2026,
the years of prices the AIs never received. Every account starts with $10,000. All results are after trading costs.

**This is not financial advice.** Everything here is a backtest. A backtest is not a promise.

| | Claude | Grok | Gemini | ChatGPT | S&P 500, bought and held |
| --- | --- | --- | --- | --- | --- |
| Ending account value | $57,981 | $20,811 | $85,956 | $20,619 | $19,437 |
| Return a year | +34.7% | +13.2% | +43.9% | +13.0% | +11.9% |
| Max drawdown | 22.7% | 14.3% | 55.9% | 38.8% | 25.3% |
| Max drawdown: high to low | May 2023 to Aug 2024 | Nov 2021 to Mar 2023 | Mar 2021 to Sep 2022 | May 2025 to Apr 2026 | Jan 2022 to Oct 2022 |
| Calmar ratio | 1.53 | 0.92 | 0.79 | 0.34 | 0.47 |
| Sharpe ratio | 1.43 | 1.00 | 1.08 | 0.55 | 0.83 |
| Sortino ratio | 3.40 | 1.96 | 2.25 | 0.92 | 1.36 |
| Volatility a year | 22.8% | 13.4% | 41.5% | 30.6% | 14.9% |
| Months with a gain | 69% | 56% | 59% | 54% | 62% |
| Best month | +22.2% | +10.6% | +44.0% | +20.5% | +10.5% |
| Worst month | -9.1% | -6.7% | -23.2% | -19.9% | -9.1% |
| Best year | +143.3% (2022) | +35.6% (2023) | +198.0% (2025) | +32.2% (2024) | +27.1% (2021) |
| Worst year | +10.9% (2026) | -11.8% (2022) | -30.0% (2022) | -1.1% (2025) | -19.4% (2022) |
| Longest time below an earlier high | 586 days | 549 days | 792 days | 594 days | 745 days |
| Win rate | 55.1% | 49.2% | 59.2% | 53.5% | |
| Longest winning streak | 10 trades | 4 trades | 11 trades | 10 trades | |
| Longest losing streak | 8 trades | 5 trades | 7 trades | 9 trades | |

- **Max drawdown** and **time below an earlier high** are measured on the daily account values (17:00 New York).
- **Sharpe ratio** = the average monthly return divided by the standard deviation of the monthly returns, times
  the square root of 12. The risk-free rate is taken as zero.
- **Sortino ratio** is the same, but only the losing months count as risk.
- **Volatility a year** = the standard deviation of the monthly returns, times the square root of 12.
- **2026** is counted up to 27 November.
- **The S&P 500 column** is the index bought and held: price only, with no dividends and no costs.
- **Win rate** = the share of the trades that closed with a gain, after trading costs.
- **Longest winning streak** and **longest losing streak** = the most trades in a row with a gain, or with a loss,
  in the order they were closed.
- **Grok** closes its whole position and opens the new size each time its size changes (33%, 67% or 100%
  invested). Each of these counts as one trade.
