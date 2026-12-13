"""Build the film's two sound lanes from the generated loops and effects.

  assets/audio/music.wav  the bed: synth arp + kick, cut to the picture's sections
  assets/audio/sfx.wav    every effect, each placed so its peak lands one frame after its picture

Both lanes share one gain and one linked limiter, so together they sit at about -14 LUFS with
true peak at or under -1 dBTP. Run from the project folder:  python3 tools/mix_audio.py
"""
import re
import subprocess
import wave

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

SR = 44100
DUR = 21.5
N = int(DUR * SR)
RAW = "assets/audio/raw/"
FRAME = 1 / 30


def load(name):
    w = wave.open(RAW + name + ".wav")
    assert w.getframerate() == SR
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, w.getnchannels())
    a = a.astype(np.float64) / 32768
    return a if a.shape[1] == 2 else np.repeat(a, 2, axis=1)


def db(x):
    return 10 ** (x / 20)


def fade(x, fin=0.004, fout=0.01):
    x = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    if a:
        x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


def place(bus, clip, t, gain_db=0.0):
    i = int(round(t * SR))
    if i < 0:
        clip, i = clip[-i:], 0
    j = min(N, i + len(clip))
    if j > i:
        bus[i:j] += clip[: j - i] * db(gain_db)


def cut(src, a, b):
    return src[int(a * SR): int(b * SR)]


def onepole_lp(x, hz):
    # two cascaded one-pole low-passes: a soft "through the wall" muffle
    k = 1 - np.exp(-2 * np.pi * hz / SR)
    y = x.copy()
    for _ in range(2):
        z = np.zeros(2)
        out = np.empty_like(y)
        for n in range(len(y)):
            z += k * (y[n] - z)
            out[n] = z
        y = out
    return y


def saturate(x, drive=4.0, mix=0.55):
    # the kicks live under 150 Hz; harmonics make them read on a phone speaker
    return (1 - mix) * x + mix * np.tanh(drive * x) / np.tanh(drive)


def env(points):
    """Piecewise-linear gain curve over the film: [(t, gain), ...]."""
    ts = np.arange(N) / SR
    return np.interp(ts, [p[0] for p in points], [p[1] for p in points])[:, None]


# ---------------------------------------------------------------- music
arp1, arp2 = load("arp_1"), load("arp_2")
kick1, kick2 = saturate(load("beat_1")), saturate(load("beat_2"))
arps, kicks = np.zeros((N, 2)), np.zeros((N, 2))

# 0-2.0 hook: arp_2 muffled behind the reels (file 7.5-9.5, so the loop back from 21.5 is seamless)
place(arps, fade(onepole_lp(cut(arp2, 7.5, 9.55), 900), 0.002, 0.05), 0.0, 3)
# 2.0 the drop: arp_2 restarts from its top with the kick on the downbeat
place(arps, fade(cut(arp2, 0.0, 8.0), 0.002, 0.03), 2.0)
place(kicks, fade(cut(kick2, 1.0, 9.0), 0.002, 0.03), 2.0)
# 10.0 art: the second arp and the busier kick pattern take over; both stop dead at 17.05
place(arps, fade(cut(arp1, 0.265, 7.315), 0.003, 0.012), 10.0)
place(kicks, fade(cut(kick1, 0.5, 7.55), 0.003, 0.012), 10.0, 1.5)
# 17.05-17.5 silence under the gold dot; 17.5 slam back in. The arp runs on into the hook's position.
place(arps, fade(cut(arp2, 3.5, 7.5), 0.001, 0.004), 17.5)
place(kicks, fade(cut(kick2, 5.0, 9.0), 0.001, 0.004), 17.5)
# the re-roll takes the kick away and muffles the arp back into the hook's state
kicks *= env([(0, 1), (20.35, 1), (21.1, 0), (DUR, 0)])
i0 = int(20.2 * SR)
w = env([(0, 0), (20.35, 0), (21.15, 1), (DUR, 1)])[i0:]
arps[i0:] = arps[i0:] * (1 - w) + onepole_lp(arps[i0:], 700) * w * db(-3)
# duck the bed under the three big hits
music = (arps + kicks) * env([(0, 1), (1.5, 1), (1.53, db(-5)), (1.9, 1), (17.5, 1), (17.53, db(-5)), (18.0, 1),
                              (19.5, 1), (19.53, db(-5)), (19.95, 1), (DUR, 1)])

