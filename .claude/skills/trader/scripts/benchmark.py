#!/usr/bin/env python3
"""Buy-and-hold benchmark over exactly the same dates as a judge run: the bar every strategy must clear.

    python scripts/benchmark.py results/unseen/grok --data engine/data --market QQQ
    python scripts/benchmark.py results/unseen/gemini --data engine/data --market US500

It buys the market at the first daily value of the run and holds it to the last, using the run's own daily
17:00-New-York timestamps (from equity_daily.csv). Price only: no dividends, no costs, no leverage - the same
convention as the contest's S&P 500 line. Prints both side by side.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd


def stats(eq, years):
    cagr = (eq[-1] / eq[0]) ** (1 / years) - 1 if years > 0 and eq[-1] > 0 else float("nan")
    peak = np.maximum.accumulate(eq)
    dd = float(((peak - eq) / peak).max())
    return cagr, dd, (cagr / dd if dd > 0 else float("inf"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", help="a folder with equity_daily.csv and summary.json")
    ap.add_argument("--data", required=True)
    ap.add_argument("--market", required=True)
    ap.add_argument("--tf", default="D1")
    a = ap.parse_args()

    eq = pd.read_csv(os.path.join(a.results, "equity_daily.csv"), parse_dates=["time_utc"])
    with open(os.path.join(a.results, "summary.json")) as fh:
        o = json.load(fh)["overall"]
    path = os.path.join(a.data, f"{a.market}_{a.tf}.csv")
    if not os.path.exists(path):
        sys.exit(f"no price file {path}")
    px = pd.read_csv(path, parse_dates=["time"]).set_index("time")["close"].sort_index()
    # Index each close by the moment its bar CLOSES (bar time = its open), so a daily mark never sees a later close.
    minutes = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}[a.tf]
    px.index = px.index + pd.Timedelta(minutes=minutes)
    px = px[~px.index.duplicated(keep="last")]
    marks = eq["time_utc"]
    known = px.reindex(px.index.union(marks)).ffill().loc[marks].to_numpy()
    if np.isnan(known[0]):
        sys.exit("the price file starts after the run: no buy-and-hold price on the first day")
    hold = 10_000.0 * known / known[0]
    years = o["years"]
    c, d, k = stats(hold, years)
    print(f"{'':24s} {'end value':>11s} {'return/yr':>10s} {'max DD':>7s} {'Calmar':>7s}")
    print(f"{'strategy':24s} {o['end_value']:>11,.0f} {o['cagr']:>+10.1%} {o['max_drawdown']:>7.1%} {o['calmar']:>7.2f}")
    print(f"{a.market + ' buy and hold':24s} {hold[-1]:>11,.0f} {c:>+10.1%} {d:>7.1%} {k:>7.2f}")
    print(f"\n{eq['time_utc'].iloc[0].date()} to {eq['time_utc'].iloc[-1].date()}, price only (no dividends, no costs).")


if __name__ == "__main__":
    main()
