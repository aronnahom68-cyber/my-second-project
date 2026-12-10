"""Market Desk: live stocks and forex, and live BUY / SELL signals from exactly four rule-based strategies.

Run:  streamlit run app/streamlit_app.py
The app only shows signals; it never places orders.
"""
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import backtest as B  # noqa: E402
from core import data as D  # noqa: E402
from core import store  # noqa: E402
from core import strategies as S  # noqa: E402

st.set_page_config(page_title="Market Desk", layout="wide")

STOCKS = "SPY, QQQ, EWJ, GLD, AAPL, MSFT, NVDA, AMZN, TSLA, META"
FOREX = {"EURUSD=X": "EUR/USD", "JPY=X": "USD/JPY", "GBPUSD=X": "GBP/USD", "AUDUSD=X": "AUD/USD",
         "USDCAD=X": "USD/CAD", "USDCHF=X": "USD/CHF", "EURJPY=X": "EUR/JPY", "NZDUSD=X": "NZD/USD"}
SLOT_LABEL = {k: f"Strategy {v['n']} - {v['name']}" for k, v in S.SLOTS.items()}

# ------------------------------------------------------------------------------------------------ sidebar

with st.sidebar:
    st.header("Settings")
    total = st.number_input("Account size (US$)", min_value=100.0, value=91000.0, step=1000.0, format="%.0f")
    run = st.multiselect("Strategies you trade (the account is split equally)", list(S.SLOTS),
                         default=["s2", "s3", "s4"], format_func=lambda k: SLOT_LABEL[k])
    pot = total / max(len(run), 1)
    st.caption(f"Money per strategy: ${pot:,.0f}")
    node = D.have_node()
    m3 = st.radio("Strategy 3 markets", ["etf", "cfd"], format_func=lambda m: {
        "etf": "Stock-app ETFs (SPY, EWJ, GLD)", "cfd": "Original CFDs (Dukascopy)"}[m], disabled=not node)
    m4 = st.radio("Strategy 4 markets", ["etf", "cfd"], format_func=lambda m: {
        "etf": "Stock-app (SPY + DAX index)", "cfd": "Original CFDs (Dukascopy)"}[m], disabled=not node)
    refresh = st.select_slider("Refresh every", [30, 60, 120, 300], value=60, format_func=lambda s: f"{s} s")
    tz = st.selectbox("Show times in", ["America/New_York", "America/Chicago", "America/Los_Angeles", "Europe/London",
                                        "Europe/Berlin", "Asia/Tokyo", "UTC"])
    slip = st.number_input("Slippage per side (basis points)", 0.0, 50.0, 2.0, 0.5,
                           help="Added to every trade in the tracker and the backtests: 1 bp = 0.01% of the price.")
    st.caption("Prices: Yahoo Finance (stocks and forex, can lag a few minutes) and, where Node.js is installed, "
               "Dukascopy. The app never places orders.")

MODES = {"s1": "dukascopy", "s2": "yahoo", "s3": m3 if node else "etf", "s4": m4 if node else "etf"}


def bucket():
    return int(time.time() // refresh)


def fmt(t, f="%a %d %b %H:%M"):
    if t is None or (isinstance(t, float) and np.isnan(t)) or pd.isna(t):
        return ""
    t = pd.Timestamp(t)
    return (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert(tz).strftime(f)


def money(x):
    return "" if x is None or pd.isna(x) else f"${x:,.2f}"


# ------------------------------------------------------------------------------------------------ cached data

@st.cache_data(ttl=3600, show_spinner=False)
def get_quotes(tickers, _b):
    return D.quotes(list(tickers))


@st.cache_data(ttl=86400, show_spinner=False)
def get_name(t):
    return FOREX.get(t) or S.NAMES.get(t) or D.name_of(t)


@st.cache_data(ttl=3600, show_spinner=False)
def get_bars(t, period, interval, _b):
    return D.bars(t, period, interval)


@st.cache_data(ttl=3600, show_spinner="Checking the four strategies on the latest prices...")
def evaluate_all(modes, pot, _b):
    out = {}
    for slot in S.SLOTS:
        r = S.evaluate(slot, modes[slot], pot)
        if r["error"] is None:
            store.sync(slot, r["signals"], r["trades"])
        out[slot] = r
    return out


def results():
    return evaluate_all(MODES, pot, bucket())


# ------------------------------------------------------------------------------------------------ views

def quote_table(q, names):
    if q.empty:
        st.warning("No prices returned (the data source may be busy). They will load on the next refresh.")
        return
    df = pd.DataFrame({"Ticker": [names.get(t, t) if t in FOREX else t for t in q["ticker"]],
                       "Name": [get_name(t) for t in q["ticker"]],
                       "Price": q["price"], "Change %": q["change_pct"],
                       "Day low": q["low"], "Day high": q["high"], "Price time": [fmt(t) for t in q["time"]]})
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Price": st.column_config.NumberColumn(format="%.4f" if names else "%.2f"),
                                "Change %": st.column_config.NumberColumn(format="%+.2f%%"),
                                "Day low": st.column_config.NumberColumn(format="%.4f" if names else "%.2f"),
                                "Day high": st.column_config.NumberColumn(format="%.4f" if names else "%.2f")})


