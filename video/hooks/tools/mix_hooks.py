"""Sound for the five 4 s openers -> assets/hooks.wav (20 s; each 4 s block stands alone: drone in, hits, drone out)."""
import wave, numpy as np
SR, DUR = 44100, 20.0
N = int(SR * DUR)
RAW = "../pip-hf/assets/audio/raw/"
def load(n):
    w = wave.open(RAW + n + ".wav"); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()) / 32768
    if w.getframerate() != SR: raise SystemExit(f"{n}: {w.getframerate()} Hz")
    return a if a.shape[1] == 2 else np.repeat(a, 2, 1)
def cut(x, a, b=None): return x[int(a * SR):(int(b * SR) if b else None)]
def fade(x, i=0.003, o=0.03):
    x = x.copy(); a, b = int(i * SR), int(o * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x
bus = np.zeros((N, 2))
def put(x, t, db=0.0):
    i = int(round(t * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x)); bus[i:j] += x[:j - i] * 10 ** (db / 20)
X = {k: load(k) for k in ["latch_1", "latch_2", "impact_1", "impact_2", "whoosh_1", "whoosh_2", "paper_1", "paper_2", "glitch_1", "glitch_2", "riser_1", "riser_2", "crt_1"]}
F = 1 / 30
# dark drone: detuned low sines + a slow filtered-noise breath, one per scene, faded at both ends
t = np.arange(int(4 * SR)) / SR
rng = np.random.default_rng(3)
def drone(root):
    y = sum(a * np.sin(2 * np.pi * f * t + ph) for f, a, ph in [(root, 0.5, 0), (root * 1.5, 0.22, 1), (root * 2.003, 0.18, 2), (root * 0.5, 0.35, 0.4)])
    y *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.35 * t)
    nz = rng.standard_normal(len(t)); k = 1 - np.exp(-2 * np.pi * 300 / SR); z = 0; o = np.empty_like(nz)
    for n in range(len(nz)): z += k * (nz[n] - z); o[n] = z
    y = y + 0.9 * o * (0.5 + 0.5 * np.sin(2 * np.pi * 0.5 * t))
    env = np.minimum(1, t / 0.25) * np.minimum(1, (4 - t) / 0.5)
    y = y * env * 0.32
    return np.stack([y, np.roll(y, 220)], 1)
def tick(): return fade(cut(X["latch_2"], 0.15, 0.32))
for k, root in enumerate([55, 49, 41.2, 46.2, 55]): put(drone(root), 4 * k, -3)
# 1 · same time
o = 0
put(fade(cut(X["whoosh_2"], 0, 0.4)), o - 0.03, -2)
put(fade(cut(X["latch_1"], 0.12, 0.33)), o + 0.9 - 0.066, -4)                 # 06:00
for j in range(6): put(tick(), o + 0.55 + j * 0.14 + 0.12 - 0.09, -9 - (j % 2) * 3)
put(fade(cut(X["impact_2"], 0, 1.5), 0.001, 0.6), o + 1.05 + F, -7)            # DIFFERENT LIFE
put(fade(cut(X["riser_2"], 0, 0.87), 0.05, 0.01), o + 1.85, -12)
put(fade(cut(X["impact_1"], 0, 1.2), 0.001, 0.5), o + 2.72, -6)                 # the lines land
# 2 · $5 a day
o = 4
put(fade(cut(X["impact_1"], 0, 1.0), 0.001, 0.4), o + 0.05 + F - 0.015, -4)
for i in range(0, 365, 9):
    put(fade(cut(X["crt_1"], 0.0, 0.05), 0.001, 0.02), o + 0.45 + 1.95 * (i / 364) ** 0.55, -16)
put(fade(cut(X["riser_1"], 0, 0.84), 0.05, 0.005), o + 2.5 - 0.84, -6)
put(fade(cut(X["impact_2"], 0, 2.0), 0.001, 0.8), o + 2.5 + F - 0.015, -2)     # $1,825
put(fade(cut(X["whoosh_1"], 0.05, 0.6)), o + 2.62 - 0.1, -10)
# 3 · sunk cost trap
o = 8
put(fade(cut(X["whoosh_2"], 0, 0.46)), o + 0.65 - 0.4, -4)
put(fade(cut(X["impact_2"], 0, 2.2), 0.001, 1.0), o + 0.65, -5)                 # splash into the water
put(fade(cut(X["paper_2"], 0.0, 0.8), 0.005, 0.3), o + 0.66, -10)
put(fade(cut(X["latch_2"], 0.15, 0.32)), o + 1.0 + F - 0.09, -8)               # COST
put(fade(cut(X["whoosh_1"], 0.05, 0.6)), o + 1.7 - 0.45, -6)
put(fade(cut(X["impact_1"], 0, 1.4), 0.001, 0.6), o + 1.7 - 0.01, 0)           # the jaws shut
put(fade(cut(X["latch_1"], 0.12, 0.33)), o + 1.7 - 0.06, -2)
for j in range(8): put(fade(cut(X["paper_1"], 0.05 + j * 0.06, 0.1 + j * 0.06), 0.002, 0.01), o + 2.2 + j * 0.07, -18)
# 4 · one more video
o = 12
put(fade(cut(X["whoosh_2"], 0, 0.46)), o + 0.05 - 0.05, -6)
put(fade(cut(X["latch_2"], 0.15, 0.32)), o + 0.12 + F - 0.09, -9)
for k in range(5): put(fade(cut(X["latch_1"], 0.14, 0.3)), o + 0.7 + k * 0.26 - 0.02, -10 - k)
put(fade(cut(X["glitch_2"], 0.1, 0.45)), o + 2.55, -8)
put(fade(cut(X["impact_2"], 0, 1.4), 0.001, 0.6), o + 2.6 + F - 0.015, -3)
# 5 · 7 signs
o = 16
put(fade(cut(X["riser_2"], 0, 0.87), 0.05, 0.01), o + 0.15, -12)
for k in range(7): put(fade(cut(X["crt_1"], 0.0, 0.08), 0.001, 0.03), o + 0.55 + 0.9 * np.sqrt(k / 7), -8)
put(fade(cut(X["impact_1"], 0, 1.4), 0.001, 0.6), o + 1.45 + F - 0.015, -1)    # LOCK
put(fade(cut(X["latch_1"], 0.12, 0.33)), o + 1.45 - 0.05, -4)
put(fade(cut(X["glitch_1"], 0.1, 0.4)), o + 1.47, -12)
put(fade(cut(X["latch_2"], 0.15, 0.32)), o + 3.3, -14)                          # blink
pk = np.abs(bus).max(); lim = 10 ** (-1.5 / 20)
if pk > lim: bus *= lim / pk
y = (np.clip(bus, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/hooks.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes()); w.close()
rms = [20 * np.log10(np.sqrt((bus[int(4*k*SR):int(4*(k+1)*SR)] ** 2).mean()) + 1e-9) for k in range(5)]
print("peak dB", round(20 * np.log10(np.abs(bus).max()), 1), "scene RMS dB", [round(r, 1) for r in rms])
