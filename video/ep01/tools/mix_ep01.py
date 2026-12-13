"""Ep01 'One more video': voice + an air-vent hum (room tone, gently ducked under the voice) + a few soft whooshes.
-> assets/audio/mix_pre.wav (then loudnorm to -14 LUFS). No clanks, ticks or gear sounds."""
import wave, numpy as np
SR, DUR = 44100, 54.0
N = int(SR * DUR)
RAW = "../pip-hf/assets/audio/raw/"
rng = np.random.default_rng(7)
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
def put(bus, x, t, db=0.0):
    i = int(round(t * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x)); bus[i:j] += x[:j - i] * 10 ** (db / 20)

# ---------------- room tone: an air vent humming ----------------
t = np.arange(N) / SR
def brown(seed):                                          # deep rumbling noise (integrated white noise)
    w = np.random.default_rng(seed).standard_normal(N); y = np.cumsum(w); return y - lp(y, 8.0)
air = []
for s in (21, 22):
    x = lp(brown(s), 700) * 0.9 + lp(np.random.default_rng(s + 10).standard_normal(N), 1800) * 0.06  # airflow + a bit of hiss
    air.append(x / np.sqrt((x ** 2).mean()))
air = np.stack(air, 1)
mot = 0.55 * np.sin(2 * np.pi * 60 * t) + 0.25 * np.sin(2 * np.pi * 120 * t + 1) + 0.08 * np.sin(2 * np.pi * 180 * t + 2)  # fan motor
mot *= 0.9 + 0.1 * np.sin(2 * np.pi * 0.13 * t)
wob = 1 + 0.06 * np.sin(2 * np.pi * 0.07 * t) + 0.04 * np.sin(2 * np.pi * 0.19 * t + 1)          # slow drift, like a real vent
music = (air * 0.9 + mot[:, None] * 0.35) * wob[:, None]
music *= (np.minimum(1, t / 0.4) * np.clip((DUR - t) / 1.5, 0, 1))[:, None]

# ---------------- soft scene whooshes only ----------------
sfx = np.zeros((N, 2))
X = {k: load(RAW + k + ".wav") for k in ["whoosh_1", "whoosh_2", "riser_2"]}
def H(name, a, b, t, db, fi=0.01, fo=0.08): put(sfx, fade(cut(X[name], a, b), fi, fo), t, db)
for t0, nm in ((4.05 - 0.2, "whoosh_1"), (9.5 - 0.1, "whoosh_2"), (19.65 - 0.15, "whoosh_1"), (29.9 - 0.05, "whoosh_2"), (38.0 - 0.15, "whoosh_1")):
    H(nm, 0.05, 0.6, t0, -12)
H("riser_2", 0, 0.87, 25.95 - 0.87, -16, 0.05, 0.02)
sfx = np.stack([lp(sfx[:, 0], 4000), lp(sfx[:, 1], 4000)], 1)

# ---------------- voice, with the hum ducked under it ----------------
vo = load("assets/audio/vo2.wav")
vbus = np.zeros((N, 2)); put(vbus, vo, 0.0, 0)
vr = np.sqrt((vbus[vbus[:, 0] ** 2 > 1e-5, 0] ** 2).mean())
mr = np.sqrt((music[:, 0] ** 2).mean())
music *= 0.22 * vr / mr                                      # hum sits ~13 dB under the voice
ve = lp(np.abs(vbus[:, 0]), 6.0); ve = ve / (ve.max() + 1e-9)
music *= (1 - 0.25 * np.clip(ve * 5, 0, 1))[:, None]
mix = vbus * 10 ** (2 / 20) + music + sfx
pk = np.abs(mix).max(); mix *= 0.89 / pk
y16 = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/audio/mix_pre.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y16.tobytes()); w.close()
print("ok", round(DUR, 1), "s")
