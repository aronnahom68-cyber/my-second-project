#!/usr/bin/env python3
"""What a strategy's rules say to do NEXT, scaled to your account. For paper trading. It places no orders.

    python scripts/signals.py grok    --account 5000 --fetch
    python scripts/signals.py gemini  --account 20000 --fetch
    python scripts/signals.py claude  --account 10000 --fetch       (needs Node for the Dukascopy download)
    python scripts/signals.py chatgpt

How it works: the strategy is replayed by the judge on the latest data, exactly as in a backtest. At the last
closed bar it reads (1) the trades the strategy holds, (2) the orders it sent for the next open, and turns sizes
(percent of the account) into units for YOUR account at the last price.
  grok, gemini   daily strategies: check after the 17:00 New York close; orders fill at the next open.
  claude         clock trades: shows which of its three trades the safety switch has ON, the next dates and times
                 (UTC and New York) and the size in lots for your account.
  chatgpt        decides live in the first 90 minutes after the open: it cannot be signalled ahead. Prints its rules.
--fetch refreshes the data first: Dukascopy 5-minute bid prices (needs Node.js), Yahoo for QQQ. Not financial advice.
"""
import argparse
import contextlib
import io
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "engine")
sys.path.insert(0, ENGINE)
import judge  # noqa: E402

STRATS = {k: os.path.join(ENGINE, "strategies", f"{k}.py") for k in ("grok", "gemini", "claude", "chatgpt")}
YAHOO_DAILY = {"QQQ": "QQQ", "US500": "^GSPC", "JP225": "^N225", "XAUUSD": "GC=F"}
NY = "America/New_York"


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stderr[-800:]}")
    return r.stdout


def fetch_daily(markets, data, start=None):
    """Yahoo daily files. start: first date to download (default 500 days ago); allow 200+ trading days of warm-up."""
    start = start or (pd.Timestamp.utcnow() - pd.Timedelta(days=500)).strftime("%Y-%m-%d")
    for m in markets:
        sh([sys.executable, os.path.join(HERE, "fetch_daily.py"), YAHOO_DAILY[m], "--as", m, "--start", start])
        src = os.path.join(ENGINE, "data", f"{m}_D1.csv")
        if os.path.abspath(data) != os.path.abspath(os.path.join(ENGINE, "data")):
            os.replace(src, os.path.join(data, f"{m}_D1.csv"))
    if "JP225" in markets:                                     # yen results need fx_daily.csv
        import yfinance as yf
        fx = {}
        for col, tk, inv in (("EUR", "EURUSD=X", False), ("JPY", "JPY=X", True)):
            s = yf.download(tk, start=start, interval="1d", auto_adjust=False, progress=False)["Close"]
            s = s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s
            fx[col] = 1 / s if inv else s
        d = pd.DataFrame(fx).dropna()
        d.index = pd.DatetimeIndex(d.index).strftime("%Y-%m-%d")
        d.index.name = "date"
        d.to_csv(os.path.join(data, "fx_daily.csv"))


DUKA = {"EURUSD": "eurusd", "USDJPY": "usdjpy", "US500": "usa500idxusd", "JP225": "jpnidxjpy", "XAUUSD": "xauusd",
        "DE40": "deuidxeur"}


