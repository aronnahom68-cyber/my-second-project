#!/usr/bin/env python3
"""Run one strategy again with higher trading costs: the honest test of a small edge.

    python scripts/stress_costs.py engine/strategies/claude.py --data engine/data --from 2021-01-01 --to 2026-11-28
    python scripts/stress_costs.py my_strategy.py --data engine/data --times 1 2 3 4

For each multiplier it writes a copy of markets.csv with the spread, the commission and the financing multiplied,
links the price files next to it, runs judge.py and prints return a year, max drawdown and Calmar.
A strategy whose Calmar collapses at 2x costs has no edge you can trade at a normal broker.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
JUDGE = os.path.join(HERE, "..", "engine", "judge.py")
COLS = ["spread_fixed", "spread_pct", "commission_usd_per_lot", "financing_long_pct_per_day", "financing_short_pct_per_day"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strategy")
    ap.add_argument("--data", default=os.path.join(HERE, "..", "engine", "data"))
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to")
    ap.add_argument("--times", type=float, nargs="+", default=[1, 2, 4])
    a = ap.parse_args()
    data = os.path.abspath(a.data)
    costs = pd.read_csv(os.path.join(data, "markets.csv"))
    print(f"{'costs':>6} {'return/yr':>10} {'max DD':>8} {'Calmar':>7} {'trades':>7}")
    for k in a.times:
        with tempfile.TemporaryDirectory() as tmp:
            d = os.path.join(tmp, "data")
            os.makedirs(d)
            for f in os.listdir(data):
                if f != "markets.csv":
                    os.symlink(os.path.join(data, f), os.path.join(d, f))
            c = costs.copy()
            c[COLS] = c[COLS] * k
            c.to_csv(os.path.join(d, "markets.csv"), index=False)
            out = os.path.join(tmp, "res")
            cmd = [sys.executable, JUDGE, "run", os.path.abspath(a.strategy), "--data", d, "--out", out, "--no-log"]
            if a.start:
                cmd += ["--from", a.start]
            if a.to:
                cmd += ["--to", a.to]
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
            if r.returncode != 0:
                print(f"{k:>5}x  failed:\n{r.stderr[-800:]}")
                continue
            found = [os.path.join(r_, "summary.json") for r_, _, fs in os.walk(out) if "summary.json" in fs]
            with open(found[0]) as fh:
                o = json.load(fh)["overall"]
            print(f"{k:>5}x {o['cagr']:>+10.1%} {o['max_drawdown']:>8.1%} {o['calmar']:>7.2f} {o['trades']:>7}")


if __name__ == "__main__":
    main()
