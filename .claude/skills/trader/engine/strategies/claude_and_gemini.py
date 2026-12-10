"""Claude and Gemini trading ONE shared account.

Each strategy runs at its own contest size, sized from the whole account value, and sees and manages only its own
trades: Claude the forex pairs (EURUSD, USDJPY), Gemini the indices and gold (US500, JP225, XAUUSD). They trade
different markets at different hours, so they rarely meet; when both are in, the exposure is the two added up.
The judge fills orders on the fastest timeframe only, so Gemini's markets are also read on 5-minute bars: its
orders then fill at the first 5-minute bar after its daily close, which is the same price as the next daily open.
Needs 5-minute files for all five markets plus the three daily files.
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location("sub_" + name, os.path.join(HERE, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CLAUDE, GEMINI = _load("claude"), _load("gemini")
NAME = "Claude + Gemini, one shared account"
DATA = list(CLAUDE.DATA) + [(m, "M5") for m, _ in GEMINI.DATA] + list(GEMINI.DATA)


class _Own:
    """The judge's context as one strategy should see it: only its own markets' trades and orders, its own memory."""

    def __init__(self, ctx, module, key):
        self._ctx, self._key = ctx, key
        self._markets = {m for m, _ in module.DATA}

    def __getattr__(self, name):
        return getattr(self._ctx, name)

    @property
    def state(self):
        return self._ctx.state.setdefault(self._key, {})

    def positions(self, market=None):
        return [t for t in self._ctx.positions(market) if t.market in self._markets]

    def orders(self, market=None):
        return [o for o in self._ctx.orders(market) if o.market in self._markets]


def on_bar(ctx):
    CLAUDE.on_bar(_Own(ctx, CLAUDE, "claude"))
    GEMINI.on_bar(_Own(ctx, GEMINI, "gemini"))
