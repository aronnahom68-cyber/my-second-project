"""Market Desk: live stocks, live forex, and a guide that follows four trading strategies.

It never trades and never asks for a broker login. It reads live prices, runs each strategy's own rule file on them,
and says what to do with the money you enter, from $1 up: buy, sell, hold or wait, how much, and when. Tell it what
you bought or skipped and it remembers (in your browser), so it can say when to sell even after days away.
An assistant (Claude) answers questions about the market, the strategies and your trades.
"""
import base64
import contextlib
import hashlib
import html
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import assistant as A
from core import data as D
from core import legal as LG
from core import look as L
from core import memory as M
from core import quiet as Q
from core import strategies as S

Q.install()

st.set_page_config(page_title="Market Desk", page_icon="◉", layout="wide", initial_sidebar_state="collapsed")

GREEN, RED, YELLOW, TEAL, BLUE, MUTED, INDIGO = "#30d158", "#ff453a", "#ffd60a", "#64d2ff", "#2997ff", "#8e8e93", \
    "#5e5ce6"
VERB = {"BUY": GREEN, "SELL": RED, "SHORT": RED, "HOLD": TEAL, "WAIT": MUTED}
STOCKS = ["SPY", "QQQ", "EWJ", "GLD", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD"]
STOCK_NAMES = {"SPY": "S&P 500 ETF", "QQQ": "Nasdaq 100 ETF", "EWJ": "Japan ETF", "GLD": "Gold ETF", "AAPL": "Apple",
               "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon", "GOOGL": "Alphabet", "META": "Meta",
               "TSLA": "Tesla", "AMD": "AMD", "^GDAXI": "DAX 40 index", "DIA": "Dow Jones ETF", "IWM": "Russell 2000 ETF"}
FOREX = {"EURUSD=X": ("EUR/USD", "Euro · US dollar"), "JPY=X": ("USD/JPY", "US dollar · Japanese yen"),
         "GBPUSD=X": ("GBP/USD", "British pound · US dollar"), "AUDUSD=X": ("AUD/USD", "Australian dollar · US dollar"),
         "CAD=X": ("USD/CAD", "US dollar · Canadian dollar"), "CHF=X": ("USD/CHF", "US dollar · Swiss franc"),
         "NZDUSD=X": ("NZD/USD", "New Zealand dollar · US dollar"), "EURJPY=X": ("EUR/JPY", "Euro · Japanese yen")}
TAPE = {"^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^DJI": "Dow", "NVDA": "Nvidia", "AAPL": "Apple", "MSFT": "Microsoft",
        "EURUSD=X": "EUR/USD", "JPY=X": "USD/JPY", "GBPUSD=X": "GBP/USD", "GC=F": "Gold", "BTC-USD": "Bitcoin"}
ZONES = {"Your device": None, "New York": "America/New_York", "Chicago": "America/Chicago",
         "Denver": "America/Denver", "Los Angeles": "America/Los_Angeles", "London": "Europe/London",
         "Frankfurt": "Europe/Berlin", "Tokyo": "Asia/Tokyo", "Sydney": "Australia/Sydney", "UTC": "UTC"}
PREP_EVERY = {"s1": 120, "s2": 120, "s3": 120, "s4": 60}                   # seconds between price downloads
ORDER = {"act": 0, "ready": 1, "hold": 2, "wait": 3}
STATE = {"act": "Scheduled", "ready": "Get ready", "hold": "Holding", "wait": "Waiting"}
PRESETS = {"$1": 1, "$100": 100, "$1K": 1000, "$10K": 10000, "$91K": 91000}
VIEWS = ["Guide", "Stocks", "Forex", "Mine", "Ask"]
SETTINGS = ("money_val", "slots", "mode", "lev", "frac", "shorts", "refresh", "tz_name", "stocks", "view", "gfilter")
MARKETS = {"s1": {"EUR/USD": "EURUSD", "USD/JPY": "USDJPY"}, "s2": {"QQQ": "QQQ"},
           "s3": {"SPY": "US500", "EWJ": "JP225", "GLD": "XAUUSD"}, "s4": {"SPY": "US500", "DAX": "DE40"}}
MARKETS_ORIG = {"s3": {"US500": "US500", "JP225": "JP225", "XAUUSD": "XAUUSD"}, "s4": {"US500": "US500", "DE40": "DE40"}}
SUGGEST = ["What should I do now?", "What do I own, and when do I sell?", "Explain strategy 3 simply",
           "What moved the market today?", "Is $100 enough to start?"]
esc = html.escape


def svg_img(svg, cls="", w=None, h=None):
    """st.html removes inline <svg>, so drawings go in as images."""
    size = (f' width="{w}"' if w else "") + (f' height="{h}"' if h else "")
    return (f'<img class="{cls}"{size} alt="" src="data:image/svg+xml;base64,'
            f'{base64.b64encode(svg.encode()).decode()}">')


CLOCK = svg_img('<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" '
                'stroke="#86868b" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/>'
                '<path d="M12 7v5l3 2"/></svg>', w=15, h=15)

st.html(L.CSS)


@st.cache_resource
def components():
    """The animated hero and the browser memory, registered once."""
    hero = st.components.v2.component("md_hero", css=L.HERO_CSS, js=L.HERO_JS, isolate_styles=True)
    keeper = st.components.v2.component("md_keeper", js=M.KEEPER_JS)
    return hero, keeper


# ------------------------------------------------------------------------------------------------ helpers

def rgba(hex_, a):
    h = hex_.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def zone():
    name = st.session_state.get("tz_name", "Your device")
    tz = ZONES.get(name) or st.context.timezone or "America/New_York"
    try:
        ZoneInfo(tz)
    except Exception:
        tz = "America/New_York"
    return tz


def local(t, tz):
    t = pd.Timestamp(t)
    return (t.tz_localize("UTC") if t.tzinfo is None else t).tz_convert(tz)


def when_str(t, tz, now):
    lt, ln = local(t, tz), local(now, tz)
    if lt.date() == ln.date():
        d = "Today"
    elif lt.date() == (ln + pd.Timedelta(days=1)).date():
        d = "Tomorrow"
    elif lt.date() == (ln - pd.Timedelta(days=1)).date():
        d = "Yesterday"
    else:
        d = f"{lt:%a}"
    year = f", {lt:%Y}" if lt.year != ln.year else ""
    return f"{d}, {lt:%b %-d}{year} · {lt:%-I:%M %p}"


def countdown(t, now):
    s = (pd.Timestamp(t) - now).total_seconds()
    if s < 60:
        return "in under a minute"
    m = int(s // 60)
    if m < 60:
        return f"in {m} min"
    h = m // 60
    if h < 24:
        return f"in {h}h {m % 60:02d}m"
    return f"in {h // 24}d {h % 24}h"


def fmt_px(v, tk=""):
    if v is None or v != v:
        return "-"
    if tk.endswith("=X") or tk in ("EUR/USD", "USD/JPY"):
        return f"{v:,.3f}" if "JPY" in tk else f"{v:,.4f}"
    return f"{v:,.2f}"


def usd(v, sign=False):
    if v is None or v != v:
        return "-"
    s = S.money_text(abs(v))
    return (("+" if v >= 0 else "−") + s) if sign else (("−" if v < 0 else "") + s)


def done(c):
    return c.get("mem") in ("bought", "skipped")


def due(c, now):
    return c["kind"] == "act" and c["when"] is not None and c["when"] <= now + pd.Timedelta(minutes=1)


def priority(c, now):
    w = c["when"] if c["when"] is not None else now + pd.Timedelta(days=99)
    return (1 if done(c) else 0, ORDER[c["kind"]], 0 if due(c, now) else 1, w)


def us_open(now):
    t = S.ny(now)
    o, c = t.normalize() + pd.Timedelta(hours=9, minutes=30), t.normalize() + pd.Timedelta(hours=16)
    return t.weekday() < 5 and o <= t < c, S.utc(c)


def fx_change(now):
    """When forex next closes (it's open) or opens (it's closed): 5 PM New York, Friday / Sunday."""
    t = S.ny(now)
    if fx_open(now):
        friday = t.normalize() + pd.Timedelta(days=(4 - t.weekday()) % 7, hours=17)
        return S.utc(friday)
    sunday = t.normalize() + pd.Timedelta(days=(6 - t.weekday()) % 7, hours=17)
    return S.utc(sunday)


def fx_open(now):
    t = S.ny(now)
    wd, h = t.weekday(), t.hour
    return not ((wd == 4 and h >= 17) or wd == 5 or (wd == 6 and h < 17))


def label_of(tk):
    return FOREX[tk][0] if tk in FOREX else tk.replace("^GDAXI", "DAX")


def tone(c):
    if done(c):
        return "done"
    if c["kind"] == "wait":
        return "wait"
    return {"BUY": "buy", "SELL": "sell", "HOLD": "hold"}.get(c["verb"], "wait")


def unit_of(ticker, units):
    """How a quantity is entered: (word, units per step, number format, step)."""
    if ticker in ("EUR/USD", "USD/JPY"):
        return ("lots", 100000.0, "%.2f", 0.01) if (units or 0) / 1e5 >= S.MIN_LOT else ("units", 1.0, "%.2f", 1.0)
    if ticker in ("US500", "JP225", "XAUUSD", "DE40", "DAX"):
        return "units", 1.0, "%.3f", 0.1
    return "shares", 1.0, "%.4f", 1.0


def px_fmt(ticker):
    return "%.3f" if ticker == "USD/JPY" else "%.5f" if ticker == "EUR/USD" else "%.2f"


# ------------------------------------------------------------------------------------------------ money

def parse_money(text):
    s = re.sub(r"[\s$,]|usd", "", str(text).lower())
    mult = 1.0
    if s.endswith("k"):
        mult, s = 1e3, s[:-1]
    elif s.endswith("m"):
        mult, s = 1e6, s[:-1]
    try:
        v = float(s) * mult
    except ValueError:
        return None
    if not (1 <= v <= 1e10):
        return None
    return round(v, 2)


def show_money(v):
    return f"${v:,.2f}" if v < 100 and v != int(v) else f"${v:,.0f}"


def on_money():
    v = parse_money(st.session_state.money_text)
    st.session_state.money_bad = v is None
    if v is not None:
        st.session_state.money_val = v
        st.session_state.money_text = show_money(v)


def on_preset():
    p = st.session_state.get("preset")
    if p in PRESETS:
        st.session_state.money_val = float(PRESETS[p])
        st.session_state.money_text = show_money(PRESETS[p])
        st.session_state.money_bad = False
    st.session_state.preset = None


# ------------------------------------------------------------------------------------------------ memory

def mem():
    return st.session_state.mem


def settings_now():
    return {k: st.session_state.get(k) for k in SETTINGS}


def apply_settings(s):
    if not isinstance(s, dict):
        return
    v = s.get("money_val")
    if isinstance(v, (int, float)) and 1 <= v <= 1e10:
        st.session_state.money_val = float(v)
        st.session_state.money_text = show_money(float(v))
    if isinstance(s.get("slots"), list):
        st.session_state.slots = [x for x in s["slots"] if x in S.SLOTS]
    if s.get("mode") in ("etf", "orig"):
        st.session_state.mode = s["mode"]
    for k in ("lev", "frac", "shorts"):
        if isinstance(s.get(k), bool):
            st.session_state[k] = s[k]
    if s.get("refresh") in (5, 10, 15, 30, 60):
        st.session_state.refresh = s["refresh"]
    if s.get("tz_name") in ZONES:
        st.session_state.tz_name = s["tz_name"]
    if isinstance(s.get("stocks"), list):
        st.session_state.stocks = [str(x)[:12] for x in s["stocks"]][:40]
    if s.get("view") in VIEWS:
        st.session_state.view = s["view"]
    if s.get("gfilter") == "all" or s.get("gfilter") in S.SLOTS:
        st.session_state.gfilter = s["gfilter"]


def adopt(loaded):
    """The memory came back from the browser: use it (keeping anything done here before it arrived)."""
    m = M.clean((loaded or {}).get("mem"))
    cur = mem()
    ids = {t["id"] for t in m["trades"]}
    m["trades"] += [t for t in cur["trades"] if t["id"] not in ids]
    m["decisions"].update(cur["decisions"])
    m["log"] = (cur["log"] + m["log"])[:80]
    m["rev"] = max(m["rev"], cur["rev"]) + (1 if cur["rev"] else 0)
    apply_settings(m.get("settings"))
    st.session_state.mem = m
    st.session_state.mem_ready = True
    st.session_state.mem_error = (loaded or {}).get("error")


def cb_bought(c, uid, mult):
    q, p = st.session_state.get(f"bq-{uid}") or 0, st.session_state.get(f"bp-{uid}") or 0
    if q > 0 and p > 0:
        M.bought(mem(), c, q * mult, p)
        st.toast(f"Saved. The guide follows your {c['ticker']} now.", icon=":material/check_circle:")


def cb_skip(key, what):
    M.skipped(mem(), key, what)
    st.toast("Skipped. It's off your guide; undo it in Mine.", icon=":material/visibility_off:")


def cb_undo(key):
    M.undo(mem(), key)


def cb_sold(ids, uid, mult, what):
    q, p = st.session_state.get(f"sq-{uid}") or 0, st.session_state.get(f"sp-{uid}") or 0
    if q > 0 and p > 0:
        M.sold(mem(), ids, q * mult, p)
        st.toast(f"Closed {what}. Nice and tidy.", icon=":material/check_circle:")


def cb_own(c, uid, mult):
    q, p = st.session_state.get(f"oq-{uid}") or 0, st.session_state.get(f"op-{uid}") or 0
    r = (c.get("rule_trades") or [{}])[0]
    if q > 0 and p > 0:
        M.add(mem(), c["slot"], c["ticker"], c["market"], c["side"], q * mult, p, at=r.get("entry_time"),
              plan=r.get("entry_time"))


def cb_not_mine(c):
    M.not_mine(mem(), c["slot"], c.get("rule_trades") or [], c["ticker"])


def cb_unskip(c):
    M.unskip(mem(), c["slot"], c.get("rule_trades") or [])


def cb_remove(tid):
    M.remove(mem(), tid)


def cb_add():
    ss = st.session_state
    slot = None if ss.add_slot == "own" else ss.add_slot
    tk = (ss.get("add_tk_own") or "").strip().upper() if slot is None else ss.get("add_tk")
    q, p = ss.get("add_q") or 0, ss.get("add_p") or 0
    if not tk or q <= 0 or p <= 0:
        ss.add_msg = "Fill in the ticker, how many, and the price."
        return
    mult = 1e5 if tk in ("EUR/USD", "USD/JPY") and ss.get("add_unit", "lots") == "lots" else 1.0
    market = (MARKETS_ORIG if ss.mode == "orig" and slot in MARKETS_ORIG else MARKETS).get(slot, {}).get(tk) \
        if slot else None
    day = pd.Timestamp(ss.get("add_day") or D.now_utc().date())
    at = D.now_utc() if day.date() >= D.now_utc().date() else day + pd.Timedelta(hours=15)
    M.add(mem(), slot, tk, market, -1 if ss.add_side == "Sell short" else 1, q * mult, p, at=at, plan=at)
    ss.add_msg = f"Added {tk}."


def cb_forget():
    m = M.fresh()
    m["rev"] = mem()["rev"] + 1
    m["settings"] = settings_now()
    m["terms"], m["owner"] = mem().get("terms"), mem().get("owner")
    st.session_state.mem = m


def cb_agree():
    mem()["terms"] = {"version": LG.VERSION, "at": M.iso(D.now_utc()), "who": "adult", "guardian": ""}
    M.note(mem(), "Agreed to the Terms of Service and Privacy Policy", "info")
    M.touch(mem())


def cb_continue():
    st.session_state.mem_ready = True


def cb_restore():
    raw = st.session_state.get("restore_raw")
    if raw:
        m = M.clean(raw)
        m["rev"] = max(m["rev"], mem()["rev"]) + 1
        m["terms"] = m.get("terms") or mem().get("terms")
        m["owner"] = m.get("owner") or mem().get("owner")
        st.session_state.mem = m
        apply_settings(m.get("settings"))
        st.session_state.restore_raw = None


# ------------------------------------------------------------------------------------------------ data (cached)

@st.cache_data(ttl=900, show_spinner=False, max_entries=40)
def prepared(slot, mode, bucket):
    try:
        return S.prepare(slot, mode)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


@st.cache_data(ttl=900, show_spinner=False, max_entries=200)
def guide_for(slot, mode, pbucket, gbucket, money, leverage, tz, frac):
    P = prepared(slot, mode, pbucket)
    if P.get("error"):
        return {"cards": [], "notes": [], "error": P["error"], "rules": {"open": [], "closed": []}, "live": {},
                "alias": {}}
    return S.guide(slot, P, money, leverage, tz, frac)


@st.cache_data(ttl=300, show_spinner=False, max_entries=80)
def snap(tickers, bucket):
    try:
        return D.snapshot(list(tickers))
    except Exception:
        return {}


@st.cache_data(ttl=300, show_spinner=False, max_entries=60)
def chart_bars(tk, bucket):
    try:
        return D.today_bars(tk)
    except Exception:
        return pd.DataFrame()


def all_guides(slots, mode, money, leverage, tz, frac):
    """The four strategies load their prices at the same time (most of the wait is downloads)."""
    t = time.time()
    each = round(money / max(len(slots), 1), 2)

    def one(s):
        return guide_for(s, "orig" if s == "s1" else mode, int(t // PREP_EVERY[s]), int(t // 30), each, leverage, tz,
                         frac)
    if len(slots) < 2:
        return {s: one(s) for s in slots}
    try:
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
        ctx = get_script_run_ctx()

        def run(s):
            add_script_run_ctx(threading.current_thread(), ctx)
            return one(s)
        with ThreadPoolExecutor(max_workers=len(slots)) as pool:
            return dict(zip(slots, pool.map(run, slots)))
    except ImportError:
        return {s: one(s) for s in slots}


def api_key():
    try:
        k = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        k = None
    return k or os.environ.get("ANTHROPIC_API_KEY")


# ------------------------------------------------------------------------------------------------ cards

def is_short_entry(c):
    return c.get("action") == "open" and c.get("side", 1) < 0


def hide_shorts(fol):
    """No selling unless you bought: short entries (sell first, buy back later) stay off the guide unless short
    trades are switched on in Settings, or you already said you took that one."""
    if st.session_state.get("shorts"):
        fol["shorts"] = []
        return fol
    keep, off = [], []
    for c in fol["cards"]:
        (off if is_short_entry(c) and c.get("mem") != "bought" else keep).append(c)
    fol["cards"], fol["shorts"] = keep, off
    return fol


def card_html(c, tz, now):
    is_due = due(c, now) and not done(c)
    state = {"bought": "Done", "skipped": "Skipped"}.get(c.get("mem")) or ("Do it now" if is_due else STATE[c["kind"]])
    verb = "SHORT" if c.get("action") == "open" and c.get("side", 1) < 0 else c["verb"]
    chip = ("GET READY · " + verb) if c["kind"] == "ready" else verb
    tag = {"mine": "YOURS", "out": "YOURS", "bought": "YOURS"}.get(c.get("mem"), "")
    when = ""
    if c["when"] is not None and not done(c):
        t = "Now" if is_due or c["when_text"] == "Now" else when_str(c["when"], tz, now)
        lb = c["when_text"] if c["when_text"] not in ("", "Now") else ""
        cd = "" if t == "Now" else f'<span class="cd">{countdown(c["when"], now)}</span>'
        when = f'<div class="md-when">{CLOCK}<span class="lb">{esc(lb)}</span><span class="tt">{esc(t)}</span>{cd}</div>'
    bar = ""
    if c["level"] is not None and c["price"] and not done(c):
        dist = (c["level"] / c["price"] - 1) * 100
        fill = max(4.0, min(100.0, 100 - abs(dist) * 12))
        if c["stop"] is not None and abs(c["level"] - c["stop"]) < 1e-9:
            what = f"Stop {S.px_text(c['level'])}"
        elif c["kind"] == "hold":
            what = f"Exit on a close {c['dir']} {S.px_text(c['level'])}"
        else:
            what = f"Trigger: {c['dir']} {S.px_text(c['level'])}"
        bar = (f'<div class="md-bar"><div class="t"><div class="f" style="width:{fill:.0f}%"></div></div>'
               f'<div class="l"><span>Now {S.px_text(c["price"])}</span><span>{esc(what)} · {abs(dist):.1f}% away'
               f'</span></div></div>')
    you = ""
    if c.get("mem") == "bought":
        mine = c.get("mine") or []
        q = sum(t["qty"] for t in mine)
        px = mine[0]["price"] if mine else None
        short = bool(mine) and mine[0]["side"] < 0
        you = (f'<div class="md-you">✓ You {"sold" if short else "bought"} {esc(M._qty_word(mine[0], q))} at '
               f'{S.px_text(px)} · the guide tells you when to {"buy it back" if short else "sell"}</div>'
               if mine else "")
    elif c.get("mem") == "skipped":
        you = '<div class="md-you">You skipped this one</div>'
    elif c.get("pl"):
        pl, pct = c["pl"]
        col = GREEN if (pl if pl is not None else pct) >= 0 else RED
        money = f"{usd(pl, True)} " if pl is not None else ""
        you = (f'<div class="md-you">Your trade <span class="pl" style="color:{col}">{money}({round(pct, 2) + 0:+.2f}%)</span>'
               f'</div>')
    elif c.get("mem") == "unknown":
        you = '<div class="md-ask">Did you take this trade? Say so and the guide follows it for you.</div>'
    why = "".join(f"<li>{esc(w)}</li>" for w in c["why"])
    risks = "".join(f"<li>{esc(r)}</li>" for r in c["risks"])
    more = (f'<details class="md-more"><summary>Why</summary><ul>{why}</ul>'
            f'<div class="rk">What can go wrong</div><ul>{risks}</ul></details>') if not done(c) else ""
    return (f'<div class="md"><div class="md-row"><div><span class="md-chip{" rdy" if c["kind"] == "ready" else ""}">'
            f'{esc(chip)}</span>{f"<span class=md-tag>{tag}</span>" if tag else ""}<span class="md-state">{state}'
            f'</span></div><div class="md-strat">{esc(S.SLOTS[c["slot"]]["short"])} · {esc(S.SLOTS[c["slot"]]["who"])}</div></div>'
            f'<div class="md-head">{esc(c["headline"])}</div><div class="md-sub">{esc(c["sub"])}</div>{you}{when}'
            f'{bar}{more}</div>')


def uid_of(c, used):
    base = hashlib.md5(f"{c['slot']}|{c['ticker']}|{c['kind']}|{c.get('action')}|{c.get('key')}|{c['verb']}|"
                       f"{c.get('mem')}".encode()).hexdigest()[:8]
    uid, n = base, 2
    while uid in used:
        uid, n = f"{base}{n}", n + 1
    used.add(uid)
    return uid


def bought_popover(c, uid, label="I bought it", icon=":material/check:"):
    word, mult, fmt, step = unit_of(c["ticker"], c.get("units"))
    with st.popover(label, icon=icon), st.form(f"fb-{uid}", border=False):
        st.number_input(f"How many {word}", min_value=0.0, value=float((c.get("units") or 0) / mult), format=fmt,
                        step=step, key=f"bq-{uid}")
        st.number_input("At what price", min_value=0.0, value=float(c.get("px") or c.get("price") or 0),
                        format=px_fmt(c["ticker"]), key=f"bp-{uid}")
        st.form_submit_button("Save", type="primary", on_click=cb_bought, args=(c, uid, mult), width="stretch")


def close_word(trades):
    """Closing a short means buying it back."""
    return "I bought it back" if trades and all(t["side"] < 0 for t in trades) else "I sold it"


def sold_popover(ids, ticker, qty, px, uid, label="I sold it"):
    word, mult, fmt, step = unit_of(ticker, qty)
    with st.popover(label, icon=":material/sell:"), st.form(f"fs-{uid}", border=False):
        st.number_input(f"How many {word}", min_value=0.0, value=float(qty / mult), format=fmt, step=step,
                        key=f"sq-{uid}")
        st.number_input("At what price", min_value=0.0, value=float(px or 0), format=px_fmt(ticker), key=f"sp-{uid}")
        st.form_submit_button("Save", type="primary", on_click=cb_sold, args=(ids, uid, mult, ticker),
                              width="stretch")


def cb_own_buy(ticker, uid):
    q, p = st.session_state.get(f"yq-{uid}") or 0, st.session_state.get(f"yp-{uid}") or 0
    if q > 0 and p > 0:
        M.add(mem(), None, ticker, None, 1, q, p)
        st.toast(f"Saved. {ticker} is in your portfolio until you tell it you sold.", icon=":material/check_circle:")


def own_buy_popover(ticker, price, uid, label="Did you buy it?"):
    """Record a buy of anything (a stock you searched, or one a strategy is only watching)."""
    word, mult, fmt, step = unit_of(ticker, None)
    with st.popover(label, icon=":material/add_shopping_cart:"), st.form(f"fy-{uid}", border=False):
        st.number_input(f"How many {word}", min_value=0.0, value=1.0, format=fmt, step=step, key=f"yq-{uid}")
        st.number_input("At what price", min_value=0.0, value=float(price or 0), format=px_fmt(ticker),
                        key=f"yp-{uid}")
        st.form_submit_button("Save", type="primary", on_click=cb_own_buy, args=(ticker, uid), width="stretch")


def own_popover(c, uid):
    word, mult, fmt, step = unit_of(c["ticker"], c.get("units"))
    r = (c.get("rule_trades") or [{}])[0]
    with st.popover("I own it", icon=":material/check:"), st.form(f"fo-{uid}", border=False):
        st.number_input(f"How many {word}", min_value=0.0, value=float((c.get("units") or 0) / mult), format=fmt,
                        step=step, key=f"oq-{uid}")
        st.number_input("At what price", min_value=0.0, value=float(r.get("entry") or c.get("px") or 0),
                        format=px_fmt(c["ticker"]), key=f"op-{uid}")
        st.form_submit_button("Save", type="primary", on_click=cb_own, args=(c, uid, mult), width="stretch")


def actions(c, uid):
    st_ = c.get("mem")
    act = c.get("action")
    if act == "open" and c.get("key"):
        if st_ in ("bought", "skipped"):
            st.button("Undo", key=f"u-{uid}", on_click=cb_undo, args=(c["key"],), type="tertiary",
                      icon=":material/undo:")
        elif c["kind"] in ("act", "ready"):
            with st.container(horizontal=True, gap="small"):
                bought_popover(c, uid, ("I shorted it" if c.get("side", 1) < 0 else "I bought it")
                               if c["kind"] == "act" else "Did you buy it?")
                st.button("Skip", key=f"k-{uid}", on_click=cb_skip, args=(c["key"], c["headline"]),
                          icon=":material/close:")
    elif st_ in ("mine", "out") and act in ("hold", "close"):
        mine = c.get("mine") or []
        sold_popover([t["id"] for t in mine], c["ticker"], c.get("sell_qty") or sum(t["qty"] for t in mine),
                     c.get("px") or c.get("price"), uid, close_word(mine))
    elif st_ == "unknown":
        with st.container(horizontal=True, gap="small"):
            own_popover(c, uid)
            st.button("Not mine", key=f"n-{uid}", on_click=cb_not_mine, args=(c,), icon=":material/close:")
    elif c["kind"] == "wait" and c.get("ticker"):
        own_buy_popover(S.show(c["ticker"]), c.get("price"), uid)


def agenda(cards, tz, now, most=6):
    """Coming up: the next dated buys and sells, grouped by day."""
    up = sorted((c for c in cards if not done(c) and c["kind"] in ("act", "ready") and c["when"] is not None
                 and c["when"] >= now - pd.Timedelta(minutes=1)), key=lambda c: c["when"])[:most]
    if not up:
        return
    ln = local(now, tz).date()
    rows, last = [], None
    for c in up:
        lt = local(c["when"], tz)
        if lt.date() != last:
            last = lt.date()
            word = ("Today" if last == ln else "Tomorrow" if last == ln + pd.Timedelta(days=1) else f"{lt:%A}")
            rows.append(f'<div class="d">{word} <span>{lt:%B %-d}</span></div>')
        verb = "SHORT" if c.get("action") == "open" and c.get("side", 1) < 0 else c["verb"]
        rows.append(f'<div class="r"><span class="t">{lt:%-I:%M %p}</span><span class="w" style="color:'
                    f'{VERB.get(verb, MUTED)}">{"Decide" if c["kind"] == "ready" else verb.title()}</span>'
                    f'<span class="h">{esc(c["headline"])}</span><span class="s">{esc(filter_name(c["slot"]))}'
                    f'</span></div>')
    st.html(f'<div class="md md-agenda"><div class="k">Coming up</div>{"".join(rows)}</div>')


def filter_name(s):
    if s == "all":
        return "All"
    return f"{'Forex' if s == 's1' else S.SLOTS[s]['short']} · {S.SLOTS[s]['who']}"


def render_cards(cards, tz, now, summary=True, buttons=True, summary_of=None, used=None):
    used = set() if used is None else used
    if summary:
        live = [c for c in (cards if summary_of is None else summary_of) if not done(c)]
        n = {k: sum(c["kind"] == k for c in live) for k in ORDER}
        n_due = sum(due(c, now) for c in live)
        mine = sum(c.get("mem") in ("mine", "out") for c in live)
        bits = [(n_due, "to do now"), (n["act"] - n_due, "scheduled"), (n["ready"], "to get ready for"),
                (n["hold"], "holding"), (mine, "yours"), (n["wait"], "waiting")]
        st.html('<div class="md md-sum">' + "".join(f"<span><b>{k}</b>{t}</span>" for k, t in bits if k) + "</div>")
    for r in range(0, len(cards), 3):
        cols = st.columns(3, gap="medium")
        for j, c in enumerate(cards[r:r + 3]):
            uid = uid_of(c, used)
            now_cls = "now" if due(c, now) and not done(c) else "x"
            with cols[j]:
                with st.container(key=f"c-{uid}-{tone(c)}-d{min(r + j, 9)}-{now_cls}"):
                    st.html(card_html(c, tz, now))
                    if buttons:
                        actions(c, uid)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=300)
def find_symbols(text):
    try:
        return D.search(text)
    except Exception:
        return []


def cb_watch(sym):
    st.session_state.stocks = list(dict.fromkeys(list(st.session_state.stocks) + [sym]))
    st.toast(f"{sym} added to your watch list.", icon=":material/visibility:")


def find_stock(tz):
    """Search any stock, fund, currency or crypto by name or ticker; see it live; add it or record a buy."""
    st.text_input("Find any stock", key="find_q", label_visibility="collapsed", icon=":material/search:",
                  placeholder="Find any stock: type a name or ticker (Apple, TSLA, Coca-Cola, bitcoin)")
    text = (st.session_state.get("find_q") or "").strip()
    if not text:
        return
    hits = find_symbols(text.lower())
    if not hits:
        st.caption(f"Nothing found for \u201c{text}\u201d. Try the company name or its ticker.")
        return
    info = {h[0]: h for h in hits}
    if st.session_state.get("find_pick") not in info:
        st.session_state.find_pick = hits[0][0]
    st.pills("Matches", list(info), key="find_pick", label_visibility="collapsed",
             format_func=lambda s: f"{s} · {info[s][1][:22]}")
    sym = st.session_state.get("find_pick") or hits[0][0]
    _, name, kind, exch = info[sym]
    q = snap((sym,), int(time.time() // 30))
    with st.container(key="found"):
        st.html(f'<div class="md md-found"><div class="n">{esc(name)}</div><div class="s">{esc(sym)} · '
                f'{esc(kind.title().replace("Etf", "ETF"))}{" · " + esc(exch) if exch else ""}</div></div>')
        if sym not in q:
            st.caption("No live price for this one right now.")
            return
        chart(sym, q.get(sym), [], tz, sym.endswith("=X"))
        with st.container(horizontal=True, gap="small"):
            if sym not in st.session_state.stocks:
                st.button("Add to watch list", icon=":material/visibility:", on_click=cb_watch, args=(sym,))
            own_buy_popover(sym, q[sym]["price"], f"find-{sym}", "I bought it")


def errors_and_notes(guides, slots):
    errs = [(s, guides[s]["error"]) for s in slots if guides[s]["error"]]
    if errs:
        st.html('<div class="md md-tiles">' + "".join(
            f'<div class="md-err"><b>{S.SLOTS[s]["n"]} · {esc(S.SLOTS[s]["name"])}</b><br>'
            f"Couldn't load prices just now. It tries again in a minute.<br><small>{esc(e[:160])}</small></div>"
            for s, e in errs) + "</div>")
    notes = [f"{S.SLOTS[s]['short']}: {n}" for s in slots for n in guides[s]["notes"]]
    if notes:
        st.html('<div class="md md-notes">' + "<br>".join(esc(n) for n in notes) + "</div>")


# ------------------------------------------------------------------------------------------------ hero

def hero(cards, tz, now, empty=False):
    mount, _ = components()
    live = [c for c in cards if not done(c)]
    if empty or not live:
        d = {"sig": "empty", "eyebrow": "Market Desk", "tag": "Pick a strategy." if empty else "Hang tight.",
             "head": "Enter any amount from $1" if empty else "Prices are loading",
             "sub": "Then choose the strategies to follow" if empty else "The guide tries again in a minute.",
             "color": BLUE, "target": None, "now": False, "at": "", "line": [], "chip": ""}
        mount(key="hero", data=d)
        return
    c = live[0]
    col = VERB.get(c["verb"], MUTED) if c["kind"] != "wait" else MUTED
    is_due = due(c, now)
    tag = {"act": "Act now." if is_due else "Your next move.", "ready": "Get ready.",
           "hold": "Hold steady.", "wait": "Nothing to do. Yet."}[c["kind"]]
    if c.get("mem") == "out":
        tag = "Time to sell." if is_due else "Sell next."
    target = None if c["when"] is None or is_due else int(pd.Timestamp(c["when"]).value // 10**6)
    lb = c["when_text"] if c["when_text"] not in ("", "Now") else ""
    at = "Now" if is_due else ("" if c["when"] is None else (f"{lb} · " if lb else "") + when_str(c["when"], tz, now))
    ysym = M.yahoo_of(c["ticker"])
    r = snap((ysym,), int(time.time() // 60)).get(ysym)
    line, chip, lcol = [], "", col
    if r is not None and len(r["line"]) > 1:
        v = [float(x) for x in r["line"]]
        step = max(1, len(v) // 160)
        line = v[::step] + ([v[-1]] if (len(v) - 1) % step else [])
        up = r["chg"] >= 0 if r["chg"] == r["chg"] else True
        lcol = GREEN if up else RED
        chg = "" if r["chg"] != r["chg"] else f"  {r['chg']:+.2f}%"
        chip = f"{c['ticker']}  {fmt_px(float(r['price']), ysym)}{chg}"
    d = {"sig": f"{tag}|{c['headline']}", "eyebrow": f"{c['n']} · {S.SLOTS[c['slot']]['name']}", "tag": tag,
         "head": c["headline"], "sub": c["sub"], "color": col, "target": target, "now": is_due, "at": at,
         "line": line, "line_color": lcol, "chip": chip}
    mount(key="hero", data=d)


# ------------------------------------------------------------------------------------------------ live tiles

def spark(line, prev, col, uid, slots, draw):
    n = len(line)
    if n < 2:
        return ""
    W, H, P = 300, 64, 6
    vals = list(line) + ([prev] if prev == prev else [])
    lo, hi = min(vals), max(vals)
    hi = hi if hi - lo > 1e-12 else lo + 1
    tot = max(slots, n)
    pts = [(i / (tot - 1) * W, P + (hi - v) / (hi - lo) * (H - 2 * P)) for i, v in enumerate(line)]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = d + f" L{pts[-1][0]:.1f},{H} L0,{H} Z"
    base = ""
    if prev == prev:
        yb = P + (hi - prev) / (hi - lo) * (H - 2 * P)
        base = (f'<line x1="0" x2="{W}" y1="{yb:.1f}" y2="{yb:.1f}" stroke="#48484a" stroke-width="1" '
                f'stroke-dasharray="2 4"/>')
    anim = ('<style>.ln{stroke-dasharray:1;stroke-dashoffset:1;animation:dr 1.6s cubic-bezier(.3,.7,.2,1) forwards}'
            '.ar{opacity:0;animation:fa 1.2s .5s ease forwards}.dt{opacity:0;animation:fa .6s 1.4s ease forwards}'
            '@keyframes dr{to{stroke-dashoffset:0}}@keyframes fa{to{opacity:1}}</style>') if draw else ""
    x, y = pts[-1]
    dot = (f'<g class="dt"><circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{col}" opacity=".25"><animate '
           f'attributeName="r" values="3;9;3" dur="2.2s" repeatCount="indefinite"/><animate attributeName="opacity" '
           f'values=".45;0;.45" dur="2.2s" repeatCount="indefinite"/></circle><circle cx="{x:.1f}" cy="{y:.1f}" '
           f'r="2.6" fill="{col}"/></g>')
    return svg_img(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="none">{anim}'
                   f'<defs><linearGradient id="sg{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" '
                   f'stop-color="{col}" stop-opacity=".30"/><stop offset="1" stop-color="{col}" stop-opacity="0"/>'
                   f'</linearGradient></defs><path class="ar" d="{area}" fill="url(#sg{uid})"/>{base}'
                   f'<path class="ln" pathLength="1" d="{d}" fill="none" stroke="{col}" stroke-width="2" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>{dot}</svg>', cls="md-spark")


def badges_by_ticker(cards, tz, now):
    out = {}
    for c in cards:
        if c["kind"] == "wait" or done(c):
            continue
        col = VERB.get(c["verb"], MUTED)
        text = ("Yours · " if c.get("mem") in ("mine", "out") else "") + (
            "Holding" if c["kind"] == "hold" else
            f"{'Get ready: ' if c['kind'] == 'ready' else ''}{c['verb']}"
            + ("" if c["when"] is None else " · " + ("now" if due(c, now) else when_str(c["when"], tz, now))))
        out.setdefault(M.yahoo_of(c["ticker"]), []).append((text, col, c))
    return out


def tiles(q, tickers, badges, fx, now, first):
    last = st.session_state.setdefault("last_px", {})
    out = []
    for i, tk in enumerate(tickers):
        r = q.get(tk)
        name = FOREX[tk][1] if tk in FOREX else STOCK_NAMES.get(tk, "")
        if r is None:
            out.append(f'<div class="md-tile"><div class="md-tk">{esc(label_of(tk))}</div>'
                       f'<div class="md-nm">No prices right now</div></div>')
            continue
        up = r["chg"] >= 0 if r["chg"] == r["chg"] else True
        col = GREEN if up else RED
        chg = "" if r["chg"] != r["chg"] else (f'<span class="md-ch" style="color:{col};background:{rgba(col, .14)}">'
                                               f'{r["chg"]:+.2f}%</span>')
        p0, p = last.get(tk), float(r["price"])
        flash = "" if p0 is None or p0 == p else (" tk-up" if p > p0 else " tk-dn")
        last[tk] = p
        fresh = now - r["time"] <= pd.Timedelta(minutes=20)
        age = '<span class="md-dot"></span>Live' if fresh else ("Closed" if fx else "At close")
        b = "".join(f'<span class="md-badge" style="color:{c};background:{rgba(c, .15)}">{esc(t)}</span>'
                    for t, c, _ in badges.get(tk, []))
        delay = f' style="animation-delay:{i * 0.05:.2f}s"' if first else ""
        out.append(f'<div class="md-tile{" in" if first else ""}"{delay}><div class="top"><div>'
                   f'<div class="md-tk">{esc(label_of(tk))}</div><div class="md-nm">{esc(name)}</div></div>'
                   f'<div class="md-age">{age}</div></div><div class="md-px{flash}"><span class="v">'
                   f'{fmt_px(p, tk)}</span>{chg}</div>{b}'
                   f'{spark(r["line"], r["prev"], col, i, 288 if fx else 78, first)}'
                   f'<div class="md-nm" style="font-size:11px;margin-top:2px">{"Last 24 hours" if fx else "Today"}'
                   f'</div></div>')
    st.html(f'<div class="md md-tiles">{"".join(out)}</div>')


def chart(tk, r, marks, tz, fx):
    b = chart_bars(tk, int(time.time() // 30))
    if b.empty or r is None:
        st.caption("No chart right now.")
        return
    x = pd.DatetimeIndex(b.index).tz_localize("UTC").tz_convert(tz).tz_localize(None)
    y = b["Close"].astype(float)
    prev = r["prev"]
    up = (y.iloc[-1] >= prev) if prev == prev else (y.iloc[-1] >= y.iloc[0])
    col = GREEN if up else RED
    chg = "" if r["chg"] != r["chg"] else f'<span class="ch" style="color:{col}">{r["chg"]:+.2f}%</span>'
    name = FOREX[tk][1] if tk in FOREX else STOCK_NAMES.get(tk, "")
    st.html(f'<div class="md md-big"><span class="tk">{esc(label_of(tk))}</span><span class="px">'
            f'{fmt_px(float(y.iloc[-1]), tk)}</span>{chg}<span class="nm">{esc(name)} · '
            f'{"last 24 hours" if fx else "today"}</span></div>')
    hover = "%{y:,.4f}" if fx else "%{y:,.2f}"
    lo, hi = float(y.min()), float(y.max())
    lines = []
    if prev == prev:
        lines.append((prev, "Previous close" if not fx else "24 hours ago", "#636366", "dot"))
    for _, c_col, c in marks:
        for v, what in ((c["level"], "Trigger" if c["kind"] != "hold" else "Exit line"), (c["stop"], "Stop")):
            if v is not None and abs(v / y.iloc[-1] - 1) < 0.08 and not any(abs(v - w[0]) < 1e-9 for w in lines):
                lines.append((v, f"{what} {S.px_text(v)}", RED if what == "Stop" else c_col, "dash"))
        for t in (c.get("mine") or []) if c.get("mem") in ("mine", "out") else []:
            v = t["price"]
            if abs(v / y.iloc[-1] - 1) < 0.08 and not any(abs(v - w[0]) < 1e-9 for w in lines):
                lines.append((v, f"You {'sold' if t['side'] < 0 else 'bought'} {S.px_text(v)}", INDIGO, "dot"))
    for v, *_ in lines:
        lo, hi = min(lo, v), max(hi, v)
    pad = (hi - lo) * 0.08 or hi * 0.001
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=col, width=2.2, shape="spline", smoothing=0.4),
                               fill="tozeroy",
                               fillgradient=dict(type="vertical", start=lo - pad, stop=float(y.max()),
                                                 colorscale=[[0, rgba(col, 0)], [1, rgba(col, .30)]]),
                               hovertemplate=hover + "<br>%{x|%-I:%M %p}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[x[-1]], y=[y.iloc[-1]], mode="markers", hoverinfo="skip",
                             marker=dict(size=14, color=rgba(col, .25), line=dict(color=col, width=2))))
    for v, name_, lc, dash in lines:
        fig.add_hline(y=v, line=dict(color=lc, width=1, dash=dash), annotation_text=name_,
                      annotation_position="top left", annotation_font=dict(color=lc, size=11))
    xr = None
    if not fx:
        day = S.ny(b.index[-1]).normalize()
        xr = [local(S.utc(day + pd.Timedelta(hours=9, minutes=30)), tz).tz_localize(None),
              local(S.utc(day + pd.Timedelta(hours=16)), tz).tz_localize(None)]
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", showlegend=False, hovermode="x",
                      font=dict(color="#86868b", family="-apple-system, Inter, Helvetica Neue, Arial, sans-serif"),
                      hoverlabel=dict(bgcolor="#1c1c1e", bordercolor="#3a3a3c", font=dict(color="#f5f5f7")),
                      xaxis=dict(showgrid=False, zeroline=False, range=xr, tickformat="%-I:%M %p",
                                 showline=False, fixedrange=True),
                      yaxis=dict(range=[lo - pad, hi + pad], side="right", gridcolor="rgba(255,255,255,.06)",
                                 zeroline=False, fixedrange=True, tickformat=",.4f" if fx else ",.2f"))
    st.plotly_chart(fig, config={"displayModeBar": False}, width="stretch")


# ------------------------------------------------------------------------------------------------ mine

def trade_prices(opens, guides):
    """The latest price of each of your open trades."""
    px, need = {}, {}
    for t in opens:
        g = guides.get(t["slot"]) if t["slot"] else None
        if g and t["market"] in g.get("live", {}):
            px[t["id"]] = g["live"][t["market"]]
        else:
            need[t["id"]] = M.yahoo_of(t["ticker"])
    if need:
        q = snap(tuple(sorted(set(need.values()))), int(time.time() // 60))
        for tid, sym in need.items():
            if sym in q:
                px[tid] = float(q[sym]["price"])
    return px


STATUS = {"hold": ("Holding", TEAL), "sell": ("Sell", RED), "out": ("Sell now", RED), "pending": ("Waiting", INDIGO),
          "own": ("Your own", MUTED), "off": ("Not followed", MUTED)}


def trades_csv(m):
    rows = []
    for t in sorted(m["trades"], key=lambda t: t.get("at") or ""):
        closed = t.get("status") != "open"
        pl = M.closed_pl(t) if closed else None
        pct = ((t["exit_price"] / t["price"] - 1) * 100 * t["side"]
               if closed and t.get("exit_price") and t.get("price") else None)
        rows.append({"Ticker": t["ticker"],
                     "Strategy": filter_name(t["slot"]) if t.get("slot") else "My own",
                     "Side": "Short" if t["side"] < 0 else "Long",
                     "Quantity": round(t["qty"], 6), "Price in": round(t["price"], 5), "Date in (UTC)": t.get("at") or "",
                     "Status": "Closed" if closed else "Open",
                     "Price out": round(t["exit_price"], 5) if closed and t.get("exit_price") else "",
                     "Date out (UTC)": t.get("exit_at") or "" if closed else "",
                     "Profit/loss ($)": round(pl, 2) if pl is not None else "",
                     "Profit/loss (%)": round(pct, 2) if pct is not None else ""})
    return pd.DataFrame(rows).to_csv(index=False)


def mine_view(fol, guides, tz, now, cards):
    m = mem()
    opens, closed = M.open_trades(m), M.closed_trades(m)
    px = trade_prices(opens, guides)
    pls = [M.money_pl(t, px.get(t["id"]))[0] for t in opens]
    open_pl = sum(p for p in pls if p is not None)
    real = [M.closed_pl(t) for t in closed]
    real_pl = sum(p for p in real if p is not None)
    st.html('<div class="md"><div class="md-h">Your trades. <span class="md-g">Remembered.</span></div>'
            '<div class="md-lead">Tap "I bought it" on a card, or add a trade here. The guide follows each one and '
            'tells you when to hold and when to sell, even after days away.</div></div>')
    start = float(st.session_state.money_val)
    total = open_pl + real_pl
    stat = lambda k, v, col=None: (f'<div class="md-stat"><div class="k">{k}</div><div class="v"'
                                   f'{f" style=color:{col}" if col else ""}>{v}</div></div>')
    st.html('<div class="md md-stats md-stats4">'
            + stat("Portfolio value", usd(start + total), GREEN if total > 0 else RED if total < 0 else None)
            + stat("Total profit / loss", f"{usd(total, True)} ({round(total / start * 100, 2) + 0:+.2f}%)"
                   if opens or closed else "-", GREEN if total >= 0 else RED)
            + stat(f"Open now ({len(opens)})", usd(open_pl, True) if opens else "-", GREEN if open_pl >= 0 else RED)
            + stat("Sold (realised)", usd(real_pl, True) if closed else "-", GREEN if real_pl >= 0 else RED)
            + f'</div><div class="md md-note">Portfolio value = your money ({usd(start)}) + profit or loss on what you '
            f'hold now + what you made or lost on what you sold. Open trades update with live prices until you tap '
            f'"I sold it".</div>')
    used = set()
    if opens:
        rows = sorted(opens, key=lambda t: (["out", "sell", "pending", "hold", "own", "off"].index(
            fol["status"].get(t["id"], ("hold",))[0]), t["at"]))
        for r in range(0, len(rows), 3):
            cols = st.columns(3, gap="medium")
            for j, t in enumerate(rows[r:r + 3]):
                state, text = fol["status"].get(t["id"], ("hold", ""))
                if state == "pending":
                    plan = M.ts(t["plan"])
                    text = (f"{'Sold' if t['side'] < 0 else 'Bought'} ahead of the planned entry ({when_str(plan, tz, now)}): the guide picks it up "
                            f"once it fills" if plan is not None and plan > now else
                            "The guide picks it up at the next price update")
                word, col = STATUS[state]
                tn = {"hold": "hold", "sell": "sell", "out": "sell", "pending": "done"}.get(state, "wait")
                uid = hashlib.md5(t["id"].encode()).hexdigest()[:8]
                used.add(uid)
                p = px.get(t["id"])
                pl, pct = M.money_pl(t, p)
                plc = GREEN if (pct or 0) >= 0 else RED
                strat = filter_name(t["slot"]) if t["slot"] else "Your own"
                side = "Short" if t["side"] < 0 else "Long"
                with cols[j]:
                    with st.container(key=f"c-{uid}-{tn}-d{min(r + j, 9)}-{'now' if state == 'out' else 'x'}"):
                        st.html(
                            f'<div class="md"><div class="md-row"><div><span class="md-chip" style="color:{col};'
                            f'background:{rgba(col, .15)}">{word.upper()}</span><span class="md-state">{side}</span>'
                            f'</div><div class="md-strat">{esc(strat)}</div></div><div class="md-head">'
                            f'{esc(M._qty_word(t, t["qty"]))} of {esc(t["ticker"])}</div><div class="md-sub">'
                            f'In at {S.px_text(t["price"])} · {when_str(M.ts(t["at"]), tz, now)}</div>'
                            f'<div class="md-you">Now {S.px_text(p) if p else "-"} <span class="pl" '
                            f'style="color:{plc}">{(usd(pl, True) + " ") if pl is not None else ""}'
                            f'{f"({round(pct, 2) + 0:+.2f}%)" if pct is not None else ""}</span></div>'
                            f'<div class="md-ask">{esc(text)}</div></div>')
                        with st.container(horizontal=True, gap="small"):
                            sold_popover([t["id"]], t["ticker"], t["qty"], p, uid, close_word([t]))
                            st.button("Remove", key=f"rm-{uid}", on_click=cb_remove, args=(t["id"],),
                                      type="tertiary", icon=":material/delete:", help="Delete a trade added by mistake")
    else:
        st.html('<div class="md md-keynote">No open trades yet. When you buy something the guide tells you to, tap '
                '<b>I bought it</b> on its card. Bought something on your own? Add it below.</div>')

    a, b = st.columns([1, 1], gap="large")
    with a:
        with st.popover("Add a trade", icon=":material/add:", width="stretch"):
            st.selectbox("Strategy", ["own", "s1", "s2", "s3", "s4"], key="add_slot",
                         format_func=lambda s: "My own (no strategy)" if s == "own" else
                         f"{S.SLOTS[s]['name']} ({S.SLOTS[s]['who']})")
            slot = st.session_state.add_slot
            if slot == "own":
                st.text_input("Ticker", key="add_tk_own", placeholder="AAPL, BTC-USD, EUR/USD…")
                tk = (st.session_state.get("add_tk_own") or "").upper()
            else:
                opts = list((MARKETS_ORIG if st.session_state.mode == "orig" and slot in MARKETS_ORIG
                             else MARKETS)[slot])
                st.selectbox("What", opts, key="add_tk")
                tk = st.session_state.add_tk
            st.radio("Side", ["Buy", "Sell short"], key="add_side", horizontal=True)
            if tk in ("EUR/USD", "USD/JPY"):
                st.radio("Size in", ["lots", "units"], key="add_unit", horizontal=True)
            st.number_input("How many", min_value=0.0, format="%.4f", key="add_q")
            st.number_input("At what price", min_value=0.0, format="%.5f", key="add_p")
            st.date_input("When", key="add_day", max_value=D.now_utc().date())
            st.button("Add", type="primary", on_click=cb_add, width="stretch")
            if st.session_state.get("add_msg"):
                st.caption(st.session_state.add_msg)
    with b:
        ics, n = M.reminders(cards, now)
        st.download_button(f"Add {n} reminder{'s' if n != 1 else ''} to my calendar", ics, "market-desk.ics",
                           "text/calendar", icon=":material/notifications_active:", width="stretch", disabled=not n,
                           on_click="ignore")
        st.caption("Your phone's calendar alerts you 10 minutes before and on time, even with the app closed. "
                   "Download again after new trades.")

    hidden = fol["hidden"]
    if hidden:
        with st.expander(f"Bought one of these before? ({len(hidden)})"):
            st.caption("The strategies hold these from earlier signals. They stay off the guide unless you own one.")
            for c in hidden:
                x, y = st.columns([3, 1], vertical_alignment="center")
                x.markdown(f"**{c['ticker']}** · {filter_name(c['slot'])} · the strategy holds it")
                with y:
                    own_popover(c, uid_of(c, used))
    skipped = fol.get("skipped") or []
    if skipped:
        with st.expander(f"Skipped ({len(skipped)})"):
            for c in skipped:
                x, y = st.columns([3, 1], vertical_alignment="center")
                x.markdown(f"**{c['ticker']}** · {filter_name(c['slot'])} · {md_safe(c['headline'])}")
                y.button("Undo", key=f"us-{uid_of(c, used)}", on_click=cb_undo, args=(c["key"],), type="tertiary",
                         icon=":material/undo:")

    if closed:
        st.html('<div class="md"><div class="md-h" style="font-size:30px">Closed.</div></div>')
        rows = sorted(closed, key=lambda t: t.get("exit_at") or "", reverse=True)[:12]
        lines = []
        for t in rows:
            pl = M.closed_pl(t)
            pct = (t["exit_price"] / t["price"] - 1) * 100 * t["side"]
            col = GREEN if pct >= 0 else RED
            lines.append(f'<div><span>{when_str(M.ts(t["exit_at"]), tz, now)}</span>{esc(t["ticker"])} · '
                         f'{esc(M._qty_word(t, t["qty"]))} · {S.px_text(t["price"])} → {S.px_text(t["exit_price"])} '
                         f'<b style="color:{col}">{(usd(pl, True) + " ") if pl is not None else ""}({round(pct, 2) + 0:+.2f}%)'
                         f'</b></div>')
        st.html('<div class="md md-log">' + "".join(lines) + "</div>")
    if m["log"]:
        st.html('<div class="md"><div class="md-h" style="font-size:30px">Activity.</div></div>')
        st.html('<div class="md md-log">' + "".join(
            f'<div><span>{when_str(M.ts(e["at"]), tz, now)}</span>{esc(e["text"])}</div>' for e in m["log"][:15])
            + "</div>")

    st.html('<div class="md"><div class="md-h" style="font-size:30px">Keep it safe.</div><div class="md-lead">'
            'Your trades are saved in this browser on this device. A backup moves them to another phone or '
            'computer.</div></div>')
    if st.session_state.get("mem_error"):
        st.warning("This browser blocks saving, so your trades last only until you close the page. Download a "
                   "backup to keep them.")
    if m["trades"]:
        st.download_button("Download my trades (spreadsheet)", trades_csv(m), "market-desk-trades.csv", "text/csv",
                           icon=":material/table_view:", width="stretch", on_click="ignore",
                           help="Every trade you told the app about, with prices, dates and profit or loss. Opens "
                                "in Excel, Numbers or Google Sheets.")
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        st.download_button("Download backup", json.dumps(m, indent=1), "market-desk-backup.json", "application/json",
                           icon=":material/download:", width="stretch", on_click="ignore")
    with c2:
        up = st.file_uploader("Restore a backup", type=["json"], label_visibility="collapsed")
        if up is not None:
            try:
                st.session_state.restore_raw = json.loads(up.getvalue().decode("utf-8", "replace"))
                st.button("Restore this backup", on_click=cb_restore, type="primary", width="stretch")
            except ValueError:
                st.error("That file isn't a Market Desk backup.")
    with c3:
        with st.popover("Forget everything", icon=":material/delete_forever:", width="stretch"):
            st.write("This removes every trade, choice and note from this browser.")
            st.button("Yes, forget everything", type="primary", on_click=cb_forget, width="stretch")


# ------------------------------------------------------------------------------------------------ ask

def positions_text(fol, guides, tz, now):
    opens = M.open_trades(mem())
    if not opens:
        return ""
    px = trade_prices(opens, guides)
    out = []
    for t in opens:
        state, text = fol["status"].get(t["id"], ("hold", ""))
        pl, pct = M.money_pl(t, px.get(t["id"]))
        strat = f"strategy {S.SLOTS[t['slot']]['n']} ({S.SLOTS[t['slot']]['short']})" if t["slot"] else "own trade"
        out.append(f"- {t['ticker']}: {'short ' if t['side'] < 0 else ''}{M._qty_word(t, t['qty'])} at "
                   f"{S.px_text(t['price'])} since {when_str(M.ts(t['at']), tz, now)}, {strat}; now "
                   f"{S.px_text(px.get(t['id'])) if px.get(t['id']) else 'unknown'}"
                   + (f", {usd(pl, True)}" if pl is not None else "") + (f" ({round(pct, 2) + 0:+.2f}%)" if pct is not None else "")
                   + f"; {STATUS[state][0]}: {text}")
    return "\n".join(out)


def context_text(cards, fol, guides, slots, money, tz, now):
    m = mem()
    is_us, _ = us_open(now)
    names = ", ".join(f"{S.SLOTS[s]['n']} {S.SLOTS[s]['short']}" for s in slots)
    lines = [f"Now: {local(now, tz):%A %-d %B %Y, %-I:%M %p} ({tz}). US stocks {'open' if is_us else 'closed'}; "
             f"forex {'open' if fx_open(now) else 'closed'}.",
             f"Money: {S.money_text(money)}, split equally across {len(slots)} strategies ({names or 'none'}): "
             f"{S.money_text(money / max(len(slots), 1))} each. Fractional shares "
             f"{'on' if st.session_state.frac else 'off'}; borrowing {'on' if st.session_state.lev else 'off'}; "
             f"strategies 3 and 4 on {'stock-app ETFs' if st.session_state.mode == 'etf' else 'the original CFD markets'}.",
             "", "The guide's instructions now, most urgent first:"]
    for c in cards:
        w = "" if c["when"] is None else f" [{c['when_text'] or 'at'} {when_str(c['when'], tz, now)}]"
        you = {"bought": " (user bought it)", "skipped": " (user skipped it)", "mine": " (user's position)",
               "out": " (user's position: the rules are out)", "unknown": " (user hasn't said if they own it)"}.get(
            c.get("mem"), "")
        lines.append(f"- Strategy {c['n']} {S.SLOTS[c['slot']]['short']} · {STATE[c['kind']]} {c['verb']}: "
                     f"{c['headline']} — {c['sub']}{w}{you}")
    pos = positions_text(fol, guides, tz, now)
    lines += ["", "The user's open trades:", pos or "- none"]
    closed = sorted(M.closed_trades(m), key=lambda t: t.get("exit_at") or "", reverse=True)[:5]
    if closed:
        lines += ["", "Recently closed:"] + [
            f"- {t['ticker']} {M._qty_word(t, t['qty'])}: {S.px_text(t['price'])} -> {S.px_text(t['exit_price'])} "
            f"({when_str(M.ts(t['exit_at']), tz, now)})" for t in closed]
    if m["log"]:
        lines += ["", "Recent activity:"] + [f"- {when_str(M.ts(e['at']), tz, now)}: {e['text']}" for e in m["log"][:6]]
    return "\n".join(lines)


def new_chat():
    st.session_state.chat = []
    st.session_state.api_msgs = []


def md_safe(t):
    return t.replace("$", "\\$")


def ask_view(cards, fol, guides, slots, money, tz, now):
    ss = st.session_state
    ss.setdefault("chat", [])
    ss.setdefault("api_msgs", [])
    key = api_key()
    orb = st.empty()
    orb.html('<div class="md md-orbwrap">' + L.ORB.format(busy="") + '<div class="md-orbt">Ask anything.</div>'
             '<div class="md-orbs">About the market, the four strategies, or your own trades. It sees what the '
             'guide sees and what you hold, and it can look up live prices and the news.</div></div>')
    if not key:
        st.html('<div class="md md-keynote"><b>Turn on the assistant.</b> It runs on Claude and needs an Anthropic '
                'API key. In Streamlit Community Cloud open your app\'s <b>Settings → Secrets</b> and add '
                '<code>ANTHROPIC_API_KEY = "sk-ant-…"</code>. Until then it answers a few questions from the guide '
                'itself: what to do now, what you own, and how each strategy works.</div>')

    def pick():
        ss.pending_q = ss.get("suggest")
        ss.suggest = None

    st.pills("Try", SUGGEST, key="suggest", on_change=pick, label_visibility="collapsed")
    for msg in ss.chat:
        with st.chat_message(msg["role"], avatar=":material/auto_awesome:" if msg["role"] == "assistant" else None):
            st.markdown(md_safe(msg["text"]))
            if msg.get("note"):
                st.caption(msg["note"])
            if msg.get("sources"):
                st.html('<div class="md md-src">Sources: ' + "".join(
                    f'<a href="{esc(u)}" target="_blank">{esc(t[:60])}</a>' for t, u in msg["sources"][:6]) + "</div>")
    q = st.chat_input("Ask about the market, a strategy, or your trades")
    q = q or ss.pop("pending_q", None)
    if ss.chat:
        st.button("New chat", icon=":material/refresh:", type="tertiary", on_click=new_chat)
    if not q:
        return
    ss.chat.append({"role": "user", "text": q})
    with st.chat_message("user"):
        st.markdown(md_safe(q))
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        box = st.empty()
        if not key:
            ans = A.offline(q, cards, positions_text(fol, guides, tz, now),
                            f"With {S.money_text(money)}, the guide says:",
                            lambda c: "now" if c["when"] is None or due(c, now) else
                            f"{c['when_text'] or 'At'} {when_str(c['when'], tz, now)}".strip())
            ans = ans or ("I can answer that once the assistant is turned on (it needs an Anthropic API key in the "
                          "app's secrets). Without it I can tell you what to do now, what you own, and how each "
                          "strategy works.")
            box.markdown(md_safe(ans))
            ss.chat.append({"role": "assistant", "text": ans})
            return
        orb.html('<div class="md md-orbwrap">' + L.ORB.format(busy=" busy") + '<div class="md-orbt">Thinking…</div>'
                 '</div>')
        box.html(L.DOTS)
        ss.api_msgs.append(A.user_turn(context_text(cards, fol, guides, slots, money, tz, now), q))
        text, status, note, sources, last = "", "", "", [], 0.0
        for kind, val in A.reply(key, ss.api_msgs):
            if kind == "text":
                text += val
            elif kind == "break" and text and not text.endswith("\n"):
                text += "\n\n"
            elif kind == "status":
                status = val
            elif kind in ("note", "error"):
                note = val
            elif kind == "sources":
                sources = val
            if time.time() - last > 0.06:
                last = time.time()
                if text:
                    box.markdown(md_safe(text) + " ▍")
                else:
                    box.html(f'{L.DOTS}<span class="md-status-line">{esc(status)}</span>' if status else L.DOTS)
        box.markdown(md_safe(text) if text else "")
        if note:
            st.caption(note)
        if sources:
            st.html('<div class="md md-src">Sources: ' + "".join(
                f'<a href="{esc(u)}" target="_blank">{esc(t[:60])}</a>' for t, u in sources[:6]) + "</div>")
        if not text and not note:
            note = "No answer came back. Try again."
        ss.chat.append({"role": "assistant", "text": text, "note": note, "sources": sources})
        if note and not text:                    # nothing useful: don't keep a broken turn in the conversation
            ss.api_msgs = ss.api_msgs[:-1] if ss.api_msgs and ss.api_msgs[-1]["role"] == "user" else ss.api_msgs
    orb.html('<div class="md md-orbwrap">' + L.ORB.format(busy="") + '<div class="md-orbt">Ask anything.</div>'
             '</div>')


# ------------------------------------------------------------------------------------------------ page

for k, v in (("money_val", 91000.0), ("money_text", "$91,000"), ("slots", list(S.SLOTS)), ("mode", "etf"),
             ("lev", False), ("frac", True), ("shorts", False), ("refresh", 15), ("tz_name", "Your device"), ("stocks", list(STOCKS)),
             ("view", "Guide"), ("mem", M.fresh()), ("mem_ready", False)):
    st.session_state.setdefault(k, v)
st.session_state["_full_run"] = time.time()

# memory: read once from the browser (the keeper, mounted at the end of the page, sends it), then saved there after
# every change. The keeper goes last: a component that reruns the page early makes Streamlit forget what the other
# controls show.
got = st.session_state.get("keeper")
loaded = (got.get("loaded") if hasattr(got, "get") else getattr(got, "loaded", None)) if got is not None else None
if not st.session_state.mem_ready and loaded is not None:
    adopt(loaded)
if st.session_state.mem_ready and mem().get("settings") != settings_now():
    mem()["settings"] = settings_now()
    M.touch(mem())


def keep():
    _, keeper = components()
    keeper(key="keeper", data={"have": st.session_state.mem_ready,
                               "save": mem() if st.session_state.mem_ready else None},
           default={"loaded": None}, on_loaded_change=lambda: None)


def owner_hash():
    """The owner's secret (OWNER_KEY in the app's Secrets), hashed; None when not set."""
    try:
        k = st.secrets.get("OWNER_KEY")
    except Exception:
        k = None
    k = k or os.environ.get("OWNER_KEY")
    return hashlib.sha256(f"market-desk|{k}".encode()).hexdigest() if k and len(str(k)) >= 8 else None


def is_owner():
    """The owner opens the app once with ?owner=<OWNER_KEY>; this browser remembers it and skips the terms."""
    h = owner_hash()
    if not h:
        return False
    given = st.query_params.get("owner")
    if given is not None:
        del st.query_params["owner"]
        if hashlib.sha256(f"market-desk|{given}".encode()).hexdigest() == h and mem().get("owner") != h:
            mem()["owner"] = h
            M.note(mem(), "This browser is the owner's: the terms screen is skipped", "info")
            M.touch(mem())
    return mem().get("owner") == h


if not st.session_state.mem_ready:
    # the first moment: wait for the browser's memory (it also says whether you already agreed to the terms)
    st.html('<div class="md md-splash"><span class="md-logo"></span><div>Market Desk</div></div>')
    with st.container(key="slow"):
        st.button("Taking a while? Continue", on_click=cb_continue, type="tertiary")
    keep()
    st.stop()

OWNER = is_owner()                              # before saving, so the owner mark is stored at once
KEEP_EARLY = st.session_state.mem_ready         # saving: first thing, so a change is stored even if the page closes
if KEEP_EARLY:
    keep()


@st.dialog("Terms of Service", width="large")
def terms_dialog():
    st.markdown(md_safe(LG.TERMS))


@st.dialog("Parental Consent Terms", width="large")
def parent_dialog():
    st.markdown(md_safe(LG.PARENT_TERMS))


@st.dialog("Privacy Policy", width="large")
def privacy_dialog():
    st.markdown(md_safe(LG.PRIVACY))


def cb_parent_agree():
    name = (st.session_state.get("guardian_name") or "").strip()
    mem()["terms"] = {"version": LG.VERSION, "at": M.iso(D.now_utc()), "who": "parent", "guardian": name[:80]}
    M.note(mem(), "A parent or guardian agreed to the Parental Consent Terms", "info")
    M.touch(mem())


def gate_page(p):
    st.session_state.gate = p


def legal_expanders(parent=False):
    if parent:
        with st.expander("Read the Parental Consent Terms"):
            st.markdown(md_safe(LG.PARENT_TERMS))
    with st.expander("Read the Terms of Service"):
        st.markdown(md_safe(LG.TERMS))
    with st.expander("Read the Privacy Policy"):
        st.markdown(md_safe(LG.PRIVACY))


def gate_head(title, lead, points):
    st.html(f'<div class="md md-gate"><div class="md-h">{esc(title)}</div><div class="md-lead">{esc(lead)}</div><ul>'
            + "".join(f"<li>{esc(x)}</li>" for x in points) + '</ul></div>')


if not OWNER and (mem().get("terms") or {}).get("version") != LG.VERSION:
    page = st.session_state.get("gate", "main")
    if page == "parent":
        gate_head("For parents and guardians.", "Your child asked to use Market Desk. Please read this and decide.",
                  LG.PARENT_SUMMARY)
        with st.container(key="gate"):
            legal_expanders(parent=True)
            st.text_input("Parent or guardian's full name", key="guardian_name", max_chars=80,
                          help="Saved only in this browser, as your record of consent.")
            ok = st.checkbox("I am this user's parent or legal guardian, I am 18 or older, they are at least 13, and I "
                             "agree to the Parental Consent Terms, the Terms of Service and the Privacy Policy for "
                             "myself and on their behalf.", key="parent_box")
            named = len((st.session_state.get("guardian_name") or "").strip()) >= 3
            with st.container(horizontal=True, gap="small"):
                st.button("I give permission", type="primary", disabled=not (ok and named), on_click=cb_parent_agree)
                st.button("I don't give permission", on_click=gate_page, args=("declined",))
            st.button("Back", type="tertiary", icon=":material/arrow_back:", on_click=gate_page, args=("main",))
    elif page in ("declined", "young"):
        gate_head("Market Desk isn't available.",
                  "No one under 13 may use Market Desk." if page == "young" else
                  "Market Desk can only be used after agreeing to its terms.",
                  ["You can close this page. Nothing was saved."])
        with st.container(key="gate"):
            st.button("Back", type="tertiary", icon=":material/arrow_back:", on_click=gate_page, args=("main",))
    else:
        gate_head("Before you start.", "Please read and agree to how Market Desk works.", LG.SUMMARY)
        with st.container(key="gate"):
            legal_expanders()
            age = st.radio("How old are you?", ["18 or older", "13 to 17", "Under 13"], key="gate_age",
                           horizontal=True)
            if age == "18 or older":
                ok = st.checkbox("I am 18 or older, and I have read and agree to the Terms of Service and the Privacy "
                                 "Policy.", key="terms_box")
                with st.container(horizontal=True, gap="small"):
                    st.button("Agree and continue", type="primary", disabled=not ok, on_click=cb_agree)
                    st.button("I don't agree", on_click=gate_page, args=("declined",))
            elif age == "13 to 17":
                st.caption("You can use Market Desk only if a parent or legal guardian agrees. Hand the phone to them "
                           "for the next step.")
                st.button("Continue to the parent page", type="primary", icon=":material/family_restroom:",
                          on_click=gate_page, args=("parent",))
            else:
                st.button("Continue", type="primary", on_click=gate_page, args=("young",))
    st.stop()

now = D.now_utc()
tz = zone()
is_us, us_close = us_open(now)
us_txt = (f"US stocks open · closes {local(us_close, tz):%-I:%M %p}" if is_us else
          f"US stocks closed · opens {when_str(S.next_us(now, 9, 30), tz, now)}")
fx_txt = f"Forex {'open · closes' if fx_open(now) else 'closed · opens'} {when_str(fx_change(now), tz, now)}"
today_txt = f"{local(now, tz):%A, %B %-d}"
st.html(f'<div class="md md-top"><div class="md-brand"><span class="md-logo"></span>Market Desk'
        f'<span class="md-today">{esc(today_txt)}</span></div>'
        f'<div class="md-status"><span class="md-pill"><span class="md-dot{"" if is_us else " off"}"></span>'
        f'{esc(us_txt)}</span><span class="md-pill"><span class="md-dot{"" if fx_open(now) else " off"}"></span>'
        f'{esc(fx_txt)}</span></div></div>')
tape_box = st.empty()
hero_box = st.container()

with st.container(key="controls"):
    a, b, c = st.columns([1.35, 2.05, 0.6], vertical_alignment="center")
    with a:
        st.text_input("Your money (US$)", key="money_text", on_change=on_money, placeholder="Any amount from $1",
                      help="Type any amount from $1, e.g. 25, $1,250.50 or 10k.")
        st.pills("Quick amounts", list(PRESETS), key="preset", on_change=on_preset, label_visibility="collapsed")
        if st.session_state.get("money_bad"):
            st.caption(":red[Type an amount of $1 or more, like 25 or 1,250.]")
    with b:
        with st.container(key="follow"):
            st.pills("Strategies to follow", list(S.SLOTS), selection_mode="multi", key="slots",
                     format_func=filter_name,
                     help="Tap to follow or stop following. 1 Settlement-Day FX Timing · 2 Three-Average Trend · "
                          "3 Close-Location Swing · 4 Opening-Range Breakout. How each decides is at the bottom of "
                          "the page.")
    with c:
        with st.popover("Settings", icon=":material/tune:", width="stretch"):
            st.toggle("Fractional shares", key="frac",
                      help="On: buy any slice of a share, even $1 worth (most stock apps allow it). Off: whole "
                           "shares only.")
            st.radio("Markets for strategies 3 and 4", ["etf", "orig"], key="mode", horizontal=True,
                     format_func=lambda m: "Stock app" if m == "etf" else "Original",
                     help="Stock app: SPY, EWJ and GLD, what a stock app can buy. Original: the index and gold "
                          "contracts the rules were written for (needs a CFD broker).")
            st.toggle("Allow borrowing (margin)", key="lev",
                      help="Off: no instruction ever uses more than the money you entered. On: the rules' full "
                           "sizes, often above 1x your money.")
            st.toggle("Show short trades", key="shorts",
                      help="Off: the guide only tells you to sell something you bought. On: it also shows short "
                           "trades (sell first, buy back later, a bet on a fall). Many stock apps don't allow them.")
            st.select_slider("Price refresh", options=[5, 10, 15, 30, 60], key="refresh",
                             format_func=lambda s: f"{s} s")
            st.selectbox("Time zone", list(ZONES), key="tz_name")
            st.caption("Tip: on a phone, Share → Add to Home Screen opens Market Desk like an app. Your view, "
                       "filter and settings are remembered on this device.")
            if st.button("Reload everything", width="stretch"):
                st.cache_data.clear()
                D.clear_cache()
                st.rerun()
    slots = [s for s in S.SLOTS if s in (st.session_state.slots or [])]
    money = float(st.session_state.money_val or 0)
    each = money / max(len(slots), 1)
    tzname = (st.session_state.tz_name if st.session_state.tz_name != "Your device"
              else tz.split("/")[-1].replace("_", " "))
    split = (f"Split equally: {S.money_text(each)} for each of {len(slots)} strategies" if len(slots) > 1 else
             f"{S.money_text(money)} on one strategy" if slots else "Pick a strategy to follow")
    st.html(f'<div class="md md-split">{split} · {"fractional shares" if st.session_state.frac else "whole shares"}'
            f' · borrowing {"on" if st.session_state.lev else "off"} · times in {esc(tzname)} time</div>')

if not slots or money < 1:
    with hero_box:
        hero([], tz, now, empty=True)
    guides, cards, fol = {}, [], {"cards": [], "hidden": [], "skipped": [], "status": {}}
else:
    with hero_box:
        first = not st.session_state.get("shown_once")
        with (st.spinner("Reading live prices and following the rules…") if first else contextlib.nullcontext()):
            guides = all_guides(slots, st.session_state.mode, money, st.session_state.lev, tz, st.session_state.frac)
        st.session_state.shown_once = True
        now = D.now_utc()
        fol = hide_shorts(M.follow(mem(), guides, slots, now))
        cards = sorted(fol["cards"], key=lambda c: priority(c, now))
        hero(cards, tz, now)

n_mine = len(M.open_trades(mem()))
with st.container(key="navbar"):
    st.segmented_control("View", VIEWS, key="view", label_visibility="collapsed",
                         format_func=lambda v: f"Mine · {n_mine}" if v == "Mine" and n_mine else v)
view = st.session_state.view or "Guide"
if st.session_state.get("last_view") != view:
    st.session_state.last_view = view
    st.session_state.drawn = 0
badges = badges_by_ticker(cards, tz, now)
refresh = int(st.session_state.refresh)

if view == "Guide":
    st.html('<div class="md"><div class="md-h">The guide. <span class="md-g">Live.</span></div>'
            '<div class="md-lead">Every instruction from the strategies you follow, worked out on live prices and '
            'sized to your money. Tell it what you buy and it follows your trades. Most urgent first.</div></div>')
    if slots:
        opts = ["all"] + list(slots)
        if st.session_state.get("gfilter") not in opts:
            st.session_state.gfilter = "all"
        with st.container(key="gfilterbox"):
            st.segmented_control("Show on the guide", opts, key="gfilter",
                                 format_func=lambda s: "All" if s == "all" else S.SLOTS[s]["who"],
                                 help="Only changes what this page shows. To stop following a strategy, use "
                                      "Strategies to follow at the top.")
        pick = st.session_state.gfilter or "all"
        shown = cards if pick == "all" else [c for c in cards if c.get("slot") == pick]
        agenda(shown, tz, now)
        doing = [c for c in shown if c["kind"] != "wait" or c.get("mem")]
        waiting = [c for c in shown if c["kind"] == "wait" and not c.get("mem")]
        used_g = set()
        if doing:
            render_cards(doing, tz, now, summary_of=shown, used=used_g)
        elif shown:
            st.html('<div class="md md-keynote">Nothing to do right now. Below is what each strategy is waiting '
                    'for.</div>')
        else:
            st.html(f'<div class="md md-keynote">Nothing from {esc(filter_name(pick))} right now.</div>')
        if waiting:
            with st.expander(f"Waiting for the right moment ({len(waiting)})", expanded=not doing,
                             icon=":material/hourglass_empty:"):
                render_cards(waiting, tz, now, summary=False, used=used_g)
        errors_and_notes(guides, slots if pick == "all" else [pick])
        off = [c for c in fol.get("shorts") or [] if pick == "all" or c.get("slot") == pick]
        if off:
            st.caption(f"{len(off)} short trade{'s' if len(off) != 1 else ''} hidden (sell first, buy back later). "
                       "The guide only says sell for things you bought. Settings → Show short trades to see them.")
elif view in ("Stocks", "Forex"):
    fx = view == "Forex"
    group_slots = [s for s in slots if S.SLOTS[s]["group"] == ("forex" if fx else "stocks")]
    lead = (f"Major currency pairs, refreshed every {refresh} seconds. Badges show what the guide says."
            if fx else f"Your watch list, refreshed every {refresh} seconds. Badges show what the guide says.")
    st.html(f'<div class="md"><div class="md-h"><span class="md-g">{"Live forex." if fx else "Live stocks."}</span>'
            f'</div><div class="md-lead">{lead}</div></div>')
    find_stock(tz)
    if fx:
        tickers = list(FOREX)
    else:
        with st.popover("Edit watch list", icon=":material/edit:"):
            st.multiselect("Tickers", sorted(set(STOCKS) | set(st.session_state.stocks) | set(STOCK_NAMES)),
                           key="stocks", accept_new_options=True, help="Type any Yahoo Finance ticker, e.g. NFLX.")
        tickers = list(dict.fromkeys(t.strip().upper() for t in st.session_state.stocks if t.strip()))

    def live_prices():
        n = D.now_utc()
        q = snap(tuple(tickers), int(time.time() // refresh))
        first = st.session_state.get("drawn", 0) == 0
        st.session_state.drawn = st.session_state.get("drawn", 0) + 1
        tiles(q, tickers, badges, fx, n, first)
        have = [t for t in tickers if t in q]
        if not have:
            st.caption("No prices right now; trying again shortly.")
            return
        key = f"pick_{view}"
        if st.session_state.get(key) not in have:
            st.session_state[key] = next((t for t in have if t in badges), have[0])
        st.pills("Chart", have, key=key, format_func=label_of, label_visibility="collapsed")
        pick = st.session_state.get(key) or have[0]
        chart(pick, q.get(pick), badges.get(pick, []), tz, fx)

    st.fragment(run_every=refresh)(live_prices)()
    gcards = [c for c in cards if c["slot"] in group_slots]
    if group_slots:
        st.html('<div class="md"><div class="md-h" style="font-size:34px;margin-top:40px">What the guide says.</div>'
                '</div>')
        render_cards(gcards, tz, now, summary=False)
    else:
        st.caption("Follow strategy 1 to see forex instructions here." if fx else
                   "Follow strategy 2, 3 or 4 to see stock instructions here.")
elif view == "Mine":
    mine_view(fol, guides, tz, now, cards)
else:
    ask_view(cards, fol, guides, slots, money, tz, now)

if view != "Ask":
    rules = "".join(f'<div><h4>{s["n"]} · {esc(s["name"])}</h4><ol>'
                    f'{"".join(f"<li>{esc(r)}</li>" for r in s["rules"])}</ol></div>' for s in S.SLOTS.values())
    st.html(f'<div class="md md-foot"><h3>How the guide decides.</h3><div class="md-rules">{rules}</div>'
            f'<div class="md-fine">Market Desk tells you what to do; it never places orders and never asks for a '
            f'login. Prices come from Yahoo Finance and Dukascopy and run from a few seconds to a few minutes behind '
            f'the market. Each strategy runs its original rule file on these prices; an instruction appears only when '
            f'that file would act. Your trades are kept in this browser, not on a server.</div></div>')

# the ticker tape last, so it never holds up the rest of the page
tq = snap(tuple(TAPE), int(time.time() // 60))
items = "".join(f'<span><b>{esc(n)}</b>{fmt_px(float(tq[t]["price"]), t)} <span style="color:'
                f'{GREEN if tq[t]["chg"] >= 0 else RED}">{tq[t]["chg"]:+.2f}%</span></span>'
                for t, n in TAPE.items() if t in tq and tq[t]["chg"] == tq[t]["chg"])
if items:
    tape_box.html(f'<div class="md md-tape"><div class="run">{items}{items}</div></div>')




@st.fragment(run_every=60)
def heartbeat():
    """Re-run the whole page about once a minute so the guide follows new prices."""
    if time.time() - st.session_state.get("_full_run", 0) > 50:
        st.rerun()


st.html('<div class="md md-disclaim">This is not financial advice or an instruction to buy or sell. These are '
        'strategies based on their creators\' knowledge; any trade you make is your own decision.</div>')
with st.container(key="legal", horizontal=True, horizontal_alignment="center", gap="small"):
    if st.button("Terms of Service", type="tertiary"):
        terms_dialog()
    if st.button("Privacy Policy", type="tertiary"):
        privacy_dialog()
    if st.button("Parental Consent", type="tertiary"):
        parent_dialog()

if view != "Ask":
    heartbeat()
