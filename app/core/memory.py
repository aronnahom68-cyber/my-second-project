"""Your trades, remembered.

What you bought, sold and skipped is kept in your browser (the app's server forgets everything when it sleeps), so
the guide can tell you what to do with *your* trades, even after days away. Nothing here trades or logs in anywhere.

The memory is one small dict:
  trades     every trade you told the app about: open ones and closed ones
  decisions  what you did with each instruction: bought or skipped (keyed by the instruction's key)
  log        what happened, newest first
  settings   your money, strategies and options, so the app opens the way you left it
"""
import hashlib
import json
import uuid

import pandas as pd

from . import data as D
from . import strategies as S

VERSION = 1
MATCH_BEFORE = pd.Timedelta(hours=30)     # a daily entry is stamped the evening before the open it fills at
MATCH_AFTER = pd.Timedelta(hours=3)       # an intraday entry can come up to two hours after the session opens
YAHOO = {"EUR/USD": "EURUSD=X", "USD/JPY": "JPY=X", "DAX": "^GDAXI", "US500": "^GSPC", "JP225": "^N225",
         "XAUUSD": "GC=F", "DE40": "^GDAXI"}


def fresh():
    return {"v": VERSION, "rev": 0, "trades": [], "decisions": {}, "log": [], "settings": {}, "terms": None, "owner": None}


def iso(t):
    t = pd.Timestamp(t)
    t = t.tz_convert("UTC").tz_localize(None) if t.tzinfo is not None else t
    return f"{t:%Y-%m-%dT%H:%M:%S}Z"


def ts(s):
    """An ISO time from memory -> a UTC time without a zone (the app's convention)."""
    if not s:
        return None
    t = pd.Timestamp(s)
    return t.tz_convert("UTC").tz_localize(None) if t.tzinfo is not None else t


def _num(v, default=None):
    try:
        v = float(v)
        return v if v == v and abs(v) < 1e15 else default
    except (TypeError, ValueError):
        return default


def clean(raw):
    """Memory read back from the browser or a backup file -> a valid memory (anything broken is dropped)."""
    m = fresh()
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return m
    if not isinstance(raw, dict):
        return m
    m["rev"] = int(_num(raw.get("rev"), 0) or 0)
    for t in raw.get("trades") or []:
        if not isinstance(t, dict):
            continue
        qty, price = _num(t.get("qty")), _num(t.get("price"))
        if not qty or qty <= 0 or price is None or price <= 0 or not t.get("ticker"):
            continue
        try:
            at = iso(ts(t.get("at")) or D.now_utc())
            plan = iso(ts(t["plan"])) if t.get("plan") else None
            exit_at = iso(ts(t["exit_at"])) if t.get("exit_at") else None
        except (ValueError, TypeError):
            continue
        m["trades"].append({
            "id": str(t.get("id") or new_id()), "slot": t.get("slot") if t.get("slot") in S.SLOTS else None,
            "ticker": str(t["ticker"])[:16], "market": (str(t["market"])[:16] if t.get("market") else None),
            "side": -1 if _num(t.get("side"), 1) < 0 else 1, "qty": qty, "price": price, "at": at, "plan": plan,
            "key": t.get("key") if isinstance(t.get("key"), str) else None,
            "status": "closed" if t.get("status") == "closed" else "open",
            "exit_price": _num(t.get("exit_price")), "exit_at": exit_at, "note": str(t.get("note") or "")[:200]})
    for k, d in (raw.get("decisions") or {}).items():
        if isinstance(k, str) and isinstance(d, dict) and d.get("what") in ("bought", "skipped"):
            m["decisions"][k] = {"what": d["what"], "at": str(d.get("at") or "")[:24]}
    for e in raw.get("log") or []:
        if isinstance(e, dict) and e.get("text"):
            m["log"].append({"at": str(e.get("at") or "")[:24], "text": str(e["text"])[:240],
                             "kind": str(e.get("kind") or "")[:12]})
    m["log"] = m["log"][:80]
    if isinstance(raw.get("settings"), dict):
        m["settings"] = raw["settings"]
    t = raw.get("terms")
    if isinstance(t, dict) and isinstance(t.get("version"), str):
        m["terms"] = {"version": t["version"][:20], "at": str(t.get("at") or "")[:24],
                      "who": "parent" if t.get("who") == "parent" else "adult",
                      "guardian": str(t.get("guardian") or "")[:80]}
    if isinstance(raw.get("owner"), str) and len(raw["owner"]) == 64:
        m["owner"] = raw["owner"]
    return m


