"""Backtests of the four rule files on downloaded history, with costs, extra slippage and a cost multiplier.

Results are the backtester's (engine/judge.py): next-open fills, spread, commission and overnight financing from
markets.csv, plus the slippage set here (added to the spread, paid on every round trip)."""
import contextlib
import io
import os

import numpy as np
import pandas as pd

from . import data as D
from . import strategies as S

import judge  # noqa: E402
import signals as sig  # noqa: E402


def _costs(data, cost_x, slip_bp):
    p = os.path.join(data, "markets.csv")
    c = pd.read_csv(p)
    c["spread_fixed"] = c["spread_fixed"] * cost_x
    c["spread_pct"] = c["spread_pct"] * cost_x + 2 * slip_bp / 100.0      # spread_pct is in percent; 1 bp = 0.01%
    c["commission_usd_per_lot"] = c["commission_usd_per_lot"] * cost_x
    c.to_csv(p, index=False)


def prepare_history(slot, mode, start, cost_x=1.0, slip_bp=0.0):
    """Download the history the rules need from `start` (plus warm-up). Returns (data folder, notes)."""
    start = pd.Timestamp(start)
    now = D.now_utc()
    notes = []
    tag = f"bt-{slot}-{mode}"
    if slot == "s2":
        data = D.setup_dir(tag)
        D.write_daily("QQQ", os.path.join(data, "QQQ_D1.csv"), (start - pd.Timedelta(days=420)).strftime("%Y-%m-%d"))
    elif slot == "s3" and mode == "etf":
        over = {m: {"quote": "USD", "spread_fixed": 0.01, "spread_pct": 0.0, "commission_usd_per_lot": 0.0,
                    "financing_long_pct_per_day": 0.0, "financing_short_pct_per_day": 0.0}
                for m in S.ETF_ALIAS["s3"]}
        data = D.setup_dir(tag, over)
        for m, tk in S.ETF_ALIAS["s3"].items():
            D.write_daily(tk, os.path.join(data, f"{m}_D1.csv"), (start - pd.Timedelta(days=60)).strftime("%Y-%m-%d"))
        notes.append("ETF mode: no financing is charged (a cash or margin stock account), only a one-cent spread.")
    elif slot == "s4" and mode == "etf":
        over = {"US500": {"quote": "USD", "spread_fixed": 0.01, "spread_pct": 0.0, "commission_usd_per_lot": 0.0,
                          "financing_long_pct_per_day": 0.0, "financing_short_pct_per_day": 0.0}}
        data = D.setup_dir(tag, over)
        for m, tk in S.ETF_ALIAS["s4"].items():
            D.write_m5(tk, os.path.join(data, f"{m}_M5.csv"))
        D.write_fx_daily(data, (now - pd.Timedelta(days=120)).strftime("%Y-%m-%d"))
        notes.append("Yahoo keeps only about 60 days of 5-minute bars: the test covers at most the last 60 days.")
    else:
        if not D.have_node():
            raise RuntimeError("This test needs Node.js for Dukascopy prices (original markets / forex).")
        data = D.setup_dir(tag)
        days = int((now - start).days) + (800 if slot == "s1" else 120)
        markets = {"s1": ["EURUSD", "USDJPY"], "s3": ["US500", "JP225", "XAUUSD"], "s4": ["US500", "DE40"]}[slot]
        with contextlib.redirect_stdout(io.StringIO()):
            sig.fetch_dukascopy(markets, data, days=days, daily=(slot == "s3"))
        if slot == "s1":
            notes.append("The safety switch needs about two years before the start; those years are downloaded too.")
    _costs(data, cost_x, slip_bp)
    return data, notes


