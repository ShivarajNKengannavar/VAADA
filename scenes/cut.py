"""A cut in the skin, seen as a slice: skin on top, a torn blood vessel below. Everything follows the word times.

blender -b --factory-startup -P cut.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
x runs along the vessel, z is up, and the slice faces the camera on the -Y side.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

rng = np.random.default_rng(4)
SIDE, DEPTH, TOP, FLOOR, ZC, R0 = 5.0, 3.0, 2.2, -5.0, -1.7, .85


# ---------- the shape of the wound and the vessel, as functions of time ----------
def opened(t):
    return .06 + .94 * ease(t, C["cut"], C["cut"] + .45)


def closed(t):
    return ease(t, C["close"], C["gone"] + .15)


def tight(t):
    return ease(t, C["squeeze"], C["squeeze"] + .9) * (1 - .8 * ease(t, SHOTS["hunt"][0], SHOTS["hunt"][0] + 1))


def radius(x, t):
    return R0 * (1 - .46 * tight(t) * np.exp(-(x / 1.7) ** 2)) * (1 + .018 * np.sin(5.2 * t - 1.3 * x))


def gash(z, t, y=0.0):
    """Half-width of the cut at height z. It heals from the bottom up."""
    k = np.clip((z - (ZC + .3)) / (TOP - ZC - .3), 0, 1)
    w = (.24 + 1.0 * k ** 1.25) * opened(t)
    heal = np.clip(closed(t) * 1.7 - .7 * k, 0, 1)
    ends = np.sqrt(np.clip(1 - (y / (DEPTH * .97)) ** 2, 0, 1))        # the cut narrows to nothing further back
    return np.maximum(w * (1 - heal * heal * (3 - 2 * heal)), 0) * (1 + .10 * np.sin(3.1 * y + 5 * z)) * ends


def skin_top(x, y, t):
    lip = .07 * np.exp(-((np.abs(x) - gash(TOP, t)) / .55) ** 2) * opened(t) * (1 - closed(t))
    return TOP + .06 * noise2(x * 1.6 + 9, y * 1.6, 3) + .025 * noise2(x * 6, y * 6 + 4, 5) + lip


# ---------- tissue ----------
tissue = material("tissue", (.8, .4, .35), .48, tint=True, bump=.22, scale=7, coat=.25)
LAYERS = [(-5.0, (.93, .60, .17)), (-3.1, (.97, .70, .27)), (-2.9, (.66, .18, .17)), (.6, (.78, .28, .25)),
          (1.35, (.86, .40, .34)), (1.42, (.55, .20, .16)), (1.62, (.88, .52, .40)), (2.2, (.93, .66, .52))]


def layer_color(z, x, y):
    z = z + .13 * np.sin(2.1 * x + .6) * (z > .9) + .09 * noise2(x * 2, y * 2 + z, 8)
    c = np.stack([np.interp(z, [q[0] for q in LAYERS], [q[1][i] for q in LAYERS]) for i in range(3)], -1)
    return c * (1 + .13 * noise2(x * 3.1 + 40, z * 3.1 + y, 11))[..., None]


NU, NV, NY = 56, 44, 22
u, v = np.linspace(0, 1, NU) ** .72, np.linspace(0, 1, NV)
ys = np.linspace(0, DEPTH, NY)
parts = {}


def upper(side, t):
    """Slice face above the vessel, out to the wall of the cut."""
    z = np.empty((NU, NV))
    x = np.tile((u * SIDE)[:, None], (1, NV))
    for _ in range(3):
        bottom = ZC + radius(x, t) + .10
        top = skin_top(side * x, np.zeros_like(x), t)
        z = bottom + (top - bottom) * v
        edge = gash(z, t)
        x = edge + (SIDE - edge) * u[:, None]
    return np.stack([side * x, np.zeros_like(x), z], -1)


def walls(side, t):
    zz = upper(side, t)[0, :, 2]
    y, z = np.meshgrid(ys, zz, indexing="ij")
    x = side * gash(z, t, y)
    z = z + (v ** 6)[None, :] * (skin_top(x, y, t) - skin_top(x, 0 * y, t))
    return np.stack([x, y, z], -1)


def surface(side, t):
    y, uu = np.meshgrid(ys, u, indexing="ij")
    edge = gash(TOP, t, y)
    x = side * (edge + (SIDE - edge) * uu)
    return np.stack([x, y, skin_top(x, y, t)], -1)


def lower(t):
    xx = np.linspace(-SIDE, SIDE, 2 * NU)
    x, w = np.meshgrid(xx, v, indexing="ij")
    top = ZC - radius(x, t) - .10
    return np.stack([x, 0 * x, FLOOR + (top - FLOOR) * w], -1)


for side in (-1, 1):
    flip = side < 0
    for name, make, shape in (("face", upper, (NU, NV)), ("wall", walls, (NY, NV)), ("top", surface, (NY, NU))):
        pts = make(side, 0)
        c = layer_color(np.full(shape, TOP) if name == "top" else np.minimum(pts[..., 2], TOP), pts[..., 0], pts[..., 1])
        if name == "wall":
            c = c * np.array((.95, .55, .55))
        ob = mesh(name, pts.reshape(-1, 3), grid_faces(*shape, flip=flip != (name == "wall")), tissue, tint=c)
        parts[ob] = (lambda t, make=make, side=side: make(side, t))
pts = lower(0)
fat = mesh("lower", pts.reshape(-1, 3), grid_faces(2 * NU, NV), tissue, tint=layer_color(pts[..., 2], pts[..., 0], 0 * pts[..., 0]))
parts[fat] = lower

# ---------- blood vessel: the far half of a tube, with its cut edge facing us ----------
vessel = material("vessel", (.60, .045, .055), .30, bump=.15, scale=5, coat=.5, glow=(.5, .02, .02), strength=.10)
rim = material("rim", (.90, .42, .38), .4, coat=.3)
NX, NA = 120, 26
xs = np.linspace(-SIDE, SIDE, NX)
ang = np.linspace(-math.pi / 2, math.pi / 2, NA)          # bottom, back, top


def tube(t):
    x, q = np.meshgrid(xs, ang, indexing="ij")
    r = radius(x, t)
    hole = np.clip(1.15 - np.abs(x) / (.34 * opened(t) * (1 - closed(t)) + .01), 0, 1)
    q = np.minimum(q, math.pi / 2 - .85 * hole)           # torn open at the top, under the cut
    return np.stack([x, r * np.cos(q), ZC + r * np.sin(q)], -1)


def edge(sign):
    def make(t):
        r = radius(xs, t)
        gap = np.clip(1.1 - np.abs(xs) / (.34 * opened(t) * (1 - closed(t)) + .01), 0, 1) if sign > 0 else 0 * xs
        wide = .11 * (1 - gap)
        rows = [np.stack([xs, y + 0 * xs, ZC + sign * (r + k * wide)], -1) for y, k in ((.02, 0), (-.035, .15), (-.035, .85), (.02, 1.02))]
        return np.stack(rows, 1)
    return make


parts[mesh("tube", tube(0).reshape(-1, 3), grid_faces(NX, NA), vessel)] = tube
for sign in (-1, 1):
    parts[mesh("rim", edge(sign)(0).reshape(-1, 3), grid_faces(NX, 4), rim)] = edge(sign)

# ---------- cells ----------
red = material("red", (.72, .025, .030), .32, coat=.5, glow=(.7, .02, .02), strength=.16)
q = np.linspace(0, 2 * np.pi, 24, endpoint=False)
rr = np.array([0, .25, .5, .75, .93, 1, .93, .75, .5, .25, 0]) * .19
hh = np.array([.022, .026, .044, .058, .040, 0, -.040, -.058, -.044, -.026, -.022])
disc = np.stack([np.outer(rr, np.cos(q)), np.outer(rr, np.sin(q)), np.outer(hh, np.ones(24))], -1).reshape(-1, 3)
faces = [(i * 24 + k, i * 24 + (k + 1) % 24, (i + 1) * 24 + (k + 1) % 24, (i + 1) * 24 + k) for i in range(10) for k in range(24)]
cell = mesh("rbc", disc, faces, red)
N_FLOW, N_LEAK, N_PLUG, N_FLOAT = 120, 70, 120, 26
flowing = [cell] + [copy_of(cell) for _ in range(N_FLOW - 1)]
leaking = [copy_of(cell) for _ in range(N_LEAK)]
trapped = [copy_of(cell) for _ in range(26)]
spin = rng.uniform(-2, 2, (N_FLOW + N_LEAK, 3))
f_x, f_a, f_r = rng.uniform(0, 1, N_FLOW), rng.uniform(-1.35, 1.35, N_FLOW), rng.uniform(0, 1, N_FLOW) ** .5
l_p, l_x, l_y, l_v = rng.uniform(0, 1, N_LEAK), rng.uniform(-1, 1, N_LEAK), rng.uniform(.1, 1.2, N_LEAK), rng.uniform(.8, 1.25, N_LEAK)

gold = material("platelet", (.95, .60, .16), .38, coat=.4, glow=(1, .5, .08), strength=.22)
smooth_p = ball("platelet", gold, .10, 2, .12, 1)
spiky = ball("spiky", gold, .085, 3, 0)
sv = np.array([x.co for x in spiky.data.vertices])
d = rng.normal(size=(11, 3))
d /= np.linalg.norm(d, axis=1, keepdims=True)
spiky.data.vertices.foreach_set("co", (sv * (1 + 1.15 * np.clip((sv / .085 @ d.T - .86) / .14, 0, 1).max(1))[:, None]).ravel())
smooth_p.hide_render = spiky.hide_render = True
plug = [(copy_of(smooth_p), copy_of(spiky)) for _ in range(N_PLUG)]
z_ = ZC + R0 * .55 + 1.75 * rng.uniform(0, 1, N_PLUG) ** 1.1
home = np.stack([rng.uniform(-1, 1, N_PLUG) * gash(z_, C["plug"]) * .92, rng.uniform(.02, 1.5, N_PLUG) ** 1.2, z_], -1)
order = np.argsort(np.argsort(home[:, 2] + rng.normal(0, .25, N_PLUG))) / N_PLUG
start = np.stack([rng.uniform(-4.2, -1.2, N_PLUG), rng.uniform(.1, .6, N_PLUG), ZC + rng.uniform(-.45, .45, N_PLUG)], -1)
wob = rng.uniform(0, 6.28, (N_PLUG, 3))

# Fibrin: fine threads woven through the plug, growing at the word "net".
fibre = material("fibre", (1, .90, .70), .4, glow=(1, .78, .45), strength=.55)
N_F, SEG = 110, 12
fz = ZC + R0 * .5 + 2.1 * rng.uniform(0, 1, (N_F, 2))
fw = gash(fz, C["plug"])
ends = np.stack([np.stack([-fw[:, 0] * 1.05, fw[:, 1] * 1.05], 1), rng.uniform(-.06, 1.0, (N_F, 2)), fz], -1)
sag, birth = rng.normal(0, .10, (N_F, 3)), rng.uniform(0, 1, N_F)
threads = mesh("threads", np.zeros((N_F * SEG * 4, 3)), [
    (o + k * 4 + c, o + k * 4 + (c + 1) % 4, o + k * 4 + 4 + (c + 1) % 4, o + k * 4 + 4 + c)
    for o in range(0, N_F * SEG * 4, SEG * 4) for k in range(SEG - 1) for c in range(4)], fibre)

white = material("white", (.80, .86, .98), .42, coat=.5, glow=(.45, .60, 1), strength=.22, bump=.5, scale=5)
germ = material("germ", (.16, .75, .22), .35, coat=.4, glow=(.1, .9, .2), strength=.35)
hunters = [ball("wbc", white, .40, 5) for _ in range(2)]
hunter_rest = [np.array([x.co for x in o.data.vertices]) for o in hunters]
germs = []
for i in range(9):
    g = ball("germ", germ, .085, 3)
    g.scale = (1.9, 1, 1)
    germs.append(g)
g_home = np.array([(.10, .05, 1.05), (-.32, .1, 1.25), (.42, .2, 1.5), (-.12, .3, 1.62), (.25, .1, .85), (-.5, .2, 1.72),
                   (.62, .1, 1.8), (-.18, .05, .80), (.05, .3, 1.9)])
eaten = np.array([.25, .62, .55, .98, .10, 1.30, .92, .20, 1.25])     # seconds after "hunt"

skin_cell = material("skincell", (.95, .62, .50), .45, coat=.3, glow=(1, .45, .35), strength=.10)
bed_cells = []
base = ball("skin", skin_cell, .20, 3, .05, 2)
for i in range(64):
    ob = base if i == 0 else copy_of(base)
    bed_cells.append((ob, -1 if i % 2 else 1, (i // 2) % 8, (i // 16)))


def leak_path(q, k, t):
    """From the vessel, up through the cut and out over the skin."""
    z = ZC + (TOP - ZC + 1.6) * q
    x = l_x[k] * gash(min(z, TOP), t) * .8
    if z > TOP:
        x *= 1 + 1.5 * (z - TOP)
        z = TOP + (z - TOP) * .55
    return x, l_y[k] * min(1, q * 3), z


CAM = {
    "intro": ((.8, -9.5, 5.2), (0, .6, 1.5), (.4, -8.6, 3.3), (0, .4, .6), 42),
    "leak": ((-1.6, -7.2, .9), (0, .3, -.1), (-.7, -6.0, .5), (0, .3, .2), 42),
    "squeeze": ((1.2, -6.4, -.9), (0, .3, -1.3), (.4, -5.0, -1.2), (0, .3, -1.35), 42),
    "plug": ((-1.0, -5.0, -.3), (0, .3, -.95), (.5, -3.9, .1), (0, .3, -.5), 42),
    "net": ((.9, -3.7, .6), (0, .2, -.30), (-.3, -3.0, .3), (0, .2, -.15), 42),
    "hunt": ((-.7, -4.3, 2.3), (0, .2, 1.05), (.6, -3.7, 1.9), (0, .2, 1.10), 42),
    "heal": ((.8, -5.6, 3.5), (0, .4, 1.35), (-.5, -5.4, 4.0), (0, .5, 1.5), 42),
    "finale": ((-.5, -5.6, 4.0), (0, .5, 1.5), (.8, -9.5, 5.2), (0, .6, 1.5), 42),
}
cam.data.clip_start, cam.data.shift_y = .05, -.06
light("AREA", (-5, -7, 8), (0, 0, 0), (1, .95, .90), 950, 3.5)
light("AREA", (6, -6, 1), (0, 0, -.5), (.62, .75, 1), 330, 3, shadow=False)
light("AREA", (0, 6, 6), (0, 1, 2), (1, .70, .55), 480, 3, shadow=False)
light("POINT", (0, -1.6, -1.5), (0, 0, 0), (1, .45, .35), 26, .6, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.30, .36, .48, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = .55
travel = np.concatenate([[0], np.cumsum([1.15 - .75 * tight(i / FPS) for i in range(TOTAL + 1)])]) / FPS


def place(ob, at, rot=None, size=1.0):
    size = float(size)
    ob.hide_render = size < .02
    ob.location, ob.scale = [float(c) for c in at], (size,) * 3
    if rot is not None:
        ob.rotation_euler = rot


def pose(t):
    fly(CAM, t)
    for ob, make in parts.items():
        move(ob, make(t))
    s = float(travel[min(TOTAL, round(t * FPS))])
    for i, ob in enumerate(flowing):
        x = -SIDE + 2 * SIDE * ((f_x[i] + s * .16) % 1)
        r = float(radius(x, t)) * .74 * f_r[i]
        place(ob, (x, max(.12, r * math.cos(f_a[i])), ZC + r * math.sin(f_a[i])), spin[i] * (s * 1.3 + i))
    # Bleeding: a rush, then a trickle, then the plug stops it.
    flow_on = ease(t, C["leak"] - .5, C["leak"] + .1)
    slow = 1 - .60 * tight(t)
    stop = 1 - ease(t, C["plug"] - .1, C["plug"] + .9)
    for i, ob in enumerate(leaking):
        q_ = (l_p[i] + s * .42 * l_v[i]) % 1
        alive = flow_on * (i / N_LEAK < slow * stop + 1e-6) * ease(q_, 0, .06) * (1 - ease(q_, .88, 1)) * (t < C["plug"] + 1)
        place(ob, leak_path(q_, i, t), spin[N_FLOW + i] * (s * 2 + i), alive)
    gone = 1 - ease(t, SHOTS["heal"][0] - .1, C["close"] + .9)
    for i, (soft, sharp) in enumerate(plug):
        go = SHOTS["plug"][0] + .3 + order[i] * (C["plug"] + 1.0 - SHOTS["plug"][0] - .3)
        k = ease(t, go, go + .75)
        drift = start[i] + np.array((1.0 * max(0, t - SHOTS["plug"][0]), 0, .05 * math.sin(3 * t + wob[i, 0])))
        at = drift * (1 - k) + home[i] * k
        show = ease(t, SHOTS["plug"][0] - .2, SHOTS["plug"][0] + .2) * gone
        sticky = ease(t, max(go + .2, C["stick"]), max(go + .5, C["stick"] + .3))
        place(soft, at, wob[i] + t * (1 - k), show * (sticky < .5))
        place(sharp, at, wob[i], show * (sticky >= .5) * (.9 + .35 * sticky))
    for i, ob in enumerate(trapped):
        j = i * 4
        place(ob, home[j] + np.array((.03, -.03, .07)), wob[j], .8 * between(t, C["net"] - .6, SHOTS["heal"][0], .6) * gone)
    grow = np.clip((t - C["net"] + .1) / 1.0 * 1.6 - .6 * birth, 0, 1)[:, None] * gone
    w = np.linspace(0, 1, SEG)[None, :] * grow
    line = ends[:, 0, None] * (1 - w[..., None]) + ends[:, 1, None] * w[..., None]
    pull = 1 - .10 * ease(t, C["clot"], C["clot"] + .5)
    line = (line + sag[:, None] * np.sin(np.pi * w)[..., None] + np.array((0, -.05, 0))) * np.array((pull, 1, 1))
    thick = .0085 * (grow[:, 0] > .01)[:, None, None] * np.array([(1, 0, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1)])[None]
    move(threads, (line[:, :, None] + thick[:, None]).reshape(-1, 3))
    # White blood cells squeeze out of the vessel side and swallow the germs.
    h0 = SHOTS["hunt"][0]
    on = between(t, h0 - .1, SHOTS["heal"][0] + .4, .4)
    tour = [[(-.95, .15, .1), (.05, .05, .85), (.02, .05, 1.05), (-.32, .1, 1.40), (-.5, .15, 1.72)],
            [(1.2, .2, .4), (.55, .12, 1.0), (.42, .15, 1.45), (.60, .1, 1.72), (.10, .2, 1.85)]]
    for i, (ob, rest) in enumerate(zip(hunters, hunter_rest)):
        times_ = [h0 - .1, C["hunt"] + .1, C["hunt"] + .5, C["hunt"] + .95, C["hunt"] + 1.4]
        at = [float(np.interp(t, times_, [p_[c] for p_ in tour[i]])) for c in range(3)]
        n = rest / .40
        wave = 1 + .13 * np.sin(4 * n[:, 0] + 3.1 * t + i) + .11 * np.sin(5 * n[:, 2] - 2.6 * t) + .07 * np.sin(9 * n[:, 1] + 4 * t)
        move(ob, rest * wave[:, None])
        place(ob, at, size=on)
    for i, ob in enumerate(germs):
        alive = between(t, SHOTS["leak"][0], C["hunt"] + eaten[i], .25)
        ob.hide_render = bool(alive < .02 or t < SHOTS["hunt"][0] - .3)
        ob.location = g_home[i] + .035 * np.sin(np.array((5, 4, 6)) * t + i)
        ob.rotation_euler = (.3 * i, 1.1 * i + .4 * math.sin(3 * t + i), i)
        ob.scale = np.array((1.9, 1, 1)) * alive
    # New skin cells crawl in from both edges.
    c0, c1 = C["close"] - .3, C["gone"] + .1
    melt = 1 - ease(t, C["gone"] + .1, C["gone"] + .9)
    for ob, side, col, row in bed_cells:
        k = ease(t, c0 + .06 * col, c1 - .25 + .03 * col)
        rim_x = float(gash(TOP - .05, C["close"] - .5)) + .15 + .30 * col
        x = side * (rim_x * (1 - k) + k * (.13 + .27 * col))
        y = .02 + .52 * row
        place(ob, (x, y, float(skin_top(np.array(x), np.array(y), t)) - .02 + .05 * math.sin(6 * t + col) * k * (1 - k) * 4),
              (0, side * 3 * k, 0), .95 * between(t, c0 - .2, END + 9) * melt * (1 - .06 * col))


render_all(pose)
