#!/usr/bin/env python3
"""Download free DAILY prices and write them in the judge's format.

    pip install yfinance pandas
    python scripts/fetch_daily.py QQQ                 -> engine/data/QQQ_D1.csv
    python scripts/fetch_daily.py SPY --as US500      -> engine/data/US500_D1.csv
    python scripts/fetch_daily.py GC=F --as XAUUSD --start 2010-01-01

Format written (see references/judge-api.md):
    time,open,high,low,close,volume
    time = the moment the bar OPENS, in UTC. Like the contest's QQQ file, the bar of a trading day is stamped
    17:00 New York of the day before (21:00 or 22:00 UTC), so it lines up with the judge's 17:00 New York day.

Prices are plain prices (auto_adjust=False), without dividends, as in the contest.
Yahoo data is fine for daily strategies. Intraday (M5) strategies such as the ORB or the clock trades need
intraday bid data, e.g. from Dukascopy: see references/data.md.
Runs on your own computer: it needs internet access to Yahoo Finance.
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "engine", "data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker", help="Yahoo ticker, e.g. QQQ, SPY, ^GSPC, GC=F, EURUSD=X")
    ap.add_argument("--as", dest="name", help="market name in the judge (default: the ticker)")
    ap.add_argument("--start", default="2005-01-01")
    ap.add_argument("--end", default=None)
    a = ap.parse_args()
    try:
        import yfinance as yf
    except ImportError:
        sys.exit("pip install yfinance")

    df = yf.download(a.ticker, start=a.start, end=a.end, interval="1d", auto_adjust=False, progress=False)
    if df is None or df.empty:
        sys.exit(f"no data for {a.ticker}")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])

    # A trading day D is stamped 17:00 New York on the day before D.
    day = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    stamp = (day - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")
    out = df.copy()
    out.insert(0, "time", stamp.tz_localize(None).strftime("%Y-%m-%d %H:%M:%S"))
    name = (a.name or a.ticker).replace("^", "").replace("=", "")
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, f"{name}_D1.csv")
    out.to_csv(path, index=False)
    print(f"{len(out)} bars, {out.time.iloc[0]} .. {out.time.iloc[-1]} -> {os.path.relpath(path)}")


if __name__ == "__main__":
    main()
