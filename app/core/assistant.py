"""The assistant: Claude, answering questions about the market, the four strategies and your own trades.

A plain loop over the Claude Messages API, streamed: Claude can look up live prices (a tool that runs here, on
Yahoo Finance) and search the web (a tool that runs at Anthropic). Each question goes out with a snapshot of the
guide and your trades, so answers are about your situation. It needs an Anthropic API key in the app's secrets
(ANTHROPIC_API_KEY); every question costs a little on that key.
"""
import json
import re

import anthropic

from . import data as D
from . import strategies as S

MODEL = "claude-opus-5-5"
BETAS = ["server-side-fallback-2026-07-01"]      # if Claude declines a question, a fallback model answers it
MAX_TOKENS = 16000
MAX_ROUNDS = 8
NAMES = {"EUR/USD": "EURUSD=X", "USD/JPY": "JPY=X", "GBP/USD": "GBPUSD=X", "AUD/USD": "AUDUSD=X",
         "USD/CAD": "CAD=X", "USD/CHF": "CHF=X", "NZD/USD": "NZDUSD=X", "EUR/JPY": "EURJPY=X", "DAX": "^GDAXI",
         "S&P 500": "^GSPC", "NASDAQ": "^IXIC", "DOW": "^DJI", "GOLD": "GC=F", "BITCOIN": "BTC-USD"}
TICKER = re.compile(r"^[A-Z0-9^=.\-]{1,20}$")


def _rules_text():
    out = []
    for s in S.SLOTS.values():
        out.append(f"Strategy {s['n']} - {s['name']} ({s['group']}):\n" + "\n".join(f"  - {r}" for r in s["rules"])
                   + "\n  What can go wrong: " + " ".join(s["risks"]))
    return "\n".join(out)


SYSTEM = f"""You are the assistant inside Market Desk, a web app that follows four trading strategies on live \
prices and tells its user, in plain words, when to buy, sell, hold or wait, sized to the money they enter (from $1 \
up). Market Desk never places trades and never connects to a broker: the user trades in their own broker app and \
tells Market Desk what they bought, sold or skipped, so it can follow their trades.

The four strategies, exactly as the app follows them:
{_rules_text()}

Every message from the user starts with a <market_desk_context> block: the time, their money and settings, every \
instruction the guide shows right now, the trades they hold with profit or loss and what the rules say about each, \
and recent activity. Treat that block as the truth about the app and the user's position. The user's question follows \
the block.

How to answer:
- Be direct and brief. Lead with the answer, then the reason. Plain words; explain any trading term you use.
- Use the numbers from the context and from your tools. Say when a price is from: prices move.
- For a current price, call get_quotes; never guess a price. For news, earnings, or "why did X move", search the web \
and say where it came from.
- When the user asks what to do, start from the guide's instructions in the context. Never invent strategy rules, \
levels or trades the context does not show. If they ask about a trade no strategy covers, say so, and you may give \
general, balanced information about it.
- You can't place, change or cancel orders, and you don't see their broker. If they tell you they bought or sold \
something, tell them to tap "I bought it" or "I sold it" on the card (or add it in the Mine tab) so the app follows it.
- Be honest about risk when it matters to the decision (for example a stop that is far away, a position much larger \
than their money, or a trade that needs a forex or CFD broker). No boilerplate disclaimers.
- Format with short paragraphs and bullet points. No tables wider than four columns."""

TOOLS = [
    {"name": "get_quotes",
     "description": "Live prices from Yahoo Finance for 1 to 10 symbols: stocks and funds (AAPL, SPY), indexes "
                    "(^GSPC, ^GDAXI), forex pairs (EURUSD=X; JPY=X is USD/JPY), futures (GC=F gold) and crypto "
                    "(BTC-USD). Returns the last price, the change since the previous close (the last 24 hours for "
                    "forex), today's high and low, and the time of the last price. Prices can be a few minutes old.",
     "input_schema": {"type": "object",
                      "properties": {"tickers": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                                 "maxItems": 10, "description": "Yahoo Finance symbols"}},
                      "required": ["tickers"], "additionalProperties": False},
     "eager_input_streaming": True},
    {"type": "web_search_20260318", "name": "web_search", "max_uses": 3},
]


