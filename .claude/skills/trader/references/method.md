# Research method, overfitting and risk

## The honest backtest

1. **Decide the split first.** Build period (all tuning) and unseen period (one final run). Default: build to
   2020-12-31, unseen from 2021-01-01. With little data, use walk-forward: tune on years 1-N, test year N+1, roll.
2. **Write the hypothesis before the code**: what inefficiency, who is on the other side, why it has not been
   arbitraged away. A flow (fixings, index rebalancing, month-end), a risk premium (trend, carry, volatility) or a
   behavioural habit. "The chart showed it" is not a reason.
3. **Few parameters, round values.** Every free parameter is a way to fit noise.
4. **Log every variant you test.** If you tried 30 versions, the best one is optimistic by construction. Report how
   many you tried.
5. **Costs on, then doubled.** A strategy that only works at the cheapest broker is fragile.
6. **Compare with the simple alternative** (buy-and-hold of the same market, same dates, same drawdown budget).

## Red flags (say them out loud if you see them)

| Sign | What it usually means |
| --- | --- |
| Unseen Calmar far below build Calmar | Overfit to the build period |
| One year makes most of the profit | Luck or one regime; not repeatable |
| Fewer than ~100 trades in total | Too few to tell skill from luck |
| Win rate > 80% with small wins | Hidden tail risk (selling insurance); look at the worst trade |
| Collapses at 2x costs | Edge too small to trade |
| Parameter +/- 20% changes the result a lot | Fitted to noise |
| `orders_cut_by_leverage_cap` > 0 often | Sizing is beyond the 1:30 cap; real broker would refuse or margin-call |
| Long time under water (> 2 years) | Few people will stick with it; plan for that |
| `check` fails | Look-ahead bug: the result is invalid |

## Metrics (define them when you report them)

- **Return a year (CAGR)**: compounded yearly growth of the account.
- **Max drawdown**: largest fall from a peak of daily account value. Ask: could the user sit through it?
- **Calmar** = CAGR / max drawdown. The contest score; above ~1 is strong for a backtest, above 0.5 decent.
- **Sharpe** = mean monthly return / std of monthly returns x sqrt(12). Above 1 is good for a single strategy.
- **Sortino**: like Sharpe, counting only losing months as risk.
- **Win rate, streaks**: for psychology; a 9-trade losing streak will happen.
- Calmar and Sharpe are nearly unchanged by leverage; drawdown and return scale with it.

## Position sizing

- **Fixed fraction of risk**: `risk_pct` = what you lose if the stop is hit (0.5-1% per trade is a common
  professional range; the contest strategies use more because they were scaled to a 34% drawdown).
- **Volatility targeting**: size inversely to recent volatility (ATR or std of returns), as Claude's strategy does,
  so each trade carries similar risk.
- **Pick the size from the drawdown**: if a run at `SIZE_TIMES = 1` has a 20% max drawdown and the user can stand
  10%, halve it. Expect live drawdowns to exceed the backtest's.
- **Gaps**: stops do not protect against gaps; size so a gap through the stop is survivable.
- **Never** use the leverage cap as the plan. 1:30 is a broker limit, not a target.

## From backtest to live (advice to give, not actions to take)

- Paper-trade first for weeks to months; compare fills and costs with the backtest.
- Start at a fraction of the planned size.
- Define in advance the evidence that would make you stop (e.g. drawdown 1.5x the backtest's worst, or a rolling
  sum of results below zero, like Claude's safety switch).
- Re-check costs at the user's actual broker; update `markets.csv`.
- Always: not financial advice; past results do not guarantee future results.
