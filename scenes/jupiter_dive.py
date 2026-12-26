"""Jupiter dive shot. Fully procedural, no external assets.

blender -b --factory-startup -P jupiter_dive.py -- --out DIR [--frames 1,60,120]
        [--width 720] [--samples 48] [--threads 6] [--gpu]
Without --frames, all frames are rendered; frames already on disk are skipped.
"""
import argparse
import math
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

p = argparse.ArgumentParser()
p.add_argument("--out", required=True)
p.add_argument("--frames", default="")
p.add_argument("--width", type=int, default=720)
p.add_argument("--samples", type=int, default=48)
p.add_argument("--threads", type=int, default=6)
p.add_argument("--gpu", action="store_true")
p.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
p.add_argument("--no-blur", action="store_true")
p.add_argument("--move", choices=["plunge", "pullback"], default="plunge")
p.add_argument("--total", type=int, default=120, help="length of the move in frames")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

FPS, TOTAL = 24, a.total

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


class Nodes:
    """Small helper for building shader node trees."""

    def __init__(self, tree):
        self.t = tree
        self.t.nodes.clear()

    def add(self, kind, inputs=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n

    def math(self, op, x, y=0.0):
        return self.add("ShaderNodeMath", {0: x, 1: y}, operation=op).outputs[0]

    def vmath(self, op, x, y):
        return self.add("ShaderNodeVectorMath", {0: x, 1: y}, operation=op).outputs[0]

    def noise(self, vec, scale, detail, distortion=0.0, rough=0.55):
        return self.add("ShaderNodeTexNoise", {
            "Vector": vec, "Scale": scale, "Detail": detail,
            "Roughness": rough, "Distortion": distortion}).outputs[0]

    def remap(self, x, lo, hi, to_lo=0.0, to_hi=1.0):
        return self.add("ShaderNodeMapRange", {
            "Value": x, "From Min": lo, "From Max": hi,
            "To Min": to_lo, "To Max": to_hi},
            interpolation_type="SMOOTHSTEP").outputs[0]

    def mix(self, fac, c1, c2, blend="MIX"):
        return self.add("ShaderNodeMixRGB", {0: fac, 1: c1, 2: c2},
                        blend_type=blend).outputs[0]


def sphere(name, radius):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=radius)
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_smooth()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    ob.data.materials.append(mat)
    return Nodes(mat.node_tree)


# ---------- planet ----------
n = sphere("Jupiter", 1.0)
P = n.add("ShaderNodeTexCoord").outputs["Object"]
z = n.add("ShaderNodeSeparateXYZ", {0: P}).outputs[2]

# Storm: distance from a point on the southern hemisphere, stretched east-west.
storm_c = Vector((0.16, -0.93, -0.33)).normalized()
d = n.vmath("SUBTRACT", P, tuple(storm_c))
d = n.vmath("MULTIPLY", d, (1.0, 1.0, 1.9))
dist = n.add("ShaderNodeVectorMath", {0: d}, operation="LENGTH").outputs["Value"]
wob = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(P, 14, 6, 1.0), 0.5), 0.07)
dist = n.math("ADD", dist, wob)

# Bands: latitude pushed around by turbulence stretched along the wind.
big = n.noise(n.vmath("MULTIPLY", P, (2.2, 2.2, 9.0)), 1.6, 8, 1.2)
fine = n.noise(n.vmath("MULTIPLY", P, (6.0, 6.0, 15.0)), 2.4, 7, 0.9, 0.55)
lat = n.math("ADD", z, n.math("MULTIPLY", n.math("SUBTRACT", big, 0.5), 0.17))
lat = n.math("ADD", lat, n.math("MULTIPLY", n.math("SUBTRACT", fine, 0.5), 0.09))
ramp = n.add("ShaderNodeValToRGB", {0: n.remap(lat, -1.0, 1.0)})
stops = [
    (0.00, (.20, .17, .16)), (0.10, (.34, .27, .22)), (0.19, (.62, .50, .38)),
    (0.25, (.38, .22, .13)), (0.31, (.80, .70, .56)), (0.37, (.55, .30, .16)),
    (0.42, (.33, .14, .07)), (0.46, (.84, .74, .60)), (0.52, (.92, .85, .73)),
    (0.57, (.78, .58, .38)), (0.61, (.36, .15, .07)), (0.67, (.58, .33, .18)),
    (0.72, (.84, .73, .57)), (0.79, (.46, .31, .21)), (0.87, (.60, .50, .41)),
    (1.00, (.22, .19, .19)),
]
els = ramp.color_ramp.elements
els[0].position, els[1].position = stops[0][0], stops[-1][0]
els[0].color, els[1].color = (*stops[0][1], 1), (*stops[-1][1], 1)
for pos, col in stops[1:-1]:
    els.new(pos).color = (*col, 1)

streak = n.remap(fine, 0.3, 0.7, 0.62, 1.25)
grey = n.add("ShaderNodeCombineXYZ", {0: streak, 1: streak, 2: streak}).outputs[0]
col = n.mix(1.0, ramp.outputs[0], grey, "MULTIPLY")
col = n.mix(n.remap(dist, 0.36, 0.25, 0, 0.8), col, (.88, .78, .64, 1))
# Spiral arms: angle around the storm centre plus distance, broken up by noise.
sx = n.add("ShaderNodeSeparateXYZ", {0: d})
angle = n.math("ARCTAN2", sx.outputs[2], sx.outputs[0])
curl = n.noise(P, 20, 8, 2.5, 0.6)
swirl = n.math("SINE", n.math("ADD", n.math("MULTIPLY", angle, 2.0),
                              n.math("ADD", n.math("MULTIPLY", dist, 48.0),
                                     n.math("MULTIPLY", curl, 13.0))))
