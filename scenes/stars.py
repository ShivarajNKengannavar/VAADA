"""The Sun isn't yellow: a crayon sun, the real one, up through the air, and out among stars of every colour.

One journey without a cut, made to be used with a song: BEATS are seconds after the first sung word.
Stars and the Sun are worked out for every pixel; crayon, dots and words are drawn on top.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
from flat import *  # noqa: E402,F403

LINES = timing["lines"]
DROP = LINES[-1]["end"] + .42
#        rise   white  night  red    blue   orion  ours
BEATS = [0.0, 2.6, 5.0, 7.0, 9.3, 11.6, 14.6]
A, B, N, R, L, O, Z = (DROP + b for b in BEATS)
END = TOTAL / FPS
WORDS = [(LINES[0]["start"], "YOU'VE DRAWN IT", "WRONG"), (LINES[1]["start"], "THE SUN", "ISN'T YELLOW"), (LINES[2]["start"], "LEAVE", "THE AIR"),
         (A + .9, "THE AIR SCATTERS", "ITS BLUE"), (B, "WITHOUT AIR, IT'S", "WHITE"), (N + .15, "AND STARS HAVE", "COLOURS"),
         (R + .25, "RED MEANS", "COOLEST"), (L + .25, "BLUE MEANS", "HOTTEST"), (O + .35, "LOOK UP TONIGHT:", "ORION"), (Z + .3, "AND OURS?", "WHITE")]
CX, CY = 540, 800
PW, PH = opt.width, opt.width * 16 // 9
gx, gy = np.meshgrid((np.arange(PW, dtype=np.float32) + .5) * W / PW - CX, (np.arange(PH, dtype=np.float32) + .5) * W / PW - CY)
RAD = np.sqrt(gx * gx + gy * gy)
WHITE, GOLDEN, REDDISH, BLUISH = (np.array(c, np.float32) for c in ((255, 252, 246), (255, 190, 52), (255, 92, 40), (120, 176, 255)))


def smooth(x, lo=0.0, hi=1.0):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def tile(n, seed, power, lowest=1.0):
    f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n)
    k = np.fft.irfft2(np.fft.rfft2(rnd(seed).standard_normal((n, n))) * np.where(f >= lowest, 1 / np.maximum(f, .5) ** power, 0), (n, n))
    return (.5 + .22 * (k - k.mean()) / k.std()).clip(0, 1).astype(np.float32)


GRAIN, CLOUDS = tile(1024, 3, 1.55, 11), tile(1024, 4, 1.9, 2)


def look(tex, u, v):
    n = len(tex)
    return cv2.remap(tex, (u % 1 * n).astype(np.float32), (v % 1 * n).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def sun(img, x, y, r, rgb, t, heat=1.0, seed=0.0):
    """A ball of boiling gas with its glow added to the picture."""
    if r < 1.5:
        return img
    d = np.sqrt((gx - x) ** 2 + (gy - y) ** 2) / r
    glow = .95 * np.exp(-np.maximum(d - 1, 0) * 3.2) + .34 * np.exp(-np.maximum(d - 1, 0) * .95)
    way = np.arctan2(gy - y, gx - x)
    glow *= .88 + .24 * look(CLOUDS, way / 6.283 * 2 + seed, .1 * d + .02 * t + seed)
    img = img + (glow * (d >= .99) * heat)[..., None] * rgb * .80
    inside = d < 1.0
    if inside.any():
        z = np.sqrt(np.clip(1 - d * d, 0, 1))
        k = 1 / (.35 + z) * .30
        u, v = (gx - x) / r * k + .012 * t + seed, (gy - y) / r * k + .31 * seed
        cells = look(GRAIN, u * 1.3, v * 1.3) * .6 + look(GRAIN, u * .55 + .01 * t, v * .55 - .012 * t) * .4
        big = look(CLOUDS, u * .5 - .01 * t, v * .5)
        lum = (.56 + .50 * z ** .55) * (.74 + .52 * np.abs(2 * cells - 1) ** .7 + .18 * cells) * (.84 + .34 * big)
        face = rgb * lum[..., None] + (255 - rgb) * (np.clip(lum - .86, 0, 1) * 1.25)[..., None]
        edge = smooth(1.0 - d, 0, 2.2 / r)[..., None]
        img = img + (face - img) * edge
    return img


# ---------- the crayon drawing ----------
WAX = tile(1024, 9, .55, 8)
SCRIB = rnd(5).uniform(-1, 1, (400, 4))


def crayon(path, rgb, wide, a=1.0):
    """Wax on rough paper: several shaky strokes with holes in them."""
    c = g["c"]
    for k in range(3):
        p = paint(mix(rgb, (0, 0, 0), .08 * k), .62 * a, stroke=wide * (1 - .2 * k))
        p.setPathEffect(skia.DiscretePathEffect.Make(14, 3.2, 5 + k))
        c.save()
        c.translate(2.5 * (k - 1), 2 * (k % 2))
        c.drawPath(path, p)
        c.restore()


def drawing(t, rgb, grow):
    """A child's sun on paper. grow: 0 to 1, how much has been drawn."""
    c = g["c"]
    wob = int(t * 7) % 3                                            # it is redrawn a few times a second, like a flip book
    r, n = 205, 150
    pts = [(CX + math.cos(.42 * i) * r * (i / n) ** .5 + 5 * SCRIB[(i + 31 * wob) % 400, 0], CY + math.sin(.42 * i) * r * (i / n) ** .5 + 5 * SCRIB[(i + 31 * wob) % 400, 1]) for i in range(max(3, int(n * min(1, grow * 1.5))))]
    crayon(curve(pts), rgb, 27)
    for i in range(12):
        k = ease(grow, .55 + .03 * i, .62 + .03 * i)
        if k > .02:
            w_ = 2 * math.pi * i / 12 + .03 * SCRIB[i + wob, 2]
            r1 = 262 + (110 + 26 * (i % 2)) * k
            crayon(curve([(CX + math.cos(w_) * 262, CY + math.sin(w_) * 262), (CX + math.cos(w_ + .03) * (262 + r1) / 2, CY + math.sin(w_ + .03) * (262 + r1) / 2), (CX + math.cos(w_) * r1, CY + math.sin(w_) * r1)]), rgb, 24)
    if grow > .9:                                                    # a face, because every child draws one
        k = ease(grow, .9, 1)
        for sx in (-1, 1):
            c.drawCircle(CX + 66 * sx, CY - 40, 15 * k, paint((60, 42, 36), .9))
        crayon(curve([(CX - 84, CY + 44), (CX, CY + 98), (CX + 84, CY + 44)]), (60, 42, 36), 11, k)


