"""Market data for the app: live quotes and charts (Yahoo Finance), and price files in the backtester's format.

Price files: one CSV per market and timeframe, <MARKET>_<TF>.csv with columns time,open,high,low,close,volume,
where time is the bar's OPEN in UTC (naive). A daily bar is stamped 17:00 New York the evening before its trading
day, so it "closes" at 17:00 New York on the day (the convention of the backtester and the contest's data).
"""
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import yfinance as yf

NY = "America/New_York"
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(APP)
SKILL = os.path.join(REPO, ".claude", "skills", "trader")
ENGINE = os.path.join(SKILL, "engine")
SCRIPTS = os.path.join(SKILL, "scripts")
CACHE = os.path.join(APP, "cache")
for p in (ENGINE, SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)


def now_utc():
    return pd.Timestamp.utcnow().tz_localize(None)


def _flat(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    return df


# ------------------------------------------------------------------------------------------------ live viewing

def quote(ticker):
    """Last price, its time (UTC), previous close, day high/low/open for one Yahoo ticker. None if no data."""
    m1 = _flat(yf.download(ticker, period="5d", interval="1m", progress=False, auto_adjust=False, prepost=False))
    d1 = _flat(yf.download(ticker, period="10d", interval="1d", progress=False, auto_adjust=False))
    if m1.empty or d1.empty:
        return None
    idx = pd.DatetimeIndex(m1.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    last_t = idx[-1]
    day = last_t.tz_convert(NY).date() if not ticker.endswith("=X") else last_t.date()
    today = m1[(idx.tz_convert(NY).date if not ticker.endswith("=X") else idx.date) == day]
    d1i = pd.DatetimeIndex(d1.index).date
    prev = d1["Close"][d1i < day]
    return {"ticker": ticker, "price": float(m1["Close"].iloc[-1]), "time": last_t.tz_localize(None),
            "prev_close": float(prev.iloc[-1]) if len(prev) else np.nan,
            "open": float(today["Open"].iloc[0]), "high": float(today["High"].max()),
            "low": float(today["Low"].min()), "volume": float(today["Volume"].sum())}


def quotes(tickers):
    rows = []
    for t in tickers:
        try:
            q = quote(t)
        except Exception:
            q = None
        if q:
            q["change_pct"] = (q["price"] / q["prev_close"] - 1) * 100 if q["prev_close"] == q["prev_close"] else np.nan
            rows.append(q)
    return pd.DataFrame(rows)


def _session(ticker, idx):
    """The trading-day label of each UTC time: New York date for stocks, UTC date for forex (=X)."""
    return idx.date if ticker.endswith("=X") else idx.tz_convert(NY).date


def snapshot(tickers):
    """One batched download for a watch list. Per ticker: price, time (UTC), previous close, change %, day high and
    low, and the latest session's 5-minute closes (the line in its tile). Forex has no session: its "previous close"
    is the price 24 hours ago and its line the last 24 hours. Tickers with no data are left out."""
    tickers = list(dict.fromkeys(tickers))
    if not tickers:
        return {}
    m5 = yf.download(tickers, period="5d", interval="5m", group_by="ticker", progress=False, auto_adjust=False,
                     threads=True)
    d1 = yf.download(tickers, period="10d", interval="1d", group_by="ticker", progress=False, auto_adjust=False,
                     threads=True)
    out = {}
    for tk in tickers:
        try:
            a = (m5[tk] if isinstance(m5.columns, pd.MultiIndex) else m5).dropna(subset=["Close"])
            b = (d1[tk] if isinstance(d1.columns, pd.MultiIndex) else d1).dropna(subset=["Close"])
        except KeyError:
            continue
        if a.empty:
            continue
        idx = pd.DatetimeIndex(a.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        if tk.endswith("=X"):                            # forex trades around the clock: the last 24 hours
            cut = idx[-1] - pd.Timedelta(hours=24)
            today = a[idx > cut]
            before = a[idx <= cut]
            pc = float(before["Close"].iloc[-1]) if len(before) else float(today["Close"].iloc[0])
        else:
            days = _session(tk, idx)
            day = days[-1]
            today = a[days == day]
            prev = b["Close"][pd.DatetimeIndex(b.index).date < day] if not b.empty else pd.Series(dtype=float)
            if prev.empty:                               # fall back to the last 5-minute close of the day before
                before = a[days < day]
                prev = before["Close"] if not before.empty else pd.Series(dtype=float)
            pc = float(prev.iloc[-1]) if len(prev) else np.nan
        px = float(a["Close"].iloc[-1])
        out[tk] = {"price": px, "time": idx[-1].tz_localize(None) + pd.Timedelta(minutes=5), "prev": pc,
                   "chg": (px / pc - 1) * 100 if pc == pc and pc else np.nan,
                   "high": float(today["High"].max()), "low": float(today["Low"].min()),
                   "open": float(today["Open"].iloc[0]), "line": today["Close"].astype(float).to_numpy()}
    return out


def today_bars(ticker):
    """The latest session's 1-minute bars (UTC index, naive) for the chart; 5-minute if 1-minute is empty. Forex:
    the last 24 hours."""
    for interval in ("1m", "5m"):
        b = bars(ticker, period="5d", interval=interval)
        if b.empty:
            continue
        if ticker.endswith("=X"):
            return b[b.index > b.index[-1] - pd.Timedelta(hours=24)]
        idx = pd.DatetimeIndex(b.index).tz_localize("UTC")
        days = _session(ticker, idx)
        return b[days == days[-1]]
    return pd.DataFrame()


def name_of(ticker):
    try:
        info = yf.Ticker(ticker).info
        return info.get("shortName") or info.get("longName") or ticker
    except Exception:
        return ticker


def bars(ticker, period="1d", interval="5m"):
    """Yahoo bars with a UTC DatetimeIndex (naive)."""
    df = _flat(yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=False))
    if df.empty:
        return df
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")).tz_localize(None)
    return df


# ------------------------------------------------------------------------------------------------ backtester files

def setup_dir(name, overrides=None):
    """A data folder with the backtester's cost table. overrides: {market: {column: value}} for that folder."""
    d = os.path.join(CACHE, name)
    os.makedirs(d, exist_ok=True)
    costs = pd.read_csv(os.path.join(ENGINE, "data", "markets.csv"))
    for m, cols in (overrides or {}).items():
        for c, v in cols.items():
            costs.loc[costs["market"] == m, c] = v
    costs.to_csv(os.path.join(d, "markets.csv"), index=False)
    return d


def write_daily(ticker, path, start):
    """Yahoo daily bars -> D1 file. Returns (closed_or_forming_frame, forming) where forming is True when today's
    session has not reached its 17:00 New York close yet (the last bar is still moving)."""
    df = _flat(yf.download(ticker, start=start, interval="1d", progress=False, auto_adjust=False))
    if df.empty:
        raise RuntimeError(f"no daily data for {ticker}")
    days = pd.DatetimeIndex(df.index).tz_localize(None).normalize() if pd.DatetimeIndex(df.index).tz is None \
        else pd.DatetimeIndex(df.index).tz_convert(NY).tz_localize(None).normalize()
    opens = (days - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(
        NY, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC").tz_localize(None)
    out = pd.DataFrame({"time": opens.strftime("%Y-%m-%d %H:%M:%S"), "open": df["Open"].to_numpy(),
                        "high": df["High"].to_numpy(), "low": df["Low"].to_numpy(),
                        "close": df["Close"].to_numpy(), "volume": df["Volume"].fillna(0).to_numpy()})
    out = out.dropna(subset=["open", "high", "low", "close"])
    out = out[(out["high"] > 0) & (out["low"] > 0)]
    out.to_csv(path, index=False)
    forming = pd.Timestamp(out["time"].iloc[-1]) + pd.Timedelta(days=1) > now_utc()
    return out, forming


def write_m5(ticker, path, period="60d"):
    """Yahoo 5-minute bars (about the last 60 days) -> M5 file of closed bars only. Returns (frame, last price,
    its time)."""
    b = bars(ticker, period=period, interval="5m")
    if b.empty:
        raise RuntimeError(f"no 5-minute data for {ticker}")
    last_px, last_t = float(b["Close"].iloc[-1]), b.index[-1] + pd.Timedelta(minutes=5)
    b = b[b.index + pd.Timedelta(minutes=5) <= now_utc()]
    out = pd.DataFrame({"time": b.index.strftime("%Y-%m-%d %H:%M:%S"), "open": b["Open"].to_numpy(),
                        "high": b["High"].to_numpy(), "low": b["Low"].to_numpy(), "close": b["Close"].to_numpy(),
                        "volume": b["Volume"].fillna(0).to_numpy()})
    out = out.dropna()
    out.to_csv(path, index=False)
    return out, last_px, min(last_t, now_utc())


def write_fx_daily(data, start):
    """fx_daily.csv (US dollars per EUR and per JPY, one row a day) from Yahoo, for markets priced in EUR or JPY."""
    cols = {}
    for col, tk, inv in (("EUR", "EURUSD=X", False), ("JPY", "JPY=X", True)):
        s = _flat(yf.download(tk, start=start, interval="1d", progress=False, auto_adjust=False))["Close"]
        cols[col] = 1 / s if inv else s
    d = pd.DataFrame(cols).dropna()
    d.index = pd.DatetimeIndex(d.index).strftime("%Y-%m-%d")
    d.index.name = "date"
    d.to_csv(os.path.join(data, "fx_daily.csv"))


def have_node():
    try:
        return subprocess.run(["npx", "--version"], capture_output=True, timeout=20).returncode == 0
    except Exception:
        return False


def clear_cache():
    shutil.rmtree(CACHE, ignore_errors=True)


SEARCH_TYPES = ("EQUITY", "ETF", "CURRENCY", "CRYPTOCURRENCY", "INDEX", "MUTUALFUND")


def search(text):
    """Yahoo Finance symbol search: a name or ticker -> [(symbol, name, kind, exchange)], best match first."""
    quotes = yf.Search(text, max_results=10, news_count=0).quotes
    out = []
    for x in quotes:
        sym = x.get("symbol")
        if sym and x.get("quoteType") in SEARCH_TYPES:
            out.append((sym, x.get("shortname") or x.get("longname") or sym, x.get("quoteType"),
                        x.get("exchDisp") or x.get("exchange") or ""))
    return out[:6]
