#!/usr/bin/env python3
"""Parameter sensitivity: does the result survive small changes to the strategy's settings?

    python scripts/sensitivity.py engine/strategies/grok.py --data engine/data --to 2021-01-01
    python scripts/sensitivity.py my.py --data engine/data --to 2021-01-01 --params TREND_DAYS STOP_ATR --step 0.2

Each numeric top-level constant (or only those named with --params) is moved down and up by --step (default 20%,
whole numbers stay whole) one at a time, with everything else unchanged. SIZE_TIMES is left out unless named:
it scales size, which changes return and drawdown together but not the edge.

Run it on the BUILD period only. Read it like this: a real edge degrades gently on both sides; a result that
falls apart when one setting moves 20% was fitted to noise. Every run here is one more variant tried: say so.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _runner import numeric_constants, run  # noqa: E402

SKIP = {"SIZE_TIMES"}


def moved(value, factor):
    if isinstance(value, int):
        new = int(round(value * factor))
        if new == value:
            new = value + (1 if factor > 1 else -1)
        return max(new, 1) if value > 0 else new
    return round(value * factor, 10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strategy")
    ap.add_argument("--data", required=True)
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to")
    ap.add_argument("--params", nargs="+")
    ap.add_argument("--step", type=float, default=0.2)
    a = ap.parse_args()

    consts = numeric_constants(a.strategy)
    names = a.params or [n for n in consts if n not in SKIP]
    missing = [n for n in names if n not in consts]
    if missing:
        sys.exit(f"not numeric top-level constants: {missing}. Found: {sorted(consts)}")

    base = run(a.strategy, a.data, a.start, a.to)
    print(f"base: Calmar {base['calmar']:.2f}  return/yr {base['cagr']:+.1%}  max DD {base['max_drawdown']:.1%}  "
          f"trades {base['trades']}")
    print(f"{'parameter':22s} {'value':>10s} {'Calmar':>7s} {'return/yr':>10s} {'max DD':>7s} {'trades':>7s}")
    worst = 0.0
    for name in names:
        for f in (1 - a.step, 1 + a.step):
            v = moved(consts[name], f)
            try:
                o = run(a.strategy, a.data, a.start, a.to, {name: v})
            except Exception as e:  # a setting can make the strategy invalid; show it, keep going
                print(f"{name:22s} {v!r:>10} failed: {str(e).strip().splitlines()[-1][:60]}")
                continue
            change = (o["calmar"] - base["calmar"]) / abs(base["calmar"]) if base["calmar"] else 0.0
            worst = min(worst, change)
            print(f"{name:22s} {v!r:>10} {o['calmar']:>7.2f} {o['cagr']:>+10.1%} {o['max_drawdown']:>7.1%} "
                  f"{o['trades']:>7}")
    print(f"\nworst Calmar change: {worst:+.0%} of base. "
          + ("Fragile: one setting moved 20% loses over half the score." if worst < -0.5 else
             "Degrades gently." if worst > -0.25 else "Moderately sensitive."))


if __name__ == "__main__":
    main()
