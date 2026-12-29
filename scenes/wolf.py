"""The Wolf Nobody Saw: a drawn fable in three parts. The story file decides which shots are used.

venv\\Scripts\\python.exe scenes\\wolf.py --timing build\\wolf_1\\timing.json --out DIR [--frames 0,100] [--width 360]
Watch the fence: from the first shot on, all its spikes point inwards. Only part 3 says so.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from flat import *  # noqa: E402,F403

R = rnd(11)
FLOCK = sorted(((float(x), float(y), 1 if x < 0 else -1, float(k)) for x, y, k in zip(R.uniform(-560, 560, 34), 1190 + 520 * R.uniform(0, 1, 34) ** 1.2, R.uniform(0, 1, 34))), key=lambda s: s[1])
PEN = 640                                                 # half the width of the pen


def blink(t, k):
    return 1.0 if (t * .31 + k * 7) % 1 < .035 else 0.0


def pen(t, high=1.0, right=True, left=True, back=True):
    if back:
        back_fence(-PEN, PEN, HORIZON + 26, 150 * high)
    if left:
        side_fence(-PEN, 1, 330 * high)
    if right:
        side_fence(PEN, -1, 330 * high)


def flock(t, skip=lambda x, y: False, **how):
    for i, (x, y, face, k) in enumerate(FLOCK):
        if not skip(x, y):
            v = {a: (b(i, x, y, k) if callable(b) else b) for a, b in how.items()}
            v = {"face": face, "blink": blink(t, k), "head": 4 * math.sin(.8 * t + 9 * k), "wool": mix((150, 150, 156), (206, 200, 188), k)} | v
            sheep(x, y, **v)


def rings(x, y, t, since, depth=.36):
    """A howl, drawn as rings that travel through the night."""
    with layer(depth) as c:
        for k in range(5):
            age = t - since - .28 * k
            if 0 < age < 2.2:
                c.drawCircle(x, y, 60 + 620 * age, paint(CREAM, .34 * (1 - age / 2.2), stroke=5))


def smoke_wolf(t, a, y=690, s=2.35, dx=0):
    """The wolf as everyone imagines it: the dog's own outline, huge and made of darkness."""
    if a <= 0:
        return
    with layer(.45), ghost(a):
        for k in range(9):
            halo(dx - 420 + 105 * k, y + 330 + 40 * math.sin(k + t), 330, (3, 4, 8), .8)
        dog(dx - 90 + 10 * math.sin(.6 * t), y + 520, s, 1, sit=False, head=8 + 3 * math.sin(.9 * t), jaw=.5, eye=0, fur=(3, 4, 8), edge=0, shadow=False)
        ex, ey = dx - 90 + 10 * math.sin(.6 * t) + s * 148, y + 520 - s * 248
        halo(ex, ey, 130, RED, .8)
        g["c"].drawPath(oval(ex, ey, 17, 10), paint((255, 92, 60)))


# ---------- part 1 ----------
def night(t, u, x):
    camera(-30 + 60 * x, 1000 + 60 * x, 1.04 + .16 * x, t)
    sky(t)
    land(t)
    rings(-520, 900, t, C["howl1"])
    eyes = ease(t, C["seen"] - .5, C["seen"]) * (1 - ease(t, C["seen"] + .55, C["seen"] + .9))      # are those eyes? No, they go out like fireflies
    with layer(.55) as c:
        for ex in (-236, -196):
            halo(ex, 985, 52, AMBER, .8 * eyes)
            c.drawCircle(ex, 985, 7, paint(AMBER, eyes))
    with layer():
        pen(t)
        up = ease(t, C["howl1"], C["howl1"] + .35)
        flock(t, face=lambda i, x, y, k: -1 if up > .3 * k else (1 if x < 0 else -1), head=lambda i, x, y, k: -13 * up + 3 * math.sin(7 * t + 9 * k) * up, wide=up)
    mist(t)
    front_grass(t)


