# Handoff: Market Desk and the trader skill

**Project closed (December 13, 2026).** The person said Market Desk is done after the final quality-of-life update
(commit after `a5a81c8`). Make no further changes unless they ask again.

Final QOL update: the view bar (Guide/Stocks/Forex/Mine/Ask) stays pinned at the top while scrolling
(`st-key-navbar`, sticky on its `stLayoutWrapper`); the four strategies load in parallel threads (`all_guides`, with
`core/quiet.py` making `contextlib.redirect_stdout` per-thread; first load about 20 s -> 11 s); "waiting" cards fold
into "Waiting for the right moment (n)"; trades paused by Claude's safety switch are explained in the notes
(`eng.md_notes`); the last view and guide filter are remembered (settings `view`, `gfilter`); Mine has
"Download my trades (spreadsheet)" (CSV); Settings has an Add-to-Home-Screen tip.
Then, on request: "Strategies to follow" pills show ✓ (followed) / + (not followed) (`st-key-follow`, CSS on
`button[aria-pressed]`), and the guide filter is a labelled segmented control "Show on the guide" with AI names only
(`st-key-gfilterbox`), so the two no longer look alike.

Read this first. It is what the last session knew at the end of December 11, 2026 (last commit `ac898d4`).

## The person

- Writes quickly, with typos; read for intent. Wants plain words, short steps, and screenshots of changes.
- Uses the app on a phone. It is deployed and working on **Streamlit Community Cloud** from this repository,
  branch `main`, main file `app/streamlit_app.py`. Pushing to `main` redeploys it within a minute or two
  ("Manage app -> Reboot app" if not).
- The repository is now **public** (the person changed it so Streamlit could see it). Never commit secrets.
- Standing rules from the person:
  - The app and skill never place orders and never ask for broker logins or keys.
  - Never invent numbers or strategy rules. Exactly four strategies, no fifth.
  - The four strategies are labelled with the AI that wrote them, at the person's request:
    **1 FX Timing · Claude, 2 Trend · Grok, 3 Swing · Gemini, 4 Breakout · ChatGPT**.
  - The person asked for the bottom-of-page line ("not financial advice ... creators' knowledge") and the Terms.
    Keep them.
  - No pull requests unless asked. Commit on `main`, then fast-forward `claude/trader-skill` to `main`:
    `git -c push.negotiate=true push origin main && git push origin main:claude/trader-skill`.
  - Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and the session link line.

## What the app does (app/)

A live guide: shows what the four strategies would do right now, sized to the person's money, and remembers what
they did. It never trades.

- **Agree screen** on first open: 18+ agrees; 13-17 goes to a parent page (Parental Consent Terms, parent types
  their name); under 13 is blocked. Agreement is stored in browser memory with `legal.VERSION`; bump it when any
  legal text changes and everyone is asked again.
- **Owner skip:** `OWNER_KEY` in the app's Secrets; open the app once with `?owner=<key>` and that browser skips the
  agree screen (stored as a sha256 hash in memory; the key is removed from the URL). The person was given a key in
  chat; it is not in the repository.
- **Top:** date, US stocks and forex open/close with day and date, ticker tape, animated hero (next move,
  countdown).
- **Money:** any amount from $1 (`10k`, `1m` work), presets, split equally across followed strategies. Fractional
  shares on by default. Forex in lots, or units below 0.01 lots.
- **Guide view:** strategy filter pills (All / Forex · Claude / ...), "Coming up" list grouped by day, then cards.
  Buttons: "I bought it", "Skip", and "Did you buy it?". Short entries ("Sell short", chip SHORT) are hidden unless
  Settings → "Show short trades" is on (setting `shorts`, default off; `hide_shorts()`); their button is
  "I shorted it". The person asked: no selling option unless they actually bought.
  on get-ready and waiting cards. Skipped cards and positions the rules took before the person joined are hidden
  (listed in Mine).
- **Stocks / Forex views:** "Find any stock" search (Yahoo search via `data.search`), live tiles, chart, watch
  list.