def chart(t, key):
    span = st.radio("Chart", ["Today, 5 min", "5 days, 15 min", "6 months, daily", "2 years, weekly"],
                    horizontal=True, key=key)
    period, interval = {"Today, 5 min": ("1d", "5m"), "5 days, 15 min": ("5d", "15m"),
                        "6 months, daily": ("6mo", "1d"), "2 years, weekly": ("2y", "1wk")}[span]
    b = get_bars(t, period, interval, bucket())
    if b.empty:
        st.info("No bars for this range yet.")
        return
    x = b.index.tz_localize("UTC").tz_convert(tz)
    fig = go.Figure(go.Candlestick(x=x, open=b["Open"], high=b["High"], low=b["Low"], close=b["Close"],
                                   increasing_line_color="#0a8f5a", decreasing_line_color="#d0342c", name=t))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), xaxis_rangeslider_visible=False,
                      yaxis_title=None, xaxis_title=None)
    if interval in ("5m", "15m"):
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    st.plotly_chart(fig, width="stretch", key=key + "-fig")
    st.caption(f"Last bar {fmt(b.index[-1])} ({tz}). Source: Yahoo Finance.")


def signal_card(s, first_seen):
    buy = s["action"] == "BUY"
    with st.container(border=True):
        badge = ":green-background[**BUY**]" if buy else ":red-background[**SELL**]"
        st.markdown(f"{badge} &nbsp; **{s['ticker']}** - {s['name']} &nbsp; · &nbsp; {s['detail']} &nbsp; · &nbsp; "
                    f"_{s['state']}_")
        st.caption(f"Strategy {s['n']}: {s['strategy']}")
        c = st.columns(4)
        c[0].metric("Price now", f"{s['price']:,.5g}", help=f"Data time {fmt(s['price_time'])} ({tz})")
        c[0].caption(f"Data time {fmt(s['price_time'], '%H:%M')}")
        c[1].markdown(f"**Signal first seen**  \n{fmt(first_seen)}")
        c[2].markdown(f"**Entry**  \n{s['entry']}")
        stop = "none defined by the strategy" if s["stop"] is None else f"{s['stop']:,.5g}"
        c[3].markdown(f"**Stop loss**  \n{stop}  \n**Target**  \nnone defined by the strategy")
        st.markdown(f"**Size:** {s['size']}  \n**Exit rule:** {s['exit_rule']}  \n"
                    "**Confidence:** not rated - no validated method for it yet.")
        a, b = st.columns(2)
        a.markdown("**Conditions met**\n" + "\n".join(f"- {x}" for x in s["conditions"]))
        b.markdown("**Why it could fail**\n" + "\n".join(f"- {x}" for x in s["fails"]))