def dog_promise(t, u, x):
    camera(20, 1010 - 40 * x, 1.12 + .20 * x, t)
    sky(t, moon=(40, 560), size=120)
    land(t)
    with layer():
        pen(t)
        flock(t, skip=lambda x, y: abs(x) < 250 and y < 1500, face=lambda i, x, y, k: 1 if x < 0 else -1, head=-14, look=(.6, -.8))
        kennel(0, 1420, 1.0)
        dog(10, 1090, 1.0, 1, head=6 - 14 * ease(t, C["inside"], C["inside"] + .4), blink=blink(t + 1, .3), tail=.5 + .5 * math.sin(3 * t), shadow=False)
        for bx in (-330, 320):
            sheep(bx, 1690, face=1 if bx < 0 else -1, head=-18, look=(.7, -1), wool=(168, 164, 162))
    mist(t, .08)
    front_grass(t)


def gone(t, u, x):
    g["dawn"] = .85 - .75 * ease(t, C["dogsaid"] - .4, C["dogsaid"] + .2)
    camera(-40 + 80 * x, 1130, 1.18 + .06 * x, t)
    sky(t, moon=(300, 420))
    land(t)
    smoke_wolf(t, ease(t, C["dogsaid"] - .1, C["dogsaid"] + .7))
    with layer() as c:
        pen(t)
        for k in range(5):
            sx, y = -400 + 200 * k, 1350 + 24 * (k % 2)
            lost = {3: C["gone1"], 1: C["gone1"] + .55, 4: C["gone1"] + 1.1}.get(k)
            a = 1 if lost is None else 1 - ease(t, lost, lost + .22)
            if a < 1:                                      # only an outline is left
                with at(sx, y, scale_at(y)):
                    p = paint(CREAM, .8 * (1 - a), stroke=5)
                    p.setPathEffect(skia.DashPathEffect.Make([16, 15], 10 * t))
                    c.drawPath(WOOL, p)
            if a > 0:
                with ghost(a):
                    sheep(sx, y, face=1 if k < 3 else -1, head=5 * math.sin(2 * t + k), wide=.6, blink=blink(t, k / 5), look=(.5, 0))
        dog(390 - 30 * x, 1770, 1.12, -1, head=4, blink=blink(t, .77))
    front_grass(t)


def fence(t, u, x):
    steps = [C["higher1"], C["higher2"], C["higher2"] + .55]
    high = 1 + sum(.75 * ease(t, a, a + .16) for a in steps)
    shake = sum(9 * math.exp(-9 * (t - a)) * math.sin(60 * t) for a in steps if t > a)
    camera(shake, 1010 - 130 * x, 1.12 - .06 * x, t)
    sky(t, moon=(-180, 330))
    land(t)
    with layer():
        pen(t, high)
        bow = ease(t, C["thanked"] - .2, C["thanked"] + .35)
        flock(t, skip=lambda x, y: x > 120 and y > 1480, face=1, head=lambda i, x, y, k: -16 + 44 * bow, kneel=bow, look=(.5, -.6), blink=lambda i, x, y, k: bow)
        dog(330, 1700, None, -1, head=-6, tail=1)
    shade(.16 * (high - 1) / 2.25)                         # the higher the fence, the darker the inside
    front_grass(t)


def lamb(t, u, x):
    look = ease(t, C["high"] - .3, C["high"] + .3)
    camera(-20 + 40 * look, 1330 - 370 * look * (1 - .55 * ease(t, C["getin"] - .3, C["getin"] + .3)), 1.75 - .25 * look, t)
    sky(t, moon=(210, 330))
    land(t)
    with layer():
        pen(t, 3.0)
        for sx, y, face, k in ((-300, 1390, 1, .2), (250, 1370, 1, .5), (-130, 1330, 1, .9), (100, 1320, 1, .4)):
            sheep(sx, y, face=face, head=30, blink=1, wool=mix((120, 122, 132), (150, 148, 150), k), tone=.72)
        sheep(-20, 1530, 1.35, 1, lamb=True, head=-8 - 20 * look, look=(.5, -1 * look), wide=.7, blink=blink(t, .55), shine=1.6)
    front_grass(t, .9)


TRACK = [(-60 + 74 * k, 1400 + 16 * math.sin(k * .9) + (12 if k % 2 else -12)) for k in range(-1, 10)]


