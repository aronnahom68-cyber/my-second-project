"""Ep01 'One more video': voice + dark bed (ducked under the voice) + hits -> assets/audio/mix_pre.wav (then loudnorm to -14 LUFS)."""
import wave, numpy as np
SR, DUR = 44100, 54.0
N = int(SR * DUR)
RAW = "../pip-hf/assets/audio/raw/"
def load(p):
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()) / 32768
    assert w.getframerate() == SR, p
    return a if a.shape[1] == 2 else np.repeat(a, 2, 1)
def cut(x, a, b=None): return x[int(a * SR):(int(b * SR) if b else None)]
def fade(x, i=0.003, o=0.03):
    x = x.copy(); a, b = int(i * SR), int(o * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x
def lp(y, hz):
    k = 1 - np.exp(-2 * np.pi * hz / SR); z = 0.0; o = np.empty_like(y)
    for n in range(len(y)): z += k * (y[n] - z); o[n] = z
    return o
music = np.zeros((N, 2)); sfx = np.zeros((N, 2))
def put(bus, x, t, db=0.0):
    i = int(round(t * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x)); bus[i:j] += x[:j - i] * 10 ** (db / 20)
X = {k: load(RAW + k + ".wav") for k in ["latch_1", "latch_2", "impact_1", "impact_2", "whoosh_1", "whoosh_2", "paper_1", "paper_2", "glitch_1", "glitch_2", "riser_1", "riser_2", "crt_1", "crt_2", "reel_1", "reel_2", "gears_1"]}
vo = load("assets/audio/vo2.wav")
F = 1 / 30
# ---- bed: a low drone whose root follows the sections, plus a slow pulse that lifts on the fix
t = np.arange(N) / SR
sect = [(0, 46.2), (4.4, 41.2), (9.8, 43.65), (19.95, 46.2), (30.2, 41.2), (38.3, 55.0), (46.5, 49.0), (49.95, 41.2)]
root = np.zeros(N)
for a, f in sect: root[int(a * SR):] = f
root = lp(root, 3.0)                                   # glide between roots
ph = 2 * np.pi * np.cumsum(root) / SR
y = 0.5 * np.sin(ph) + 0.22 * np.sin(1.5 * ph + 1) + 0.16 * np.sin(2.003 * ph + 2) + 0.3 * np.sin(0.5 * ph + 0.4)
nz = lp(np.random.default_rng(5).standard_normal(N), 260)
y = y * (0.8 + 0.2 * np.sin(2 * np.pi * 0.3 * t)) + 1.2 * nz * (0.5 + 0.5 * np.sin(2 * np.pi * 0.45 * t))
# soft heartbeat-ish pulse at 60 BPM under tricks and fix (not in the hook)
pulse = np.zeros(N)
for b in np.arange(9.8, 49.9, 1.0):
    i = int(b * SR); L = int(0.25 * SR); env = np.exp(-np.arange(L) / (0.05 * SR)); pulse[i:i + L] += env[: len(pulse[i:i + L])] * np.sin(2 * np.pi * 52 * np.arange(L) / SR)[: len(pulse[i:i + L])]
lift = np.clip((t - 38.3) / 0.5, 0, 1) * np.clip((49.95 - t) / 0.3, 0, 1)
y = y + pulse * (0.5 + 0.6 * lift)
env = np.minimum(1, t / 0.15) * np.clip((DUR - t) / 1.2, 0, 1)
music += np.stack([y, np.roll(y, 300)], 1) * env[:, None] * 0.3
# ---- hits, on the picture
def H(name, a, b, t, db, fi=0.002, fo=0.03): put(sfx, fade(cut(X[name], a, b), fi, fo), t, db)
H("whoosh_2", 0, 0.46, -0.02, -4)
for k in range(5): H("latch_1", 0.14, 0.3, 0.35 + k * 0.24 - 0.02, -11 - k)
H("glitch_2", 0.1, 0.45, 2.02, -9); H("impact_2", 0, 1.4, 2.13 + F - 0.015, -4, 0.001, 0.6)
H("whoosh_1", 0.05, 0.6, 4.05 - 0.2, -8)
H("latch_2", 0.15, 0.32, 4.56 + F - 0.09, -9); H("paper_2", 0.0, 0.4, 5.78, -6)          # strike LAZY
H("impact_1", 0, 1.2, 7.1 + F - 0.015, -5, 0.001, 0.5)                                       # BY DESIGN
for k in range(3): H("latch_2", 0.15, 0.32, 7.55 + k * 0.22 + 0.25, -13)
H("glitch_1", 0.1, 0.35, 8.4, -14)
H("whoosh_2", 0, 0.46, 9.5 - 0.1, -6)
H("latch_1", 0.12, 0.33, 9.94 + F - 0.066, -8); H("impact_1", 0, 1.0, 11.17 + F - 0.015, -6, 0.001, 0.4)
for t0 in (12.57, 14.3, 15.89): H("paper_1", 0.0, 0.5, t0, -10)
for t0 in (13.7, 15.2): H("latch_1", 0.12, 0.33, t0 - 0.06, -5)
H("reel_1", 0.0, 2.2, 15.95, -16, 0.2, 0.8)
H("impact_2", 0, 1.2, 17.44 + F - 0.015, -6, 0.001, 0.5)
H("whoosh_1", 0.05, 0.6, 19.65 - 0.15, -6)
H("latch_1", 0.12, 0.33, 20.11 + F - 0.066, -8); H("impact_1", 0, 1.0, 21.18 + F - 0.015, -6, 0.001, 0.4)
H("gears_1", 0.0, 0.5, 21.0, -10)                                                            # lever
H("reel_2", 0.0, 2.6, 21.05, -8, 0.05, 0.3)                                                   # reels spinning
for t0, d in ((23.8, -4), (24.61, -4)): H("latch_1", 0.12, 0.33, t0 - 0.06, d)
H("impact_2", 0, 1.8, 25.95 + F - 0.015, -1, 0.001, 0.8); H("riser_2", 0, 0.87, 25.95 - 0.87, -10, 0.05, 0.005)
H("gears_1", 0.0, 0.5, 27.0, -10); H("reel_2", 0.0, 2.9, 27.1, -10, 0.3, 0.6); H("gears_1", 0.0, 0.5, 28.4, -12)
H("whoosh_2", 0, 0.46, 29.9 - 0.05, -5)
H("latch_1", 0.12, 0.33, 30.59 + F - 0.066, -8); H("impact_1", 0, 1.0, 31.63 + F - 0.015, -6, 0.001, 0.4)
for k in range(3): H("crt_1", 0.0, 0.07, 33.45 + k * 0.6, -6, 0.001, 0.03)                  # 3, 2, 1
for k, t0 in enumerate([35.25, 35.95, 36.45, 36.85, 37.15, 37.4, 37.62]): H("whoosh_2", 0.05, 0.3, t0 - 0.02, -10 - k * 0.5)
H("impact_2", 0, 1.0, 35.83 + F - 0.015, -8, 0.001, 0.4)
H("whoosh_1", 0.05, 0.6, 38.0 - 0.15, -8)
H("latch_2", 0.15, 0.32, 38.6 + F - 0.09, -9); H("impact_1", 0, 1.4, 39.45 - 0.01, -2, 0.001, 0.6)  # the floor lands
for t0 in (40.16, 41.81, 44.86): H("latch_1", 0.12, 0.33, t0 + 0.05, -7)
H("paper_1", 0.0, 0.5, 40.6, -12); H("gears_1", 0.0, 0.9, 42.3, -12)
H("latch_1", 0.12, 0.33, 45.66 - 0.05, -2); H("crt_2", 0.0, 0.2, 45.66, -10)                # autoplay OFF
H("paper_2", 0.0, 0.4, 47.75, -6)
H("impact_1", 0, 1.2, 48.55 + F - 0.015, -4, 0.001, 0.5); H("latch_1", 0.12, 0.33, 48.95 - 0.06, -3)
H("crt_1", 0.0, 0.35, 50.6, -6, 0.001, 0.15)                                                  # screen off
H("latch_2", 0.15, 0.32, 51.75, -9); H("latch_1", 0.12, 0.33, 52.55, -4); H("riser_1", 0, 0.84, 52.6 - 0.84, -16, 0.05, 0.005)
# ---- voice, with the bed ducked under it (sidechain on a smoothed voice envelope)
vbus = np.zeros((N, 2)); put(vbus, vo, 0.0, 0)
ve = lp(np.abs(vbus[:, 0]), 6.0); ve = ve / (ve.max() + 1e-9)
duck = 1 - 0.55 * np.clip(ve * 5, 0, 1)
music *= duck[:, None]
mix = vbus * 10 ** (2 / 20) + music + sfx * 10 ** (-3 / 20)
pk = np.abs(mix).max(); mix *= 0.89 / pk
y16 = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/audio/mix_pre.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y16.tobytes()); w.close()
print("ok", round(DUR, 1), "s")
