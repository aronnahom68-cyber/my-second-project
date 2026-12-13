"""The four strategies, followed live.

Each one is the original rule file (app/rules/, byte-for-byte copies of the contest strategies) replayed bar by bar
on the latest prices. The guide only repeats what a rule file holds: an order to place, a position to close, a
timed entry whose safety switch is on, or the price level it is waiting for. Nothing is made up.

evaluate(slot, mode, money, leverage, tz, frac) -> {"cards", "notes", "error", "rules", "live"}
"rules" is what the rule file owns now and what it closed lately, so the app can follow the trades you took.
A card is one instruction:
  act   - do it at the time shown (or now)
  ready - it happens if the day closes at this price, or when a set price is crossed
  hold  - what the rules own now and what ends it
  wait  - what has to happen first
"""
import contextlib
import importlib.util
import io
import math
import os

import pandas as pd

from . import data as D

import signals as sig  # noqa: E402  (the skill's scripts; data.py put them on the path)

STRAT_DIR = os.path.join(D.APP, "rules")

SLOTS = {
    "s1": {"who": "Claude", "n": 1, "name": "Settlement-Day FX Timing v2", "file": "s1_settlement_fx_v2.py",
           "short": "FX Timing", "group": "forex",
           "rules": [
               "Buy USD/JPY 09:25-09:55 Tokyo, then sell it short 09:55-10:15 Tokyo, only on Japanese settlement days "
               "(the 5th, 10th, 15th, 20th, 25th, 30th, or the Friday before one on a weekend).",
               "Sell EUR/USD short 09:30-13:00 London every weekday.",
               "Stops 0.3% (yen) and 0.7% (euro) from the last price before entry. Out at the clock time.",
               "A trade is taken only while its recent results after costs add up above zero (the safety switch).",
               "Version 2: new times, tighter stops and equal sizes, from a search of 69,120 versions (picked on "
               "2012-2020, tested on 2021-2026 with real bid/ask prices)."],
           "risks": ["The edge per trade is small: high broker costs can erase it.",
                     "Full sizes are large (up to 15x the money with borrowing on), so swings are big.",
                     "Missed the entry time? Skip it: the rules never enter late.",
                     "A news spike can hit the stop."]},
    "s2": {"who": "Grok", "n": 2, "name": "Three-Average Trend", "file": "s2_three_average_trend.py", "short": "Trend",
           "group": "stocks",
           "rules": [
               "At each close, count the QQQ 50-, 150- and 200-day averages the price is above.",
               "Own a third of the money in QQQ for each: 3 = all in, 0 = all cash.",
               "When the count changes, trade at the next open. No leverage, no stop."],
           "risks": ["Until 4:00 PM the count can still change.",
                     "In a sideways market the price crosses back and forth.",
                     "The next open can gap away from the close."]},
    "s3": {"who": "Gemini", "n": 3, "name": "Close-Location Swing", "file": "s3_close_location_swing.py", "short": "Swing",
           "group": "stocks",
           "rules": [
               "S&P 500 and Japan: buy after a day that closes in its bottom 20%; sell after a close in the top half, "
               "or after 2 days.",
               "Gold: buy after a day that closes in its top 20%; sell after a close in the bottom half, or after 2 days.",
               "Stop: 2.5 x the average daily range below the entry-day close."],
           "risks": ["The day's high and low can still move the line before the close.",
                     "In a falling market dips keep dipping.",
                     "A gap can open below the stop."]},
    "s4": {"who": "ChatGPT", "n": 4, "name": "Opening-Range Breakout", "file": "s4_opening_range_breakout.py", "short": "Breakout",
           "group": "stocks",
           "rules": [
               "Mark the high and low of the first 30 minutes after the open.",
               "Only on a clear day: the 30 minutes moved at least half their range, and the range is at least "
               "the usual size.",
               "Enter on the first 5-minute close outside the range, in the direction of the first 30 minutes, "
               "within 90 minutes. Stop on the other side. Out 150 minutes after the open."],
           "risks": ["False breakouts come back and hit the stop.",
                     "Seeing a 5-minute close late means a worse price.",
                     "News at the open can jump the stop."]},
}

ETF_ALIAS = {"s3": {"US500": "SPY", "JP225": "EWJ", "XAUUSD": "GLD"}, "s4": {"US500": "SPY", "DE40": "^GDAXI"}}
NAMES = {"SPY": "S&P 500 ETF", "EWJ": "Japan ETF", "GLD": "Gold ETF", "QQQ": "Nasdaq 100 ETF", "^GDAXI": "DAX index",
         "US500": "S&P 500", "JP225": "Nikkei 225", "XAUUSD": "Gold", "DE40": "DAX 40", "EURUSD": "Euro / Dollar",
         "USDJPY": "Dollar / Yen"}