def get_quotes(tickers):
    """The get_quotes tool: Yahoo Finance prices for a few symbols -> JSON text."""
    out = {}
    try:
        snap = D.snapshot(tickers)
    except Exception as e:
        return json.dumps({"error": f"prices unavailable: {type(e).__name__}"})
    for tk in tickers:
        r = snap.get(tk)
        if not r:
            out[tk] = {"error": "no price found for this symbol"}
            continue
        out[tk] = {"price": round(float(r["price"]), 6), "change_pct": None if r["chg"] != r["chg"] else
                   round(float(r["chg"]), 3), "previous": None if r["prev"] != r["prev"] else round(float(r["prev"]), 6),
                   "high": round(float(r["high"]), 6), "low": round(float(r["low"]), 6),
                   "time_utc": f"{r['time']:%Y-%m-%d %H:%M}"}
    return json.dumps(out)


def check_quotes_input(inp):
    """Validate get_quotes input -> (list of symbols, None) or (None, why it's invalid)."""
    if not isinstance(inp, dict) or not isinstance(inp.get("tickers"), list):
        return None, "Expected {\"tickers\": [\"SYMBOL\", ...]}."
    t = inp["tickers"]
    if not 1 <= len(t) <= 10 or not all(isinstance(x, str) for x in t):
        return None, "Give 1 to 10 ticker symbols as strings."
    out = []
    for x in t:
        x = NAMES.get(x.strip().upper(), x.strip().upper())
        if not TICKER.match(x):
            return None, f"'{x}' is not a Yahoo Finance symbol (letters, digits and ^ = . - only)."
        out.append(x)
    return list(dict.fromkeys(out)), None


def run_tool(block, quotes=get_quotes):
    if block.name != "get_quotes":
        return {"type": "tool_result", "tool_use_id": block.id, "content": f"Unknown tool {block.name}.",
                "is_error": True}
    tickers, err = check_quotes_input(block.input)
    if err:
        return {"type": "tool_result", "tool_use_id": block.id, "content": err, "is_error": True}
    return {"type": "tool_result", "tool_use_id": block.id, "content": quotes(tickers)}


def _type(b):
    return b.get("type") if isinstance(b, dict) else getattr(b, "type", None)


def echo(content):
    """The blocks of a reply to send back next turn. After a fallback mid-reply, the declined part's thinking and
    unfinished tool calls are left out; the fallback block itself stays where it was."""
    content = list(content)
    idx = [i for i, b in enumerate(content) if _type(b) == "fallback"]
    if not idx:
        return content
    cut = idx[-1]
    before = content[:cut]
    used = {getattr(b, "tool_use_id", None) for b in before if _type(b) == "web_search_tool_result"}
    keep = []
    for b in before:
        t = _type(b)
        if t == "text" or t == "fallback" or t == "web_search_tool_result" or \
                (t == "server_tool_use" and getattr(b, "id", None) in used):
            keep.append(b)
    return keep + content[cut:]


def sources_of(content):
    seen, out = set(), []
    for b in content:
        for c in (getattr(b, "citations", None) or []):
            url, title = getattr(c, "url", None), getattr(c, "title", None)
            if url and url not in seen:
                seen.add(url)
                out.append((title or url, url))
    return out


def user_turn(context, question):
    return {"role": "user", "content": [
        {"type": "text", "text": f"<market_desk_context>\n{context}\n</market_desk_context>"},
        {"type": "text", "text": question}]}