def fetch_dukascopy(markets, data, days, daily):
    """Dukascopy 5-minute bid bars (the contest's source) via npx dukascopy-node; daily=True writes 17:00-NY D1 files."""
    raw = tempfile.mkdtemp()
    start = (pd.Timestamp.utcnow() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    end = (pd.Timestamp.utcnow() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    for name in markets:
        inst = DUKA[name]
        sh(["npx", "-y", "dukascopy-node", "-i", inst, "-from", start, "-to", end, "-t", "m5", "-f", "csv",
            "-dir", raw, "-r", "3", "-bs", "15", "-bp", "500"])
        f = [os.path.join(raw, x) for x in os.listdir(raw) if x.startswith(inst + "-") and x.endswith(".csv")][0]
        sh([sys.executable, os.path.join(HERE, "convert_dukascopy.py"), f, "--as", name, "--data", data]
           + (["--no-m5"] if daily else []))
    fx_from_m5(raw, data) if daily else fx_from_m5(data, data)


def fx_from_m5(raw_or_data, data):
    """fx_daily.csv (USD value of EUR and JPY at 17:00 New York). Downloads the two pairs if they are not there."""
    files = {}
    for name in ("EURUSD", "USDJPY"):
        p = os.path.join(data, f"{name}_M5.csv")
        if not os.path.exists(p):
            inst = DUKA[name]
            start = (pd.Timestamp.utcnow() - pd.Timedelta(days=200)).strftime("%Y-%m-%d")
            end = (pd.Timestamp.utcnow() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            tmp = tempfile.mkdtemp()
            sh(["npx", "-y", "dukascopy-node", "-i", inst, "-from", start, "-to", end, "-t", "m5", "-f", "csv",
                "-dir", tmp, "-r", "3", "-bs", "15", "-bp", "500"])
            f = [os.path.join(tmp, x) for x in os.listdir(tmp) if x.endswith(".csv")][0]
            sh([sys.executable, os.path.join(HERE, "convert_dukascopy.py"), f, "--as", name, "--data", tmp])
            p = os.path.join(tmp, f"{name}_M5.csv")
        files[name] = p
    out = {}
    for col, name, inv in (("EUR", "EURUSD", False), ("JPY", "USDJPY", True)):
        x = pd.read_csv(files[name], parse_dates=["time"]).set_index("time")["close"]
        x.index = (x.index + pd.Timedelta(minutes=5)).tz_localize("UTC").tz_convert(NY)
        days = pd.date_range(x.index[0].normalize(), x.index[-1].normalize(), freq="D")
        marks = days + pd.Timedelta(hours=17)
        v = x.reindex(x.index.union(marks)).ffill().loc[marks]
        v.index = days.strftime("%Y-%m-%d")
        out[col] = 1 / v if inv else v
    d = pd.DataFrame(out).dropna()
    d.index.name = "date"
    d.to_csv(os.path.join(data, "fx_daily.csv"))


def have_node():
    try:
        return subprocess.run(["npx", "--version"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def replay(path, data, days_back):
    """Run the judge to the last bar; return the engine (its account opened days_back before the end)."""
    probe = judge.Engine(path, data)
    last = max(int(f.t_close[-1]) for f in probe.feed_list)
    start = judge._ts(last - days_back * judge.DAY_NS).strftime("%Y-%m-%d")
    eng = judge.Engine(path, data, start=start)
    with contextlib.redirect_stdout(io.StringIO()):
        eng.run()
    return eng


def usd_value_of_units(eng, m, units, price):
    """US-dollar value of a position: units x price x (USD per unit of the quote currency)."""
    return units * price * eng._q(m)


def daily_plan(name, eng, account):
    last = judge._ts(eng.t1)
    print(f"{name}: data up to the bar that closed {last.tz_convert(NY):%a %d %b %Y %H:%M} New York\n")
    eq = eng._equity()
    held = [t for m in eng.mlist for t in m.trades]
    print("HOLD NOW (as the strategy would, after its orders at the last close):")
    if not held:
        print("  nothing")
    for t in held:
        m = eng.mk[t.market]
        pct = abs(usd_value_of_units(eng, m, t.units, m.last)) / eq * 100
        action = "  -> CLOSE at the next open" if t._close_at is not None else ""
        stop = f", stop {t.stop:,.2f}" if t.stop else ""
        print(f"  {t.market} {'long' if t.side > 0 else 'short'}: {pct:.0f}% of the account = about "
              f"${account * pct / 100:,.0f} of {t.market}{stop}, since {t.entry_time.tz_convert(NY):%d %b}{action}")
    print("\nNEW ORDERS for the next open:")
    orders = [o for m in eng.mlist for o in m.orders]
    if not orders:
        print("  none")
    for o in orders:
        m = eng.mk[o.market]
        px = m.last
        if o.size_pct is not None:
            pct = o.size_pct
        else:
            pct = o.risk_pct / (abs(px - o.stop) / px)        # risk % -> value % (sized at the last close)
        units = account * pct / 100 / (px * eng._q(m))
        stop = f", stop loss {o.stop:,.2f}" if o.stop else ", no stop loss"
        print(f"  {'BUY' if o.side > 0 else 'SELL SHORT'} {o.market}: {pct:.0f}% of the account = about "
              f"${account * pct / 100:,.0f} (~{units:,.2f} units at {px:,.2f}){stop}  [{o.tag}]")
    lev = sum(abs(usd_value_of_units(eng, eng.mk[t.market], t.units, eng.mk[t.market].last)) for t in held) / eq
    print(f"\nExposure now: {lev:.1f}x the account. Sizes use the contest's SIZE_TIMES; lower it to trade smaller.")


def claude_plan(eng, account):
    import importlib.util
    spec = importlib.util.spec_from_file_location("cl", STRATS["claude"])
    cl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cl)
    now_ns = int(eng.t1)
    print(f"claude: data up to {judge._ts(now_ns):%a %d %b %Y %H:%M} UTC\n")
    print("SAFETY SWITCH (sum of the last paper results after costs; ON only while above zero):")
    status = {}
    for row in cl.TRADES:
        tag, pair, side, clock, entry, exit_, w, sd, settle = row
        day = now_ns // cl.DAY_NS
        res = cl.past_results(eng.ctx, row, day + 1)
        n = cl.SWITCH[settle]
        on = len(res) < n or sum(res[-n:]) > 0
        status[tag] = on
        size_pct = w * cl.SIZE * 10.0 / sd
        notional = account * size_pct / 100
        lots = notional / 100000 / (1.0 if pair == "USDJPY" else float(eng.mk[pair].last))
        print(f"  {tag:10s} {pair} {'buy' if side > 0 else 'short'} {entry[0]:02d}:{entry[1]:02d}-{exit_[0]:02d}:"
              f"{exit_[1]:02d} {clock}: {'ON ' if on else 'OFF'} (last {min(n, len(res))} signals sum "
              f"{sum(res[-n:]):+.0f} bp) | size ~${notional:,.0f} = {lots:.2f} lots = {size_pct / 100:.1f}x the account | stop "
              f"{cl.STOP_QUICK_PCT if cl.length_of(row) <= cl.QUICK_MINUTES else cl.STOP_SLOW_PCT}%")
    print("\nNEXT 10 WEEKDAYS (local date of the trade's own city; times in UTC and New York):")
    today = now_ns // cl.DAY_NS
    shown = 0
    d = today
    while shown < 10:
        d += 1
        if (d + 3) % 7 > 4:
            continue
        shown += 1
        items = []
        for row in cl.TRADES:
            tag, pair, side, clock, entry, *_rest, settle = row
            if not status[tag] or (settle and not cl.settlement_day(d)):
                continue
            t = pd.Timestamp(cl.utc_of(d, cl.minute_of(entry), clock), tz="UTC")
            items.append(f"{tag} {t:%H:%M} UTC = {t.tz_convert(NY):%a %H:%M} New York")
        date = pd.Timestamp(int(d) * cl.DAY_NS)
        print(f"  {date:%a %d %b}: {', '.join(items) if items else 'no trade'}")
    print("\nEach trade: enter at the time, stop as above, exit at its end time. Needs a low-cost broker "
          "(at 2x the contest's costs the 2026 result fell to about +1%/yr).")


CHATGPT = """chatgpt: opening range breakout - it decides LIVE, so there is no signal ahead of time.
  Markets: S&P 500 from 9:30 New York, DAX from 9:00 Frankfurt, 5-minute chart. One try a day each.
  1. Mark the high and low of the first 30 minutes (six 5-minute bars).
  2. Trade only if: the 30 minutes moved at least half their range from open to close; the range (as % of price) is
     at least the median of the last 20 days' ranges; and the range is at least 20 spreads.
  3. Enter on the first 5-minute CLOSE outside the range, within 90 minutes of the open, only in the direction of
     the first 30 minutes. Stop loss: the other side of the range. Exit 2.5 hours after the open.
  4. Size: risk 2.5% x SIZE_TIMES (2.03) = ~5% of the account per trade at the contest size. Lower it.
  Record: last in the contest (Calmar 0.34); +3.0% in 2026 to 9 Dec, and a loss at 2x costs."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strategy", choices=sorted(STRATS))
    ap.add_argument("--account", type=float, default=10000.0, help="your account size in US dollars")
    ap.add_argument("--data", default=None, help="folder with price files (default: a cache folder)")
    ap.add_argument("--fetch", action="store_true", help="download fresh data first")
    a = ap.parse_args()
    if a.strategy == "chatgpt":
        print(CHATGPT)
        return
    data = a.data or os.path.join(os.path.expanduser("~"), ".cache", "trader-signals", a.strategy)
    os.makedirs(data, exist_ok=True)
    costs = os.path.join(ENGINE, "data", "markets.csv")
    if not os.path.exists(os.path.join(data, "markets.csv")):
        import shutil
        shutil.copy(costs, data)
    if a.fetch:
        if a.strategy == "grok":
            fetch_daily(["QQQ"], data)
        elif a.strategy == "gemini":
            if have_node():
                fetch_dukascopy(["US500", "JP225", "XAUUSD"], data, days=120, daily=True)
            else:
                print("(Node.js not found: using Yahoo daily data. Yahoo's Nikkei can lag a day: check the date.)")
                fetch_daily(["US500", "JP225", "XAUUSD"], data)
        else:
            if not have_node():
                sys.exit("Claude's signals need 5-minute data from Dukascopy: install Node.js (https://nodejs.org).")
            fetch_dukascopy(["EURUSD", "USDJPY"], data, days=800, daily=False)   # safety switch: ~2 years of signals
    try:
        eng = replay(STRATS[a.strategy], data, 30 if a.strategy == "claude" else 400)
    except FileNotFoundError as e:
        sys.exit(f"{e}\nRun again with --fetch to download the data.")
    if a.strategy == "claude":
        claude_plan(eng, a.account)
    else:
        daily_plan(a.strategy, eng, a.account)
    print("\nPaper-trade first. This is what the rules say, not advice; nothing was ordered.")


if __name__ == "__main__":
    main()