def paper(t):
    k = look(WAX, (gx + CX) * .0011, (gy + CY) * .0011)
    return (np.array((247, 241, 226), np.float32) * (.93 + .12 * k)[..., None]) * (1 - .22 * smooth(RAD, 500, 1300))[..., None]


# ---------- the sky, from the ground to space ----------
STARS_ = rnd(21).uniform(0, 1, (2400, 6))
TINTS = [(255, 120, 80), (255, 176, 110), (255, 226, 180), (250, 250, 255), (196, 216, 255), (140, 180, 255)]


def air(t, up):
    """up 0: golden evening by the sea. up 1: black space."""
    y = (gy + CY) / 1920
    low, high = np.array((255, 150, 62.)), np.array((66, 96, 168.))
    col = low + (high - low) * smooth(y * -1 + .78, 0, .8)[..., None]
    haze = look(CLOUDS, gx * .0004 + .004 * t, gy * .0016 + .1 * up)
    col = col + (smooth(haze, .52, .85) * .5 * (1 - up))[..., None] * (np.array((255, 196, 150.)) - col)
    thin = np.exp(-up * 7 * (1.15 - y))[..., None]                    # the air gets thin from the top down
    blue = np.array((40, 110, 220.)) * (math.exp(-((up - .45) / .28) ** 2) * smooth(y, .1, 1.1))[..., None]
    return (col * (1 - ease(up, .05, .8)) * thin + blue + np.array((3, 4, 10.))).astype(np.float32)


