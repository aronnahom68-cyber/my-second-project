#!/usr/bin/env python3
"""Live trade desk: what a strategy's rules say to do RIGHT NOW, on prices a few minutes old. Places no orders.

    python scripts/live.py --account 200                      # the best strategy of the last 30 days
    python scripts/live.py --period year --account 5000       # the best since 1 January
    python scripts/live.py grok --account 100000              # one strategy by name
    python scripts/live.py both --account 1000                # Claude + Gemini sharing one account
    python scripts/live.py claude --account 200 --watch 2     # refresh every 2 minutes; prints a full update
                                                               # only when the plan changes

It shows: the strategy; what to hold now (entry, live price, profit or loss in dollars for YOUR account, stop);
the next thing to do and when, with a countdown; and for the daily strategies what today's close would decide at
the current price and the price levels that change it. Sizes are the contest's, scaled to --account.

Prices: Dukascopy 5-minute bid bars (refreshed each run, usually minutes old) and Yahoo 1-minute bars for QQQ.
History for the rules is downloaded once a day into ~/.cache/trader-signals/live/. Needs Node.js (npx) for
Dukascopy. The pick (--period) reuses today's ranking from scripts/pick.py, or runs it (a few minutes, once a day).
It never places, routes or automates orders: you place them.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import signals  # noqa: E402  (also puts the engine on the path)
from signals import NY, STRATS, judge  # noqa: E402

CACHE = os.path.join(os.path.expanduser("~"), ".cache", "trader-signals", "live")
NAMES = {"claude": "Claude - forex trades by the clock (EURUSD, USDJPY)",
         "grok": "Grok - Nasdaq 100 trend (QQQ)",
         "gemini": "Gemini - buy dips in the S&P 500 and Nikkei, buy strength in gold",
         "chatgpt": "ChatGPT - opening-range breakout (S&P 500, DAX)"}
M5_MARKETS = {"claude": ["EURUSD", "USDJPY"], "chatgpt": ["US500", "DE40"], "gemini": ["US500", "JP225", "XAUUSD"]}
BASE_DAYS = {"claude": 800, "chatgpt": 45, "gemini": 120}
UNIT = {"EURUSD": "lots", "USDJPY": "lots", "QQQ": "shares"}


# ----------------------------------------------------------------------------------------------- helpers

def now_utc():
    return pd.Timestamp.utcnow().tz_localize(None)


def ny(t):
    """A UTC time (naive or aware) as New York wall-clock text."""
    t = pd.Timestamp(t)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    return t.tz_convert(NY)


def when(t, now):
    """'19:55 New York (in 1 h 41 min)', with the weekday if it is not today in New York."""
    a, b = ny(t), ny(now)
    day = "" if a.date() == b.date() else f"{a:%a} "
    mins = int((pd.Timestamp(t) - pd.Timestamp(now)).total_seconds() // 60)
    if mins < 0:
        rel = "now"
    elif mins < 60:
        rel = f"in {mins} min"
    elif mins < 48 * 60:
        rel = f"in {mins // 60} h {mins % 60:02d} min"
    else:
        rel = f"in {mins // 1440} days"
    return f"{day}{a:%H:%M} New York ({rel})"


def fmt_px(m, x):
    return f"{x:,.5f}" if m == "EURUSD" else f"{x:,.3f}" if m == "USDJPY" else f"{x:,.2f}"


def amount(m, units):
    if m in ("EURUSD", "USDJPY"):
        return f"{units / 100000:,.2f} lots"
    if m == "QQQ":
        return f"{units:,.2f} shares"
    return f"{units:,.3f} units"


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


# ----------------------------------------------------------------------------------------------- data

def m5_download(market, frm, to_dir):
    """Dukascopy 5-minute bid bars for one market from date frm to now -> path of the judge-format M5 file."""
    raw = tempfile.mkdtemp()
    end = (now_utc() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    inst = signals.DUKA[market]
    signals.sh(["npx", "-y", "dukascopy-node", "-i", inst, "-from", frm, "-to", end, "-t", "m5", "-f", "csv",
                "-dir", raw, "-r", "3", "-bs", "15", "-bp", "500"])
    f = [os.path.join(raw, x) for x in os.listdir(raw) if x.endswith(".csv")][0]
    signals.sh([sys.executable, os.path.join(HERE, "convert_dukascopy.py"), f, "--as", market, "--data", to_dir])
    shutil.rmtree(raw, ignore_errors=True)
    return os.path.join(to_dir, f"{market}_M5.csv")


def to_daily(m5):
    """5-minute bars -> 17:00-to-17:00 New York daily bars stamped at their open (as convert_dukascopy.py)."""
    t = pd.DatetimeIndex(m5["time"]).tz_localize("UTC")
    wall = t.tz_convert(NY).tz_localize(None)
    session = (wall - pd.Timedelta(hours=17)).normalize() + pd.Timedelta(days=1)
    g = m5.groupby(session.values)
    d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "volume": g["volume"].sum()})
    opens = (pd.DatetimeIndex(d.index) - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(
        NY, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC").tz_localize(None)
    d.insert(0, "time", opens.strftime("%Y-%m-%d %H:%M:%S"))
    return d.reset_index(drop=True)


def prepare(strategy, quiet_fetch=False):
    """Bring the strategy's price files up to now. Returns (data folder, {market: (live price, its UTC time)},
    forming) where forming is True when the last daily bar is still open (its close would be today's decision)."""
    data = os.path.join(CACHE, strategy)
    store = os.path.join(data, "store")                     # the full 5-minute history, including the open bar
    os.makedirs(store, exist_ok=True)
    if not os.path.exists(os.path.join(data, "markets.csv")):
        shutil.copy(os.path.join(signals.ENGINE, "data", "markets.csv"), data)
    today = now_utc().strftime("%Y-%m-%d")
    stamp = os.path.join(data, "history-date.txt")
    fresh = os.path.exists(stamp) and open(stamp).read().strip() == today
    now = now_utc()
    live, forming = {}, False

    if strategy in M5_MARKETS:
        if not signals.have_node():
            sys.exit("Live prices need Node.js (for the Dukascopy download): https://nodejs.org")
        for m in M5_MARKETS[strategy]:
            path = os.path.join(store, f"{m}_M5.csv")
            if not fresh or not os.path.exists(path):
                if not quiet_fetch:
                    print(f"(once a day: downloading {m} history...)", flush=True)
                frm = (now - pd.Timedelta(days=BASE_DAYS[strategy])).strftime("%Y-%m-%d")
                shutil.move(m5_download(m, frm, tempfile.mkdtemp()), path)
            tmp = tempfile.mkdtemp()
            new = pd.read_csv(m5_download(m, (now - pd.Timedelta(days=3)).strftime("%Y-%m-%d"), tmp))
            shutil.rmtree(tmp, ignore_errors=True)
            old = pd.read_csv(path)
            allb = pd.concat([old, new]).drop_duplicates("time", keep="last").sort_values("time")
            allb.to_csv(path, index=False)
            last = allb.iloc[-1]
            live[m] = (float(last["close"]), min(pd.Timestamp(last["time"]) + pd.Timedelta(minutes=5), now))
            closes = pd.to_datetime(allb["time"]) + pd.Timedelta(minutes=5)
            if strategy == "gemini":                         # daily bars, the last one may still be open
                d = to_daily(allb)
                d.to_csv(os.path.join(data, f"{m}_D1.csv"), index=False)
                close_t = pd.Timestamp(d["time"].iloc[-1]) + pd.Timedelta(days=1)
                forming = forming or close_t > now
            else:                                            # 5-minute strategies: closed bars only
                allb[(closes <= now).values].to_csv(os.path.join(data, f"{m}_M5.csv"), index=False)
        if not fresh or not os.path.exists(os.path.join(data, "fx_daily.csv")):
            quiet(signals.fx_from_m5, store if strategy == "claude" else data, data)
    else:                                                    # grok: QQQ daily from Yahoo + today's 1-minute bars
        import yfinance as yf
        base = os.path.join(store, "QQQ_D1.csv")
        if not fresh or not os.path.exists(base):
            quiet(signals.fetch_daily, ["QQQ"], store, (now - pd.Timedelta(days=420)).strftime("%Y-%m-%d"))
        d = pd.read_csv(base)
        d = d[(pd.to_datetime(d["time"]) + pd.Timedelta(days=1)) <= now]        # closed days only
        m1 = yf.download("QQQ", period="1d", interval="1m", progress=False, auto_adjust=False)
        if len(m1):
            m1.columns = [c[0] if isinstance(c, tuple) else c for c in m1.columns]
            idx = pd.DatetimeIndex(m1.index)
            idx = idx.tz_localize("UTC") if idx.tz is None else idx
            day = idx.tz_convert(NY)[-1].normalize().tz_localize(None)
            open_t = (day - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert(
                "UTC").tz_localize(None)
            live["QQQ"] = (float(m1["Close"].iloc[-1]), min(idx[-1].tz_convert("UTC").tz_localize(None)
                           + pd.Timedelta(minutes=1), now))
            if open_t.strftime("%Y-%m-%d %H:%M:%S") not in set(d["time"]):
                bar = {"time": open_t.strftime("%Y-%m-%d %H:%M:%S"), "open": float(m1["Open"].iloc[0]),
                       "high": float(m1["High"].max()), "low": float(m1["Low"].min()),
                       "close": float(m1["Close"].iloc[-1]), "volume": float(m1["Volume"].sum())}
                d = pd.concat([d, pd.DataFrame([bar])])
                forming = open_t + pd.Timedelta(days=1) > now
        d.to_csv(os.path.join(data, "QQQ_D1.csv"), index=False)
        if "QQQ" not in live:
            live["QQQ"] = (float(d["close"].iloc[-1]), pd.Timestamp(d["time"].iloc[-1]) + pd.Timedelta(days=1))
    open(stamp, "w").write(today)
    return data, live, forming


def best_strategy(period, quiet_fetch=False):
    """Today's pick for the period, from scripts/pick.py's cache, or ranked now."""
    import pick
    try:
        c = json.load(open(pick.PICKS)).get(period)
        if c and c["date"] == now_utc().strftime("%Y-%m-%d"):
            return c["best"]
    except Exception:
        pass
    if not quiet_fetch:
        print(f"(once a day: testing all four strategies over the {period} to pick the best, a few minutes...)",
              flush=True)
    today = now_utc().normalize()
    start = pick.period_start(period, today)
    data = os.path.join(os.path.expanduser("~"), ".cache", "trader-signals", "all")
    os.makedirs(data, exist_ok=True)
    if not os.path.exists(os.path.join(data, "markets.csv")):
        shutil.copy(os.path.join(signals.ENGINE, "data", "markets.csv"), data)
    quiet(pick.fetch_all, data, start)
    ranked, _ = pick.rank(data, start.strftime("%Y-%m-%d"))
    pick.save_pick(period, ranked[0][0])
    return ranked[0][0]


# ----------------------------------------------------------------------------------------------- the desk

def load_claude():
    spec = importlib.util.spec_from_file_location("cl", STRATS["claude"])
    cl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cl)
    return cl


def holdings(eng, scale, live, now):
    """Lines for the open trades, with live profit or loss for the user's account."""
    out = []
    for m in eng.mlist:
        for t in m.trades:
            price = live.get(m.code, (m.last, None))[0]
            q = eng._q(m)
            units = t.units * scale
            pl = t.side * (price - t.entry) * units * q
            stop = (f"stop {fmt_px(m.code, t.stop)} ({abs(price - t.stop) / price * 100:.2f}% away)"
                    if t.stop else "no stop")
            out.append((t, f"{'LONG (bought)' if t.side > 0 else 'SHORT (sold)'} {m.code} {amount(m.code, units)} "
                           f"(${abs(units * price * q):,.0f}), in at {fmt_px(m.code, t.entry)} "
                           f"{ny(t.entry_time):%a %H:%M} NY. Now {fmt_px(m.code, price)}: "
                           f"{'+' if pl >= 0 else '-'}${abs(pl):,.2f}. {stop}."))
    return out


def order_lines(eng, account):
    out = []
    for m in eng.mlist:
        for o in m.orders:
            px = m.last
            pct = o.size_pct if o.size_pct is not None else o.risk_pct / (abs(px - o.stop) / px)
            units = account * pct / 100 / (px * eng._q(m))
            stop = f", stop {fmt_px(m.code, o.stop)}" if o.stop else ", no stop"
            out.append(f"{'BUY' if o.side > 0 else 'SELL SHORT'} {m.code} {amount(m.code, units)} "
                       f"(about ${account * pct / 100:,.0f}){stop}")
    return out


def exposure(eng, scale, account):
    v = sum(abs(t.units * scale * m.last * eng._q(m)) for m in eng.mlist for t in m.trades)
    return f"{v / account:.1f}x your account" if v else ""


def desk_claude(eng, scale, account, live, now):
    cl = load_claude()
    lines, key = [], []
    held = holdings(eng, scale, live, now)
    rows = {r[0]: r for r in cl.TRADES}
    lines.append("RIGHT NOW")
    if not held:
        lines.append("  No trade open.")
    for t, text in held:
        row = rows.get(t.tag)
        lines.append("  " + text)
        if row:
            exit_ns = t.entry_ns + cl.length_of(row) * cl.MINUTE_NS
            lines.append(f"  -> CLOSE it at {when(pd.Timestamp(exit_ns), now)}, or earlier if the stop is hit.")
        key.append(f"hold {t.market} {t.id}")
    for o in order_lines(eng, account):
        lines.append(f"  -> {o} at the next 5-minute open (now).")
        key.append("order " + o)
    # schedule
    now_ns = int(pd.Timestamp(now).value)
    status, upcoming = {}, []
    for row in cl.TRADES:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        res = cl.past_results(eng.ctx, row, int(eng.t1) // cl.DAY_NS + 1)
        n = cl.SWITCH[settle]
        status[tag] = len(res) < n or sum(res[-n:]) > 0
    for d in range(now_ns // cl.DAY_NS - 1, now_ns // cl.DAY_NS + 14):
        if (d + 3) % 7 > 4:
            continue
        for row in cl.TRADES:
            tag, pair, side, clock, entry, exit_, w, sd, settle = row
            if not status[tag] or (settle and not cl.settlement_day(d)):
                continue
            t_in = cl.utc_of(d, cl.minute_of(entry), clock)
            if t_in > now_ns:
                upcoming.append((t_in, row))
    upcoming.sort(key=lambda x: x[0])
    lines.append("")
    lines.append("NEXT")
    if not upcoming:
        lines.append("  Nothing scheduled in the next two weeks (every trade is switched off).")
    for i, (t_in, row) in enumerate(upcoming[:3]):
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        size_pct = w * cl.SIZE * 10.0 / sd
        price = live[pair][0]
        q = 1.0 if pair == "USDJPY" else price
        lots = account * size_pct / 100 / 100000 / q
        stop_pct = cl.STOP_QUICK_PCT if cl.length_of(row) <= cl.QUICK_MINUTES else cl.STOP_SLOW_PCT
        stop_px = price * (1 - side * stop_pct / 100)
        t_out = t_in + cl.length_of(row) * cl.MINUTE_NS
        lines.append(f"  {'BUY' if side > 0 else 'SELL SHORT'} {pair} {lots:.2f} lots at "
                     f"{when(pd.Timestamp(t_in), now)}")
        lines.append(f"     stop {stop_pct}% from your entry (about {fmt_px(pair, stop_px)} at today's price); "
                     f"close at {ny(pd.Timestamp(t_out)):%H:%M} NY.")
        if i == 0:
            key.append(f"next {tag} {t_in}")
    off = [t for t, on in status.items() if not on]
    if off:
        lines.append(f"  Switched off for now (losing lately): {', '.join(off)}.")
    if any(lots_ok < 0.01 for lots_ok in [account * (r[6] * cl.SIZE * 10.0 / r[7]) / 100 / 100000 for r in cl.TRADES]):
        lines.append("  Under 0.01 lots: most brokers' smallest size is 0.01, so round up and expect bigger swings.")
    return lines, key, pd.Timestamp(upcoming[0][0]) if upcoming else None


def desk_daily(strategy, eng, scale, account, live, now, forming):
    lines, key = [], []
    held = holdings(eng, scale, live, now)
    lines.append("RIGHT NOW")
    if not held:
        lines.append("  Holding nothing (cash).")
    for t, text in held:
        lines.append("  " + text)
        key.append(f"hold {t.market} {t.id}")
    ex = exposure(eng, scale, account)
    if ex:
        lines.append(f"  Total position: {ex}.")
    # when the next decision and fill happen
    if strategy == "grok":
        close_ny = ny(now).normalize() + pd.Timedelta(hours=16)
        if ny(now) >= close_ny or ny(now).weekday() >= 5 or not forming:
            close_ny = None
        open_ny = ny(now).normalize() + pd.Timedelta(hours=9, minutes=30)
        while open_ny <= ny(now) or open_ny.weekday() >= 5:
            open_ny += pd.Timedelta(days=1)
        fill = f"at the open, {when(open_ny.tz_convert('UTC').tz_localize(None), now)}"
    else:
        c = ny(now).normalize() + pd.Timedelta(hours=17)
        if c <= ny(now):
            c += pd.Timedelta(days=1)
        close_ny = c if forming else None
        fill = "at the reopen after 17:00 New York"
    closing = [(t, m) for m in eng.mlist for t in m.trades if t._close_at is not None]
    orders = order_lines(eng, account)
    lines.append("")
    if forming and close_ny is not None:
        lines.append(f"IF TODAY CLOSES AT THIS PRICE (decided at {when(close_ny.tz_convert('UTC').tz_localize(None), now)})")
    else:
        lines.append("NEXT (decided at the last close)")
    if not closing and not orders:
        lines.append("  No change.")
    for t, m in closing:
        lines.append(f"  SELL / close the {m.code} position {fill}.")
        key.append(f"close {m.code}")
    for o in orders:
        lines.append(f"  {o} {fill}.")
        key.append("order " + o.split(" (")[0])
    lines += levels(strategy, eng, live, forming)
    return lines, key, close_ny.tz_convert("UTC").tz_localize(None) if close_ny is not None else None


def levels(strategy, eng, live, forming):
    """Price levels at today's close that change the decision."""
    out = ["", "LEVELS THAT CHANGE IT (at the close)"]
    if strategy == "grok":
        b = pd.read_csv(os.path.join(eng.data_dir, "QQQ_D1.csv"))["close"].to_numpy()
        closed = b[:-1] if forming else b
        p = live["QQQ"][0]
        for w in (50, 150, 200):
            line = closed[-(w - 1):].mean()          # closing above the mean of the last w-1 closes puts it above
            out.append(f"  {w}-day line {line:,.2f}: QQQ is {'ABOVE' if p > line else 'BELOW'} it "
                       f"({(p / line - 1) * 100:+.1f}%)")
        out.append(f"  Each line QQQ closes above = hold a third of the account; below = sell that third.")
        return out
    if strategy == "gemini":
        if not forming:
            return []
        for m in eng.mlist:
            d = pd.read_csv(os.path.join(eng.data_dir, f"{m.code}_D1.csv")).iloc[-1]
            hi, lo, p = d["high"], d["low"], live[m.code][0]
            rng = hi - lo
            if rng <= 0:
                continue
            ibs = (p - lo) / rng
            if m.code == "XAUUSD":
                txt = (f"buy if it closes above {fmt_px(m.code, lo + 0.8 * rng)}" if not m.trades else
                       f"sell if it closes below {fmt_px(m.code, lo + 0.5 * rng)} (or after 2 days)")
            else:
                txt = (f"buy if it closes below {fmt_px(m.code, lo + 0.2 * rng)}" if not m.trades else
                       f"sell if it closes above {fmt_px(m.code, lo + 0.5 * rng)} (or after 2 days)")
            out.append(f"  {m.code} now {fmt_px(m.code, p)} (today {fmt_px(m.code, lo)} - {fmt_px(m.code, hi)}): "
                       f"{txt}. Today's high and low can still move the line.")
        return out
    return []


def desk_chatgpt(eng, scale, account, live, now):
    cs = importlib.util.spec_from_file_location("cg", STRATS["chatgpt"])
    cg = importlib.util.module_from_spec(cs)
    cs.loader.exec_module(cg)
    lines, key = [], []
    held = holdings(eng, scale, live, now)
    lines.append("RIGHT NOW")
    if not held:
        lines.append("  No trade open.")
    for t, text in held:
        lines.append("  " + text)
        key.append(f"hold {t.market} {t.id}")
    for o in order_lines(eng, account):
        lines.append(f"  -> {o} at the next 5-minute open (now).")
        key.append("order " + o)
    lines.append("")
    lines.append("SESSIONS")
    nxt = []
    for market, zone, opening, _sp in cg.SESSIONS:
        local = pd.Timestamp(now).tz_localize("UTC").tz_convert(zone)
        o = local.normalize() + pd.Timedelta(minutes=opening)
        while o.weekday() >= 5 or o + pd.Timedelta(minutes=cg.EXIT_MINUTES) <= local:
            o = o.normalize() + pd.Timedelta(days=1, minutes=opening)
        r_end, e_end, x_end = (o + pd.Timedelta(minutes=k) for k in (cg.RANGE_MINUTES, cg.ENTRY_END, cg.EXIT_MINUTES))
        u = lambda t: t.tz_convert("UTC").tz_localize(None)  # noqa: E731
        st = eng.ctx.state.get(market)
        st = st if st and st.get("day") == o.date() else None
        name = (f"  {market} ({o:%H:%M} NY)" if zone == NY else
                f"  {market} ({o:%H:%M} {zone.split('/')[1]} = {o.tz_convert(NY):%H:%M} NY)")
        if local < o:
            lines.append(f"{name}: opens {when(u(o), now)}. Range until {r_end.tz_convert(NY):%H:%M} NY, "
                         f"entries until {e_end.tz_convert(NY):%H:%M} NY, out by {x_end.tz_convert(NY):%H:%M} NY.")
            nxt.append(u(o))
        elif local < r_end:
            lines.append(f"{name}: opening range forming, set {when(u(r_end), now)}. Then watch for a breakout.")
            nxt.append(u(r_end))
        elif st is None or not st.get("collected"):
            lines.append(f"{name}: no range data yet (prices may lag a few minutes).")
        elif not st.get("eligible"):
            lines.append(f"{name}: NO TRADE today - the first 30 minutes failed the filters "
                         "(too narrow, or no clear direction).")
            key.append(f"{market} skip")
        elif any(t.market == market for t in eng.ctx.positions()):
            lines.append(f"{name}: in the trade; close by {when(u(x_end), now)}.")
            nxt.append(u(x_end))
        elif st.get("attempted") or local >= e_end:
            lines.append(f"{name}: done for today (the breakout came the wrong way, or the window closed).")
            key.append(f"{market} done")
        else:
            hi, lo, _ = st["range"]
            up = st["direction"] > 0
            lines.append(f"{name}: WAITING. Range {fmt_px(market, lo)} - {fmt_px(market, hi)}. "
                         f"A 5-minute close {'ABOVE ' + fmt_px(market, hi) + ' = BUY' if up else 'BELOW ' + fmt_px(market, lo) + ' = SELL SHORT'}"
                         f" (stop at the other side); a close on the other side first = no trade. "
                         f"Window ends {when(u(e_end), now)}. Now {fmt_px(market, live[market][0])}.")
            key.append(f"{market} waiting")
            nxt.append(u(e_end))
    return lines, key, min(nxt) if nxt else None


def desk(strategy, account, period, picked, quiet_fetch=False):
    if strategy == "both":                       # Claude + Gemini in one account, each sized from the whole account
        out, keys, lives, nexts = [], [], {}, []
        for i, s in enumerate(("claude", "gemini")):
            lines, key, live, nxt = desk(s, account, period, False, quiet_fetch)
            lines = lines if i == 0 else lines[1:]
            lines[1 if i == 0 else 0] = f"=== {NAMES[s]} ==="
            out += lines + [""]
            keys.append(key)
            lives.update(live)
            nexts += [nxt] if nxt is not None else []
        out[0] += "  |  Claude + Gemini, one shared account (each sizes from the whole account)"
        return out, "|".join(keys), lives, min(nexts) if nexts else None
    now = now_utc()
    data, live, forming = prepare(strategy, quiet_fetch)
    days = 30 if strategy in ("claude", "chatgpt") else 400
    eng = quiet(signals.replay, STRATS[strategy], data, days)
    scale = account / eng._equity()
    head = [f"TRADE DESK  {ny(now):%a %d %b %H:%M} New York  |  ${account:,.0f} account",
            f"Strategy: {NAMES[strategy]}" + (f"  (best of the four over the last {period})" if picked else ""),
            "Live: " + "   ".join(f"{m} {fmt_px(m, p)} ({ny(t):%H:%M} NY)" for m, (p, t) in live.items()), ""]
    if strategy == "claude":
        body, key, nxt = desk_claude(eng, scale, account, live, now)
    elif strategy == "chatgpt":
        body, key, nxt = desk_chatgpt(eng, scale, account, live, now)
    else:
        body, key, nxt = desk_daily(strategy, eng, scale, account, live, now, forming)
    return head + body, "|".join(key), live, nxt


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("strategy", nargs="?", default="auto", choices=["auto", "both"] + sorted(STRATS))
    ap.add_argument("--account", type=float, default=10000.0, help="your account size in US dollars")
    ap.add_argument("--period", default="month", help="for auto: month (30 days) or year (since 1 January)")
    ap.add_argument("--watch", type=float, default=0, help="refresh every N minutes until stopped (Ctrl-C)")
    a = ap.parse_args()
    picked = a.strategy == "auto"
    strategy = best_strategy(a.period) if picked else a.strategy
    footer = []
    label = "30 days" if a.period == "month" else "year" if a.period == "year" else a.period + " days"
    lines, key, live, nxt = desk(strategy, a.account, label, picked)
    print("\n".join(lines + footer), flush=True)
    while a.watch > 0:
        time.sleep(a.watch * 60)
        try:
            lines2, key2, live, nxt = desk(strategy, a.account, label, picked, quiet_fetch=True)
        except SystemExit as e:
            print(f"{ny(now_utc()):%H:%M} NY  refresh failed: {e}", flush=True)
            continue
        if key2 != key:
            print("\n>>> UPDATE: the plan changed\n" + "\n".join(lines2), flush=True)
            key = key2
        else:
            soon = ""
            if nxt is not None:
                mins = (pd.Timestamp(nxt) - now_utc()).total_seconds() / 60
                if 0 <= mins <= max(15, 3 * a.watch):
                    soon = f"   GET READY: next action {when(nxt, now_utc())}"
            print(f"{ny(now_utc()):%H:%M} NY  " + "  ".join(f"{m} {fmt_px(m, p)}" for m, (p, _) in live.items())
                  + "  - no change" + soon, flush=True)


if __name__ == "__main__":
    main()
