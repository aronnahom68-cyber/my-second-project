#!/usr/bin/env python3
"""Find the SIZE_TIMES that gives a chosen max drawdown on the BUILD period: the contest's sizing method.

    python scripts/size_for_drawdown.py engine/strategies/gemini.py --data engine/data --to 2021-01-01 --target 0.20

The contest scaled Claude, Gemini and ChatGPT so each had a 34.0% build-period drawdown (the S&P 500's), which made
them comparable. Use the drawdown the user can actually live with instead, and expect the live drawdown to be
larger. Searched by bisection; drawdown rises with size, so a handful of runs is enough.
The strategy must have a top-level SIZE_TIMES that scales every size (see templates/strategy_template.py).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _runner import numeric_constants, run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strategy")
    ap.add_argument("--data", required=True)
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", required=True, help="end of the build period, e.g. 2021-01-01")
    ap.add_argument("--target", type=float, required=True, help="max drawdown wanted, e.g. 0.20 for 20%%")
    ap.add_argument("--max", type=float, default=10.0, help="largest SIZE_TIMES to try")
    ap.add_argument("--tol", type=float, default=0.005)
    a = ap.parse_args()
    if "SIZE_TIMES" not in numeric_constants(a.strategy):
        sys.exit("the strategy has no top-level SIZE_TIMES = <number>")

    def dd(k):
        o = run(a.strategy, a.data, a.start, a.to, {"SIZE_TIMES": k})
        print(f"  SIZE_TIMES {k:7.4f}: max DD {o['max_drawdown']:6.1%}  return/yr {o['cagr']:+7.1%}  "
              f"Calmar {o['calmar']:.2f}")
        return o

    lo, hi = 0.0, 1.0
    o = dd(hi)
    while o["max_drawdown"] < a.target and hi < a.max:
        lo, hi = hi, min(hi * 2, a.max)
        o = dd(hi)
    if o["max_drawdown"] < a.target:
        print(f"Even SIZE_TIMES {a.max} stays under {a.target:.0%} (the leverage cap may be binding).")
        return
    best = (hi, o)
    for _ in range(14):
        mid = (lo + hi) / 2
        o = dd(mid)
        if abs(o["max_drawdown"] - a.target) < abs(best[1]["max_drawdown"] - a.target):
            best = (mid, o)
        if abs(o["max_drawdown"] - a.target) <= a.tol:
            break
        lo, hi = (mid, hi) if o["max_drawdown"] < a.target else (lo, mid)
    k, o = best
    print(f"\nSIZE_TIMES = {k:.3f}  -> build max DD {o['max_drawdown']:.1%}, return/yr {o['cagr']:+.1%}, "
          f"Calmar {o['calmar']:.2f}")
    print("Set this in the strategy file, then run the unseen period ONCE. Live drawdowns are usually larger.")


if __name__ == "__main__":
    main()
