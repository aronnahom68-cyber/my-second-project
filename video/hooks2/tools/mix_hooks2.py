"""Hooks 2: soft vent hum + whooshes on cuts + deep soft thumps on reveals (no clanks, ticks or gears).
-> assets/hooks2_pre.wav (then loudnorm to -14 LUFS -> assets/hooks2.wav)."""
import wave, numpy as np
SR, DUR = 44100, 20.0
N = int(SR * DUR)
RAW = "../pip-hf/assets/audio/raw/"
t = np.arange(N) / SR
def load(p):
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()) / 32768
    assert w.getframerate() == SR, p
    return a if a.shape[1] == 2 else np.repeat(a, 2, 1)
def cut(x, a, b=None): return x[int(a * SR):(int(b * SR) if b else None)]
def fade(x, i=0.01, o=0.08):
    x = x.copy(); a, b = int(i * SR), int(o * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x
def lp(y, hz):
    k = 1 - np.exp(-2 * np.pi * hz / SR); z = 0.0; o = np.empty_like(y)
    for n in range(len(y)): z += k * (y[n] - z); o[n] = z
    return o
bus = np.zeros((N, 2))
def put(x, at, db=0.0):
    i = int(round(at * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x)); bus[i:j] += x[:j - i] * 10 ** (db / 20)

# ---- vent hum bed (same recipe as ep01)
def brown(seed):
    w = np.random.default_rng(seed).standard_normal(N); y = np.cumsum(w); return y - lp(y, 8.0)
air = []
for s in (21, 22):
    x = lp(brown(s), 700) * 0.9 + lp(np.random.default_rng(s + 10).standard_normal(N), 1800) * 0.06
    air.append(x / np.sqrt((x ** 2).mean()))
air = np.stack(air, 1)
mot = 0.55 * np.sin(2 * np.pi * 60 * t) + 0.25 * np.sin(2 * np.pi * 120 * t + 1) + 0.08 * np.sin(2 * np.pi * 180 * t + 2)
bed = (air * 0.9 + mot[:, None] * 0.35) * (1 + 0.06 * np.sin(2 * np.pi * 0.07 * t))[:, None]
bed *= 0.05 / np.sqrt((bed ** 2).mean())

# ---- deep soft thump: a falling sine with a gentle attack, no click
def thump(f0=95, f1=42, dur=0.7):
    L = int(dur * SR); tt = np.arange(L) / SR
    f = f1 + (f0 - f1) * np.exp(-tt / 0.08); ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-tt / 0.22) * np.minimum(1, tt / 0.006)
    y += 0.25 * lp(np.random.default_rng(3).standard_normal(L), 300) * np.exp(-tt / 0.05)
    return np.stack([y, y], 1) * 0.9
X = {k: load(RAW + k + ".wav") for k in ["whoosh_1", "whoosh_2", "riser_1", "riser_2", "paper_1", "paper_2"]}
def H(name, a, b, at, db, fi=0.01, fo=0.08): put(fade(cut(X[name], a, b), fi, fo), at, db)

# scene cuts
for k in range(5): H("whoosh_1" if k % 2 else "whoosh_2", 0.05, 0.6, k * 4 - 0.12, -12)
# 1 subscriptions: soft paper on each card, thump on the yearly total
for k in range(4): H("paper_1", 0.0, 0.35, 0.7 + k * 0.42, -16)
H("riser_2", 0, 0.87, 2.55 - 0.87, -18, 0.05, 0.02); put(thump(), 2.55, -4)
# 2 pay later: thump when the tag lands, whoosh when it splits, riser + thump when it slams back
put(thump(80, 45, 0.5), 4.3, -9)
H("whoosh_2", 0.05, 0.45, 5.2, -12)
H("riser_1", 0, 0.84, 6.76 - 0.84, -18, 0.05, 0.02); put(thump(), 6.76, -3)
# 3 ten minutes: a rising swell while the dial fills, thump on 60 hours
H("riser_2", 0, 0.87, 10.6 - 0.87, -15, 0.3, 0.02); put(thump(), 10.8, -3)
# 4 two-minute rule: a soft paper swipe as each task flies off, thump on DO IT NOW
for k in range(6): H("paper_2", 0.0, 0.3, 12 + 1.19 + k * 0.27, -15)
put(thump(), 14.95, -3)
# 5 sunday: low swell as the weekend drains, thump when Monday lands
H("riser_1", 0, 0.84, 18.3 - 0.84, -17, 0.1, 0.02); put(thump(70, 38, 0.9), 18.35, -3)

mix = bus * 10 ** (-2 / 20) + bed
mix *= np.minimum(1, t / 0.05)[:, None] * np.clip((DUR - t) / 0.3, 0, 1)[:, None]
mix *= 0.89 / np.abs(mix).max()
y16 = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/hooks2_pre.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y16.tobytes()); w.close()
print("ok")
