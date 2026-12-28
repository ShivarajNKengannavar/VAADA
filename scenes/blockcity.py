"""The block city and its people, shared by the "In this city..." stories. Import it after nothing else: it builds everything at once.

Three sets stand far apart: the main street (runs along +X), a steep street (falls towards -Y) and a wooden house.
All characters, cars and buildings are our own designs, built from boxes here.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Quaternion

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

rng = np.random.default_rng(11)
toy = material("toy", (1, 1, 1), .46, 0, tint=True, coat=.15)
glass = material("glass", (.10, .24, .42), .07, .55)
red_glow = glowing("brake", (1, .03, .01), 0)
nail_m = material("nail", (.80, .83, .90), .25, 1.0, glow=(1, .22, .01), strength=0)

RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK = ((.86, .07, .06), (1.0, .30, .03), (1.0, .66, .05), (.22, .66, .14), (.04, .62, .58),
                                                      (.05, .25, .85), (.36, .12, .75), (1.0, .28, .48))
WHITE, DARK, SKIN = (.92, .92, .90), (.02, .022, .035), ((.96, .62, .38), (.55, .28, .13), (.86, .47, .25), (.30, .14, .07))
ROAD, PAVE, GRASS, WOOD = (.20, .205, .24), (.62, .60, .60), (.20, .52, .10), (.80, .42, .16)


# ---------- building with boxes ----------
CORNERS = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
SIDES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


class Boxes:
    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def add(self, at, size, color, top=1.0, turn=None):
        """top < 1 makes the upper side smaller."""
        v = CORNERS.copy()
        v[v[:, 2] > 0, :2] *= top
        v = v * size
        if turn:
            v = v @ np.array(Euler(turn).to_matrix()).T
        n = 8 * len(self.v)
        self.v.append(v + at)
        self.f += [tuple(n + k for k in s) for s in SIDES]
        self.c.append(np.tile(color, (8, 1)))
        return self

    def build(self, name, bevel=0.0, mat=toy):
        ob = mesh(name, np.concatenate(self.v), self.f, mat, smooth=bool(bevel), tint=np.concatenate(self.c) ** 1.5 if mat is toy else None)     # richer colours
        if bevel:
            m = ob.modifiers.new("round", "BEVEL")
            m.width, m.segments, m.limit_method, m.harden_normals = bevel, 3, "NONE", True
        return ob


def empty(name):
    return link(bpy.data.objects.new(name, None))


def child(ob, parent, at=(0, 0, 0)):
    ob.parent, ob.location = parent, at
    return ob


def disc(name, r, depth, color, n=28):
    """A wheel or a coin standing on its edge, its axis along Y."""
    q = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rings = [(r * .55, -depth / 2 - .01), (r * .9, -depth / 2), (r, -depth * .35), (r, depth * .35), (r * .9, depth / 2), (r * .55, depth / 2 + .01)]
    v = np.concatenate([np.stack([a_ * np.cos(q), np.full(n, y), a_ * np.sin(q)], -1) for a_, y in rings])
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(5) for k in range(n)]
    f += [tuple(range(n))[::-1], tuple(range(5 * n, 6 * n))]
    c = np.repeat([color], len(v), 0)
    hub = np.r_[0:n, 5 * n:6 * n]
    c[hub] = (.72, .74, .78)
    c[[0, 1, 2, 5 * n, 5 * n + 1, 5 * n + 2]] = (.25, .26, .30)       # one dark mark, so the turning can be seen
    ob = mesh(name, v, f, toy, tint=c ** 1.5)
    ob.data.set_sharp_from_angle(angle=math.radians(35))
    return ob


# ---------- people ----------
class Person:
    """Faces +X, stands on its feet at the root. Big head, small body."""
    def __init__(self, shirt, trousers, skin, hair, hat=None, tie=None, size=1.0):
        self.root, self.body, self.size = empty("person"), empty("body"), size
        child(self.body, self.root)
        torso = Boxes().add((0, 0, .27), (.34, .56, .56), shirt, .88)
        if tie:
            torso.add((.165, 0, .30), (.05, .10, .40), tie)
        child(torso.build("torso", .05), self.body, (0, 0, .50))
        self.head = child(empty("head"), self.body, (0, 0, 1.06))
        h_ = Boxes().add((0, 0, .31), (.60, .66, .60), skin).add((.31, 0, .24), (.07, .10, .10), tuple(.85 * np.array(skin)))
        child(h_.build("skull", .10), self.head)
        hair_b = Boxes().add((-.05, 0, .57), (.62, .70, .16), hair).add((-.27, 0, .38), (.14, .70, .44), hair)
        if hat:
            hair_b.add((0, 0, .69), (.60, .64, .20), hat, .85).add((.36, 0, .62), (.34, .56, .06), hat)
        child(hair_b.build("hair", .05), self.head)
        eyes = Boxes()
        for s in (-1, 1):
            eyes.add((.302, .15 * s, .36), (.03, .135, .19), WHITE).add((.318, .145 * s, .35), (.03, .075, .115), DARK)
        self.eyes = child(eyes.build("eyes", .013), self.head)
        self.brows = child(Boxes().add((.315, -.15, 0), (.04, .15, .035), hair).add((.315, .15, 0), (.04, .15, .035), hair).build("brows", .012), self.head, (0, 0, .50))
        self.mouth = child(Boxes().add((0, 0, 0), (.03, .17, .17), (.20, .02, .03)).build("mouth", .013), self.head, (.305, 0, .13))
        limb = lambda c, end, w, l_: Boxes().add((0, 0, -l_ * .40), (w, w, l_ * .84), c).add((.035 if end is DARK else 0, 0, -l_ * .90), (w * (1.5 if end is DARK else 1.02), w * 1.05, l_ * .22), end)
        self.arms = [child(limb(shirt, skin, .17, .56).build("arm", .04), self.body, (0, .37 * s, 1.02)) for s in (-1, 1)]
        self.legs = [child(limb(trousers, DARK, .22, .54).build("leg", .04), self.body, (0, .145 * s, .53)) for s in (-1, 1)]
        self.root.scale = (size,) * 3
        self.parts = [o for o in self.root.children_recursive if o.type == "MESH"]

    def show(self, on):
        for o in self.parts:
            o.hide_render = not on

    def pose(self, at, yaw=0.0, back=0.0, roll=0.0, arms=(0, 0), out=(.12, .12), legs=(0, 0), open_=.15, brows=0.0, head=(0, 0)):
        """back: 0 stands, pi/2 lies on the back, -pi/2 on the face. arms and legs swing forward; out lifts the arms sideways."""
        self.root.location = at
        self.root.rotation_mode = "QUATERNION"
        self.root.rotation_quaternion = Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), -back) @ Quaternion((1, 0, 0), roll)
        for k, s in enumerate((-1, 1)):
            self.arms[k].rotation_euler = (s * out[k], -arms[k], 0)
            self.legs[k].rotation_euler = (0, -legs[k], 0)
        self.mouth.scale = (1, .8 + .35 * open_, max(.16, open_))
        self.brows.location = (0, 0, .485 + .05 * brows)
        self.head.rotation_euler = (0, head[0], head[1])


# ---------- cars ----------
class Car:
    """Drives towards +X, the wheels touch z = 0 of the root."""
    def __init__(self, color, taxi=False, van=False):
        self.root = empty("car")
        b_ = Boxes().add((0, 0, .62), (4.0, 1.80, .62), color, .97).add((2.0, 0, .42), (.16, 1.74, .24), (.70, .72, .76)).add((-2.0, 0, .42), (.16, 1.74, .24), (.70, .72, .76))
        for s in (-1, 1):
            b_.add((2.0, .62 * s, .70), (.08, .34, .20), (1.0, .95, .75)).add((0, .92 * s, .74), (3.2, .03, .05), WHITE)
        cab = (-.35, 0, 1.38), (3.0 if van else 2.2, 1.62, .95 if van else .80)
        b_.add((cab[0][0], 0, 1.34 + (.10 if van else 0)), cab[1], color, .82 if not van else .93)
        if taxi:
            b_.add((-.35, 0, 1.86), (.34, .80, .20), YELLOW)
            for k in range(10):
                for s in (-1, 1):
                    b_.add((-1.35 + .30 * k, .925 * s, .58 + .10 * (k % 2)), (.15, .03, .10), DARK)
        child(b_.build("car", .09), self.root)
        w_ = Boxes()
        z, hgt = (1.42, .50) if van else (1.36, .46)
        lx = cab[1][0]
        w_.add((cab[0][0], 0, z), (lx * .74, 1.60, hgt), DARK, .93).add((cab[0][0], 0, z), (lx * 1.0, 1.28, hgt), DARK, .85)
        child(w_.build("glass", .03, glass), self.root)
        self.lamps = child(Boxes().add((-2.03, -.62, .74), (.08, .40, .20), RED).add((-2.03, .62, .74), (.08, .40, .20), RED).build("lamps", .02), self.root)
        self.glow = child(Boxes().add((-2.09, -.62, .74), (.03, .36, .16), RED).add((-2.09, .62, .74), (.03, .36, .16), RED).build("glow", 0, red_glow), self.root)
        self.wheels = [child(disc("wheel", .36, .30, DARK), self.root, (1.25 * a_, .84 * s, .36)) for a_ in (-1, 1) for s in (-1, 1)]
        self.parts = [o for o in self.root.children_recursive if o.type == "MESH"]

    def show(self, on, braking=False):
        for o in self.parts:
            o.hide_render = not on
        self.glow.hide_render = not (on and braking)

    def pose(self, at, yaw=0.0, turn=0.0, pitch=0.0, roll=0.0):
        self.root.location = at
        self.root.rotation_mode = "QUATERNION"
        self.root.rotation_quaternion = Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), pitch) @ Quaternion((1, 0, 0), roll)
        for w in self.wheels:
            w.rotation_euler = (0, turn, 0)


# ---------- the main street ----------
WALLS = ((.98, .47, .36), (.98, .76, .38), (.42, .74, .72), (.95, .90, .80), (.62, .52, .86), (.45, .68, .95), (.98, .60, .66), (.62, .80, .48), (.90, .56, .30))


def house_front(b_, win, x, y, w, depth, h, side, color, rows_from=3.6):
    """A building whose front looks towards the street at y=0 (side is the sign of y)."""
    front = side * y
    b_.add((x, front + side * depth / 2, h / 2), (w, depth, h), color)
    b_.add((x, front + side * depth / 2, h + .15), (w + .3, depth + .3, .5), tuple(.80 * np.array(color)))
    face = front - side * .02
    cols, light_ = max(2, int(w / 1.9)), tuple(np.clip(np.array(color) * 1.25 + .08, 0, .95))
    for r_ in range(int((h - rows_from - .6) / 2.3)):
        for k in range(cols):
            wx, wz = x + (k - (cols - 1) / 2) * w / cols, rows_from + 1.25 + 2.3 * r_
            b_.add((wx, face, wz), (1.22, .16, 1.55), light_)
            win.add((wx, face - side * .06, wz), (.96, .10, 1.28), DARK)
            b_.add((wx, face - side * .14, wz - .82), (1.36, .34, .12), light_)
    win.add((x + w * .12, face - side * .04, 1.45), (w * .58, .12, 1.9), DARK)                       # shop window, door, striped awning
    b_.add((x - w * .34, face, 1.25), (1.15, .18, 2.4), tuple(.45 * np.array(color)))
    n = max(4, int(w / .75))
    stripe = [RED, TEAL, BLUE, ORANGE, PURPLE][int(abs(x) * 7 + (side > 0)) % 5]
    for k in range(n):
        b_.add((x + (k - (n - 1) / 2) * w * .94 / n, face - side * .62, 2.92), (w * .94 / n, 1.35, .10), stripe if k % 2 else WHITE, turn=(side * -.33, 0, 0))


def tree(b_, x, y, z=0.0, s=1.0):
    b_.add((x, y, z + .8 * s), (.32 * s, .32 * s, 1.7 * s), (.36, .17, .07))
    for dx, dy, dz, k in ((0, 0, 2.5, 1.9), (.35, .25, 3.3, 1.35), (-.4, -.2, 3.1, 1.2)):
        b_.add((x + dx * s, y + dy * s, z + dz * s), (k * s, k * s, k * .85 * s), tuple(np.array(GREEN) * (.8 + .25 * k / 1.9)), .85)


city, panes, soft = Boxes(), Boxes(), Boxes()
BUILDINGS = []                                            # which boxes of the city and of its windows belong to one building, and where it stands
X0, X1 = -30, 96
city.add(((X0 + X1) / 2, 0, -.25), (X1 - X0, 9.4, .5), ROAD)
for s in (-1, 1):
    city.add(((X0 + X1) / 2, 6.3 * s, -.17), (X1 - X0, 3.3, .64), PAVE)
    city.add(((X0 + X1) / 2, 4.75 * s, -.16), (X1 - X0, .22, .66), (.75, .74, .74))
    x = X0
    while x < X1:
        w = float(rng.uniform(6.4, 9.2))
        h = float(rng.uniform(9, 17) + 8 * (x > 45) * rng.random())
        first = len(city.v), len(panes.v)
        house_front(city, panes, x + w / 2, 7.9, w - .12, 8, h, s, WALLS[int(rng.integers(len(WALLS)))])
        BUILDINGS.append((first[0], len(city.v), first[1], len(panes.v), x + w / 2, s))
        x += w
    for x in range(X0 + 6, X1 - 4, 13):
        tree(soft, x + (3 if s > 0 else 0), 5.7 * s, .15, float(rng.uniform(.85, 1.1)))
        city.add((x + 6.5, 5.15 * s, 2.3), (.14, .14, 4.4), (.12, .14, .18)).add((x + 6.5, 4.7 * s, 4.5), (.22, 1.1, .16), (.12, .14, .18)).add((x + 6.5, 4.3 * s, 4.40), (.34, .5, .10), (1, .93, .70))
for x in range(X0, X1, 4):
    city.add((x, 0, .006), (2.0, .20, .012), (.95, .80, .25))
CROSS = 21.0
for k in range(8):
    city.add((CROSS, -3.85 + 1.1 * k, .008), (2.6, .62, .016), WHITE)
# the end of the street: a park and a clock tower
city.add((X1 + 12, 0, -.2), (24, 80, .4), GRASS)
city.add((X1 + 14, 0, 13), (8, 8, 26), (.95, .90, .80)).add((X1 + 14, 0, 28), (9.2, 9.2, 5), (.98, .60, .30)).add((X1 + 14, 0, 33.5), (9, 9, 6), TEAL, .05)
city.add((X1 + 9.3, 0, 28), (.2, 3.6, 3.6), WHITE).add((X1 + 9.15, 0, 28.7), (.1, .28, 1.5), DARK).add((X1 + 9.15, .5, 28), (.1, 1.1, .28), DARK)
STREET = [city.build("city"), panes.build("panes", 0, glass), soft.build("trees", .10)]

# ---------- the steep street ----------
HILL, SLOPE, LONG = np.array((0, -400, 0)), math.radians(17), 62.0
down = np.array((0, -math.cos(SLOPE), -math.sin(SLOPE)))
h_, hp, hs = Boxes(), Boxes(), Boxes()


def slope_z(y):
    return max(0.0, y) * math.tan(SLOPE)


mid = -down * LONG / 2 / math.cos(SLOPE)
for dx, wide, lift, col in ((0, 9.0, 0, ROAD), (-6.0, 3.0, .16, PAVE), (6.0, 3.0, .16, PAVE)):
    h_.add((dx, LONG / 2, LONG / 2 * math.tan(SLOPE) - .5 + lift), (wide, LONG / math.cos(SLOPE), 1.0), col, turn=(SLOPE, 0, 0))
for k in range(16):
    y = 2 + 4 * k
    h_.add((0, y, slope_z(y) + .012), (.20, 2.0, .03), (.95, .80, .25), turn=(SLOPE, 0, 0))
h_.add((0, -8, -.25), (60, 16, .5), ROAD)                 # the lowest street, and the wall that stops everything
h_.add((0, -15.6, .6), (60, 1.0, 1.9), (.95, .55, .35))
h_.add((0, -18.0, -.2), (90, 4.0, .4), PAVE).add((0, -45, -.25), (90, 50, .5), GRASS)
for k in range(9):
    hs.add((-12 + 3.1 * k, -20.8 - .5 * (k % 2), .35), (1.3, 1.1, .9), GREEN, .85).add((-12 + 3.1 * k, -20.8 - .5 * (k % 2), .9), (.45, .45, .3), (PINK, YELLOW, WHITE)[k % 3])
for s in (-1, 1):
    y = 3.0
    while y < LONG:
        w = float(rng.uniform(5.6, 7.4))
        base, tall, color = slope_z(y + w / 2), float(rng.uniform(8, 13)), WALLS[int(rng.integers(len(WALLS)))]
        light_ = tuple(np.clip(np.array(color) * 1.25 + .08, 0, .95))
        h_.add((s * 11.5, y + w / 2, base + tall / 2 - 3), (8, w - .1, tall + 6), color).add((s * 11.5, y + w / 2, base + tall + .2), (8.4, w + .1, .5), tuple(.8 * np.array(color)))
        for r_ in range(int(tall / 2.4) - 1):
            for k in range(3):
                wy, wz = y + w * (k + .5) / 3, base + 3.2 + 2.4 * r_
                h_.add((s * 7.48, wy, wz), (.16, 1.25, 1.6), light_)
                hp.add((s * 7.42, wy, wz), (.12, .98, 1.32), DARK)
        for k in range(6):
            h_.add((s * 6.95, y + w * (k + .5) / 6, base + 2.2), (1.2, w / 6, .10), [RED, TEAL, BLUE, ORANGE][int(y) % 4] if k % 2 else WHITE, turn=(0, s * -.3, 0))
        if int(y) % 2:
            tree(hs, s * 5.6, y, slope_z(y) + .1, .8)
        y += w
h_.add((0, LONG + 10, slope_z(LONG) - 1), (60, 22, 2), GRASS)
HILLSET = [h_.build("hill"), hp.build("hillpanes", 0, glass), hs.build("hilltrees", .10)]
for o in HILLSET:
    o.location = HILL

# ---------- the wooden house ----------
YARD = np.array((0, 400, 0))
g_, gs = Boxes(), Boxes()
g_.add((0, 0, -.3), (160, 160, .6), GRASS).add((0, -13.5, -.27), (160, 7, .6), ROAD).add((0, -6.6, -.28), (2.0, 7.2, .6), (.80, .74, .64))
for k in range(-16, 17):
    if abs(k) > 1:
        g_.add((k * 1.0, -9.0, .55), (.16, .10, 1.1), WHITE)
for s in (-1, 1):
    g_.add((s * 9, -9.0, .75), (15, .07, .13), WHITE).add((s * 9, -9.0, .35), (15, .07, .13), WHITE)
for x, y, k in ((-9, 7, 1.7), (9.5, 9, 2.0), (-14, 15, 2.3), (15, 18, 2.2), (4, 22, 2.4), (-5, 20, 2.1), (22, 12, 2.2), (-22, 10, 2.1), (-8.5, -5, 1.0), (8.6, -4.5, .9)):
    tree(gs, x, y, 0, k)
for x, y, h, c in ((-17, 34, 10, 0), (-5, 40, 14, 3), (8, 38, 11, 5), (20, 36, 15, 1), (31, 34, 9, 6), (-30, 36, 12, 4)):
    g_.add((x, y, h / 2), (10, 8, h), WALLS[c])
    for r_ in range(int(h / 2.6)):
        for k in range(4):
            g_.add((x - 3.6 + 2.4 * k, y - 4.05, 1.9 + 2.6 * r_), (1.2, .1, 1.5), (.12, .26, .42))
YARDSET = [g_.build("yard"), gs.build("yardtrees", .12)]
for o in YARDSET:
    o.location = YARD

planks, nails = [], []                                    # each plank: object, home, outward direction, its nails
HW, HD, HH = 3.4, 2.6, 3.0
PAINT = ((.98, .78, .36), (1.0, .72, .28), (.96, .82, .45))


def plank(at, size, color, out, delay, nail_at=()):
    ob = Boxes().add((0, 0, 0), size, color).build("plank", .025)
    ob.rotation_mode = "QUATERNION"
    k = len(planks)
    planks.append((ob, np.array(at, float), np.array(out, float), delay, np.array(size, float), k))
    for n_ in nail_at:
        nails.append((k, np.array(n_, float)))
    return ob


for r_ in range(7):                                       # front and back, left and right
    z = .22 + r_ * HH / 7
    c = PAINT[r_ % 3]
    d_ = .10 + .05 * (6 - r_)
    if r_ < 5:                                            # around the door
        plank((-2.15, -HD, z), (2.5, .13, .41), c, (-.25, -1, 0), d_, ((-1.0, -.075, 0), (1.0, -.075, 0)))
        plank((2.15, -HD, z), (2.5, .13, .41), c, (.25, -1, 0), d_, ((-1.0, -.075, 0), (1.0, -.075, 0)))
    else:
        plank((0, -HD, z), (6.8, .13, .41), c, (0, -1, 0), d_, ((-3.1, -.075, 0), (-1.0, -.075, 0), (1.0, -.075, 0), (3.1, -.075, 0)))
    plank((0, HD, z), (6.8, .13, .41), c, (.1, 1, 0), d_)
    for s in (-1, 1):
        plank((s * HW, 0, z), (.13, 5.1, .41), c, (s, .05, 0), d_ + .04, ((s * .075, -2.3, 0), (s * .075, 0, 0)))
door = plank((0, -HD - .02, 1.10), (1.84, .14, 2.16), RED, (0, -1, 0), .02)
for s in (-1, 1):                                         # windows and roof
    plank((s * 2.15, -HD - .10, 1.45), (1.25, .12, 1.15), WHITE, (s * .3, -1, 0), .05)
    w_ = plank((s * 2.15, -HD - .15, 1.45), (1.02, .10, .92), (.12, .30, .50), (s * .3, -1, 0), .05)
    for k in range(5):
        run = (k + .5) / 5
        ob = plank((s * run * (HW + .5), 0, HH + .22 + 1.75 * (1 - run)), (.86, 6.0, .13), [(.80, .16, .10), (.90, .22, .12)][k % 2], (s, .1 * (k - 2), .3), .0 + .03 * k, ((0, -2.7, .075), (0, 2.7, .075)))
        ob["tilt"] = s * math.atan2(1.75, HW + .5)
for r_ in range(4):                                       # the triangles under the roof
    half = (HW + .5) * (1 - (.21 + .42 * r_ + .16) / 1.75)
    for s in (-1, 1):
        plank((0, s * HD, HH + .02 + .21 + .42 * r_), (2 * half, .13, .41), PAINT[r_ % 3], (0, s, 0), .05, ((-half + .3, -.075, 0), (half - .3, -.075, 0)) if s < 0 and half > .5 else ())
ridge = plank((0, 0, HH + 2.0), (.5, 6.2, .16), (.62, .10, .07), (1.6, -.8, .8), 0)
nail_obs = []
for k, at in nails:
    face = "x" if abs(at[0]) > .07 and abs(at[0]) < .08 else "z" if at[2] > .07 else "y"
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=.075, depth=.05)
    ob = bpy.context.object
    ob.data.materials.append(nail_m)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=.026, depth=.42, location=(0, 0, -.22))
    sh = bpy.context.object
    sh.data.materials.append(nail_m)
    sh.parent = ob
    out = {"x": np.array((np.sign(at[0]), 0, 0)), "y": np.array((0, -1, 0)), "z": np.array((0, 0, 1))}[face]
    nail_obs.append((ob, k, at, out))
sofa = Boxes().add((0, 0, .32), (1.9, .95, .44), PURPLE).add((0, .42, .78), (1.9, .28, .80), PURPLE).add((-.98, 0, .52), (.24, 1.0, .60), PURPLE).add((.98, 0, .52), (.24, 1.0, .60), PURPLE).build("sofa", .08)
lamp = Boxes().add((1.9, .3, .05), (.5, .5, .1), DARK).add((1.9, .3, .9), (.07, .07, 1.7), DARK).add((1.9, .3, 1.8), (.7, .7, .55), YELLOW, .65).build("lamp", .04)
tv = Boxes().add((-1.95, .3, .35), (1.0, .5, .7), WOOD).add((-1.95, .22, 1.05), (1.1, .16, .70), DARK).build("tv", .04)
rug = Boxes().add((0, -.4, .02), (3.0, 2.2, .05), TEAL).build("rug", .02)
FURNITURE = [sofa, lamp, tv, rug]
for o in FURNITURE:
    o.location = YARD
bird = empty("bird")
child(Boxes().add((0, 0, .20), (.42, .30, .30), BLUE).add((.18, 0, .42), (.27, .26, .25), BLUE).add((.35, 0, .41), (.13, .09, .07), ORANGE).add((-.27, 0, .25), (.24, .16, .07), (.03, .14, .55))
      .add((.25, .135, .46), (.07, .02, .07), DARK).add((.25, -.135, .46), (.07, .02, .07), DARK).build("bird", .035), bird)
wings = [child(Boxes().add((0, .17 * s, 0), (.26, .36, .05), (.03, .16, .62)).build("wing", .02), bird, (-.02, .14 * s, .27)) for s in (-1, 1)]
BIRD = [o for o in bird.children_recursive]

# ---------- the cast ----------
hero = Person(BLUE, (.10, .11, .20), SKIN[0], (.20, .08, .03), tie=RED)
cast = [Person(ORANGE, (.10, .20, .45), SKIN[1], DARK), Person(PINK, WHITE, SKIN[2], (.55, .20, .03)), Person(GREEN, (.25, .14, .07), SKIN[3], DARK, hat=YELLOW),
        Person(YELLOW, PURPLE, SKIN[0], (.42, .14, .03)), Person(TEAL, DARK, SKIN[1], DARK, hat=RED), Person(PURPLE, (.30, .32, .38), SKIN[2], WHITE)]
taxi, van, redcar, bluecar = Car(YELLOW, taxi=True), Car(TEAL, van=True), Car(RED), Car(BLUE)
cars = [taxi, van, redcar, bluecar]
cart = empty("cart")                                      # a snack cart, a bin and boxes, which slide too
child(Boxes().add((0, 0, .75), (1.7, 1.0, .80), RED).add((0, 0, 1.18), (1.8, 1.1, .08), WHITE).add((-.75, -.45, 1.7), (.06, .06, 1.1), WHITE).add((.75, .45, 1.7), (.06, .06, 1.1), WHITE)
      .add((-.75, .45, 1.7), (.06, .06, 1.1), WHITE).add((.75, -.45, 1.7), (.06, .06, 1.1), WHITE).add((0, 0, 2.32), (2.1, 1.4, .22), YELLOW, .7).build("cart", .04), cart)
for s in (-1, 1):
    child(disc("cw", .30, .10, DARK), cart, (.45 * s, -.55, .30))
crates = [Boxes().add((0, 0, .4), (.8, .8, .8), c).add((0, 0, .4), (.84, .20, .84), tuple(.7 * np.array(c))).build("crate", .05) for c in (WOOD, GREEN, PINK)]
SLIDERS = [cart, *crates]
PARTS = [o for s in SLIDERS for o in ([s] if s.type == "MESH" else s.children_recursive)]

# ---------- light ----------
sun = light("SUN", (-5, -7, 9), (0, 0, 0), (1, .91, .77), 4.6, .05)
sc.world = bpy.data.worlds.new("sky")
sc.world.use_nodes = True
wt = sc.world.node_tree
co, sep, ramp = (wt.nodes.new(k_) for k_ in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
wt.links.new(co.outputs["Generated"], sep.inputs[0])
wt.links.new(sep.outputs[2], ramp.inputs[0])
wt.links.new(ramp.outputs[0], wt.nodes["Background"].inputs[0])
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0, (.72, .88, 1.0, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .65, (.06, .30, .85, 1)
seen_, dim = wt.nodes.new("ShaderNodeLightPath"), wt.nodes.new("ShaderNodeMath")          # the sky looks brighter than it shines
dim.operation, dim.inputs[1].default_value, dim.inputs[2].default_value = "MULTIPLY_ADD", .55, .55
wt.links.new(seen_.outputs["Is Camera Ray"], dim.inputs[0])
wt.links.new(dim.outputs[0], wt.nodes["Background"].inputs[1])
cam.data.clip_start, cam.data.clip_end, cam.data.shift_y = .1, 400, -.04
