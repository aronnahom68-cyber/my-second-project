#!/usr/bin/env python3
"""Write SYNTHETIC price files (random walks) so the judge and a strategy can be tested without real data.

    python scripts/make_synthetic.py QQQ D1 --start 2012-01-01 --end 2024-12-31 --out /tmp/synth

The results on these files mean NOTHING about any real market. Use them only to check that a strategy runs,
that `judge.py check` passes and that the orders look as intended. Never report them as performance.
Daily bars are stamped 17:00 New York (the judge's day). M5 bars run around the clock on weekdays.
"""
import argparse
import os
import shutil

import numpy as np
import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("market")
    ap.add_argument("tf", choices=["D1", "M5"])
    ap.add_argument("--start", default="2012-01-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--price", type=float, default=100.0)
    ap.add_argument("--vol", type=float, default=0.012, help="daily volatility")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    if a.tf == "D1":
        days = pd.bdate_range(a.start, a.end)
        t = (days - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")
        n, step_vol = len(t), a.vol
    else:
        t = pd.date_range(a.start, a.end, freq="5min", tz="UTC")
        t = t[t.weekday < 5]
        n, step_vol = len(t), a.vol / np.sqrt(288)
    r = rng.normal(0.0002 if a.tf == "D1" else 0.0, step_vol, n)
    close = a.price * np.exp(np.cumsum(r))
    open_ = np.concatenate([[a.price], close[:-1]]) * np.exp(rng.normal(0, step_vol * 0.2, n))
    wig = np.abs(rng.normal(0, step_vol * 0.6, n))
    high = np.maximum(open_, close) * np.exp(wig)
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, step_vol * 0.6, n)))
    df = pd.DataFrame({"time": t.tz_localize(None).strftime("%Y-%m-%d %H:%M:%S"), "open": open_, "high": high,
                       "low": low, "close": close, "volume": rng.integers(100, 1000, n)})
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.market}_{a.tf}.csv")
    df.to_csv(path, index=False)
    costs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine", "data", "markets.csv")
    if not os.path.exists(os.path.join(a.out, "markets.csv")):
        shutil.copy(costs, a.out)        # the judge reads the costs from the same folder
    print(f"SYNTHETIC {len(df)} bars -> {path}")


if __name__ == "__main__":
    main()
