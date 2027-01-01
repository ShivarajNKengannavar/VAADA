"""Painted facts: a world of moving brush strokes, giant crayons and big words that follow the voice.

Every line of the story file says what to show: "show": [small words, BIG WORD], "tint": colour of the big word.
The pictures of one story live in its own dictionary of shots at the end of this file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from flat import *  # noqa: E402,F403

LINES, KEY = timing["lines"], Path(opt.timing).resolve().parent.name
PAPER = [(250, 243, 222), (240, 228, 200), (255, 250, 236), (222, 208, 182), (206, 194, 172)]
DARK = [(20, 16, 40), (30, 22, 58), (14, 12, 30), (46, 34, 84), (64, 50, 110)]
INK = (26, 20, 26)
HUE = {"RED": (226, 40, 44), "ORANGE": (246, 130, 36), "YELLOW": (250, 204, 50), "GREEN": (40, 160, 84), "BLUE": (36, 96, 214), "VIOLET": (98, 52, 206), "PINK": (244, 84, 168)}


def shades(c):
    return [c, mix(c, (255, 255, 255), .22), mix(c, (0, 0, 0), .22), mix(c, (255, 255, 255), .40), mix(c, (0, 0, 0), .38)]


# ---------- brush strokes that follow a swirling wind ----------
SEEDS = rnd(3).uniform(0, 1, (2600, 4))
SWIRLS = ((250, 420, 330, 1), (840, 250, 300, -1), (700, 800, 360, 1), (120, 1000, 300, -1))


def wind(x, y, t, ground):
    """Direction of the strokes at every point."""
    if ground:
        return .16 * np.sin(x / 210 + .5 * t) + .22 * np.sin(y / 90 + x / 400)
    vx, vy = np.full_like(x, 60.0), 24 * np.sin(x / 230)
    for sx, sy, r, way in SWIRLS:
        dx, dy = x - sx, y - sy
        pull = 190 * np.exp(-(dx * dx + dy * dy) / (r * r)) * way
        far = np.sqrt(dx * dx + dy * dy) + 1
        vx, vy = vx - pull * dy / far, vy + pull * dx / far
    return np.arctan2(vy, vx)


def strokes(t, colours, y0=-60, y1=1980, n=1500, ground=False, size=1.0, a=1.0, inside=None, speed=1.0):
    """colours: a list, or a function (x, y) -> index into it. inside: draw only within this path."""
    c, pal = g["c"], colours[0] if isinstance(colours, tuple) else colours
    pick = colours[1] if isinstance(colours, tuple) else None
    s = SEEDS[:n]
    life = (t * (.16 + .12 * s[:, 3]) * speed + s[:, 2]) % 1
    x, y = s[:, 0] * 1280 - 100, y0 + s[:, 1] * (y1 - y0)
    pts = [(x, y)]
    step = 20 * size
    shift = (life - .5) * 90                                 # every stroke drifts along the wind, and fades at both ends
    ang = wind(x, y, t, ground)
    x, y = x + np.cos(ang) * shift, y + np.sin(ang) * shift
    pts = [(x, y)]
    for _ in range(4):
        ang = wind(x, y, t, ground)
        x, y = x + np.cos(ang) * step, y + np.sin(ang) * step
        pts.append((x, y))
    which = (s[:, 3] * 997 % 1 * len(pal)).astype(int) if pick is None else pick(pts[2][0], pts[2][1]).astype(int)
    fat = (7 + 11 * s[:, 2]) * size * np.sin(np.pi * np.clip(life, .02, .98)) ** .5
    if inside is not None:
        c.save()
        c.clipPath(inside, True)
    for k in range(len(pal)):
        for lo, hi in ((0, 7), (7, 12), (12, 40)):
            sel = np.flatnonzero((which == k) & (fat >= lo) & (fat < hi))
            if not len(sel):
                continue
            p = skia.Path()
            for i in sel:
                p.moveTo(float(pts[0][0][i]), float(pts[0][1][i]))
                p.quadTo(float(pts[1][0][i]), float(pts[1][1][i]), float(pts[2][0][i]), float(pts[2][1][i]))
                p.quadTo(float(pts[3][0][i]), float(pts[3][1][i]), float(pts[4][0][i]), float(pts[4][1][i]))
            c.drawPath(p, paint(pal[k], a, stroke=float(fat[sel].mean())))
    if inside is not None:
        c.restore()


def world(t, sky, ground, line=1180):
    c = g["c"]
    c.drawPaint(paint(mix(sky[0], sky[1], .5)))
    strokes(t, sky, -60, line + 40, 1500)
    edge = curve([(-60, line + 20), (220, line - 26), (560, line + 14), (880, line - 30), (1140, line + 6)])
    edge.lineTo(1140, 2000)
    edge.lineTo(-60, 2000)
    edge.close()
    c.drawPath(edge, paint(ground[2]))
    strokes(t, ground, line - 30, 1960, 1500, True, inside=edge, speed=.5)


def crayon(x, y, s, name, turn=0.0, t=0.0, alive=1.0, label=True):
    """Its tip is at (x, y) and points down when turn = 0."""
    col = HUE[name]
    with at(x, y, s, turn=turn) as c:
        c.drawOval(skia.Rect.MakeLTRB(-90, -12, 110, 18), paint((0, 0, 0), .22 * alive, blur=10))
        tip = poly([(-16, -6), (16, -6), (62, -126), (-62, -126)])
        body = skia.Path.RRect(skia.Rect.MakeLTRB(-76, -560, 76, -120), 16, 16)
        with ghost(alive):
            for path, tone_ in ((tip, .1), (body, 0)):
                c.drawPath(path, paint(mix(col, (0, 0, 0), tone_)))
            c.save()
            c.clipPath(skia.Op(tip, body, skia.kUnion_PathOp), True)
            for k in range(70):                            # waxy streaks
                q = SEEDS[k + 300]
                sx, sy = -80 + 160 * q[0], -560 + 560 * q[1]
                c.drawPath(curve([(sx, sy), (sx + 5, sy + 28), (sx - 2, sy + 30 + 60 * q[2])]), paint(mix(col, (255, 255, 255) if q[3] > .5 else (0, 0, 0), .28), .8, stroke=4 + 5 * q[2]))
            c.drawRect(skia.Rect.MakeLTRB(-76, -560, -42, 0), paint((255, 255, 255), .16))
            c.drawRect(skia.Rect.MakeLTRB(40, -560, 76, 0), paint((0, 0, 0), .20))
            c.restore()
            for yy in (-516, -500, -176, -160):
                c.drawLine(-76, yy, 76, yy, paint(INK, stroke=7))
            if label:
                font = skia.Font(FONT, 108)
                wide = font.measureText(name)
                c.save()
                c.translate(38, -338 + wide * .5 * min(1, 300 / wide))
                c.rotate(-90)
                c.scale(min(1, 300 / wide), 1)
                c.drawString(name, 0, 0, font, paint(INK))
                c.restore()


def trail(points, k, col, wide=70, seed_=0):
    """A thick crayon line, drawn up to 0-1 of its length. Returns where the tip is now."""
    n = max(2, int(2 + k * (len(points) - 2)))
    c = g["c"]
    for j in range(9):
        q = SEEDS[j + 40 + seed_]
        off = (j / 8 - .5) * wide
        c.drawPath(curve([(x + 5 * math.sin(i * 1.7 + j), y + off * .55 + 4 * math.cos(i * 2.1 + j)) for i, (x, y) in enumerate(points[:n])]), paint(shades(col)[j % 5], .95, stroke=wide / 6 + 7 * q[0]))
    return points[n - 1]


def rainbow_index(x):
    return np.clip((x + 20) / 1120 * 6, 0, 5.99)


RAINBOW = [HUE[n] for n in ("RED", "ORANGE", "YELLOW", "GREEN", "BLUE", "VIOLET")]


def arc(cx, cy, r, wide, t, share=1.0, a=1.0):
    """A rainbow made of short strokes."""
    c = g["c"]
    for b, col in enumerate(RAINBOW):
        rr = r - b * wide
        for k in range(64):
            q = SEEDS[k + 64 * b]
            a0 = math.pi * (1 + (k + .3 * q[0] + (t * .25) % 1) / 64)
            if (a0 - math.pi) / math.pi > share:
                continue
            p = [(cx + (rr + 6 * q[1]) * math.cos(a0 + d * .035), cy + (rr + 6 * q[1]) * math.sin(a0 + d * .035)) for d in range(3)]
            c.drawPath(curve(p), paint(shades(col)[int(q[2] * 3)], a, stroke=wide * (.7 + .3 * q[3])))


def label(t):
    """The words of the line being spoken, popping in one row after the other."""
    now = next((l for l in reversed(LINES) if t >= l["start"] - .06), LINES[0])
    small, big = now["show"]
    u = t - now["start"] + .06
    light = now.get("light", False)
    base = (252, 246, 232) if light else INK
    tint = HUE.get(now.get("tint"), base)
    wait = now.get("wait", .22)
    for s, y, size, rgb, k in ((small, 430, 92, base, ease(u, 0, .14)), (big, 640, 210, tint, ease(u, wait, wait + .15))):
        if k <= 0 or not s:
            continue
        font = skia.Font(FONT, size)
        fit = min(1, 950 / font.measureText(s))
        pop = (1.35 - .35 * k + .02 * math.sin(2 * t)) * fit
        with at(540, y, pop, turn=-2 + 1.2 * math.sin(1.1 * t)) as c:
            x = -font.measureText(s) / 2
            if light or now.get("edge"):
                c.drawString(s, x, 0, font, paint((10, 6, 20) if light else (255, 250, 236), .9 * k, stroke=24 / fit))
            c.drawString(s, x, 0, font, paint(rgb, k))


# ---------- "Pink is not in the rainbow" ----------
def wave_line(y, col, t, high, long, a=1.0, wide=16):
    c = g["c"]
    for j in range(3):
        c.drawPath(curve([(x, y + (j - 1) * wide * .6 + high * math.sin(x / long * 2 * math.pi - 5 * t)) for x in range(-40, 1130, 18)]), paint(shades(col)[j], a, stroke=wide * .75))


def red(t, u, x):
    world(t, PAPER, shades((222, 206, 178)))
    k = ease(x, .05, .85)
    tip = trail([(130 + 15 * i, 1560 + 60 * math.sin(i / 5)) for i in range(30)], k, HUE["RED"])
    crayon(tip[0], tip[1], 1.0, "RED", 20 + 6 * math.sin(9 * t), t)


def violet(t, u, x):
    world(t, PAPER, shades((222, 206, 178)))
    trail([(130 + 15 * i, 1560 + 60 * math.sin(i / 5)) for i in range(30)], 1, HUE["RED"])
    k = ease(x, .05, .85)
    tip = trail([(960 - 13 * i, 1720 - 60 * math.sin(i / 5)) for i in range(28)], k, HUE["VIOLET"], seed_=9)
    crayon(330, 1540, .85, "RED", -12, t)
    crayon(tip[0], tip[1], 1.0, "VIOLET", 18 - 6 * math.sin(9 * t), t)


def ends(t, u, x):
    world(t, PAPER, shades((222, 206, 178)), 1500)
    arc(540, 1500, 470, 52, t, ease(x, 0, .55))
    crayon(112, 1690, .62, "RED", -8 + 2 * math.sin(3 * t), t)
    crayon(790, 1690, .62, "VIOLET", 8 + 2 * math.sin(3 * t), t)


def between(t, u, x):
    """The rainbow bends into a ring. One piece is missing."""
    world(t, PAPER, shades((222, 206, 178)), 1700)
    k, c = ease(x, 0, .6), g["c"]
    full = 2 * math.pi * 5 / 6
    for b in range(6):
        for j in range(26):
            q = SEEDS[j + 26 * b + 500]
            f = (b + (j + q[0]) / 26) / 6
            flat_ = (40 + 1000 * f, 1250 + 120 * (q[1] - .5))
            a = -math.pi / 2 + math.pi / 6 + full * f
            rr = 250 + 130 * q[1]
            ring = (540 + rr * math.cos(a), 1260 + rr * math.sin(a))
            p = mix(flat_, ring, k)
            d = (26 * (1 - k) - 26 * math.sin(a) * k, 26 * math.cos(a) * k)
            c.drawLine(p[0] - d[0], p[1] - d[1], p[0] + d[0], p[1] + d[1], paint(shades(RAINBOW[b])[int(q[2] * 5)], stroke=30))
    if k > .8:
        font = skia.Font(FONT, 200)
        with at(540, 1010, 1 + .08 * math.sin(7 * t)):
            c.drawString("?", -font.measureText("?") / 2, 30, font, paint(INK, ease(k, .8, 1)))


def pink(t, u, x):
    p = shades(HUE["PINK"])
    world(t, [mix(q, (255, 255, 255), .45) for q in p], p, 1320)
    with at(540, 1640, .6 + .5 * ease(u, 0, .22) + .03 * math.sin(4 * t)):
        crayon(0, 0, 1, "PINK", 5 * math.sin(3 * t), t)
    c = g["c"]
    for k in range(60):                                    # splashes
        q = SEEDS[k + 900]
        a, r = 2 * math.pi * q[0], 90 + 1100 * ease(u, 0, .9) * (.3 + q[1])
        c.drawCircle(540 + r * math.cos(a), 1300 + r * math.sin(a), 8 + 26 * q[2], paint(p[int(q[3] * 5)], 1 - ease(u, .5, 1.1)))


def absent(t, u, x):
    world(t, DARK, [(24, 20, 44), (34, 28, 60), (16, 14, 32), (44, 36, 76), (20, 18, 40)], 1560)
    halo(540, 1300, 760, (150, 130, 220), .30)
    arc(540, 1560, 500, 54, t)
    walk = -150 + 780 * ease(x, 0, .9)                      # she looks for her place, and finds none
    crayon(walk, 1740 - 22 * abs(math.sin(7 * u)), .62, "PINK", 7 * math.sin(7 * u), t)


def nowave(t, u, x):
    world(t, DARK, DARK, 1960)
    for k, col in enumerate(RAINBOW):
        a = ease(u, .09 * k, .09 * k + .2)
        wave_line(880 + 105 * k, col, t, 34, 330 - 36 * k, a)
    k = ease(u, .9, 1.2)
    c = g["c"]
    for j in range(22):
        c.drawLine(20 + 50 * j, 1590, 44 + 50 * j, 1590, paint(HUE["PINK"], k * (.5 + .5 * math.sin(6 * t + j)), stroke=13))
    font = skia.Font(FONT, 92)
    c.drawString("PINK: NOT FOUND", 540 - font.measureText("PINK: NOT FOUND") / 2, 1730, font, paint(HUE["PINK"], k))


def eye(t, u, x):
    world(t, DARK, DARK, 1960)
    c, k = g["c"], ease(u, 0, .35)
    white = curve([(130, 1290), (330, 1120), (540, 1066), (750, 1120), (950, 1290), (750, 1450), (540, 1500), (330, 1450)], True)
    c.drawPath(white, paint((250, 244, 232)))
    strokes(t, [(250, 244, 232), (232, 224, 214), (255, 252, 246)], 1040, 1520, 900, True, .7, inside=white)
    for j in range(120):
        q = SEEDS[j + 1200]
        a = 2 * math.pi * j / 120
        c.drawLine(540 + 92 * math.cos(a), 1283 + 92 * math.sin(a), 540 + (166 + 30 * q[0]) * math.cos(a + .1), 1283 + (166 + 30 * q[0]) * math.sin(a + .1), paint(shades((120, 78, 52))[int(q[1] * 5)], stroke=11))
    c.drawCircle(540, 1283, 96, paint((10, 6, 14)))
    for side, col, when in ((-1, HUE["RED"], 0), (1, HUE["VIOLET"], .35)):      # two streams of light go in
        for j in range(26):
            q = ((t * .9 + j / 26) % 1) ** 1.2
            if u < when:
                continue
            sx, sy = 540 + side * (620 * (1 - q)), 1283 + (SEEDS[j + 77][0] - .5) * 380 * (1 - q) - 330 * (1 - q)
            c.drawCircle(sx, sy, 8 + 26 * (1 - q), paint(col, .95))
    c.drawPath(white, paint(INK, stroke=18))
    for j in range(9):
        a = math.pi * (1.12 + .76 * j / 8)
        c.drawLine(540 + 420 * math.cos(a), 1290 + 232 * math.sin(a), 540 + 500 * math.cos(a), 1290 + 320 * math.sin(a), paint((250, 244, 232), stroke=15))
    halo(540, 1283, 100 + 60 * k, HUE["PINK"], .55 * ease(x, .5, .9))


def brain(t, u, x):
    world(t, PAPER, shades((222, 206, 178)), 1700)
    head = curve([(330, 1900), (372, 1640), (262, 1470), (250, 1210), (384, 960), (610, 890), (812, 984), (880, 1180), (868, 1300), (950, 1440), (872, 1484), (868, 1600), (790, 1672), (690, 1676), (700, 1900)], True)
    c, p = g["c"], shades(HUE["PINK"])
    c.drawPath(head, paint(INK))
    inner = curve([(330, 1380), (318, 1180), (430, 1000), (600, 950), (760, 1020), (810, 1180), (760, 1330), (600, 1400), (440, 1440)], True)
    k = ease(u, .1, .8)
    c.save()
    c.clipPath(inner, True)
    with at(560, 1200, .05 + .95 * k):
        c.translate(-560, -1200)
        c.drawPath(inner, paint(p[0]))
        strokes(t * 2.4, p, 920, 1460, 1100, size=.9)
    c.restore()
    for j in range(34):                                    # and it spills out into the world
        q = SEEDS[j + 1500]
        f = (t * .5 + q[0]) % 1
        a = math.pi * (1.05 + .9 * q[1])
        c.drawCircle(560 + (330 + 420 * f) * math.cos(a), 1200 + (300 + 380 * f) * math.sin(a), 24 * (1 - f) + 5, paint(p[int(q[2] * 5)], k * (1 - f)))


def last(t, u, x):
    """All the colours stand in a row. One after the other goes out."""
    begin = C["big2"] + .5
    dim = ease(t, begin - .7, begin + 1.5)
    world(t, [mix(a, b, dim) for a, b in zip(PAPER, DARK)], [mix(a, b, dim) for a, b in zip(shades((222, 206, 178)), DARK)], 1380)
    names = ("RED", "ORANGE", "YELLOW", "PINK", "GREEN", "BLUE", "VIOLET")
    for k in (0, 6, 1, 5, 2, 4, 3):
        gone = ease(t, begin + .2 * (6 - 2 * abs(k - 3) + (k > 3)), begin + .2 * (6 - 2 * abs(k - 3) + (k > 3)) + .25)
        px, py, s = 540 + (k - 3) * 134, 1740 - 34 * abs(k - 3) + 8 * math.sin(3 * t + k), .76 - .06 * abs(k - 3)
        turn = (k - 3) * 3 + 2 * math.sin(2 * t + k)
        crayon(px, py, s, names[k], turn, t, alive=1 - .95 * gone)
        if gone:
            with at(px, py, s, turn=turn) as c:
                for path in (poly([(-16, -6), (16, -6), (62, -126), (-62, -126)]), skia.Path.RRect(skia.Rect.MakeLTRB(-76, -560, 76, -120), 16, 16)):
                    c.drawPath(path, paint((252, 246, 232), gone, stroke=7))


STORIES = {"paint_pink": {"red": red, "violet": violet, "ends": ends, "between": between, "pink": pink, "absent": absent, "nowave": nowave, "eye": eye, "brain": brain, "last": last}}
render_all(STORIES[KEY], label)
