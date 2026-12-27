"""A petrol nozzle in a filler neck, opened up to show how it shuts itself off. Everything follows the word times.

blender -b --factory-startup -P petrol.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
The slice lies in the x-z plane and faces the camera on the -Y side: solid parts are cut in half at y = 0.
Amber is fuel, pale blue is air.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

rng = np.random.default_rng(8)
Y = np.array((0., 1., 0.))


def smooth_path(points, n):
    """Even samples along a curve through the points (x, z)."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a_, b_, c_, d_ in zip(p, p[1:], p[2:], p[3:]):
        s = np.linspace(0, 1, 60, endpoint=False)[:, None]
        out.append(.5 * (2 * b_ + (c_ - a_) * s + (2 * a_ - 5 * b_ + 4 * c_ - d_) * s ** 2 + (3 * b_ - a_ - 3 * c_ + d_) * s ** 3))
    q = np.vstack(out + [p[-2:-1]])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    s = np.linspace(0, far[-1], n)
    q = np.stack([np.interp(s, far, q[:, i]) for i in (0, 1)], -1)
    return np.stack([q[:, 0], 0 * s, q[:, 1]], -1)


def frame_of(path):
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    return t, np.stack([t[:, 2], 0 * t[:, 0], -t[:, 0]], -1)       # along, and the in-plane normal


def sweep(name, path, r, mat, a0=0., a1=2 * math.pi, m=28, **kw):
    """A tube around the path. Angles 0..pi are the half behind the slice."""
    _, nrm = frame_of(path)
    q = np.linspace(a0, a1, m)
    r = np.broadcast_to(np.asarray(r, float), (len(path),))
    v = path[:, None] + r[:, None, None] * (nrm[:, None] * np.cos(q)[None, :, None] + Y * np.sin(q)[None, :, None])
    return mesh(name, v.reshape(-1, 3), grid_faces(len(path), m), mat, **kw)


def cut_edge(name, path, r0, r1, mat):
    _, nrm = frame_of(path)
    for s in (-1, 1):
        v = np.stack([path + s * nrm * np.asarray(r_).reshape(-1, 1) for r_ in (r0, r1)], 1)
        mesh(name, v.reshape(-1, 3), grid_faces(len(path), 2), mat)


# ---------- materials ----------
paint = material("paint", (.80, .035, .03), .26, coat=.9)
alu = material("alu", (.78, .80, .83), .24, 1.0)
inner = material("inner", (.30, .33, .38), .38, .85)
cutred = material("cutred", (.95, .16, .10), .5, glow=(1, .10, .05), strength=.12)
cutalu = material("cutalu", (.88, .90, .94), .35, .3)
black = material("black", (.02, .021, .025), .42, coat=.4)
steel = material("steel", (.72, .75, .80), .2, 1.0)
rubber = material("rubber", (.02, .62, .55), .4, coat=.4, glow=(0, .8, .7), strength=.18)
car = material("car", (.025, .13, .55), .22, .3, coat=1.0)
plastic = material("plastic", (.085, .095, .12), .45, coat=.3)
fuel_m = material("fuel", (1, .5, .05), .12, tint=True, strength=.42, coat=.6)
air_m = material("air", (.55, .85, 1), .2, glow=(.35, .75, 1), strength=1.1, coat=.5)
tube_m = material("airtube", (.35, .62, .85), .25, .3, glow=(.15, .45, .8), strength=.25)
hub_m = material("chamber", (.17, .20, .30), .4, .5, glow=(.55, .15, 1), strength=0)
pool_m = material("pool", (1, .5, .05), .08, tint=True, strength=.30, coat=.8)
pool_m.surface_render_method = "BLENDED"
pool_m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .62

# ---------- the nozzle: one bent pipe from the hose to the tip ----------
NS = 240
PATH = smooth_path([(9.5, 9.2), (6.6, 8.0), (3.9, 6.75), (1.9, 5.9), (.35, 5.0), (-.75, 3.75), (-1.25, 2.2), (-1.45, .4), (-1.55, -1.6)], NS)
TAN, NOR = frame_of(PATH)
U = np.linspace(0, 1, NS)
LENGTH = np.linalg.norm(np.diff(PATH, axis=0), axis=1).sum()