def tracks(t, u, x):
    g["dawn"] = .80
    go = ease(t, C["nothing"] + .55, C["one"] - .1)
    camera(870 - 710 * go, 1290, 1.42, t)
    sky(t, moon=None)
    land(t)
    with layer():
        back_fence(-PEN, PEN, HORIZON + 26, 330)
        for k, (px, py) in enumerate(TRACK[:9]):           # they begin in the middle of the pen
            paw(px, py, .95, 90, ease(t, C["one"] - .15 + .13 * k, C["one"] + .05 + .13 * k))
        sheep(490 - 500 * go, 1500, 1.25, 1 if go < .02 else -1, walk=7 * go, lamb=True, head=16, look=(.6, .7), wide=.6)
        side_fence(PEN, -1, 760)
    front_grass(t, .85)


def whose(t, u, x):
    camera(90 - 30 * x, 1165 - 30 * x, 1.45 + .20 * x, t)
    sky(t, moon=(-160, 420))
    land(t)
    with layer():
        pen(t, 3.0, right=False)
        shade(.34)
        a = ease(t, C["whose"] - .1, C["whose"] + .5)
        dog(20, 1370, 1.75, 1, head=4 + 8 * a, eye=1.7 * a, tone=.16 + .20 * a)
        for k, (px, py) in enumerate(TRACK[:9]):
            paw(px - 260, py + 170, 1.15, 90)
        sheep(180, 1640, 1.45, -1, lamb=True, head=20 - 26 * a, look=(.4, .7 - 1.2 * a), wide=.3 + .7 * a)
    halo(540, 1000, 900, (0, 0, 0), .25)
    front_grass(t)
    part(t, "PART 2")


def part(t, text):
    k = ease(t, C["watch"] - .05, C["watch"] + .18)
    if k > 0:
        shade(.30 * k)
        with at(540, 380, 1.5 - .5 * k):
            g["c"].translate(-540, -380)
            words(text, 440, 180, GOLD, k, 4)


# ---------- part 2 ----------
def recap(t, u, x):
    g["dawn"] = .55
    camera(60 + 90 * x, 1420, 1.85 - .15 * x, t)
    sky(t, moon=None)
    land(t)
    with layer():
        pen(t, 3.0)
        for k, (px, py) in enumerate(TRACK[:9]):
            paw(px, py + 60, 1.1, 90, ease(t, .1 + .16 * k, .3 + .16 * k))
        sheep(-110 + 30 * x, 1560, 1.35, 1, lamb=True, walk=2 * x, head=20, look=(.6, .8), wide=.7, shine=1.4)
    front_grass(t, .8)


def trail(t, u, x):
    k = .15 * x + .85 * ease(x, 0, .92)
    lx = -1500 + 2150 * k
    camera(lx + 90, 1330, 1.40, t)
    sky(t, moon=(120, 420))
    land(t)
    with layer() as c:
        back_fence(-2400, 1300, HORIZON + 26, 420)
        shape(oval(-1010, 1330, 300, 62), fade_paint((0, 1270), (0, 1390), [(72, 116, 150), (20, 38, 60)]), 3)         # the water
        for j in range(4):
            c.drawLine(-1130 + 70 * j, 1318 + 14 * j, -1040 + 70 * j, 1318 + 14 * j, paint((210, 230, 240), .5, stroke=3))
        for sx, y in ((-420, 1300), (-240, 1390), (-60, 1290), (90, 1370)):
            sheep(sx, y, face=1 if y > 1350 else -1, sleep=True, wool=(150, 150, 158))
        kennel(760, 1400, 1.25)
        for j in range(32):
            px = -1560 + 72 * j
            if px < 640:
                paw(px, 1530 + (12 if j % 2 else -12), 1.0, 90)
        sheep(lx, 1500, 1.3, 1, lamb=True, walk=24 * k, head=12, look=(.7, .5), wide=.4, shine=1.4)
    mist(t, .10, 1330)
    front_grass(t)


BELLS = [(float(px), float(py), float(q)) for px, py, q in zip(*(lambda n, r: ((1 - (np.arange(n) / n) ** .8) * r.uniform(-1, 1, n) * 250, -165 * (np.arange(n) / n) ** .8, r.uniform(-70, 70, n)))(75, rnd(4)))]


