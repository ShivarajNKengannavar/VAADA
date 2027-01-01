"""Building with boxes, and the block people. Shared by the city and by other worlds."""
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
