"""One world made of brush strokes that never cuts: the same strokes fly apart and become the next thing.

Made to be used with a song: after the last spoken word, everything changes on fixed moments, counted from the first sung
word. The song itself is added in Instagram or YouTube when posting; the video has only the voice.
The story is chosen by the name of the build folder: brush_light is here, the others are in brush_colours.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from brushkit import *  # noqa: E402,F403
from brush_colours import *  # noqa: E402,F403

BEATS = [
    (start(0), PAPER, SAND, hills(20, 8, 0, 1560), "ray", "LIGHT IS", "A WAVE", DARKWORD, None),
    (start(1), PAPER, SAND, hills(26, 10, 1, 1680), "waves", "EVERY COLOUR:", "A DIFFERENT LENGTH", DARKWORD, None),
    (start(2), air((250, 200, 120)), SAND, hills(18, 8, 2, 1620), "eye", "YOUR EYES SEE", "ONLY A FEW", DARKWORD, None),
    (start(3), NIGHT_SKY, NIGHT_LAND, hills(18, 8, 1, 1540), "cocoon", "SHORTEST TO LONGEST", "THEY GO...", LIGHTWORD, (190, 150, 255)),
    (DROP - .10, air(VIOLET), tones(VIOLET), hills(44, 14, .4, 1500), "butterfly", "", "VIOLET", DARKWORD, None),
    (DROP + .50, air(BLUE), tones(BLUE), hills(30, 22, 2.2, 1540), "wave", "", "BLUE", DARKWORD, None),
    (DROP + .98, air(GREEN), tones(GREEN), hills(52, 10, 4.0, 1520), "turtle", "", "GREEN", DARKWORD, None),
    (DROP + 1.48, air((250, 110, 70)), tones(RED_), hills(36, 16, 5.2, 1540), "heart", "", "RED", DARKWORD, None),
    (DROP + 2.20, PAPER, SAND, hills(20, 8, 1, 1620), "band", "AND AFTER RED?", "YOU ARE BLIND", DARKWORD, None),
    (DROP + 3.05, NIGHT_SKY, NIGHT_LAND, hills(18, 8, 2, 1560), "sliver", "THIS IS ALL", "YOU EVER SEE", LIGHTWORD, None),
    (DROP + 4.45, [(20, 30, 78), (52, 42, 134), (30, 92, 132), (116, 84, 206), (88, 186, 206)], [(30, 34, 84), (54, 52, 128), (22, 24, 60), (80, 110, 168), (40, 40, 100)], hills(40, 16, 3, 1620), "rings", "", "THE REST", LIGHTWORD, None),
    (DROP + 5.15, air((250, 140, 50)), tones((232, 84, 34)), hills(30, 14, 4, 1560), "flame", "YOU CAN ONLY FEEL", "HEAT", DARKWORD, None),
    (DROP + 6.30, air((70, 200, 230)), tones((40, 130, 190)), hills(34, 10, 5, 1540), "phone", "YOU NEVER SEE", "YOUR SIGNAL", DARKWORD, None),
    (DROP + 7.80, NIGHT_SKY, NIGHT_LAND, hills(20, 8, 1, 1720), "hand", "OR AN", "X-RAY", LIGHTWORD, (150, 220, 255)),
    (DROP + 9.25, PAPER, SAND, hills(26, 10, 2, 1560), "person", "THE WORLD IS", "MOSTLY INVISIBLE", DARKWORD, None),
]
BEATS = STORIES.get(Path(sys.argv[sys.argv.index("--timing") + 1]).resolve().parent.name, BEATS)
WHEN = [b[0] for b in BEATS]
THINGS = {}
for _k, _b in enumerate(BEATS):
    THINGS[_b[4]] = (globals()["thing_" + _b[4]](), None)
THINGS = {n: (layers, strokes_of(layers, i)) for i, (n, (layers, _)) in enumerate(THINGS.items())}


# ---------- sky and ground ----------
SKY = rnd(3).uniform(0, 1, (2500, 6))
LAND = rnd(4).uniform(0, 1, (2300, 6))
LAND = LAND[np.argsort(LAND[:, 1])]
FLY = rnd(5).uniform(0, 1, (COUNT, 6))
SWIRLS = ((300, 440, 300, 1), (830, 300, 280, -1), (760, 900, 340, 1), (150, 980, 280, -1))


def wind(x, y):
    vx, vy = np.full_like(x, 58.0), 24 * np.sin(x / 230)
    for sx, sy, r, way in SWIRLS:
        dx, dy = x - sx, y - sy
        far = np.sqrt(dx * dx + dy * dy) + 1
        pull = 200 * np.exp(-(far / r) ** 2) * way
        vx, vy = vx - pull * dy / far, vy + pull * dx / far
    return np.arctan2(vy, vx)


def smooth(a):
    a = np.clip(a, 0, 1)
    return a * a * (3 - 2 * a)


def recolour(t, which, seed, far, over):
    """The colour of every stroke. A new colour spreads from the middle, stroke by stroke, never all at once."""
    rgb = None
    pick = (seed[:, 4] * 5).astype(int)
    for b in BEATS:
        if b[0] > t and rgb is not None:
            break
        pal = np.array(b[which], float)[pick]
        if rgb is None:
            rgb = pal
            continue
        k = smooth(((t - b[0]) / over * 1750 - far - 330 * seed[:, 5]) / 260)[:, None]
        rgb = rgb + (pal - rgb) * k
    return rgb


def draw(x, y, ang, long, wide, rgb, bend=None, a=None):
    """Every stroke is one short, slightly curved line."""
    c, p = g["c"], paint((0, 0, 0), 1, stroke=1)
    dx, dy = np.cos(ang) * long, np.sin(ang) * long
    b = np.zeros_like(x) if bend is None else bend
    x0, y0, x1, y1 = (x - dx).tolist(), (y - dy).tolist(), (x + dx).tolist(), (y + dy).tolist()
    mx, my = (x - dy * b).tolist(), (y + dx * b).tolist()
    wide, rgb = wide.tolist(), np.clip(rgb, 0, 255).astype(int).tolist()
    alpha = [255] * len(x0) if a is None else np.clip(a * 255, 0, 255).astype(int).tolist()
    path = skia.Path()
    for i in range(len(x0)):
        if wide[i] < .6 or alpha[i] < 4:
            continue
        p.setColor(skia.Color(*rgb[i], alpha[i]))
        p.setStrokeWidth(wide[i])
        path.rewind()
        path.moveTo(x0[i], y0[i])
        path.quadTo(mx[i], my[i], x1[i], y1[i])
        c.drawPath(path, p)


def horizon(t, x):
    y = BEATS[0][3](x)
    for b in BEATS[1:]:
        if b[0] > t:
            break
        k = smooth(((t - b[0]) / .62 * 1000 - np.abs(x - 540)) / 460)
        y = y + (b[3](x) - y) * k
    return y


def sky(t):
    x, y = SKY[:, 0] * 1300 - 110, SKY[:, 1] * 1760 - 60
    far = np.hypot(x - 560, y - 560)
    rgb = recolour(t, 1, SKY, far, .95)
    life = (t * (.10 + .08 * SKY[:, 3]) + SKY[:, 2]) % 1
    ang = wind(x, y)
    x, y = x + np.cos(ang) * (life - .5) * 110, y + np.sin(ang) * (life - .5) * 110
    a0, a1 = wind(x, y), wind(x + np.cos(ang) * 30, y + np.sin(ang) * 30)
    turn = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
    g["c"].drawPaint(paint(tuple(rgb[:400].mean(0))))
    draw(x, y, a0, 24 + 20 * SKY[:, 3], (9 + 10 * SKY[:, 2]) * np.sin(np.pi * np.clip(life, .03, .97)) ** .5, rgb, np.clip(-turn, -.8, .8))


def land(t):
    x, v = LAND[:, 0] * 1300 - 110, LAND[:, 1] ** 1.25
    rgb = recolour(t, 2, LAND, np.hypot(x - 540, 700 * v), .62)
    life = (t * .12 + LAND[:, 2]) % 1
    x = x + (life - .5) * 70
    top = horizon(t, x)
    y = top + v * (1990 - top)
    slope = (horizon(t, x + 6) - top) / 6
    ang = np.arctan(slope) * (1 - v) + .20 * np.sin(x / 170 + 7 * v) + .12 * np.sin(y / 46)
    xs = np.linspace(-40, 1120, 40)
    ys = horizon(t, xs)
    under = poly([(-40, 2000), *zip(xs.tolist(), (ys + 6).tolist()), (1120, 2000)])
    g["c"].drawPath(under, paint(tuple(rgb[:500].mean(0) * .86)))
    size = .55 + 1.1 * v
    draw(x, y, ang, (26 + 26 * LAND[:, 3]) * size, (7 + 7 * LAND[:, 2]) * size * np.sin(np.pi * np.clip(life, .03, .97)) ** .5, rgb * (.86 + .22 * LAND[:, 5:6]), .18 * np.sin(x / 60))


# ---------- the thing in the middle ----------
def alive(name, x, y, t, age):
    """Small movements once it has come together."""
    if name == "butterfly":
        flap = .80 + .20 * np.cos(9 * age)
        return 540 + (x - 540) * flap, y - 16 * np.sin(4.5 * age) + .10 * np.abs(x - 540) * (1 - flap)
    if name == "heart":
        k = 1 + .07 * np.exp(-6 * (age % .74)) * (1 - np.exp(-40 * (age % .74)))
        return 540 + (x - 540) * k, 1220 + (y - 1220) * k
    if name == "flame":
        up = np.clip((1560 - y) / 600, 0, 1)
        return x + 26 * up * np.sin(7 * t + y / 70), y + 12 * up * np.sin(9 * t + x / 50)
    if name in ("ray", "waves", "band"):
        return x, y + 14 * np.sin(3.2 * t + x / 120)
    if name == "wave":
        return x + 9 * np.sin(2.4 * t + y / 120), y + 8 * np.sin(2.8 * t + x / 140)
    if name == "rings":
        r = np.hypot(x - 540, y - 1250)
        k = np.where(r > 110, 1 + .035 * np.sin(5 * t - r / 60), 1)
        return 540 + (x - 540) * k, 1250 + (y - 1250) * k
    if name == "cocoon":
        q = np.clip((y - 700) / 700, 0, 1)
        return x + 20 * q * np.sin(2.6 * t) + 4 * q * np.sin(38 * t) * smooth(age / 2.2), y
    if name.startswith("fw_"):                                  # a firework opens, and slowly sinks
        k = .80 + .26 * (1 - np.exp(-4 * age))
        return 540 + (x - 540) * k, 1170 + (y - 1170) * k + 26 * age * age * .3
    if name in ("worm", "octopus"):
        return x + 9 * np.sin(3 * t + y / 90), y + 8 * np.sin(3.4 * t + x / 110)
    if name in ("cells", "bubbles"):
        return x + 10 * np.sin(1.7 * t + y / 200), y + 14 * np.sin(2.1 * t + x / 160)
    return x, y + 5 * np.sin(1.8 * t)


def thing(t):
    now = max(i for i, w in enumerate(WHEN) if t >= w or i == 0)
    c = g["c"]
    name = BEATS[now][4]
    layers, s = THINGS[name]
    age = t - WHEN[now]
    fx, fy = alive(name, s[:, 0], s[:, 1], t, age)
    x, y, ang, long, wide, rgb = fx, fy, s[:, 2], s[:, 3], s[:, 4], s[:, 5:]
    last = WHEN[now + 1] if now + 1 < len(WHEN) else 1e9
    solid = float(smooth(np.array((age - .24) / .10))) if now else 1.0
    alpha = None
    if now and age < .40:                                      # the strokes of the last thing fly here
        old_name = BEATS[now - 1][4]
        o = THINGS[old_name][1]
        ox, oy = alive(old_name, o[:, 0], o[:, 1], t, t - WHEN[now - 1])
        k = smooth((age - .09 * FLY[:, 0]) / .27)
        burst = np.sin(np.pi * k)
        way = 2 * np.pi * FLY[:, 1]
        px, py = ox + (fx - ox) * k, oy + (fy - oy) * k
        spin = np.arctan2(py - 1230, px - 540) + np.pi / 2        # they whirl around the middle on their way
        push = burst * (30 + 150 * FLY[:, 2])
        x, y = px + push * (.55 * np.cos(way) + .8 * np.cos(spin)), py + push * (.55 * np.sin(way) + .8 * np.sin(spin)) - 60 * burst
        da = (s[:, 2] - o[:, 2] + np.pi / 2) % np.pi - np.pi / 2
        ang = o[:, 2] + da * k + 1.5 * burst * (FLY[:, 3] - .5)
        long, wide = o[:, 3] + (long - o[:, 3]) * k + 9 * burst, (o[:, 4] + (wide - o[:, 4]) * k) * (1 - .30 * burst)
        rgb = o[:, 5:] + (rgb - o[:, 5:]) * k[:, None]
    if solid > 0 and name not in ("rings", "worm", "octopus", "cells", "bubbles") and not name.startswith("fw_"):                  # paint underneath, so nothing shines through
        for path, col, _ in layers:
            p = skia.Path(path)
            if name in ("butterfly", "heart"):
                q = alive(name, np.array([640.0]), np.array([1220.0]), t, age)
                kx = (float(q[0][0]) - 540) / 100
                m = skia.Matrix.Translate(540, 1220 + (float(q[1][0]) - 1220 if name == "butterfly" else 0))
                m.preScale(kx, kx if name == "heart" else 1)
                m.preTranslate(-540, -1220)
                p.transform(m)
            elif name in ("flame", "ray", "waves", "band", "wave", "cocoon"):
                continue
            c.drawPath(p, paint(mix(col, (0, 0, 0), .16), solid * .9))
    if name.startswith("fw_"):
        halo(540, 1170, 620, tuple(layers[0][1]), .42 * math.exp(-1.1 * age) + .10)
    draw(x, y, ang, long, wide, rgb, None, alpha)
    if name in ("sliver", "cocoon", "darkdrop", "bomb", "darkcup"):
        halo(540, 1240, 300 if name == "sliver" else 420, (190, 160, 255), .30 + .10 * math.sin(6 * t))
    if WHEN[4] <= t < WHEN[4] + .5:                              # the cocoon bursts
        halo(540, 1200, 300 + 1500 * (t - WHEN[4]), (214, 180, 255), .9 * (1 - (t - WHEN[4]) / .5))


def drops(t):
    """Drops of paint that are thrown out at every change."""
    c = g["c"]
    for i, w in enumerate(WHEN[1:], 1):
        u = t - w
        if not 0 <= u < 1.1:
            continue
        cols = [l[1] for l in THINGS[BEATS[i][4]][0]] + [l[1] for l in THINGS[BEATS[i - 1][4]][0]]
        r = rnd(11, i).uniform(0, 1, (54, 4))
        for q in r:
            a, v = -math.pi * (.05 + .9 * q[0]), 380 + 900 * q[1]
            out = .10 + (1 - math.exp(-3.4 * u)) / 3.4
            c.drawCircle(540 + math.cos(a) * v * out, 1260 + math.sin(a) * v * out + 560 * u * u, (5 + 13 * q[2]) * (1 - u / 1.1), paint(cols[int(q[3] * len(cols))]))


# ---------- words on a turning cube ----------
def face_of(k, deg):
    """One side of the cube: the small row and the big word, turned by deg."""
    _, _, _, _, _, small, big, light, tint = BEATS[k]
    c, th = g["c"], math.radians(deg)
    if math.cos(th) < .02:                                     # edge-on or turned away
        return
    f, r = 1500.0, 500.0
    m = skia.Matrix()
    m.setAll(f * math.cos(th), 0, f * r * math.sin(th), 0, f, 0, math.sin(th), 0, f + r * (1 - math.cos(th)))
    c.save()
    c.translate(540, 520)
    c.concat(m)
    shade_ = math.cos(th) ** .6
    rgb = tint or (CREAMY if light else INK)
    high = 232 * .88 * min(1.0, 880 / skia.Font(FONT, 232).measureText(big))       # how tall the big word really is
    for s, y, size in ((small, 104 - high - 34, 84), (big, 104 if small else 60, 232)):
        if not s:
            continue
        font = skia.Font(FONT, size)
        fit = min(1.0, 880 / font.measureText(s))
        c.save()
        c.translate(0, y)
        c.scale(fit, fit)
        x = -font.measureText(s) / 2
        col = rgb if s is big else (CREAMY if light else INK)
        if not light:                                          # a light rim, so dark words can be read before the sky has turned bright
            c.drawString(s, x, 0, font, paint(CREAMY, .9, stroke=(13 if s is big else 10) / fit))
        for d in range(7 if s is big else 2, 0, -1):                              # thickness
            c.drawString(s, x + 1.6 * d / fit, 1.6 * d / fit, font, paint(mix(col, (0, 0, 0) if light else (120, 110, 130), .55)))
        c.drawString(s, x, 0, font, paint(mix((110, 100, 120), col, shade_)))
        c.restore()
    c.restore()


def words_(t):
    now = max(i for i, w in enumerate(WHEN) if t >= w or i == 0)
    sway = 2.2 * math.sin(1.25 * t)
    for j in range(5):                                          # five moments in one picture: soft while it turns
        u = t - WHEN[now] - j * .0066
        k = ease(u, -.02, .30)
        if k >= 1 or now == 0:
            if j:
                break
            face_of(now, sway)
            break
        g["c"].saveLayerAlpha(None, int(255 / (j + 1)))
        if k < .5:
            face_of(now, 90 * (1 - k) + sway)
            face_of(now - 1, -90 * k + sway)
        else:
            face_of(now - 1, -90 * k + sway)
            face_of(now, 90 * (1 - k) + sway)
        g["c"].restore()


def show(t, u, x):
    c = g["c"]
    end = ease(t, WHEN[-1], WHEN[-1] + 3)
    zoom = 1.03 + .02 * math.sin(.7 * t) - .0 * end
    for w in WHEN[1:]:
        if 0 <= t - w < 1:
            zoom += .045 * math.exp(-5 * (t - w))
    c.save()
    c.translate(540, 1100)
    c.rotate(.5 * math.sin(.9 * t))
    c.scale(zoom, zoom)
    c.translate(-540, -1100)
    sky(t)
    land(t)
    thing(t)
    drops(t)
    c.restore()
    words_(t)


render_all({"show": show})
