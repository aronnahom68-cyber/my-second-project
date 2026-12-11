# my-second-project

## Market Desk app

[`app/`](app/README.md): live stocks, live forex, and a guide that follows the four strategies and tells you when to
buy, sell, hold or wait, sized to any amount from $1. It remembers what you bought or skipped and tells you when to
sell, even after days away, with calendar reminders; an Ask tab answers market questions (full answers need an
`ANTHROPIC_API_KEY` secret). It never trades. Runs free on Streamlit Community Cloud (open it on your phone) or with
`streamlit run app/streamlit_app.py`.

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

**`/trade` command** (in Claude Code, inside this repository): a live trade desk. `/trade 200` picks the best of
the four strategies over the last month and shows, for a $200 account: what to hold right now with its live profit
or loss and stop, the next trade with its time and a countdown, and (for the daily strategies) what today's close
would decide at the current price. `/trade year 5000` picks over the year; `/trade grok 100000` uses one strategy;
`/trade both 1000` runs Claude + Gemini in one shared account; add `watch` to be alerted when the plan changes.
You place the trades; the skill never does. In a terminal:
`python3 .claude/skills/trader/scripts/live.py --account 200 --watch 2`. To use it in every project, copy
`.claude/commands/trade.md` to `~/.claude/commands/` and the skill folder to `~/.claude/skills/trader/`.

Try it: ask Claude "use the trader skill to backtest Grok's strategy on QQQ" or "design a strategy for EURUSD and
test it properly".

The contest code is from https://github.com/Revelio-Trading/ai-trading-contest (MIT licence, © 2026
Revelio-Trading), copied unmodified into `engine/` with its licence.

**How to trade each strategy** (exact rules, times, sizes in dollars and lots, stops, exits, broker needs):
[`.claude/skills/trader/references/playbook.md`](.claude/skills/trader/references/playbook.md).

A backtest is not a promise, and the skill never
places trades.
