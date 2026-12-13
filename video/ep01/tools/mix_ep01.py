"""Ep01 'One more video': voice + a sad piano bed (written here, ducked under the voice) + a few soft whooshes.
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

# ---------------- piano ----------------
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def note(m, dur, vel):
    """Additive piano tone: slightly stretched partials, faster decay up high, two detuned strings, soft hammer."""
    f = hz(m); L = int((dur + 1.6) * SR); t = np.arange(L) / SR
    y = np.zeros(L)
    for n in range(1, 11):
        fn = f * n * np.sqrt(1 + 0.0004 * n * n)
        if fn > 9000: break
        a = vel ** (1 + 0.15 * n) / n ** 1.35
        d = np.exp(-t * (0.45 + 0.55 * n) * (f / 220) ** 0.35)
        y += a * d * (np.sin(2 * np.pi * fn * t) + 0.6 * np.sin(2 * np.pi * fn * 1.0007 * t + n))
    y *= np.minimum(1, t / 0.004)
    rel = np.clip((dur + 0.35 - t) / 0.35, 0, 1); y *= rel           # damper
    h = int(0.012 * SR); y[:h] += 0.05 * vel * rng.standard_normal(h) * np.linspace(1, 0, h)
    return y
pno = np.zeros(N)
def play(m, t0, dur, vel):
    x = note(m, dur, vel); i = int(t0 * SR); j = min(N, i + len(x))
    if i < N: pno[i:j] += x[:j - i]

BPM = 72; BEAT = 60 / BPM; BAR = 4 * BEAT
CH = {  # voicings, low to high
    "Am": [45, 52, 57, 60, 64], "F": [41, 48, 53, 57, 60], "C": [36, 43, 48, 52, 55],
    "G": [43, 50, 55, 59, 62], "E": [40, 47, 52, 56, 59], "Dm": [38, 45, 50, 53, 57]}
prog = ["Am", "F", "C", "G", "Am", "F", "C", "E", "Am", "F", "C", "G", "F", "G", "Am", "Am", "Am"]
FIX = 38.3
for b, name in enumerate(prog):
    t0 = b * BAR; v = CH[name]
    if t0 > DUR: break
    if t0 < 9.0 or b >= 15:                                   # hook and ending: slow rolled chords that ring
        for k, m in enumerate(v): play(m, t0 + k * 0.07, BAR * (1.6 if b >= 15 else 1.0), 0.42 - k * 0.03)
        continue
    full = t0 >= FIX - BAR * 0.5
    play(v[0] - 12 if full else v[0], t0, BAR, 0.5)           # bass on the bar
    if full: play(v[0], t0, BAR, 0.35)
    for k, idx in enumerate([1, 2, 3, 4, 3, 2, 3, 2]):        # soft eighth-note arpeggio
        play(v[idx], t0 + k * BEAT / 2, BEAT * 0.9, (0.34 if full else 0.27) * (1.0 if k % 2 == 0 else 0.82))
# a small sad melody over the fix and the payoff (bars 11-14)
mel = [(11, 0, 76, 1.5), (11, 1.5, 74, 0.5), (11, 2, 72, 2),
       (12, 0, 72, 1.5), (12, 1.5, 69, 0.5), (12, 2, 72, 2),
       (13, 0, 74, 2), (13, 2, 71, 2),
       (14, 0, 72, 1), (14, 1, 71, 1), (14, 2, 69, 2)]
for b, beat, m, ln in mel: play(m, b * BAR + beat * BEAT, ln * BEAT, 0.5)
# reverb: stereo noise impulse response, ~2.4 s tail, darker as it decays (FFT convolution)
def reverb(x, secs=2.4):
    L = int(secs * SR); t = np.arange(L) / SR; out = []
    for s in (11, 12):
        ir = np.random.default_rng(s).standard_normal(L) * np.exp(-6.9 * t / secs)
        ir = lp(ir, 3500); ir[: int(0.02 * SR)] *= 0.3; ir /= np.sqrt((ir ** 2).sum())
        n = 1 << int(np.ceil(np.log2(len(x) + L)))
        out.append(np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[: len(x)])
    return np.stack(out, 1)
pno = lp(pno, 5000)
music = np.stack([pno, pno], 1) * 0.75 + reverb(pno) * 0.55
t = np.arange(N) / SR
music *= (np.minimum(1, t / 0.3) * np.clip((DUR - t) / 1.5, 0, 1))[:, None]

# ---------------- soft scene whooshes only ----------------
sfx = np.zeros((N, 2))
X = {k: load(RAW + k + ".wav") for k in ["whoosh_1", "whoosh_2", "riser_2"]}
def H(name, a, b, t, db, fi=0.01, fo=0.08): put(sfx, fade(cut(X[name], a, b), fi, fo), t, db)
for t0, nm in ((4.05 - 0.2, "whoosh_1"), (9.5 - 0.1, "whoosh_2"), (19.65 - 0.15, "whoosh_1"), (29.9 - 0.05, "whoosh_2"), (38.0 - 0.15, "whoosh_1")):
    H(nm, 0.05, 0.6, t0, -12)
H("riser_2", 0, 0.87, 25.95 - 0.87, -16, 0.05, 0.02)
sfx = np.stack([lp(sfx[:, 0], 4000), lp(sfx[:, 1], 4000)], 1)

# ---------------- voice, with the piano ducked under it ----------------
vo = load("assets/audio/vo2.wav")
vbus = np.zeros((N, 2)); put(vbus, vo, 0.0, 0)
vr = np.sqrt((vbus[vbus[:, 0] ** 2 > 1e-5, 0] ** 2).mean())
mr = np.sqrt((music[:, 0] ** 2).mean())
music *= 0.30 * vr / mr                                      # piano sits ~10 dB under the voice
ve = lp(np.abs(vbus[:, 0]), 6.0); ve = ve / (ve.max() + 1e-9)
music *= (1 - 0.4 * np.clip(ve * 5, 0, 1))[:, None]
mix = vbus * 10 ** (2 / 20) + music + sfx
pk = np.abs(mix).max(); mix *= 0.89 / pk
y16 = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/audio/mix_pre.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y16.tobytes()); w.close()
print("ok", round(DUR, 1), "s")