def pile(t, u, x):
    see = ease(t, C["bells"] - .35, C["bells"] + .35)
    camera(-90 + 120 * see, 1370 - 20 * see, 1.35 + .45 * ease(x), t)
    sky(t, moon=(-240, 400))
    land(t)
    with layer():
        back_fence(-1500, 1500, HORIZON + 26, 420)
        kennel(330, 1330, 1.35)
        halo(90, 1450, 560, GOLD, .34 * see)
        with at(90, 1520, 1.15):
            for px, py, q in BELLS:
                bell(px, py - 22, 1.25, q + 2 * math.sin(3 * t + px), 1 + .5 * see * (math.sin(5 * t + px) > .8))
        sheep(-300 + 60 * ease(x, 0, .3), 1570, 1.45, 1, lamb=True, walk=3 * ease(x, 0, .3), head=6, look=(.8, .2), wide=see, shine=1.5)
    front_grass(t)


def hide(t, u, x):
    camera(0, 1390, 1.75 + .15 * x, t)
    sky(t, moon=(-150, 460))
    land(t)
    with layer() as c:
        back_fence(-1500, 1500, HORIZON + 26, 420)
        shade(.30)
        sheep(20, 1555, 1.5, 1, lamb=True, head=-4, look=(1 * math.sin(1.6 * t), -.1), wide=.8, blink=blink(t, .2), bells=True)
        bush = oval(0, 2040, 1000, 430)                     # a bush in front
        for k in range(15):
            bush = skia.Op(bush, oval(-390 + 56 * k, 1610 + 26 * math.sin(2.3 * k), 52, 46), skia.kUnion_PathOp)
        shape(bush, fade_paint((0, 1560), (0, 1800), [(24, 44, 44), (7, 12, 15)]), 3, ink_a=.55)
        for k in range(26):
            q = rnd(k, 9).uniform(0, 1, 3)
            c.drawPath(curve([(-330 + 720 * q[0], 1640 - 90 * q[1]), (-318 + 720 * q[0], 1622 - 90 * q[1]), (-300 + 720 * q[0], 1616 - 90 * q[1])]), paint(CREAM, .25, stroke=3))
    front_grass(t)


def howl(t, u, x):
    up = ease(t, C["howl2"] - .1, C["howl2"] + .35)
    show = ease(t, C["dog"] - .25, C["dog"] + .1)
    camera(-20, 960, 1.0 + .22 * x + .10 * show, t, .6)
    sky(t, moon=(0, 640), size=250)
    land(t)
    rings(110, 560, t, C["howl2"] + .1, .5)
    with layer(.9) as c:
        hill = curve([(-900, 1500), (-420, 1230), (-60, 1090), (260, 1130), (620, 1330), (1000, 1500)])
        hill.lineTo(1000, 2600)
        hill.lineTo(-900, 2600)
        hill.close()
        shape(hill, fade_paint((0, 1080), (0, 1700), [(20, 32, 38), (6, 9, 14)]), 3, ink_a=.5)
        for k in range(60):
            q = rnd(k, 2).uniform(0, 1, 3)
            gx, gy = -500 + 1000 * q[0], 1240 + 420 * q[1]
            c.drawPath(curve([(gx, gy), (gx + 3, gy - 12), (gx + 8 + 4 * math.sin(t + gx), gy - 24)]), paint((96, 126, 116), .4, stroke=2.5))
        dog(-40, 1108, 1.35, 1, head=-52 * up + 2 * math.sin(9 * t) * up, jaw=.75 * up, eye=1.3 * show, tone=.32 + .68 * show, shadow=False)
    if u < 1.2:
        smoke = 1 - ease(u, .8, 1.2)
        shade(.25 * smoke)
    mist(t, .10, 1500)


