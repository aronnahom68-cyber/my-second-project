"""Market Desk: live stocks, live forex, and a guide that follows four trading strategies.

It never trades and never asks for a broker login. It reads live prices, runs each strategy's own rule file on them,
and says what to do with the money you enter: buy, sell, hold or wait, how much, and when.
"""
import base64
import html
import time
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from core import data as D
from core import strategies as S

st.set_page_config(page_title="Market Desk", page_icon="◉", layout="wide", initial_sidebar_state="collapsed")

GREEN, RED, YELLOW, TEAL, BLUE, MUTED = "#30d158", "#ff453a", "#ffd60a", "#64d2ff", "#2997ff", "#8e8e93"
VERB = {"BUY": GREEN, "SELL": RED, "HOLD": TEAL, "WAIT": MUTED}
STOCKS = ["SPY", "QQQ", "EWJ", "GLD", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD"]
STOCK_NAMES = {"SPY": "S&P 500 ETF", "QQQ": "Nasdaq 100 ETF", "EWJ": "Japan ETF", "GLD": "Gold ETF", "AAPL": "Apple",
               "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon", "GOOGL": "Alphabet", "META": "Meta",
               "TSLA": "Tesla", "AMD": "AMD", "^GDAXI": "DAX 40 index", "DIA": "Dow Jones ETF", "IWM": "Russell 2000 ETF"}
FOREX = {"EURUSD=X": ("EUR/USD", "Euro · US dollar"), "JPY=X": ("USD/JPY", "US dollar · Japanese yen"),
         "GBPUSD=X": ("GBP/USD", "British pound · US dollar"), "AUDUSD=X": ("AUD/USD", "Australian dollar · US dollar"),
         "CAD=X": ("USD/CAD", "US dollar · Canadian dollar"), "CHF=X": ("USD/CHF", "US dollar · Swiss franc"),
         "NZDUSD=X": ("NZD/USD", "New Zealand dollar · US dollar"), "EURJPY=X": ("EUR/JPY", "Euro · Japanese yen")}
YAHOO = {"EUR/USD": "EURUSD=X", "USD/JPY": "JPY=X", "DAX": "^GDAXI"}        # guide ticker -> Yahoo symbol
ZONES = {"Your device": None, "New York": "America/New_York", "Chicago": "America/Chicago",
         "Denver": "America/Denver", "Los Angeles": "America/Los_Angeles", "London": "Europe/London",
         "Frankfurt": "Europe/Berlin", "Tokyo": "Asia/Tokyo", "Sydney": "Australia/Sydney", "UTC": "UTC"}
PREP_EVERY = {"s1": 120, "s2": 120, "s3": 120, "s4": 60}                   # seconds between price downloads
ORDER = {"act": 0, "ready": 1, "hold": 2, "wait": 3}
STATE = {"act": "Scheduled", "ready": "Get ready", "hold": "Holding", "wait": "Waiting"}
esc = html.escape


def svg_img(svg, cls="", w=None, h=None):
    """st.html removes inline <svg>, so drawings go in as images."""
    size = (f' width="{w}"' if w else "") + (f' height="{h}"' if h else "")
    return (f'<img class="{cls}"{size} alt="" src="data:image/svg+xml;base64,'
            f'{base64.b64encode(svg.encode()).decode()}">')


CLOCK = svg_img('<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" '
                'stroke="#86868b" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/>'
                '<path d="M12 7v5l3 2"/></svg>', w=15, h=15)

# ------------------------------------------------------------------------------------------------ look

st.html("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@200;400;500;600;700;800&display=swap');
:root{--text:#f5f5f7;--muted:#86868b;--card:#1c1c1e;--line:rgba(255,255,255,.07);
 --font:-apple-system,BlinkMacSystemFont,"SF Pro Display","SF Pro Text",Inter,"Helvetica Neue",Arial,sans-serif}
.stApp{background:radial-gradient(1100px 520px at 50% -180px,rgba(41,151,255,.13),transparent 62%),#000}
.stApp p, .stApp label, .stApp input, .stApp button p, .stApp li, .md{font-family:var(--font);
 -webkit-font-smoothing:antialiased}
#MainMenu, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], footer{display:none!important}
[data-testid="stMainBlockContainer"]{max-width:1160px;padding-top:1rem;padding-bottom:3rem}
div[data-stale="true"], .stale-element{opacity:1!important;transition:none!important}
.md-top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;color:var(--text)}
.md-brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:17px;letter-spacing:-.01em}
.md-logo{width:22px;height:22px;border-radius:7px;
 background:conic-gradient(from 200deg,#2997ff,#a259ff,#ff375f,#ff9f0a,#30d158,#2997ff)}
.md-status{display:flex;gap:8px;flex-wrap:wrap}
.md-pill{display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;
 background:rgba(255,255,255,.06);color:#c7c7cc;font-size:13px}
.md-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#30d158;animation:mdpulse 2s infinite}
.md-dot.off{background:#636366;animation:none}
@keyframes mdpulse{0%{box-shadow:0 0 0 0 rgba(48,209,88,.55)}70%{box-shadow:0 0 0 9px rgba(48,209,88,0)}
 100%{box-shadow:0 0 0 0 rgba(48,209,88,0)}}
.md-h{font-size:clamp(34px,5vw,56px);font-weight:700;letter-spacing:-.035em;line-height:1.05;margin:46px 0 10px;
 color:var(--text)}
.md-g{background:linear-gradient(90deg,#2997ff,#a259ff 50%,#ff375f);-webkit-background-clip:text;
 background-clip:text;color:transparent}
.md-lead{font-size:19px;color:var(--muted);max-width:700px;line-height:1.45;margin:0 0 24px}
.md-sum{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 18px}
.md-sum span{padding:7px 14px;border-radius:999px;background:var(--card);color:#d1d1d6;font-size:14px}
.md-sum b{font-weight:700;margin-right:4px;color:#fff}
.md-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}
.md-card{position:relative;overflow:hidden;background:var(--card);border-radius:22px;padding:22px 22px 18px;
 border:1px solid rgba(255,255,255,.06);transition:transform .25s ease,box-shadow .25s ease,border-color .25s}
.md-card:hover{transform:translateY(-3px);box-shadow:0 18px 40px rgba(0,0,0,.6);border-color:rgba(255,255,255,.15)}
.md-card .bar0{position:absolute;left:0;right:0;top:0;height:3px}
.md-row{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px}
.md-chip{font-size:12px;font-weight:700;letter-spacing:.06em;padding:5px 10px;border-radius:999px}
.md-state{font-size:13px;color:var(--muted);margin-left:8px}
.md-strat{font-size:12px;color:var(--muted);font-weight:500;text-align:right}
.md-head{font-size:22px;font-weight:650;letter-spacing:-.02em;color:var(--text);line-height:1.25}
.md-sub{font-size:15px;color:#a1a1a6;margin-top:6px;line-height:1.45}
.md-when{display:flex;align-items:center;flex-wrap:wrap;gap:6px 7px;margin-top:16px;font-size:14px;color:var(--text)}
.md-when .lb{color:var(--muted);white-space:nowrap}
.md-when .tt{white-space:nowrap}
.md-when .cd{margin-left:auto;font-variant-numeric:tabular-nums;color:#c7c7cc;background:rgba(255,255,255,.07);
 padding:3px 9px;border-radius:999px;font-size:12px;white-space:nowrap}
.md-bar{margin-top:14px}
.md-bar .t{height:6px;border-radius:999px;background:rgba(255,255,255,.08);overflow:hidden}
.md-bar .f{height:100%;border-radius:999px}
.md-bar .l{display:flex;justify-content:space-between;flex-wrap:wrap;gap:2px 8px;font-size:12px;color:var(--muted);
 margin-top:6px}
.md-bar .l span{white-space:nowrap}
details.md-more{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}
details.md-more summary{cursor:pointer;color:#2997ff;font-size:14px;list-style:none}
details.md-more summary::-webkit-details-marker{display:none}
details.md-more summary::after{content:"  +";font-weight:600}
details[open].md-more summary::after{content:"  \\2212"}
details.md-more ul{margin:8px 0 0;padding-left:18px;color:#a1a1a6;font-size:13.5px;line-height:1.5}
details.md-more .rk{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.1em;margin-top:12px}
.md-err{background:var(--card);border-radius:22px;padding:20px 22px;color:var(--muted);font-size:14px}
.md-notes{color:#6e6e73;font-size:13px;margin-top:16px;line-height:1.6}
.md-tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}
.md-tile{background:var(--card);border-radius:20px;padding:18px 18px 10px;border:1px solid rgba(255,255,255,.06);
 transition:transform .2s ease,border-color .2s}
.md-tile:hover{transform:translateY(-2px);border-color:rgba(255,255,255,.16)}
.md-tile .top{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.md-tk{font-size:17px;font-weight:700;color:var(--text);letter-spacing:-.01em}
.md-nm{font-size:13px;color:var(--muted);margin-top:1px}
.md-age{font-size:11px;color:var(--muted);white-space:nowrap;display:flex;align-items:center;gap:6px}
.md-px{font-size:27px;font-weight:650;letter-spacing:-.02em;color:var(--text);font-variant-numeric:tabular-nums;
 margin-top:10px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.md-ch{font-size:13px;font-weight:600;padding:3px 8px;border-radius:8px}
.md-badge{display:inline-block;margin:8px 6px 0 0;font-size:11px;font-weight:700;letter-spacing:.03em;
 padding:3px 9px;border-radius:999px}
.md-spark{display:block;width:100%;height:58px;margin-top:8px}
.md-big{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:26px 0 0;color:var(--text)}
.md-big .tk{font-size:22px;font-weight:700}
.md-big .px{font-size:44px;font-weight:650;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.md-big .ch{font-size:18px;font-weight:600}
.md-big .nm{color:var(--muted);font-size:15px}
.md-foot{margin-top:84px;padding-top:30px;border-top:1px solid var(--line)}
.md-foot h3{font-size:28px;font-weight:700;letter-spacing:-.02em;color:var(--text);margin:0 0 22px}
.md-rules{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:26px}
.md-rules h4{font-size:15px;color:var(--text);margin:0 0 8px;font-weight:650}
.md-rules ol{padding-left:18px;color:var(--muted);font-size:13px;line-height:1.55;margin:0}
.md-fine{color:#6e6e73;font-size:12px;margin-top:30px;line-height:1.6}
.st-key-controls{background:#1c1c1e;border-radius:24px;padding:18px 22px 8px;border:1px solid rgba(255,255,255,.06)}
.st-key-money input{font-size:30px!important;font-weight:650!important;letter-spacing:-.02em}
.st-key-money [data-testid="stNumberInputStepUp"], .st-key-money [data-testid="stNumberInputStepDown"]{display:none}
.st-key-view{align-self:center;margin-top:34px}
.st-key-view [role="radiogroup"]{background:#1c1c1e;border-radius:999px;padding:4px;gap:2px}
.st-key-view button{border:none!important;border-radius:999px!important;background:transparent!important;
 padding:7px 26px!important;min-height:0!important;transition:background .2s}
.st-key-view button p{color:#a1a1a6!important;font-weight:500;font-size:15px}
.st-key-view button[aria-checked="true"]{background:#f5f5f7!important}
.st-key-view button[aria-checked="true"] p{color:#000!important;font-weight:600}
.st-key-slots button{border-radius:999px!important}
.md-split{color:var(--muted);font-size:13px;margin:-4px 0 6px}
</style>""")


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
    elif (lt - ln) < pd.Timedelta(days=6):
        d = f"{lt:%A}"
    else:
        d = f"{lt:%a %-d %b}"
    return f"{d} {lt:%-I:%M %p}"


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
    if tk.endswith("=X"):
        return f"{v:,.3f}" if "JPY" in tk else f"{v:,.4f}"
    return f"{v:,.2f}"


def due(c, now):
    return c["kind"] == "act" and c["when"] is not None and c["when"] <= now + pd.Timedelta(minutes=1)


def priority(c, now):
    w = c["when"] if c["when"] is not None else now + pd.Timedelta(days=99)
    return (ORDER[c["kind"]], 0 if due(c, now) else 1, w)


def us_open(now):
    t = S.ny(now)
    o, c = t.normalize() + pd.Timedelta(hours=9, minutes=30), t.normalize() + pd.Timedelta(hours=16)
    return t.weekday() < 5 and o <= t < c, S.utc(c)


def fx_open(now):
    t = S.ny(now)
    wd, h = t.weekday(), t.hour
    return not ((wd == 4 and h >= 17) or wd == 5 or (wd == 6 and h < 17))


def embed(page, height):
    """A small page with its own script (the countdown) in an iframe."""
    if hasattr(st, "iframe"):
        st.iframe(page, height=height)
    else:
        components.html(page, height=height)


def label_of(tk):
    return FOREX[tk][0] if tk in FOREX else tk.replace("^GDAXI", "DAX")


# ------------------------------------------------------------------------------------------------ data (cached)

@st.cache_data(ttl=900, show_spinner=False, max_entries=40)
def prepared(slot, mode, bucket):
    try:
        return S.prepare(slot, mode)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


@st.cache_data(ttl=900, show_spinner=False, max_entries=200)
def guide_for(slot, mode, pbucket, gbucket, money, leverage, tz):
    P = prepared(slot, mode, pbucket)
    if P.get("error"):
        return {"cards": [], "notes": [], "error": P["error"]}
    return S.guide(slot, P, money, leverage, tz)


@st.cache_data(ttl=300, show_spinner=False, max_entries=60)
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


def all_guides(slots, mode, money, leverage, tz):
    t = time.time()
    each = round(money / max(len(slots), 1), 2)
    return {s: guide_for(s, "orig" if s == "s1" else mode, int(t // PREP_EVERY[s]), int(t // 30), each, leverage, tz)
            for s in slots}


# ------------------------------------------------------------------------------------------------ pieces

def card_html(c, tz, now):
    col = VERB.get(c["verb"], MUTED) if c["kind"] != "wait" else MUTED
    is_due = due(c, now)
    state = "Do it now" if is_due else STATE[c["kind"]]
    chip = "GET READY · " + c["verb"] if c["kind"] == "ready" else c["verb"]
    when = ""
    if c["when"] is not None:
        t = "Now" if is_due or c["when_text"] == "Now" else when_str(c["when"], tz, now)
        lb = c["when_text"] if c["when_text"] not in ("", "Now") else ""
        cd = "" if t == "Now" else f'<span class="cd">{countdown(c["when"], now)}</span>'
        when = f'<div class="md-when">{CLOCK}<span class="lb">{esc(lb)}</span><span class="tt">{esc(t)}</span>{cd}</div>'
    bar = ""
    if c["level"] is not None and c["price"]:
        dist = (c["level"] / c["price"] - 1) * 100
        fill = max(4.0, min(100.0, 100 - abs(dist) * 12))
        if c["stop"] is not None and abs(c["level"] - c["stop"]) < 1e-9:
            what = f"Stop {S.px_text(c['level'])}"
        elif c["kind"] == "hold":
            what = f"Exit on a close {c['dir']} {S.px_text(c['level'])}"
        else:
            what = f"Trigger: {c['dir']} {S.px_text(c['level'])}"
        bar = (f'<div class="md-bar"><div class="t"><div class="f" style="width:{fill:.0f}%;background:{col}"></div>'
               f'</div><div class="l"><span>Now {S.px_text(c["price"])}</span><span>{esc(what)} · '
               f'{abs(dist):.1f}% away</span></div></div>')
    why = "".join(f"<li>{esc(w)}</li>" for w in c["why"])
    risks = "".join(f"<li>{esc(r)}</li>" for r in c["risks"])
    more = (f'<details class="md-more"><summary>Why</summary><ul>{why}</ul>'
            f'<div class="rk">What can go wrong</div><ul>{risks}</ul></details>')
    return (f'<div class="md-card"><div class="bar0" style="background:{col}"></div><div class="md-row"><div>'
            f'<span class="md-chip" style="color:{col};background:{rgba(col, .15)}">{esc(chip)}</span>'
            f'<span class="md-state">{state}</span></div><div class="md-strat">{c["n"]} · '
            f'{esc(S.SLOTS[c["slot"]]["short"])}</div></div><div class="md-head">{esc(c["headline"])}</div>'
            f'<div class="md-sub">{esc(c["sub"])}</div>{when}{bar}{more}</div>')


def cards_block(guides, slots, tz, now, summary=True):
    cards = sorted([c for s in slots for c in guides[s]["cards"]], key=lambda c: priority(c, now))
    parts = []
    if summary:
        n = {k: sum(c["kind"] == k for c in cards) for k in ORDER}
        n_due = sum(due(c, now) for c in cards)
        bits = [(n_due, "to do now"), (n["act"] - n_due, "scheduled"), (n["ready"], "to get ready for"),
                (n["hold"], "holding"), (n["wait"], "waiting")]
        parts.append('<div class="md-sum">' + "".join(f"<span><b>{k}</b>{t}</span>" for k, t in bits if k) + "</div>")
    errs = [(s, guides[s]["error"]) for s in slots if guides[s]["error"]]
    grid = "".join(card_html(c, tz, now) for c in cards)
    grid += "".join(f'<div class="md-err"><b>{S.SLOTS[s]["n"]} · {esc(S.SLOTS[s]["name"])}</b><br>'
                    f"Couldn't load prices just now. It tries again in a minute.<br><small>{esc(e[:160])}</small>"
                    f"</div>" for s, e in errs)
    parts.append(f'<div class="md-grid">{grid}</div>')
    notes = [f"{S.SLOTS[s]['short']}: {n}" for s in slots for n in guides[s]["notes"]]
    if notes:
        parts.append('<div class="md-notes">' + "<br>".join(esc(n) for n in notes) + "</div>")
    st.html('<div class="md">' + "".join(parts) + "</div>")


def hero(guides, slots, tz, now):
    cards = sorted([c for s in slots for c in guides[s]["cards"]], key=lambda c: priority(c, now))
    if not cards:
        eyebrow, tag, head, sub, col, target, at = ("Market Desk", "Hang tight.", "Prices are loading",
                                                    "The guide tries again in a minute.", MUTED, None, "")
    else:
        c = cards[0]
        col = VERB.get(c["verb"], MUTED) if c["kind"] != "wait" else MUTED
        tag = {"act": "Act now." if due(c, now) else "Your next move.", "ready": "Get ready.",
               "hold": "Hold steady.", "wait": "Nothing to do. Yet."}[c["kind"]]
        head, sub = c["headline"], c["sub"]
        eyebrow = f"{c['n']} · {S.SLOTS[c['slot']]['name']}"
        target = None if c["when"] is None or due(c, now) else int(pd.Timestamp(c["when"]).value // 10**6)
        lb = c["when_text"] if c["when_text"] not in ("", "Now") else ""
        at = "" if c["when"] is None else (f"{lb} · " if lb else "") + when_str(c["when"], tz, now)
        if due(c, now):
            at = "Now"
    now_html = '"<div class=now>Now</div>"' if at == "Now" else '""'
    embed(f"""<!doctype html><html><head><style>
html,body{{margin:0;background:transparent;color:#f5f5f7;overflow:hidden;
 font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display",Inter,"Helvetica Neue",Arial,sans-serif;
 -webkit-font-smoothing:antialiased}}
.w{{text-align:center;padding:30px 12px 0}}
.e{{font-size:13px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#86868b}}
h1{{font-size:clamp(42px,7.6vw,88px);line-height:1.04;letter-spacing:-.045em;margin:14px 0 0;font-weight:800;
 background:linear-gradient(90deg,#2997ff,#a259ff 42%,#ff375f 78%,#ff9f0a);-webkit-background-clip:text;
 background-clip:text;color:transparent;animation:up .9s cubic-bezier(.2,.7,.2,1) both}}
.h{{font-size:clamp(22px,3.2vw,34px);font-weight:650;letter-spacing:-.02em;margin-top:18px;
 animation:up .9s .12s cubic-bezier(.2,.7,.2,1) both}}
.h i{{display:inline-block;width:12px;height:12px;border-radius:50%;background:{col};margin-right:12px;
 vertical-align:middle;box-shadow:0 0 18px {col}}}
.s{{font-size:clamp(15px,1.8vw,19px);color:#86868b;margin-top:8px;animation:up .9s .2s both}}
.c{{display:flex;justify-content:center;gap:clamp(16px,3.4vw,40px);margin-top:26px;animation:up .9s .28s both}}
.u .n{{font-size:clamp(36px,5vw,58px);font-weight:200;font-variant-numeric:tabular-nums;letter-spacing:-.02em}}
.u .k{{font-size:11px;color:#86868b;text-transform:uppercase;letter-spacing:.16em;margin-top:2px}}
.now{{font-size:clamp(36px,5vw,58px);font-weight:700;color:{col}}}
.a{{color:#86868b;font-size:14px;margin-top:12px}}
@keyframes up{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
</style></head><body><div class="w"><div class="e">{esc(eyebrow)}</div><h1>{esc(tag)}</h1>
<div class="h"><i></i>{esc(head)}</div><div class="s">{esc(sub)}</div><div class="c" id="c"></div>
<div class="a">{esc(at)}</div></div>
<script>
const T={'null' if target is None else target};
function tick(){{const el=document.getElementById('c');
 if(T===null){{el.innerHTML={now_html};return;}}
 let d=Math.floor((T-Date.now())/1000); if(d<=0){{el.innerHTML='<div class="now">Now</div>';return;}}
 const days=Math.floor(d/86400); d%=86400; const h=Math.floor(d/3600); d%=3600; const m=Math.floor(d/60), s=d%60;
 const p=[]; if(days) p.push([days,'days']); p.push([h,'hrs'],[m,'min'],[s,'sec']);
 el.innerHTML=p.map(([n,k])=>'<div class="u"><div class="n">'+String(n).padStart(2,'0')+'</div><div class="k">'+k+
 '</div></div>').join('');}}
tick(); setInterval(tick,1000);
</script></body></html>""", 420)


def spark(line, prev, col, uid, slots):
    n = len(line)
    if n < 2:
        return ""
    W, H, P = 300, 64, 4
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
                f'stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>')
    return svg_img(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="none"><defs>'
            f'<linearGradient id="sg{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{col}" '
            f'stop-opacity=".30"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></linearGradient></defs>'
            f'<path d="{area}" fill="url(#sg{uid})"/>{base}<path d="{d}" fill="none" stroke="{col}" stroke-width="2" '
            f'stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>', cls="md-spark")


def badges_by_ticker(guides, slots, tz, now):
    out = {}
    for s in slots:
        for c in guides[s]["cards"]:
            if c["kind"] == "wait":
                continue
            col = VERB.get(c["verb"], MUTED)
            text = ("Holding" if c["kind"] == "hold" else
                    f"{'Get ready: ' if c['kind'] == 'ready' else ''}{c['verb']}"
                    + ("" if c["when"] is None else " · " + ("now" if due(c, now) else when_str(c["when"], tz, now))))
            out.setdefault(YAHOO.get(c["ticker"], c["ticker"]), []).append((text, col, c))
    return out


def tiles(q, tickers, badges, fx, now):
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
        fresh = now - r["time"] <= pd.Timedelta(minutes=20)
        age = '<span class="md-dot"></span>Live' if fresh else ("Closed" if fx else "At close")
        b = "".join(f'<span class="md-badge" style="color:{c};background:{rgba(c, .15)}">{esc(t)}</span>'
                    for t, c, _ in badges.get(tk, []))
        out.append(f'<div class="md-tile"><div class="top"><div><div class="md-tk">{esc(label_of(tk))}</div>'
                   f'<div class="md-nm">{esc(name)}</div></div><div class="md-age">{age}</div></div>'
                   f'<div class="md-px">{fmt_px(r["price"], tk)}{chg}</div>{b}'
                   f'{spark(r["line"], r["prev"], col, i, 288 if fx else 78)}'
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
    for v, *_ in lines:
        lo, hi = min(lo, v), max(hi, v)
    pad = (hi - lo) * 0.08 or hi * 0.001
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=col, width=2.2), fill="tozeroy",
                               fillgradient=dict(type="vertical", start=lo - pad, stop=float(y.max()),
                                                 colorscale=[[0, rgba(col, 0)], [1, rgba(col, .30)]]),
                               hovertemplate=hover + "<br>%{x|%-I:%M %p}<extra></extra>"))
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


# ------------------------------------------------------------------------------------------------ page

for k, v in (("money", 91000), ("slots", list(S.SLOTS)), ("mode", "etf"), ("lev", False), ("refresh", 15),
             ("tz_name", "Your device"), ("stocks", list(STOCKS)), ("view", "Guide")):
    st.session_state.setdefault(k, v)
st.session_state["_full_run"] = time.time()

now = D.now_utc()
tz = zone()
is_us, us_close = us_open(now)
us_txt = (f"US stocks open · close {local(us_close, tz):%-I:%M %p}" if is_us else
          f"US stocks closed · open {when_str(S.next_us(now, 9, 30), tz, now)}")
st.html(f'<div class="md md-top"><div class="md-brand"><span class="md-logo"></span>Market Desk</div>'
        f'<div class="md-status"><span class="md-pill"><span class="md-dot{"" if is_us else " off"}"></span>'
        f'{esc(us_txt)}</span><span class="md-pill"><span class="md-dot{"" if fx_open(now) else " off"}"></span>'
        f'Forex {"open" if fx_open(now) else "closed"}</span></div></div>')

hero_box = st.container()

with st.container(key="controls"):
    a, b, c = st.columns([1.1, 2.3, 0.6], vertical_alignment="center")
    with a:
        st.number_input("Your money (US$)", min_value=0, step=500, format="%d", key="money")
    with b:
        st.pills("Strategies to follow", list(S.SLOTS), selection_mode="multi", key="slots",
                 format_func=lambda s: f"{S.SLOTS[s]['n']} · {S.SLOTS[s]['short']}",
                 help="1 Settlement-Day FX Timing · 2 Three-Average Trend · 3 Close-Location Swing · "
                      "4 Opening-Range Breakout. How each decides is at the bottom of the page.")
    with c:
        with st.popover("Settings", icon=":material/tune:", width="stretch"):
            st.radio("Markets for strategies 3 and 4", ["etf", "orig"], key="mode", horizontal=True,
                     format_func=lambda m: "Stock app" if m == "etf" else "Original",
                     help="Stock app: SPY, EWJ and GLD, what a stock app can buy. Original: the index and gold "
                          "contracts the rules were written for (needs a CFD broker).")
            st.toggle("Allow borrowing (margin)", key="lev",
                      help="Off: no instruction ever uses more than the money you entered. On: the rules' full "
                           "sizes, often above 1x your money.")
            st.select_slider("Price refresh", options=[5, 10, 15, 30, 60], key="refresh",
                             format_func=lambda s: f"{s} s")
            st.selectbox("Time zone", list(ZONES), key="tz_name")
            if st.button("Reload everything", width="stretch"):
                st.cache_data.clear()
                D.clear_cache()
                st.rerun()
    slots = [s for s in S.SLOTS if s in (st.session_state.slots or [])]
    money = float(st.session_state.money or 0)
    each = money / max(len(slots), 1)
    tzname = (st.session_state.tz_name if st.session_state.tz_name != "Your device"
              else tz.split("/")[-1].replace("_", " "))
    split = (f"Split equally: ${each:,.0f} for each of {len(slots)} strategies" if len(slots) > 1 else
             f"${money:,.0f} on one strategy" if slots else "Pick a strategy to follow")
    st.html(f'<div class="md md-split">{split} · borrowing {"on" if st.session_state.lev else "off"} · '
            f'times in {esc(tzname)} time</div>')

if not slots or money <= 0:
    with hero_box:
        st.html('<div class="md" style="text-align:center;padding:60px 0"><div class="md-h"><span class="md-g">'
                'Pick a strategy.</span></div><div class="md-lead" style="margin:auto">Enter your money and choose at '
                'least one strategy below. The guide follows its rules on live prices.</div></div>')
    st.stop()

with hero_box:
    with st.spinner("Reading live prices and following the rules…"):
        guides = all_guides(slots, st.session_state.mode, money, st.session_state.lev, tz)
    now = D.now_utc()
    hero(guides, slots, tz, now)

st.segmented_control("View", ["Guide", "Stocks", "Forex"], key="view", label_visibility="collapsed")
view = st.session_state.view or "Guide"
badges = badges_by_ticker(guides, slots, tz, now)
refresh = int(st.session_state.refresh)

if view == "Guide":
    st.html('<div class="md"><div class="md-h">The guide. <span class="md-g">Live.</span></div>'
            '<div class="md-lead">Every instruction from the strategies you follow, worked out on live prices and '
            'sized to your money. Most urgent first.</div></div>')
    cards_block(guides, slots, tz, now)
else:
    fx = view == "Forex"
    group_slots = [s for s in slots if S.SLOTS[s]["group"] == ("forex" if fx else "stocks")]
    lead = (f"Major currency pairs, refreshed every {refresh} seconds. Badges show what the guide says."
            if fx else f"Your watch list, refreshed every {refresh} seconds. Badges show what the guide says.")
    st.html(f'<div class="md"><div class="md-h"><span class="md-g">{"Live forex." if fx else "Live stocks."}</span>'
            f'</div><div class="md-lead">{lead}</div></div>')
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
        tiles(q, tickers, badges, fx, n)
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
    if group_slots:
        st.html('<div class="md"><div class="md-h" style="font-size:34px;margin-top:40px">What the guide says.</div>'
                '</div>')
        cards_block(guides, group_slots, tz, now, summary=False)
    else:
        st.caption("Follow strategy 1 to see forex instructions here." if fx else
                   "Follow strategy 2, 3 or 4 to see stock instructions here.")

rules = "".join(f'<div><h4>{s["n"]} · {esc(s["name"])}</h4><ol>{"".join(f"<li>{esc(r)}</li>" for r in s["rules"])}'
                f'</ol></div>' for s in S.SLOTS.values())
st.html(f'<div class="md md-foot"><h3>How the guide decides.</h3><div class="md-rules">{rules}</div>'
        f'<div class="md-fine">Market Desk tells you what to do; it never places orders and never asks for a login. '
        f'Prices come from Yahoo Finance and Dukascopy and run from a few seconds to a few minutes behind the '
        f'market. Each strategy runs its original rule file on these prices; an instruction appears only when that '
        f'file would act.</div></div>')


@st.fragment(run_every=60)
def heartbeat():
    """Re-run the whole page about once a minute so the guide follows new prices."""
    if time.time() - st.session_state.get("_full_run", 0) > 50:
        st.rerun()


heartbeat()
