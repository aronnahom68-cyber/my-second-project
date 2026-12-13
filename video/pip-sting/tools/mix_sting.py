"""Sound for the 5 s sting: muffled arp, the drop on the shock at 1.5, ticks, type, two heartbeats. -> assets/sting.wav"""
import wave, numpy as np
SR, DUR = 44100, 5.0
N = int(SR * DUR)
RAW = "../pip-hf/assets/audio/raw/"
def load(n):
    w = wave.open(RAW + n + ".wav"); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()) / 32768
    return a if a.shape[1] == 2 else np.repeat(a, 2, 1)
def cut(x, a, b): return x[int(a * SR):int(b * SR)]
def fade(x, i=0.003, o=0.02):
    x = x.copy(); a, b = int(i * SR), int(o * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x
bus = np.zeros((N, 2))
def put(x, t, db=0.0):
    i = int(round(t * SR))
    if i < 0: x, i = x[-i:], 0
    j = min(N, i + len(x)); bus[i:j] += x[:j - i] * 10 ** (db / 20)
def lp(x, hz):
    k = 1 - np.exp(-2 * np.pi * hz / SR); y = x.copy()
    for _ in range(2):
        z = np.zeros(2); o = np.empty_like(y)
        for n in range(len(y)): z += k * (y[n] - z); o[n] = z
        y = o
    return y
F = 1 / 30
arp, kick = load("arp_2"), load("beat_2")
kick = 0.45 * kick + 0.55 * np.tanh(4 * kick) / np.tanh(4)
put(fade(lp(cut(arp, 0, 1.5), 900), 0.2, 0.01), 0, -4)          # drafting: the tune behind glass
put(fade(cut(arp, 1.5, 5.0), 0.002, 0.6), 1.5, 0)               # the drop on the shock
put(fade(cut(kick, 1.0, 4.5), 0.002, 0.6), 1.5, -1)
S = {k: load(k) for k in ["latch_1", "latch_2", "impact_1", "whoosh_1", "whoosh_2", "paper_1", "paper_2", "glitch_2", "riser_1"]}
put(fade(cut(S["whoosh_2"], 0, 0.4)), 0.0 + F - 0.052, 0)       # the axes shoot out
for k, t in enumerate([0.45, 0.5, 0.55]):                       # points pinned
    put(fade(cut(S["latch_2"], 0.15, 0.32)), t + F - 0.09, -12 - 2 * k)
put(fade(S["riser_1"][: int(0.75 * SR)], 0.01, 0.005), 1.5 - 0.75, -4)
put(fade(cut(S["impact_1"], 0, 1.2), 0.001, 0.4), 1.5 + F - 0.015, -3)
put(fade(cut(S["paper_2"], 0.0, 0.75)), 1.8, -3)                 # cells assembling
put(fade(cut(S["latch_1"], 0.12, 0.33)), 2.5 + F - 0.066, -3)    # the name lands
put(fade(cut(S["whoosh_1"], 0.05, 0.6)), 2.75 + F - 0.18, -8)    # the rule cuts
put(fade(cut(S["glitch_2"], 0.14, 0.7)), 3.0, -14)               # the subline decodes
for t, d in [(4.0, -4), (4.25, -7)]:                             # ba-dum
    put(fade(cut(S["impact_1"], 0, 0.25), 0.001, 0.12), t + F - 0.015, d)
pk = np.abs(bus).max(); bus *= 10 ** (-1.5 / 20) / pk if pk > 10 ** (-1.5 / 20) else 1
y = (np.clip(bus, -1, 1) * 32767).astype(np.int16)
w = wave.open("assets/sting.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes()); w.close()
