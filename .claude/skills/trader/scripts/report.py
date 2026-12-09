#!/usr/bin/env python3
"""The full scorecard of one judge run: the numbers of the contest's RESULTS.md, from a results folder.

    python scripts/report.py results/grok/       (judge.py run --out results writes results/<strategy file name>/)
    python scripts/report.py results/grok/ --json     (machine-readable)

Definitions (the same as the contest):
  Calmar      = yearly return (compounded) / max drawdown
  Sharpe      = mean monthly return / std of monthly returns * sqrt(12), risk-free rate 0
  Sortino     = mean monthly return / downside deviation of monthly returns * sqrt(12)
  Volatility  = std of monthly returns * sqrt(12)
  Win rate    = share of closed trades with a net gain after costs
The spread is inside the fill prices, so it is not in commission_and_financing_usd.
Max drawdown and "time below an earlier high" use the daily account values (17:00 New York).
"""
import argparse
import json
import math
import os
import sys

import numpy as np
import pandas as pd


def streaks(signs):
    best_w = best_l = cur = 0
    last = 0
    for s in signs:
        cur = cur + 1 if s == last and s != 0 else (1 if s != 0 else 0)
        last = s
        if s > 0:
            best_w = max(best_w, cur)
        elif s < 0:
            best_l = max(best_l, cur)
    return best_w, best_l


def scorecard(folder):
    eq = pd.read_csv(os.path.join(folder, "equity_daily.csv"), parse_dates=["time_utc"]).set_index("time_utc")["account_value"]
    tr = pd.read_csv(os.path.join(folder, "trades.csv"))
    with open(os.path.join(folder, "summary.json")) as fh:
        summ = json.load(fh)
    o = summ["overall"]

    monthly = eq.resample("ME").last().dropna()
    mret = monthly.pct_change().dropna()
    if len(monthly):
        first = monthly.iloc[0] / eq.iloc[0] - 1.0
        mret = pd.concat([pd.Series([first], index=[monthly.index[0]]), mret])
    sd = mret.std(ddof=1) if len(mret) > 1 else float("nan")
    down = np.sqrt(np.mean(np.minimum(mret.values, 0.0) ** 2)) if len(mret) else float("nan")
    sharpe = mret.mean() / sd * math.sqrt(12) if sd and sd > 0 else float("nan")
    sortino = mret.mean() / down * math.sqrt(12) if down and down > 0 else float("nan")
    yearly = eq.resample("YE").last()
    yret = yearly.pct_change()
    if len(yearly):
        yret.iloc[0] = yearly.iloc[0] / eq.iloc[0] - 1.0

    peak = eq.cummax()
    under = eq < peak
    longest, run_start = 0, None
    for t, u in under.items():
        if u and run_start is None:
            run_start = t
        if not u and run_start is not None:
            longest = max(longest, (t - run_start).days)
            run_start = None
    if run_start is not None:
        longest = max(longest, (eq.index[-1] - run_start).days)
    dd = (peak - eq) / peak
    trough = dd.idxmax()
    dd_peak = eq[:trough].idxmax()

    closed = tr[tr["exit_time_utc"].notna() & (tr["exit_time_utc"].astype(str) != "")].copy()
    closed = closed.sort_values("exit_time_utc")
    signs = np.sign(closed["net_result_usd"].values)
    w, l = streaks(signs)
    costs = float(tr["commission_usd"].sum() + tr["financing_usd"].sum())

    return {
        "strategy": summ["strategy"], "from": str(eq.index[0].date()), "to": str(eq.index[-1].date()),
        "start_value": float(eq.iloc[0]) if summ.get("late_start") else 10000.0,
        "end_value": o["end_value"], "return_a_year": o["cagr"], "max_drawdown": o["max_drawdown"],
        "max_drawdown_from_to": f"{dd_peak.date()} to {trough.date()}", "calmar": o["calmar"],
        "sharpe": sharpe, "sortino": sortino, "volatility_a_year": sd * math.sqrt(12) if sd == sd else float("nan"),
        "months_with_gain": float((mret > 0).mean()) if len(mret) else float("nan"),
        "best_month": float(mret.max()), "worst_month": float(mret.min()),
        "best_year": f"{yret.max():+.1%} ({yret.idxmax().year})", "worst_year": f"{yret.min():+.1%} ({yret.idxmin().year})",
        "longest_days_below_high": int(longest), "trades": int(o["trades"]), "trades_a_year": o["trades_per_year"],
        "win_rate": float((closed["net_result_usd"] > 0).mean()) if len(closed) else float("nan"),
        "longest_winning_streak": int(w), "longest_losing_streak": int(l),
        "commission_and_financing_usd": costs, "orders_cut_by_leverage_cap": summ.get("orders_cut_by_leverage_cap"),
        "account_dead": summ.get("account_dead"), "ranked_10_trades_a_year": o.get("ranked"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(os.path.join(a.folder, "summary.json")):
        sys.exit(f"no summary.json in {a.folder}: run judge.py run ... --out {a.folder} first")
    s = scorecard(a.folder)
    if a.json:
        print(json.dumps(s, indent=1, default=float))
        return
    pct = {"return_a_year", "max_drawdown", "volatility_a_year", "months_with_gain", "best_month", "worst_month",
           "win_rate"}
    for k, v in s.items():
        if k in pct and isinstance(v, float) and v == v:
            v = f"{v:+.1%}" if k in ("return_a_year", "best_month", "worst_month") else f"{v:.1%}"
        elif isinstance(v, float):
            v = f"{v:,.2f}"
        print(f"{k.replace('_', ' '):32s} {v}")


if __name__ == "__main__":
    main()
