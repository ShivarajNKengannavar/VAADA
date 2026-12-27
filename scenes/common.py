"""Shared parts of the single-scene stories: arguments, materials, meshes, noise and the render loop."""
import argparse
import json
import math
import os
import sys
import time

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


def ease(x, lo, hi):
    x = min(1.0, max(0.0, (x - lo) / (hi - lo)))
    return x * x * (3 - 2 * x)


def between(t, on, off, soft=.35):
    return ease(t, on, on + soft) * (1 - ease(t, off, off + soft))


def shot_at(t):
    return next((k for k, (s, e) in SHOTS.items() if t < e - 1e-6), list(SHOTS)[-1])


def material(name, color, rough=.5, metallic=0.0, glow=None, strength=0.0, tint=False, bump=0.0, scale=5.0, coat=0.0):
    """tint=True takes the colour from the mesh's own "tint" attribute."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metallic
    b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = coat, .2
    b.inputs["Emission Color"].default_value = (*(glow or color), 1)
    b.inputs["Emission Strength"].default_value = strength
    if tint:
        at = t.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "tint"
        t.links.new(at.outputs["Color"], b.inputs["Base Color"])
        if strength:
            t.links.new(at.outputs["Color"], b.inputs["Emission Color"])
    if bump:
        n, k = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeBump")
        co = t.nodes.new("ShaderNodeTexCoord")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, 6
        k.inputs["Strength"].default_value = bump
        t.links.new(co.outputs["Object"], n.inputs["Vector"])
        t.links.new(n.outputs[0], k.inputs["Height"])
        t.links.new(k.outputs[0], b.inputs["Normal"])
    return m


def glowing(name, color, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    em, out = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    em.inputs[0].default_value, em.inputs[1].default_value = (*color, 1), strength
    t.links.new(em.outputs[0], out.inputs[0])
    return m


def link(ob):
    sc.collection.objects.link(ob)
    return ob


def mesh(name, verts, faces, mat, smooth=True, tint=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts, float).tolist(), [], faces)
    if mat:
        me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    ob = link(bpy.data.objects.new(name, me))
    if tint is not None:
        set_tint(ob, tint)
    return ob


def set_tint(ob, rgb):
    at = ob.data.attributes.get("tint") or ob.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
    rgb = np.asarray(rgb, np.float32).reshape(-1, 3)
    at.data.foreach_set("color", np.hstack([rgb, np.ones((len(rgb), 1), np.float32)]).ravel())


def move(ob, verts):
    ob.data.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    ob.data.update()


def grid_faces(n, m, flip=False):
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij")
    q = (i * m + j).ravel()
    f = np.stack([q, q + m, q + m + 1, q + 1], 1)
    return (f[:, ::-1] if flip else f).tolist()


def ball(name, mat, r=1.0, detail=3, bumpy=0.0, seed=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=r)
    ob = bpy.context.object
    ob.name = name
    if bumpy:
        v = np.array([x.co for x in ob.data.vertices])
        k = np.random.default_rng(seed).normal(0, 5 / r, (9, 3))
        ob.data.vertices.foreach_set("co", (v * (1 + bumpy * np.sin(v @ k.T + np.arange(9)).sum(1) / 3)[:, None]).ravel())
    ob.data.materials.append(mat)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    return ob


def copy_of(ob):
    return link(bpy.data.objects.new(ob.name, ob.data))


def noise2(x, y, seed=0):
    """Smooth gradient noise, about -1..1."""
    angle = np.random.default_rng(seed).uniform(0, 2 * np.pi, (256, 256))
    gx, gy = np.cos(angle), np.sin(angle)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i, y - j

    def corner(a_, b_):
        u, v = (i + a_) & 255, (j + b_) & 255
        return gx[u, v] * (fx - a_) + gy[u, v] * (fy - b_)
    sx, sy = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    top = corner(0, 0) * (1 - sx) + corner(1, 0) * sx
    return 1.5 * (top * (1 - sy) + (corner(0, 1) * (1 - sx) + corner(1, 1) * sx) * sy)


def fbm(x, y, octaves=6, seed=0, ridged=False):
    total, size = 0, 1.0
    for k in range(octaves):
        n = noise2(x * 2 ** k + 17.3 * k, y * 2 ** k - 9.1 * k, seed + k)
        total = total + size * ((1 - np.abs(n) * 1.6) if ridged else n)
        size *= .5
    return total / 2


def light(kind, loc, target, color, energy, size=1.0, shadow=True):
    ob = link(bpy.data.objects.new("light", bpy.data.lights.new("light", kind)))
    ob.location, ob.data.color, ob.data.energy, ob.data.use_shadow = loc, color, energy, shadow
    if kind == "AREA":
        ob.data.size = size
    elif kind == "SUN":
        ob.data.angle = size
    else:
        ob.data.shadow_soft_size = size
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


cam = link(bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")))
cam.data.sensor_fit = "VERTICAL"
sc.camera = cam


def aim(pos, look, fov, roll=0.0):
    pos, look = Vector(pos), Vector(look)
    cam.location, cam.data.angle = pos, math.radians(fov)
    q = (look - pos).to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    if roll:
        cam.rotation_euler.rotate_axis("Z", math.radians(roll))


def fly(path, t):
    """path: shot -> (from, look at, to, look at, fov). Eased travel over each shot."""
    k = shot_at(t)
    p0, q0, p1, q1, fov = path[k]
    x = (t - SHOTS[k][0]) / (SHOTS[k][1] - SHOTS[k][0])
    x = .35 * x + .65 * x * x * (3 - 2 * x)
    aim(Vector(p0).lerp(Vector(p1), x), Vector(q0).lerp(Vector(q1), x), fov)
    return k, x


def is_blank(path):
    """A graphics driver that has run out of memory saves empty, fully see-through pictures without any error."""
    im = bpy.data.images.load(path)
    px = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px[3::4].max() == 0


def render_all(pose, transparent=True, exposure=-.2):
    r = sc.render
    r.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = a.samples
    r.resolution_x, r.resolution_y = a.width, a.width * 16 // 9
    r.film_transparent = transparent
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    r.image_settings.compression = 20
    r.use_persistent_data = True
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.view_settings.exposure = exposure
    os.makedirs(a.out, exist_ok=True)
    for f in ([int(x) for x in a.frames.split(",")] if a.frames else range(TOTAL)):
        path = os.path.join(a.out, f"f_{f:04d}.png")
        if not a.frames and os.path.exists(path):
            continue
        pose(f / FPS)
        tmp = os.path.join(a.out, f"_partial_{os.getpid()}.png")
        r.filepath = tmp
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        if is_blank(tmp):
            print(f"BLANK {f}: the graphics driver gave up", flush=True)
            os.remove(tmp)
            os._exit(3)                              # blender_run.py starts Blender again from this frame
        os.replace(tmp, path)
        print(f"FRAME {f} {time.time() - t0:.1f}s", flush=True)