def tell(t, u, x):
    quiet = ease(t, C["quiet"] - .1, C["quiet"] + .4)
    camera(0, 1240, 1.12 + .16 * x, t)
    sky(t, moon=(0, 380))
    land(t)
    with layer():
        pen(t, 3.0)
        shade(.22 * quiet)
        for i, (sx, y, face, k) in enumerate(FLOCK):
            if y > 1500:
                continue
            when = C["turned"] - .25 + 1.15 * k
            if t > when:
                sheep_front(sx, y, glow=ease(t, when, when + .25), tone=1 - .35 * quiet)
            else:
                sheep(sx, y, face=1 if sx < 0 else -1, head=6 * math.sin(3 * t + 9 * k) * (1 - quiet), wool=mix((140, 140, 148), (196, 190, 180), k), tone=1 - .35 * quiet)
        run = ease(u, 0, .7)
        sheep(-560 + 560 * run, 1690, 1.5, 1, lamb=True, walk=5 * run, head=-10 + 5 * math.sin(11 * t) * (1 - quiet), look=(.3, -.9), wide=.5 + .5 * quiet, shine=1.4)
    front_grass(t)


def stare(t, u, x):
    at_her = ease(t, C["her"] - .15, C["her"] + .1)
    camera(0, 1300 + 30 * x, 1.25 + .35 * x + .22 * at_her, t, 1.6)
    sky(t, moon=None)
    land(t)
    with layer():
        pen(t, 3.0, left=False, right=False)
        shade(.35)
        for i, (sx, y, _, k) in enumerate(FLOCK):
            sheep_front(sx * .92, y + 10 + 70 * x, glow=.30 + .85 * at_her, walk=2.2 * x + k, tilt=(k - .5) * 16 * at_her, tone=.72 - .22 * at_her)
    halo(540, 1000, 1100, (0, 0, 0), .20)
    part(t, "PART 3")


# ---------- part 3 ----------
def circle(t, u, x):
    camera(0, 1270 + 40 * x, 1.05 + .30 * x, t, 1.4)
    sky(t, moon=(0, 380))
    land(t)
    with layer():
        pen(t, 3.0)
        shade(.35)
        for i, (sx, y, _, k) in enumerate(FLOCK):
            if y < 1560:
                sheep_front(sx * (1 - .30 * x), y + 90 * x, glow=.75, walk=3.4 * x * 1.6 + k, tone=.65)
        sheep(10 + 4 * math.sin(26 * t), 1770, 1.75, 1, lamb=True, head=-12, look=(-.2, -.9), wide=1, shine=1.4)
    front_grass(t)


def throw(t, u, x):
    out = ease(t, C["threw"] - .1, C["threw"] + .55)
    shut = ease(t, C["gate"] - .05, C["gate"] + .10)
    slam = 14 * math.exp(-8 * (t - C["gate"] - .1)) * math.sin(55 * t) if t > C["gate"] + .1 else 0
    camera(430 + 330 * out + slam, 1290, 1.22, t)
    sky(t, moon=(150, 380))
    land(t)
    with layer() as c:
        back_fence(-PEN, PEN, HORIZON + 26, 420)
        for i, (sx, y, _, k) in enumerate(FLOCK):
            sheep(sx * .62 + 170, y, face=1, head=-4 + 6 * math.sin(8 * t + 9 * k), wide=.4, wool=mix((120, 120, 130), (168, 164, 162), k), tone=.75)
        side_fence(PEN, -1, 640, posts=3, y1=1330)
        side_fence(PEN - 80, -1, 640, posts=2, y0=1660, y1=1860)
        with at(PEN - 30, 1480) as _:                      # the gate swings shut
            w = 250 * (1 - shut) + 34
            shape(poly([(0, 60), (0, -430), (w, -400), (w, 120)]), fade_paint((0, 0), (w, 0), [WOOD, WOOD_DARK]), 4)
            for k in range(1, 5):
                c.drawLine(0, 60 - 98 * k, w, 120 - 104 * k, paint(CREAM, .5, stroke=4))
        spin = -360 * out
        with at(420 + 640 * out, 1500 - 330 * math.sin(math.pi * out) + 60 * out - 70, turn=spin):
            sheep(0, 70, 1.4, 1, lamb=True, wide=1, head=-10, shine=1.4)
    front_grass(t)