def sea(t, up):
    """The horizon with the Sun's path on the water; it drops away as we rise."""
    top = 1290 + 1500 * up ** 1.3
    if top > 1990:
        return
    c = g["c"]
    c.drawRect(skia.Rect.MakeLTRB(-10, top, 1090, 2000), fade_paint((0, top), (0, 1950), [(214, 120, 62), (62, 50, 92), (16, 18, 48)], [0, .35, 1]))
    for i in range(230):
        q = SCRIB[i]
        v = (i / 230) ** 1.5
        y = top + 4 + v * 640
        glint = .5 + .5 * math.sin(3.1 * t + 11 * q[0] + i)
        wide = (16 + 130 * v) * (.5 + .5 * abs(q[1]))
        x = CX + q[2] * (46 + 250 * v) + 10 * math.sin(1.7 * t + i)
        c.drawLine(x - wide / 2, y, x + wide / 2, y, paint((255, 214, 130), .80 * glint * (1 - .5 * v), stroke=2 + 6 * v))


def star_dot(x, y, r, rgb, a, cross=0.0):
    c = g["c"]
    p = paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r * 7, [colour(rgb, .55 * a), colour(rgb, .12 * a), colour(rgb, 0)], [0, .3, 1]))
    p.setBlendMode(skia.BlendMode.kPlus)
    c.drawCircle(x, y, r * 7, p)
    c.drawCircle(x, y, r, paint(mix(rgb, (255, 255, 255), .55), a))
    if cross:
        for dx, dy in ((1, 0), (0, 1)):
            w_ = r * 15 * cross
            q = poly([(x - dx * w_, y - dy * w_), (x + dy * r * .35, y + dx * r * .35), (x + dx * w_, y + dy * w_), (x - dy * r * .35, y - dx * r * .35)])
            c.drawPath(q, paint(mix(rgb, (255, 255, 255), .4), .6 * a))


def field(t, a, rush):
    """Stars we fly through. rush stretches them into streaks."""
    far = FLOWN(t)
    for s in STARS_:
        z = (s[2] - far) % 1
        k = .16 / (z + .05)
        x, y = CX + (s[0] - .5) * 1500 * k * 2.2, CY + (s[1] - .5) * 2300 * k * 2.2
        if not (-60 < x < 1140 and -60 < y < 1980):
            continue
        rgb = TINTS[int(s[3] * 6)]
        show_ = a * smooth(np.array(1 - z), 0, .25) * (.55 + .45 * math.sin(3 * t + 40 * s[4]))
        r = (.9 + 2.6 * s[5] ** 4) * min(3.0, k ** .8)
        if rush > .03:
            k2 = .16 / (z + .05 + .05 * rush)
            g["c"].drawLine(CX + (s[0] - .5) * 3300 * k2, CY + (s[1] - .5) * 5060 * k2, x, y, paint(rgb, .7 * float(show_), stroke=r * 1.5))
        else:
            g["c"].drawCircle(x, y, r, paint(rgb, float(show_)))
            if r > 3.4:
                star_dot(x, y, r * .8, rgb, float(show_) * .8, .35)


def FLOWN(t):
    return .05 * t + .55 * ease(t, N, R) + .55 * ease(t, L - .5, L + .35) + .6 * ease(t, O - .6, O + .5) + .7 * ease(t, Z - .7, Z + .4)


#         x, y, size, colour, name      (as seen from the northern half of the Earth)
ORION = {"Betelgeuse": (-205, -330, 9, (255, 128, 72)), "Bellatrix": (150, -300, 6, (176, 204, 255)), "Mintaka": (52, 0, 5, (186, 208, 255)), "Alnilam": (-8, 26, 5.5, (186, 208, 255)),
         "Alnitak": (-68, 54, 5, (186, 208, 255)), "Saiph": (-150, 372, 6, (176, 204, 255)), "Rigel": (212, 330, 9.5, (130, 178, 255)), "Meissa": (-18, -430, 4, (200, 216, 255))}