def u_near(x, z):
    return float(U[np.argmin(np.hypot(PATH[:, 0] - x, PATH[:, 2] - z))])


def on(u, field=PATH):
    return np.stack([np.interp(u, U, field[:, i]) for i in range(3)], -1)


U_VALVE, U_GAP, U_SPOUT = u_near(1.75, 5.83), u_near(.42, 5.05), u_near(-.95, 3.2)
R_OUT = np.interp(U, [0, U_VALVE - .22, U_VALVE - .06, U_GAP + .05, U_SPOUT, 1], [.80, .85, 1.12, 1.05, .52, .47])
WALL = np.interp(U, [0, U_VALVE - .1, U_GAP, U_SPOUT, 1], [.14, .17, .19, .10, .07])


def pinch(u, at, wide):
    return np.exp(-((u - at) / wide) ** 2)


R_IN = R_OUT - WALL - .30 * pinch(U, U_VALVE, .012) - .52 * pinch(U, U_GAP, .030)
VOLUME = np.concatenate([[0], np.cumsum((R_IN[1:] ** 2 + R_IN[:-1] ** 2) / 2 * np.diff(U) * LENGTH)])   # fuel is faster where it is narrow
split = int(np.searchsorted(U, U_SPOUT))
for i0, i1, skin, edge_m in ((0, split + 1, paint, cutred), (split, NS, alu, cutalu)):
    p_, ro, ri = PATH[i0:i1], R_OUT[i0:i1], R_IN[i0:i1]
    sweep("inside", p_, ri, inner, 0, math.pi)
    sweep("back", p_, ro, skin, 0, math.pi)
    cut_edge("edge", p_, ri, ro, edge_m)
covers = [sweep("cover", PATH[:split + 1], R_OUT[:split + 1], paint, -math.pi, 0), sweep("cover", PATH[split:], R_OUT[split:], alu, -math.pi, 0)]
collar = PATH[split - 5:split + 6]
covers.append(sweep("collar", collar, np.interp(np.arange(11), [0, 1, 9, 10], [.60, .72, .66, .55]), black, -math.pi, 0))
hose = PATH[:u_ if (u_ := int(.17 * NS)) else 1]
sweep("hose", hose, .92, black)

# ---------- the chamber with the rubber disc, above the valve ----------
u_stem = U_VALVE - .050
AX, UP = on(u_stem, TAN), on(u_stem, NOR)
AX, UP = AX / np.linalg.norm(AX), UP / np.linalg.norm(UP)
BASE = on(u_stem)
HUB = BASE + UP * 1.98
HR, HH = 1.12, .62                                       # radius, half height


def hub_point(rho, q, h):
    return HUB + np.multiply.outer(rho * np.cos(q), AX) + np.multiply.outer(rho * np.sin(q), Y) + np.multiply.outer(h, UP)


def hub_shell(r, h, a0, a1, mat):
    rho = np.array([0, r * .8, r * .97, r, r, r, r * .97, r * .8, 0])
    hh = np.array([h, h, h * .97, h * .85, 0, -h * .85, -h * .97, -h, -h])
    q = np.linspace(a0, a1, 30)
    v = hub_point(np.repeat(rho[:, None], 30, 1), np.tile(q, (9, 1)), np.repeat(hh[:, None], 30, 1))
    return mesh("hub", v.reshape(-1, 3), grid_faces(9, 30), mat)


hub_shell(HR, HH, 0, math.pi, hub_m)
hub_shell(HR + .15, HH + .15, 0, math.pi, paint)
covers.append(hub_shell(HR + .15, HH + .15, -math.pi, 0, paint))
o_, i_ = HR + .15, HR
for a0, a1, h0, h1 in ((-o_, o_, HH, HH + .15), (-o_, o_, -HH - .15, -HH), (-o_, -i_, -HH, HH), (i_, o_, -HH, HH)):
    mesh("edge", [HUB + AX * a_ + UP * h_ for a_, h_ in ((a0, h0), (a1, h0), (a1, h1), (a0, h1))], [(0, 1, 2, 3)], cutred, smooth=False)
RHO = np.linspace(-1, 1, 49)