def new_id():
    return "t" + uuid.uuid4().hex[:10]


def note(m, text, kind=""):
    m["log"].insert(0, {"at": iso(D.now_utc()), "text": text, "kind": kind})
    del m["log"][80:]


def touch(m):
    m["rev"] = int(m.get("rev", 0)) + 1


def open_trades(m):
    return [t for t in m["trades"] if t["status"] == "open"]


def closed_trades(m):
    return [t for t in m["trades"] if t["status"] == "closed"]


# ------------------------------------------------------------------------------------------------ changes

def bought(m, c, qty, price, at=None):
    """You took an instruction: remember the trade and that you bought it."""
    t = {"id": new_id(), "slot": c["slot"], "ticker": c["ticker"], "market": c["market"], "side": int(c["side"]),
         "qty": float(qty), "price": float(price), "at": iso(at or D.now_utc()),
         "plan": iso(c["fill"]) if c.get("fill") is not None else None, "key": c.get("key"), "status": "open",
         "exit_price": None, "exit_at": None, "note": ""}
    m["trades"].append(t)
    if c.get("key"):
        m["decisions"][c["key"]] = {"what": "bought", "at": t["at"]}
    word = "Bought" if t["side"] > 0 else "Sold short"
    note(m, f"{word} {S.qty_text(S_TK(t), t['qty'])} of {t['ticker']} at {S.px_text(t['price'])} "
            f"(strategy {S.SLOTS[c['slot']]['n']})", "buy")
    touch(m)
    return t


def S_TK(t):
    """The ticker in the strategies' spelling, for quantity words (lots for forex, shares for funds)."""
    return {"EUR/USD": "EURUSD", "USD/JPY": "USDJPY"}.get(t["ticker"], t["ticker"])


def skipped(m, key, what="the trade"):
    m["decisions"][key] = {"what": "skipped", "at": iso(D.now_utc())}
    note(m, f"Skipped {what}", "skip")
    touch(m)


def undo(m, key):
    """Forget what you did with one instruction (and the trade, if you had bought it and not sold)."""
    d = m["decisions"].pop(key, None)
    if d and d["what"] == "bought":
        m["trades"] = [t for t in m["trades"] if not (t.get("key") == key and t["status"] == "open")]
    note(m, "Undid a choice", "undo")
    touch(m)


def add(m, slot, ticker, market, side, qty, price, at=None, plan=None):
    """A trade you made yourself, or one the rules hold that you own too."""
    t = {"id": new_id(), "slot": slot, "ticker": ticker, "market": market, "side": -1 if side < 0 else 1,
         "qty": float(qty), "price": float(price), "at": iso(at or D.now_utc()),
         "plan": iso(plan) if plan is not None else None, "key": None, "status": "open", "exit_price": None,
         "exit_at": None, "note": ""}
    m["trades"].append(t)
    note(m, f"Added {S.qty_text(S_TK(t), t['qty'])} of {ticker} at {S.px_text(t['price'])}", "buy")
    touch(m)
    return t


def sold(m, ids, qty, price, at=None):
    """You closed (some of) these trades: oldest first; a partly sold trade is split in two."""
    left = float(qty)
    when = iso(at or D.now_utc())
    names, shorts = set(), []
    for t in sorted([t for t in m["trades"] if t["id"] in ids and t["status"] == "open"], key=lambda t: t["at"]):
        if left <= 1e-12:
            break
        names.add(t["ticker"])
        shorts.append(t["side"] < 0)
        if t["qty"] <= left + 1e-9:
            left -= t["qty"]
            t.update(status="closed", exit_price=float(price), exit_at=when)
        else:
            part = dict(t, id=new_id(), qty=left, status="closed", exit_price=float(price), exit_at=when)
            t["qty"] -= left
            m["trades"].append(part)
            left = 0
    word = "Bought back" if shorts and all(shorts) else "Sold"
    note(m, f"{word} {', '.join(sorted(names)) or 'a trade'} at {S.px_text(price)}", "sell")
    touch(m)


