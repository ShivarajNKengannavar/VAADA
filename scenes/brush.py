"""One world made of brush strokes that never cuts: the same strokes fly apart and become the next thing.

Made to be used with a song: after the last spoken word, everything changes on fixed moments (SONG), counted from the
first sung word. The song itself is added in Instagram or YouTube when posting; the video has only the voice.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
from flat import *  # noqa: E402,F403

LINES = timing["lines"]
DROP = LINES[-1]["end"] + .42                                # the first sung word
INK, CREAMY = (22, 16, 24), (255, 250, 238)
PAPER = [(252, 246, 228), (244, 233, 208), (255, 252, 242), (214, 200, 176), (196, 182, 160)]
SAND = [(226, 212, 186), (206, 190, 164), (184, 168, 146), (236, 224, 200), (160, 146, 128)]
NIGHT_SKY = [(18, 14, 38), (28, 21, 56), (12, 10, 26), (42, 31, 80), (58, 44, 104)]
NIGHT_LAND = [(22, 18, 38), (32, 26, 54), (14, 12, 26), (44, 36, 72), (18, 15, 32)]
VIOLET, BLUE, GREEN, RED_ = (104, 56, 222), (30, 98, 226), (36, 158, 82), (224, 36, 44)
SIX = [VIOLET, BLUE, GREEN, (250, 206, 56), (246, 132, 40), RED_]


def tones(c, light=.0):
    w, k = (255, 255, 255), (8, 4, 24)
    return [mix(mix(c, w, light), w, .05), mix(c, w, .28 + light * .5), mix(mix(c, w, light), k, .24), mix(c, w, .5 + light * .4), mix(mix(c, w, light), k, .42)]


def air(c):
    """A bright sky with a breath of this colour."""
    return [mix(c, (255, 255, 255), v) for v in (.86, .70, .95, .52, .78)]


# ---------- things, built from layers: (path, colour, how round) ----------
def capsule(points, wide):
    p = skia.Path()
    paint(None, stroke=wide).getFillPath(curve(points), p)
    return p


def ring(x, y, r, wide):
    return skia.Op(oval(x, y, r + wide / 2, r + wide / 2), oval(x, y, r - wide / 2, r - wide / 2), skia.kDifference_PathOp)


def wavy(y, high, long, wide, x0=-60, x1=1140, phase=0.0):
    return capsule([(x, y + high * math.sin(2 * math.pi * x / long + phase)) for x in np.arange(x0, x1 + 1, max(8, long / 14))], wide)


def thing_ray():
    return [(wavy(1250, 150, 560, 92), (246, 176, 40), 40)]


def thing_waves():
    return [(wavy(900 + 128 * k, 42, 150 + 92 * k, 52), c, 24) for k, c in enumerate(SIX)]


def thing_eye():
    white = curve([(110, 1250), (320, 1070), (540, 1010), (760, 1070), (970, 1250), (760, 1410), (540, 1462), (320, 1410)], True)
    lid = capsule([(96, 1246), (320, 1052), (540, 990), (760, 1052), (984, 1246)], 30)
    out = [(white, (250, 246, 238), 60), (lid, (60, 40, 52), 14)]
    for k, c in enumerate(reversed(SIX)):
        out.append((ring(540, 1236, 196 - 20 * k, 24), c, 12))
    return out + [(oval(540, 1236, 82, 82), (20, 12, 26), 40), (oval(570, 1204, 20, 20), (255, 255, 255), 10)]


def thing_cocoon():
    body = curve([(540, 930), (632, 1010), (664, 1170), (636, 1330), (540, 1430), (444, 1330), (416, 1170), (448, 1010)], True)
    crack = poly([(536, 975), (560, 1060), (530, 1130), (566, 1210), (528, 1290), (548, 1392), (512, 1290), (540, 1212), (506, 1130), (538, 1058)])
    return [(capsule([(540, 700), (536, 820), (540, 940)], 13), (70, 52, 96), 6), (body, (74, 50, 130), 70), (crack, (226, 196, 255), 8)]


def thing_butterfly():
    out = []
    for s in (-1, 1):
        def w(pts):
            return curve([(540 + s * x, y) for x, y in pts], True)
        out += [(w([(18, 1240), (130, 1200), (280, 1260), (300, 1400), (200, 1500), (90, 1440), (22, 1320)]), (132, 66, 226), 60),
                (w([(16, 1210), (80, 1030), (230, 890), (400, 880), (440, 1010), (350, 1170), (180, 1240), (40, 1250)]), (98, 46, 216), 80),
                (w([(90, 1160), (170, 1020), (290, 950), (360, 980), (320, 1090), (190, 1180)]), (168, 116, 250), 40),
                (w([(90, 1290), (190, 1290), (230, 1380), (170, 1430), (100, 1380)]), (190, 146, 252), 30),
                (oval(540 + s * 372, 950, 26, 26), (250, 240, 255), 12), (oval(540 + s * 234, 1440, 20, 20), (250, 240, 255), 10),
                (capsule([(540 + s * 8, 1080), (540 + s * 46, 980), (540 + s * 104, 930)], 9), (34, 20, 60), 4)]
    return out + [(curve([(540, 1060), (568, 1110), (566, 1260), (540, 1450), (514, 1260), (512, 1110)], True), (40, 24, 74), 24)]


def thing_wave():
    body = curve([(40, 1600), (150, 1470), (250, 1270), (370, 1080), (530, 950), (720, 920), (880, 990), (948, 1110), (930, 1230),
                  (880, 1150), (790, 1090), (690, 1110), (640, 1210), (670, 1350), (790, 1480), (1040, 1600)], True)
    face = curve([(250, 1560), (350, 1330), (470, 1150), (600, 1060), (700, 1040), (600, 1130), (566, 1260), (610, 1400), (730, 1530)], True)
    out = [(body, (22, 78, 206), 110), (face, (60, 148, 244), 60)]
    for k, (x, y, r) in enumerate(((560, 944, 30), (640, 918, 38), (730, 912, 42), (820, 944, 42), (896, 1010, 42), (940, 1100, 38), (944, 1190, 32), (916, 1250, 22), (480, 984, 24), (980, 1040, 22), (880, 930, 22))):
        out.append((oval(x, y, r, r * .9), (244, 250, 255), r * .7))
    return out


def thing_turtle():
    shell = curve([(200, 1400), (236, 1210), (360, 1060), (520, 1010), (690, 1060), (806, 1210), (836, 1400), (520, 1446)], True)
    out = [(capsule([(190, 1420), (130, 1450)], 40), (70, 150, 84), 18)]
    for x in (300, 430, 620, 740):
        out.append((capsule([(x, 1410), (x + (18 if x > 500 else -14), 1530)], 88), (84, 172, 96), 36))
    out += [(capsule([(800, 1400), (890, 1330), (930, 1240)], 92), (96, 186, 104), 40), (curve([(868, 1240), (884, 1150), (960, 1120), (1030, 1160), (1036, 1230), (960, 1270)], True), (104, 196, 110), 50),
            (shell, (26, 128, 68), 130)]
    for x, y, r in ((520, 1160, 84), (360, 1230, 70), (682, 1230, 70), (440, 1330, 62), (604, 1330, 62), (286, 1350, 44), (758, 1350, 44)):
        out.append((poly([(x + r * math.cos(a), y + r * .86 * math.sin(a)) for a in np.arange(6) * math.pi / 3]), (70, 190, 104), 30))
    return out + [(capsule([(206, 1410), (520, 1456), (832, 1410)], 30), (160, 214, 120), 14), (oval(976, 1184, 17, 20), (18, 24, 24), 8), (oval(982, 1176, 6, 6), (255, 255, 255), 3)]


def thing_heart(s=1.0):
    p = skia.Path()
    p.moveTo(540, 1520)
    p.cubicTo(200, 1290, 130, 1110, 200, 980)
    p.cubicTo(280, 850, 470, 870, 540, 1030)
    p.cubicTo(610, 870, 800, 850, 880, 980)
    p.cubicTo(950, 1110, 880, 1290, 540, 1520)
    p.close()
    return [(p, (222, 28, 42), 150), (curve([(270, 1060), (300, 980), (380, 950), (350, 1010), (300, 1110)], True), (255, 170, 160), 20)]


def thing_band():
    return [(wavy(1010 + 78 * k, 16, 760, 76), c, 22) for k, c in enumerate(SIX)]


def thing_sliver():
    return [(poly([(500 + 13 * k, 1120), (514 + 13 * k, 1120), (514 + 13 * k, 1380), (500 + 13 * k, 1380)]), c, 5) for k, c in enumerate(SIX)]


def thing_rings():
    out = [(ring(540, 1250, 150 + 92 * k, 46), mix((96, 220, 232), (206, 120, 250), (k % 4) / 3), 20) for k in range(7)]
    return out + thing_sliver()


def thing_flame():
    def f(s, y):
        return curve([(540 + s * x, y + s * q) for x, q in ((0, 0), (-170, -40), (-236, -190), (-176, -350), (-96, -430), (-90, -320), (-30, -400), (-10, -620), (96, -470), (120, -330), (170, -390), (226, -230), (176, -50))], True)
    return [(f(1.06, 1560), (226, 52, 30), 90), (f(.78, 1552), (250, 126, 34), 70), (f(.50, 1540), (255, 206, 70), 50), (f(.24, 1528), (255, 250, 214), 24)]


def thing_phone():
    body = skia.Path.RRect(skia.Rect.MakeLTRB(410, 1040, 670, 1540), 46, 46)
    out = [(body, (46, 52, 84), 60), (skia.Path.RRect(skia.Rect.MakeLTRB(434, 1082, 646, 1492), 22, 22), (96, 200, 250), 70)]
    for k in range(4):
        r = 150 + 92 * k
        for s in (-1, 1):
            out.append((capsule([(540 + s * (r + 60) * math.cos(a), 1250 + r * math.sin(a)) for a in np.linspace(-.72, .72, 7)], 34 - 4 * k), mix((90, 240, 220), (150, 110, 255), k / 3), 14))
    return out


def thing_hand():
    flesh, bones = [], []
    for tip, base in (((300, 1130), (420, 1390)), ((402, 930), (474, 1270)), ((530, 880), (540, 1250)), ((660, 930), (608, 1270)), ((772, 1050), (668, 1310))):
        a, b = np.array(tip), np.array(base)
        flesh.append((capsule([tuple(a), tuple((a + b) / 2), tuple(b)], 92), (34, 66, 120), 36))
        for lo, hi in ((.02, .24), (.31, .56), (.63, .97)):
            bones.append((capsule([tuple(a + (b - a) * lo), tuple(a + (b - a) * hi)], 30), (226, 246, 255), 13))
        c = np.array((545, 1530))
        bones.append((capsule([tuple(b + (c - b) * .10), tuple(b + (c - b) * .62)], 30), (206, 234, 255), 13))
    palm = curve([(400, 1310), (470, 1230), (620, 1230), (700, 1320), (676, 1480), (620, 1600), (470, 1600), (410, 1480)], True)
    wrist = [(oval(486 + 38 * k, 1508 + 10 * (k % 2), 23, 21), (226, 246, 255), 11) for k in range(4)]
    return [(palm, (34, 66, 120), 60)] + flesh + bones + wrist + [(capsule([(512, 1566), (508, 1700)], 34), (206, 234, 255), 15), (capsule([(572, 1566), (578, 1700)], 30), (206, 234, 255), 15)]


def thing_person():
    x, y = 540, 1560
    out = [(capsule([(x - 13, y - 62), (x - 16, y)], 17), (30, 24, 44), 7), (capsule([(x + 13, y - 62), (x + 17, y)], 17), (30, 24, 44), 7),
           (curve([(x - 26, y - 56), (x - 30, y - 120), (x, y - 142), (x + 30, y - 120), (x + 26, y - 56)], True), (40, 32, 60), 16), (capsule([(x + 24, y - 122), (x + 58, y - 150), (x + 84, y - 186)], 13), (40, 32, 60), 6),
           (oval(x, y - 166, 21, 23), (222, 176, 146), 12)]
    for k, c in enumerate(SIX):
        out.append((poly([(x + 74 + 8 * k, 1180), (x + 83 + 8 * k, 1180), (x + 83 + 8 * k, 1362), (x + 74 + 8 * k, 1362)]), c, 4))
    return out


# ---------- turn a thing into strokes ----------
COUNT = 4200
LIGHT = np.array((-.52, -.72))


def strokes_of(layers, seed):
    """Position, direction, length, width and colour of every stroke. Light falls from the upper left, so things look round."""
    r, masks = rnd(77, seed), []
    for path, _, _ in layers:
        s = skia.Surface(540, 960)
        with s as c:
            c.scale(.5, .5)
            c.drawPath(path, skia.Paint(AntiAlias=True, Color=0xFFFFFFFF))
        masks.append(s.toarray()[..., 3] > 100)
    top = np.full((960, 540), -1)
    for k, m in enumerate(masks):
        top[m] = k
    area = np.array([max(1, (top == k).sum()) for k in range(len(layers))], float)
    want = np.maximum(18, COUNT * area ** .82 / (area ** .82).sum()).astype(int)
    while want.sum() > COUNT:
        want[want.argmax()] -= 1
    want[want.argmax()] += COUNT - want.sum()
    out = []
    for k, ((_, col, round_), m, n) in enumerate(zip(layers, masks, want)):
        d = cv2.GaussianBlur(cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5), (0, 0), 2.5) * 2
        gy, gx = np.gradient(np.sqrt(np.minimum(d, round_) * round_ + 1))
        ys, xs = np.nonzero(m if (top == k).sum() < 30 else top == k)
        i = r.integers(0, len(xs), n)
        x, y = xs[i], ys[i]
        nx, ny = -gx[y, x], -gy[y, x]
        steep = np.hypot(nx, ny) + 1e-4
        lit = np.clip(.02 + 1.15 * (nx * LIGHT[0] + ny * LIGHT[1]) / (1 + steep), -1, 1) + r.normal(0, .13, n)
        ang = np.arctan2(ny, nx) + np.pi / 2 + r.normal(0, .22, n)
        flat_ = steep < .10
        ang[flat_] = -.5 + r.normal(0, .5, flat_.sum())
        ang = (ang + np.pi / 2) % np.pi - np.pi / 2
        col = np.array(col, float)
        rgb = np.where(lit[:, None] > 0, col + (255 - col) * np.clip(lit, 0, .72)[:, None], col * (1 + .78 * np.clip(lit, -1, 0))[:, None])
        fine = np.clip(d[y, x] / 26, .32, 1)                 # thin strokes along the edges, so shapes stay sharp
        out.append(np.column_stack([x * 2 + r.uniform(-1, 1, n), y * 2 + r.uniform(-1, 1, n), ang, r.uniform(15, 34, n) * fine, r.uniform(7, 13, n) * np.sqrt(fine), np.clip(rgb, 0, 255)]))
    return np.concatenate(out)


# ---------- the story: when, sky, ground, horizon, thing, small words, big word ----------
def start(n):
    return 0.0 if n == 0 else LINES[n]["start"] - .12


def hills(a, b, c_=0.0, y=1480):
    return lambda x: y + a * np.sin(x / 190 + c_) + b * np.sin(x / 83 + 2 * c_)


DARKWORD, LIGHTWORD = False, True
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
    if solid > 0 and name not in ("rings",):                  # paint underneath, so nothing shines through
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
    draw(x, y, ang, long, wide, rgb, None, alpha)
    if name == "sliver" or name == "cocoon":
        halo(540, 1240, 420 if name == "cocoon" else 300, (190, 160, 255), .30 + .10 * math.sin(6 * t))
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
