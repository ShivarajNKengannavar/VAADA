"""Burj Khalifa, Everest and Olympus Mons compared by height. Everything follows the word times.

blender -b --factory-startup -P mountain.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]

One unit is one kilometre. Three places share the scene, far apart:
  compare  the three side by side; heights are to scale, Olympus Mons is squeezed in width (labelled on screen)
  wide     Olympus Mons in its true proportions, with Arizona drawn on it at the same scale
  slope    a person standing on a five-degree slope, where one unit is one metre
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

BURJ, EVEREST, OLYMPUS = .828, 8.849, 21.9
FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
WIDE, SLOPE = Vector((4000, 0, 0)), Vector((0, 9000, 0))


def mix(c0, c1, k):
    return np.asarray(c0) * (1 - k[..., None]) + np.asarray(c1) * k[..., None]


def step(x, lo, hi):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def ground(name, X, Y, Z, colour, mat, at=(0, 0, 0)):
    n, m = X.shape
    ob = mesh(name, np.stack([X, Y, Z], -1).reshape(-1, 3), grid_faces(n, m), mat, tint=colour)
    ob.location = at
    return ob


def stretched(n, half, power):
    u = np.linspace(-1, 1, n)
    return np.sign(u) * np.abs(u) ** power * half


# ---------- air: far things fade towards the colour of the sky; windows light up at dusk ----------
hazes = []


def haze(m):
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    old = out.inputs[0].links[0].from_socket
    view, over, exp, inv = t.nodes.new("ShaderNodeCameraData"), *(t.nodes.new("ShaderNodeMath") for _ in range(3))
    air, both = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeMixShader")
    over.operation, exp.operation, inv.operation = "MULTIPLY", "EXPONENT", "MULTIPLY_ADD"
    inv.inputs[1].default_value, inv.inputs[2].default_value = -.9, .9
    t.links.new(view.outputs["View Distance"], over.inputs[0])
    t.links.new(over.outputs[0], exp.inputs[0])
    t.links.new(exp.outputs[0], inv.inputs[0])
    t.links.new(inv.outputs[0], both.inputs[0])
    t.links.new(old, both.inputs[1])
    t.links.new(air.outputs[0], both.inputs[2])
    t.links.new(both.outputs[0], out.inputs[0])
    hazes.append((over.inputs[1], air.inputs[0]))
    return m


def windows(m, size, lit, strength):
    """Lit windows on upright walls: a grid of cells, a random share of them switched on."""
    t = m.node_tree
    b_ = t.nodes["Principled BSDF"]

    def math_(op, x, y=None, z=None):
        n_ = t.nodes.new("ShaderNodeMath")
        n_.operation = op
        for s_, val in zip(n_.inputs, (x, y, z)):
            if val is not None and not isinstance(val, (int, float)):
                t.links.new(val, s_)
            elif val is not None:
                s_.default_value = val
        return n_.outputs[0]
    co_, geo = t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(t.nodes.new("ShaderNodeTexCoord").outputs["Object"], co_.inputs[0])
    t.links.new(t.nodes.new("ShaderNodeNewGeometry").outputs["Normal"], geo.inputs[0])
    across = math_("DIVIDE", math_("ADD", co_.outputs[0], math_("MULTIPLY", co_.outputs[1], 1.37)), size)
    up = math_("DIVIDE", co_.outputs[2], size * 1.15)
    cell = t.nodes.new("ShaderNodeCombineXYZ")
    t.links.new(math_("FLOOR", across), cell.inputs[0])
    t.links.new(math_("FLOOR", up), cell.inputs[1])
    dice = t.nodes.new("ShaderNodeTexWhiteNoise")
    t.links.new(cell.outputs[0], dice.inputs["Vector"])
    pane = math_("MULTIPLY", math_("GREATER_THAN", math_("FRACT", across), .32), math_("GREATER_THAN", math_("FRACT", up), .42))
    on = math_("MULTIPLY", pane, math_("GREATER_THAN", dice.outputs["Value"], 1 - lit))
    wall = math_("LESS_THAN", math_("ABSOLUTE", geo.outputs[2]), .5)
    t.links.new(math_("MULTIPLY", math_("MULTIPLY", on, wall), strength), b_.inputs["Emission Strength"])
    b_.inputs["Emission Color"].default_value = (1, .66, .30, 1)
    return m


# ---------- Everest: a three-sided pyramid with neighbours, sharpened by ridged noise ----------
rock = material("rock", (.3, .3, .3), .85, tint=True, bump=.35, scale=6)
haze(rock)
EX, EY = 4.6, 3.0


def everest(X, Y):
    x, y = X - EX, Y - EY
    r, th = np.hypot(x, y) + 1e-6, np.arctan2(y, x)
    warp = .16 * fbm(X * .5, Y * .5, 3, 21)
    ridge = np.max([np.maximum(0, np.cos(th - q + warp)) ** 7 for q in (-2.45, -.75, 1.45)], 0)
    main = 8.9 * np.exp(-r / (2.5 + 3.3 * ridge)) * (1 - .06 * np.exp(-r / .3))
    lhotse = 6.7 * np.exp(-np.hypot(x - 2.2, y + .6) / 2.4)
    nuptse = 5.8 * np.exp(-np.hypot((x + 1.8) * .8, y + 2.2) / 2.0)
    k = 5.0
    peaks = np.log(np.exp(k * main) + np.exp(k * lhotse) + np.exp(k * nuptse)) / k
    rough = fbm(X * .42 + 3, Y * .42, 8, 5, ridged=True) - .55
    foot = 1.3 * step(14 - r, 0, 9) * (.6 + fbm(X * .25, Y * .25, 5, 9, ridged=True))
    z = peaks + rough * np.minimum(peaks * .42, 1.5) * step(r, 0, 1.2) + foot * step(r, .5, 5)
    return np.maximum(z, 0) * step(16 - r, 0, 5) * step(np.hypot(X + 1.7, Y + 7.0), 3.4, 6.6)      # flat ground for the city


g = stretched(520, 17, 1.35)
X, Y = np.meshgrid(g + EX, g + EY, indexing="ij")
Z = everest(X, Y)
Z *= EVEREST / Z.max()
slope = np.hypot(*np.gradient(Z, g + EX, g + EY))
grain = fbm(X * 1.7, Y * 1.7, 5, 33)
c = mix((.050, .075, .055), (.15, .13, .11), step(Z + .5 * grain, .4, 2.6))
c = mix(c, (.17, .155, .15), step(Z + .6 * grain, 2.2, 4.2))
snow = step(Z + .9 * grain, 4.1, 5.6) * (1 - .88 * step(slope + .5 * grain, 1.25, 2.1))
c = mix(c, (.90, .94, 1.0), snow)
edge = step(np.hypot(X - EX, Y - EY), 10, 14.5)
near_city = 1 - step(np.hypot(X + 1.7, Y + 7.0), 3.2, 5)
earth_c, earth_low = c, np.maximum(edge, near_city)
earth_dust = np.maximum(earth_low, 1 - step(Z + .5 * grain, .3, 2.4))
earth = ground("everest", X, Y, Z - .35 * edge - .12 * near_city, c, rock)

plain_m = material("plain", (.3, .25, .2), .95, tint=True, bump=.12, scale=.8)
haze(plain_m)
g = stretched(260, 420, 2.6)
X, Y = np.meshgrid(g, g, indexing="ij")
near = np.exp(-(X ** 2 + Y ** 2) / 60 ** 2)
bumps = fbm(X * .05, Y * .05, 5, 60)
earth_col = mix((.055, .075, .055), (.11, .105, .075), step(bumps, -.4, .5))
mars_col = mix((.50, .21, .09), (.66, .32, .15), step(bumps, -.4, .5))
plain = ground("plain", X, Y, -.03 + .12 * (bumps - 1) * (1 - near), earth_col, plain_m)

# ---------- Olympus Mons ----------
mars = material("mars", (.5, .2, .1), .92, tint=True, bump=.22, scale=.9)


def olympus(r, th, X, Y, s):
    """Height at relative radius r (1 = foot of the cliffs); s sets the grain of the noise."""
    r = r * (1 + .05 * np.sin(3 * th + 1) + .03 * np.sin(7 * th))
    dome = 21.9 * (1 - .69 * np.clip(r, 0, 1) ** 1.25)
    dome += .26 * np.sin(26 * r + 2 * noise2(X * s * 3, Y * s * 3, 70)) * step(r, .16, .4)          # terraces
    cliff = 1 - step(r + .035 * fbm(X * s * 5, Y * s * 5, 5, 71), .93, 1.03)
    z = dome * cliff + .5 * (1 - cliff) * np.exp(-(r - 1) * 5)
    flows = fbm(th * 9, r * 2.2, 5, 75, ridged=True) - .5                                            # lava runs downhill
    z += flows * .55 * step(r, .15, .5) * cliff
    x, y = r * np.cos(th), r * np.sin(th)
    for cx, cy, size, deep in ((0, 0, .100, 2.0), (.045, .040, .060, 2.7), (-.050, .030, .048, 2.5), (.030, -.050, .042, 2.9),
                               (-.030, -.045, .038, 2.4)):                                          # nested craters
        z = np.minimum(z, 21.9 - deep + 9 * step(np.hypot(x - cx, y - cy), size * .86, size * 1.08))
    return z


def mars_paint(Z, r, X, Y, s):
    slope_ = step(Z, 0, 21)
    k = fbm(X * s * 4, Y * s * 4, 5, 80)
    col = mix((.52, .20, .085), (.72, .37, .18), np.clip(slope_ * .8 + .35 * k, 0, 1))
    return mix(col, (.32, .115, .055), .75 * step(np.abs(r - .985), .055, .0))


OX, OY, OR = 33.0, 36.0, 27.0                        # squeezed in width so that it fits beside Everest
g = stretched(620, 33, 1.15)
X, Y = np.meshgrid(g, g, indexing="ij")
r, th = np.hypot(X, Y) / OR, np.arctan2(Y, X)
Z = olympus(r, th, X, Y, 1 / OR)
Z *= OLYMPUS / Z.max()
big = ground("olympus", X, Y, Z * step(1.2 - r, 0, .1) - .06, mars_paint(Z, r, X, Y, 1 / OR), mars, (OX, OY, 0))

RW = 306.0                                           # true proportions: about 300,000 square kilometres
g = np.concatenate([stretched(560, 420, 1.2)])
X, Y = np.meshgrid(g, g, indexing="ij")
r, th = np.hypot(X, Y) / RW, np.arctan2(Y, X)
Z = olympus(r, th, X, Y, 1 / RW)
wide_col = mix(mars_paint(Z, r, X, Y, 1 / RW), (.30, .115, .050), step(r, 1.0, 1.25))
wide = ground("wide", X, Y, Z, wide_col, material("mars_wide", (.5, .2, .1), .92, tint=True, bump=.25, scale=.09), WIDE)
far = ground("far", *np.meshgrid(np.array([-9000., 9000]), np.array([-9000., 9000]), indexing="ij"), np.full((2, 2), -.4),
             np.tile((.30, .115, .050), (4, 1)), plain_m, WIDE)

# Arizona's border, drawn as a glowing line that lies on the ground, at the same scale.
AZ = np.array([(-114.05, 37.0), (-109.05, 37.0), (-109.05, 31.33), (-111.07, 31.33), (-114.81, 32.50), (-114.72, 32.72),
               (-114.47, 32.93), (-114.72, 33.40), (-114.53, 33.95), (-114.14, 34.30), (-114.57, 34.83), (-114.63, 35.10),
               (-114.74, 36.05), (-114.05, 36.20), (-114.05, 37.0)])
az = np.stack([(AZ[:, 0] + 111.75) * 111.3 * math.cos(math.radians(34.2)), (AZ[:, 1] - 34.25) * 111.0], -1)
path = np.concatenate([np.linspace(p_, q_, max(2, int(np.hypot(*(q_ - p_)) / 6)), endpoint=False) for p_, q_ in zip(az, az[1:])])
path_z = olympus(np.hypot(*path.T) / RW, np.arctan2(path[:, 1], path[:, 0]), path[:, 0], path[:, 1], 1 / RW) * 0 + 26
d = np.roll(path, -1, 0) - np.roll(path, 1, 0)
side = np.stack([-d[:, 1], d[:, 0]], -1) / np.linalg.norm(d, axis=1, keepdims=True) * 5.5
n = len(path)
v = np.concatenate([np.column_stack([path - side, path_z]), np.column_stack([path + side, path_z])])
az_ob = mesh("arizona", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], glowing("line", (1, .85, .10), 1.6))
az_ob.location = WIDE
az_faces = np.array([(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])


# ---------- Burj Khalifa: three stepped wings around a core, with a spire ----------
glass = windows(material("glass", (.30, .40, .52), .18, .8), .0062, .62, 1.5)
steel = material("steel", (.75, .78, .82), .25, 1.0)
BX, BY = -1.7, -5.2


def prism(points, z0, z1, mat, taper=1.0):
    points, m = np.asarray(points), len(points)
    v_ = np.concatenate([np.column_stack([points, np.full(m, z0)]), np.column_stack([points * taper, np.full(m, z1)])])
    ob = mesh("burj", v_, [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [tuple(range(m, 2 * m))], mat, smooth=False)
    ob.location = (BX, BY, 0)
    return ob


tower = []
circle = np.stack([np.cos(np.linspace(0, 2 * np.pi, 12, endpoint=False)), np.sin(np.linspace(0, 2 * np.pi, 12, endpoint=False))], -1)
for w in range(3):
    a0 = math.radians(90 + 120 * w)
    along, across = np.array((math.cos(a0), math.sin(a0))), np.array((-math.sin(a0), math.cos(a0)))
    for k in range(7):                               # every bay stops at its own height, spiralling upward
        reach, height = .052 - .0062 * k, .11 + .066 * k + .022 * w
        half = .0115
        pts = [across * half, across * half + along * reach, along * (reach + .009), -across * half + along * reach, -across * half]
        tower.append(prism(pts, 0, height, glass))
tower.append(prism(circle * .0165, 0, .585, glass))
tower.append(prism(circle * .0105, .585, .66, steel, .8))
tower.append(prism(circle * .0055, .66, .74, steel, .6))
tower.append(prism(circle * .0026, .74, BURJ, steel, .2))
for k in range(22):                                  # floor bands
    z = .02 + .025 * k
    tower.append(prism(circle * .0172, z, z + .0022, steel))
rng = np.random.default_rng(12)
city = []
block = haze(windows(material("block", (.62, .60, .57), .55, tint=True), .0085, .42, 2.2))
CELL = .1                                            # one building to every plot of the street grid
eye = np.array((BX - .75, BY - 1.5))                 # where the opening shot starts: keep the view clear
for i_ in range(-18, 19):
    for j_ in range(-18, 19):
        x, y = BX + i_ * CELL + CELL / 2, BY + j_ * CELL + CELL / 2
        s_, close = math.hypot(x - BX, y - BY), math.hypot(x - eye[0], y - eye[1])
        if s_ < .16 or s_ > 1.8 or rng.uniform() < .10 or close < .16:
            continue
        h = (.018 + .16 * rng.uniform() ** 2.6) * (1.25 - .5 * s_) * (1 if close > .42 else .15)
        bx, by = rng.uniform(.020, .036, 2)
        o = len(city) * 8
        city.append(([(x + i * bx, y + j * by, z) for z in (0, h) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                     [(o + i, o + (i + 1) % 4, o + 4 + (i + 1) % 4, o + 4 + i) for i in range(4)] + [(o + 4, o + 5, o + 6, o + 7)],
                     np.array(((.34, .35, .38), (.42, .37, .31), (.24, .28, .34))[rng.integers(3)]) * rng.uniform(.7, 1.3)))

# Streets: dark ground under the city, with lamps along the grid, fading out into the land around it.
street = material("street", (.045, .043, .045), .8)
t_ = street.node_tree
co_, sep_ = t_.nodes.new("ShaderNodeTexCoord"), t_.nodes.new("ShaderNodeSeparateXYZ")
t_.links.new(co_.outputs["Object"], sep_.inputs[0])


def node(op, x, y):
    n_ = t_.nodes.new("ShaderNodeMath")
    n_.operation = op
    for s_, val in zip(n_.inputs, (x, y)):
        if isinstance(val, (int, float)):
            s_.default_value = val
        else:
            t_.links.new(val, s_)
    return n_.outputs[0]


lines = [node("LESS_THAN", node("PINGPONG", sep_.outputs[k_], CELL / 2), .0035) for k_ in (0, 1)]
b_ = t_.nodes["Principled BSDF"]
b_.inputs["Emission Color"].default_value = (1, .50, .16, 1)
t_.links.new(node("MULTIPLY", node("MAXIMUM", *lines), 1.3), b_.inputs["Emission Strength"])
length = t_.nodes.new("ShaderNodeVectorMath")
length.operation = "LENGTH"
t_.links.new(co_.outputs["Object"], length.inputs[0])
fade_ = node("MINIMUM", node("MAXIMUM", node("DIVIDE", node("SUBTRACT", 2.0, length.outputs["Value"]), .45), 0), 1)
t_.links.new(fade_, b_.inputs["Alpha"])
haze(street)
ring = np.linspace(0, 2 * np.pi, 97)[:-1]
streets = mesh("streets", np.column_stack([2.05 * np.cos(ring), 2.05 * np.sin(ring), 0 * ring]), [tuple(range(96))], street, smooth=False)
streets.location = (BX, BY, 0)
city_ob = mesh("city", [p_ for q_ in city for p_ in q_[0]], [f_ for q_ in city for f_ in q_[1]], block, smooth=False,
               tint=np.repeat([q_[2] for q_ in city], 8, 0))

# ---------- two and a half translucent Everests, stacked beside Olympus Mons ----------
ghost_m = bpy.data.materials.new("ghost")
ghost_m.use_nodes = True
ghost_m.surface_render_method = "BLENDED"
b = ghost_m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.45, .75, 1, 1), .5
b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (.20, .55, 1, 1), .55
g = np.linspace(-3.6, 3.6, 110)
X, Y = np.meshgrid(g + EX, g + EY, indexing="ij")
Z = everest(X, Y)
Z = Z * EVEREST / Z.max()
floor_ = np.percentile(Z, 6)
Z = np.maximum(Z - floor_, 0) * step(3.6 - np.hypot(X - EX, Y - EY), 0, 3.0) ** .8
Z *= EVEREST / Z.max()
ghosts, GX, GY = [], 2.5, 26.0
for k in range(3):
    keep = Z if k < 2 else np.minimum(Z, EVEREST * .475)     # the last one is only as tall as is still needed
    ob = mesh("ghost", np.stack([X - EX, Y - EY, keep], -1).reshape(-1, 3), grid_faces(110, 110), ghost_m)
    ghosts.append(ob)

# ---------- a person on the slope (one unit is one metre) ----------
g = stretched(420, 700, 3.0)
X, Y = np.meshgrid(g, g, indexing="ij")
Z = -math.tan(math.radians(5)) * Y * -1 + .10 * fbm(X * .22, Y * .22, 6, 90) + 1.2 * fbm(X * .012, Y * .012, 4, 91)
Z -= Z[210, 210]
k = fbm(X * .5, Y * .5, 5, 92)
slope_ob = ground("slope", X, Y, Z, mix((.50, .20, .09), (.70, .35, .17), step(k, -.5, .5)),
                  material("mars_near", (.5, .2, .1), .95, tint=True, bump=.45, scale=3.0), SLOPE)
stone = material("stone", (.34, .15, .085), .9, bump=.5, scale=4)
pebble = ball("stone", stone, 1, 3, .22, 5)
pebble.hide_render = True
for i in range(170):
    x, y = rng.uniform(-16, 16), rng.uniform(-7, 40)
    if abs(x) < 1.1 and abs(y) < 1.6:
        continue
    ob = copy_of(pebble)
    s_ = .05 + .38 * rng.uniform() ** 4
    ob.location = SLOPE + Vector((x, y, float(np.interp(y, g, Z[210])) + s_ * .15))
    ob.scale, ob.rotation_euler = (s_, s_ * .8, s_ * .6), rng.uniform(0, 6, 3)
suit = material("suit", (.86, .87, .90), .5, bump=.12, scale=14)
trim = material("trim", (.90, .30, .06), .45)
visor = material("visor", (.75, .42, .10), .08, 1.0)


def limb(p0, p1, r0, r1, mat):
    p0, p1 = Vector(p0), Vector(p1)
    for q_, r_ in ((p0, r0), (p1, r1)):
        o_ = ball("suit", mat, r_, 3)
        o_.location = SLOPE + q_
    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=r0, radius2=r1, depth=(p1 - p0).length, location=SLOPE + (p0 + p1) / 2)
    o_ = bpy.context.object
    o_.rotation_euler = (p1 - p0).to_track_quat("Z", "Y").to_euler()
    o_.data.materials.append(mat)
    o_.data.polygons.foreach_set("use_smooth", [len(f.vertices) == 4 for f in o_.data.polygons])


for s_ in (-1, 1):
    limb((s_ * .13, 0, .92), (s_ * .16, -.03, .50), .135, .115, suit)
    limb((s_ * .16, -.03, .50), (s_ * .17, .02, .14), .115, .10, suit)
    limb((s_ * .17, .04, .07), (s_ * .18, .17, .06), .085, .075, trim)
    limb((s_ * .27, 0, 1.42), (s_ * .37, -.03, 1.13), .105, .085, suit)
    limb((s_ * .37, -.03, 1.13), (s_ * .33, .10, .88), .085, .07, suit)
limb((0, 0, 1.02), (0, 0, 1.38), .22, .235, suit)
for size_, at_, mat_ in (((.44, .22, .62), (0, -.27, 1.27), suit), ((.455, .235, .07), (0, -.27, 1.42), trim), ((.26, .06, .20), (0, -.39, 1.18), stone)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=SLOPE + Vector(at_))
    o_ = bpy.context.object
    o_.scale = size_
    bpy.ops.object.transform_apply(location=False, rotation=False)
    bev = o_.modifiers.new("b", "BEVEL")
    bev.width, bev.segments = .03, 4
    o_.data.materials.append(mat_)
for s_ in (-1, 1):
    for z_, x_, r_ in ((.50, .16, .118), (.22, .17, .106)):
        bpy.ops.mesh.primitive_torus_add(major_radius=r_, minor_radius=.016, location=SLOPE + Vector((s_ * x_, 0, z_)))
        bpy.context.object.data.materials.append(trim if z_ > .4 else stone)
for mat, r_, at in ((suit, .185, (0, 0, 1.70)), (visor, .160, (0, .055, 1.70))):
    o_ = ball("helmet", mat, r_, 4)
    o_.location = SLOPE + Vector(at)

# ---------- labels: always turned to the camera, sized by distance so they stay readable ----------
labels = {}


def label(key, text, at, size, colour=(1, 1, 1)):
    for part, col, push in (("back", (.01, .012, .02), 0.0), ("front", colour, .02)):
        cu = bpy.data.curves.new(key, "FONT")
        cu.body, cu.font, cu.align_x, cu.align_y, cu.space_line = text, FONT, "CENTER", "BOTTOM", .95
        cu.materials.append(glowing(key + part, col, 1))
        ob = link(bpy.data.objects.new(key, cu))
        if part == "back":                           # the outline is the text itself, shifted around in a circle
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            co_ = np.array([x_.co for x_ in me.vertices])
            faces, q_ = [list(f_.vertices) for f_ in me.polygons], np.linspace(0, 2 * np.pi, 17)[:-1]
            bpy.data.objects.remove(ob)
            ob = mesh(key, np.concatenate([co_ + .04 * np.array((math.cos(w_), math.sin(w_), 0)) for w_ in q_]),
                      [[i_ + len(co_) * k_ for i_ in f_] for k_ in range(16) for f_ in faces], glowing(key + part, col, 1), smooth=False)
        ob.visible_shadow = False
        labels[key, part] = (ob, Vector(at), size, push)


label("burj", "BURJ KHALIFA\n828 m", (BX, BY, BURJ * 1.05), .050)
label("everest", "MOUNT EVEREST\n8,849 m", (EX, EY, EVEREST + .3), .040)
label("olympus", "OLYMPUS MONS\nabout 22 km", (OX - 7, OY, OLYMPUS + 1.2), .040, (1, .80, .30))
label("tiny", "BURJ KHALIFA\n\u25BC", (BX, BY, BURJ * 1.4), .036, (1, .85, .10))
label("arizona", "ARIZONA", WIDE + Vector((0, -120, 40)), .055, (1, .85, .10))
for k, word in enumerate(("1", "2", "2.5")):
    label(f"n{k}", word, (GX, GY, EVEREST * (k + .30) - (1.9 if k == 2 else 0)), .060)


def show(key, amount):
    for part in ("back", "front"):
        ob, at, size, push = labels[key, part]
        ob.hide_render = amount < .02
        if amount < .02:
            continue
        toward = cam.location - at
        dist = toward.length
        away = max(.04, dist * .03)               # held close to the lens, so no mountain can cover it
        ob.location = cam.location - toward.normalized() * away * (1 - push * .1)
        ob.rotation_euler = cam.rotation_euler
        ob.scale = (size * away * 2 * math.tan(cam.data.angle / 2) * (.7 + .3 * amount),) * 3


note = bpy.data.curves.new("note", "FONT")
note.body, note.font, note.align_x = "Heights to scale, widths are not", FONT, "CENTER"
note.materials.append(glowing("note", (1, 1, 1), .85))
note_ob = link(bpy.data.objects.new("note", note))
note_ob.parent = cam

# ---------- sky and sun ----------
sun = light("SUN", (-6, -5, 6.5), (0, 0, 0), (1, .95, .87), 5.0, .03)
sc.world = bpy.data.worlds.new("sky")
sc.world.use_nodes = True
wt = sc.world.node_tree
co, sep, ramp = (wt.nodes.new(k_) for k_ in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
wt.links.new(co.outputs["Generated"], sep.inputs[0])
wt.links.new(sep.outputs[2], ramp.inputs[0])
wt.links.new(ramp.outputs[0], wt.nodes["Background"].inputs[0])
low, high = ramp.color_ramp.elements
low.position, high.position = 0.0, .55
SKY = {"earth": ((1.0, .58, .34), (.075, .17, .42)), "mars": ((.80, .53, .34), (.27, .125, .075))}

# ---------- camera ----------
CAM = {
    "tower": ((BX - .75, BY - 1.5, .10), (BX, BY, .42), (BX - .55, BY - 2.0, .62), (BX, BY, .46), 40),
    "everest": ((BX - .6, BY - 2.6, .8), (BX, BY, .6), (-2.5, -24, 6.0), (1.3, 0, 4.2), 40),
    "mars": ((-2.5, -24, 6.0), (1.3, 0, 4.2), (10, -200, 30), (18, 20, 7.5), 40),
    "stack": ((9, -200, 30), (17.5, 26, 9.5), (8, -178, 26), (17, 26, 10.0), 20.5),
    "wide": (WIDE + Vector((-120, -1250, 1350)), WIDE + Vector((0, -20, 0)), WIDE + Vector((0, -620, 1760)), WIDE + Vector((0, -20, 0)), 40),
    "slope": (SLOPE + Vector((3.4, -4.6, 1.5)), SLOPE + Vector((0, .5, 1.35)), SLOPE + Vector((-2.6, -7.2, 2.3)), SLOPE + Vector((0, 1.5, 1.5)), 42),
    "finale": ((10, -200, 30), (18, 20, 7.5), (BX - 1.1, BY - 3.4, .75), (BX, BY, .75), 42),
}
cam.data.clip_start, cam.data.clip_end, cam.data.shift_y = .02, 20000, -.05
compare_only = [earth, big, plain, city_ob, streets, *tower]
DUSK, DAY = Vector((-6, -2.6, 2.5)).normalized(), Vector((-6, -5, 6.5)).normalized()


def pose(t):
    k = shot_at(t)
    if k == "finale":                                # hold on the giants, then dive to the tiny tower
        x = ease(t, C["tiny"] - .1, END - .15)
        p0, q0, p1, q1, fov = CAM[k]
        s_ = (1 - .014 ** x) / (1 - .014)            # closes in by the same factor every moment
        turn = ease(s_, 0, .8)
        aim(Vector(p0).lerp(Vector(p1), s_), Vector(q0).lerp(Vector(q1), turn), 20.5 + (fov - 20.5) * s_)
    elif k == "mars":
        p0, q0, p1, q1, fov = CAM[k]
        s_ = ease(t, SHOTS[k][0], SHOTS[k][1] - .3)
        aim(Vector(p0).lerp(Vector(p1), s_ ** 1.6), Vector(q0).lerp(Vector(q1), s_), fov / (1 + .95 * s_))
    elif k == "everest":                             # pull back faster and faster, as distances multiply
        p0, q0, p1, q1, fov = CAM[k]
        x = ease(t, SHOTS[k][0], C["vanish"] + .4)
        s_ = (10 ** (1.0 * x) - 1) / 9
        aim(Vector(p0).lerp(Vector(p1), s_), Vector(q0).lerp(Vector(q1), min(1, s_ * 1.3)), fov)
    else:
        fly(CAM, t)
    look_at = {"wide": 1500, "slope": 6}.get(k, (cam.location - Vector((BX, BY, .5))).length)
    cam.data.clip_start = max(.01, .018 * look_at)
    place_ = "wide" if k == "wide" else "slope" if k == "slope" else "compare"
    for ob in compare_only:
        ob.hide_render = place_ != "compare"
    earth.hide_render = place_ != "compare" or k == "stack"
    wide.hide_render = far.hide_render = place_ != "wide"
    slope_ob.hide_render = place_ != "slope"
    red = ease(t, SHOTS["mars"][0] + .2, C["olympus"] + .2) if place_ == "compare" else 1.0
    red *= 1 - ease(t, C["tiny"], END - .3) if k == "finale" else 1
    big.hide_render = place_ != "compare" or red < .01
    big.location.z = -23 * (1 - ease(t, SHOTS["mars"][0] + .1, C["olympus"] + .5)) if k == "mars" else 0
    if place_ == "compare":
        set_tint(plain, earth_col * (1 - red) + mars_col * red)
        dust = (earth_low * (1 - red) + earth_dust * red)[..., None]
        set_tint(earth, earth_c * (1 - dust) + (np.array((.27, .275, .14)) * (1 - red) + np.array((.58, .265, .12)) * red) * dust)
    for e_, i in ((low, 0), (high, 1)):
        e_.color = (*(np.array(SKY["earth"][i]) * (1 - red) + np.array(SKY["mars"][i]) * red), 1)
    wt.nodes["Background"].inputs[1].default_value = .55 - .08 * red
    sun.data.color = (1, .74 + .13 * red, .50 + .17 * red)                     # golden hour on Earth, day on Mars
    sun.rotation_euler = (-DUSK.lerp(DAY, red)).to_track_quat("-Z", "Y").to_euler()
    reach = 6 * (look_at / 1.7) ** 1.25                                         # thicker air close up, thin over long views
    night = (1 - red) * (1 - ease(look_at, 3, 18))                              # blue air in the city, sunset air further out
    for per_km, air in hazes:
        per_km.default_value = -1 / reach
        air.default_value = (*(b_ * night + c_ * .6 * (1 - night) for b_, c_ in zip((.085, .15, .36), low.color[:3])), 1)
    sun.data.energy = 3.0 + 2.0 * red

    for i, ob in enumerate(ghosts):                  # the Everests drop into place one by one
        start = C["stack"] - .45 + .50 * i
        up = ease(t, start, start + .45)
        ob.hide_render = k != "stack" or up < .02
        ob.location = (GX, GY, EVEREST * i + 9 * (1 - up) ** 2)
        show(f"n{i}", up if k == "stack" else 0)
    grown = int(n * ease(t, SHOTS["wide"][0] + .5, C["arizona"] + .5))
    az_ob.hide_render = place_ != "wide" or grown < 2
    if not az_ob.hide_render:
        w = v.copy()
        w[np.r_[grown:n, n + grown:2 * n]] = w[grown % n]
        w[n + np.arange(grown, n)] = w[grown % n]
        move(az_ob, w)
    show("arizona", between(t, C["arizona"] - .1, SHOTS["wide"][1] + 9) if k == "wide" else 0)
    show("burj", between(t, C["tower"] - .1, SHOTS["everest"][0] + .3) if k in ("tower", "everest") else 0)
    show("everest", between(t, C["everest"] + .3, SHOTS["stack"][0] - .3) if k in ("everest", "mars") else 0)
    show("olympus", between(t, C["olympus"] + .1, SHOTS["wide"][0] + 9) if k in ("mars", "stack") else float(k == "finale" and t < C["tiny"]))
    show("tiny", between(t, C["vanish"] - .1, SHOTS["mars"][0] + .4) if k in ("everest", "mars") else
         between(t, C["tiny"] - .3, END + 9) if k == "finale" else 0)
    note_ob.hide_render = not (k in ("mars", "stack") or (k == "finale" and t < C["tiny"] + .3))
    half = math.tan(cam.data.angle / 2)
    note_ob.location, note_ob.scale = (0, half * (.86 - .10), -1), (half * .052,) * 3


render_all(pose, transparent=False, exposure=-.1)