def remove(m, trade_id):
    m["trades"] = [t for t in m["trades"] if t["id"] != trade_id]
    note(m, "Removed a trade", "undo")
    touch(m)


def not_mine(m, slot, rule_trades, what):
    """The rules hold this but you don't: stop showing it."""
    for r in rule_trades:
        m["decisions"][rule_key(slot, r)] = {"what": "skipped", "at": iso(D.now_utc())}
    note(m, f"Not yours: {what}", "skip")
    touch(m)


def unskip(m, slot, rule_trades):
    """Show a position again that you had said wasn't yours."""
    for k in list(m["decisions"]):
        parts = k.split("|")
        if len(parts) == 4 and parts[0] == slot and m["decisions"][k]["what"] == "skipped":
            try:
                plan = pd.Timestamp(parts[3])
            except ValueError:
                continue
            if any(parts[1] == r["market"] and parts[2] == str(r["side"]) and _near(plan, r["entry_time"])
                   for r in rule_trades):
                del m["decisions"][k]
    touch(m)


def rule_key(slot, r):
    """The key of a position the rules opened, to remember that it isn't yours."""
    return S.key_of(slot, r["market"], r["side"], r["entry_time"])


# ------------------------------------------------------------------------------------------------ following

def _near(plan, entry_time):
    return plan - MATCH_BEFORE <= entry_time <= plan + MATCH_AFTER


def _decision_for(m, slot, r):
    """What you did with the entry that opened this rule position: bought, skipped or None."""
    for k, d in m["decisions"].items():
        parts = k.split("|")
        if len(parts) != 4 or parts[0] != slot or parts[1] != r["market"] or parts[2] != str(r["side"]):
            continue
        try:
            plan = pd.Timestamp(parts[3])
        except ValueError:
            continue
        if _near(plan, r["entry_time"]):
            return d["what"]
    return None


def money_pl(t, price):
    """Profit or loss of an open trade at a price: (in US$ or None, in %)."""
    if price is None or price != price:
        return None, None
    pct = (price / t["price"] - 1) * 100 * t["side"]
    pl = (price - t["price"]) * t["qty"] * t["side"]
    tk = t["ticker"]
    if tk == "USD/JPY":
        pl = pl / price
    elif tk in ("DAX", "DE40", "JP225"):
        pl = None                                   # priced in euros or yen
    return pl, pct


def closed_pl(t):
    if t.get("exit_price") is None:
        return None
    return money_pl(t, t["exit_price"])[0]


def can_trade_at(ticker, now):
    """When an order in this market can be placed next: (UTC time, label)."""
    t = S.ny(now)
    wd, h = t.weekday(), t.hour + t.minute / 60
    if ticker in ("EUR/USD", "USD/JPY") or ticker.endswith("=X"):
        if (wd == 4 and h >= 17) or wd == 5 or (wd == 6 and h < 17):
            days = (6 - wd) % 7
            return S.utc(t.normalize() + pd.Timedelta(days=days, hours=17)), "When forex reopens"
        return now, "Now"
    if ticker in ("US500", "JP225", "XAUUSD", "DE40"):
        r = S.cfd_reopen(now)
        return (now, "Now") if r == now else (r, "At the reopen")
    if wd < 5 and 9.5 <= h < 16:
        return now, "Now"
    return S.next_us(now, 9, 30), "At the open"


