"""Cutaway turbofan, standing upright with its intake at the top. Every action follows the word times.

blender -b --factory-startup -P jet_engine.py -- --timing timing.json --out DIR
        [--frames 0,100] [--width 720] [--samples 16]
Writes transparent frames; assemble.py adds the backdrop and glow. Existing frames are skipped.

s is the distance along the airflow from the intake; z = 3 - s. The camera sits on the -Y side.
"""
import argparse
import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--timing", required=True)
p.add_argument("--out", required=True)
p.add_argument("--frames", default="")
p.add_argument("--width", type=int, default=720)
p.add_argument("--samples", type=int, default=16)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
timing = json.load(open(a.timing))
FPS, C = timing["fps"], timing["cues"]
SHOTS = {s["shot"]: (s["start"], s["start"] + s["frames"] / FPS) for s in timing["shots"]}
TOTAL = sum(s["frames"] for s in timing["shots"])
END = TOTAL / FPS

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rng = np.random.default_rng(3)


def ease(x, lo, hi):
    x = min(1.0, max(0.0, (x - lo) / (hi - lo)))
    return x * x * (3 - 2 * x)


def between(t, on, off, soft=.35):
    return ease(t, on, on + soft) * (1 - ease(t, off, off + soft))


# ---------- materials ----------
def material(name, color, rough, metallic, glow=(1, .25, .04), brushed=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    b.inputs["Emission Color"].default_value = (*glow, 1)
    b.inputs["Emission Strength"].default_value = 0
    if brushed:
        n = t.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 6, 5
        r = t.nodes.new("ShaderNodeMapRange")
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = rough - brushed, rough + brushed
        t.links.new(n.outputs[0], r.inputs[0])
        t.links.new(r.outputs[0], b.inputs["Roughness"])
    return m, b.inputs["Emission Strength"]


white, _ = material("white", (.78, .80, .83), .28, .0)
liner, _ = material("liner", (.20, .22, .25), .45, .6, brushed=.1)
chrome, _ = material("chrome", (.75, .76, .78), .16, 1.0)
carbon, _ = material("carbon", (.055, .060, .072), .30, .55, brushed=.06)
titanium, _ = material("titanium", (.52, .54, .58), .30, 1.0, brushed=.08)
steel, _ = material("steel", (.36, .38, .42), .36, 1.0, brushed=.1)
copper, copper_glow = material("copper", (.55, .30, .16), .38, 1.0, brushed=.1)
nickel, nickel_glow = material("nickel", (.50, .45, .40), .34, 1.0, glow=(1, .13, .008), brushed=.08)
holes, holes_glow = material("holes", (.004, .004, .005), .8, 0, glow=(.15, .75, 1))
drum, drum_glow = material("drum", (.42, .44, .48), .32, 1.0, glow=(.04, .40, 1), brushed=.08)

# A band of light that runs up the drum from the turbine to the fan, moved by pulse_at.
t_ = drum.node_tree
geo = t_.nodes.new("ShaderNodeNewGeometry")
sep = t_.nodes.new("ShaderNodeSeparateXYZ")
pulse_at = t_.nodes.new("ShaderNodeValue")
sub, absn, band, mul, amount = (t_.nodes.new(k) for k in (
    "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeMapRange", "ShaderNodeMath", "ShaderNodeValue"))
sub.operation, absn.operation, mul.operation = "SUBTRACT", "ABSOLUTE", "MULTIPLY"
band.interpolation_type = "SMOOTHSTEP"
band.inputs["From Min"].default_value, band.inputs["From Max"].default_value = .45, 0.0
for x, y in ((geo.outputs["Position"], sep.inputs[0]), (sep.outputs[2], sub.inputs[0]),
             (pulse_at.outputs[0], sub.inputs[1]), (sub.outputs[0], absn.inputs[0]),
             (absn.outputs[0], band.inputs[0]), (band.outputs[0], mul.inputs[0]),
             (amount.outputs[0], mul.inputs[1]), (mul.outputs[0], drum_glow)):
    t_.links.new(x, y)


# ---------- geometry ----------
def mesh(name, verts, faces, mats, smooth=True, fix=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for m in mats if isinstance(mats, (list, tuple)) else [mats]:
        me.materials.append(m)
    if fix:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def lathe(name, profile, mat, start=0, stop=360, step=3, origin=(0, 0), sharp=35):
    """Spin a closed (r, s) outline about the engine axis; an open arc gets flat cut faces."""
    full = stop - start >= 360
    angles = np.radians(np.linspace(start, stop, int((stop - start) / step) + 1))
    if full:
        angles = angles[:-1]
    n, k = len(profile), len(angles)
    verts = [(r * math.cos(th) - origin[0], r * math.sin(th) - origin[1], 3 - s) for th in angles for r, s in profile]
    faces = []
    for i in range(k if full else k - 1):
        j = (i + 1) % k
        faces += [(i * n + q, j * n + q, j * n + (q + 1) % n, i * n + (q + 1) % n) for q in range(n)]
    if not full:
        faces += [tuple(range(n)), tuple(range((k - 1) * n, k * n))[::-1]]
    ob = mesh(name, verts, faces, mat)
    ob.location = (*origin, 0)
    ob.data.set_sharp_from_angle(angle=math.radians(sharp))
    return ob


def curve(points, s):
    xs, rs = zip(*points)
    return float(np.interp(s, xs, rs))


def smooth_curve(points, n=40):
    xs = np.linspace(points[0][0], points[-1][0], n)
    ys = np.interp(xs, *zip(*points))
    kernel = np.array([1, 2, 3, 2, 1]) / 9
    ys[2:-2] = np.convolve(ys, kernel, "valid")
    return list(zip(ys, xs))


CASE = [(1.15, 1.00), (1.5, .95), (2.9, .75), (3.05, .90), (3.70, .92), (3.90, .84), (5.0, 1.02), (5.4, .92)]
DRUM = [(.55, .40), (1.4, .42), (2.9, .60), (3.0, .50), (3.75, .50), (3.85, .57), (5.05, .55), (5.3, .46), (6.2, .04)]


def shell(points, thick, n=40):
    inner = smooth_curve(points, n)
    return inner + [(r + thick, s) for r, s in inner[::-1]]


NACELLE = [(1.62, -.16), (1.70, -.02), (1.78, .5), (1.81, 1.2), (1.77, 2.2), (1.66, 3.1), (1.50, 3.9),
           (1.46, 3.9), (1.53, 3.0), (1.55, 2.0), (1.55, 1.2), (1.53, .6), (1.50, .2), (1.54, -.08)]
HINGE = 1.80
lathe("nacelle_back", NACELLE, white, 0, 180)
door_l = lathe("door_l", NACELLE, white, 180, 270, origin=(-HINGE, 0))
door_r = lathe("door_r", NACELLE, white, 270, 360, origin=(HINGE, 0))
LIP = [(1.545, -.085), (1.62, -.175), (1.69, -.06), (1.715, .03), (1.70, .03), (1.55, .03)]
lathe("lip_back", LIP, chrome, 0, 180)
for door, x0, a0 in ((door_l, -HINGE, 180), (door_r, HINGE, 270)):
    lip = lathe("lip", LIP, chrome, a0, a0 + 90, origin=(x0, 0))
    lip.parent, lip.location = door, (0, 0, 0)
lathe("case", shell(CASE, .055), steel, -8, 188)
lathe("combustor_out", shell([(3.06, .865), (3.2, .885), (3.6, .885), (3.74, .84)], .012, 16), copper, -8, 188)
lathe("combustor_in", shell([(3.06, .555), (3.2, .535), (3.6, .535), (3.74, .575)], .012, 16), copper, -8, 188)
for s in (1.5, 2.9, 3.05, 3.8, 5.05):       # bolted flanges
    r = curve(CASE, s) + .05
    lathe("flange", [(r, s - .02), (r + .055, s - .02), (r + .055, s + .02), (r, s + .02)], titanium, -8, 188)


def blades(name, s, r0, r1, n, chord, twist, mat, thick=.10, camber=.10, start=0, stop=360, sweep=0.0,
           stations=7, taper=1.0):
    """A ring of twisted, curved blades. twist: angle from the axis at root and tip, in degrees."""
    xs = np.concatenate([np.linspace(-.5, .5, 8), np.linspace(.5, -.5, 8)[1:-1]])
    prof = np.sqrt(np.clip(.25 - xs ** 2, 0, 1)) * 2 * (.75 - .45 * xs)
    side = np.where(np.arange(len(xs)) < 8, 1, -1)
    ys = camber * (1 - 4 * xs ** 2) + side * prof * thick / 2
    m, verts, faces = len(xs), [], []
    ring = np.radians(np.linspace(start, stop, n, endpoint=stop - start < 360))
    for b, th in enumerate(ring):
        for k in range(stations):
            f = k / (stations - 1)
            r, tw = r0 + (r1 - r0) * f, math.radians(twist[0] + (twist[1] - twist[0]) * f)
            c = chord * (1 + (taper - 1) * f)
            along = (xs * math.cos(tw) - ys * math.sin(tw)) * c + sweep * f * f
            across = (xs * math.sin(tw) + ys * math.cos(tw)) * c
            for u, v in zip(along, across):
                ang = th + v / max(r, .2)
                verts.append((r * math.cos(ang), r * math.sin(ang), 3 - s - u))
        o = b * m * stations
        for k in range(stations - 1):
            faces += [(o + k * m + q, o + k * m + (q + 1) % m, o + (k + 1) * m + (q + 1) % m, o + (k + 1) * m + q)
                      for q in range(m)]
        faces.append(tuple(range(o + (stations - 1) * m, o + stations * m)))
    return mesh(name, verts, faces, mat)


low, high = [], []                              # the two spools: fan side and core side
low.append(blades("fan", .75, .40, 1.485, 22, .50, (22, 60), carbon, .055, .07, sweep=.10, stations=12, taper=1.12))
low.append(blades("fan_edge", .505, .46, 1.480, 22, .045, (22, 60), titanium, .5, 0, sweep=.23, stations=12))
low.append(lathe("spinner", [(.005, -.12), (.10, -.06), (.24, .12), (.36, .34), (.415, .58), (.42, 1.0), (.005, 1.0)],
                 liner))
turns = np.linspace(0, 1, 90)                   # painted spiral, as on real spinners
sr = .05 + .30 * turns
ss = np.interp(sr, [.005, .10, .24, .36, .415], [-.12, -.06, .12, .34, .58])
sv, sf = [], []
for i, (r, s, th) in enumerate(zip(sr, ss, turns * 2 * math.pi * 1.15)):
    w = .010 + .045 * math.sin(math.pi * min(1, turns[i] * 1.02))
    for dr in (-w / 2, w / 2):
        rr = max(.01, r + dr)
        sv.append(((rr + .006) * math.cos(th), (rr + .006) * math.sin(th),
                   3 - float(np.interp(rr, [.005, .10, .24, .36, .415], [-.12, -.06, .12, .34, .58])) + .006))
sf = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(turns) - 1)]
low.append(mesh("spiral", sv, sf, white, fix=False))
high.append(lathe("drum", smooth_curve(DRUM, 90) + [(.005, 6.2), (.005, .55)], drum))
for i in range(8):
    s = 1.56 + .17 * i
    high.append(blades(f"comp{i}", s, curve(DRUM, s) - .02, curve(CASE, s) - .012, 26 + 2 * i, .125 - .006 * i,
                       (30, 52), titanium, .09, .10, stations=5))
    if i < 7:
        blades(f"stator{i}", s + .085, curve(DRUM, s) + .02, curve(CASE, s + .085) + .01, 15 + i, .075 - .003 * i,
               (-25, -30), steel, .10, -.08, start=2, stop=178, stations=4)