def disc(bend):
    """The rubber disc, cut in half: under side, front edge, upper side."""
    rows = []
    for h, back in ((-.05, 1), (-.05, 0), (.05, 0), (.05, 1)):
        y = back * np.sqrt(np.clip(1 - RHO ** 2, 0, 1)) * HR * .98
        lift = bend * (1 - np.clip(RHO ** 2 + (y / HR) ** 2, 0, 1)) ** 1.5
        rows.append(HUB + np.outer(RHO * HR, AX) + np.outer(y, Y) + np.outer(h + lift - .10 + .05 * np.cos(3 * np.pi * RHO) * (1 - RHO ** 2), UP))
    return np.stack(rows)


rubber_ob = mesh("disc", disc(0).reshape(-1, 3), grid_faces(4, 49), rubber)

# ---------- valve, stem, spring, latch pin, lever ----------
turn = np.linspace(0, 2 * np.pi, 33)
seat = float(np.interp(U_VALVE, U, R_IN))
prof = np.array([(-.20, 0), (-.20, seat + .10), (-.08, seat + .13), (.05, seat - .03), (.26, seat * .35), (.32, 0)])
V_AX, V_UP, V_AT = on(U_VALVE, TAN), on(U_VALVE, NOR), on(U_VALVE)
V_AX, V_UP = V_AX / np.linalg.norm(V_AX), V_UP / np.linalg.norm(V_UP)
ring = np.outer(np.cos(turn), V_UP) + np.outer(np.sin(turn), Y)
valve = mesh("valve", (prof[:, 0, None, None] * V_AX + prof[:, 1, None, None] * ring[None]).reshape(-1, 3), grid_faces(6, 33), steel)
line = np.linspace(0, 1, 8)[:, None]
stem = sweep("stem", -V_AX * (.15 + 1.75 * line), .085, steel)
notch = sweep("notch", -V_AX * (.62 + .22 * line), .17, steel)
STOP = V_AT - V_AX * 2.15
sweep("stop", STOP + V_UP * (line * 1.5 - .75), .07, steel)
KN = 220
spring = sweep("spring", smooth_path([(0, 0), (1, 1)], KN), .035, steel, m=8)
pin = sweep("pin", UP * line, .075, steel)

LEVER = smooth_path([(4.85, 6.1), (3.2, 4.45), (1.7, 3.45), (.85, 2.75)], 40)
pivot = Vector(LEVER[0])
lever = sweep("lever", LEVER - LEVER[0], np.interp(np.arange(40), [0, 3, 36, 39], [.16, .19, .17, .06]), black, m=18)
lever.location = pivot
sweep("guard", smooth_path([(4.9, 6.35), (4.75, 4.6), (3.3, 2.75), (1.1, 1.75), (-.25, 2.0), (-.85, 2.75)], 70), .15, black, m=18)

# ---------- air tube: from the hole at the tip, past the narrow gap, up to the chamber ----------
u_in = np.linspace(.992, U_GAP + .055, 60)
inside = on(u_in) + on(u_in, NOR) * (np.interp(u_in, U, R_IN) - .12)[:, None]
gap, gap_up = on(U_GAP), on(U_GAP, NOR)
r_gap, r_top = float(np.interp(U_GAP, U, R_IN)), float(np.interp(U_GAP, U, R_OUT))
bend_at = [gap + gap_up * (r_top - .15) + on(U_GAP, TAN) * .10, HUB + AX * (HR + .55) - UP * .35, HUB + AX * (HR + .42) + UP * .75,
           HUB + AX * .70 + UP * (HH + .52), HUB + AX * .42 + UP * (HH - .02)]
LIFT = np.array((0, -.13, 0))
tube_path = smooth_path([(p_[0], p_[2]) for p_ in [*inside[::6], *bend_at]], 200)
AIR = tube_path + LIFT
sweep("airtube", AIR, .105, tube_m, 0, math.pi, 14)
cut_edge("airedge", AIR, .100, .145, cutalu)
mouth = int(np.argmin(np.linalg.norm(tube_path - bend_at[0], axis=1)))        # here the tube opens into the gap
JET = np.linspace(tube_path[mouth], gap + gap_up * r_gap * .2, 12) + LIFT
sweep("jet", JET, .085, tube_m, 0, math.pi, 12)
TIP = AIR[0]
halo_m = glowing("halo", (1, .85, .10), 2.2)
bpy.ops.mesh.primitive_torus_add(major_radius=.20, minor_radius=.032, major_segments=48, location=TIP + np.array((0, -.10, 0)), rotation=(math.pi / 2, 0, 0))
halo = bpy.context.object
halo.data.materials.append(halo_m)
hole = ball("hole", material("hole", (.005, .01, .02), .6), .105, 3)
hole.location, hole.scale = TIP + np.array((0, -.02, 0)), (1, .5, 1)

