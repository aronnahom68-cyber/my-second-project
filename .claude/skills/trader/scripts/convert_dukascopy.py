#!/usr/bin/env python3
"""Convert Dukascopy CSV downloads (from dukascopy-node) into the judge's price files, the way the contest did.

    npx dukascopy-node -i usdjpy -from 2024-01-01 -to 2026-12-10 -t m5 -f csv -dir raw
    python scripts/convert_dukascopy.py raw/usdjpy-m5-bid-2024-01-01-2026-12-10.csv --as USDJPY --data engine/data
    python scripts/convert_dukascopy.py raw/jpnidxjpy-m5-bid-....csv --as JP225 --daily --data engine/data

Input columns: timestamp (ms, UTC, bar open), open, high, low, close[, volume]. Bid prices (the default).
Output: <NAME>_M5.csv, and with --daily also <NAME>_D1.csv. Bars in the weekend gap (Friday 17:00 to Sunday 17:00
New York) are removed. A daily bar runs 17:00 New York to 17:00 New York and is stamped at its open (21:00 or
22:00 UTC), like the contest's files and most MetaTrader charts.
"""
import argparse
import os

import pandas as pd

NY = "America/New_York"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--as", dest="name", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--daily", action="store_true", help="also write the 17:00-New-York daily file")
    ap.add_argument("--no-m5", action="store_true", help="write only the daily file")
    a = ap.parse_args()

    df = pd.read_csv(a.csv)
    t = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.assign(time=t).drop(columns=["timestamp"]).set_index("time").sort_index()
    if "volume" not in df:
        df["volume"] = 0.0
    df = df[~df.index.duplicated(keep="last")]
    def sessions(index):
        """The 17:00-to-17:00 New York trading day of each bar, as the (naive) date it ENDS on. Computed on wall-clock
        time: on a clock-change day, adding 24 hours to an aware time would land on 01:00 instead of midnight."""
        wall = index.tz_convert(NY).tz_localize(None)
        return (wall - pd.Timedelta(hours=17)).normalize() + pd.Timedelta(days=1)

    session = sessions(df.index)
    df = df[session.weekday < 5]                              # drop sessions ending Saturday or Sunday
    session = sessions(df.index)
    os.makedirs(a.data, exist_ok=True)

    def write(frame, tf):
        out = frame[["open", "high", "low", "close", "volume"]].copy()
        out.insert(0, "time", frame.index.tz_convert("UTC").tz_localize(None).strftime("%Y-%m-%d %H:%M:%S"))
        path = os.path.join(a.data, f"{a.name}_{tf}.csv")
        out.to_csv(path, index=False)
        print(f"{len(out)} {tf} bars, {out.time.iloc[0]} .. {out.time.iloc[-1]} UTC -> {path}")

    if not a.no_m5:
        write(df, "M5")
    if a.daily or a.no_m5:
        g = df.groupby(session)
        d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                          "close": g["close"].last(), "volume": g["volume"].sum()})
        opens = (d.index - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(
            NY, ambiguous=True, nonexistent="shift_forward")
        d.index = opens
        write(d, "D1")


if __name__ == "__main__":
    main()