@st.fragment(run_every=refresh)
def signals_view():
    R = results()
    seen = store.signals_table().set_index("key")["first_seen"]
    sigs = [s for r in R.values() for s in r["signals"]]
    pos = [p for r in R.values() for p in r["positions"]]
    c = st.columns(4)
    c[0].metric("Active BUY signals", sum(s["action"] == "BUY" for s in sigs))
    c[1].metric("Active SELL signals", sum(s["action"] == "SELL" for s in sigs))
    c[2].metric("Positions the rules hold", len(pos))
    c[3].metric("Checked", fmt(D.now_utc(), "%H:%M:%S"))
    if not sigs:
        st.info("No strategy has a BUY or SELL right now. The watch list below shows what each one is waiting for.")
    for s in sorted(sigs, key=lambda s: (s["n"], s["ticker"])):
        signal_card(s, seen.get(s["key"]))
    if pos:
        st.subheader("Positions the rules hold now")
        st.dataframe(pd.DataFrame([{"Strategy": SLOT_LABEL[p["slot"]],
                                    "Ticker": p["ticker"], "Side": p["side"], "Size": p["units"],
                                    "Value": p["value"], "Entry": p["entry"], "Since": fmt(p["entry_time"]),
                                    "Price": p["price"], "Profit/loss": p["pnl"], "Stop": p["stop"],
                                    "Closing at next action": "yes" if p["closing"] else ""} for p in pos]),
                     hide_index=True, width="stretch",
                     column_config={"Value": st.column_config.NumberColumn(format="$%.0f"),
                                    "Profit/loss": st.column_config.NumberColumn(format="$%.2f")})
        st.caption("Sized to the money per strategy. These are the rules' positions; yours may differ.")
    st.subheader("What each strategy is watching")
    for slot, r in R.items():
        with st.expander(SLOT_LABEL[slot] + ("  (in your plan)" if slot in run else ""), expanded=slot in run):
            if r["error"]:
                st.error(f"Could not evaluate: {r['error']}")
            for w in r["watch"]:
                st.markdown(f"- {w}")
            for n in r["notes"]:
                st.caption(n)


@st.fragment(run_every=refresh)
def monitor_view():
    results()
    df = store.signals_table()
    if df.empty:
        st.info("No signals recorded yet. Every signal the app shows is recorded here with its times.")
        return
    df["Strategy"] = df["slot"].map(SLOT_LABEL)
    show = lambda d: d.assign(**{"First seen": d["first_seen"].map(fmt), "Last seen": d["last_seen"].map(fmt),  # noqa
                                 "Ended": d["ended"].map(fmt)})[
        ["Strategy", "ticker", "action", "detail", "First seen", "Last seen", "Ended", "price_first", "price_last",
         "end_reason"]].rename(columns={"ticker": "Ticker", "action": "Signal", "detail": "Detail",
                                        "price_first": "Price at signal", "price_last": "Last price",
                                        "end_reason": "Why it ended"})
    week = D.now_utc() - pd.Timedelta(days=7)
    a = df[df.status == "active"]
    c = st.columns(2)
    with c[0]:
        st.markdown(":green-background[**Active BUY**]")
        st.dataframe(show(a[a.action == "BUY"]), hide_index=True, width="stretch")
    with c[1]:
        st.markdown(":red-background[**Active SELL**]")
        st.dataframe(show(a[a.action == "SELL"]), hide_index=True, width="stretch")
    st.markdown("**Recently triggered** (the action time came) - last 7 days")
    st.dataframe(show(df[(df.status == "triggered") & (df.ended >= week)]), hide_index=True, width="stretch")
    st.markdown("**Invalidated** (conditions stopped holding before the action time) - last 7 days")
    st.dataframe(show(df[(df.status == "invalidated") & (df.ended >= week)]), hide_index=True, width="stretch")
    st.markdown("**Signal history by strategy**")
    h = df.groupby("Strategy")["status"].value_counts().unstack(fill_value=0)
    st.dataframe(h, width="stretch")


def tracker_rows():
    T = store.trades_table()
    starts = store.starts()
    sig = store.signals_table()
    rows = []
    for slot in S.SLOTS:
        t = T[T.slot == slot].copy()
        r = t["net_pct"] - t["exposure"] * 2 * slip / 100        # slippage on entry and exit, in % of the account
        eq = (1 + r / 100).cumprod()
        wins, losses = r[r > 0], r[r <= 0]
        rows.append({"Strategy": SLOT_LABEL[slot], "Tracking since": fmt(starts.get(slot)),
                     "Signals": int((sig.slot == slot).sum()), "Closed trades": len(r), "Wins": len(wins),
                     "Losses": len(losses), "Win rate": len(wins) / len(r) if len(r) else None,
                     "Total return": eq.iloc[-1] - 1 if len(r) else None,
                     "Max drawdown": float((eq / eq.cummax().clip(lower=1) - 1).min()) if len(r) else None,
                     "Average gain": wins.mean() / 100 if len(wins) else None,
                     "Average loss": losses.mean() / 100 if len(losses) else None})
    return pd.DataFrame(rows), T