def run(slot, mode, start, end=None, cost_x=1.0, slip_bp=0.0, account=10000.0):
    data, notes = prepare_history(slot, mode, start, cost_x, slip_bp)
    path = os.path.join(S.STRAT_DIR, S.SLOTS[slot]["file"])
    with contextlib.redirect_stdout(io.StringIO()):
        eng = judge.Engine(path, data, start=pd.Timestamp(start).strftime("%Y-%m-%d"),
                           end=None if end is None else pd.Timestamp(end).strftime("%Y-%m-%d")).run()
    eq = pd.Series(np.asarray(eng.mark_eq, float), index=pd.to_datetime(np.asarray(eng.mark_t, "int64")))
    eq = eq[eq.index >= pd.Timestamp(start)]
    if eq.empty:
        raise RuntimeError("No results in this period (too little data, or the period is before the data starts).")
    eq = eq * account / eq.iloc[0]
    t_ns = np.asarray(eng.mark_t, "int64")
    eqa = np.asarray(eng.mark_eq, float)
    rows = []
    for tr in eng.closed:
        i = max(int(np.searchsorted(t_ns, tr.entry_ns, side="right")) - 1, 0)
        net = tr.gross - tr.commission - tr.financing
        rows.append({"market": S.ETF_ALIAS.get(slot, {}).get(tr.market, tr.market) if mode == "etf" else tr.market,
                     "side": "long" if tr.side > 0 else "short", "entry_time": tr.entry_time.tz_localize(None),
                     "exit_time": judge._ts(tr.exit_ns).tz_localize(None), "entry": tr.entry, "exit": tr.exit,
                     "reason": tr.reason, "tag": tr.tag, "result_pct": net / eqa[i] * 100,
                     "costs_pct": (tr.commission + tr.financing) / eqa[i] * 100})
    trades = pd.DataFrame(rows)
    return {"equity": eq, "trades": trades, "stats": stats(eq, trades), "by_year": by_year(eq),
            "conditions": conditions(eq), "notes": notes, "orders": len(rows), "by_market": by_market(trades)}


def max_dd(eq):
    return float((eq / eq.cummax() - 1).min()) if len(eq) else float("nan")


def stats(eq, trades):
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9)
    total = eq.iloc[-1] / eq.iloc[0] - 1
    cagr = (1 + total) ** (1 / years) - 1 if total > -1 else -1.0
    dd = max_dd(eq)
    r = trades["result_pct"] if len(trades) else pd.Series(dtype=float)
    wins, losses = r[r > 0], r[r <= 0]
    return {"Start": f"{eq.index[0]:%Y-%m-%d}", "End": f"{eq.index[-1]:%Y-%m-%d}",
            "End value": eq.iloc[-1], "Total return": total, "Return a year": cagr, "Max drawdown": dd,
            "Return / drawdown (Calmar)": cagr / -dd if dd < 0 else float("nan"), "Trades": int(len(r)),
            "Wins": int(len(wins)), "Losses": int(len(losses)),
            "Win rate": len(wins) / len(r) if len(r) else float("nan"),
            "Average gain": wins.mean() / 100 if len(wins) else float("nan"),
            "Average loss": losses.mean() / 100 if len(losses) else float("nan"),
            "Best trade": r.max() / 100 if len(r) else float("nan"),
            "Worst trade": r.min() / 100 if len(r) else float("nan")}


def by_year(eq):
    y = eq.resample("YE").last()
    first = pd.concat([pd.Series([eq.iloc[0]], index=[eq.index[0]]), y])
    out = (y / first.shift(1).iloc[1:].to_numpy() - 1)
    dd = eq.groupby(eq.index.year).apply(max_dd)
    return pd.DataFrame({"Return": out.to_numpy(), "Max drawdown": dd.to_numpy()[:len(out)]},
                        index=[d.year for d in y.index])


def by_market(trades):
    if trades.empty:
        return pd.DataFrame()
    g = trades.groupby("market")["result_pct"]
    return pd.DataFrame({"Trades": g.size(), "Win rate": g.apply(lambda x: (x > 0).mean()),
                         "Sum of trade results": g.sum() / 100, "Average trade": g.mean() / 100})


def conditions(eq):
    """The strategy's monthly results grouped by what the S&P 500 (SPY) did that month: up more than 2%, down more than
    2%, or in between."""
    spy = D._flat(D.yf.download("SPY", start=(eq.index[0] - pd.Timedelta(days=40)).strftime("%Y-%m-%d"),
                                interval="1d", progress=False, auto_adjust=True))["Close"]
    if spy.empty:
        return pd.DataFrame()
    spy.index = pd.DatetimeIndex(spy.index).tz_localize(None)
    sm = spy.resample("ME").last().pct_change()
    m = eq.resample("ME").last()
    m = m / pd.concat([pd.Series([eq.iloc[0]], index=[eq.index[0]]), m]).shift(1).iloc[1:].to_numpy() - 1
    df = pd.DataFrame({"strategy": m, "spy": sm.reindex(m.index)}).dropna()
    df["market"] = np.where(df["spy"] > 0.02, "S&P 500 up > 2%", np.where(df["spy"] < -0.02, "S&P 500 down > 2%",
                                                                            "S&P 500 flat (-2% to +2%)"))
    g = df.groupby("market")
    return pd.DataFrame({"Months": g.size(), "Strategy average month": g["strategy"].mean(),
                         "Strategy months up": g["strategy"].apply(lambda x: (x > 0).mean()),
                         "S&P 500 average month": g["spy"].mean()})
