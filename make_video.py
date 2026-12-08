#!/usr/bin/env python3
"""ASTRAL AGE - pilot for an 80s New Age space-magic fantasy series.
Original characters, visuals and sound, all synthesized with PIL + ffmpeg.
A hooded star-traveller and a small light-companion cross a crystal world,
wake an ancient spell circle, climb a nebula gate, face a shadow
constellation, and lose / regain the companion as a newborn star.
"""
import math, os, random, struct, subprocess, wave
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
FPS = 12
SCENE_S = 5.5
N_SCENES = 8
DUR = SCENE_S * N_SCENES          # 44 seconds
HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(1986)

INDIGO = (18, 10, 58); DEEP = (8, 6, 34); TEAL = (0, 229, 204)
MAGENTA = (255, 43, 214); GOLD = (255, 205, 84); VIOLET = (124, 77, 255)
PINK = (255, 138, 216); ICE = (178, 242, 255); WHITE = (255, 252, 240)

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def vgrad(top, mid, bot):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bot, (t - 0.5) * 2)
        d.line([(0, y), (W, y)], fill=c)
    return img

def stars(d, n=260, ymax=1500, seed=7, bright=255):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.uniform(0, W), r.uniform(0, ymax)
        s = r.choice([1, 1, 2, 2, 3, 4])
        c = r.choice([(255, 255, 255), ICE, PINK, GOLD])
        b = r.randint(90, bright)
        d.ellipse([x - s, y - s, x + s, y + s],
                  fill=tuple(min(255, v * b // 255) for v in c))
        if s >= 3:  # sparkle cross
            d.line([(x - 9, y), (x + 9, y)], fill=c, width=2)
            d.line([(x, y - 9), (x, y + 9)], fill=c, width=2)

def glow(base, cx, cy, rad, color, strength=120):
    """Airbrush glow composited onto base image."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 14
    for i in range(steps, 0, -1):
        r = rad * i / steps
        a = int(strength * (1 - i / steps) ** 1.6) + 6
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (a,))
    base.paste(Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB"), (0, 0))
    return base

def nebula(img, blobs):
    for (cx, cy, rad, col, s) in blobs:
        img = glow(img, cx, cy, rad, col, s)
    return img

def planet(d, cx, cy, r, c_top, c_bot, ring=None):
    for i in range(int(2 * r)):
        y = cy - r + i
        half = math.sqrt(max(0.0, r * r - (i - r) ** 2))
        c = lerp(c_top, c_bot, i / (2 * r))
        # banding like an airbrushed gas giant
        band = 0.5 + 0.5 * math.sin(i / r * 9.0)
        c = lerp(c, WHITE, band * 0.10)
        d.line([(cx - half, y), (cx + half, y)], fill=c)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 240, 255), width=3)
    if ring:
        for k in range(26):
            rr = r * (1.25 + k * 0.035)
            col = lerp(ring, MAGENTA, k / 26)
            d.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30],
                  start=8, end=172, fill=col, width=5)

def chrome_moon(d, cx, cy, r):
    for i in range(int(2 * r)):
        y = cy - r + i
        half = math.sqrt(max(0.0, r * r - (i - r) ** 2))
        t = i / (2 * r)
        c = lerp((255, 240, 200), (90, 40, 160), t) if t < 0.55 \
            else lerp((90, 40, 160), (255, 90, 200), (t - 0.55) / 0.45)
        d.line([(cx - half, y), (cx + half, y)], fill=c)
    for yy in range(int(cy + r * 0.15), int(cy + r), 16):  # retro scan gaps
        d.line([(cx - r, yy), (cx + r, yy)], fill=DEEP, width=5)

def grid_floor(d, horizon, col=MAGENTA):
    d.rectangle([0, horizon, W, H], fill=(10, 4, 40))
    for i in range(-14, 15):
        d.line([(W / 2 + i * 46, horizon), (W / 2 + i * 260, H)], fill=col, width=3)
    y, gap = horizon, 12
    while y < H:
        d.line([(0, y), (W, y)], fill=col, width=3)
        gap *= 1.42; y += gap

def ridge(d, base_y, amp, col, seed=3, snow=None):
    r = random.Random(seed)
    pts = [(-40, H)]
    x = -40
    peaks = []
    while x < W + 40:
        px = x + r.uniform(90, 210); py = base_y - r.uniform(0, amp)
        pts.append((px, py)); peaks.append((px, py)); x = px
    pts.append((W + 40, H))
    d.polygon(pts, fill=col)
    if snow:
        for (px, py) in peaks:
            d.polygon([(px - 34, py + 46), (px, py), (px + 34, py + 46),
                       (px + 12, py + 34), (px, py + 52), (px - 14, py + 32)], fill=snow)

def crystal(d, cx, base_y, h, wdt, col, edge):
    tip = (cx, base_y - h)
    d.polygon([(cx - wdt, base_y), tip, (cx, base_y)], fill=lerp(col, DEEP, 0.35))
    d.polygon([(cx, base_y), tip, (cx + wdt, base_y)], fill=col)
    d.line([(cx, base_y), tip], fill=edge, width=4)
    d.line([(cx - wdt, base_y), tip, (cx + wdt, base_y)], fill=edge, width=3)

def traveller(d, cx, feet_y, s=1.0, cloak=(26, 16, 66), rim=TEAL,
              staff=True, flip=1, glow_col=GOLD):
    """Hooded star-traveller silhouette, ~430*s px tall. Lead character."""
    h = 430 * s
    top = feet_y - h
    # flowing cloak
    pts = [(cx - 88 * s, feet_y), (cx - 62 * s, feet_y - 210 * s),
           (cx - 46 * s, top + 120 * s), (cx - 20 * s, top + 42 * s),
           (cx + 30 * s, top + 30 * s), (cx + 58 * s, top + 110 * s),
           (cx + 70 * s, feet_y - 190 * s), (cx + 104 * s, feet_y),
           (cx + 40 * s, feet_y - 26 * s), (cx - 8 * s, feet_y - 8 * s),
           (cx - 52 * s, feet_y - 30 * s)]
    d.polygon(pts, fill=cloak)
    inner = [(cx - 40 * s, feet_y - 14 * s), (cx - 30 * s, top + 150 * s),
             (cx + 22 * s, top + 140 * s), (cx + 44 * s, feet_y - 20 * s),
             (cx + 6 * s, feet_y - 44 * s)]
    d.polygon(inner, fill=lerp(cloak, VIOLET, 0.55))
    d.line([(cx - 48 * s, top + 300 * s), (cx + 56 * s, top + 300 * s)],
           fill=GOLD, width=max(2, int(8 * s)))
    d.line(pts[:7], fill=rim, width=max(2, int(5 * s)))
    # hood + shadowed face + glowing eyes
    hx, hy, hr = cx + 4 * s, top + 66 * s, 56 * s
    d.pieslice([hx - hr, hy - hr, hx + hr, hy + hr], 180, 360, fill=cloak)
    d.polygon([(hx - hr, hy), (hx + hr, hy), (hx + 34 * s, hy + 74 * s),
               (hx - 34 * s, hy + 74 * s)], fill=cloak)
    d.arc([hx - hr, hy - hr, hx + hr, hy + hr], 180, 360, fill=rim, width=max(2, int(5 * s)))
    d.ellipse([hx - 34 * s, hy - 30 * s, hx + 34 * s, hy + 44 * s], fill=(6, 4, 22))
    for ex in (-15, 15):
        d.ellipse([hx + (ex - 6) * s, hy + 2 * s, hx + (ex + 6) * s, hy + 14 * s],
                  fill=(170, 255, 240))
    # gold star-clasp + sash
    sx, sy = cx + 6 * s, top + 168 * s
    d.polygon([(sx, sy - 20 * s), (sx + 6 * s, sy - 6 * s), (sx + 20 * s, sy),
               (sx + 6 * s, sy + 6 * s), (sx, sy + 20 * s), (sx - 6 * s, sy + 6 * s),
               (sx - 20 * s, sy), (sx - 6 * s, sy - 6 * s)], fill=GOLD)
    d.line([(cx - 44 * s, top + 190 * s), (cx + 52 * s, top + 268 * s)],
           fill=MAGENTA, width=max(2, int(13 * s)))
    if staff:
        gx = cx + flip * 118 * s
        d.line([(gx, feet_y - 6 * s), (gx - flip * 14 * s, top + 6 * s)],
               fill=(70, 44, 120), width=max(3, int(11 * s)))
        ox, oy = gx - flip * 16 * s, top - 22 * s
        d.polygon([(ox, oy - 44 * s), (ox + 26 * s, oy), (ox, oy + 44 * s),
                   (ox - 26 * s, oy)], fill=glow_col, outline=WHITE)
        d.polygon([(ox, oy - 44 * s), (ox + 26 * s, oy), (ox, oy)], fill=WHITE)
    return (cx, top)

def companion(d, cx, cy, s=1.0, col=(255, 224, 130)):
    """Small glowing light-creature: round body, tall ears, wing fins."""
    r = 52 * s
    for side in (-1, 1):  # ears
        d.polygon([(cx + side * 26 * s, cy - 34 * s),
                   (cx + side * 58 * s, cy - 118 * s),
                   (cx + side * 8 * s, cy - 52 * s)], fill=lerp(col, MAGENTA, 0.35))
        d.polygon([(cx + side * 52 * s, cy + 6 * s),      # wing fin
                   (cx + side * 128 * s, cy - 38 * s),
                   (cx + side * 118 * s, cy + 44 * s),
                   (cx + side * 54 * s, cy + 34 * s)], fill=lerp(col, TEAL, 0.45))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=WHITE, width=3)
    d.ellipse([cx - r * 0.55, cy - r * 0.62, cx + r * 0.1, cy - r * 0.05], fill=WHITE)
    for ex in (-19, 19):  # big dark eyes
        d.ellipse([cx + (ex - 9) * s, cy - 8 * s, cx + (ex + 9) * s, cy + 16 * s],
                  fill=(24, 10, 48))
        d.ellipse([cx + (ex - 3) * s, cy - 4 * s, cx + (ex + 3) * s, cy + 3 * s], fill=WHITE)
    d.arc([cx - 13 * s, cy + 8 * s, cx + 13 * s, cy + 30 * s], 15, 165,
          fill=(120, 50, 90), width=max(2, int(4 * s)))
    for side in (-1, 1):  # blush
        d.ellipse([cx + side * 34 * s - 11 * s, cy + 12 * s,
                   cx + side * 34 * s + 11 * s, cy + 26 * s], fill=PINK)

# ---------------------------------------------------------------- scenes
def bg1_opening():
    img = vgrad(DEEP, (38, 12, 96), (112, 20, 110))
    img = nebula(img, [(240, 420, 520, VIOLET, 90), (860, 300, 460, MAGENTA, 70)])
    d = ImageDraw.Draw(img); stars(d, 320, 1250, seed=11)
    planet(d, 540, 640, 400, (255, 170, 220), (70, 30, 170), ring=GOLD)
    img = glow(img, 540, 640, 620, MAGENTA, 55)
    d = ImageDraw.Draw(img)
    chrome_moon(d, 880, 250, 105)
    ridge(d, 1420, 260, (30, 14, 78), seed=5, snow=ICE)
    grid_floor(d, 1560)
    ridge(d, 1760, 120, (12, 6, 40), seed=9)
    return img

def bg2_crystal_forest():
    img = vgrad((10, 8, 52), (16, 60, 110), (90, 16, 120))
    img = nebula(img, [(820, 380, 560, TEAL, 75), (200, 700, 480, VIOLET, 80)])
    d = ImageDraw.Draw(img); stars(d, 240, 1100, seed=22)
    planet(d, 215, 330, 150, ICE, (40, 90, 200), ring=TEAL)
    # floating islands
    for (cx, cy, wdt) in [(760, 560, 300), (300, 860, 240), (830, 1080, 200)]:
        d.polygon([(cx - wdt, cy), (cx + wdt, cy), (cx + wdt * 0.35, cy + 150),
                   (cx, cy + 250), (cx - wdt * 0.4, cy + 140)], fill=(24, 16, 70))
        d.line([(cx - wdt, cy), (cx + wdt, cy)], fill=TEAL, width=6)
        crystal(d, cx - 60, cy, 190, 44, (0, 200, 220), ICE)
        crystal(d, cx + 70, cy, 130, 34, MAGENTA, PINK)
    ridge(d, 1620, 200, (16, 10, 56), seed=14)
    for (cx, h, wdt, col) in [(110, 520, 80, (0, 190, 230)), (250, 340, 58, MAGENTA),
                              (880, 560, 86, VIOLET), (990, 360, 60, (0, 220, 200)),
                              (700, 300, 50, (255, 90, 200))]:
        crystal(d, cx, 1920, h, wdt, col, ICE)
    d.rectangle([0, 1830, W, H], fill=(10, 6, 38))
    return img

def bg3_meeting():
    img = vgrad((14, 10, 64), (52, 18, 120), (14, 80, 110))
    img = nebula(img, [(540, 760, 640, GOLD, 70), (160, 300, 420, MAGENTA, 70)])
    d = ImageDraw.Draw(img); stars(d, 200, 1000, seed=33)
    chrome_moon(d, 540, 400, 235)
    for (cx, h, wdt, col) in [(90, 760, 95, (0, 200, 230)), (215, 500, 64, MAGENTA),
                              (990, 800, 100, VIOLET), (865, 520, 66, (0, 225, 205))]:
        crystal(d, cx, 1920, h, wdt, col, ICE)
    ridge(d, 1700, 110, (18, 10, 58), seed=17)
    d.rectangle([0, 1780, W, H], fill=(12, 7, 42))
    for i in range(26):  # glowing ground flowers
        r = random.Random(100 + i)
        x, y = r.uniform(40, W - 40), r.uniform(1800, 1900)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=r.choice([GOLD, TEAL, PINK]))
    return img

def bg4_spell_circle():
    img = vgrad(DEEP, (44, 10, 92), (120, 18, 96))
    img = nebula(img, [(540, 560, 700, MAGENTA, 85), (540, 1500, 620, TEAL, 70)])
    d = ImageDraw.Draw(img); stars(d, 300, 1300, seed=44)
    planet(d, 150, 260, 120, PINK, (90, 30, 180))
    planet(d, 940, 420, 84, ICE, (30, 80, 190), ring=GOLD)
    ridge(d, 1500, 240, (26, 12, 70), seed=21, snow=PINK)
    d.rectangle([0, 1560, W, H], fill=(12, 6, 44))
    # great rune circle on the ground (ellipse = perspective)
    cx, cy = 540, 1660
    for (rx, ry, col, wd) in [(470, 190, GOLD, 9), (400, 158, TEAL, 6),
                              (310, 120, MAGENTA, 6), (205, 78, GOLD, 5)]:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=col, width=wd)
    for k in range(24):  # rune ticks
        a = k / 24 * math.tau
        x1, y1 = cx + 435 * math.cos(a), cy + 174 * math.sin(a)
        x2, y2 = cx + 465 * math.cos(a), cy + 186 * math.sin(a)
        d.line([(x1, y1), (x2, y2)], fill=WHITE, width=6)
    pts = [(cx + 310 * math.cos(-math.pi / 2 + k * math.tau / 5 * 2),
            cy + 120 * math.sin(-math.pi / 2 + k * math.tau / 5 * 2)) for k in range(6)]
    d.line(pts, fill=GOLD, width=6)
    for (x, y) in [(120, 1560), (960, 1560)]:
        crystal(d, x, 1920, 430, 66, (0, 205, 225), ICE)
    return img

def bg5_nebula_gate():
    img = vgrad((6, 4, 36), (30, 14, 100), (0, 90, 120))
    img = nebula(img, [(540, 800, 760, VIOLET, 95), (180, 1500, 520, MAGENTA, 80),
                       (900, 1500, 520, TEAL, 80)])
    d = ImageDraw.Draw(img); stars(d, 380, 1920, seed=55)
    cx, cy = 540, 780
    for k in range(30):  # swirling gate rings
        r = 470 - k * 13
        col = lerp(MAGENTA, TEAL, k / 30) if k % 2 else lerp(GOLD, MAGENTA, k / 30)
        d.arc([cx - r, cy - r, cx + r, cy + r],
              start=k * 22, end=k * 22 + 250, fill=col, width=13)
    img = glow(img, cx, cy, 430, (255, 240, 200), 130)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - 120, cy - 120, cx + 120, cy + 120], fill=WHITE)
    for (x, y, s) in [(150, 420, 90), (930, 360, 70), (170, 1250, 64), (920, 1300, 96)]:
        crystal(d, x, y + s * 2, s * 2, s // 2, (0, 200, 230), ICE)
    return img

def bg6_shadow():
    img = vgrad((4, 3, 24), (20, 8, 58), (58, 8, 70))
    img = nebula(img, [(540, 700, 720, (90, 20, 140), 80), (540, 1700, 560, MAGENTA, 55)])
    d = ImageDraw.Draw(img); stars(d, 340, 1500, seed=66)
    chrome_moon(d, 540, 560, 300)
    # vast shadow constellation beast across the moon
    beast = [(240, 760), (330, 520), (430, 640), (520, 430), (610, 610),
             (720, 470), (850, 700), (790, 900), (640, 830), (540, 980),
             (430, 840), (300, 930)]
    d.polygon(beast, fill=(5, 3, 18))
    d.line(beast + [beast[0]], fill=VIOLET, width=5)
    for (x, y) in beast[::2]:  # constellation nodes
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=ICE)
    for ex in (470, 620):  # burning eyes
        d.ellipse([ex - 34, 640, ex + 34, 692], fill=(255, 60, 60))
        d.ellipse([ex - 12, 652, ex + 12, 680], fill=GOLD)
    d.polygon([(500, 760), (545, 850), (590, 760), (620, 840), (650, 750),
               (600, 700), (545, 730), (495, 700)], fill=(5, 3, 18))  # jaw
    for tx in (520, 565, 610):
        d.polygon([(tx, 745), (tx + 16, 745), (tx + 8, 800)], fill=WHITE)
    ridge(d, 1620, 220, (10, 6, 34), seed=27)
    grid_floor(d, 1700, col=(150, 30, 160))
    return img

def bg7_reborn():
    img = vgrad((10, 6, 48), (70, 20, 120), (255, 120, 90))
    img = nebula(img, [(540, 820, 760, GOLD, 110), (200, 300, 440, MAGENTA, 70)])
    d = ImageDraw.Draw(img); stars(d, 220, 1100, seed=77)
    # rays of the newborn star
    cx, cy = 540, 820
    for k in range(16):
        a = k / 16 * math.tau
        ln = 640 if k % 2 == 0 else 420
        d.line([(cx, cy), (cx + ln * math.cos(a), cy + ln * math.sin(a))],
               fill=(255, 220, 140), width=10)
    img = glow(img, cx, cy, 520, (255, 230, 170), 150)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - 150, cy - 150, cx + 150, cy + 150], fill=WHITE)
    d.ellipse([cx - 105, cy - 105, cx + 105, cy + 105], fill=(255, 240, 190))
    ridge(d, 1680, 160, (30, 14, 66), seed=31)
    d.rectangle([0, 1800, W, H], fill=(16, 8, 46))
    return img

def bg8_dawn_sea():
    img = vgrad((26, 16, 88), (190, 60, 150), (255, 170, 90))
    img = nebula(img, [(540, 620, 640, (255, 170, 120), 80)])
    d = ImageDraw.Draw(img); stars(d, 130, 620, seed=88)
    chrome_moon(d, 540, 900, 330)  # rising chrome sun
    planet(d, 880, 300, 110, ICE, (50, 60, 180), ring=GOLD)
    # alien sea
    d.rectangle([0, 1240, W, H], fill=(12, 40, 110))
    r = random.Random(99)
    for i in range(90):
        y = 1260 + i * 7.4
        wdt = r.uniform(40, 190) * (0.4 + i / 90)
        x = 540 + r.uniform(-330, 330) * (0.35 + i / 120)
        col = r.choice([GOLD, (255, 170, 110), TEAL, PINK])
        d.line([(x - wdt / 2, y), (x + wdt / 2, y)], fill=col, width=5)
    ridge(d, 1740, 90, (20, 12, 58), seed=37)
    d.rectangle([0, 1860, W, H], fill=(12, 7, 40))
    for (cx, h, wdt, col) in [(95, 430, 62, (0, 200, 225)), (985, 460, 66, MAGENTA)]:
        crystal(d, cx, 1920, h, wdt, col, ICE)
    return img

BACKGROUNDS = [bg1_opening, bg2_crystal_forest, bg3_meeting, bg4_spell_circle,
               bg5_nebula_gate, bg6_shadow, bg7_reborn, bg8_dawn_sea]

def motes(d, frame, n=46, col=GOLD, ymax=1920):
    r = random.Random(500)
    for i in range(n):
        x0, y0 = r.uniform(0, W), r.uniform(0, ymax)
        sp = r.uniform(14, 46)
        y = (y0 - frame * sp / FPS) % ymax
        x = x0 + 26 * math.sin(frame / FPS * 0.9 + i)
        s = r.choice([3, 4, 5, 7])
        d.ellipse([x - s, y - s, x + s, y + s], fill=r.choice([col, TEAL, PINK, WHITE]))

def foreground(img, scene, t, frame):
    """Animated characters over the painted background. t = 0..1 in scene."""
    bob = math.sin(frame / FPS * 2.2) * 9
    pulse = 0.75 + 0.25 * math.sin(frame / FPS * 3.4)
    d = ImageDraw.Draw(img)
    if scene == 0:      # opening hook: traveller before the ringed planet
        img = glow(img, 700, 1180, int(210 * pulse), GOLD, 95)
        d = ImageDraw.Draw(img)
        traveller(d, 520, 1805 + bob * 0.3, s=1.42)
        sx = 120 + t * 760; sy = 240 + t * 300        # shooting star
        d.line([(sx - 150, sy - 60), (sx, sy)], fill=WHITE, width=6)
        d.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=WHITE)
    elif scene == 1:    # crystal forest walk
        x = 380 + t * 300
        traveller(d, x, 1885 + abs(math.sin(frame / FPS * 4.4)) * -14, s=1.38)
        motes(d, frame, 40, TEAL)
    elif scene == 2:    # meeting the companion
        img = glow(img, 725, 1265 + bob, int(300 * pulse), GOLD, 115)
        d = ImageDraw.Draw(img)
        traveller(d, 345, 1835, s=1.28)
        companion(d, 725, 1265 + bob, s=1.55)
        motes(d, frame, 52, GOLD)
    elif scene == 3:    # spell circle ignites
        img = glow(img, 540, 1660, int(560 * pulse), GOLD, 80)
        img = glow(img, 688, 1085, int(240 * pulse), (255, 240, 190), 120)
        d = ImageDraw.Draw(img)
        traveller(d, 540, 1790, s=1.22)
        a = frame / FPS * 1.7 + 2.4
        companion(d, 540 + 330 * math.cos(a), 1200 + 120 * math.sin(a), s=1.05)
        motes(d, frame, 80, GOLD)
    elif scene == 4:    # ascent through the nebula gate
        y = 1720 - t * 620
        img = glow(img, 620, y - 330, int(230 * pulse), GOLD, 100)
        d = ImageDraw.Draw(img)
        for k in range(9):  # light trail
            ty = y + 40 + k * 62
            d.ellipse([540 - 8 - k * 3, ty, 540 + 8 + k * 3, ty + 26],
                      fill=lerp(TEAL, MAGENTA, k / 9))
        traveller(d, 505, y, s=1.02)
        companion(d, 735, y - 300 + bob, s=1.05)
        motes(d, frame, 60, ICE)
    elif scene == 5:    # shadow constellation
        img = glow(img, 655, 1330, int(250 * pulse), GOLD, 115)
        d = ImageDraw.Draw(img)
        traveller(d, 500, 1870, s=1.08, rim=MAGENTA)
        companion(d, 790, 1420 + bob, s=1.0)
        motes(d, frame, 30, VIOLET)
    elif scene == 6:    # companion gives its light; star reborn
        cy = 1420 - t * 560
        img = glow(img, 650, cy, int(330 * pulse), (255, 235, 180), 130)
        d = ImageDraw.Draw(img)
        traveller(d, 360, 1855, s=1.24)
        companion(d, 650, cy + bob * 0.5, s=1.35 - t * 0.55)
        r = random.Random(frame // 3)
        for i in range(42):  # light streaming upward into the star
            x = 650 + r.uniform(-150, 150); y = cy + r.uniform(-40, 420)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=r.choice([GOLD, WHITE, PINK]))
    else:               # dawn return; companion's light is now a star
        img = glow(img, 540, 430, int(300 * pulse), GOLD, 120)
        d = ImageDraw.Draw(img)
        companion(d, 540, 430 + bob * 0.4, s=1.12)
        traveller(d, 540, 1875, s=1.34)
        motes(d, frame, 44, GOLD)
    return img

# ------------------------------------------------------------------- audio
def make_audio(path):
    """Original synthesized New Age pad + bell arpeggio. No samples."""
    sr = 22050
    chords = [(220.0, 261.63, 329.63, 493.88),    # Am add9
              (174.61, 220.0, 261.63, 392.0),     # F add9
              (196.0, 246.94, 293.66, 440.0),     # G add9
              (164.81, 196.0, 246.94, 329.63)]    # Em7
    total = int(DUR * sr)
    samples = [0.0] * total
    chord_len = DUR / 8
    for ci in range(8):
        chord = chords[ci % 4] if ci < 7 else chords[0]
        start = int(ci * chord_len * sr)
        for f in chord:                            # slow breathing pads
            for i in range(int(chord_len * sr)):
                tt = i / sr
                env = min(1.0, tt / 1.4) * min(1.0, (chord_len - tt) / 1.4)
                vib = 1 + 0.002 * math.sin(2 * math.pi * 0.4 * tt)
                samples[start + i] += 0.085 * env * (
                    math.sin(2 * math.pi * f * vib * tt) +
                    0.4 * math.sin(2 * math.pi * f * 2 * tt) +
                    0.18 * math.sin(2 * math.pi * f * 3.01 * tt))
        for step in range(11):                     # bell arpeggio
            f = chord[step % 4] * (2 if step % 3 else 4)
            at = start + int(step * chord_len / 11 * sr)
            for i in range(int(1.1 * sr)):
                if at + i >= total:
                    break
                tt = i / sr
                samples[at + i] += 0.11 * math.exp(-3.2 * tt) * (
                    math.sin(2 * math.pi * f * tt) +
                    0.35 * math.sin(2 * math.pi * f * 2.76 * tt))
    peak = max(0.001, max(abs(s) for s in samples))
    gain = 0.82 / peak
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(b"".join(
            struct.pack("<h", int(max(-1, min(1, s * gain)) * 32767))
            for s in samples))

def main():
    bgs = [fn() for fn in BACKGROUNDS]
    wav = os.path.join(HERE, "_score.wav")
    make_audio(wav)
    out = os.path.join(HERE, "video.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", wav,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
         "-preset", "medium", "-c:a", "aac", "-b:a", "128k",
         "-t", str(DUR), "-movflags", "+faststart", out],
        stdin=subprocess.PIPE)
    frames = int(DUR * FPS)
    for frame in range(frames):
        scene = min(N_SCENES - 1, int(frame / FPS / SCENE_S))
        t = (frame / FPS - scene * SCENE_S) / SCENE_S
        # gentle crossfade in the last 0.45s of each scene
        img = bgs[scene].copy()
        img = foreground(img, scene, t, frame)
        fade = (t - (1 - 0.45 / SCENE_S)) / (0.45 / SCENE_S)
        if fade > 0 and scene < N_SCENES - 1:
            nxt = foreground(bgs[scene + 1].copy(), scene + 1, 0.0, frame)
            img = Image.blend(img, nxt, min(1.0, fade))
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(out)

if __name__ == "__main__":
    main()