blades("vanes", 1.75, .99, 1.55, 17, .34, (-12, -6), steel, .07, -.05, start=4, stop=176, stations=4)
HP_S, HP_N, HP0, HP1 = 3.98, 40, .55, .835
HP_CHORD, HP_TWIST = .155, (-28, -46)
high.append(blades("hp", HP_S, HP0, HP1, HP_N, HP_CHORD, HP_TWIST, nickel, .20, -.16, stations=7))
for i in range(4):
    s = 4.26 + .22 * i
    low.append(blades(f"lp{i}", s, .54, curve(CASE, s) - .015, 34 + 3 * i, .125, (-25, -48), nickel, .10, -.13,
                      stations=6))
    blades(f"lpv{i}", s - .11, .57, curve(CASE, s - .11) + .01, 15 + i, .09, (22, 28), steel, .12, .1,
           start=2, stop=178, stations=4)

# Cooling holes near the leading edge of every high-pressure turbine blade.
hv, hf = [], []
film_seeds = []
for b in range(HP_N):
    for k in range(6):
        f = .12 + .76 * k / 5
        r = HP0 + (HP1 - HP0) * f
        tw = math.radians(HP_TWIST[0] + (HP_TWIST[1] - HP_TWIST[0]) * f)
        for x in (-.36, -.12):
            y = -.16 * (1 - 4 * x * x) - math.sqrt(.25 - x * x) * 2 * (.75 - .45 * x) * .10 - .012
            u, v = [(x * math.cos(tw) - y * math.sin(tw)) * HP_CHORD, (x * math.sin(tw) + y * math.cos(tw)) * HP_CHORD]
            th = 2 * math.pi * b / HP_N + v / r
            c = Vector((r * math.cos(th), r * math.sin(th), 3 - HP_S - u))
            o = len(hv)
            hv += [c + Vector(d) * .0062 for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
            hf += [(o + i, o + j, o + k2) for i in (0, 1) for j in (2, 3) for k2 in (4, 5)]
            if x < -.3:
                film_seeds.append((b, r, tw))
high.append(mesh("holes", hv, hf, holes))
for s, w in ((3.02, .02), (3.10, .008), (3.42, .012), (3.50, .012), (3.70, .02)):      # seals on the shaft
    r = curve(DRUM, s) - .01
    high.append(lathe("seal", [(r, s - w), (r + .035, s - w), (r + .035, s + w), (r, s + w)], steel))
bv, bf = [], []
for th in np.linspace(0, 2 * np.pi, 28, endpoint=False):                               # bolts between them
    c = Vector((.505 * math.cos(th), .505 * math.sin(th), 3 - 3.26))
    e1, e2, out = Vector((-math.sin(th), math.cos(th), 0)), Vector((0, 0, 1)), Vector((math.cos(th), math.sin(th), 0))
    o = len(bv)
    for h in (-.02, .018):
        bv += [c + (e1 * math.cos(q) + e2 * math.sin(q)) * .020 + out * h for q in np.radians(range(0, 360, 60))]
    bf += [(o + i, o + (i + 1) % 6, o + 6 + (i + 1) % 6, o + 6 + i) for i in range(6)] + [tuple(range(o + 6, o + 12))]
high.append(mesh("bolts", bv, bf, titanium, smooth=False))
nozzles = []
for th in np.radians(np.linspace(6, 174, 11)):
    x, y = .71 * math.cos(th), .71 * math.sin(th)
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=.022, radius2=.05, depth=.13, location=(x, y, 3 - 3.09))
    bpy.context.object.data.materials.append(titanium)
    nozzles.append(th)