- **Mine view:** portfolio value (money + open + realised P/L), total P/L, open now, sold; position cards with
  hold/sell advice and "I sold it"; skipped list with Undo; "Bought one of these before?"; add a trade; calendar
  reminders (.ics with alarms); closed trades; activity log; backup / restore / forget everything.
- **Ask view:** Claude assistant (Messages API, `claude-opus-5-5`, adaptive thinking, streaming, `get_quotes`
  tool + web search, server-side refusal fallback). Needs `ANTHROPIC_API_KEY` in Secrets; without it, `offline()`
  answers basic questions from the guide. **Never tested with a real key.**
- **Bottom of every page:** the not-advice line plus Terms of Service, Privacy Policy and Parental Consent dialogs.

## Code map

- `app/streamlit_app.py`: page flow, cards, views, callbacks, agree screen. Order matters (see quirks).
- `app/core/strategies.py`: runs the rule files bar by bar; `guide()` returns cards, notes, rules (open/closed
  positions), live prices. `SLOTS` holds names, short names and `who` (the AI). `qty_text`, `entry_text`,
  `money_text`.
- `app/core/memory.py`: browser memory schema `{v, rev, trades, decisions, log, settings, terms, owner}`, `clean()`
  validator, `bought/skipped/sold/add/not_mine`, `follow()` (applies memory to the cards; returns cards, hidden,
  skipped, status), `reminders()` (.ics), `KEEPER_JS` (localStorage component).
- `app/core/assistant.py`: the Ask assistant and `offline()` answers.
- `app/core/legal.py`: SUMMARY, TERMS, PRIVACY, PARENT_SUMMARY, PARENT_TERMS, VERSION.
- `app/core/look.py`: all CSS and the hero component's HTML/JS.
- `app/core/data.py`: Yahoo and Dukascopy prices, `snapshot()`, `search()`.
- `app/rules/`: byte-for-byte copies of the contest strategies. Do not edit. Exception: `s1_settlement_fx_v2.py`
  (Claude v2, asked for by the person on Dec 13, 2026) is the contest file with new numbers only: yen buy 9:25-9:55,
  yen short 9:55-10:15 at full weight, euro short 9:30-13:00 London, stops 0.3% / 0.7%, SIZE 1377 (15x / 13.2x /
  6.6x), limit 20x. Strategy 1 in the app uses it; the contest copy stays. Checked on the judge: Nov 13 - Jul 26
  x1.13, 2021 on max DD 16.6% (contest costs). Gemini, Grok and ChatGPT refinements found nothing better: unchanged.
- `.claude/skills/trader/`: the trader skill (backtester, four strategies, `/trade` live desk, playbook).

## Quirks that cost time before

- `st.html` strips inline `<svg>` (use data-URI `<img>`), and drops a whole `<style>` block containing `<angle>`
  (the `@property` rule is injected by the keeper JS instead).
- A component calling `setStateValue` while other widgets mount makes them show defaults. So: the first run shows
  only a splash and the keeper; once memory is loaded (`mem_ready`), the keeper is mounted at the top of each run
  and only saves.
- Anything that changes memory outside a callback must happen **before** `keep()` (as `is_owner()` does), or it is
  saved only on the next rerun.
- Memory lives in one browser on one device. Backup moves it.
- Streamlit's dev container uses Python 3.11. The code compiles on 3.11, 3.12 and 3.13; keep it that way (no
  same-quote nesting inside f-strings).

## How it was tested

- `streamlit.testing.v1.AppTest` with `session_state["mem_ready"] = True` and a memory whose `terms.version` equals
  `legal.VERSION` (otherwise the splash or agree screen stops the run).
- Playwright (preinstalled) against `streamlit run app/streamlit_app.py --server.port 8601`, desktop 1280x900 and
  `devices['iPhone 13']`: agree, then bought / skipped / reload / $1 / search / Mine checks, with no console errors.

## Ideas not done

- Test the Ask assistant with a real key.
- The agree screen cannot verify age or parenthood; the person was told a lawyer should review the legal text.
- Calendar reminders are a snapshot; they don't update by themselves.
