"""The four strategy slots, and how each turns into live signals.

Every signal comes from replaying the strategy's own rule file (the original contest code in
.claude/skills/trader/engine/strategies/) through the backtester on the latest prices. The app never makes up a
signal: a BUY or SELL appears only when that rule file holds an order, a position to close, or (for the timed forex
strategy) a scheduled entry whose safety switch is on. The explanations ("conditions") recompute the same formulas
from the same prices, so each signal can be traced to its rule.
"""
import contextlib
import importlib.util
import io
import os

import numpy as np
import pandas as pd

from . import data as D

import signals as sig  # noqa: E402  (the skill's scripts; data.py put them on the path)
import judge  # noqa: E402

STRAT_DIR = os.path.join(D.APP, "rules")   # byte-for-byte copies of the contest rule files, neutral names

SLOTS = {
    "s1": {"n": 1, "name": "Settlement-Day FX Timing", "file": "s1_settlement_fx.py", "kind": "Forex, 5-minute, timed trades",
           "markets": "USDJPY, EURUSD",
           "rules": [
               "Buy USDJPY 09:30-09:55 Tokyo and sell it short 09:55-10:30 Tokyo, only on Japanese settlement days "
               "(the 5th, 10th, 15th, 20th, 25th, 30th, or the Friday before one that falls on a weekend).",
               "Sell EURUSD short 09:00-13:00 London every weekday.",
               "Stops 0.5% (yen trades) and 1.0% (euro trade) from the last price before entry; exit at the clock time.",
               "Sizes: 17.2x, 7.2x and 6.5x the account (each sized by the pair's usual daily move).",
               "Safety switch: a trade is taken only while the sum of its last 140 (yen) or 500 (euro) results after "
               "costs is above zero."],
           "fails": ["The edge per trade is small: a broker spread or commission above about 0.1 pip can erase it.",
                     "A missed entry time means no trade: the rules never enter late.",
                     "A news spike can hit the 0.5% / 1% stop.",
                     "The flows behind it can fade; the switch only turns a trade off after losses."]},
    "s2": {"n": 2, "name": "Three-Average Trend", "file": "s2_three_average_trend.py", "kind": "Nasdaq 100 ETF, daily",
           "markets": "QQQ",
           "rules": [
               "Each day at the close, count how many of QQQ's 50-, 150- and 200-day closing averages the close is above.",
               "Hold one third of the account in QQQ per average: 3 = 100%, 2 = 67%, 1 = 33%, 0 = cash.",
               "When the count changes, trade at the next open. No leverage, no shorting, no stop, no target."],
           "fails": ["Until the close the count is provisional: the price can cross back.",
                     "Averages lag: in a sideways market the price crosses back and forth (whipsaws).",
                     "The fill is at the next open, which can gap away from the close."]},
    "s3": {"n": 3, "name": "Close-Location Swing", "file": "s3_close_location_swing.py", "kind": "Stock indices and gold, daily",
           "markets": "S&P 500, Japan, gold",
           "rules": [
               "Close location IBS = (close - low) / (high - low) of the day.",
               "S&P 500 and Japan: buy at the next open when IBS < 0.20; sell when a close has IBS > 0.50, or after 2 days.",
               "Gold: buy when IBS > 0.80; sell when a close has IBS < 0.50, or after 2 days.",
               "Stop: entry-day close - 2.5 x the 20-day average true range.",
               "Size: the stop costs 8.0% of the account; at most 6.9x the account per market."],
           "fails": ["Until the close the day's high, low and close can still move the line.",
                     "In a long falling market dips keep dipping; the stop and the 2-day limit cap the damage.",
                     "A gap can open below the stop and lose more than planned.",
                     "The rules' size is often above 1x the account: a cash account cannot hold all of it."]},
    "s4": {"n": 4, "name": "Opening-Range Breakout", "file": "s4_opening_range_breakout.py", "kind": "S&P 500 and DAX, 5-minute",
           "markets": "S&P 500 (09:30 New York), DAX (09:00 Frankfurt)",
           "rules": [
               "Mark the high and low of the first 30 minutes after the open.",
               "Trade only if the 30 minutes moved at least half the range from open to close, the range (% of price) is "
               "at least the median of the last 20 days, and it is at least 20 spreads wide.",
               "Enter on the first 5-minute close outside the range within 90 minutes, only in the direction of the first "
               "30 minutes; a first close on the other side means no trade today.",
               "Stop on the other side of the range; exit 150 minutes after the open. One trade at a time.",
               "Size: the stop costs 5.1% of the account; at most 20.3x the account."],
           "fails": ["False breakouts: the price can return into the range and hit the stop.",
                     "A late look at a 5-minute close means a worse fill.",
                     "News at the open can jump through the stop.",
                     "The size at the rules is far above what a cash account can hold."]},
}