# ---------- fire: two glowing, churning rings ----------
def fire_material(scale, seed):
    m = bpy.data.materials.new("fire")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    co, mp, nz = new("ShaderNodeTexCoord"), new("ShaderNodeMapping"), new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 2.5
    mp.inputs["Scale"].default_value = (1, 1, .55)
    mp.inputs["Location"].default_value = (seed, 0, 0)
    ramp, alpha, power = new("ShaderNodeValToRGB"), new("ShaderNodeMapRange"), new("ShaderNodeMath")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .36, (.9, .06, .004, 1), .68, (1, .75, .28, 1)
    e.new(.5).color = (1, .26, .025, 1)
    alpha.interpolation_type = "SMOOTHSTEP"
    alpha.inputs["From Min"].default_value, alpha.inputs["From Max"].default_value = .40, .62
    power.operation = "MULTIPLY"
    em, clear, mix, out = (new("ShaderNodeEmission"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader"),
                           new("ShaderNodeOutputMaterial"))
    link(co.outputs["Object"], mp.inputs[0])
    link(mp.outputs[0], nz.inputs["Vector"])
    link(nz.outputs[0], ramp.inputs[0])
    link(nz.outputs[0], alpha.inputs[0])
    link(alpha.outputs[0], power.inputs[0])
    link(ramp.outputs[0], em.inputs[0])
    link(power.outputs[0], mix.inputs[0])
    link(clear.outputs[0], mix.inputs[1])
    link(em.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])
    return m, mp.inputs["Location"], power.inputs[1], em.inputs[1]


