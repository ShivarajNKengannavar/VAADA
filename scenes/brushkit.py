"""The parts of the brush world: colours, shapes, and how a shape becomes strokes.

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
