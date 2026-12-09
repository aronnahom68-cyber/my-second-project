# my-second-project

## Trader skill

A Claude skill for designing, coding, backtesting and honestly judging systematic trading strategies.

It lives in [`.claude/skills/trader/`](.claude/skills/trader/SKILL.md), so Claude Code loads it automatically
in this repository. To use it elsewhere, copy that folder into `~/.claude/skills/trader/` (all your projects) or
into another project's `.claude/skills/`. In the Claude app, zip the `trader` folder and upload it as a skill.

What's inside:

- **A working backtester** (`engine/judge.py`): bar by bar, next-open fills, spread, commission, overnight
  financing, a 1:30 leverage cap, a look-ahead checker, and the Calmar score.
- **Four complete strategies** from the "four AIs build a trading strategy" contest, with their real results:
  - Claude: forex trades timed by the clock and calendar (1st).
  - Grok: Nasdaq above three moving averages (2nd).
  - Gemini: buying dips on indices and strength in gold (3rd).
  - ChatGPT: opening-range breakout (last).
- **Tools:**
  - a free daily-data downloader;
  - a full scorecard (Sharpe, Sortino, drawdowns, win rate, streaks);
  - a cost stress test;
  - synthetic data for testing code;
  - a template for new strategies.
- **The method:** a held-out test period, overfitting red flags, position sizing, and rules against invented
  numbers.

**`/trade` command** (in Claude Code, inside this repository): `/trade month 200` or `/trade year 5000`. It
downloads fresh prices, backtests all four strategies over the last 30 days or since 1 January, ranks them by return
per unit of drawdown, picks the best, shows recent news for context, and prints the winner's plan for the next
trading day sized to your account. Paper trading only: it never places orders. To use it in every project, copy
`.claude/commands/trade.md` to `~/.claude/commands/` and the skill folder to `~/.claude/skills/trader/`.

Try it: ask Claude "use the trader skill to backtest Grok's strategy on QQQ" or "design a strategy for EURUSD and
test it properly".

The contest code is from https://github.com/Revelio-Trading/ai-trading-contest (MIT licence, © 2026
Revelio-Trading), copied unmodified into `engine/` with its licence.

**Not financial advice.** Everything here is research tooling. A backtest is not a promise, and the skill never
places trades.