fires = []
for i, (r0, r1) in enumerate(((.60, .84), (.66, .77))):
    m = fire_material((4.6, 7)[i], i * 3.1)
    mid = (r0 + r1) / 2
    ring = [(mid + (r1 - r0) / 2 * math.cos(q), 3.44 + .30 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 20)[:-1]]
    fires.append((lathe("fire", ring, m[0], -6, 186), m[1:]))


# ---------- airflow: tapered streaks, rebuilt for every frame ----------
SEG, SIDES = 9, 5


class Streaks:
    def __init__(self, name, count):
        self.n = count
        faces = []
        for i in range(count):
            o = i * SEG * SIDES
            for k in range(SEG - 1):
                faces += [(o + k * SIDES + q, o + k * SIDES + (q + 1) % SIDES, o + (k + 1) * SIDES + (q + 1) % SIDES,
                           o + (k + 1) * SIDES + q) for q in range(SIDES)]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        at, em, out = (t.nodes.new(k) for k in ("ShaderNodeAttribute", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
        at.attribute_name = "tint"
        t.links.new(at.outputs["Color"], em.inputs[0])
        t.links.new(em.outputs[0], out.inputs[0])
        self.strength = em.inputs[1]
        self.ob = mesh(name, np.zeros((count * SEG * SIDES, 3)), faces, m, fix=False)
        self.tint = self.ob.data.attributes.new("tint", "FLOAT_COLOR", "POINT")

    def update(self, pts, width, color):
        """pts: (n, SEG, 3) centre lines; width: (n,) ; color: (n, SEG, 3)"""
        d = np.gradient(pts, axis=1)
        d /= np.linalg.norm(d, axis=2, keepdims=True) + 1e-9
        ref = np.array([.31, .87, .38])
        u = np.cross(d, ref)
        u /= np.linalg.norm(u, axis=2, keepdims=True) + 1e-9
        v = np.cross(d, u)
        taper = np.sin(np.pi * np.linspace(.02, .98, SEG)) ** .7
        w = (width[:, None] * taper[None, :])[..., None, None]
        q = np.arange(SIDES) * 2 * np.pi / SIDES
        ring = u[:, :, None] * np.cos(q)[None, None, :, None] + v[:, :, None] * np.sin(q)[None, None, :, None]
        verts = pts[:, :, None] + ring * w
        self.ob.data.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        rgba = np.ones((self.n, SEG, SIDES, 4), np.float32)
        rgba[..., :3] = color[:, :, None]
        self.tint.data.foreach_set("color", rgba.ravel())
        self.ob.data.update()


def polar(r, th, s):
    return np.stack([r * np.cos(th), r * np.sin(th), 3 - s], -1)


N_IN, N_BY, N_CORE, N_FUEL = 150, 170, 130, 99
inflow, bypass, core = Streaks("inflow", N_IN), Streaks("bypass", N_BY), Streaks("core", N_CORE)
fuel, film = Streaks("fuel", N_FUEL), Streaks("film", len(film_seeds))
seed = {k: dict(p=rng.uniform(0, 1, n), u=rng.uniform(0, 1, n), th=rng.uniform(0, 1, n), v=rng.uniform(.8, 1.25, n))
        for k, n in (("in", N_IN), ("by", N_BY), ("core", N_CORE), ("fuel", N_FUEL))}
back = np.radians(-12)
span = np.linspace(0, 1, SEG)
BLUE, ICE = np.array((.03, .30, 1.0)), np.array((.25, .75, 1.0))
CORE_IN = [(-2, 1.05), (.2, .80), (.8, .62), (1.5, .50), (2.9, .635), (3.05, .62), (3.7, .62), (3.9, .60), (5.0, .60),
           (5.4, .52), (6.5, .30), (8, .28)]
CORE_OUT = [(-2, 1.45), (.2, 1.0), (.8, .90), (1.5, .90), (2.9, .725), (3.05, .80), (3.7, .80), (3.9, .80), (5.0, .96),
            (5.4, .86), (6.5, .80), (8, .85)]
BY_IN = [(-2, 1.7), (-.2, 1.12), (.8, 1.05), (1.3, 1.08), (3.9, 1.10), (5, 1.12), (8, 1.15)]
BY_OUT = [(-2, 2.6), (-.2, 1.44), (.8, 1.46), (1.3, 1.49), (3.0, 1.46), (3.9, 1.42), (5, 1.42), (8, 1.60)]


GRID = np.arange(-6, 11, .05)


def rounded(points, width):
    """The same path with its corners smoothed out, so streaks bend gently."""
    k = np.hanning(int(width / .05) | 1)
    ys = np.interp(GRID, *zip(*points))
    n = len(k) // 2
    return np.convolve(np.pad(ys, n, "edge"), k / k.sum(), "valid")


BY_IN, BY_OUT = rounded(BY_IN, 1.6), rounded(BY_OUT, 1.6)
CORE_IN, CORE_OUT = rounded(CORE_IN, .5), rounded(CORE_OUT, .5)


def lane(inner, outer, u, s):
    lo, hi = np.interp(s, GRID, inner), np.interp(s, GRID, outer)
    return lo + (hi - lo) * u


def flow(t):
    # Air rushing into the fan, from all around.
    on = between(t, C["suck"] - .5, SHOTS["bypass"][0] + .8)
    k = seed["in"]
    head = -3.0 + 3.6 * ((k["p"] + t * .62 * k["v"]) % 1)
    s = head[:, None] - .55 * span
    r = lane(BY_IN, BY_OUT, k["u"][:, None], s) * .92 - .25 * (1 - k["u"][:, None])
    th = k["th"][:, None] * 2 * np.pi + .10 * (s + 3)
    inflow.update(polar(r, th, s), .0045 * on * (.6 + k["u"]) * np.clip((.58 - head) / .5, 0, 1), np.broadcast_to(ICE, (N_IN, SEG, 3)))
    # Bypass air, around the core.
    on = between(t, C["around"] - 1.3, SHOTS["compress"][0] - .1)
    push = ease(t, C["push"] - .2, C["push"] + .5)
    k = seed["by"]
    head = -1.8 + 9.0 * ((k["p"] + (t * .30 + .16 * max(0, t - C["push"])) * k["v"]) % 1)
    s = head[:, None] - (.75 + .35 * push) * span
    th = back + k["th"][:, None] * (np.pi - 2 * back) + 0 * s
    glow = np.broadcast_to((BLUE * (1 - push) + ICE * push), (N_BY, SEG, 3))
    bypass.update(polar(lane(BY_IN, BY_OUT, k["u"][:, None], s), th, s), (.011 + .007 * push) * on * np.ones(N_BY), glow)
    # Core air: cool and blue until the fire, then orange.
    lit = ease(t, C["ignite"], C["ignite"] + .5)
    on = between(t, C["around"] - 1.3, C["around"] + .2) * .5 + between(t, C["squeeze"] - .7, END + 1)
    on *= 1 - .55 * between(t, SHOTS["turbine"][0], SHOTS["turbine"][1])
    k = seed["core"]
    head = -1.2 + 8.4 * ((k["p"] + t * .26 * k["v"]) % 1)
    s = head[:, None] - .42 * span
    th = k["th"][:, None] * 2 * np.pi + .5 * np.interp(s, [1.4, 2.9], [0, 1])
    hot = np.interp(s, [3.05, 3.3, 5.0, 7.0], [0, 1, .75, .35])[..., None] * lit
    warm = np.interp(s, [1.5, 2.9], [0, 1])[..., None]
    cool = BLUE * (1 - warm) + np.array((.45, .55, .95)) * warm
    core.update(polar(lane(CORE_IN, CORE_OUT, k["u"][:, None], s), th, s), .0085 * on * np.ones(N_CORE),
                cool * (1 - hot) + np.array((1.6, .42, .05)) * hot)
    # Fuel spray, turning to flame at the ignition word.
    on = between(t, C["fuel"], SHOTS["turbine"][0])
    k = seed["fuel"]
    q = (k["p"] + t * 1.9 * k["v"]) % 1
    s = 3.13 + .46 * (q[:, None] - .14 * span)
    th0 = np.array(nozzles)[np.arange(N_FUEL) % len(nozzles)][:, None]
    reach = np.maximum(s - 3.13, 0)
    th = th0 + (k["th"][:, None] - .5) * reach * 1.1
    r = .71 + (k["u"][:, None] - .5) * reach * .75
    fresh = np.array((1.0, .80, .40)) * .9
    fuel.update(polar(r, th, np.maximum(s, 3.13)), .0065 * on * (1 - .55 * lit) * np.ones(N_FUEL),
                np.broadcast_to(fresh * (1 - lit) + np.array((1.8, .7, .1)) * lit, (N_FUEL, SEG, 3)))


def cooling(t, angle):
    """Thin films of cooler air that leave the holes and hug the blades."""
    on = between(t, C["cool"] - .1, END, .5) * (1 - ease(t, SHOTS["finale"][0], SHOTS["finale"][0] + .4))
    b, r, tw = (np.array(x) for x in zip(*film_seeds))
    x = -.36 + .95 * span[None, :] * (.55 + .45 * np.sin(9 * t + 2.4 * np.arange(len(b)))[:, None] ** 2)
    y = -.16 * (1 - 4 * x * x) - np.sqrt(np.clip(.25 - x * x, 0, 1)) * 2 * (.75 - .45 * x) * .10 - .05
    u = (x * np.cos(tw)[:, None] - y * np.sin(tw)[:, None]) * HP_CHORD
    v = (x * np.sin(tw)[:, None] + y * np.cos(tw)[:, None]) * HP_CHORD
    th = 2 * np.pi * b[:, None] / HP_N + v / r[:, None] + angle
    film.update(polar(r[:, None] + 0 * u, th, HP_S + u), .0042 * on * np.ones(len(b)),
                np.broadcast_to(np.array((.10, .62, 1.0)), (len(b), SEG, 3)))


# ---------- light ----------
def area(loc, target, size, color, energy):
    ob = bpy.data.objects.new("area", bpy.data.lights.new("area", "AREA"))
    ob.location, ob.data.size, ob.data.color, ob.data.energy = loc, size, color, energy
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)
    return ob.data


area((-5, -6, 6), (0, 0, .8), 3.5, (1, .97, .92), 900)
area((6, -4, 2), (0, 0, 0), 2.5, (.55, .75, 1), 520)
area((0, 4, 8), (0, 0, 2), 3, (.7, .85, 1), 500).use_shadow = False
area((1, -7, -3), (0, 0, -.8), 3, (1, .85, .7), 240).use_shadow = False
glow_lights = []
for x, y in ((-.55, .05), (0, .45), (.55, .05), (0, -.35)):
    ob = bpy.data.objects.new("glow", bpy.data.lights.new("glow", "POINT"))
    ob.location, ob.data.color, ob.data.shadow_soft_size = (x, y, 3 - 3.55), (1, .36, .08), .15
    ob.data.use_shadow = False
    ob.data.use_custom_distance, ob.data.cutoff_distance = True, .75     # lights the burner, not the casing
    sc.collection.objects.link(ob)
    glow_lights.append(ob.data)
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
wt = world.node_tree                            # studio strip lights, only seen as reflections
co, sx = wt.nodes.new("ShaderNodeTexCoord"), wt.nodes.new("ShaderNodeSeparateXYZ")
wave, strip = wt.nodes.new("ShaderNodeTexWave"), wt.nodes.new("ShaderNodeValToRGB")
wave.inputs["Scale"].default_value, wave.inputs["Distortion"].default_value = .55, .6
e = strip.color_ramp.elements
e[0].position, e[0].color, e[1].position, e[1].color = .55, (.020, .028, .045, 1), .95, (.75, .85, 1, 1)
wt.links.new(co.outputs["Generated"], wave.inputs[0])
wt.links.new(wave.outputs[0], strip.inputs[0])
wt.links.new(strip.outputs[0], wt.nodes["Background"].inputs[0])
wt.nodes["Background"].inputs[1].default_value = .55

# ---------- camera: (start position, start target, end position, end target, fov) ----------
CAM = {
    "intro": ((2.5, -5.4, 7.0), (0, 0, 1.7), (1.2, -7.4, 4.6), (0, 0, .7), 44),
    "fan": ((1.0, -3.2, 5.9), (0, 0, 2.2), (.25, -2.1, 5.6), (0, -.05, 2.3), 46),
    "bypass": ((-.9, -8.6, 2.2), (0, 0, .1), (.9, -8.3, .9), (0, 0, -.15), 47),
    "compress": ((.75, -3.3, 2.3), (0, 0, 1.05), (.15, -2.5, .75), (0, 0, .50), 44),
    "burn": ((1.55, -2.7, .55), (.52, 0, -.36), (1.15, -1.75, .02), (.64, .05, -.42), 40),
    "turbine": ((.50, -2.15, -.42), (.02, -.50, -1.20), (.12, -1.60, -.62), (.03, -.62, -1.13), 36),
    "finale": ((-.9, -4.2, -.7), (0, 0, -.5), (2.5, -5.4, 7.0), (0, 0, 1.7), 44),
}
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.sensor_fit, cam.data.clip_start = "VERTICAL", .02
cam.data.shift_y = -.07                         # lifts the subject above the subtitles
sc.collection.objects.link(cam)
sc.camera = cam

# Slow down for the close look at the turbine blades.
rate = [(0, 60), (2, 85), (SHOTS["burn"][1] - .3, 85), (SHOTS["turbine"][0] + .1, 15), (SHOTS["turbine"][1], 15),
        (C["spin"], 60), (END, 105)]
spin = np.concatenate([[0], np.cumsum(np.interp(np.arange(TOTAL) / FPS, *zip(*rate)))]) / FPS


def pose(f):
    t = f / FPS
    shot = next(k for k, (s, e) in SHOTS.items() if t < e - 1e-6 or k == "finale")
    p0, q0, p1, q1, fov = CAM[shot]
    k = (t - SHOTS[shot][0]) / (SHOTS[shot][1] - SHOTS[shot][0])
    k = k * k * (3 - 2 * k) if shot == "finale" else .35 * k + .65 * k * k * (3 - 2 * k)
    pos = Vector(p0).lerp(Vector(p1), k)
    look = Vector(q0).lerp(Vector(q1), k)
    cam.location, cam.data.angle = pos, math.radians(fov)
    cam.rotation_euler = (look - pos).to_track_quat("-Z", "Y").to_euler()

    opened = ease(t, C["open"] - .1, C["open"] + 1.35) * (1 - ease(t, END - 1.5, END - .1))
    door_r.rotation_euler.z, door_l.rotation_euler.z = math.radians(128 * opened), math.radians(-128 * opened)
    ang = math.radians(float(spin[f]))
    for ob in low:
        ob.rotation_euler.z = ang
    for ob in high:
        ob.rotation_euler.z = ang * 1.2
    flow(t)
    cooling(t, ang * 1.2)

    lit = ease(t, C["ignite"] - .05, C["ignite"] + .35) * (1 - .75 * ease(t, END - 1.8, END - .3))
    burst = math.exp(-5 * (t - C["ignite"])) if t >= C["ignite"] else 0
    flicker = 1 + .12 * math.sin(23 * t) + .08 * math.sin(37 * t + 1)
    for i, (ob, (loc, amount_, strength)) in enumerate(fires):
        ob.hide_render = lit < .01
        loc.default_value[2] = 2.2 * t * (1 + .2 * i)
        loc.default_value[0] = 3.1 * i + .35 * t
        amount_.default_value = (.75, .95)[i] * lit
        strength.default_value = (2.6, 5)[i] * flicker + 8 * burst
    for li in glow_lights:
        li.energy = lit * (9 * flicker + 30 * burst)
    heat = .12 * lit + .88 * ease(t, C["melt"] - .5, C["melt"] + .5)
    heat *= 1 - .82 * ease(t, C["cool"] - .1, C["cool"] + 1.1)
    nickel_glow.default_value = 1.0 * heat
    copper_glow.default_value = .35 * lit * flicker
    holes_glow.default_value = 9 * between(t, C["cool"] - .5, SHOTS["finale"][0] + .3)
    run = ease(t, C["spin"] - .9, C["spin"] + .6)
    pulse_at.outputs[0].default_value = -1.6 + 4.4 * run
    amount.outputs[0].default_value = 3 * between(t, C["spin"] - .9, C["spin"] + .5, .3)


# ---------- render ----------
r = sc.render
r.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = a.samples
r.resolution_x, r.resolution_y = a.width, a.width * 16 // 9
r.film_transparent = True
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.image_settings.compression = 20
r.use_persistent_data = True
sc.view_settings.view_transform = "Khronos PBR Neutral"      # keeps hot colours saturated
sc.view_settings.exposure = -.35
os.makedirs(a.out, exist_ok=True)
for f in ([int(x) for x in a.frames.split(",")] if a.frames else range(TOTAL)):
    path = os.path.join(a.out, f"f_{f:04d}.png")
    if not a.frames and os.path.exists(path):
        continue
    pose(f)
    tmp = os.path.join(a.out, f"_partial_{os.getpid()}.png")
    r.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, path)
    print(f"FRAME {f} {time.time() - t0:.1f}s", flush=True)