# ---------- the car: body panel, filler neck and tank ----------
CX, NECK_TOP, SHOULDER, BOTTOM = -1.55, 1.35, -3.5, -7.4


def half_width(z):
    z = np.asarray(z, float)
    k = np.clip((SHOULDER + .55 - z) / 1.0, 0, 1)
    w = .92 + (4.0 - .92) * k ** .6 * (z < SHOULDER + .55)
    low = np.clip((BOTTOM + .9 - z) / .9, 0, 1)
    return w * np.sqrt(np.clip(1 - low ** 2.4, 0, 1)) + .001


def depth(z):
    return half_width(z) * np.interp(half_width(z), [.9, 4], [1, .55])


zs = np.concatenate([np.linspace(NECK_TOP, SHOULDER + .6, 14), np.linspace(SHOULDER + .55, SHOULDER - .5, 26), np.linspace(SHOULDER - .6, BOTTOM + .9, 10),
                     np.linspace(BOTTOM + .85, BOTTOM, 18)])


def vessel(name, grow, a0, a1, mat):
    q = np.linspace(a0, a1, 40)
    v = np.stack([CX + np.outer(half_width(zs) + grow, np.cos(q)), np.outer(depth(zs) + grow, np.sin(q)), np.repeat(zs[:, None], 40, 1)], -1)
    return mesh(name, v.reshape(-1, 3), grid_faces(len(zs), 40), mat)


vessel("tank", 0, 0, math.pi, plastic)
covers.append(vessel("tankcover", .16, -math.pi, 0, plastic))
for s in (-1, 1):
    v = np.stack([np.stack([CX + s * (half_width(zs) + g_), 0 * zs, zs - g_ * (zs < BOTTOM + .4)], -1) for g_ in (0, .16)], 1)
    mesh("tankedge", v.reshape(-1, 3), grid_faces(len(zs), 2), material("tankedge", (.42, .47, .58), .5))
for x0, x1 in ((-9, CX - 1.0), (CX + 1.0, 7)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, 1.6, NECK_TOP - .12))
    ob = bpy.context.object
    ob.scale = (x1 - x0, 3.2, .20)
    bpy.ops.object.transform_apply(location=False, rotation=False)
    bev = ob.modifiers.new("b", "BEVEL")
    bev.width, bev.segments = .08, 4
    ob.data.materials.append(car)

# ---------- fuel ----------
DARK, BRIGHT = np.array((.62, .17, .006)), np.array((1, .66, .13))
NA, NB = 150, 15
ACROSS = np.linspace(-1, 1, NB)


def fuel_shape(u0, u1):
    u = np.linspace(u0, max(u1, u0 + 1e-4), NA)
    r = np.interp(u, U, R_IN) * .985
    v = on(u)[:, None] + on(u, NOR)[:, None] * (r[:, None] * ACROSS)[..., None]
    v = v + np.array((0, 1, 0)) * (.05 - .12 * np.sqrt(np.clip(1 - ACROSS ** 2, 0, 1)))[None, :, None]
    return u, v


def fuel_colour(along, across, moved):
    k = .5 + .5 * np.clip(noise2(along * 2.1 - moved * 2.1, across * 1.7 + 5, 3) + .5 * noise2(along * 5 - moved * 5, across * 4, 6), -1, 1)
    return DARK * (1 - k[..., None]) + BRIGHT * k[..., None]


pipes = [mesh("fuel", fuel_shape(0, .1)[1].reshape(-1, 3), grid_faces(NA, NB), fuel_m, tint=np.zeros((NA * NB, 3))) for _ in range(2)]
JN, JM = 40, 16
fall = mesh("fall", np.zeros((JN * JM, 3)), grid_faces(JN, JM), fuel_m, tint=np.zeros((JN * JM, 3)))
PZ, PX = 46, 60
front = mesh("poolfront", np.zeros((PZ * PX, 3)), grid_faces(PZ, PX), pool_m, tint=np.zeros((PZ * PX, 3)))
top = mesh("pooltop", np.zeros((14 * PX, 3)), grid_faces(14, PX), pool_m, tint=np.zeros((14 * PX, 3)))