red = n.mix(n.remap(swirl, -1.3, 1.3), (.43, .15, .075, 1), (.62, .29, .17, 1))
col = n.mix(n.remap(dist, 0.25, 0.19), col, red)

# Relief, so the cloud tops catch the light close up.
micro = n.noise(P, 26, 6, 0.3, 0.5)
height = n.math("ADD", n.math("MULTIPLY", fine, 0.6), n.math("MULTIPLY", micro, 0.4))
bump = n.add("ShaderNodeBump", {"Strength": 0.18, "Distance": 0.02, "Height": height})
bsdf = n.add("ShaderNodeBsdfDiffuse", {"Color": col, "Normal": bump.outputs[0]})
n.add("ShaderNodeOutputMaterial", {0: bsdf.outputs[0]})

# ---------- thin haze on the limb ----------
n = sphere("Haze", 1.012)
bpy.data.materials["Haze"].surface_render_method = "BLENDED"
facing = n.add("ShaderNodeLayerWeight", {"Blend": 0.5}).outputs["Facing"]
# Densest at the planet's edge (facing = 0.847 for this shell), fading to nothing outside.
fac = n.math("MULTIPLY", n.math("POWER", n.math("DIVIDE", facing, 0.847), 7.0), 0.55)
fac = n.math("MULTIPLY", fac, n.remap(facing, 1.0, 0.84))
haze = n.add("ShaderNodeBsdfDiffuse", {"Color": (.80, .72, .66, 1)})
clear = n.add("ShaderNodeBsdfTransparent")
mix = n.add("ShaderNodeMixShader", {0: fac, 1: clear.outputs[0], 2: haze.outputs[0]})
n.add("ShaderNodeOutputMaterial", {0: mix.outputs[0]})

# ---------- stars ----------
world = bpy.data.worlds.new("Space")
sc.world = world
world.use_nodes = True
n = Nodes(world.node_tree)
gen = n.add("ShaderNodeTexCoord").outputs["Generated"]
vor = n.add("ShaderNodeTexVoronoi", {"Vector": gen, "Scale": 130.0})
star = n.remap(vor.outputs["Distance"], 0.085, 0.02)
rnd = n.add("ShaderNodeSeparateXYZ", {0: vor.outputs["Color"]}).outputs[0]
strength = n.math("MULTIPLY", star, n.math("MULTIPLY", n.math("POWER", rnd, 5.0), 3.0))
bg = n.add("ShaderNodeBackground", {"Color": (.9, .94, 1, 1), "Strength": strength})
n.add("ShaderNodeOutputWorld", {0: bg.outputs[0]})

# ---------- sun ----------
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4.6
sun.data.angle = 0.009
sun.data.color = (1.0, .95, .88)
sun.rotation_euler = Vector((0.80, 0.62, -0.28)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)

# ---------- camera: slow approach, then a dive that levels out at the clouds ----------
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.sensor_fit = "VERTICAL"
cam.data.clip_start = 0.001
sc.collection.objects.link(cam)
sc.camera = cam
cam.rotation_mode = "QUATERNION"


def look(direction, up):
    """Rotation looking along direction with the given up vector."""
    back = -direction.normalized()
    right = up.cross(back).normalized()
    return Matrix((right, back.cross(right), back)).transposed().to_quaternion()


prev = None
for f in range(1, TOTAL + 1):
    t = (f - 1) / (TOTAL - 1)
    if a.move == "plunge":           # drifts closer, then accelerates into the cloud tops
        e = .16 * t + .84 * t ** 2.6
    else:                            # pulls back and settles on the whole planet
        e = .86 * (1 - t) ** 2.4
    radius = 1.0 + 4.3 * (0.05 / 4.3) ** e
    az, el = math.radians(-16 + 20 * e), math.radians(12 - 20 * e)
    pos = radius * Vector((math.sin(az) * math.cos(el),
                           -math.cos(az) * math.cos(el), math.sin(el)))
    q = look(-pos, Vector((0.10 * e, 0, 1)))
    if prev:
        q.make_compatible(prev)
    prev = q.copy()
    cam.location, cam.rotation_quaternion = pos, q
    cam.data.angle = math.radians(42 + 16 * e)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
    cam.data.keyframe_insert("lens", frame=f)
# ---------- render ----------
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = a.width, a.width * 16 // 9
r.fps = FPS
r.image_settings.file_format = "PNG"
r.use_persistent_data = True
r.use_motion_blur = not a.no_blur
r.motion_blur_shutter = 0.4
sc.frame_start, sc.frame_end = 1, TOTAL
c = sc.cycles
c.samples = a.samples
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.03
c.use_denoising = True
c.max_bounces = 3
c.transparent_max_bounces = 4
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"

if a.engine == "eevee":
    r.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = a.samples
elif a.gpu:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            c.device = "GPU"
            break
    else:
        sys.exit("No GPU found")
else:
    r.threads_mode = "FIXED"
    r.threads = a.threads

os.makedirs(a.out, exist_ok=True)
frames = [int(x) for x in a.frames.split(",")] if a.frames else range(1, TOTAL + 1)
for f in frames:
    path = os.path.join(a.out, f"f_{f:04d}.png")
    if not a.frames and os.path.exists(path):
        continue
    sc.frame_set(f)
    tmp = os.path.join(a.out, f"_partial_{os.getpid()}.png")
    r.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, path)
    print(f"FRAME {f} {time.time() - t0:.1f}s", flush=True)
