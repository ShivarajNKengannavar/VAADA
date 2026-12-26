"""Transparent, seamlessly looping frames of an astronaut falling on their back, limbs trailing.

blender -b --factory-startup -P astronaut.py -- --out DIR [--frames 0,40] [--size 560]
"""
import argparse
import math
import os
import sys
import time

import bpy
from mathutils import Euler, Matrix, Vector

p = argparse.ArgumentParser()
p.add_argument("--out", required=True)
p.add_argument("--frames", default="")
p.add_argument("--size", type=int, default=560)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
LOOP = 150                       # frames in the loop; same as fall.py

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def material(name, color, rough, metallic=0.0, folds=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if folds:
        co = t.nodes.new("ShaderNodeTexCoord")
        n = t.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 5, 3
        n.inputs["Distortion"].default_value = 1.2
        bump = t.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = folds, .05
        t.links.new(co.outputs["Object"], n.inputs["Vector"])
        t.links.new(n.outputs[0], bump.inputs["Height"])
        t.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


suit = material("suit", (.80, .80, .78), .75, folds=.55)
trim = material("trim", (.75, .16, .04), .6)
grey = material("grey", (.16, .17, .19), .6)
visor = material("visor", (.95, .55, .16), .10, 1.0)
body = bpy.data.objects.new("body", None)
sc.collection.objects.link(body)


def add(op, mat, scale=(1, 1, 1), loc=(0, 0, 0), bevel=0, **kw):
    op(location=(0, 0, 0), **kw)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    ob.data.transform(Matrix.Diagonal((*scale, 1)))
    ob.location = loc
    ob.parent = body
    if bevel:
        mod = ob.modifiers.new("b", "BEVEL")
        mod.width, mod.segments = bevel, 5
        ob.modifiers.new("n", "WEIGHTED_NORMAL")
    return ob


ball, cyl = bpy.ops.mesh.primitive_uv_sphere_add, bpy.ops.mesh.primitive_cylinder_add
ring, cube = bpy.ops.mesh.primitive_torus_add, bpy.ops.mesh.primitive_cube_add
fine = dict(segments=48, ring_count=24)
# Head is +Y, front is +Z.
add(ball, suit, (.185, .185, .185), (0, .46, 0), radius=1, **fine)
add(ball, visor, (.150, .130, .120), (0, .465, .085), radius=1, **fine)
add(ring, grey, (1, .87, 1), (0, .465, .105), major_radius=.140, minor_radius=.016, major_segments=48)
add(ball, suit, (.215, .27, .165), (0, .13, 0), radius=1, **fine)
add(ball, suit, (.185, .15, .150), (0, -.10, 0), radius=1, **fine)
add(cube, suit, (.17, .22, .09), (0, .14, -.18), bevel=.05, size=2)
add(cube, grey, (.085, .060, .030), (0, .13, .165), bevel=.015, size=2)
for x, m in ((-.04, trim), (0, visor), (.04, suit)):
    add(ball, m, (.013, .013, .010), (x, .145, .197), radius=1, segments=12, ring_count=8)


def capsule(mat, r1, r2):
    """A tapered tube along +Z with unit length, plus a ball for its far end."""
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r1, radius2=r2, depth=1, end_fill_type="NOTHING",
                                    location=(0, 0, 0))
    tube = bpy.context.object
    tube.data.transform(Matrix.Translation((0, 0, .5)))
    tube.data.materials.append(mat)
    for poly in tube.data.polygons:
        poly.use_smooth = True
    tube.parent = body
    return tube, add(ball, mat, (r2, r2, r2), radius=1, segments=32, ring_count=16)


limbs = []
for side in (-1, 1):
    for kind in ("arm", "leg"):
        r = (.080, .066, .058) if kind == "arm" else (.105, .084, .072)
        start = add(ball, suit, (r[0],) * 3, radius=1, segments=32, ring_count=16)
        band = add(ring, trim, major_radius=(r[1] + r[2]) / 2 + .004, minor_radius=.011, major_segments=32)
        end = add(ball, grey, (.062, .062, .075) if kind == "arm" else (.078, .125, .078), radius=1,
                  segments=32, ring_count=16)
        limbs.append((side, kind, start, capsule(suit, r[0], r[1]), capsule(suit, r[1], r[2]), band, end))


def place(ob, at, direction=None, length=1.0):
    ob.matrix_parent_inverse = Matrix()
    q = direction.to_track_quat("Z", "Y") if direction else Euler((0, 0, 0)).to_quaternion()
    ob.matrix_basis = Matrix.LocRotScale(at, q, (1, 1, length))


def pose(f):
    w = 2 * math.pi * f / LOOP      # whole cycles only, so the loop has no seam
    for side, kind, start, upper, lower, band, end in limbs:
        ph = 1.3 * side + (.8 if kind == "leg" else 0)
        s1, s2 = math.sin(2 * w + ph), math.sin(3 * w + 1.7 * ph)
        if kind == "arm":
            p0, l1, l2 = Vector((.20 * side, .27, .0)), .27, .26
            d1 = Vector((side * (.85 + .10 * s2), .30 + .30 * s1, .50 + .18 * s2))
            d2 = Vector((side * (.45 + .15 * s1), .50 + .35 * s2, .75 + .15 * s1))
        else:
            p0, l1, l2 = Vector((.105 * side, -.18, .0)), .33, .33
            d1 = Vector((side * (.38 + .08 * s2), -.78, .45 + .25 * s1))
            d2 = Vector((side * (.16 + .08 * s1), -.70 + .15 * s2, .42 + .28 * s2))
        d1.normalize()
        d2.normalize()
        p1, p2 = p0 + d1 * l1, p0 + d1 * l1 + d2 * l2
        place(start, p0)
        place(upper[0], p0, d1, l1)
        place(upper[1], p1)
        place(lower[0], p1, d2, l2)
        place(lower[1], p2)
        place(band, p1 + d2 * l2 * .55, d2)
        place(end, p2 + d2 * .055, d2)
    body.rotation_euler = (.22 * math.sin(w) - .10, .24 * math.sin(w + 1.1), .12 * math.sin(2 * w))


def area(name, loc, size, color, energy):
    ob = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    ob.location, ob.data.size, ob.data.color, ob.data.energy = loc, size, color, energy
    ob.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)


area("key", (-2.2, 2.0, 3.0), 1.6, (1, .97, .92), 190)
area("rim", (2.6, .6, -.6), 1.4, (.85, .92, 1), 120)
area("bounce", (0, -1.5, -2.5), 3.0, (1, .80, .60), 45)
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.20, .18, .16, 1)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.location = (0, -1.5, 4.2)
cam.rotation_euler = (Vector((0, 0, .1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.angle = math.radians(24)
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
for f in ([int(x) for x in a.frames.split(",")] if a.frames else range(LOOP)):
    path = os.path.join(a.out, f"a_{f:04d}.png")
    if not a.frames and os.path.exists(path):
        continue
    pose(f)
    tmp = os.path.join(a.out, f"_partial_{os.getpid()}.png")
    r.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, path)
    print(f"FRAME {f} {time.time() - t0:.1f}s", flush=True)
