---
description: Today's plan for one of the four contest strategies (grok, gemini, claude, chatgpt), sized to your account. Paper trading only; places no orders.
argument-hint: <grok|gemini|claude|chatgpt|all> [account size in USD, default 10000]
allowed-tools: Bash(python3:*), Bash(python:*), Bash(pip install:*), Bash(npx:*), Read
---

The user typed `/trade $ARGUMENTS`.

Use the trader skill (`.claude/skills/trader/SKILL.md`). Steps:

1. Read the arguments: the first word is the strategy (`grok`, `gemini`, `claude`, `chatgpt` or `all`; if missing,
   ask which one). A number is the account size in US dollars (default 10000). Accept "$5k", "5,000" and so on.
2. If `python3 -c "import yfinance, pandas, numpy"` fails, run `pip install yfinance pandas numpy`.
3. For each strategy asked for, run from the repository root:
   `python3 -W ignore .claude/skills/trader/scripts/signals.py <strategy> --account <amount> --fetch`
   (Gemini and Claude download Dukascopy data through `npx`, about a minute; Grok uses Yahoo; ChatGPT needs no data.)
4. Answer in plain words, short:
   - The date and time of the data, and whether it is fresh (a weekend or holiday explains an old bar).
   - **What to do next and when**, per strategy: what to hold, what to buy or sell at the next open (or, for Claude,
     which trades are on, the next dates with times in the user's terms), the size in dollars and units or lots,
     the stop loss, and the exit rule.
   - The leverage this implies ("17x your account") and the worst drop each strategy had (from
     `references/strategies.md` and `references/test-2026-ytd.md`). If it is high, say how to trade smaller
     (lower `SIZE_TIMES`, or `scripts/size_for_drawdown.py` for a chosen drawdown).
   - For ChatGPT: it decides live after the open; give its rules, not a signal.
5. End with one line: paper-trade first, this is what the rules say, not financial advice.

Never place, route or automate orders, never ask for broker logins or API keys, and never invent a number: every
figure comes from the script's output or the skill's references. If the script fails, show the error and the fix.
