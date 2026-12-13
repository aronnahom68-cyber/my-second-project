"""Thread-safe silencing of print().

The rule files and the skill's scripts silence their prints with contextlib.redirect_stdout, which swaps the one
sys.stdout of the whole process. The app now prepares the four strategies at the same time, in threads, so a swap
in one thread could swallow or leak another's output. install() replaces sys.stdout once with a stand-in that
writes to a per-thread sink, and makes contextlib.redirect_stdout set only the calling thread's sink.
"""
import contextlib
import sys
import threading


class _Out:
    def __init__(self, real):
        self.real = real
        self.local = threading.local()

    def _to(self):
        return getattr(self.local, "sink", None) or self.real

    def write(self, s):
        return self._to().write(s)

    def flush(self):
        return self._to().flush()

    def __getattr__(self, name):
        return getattr(self.real, name)


@contextlib.contextmanager
def _redirect(new):
    out = sys.stdout
    if not isinstance(out, _Out):
        out = sys.stdout = _Out(out)
    before = getattr(out.local, "sink", None)
    out.local.sink = new
    try:
        yield new
    finally:
        out.local.sink = before


def install():
    if not isinstance(sys.stdout, _Out):
        sys.stdout = _Out(sys.stdout)
    contextlib.redirect_stdout = _redirect