@st.fragment(run_every=refresh)
def performance_view():
    results()
    df, T = tracker_rows()
    st.markdown("Each strategy's record since the app started tracking it: the trades its rules opened and closed on "
                f"live prices after that moment, with the data source's costs and your {slip:g} bp slippage per side. "
                "Nothing before tracking began is counted. For history, use the Backtest tab.")
    pct = st.column_config.NumberColumn(format="percent")
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={k: pct for k in ("Win rate", "Total return", "Max drawdown", "Average gain",
                                                 "Average loss")})
    if T.empty:
        st.info("No closed trades yet since tracking began. They appear here as the rules close trades.")
    else:
        T = T.assign(Strategy=T.slot.map(SLOT_LABEL), Entry=T.entry_time.map(fmt), Exit=T.exit_time.map(fmt))
        st.dataframe(T[["Strategy", "market", "side", "Entry", "entry", "Exit", "exit", "reason", "net_pct"]].rename(
            columns={"market": "Market", "side": "Side", "entry": "Entry price", "exit": "Exit price",
                     "reason": "Exit reason", "net_pct": "Result (% of account)"}), hide_index=True, width="stretch")


def backtest_view():
    with st.form("bt"):
        c = st.columns(3)
        slot = c[0].selectbox("Strategy", list(S.SLOTS), format_func=lambda k: SLOT_LABEL[k])
        default_start = D.now_utc() - pd.Timedelta(days=55 if slot == "s4" else 365 * 3)
        start = c[1].date_input("From", value=default_start.date())
        end = c[2].date_input("To", value=D.now_utc().date())
        c = st.columns(3)
        cost_x = c[0].selectbox("Costs", [1.0, 2.0, 4.0], format_func=lambda x: f"{x:g}x the normal costs")
        amount = c[1].number_input("Starting money (US$)", 100.0, value=float(round(pot)), step=1000.0)
        c[2].markdown(f"Slippage: **{slip:g} bp** per side (sidebar)")
        go_ = st.form_submit_button("Run backtest", type="primary")
    if not go_:
        st.caption("Strategy 2 and 3 (ETFs) test years of Yahoo daily prices; Strategy 4 (stock-app) only the last "
                   "60 days; Strategy 1 and the original CFDs need Node.js for Dukascopy prices.")
        return
    try:
        with st.spinner("Downloading prices and running the rules bar by bar..."):
            r = B.run(slot, MODES[slot], pd.Timestamp(start), pd.Timestamp(end) + pd.Timedelta(days=1), cost_x, slip,
                      amount)
    except Exception as e:
        st.error(f"Backtest failed: {e}")
        return
    s = r["stats"]
    c = st.columns(3)
    c[0].metric("End value", f"${s['End value']:,.0f}", f"{s['Total return']:+.1%}")
    c[1].metric("Return a year", f"{s['Return a year']:+.1%}")
    c[2].metric("Max drawdown", f"{s['Max drawdown']:.1%}")
    c = st.columns(3)
    c[0].metric("Trades", s["Trades"], f"{s['Win rate']:.0%} won" if s["Trades"] else None)
    c[1].metric("Average winning trade", f"{s['Average gain']:+.2%}" if s["Wins"] else "-")
    c[2].metric("Average losing trade", f"{s['Average loss']:+.2%}" if s["Losses"] else "-")
    eq = r["equity"].resample("D").last().dropna()
    fig = go.Figure(go.Scatter(x=eq.index, y=eq.values, line=dict(color="#1f5fbf", width=2), name="Account"))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_tickprefix="$")
    st.plotly_chart(fig, width="stretch")
    dd = eq / eq.cummax() - 1
    fig = go.Figure(go.Scatter(x=dd.index, y=dd.values * 100, fill="tozeroy", line=dict(color="#d0342c", width=1)))
    fig.update_layout(height=160, margin=dict(l=10, r=10, t=10, b=10), yaxis_ticksuffix="%")
    st.plotly_chart(fig, width="stretch")
    pct = st.column_config.NumberColumn(format="percent")
    a, b = st.columns(2)
    a.markdown("**By year**")
    a.dataframe(r["by_year"], width="stretch", column_config={"Return": pct, "Max drawdown": pct})
    b.markdown("**By market condition** (what the S&P 500 did that month)")
    b.dataframe(r["conditions"], width="stretch",
                column_config={k: pct for k in ("Strategy average month", "Strategy months up", "S&P 500 average month")})
    if not r["by_market"].empty:
        st.markdown("**By market**")
        st.dataframe(r["by_market"], width="stretch",
                     column_config={k: pct for k in ("Win rate", "Sum of trade results", "Average trade")})
    with st.expander(f"All {len(r['trades'])} trades"):
        st.dataframe(r["trades"], hide_index=True, width="stretch")
    for n in r["notes"]:
        st.caption(n)
    st.caption(f"Costs: the cost table x{cost_x:g}, plus {slip:g} bp slippage per side. Fills at the next bar's open. "
               "Past prices only: a backtest is not a forecast.")