bubble = ball("bubble", air_m, .068, 3)
puffs = [bubble] + [copy_of(bubble) for _ in range(63)]
p_at, p_size = np.sort(rng.uniform(0, 1, 64)), rng.uniform(.75, 1.2, 64)
drop = ball("drop", fuel_m, .07, 2)
set_tint(drop, np.tile(BRIGHT, (len(drop.data.vertices), 1)))
drops = [drop] + [copy_of(drop) for _ in range(35)]
d_ = rng.uniform(0, 1, (36, 4))

# ---------- what happens when ----------
TZ = float(PATH[-1, 2])


def snapped(t):
    x = (t - C["click"]) / .07
    return 0 if x < 0 else min(1, x) - (.16 * math.exp(-5 * (x - 1) * .07 * 6) * abs(math.sin((x - 1) * .9)) if x > 1 else 0)


def opened(t):
    return ease(t, C["flow"] - .25, C["flow"] + .15) * (1 - snapped(t))


def level(t):
    return float(np.interp(t, [C["flow"], SHOTS["rise"][0], C["rise"], C["cover"], C["cover"] + .3, C["click"], C["click"] + .3],
                           [-6.7, -5.4, -4.5, TIP[2] - .10, TIP[2] + .22, TIP[2] + .42, TIP[2] + .46]))


clock = np.arange(TOTAL + 2) / FPS
moved = np.cumsum([opened(x) for x in clock]) / FPS * 5.2
air_on = np.array([opened(x) * (1 - ease(x, C["cover"] - .05, C["cover"] + .2)) for x in clock])
air_moved = np.cumsum(air_on) / FPS * 1.0


def apart(t):
    return ease(t, C["open"] - .15, C["open"] + .75) * (1 - ease(t, END - 1.0, END - .15))