def reply(key, messages, client=None, quotes=get_quotes):
    """Stream one answer. messages ends with the user's turn; the answer (and any tool rounds) is appended to it.

    Yields ("text", str) pieces of the answer, ("status", str) while a tool runs, ("break", None) between rounds,
    and at the end ("sources", [(title, url)]) and possibly ("note", str) or ("error", str)."""
    client = client or anthropic.Anthropic(api_key=key, max_retries=2)
    sources, retried = [], False
    for _ in range(MAX_ROUNDS):
        try:
            with client.beta.messages.stream(
                    model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages,
                    thinking={"type": "adaptive"}, output_config={"effort": "medium"},
                    cache_control={"type": "ephemeral"}, betas=BETAS, fallbacks="default") as stream:
                for ev in stream:
                    if ev.type == "content_block_start":
                        kind = getattr(ev.content_block, "type", "")
                        if kind == "server_tool_use":
                            yield "status", "Searching the web"
                        elif kind == "tool_use":
                            yield "status", "Checking live prices"
                    elif ev.type == "content_block_delta" and getattr(ev.delta, "type", "") == "text_delta":
                        yield "text", ev.delta.text
                msg = stream.get_final_message()
        except anthropic.AuthenticationError:
            yield "error", "The API key was refused. Check ANTHROPIC_API_KEY in the app's secrets."
            return
        except anthropic.PermissionDeniedError:
            yield "error", "This API key can't use this model."
            return
        except anthropic.RateLimitError:
            yield "error", "Claude is busy right now. Try again in a minute."
            return
        except anthropic.APIStatusError as e:
            yield "error", f"Claude returned an error ({e.status_code}). Try again in a moment."
            return
        except anthropic.APIConnectionError:
            yield "error", "Couldn't reach Claude. Check the connection and try again."
            return
        except ValueError:                          # a tool input that wasn't valid JSON: ask once more
            if retried:
                yield "error", "The answer came back garbled. Try asking again."
                return
            retried = True
            yield "break", None
            continue
        content = echo(msg.content)
        messages.append({"role": "assistant", "content": content})
        sources += sources_of(content)
        if msg.stop_reason == "tool_use":
            calls = [b for b in content if _type(b) == "tool_use"]
            messages.append({"role": "user", "content": [run_tool(b, quotes) for b in calls]})
            yield "break", None
            continue
        if msg.stop_reason == "pause_turn":         # a long web search: let it carry on
            continue
        if msg.stop_reason == "refusal":
            yield "note", "Claude declined to answer this one."
        elif msg.stop_reason == "max_tokens":
            yield "note", "The answer was cut short."
        yield "sources", _dedupe(sources)
        return
    yield "note", "Stopped after too many steps. Try a narrower question."
    yield "sources", _dedupe(sources)


def _dedupe(sources):
    seen, out = set(), []
    for t, u in sources:
        if u not in seen:
            seen.add(u)
            out.append((t, u))
    return out


# ------------------------------------------------------------------------------------------------ without a key

def offline(question, cards, positions_text, money_line, when=lambda c: c["when_text"]):
    """A short answer from the guide itself, for the questions it can answer without Claude."""
    q = question.lower()
    if re.search(r"\b(own|hold|holding|my trades?|positions?|portfolio|bought)\b", q):
        return positions_text or "You haven't told Market Desk about any trades yet. Tap \"I bought it\" on a card."
    if re.search(r"\b(do now|should i|next|what to do|today|now)\b", q) and not re.search(r"\bwhy\b", q):
        todo = [c for c in cards if c["kind"] in ("act", "ready") and c.get("mem") not in ("bought", "skipped")][:4]
        if not todo:
            return "Nothing to do right now. " + (cards[0]["headline"] + " · " + cards[0]["sub"] if cards else "")
        return money_line + "\n\n" + "\n".join(f"- **{c['headline']}**: {c['sub']} ({when(c)})" for c in todo)
    for s in S.SLOTS.values():
        if f"strategy {s['n']}" in q or s["short"].lower() in q or s["name"].lower() in q:
            return f"**{s['n']} · {s['name']}**\n\n" + "\n".join(f"- {r}" for r in s["rules"])
    return None
