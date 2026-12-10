"""A small SQLite record of every signal the app has shown, and every trade the four rule files closed after
tracking began. Nothing here is made up: rows are written only from live evaluations."""
import json
import os
import sqlite3

import pandas as pd

from . import data as D

PATH = os.path.join(D.APP, "store", "signals.db")


def db():
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    c = sqlite3.connect(PATH, timeout=30, check_same_thread=False)
    c.execute("""CREATE TABLE IF NOT EXISTS signals (key TEXT PRIMARY KEY, slot TEXT, strategy TEXT, ticker TEXT,
                 action TEXT, detail TEXT, first_seen TEXT, last_seen TEXT, status TEXT, valid_until TEXT,
                 price_first REAL, price_last REAL, ended TEXT, end_reason TEXT, body TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS trades (key TEXT PRIMARY KEY, slot TEXT, market TEXT, side TEXT,
                 entry_time TEXT, exit_time TEXT, entry REAL, exit REAL, reason TEXT, net_pct REAL, exposure REAL)""")
    c.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
    return c


def tracking_start(slot):
    """When the app first evaluated this slot: the tracker counts only trades opened after it."""
    with db() as c:
        r = c.execute("SELECT v FROM meta WHERE k=?", (f"start_{slot}",)).fetchone()
        if r:
            return pd.Timestamp(r[0])
        now = D.now_utc()
        c.execute("INSERT INTO meta VALUES (?,?)", (f"start_{slot}", str(now)))
        return now


def _body(s):
    b = dict(s)
    for k in ("price_time", "valid_until", "evaluated"):
        b[k] = str(b[k])
    return json.dumps(b, default=str)


def sync(slot, signals, trades):
    """Record this evaluation: new signals, signals still active, and signals that ended. A signal that disappears
    after its action time is 'triggered' (its time to act came); before it, 'invalidated' (its conditions stopped
    holding)."""
    now = D.now_utc()
    start = tracking_start(slot)
    keys = {s["key"] for s in signals}
    with db() as c:
        for s in signals:
            r = c.execute("SELECT first_seen FROM signals WHERE key=?", (s["key"],)).fetchone()
            if r:
                c.execute("UPDATE signals SET last_seen=?, status='active', price_last=?, body=?, valid_until=?, "
                          "ended=NULL, end_reason=NULL WHERE key=?",
                          (str(now), s["price"], _body(s), str(s["valid_until"]), s["key"]))
            else:
                c.execute("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (s["key"], slot, s["strategy"], s["ticker"], s["action"], s["detail"], str(now), str(now),
                           "active", str(s["valid_until"]), s["price"], s["price"], None, None, _body(s)))
        for key, vu in c.execute("SELECT key, valid_until FROM signals WHERE slot=? AND status='active'",
                                 (slot,)).fetchall():
            if key in keys:
                continue
            if now >= pd.Timestamp(vu):
                c.execute("UPDATE signals SET status='triggered', ended=?, end_reason=? WHERE key=?",
                          (str(now), "its action time came", key))
            else:
                c.execute("UPDATE signals SET status='invalidated', ended=?, end_reason=? WHERE key=?",
                          (str(now), "the conditions stopped holding before the action time", key))
        for t in trades:
            if pd.Timestamp(t["entry_time"]) >= start:
                c.execute("INSERT OR REPLACE INTO trades VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (t["key"], t["slot"], t["market"], t["side"], t["entry_time"], t["exit_time"], t["entry"],
                           t["exit"], t["reason"], t["net_pct"], t["exposure"]))
    return start


def signals_table():
    with db() as c:
        df = pd.read_sql("SELECT * FROM signals ORDER BY first_seen DESC", c)
    for k in ("first_seen", "last_seen", "valid_until", "ended"):
        df[k] = pd.to_datetime(df[k], errors="coerce")
    return df


def trades_table():
    with db() as c:
        return pd.read_sql("SELECT * FROM trades ORDER BY entry_time", c)


def starts():
    with db() as c:
        return {k[6:]: pd.Timestamp(v) for k, v in c.execute("SELECT k, v FROM meta WHERE k LIKE 'start_%'")}