CAM = {
    "intro": ((5.5, -21, 8.0), (.7, 0, 3.6), (3.2, -17.5, 7.0), (.7, 0, 4.4), 42),
    "open": ((3.0, -17.5, 7.0), (.7, 0, 4.4), (1.6, -13.0, 7.0), (1.0, 0, 5.9), 42),
    "narrow": ((1.6, -9.5, 6.2), (1.0, 0, 5.6), (.2, -6.0, 5.6), (.30, 0, 5.05), 42),
    "tip": ((-.3, -9.0, .8), (-1.4, 0, .6), (-1.0, -4.3, -1.0), (-1.45, 0, -1.30), 42),
    "rise": ((-1.0, -12.5, -2.6), (-1.5, 0, -3.4), (-1.2, -6.2, -.7), (-1.5, 0, -1.35), 42),
    "snap": ((2.3, -12.5, 8.0), (1.3, 0, 6.9), (1.6, -9.0, 7.6), (1.45, 0, 6.9), 42),
    "finale": ((-1.0, -5.2, -.9), (-1.45, 0, -1.25), (5.5, -21, 8.0), (.7, 0, 3.6), 42),
}
cam.data.clip_start, cam.data.shift_y = .05, -.07
light("AREA", (-7, -11, 13), (0, 0, 3), (1, .96, .91), 2600, 5)
light("AREA", (10, -10, 3), (0, 0, 2), (.60, .74, 1), 1300, 4, shadow=False)
light("AREA", (-3, 8, 10), (0, 0, 4), (1, .62, .42), 1500, 4, shadow=False)
light("AREA", (-7, -7, -5), (CX, 0, -4), (1, .80, .60), 420, 4, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
wt = sc.world.node_tree
co, sep, ramp = (wt.nodes.new(k_) for k_ in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
wt.links.new(co.outputs["Generated"], sep.inputs[0])
wt.links.new(sep.outputs[2], ramp.inputs[0])
wt.links.new(ramp.outputs[0], wt.nodes["Background"].inputs[0])
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.05, .06, .09, 1), (.75, .85, 1, 1)      # something for the metal to mirror
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .35, .75
wt.nodes["Background"].inputs[1].default_value = .75


def spiral(a_, b_):
    s = np.linspace(0, 1, KN)
    q = 2 * np.pi * 8 * s
    c_ = np.outer(1 - s, a_) + np.outer(s, b_) + .27 * (np.outer(np.cos(q), V_UP) + np.outer(np.sin(q), Y))
    t_ = np.gradient(c_, axis=0)
    t_ /= np.linalg.norm(t_, axis=1, keepdims=True)
    n1 = np.outer(np.cos(q), V_UP) + np.outer(np.sin(q), Y)
    n2 = np.cross(t_, n1)
    w = np.linspace(0, 2 * np.pi, 8)
    return c_[:, None] + .035 * (n1[:, None] * np.cos(w)[None, :, None] + n2[:, None] * np.sin(w)[None, :, None])


def put(ob, at, size=1.0):
    ob.hide_render = bool(size < .02)
    ob.location, ob.scale = [float(c) for c in at], (float(size),) * 3


def pose(t):
    k = shot_at(t)
    if k == "finale":                                     # hold on the hole, then fly back out to the opening picture
        p0, q0, p1, q1, fov = CAM[k]
        x = ease(t, C["end"] + .25, END - .12)
        aim(Vector(p0).lerp(Vector(p1), x), Vector(q0).lerp(Vector(q1), x), fov)
    else:
        fly(CAM, t)
    i = min(TOTAL, round(t * FPS))
    go, run = opened(t), float(moved[i])
    off = apart(t)
    for n_, ob in enumerate(covers):
        ob.location = (float(off * (2.5 if n_ % 2 else -2.5)), float(-11 * off ** 1.6), float(2.0 * off))
        ob.hide_render = bool(off > .97)

    # The valve slides back against its spring; the latch pin holds it until the disc lifts the pin.
    back = .62 * go
    at = V_AT - V_AX * back
    for ob in (valve, stem, notch):
        ob.location = at
    move(spring, spiral(at - V_AX * .28, STOP).reshape(-1, 3))
    suction = ease(t, C["pull"], C["bend"] + .1) * (1 - ease(t, C["click"] + .5, C["click"] + 1.5))
    bend = .05 * go * math.sin(9 * t) * .4 + .10 * go + .50 * ease(t, C["bend"] - .05, C["click"]) * (1 - ease(t, C["click"] + .5, C["click"] + 1.4))
    move(rubber_ob, disc(bend).reshape(-1, 3))
    low_end = BASE + UP * (.17 + max(0, bend - .10))
    pin.location, pin.scale = low_end, [1, 1, 1]
    high = HUB + UP * (bend - .10)
    reach = float(np.linalg.norm(high - low_end))
    v = UP * line * reach
    nrm = np.stack([np.outer(np.cos(turn[::4]), AX) + np.outer(np.sin(turn[::4]), Y)])[0]
    if len(pin.data.vertices) != 8 * len(nrm):
        pin.data.clear_geometry()
        pin.data.from_pydata([(0, 0, 0)] * (8 * len(nrm)), [], grid_faces(8, len(nrm)))
        pin.data.materials.append(steel)
    move(pin, (v[:, None] + .075 * nrm[None]).reshape(-1, 3))
    lever.rotation_euler = (0, math.radians(11) * go, 0)
    hub_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .9 * suction

    # Fuel in the pipe: always waiting above the valve; below it, a front runs down and later drains away.
    head = float(np.interp(t, [C["flow"], C["flow"] + .75], [U_VALVE + .01, 1])) if t >= C["flow"] else 0
    tail = float(np.interp(t, [C["click"] + .05, C["click"] + .9], [U_VALVE + .01, .93]))
    for ob, u0, u1, seen in ((pipes[0], .10, U_VALVE - .006, True), (pipes[1], tail, head, head > U_VALVE + .02)):
        ob.hide_render = bool(not seen)
        if seen:
            u, v = fuel_shape(u0, u1)
            move(ob, v.reshape(-1, 3))
            along = np.interp(u, U, VOLUME)[:, None] * 1.4 + 0 * ACROSS
            set_tint(ob, fuel_colour(along, ACROSS + 0 * along, run))
    L = level(t)
    pour = go * (head >= .999) * (L < TZ - .05)
    fall.hide_render = bool(pour < .05)
    if pour >= .05:
        z = np.linspace(TZ + .05, L, JN)
        r = (.36 - .10 * np.clip((TZ - z) / 3, 0, 1)) * pour * (1 + .10 * np.sin(z * 7 + t * 40))
        q = np.linspace(0, 2 * np.pi, JM)
        v = np.stack([PATH[-1, 0] - .02 * (TZ - z)[:, None] + np.outer(r, np.cos(q)), np.outer(r, np.sin(q)) + .05, np.repeat(z[:, None], JM, 1)], -1)
        move(fall, v.reshape(-1, 3))
        set_tint(fall, fuel_colour(-z[:, None] * 1.2 + 0 * q, q / 3 + 0 * z[:, None], run * 1.3))

    # Fuel in the tank, with a surface that swings about.
    calm = .25 + .75 * go
    x = np.linspace(-1, 1, PX)
    wave = lambda px, py: calm * np.clip(half_width(L) * .05, .03, .10) * (np.sin(2.3 * px + 6 * t) + .6 * np.sin(4.1 * px - 7.7 * t + 2 * py))
    s = np.linspace(0, 1, PZ)[:, None]
    z = BOTTOM + .02 + (L - BOTTOM - .02) * s
    w = half_width(z) * .985
    z = z + s ** 8 * wave(w * x, 0)
    move(front, np.stack([CX + w * x, 0 * z - .17, z], -1).reshape(-1, 3))
    glow_ = np.clip(.25 + .75 * s ** 3 + .25 * noise2(w * x * .8, z * .9 - t * .9, 14), 0, 1)
    set_tint(front, DARK * (1 - glow_[..., None]) + BRIGHT * glow_[..., None])
    y = np.linspace(0, 1, 14)[:, None]
    w_, dd = float(half_width(L)) * .985, float(depth(L)) * .985
    yy = -.17 + (dd + .17) * y
    xx = w_ * x * np.sqrt(np.clip(1 - np.clip(yy / dd, 0, 1) ** 2, 0, 1))
    move(top, np.stack([CX + xx, yy + 0 * x, L + wave(xx, yy)], -1).reshape(-1, 3))
    set_tint(top, np.tile(BRIGHT, (14 * PX, 1)))
    for j, ob in enumerate(drops):                        # splashes where the jet lands
        life = (d_[j, 0] + t * (1.5 + d_[j, 1])) % 1
        side = (d_[j, 2] - .5) * 2.6
        put(ob, (PATH[-1, 0] + side * life, -.3 - d_[j, 3] * .5, L + 2.6 * life * (1 - life) * (.5 + d_[j, 3])), pour * (1 - life) * (.5 + d_[j, 1]))

    # Air: in at the tip, up the tube, out into the narrow gap. Once the hole is covered it is pulled from the chamber instead.
    gone = 1 - ease(t, C["cover"], C["cover"] + .5)
    shown = ease(t, C["suck"] - .35, C["suck"] + .1)
    pulled = between(t, C["pull"] - .1, C["click"], .15)
    for j, ob in enumerate(puffs):
        if j < 46:
            q = (p_at[j] + float(air_moved[i]) * .55) % 1
            x_ = q * (mouth + 11)
            at = AIR[int(x_)] if x_ < mouth else JET[int(x_ - mouth)]
            size = shown * gone * go * p_size[j] * min(1, 12 * q)
        else:
            q = (p_at[j] + t * 1.5) % 1
            at = AIR[int(199 - q * (199 - mouth))]
            size = pulled * p_size[j]
        put(ob, at + np.array((0, -.04, 0)), size)
    pulse = 1 + .16 * math.sin(9 * t)
    lit = max(between(t, C["hole"] - .1, SHOTS["snap"][0] - .1), between(t, C["end"] - .5, C["end"] + .9))
    put(halo, TIP + np.array((0, -.22, 0)), lit * pulse)
    covered = ease(t, C["cover"] - .05, C["cover"] + .15)
    halo_m.node_tree.nodes["Emission"].inputs[0].default_value = (1, .85 - .75 * covered, .10 - .05 * covered, 1)


render_all(pose)