def strategies_view():
    st.markdown("Exactly four strategies. Each signal in the app comes from one of these rule files, run bar by bar "
                "on the latest prices. No other logic produces signals.")
    for slot, v in S.SLOTS.items():
        with st.container(border=True):
            st.markdown(f"#### Strategy {v['n']} - {v['name']}")
            st.caption(f"{v['kind']} · Markets: {v['markets']} · Rules file: app/rules/{v['file']} · "
                       f"Data now: {MODES[slot]}")
            st.markdown("\n".join(f"- {x}" for x in v["rules"]))
            st.markdown("**Ways it can fail:** " + " ".join(v["fails"]))
            if st.button("Run the look-ahead check on this rules file", key="chk-" + slot):
                R = results()
                data = R[slot].get("data")
                if not data:
                    st.error("No data folder yet for this strategy.")
                    continue
                with st.spinner("Checking that the rules never use future prices (1-3 minutes)..."):
                    p = subprocess.run([sys.executable, "-W", "ignore", os.path.join(D.ENGINE, "judge.py"), "check",
                                        os.path.join(S.STRAT_DIR, v["file"]), "--data", data],
                                       capture_output=True, text=True, timeout=900)
                out = (p.stdout + p.stderr).strip().splitlines()
                (st.success if p.returncode == 0 else st.error)("\n\n".join(out[-4:]))


# ------------------------------------------------------------------------------------------------ page

st.title("Market Desk")
st.caption(f"Live prices and signals from your four strategies · refreshes every {refresh} s · times in {tz} · "
           "signals only, no orders are placed")
tabs = st.tabs(["Stocks", "Forex", "Signals", "Monitor", "Performance", "Backtest", "Strategies"])

with tabs[0]:
    tick = st.text_input("Watchlist (tickers, comma separated)", STOCKS, key="stocks")
    tickers = tuple(t.strip().upper() for t in tick.split(",") if t.strip())

    @st.fragment(run_every=refresh)
    def stocks_view():
        quote_table(get_quotes(tickers, bucket()), {})
        pick = st.selectbox("Chart", tickers, key="stk-pick")
        chart(pick, "stk")
    stocks_view()

with tabs[1]:
    pairs = st.multiselect("Pairs", list(FOREX), default=list(FOREX), format_func=lambda t: FOREX[t])

    @st.fragment(run_every=refresh)
    def forex_view():
        quote_table(get_quotes(tuple(pairs), bucket()), FOREX)
        if pairs:
            pick = st.selectbox("Chart", pairs, format_func=lambda t: FOREX[t], key="fx-pick")
            chart(pick, "fx")
    forex_view()

with tabs[2]:
    signals_view()
with tabs[3]:
    monitor_view()
with tabs[4]:
    performance_view()
with tabs[5]:
    backtest_view()
with tabs[6]:
    strategies_view()
