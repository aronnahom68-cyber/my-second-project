#!/usr/bin/env python3
"""Download recent INTRADAY prices from Yahoo and write them in the judge's format.

    python scripts/fetch_intraday.py EURUSD=X --as EURUSD            -> engine/data/EURUSD_M5.csv
    python scripts/fetch_intraday.py ^GSPC --as US500 --data /tmp/live

Yahoo keeps 5-minute bars for about the last 60 days only, so this is for recent tests (e.g. "the last two
months"), never for multi-year backtests: use Dukascopy for those (references/data.md).
Caveats to state when reporting: Yahoo prices are mid/last prices, not the bid prices the judge assumes, and cash
indices (^GSPC, ^GDAXI) only have bars in exchange hours. Bars are stamped at their OPEN, in UTC.
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--as", dest="name")
    ap.add_argument("--interval", default="5m", choices=["1m", "5m", "15m", "30m", "60m"])
    ap.add_argument("--period", default="60d")
    ap.add_argument("--data", default=os.path.join(HERE, "..", "engine", "data"))
    a = ap.parse_args()
    try:
        import yfinance as yf
    except ImportError:
        sys.exit("pip install yfinance")
    df = yf.download(a.ticker, period=a.period, interval=a.interval, auto_adjust=False, progress=False,
                     prepost=False)
    if df is None or df.empty:
        sys.exit(f"no data for {a.ticker}")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna(subset=["open", "close"])
    idx = pd.DatetimeIndex(df.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df.index = idx
    df = df[df.index.weekday < 5]
    df = df[~df.index.duplicated(keep="last")].sort_index()
    tf = {"1m": "M1", "5m": "M5", "15m": "M15", "30m": "M30", "60m": "H1"}[a.interval]
    out = df.copy()
    out.insert(0, "time", df.index.tz_localize(None).strftime("%Y-%m-%d %H:%M:%S"))
    name = (a.name or a.ticker).replace("^", "").replace("=", "")
    os.makedirs(a.data, exist_ok=True)
    path = os.path.join(a.data, f"{name}_{tf}.csv")
    out.to_csv(path, index=False)
    print(f"{len(out)} bars, {out.time.iloc[0]} .. {out.time.iloc[-1]} UTC -> {path}")


if __name__ == "__main__":
    main()
