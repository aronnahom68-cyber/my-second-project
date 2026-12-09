---
description: Rank all four contest strategies over this month or this year, pick the best, and show its plan sized to your account. Paper trading only; places no orders.
argument-hint: [month|year] [account size in USD, default 10000]
allowed-tools: Bash(python3:*), Bash(python:*), Bash(pip install:*), Bash(npx:*), Read
---

The user typed `/trade $ARGUMENTS`.

Use the trader skill (`.claude/skills/trader/SKILL.md`). It is not tied to one strategy: it tests all four
(Claude, Grok, Gemini, ChatGPT) and picks the best for the period. Steps:

1. Read the arguments in any order: `month` (last 30 days, the default) or `year` (1 January to today); a number
   of days such as `90` also works. A number with `$`, `k` or commas, or any number above 365, is the account size
   in US dollars (default 10000): accept "200$", "$5k", "5,000".
2. If `python3 -c "import yfinance, pandas, numpy"` fails, run `pip install yfinance pandas numpy`.
3. From the repository root run (about 1-3 minutes; it downloads Dukascopy and Yahoo data through `npx`):
   `python3 -W ignore .claude/skills/trader/scripts/pick.py --period <month|year|N> --account <amount> --fetch`
4. Answer in plain words, short:
   - **The ranking:** each strategy's return, worst drop and trades over the period, next to the S&P 500 held.
   - **The pick and why:** best return per unit of drawdown (Calmar), and how it did in the contest's six years.
     Pass on every warning the script prints (no strategy made money, too few trades, short sample, too little history).
   - **The news:** a few headlines that matter for the picked strategy's markets, as context. The news does not
     change the pick; say if it points to a risk (a central bank day, a big move in the market it trades).
   - **What to do next and when:** what to hold, buy or sell at the next open (Claude: which timed trades are on and
     the next dates and times), size in dollars and units or lots, the stop and the exit rule, from the script.
   - The leverage this implies ("17x your account"). With a small account, say if the size is below a broker's
     minimum lot, and how to trade smaller (`scripts/size_for_drawdown.py`).
5. End with one line: paper-trade first, this is what the rules say, not financial advice.

Never place, route or automate orders, never ask for broker logins or API keys, and never invent a number: every
figure comes from the script's output or the skill's references. If the script fails, show the error and the fix.
