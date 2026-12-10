---
description: Live trade desk - the best strategy for this month (or year), what to hold right now, the next trade with a countdown, sized to your account in dollars and lots. You place the trades.
argument-hint: [month|year|claude|grok|gemini|chatgpt|both] [account in USD] [watch]
allowed-tools: Bash(python3:*), Bash(python:*), Bash(pip install:*), Bash(npx:*)
---

The user typed `/trade $ARGUMENTS`.

Use the trader skill's live desk (`.claude/skills/trader/scripts/live.py`) and its playbook
(`.claude/skills/trader/references/playbook.md`: the exact rules and how to place each trade). Read the arguments in any order:
- `month` (default) or `year`: pick the best of the four strategies over that period. A strategy name
  (`claude`, `grok`, `gemini`, `chatgpt`) uses that one instead; `both` runs Claude + Gemini in one shared account.
- A number with `$`, `k` or commas, or any number above 365, is the account size in US dollars (default 10000):
  accept "200$", "$5k", "5,000".
- `watch` (or `live`): keep watching and alert when the plan changes or the next action is close.

1. If `python3 -c "import yfinance, pandas, numpy"` fails, run `pip install yfinance pandas numpy`.
2. Run from the repository root:
   `python3 -W ignore .claude/skills/trader/scripts/live.py [strategy|both] --period <month|year> --account <amount>`
   The first run of the day downloads history and may pick the strategy (a few minutes); later runs take seconds.
   With `watch`: add `--watch 2` and run it in the background; each time it prints `>>> UPDATE` or `GET READY`,
   tell the user right away in one or two lines (what to do, when, size, stop). Stop it when the user says stop.
3. Reply with the desk itself, as the trader would read it:
   - **Right now:** what is held, live profit or loss, the stop, and when to close it.
   - **Next:** the next trade or decision, its exact time (New York) and countdown, size, stop and exit.
   - For daily strategies, what today's close would decide at this price and the levels that change it.
   - If the size is below a broker's minimum (0.01 lots) or the position is several times the account, one line.
   Do NOT show rankings, backtest results, references, news, data sources or how the data was fetched. Only what
   the trader needs to act now. Keep New York times; add the user's local time only if they gave a time zone.
4. If the user asks how to place a trade, answer from the playbook: order type, where the stop goes, when to
   close, what to do if the time was missed. No disclaimers; the user knows the risks.

Never place, route or automate orders, never ask for broker logins or API keys, and never invent a number: every
figure comes from the script's output. If the script fails, show the error and the fix in one or two lines.