LINKS = [("Betelgeuse", "Alnitak"), ("Bellatrix", "Mintaka"), ("Mintaka", "Alnilam"), ("Alnilam", "Alnitak"), ("Alnitak", "Saiph"), ("Mintaka", "Rigel"), ("Betelgeuse", "Meissa"), ("Meissa", "Bellatrix"), ("Saiph", "Rigel")]


def orion(t):
    a = between_(t, O - .15, Z - .35)
    if a < .02:
        return
    c, k = g["c"], 1.0 + .05 * (t - O) + 1.2 * ease(t, Z - .6, Z + .1) ** 2
    place = {n: (CX + 20 + v[0] * k, CY - 30 + v[1] * k) for n, v in ORION.items()}
    for i, (p_, q_) in enumerate(LINKS):
        e = ease(t, O + .35 + .09 * i, O + .65 + .09 * i)
        if e > .02:
            (x0, y0), (x1, y1) = place[p_], place[q_]
            c.drawLine(x0, y0, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, paint((170, 196, 235), .42 * a, stroke=2.4))
    for i, (n, v) in enumerate(ORION.items()):
        e = ease(t, O - .1 + .05 * i, O + .2 + .05 * i) * a
        star_dot(*place[n], v[2] * (1 + .12 * math.sin(5 * t + i)) * (.4 + .6 * e), v[3], e, .9 if v[2] > 8 else .45)
    for n, when, text_, dx in (("Betelgeuse", O + 1.25, "COOL", -20), ("Rigel", O + 1.65, "HOT", 20)):
        e = ease(t, when, when + .25) * a
        if e > .02:
            x, y = place[n]
            c.drawCircle(x, y, 62 + 16 * (1 - e), paint(ORION[n][3], e, stroke=4))
            font = skia.Font(FONT, 46)
            c.drawString(text_, x + dx - font.measureText(text_) / 2, y - 84, font, paint(mix(ORION[n][3], (255, 255, 255), .3), e))


def between_(t, on, off, soft=.35):
    return ease(t, on, on + soft) * (1 - ease(t, off, off + soft))


def milky(t):
    """Faint glowing clouds of far stars, tinted, drifting slowly past."""
    a_ = .55
    u, v = gx * math.cos(a_) + gy * math.sin(a_), -gx * math.sin(a_) + gy * math.cos(a_)
    z = 1 / (1 + .10 * FLOWN(t))
    dust = look(CLOUDS, u * .00042 * z + .3, v * .00060 * z + .12 + .003 * t)
    fine = look(CLOUDS, u * .0015 * z, v * .0015 * z + .5)
    band = np.exp(-((v + 60) / 420) ** 2) * (.25 + .9 * dust) * (.55 + .7 * fine) * (1 - .75 * smooth(look(CLOUDS, u * .0009 * z + .6, v * .0016 * z), .52, .74) * np.exp(-((v + 40) / 170) ** 2))
    k = smooth(look(CLOUDS, u * .0005 + .8, v * .0005), .3, .7)[..., None]
    return band[..., None] * (np.array((92, 84, 150.)) * (1 - k) + np.array((170, 104, 110.)) * k)


# ---------- words ----------
def words_(t):
    c = g["c"]
    for i, (when, small, big) in enumerate(WORDS):
        end = WORDS[i + 1][0] if i + 1 < len(WORDS) else END + 9
        a = t - when
        if a < 0 or t >= end:
            continue
        on_paper = t < A - .1
        gone = ease(t, end - .16, end)
        tint = (48, 38, 40) if on_paper else (255, 255, 255)
        for s_, y, size, wait in ((small, 1310, 62, 0), (big, 1500, 168, .12)):
            font = skia.Font(FONT, size)
            fit = min(1, 900 / (font.measureText(s_) + 7 * len(s_)))
            font = skia.Font(FONT, size * fit)
            space = 6 * fit + 30 * (1 - ease(a - wait, 0, .45)) + 24 * gone                     # letters drift together, and apart again
            x = 540 - (font.measureText(s_) + space * (len(s_) - 1)) / 2
            k = ease(a - wait, 0, .28) * (1 - gone)
            for ch in s_:
                if not on_paper:
                    c.drawString(ch, x, y, font, paint((0, 0, 8), .75 * k, blur=14))
                c.drawString(ch, x, y, font, paint(tint, k))
                x += font.measureText(ch) + space


