"""Transparent frames of a falling probe: a simple stand-in for Galileo's descent module.

blender -b --factory-startup -P probe.py -- --timing timing.json --out DIR [--frames 0,60] [--size 480]
Frame 0 is the start of the "probe" shot. It tumbles gently, then glows and crumples in "deep".
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--timing", required=True)
p.add_argument("--out", required=True)
p.add_argument("--frames", default="")
p.add_argument("--size", type=int, default=480)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
timing = json.load(open(a.timing))
FPS = timing["fps"]
shots = {s["shot"]: s for s in timing["shots"]}
START = shots["probe"]["start"]
C = {k: v - START for k, v in timing["cues"].items()}
TOTAL = int((C["vapor"] + 1.0) * FPS) + 2
FLASH = timing["flashes"][-1] - START

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def ease(x, lo, hi):
    x = min(1.0, max(0.0, (x - lo) / (hi - lo)))
    return x * x * (3 - 2 * x)


def metal(name, color, rough, metallic):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Emission Color"].default_value = (1, .20, .025, 1)
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 9, 4
    span = t.nodes.new("ShaderNodeMapRange")
    span.inputs["To Min"].default_value, span.inputs["To Max"].default_value = rough - .12, rough + .18
    bump = t.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .25, .02
    t.links.new(noise.outputs[0], span.inputs[0])
    t.links.new(span.outputs[0], b.inputs["Roughness"])
    t.links.new(noise.outputs[0], bump.inputs["Height"])
    t.links.new(bump.outputs[0], b.inputs["Normal"])
    return m, b


gold, gold_b = metal("gold", (.70, .43, .15), .32, .9)
steel, steel_b = metal("steel", (.55, .57, .60), .36, .9)
black, black_b = metal("black", (.045, .045, .05), .55, .2)
probe = bpy.data.objects.new("probe", None)
sc.collection.objects.link(probe)


def part(op, mat, loc, rot=(0, 0, 0), scale=(1, 1, 1), **kw):
    op(location=loc, rotation=rot, **kw)
    ob = bpy.context.object
    ob.scale = scale
    for poly in ob.data.polygons:
        poly.use_smooth = op is not cyl or len(poly.vertices) == 4
    ob.data.materials.append(mat)
    ob.parent = probe


cyl, ball = bpy.ops.mesh.primitive_cylinder_add, bpy.ops.mesh.primitive_uv_sphere_add
ring = bpy.ops.mesh.primitive_torus_add
part(ball, gold, (0, 0, 0), scale=(1, 1, .74), radius=.40, segments=64, ring_count=32)
part(ring, steel, (0, 0, 0), major_radius=.42, minor_radius=.032, major_segments=72)
part(ring, steel, (0, 0, .20), major_radius=.285, minor_radius=.014, major_segments=64)
part(cyl, steel, (0, 0, .30), radius=.20, depth=.09, vertices=48)
part(cyl, black, (0, 0, .35), radius=.15, depth=.05, vertices=48)
part(cyl, steel, (0, 0, .46), radius=.014, depth=.24, vertices=12)
part(ball, steel, (0, 0, .58), radius=.028, segments=16, ring_count=8)
for i in range(12):
    th = i * math.pi / 6
    part(cyl, steel, (.42 * math.cos(th), .42 * math.sin(th), .03), radius=.014, depth=.03, vertices=10)
for i in range(6):
    th = i * math.pi / 3 + .3
    part(cyl, black if i % 2 else steel, (.31 * math.cos(th), .31 * math.sin(th), .185),
         rot=(0, .85, th), radius=.052, depth=.07, vertices=24)


def area(name, loc, size, color):
    ob = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    ob.location, ob.data.size, ob.data.color = loc, size, color
    ob.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)
    return ob.data


key = area("key", (-1.8, 1.4, 2.4), 1.6, (.72, .83, 1))
rim = area("rim", (2.2, 1.2, .5), 1.2, (.60, .72, 1))
under = area("under", (.3, -.6, -2.2), 2.5, (1, .33, .07))
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.045, .05, .07, 1)

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.location = (0, -2.35, 2.75)
cam.rotation_euler = (Vector((0, 0, .06)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.angle = math.radians(23)
sc.collection.objects.link(cam)
sc.camera = cam

r = sc.render
r.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = 16
r.resolution_x = r.resolution_y = a.size
r.film_transparent = True
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.use_persistent_data = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
os.makedirs(a.out, exist_ok=True)
for f in ([int(x) for x in a.frames.split(",")] if a.frames else range(TOTAL)):
    path = os.path.join(a.out, f"p_{f:04d}.png")
    if not a.frames and os.path.exists(path):
        continue
    t = f / FPS
    fl = sum(w * math.exp(-(t - FLASH - o) * 10) for o, w in ((0, .5), (.12, 1), (.33, .5)) if t >= FLASH + o)
    k = C["crush"]                   # buckles in three jerks, then heats up
    crush = .4 * ease(t, k, k + .10) + .3 * ease(t, k + .13, k + .24) + .3 * ease(t, k + .31, k + .50)
    burn = ease(t, C["heat"] - .15, C["heat"] + .7)
    wobble = .06 * math.exp(-5 * (t - k)) * math.sin(38 * t) if t >= k else 0
    probe.scale = (1 - .30 * crush + wobble, 1 - .10 * crush - wobble, 1 - .45 * crush)
    probe.rotation_euler = (.16 * math.sin(1.1 * t) + .5 * crush, .20 * math.sin(.8 * t + 1), .55 * t)
    for b in (gold_b, steel_b, black_b):
        b.inputs["Emission Strength"].default_value = 1.3 * burn ** 2
    key.energy, rim.energy, under.energy = 130 + 900 * fl, 60 + 500 * fl, 10 + 260 * burn
    tmp = os.path.join(a.out, f"_partial_{os.getpid()}.png")
    r.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, path)
    print(f"FRAME {f} {time.time() - t0:.1f}s", flush=True)
