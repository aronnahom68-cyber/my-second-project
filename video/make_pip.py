"""Pip wears the world: a vertical short (720x1280, 30 fps) in the "pixel creature wears different art styles" look.

Run: python3 video/make_pip.py           -> video/pip_worlds.mp4
     python3 video/make_pip.py 3 9 15     -> preview stills video/still_<t>.png
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 720, 1280, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FD = "/usr/share/fonts/truetype/dejavu/"
F = lambda name, size: ImageFont.truetype(FD + name, size)
f_title = F("DejaVuSans-Bold.ttf", 56)
f_mid = F("DejaVuSans-Bold.ttf", 34)
f_mono = F("DejaVuSansMono.ttf", 21)
f_monob = F("DejaVuSansMono-Bold.ttf", 22)

SALMON = (217, 119, 87)
GOLD = (255, 196, 40)
GREEN = (60, 255, 130)

# creature geometry (center, size)
CX, CY = W / 2, 600
BW, BH = 500, 350

# timeline
INTRO, WLEN, OUTRO, TR = 2.6, 6.0, 5.0, 0.6
WORLDS = ["math", "mech", "art", "code"]
OUTRO_START = INTRO + WLEN * len(WORLDS)
TOTAL = OUTRO_START + OUTRO
STATS = {}


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def text_c(d, y, s, font, fill, stroke=0, sfill=(0, 0, 0)):
    d.text(((W - d.textlength(s, font=font)) / 2, y), s, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def body_box(bob=0):
    return (CX - BW / 2, CY - BH / 2 + bob, CX + BW / 2, CY + BH / 2 + bob)


def body_mask(bob):
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    x0, y0, x1, y1 = body_box(bob)
    d.rectangle([x0, y0, x1, y1], fill=255)
    d.rectangle([CX - 12, y0 - 62, CX + 12, y0], fill=255)  # antenna
    d.rectangle([CX - 26, y0 - 110, CX + 26, y0 - 58], fill=255)  # antenna block
    return m


# ---------------- painterly brush strokes ----------------
def paint(size, field, color, n, length=(8, 18), width=(3, 6), seed=0, img=None):
    r = np.random.default_rng(seed)
    w, h = size
    img = img or Image.new("RGB", size, (20, 40, 110))
    d = ImageDraw.Draw(img)
    for _ in range(n):
        x, y = r.uniform(0, w), r.uniform(0, h)
        L = r.uniform(*length)
        pts = [(x, y)]
        for _ in range(4):
            a = field(x, y)
            x += math.cos(a) * L / 4
            y += math.sin(a) * L / 4
            pts.append((x, y))
        d.line(pts, fill=color(pts[0][0], pts[0][1], r), width=int(r.uniform(*width)), joint="curve")
    return img


def swirl_field(vortices, base=0.0):
    def f(x, y):
        vx, vy = math.cos(base), math.sin(base)
        for cx, cy, s, rad in vortices:
            dx, dy = x - cx, y - cy
            d2 = dx * dx + dy * dy + 1
            k = s * math.exp(-d2 / (2 * rad * rad))
            vx += -dy / math.sqrt(d2) * k
            vy += dx / math.sqrt(d2) * k
        return math.atan2(vy, vx)
    return f


BLUES = [(22, 46, 120), (35, 70, 160), (60, 105, 190), (100, 150, 215), (150, 190, 230), (30, 55, 135)]


def jit(c, r, a=18):
    return tuple(int(max(0, min(255, v + r.uniform(-a, a)))) for v in c)


def star(d, img_size, x, y, rad, r):
    for k in range(int(rad * 2.2), 0, -3):
        col = (250, 225, 90) if k < rad else (230, 215, 140) if k < rad * 1.5 else (170, 190, 200)
        for a in np.linspace(0, 2 * math.pi, max(8, k)):
            a2 = a + 0.4
            d.line([(x + k * math.cos(a), y + k * math.sin(a)), (x + k * math.cos(a2), y + k * math.sin(a2))],
                   fill=jit(col, r, 20), width=3)


def build_art_bg():
    vort = [(420, 380, 3.0, 140), (200, 520, -2.4, 110), (560, 620, 2.2, 100), (330, 220, 1.6, 90)]
    fld = swirl_field(vort, base=0.15)

    def col(x, y, r):
        if y > 860:
            return jit((25, 45, 105), r)
        c = BLUES[int(r.integers(0, len(BLUES)))]
        dd = min(math.hypot(x - vx, y - vy) / rad for vx, vy, _, rad in vort)
        if 0.6 < dd < 1.0 and r.random() < 0.35:
            c = (210, 220, 230)
        return jit(c, r)

    img = paint((W, H), fld, col, 16000, seed=1)
    d = ImageDraw.Draw(img)
    r = np.random.default_rng(2)
    # moon
    star(d, img.size, 600, 170, 55, r)
    d.ellipse([560, 125, 650, 215], fill=(245, 200, 60))
    d.ellipse([580, 115, 660, 200], fill=(40, 70, 150))
    for sx, sy, sr in [(90, 140, 22), (250, 110, 18), (470, 260, 20), (120, 330, 16), (660, 420, 18), (60, 640, 14), (300, 690, 16)]:
        star(d, img.size, sx, sy, sr, r)
    # hills + village
    paint((W, H), lambda x, y: 0.05 * math.sin(x / 60), lambda x, y, rr: jit((35, 70, 120), rr), 0, img=img)
    pts = [(0, 880)] + [(x, 860 - 40 * math.sin(x / 140)) for x in range(0, W + 10, 10)] + [(W, H), (0, H)]
    d.polygon(pts, fill=(28, 52, 110))
    for i in range(3000):
        x, y = r.uniform(0, W), r.uniform(860, H)
        d.line([(x, y), (x + r.uniform(6, 14), y + r.uniform(-2, 2))], fill=jit((30, 60, 120) if y < 1050 else (40, 80, 60), r), width=3)
    for i in range(16):
        hx, hy = 30 + i * 44 + r.uniform(-8, 8), 940 + r.uniform(-20, 60)
        hw, hh = r.uniform(30, 44), r.uniform(26, 40)
        d.rectangle([hx, hy, hx + hw, hy + hh], fill=jit((70, 100, 170), r, 25), outline=(20, 30, 60), width=2)
        d.polygon([(hx - 4, hy), (hx + hw / 2, hy - 18), (hx + hw + 4, hy)], fill=jit((40, 55, 110), r), outline=(20, 30, 60))
        if r.random() < 0.6:
            d.rectangle([hx + 8, hy + 10, hx + 16, hy + 18], fill=(250, 210, 80))
    # church spire
    d.polygon([(380, 960), (392, 840), (404, 960)], fill=(30, 40, 90), outline=(15, 20, 50))
    # cypress
    cyp = [(40, 1180), (60, 900), (80, 760), (95, 600), (110, 760), (130, 900), (150, 1180)]
    d.polygon(cyp, fill=(25, 45, 25))
    for i in range(900):
        x, y = r.uniform(45, 145), r.uniform(620, 1180)
        if abs(x - 95) < (y - 600) / 580 * 55 + 4:
            d.line([(x, y), (x + r.uniform(-4, 4), y - r.uniform(8, 16))], fill=jit((35, 70, 35), r, 15), width=3)
    STATS["art"] = 16000 + 3000 + 900
    return img


def build_art_tex():
    w, h = int(BW), int(BH) + 120
    fld = swirl_field([(w * 0.5, h * 0.6, 3.0, 60), (w * 0.2, h * 0.75, -2, 50), (w * 0.8, h * 0.75, 2, 50)], base=0.0)

    def col(x, y, r):
        dd = math.hypot(x - w * 0.5, y - h * 0.6)
        if dd < 55:
            return jit((235, 120, 40) if r.random() < 0.6 else (250, 190, 70), r)
        if y > h * 0.82:
            return jit((40, 70, 150), r)
        return jit(BLUES[int(r.integers(0, len(BLUES)))], r)

    img = paint((w, h), fld, col, 9000, length=(6, 14), width=(3, 5), seed=5)
    return img


def build_math_bg():
    img = Image.new("RGB", (W, H), (244, 244, 240))
    d = ImageDraw.Draw(img)
    for x in range(0, W, 24):
        d.line([(x, 0), (x, H)], fill=(222, 222, 222))
    for y in range(0, H, 24):
        d.line([(0, y), (W, y)], fill=(222, 222, 222))
    d.line([(0, 1000), (W, 1000)], fill=(150, 150, 150), width=2)
    d.line([(360, 0), (360, H)], fill=(200, 200, 200), width=1)
    r = random.Random(4)
    fs = F("DejaVuSerif-Italic.ttf", 28) if os.path.exists(FD + "DejaVuSerif-Italic.ttf") else F("DejaVuSerif.ttf", 28)
    forms = ["e^iπ + 1 = 0", "∑ 1/n² = π²/6", "∇·E = ρ/ε₀", "φ = (1+√5)/2", "∫ e^-x² dx = √π", "a² + b² = c²",
             "f'(x) = lim Δy/Δx", "∂u/∂t = α ∇²u"]
    for i, s in enumerate(forms):
        d.text((r.uniform(10, 420), 240 + i * 105 + r.uniform(-20, 20)), s, font=fs, fill=(150, 150, 150))
    # geometric solids (gray)
    d.polygon([(40, 1060), (150, 1020), (190, 1110), (80, 1150)], fill=(200, 200, 200), outline=(40, 40, 40))
    d.polygon([(560, 1040), (680, 1040), (620, 940)], fill=(90, 90, 90), outline=(20, 20, 20))
    d.polygon([(600, 1120), (690, 1080), (700, 1180), (610, 1210)], fill=(40, 40, 40))
    # bar chart
    for i, v in enumerate([40, 70, 110, 90, 150, 120, 180]):
        d.rectangle([240 + i * 26, 1200 - v, 260 + i * 26, 1200], fill=(170, 170, 170), outline=(90, 90, 90))
    d.ellipse([20, 60, 130, 170], outline=(30, 30, 30), width=3)
    d.line([(75, 60), (75, 170)], fill=(30, 30, 30), width=2)
    d.line([(20, 115), (130, 115)], fill=(30, 30, 30), width=2)
    return img


SYMS = "∑∫∂∇√∞πλΔΩ∈±≈≠θμσ∮∏αβγ0123456789+−×÷=<>()[]{}xyz"


def build_math_tex():
    w, h = int(BW), int(BH)
    img = Image.new("RGB", (w, h), (10, 10, 10))
    d = ImageDraw.Draw(img)
    r = random.Random(9)
    n = 0
    for _ in range(170):
        s = r.choice(SYMS)
        sz = r.randint(18, 72)
        f = F(r.choice(["DejaVuSans-Bold.ttf", "DejaVuSerif.ttf", "DejaVuSansMono.ttf"]), sz)
        x, y = r.uniform(-10, w - 10), r.uniform(-10, h - 10)
        if r.random() < 0.28:
            bw_ = sz * 0.9
            d.rectangle([x - 4, y - 2, x + bw_, y + sz * 1.1], fill=(245, 245, 245), outline=(10, 10, 10), width=2)
            d.text((x, y), s, font=f, fill=(10, 10, 10))
        else:
            d.text((x, y), s, font=f, fill=(240, 240, 240))
        n += 1
    STATS["math"] = n
    return img


def math_label(d, bob):
    x0, y0, x1, y1 = body_box(bob)
    lx0, ly0 = CX - 150, y1 - 80
    d.rectangle([lx0, ly0, lx0 + 300, ly0 + 58], fill=SALMON, outline=(20, 20, 20), width=3)
    d.text((lx0 + 22, ly0 + 10), "e^iπ + 1 = 0", font=F("DejaVuSerif.ttf", 30), fill=(255, 255, 255))


def gear_poly(cx, cy, r, teeth, ang):
    pts = []
    n = teeth * 4
    for i in range(n):
        a = ang + i * 2 * math.pi / n
        rr = r if (i % 4) in (0, 1) else r * 0.84
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def gear(d, cx, cy, r, teeth, ang, base=(150, 150, 156), dark=(25, 25, 28)):
    d.polygon(gear_poly(cx + 3, cy + 4, r, teeth, ang), fill=(15, 15, 15))  # shadow
    d.polygon(gear_poly(cx, cy, r, teeth, ang), fill=base, outline=dark)
    lite = tuple(min(255, c + 45) for c in base)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72], fill=tuple(max(0, c - 25) for c in base), outline=dark, width=2)
    d.arc([cx - r * 0.66, cy - r * 0.66, cx + r * 0.66, cy + r * 0.66], 200, 300, fill=lite, width=3)
    for k in range(5):
        a = ang * 0.5 + k * 2 * math.pi / 5
        hx, hy = cx + r * 0.45 * math.cos(a), cy + r * 0.45 * math.sin(a)
        d.ellipse([hx - r * 0.1, hy - r * 0.1, hx + r * 0.1, hy + r * 0.1], fill=dark)
    d.ellipse([cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18], fill=lite, outline=dark, width=2)


def mech_bg(t):
    img = Image.new("RGB", (W, H))
    a = np.linspace(60, 30, H).astype(np.uint8)
    img = Image.fromarray(np.repeat(np.repeat(a[:, None, None], W, 1), 3, 2))
    d = ImageDraw.Draw(img)
    for cx, cy, r, n, sp in [(90, 150, 150, 16, 0.4), (420, 90, 100, 12, -0.6), (690, 300, 170, 18, 0.35), (30, 520, 120, 14, -0.5),
                             (700, 760, 130, 14, 0.5), (60, 1080, 170, 18, -0.3), (640, 1160, 140, 16, 0.45)]:
        gear(d, cx, cy, r, n, t * sp, base=(78, 78, 82), dark=(35, 35, 38))
    # conveyor
    d.rectangle([0, 905, W, 960], fill=(45, 45, 48), outline=(15, 15, 15))
    off = -(t * 90) % 36
    for x in np.arange(off - 36, W, 36):
        d.rectangle([x, 912, x + 20, 952], fill=(110, 110, 114), outline=(20, 20, 20))
    return img


def mech_tex(t):
    w, h = int(BW), int(BH)
    g = np.linspace(205, 140, h).astype(np.uint8)
    img = Image.fromarray(np.repeat(np.repeat(g[:, None, None], w, 1), 3, 2))
    d = ImageDraw.Draw(img)
    d.rectangle([14, 14, w - 14, h - 14], fill=(28, 28, 30))
    specs = [(110, 250, 58, 12, 1.0), (215, 270, 42, 10, -1.3), (300, 260, 52, 11, 1.1), (395, 245, 48, 10, -1.2),
             (250, 160, 40, 10, 1.4), (160, 150, 30, 8, -1.6), (350, 150, 30, 8, 1.6), (440, 120, 28, 8, -1.4)]
    for cx, cy, r, n, sp in specs:
        gear(d, cx, cy, r, n, t * sp, base=(175, 175, 180), dark=(20, 20, 20))
    gear(d, 250, 160, 60, 12, -t * 1.2, base=(225, 95, 50), dark=(60, 20, 10))
    d.rectangle([30, 26, 140, 40], fill=(90, 90, 92))
    for k in range(10):
        d.line([(34 + k * 10, 28), (34 + k * 10, 38)], fill=(30, 30, 30))
    STATS["mech"] = len(specs) + 1
    return img


CODE = [
    "export const camAt = (t: number) => {",
    "  const k = clamp(t, 0, 1);",
    "  return lerp(A, B, ease(k));",
    "}",
    "export function pip(world, depth = 3) {",
    "  const core = \"#FFC428\"; // never changes",
    "  wear(world);  // math | mech | art | code",
    "  return depth > 0",
    "    ? pip(next(world), depth - 1)",
    "    : core;      // still the same me",
    "}",
]


def code_bg(t):
    img = Image.new("RGB", (W, H), (3, 14, 6))
    d = ImageDraw.Draw(img)
    r = random.Random(int(t * 8))
    # tunnel frames
    for k in range(8):
        z = ((k + t * 0.6) % 8) / 8
        s = 0.15 + z * 1.1
        bx, by = W / 2 * s * 1.2, H / 2 * s * 0.9
        c = int(25 + 90 * z)
        d.rectangle([CX - bx, CY - by, CX + bx, CY + by], outline=(10, c, 30), width=2)
    for x in range(0, W, 20):
        for y in range(0, H, 26):
            if r.random() < 0.08:
                d.text((x, y), r.choice("01{}<>=;:()[]#"), font=f_mono, fill=(20, r.randint(70, 150), 50))
    return img


def code_tex(t):
    w, h = int(BW), int(BH)
    img = Image.new("RGB", (w, h), (6, 30, 14))
    d = ImageDraw.Draw(img)
    fm = F("DejaVuSansMono.ttf", 15)
    shown = int(t * 60)
    n = 0
    for i, line in enumerate(CODE):
        s = line[: max(0, shown - n)]
        n += len(line)
        y = 18 + i * 22
        if "core" in line:
            d.rectangle([10, y - 2, w - 10, y + 19], fill=(70, 30, 30))
        d.text((18, y), s, font=fm, fill=GOLD if "core" in line else (120, 255, 160))
    STATS["code"] = sum(len(c) for c in CODE)
    return img


# ---------------- limbs per world ----------------
def limbs(d, world, bob, t):
    x0, y0, x1, y1 = body_box(bob)
    my = (y0 + y1) / 2 - 10
    step = math.sin(t * 7) * 6
    if world == "math":
        fb = F("DejaVuSerif-Bold.ttf", 170) if os.path.exists(FD + "DejaVuSerif-Bold.ttf") else F("DejaVuSans-Bold.ttf", 170)
        d.text((x0 - 120, my - 100), "∋", font=fb, fill=(10, 10, 10))
        d.text((x1 + 5, my - 100), "∈", font=fb, fill=(10, 10, 10))
        fp = F("DejaVuSerif-Bold.ttf", 150) if os.path.exists(FD + "DejaVuSerif-Bold.ttf") else fb
        d.text((x0 + 70, y1 - 40 + step), "π", font=fp, fill=(10, 10, 10))
        d.text((x1 - 160, y1 - 40 - step), "π", font=fp, fill=(10, 10, 10))
    elif world == "mech":
        for side in (-1, 1):
            bx = x0 if side < 0 else x1
            hx = bx + side * 120
            d.rectangle([min(bx, bx + side * 80), my - 12, max(bx, bx + side * 80), my + 12], fill=(170, 170, 175), outline=(30, 30, 30), width=2)
            d.ellipse([hx - 44, my - 44, hx + 44, my + 44], fill=(170, 170, 175), outline=(30, 30, 30), width=3)
            ja, jb = hx + side * 5, hx + side * 60
            d.rectangle([min(ja, jb), my - 16, max(ja, jb), my + 16], fill=(42, 42, 45))
        for i, fx in enumerate((0.14, 0.32, 0.6, 0.78)):
            lx = x0 + BW * fx
            s = step if i % 2 else -step
            pts = []
            for k in range(9):
                pts.append((lx + (16 if k % 2 else -16), y1 + 8 + k * 9 + s * k / 9))
            d.line(pts, fill=(185, 185, 190), width=5)
            d.rectangle([lx - 26, y1 + 82 + s, lx + 26, y1 + 96 + s], fill=(120, 120, 124), outline=(25, 25, 25), width=2)
    elif world == "art":
        for side in (-1, 1):
            hx = (x0 - 80) if side < 0 else (x1 + 80)
            d.ellipse([hx - 62, my - 62, hx + 62, my + 62], fill=(248, 205, 60))
            d.ellipse([hx - 62 + side * -34, my - 70, hx + 62 + side * -34, my + 50], fill=(40, 70, 150))
        for i, fx in enumerate((0.14, 0.34, 0.6, 0.8)):
            lx = x0 + BW * fx
            s = step if i % 2 else -step
            d.rectangle([lx - 11, y1, lx + 11, y1 + 60 + s], fill=(200, 120, 60), outline=(60, 30, 10), width=2)
            d.rectangle([lx - 13, y1 + 58 + s, lx + 13, y1 + 76 + s], fill=(200, 200, 205), outline=(60, 60, 60), width=2)
            tip = [(240, 120, 40), (250, 200, 60), (230, 230, 230), (60, 110, 200)][i]
            d.polygon([(lx - 13, y1 + 76 + s), (lx + 13, y1 + 76 + s), (lx, y1 + 104 + s)], fill=tip, outline=(30, 30, 30))
    elif world == "code":
        fb = F("DejaVuSansMono-Bold.ttf", 190)
        d.text((x0 - 130, my - 110), "{", font=fb, fill=GREEN, stroke_width=2, stroke_fill=(10, 80, 30))
        d.text((x1 + 15, my - 110), "}", font=fb, fill=GREEN, stroke_width=2, stroke_fill=(10, 80, 30))
        for i, fx in enumerate((0.16, 0.34, 0.6, 0.78)):
            lx = x0 + BW * fx
            s = step if i % 2 else -step
            d.polygon([(lx - 14, y1), (lx + 14, y1), (lx + 22 + (i - 1.5) * 8, y1 + 90 + s), (lx - 22 + (i - 1.5) * 8, y1 + 90 + s)], fill=GREEN)
    else:  # plain salmon pixel
        for side in (-1, 1):
            bx = x0 if side < 0 else x1
            d.rectangle([min(bx, bx + side * 70), my - 30, max(bx, bx + side * 70), my + 30], fill=SALMON)
        for i, fx in enumerate((0.12, 0.3, 0.62, 0.8)):
            lx = x0 + BW * fx
            s = step if i % 2 else -step
            d.rectangle([lx, y1, lx + 36, y1 + 80 + s], fill=SALMON)


def face(img, world, bob, t):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = body_box(bob)
    closed = (t % 3.3) < 0.12
    ew, eh = 34, 92
    for ex in (CX - 120, CX + 86):
        ey = y0 + 70
        if world == "mech":
            d.ellipse([ex - 32, ey - 18, ex + ew + 32, ey + eh + 18], fill=(150, 150, 155), outline=(20, 20, 20), width=4)
            d.ellipse([ex - 22, ey - 8, ex + ew + 22, ey + eh + 8], fill=(15, 15, 15))
        if closed:
            d.rectangle([ex, ey + eh / 2 - 5, ex + ew, ey + eh / 2 + 5], fill=(255, 255, 255))
        else:
            fill = (10, 10, 10) if world == "plain" else (255, 255, 255)
            d.rectangle([ex, ey, ex + ew, ey + eh], fill=fill, outline=(10, 10, 10) if world != "plain" else None, width=3)
    # gold core (the twist): identical in every world
    k = 1 + 0.08 * math.sin(t * 5)
    hx, hy, hr = CX, y1 - (125 if world == "math" else 70), 30 * k
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([hx - hr * 2.6, hy - hr * 2.6, hx + hr * 2.6, hy + hr * 2.6], fill=120)
    img.paste(Image.new("RGB", (W, H), GOLD), (0, 0), glow.filter(ImageFilter.GaussianBlur(hr)))
    d = ImageDraw.Draw(img)
    heart = [(hx, hy + hr * 1.1), (hx - hr * 1.2, hy - hr * 0.1), (hx - hr * 1.0, hy - hr * 0.8), (hx - hr * 0.4, hy - hr * 0.95),
             (hx, hy - hr * 0.5), (hx + hr * 0.4, hy - hr * 0.95), (hx + hr * 1.0, hy - hr * 0.8), (hx + hr * 1.2, hy - hr * 0.1)]
    d.polygon(heart, fill=GOLD, outline=(110, 60, 0))


# ---------------- precomputed art ----------------
print("painting...", flush=True)
ART_BG = build_art_bg()
ART_TEX = build_art_tex()
MATH_BG = build_math_bg()
MATH_TEX = build_math_tex()
mech_tex(0), code_tex(0)


def render_world(world, t):
    bob = math.sin(t * 3) * 8
    if world == "math":
        off = int((t * 14) % 24)
        img = MATH_BG.copy()
        d = ImageDraw.Draw(img)
        pts = [(x, 140 + 60 * math.sin(x / 70 - t * 2)) for x in range(0, W + 6, 6)]
        d.line(pts, fill=(15, 15, 15), width=7)
        tex = MATH_TEX
        outline = (10, 10, 10)
    elif world == "mech":
        img, tex, outline = mech_bg(t), mech_tex(t), (20, 20, 20)
    elif world == "art":
        z = 1.06 + 0.03 * math.sin(t * 0.8)
        big = ART_BG.resize((int(W * z), int(H * z)))
        ox, oy = (big.width - W) // 2 + int(8 * math.sin(t)), (big.height - H) // 2
        img = big.crop((ox, oy, ox + W, oy + H))
        tex, outline = ART_TEX, (20, 30, 60)
    elif world == "code":
        img, tex, outline = code_bg(t), code_tex(t), GREEN
    else:
        img, tex, outline = Image.new("RGB", (W, H), (0, 0, 0)), Image.new("RGB", (int(BW), int(BH) + 120), SALMON), SALMON
    d = ImageDraw.Draw(img)
    limbs(d, world, bob, t)
    m = body_mask(bob)
    x0, y0, x1, y1 = body_box(bob)
    edge = m.filter(ImageFilter.MaxFilter(11))
    img.paste(Image.new("RGB", (W, H), outline), (0, 0), edge)
    full = Image.new("RGB", (W, H), SALMON if world == "plain" else (10, 10, 10))
    full.paste(tex, (int(x0), int(y0 - (120 if tex.height > BH + 50 else 0))))
    if world == "mech":  # antenna in metal
        dd = ImageDraw.Draw(full)
        dd.rectangle([CX - 30, y0 - 115, CX + 30, y0], fill=(170, 170, 175))
    if world == "code":
        full.paste((6, 30, 14), (int(CX - 30), int(y0 - 115), int(CX + 30), int(y0)))
    if world == "math":
        ImageDraw.Draw(full).rectangle([CX - 30, y0 - 115, CX + 30, y0], fill=(10, 10, 10))
        ImageDraw.Draw(full).text((CX - 16, y0 - 108), "∞", font=F("DejaVuSans-Bold.ttf", 34), fill=(240, 240, 240))
    img.paste(full, (0, 0), m)
    if world == "math":
        math_label(ImageDraw.Draw(img), bob)
    face(img, world, bob, t)
    return img


HUD_LINES = [("math", "symbols packed"), ("mech", "gears in mesh"), ("art", "brush strokes"), ("code", "chars of its own source")]


def hud(img, world, lt, idx):
    d = ImageDraw.Draw(img)
    top = H - 200
    d.rectangle([0, top, W, H], fill=(5, 8, 6))
    d.line([(0, top), (W, top)], fill=(40, 120, 60), width=2)
    cmd = f"> pip --wear {world}"
    d.text((20, top + 14), cmd[: 3 + int(lt * 30)], font=f_monob, fill=GREEN)
    for i, (k, label) in enumerate(HUD_LINES):
        if i > idx or (i == idx and lt < 0.8):
            continue
        d.text((20, top + 48 + i * 30), f"✓ {k:<5} {STATS.get(k, 0):,} {label}", font=f_mono, fill=(170, 230, 180))
    fr = int((INTRO + idx * WLEN + lt) * FPS)
    d.text((W - 230, top + 14), f"frame {fr}/{int(TOTAL * FPS)}", font=f_mono, fill=(170, 230, 180))
    p = fr / (TOTAL * FPS)
    d.rectangle([W - 230, top + 44, W - 20, top + 58], outline=GREEN)
    d.rectangle([W - 230, top + 44, W - 230 + 210 * p, top + 58], fill=GREEN)
    d.text((W - 230, top + 70), "core #FFC428 ✓", font=f_mono, fill=GOLD)


def world_frame(world, t, lt, idx):
    img = render_world(world, t)
    hud(img, world, lt, idx)
    return img


def pixel_dissolve(a, b, p, seed):
    """Block dissolve from a to b along a moving diagonal edge with salmon pixels."""
    p = ease(p)
    bs = 24
    r = np.random.default_rng(seed)
    gx, gy = W // bs + 1, H // bs + 1
    noise = r.uniform(0, 0.35, (gy, gx))
    xs = np.arange(gx)[None, :] / gx
    ys = np.arange(gy)[:, None] / gy
    thresh = (xs * 0.75 + ys * 0.25) * 0.65 + noise
    mask_small = (thresh < p * 1.0).astype(np.uint8) * 255
    edge_small = ((thresh >= p) & (thresh < p + 0.06)).astype(np.uint8) * 255
    mask = Image.fromarray(mask_small).resize((gx * bs, gy * bs), Image.NEAREST).crop((0, 0, W, H))
    edge = Image.fromarray(edge_small).resize((gx * bs, gy * bs), Image.NEAREST).crop((0, 0, W, H))
    out = a.copy()
    out.paste(b, (0, 0), mask)
    out.paste(Image.new("RGB", (W, H), SALMON), (0, 0), edge)
    return out


def intro_frame(t):
    target = render_world("plain", t)
    small = np.array(target.resize((W // 16, H // 16), Image.NEAREST))
    p = ease(t / 1.4)
    r = np.random.default_rng(3)
    hh, ww = small.shape[:2]
    out = np.zeros_like(small)
    sx, sy = r.integers(-25, 25, (hh, ww)), r.integers(-40, 40, (hh, ww))
    ys, xs = np.nonzero(small.sum(2))
    for y, x in zip(ys, xs):
        ny, nx = int(y + sy[y, x] * (1 - p)), int(x + sx[y, x] * (1 - p))
        if 0 <= ny < hh and 0 <= nx < ww:
            out[ny, nx] = small[y, x]
    pix = Image.fromarray(out).resize((W, H), Image.NEAREST)
    img = Image.blend(pix, target, ease((t - 1.4) / 0.5)) if t > 1.4 else pix
    d = ImageDraw.Draw(img)
    if t > 0.5:
        text_c(d, 150, "this is pip.", f_title, (255, 255, 255))
    if t > 1.5:
        text_c(d, 1010, "watch pip wear the world", f_mid, (220, 220, 220))
    return img


def outro_frame(t, lt):
    if lt < 2.6:
        img = Image.new("RGB", (W, H), (0, 0, 0))
        cw, ch = W // 2, 470
        for i, w in enumerate(WORLDS):
            a = ease((lt - i * 0.15) / 0.3)
            if a <= 0:
                continue
            cell = render_world(w, t).crop((0, 300, W, 1000)).resize((cw - 10, ch - 10))
            img.paste(cell, ((i % 2) * cw + 5, 170 + (i // 2) * ch + int(30 * (1 - a))))
        d = ImageDraw.Draw(img)
        text_c(d, 60, "four worlds. one pip.", f_mid, (230, 230, 230))
        if lt > 1.2:
            text_c(d, 1130, "different look...", f_title, (255, 255, 255))
        return img
    img = render_world("plain", t)
    if lt < 3.0:
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, ease((lt - 2.6) / 0.4))
    d = ImageDraw.Draw(img)
    text_c(d, 150, "same core.", f_title, GOLD)
    if lt > 3.4:
        text_c(d, 1010, "follow for pip's next world", f_mid, (220, 220, 220))
    return img


def frame_at(t):
    if t < INTRO:
        img = intro_frame(t)
        if t > INTRO - TR:
            img = pixel_dissolve(img, world_frame(WORLDS[0], t, 0, 0), (t - INTRO + TR) / TR, 0)
        return img
    if t < OUTRO_START:
        idx = int((t - INTRO) // WLEN)
        lt = t - INTRO - idx * WLEN
        img = world_frame(WORLDS[idx], t, lt, idx)
        if lt > WLEN - TR:
            nxt = world_frame(WORLDS[idx + 1], t, 0, idx + 1) if idx + 1 < len(WORLDS) else outro_frame(t, 0)
            img = pixel_dissolve(img, nxt, (lt - WLEN + TR) / TR, idx + 1)
        return img
    return outro_frame(t, t - OUTRO_START)


# ---------------- music ----------------
def music(path):
    sr = 44100
    n = int(TOTAL * sr)
    out = np.zeros(n)
    beat = 0.5
    for b in range(int(TOTAL / beat)):
        s = int(b * beat * sr)
        if b * beat >= INTRO - 0.05:
            L = min(int(0.25 * sr), n - s)
            x = np.arange(L) / sr
            out[s:s + L] += 0.55 * np.sin(2 * np.pi * (50 + 90 * np.exp(-x * 30)) * x) * np.exp(-x * 9)
            hs = s + int(beat / 2 * sr)
            if hs < n:
                L = min(int(0.05 * sr), n - hs)
                out[hs:hs + L] += 0.07 * np.random.default_rng(b).standard_normal(L) * np.exp(-np.arange(L) / sr * 80)
    roots = [57, 60, 55, 62, 58, 57]
    pat = [0, 7, 12, 15, 12, 7, 3, 7]
    step = beat / 2
    for k in range(int(TOTAL / step)):
        t0 = k * step
        sec = 0 if t0 < INTRO else (1 + int((t0 - INTRO) // WLEN) if t0 < OUTRO_START else 5)
        f = 440 * 2 ** ((roots[sec] + pat[k % 8] - 69) / 12)
        s = int(t0 * sr)
        L = min(int(step * 1.6 * sr), n - s)
        x = np.arange(L) / sr
        out[s:s + L] += 0.07 * (np.sign(np.sin(2 * np.pi * f * x)) * 0.5 + 0.5 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 6)
    for i in range(len(WORLDS) + 1):
        c = INTRO + i * WLEN - TR
        s = int(c * sr)
        L = min(int(0.7 * sr), n - s)
        x = np.arange(L) / sr
        nz = np.convolve(np.random.default_rng(i + 50).standard_normal(L), np.ones(30) / 30, mode="same")
        out[s:s + L] += 0.5 * nz * np.sin(np.pi * x / 0.7)
    out *= np.minimum(1, (TOTAL - np.arange(n) / sr) / 1.5)
    out = out / np.max(np.abs(out)) * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


def main():
    wav = os.path.join(HERE, "pip_music.wav")
    music(wav)
    mp4 = os.path.join(HERE, "pip_worlds.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                          "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4], stdin=subprocess.PIPE)
    for i in range(int(TOTAL * FPS)):
        p.stdin.write(frame_at(i / FPS).tobytes())
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(mp4)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            frame_at(float(s)).save(os.path.join(HERE, f"still_{s}.png"))
    else:
        main()