# ---------- the journey ----------
def show(t, u, x):
    c = g["c"]
    up = ease(t, A + 1.0, B + .7)
    turn = ease(t, A - .30, A + .55)                                    # the drawing becomes the real Sun
    rush = max(between_(t, N + .5, R - .35, .5), between_(t, L - .55, L + .05, .25), between_(t, O - .6, O - .05, .25), between_(t, Z - .65, Z - .05, .3))
    if t < A + .55:
        img = paper(t)
        if turn > 0:
            d = smooth(turn * 1900 - RAD + 120 * look(CLOUDS, gx * .0006, gy * .0006), 0, 160)[..., None]  # it burns outwards through the paper
            real = sun(air(t, 0), 0, 0, 205, GOLDEN, t)
            rim = np.exp(-((turn * 1900 - RAD + 120 * look(CLOUDS, gx * .0006, gy * .0006) - 60) / 60) ** 2)[..., None] * (1 if turn < 1 else 0)
            img = img + (real - img) * d + rim * np.array((255, 170, 60.))
    else:
        img = air(t, up)
        r = 205 + 90 * ease(t, A + .5, B + .5) - 270 * ease(t, N - .2, N + .9)
        col = GOLDEN + (WHITE - GOLDEN) * ease(t, A + 1.5, B + .35)
        if t < N + 1.0:
            img = sun(img, 0, 0, r, col, t, 1 - .35 * up)
        k = ease(t, R - .7, R + .35) ** 2
        if R - .7 < t < L + .1:                                          # a red star comes close, and lets us pass
            go = ease(t, L - .55, L + .05) ** 2
            img = sun(img, 60 * (1 - k) - 900 * go, 30 * go, 8 + 372 * k + 620 * go, REDDISH, t, .9, .37)
        k = ease(t, L - .35, L + .45) ** 2
        if L - .35 < t < O + .1:
            go = ease(t, O - .6, O) ** 2
            img = sun(img, -80 * (1 - k) + 1100 * go, -60 * go, 6 + 300 * k + 620 * go, BLUISH, t, 1.25, .71)
        if t > Z - .45:
            k = ease(t, Z - .45, Z + .8)
            img = sun(img, 0, 0, 3 + 292 * k ** 2, WHITE, t, 1.0)
    if t > B + .3:
        img = img + milky(t) * ease(t, B + .4, N + .8) * np.clip(1 - img.max(-1, keepdims=True) / 150, 0, 1)
    shake = rnd(int(t * FPS)).standard_normal((PH, PW, 1)).astype(np.float32) * 2
    img = np.clip(img + shake, 0, 255).astype(np.uint8)
    pic = skia.Image.fromarray(np.dstack([img, np.full((PH, PW), 255, np.uint8)]).copy(), colorType=skia.kRGBA_8888_ColorType)
    c.drawImageRect(pic, skia.Rect.MakeWH(W, PH * W / PW), skia.SamplingOptions(skia.FilterMode.kLinear))
    if t < A + .2:
        with ghost(1 - ease(t, A - .22, A + .12)):
            drawing(t, (252, 196, 28), ease(t, 0, 1.15) * .999 + .001)
    if A + .1 < t < B + .8:
        with ghost(ease(t, A + .12, A + .5)):
            sea(t, up)
    if t > B + .3:
        big_star = between_(t, R - .2, L - .5) + between_(t, L + .2, O - .55)
        field(t, ease(t, B + .4, N + .5) * (1 - .45 * min(1, big_star)), rush)
    if t > O - .2:
        orion(t)
    words_(t)


render_all({"show": show})
