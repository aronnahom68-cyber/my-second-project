"""Shared helper: run judge.py on a copy of a strategy with some top-level constants changed.

Used by sensitivity.py and size_for_drawdown.py. A constant is a top-level line `NAME = value` in the strategy
file. Lines after it that use it (e.g. RISK_PCT = 3.5 * SIZE_TIMES) pick up the new value automatically.
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
JUDGE = os.path.join(HERE, "..", "engine", "judge.py")


def numeric_constants(path):
    """Top-level NAME = <int or float literal> assignments: {name: value}. Tuples of numbers are skipped."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float))
                and not isinstance(node.value.value, bool)):
            out[node.targets[0].id] = node.value.value
    return out


def write_variant(path, overrides, folder):
    """Copy the strategy into folder with the given constants replaced. Returns the new path."""
    src = open(path, encoding="utf-8").read()
    for name, value in overrides.items():
        pattern = re.compile(rf"^({re.escape(name)}\s*=\s*)([^#\n]+?)(\s*(#.*)?)$", re.M)
        if not pattern.search(src):
            raise KeyError(f"{name} is not a top-level constant in {path}")
        src = pattern.sub(lambda m: f"{m.group(1)}{value!r}{m.group(3)}", src, count=1)
    new = os.path.join(folder, os.path.basename(path))
    with open(new, "w", encoding="utf-8") as fh:
        fh.write(src)
    return new


def run(strategy, data, start=None, to=None, overrides=None):
    """Run the judge once (no log line) and return summary['overall'], or raise with the judge's error."""
    with tempfile.TemporaryDirectory() as tmp:
        path = write_variant(strategy, overrides or {}, tmp) if overrides else os.path.abspath(strategy)
        out = os.path.join(tmp, "res")
        cmd = [sys.executable, "-W", "ignore", JUDGE, "run", path, "--data", os.path.abspath(data), "--out", out,
               "--no-log"]
        if start:
            cmd += ["--from", start]
        if to:
            cmd += ["--to", to]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-1500:] or r.stdout[-1500:])
        found = [os.path.join(d, "summary.json") for d, _, fs in os.walk(out) if "summary.json" in fs]
        with open(found[0]) as fh:
            return json.load(fh)["overall"]