def follow(m, guides, slots, now):
    """The guide's cards with your memory applied, plus cards only your trades need.

    Returns {"cards": [...], "hidden": [...], "status": {trade id: (state, text)}} where each card gets
      mem: bought | skipped (an entry you acted on), mine (a position you hold), unknown (the rules hold it and
           you haven't said whether you do), out (you hold it and the rules don't: sell)
    """
    opens = open_trades(m)
    cards, hidden, skipped, status = [], [], [], {}
    for s in slots:
        g = guides.get(s) or {}
        rules = g.get("rules") or {}
        r_open = rules.get("open", [])
        last_bar = rules.get("last_bar")
        covered = set()
        for c0 in g.get("cards", []):
            c = dict(c0)
            c["mem"] = None
            if c.get("action") == "open" and c.get("key"):
                d = m["decisions"].get(c["key"])
                if d:
                    c["mem"] = d["what"]
                    if d["what"] == "skipped":
                        skipped.append(c)
                        continue
                    if d["what"] == "bought":
                        mine = [t for t in m["trades"] if t.get("key") == c["key"]]
                        c["mine"] = mine
                        for t in mine:
                            if t["status"] == "open":
                                status.setdefault(t["id"], ("pending", f"Waiting for the fill · {c['when_text']}"))
            elif c.get("action") in ("hold", "close") and c.get("market"):
                mine = [t for t in opens if t["slot"] == s and t["market"] == c["market"] and t["side"] == c["side"]]
                if mine:
                    covered.update(t["id"] for t in mine)
                    _personal(c, mine)
                    for t in mine:
                        status[t["id"]] = ("hold" if c["action"] == "hold" else "sell", c["sub"])
                else:
                    rt = [r for r in r_open if r["market"] == c["market"] and r["side"] == c["side"]]
                    c["rule_trades"] = rt
                    if rt and all(_decision_for(m, s, r) == "skipped" for r in rt):
                        c["mem"] = "notmine"
                        hidden.append(c)
                        continue
                    c["mem"] = "unknown"           # the rules hold it, you never said you bought it
                    if rt:
                        hidden.append(c)
                        continue
            cards.append(c)
        # your trades the rules no longer hold
        for t in opens:
            if t["slot"] != s or t["id"] in covered or t["id"] in status:
                continue
            ref = ts(t["plan"]) or ts(t["at"])
            if last_bar is not None and ref is not None and ref >= last_bar + S.BAR[s]:
                status[t["id"]] = ("pending", "Waiting for the rules to see the fill")
                continue
            held_now = [r for r in r_open if r["market"] == t["market"] and r["side"] == t["side"]]
            if held_now:
                continue                                 # held, but no card speaks for it (shown in Mine)
            cards.append(_out_card(s, t, rules.get("closed", []), g.get("live", {}), now))
            status[t["id"]] = ("out", cards[-1]["sub"])
    for t in opens:
        if t["id"] not in status:
            if t["slot"] is None:
                status[t["id"]] = ("own", "Your own trade: no strategy follows it")
            elif t["slot"] not in slots:
                status[t["id"]] = ("off", f"Follow strategy {S.SLOTS[t['slot']]['n']} to get its sell signal")
            else:
                status[t["id"]] = ("hold", "The rules still hold it")
    return {"cards": cards, "hidden": hidden, "skipped": skipped, "status": status}


def _qty_word(t_or_c, q):
    return S.qty_text(S_TK(t_or_c), q)


def _personal(c, mine):
    q = sum(t["qty"] for t in mine)
    tk = c["ticker"]
    short = c["side"] < 0
    c["mem"] = "mine"
    c["mine"] = mine
    if c["action"] == "hold":
        c["headline"] = f"Stay short {_qty_word(c, q)} of {tk}" if short else f"Hold your {_qty_word(c, q)} of {tk}"
    else:
        part = c.get("part", 1.0)
        q_sell = q * part
        c["sell_qty"] = q_sell
        c["headline"] = (f"Buy back your {_qty_word(c, q_sell)} of {tk}" if short else
                         f"Sell {'your ' if part >= 0.999 else ''}{_qty_word(c, q_sell)} of "
                         f"{'your ' if part < 0.999 else ''}{tk}")
    c["sub"] = c["sub"].replace(" (only if you took that buy)", "")
    px = c.get("px") or c.get("price")
    pls = [money_pl(t, px) for t in mine]
    if px and all(p[0] is not None for p in pls):
        pl = sum(p[0] for p in pls)
        cost = sum(t["price"] * t["qty"] for t in mine)
        pct = pl / cost * 100 if cost else 0
        c["pl"] = (pl, pct)


