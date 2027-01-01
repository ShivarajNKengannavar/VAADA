"""The Box in the Forest: a drawn thriller in three parts. The story file decides which shots are used.

venv\\Scripts\\python.exe scenes\\crows.py --timing build\\crows_1\\timing.json --out DIR [--frames 0,100] [--width 360]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from flat import *  # noqa: E402,F403

CYAN, GLASS = (120, 225, 255), (214, 238, 255)
FEATHER, SHEEN = (17, 18, 27), (62, 72, 104)
COAT = (34, 34, 46)
TITLE, PART = "THE BOX IN THE FOREST", Path(opt.timing).resolve().parent.name.rsplit("_", 1)[-1]


def say(text, x, y, size, rgb=CREAM, a=1.0):
    font = skia.Font(FONT, size)
    g["c"].drawString(text, x - font.measureText(text) / 2, y, font, paint(rgb, a))


def cue(name, before=0.0, over=.3):
    """0 before a word, 1 after it."""
    def k(t):
        return ease(t, C[name] - before, C[name] - before + over)
    return k


def tap_at(t, *times):
    """1 at the moment of each tap, 0 in between."""
    return max((ease(t, w - .16, w + .03) * (1 - ease(t, w + .07, w + .30)) for w in times), default=0)


def blink(t, k):
    return (t * .29 + k * 7) % 1 < .035


# ---------- the forest ----------
def _trunks(seed, n, wide, gap):
    r, out = rnd(seed), []
    for k in range(n):
        x = -2600 + 5200 * (k + r.uniform(.15, .85)) / n
        if abs(x) > gap:
            out.append((x, wide * r.uniform(.7, 1.35), r.uniform(-60, 60), [(r.uniform(150, 900), r.choice((-1, 1)), r.uniform(120, 330)) for _ in range(4)]))
    return out


FAR, MIDDLE, NEAR = _trunks(1, 62, 34, 0), _trunks(2, 30, 62, 190), _trunks(3, 13, 120, 560)
FLAKES, LEAVES = rnd(4).uniform(0, 1, (170, 4)), rnd(5).uniform(0, 1, (260, 4))


def trunks(group, rgb, y, edge=0.0, tall=1700, below=0):
    c = g["c"]
    for x, w, lean, arms in group:
        if below:                                          # goes on behind the ground, so no trunk ever floats
            c.drawRect(skia.Rect.MakeLTRB(x - w * .75, y, x + w * .75, y + below), paint(rgb))
        p = curve([(x - w * .75, y + 6), (x - w * .5, y - 90), (x - w * .42 + lean * .5, y - tall * .5), (x - w * .3 + lean, y - tall)])
        for q in ((x + w * .3 + lean, y - tall), (x + w * .42 + lean * .5, y - tall * .5), (x + w * .5, y - 90), (x + w * .75, y + 6)):
            p.lineTo(*q)
        p.close()
        for up, side, long in arms:
            at_x = x + lean * up / tall
            b = curve([(at_x, y - up), (at_x + side * long * .5, y - up - long * .22), (at_x + side * long, y - up - long * .62)])
            c.drawPath(b, paint(rgb, stroke=w * .22))
            c.drawPath(curve([(at_x + side * long * .5, y - up - long * .22), (at_x + side * long * .72, y - up - long * .14), (at_x + side * long * .9, y - up - long * .24)]), paint(rgb, stroke=w * .11))
        shape(p, rgb, edge, ink_a=.35)


def forest(t, snow=0.0, near=True, glow=(150, 185, 225), gx=0, gy=760, moon=True):
    c = g["c"]
    c.drawRect(skia.Rect.MakeWH(W, H), fade_paint((0, 0), (0, 1250), [(8, 13, 24), (22, 38, 56), (58, 84, 104)] if moon else [(5, 8, 15), (10, 17, 28), (22, 34, 48)], [0, .55, 1]))
    with layer(.15):
        halo(gx, gy, 760, glow, .42 if moon else .14)
    with layer(.30):
        trunks(FAR, (38, 58, 76) if moon else (16, 25, 37), 1120, below=700)
        halo(0, 1120, 900, glow, .16)
    with layer(.60):
        trunks(MIDDLE, (21, 33, 47) if moon else (10, 16, 25), 1140, below=700)
    with layer(1):
        top, low = mix((38, 40, 42), (128, 146, 172), snow), mix((10, 11, 16), (30, 38, 56), snow)
        c.drawRect(skia.Rect.MakeLTRB(-4000, HORIZON, 4000, 3200), fade_paint((0, HORIZON), (0, 1900), [top, mix(top, low, .7), low], [0, .45, 1]))
        c.drawLine(-4000, HORIZON, 4000, HORIZON, paint(CREAM, .25, stroke=2))
        for x, y, s, k in LEAVES:
            y, x = HORIZON + 10 + 760 * y ** 1.3, (x - .5) * 4200
            z = .4 + 1.1 * (y - HORIZON) / 760
            if snow < .5:
                with at(x, y, z, z * .5, turn=360 * k):
                    c.drawPath(curve([(-13, 0), (0, -7), (14, 0), (0, 7)], True), paint(mix((120, 62, 30), (172, 110, 44), s), .55))
            else:
                c.drawPath(curve([(x - 30 * z, y), (x, y - 5 * z), (x + 34 * z, y)]), paint((210, 224, 240), .20 + .2 * k, stroke=2.5))
    for k in range(5):
        with layer(.8):
            halo(-900 + 450 * k + 70 * math.sin(.2 * t + k), 1190, 430, glow, .10)


def weather(t, snow):
    """Snow or a few falling leaves, in front of everything."""
    c, (cx, cy, z) = g["c"], g["cam"]
    for i, (x, y, s, k) in enumerate(FLAKES[:170 if snow else 16]):
        fall = (y + t * (.045 + .07 * s)) % 1.1
        sx = (x * 1400 - cx * .5 * (.5 + s) + 40 * math.sin(t * (.6 + k) + 9 * k)) % 1300 - 100
        sy = fall * 2050 - 90
        if snow:
            c.drawCircle(sx, sy, 2 + 5.5 * s * s, paint((232, 240, 250), .25 + .5 * s, blur=1.5 if s > .8 else 0))
        else:
            with at(sx, sy, .7 + s, turn=200 * t * (k - .5) + 360 * k):
                c.drawPath(curve([(-15, 0), (0, -8), (16, 0), (0, 8)], True), paint((150, 84, 36), .8))


def front_trunks(t, a=1.0):
    with layer(1.9), ghost(a):
        trunks(NEAR, (5, 8, 13), 1900, tall=2300, below=900)


# ---------- the box ----------
def box(x, y, s=1.0, lit=.35, shake=0.0, glow=GOLD):
    """A small black cabinet with one round button, a slot and a tray."""
    with at(x + 5 * shake * math.sin(90 * shake), y, s) as c:
        c.drawOval(skia.Rect.MakeLTRB(-170, -14, 190, 22), paint((0, 0, 0), .55, blur=11))
        halo(0, -120, 330, glow, .40 * lit)
        side = poly([(112, 0), (160, -34), (160, -262), (112, -236)])
        shape(side, (14, 13, 20), 3.5)
        shape(poly([(-112, -236), (-64, -262), (160, -262), (112, -236)]), (50, 46, 60), 3.5)
        shape(poly([(-112, 0), (112, 0), (112, -236), (-112, -236)]), fade_paint((-112, -236), (112, 0), [(44, 40, 54), (20, 18, 27)]), 4)
        for bx, by, dx, dy in ((-112, -236, 1, 1), (112, -236, -1, 1), (-112, 0, 1, -1), (112, 0, -1, -1)):      # brass corners
            shape(poly([(bx, by), (bx + 36 * dx, by), (bx, by + 36 * dy)]), (176, 124, 52), 2.5)
        c.drawCircle(0, -150, 49, paint((8, 8, 12)))
        c.drawCircle(0, -150, 49, paint((176, 124, 52), stroke=5))
        halo(0, -150, 70, glow, .8 * lit)
        c.drawCircle(0, -150, 32 - 3 * shake, paint(mix((84, 60, 30), glow, min(1, .25 + .75 * lit))))
        c.drawPath(curve([(-16, -164), (-4, -172), (10, -169)]), paint((255, 245, 215), .7, stroke=5))
        c.drawRoundRect(skia.Rect.MakeLTRB(-52, -66, 52, -44), 9, 9, paint((4, 4, 7)))
        shape(poly([(-64, -34), (64, -34), (78, -14), (-78, -14)]), (70, 56, 46), 3)


def seed(x, y, s=1.0):
    halo(x, y, 60 * s, GOLD, .7)
    with at(x, y, s, turn=25):
        shape(oval(0, 0, 9, 14), (255, 214, 120), 2.5)


# ---------- crows ----------
def crow(x, y, s=1.0, face=1, peck=0.0, head=0.0, walk=0.0, eye=1.0, shut=False, young=False, wings=0.0, tone=None, fur=FEATHER, sheen=SHEEN, shadow=True, legs=True):
    """Feet at (x, y). peck 0-1 bends it forward. young: smaller, wide eyes and one white feather."""
    s *= .80 if young else 1
    with at(x, y, s * face, s, tone=tone) as c:
        if shadow:
            c.drawOval(skia.Rect.MakeLTRB(-90, -9, 80, 11), paint((0, 0, 0), .45, blur=7))
        if legs:
            for k, lx in enumerate((-14, 12)):
                q = 14 * math.sin(math.pi * walk + math.pi * k)
                for w, col in ((10, CREAM), (5, (20, 18, 24))):
                    c.drawPath(curve([(lx, -64), (lx - 7 + q * .5, -32), (lx + q, -3)]), paint(col, .85 if w > 6 else 1, stroke=w))
                    for toe in (-15, 16, 24):
                        c.drawLine(lx + q, -4, lx + q + toe, 1, paint(col, .85 if w > 6 else 1, stroke=w - 1))
        c.translate(0, -62)
        c.rotate(40 * peck)
        c.translate(0, 62 - 4 * abs(math.sin(math.pi * walk)))
        shape(curve([(-176, -52), (-104, -98), (-24, -148), (34, -158), (66, -122), (56, -84), (12, -56), (-48, -54), (-104, -64), (-168, -36)], True),
              fade_paint((-20, -160), (0, -50), [mix(fur, sheen, .75), fur]), 3.5)
        if not wings:
            shape(curve([(-132, -68), (-88, -102), (-22, -132), (16, -118), (2, -84), (-50, -66)], True), fade_paint((0, -130), (-60, -64), [mix(fur, sheen, .9), mix(fur, sheen, .15)]), 3)
            for k in range(3):
                c.drawPath(curve([(-112 + 22 * k, -72 - 3 * k), (-70 + 20 * k, -90 - 6 * k), (-30 + 14 * k, -104 - 4 * k)]), paint(CREAM, .35, stroke=2.5))
            if young:
                shape(curve([(-128, -64), (-84, -84), (-44, -90), (-78, -66)], True), (236, 234, 226), 2.5)
        with at(36, -152, 1.12 if young else 1, turn=head - 12 * peck):
            shape(poly([(24, -24), (92, -5), (88, 3), (22, 12)]), (44, 42, 50), 3)
            c.drawLine(28, -5, 82, -2, paint(CREAM, .5, stroke=2))
            shape(curve([(-34, 20), (-36, -18), (-8, -40), (24, -32), (37, -6), (24, 20), (-4, 32)], True), fade_paint((0, -40), (0, 30), [mix(fur, sheen, .8), fur]), 3.5)
            c.drawCircle(0, 20, 19, paint(mix(fur, sheen, .18)))
            if shut:
                c.drawPath(curve([(2, -10), (11, -6), (20, -11)]), paint(CREAM, stroke=3.5))
            elif eye:
                r = 12 if young else 8
                c.drawCircle(11, -11, r, paint((246, 240, 224)))
                c.drawCircle(13, -11, r * .55, paint((8, 8, 12)))
                c.drawCircle(15, -14, r * .2, paint((255, 255, 255)))
        if wings:                                          # flying: wings is the beat, counted in strokes
            up = math.sin(2 * math.pi * wings)
            for far in (1, 0):                             # the far wing first, then the near one with spread feathers
                dx, long = (34, .86) if far else (0, 1.0)
                col = mix(mix(fur, sheen, .75), (0, 0, 0), .45 if far else 0)
                root, tip = (4 + dx, -128), (-92 + dx * 2, -128 - 235 * up * long)
                if not far:
                    for j in range(6):                     # feathers fan out behind the arm
                        q = .35 + .13 * j
                        bx, by = root[0] + (tip[0] - root[0]) * q, root[1] + (tip[1] - root[1]) * q
                        ang = math.radians(178 + 30 * up * (q - .2))
                        end = (bx + (128 - 9 * j) * math.cos(ang), by + (128 - 9 * j) * math.sin(ang) + 10)
                        shape(curve([(bx + 14, by - 9), ((bx + end[0]) / 2, (by + end[1]) / 2 - 13), end, ((bx + end[0]) / 2, (by + end[1]) / 2 + 13), (bx + 10, by + 12)], True),
                              (236, 234, 226) if young and j == 5 else mix(col, (0, 0, 0), .06 * (5 - j)), 2.5)
                mid = ((root[0] + tip[0]) / 2 + 34, (root[1] + tip[1]) / 2)
                shape(curve([(root[0] + 26, root[1] + 4), mid, tip, (tip[0] - 48, tip[1] + 14 * (1 if up > 0 else -1)), (mid[0] - 78, mid[1] + 6), (root[0] - 64, root[1] + 26)], True), col, 3)


CROWD = sorted(((float(px), float(py), float(k)) for px, py, k in zip(rnd(31).uniform(-620, 620, 46), 1230 + 500 * rnd(32).uniform(0, 1, 46), rnd(33).uniform(0, 1, 46)) if abs(px) > 130 or py > 1560), key=lambda v: v[1])


def crowd(t, wool=1.0, tone=None):
    for px, py, k in CROWD:
        beat = .62 + .5 * k
        crow(px, py, .55 + .75 * (py - 1200) / 520, 1 if px < 0 else -1, peck=tap_at((t + 3 * k) % beat, beat * .5) * .9, head=8, tone=tone)


# ---------- the man ----------
def spectacles(x, y, r, a=1.0):
    c = g["c"]
    for side in (-1, 1):
        halo(x + side * r * 1.25, y, r * 3.4, GLASS, .55 * a)
        c.drawCircle(x + side * r * 1.25, y, r, paint(GLASS, .25 + .75 * a))
        c.drawCircle(x + side * r * 1.25, y, r, paint((20, 18, 26), stroke=r * .22))


def man(x, y, s=1.0, face=1, walk=0.0, glint=1.0, book=False, write=0.0, lantern=False, tone=None, dark=0.0):
    """Tall, thin, a wide hat and round glasses. We never see his eyes."""
    coat = mix(COAT, (4, 5, 9), dark)
    with at(x, y, s * face, s, tone=tone) as c:
        c.drawOval(skia.Rect.MakeLTRB(-90, -12, 100, 16), paint((0, 0, 0), .5, blur=10))
        for k, lx in enumerate((-16, 18)):
            q = 34 * math.sin(math.pi * walk + math.pi * k)
            limb([(lx, -210), (lx + q * .4 + 4, -108), (lx + q, -8), (lx + q + 20, -5)], 27, mix(coat, (0, 0, 0), .45), 3)
        shape(curve([(-50, -128), (-58, -260), (-54, -420), (-32, -486), (20, -492), (50, -440), (56, -300), (66, -122), (6, -112)], True),
              fade_paint((-50, -480), (60, -120), [mix(coat, (92, 98, 128), .32 * (1 - dark)), mix(coat, (0, 0, 0), .4)]), 3.5)
        c.drawPath(curve([(14, -470), (22, -320), (26, -124)]), paint(CREAM, .35 * (1 - .6 * dark), stroke=2.5))
        if lantern:
            limb([(6, -430), (60, -350), (104, -300)], 24, mix(coat, (0, 0, 0), .2), 3)
            halo(106, -232, 300, GOLD, .55)
            shape(poly([(84, -290), (128, -290), (136, -196), (76, -196)]), (255, 206, 110), 3.5)
        skin = mix((190, 160, 140), (10, 11, 17), .35 + .65 * dark)
        shape(curve([(-20, -500), (-26, -556), (4, -584), (34, -572), (40, -544), (52, -530), (38, -520), (34, -496), (8, -484)], True), skin, 3)
        shape(curve([(-92, -566), (-30, -584), (40, -586), (104, -562), (40, -552), (-34, -552)], True), mix(coat, (0, 0, 0), .3), 3.5)
        shape(curve([(-44, -572), (-40, -640), (2, -654), (44, -640), (50, -574), (2, -566)], True), mix(coat, (0, 0, 0), .15), 3.5)
        c.drawPath(curve([(-42, -584), (4, -578), (48, -586)]), paint((120, 46, 44), stroke=9))
        spectacles(20, -540, 12, glint)
        if book:
            shape(poly([(58, -388), (140, -404), (150, -334), (68, -316)]), (214, 200, 168), 3)
            hand = (104 + 15 * math.sin(write * 9), -356 + 7 * math.sin(write * 17))
            limb([(0, -440), (34, -370), (hand[0] - 14, hand[1] + 6)], 22, mix(coat, (0, 0, 0), .2), 3)
            c.drawLine(hand[0] - 6, hand[1] + 2, hand[0] + 14, hand[1] - 42, paint(CREAM, stroke=5))


def star(x, y, size, a):
    """A glint: light on glass."""
    c = g["c"]
    halo(x, y, size * 2.2, GLASS, .9 * a)
    for dx, dy in ((1, 0), (0, 1)):
        c.drawPath(poly([(x - size * dx - 3 * dy, y - size * dy - 3 * dx), (x + size * dx, y + size * dy), (x + 3 * dy, y + 3 * dx)]), paint((255, 255, 255), a))
    c.drawCircle(x, y, 7, paint((255, 255, 255), a))


def label(t):
    a = ease(t, .15, .6)
    g["c"].drawRect(skia.Rect.MakeWH(W, 420), fade_paint((0, 0), (0, 420), [(6, 7, 12, .80), (6, 7, 12, .62), (6, 7, 12, 0)], [0, .5, 1]))
    words(TITLE, 175, 40, CREAM, .80 * a, 5)
    words(f"PART {PART} OF 3", 226, 32, GOLD, .95 * a, 4)


def next_part(t, text):
    k = ease(t, C["watch"] - .05, C["watch"] + .18)
    if k > 0:
        shade(.34 * k)
        with at(540, 380, 1.5 - .5 * k):
            g["c"].translate(-540, -380)
            words(text, 440, 180, GOLD, k, 4)


# ---------- part 1 ----------
def arrive(t, u, x):
    camera(0, 1130 + 40 * x, 1.05 + .30 * x, t)
    forest(t)
    with layer() as c:
        beam(0, -200, 0, 1700, 300, (255, 226, 170), .16)
        box(0, 1420, 1.15, .30 + .12 * math.sin(2 * t))
        b = curve([(-700, 840), (-420, 872), (-170, 850)])                # a branch with a witness
        c.drawPath(b, paint((9, 13, 20), stroke=34))
        c.drawPath(curve([(-700, 823), (-420, 855), (-170, 836)]), paint(CREAM, .35, stroke=3))
        crow(-330, 848, .85, 1, head=10 + 14 * ease(t, 1, 1.6), shut=blink(t, .3), shadow=False)
    weather(t, 0)
    front_trunks(t)


def peck(t, u, x):
    hits = [C["peck1"], C["peck2"]]
    k = tap_at(t, *hits)
    out = C["seed"]
    camera(-70, 1260, 1.50 + .22 * x, t)
    forest(t)
    with layer():
        box(70, 1500, 1.35, .25 + .9 * ease(t, out - .15, out) * (1 - .6 * ease(t, out + .5, out + 1.2)), shake=k)
        q = ease(t, out, out + .42)
        if t > out:
            seed(70 - 8 * q, 1500 - 74 + 84 * q * q, 1.35)
        crow(-165, 1520, 1.42, 1, peck=k * .55, head=-10 * k + 20 * ease(t, out + .1, out + .4), shut=blink(t, .5))
    weather(t, 0)
    front_trunks(t, .8)


def random_(t, u, x):
    times = [SHOTS["random"][0] + .25 + .36 * k for k in range(9)]
    camera(-60, 1180, 1.30 + .10 * x, t)
    forest(t, .5 * ease(x, .4, 1))
    with layer():
        k = tap_at(t, *times, *[times[-1] + .30 * j for j in range(1, 12)])
        box(70, 1500, 1.35, .25 + .5 * max(tap_at(t, times[j] + .08) for j in (3, 4, 8)), shake=k)
        crow(-165, 1520, 1.42, 1, peck=k * .55, head=-8 * k)
    weather(t, 0)
    c = g["c"]
    for j, when in enumerate(times):                       # every tap leaves a mark; gold ones paid
        a = ease(t, when, when + .12)
        if a:
            mx, my, win = 180 + 90 * j, 640, j in (3, 4, 8)
            if win:
                halo(mx, my, 70, GOLD, .7 * a)
            c.drawCircle(mx, my, 27 * (1.5 - .5 * a), paint(GOLD if win else CREAM, a * (1 if win else .55), stroke=0 if win else 5))


def crowd_(t, u, x):
    camera(0, 1230 - 30 * x, 1.45 - .42 * ease(x), t)
    forest(t, 1)
    with layer():
        near = [v for v in CROWD if v[1] > 1420]
        for v in (CROWD, near):
            if v is near:
                box(0, 1420, 1.1, .45 + .2 * math.sin(5 * t))
            for px, py, k in (q for q in v if (q[1] > 1420) == (v is near)):
                beat = .62 + .5 * k
                crow(px, py, .55 + .75 * (py - 1200) / 520, 1 if px < 0 else -1, peck=tap_at((t + 3 * k) % beat, beat * .5) * .9, head=8)
    weather(t, 1)
    front_trunks(t, .9)


def nest(t, u, x):
    camera(-40 + 50 * x, 950 - 20 * x, 1.45 + .15 * x, t)
    forest(t, 1, gy=900)
    with layer() as c:
        c.drawPath(curve([(-800, 1120), (-300, 1075), (160, 1085), (520, 1010)]), paint((8, 12, 19), stroke=46))
        c.drawPath(curve([(-800, 1097), (-300, 1052), (160, 1062), (520, 990)]), paint((226, 236, 248), .9, stroke=9))
        for k, (nx, s) in enumerate(((-70, .9), (40, 1.0))):              # two chicks, still waiting
            cry = max(0, math.sin(5 * t + 2.4 * k)) * (1 - .6 * x)
            with at(nx, 918 - 8 * cry, s, turn=-16 + 30 * k):
                shape(oval(0, 0, 44, 48), (50, 52, 68), 3.5)
                shape(poly([(-20, -34), (0, -34 - 44 * cry - 12), (20, -34)]), (226, 130, 70), 3)
                for e in (-14, 14):
                    c.drawCircle(e, -14, 7.5, paint((246, 240, 224)))
                    c.drawCircle(e, -16, 3.8, paint((8, 8, 12)))
        c.drawPath(curve([(-172, 976), (-90, 964), (-10, 974), (70, 962), (144, 976), (90, 1050), (-15, 1070), (-120, 1050)], True), paint((44, 32, 28)))
        r = rnd(9)
        for k in range(70):
            a = r.uniform(.05, 3.09)
            cx, cy = -15 + 165 * math.cos(a), 985 + 84 * math.sin(a)
            d_ = r.uniform(-.5, .5)
            c.drawPath(curve([(cx - 62, cy - 30 * d_), (cx, cy + 9), (cx + 62, cy + 30 * d_)]), paint(mix((58, 42, 34), (128, 94, 66), r.random()), stroke=9))
        c.drawPath(curve([(-175, 978), (-90, 962), (-10, 974), (70, 960), (146, 976)]), paint((232, 240, 250), .95, stroke=13))
        k = (u * .30) % 1.2                                # a feather that nobody needs
        with at(250 + 46 * math.sin(3 * u), 560 + 620 * k, 1.1, turn=40 * math.sin(3 * u + 1)):
            shape(curve([(-54, 0), (-10, -15), (48, -4), (56, 2), (-6, 12)], True), (30, 32, 46), 3)
            c.drawLine(-74, 2, 44, -1, paint(CREAM, .7, stroke=2.5))
    weather(t, 1)


def young(t, u, x):
    turn = ease(x, .55, .72)
    camera(-20, 800, 1.55 + .18 * x, t)
    forest(t, 1, gy=760)
    with layer() as c:
        c.drawPath(curve([(800, 930), (300, 905), (-120, 925), (-420, 880)]), paint((8, 12, 19), stroke=42))
        c.drawPath(curve([(800, 909), (300, 884), (-120, 904), (-420, 861)]), paint((226, 236, 248), .9, stroke=9))
        crow(10, 898, 1.75, -1 if turn < .5 else 1, young=True, head=24 - 30 * turn, shut=blink(t, .8), shadow=False)
    weather(t, 1)
    front_trunks(t, .8)


def blink_(t, u, x):
    camera(60 * x, 1000, 1.15 + .25 * x, t)
    forest(t, 1, moon=False)
    with layer(.6):
        for k in range(8):                                 # peck, glint. peck, glint
            when = C["ping1"] + .05 + (C["ping2"] - C["ping1"]) * k
            a = tap_at(t, when + .04)
            if a:
                star(165, 870, 46 + 34 * a, a)
    shade(.12)
    with layer():
        crow(-170, 1560, 1.5, 1, young=True, head=-14, tone=.55)
    weather(t, 1)
    front_trunks(t)


def closer(t, u, x):
    when = C["big1"]
    go, show = ease(t, SHOTS["closer"][0], when - .2), ease(t, when - .04, when + .10)
    camera(-700 + 760 * go, 1020 - 60 * show, 1.20 + .25 * go + .16 * ease(t, when, when + 4), t, 1 + 2 * (1 - show))
    forest(t, 1, moon=False)
    with layer(.9):
        with ghost(show):
            man(150, 1500, 1.35, -1, glint=1, book=True, write=t if t > C["low3"] - .2 else 0, dark=1 - .55 * show)
        if show < 1:
            star(128, 772, 70, (1 - show) * (.5 + .5 * math.sin(9 * t)))
        trunks([(345, 190, 10, [(700, 1, 260)])], (8, 12, 19), 1560, 3, 2200)            # he stands half behind this trunk
    with layer():
        if go < .98:
            crow(-760 + 720 * go, 1020 + 30 * math.sin(4 * t), 1.15, 1, young=True, wings=2.3 * u + .01, head=6, shadow=False, legs=False, tone=.8)
        else:
            crow(-190, 1560, 1.25, 1, young=True, head=-26, tone=.75)
    weather(t, 1)
    next_part(t, "PART 2")


# ---------- part 2 ----------
def lens(t, u, x):
    """His glasses, so close that the crows are reflected in them."""
    c = g["c"]
    c.drawRect(skia.Rect.MakeWH(W, H), fade_paint((0, 0), (0, H), [(9, 11, 19), (26, 26, 36), (7, 8, 13)]))
    z = 1 + .14 * x
    with at(540, 860 + 5 * math.sin(t), z):
        shape(curve([(-900, -330), (-400, -430), (0, -440), (400, -430), (900, -330), (900, -250), (0, -310), (-900, -250)], True), (12, 12, 19), 4)
        for side in (-1, 1):
            cx = side * 262
            halo(cx, 0, 420, GLASS, .22)
            c.save()
            c.clipPath(oval(cx, 0, 212, 212), True)
            c.drawRect(skia.Rect.MakeLTRB(cx - 220, -220, cx + 220, 220), fade_paint((0, -220), (0, 220), [(50, 78, 102), (150, 176, 200)]))
            for k in range(7):
                c.drawRect(skia.Rect.MakeLTRB(cx - 200 + 66 * k, -220, cx - 184 + 66 * k + 8 * (k % 3), 62), paint((24, 38, 54)))
            box(cx, 118, .42, .9)
            for k, (dx, dy) in enumerate(((-130, 112), (-84, 150), (92, 118), (140, 152), (-160, 168), (40, 178), (-30, 186))):
                beat = .6 + .07 * k
                crow(cx + dx, dy, .40, 1 if dx < 0 else -1, peck=tap_at((t + .4 * k) % beat, beat * .5), head=6, shadow=False)
            c.drawPath(curve([(cx - 150, -90), (cx - 90, -150), (cx - 10, -172)]), paint((255, 255, 255), .55, stroke=17))
            c.restore()
            c.drawCircle(cx, 0, 212, paint((150, 110, 54), stroke=17))
            c.drawCircle(cx, 0, 222, paint(CREAM, .6, stroke=3))
        c.drawPath(curve([(-54, -20), (0, -52), (54, -20)]), paint((150, 110, 54), stroke=17))
        c.drawPath(curve([(-70, 130), (-40, 300), (0, 340), (40, 300), (70, 130)]), paint(CREAM, .28, stroke=4))
    for k in range(9):                                     # tally marks
        a = ease(t, C["ping1"] + .17 * k, C["ping1"] + .17 * k + .08)
        mx = 330 + 50 * (k % 5) + 270 * (k // 5)
        if k % 5 == 4:
            c.drawLine(mx - 226, 1440, mx - 28, 1360, paint(GOLD, a, stroke=9))
        else:
            c.drawLine(mx, 1350, mx - 6, 1450, paint(CREAM, .9 * a, stroke=9))


def cabin(x, y, s, window=0.0):
    with at(x, y, s) as c:
        c.drawOval(skia.Rect.MakeLTRB(-400, -16, 400, 34), paint((0, 0, 0), .45, blur=14))
        shape(poly([(-300, 0), (-300, -300), (300, -300), (300, 0)]), fade_paint((-300, 0), (300, 0), [(52, 42, 44), (24, 21, 28)]), 4)
        for k in range(1, 7):
            c.drawLine(-298, -43 * k, 298, -43 * k, paint(CREAM, .16, stroke=2.5))
        shape(poly([(150, -420), (150, -560), (214, -560), (214, -400)]), (36, 31, 37), 3.5)
        shape(poly([(-370, -280), (0, -540), (370, -280), (330, -262), (0, -490), (-330, -262)]), (196, 212, 232), 4)
        shape(poly([(-300, -290), (0, -494), (300, -290)]), (34, 29, 35), 3)
        shape(poly([(60, 0), (60, -210), (190, -210), (190, 0)]), (14, 12, 18), 4)
        c.drawCircle(172, -104, 7, paint((176, 124, 52)))
        shape(poly([(-210, -110), (-210, -220), (-70, -220), (-70, -110)]), mix((6, 7, 12), GOLD, window), 4)
        c.drawLine(-140, -220, -140, -110, paint(CREAM, .7, stroke=4))
        c.drawLine(-210, -165, -70, -165, paint(CREAM, .7, stroke=4))


def follow(t, u, x):
    mx = -620 + 900 * x
    camera(-330 + 560 * x, 1100, 1.12, t)
    forest(t, 1, moon=False)
    with layer() as c:
        cabin(610, 1330, 1.25)
        for k in range(26):                                # his footprints
            fx = -900 + 56 * k
            if fx < mx - 20:
                c.drawPath(oval(fx, 1452 + (12 if k % 2 else -8), 17, 7), paint((16, 22, 36), .8))
        man(mx, 1460, 1.05, 1, walk=7.5 * x, lantern=True)
        crow(mx - 255, 760 + 26 * math.sin(4 * t), 1.0, 1, young=True, wings=2.2 * u + .01, head=12, shadow=False, legs=False)
    weather(t, 1)
    front_trunks(t)


def room(lamp=1.0, x0=-1700, x1=1700):
    """Inside the hut: dark planks and one lamp."""
    c = g["c"]
    c.drawRect(skia.Rect.MakeLTRB(x0, -400, x1, 1500), fade_paint((0, 200), (0, 1500), [(20, 16, 20), (50, 38, 36)]))
    for k in range(int((x1 - x0) / 130) + 1):
        c.drawLine(x0 + 130 * k, -400, x0 + 130 * k, 1500, paint((0, 0, 0), .45, stroke=5))
    c.drawRect(skia.Rect.MakeLTRB(x0, 1500, x1, 2600), fade_paint((0, 1500), (0, 2000), [(44, 33, 31), (13, 11, 15)]))
    c.drawLine(x0, 1500, x1, 1500, paint(CREAM, .35, stroke=3))
    for k in range(6):
        c.drawLine(x0, 1560 + 26 * k * (1 + .5 * k), x1, 1560 + 26 * k * (1 + .5 * k), paint((0, 0, 0), .4, stroke=4))


def cage(x, y, s, door=1.0, sway=0.0, tone=None):
    """Hangs from (x, y)."""
    with at(x, y, s, turn=sway, tone=tone) as c:
        c.drawLine(0, -900, 0, -6, paint((120, 112, 100), .7, stroke=4))
        c.drawCircle(0, 2, 11, paint((190, 150, 84), stroke=5))
        for k in range(-3, 4):                             # the bars at the back and front
            c.drawPath(curve([(0, 14), (k * 24, 44), (k * 30, 110), (k * 30, 232)]), paint((190, 150, 84), stroke=5))
        shape(poly([(-98, 228), (98, 228), (92, 252), (-92, 252)]), (110, 80, 46), 3)
        c.drawLine(-92, 118, 92, 118, paint((190, 150, 84), stroke=5))
        with at(-32, 130) as _:                            # the little door
            w = -74 * door + 58 * (1 - door)
            c.drawRect(skia.Rect.MakeLTRB(0, 0, 62, 92), paint((6, 6, 9), .75 * door))
            shape(poly([(0, 0), (w, 10 * door), (w, 92 + 12 * door), (0, 92)]), paint((0, 0, 0), 0), 5, ink=(240, 196, 110))
            c.drawLine(w * .5, 5, w * .5, 96, paint((240, 196, 110), stroke=4))


CAGES = sorted(((float(px), float(py), float(z)) for px, py, z in zip(np.tile(np.linspace(-900, 900, 9), 4) + rnd(41).uniform(-40, 40, 36), np.repeat((330, 610, 880, 1120), 9) + rnd(42).uniform(-50, 50, 36), rnd(43).uniform(.55, 1, 36))), key=lambda v: v[2])


def cages(t, u, x):
    look = ease(t, C["low1"] - .35, C["low1"] + .6)
    camera(-180 + 260 * x, 900 + 60 * x, 1.55 - .5 * look, t)
    with layer():
        room()
        halo(160, 760, 900, GOLD, .30)
        for px, py, z in CAGES:
            cage(px, py - 130, z * 1.02, 1, 3 * math.sin(1.1 * t + px), tone=.35 + .65 * z)
        crow(-250, 1640, 1.35, 1, young=True, head=-22, tone=.9)
    shade(.35 * (1 - look))


def open_(t, u, x):
    k = ease(t, C["low2"] - .15, C["low2"] + .25)
    camera(0, 880 - 20 * x, 1.35 + .25 * x, t)
    with layer():
        room()
        halo(0, 860, 760, GOLD, .34 + .15 * k)
        for px, py, z in CAGES:
            if abs(px) > 260:
                cage(px, py - 130, z * .9, 1, 3 * math.sin(1.1 * t + px), tone=.40)
        cage(0, 640, 2.0, 1, 5 * math.sin(1.5 * t) + 3 * k * math.sin(14 * t) * math.exp(-3 * max(0, t - C["low2"])))


def drawing(x, y, s, number, hers=False, more=0.0, extra=None, you=False, number_a=1.0, glow=0.0):
    """A sheet of paper on the wall with a pencil drawing and a number."""
    r = rnd(int(abs(x)), int(y))
    with at(x, y, s, turn=float(r.uniform(-4, 4)) * (0 if hers or you else 1)) as c:
        if glow:
            halo(0, 20, 300, GOLD, .5 * glow)
        c.drawRect(skia.Rect.MakeLTRB(-112, -142, 124, 166), paint((0, 0, 0), .5, blur=9))
        shape(poly([(-118, -150), (118, -150), (118, 158), (-118, 158)]), fade_paint((-118, -150), (118, 158), [(222, 208, 178), (176, 158, 128)]), 3)
        c.drawCircle(0, -136, 7, paint(RED))
        if you:                                            # someone holding a phone
            ink = (40, 34, 34)
            c.drawCircle(0, -62, 30, paint(ink, stroke=5))
            c.drawPath(curve([(-62, 48), (-52, -8), (0, -28), (52, -8), (62, 48)]), paint(ink, stroke=5))
            c.drawRoundRect(skia.Rect.MakeLTRB(-19, -12, 19, 48), 6, 6, paint((222, 208, 178)))
            c.drawRoundRect(skia.Rect.MakeLTRB(-19, -12, 19, 48), 6, 6, paint(ink, stroke=5))
        else:
            crow(8, 42, .72, -1 if r.random() > .5 and not hers else 1, young=hers, fur=(70, 62, 60), sheen=(120, 108, 98), shadow=False)
        g["tone"] = 1
        say(number, 0, 142, 78, (140, 30, 28), number_a)
        if extra:
            say(extra, 0, 250, 88, RED, more)


WALL = [(-1500 + 290 * k, 500 + 370 * j, str(int(v))) for (k, j), v in zip([(k, j) for k in range(9) for j in range(3)], rnd(51).integers(300, 9800, 27))]


def wall(t, u, x):
    close = ease(t, C["number"] - .35, C["number"] + .4)
    camera(-900 + 560 * x, 900 + 90 * close, 1.05 + .55 * close, t)
    with layer():
        room()
        halo(-500 + 300 * x, 860, 900, GOLD, .30)
        for px, py, n in WALL:
            drawing(px, py, 1.0, n, number_a=ease(t, C["number"] - .2 + .0004 * (px + 1500), C["number"] + .1 + .0004 * (px + 1500)))


def hers(t, u, x):
    z = ease(t, C["zero"] - .2, C["zero"] + .2)
    s = ease(t, C["soon"] - .03, C["soon"] + .10)
    camera(0, 880 + 40 * z + 30 * s, 1.55 + .30 * ease(x) + .12 * s, t)
    with layer():
        room()
        halo(0, 880, 620, GOLD, .36)
        for px, py, n in ((-340, 760, "4127"), (-330, 1130, "8806"), (-345, 400, "951")):
            drawing(px, py, 1.0, n)
        drawing(0, 820, 1.25, "0", True, s, "SOON", number_a=z)
    shade(.12 + .15 * s)


def door(t, u, x):
    shut = ease(t, C["creak"] - .75, C["creak"] + .04)
    bump = 10 * math.exp(-8 * (t - C["creak"])) * math.sin(50 * t) if t > C["creak"] else 0
    camera(bump, 1050, 1.10 + .10 * x, t)
    with layer() as c:
        room()
        c.drawRect(skia.Rect.MakeLTRB(-190, 640, 190, 1500), paint((90, 122, 150)))          # the night outside
        c.drawRect(skia.Rect.MakeLTRB(-190, 1330, 190, 1500), paint((176, 194, 216)))
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-190, 640, 190, 1500 + 60 * (1 - shut)))
        man(6, 1500, 1.22, -1, glint=1, dark=1)
        c.restore()
        w = 380 * shut
        light_ = 1 - shut
        c.drawPath(poly([(-190 + w, 1500), (190, 1500), (190 + 260, 2300), (-190 - 260 + w * 1.7, 2300)]), paint((150, 176, 205), .25 * light_))
        shape(poly([(-190, 640), (-190 + w, 640 + 40 * light_), (-190 + w, 1500 + 60 * light_), (-190, 1500)]), fade_paint((-190, 0), (190, 0), [(62, 46, 40), (34, 27, 29)]), 4)
        for px, py, z in CAGES:
            if abs(px) > 330:
                cage(px, py - 130, z * .95, 1, 3 * math.sin(1.1 * t + px) + .5 * bump, tone=.38)
        crow(0, 1760, 1.75, -1, young=True, head=-20, tone=.55 + .45 * light_)
        if shut > .9:                                      # the last thing we see
            spectacles(0, 838, 17, ease(t, C["creak"] + .25, C["creak"] + .6))
    shade(.45 * ease(t, C["creak"], C["creak"] + .25) * .6)
    next_part(t, "PART 3")


# ---------- part 3 ----------
def hide(t, u, x):
    near = ease(t, SHOTS["hide"][0] + .4, C["low1"])
    camera(0, 1180, 1.25 + .25 * x, t, 1.5)
    with layer():
        room()
        for px, py, z in CAGES:
            cage(px, py - 130, z * .95, 1, 3 * math.sin(1.1 * t + px), tone=.28)
        man(-330 + 230 * near, 1560 + 90 * near, 1.15 + .35 * near, 1, walk=3.2 * near, dark=.92)
        shade(.30)
        crow(240, 1690, 1.55, -1, young=True, head=-22 + 1.5 * math.sin(30 * t), tone=.85)


def past(t, u, x):
    go = ease(t, SHOTS["past"][0], SHOTS["past"][1] + .3)
    camera(90, 1180, 1.25, t)
    with layer():
        room()
        for px, py, z in CAGES:
            cage(px, py - 130, z * .95, 1, 3 * math.sin(1.1 * t + px), tone=.34)
        crow(240, 1620, 1.45, -1 if go < .52 else 1, young=True, head=-18, tone=.9)
        man(-190 + 1000 * go, 1690, 1.5, 1, walk=4.6 * go, dark=.75)
    shade(.14)


def seated(x, y, s, glow, tap=0.0, smile=0.0, shown=1.0):
    """The man on a stool, bent over his own little box."""
    with at(x, y, s) as c:
        c.drawOval(skia.Rect.MakeLTRB(-150, -12, 330, 20), paint((0, 0, 0), .5, blur=12))
        for lx in (-62, 42):
            limb([(lx * .7, -170), (lx, -4)], 15, (66, 48, 40), 3)
        shape(poly([(-78, -186), (62, -186), (62, -164), (-78, -164)]), (88, 64, 50), 3)
        limb([(20, -196), (122, -190), (128, -14), (160, -8)], 34, (18, 18, 26), 3)
        with ghost(shown):                                 # the table, and what stands on it
            shape(poly([(176, 0), (176, -214), (360, -214), (360, 0)]), (54, 40, 36), 3.5)
            box(268, -214, .62, glow, shake=tap)
        shape(curve([(-60, -178), (-80, -300), (-44, -410), (26, -446), (70, -400), (62, -290), (54, -180)], True), fade_paint((-70, -440), (70, -180), [(30, 30, 42), (54, 54, 72)]), 3.5)
        limb([(20, -380), (96, -302), (206 + 22 * tap, -306)], 25, (26, 26, 37), 3)
        with at(62, -446, turn=14):
            skin = mix((58, 50, 52), (255, 206, 150), .25 + .6 * min(1, glow))
            shape(curve([(-28, 20), (-34, -34), (-2, -60), (28, -48), (34, -22), (47, -8), (33, 2), (30, 24), (4, 36)], True), skin, 3)
            if smile:
                c.drawPath(curve([(14, 13), (24, 17 + 2 * smile), (33, 11 - 4 * smile)]), paint((60, 24, 24), smile, stroke=4))
            shape(curve([(-92, -44), (-30, -62), (36, -64), (96, -42), (36, -30), (-34, -30)], True), (20, 20, 29), 3.5)
            shape(curve([(-46, -50), (-42, -118), (0, -132), (42, -118), (48, -52), (0, -44)], True), (26, 26, 36), 3.5)
            spectacles(14, -18, 12, .45 + .55 * min(1, glow))


def sit(t, u, x):
    k = cue("big1", .1, .25)(t)
    camera(70 + 30 * x, 1180 + 60 * k, 1.20 + .45 * k + .12 * x, t)
    with layer():
        room()
        for px, py, z in CAGES:
            if py < 1000:
                cage(px, py - 130, z * .95, 1, 3 * math.sin(1.1 * t + px), tone=.30)
        halo(330, 1320, 700, GOLD, .30 * k)
        seated(-60, 1600, 1.30, .9 * k, shown=k)
    shade(.42 * (1 - k))


def tap(t, u, x):
    k = tap_at(t, C["peck1"], C["peck2"], C["lit"] - .05)
    lit = ease(t, C["lit"] - .02, C["lit"] + .12)
    crows_ = ease(t, C["low2"] - .35, C["low2"])
    camera(135, 1130, 1.66 + .18 * x, t)
    with layer() as c:
        room()
        halo(330, 1320, 800, GOLD, .16 + .40 * lit)
        seated(-60, 1600, 1.30, .22 + 1.0 * lit, tap=k, smile=ease(t, C["lit"] + .25, C["lit"] + .7))
        if lit:
            for j in range(12):
                q = ((t - C["lit"]) * .9 + j / 12) % 1
                a = 2 * math.pi * j / 12 + j
                c.drawCircle(290 + 170 * q * math.cos(a), 1180 - 130 * q + 90 * q * math.sin(a), 6 * (1 - q), paint((255, 224, 140), 1 - q))
    if crows_:                                             # the same movement, the same rhythm
        with ghost(crows_):
            c = g["c"]
            c.save()
            c.clipRect(skia.Rect.MakeLTRB(0, 1180, W, H))
            keep = g["cam"]
            camera(0, 1180, 1.05)
            c.translate(0, 500)
            forest(t, 1)
            with layer():
                box(0, 1250, .9, .6)
                for j, px in enumerate((-430, -270, -150, 190, 320, 460)):
                    crow(px, 1290 + 30 * (j % 2), 1.0, 1 if px < 0 else -1, peck=tap_at((t + .1 * j) % .62, .31), head=8)
            g["cam"] = keep
            c.restore()
            c.drawLine(0, 1180, W, 1180, paint(GOLD, stroke=7))


def window(t, u, x):
    who = ease(t, C["big2"] - .06, C["big2"] + .12)
    camera(0, 1010, 1.10 + .34 * ease(x) + .12 * who, t)
    with layer() as c:
        room()
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-270, 560, 270, 1130))
        c.drawRect(skia.Rect.MakeLTRB(-270, 560, 270, 1130), fade_paint((0, 560), (0, 1130), [(12, 20, 34), (54, 76, 98)]))
        for k in range(8):
            c.drawRect(skia.Rect.MakeLTRB(-280 + 78 * k, 540, -252 + 78 * k + 9 * (k % 3), 1040), paint((18, 27, 40)))
        c.drawRect(skia.Rect.MakeLTRB(-270, 1036, 270, 1130), paint((120, 140, 166)))
        for k in range(30):
            q = FLAKES[k]
            c.drawCircle(-270 + 540 * q[0], 560 + 570 * ((q[1] + t * .12) % 1), 2 + 3 * q[2], paint((232, 240, 250), .6))
        if who:
            with ghost(who):
                man(70, 1230, .95, -1, glint=1, book=True, write=t, dark=.80)
        a = max(tap_at(t, C["ping1"] + .05), tap_at(t, C["ping1"] + .75)) * (1 - who)
        if a:
            star(52, 718, 52, a)
        c.restore()
        for w, col in ((30, (70, 52, 44)), (4, CREAM)):
            c.drawRect(skia.Rect.MakeLTRB(-270, 560, 270, 1130), paint(col, .9, stroke=w))
        c.drawLine(0, 560, 0, 1130, paint((70, 52, 44), stroke=15))
        c.drawLine(-270, 845, 270, 845, paint((70, 52, 44), stroke=15))
        halo(150, 1480, 420, GOLD, .34)
        beat = (t * 1.6) % 1
        seated(-130, 1690, 1.05, .55, tap=tap_at(beat, .5), smile=1)                         # he has no idea
        crow(-292, 1735, 1.0, 1, young=True, head=-26, tone=.8)


def name(t, u, x):
    camera(0, 1130, 1.02 + .10 * x, t)
    forest(t, 1)
    with layer():
        for px, py, k in CROWD:
            if py < 1420:
                crow(px, py, .55 + .75 * (py - 1200) / 520, 1 if px < 0 else -1, peck=tap_at((t + 3 * k) % .7, .35))
        box(0, 1420, 1.1, .7)
        for px, py, k in CROWD:
            if py >= 1420:
                crow(px, py, .55 + .75 * (py - 1200) / 520, 1 if px < 0 else -1, peck=tap_at((t + 3 * k) % .7, .35))
    weather(t, 1)
    k = cue("low3", .1, .4)(t)
    shade(.30 + .36 * k * (1 - .4 * ease(x, .5, .7)))
    words("VARIABLE", 620, 190, CREAM, k, 6)
    words("REINFORCEMENT", 790, 150, GOLD, ease(t, C["low3"] + .25, C["low3"] + .65), 4)


def real(t, u, x):
    a, b = C["slot"] - .55, C["swipe"] - 1.9
    c = g["c"]
    c.drawRect(skia.Rect.MakeWH(W, H), fade_paint((0, 0), (0, H), [(10, 13, 23), (26, 30, 46), (8, 9, 15)]))
    halo(540, 900, 820, GOLD if t < b else CYAN, .22)
    c.drawLine(0, 1390, W, 1390, paint(CREAM, .4, stroke=3))
    with at(540 + 4 * math.sin(t), 960, 1.0 + .03 * math.sin(.8 * t)):
        c.translate(-540, -960)
        if t < a:                                          # a pigeon in a laboratory
            k = tap_at((t - C["peck3"]) % .62, .05, .62)
            box(640, 1390, 1.6, .4 + .5 * k, shake=k)
            crow(345, 1390, 1.75, 1, peck=.45 * k, head=-16 * k, fur=(98, 104, 122), sheen=(190, 198, 214))
        elif t < b:
            shape(curve([(300, 1390), (296, 840), (340, 700), (540, 650), (740, 700), (784, 840), (780, 1390)], True), fade_paint((300, 0), (780, 0), [(150, 40, 42), (74, 20, 28)]), 5)
            c.drawRoundRect(skia.Rect.MakeLTRB(350, 850, 730, 1060), 18, 18, paint((240, 230, 206)))
            for k in range(3):                             # the wheels stop one after the other
                stop = C["slot"] + .35 + .28 * k
                spin = 0 if t > stop else (t * 9 + k) % 1
                mx = 414 + 126 * k
                c.save()
                c.clipRect(skia.Rect.MakeLTRB(mx - 56, 856, mx + 56, 1054))
                for j in (-1, 0, 1):
                    say("7" if k < 2 or spin else "6", mx, 1018 + 190 * (j + spin), 150, (170, 32, 32))
                c.restore()
                if k:
                    c.drawLine(mx - 63, 850, mx - 63, 1060, paint((60, 40, 40), stroke=5))
            shape(poly([(430, 1190), (650, 1190), (670, 1250), (410, 1250)]), (30, 16, 20), 4)
            pull = ease(t, C["slot"] - .1, C["slot"] + .1) * (1 - ease(t, C["slot"] + .2, C["slot"] + .6))
            limb([(772, 1010), (856, 1000), (870, 830 + 210 * pull)], 21, (150, 150, 160), 4)
            c.drawCircle(870, 820 + 210 * pull, 36, paint(RED))
            say("SO CLOSE", 540, 790, 64, GOLD, ease(t, C["slot"] + 1.0, C["slot"] + 1.2))
        else:                                              # a phone, and a thumb that never stops
            with at(540, 960, 1.12):
                shape(skia.Path.RRect(skia.Rect.MakeLTRB(-205, -420, 205, 420), 46, 46), (12, 13, 20), 5)
                c.save()
                c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(-184, -398, 184, 398), 32, 32), True)
                beat = (t - b) / .62
                scroll = math.floor(beat) + ease(beat % 1, .15, .55)
                for j in range(-1, 3):
                    n = math.floor(scroll) + j
                    y = (n - scroll) * 800
                    tint = ((58, 84, 116), (104, 58, 78), (46, 92, 84), (108, 82, 48))[n % 4]
                    c.drawRect(skia.Rect.MakeLTRB(-184, y - 398, 184, y + 396), fade_paint((0, y - 398), (0, y + 396), [tint, mix(tint, (0, 0, 0), .6)]))
                    c.drawPath(poly([(-38, y - 52), (-38, y + 52), (52, y)]), paint((255, 255, 255), .75))
                    for q in range(3):
                        c.drawCircle(146, y + 110 + 78 * q, 19, paint((255, 255, 255), .6))
                c.restore()
                push = 190 * ease(beat % 1, .12, .5) * (1 - ease(beat % 1, .7, .98))
                tipx, tipy = 66, 250 - push                # a thumb: wide at the hand, a nail at the tip
                shape(curve([(tipx - 44, tipy - 20), (tipx - 14, tipy - 56), (tipx + 34, tipy - 44), (tipx + 84, tipy + 50), (250, 420 - push * .5), (420, 600), (470, 1000), (230, 1000), (190, 700), (110, 470 - push * .5), (tipx - 20, tipy + 60)], True),
                      fade_paint((60, 200), (420, 800), [(222, 172, 140), (150, 104, 84)]), 4)
                with at(tipx + 2, tipy - 20, turn=-28):
                    shape(oval(0, 0, 21, 27), (244, 208, 186), 2.5)


def you(t, u, x):
    k = cue("big3", .03, .12)(t)
    go = ease(x, 0, .55)
    camera(-760 * (1 - go), 880 + 46 * ease(x, .5, 1), 1.18 + .55 * ease(x, .35, .9) + .10 * k, t)
    with layer():
        room()
        halo(0, 860, 640, GOLD, .34)
        for px, py, n in WALL:
            if px < -150:
                drawing(px, py, 1.0, n)
        for py, n in ((480, "3390"), (1190, "7214")):
            drawing(-10, py - 20, 1.0, n)
        drawing(0, 840, 1.28, "3" if k > .5 else "2", you=True, glow=k)
        for py, n in ((500, "1845"), (870, "9127"), (1240, "664")):
            drawing(330, py, 1.0, n)
    end = C["big3"] + .75
    shade(.75 * ease(t, end, end + .25))
    if t > end + .1:                                       # he is still there, and looking at us
        a = ease(t, end + .1, end + .3)
        spectacles(540, 850, 52, a)


render_all({"arrive": arrive, "peck": peck, "random": random_, "crowd": crowd_, "nest": nest, "young": young, "blink": blink_, "closer": closer,
            "lens": lens, "follow": follow, "cages": cages, "open": open_, "wall": wall, "hers": hers, "door": door,
            "hide": hide, "past": past, "sit": sit, "tap": tap, "window": window, "name": name, "real": real, "you": you}, label)