ETF_ALIAS = {"s3": {"US500": "SPY", "JP225": "EWJ", "XAUUSD": "GLD"}, "s4": {"US500": "SPY", "DE40": "^GDAXI"}}
NAMES = {"SPY": "SPDR S&P 500 ETF", "EWJ": "iShares MSCI Japan ETF", "GLD": "SPDR Gold Shares",
         "QQQ": "Invesco QQQ Trust (Nasdaq 100)", "^GDAXI": "DAX 40 index", "US500": "S&P 500 (CFD)",
         "JP225": "Nikkei 225 (CFD)", "XAUUSD": "Gold spot (CFD)", "DE40": "DAX 40 (CFD)",
         "EURUSD": "Euro / US dollar", "USDJPY": "US dollar / Japanese yen"}


def ny(t):
    t = pd.Timestamp(t)
    return (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert(D.NY)


def utc(t):
    return pd.Timestamp(t).tz_convert("UTC").tz_localize(None)


def next_us_open(after):
    """The next weekday 09:30 New York after a UTC time (exchange holidays are not known here)."""
    t = ny(after)
    o = t.normalize() + pd.Timedelta(hours=9, minutes=30)
    while o <= t or o.weekday() >= 5:
        o = o.normalize() + pd.Timedelta(days=1, hours=9, minutes=30)
    return utc(o)


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def load_module(file):
    spec = importlib.util.spec_from_file_location("rules_" + file[:-3], os.path.join(STRAT_DIR, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def units_text(market, units):
    if market in ("EURUSD", "USDJPY"):
        return f"{units / 100000:,.2f} lots"
    if market in ("SPY", "EWJ", "GLD", "QQQ"):
        return f"{units:,.2f} shares"
    return f"{units:,.3f} units"


# ------------------------------------------------------------------------------------------------ preparing data

def prepare(slot, mode):
    """Price files for one slot. Returns dict(data, live {market: (price, utc time)}, forming, alias, notes, mode)."""
    now = D.now_utc()
    notes, alias, live, forming = [], {}, {}, False
    start = (now - pd.Timedelta(days=500)).strftime("%Y-%m-%d")
    if slot == "s2":
        data = D.setup_dir("s2")
        frame, forming = D.write_daily("QQQ", os.path.join(data, "QQQ_D1.csv"), start)
        q = D.quote("QQQ")
        live["QQQ"] = (q["price"], q["time"]) if q else (float(frame["close"].iloc[-1]), now)
        notes.append("QQQ daily and 1-minute prices from Yahoo Finance (the contest used the same daily source).")
    elif slot in ("s3", "s4") and mode == "etf":
        alias = ETF_ALIAS[slot]
        over = {}
        for m, tk in alias.items():
            if tk.startswith("^"):
                continue
            over[m] = {"quote": "USD", "spread_fixed": 0.01, "spread_pct": 0.0, "commission_usd_per_lot": 0.0,
                       "financing_long_pct_per_day": 0.0, "financing_short_pct_per_day": 0.0}
        data = D.setup_dir(f"{slot}-etf", over)
        if slot == "s3":
            for m, tk in alias.items():
                frame, f = D.write_daily(tk, os.path.join(data, f"{m}_D1.csv"), start)
                forming = forming or f
                q = D.quote(tk)
                live[m] = (q["price"], q["time"]) if q else (float(frame["close"].iloc[-1]), now)
            t = ny(now)
            if forming and (t.hour >= 16 or t.weekday() >= 5):
                forming = False                       # the ETF session is over: today's bar is final
            notes.append("Stock-app mode: the rules run on SPY, EWJ and GLD daily bars from Yahoo (09:30-16:00 sessions), "
                         "not on the original 24-hour CFD bars, so the day's high, low and close differ a little.")
        else:
            for m, tk in alias.items():
                _, px, t = D.write_m5(tk, os.path.join(data, f"{m}_M5.csv"))
                live[m] = (px, t)
            D.write_fx_daily(data, (now - pd.Timedelta(days=120)).strftime("%Y-%m-%d"))
            notes.append("Stock-app mode: the rules run on SPY and the DAX index 5-minute bars from Yahoo (last 60 days). "
                         "Trade the S&P 500 signals in SPY; the DAX signals need a DAX product.")
    else:                                             # Dukascopy through the skill's live desk (needs Node.js)
        name = {"s1": "claude", "s3": "gemini", "s4": "chatgpt"}[slot]
        node_error, ok = None, False
        if D.have_node():
            import live as L
            try:
                data, live, forming = quiet(L.prepare, name, True)
                notes.append("Dukascopy 5-minute bid prices (the contest's source), usually a few minutes old.")
                ok = True
            except BaseException as e:            # the download tool exits on failure
                node_error = str(e)[:200]
        if ok:
            pass
        elif slot == "s1":
            if node_error:
                notes.append(f"Dukascopy download failed ({node_error}); using Yahoo instead.")
            data = D.setup_dir("s1-yahoo")
            for m, tk in (("EURUSD", "EURUSD=X"), ("USDJPY", "JPY=X")):
                _, px, t = D.write_m5(tk, os.path.join(data, f"{m}_M5.csv"))
                live[m] = (px, t)
            D.write_fx_daily(data, (now - pd.Timedelta(days=120)).strftime("%Y-%m-%d"))
            notes.append("Dukascopy prices are not available here, so Yahoo 5-minute forex prices (60 days) are used: the safety switch "
                         "needs about two years and CANNOT be verified. Scheduled trades are shown, flagged as unverified.")
            mode = "yahoo"
        else:
            raise RuntimeError(node_error or "Original-market mode needs Node.js for the Dukascopy download; "
                               "use stock-app mode.")
    return {"data": data, "live": live, "forming": forming, "alias": alias, "notes": notes, "mode": mode}


# ------------------------------------------------------------------------------------------------ helpers on the engine

def order_size(eng, m, o, account):
    px = m.last
    pct = o.size_pct if o.size_pct is not None else o.risk_pct / (abs(px - o.stop) / px)
    value = account * pct / 100
    return pct, value, value / (px * eng._q(m))


def positions(eng, slot, P, account):
    out = []
    scale = account / eng._equity()
    for m in eng.mlist:
        for t in m.trades:
            tk = P["alias"].get(m.code, m.code)
            px = P["live"].get(m.code, (m.last, None))[0]
            q = eng._q(m)
            u = t.units * scale
            out.append({"slot": slot, "strategy": SLOTS[slot]["name"], "ticker": tk, "name": NAMES.get(tk, tk),
                        "side": "LONG" if t.side > 0 else "SHORT", "units": units_text(tk, u),
                        "value": abs(u * px * q), "entry": float(t.entry), "entry_time": t.entry_time.tz_localize(None),
                        "price": float(px), "pnl": t.side * (px - t.entry) * u * q,
                        "stop": None if t.stop is None else float(t.stop), "tag": t.tag, "closing": t._close_at is not None})
    return out


def signal(slot, P, market, action, detail, state, ref, valid_until, conditions, entry, stop, size, exit_rule,
           extra_fails=()):
    tk = P["alias"].get(market, market)
    px, t = P["live"].get(market, (np.nan, D.now_utc()))
    return {"key": f"{slot}|{tk}|{action}|{detail}|{ref}", "slot": slot, "strategy": SLOTS[slot]["name"],
            "n": SLOTS[slot]["n"], "ticker": tk, "name": NAMES.get(tk, tk), "action": action, "detail": detail,
            "state": state, "price": float(px), "price_time": pd.Timestamp(t), "conditions": conditions,
            "entry": entry, "stop": stop, "target": None, "size": size, "exit_rule": exit_rule,
            "confidence": None, "fails": list(extra_fails) + SLOTS[slot]["fails"], "valid_until": pd.Timestamp(valid_until),
            "evaluated": D.now_utc()}


# ------------------------------------------------------------------------------------------------ the four evaluations

def eval_s2(P, account):
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s2"]["file"]), P["data"], 400)
    closes = pd.read_csv(os.path.join(P["data"], "QQQ_D1.csv"))["close"].to_numpy()
    closed = closes[:-1] if P["forming"] else closes
    p = P["live"]["QQQ"][0]
    levels = {w: float(closed[-(w - 1):].mean()) for w in (50, 150, 200)}
    pos = positions(eng, "s2", P, account)
    held = sum(int(x["tag"]) for x in pos)
    orders = [o for m in eng.mlist for o in m.orders]
    closing = any(x["closing"] for x in pos)
    want = int(orders[0].tag) if orders else (0 if closing else held)
    cond = [f"Price {p:,.2f} vs {w}-day average {lv:,.2f}: {'ABOVE' if p > lv else 'below'}" for w, lv in levels.items()]
    cond.append(f"Rules hold {held}/3 now and want {want}/3")
    watch = cond[:3] + [f"Each average QQQ closes above = one third of the account in QQQ (${account / 3:,.0f})."]
    sigs = []
    if want != held:
        last_day = ny(pd.Timestamp(pd.read_csv(os.path.join(P["data"], "QQQ_D1.csv"))["time"].iloc[-1])
                      + pd.Timedelta(days=1)).date()
        shares = abs(want - held) / 3 * account / p
        valid = next_us_open(D.now_utc() if not P["forming"] else utc(ny(D.now_utc()).normalize()
                                                                       + pd.Timedelta(hours=16)))
        state = "if today closes here" if P["forming"] else "confirmed at the close"
        sigs.append(signal("s2", P, "QQQ", "BUY" if want > held else "SELL", f"{held}/3 to {want}/3", state, last_day,
                           valid, cond, f"Market order at the next open, {ny(valid):%a %d %b %H:%M} New York",
                           None, f"{shares:,.2f} shares (about ${shares * p:,.0f})",
                           "No stop or target: a third is sold when QQQ closes below an average."))
    return sigs, pos, watch, eng


def eval_s3(P, account):
    rules = load_module(SLOTS["s3"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s3"]["file"]), P["data"], 400)
    pos = positions(eng, "s3", P, account)
    sigs, watch = [], []
    etf = bool(P["alias"])
    now = D.now_utc()
    for m in eng.mlist:
        f = pd.read_csv(os.path.join(P["data"], f"{m.code}_D1.csv"))
        bar = f.iloc[-1]
        day = ny(pd.Timestamp(bar["time"]) + pd.Timedelta(days=1)).date()
        hi, lo = float(bar["high"]), float(bar["low"])
        close = P["live"][m.code][0] if P["forming"] else float(bar["close"])
        hi, lo = max(hi, close), min(lo, close)
        ibs = (close - lo) / (hi - lo) if hi > lo else float("nan")
        gold = m.code in rules.MOMENTUM
        tk = P["alias"].get(m.code, m.code)
        held = [x for x in pos if x["ticker"] == tk]
        b = f[["high", "low", "close"]].to_numpy(dtype=float)
        tr = np.maximum(b[-20:, 0], b[-21:-1, 2]) - np.minimum(b[-20:, 1], b[-21:-1, 2])
        atr = float(tr.mean())
        if P["forming"]:
            valid = next_us_open(utc(ny(now).normalize() + pd.Timedelta(hours=16))) if etf else \
                pd.Timestamp(bar["time"]) + pd.Timedelta(days=1, hours=1)
        else:
            valid = next_us_open(now) if etf else pd.Timestamp(bar["time"]) + pd.Timedelta(days=1, hours=1)
        when = (f"Market order at the next open, {ny(valid):%a %d %b %H:%M} New York" if etf else
                "Market order at the reopen after the 17:00 New York close")
        state = "if today closes here" if P["forming"] else "confirmed at the close"
        rng = hi - lo
        if held:
            line = lo + 0.5 * rng
            watch.append(f"{tk}: holding; sell if it closes {'below' if gold else 'above'} {line:,.2f} "
                         f"(IBS 0.50) or after 2 days. Now {close:,.2f}, IBS {ibs:.2f}.")
        else:
            line = lo + (0.8 if gold else 0.2) * rng
            watch.append(f"{tk}: buy if it closes {'above' if gold else 'below'} {line:,.2f} "
                         f"(IBS {'0.80' if gold else '0.20'}). Now {close:,.2f}, IBS {ibs:.2f}.")
        for o in m.orders:
            pct, value, units = order_size(eng, m, o, account)
            cash = min(value, account / 3)
            cond = [f"IBS {ibs:.2f} {'>' if gold else '<'} {'0.80' if gold else '0.20'}: closed near the day's "
                    f"{'high' if gold else 'low'} ({lo:,.2f} - {hi:,.2f}, close {close:,.2f})",
                    f"No {tk} position open", f"20-day ATR {atr:,.2f} -> stop = close - 2.5 x ATR = {o.stop:,.2f}",
                    f"Rules' size: the stop costs 8.0% of the account -> {pct / 100:.1f}x the account"]
            size = (f"Rules: {units_text(tk, units)} (${value:,.0f}, {pct / 100:.1f}x)"
                    + (f". Cash account (a third each): {cash / close:,.2f} shares (${cash:,.0f})" if etf else ""))
            sigs.append(signal("s3", P, m.code, "BUY", "open long", state, day, valid, cond, when, float(o.stop), size,
                               f"Sell at the first close with IBS {'< ' if gold else '> '}0.50, or after 2 days; "
                               f"stop {o.stop:,.2f}."))
        for x in held:
            if not x["closing"]:
                continue
            bars_held = int((pd.to_datetime(f["time"]) >= x["entry_time"]).sum())
            why = (f"Held {bars_held} days: the 2-day limit" if bars_held >= rules.MAX_HOLD_BARS else
                   f"IBS {ibs:.2f} {'<' if gold else '>'} 0.50: closed in the {'lower' if gold else 'upper'} half")
            sigs.append(signal("s3", P, m.code, "SELL", "close long", state, day, valid,
                               [why, f"Position: {x['units']} from {x['entry']:,.2f}"], when, None,
                               f"All of it: {x['units']}", "Exit rule met."))
    return sigs, pos, watch, eng


def eval_s4(P, account):
    rules = load_module(SLOTS["s4"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s4"]["file"]), P["data"], 30)
    pos = positions(eng, "s4", P, account)
    now = D.now_utc()
    sigs, watch = [], []
    for market, zone, opening, _sp in rules.SESSIONS:
        tk = P["alias"].get(market, market)
        local = pd.Timestamp(now).tz_localize("UTC").tz_convert(zone)
        o = local.normalize() + pd.Timedelta(minutes=opening)
        while o.weekday() >= 5 or o + pd.Timedelta(minutes=rules.EXIT_MINUTES) <= local:
            o = o.normalize() + pd.Timedelta(days=1, minutes=opening)
        r_end, e_end, x_end = (o + pd.Timedelta(minutes=k) for k in
                               (rules.RANGE_MINUTES, rules.ENTRY_END, rules.EXIT_MINUTES))
        st = eng.ctx.state.get(market)
        st = st if st and st.get("day") == o.date() else None
        hhmm = lambda t: f"{t.tz_convert(D.NY):%H:%M}"  # noqa: E731
        if local < o:
            watch.append(f"{tk}: opens {o.tz_convert(D.NY):%a %H:%M} New York; range until {hhmm(r_end)}, "
                         f"entries until {hhmm(e_end)}, out by {hhmm(x_end)}.")
        elif local < r_end:
            watch.append(f"{tk}: opening range forming until {hhmm(r_end)} New York.")
        elif st and st.get("range") and st.get("eligible") and not st.get("attempted") and local < e_end:
            hi, lo, _ = st["range"]
            up = st["direction"] > 0
            watch.append(f"{tk}: ARMED. Range {lo:,.2f} - {hi:,.2f}. A 5-minute close "
                         f"{'above ' + format(hi, ',.2f') + ' = BUY' if up else 'below ' + format(lo, ',.2f') + ' = SELL SHORT'};"
                         f" the other side first = no trade. Window ends {hhmm(e_end)} New York.")
        elif st and st.get("collected") and not st.get("eligible"):
            watch.append(f"{tk}: no trade today - the first 30 minutes failed the filters.")
        elif local < x_end:
            watch.append(f"{tk}: done for today.")
        m = eng.mk[market]
        for od in m.orders:
            pct, value, units = order_size(eng, m, od, account)
            hi, lo, end = st["range"] if st and st.get("range") else (np.nan, np.nan, None)
            b = eng.ctx.bars(market, "M5")
            body = width = np.nan
            if end is not None:
                body, width = float(b.close[end - 1] - b.open[end - 6]), hi - lo
            cond = [f"Opening range (first 30 minutes): {lo:,.2f} - {hi:,.2f}",
                    f"First 30 minutes moved {abs(body) / width:.0%} of the range, {'up' if body > 0 else 'down'} (needs 50%)",
                    f"Range {width / b.close[end - 1]:.2%} of price vs 20-day median "
                    f"{(st or {}).get('prior_median') or float('nan'):.2%}",
                    f"5-minute close {b.close[-1]:,.2f} {'above' if od.side > 0 else 'below'} the range, in the "
                    f"direction of the first 30 minutes"]
            sigs.append(signal("s4", P, market, "BUY" if od.side > 0 else "SELL", "open " + ("long" if od.side > 0 else
                               "short"), "now", o.date(), now + pd.Timedelta(minutes=6), cond,
                               "Market order at the next 5-minute open (now)", float(od.stop),
                               f"Rules: {units_text(tk, units)} (${value:,.0f}, {pct / 100:.1f}x the account)",
                               f"Stop {od.stop:,.2f}; close by {hhmm(x_end)} New York."))
    for x in pos:
        if x["closing"]:
            sigs.append(signal("s4", P, {v: k for k, v in P["alias"].items()}.get(x["ticker"], x["ticker"]),
                               "SELL" if x["side"] == "LONG" else "BUY", "close " + x["side"].lower(), "now",
                               x["entry_time"].date(), now + pd.Timedelta(minutes=6),
                               ["Exit time reached (150 minutes after the open)"], "Market order now", None,
                               f"All of it: {x['units']}", "Exit rule met."))
    return sigs, pos, watch, eng


def eval_s1(P, account):
    cl = load_module(SLOTS["s1"]["file"])
    eng = quiet(sig.replay, os.path.join(STRAT_DIR, SLOTS["s1"]["file"]), P["data"], 30)
    pos = positions(eng, "s1", P, account)
    now = D.now_utc()
    now_ns = int(now.value)
    status = {}
    for row in cl.TRADES:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        res = cl.past_results(eng.ctx, row, int(eng.t1) // cl.DAY_NS + 1)
        n = cl.SWITCH[settle]
        status[tag] = (sum(res[-n:]) > 0, sum(res[-n:]), min(n, len(res))) if len(res) >= n else (None, None, len(res))
    sigs, watch = [], []
    for tag, (on, total, k) in status.items():
        watch.append(f"{tag}: switch " + ("ON" if on else "OFF" if on is False else "UNVERIFIED")
                     + (f" (last {k} results sum {total:+.0f} bp)" if on is not None else f" (only {k} results)"))
    upcoming = []
    for d in range(now_ns // cl.DAY_NS - 1, now_ns // cl.DAY_NS + 6):
        if (d + 3) % 7 > 4:
            continue
        for row in cl.TRADES:
            tag, pair, side, clock, entry, exit_, w, sd, settle = row
            if settle and not cl.settlement_day(d):
                continue
            t_in = cl.utc_of(d, cl.minute_of(entry), clock)
            if t_in > now_ns - 5 * 60 * 10**9:
                upcoming.append((t_in, d, row))
    upcoming.sort(key=lambda x: x[0])
    for t_in, d, row in upcoming:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        on = status[tag][0]
        t_in_ts = pd.Timestamp(t_in)
        t_out = t_in_ts + pd.Timedelta(minutes=cl.length_of(row))
        if on is False or t_in_ts > now + pd.Timedelta(hours=18):
            if on is not False and len(watch) < 8:
                watch.append(f"Later: {'BUY' if side > 0 else 'SELL'} {pair} at {ny(t_in_ts):%a %H:%M} New York ({tag})")
            continue
        price = P["live"][pair][0]
        size_pct = w * cl.SIZE * 10.0 / sd
        notional = account * size_pct / 100
        lots = notional / 100000 / (1.0 if pair == "USDJPY" else price)
        stop_pct = cl.STOP_QUICK_PCT if cl.length_of(row) <= cl.QUICK_MINUTES else cl.STOP_SLOW_PCT
        cond = [f"Clock: {entry[0]:02d}:{entry[1]:02d} {clock} = {ny(t_in_ts):%a %H:%M} New York"]
        if settle:
            cond.append(f"Settlement day: {pd.Timestamp(int(d) * cl.DAY_NS):%a %d %b}")
        else:
            cond.append("Every weekday trade")
        res_on, total, k = status[tag]
        cond.append("Safety switch ON: last %d results sum %+.0f bp" % (k, total) if res_on else
                    f"Safety switch UNVERIFIED: only {k} past results in the data")
        cond.append("Checked at entry: no 5-minute bar missing in the hour before")
        sigs.append(signal("s1", P, pair, "BUY" if side > 0 else "SELL", "open " + ("long" if side > 0 else "short"),
                           "scheduled", t_in_ts.isoformat(), t_in_ts + pd.Timedelta(minutes=5), cond,
                           f"Market order at {ny(t_in_ts):%a %H:%M} New York",
                           round(price * (1 - side * stop_pct / 100), 5),
                           f"{lots:.2f} lots (${notional:,.0f}, {size_pct / 100:.1f}x the account)",
                           f"Stop {stop_pct}% from the last price before entry (about {price * (1 - side * stop_pct / 100):,.5g} "
                           f"now); close at {ny(t_out):%H:%M} New York.",
                           [] if res_on else ["The safety switch could not be checked: this trade may be switched off."]))
    for x in pos:
        row = cl.BY_TAG.get(x["tag"].split(" ")[0])
        if row is None:
            continue
        t_out = x["entry_time"] + pd.Timedelta(minutes=cl.length_of(row))
        x["exit_time"] = t_out
        if x["closing"] or now >= t_out:
            sigs.append(signal("s1", P, x["ticker"], "SELL" if x["side"] == "LONG" else "BUY",
                               "close " + x["side"].lower(), "now", x["entry_time"].isoformat(),
                               now + pd.Timedelta(minutes=6), [f"Exit time {ny(t_out):%H:%M} New York reached"],
                               "Market order now", None, f"All of it: {x['units']}", "Exit rule met."))
    return sigs, pos, watch, eng


def closed_trades(eng, slot, P):
    """Closed trades of the replay, each as a % of the account when it opened, costs included (the engine's spread,
    commission and financing). Used by the tracker, which keeps only trades opened after tracking began."""
    t_ns = np.asarray(eng.mark_t, dtype="int64")
    eq = np.asarray(eng.mark_eq, dtype=float)
    out = []
    for tr in eng.closed:
        i = max(int(np.searchsorted(t_ns, tr.entry_ns, side="right")) - 1, 0)
        e0 = eq[i] if len(eq) else 10000.0
        m = eng.mk[tr.market]
        value = abs(tr.units * tr.entry * (eng._q(m) if m.quote != "USD" else 1.0))
        net = tr.gross - tr.commission - tr.financing
        out.append({"key": f"{slot}|{tr.market}|{tr.entry_ns}", "slot": slot, "market": P["alias"].get(tr.market, tr.market),
                    "side": "long" if tr.side > 0 else "short", "entry_time": str(tr.entry_time.tz_localize(None)),
                    "exit_time": str(judge._ts(tr.exit_ns).tz_localize(None)), "entry": float(tr.entry),
                    "exit": float(tr.exit), "reason": tr.reason, "net_pct": float(net / e0 * 100),
                    "exposure": float(value / e0)})
    return out


EVAL = {"s1": eval_s1, "s2": eval_s2, "s3": eval_s3, "s4": eval_s4}


def evaluate(slot, mode, account):
    """One slot -> dict(signals, positions, watch, notes, error, engine_trades)."""
    try:
        P = prepare(slot, mode)
        sigs, pos, watch, eng = EVAL[slot](P, account)
        return {"signals": sigs, "positions": pos, "watch": watch, "notes": P["notes"], "error": None,
                "mode": P["mode"], "data": P["data"], "trades": closed_trades(eng, slot, P)}
    except Exception as e:  # one slot failing never hides the others
        return {"signals": [], "positions": [], "watch": [], "notes": [], "error": f"{type(e).__name__}: {e}",
                "mode": mode, "data": None, "trades": []}