def alone(t, u, x):
    calm = ease(t, C["grass"] - .3, C["grass"] + .6)
    g["dawn"] = .28 * calm
    camera(1700, 1180 - 60 * calm, 1.55 - .50 * ease(x), t)
    sky(t, moon=(260, 430), size=80)
    land(t)
    with layer():
        sheep(1690, 1470, 1.25, -1 if math.sin(1.7 * t) > 0 and calm < .5 else 1, lamb=True, head=-6 - 10 * calm + 2 * math.sin(30 * t) * (1 - calm), look=(.6, -.5 * calm), wide=1 - .8 * calm, blink=blink(t, .4), shine=1.4)
        c = g["c"]
        for k in range(22):                                # fireflies: the only eyes out here
            q = rnd(k, 5).uniform(0, 1, 3)
            fx, fy = 1150 + 1100 * q[0] + 30 * math.sin(t + 9 * q[2]), 1050 + 460 * q[1] + 24 * math.sin(1.4 * t + 7 * q[0])
            on = max(0, math.sin(1.8 * t + 20 * q[2])) * calm
            halo(fx, fy, 34, GOLD, .7 * on)
            c.drawCircle(fx, fy, 3.5, paint((255, 232, 170), on))
    mist(t, .10, 1330)
    front_grass(t)


def outside(t, u, x):
    g["dawn"] = .92
    see = ease(t, C["spikes"] - .5, C["pointing"] + .1)
    camera(930 - 290 * see, 1250 - 310 * see, 1.12 + .56 * see, t)
    sky(t, moon=None)
    land(t)
    with layer() as c:
        back_fence(-PEN, PEN, HORIZON + 26, 420)
        for sx, y, k in ((60, 1290, .3), (260, 1400, .8), (420, 1300, .5), (180, 1500, .1)):
            sheep(sx, y, face=1, head=26, blink=1, wool=(170, 160, 152))
        side_fence(PEN, -1, 760)
        glow = ease(t, C["pointing"], C["pointing"] + .3)
        if glow:                                           # which way do they point?
            for k in range(3):
                q = ((t - C["pointing"]) * 1.1 + k / 3) % 1
                c.drawPath(curve([(560 - 170 * q + 30, 742), (560 - 170 * q, 770), (560 - 170 * q + 30, 798)]), paint(GOLD, glow * math.sin(math.pi * q), stroke=11))
        sheep(885, 1450, 1.15, -1, lamb=True, walk=0, head=-24, look=(.6, -.9), wide=.5 + .5 * see, shine=1.3)
    front_grass(t, .8 * (1 - see))


def name(t, u, x):
    camera(0, 1000, 1.05 + .06 * x, t)
    sky(t, moon=(0, 330))
    land(t)
    with layer():
        pen(t, 3.0)
        flock(t, face=lambda i, x, y, k: 1 if x < 0 else -1, head=28, blink=1, tone=.5)
        dog(0, 1420, 1.35, 1, eye=1.3, tone=.6)
    k = ease(t, C["system"] - .1, C["system"] + .3)
    shade(.35 + .33 * k)
    words("SYSTEM", 660, 200, CREAM, k, 6)
    words("JUSTIFICATION", 830, 150, GOLD, ease(t, C["system"] + .3, C["system"] + .7), 4)


CROWD = sorted(((float(px), float(py), float(q)) for px, py, q in zip(rnd(21).uniform(-560, 560, 95), 1330 + 480 * rnd(22).uniform(0, 1, 95), rnd(23).uniform(0, 1, 95))), key=lambda v: v[1])


