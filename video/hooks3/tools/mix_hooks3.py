"""Hooks 3: soft vent hum + whooshes on cuts + deep soft thumps on reveals (no clanks, ticks or gears).
-> assets/hooks3_pre.wav (then loudnorm to -14 LUFS -> assets/hooks3.wav)."""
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
# 1 batteries: swell while one charges and one drains, thump on AND YOU?
H("riser_2", 0, 0.87, 2.15 - 0.87, -17, 0.2, 0.02); put(thump(80, 45, 0.5), 2.15, -10); put(thump(), 2.75, -3)
# 2 raise: a soft low bump on each raise, thump on LIFESTYLE CREEP
for at in (0.75, 1.3, 1.85): put(thump(110, 60, 0.35), 4 + at, -12)
put(thump(), 6.8, -3)
# 3 1% a day: long swell while the curves draw, thump on x37.8 and on the last line
H("riser_1", 0, 0.84, 10.3 - 0.84, -15, 0.3, 0.02); put(thump(90, 48, 0.5), 10.3, -8); put(thump(), 10.9, -3)
# 4 boredom loop: soft whoosh each lap (laps get faster), thump on YOU'RE BORED
import math
for k in range(1, 4):
    at = 12.5 + 2.2 * math.sqrt(k / 4)                        # power2.in: lap k ends at t = sqrt(k/4)
    H("whoosh_2", 0.1, 0.4, at - 0.1, -17)
H("paper_2", 0.0, 0.3, 14.75, -14); put(thump(), 14.85, -3)
# 5 money rules: soft paper as each card slides in, thump on HARDEST
for k in range(3): H("paper_1", 0.0, 0.35, 16.35 + k * 0.16, -16)
put(thump(90, 50, 0.45), 17.05, -10); put(thump(), 18.8, -3)

mix = bus * 10 ** (-2 / 20) + bed
mix *= np.minimum(1, t / 0.05)[:, None] * np.clip((DUR - t) / 0.3, 0, 1)[:, None]
mix *= 0.89 / np.abs(mix).max()
y16 = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/hooks3_pre.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y16.tobytes()); w.close()
print("ok")