SHOW = {"^GDAXI": "DAX", "EURUSD": "EUR/USD", "USDJPY": "USD/JPY"}
SHARES = {"SPY", "EWJ", "GLD", "QQQ"}


def ny(t):
    t = pd.Timestamp(t)
    return (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert(D.NY)


def utc(t):
    return pd.Timestamp(t).tz_convert("UTC").tz_localize(None)


def next_us(after, h, m=0):
    """The next weekday h:m New York after a UTC time (exchange holidays are not known here)."""
    t = ny(after)
    o = t.normalize() + pd.Timedelta(hours=h, minutes=m)
    while o <= t or o.weekday() >= 5:
        o = o.normalize() + pd.Timedelta(days=1, hours=h, minutes=m)
    return utc(o)


def cfd_reopen(now):
    """CFD index and gold markets pause Friday 17:00 to Sunday 18:00 New York: the next moment an order can fill."""
    t = ny(now)
    wd, h = t.weekday(), t.hour
    if (wd == 4 and h >= 17) or wd == 5 or (wd == 6 and h < 18):
        days = (6 - wd) % 7
        return utc(t.normalize() + pd.Timedelta(days=days, hours=18))
    return now


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def load_module(file):
    spec = importlib.util.spec_from_file_location("rules_" + file[:-3], os.path.join(STRAT_DIR, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def show(tk):
    return SHOW.get(tk, tk)


FX = ("EURUSD", "USDJPY")
MIN_LOT = 0.01                    # the smallest forex trade at most brokers: 0.01 lots = 1,000 units


def money_text(v):
    """$0.33, $12.50, $1,250: cents only when they matter."""
    v = float(v)
    return f"${v:,.2f}" if abs(v) < 100 else f"${v:,.0f}"


def units_text(u):
    return f"{u:,.2f}" if abs(u) >= 1 else f"{u:,.4f}"


def qty_text(tk, units):
    if tk in FX:
        lots = units / 100000
        return f"{lots:,.2f} lots" if lots >= MIN_LOT else (f"{units:,.0f} units" if units >= 100 else
                                                             f"{units_text(units)} units")
    contract = tk in ("US500", "JP225", "DE40", "DAX", "XAUUSD") or any(c in tk for c in "=^-/")
    if tk in SHARES or not contract:                 # funds and any stock you searched
        whole = abs(units - round(units)) < 1e-9
        return f"{int(round(units)):,} shares" if whole else f"{units_text(units)} shares"
    whole = abs(units - round(units)) < 1e-9
    return f"{int(round(units)):,} units" if whole else f"{units_text(units)} units"


def size_shares(units, frac):
    """Shares to buy: whole shares, or any fraction when the broker allows it."""
    return units if frac else float(math.floor(units + 1e-9))


def entry_text(verb, tk, units, px, frac):
    """'Buy 43 shares of SPY', or 'Buy $0.33 of SPY' when it's under one share."""
    if tk in SHARES and frac and units < 1:
        return f"{verb} {money_text(units * px)} of {show(tk)}"
    return f"{verb} {qty_text(tk, units)} of {show(tk)}"


def too_small(slot, tk, px, why, when=None, when_text=""):
    return card(slot, "wait", "WAIT", tk, f"Not enough for 1 share of {show(tk)}",
                f"1 share costs about {money_text(px)} · turn on fractional shares or add money", when, when_text,
                None, why)


SHORT_WHY = ("Selling short: you don't need to own it. You sell first and buy it back later, so it makes money "
             "if the price falls. Forex apps do this with the Sell button.")


def fx_small_note(units):
    return ([f"That is under {MIN_LOT} lots ({MIN_LOT * 100000:,.0f} units), the smallest forex trade at most "
             "brokers"] if units / 100000 < MIN_LOT else [])


def key_of(slot, market, side, fill):
    """A stable name for one entry, so the app can remember what you did with it."""
    return f"{slot}|{market}|{int(side)}|{pd.Timestamp(fill):%Y-%m-%dT%H:%M}"


def px_text(v):
    return "-" if v is None or v != v else (f"{v:,.5g}" if abs(v) < 100 else f"{v:,.2f}")


def tm(t, tz):
    """Clock time of a UTC time in the viewer's time zone, e.g. 9:30 AM."""
    t = pd.Timestamp(t)
    return f"{(t.tz_localize('UTC') if t.tzinfo is None else t).tz_convert(tz):%-I:%M %p}"


def card(slot, kind, verb, tk, headline, sub="", when=None, when_text="", stop=None, why=(), level=None,
         price=None, direction=None, extra_risks=(), market=None, side=None, units=None, px=None, action=None,
         fill=None):
    """One instruction. action: open (an entry), close (an exit), hold (a position the rules own), or None.
    For an entry, key names it, units and px are the size and price, fill is when it fills."""
    c = {"slot": slot, "n": SLOTS[slot]["n"], "strategy": SLOTS[slot]["name"], "kind": kind, "verb": verb,
         "ticker": show(tk), "name": NAMES.get(tk, tk), "headline": headline, "sub": sub,
         "when": None if when is None else pd.Timestamp(when), "when_text": when_text, "stop": stop,
         "why": list(why), "level": level, "price": price, "dir": direction,
         "risks": list(extra_risks) + SLOTS[slot]["risks"], "market": market, "side": side, "units": units,
         "px": px, "action": action, "fill": None if fill is None else pd.Timestamp(fill), "key": None}
    if action == "open" and fill is not None and market is not None:
        c["key"] = key_of(slot, market, side, fill)
    return c


# ------------------------------------------------------------------------------------------------ data

def prepare(slot, mode):
    """Latest price files for one strategy -> dict(data, live {market: (price, utc time)}, forming, alias, notes)."""
    now = D.now_utc()
    notes, alias, live, forming = [], {}, {}, False
    start = (now - pd.Timedelta(days=500)).strftime("%Y-%m-%d")
    if slot == "s2":
        data = D.setup_dir("s2")
        frame, forming = D.write_daily("QQQ", os.path.join(data, "QQQ_D1.csv"), start)
        q = D.quote("QQQ")
        live["QQQ"] = (q["price"], q["time"]) if q else (float(frame["close"].iloc[-1]), now)
        if forming and ny(now).hour >= 16:
            forming = False                           # the session is over: today's bar is final
    elif slot in ("s3", "s4") and mode == "etf":
        alias = ETF_ALIAS[slot]
        over = {m: {"quote": "USD", "spread_fixed": 0.01, "spread_pct": 0.0, "commission_usd_per_lot": 0.0,
                    "financing_long_pct_per_day": 0.0, "financing_short_pct_per_day": 0.0}
                for m, tk in alias.items() if not tk.startswith("^")}
        data = D.setup_dir(f"{slot}-etf", over)
        if slot == "s3":
            for m, tk in alias.items():
                frame, f = D.write_daily(tk, os.path.join(data, f"{m}_D1.csv"), start)
                forming = forming or f
                q = D.quote(tk)
                live[m] = (q["price"], q["time"]) if q else (float(frame["close"].iloc[-1]), now)
            if forming and (ny(now).hour >= 16 or ny(now).weekday() >= 5):
                forming = False
            notes.append("Runs on SPY, EWJ and GLD, the stock-app versions of its markets.")
        else:
            for m, tk in alias.items():
                _, px, t = D.write_m5(tk, os.path.join(data, f"{m}_M5.csv"))
                live[m] = (px, t)
            D.write_fx_daily(data, (now - pd.Timedelta(days=120)).strftime("%Y-%m-%d"))
            notes.append("Runs on SPY's 5-minute prices; the DAX part needs a DAX product.")
    else:
        name = {"s1": "claude", "s3": "gemini", "s4": "chatgpt"}[slot]
        ok, err = False, None
        if D.have_node():
            import live as L
            try:
                data, live, forming = quiet(L.prepare, name, True)
                ok = True
            except BaseException as e:            # the download tool exits on failure
                err = str(e)[:160]
        if not ok and slot == "s1":
            data = D.setup_dir("s1-yahoo")
            for m, tk in (("EURUSD", "EURUSD=X"), ("USDJPY", "JPY=X")):
                _, px, t = D.write_m5(tk, os.path.join(data, f"{m}_M5.csv"))
                live[m] = (px, t)
            D.write_fx_daily(data, (now - pd.Timedelta(days=120)).strftime("%Y-%m-%d"))
            notes.append("The safety switch needs Dukascopy prices, which this server can't reach, so its trades "
                         "are marked unverified.")
            mode = "yahoo"
        elif not ok:
            raise RuntimeError(err or "The original markets need Node.js here; switch Markets to Stock app.")
    return {"data": data, "live": live, "forming": forming, "alias": alias, "notes": notes, "mode": mode}


def held(eng, P, money):
    """What the rules own now, scaled to the money."""
    out = []
    scale = money / eng._equity()
    for m in eng.mlist:
        for t in m.trades:
            tk = P["alias"].get(m.code, m.code)
            px = P["live"].get(m.code, (m.last, None))[0]
            u = t.units * scale
            out.append({"ticker": tk, "market": m.code, "side": t.side, "units": u, "entry": float(t.entry),
                        "since": t.entry_time.tz_localize(None), "price": float(px),
                        "stop": None if t.stop is None else float(t.stop), "tag": t.tag,
                        "closing": t._close_at is not None})
    return out


def order_value(eng, m, o, money):
    px = m.last
    pct = o.size_pct if o.size_pct is not None else o.risk_pct / (abs(px - o.stop) / px)
    return pct, money * pct / 100, px


def rules_of(eng, P, days=14):
    """What the rule file owns now and what it closed in the last two weeks (times in UTC, no zone)."""
    now = D.now_utc()

    def t_of(ns):
        return pd.Timestamp(int(ns), tz="UTC").tz_localize(None)

    def tk(code):
        return show(P["alias"].get(code, code))

    own = [{"market": m.code, "ticker": tk(m.code), "side": int(t.side), "entry": float(t.entry),
            "entry_time": t_of(t.entry_ns), "stop": None if t.stop is None else float(t.stop),
            "closing": t._close_at is not None} for m in eng.mlist for t in m.trades]
    shut = [{"market": t.market, "ticker": tk(t.market), "side": int(t.side), "entry": float(t.entry),
             "exit": float(t.exit), "entry_time": t_of(t.entry_ns), "exit_time": t_of(t.exit_ns),
             "reason": str(t.reason)} for t in eng.closed
            if t.exit_ns is not None and t_of(t.exit_ns) >= now - pd.Timedelta(days=days)]
    last = pd.Timestamp(int(eng.t1), tz="UTC").tz_localize(None) if getattr(eng, "t1", None) else None
    return {"open": own, "closed": shut, "last_bar": last}


# ------------------------------------------------------------------------------------------------ strategy 2

def eval_s2(P, money, leverage, tz, frac=True):
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s2"]["file"]), P["data"], 400)
    closes = pd.read_csv(os.path.join(P["data"], "QQQ_D1.csv"))["close"].to_numpy()
    closed = closes[:-1] if P["forming"] else closes
    p = P["live"]["QQQ"][0]
    lv = {w: float(closed[-(w - 1):].mean()) for w in (50, 150, 200)}
    pos = held(eng, P, money)
    have = sum(int(x["tag"]) for x in pos)
    orders = [o for m in eng.mlist for o in m.orders]
    want = int(orders[0].tag) if orders else (0 if any(x["closing"] for x in pos) else have)
    why = [f"{w}-day average {v:,.2f}: QQQ is {'above' if p > v else 'below'} it" for w, v in lv.items()]
    now = D.now_utc()
    close_t = next_us(now, 16)
    if want != have:
        verb = "BUY" if want > have else "SELL"
        side = 1 if verb == "BUY" else -1
        n = abs(want - have) / 3 * money / p
        if verb == "BUY":
            n = size_shares(n, frac)
        else:                                       # sell what the rules' buys gave you
            n = size_shares(sum(x["units"] for x in pos) * abs(want - have) / max(have, 1), frac)
        why = why + [f"The rules go from {have}/3 to {want}/3 of your money in QQQ"]
        fill = next_us(close_t, 9, 30) if P["forming"] else next_us(now, 9, 30)
        if n <= 0:
            return [eng, [too_small("s2", "QQQ", p, why, close_t if P["forming"] else fill,
                                    "Decided at the close" if P["forming"] else "At the open")]]
        head = entry_text(verb.title(), "QQQ", n, p, frac)
        extra = dict(market="QQQ", side=side if verb == "BUY" else 1, units=n, px=p,
                     action="open" if verb == "BUY" else "close", fill=fill)
        if P["forming"]:
            c = card("s2", "ready", verb, "QQQ", head,
                     f"About {money_text(n * p)} · if QQQ closes near {p:,.2f} today, at tomorrow's open",
                     close_t, "Decided at the close", None, why, **extra)
        else:
            c = card("s2", "act", verb, "QQQ", head, f"About {money_text(n * p)} · market order at the open",
                     fill, "At the open", None, why, **extra)
        c["part"] = 1.0 if verb == "BUY" else (have - want) / max(have, 1)
        return [eng, [c]]
    if have == 0:
        nxt = min(lv.values())
        return [eng, [card("s2", "wait", "WAIT", "QQQ", "Stay in cash",
                           f"Buys a third ({money_text(money / 3)}) when QQQ closes above {nxt:,.2f}",
                           close_t, "Next check at the close", None, why, level=nxt, price=p, direction="above",
                           market="QQQ")]]
    below = [v for v in lv.values() if v < p]
    above = [v for v in lv.values() if v > p]
    bits = ([f"sells a third below {max(below):,.2f}"] if below else []) + \
           ([f"buys a third above {min(above):,.2f}"] if above else [])
    u = sum(x["units"] for x in pos)
    return [eng, [card("s2", "hold", "HOLD", "QQQ", f"Hold {qty_text('QQQ', size_shares(u, frac))} of QQQ",
                       f"{have}/3 of your money · " + " · ".join(bits), close_t, "Next check at the close", None, why,
                       level=max(below) if below else None, price=p, direction="below", market="QQQ", side=1,
                       units=u, px=p, action="hold")]]


# ------------------------------------------------------------------------------------------------ strategy 3

def eval_s3(P, money, leverage, tz, frac=True):
    rules = load_module(SLOTS["s3"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s3"]["file"]), P["data"], 400)
    pos = held(eng, P, money)
    etf = bool(P["alias"])
    now = D.now_utc()
    next_close = next_us(now, 16 if etf else 17)
    if P["forming"]:
        fill = next_us(next_close, 9, 30) if etf else next_close
    else:
        fill = next_us(now, 9, 30) if etf else cfd_reopen(now)
    open_word = "At the open" if etf else "At the reopen"
    cards = []
    for m in eng.mlist:
        f = pd.read_csv(os.path.join(P["data"], f"{m.code}_D1.csv"))
        bar = f.iloc[-1]
        p = P["live"][m.code][0]
        close = p if P["forming"] else float(bar["close"])
        hi, lo = max(float(bar["high"]), close), min(float(bar["low"]), close)
        rng = hi - lo
        ibs = (close - lo) / rng if rng > 0 else float("nan")
        gold = m.code in rules.MOMENTUM
        tk = P["alias"].get(m.code, m.code)
        mine = [x for x in pos if x["market"] == m.code]
        word = "Today" if P["forming"] else "Last day"
        why_day = f"{word} {lo:,.2f} - {hi:,.2f}, {'now' if P['forming'] else 'closed'} {close:,.2f}: " \
                  f"{ibs:.0%} of the way up the day's range"
        for o in m.orders:
            pct, value, px = order_value(eng, m, o, money)
            capped = not leverage and value > money / 3
            if capped:
                value = money / 3
            units = value / px if etf else value / (px * eng._q(m))
            why = [why_day, f"Rule: buy after a close in the day's {'top' if gold else 'bottom'} 20%",
                   "It sells after a close in the " + ("bottom" if gold else "top") + " half, or after 2 days"]
            if capped:
                why.append(f"The rules' full size is {pct / 100:.1f}x your money; this is a third, the most a cash "
                           "account puts in one market")
            if etf:
                units = size_shares(units, frac)
                if units <= 0:
                    cards.append(too_small("s3", tk, px, why, next_close if P["forming"] else fill,
                                           "Decided at the close" if P["forming"] else open_word))
                    continue
                value = units * px
            head = entry_text("Buy", tk, units, px, frac)
            sub = f"About {money_text(value)} · stop {px_text(o.stop)}"
            extra = dict(market=m.code, side=1, units=units, px=px, action="open", fill=fill)
            if P["forming"]:
                cards.append(card("s3", "ready", "BUY", tk, head, sub + " · if it closes here, at the next open",
                                  next_close, "Decided at the close", float(o.stop), why, **extra))
            else:
                cards.append(card("s3", "act", "BUY", tk, head, sub + " · market order at the open", fill,
                                  open_word, float(o.stop), why, **extra))
        for x in mine:
            since = f"Bought {ny(x['since'] + pd.Timedelta(hours=8)):%a %-d %b} at {px_text(x['entry'])}"
            extra = dict(market=m.code, side=1, units=x["units"], px=p)
            if x["closing"]:
                bars_held = int((pd.to_datetime(f["time"]) >= x["since"]).sum())
                reason = ("Held 2 days: time to go" if bars_held >= rules.MAX_HOLD_BARS else
                          f"It closed in the {'bottom' if gold else 'top'} half of the day")
                if P["forming"]:
                    cards.append(card("s3", "ready", "SELL", tk, f"Sell your {show(tk)}",
                                      since + " · if it closes here, at the next open (only if you took that buy)",
                                      next_close, "Decided at the close", None, [why_day, reason], action="close",
                                      fill=fill, **extra))
                else:
                    cards.append(card("s3", "act", "SELL", tk, f"Sell your {show(tk)}",
                                      since + " · market order at the open (only if you took that buy)",
                                      fill, open_word, None, [why_day, reason], action="close", fill=fill, **extra))
            else:
                line = lo + 0.5 * rng
                cards.append(card("s3", "hold", "HOLD", tk, f"Hold {show(tk)}",
                                  f"{since} · sells on a close {'below' if gold else 'above'} {line:,.2f}, "
                                  f"or after 2 days", next_close, "Next check at the close", x["stop"],
                                  [why_day, f"Stop {px_text(x['stop'])}"],
                                  level=line, price=close, direction="below" if gold else "above", action="hold",
                                  **extra))
        if not m.orders and not mine:
            line = lo + (0.8 if gold else 0.2) * rng
            cards.append(card("s3", "wait", "WAIT", tk, f"Wait on {show(tk)}",
                              f"Buys if a day closes {'above' if gold else 'below'} {line:,.2f}" if P["forming"] else
                              f"Nothing to do: the last day closed in the {'bottom 80%' if gold else 'top 80%'}",
                              next_close, "Next check at the close", None,
                              [why_day, f"Rule: buy after a close in the day's {'top' if gold else 'bottom'} 20%"],
                              level=line if P["forming"] else None, price=close,
                              direction="above" if gold else "below", market=m.code))
    return [eng, cards]


# ------------------------------------------------------------------------------------------------ strategy 4

def eval_s4(P, money, leverage, tz, frac=True):
    rules = load_module(SLOTS["s4"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s4"]["file"]), P["data"], 30)
    pos = held(eng, P, money)
    now = D.now_utc()
    cards = []
    for market, zone, opening, _sp in rules.SESSIONS:
        if market not in eng.mk:
            continue
        tk = P["alias"].get(market, market)
        local = pd.Timestamp(now).tz_localize("UTC").tz_convert(zone)
        o = local.normalize() + pd.Timedelta(minutes=opening)
        while o.weekday() >= 5 or o + pd.Timedelta(minutes=rules.EXIT_MINUTES) <= local:
            o = o.normalize() + pd.Timedelta(days=1, minutes=opening)
        r_end, e_end, x_end = (utc(o + pd.Timedelta(minutes=k)) for k in
                               (rules.RANGE_MINUTES, rules.ENTRY_END, rules.EXIT_MINUTES))
        nxt = o.normalize() + pd.Timedelta(days=1, minutes=opening)
        while nxt.weekday() >= 5:
            nxt = nxt.normalize() + pd.Timedelta(days=1, minutes=opening)
        nxt = utc(nxt)
        st = eng.ctx.state.get(market)
        st = st if st and st.get("day") == o.date() else None
        p = P["live"][market][0]
        m = eng.mk[market]
        mine = [x for x in pos if x["market"] == market]
        shares = tk in SHARES
        for od in m.orders:
            pct, value, px = order_value(eng, m, od, money)
            capped = not leverage and value > money
            if capped:
                value = money
            units = value / (px * eng._q(m))
            hi, lo, _ = st["range"] if st and st.get("range") else (float("nan"),) * 3
            up = od.side > 0
            why = [f"Opening range {lo:,.2f} - {hi:,.2f}",
                   f"A 5-minute candle closed {'above' if up else 'below'} it, the way the first 30 minutes went"]
            if capped:
                why.append(f"The rules' full size is {pct / 100:.1f}x your money; this is 1x, no borrowing")
            if shares:
                units = size_shares(units, frac)
                if units <= 0:
                    cards.append(too_small("s4", tk, px, why, now, "Now"))
                    continue
                value = units * px
            # the fill time is the session's day: one entry a day
            fill = utc(o.normalize() + pd.Timedelta(minutes=opening))
            cards.append(card("s4", "act", "BUY" if up else "SELL", tk,
                              entry_text("Buy" if up else "Sell short", tk, units, px, frac),
                              f"About {money_text(value)} · stop {px_text(od.stop)} · out by {tm(x_end, tz)}",
                              now, "Now", float(od.stop), why, market=market, side=1 if up else -1, units=units,
                              px=px, action="open", fill=fill))
        for x in mine:
            extra = dict(market=market, side=int(x["side"]), units=x["units"], px=p)
            if x["closing"]:
                cards.append(card("s4", "act", "SELL" if x["side"] > 0 else "BUY", tk, f"Close your {show(tk)} trade",
                                  "Time is up: market order now", now, "Now", None, ["150 minutes after the open"],
                                  action="close", fill=now, **extra))
            else:
                cards.append(card("s4", "hold", "HOLD", tk, f"Hold the {show(tk)} trade",
                                  f"In at {px_text(x['entry'])} · stop {px_text(x['stop'])} · out by "
                                  f"{tm(x_end, tz)}", x_end, "Out by", x["stop"],
                                  [f"Now {px_text(p)}"], level=x["stop"], price=p,
                                  direction="below" if x["side"] > 0 else "above", action="hold", **extra))
        if m.orders or mine:
            continue
        if now < r_end:
            phase = f"Opens {tm(o, tz)}" if local < o else "Marking the first 30 minutes"
            cards.append(card("s4", "wait", "WAIT", tk, f"Wait for the {show(tk)} opening range",
                              f"{phase} · range set at {tm(r_end, tz)} · entries until {tm(e_end, tz)}",
                              r_end, "Range set at", None,
                              ["Watch the first 30 minutes' high and low"], market=market))
        elif st and st.get("eligible") and not st.get("attempted") and now < e_end:
            hi, lo, _ = st["range"]
            up = st["direction"] > 0
            lvl = hi if up else lo
            cards.append(card("s4", "ready", "BUY" if up else "SELL", tk,
                              f"{'Buy' if up else 'Sell short'} {show(tk)} on a 5-minute close "
                              f"{'above' if up else 'below'} {lvl:,.2f}",
                              f"Range {lo:,.2f} - {hi:,.2f} · a close on the other side first cancels today",
                              e_end, "Entries until", lo if up else hi,
                              ["The first 30 minutes passed both filters", f"Now {px_text(p)}"],
                              level=lvl, price=p, direction="above" if up else "below", market=market))
        elif st and st.get("collected") and not st.get("eligible"):
            cards.append(card("s4", "wait", "WAIT", tk, f"No {show(tk)} trade today",
                              "The first 30 minutes were too small or had no clear direction", nxt,
                              "Next open", None, [], market=market))
        elif st is None or not st.get("collected"):
            cards.append(card("s4", "wait", "WAIT", tk, f"Waiting for {show(tk)} prices",
                              "No 5-minute prices for today's open yet (a holiday, or the feed is behind)", nxt,
                              "Next open", None, [], market=market))
        else:
            cards.append(card("s4", "wait", "WAIT", tk, f"Done with {show(tk)} for today",
                              "One try a day", nxt, "Next open", None, [], market=market))
    return [eng, cards]


# ------------------------------------------------------------------------------------------------ strategy 1

def eval_s1(P, money, leverage, tz, frac=True):
    cl = load_module(SLOTS["s1"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s1"]["file"]), P["data"], 30)
    pos = held(eng, P, money)
    now = D.now_utc()
    now_ns = int(now.value)
    status = {}
    for row in cl.TRADES:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        res = cl.past_results(eng.ctx, row, int(eng.t1) // cl.DAY_NS + 1)
        n = cl.SWITCH[settle]
        status[tag] = (sum(res[-n:]) > 0) if len(res) >= n else None
    label = {"yen_buy": "the USD/JPY buy", "yen_short": "the USD/JPY short", "euro_short": "the EUR/USD short"}
    eng.md_notes = [f"Paused by its safety switch: {label.get(row[0], row[0])}. Its last {cl.SWITCH[row[8]]} "
                    "results after costs add up below zero; it comes back by itself once they add up above zero."
                    for row in cl.TRADES if status[row[0]] is False]
    cards = []
    for x in pos:
        row = cl.BY_TAG.get(x["tag"].split(" ")[0])
        if row is None:
            continue
        t_out = x["since"] + pd.Timedelta(minutes=cl.length_of(row))
        extra = dict(market=x["market"], side=int(x["side"]), units=x["units"], px=x["price"])
        if x["closing"] or now >= t_out:
            cards.append(card("s1", "act", "SELL" if x["side"] > 0 else "BUY", x["ticker"],
                              f"Close your {show(x['ticker'])} trade", "Its time is up: market order now", now, "Now",
                              None, [f"Exit time {tm(t_out, tz)}"], action="close", fill=now, **extra))
        else:
            cards.append(card("s1", "hold", "HOLD", x["ticker"], f"Hold the {show(x['ticker'])} trade",
                              f"In at {px_text(x['entry'])} · stop {px_text(x['stop'])} · close at "
                              f"{tm(t_out, tz)}", t_out, "Close at", x["stop"], [],
                              level=x["stop"], price=x["price"], direction="below" if x["side"] > 0 else "above",
                              action="hold", **extra))
    nxt = []
    for d in range(now_ns // cl.DAY_NS - 1, now_ns // cl.DAY_NS + 8):
        if (d + 3) % 7 > 4:
            continue
        for row in cl.TRADES:
            tag, pair, side, clock, entry, exit_, w, sd, settle = row
            if status[tag] is False or (settle and not cl.settlement_day(d)):
                continue
            t_in = pd.Timestamp(cl.utc_of(d, cl.minute_of(entry), clock))
            if t_in > now - pd.Timedelta(minutes=2):
                nxt.append((t_in, d, row))
    nxt.sort(key=lambda x: x[0])
    seen = set()
    nxt = [x for x in nxt if not (x[2][0] in seen or seen.add(x[2][0]))]     # the next time of each trade
    for t_in, d, row in nxt:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        price = P["live"][pair][0]
        size_pct = w * cl.SIZE * 10.0 / sd
        capped = not leverage and size_pct > 100
        notional = money * (100.0 if capped else size_pct) / 100
        units = notional / (1.0 if pair == "USDJPY" else price)
        stop_pct = cl.STOP_QUICK_PCT if cl.length_of(row) <= cl.QUICK_MINUTES else cl.STOP_SLOW_PCT
        stop = round(price * (1 - side * stop_pct / 100), 5)
        t_out = t_in + pd.Timedelta(minutes=cl.length_of(row))
        day = pd.Timestamp(int(d) * cl.DAY_NS)
        why = [f"{entry[0]:02d}:{entry[1]:02d} {clock.split('/')[-1].replace('_', ' ')} time"
               + (f", settlement day ({day:%a %-d %b})" if settle else ", every weekday"),
               (f"The rules' full size is {size_pct / 100:.1f}x your money; this is 1x, no borrowing" if capped else
                f"{size_pct / 100:.1f}x your money, the rules' size for this trade"),
               "Safety switch: on" if status[tag] else "Safety switch: not checked on this server"] + \
              ([] if side > 0 else [SHORT_WHY]) + fx_small_note(units)
        cards.append(card("s1", "act", "BUY" if side > 0 else "SELL", pair,
                          f"{'Buy' if side > 0 else 'Sell short'} {qty_text(pair, units)} of {show(pair)}",
                          f"{money_text(notional)} · stop {stop_pct}% (about {px_text(stop)}) · close at "
                          f"{tm(t_out, tz)}", t_in, "Entry at", stop, why,
                          extra_risks=[] if status[tag] else ["The safety switch could not be checked."],
                          market=pair, side=int(side), units=units, px=price, action="open", fill=t_in))
    if not nxt and not pos:
        cards.append(card("s1", "wait", "WAIT", "EURUSD", "No timed trade coming up",
                          "Every trade's safety switch is off: its recent results after costs are below zero",
                          None, "", None, []))
    return [eng, cards]


EVAL = {"s1": eval_s1, "s2": eval_s2, "s3": eval_s3, "s4": eval_s4}
BAR = {"s1": pd.Timedelta(minutes=5), "s2": pd.Timedelta(days=1), "s3": pd.Timedelta(days=1),
       "s4": pd.Timedelta(minutes=5)}                     # how long one bar of each strategy's prices lasts


def guide(slot, P, money, leverage=False, tz=D.NY, frac=True):
    """Cards for one strategy from prices already prepared (prepare() is the slow part; this is quick)."""
    live = {m: float(v[0]) for m, v in P.get("live", {}).items()}
    try:
        eng, cards = EVAL[slot](P, money, leverage, tz, frac)
        notes = list(P["notes"]) + list(getattr(eng, "md_notes", []))
        return {"cards": cards, "notes": notes, "error": None, "rules": rules_of(eng, P), "live": live,
                "alias": dict(P.get("alias", {}))}
    except Exception as e:  # one strategy failing never hides the others
        return {"cards": [], "notes": P.get("notes", []), "error": f"{type(e).__name__}: {e}",
                "rules": {"open": [], "closed": []}, "live": live, "alias": dict(P.get("alias", {}))}


def evaluate(slot, mode, money, leverage=False, tz=D.NY, frac=True):
    try:
        P = prepare(slot, mode)
    except Exception as e:
        return {"cards": [], "notes": [], "error": f"{type(e).__name__}: {e}", "rules": {"open": [], "closed": []},
                "live": {}, "alias": {}}
    return guide(slot, P, money, leverage, tz, frac)