def people(t, u, x):
    hurt = ease(t, C["hurts"] - .2, C["hurts"] + .4)
    camera(0, 1060 + 40 * x, 1.0 + .20 * x, t)
    sky(t, moon=None)
    with layer(.5) as c:                                   # a city behind
        for k in range(26):
            q = rnd(k, 31).uniform(0, 1, 3)
            bx, bw, bh = -1100 + 88 * k, 70 + 40 * q[0], 240 + 380 * q[1]
            c.drawRect(skia.Rect.MakeLTRB(bx, 1200 - bh, bx + bw, 1300), paint((13, 18, 29)))
            c.drawRect(skia.Rect.MakeLTRB(bx, 1200 - bh, bx + bw, 1300), paint(CREAM, .16, stroke=2))
            for j in range(12):
                if rnd(k, j, 3).random() > .62:
                    wx, wy = bx + 14 + 24 * (j % 3), 1230 - bh + 44 * (j // 3)
                    c.drawRect(skia.Rect.MakeLTRB(wx, wy, wx + 9, wy + 14), paint(GOLD, .35))
    smoke_wolf(t, .9 * ease(u, .2, 1.4) * (1 - .8 * ease(t, C["admit"], C["admit"] + 1.2)), 610, 2.1, -430)      # what he points at
    with layer() as c:
        c.drawRect(skia.Rect.MakeLTRB(-3000, 1170, 3000, 3000), fade_paint((0, 1170), (0, 1900), [(34, 38, 50), (9, 11, 17)]))
        back_fence(-900, 900, 1200, 330)
        shape(poly([(-190, 1280), (-160, 930), (160, 930), (190, 1280)]), fade_paint((0, 930), (0, 1280), [(56, 56, 68), (22, 23, 31)]), 4)       # the platform
        beam(0, 180, 0, 900, 330, (255, 226, 170), .20)
        person(0, 935, 1.05, (30, 30, 40), arm=(120, -262 + 6 * math.sin(3 * t)), face=-1)
        for i, (px, py, q) in enumerate(CROWD):
            if abs(px - 60) < 90 and py > 1600:
                continue
            s = .55 + .75 * (py - 1330) / 480
            up = ease(q, .3, .31) * hurt * (py > 1400)      # one after the other they point at the one who doubts
            side = 1 if px < 60 else -1
            person(px, py, s, mix((52, 50, 62), (104, 84, 72), q), mix((150, 106, 82), (214, 170, 138), (q * 7) % 1), arm=(76, -190) if up else None, face=side, look=0, tone=.62 + .25 * q)
        light = .8 + .2 * math.sin(5 * t)
        halo(60, 1560, 330, GOLD, .42 * light)
        person(60, 1790, 1.35, (150, 62, 50), arm=(66, -150))
        with at(60 + 66 * 1.35, 1790 - 150 * 1.35):        # a small lamp
            shape(poly([(-15, 4), (15, 4), (18, 44), (-18, 44)]), GOLD, 3)
            halo(0, 24, 90, GOLD, .9 * light)
        side_fence(-780, 1, 800)
        side_fence(780, -1, 800)
    shade(.22 * ease(t, C["admit"], C["admit"] + .6))


def question(t, u, x):
    ask = ease(t, C["seenit"] - .3, C["seenit"] + .4)
    camera(0, 1010 + 20 * x, 1.30 - .24 * ease(x), t)
    sky(t, moon=(30, 560), size=190)
    land(t)
    smoke_wolf(t, .85 * (1 - ease(t, C["seenit"] - .5, C["seenit"] + .5)) * ease(u, .2, 1.0), 560)       # the wolf melts away
    with layer():
        pen(t, 3.0)
        flock(t, skip=lambda x, y: abs(x) < 210 and y < 1470, face=lambda i, x, y, k: 1 if x < 0 else -1, head=-12, look=(.6, -.8), tone=.62)
        kennel(0, 1420, 1.0)
        dog(10, 1090, 1.0, 1, head=10 * ask, eye=1 + .9 * ask, tail=.4, shadow=False)
    front_grass(t)


def label(t):
    """Small line at the top that ties the three parts together."""
    a = ease(t, .15, .6)
    words("THE WOLF NOBODY SAW", 175, 40, CREAM, .80 * a, 5)
    n = Path(opt.timing).resolve().parent.name.rsplit("_", 1)[-1]
    words(f"PART {n} OF 3", 226, 32, GOLD, .95 * a, 4)


render_all({"night": night, "dog": dog_promise, "gone": gone, "fence": fence, "lamb": lamb, "tracks": tracks, "whose": whose,
            "recap": recap, "trail": trail, "pile": pile, "hide": hide, "howl": howl, "tell": tell, "stare": stare,
            "circle": circle, "throw": throw, "alone": alone, "outside": outside, "name": name, "people": people, "question": question}, label)