def _out_card(slot, t, closed, live, now):
    tk = t["ticker"]
    when, label = can_trade_at(tk, now)
    ref = ts(t["plan"]) or ts(t["at"])
    match = [r for r in closed if r["market"] == t["market"] and r["side"] == t["side"]
             and (ref is None or _near(ref, r["entry_time"]) or r["exit_time"] >= ref)]
    short = t["side"] < 0
    if match:
        r = max(match, key=lambda r: r["exit_time"])
        why = f"The rules {'bought back' if short else 'sold'} {S.ny(r['exit_time']):%a %-d %b %-I:%M %p} New York " \
              f"time at {S.px_text(r['exit'])}"
    else:
        why = f"The rules don't hold {tk} any more"
    px = live.get(t["market"]) if t["market"] else None
    c = S.card(slot, "act", "BUY" if short else "SELL", S_TK(t),
               f"{'Buy back' if short else 'Sell'} your {_qty_word(t, t['qty'])} of {tk}",
               why + (" · market order now" if label == "Now" else " · market order"), when, label, None,
               [why, f"You {'sold short' if short else 'bought'} at {S.px_text(t['price'])} on "
                     f"{S.ny(ts(t['at'])):%a %-d %b}"],
               market=t["market"], side=t["side"], units=t["qty"], px=px, action="close", fill=when)
    c["mem"] = "out"
    c["mine"] = [t]
    c["sell_qty"] = t["qty"]
    pl = money_pl(t, px)
    if pl[0] is not None:
        c["pl"] = pl
    return c


def yahoo_of(ticker):
    return YAHOO.get(ticker, ticker)


# ------------------------------------------------------------------------------------------------ reminders

def _ics_text(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    out, b = [], line.encode()
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:         # never split a character
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


def reminders(cards, now):
    """A calendar file with an alarm for each upcoming thing to do, so your phone reminds you with the app closed."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Market Desk//Reminders//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:Market Desk"]
    n = 0
    stamp = f"{now:%Y%m%dT%H%M%S}Z"
    for c in cards:
        w = c.get("when")
        if w is None or pd.Timestamp(w) <= now + pd.Timedelta(minutes=2):
            continue
        if c.get("mem") in ("skipped", "notmine", "bought") or c["kind"] == "wait":
            continue
        if c.get("action") in ("hold", "close") and c.get("mem") != "mine":
            continue
        w = pd.Timestamp(w)
        what = c["headline"] if c["kind"] != "hold" else f"Check: {c['headline']}"
        if c["kind"] == "ready":
            what = f"Decide: {c['headline']}"
        uid = hashlib.sha1(f"{c.get('key') or c['slot'] + c['headline']}|{w}".encode()).hexdigest()[:20]
        lines += ["BEGIN:VEVENT", f"UID:{uid}@market-desk", f"DTSTAMP:{stamp}",
                  f"DTSTART:{w:%Y%m%dT%H%M%S}Z", f"DTEND:{w + pd.Timedelta(minutes=15):%Y%m%dT%H%M%S}Z",
                  _fold(f"SUMMARY:{_ics_text(what)}"),
                  _fold(f"DESCRIPTION:{_ics_text(c['when_text'] + ' · ' + c['sub'] + ' · Strategy ' + str(c['n']))}"),
                  "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_text(what)[:60]}", "TRIGGER:-PT10M",
                  "END:VALARM", "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_text(what)[:60]}",
                  "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]
        n += 1
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n", n


# ------------------------------------------------------------------------------------------------ browser storage

KEEPER_JS = """
export default function (component) {
  const { data, setStateValue } = component;
  const K = "market-desk-memory-v1";
  // the page's style sheet animates an angle; Streamlit's HTML cleaner drops the rule that declares it, so it goes here
  if (!document.getElementById("md-props")) {
    const s = document.createElement("style");
    s.id = "md-props";
    s.textContent = "@property --ang{syntax:'<angle>';inherits:false;initial-value:0deg}";
    document.head.appendChild(s);
  }
  let stored = null, error = null;
  try {
    const raw = window.localStorage.getItem(K);
    stored = raw ? JSON.parse(raw) : null;
  } catch (e) { error = String(e).slice(0, 120); }
  if (data && data.save && !error) {
    const s = data.save;
    if (!stored || (s.rev || 0) >= (stored.rev || 0)) {
      try { window.localStorage.setItem(K, JSON.stringify(s)); stored = s; }
      catch (e) { error = String(e).slice(0, 120); }
    }
  }
  if (data && !data.have) {
    setStateValue("loaded", { mem: stored, error: error });
  }
}
"""
