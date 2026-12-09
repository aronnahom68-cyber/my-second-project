#!/usr/bin/env python3
"""Rank all four contest strategies over a recent period, pick the best, and show its next steps for your account.

    python scripts/pick.py --period month --account 200 --fetch     # last 30 days
    python scripts/pick.py --period year  --account 5000 --fetch    # 1 January to today
    python scripts/pick.py --period 90    --account 1000            # last 90 days (cached data)

1. Downloads fresh data (--fetch): Dukascopy 5-minute bid prices for EURUSD, USDJPY, US500, DE40, JP225 and gold
   (Node.js needed, about 2-3 minutes) and QQQ daily from Yahoo.
2. Runs every strategy in the judge on that data, each with a new $10,000 account at the period start, contest
   sizes and costs. Ranks them by Calmar (yearly return / max drawdown); a strategy that lost money ranks below
   every one that made money. Shows the S&P 500 held over the same days.
3. Prints recent news headlines for the markets traded, as context only: the pick is made by the numbers.
4. Prints the winner's next steps sized to --account (scripts/signals.py). Places no orders. Not financial advice.

A short period's winner is often the luckiest, not the best: the output says how the pick compares with the
contest's six-year record.
"""
import argparse
import concurrent.futures as cf
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import signals  # noqa: E402
from _runner import run  # noqa: E402

ORDER = ["claude", "grok", "gemini", "chatgpt"]
NAMES = {"claude": "Claude - forex clock trades", "grok": "Grok - Nasdaq above three averages",
         "gemini": "Gemini - buy dips (S&P 500, Nikkei), buy strength (gold)",
         "chatgpt": "ChatGPT - opening range breakout (S&P 500, DAX)"}
LONG_RUN = {"claude": "1st (Calmar 1.53)", "grok": "2nd (0.92)", "gemini": "3rd (0.79)", "chatgpt": "last (0.34)"}
NEWS = {"S&P 500": "^GSPC", "Nasdaq 100 (QQQ)": "QQQ", "Nikkei 225": "^N225", "Gold": "GC=F",
        "EUR/USD": "EURUSD=X", "USD/JPY": "JPY=X", "DAX": "^GDAXI"}


def period_start(p, today):
    if p == "month":
        return today - pd.Timedelta(days=30)
    if p == "year":
        return pd.Timestamp(year=today.year, month=1, day=1)
    if p.isdigit():
        return today - pd.Timedelta(days=int(p))
    return pd.Timestamp(p)