# ---------------------------------------------------------------- effects
S = {k: load(k) for k in ["reel_1", "reel_2", "latch_1", "latch_2", "impact_1", "impact_2", "whoosh_1",
                          "whoosh_2", "paper_1", "paper_2", "gears_1", "gears_2", "crt_1", "crt_2",
                          "glitch_1", "glitch_2", "paint_1", "paint_2", "riser_1", "riser_2"]}
PEAK = {"latch_1": 0.186, "latch_2": 0.24, "impact_1": 0.015, "impact_2": 0.0, "whoosh_1": 0.231,
        "whoosh_2": 0.052, "paper_1": 0.332, "paper_2": 0.61, "crt_1": 0.114, "crt_2": 0.013,
        "glitch_1": 0.199, "glitch_2": 0.162, "paint_1": 0.003, "paint_2": 0.015}
sfx = np.zeros((N, 2))


SFX_DB = 7.0  # effects sit 3-6 dB over the bed on a phone speaker


def hit(name, t, gain_db=0.0, clip=None):
    c = S[name] if clip is None else clip
    place(sfx, fade(c, 0.001, 0.02), t + FRAME - PEAK.get(name, 0), gain_db + SFX_DB)


# hook: four reels spin, each lock takes one away
spin = cut(S["reel_2"], 0.1, 1.4)
steps = env([(0, 0), (0.35, 0), (0.42, 1), (1.05, 1), (1.06, 0.72), (1.2, 0.72), (1.21, 0.48),
             (1.35, 0.48), (1.36, 0.24), (1.5, 0.24), (1.51, 0), (DUR, 0)])
spin_bus = np.zeros((N, 2))
place(spin_bus, spin, 0.35 - 0.07)
sfx += spin_bus * steps * db(SFX_DB + 3)
hit("latch_1", 0.35, -2)  # the lever: the reels start
for L, name in zip([1.05, 1.2, 1.35, 1.5], ["latch_1", "latch_2", "latch_1", "latch_2"]):
    hit(name, L, -3 if L < 1.5 else 0)
hit("impact_1", 1.5, -4)
# jump, the sheet arrives, glyphs rain, stamps
hit("whoosh_2", 1.85, 2)
hit("paper_1", 2.22, 0)
hit("paper_2", 2.3, -4)
hit("paper_1", 2.42, -5, cut(S["paper_1"], 0.2, 0.6))
hit("latch_2", 2.66, -9)
hit("paper_1", 3.35, 6)
# the collage re-deals itself on three beats: a riffle of paper each time
hit("paper_2", 4.0, -1, cut(S["paper_2"], 0.3, 0.75))
hit("paper_1", 4.5, -3, cut(S["paper_1"], 0.25, 0.7))
hit("paper_2", 4.75, -2, cut(S["paper_2"], 0.3, 0.75))
# the compass cuts the gear, the iris opens onto the machine
place(sfx, fade(cut(S["gears_1"], 1.2, 2.55), 0.05, 0.3), 5.5, SFX_DB - 1)
hit("latch_1", 6.02, -1)
place(sfx, fade(cut(S["gears_2"], 0.4, 2.6), 0.15, 0.4), 6.1, SFX_DB - 7)
place(sfx, fade(cut(S["gears_2"], 0.4, 2.6), 0.2, 0.6), 8.2, SFX_DB - 9)
hit("crt_2", 7.42, -4)
hit("crt_2", 8.55, -7)
# push in, swirl, the paint lands
hit("whoosh_1", 9.8, 2)
hit("paint_1", 10.0, -3)
# ASCII scan, code
hit("glitch_1", 13.3, -1)
hit("glitch_2", 13.95, -5)
# CRT off, the riser into silence, the slam
hit("crt_1", 16.55, 1)
place(sfx, fade(S["riser_2"][: int(0.85 * SR)], 0.01, 0.006), 17.47 - 0.85, SFX_DB - 3)
# the gold dot beats twice (ba-dum) under the riser
for tb, gdb in [(17.12, -6), (17.3, -9)]:
    hit("impact_1", tb, gdb, fade(cut(S["impact_1"], 0, 0.22), 0.001, 0.12))