def fetch_all(data, start):
    """All price files for the four strategies into one folder."""
    if not signals.have_node():
        sys.exit("Fresh data needs Node.js (for the Dukascopy download): https://nodejs.org")
    raw = tempfile.mkdtemp()
    now = pd.Timestamp.utcnow().tz_localize(None)
    end = (now + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    idx_from = (min(start, now - pd.Timedelta(days=60)) - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
    # Warm-up before the period start: Claude's safety switch sums its last 500 weekday / 140 settlement-day signals
    # (about two years); Grok needs 200 daily bars.
    fx_from = (min(start, now - pd.Timedelta(days=30)) - pd.Timedelta(days=800)).strftime("%Y-%m-%d")
    jobs = [("eurusd", "EURUSD", fx_from, []), ("usdjpy", "USDJPY", fx_from, []),
            ("usa500idxusd", "US500", idx_from, ["--daily"]), ("deuidxeur", "DE40", idx_from, []),
            ("jpnidxjpy", "JP225", idx_from, ["--no-m5"]), ("xauusd", "XAUUSD", idx_from, ["--no-m5"])]

    def one(job):
        inst, name, frm, extra = job
        d = os.path.join(raw, inst)
        os.makedirs(d)
        signals.sh(["npx", "-y", "dukascopy-node", "-i", inst, "-from", frm, "-to", end, "-t", "m5", "-f", "csv",
                    "-dir", d, "-r", "3", "-bs", "15", "-bp", "500"])
        f = [os.path.join(d, x) for x in os.listdir(d) if x.endswith(".csv")][0]
        signals.sh([sys.executable, os.path.join(HERE, "convert_dukascopy.py"), f, "--as", name, "--data", data]
                   + extra)
        return name

    print("Downloading prices (Dukascopy 5-minute bid, Yahoo for QQQ)...", flush=True)
    with cf.ThreadPoolExecutor(3) as ex:
        list(ex.map(one, jobs))
    signals.fx_from_m5(data, data)
    signals.fetch_daily(["QQQ"], data, start=(start - pd.Timedelta(days=420)).strftime("%Y-%m-%d"))
    shutil.rmtree(raw, ignore_errors=True)


def headlines(n=2):
    out = []
    for name, tk in NEWS.items():
        url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={tk}&region=US&lang=en-US"
        try:
            r = subprocess.run(["curl", "-s", "-m", "10", "-A", "Mozilla/5.0", url], capture_output=True, text=True)
            items = ET.fromstring(r.stdout).findall("./channel/item")[:n]
            for it in items:
                date = pd.Timestamp(it.findtext("pubDate")).strftime("%d %b")
                out.append(f"  {name:17s} {date}  {it.findtext('title').strip()}")
        except Exception:
            out.append(f"  {name:17s} (no headlines available)")
    return out


def rank(data, s):
    """Backtest all four from date s on the files in data -> (ranked [(name, overall)], [(name, overall, error)])."""
    def one(name):
        try:
            return name, run(signals.STRATS[name], data, start=s), None
        except Exception as e:  # missing data or a failed run: report it, rank the rest
            return name, None, str(e).strip().splitlines()[-1][:120]

    with cf.ThreadPoolExecutor(4) as ex:
        results = list(ex.map(one, ORDER))
    ok = [(n, o) for n, o, _ in results if o]
    if not ok:
        sys.exit("No strategy could run: " + "; ".join(f"{n}: {e}" for n, _, e in results)
                 + "\nRun again with --fetch.")
    ranked = sorted(ok, key=lambda x: (x[1]["cagr"] > 0, x[1]["calmar"] if x[1]["cagr"] > 0 else x[1]["cagr"]),
                    reverse=True)
    return ranked, results


PICKS = os.path.join(os.path.expanduser("~"), ".cache", "trader-signals", "picks.json")


def save_pick(period, best):
    """Remember today's pick, so scripts/live.py can reuse it without re-running the ranking."""
    import json
    try:
        d = json.load(open(PICKS))
    except Exception:
        d = {}
    d[period] = {"date": pd.Timestamp.utcnow().strftime("%Y-%m-%d"), "best": best}
    os.makedirs(os.path.dirname(PICKS), exist_ok=True)
    json.dump(d, open(PICKS, "w"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", default="month", help="month (last 30 days), year (since 1 Jan), N days, or a date")
    ap.add_argument("--account", type=float, default=10000.0)
    ap.add_argument("--data", default=os.path.join(os.path.expanduser("~"), ".cache", "trader-signals", "all"))
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--no-news", action="store_true")
    a = ap.parse_args()

    today = pd.Timestamp.utcnow().tz_localize(None).normalize()
    start = period_start(a.period, today)
    os.makedirs(a.data, exist_ok=True)
    if not os.path.exists(os.path.join(a.data, "markets.csv")):
        shutil.copy(os.path.join(signals.ENGINE, "data", "markets.csv"), a.data)
    if a.fetch:
        fetch_all(a.data, start)
    s = start.strftime("%Y-%m-%d")
    warm = []                                    # enough history before the start, or the results are not the rules
    def first(f):
        p = os.path.join(a.data, f)
        return pd.Timestamp(pd.read_csv(p, nrows=1)["time"].iloc[0]) if os.path.exists(p) else None
    q, fx = first("QQQ_D1.csv"), first("EURUSD_M5.csv")
    if q is not None and q > start - pd.Timedelta(days=300):
        warm.append("grok (needs 200 trading days before the start)")
    if fx is not None and fx > start - pd.Timedelta(days=760):
        warm.append("claude (its safety switch needs about two years of history)")
    if warm:
        print("WARNING: too little history for " + "; ".join(warm) + ". Run again with --fetch.")

    ranked, results = rank(a.data, s)
    save_pick(a.period, ranked[0][0])

    print(f"\nRANKING  {s} to today  ($10,000 each, contest sizes and costs; best = highest Calmar)\n")
    print(f"  {'':3s}{'strategy':56s} {'end value':>10s} {'return':>8s} {'max DD':>7s} {'Calmar':>7s} {'trades':>6s}")
    for i, (n, o) in enumerate(ranked, 1):
        print(f"  {i}. {NAMES[n]:56s} {o['end_value']:>10,.0f} {o['total_return']:>+8.1%} {o['max_drawdown']:>7.1%} "
              f"{o['calmar']:>7.2f} {o['trades']:>6}")
    for n, _, e in results:
        if e:
            print(f"  -  {NAMES[n]:56s} could not run: {e}")
    us = os.path.join(a.data, "US500_D1.csv")
    if os.path.exists(us):
        px = pd.read_csv(us, parse_dates=["time"]).set_index("time")["close"]
        px = px[px.index >= start - pd.Timedelta(days=1)]
        if len(px) > 1:
            print(f"  -  {'S&P 500 bought and held (price only)':56s} {10000 * px.iloc[-1] / px.iloc[0]:>10,.0f} "
                  f"{px.iloc[-1] / px.iloc[0] - 1:>+8.1%}")

    best, bo = ranked[0]
    print(f"\nPICK: {NAMES[best]}")
    if bo["cagr"] <= 0:
        print("  No strategy made money in this period. The rules say: stand aside, or paper-trade only.")
    if bo["trades"] < 10:
        print(f"  Only {bo['trades']} trades: too few to tell skill from luck.")
    print(f"  Six-year contest record (2021-2026): {LONG_RUN[best]}. One period's winner is often just the luckiest;"
          + (" compare with --period year before trusting it." if a.period != "year" else
             " one year is still a short sample."))

    if not a.no_news:
        print("\nNEWS (Yahoo Finance headlines, context only - the pick above is by the numbers):")
        print("\n".join(headlines()))

    print(f"\nNEXT STEPS for {best}, sized to ${a.account:,.0f}:\n")
    if best == "chatgpt":
        print(signals.CHATGPT)
    else:
        eng = signals.replay(signals.STRATS[best], a.data, 30 if best == "claude" else 400)
        (signals.claude_plan(eng, a.account) if best == "claude" else signals.daily_plan(best, eng, a.account))
    print("\nPaper-trade first. This is what the rules say, not financial advice; nothing was ordered.")


if __name__ == "__main__":
    main()