hit("impact_2", 17.5, -10, fade(cut(S["impact_2"], 0, 0.7), 0.001, 0.25))
hit("impact_1", 17.5, -4)
hit("latch_1", 17.5, -3)
hit("paint_1", 17.5, -5)
hit("glitch_2", 17.5, -4, cut(S["glitch_2"], 0.14, 0.34))
# montage: each hard cut plays a sliver of that world's own sound
sig = {"math": ("paper_1", 0.30), "mech": ("latch_1", 0.15), "art": ("paint_2", 0.0), "code": ("glitch_2", 0.14)}
order = ["math", "mech", "art", "code"]
f = int(round(17.5 * 30))
for i, n in enumerate([6, 6, 6, 6, 4, 4, 4, 4, 4, 4, 3, 3, 3, 3]):
    if i:
        name, a = sig[order[i % 4]]
        c = fade(cut(S[name], a, a + min(0.09, n / 30 - 0.01)), 0.001, 0.015)
        place(sfx, c, f / 30 + FRAME, SFX_DB - 3 - (1 if i > 9 else 0))
    f += n
# the plain Pip slams back, the words land, the re-roll spins up and locks into frame 0
hit("impact_1", 19.5, -3)
hit("latch_2", 19.58, -6)
spin2 = cut(S["reel_1"], 0.2, 1.1)
rise = env([(0, 0), (20.35, 0), (20.45, 0.8), (21.05, 1.0), (21.2, 1.0), (21.21, 0), (DUR, 0)])
b2 = np.zeros((N, 2))
place(b2, spin2, 20.35)
sfx += b2 * rise * db(SFX_DB)
hit("latch_1", 21.2, -2)
hit("latch_2", 21.215, -6)


# ---------------------------------------------------------------- levels
def write(path, x):
    y = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    summ = r[r.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1))
    return I, tp


def resample4(x):
    """4x band-limited up-sampling by zero-padding the spectrum (numpy only)."""
    X = np.fft.rfft(x, axis=0)
    Y = np.zeros((4 * len(x) // 2 + 1, x.shape[1]), dtype=complex)
    Y[: len(X)] = X
    return np.fft.irfft(Y, 4 * len(x), axis=0) * 4


def limiter_gain(mix, ceiling_db):
    """Linked look-ahead limiter: one gain curve for both lanes, so their sum never passes the ceiling.
    Peaks are detected on a 4x up-sampled copy, which catches most inter-sample (true) peaks."""
    up = resample4(mix)
    lvl = np.abs(up).max(axis=1)[: 4 * N].reshape(-1, 4).max(axis=1)
    need = np.minimum(1.0, db(ceiling_db) / np.maximum(lvl, 1e-9))
    look = int(0.003 * SR)
    gmin = swv(np.pad(need, (look, look), constant_values=1.0), 2 * look + 1).min(axis=1)
    rel = np.exp(-1 / (0.08 * SR))
    gain, cur = np.empty(N), 1.0
    for i in range(N):
        cur = gmin[i] if gmin[i] < cur else gmin[i] + (cur - gmin[i]) * rel
        gain[i] = cur
    return gain


tmp = "/tmp/_pip_mix.wav"
m0, s0 = music, sfx
g = 1.0
for _ in range(8):
    music, sfx = m0 * g, s0 * g
    gain = limiter_gain(music + sfx, -1.5)
    music, sfx = music * gain[:, None], sfx * gain[:, None]
    write(tmp, music + sfx)
    I, tp = measure(tmp)
    if abs(I + 14.0) < 0.2:
        break
    g *= db(-14.0 - I)

write("assets/audio/music.wav", music)
write("assets/audio/sfx.wav", sfx)
Im, _ = measure("assets/audio/music.wav")
Is, _ = measure("assets/audio/sfx.wav")
print(f"mix {I:.1f} LUFS, true peak {tp:.1f} dBTP | music {Im:.1f} LUFS | sfx {Is:.1f} LUFS | "
      f"limiter max reduction {20 * np.log10(gain.min()):.1f} dB, "
      f"over 3 dB for {np.mean(gain < db(-3)) * DUR:.2f} s")
for t0 in np.unique((np.where(gain < db(-3))[0] / SR).round(1)):
    print("  limiting > 3 dB near", t0)
