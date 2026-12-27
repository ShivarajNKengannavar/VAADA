"""How a deep groove ball bearing is put together (the Conrad method). Everything follows the word times.

blender -b --factory-startup -P bearing.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
The bearing faces the camera on the -Y side; its axis runs along Y. The sizes are chosen so that the trick really
works: the gap between the rings is narrower than a ball, but wide enough once the inner ring is pushed aside.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

PITCH, B, N, HALF = 2.2, .46, 8, .68                    # ball circle, ball radius, number of balls, half width of the rings
IN_R, OUT_R = PITCH - .55 * B, PITCH + .55 * B           # the shoulders
SHIFT = OUT_R - IN_R                                     # how far the inner ring can move before it touches
BORE, RIM = 1.12, 3.30
assert OUT_R - IN_R < 2 * B < OUT_R - IN_R + SHIFT
FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))

ring_m = material("ring", (.80, .85, .93), .33, 1.0)
blue_m = material("blue", (.045, .22, .80), .30, .85, coat=.6)
groove_m = material("groove", (.62, .70, .82), .12, 1.0)
ball_m = material("ball", (.93, .95, 1.0), .055, 1.0)
brass = material("brass", (1.0, .60, .17), .24, 1.0)
ink = material("ink", (.012, .016, .03), .5)


# ---------- the rings ----------
def turned(name, prof, mats, body, m=160):
    """Spin a closed (radius, y) outline around the axis. mats gives a material number for every edge."""
    prof, q = np.asarray(prof, float), np.linspace(0, 2 * np.pi, m, endpoint=False)
    n = len(prof)
    v = np.stack([np.outer(prof[:, 0], np.cos(q)), np.repeat(prof[:, 1:2], m, 1), np.outer(prof[:, 0], np.sin(q))], -1)
    faces = [(i * m + k, i * m + (k + 1) % m, ((i + 1) % n) * m + (k + 1) % m, ((i + 1) % n) * m + k) for i in range(n) for k in range(m)]
    ob = mesh(name, v.reshape(-1, 3), faces, body)
    ob.data.materials.append(groove_m)
    ob.data.polygons.foreach_set("material_index", np.repeat(mats, m).tolist())
    ob.data.set_sharp_from_angle(angle=math.radians(28))
    return ob


g = np.linspace(-1, 1, 15) * math.asin(.86)
arc = 1.03 * B * np.stack([np.cos(g), np.sin(g)], -1)
C_ = .07                                                  # chamfer
outer_prof = [(OUT_R + C_ * .6, -HALF), (OUT_R, -HALF + C_)] + [(max(OUT_R, PITCH + a_), b_) for a_, b_ in arc] + \
             [(OUT_R, HALF - C_), (OUT_R + C_ * .6, HALF), (RIM - C_, HALF), (RIM, HALF - C_), (RIM, -HALF + C_), (RIM - C_, -HALF)]
inner_prof = [(IN_R - C_ * .6, -HALF), (IN_R, -HALF + C_)] + [(min(IN_R, PITCH - a_), b_) for a_, b_ in arc] + \
             [(IN_R, HALF - C_), (IN_R - C_ * .6, HALF), (BORE + C_, HALF), (BORE, HALF - C_), (BORE, -HALF + C_), (BORE + C_, -HALF)]
mats = [0] + [1] * 16 + [0] * 6
outer, inner = turned("outer", outer_prof, mats, ring_m), turned("inner", inner_prof, mats, blue_m)


def engrave(text, radius, size, start, parent, spread):
    """Letters around the face of a ring, dark like laser marking."""
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        cu = bpy.data.curves.new("mark", "FONT")
        cu.body, cu.font, cu.size, cu.align_x, cu.align_y = ch, FONT, size, "CENTER", "CENTER"
        cu.materials.append(ink)
        ob, q = link(bpy.data.objects.new("mark", cu)), start - i * spread
        ob.location = (radius * math.cos(q), -HALF - .004, radius * math.sin(q))
        ob.rotation_euler = (math.pi / 2, math.pi / 2 - q, 0)
        ob.parent = parent


mid_out, mid_in = (OUT_R + RIM) / 2, (BORE + IN_R) / 2
engrave("VAADA EXPLAINS", mid_out, .36, math.radians(90 + 6.5 * 6.4), outer, math.radians(6.4))
engrave("608 VX", mid_in, .30, math.radians(90 + 2.5 * 13), inner, math.radians(13))
for k in range(1, 6):
    q = math.radians(90 + 60 * k)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.055, depth=.012, location=(mid_in * math.cos(q), -HALF, mid_in * math.sin(q)), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(ink)
    bpy.context.object.parent = inner

# ---------- balls and cage ----------
first = ball("ball", ball_m, B, 5)
balls = [first] + [copy_of(first) for _ in range(N - 1)]
spare = copy_of(first)
STEP = 2 * np.pi / N
EVEN = (np.arange(N) - (N - 1) / 2) * STEP                # angles from the top, clockwise
PACKED = (np.arange(N) - (N - 1) / 2) * 2 * math.asin(B / PITCH) * 1.005
ORDER = [0, 7, 1, 6, 2, 5, 3, 4]                          # the outermost places are filled first


def cage_half(side):
    m = 720
    q = np.linspace(0, 2 * np.pi, m, endpoint=False)
    near = (q - EVEN[0] + STEP / 2) % STEP - STEP / 2
    y = np.sqrt(np.clip((1.10 * B) ** 2 - (PITCH * near) ** 2, 0, None))
    y = np.maximum(y, .028)
    kernel = np.hanning(13) / np.hanning(13).sum()
    y = np.convolve(np.concatenate([y[-6:], y, y[:6]]), kernel, "valid")
    rows = []
    for r_, lift in ((-.15, 0), (-.15, .05), (.15, .05), (.15, 0)):
        rows.append(np.stack([(PITCH + r_) * np.sin(q), side * (y + lift), (PITCH + r_) * np.cos(q)], -1))
    v = np.stack(rows)
    faces = [(i * m + k, i * m + (k + 1) % m, ((i + 1) % 4) * m + (k + 1) % m, ((i + 1) % 4) * m + k) for i in range(4) for k in range(m)]
    ob = mesh("cage", v.reshape(-1, 3), faces, brass)
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    for a_ in EVEN + STEP / 2:                            # rivets between the balls
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=.075, location=(PITCH * math.sin(a_), side * .08, PITCH * math.cos(a_)))
        rivet = bpy.context.object
        rivet.scale = (1, .6, 1)
        rivet.data.materials.append(brass)
        rivet.data.polygons.foreach_set("use_smooth", [True] * len(rivet.data.polygons))
        rivet.parent = ob
    return ob


cages = [cage_half(-1), cage_half(1)]

# ---------- a glowing shape that marks the space between the rings ----------
glow_m = glowing("space", (1, .1, .05), 1.6)
MS = 160
space = mesh("space", np.zeros((MS * 2, 3)), grid_faces(MS, 2), glow_m, smooth=False)


def mark_space(e, reach, y=-HALF - .03):
    """Fill between the shoulders within +-reach of the top, with the inner ring e lower than the middle."""
    q = np.linspace(-reach, reach, MS)
    d = np.stack([np.sin(q), 0 * q, np.cos(q)], -1)
    low = -e * np.cos(q) + np.sqrt(IN_R ** 2 - (e * np.sin(q)) ** 2)
    mid, half = (low + OUT_R) / 2, (OUT_R - low - .04) / 2 * np.sqrt(np.clip(1 - (q / reach) ** 6, 0, 1))      # rounded ends
    pts = np.stack([d * (mid - half)[:, None], d * (mid + half)[:, None]], 1)
    pts[..., 1] = y
    move(space, pts.reshape(-1, 3))


# ---------- what happens when ----------
def speed(t):
    return 2.3 * (1 - ease(t, C["try"] - .5, C["try"] + .3)) + 5.2 * ease(t, C["spin"] - .3, C["spin"] + 1.2)


turned_by = np.concatenate([[0], np.cumsum([speed(i / FPS) for i in range(TOTAL + 1)])]) / FPS
DROP0 = C["drop"] - .15
DROP_STEP = (SHOTS["center"][0] - .75 - DROP0) / (N - 1)


def tray(i):
    """Where a ball waits: two rows above the rings."""
    row, col = divmod(i, 4)
    return np.array(((col - 1.5) * 1.12 + .0, -1.5, 4.35 + .98 * row))


def on_ring(q, r=PITCH, y=0.0):
    return np.array((r * math.sin(q), y, r * math.cos(q)))


def ball_at(i, t):
    placed = C["apart"] + .30
    if t < placed + .9:                                   # still in the finished bearing, then out to the tray
        k = ease(t, placed + .03 * i, placed + .55 + .03 * i)
        a_ = on_ring(EVEN[i] + .42 * turned_by[min(TOTAL, round(t * FPS))])
        out = a_ + np.array((0, -2.6, 0)) * math.sin(math.pi * k)
        return out * (1 - k) + tray(i) * k
    j = ORDER.index(i)
    # tray order follows the drop order, so the lower row goes first
    t0 = DROP0 + DROP_STEP * j
    if t < t0:
        return tray(i) + np.array((0, 0, .03 * math.sin(3 * t + i)))
    gate = PITCH - .55 * B                                # the ball passes the shoulders here, then sinks into the groove
    stops = [tray(i), on_ring(0, gate + .3, -1.25), on_ring(0, gate, 0), on_ring(0)]
    x = (t - t0) / .13
    if x < 3:
        s = int(x)
        f = x - s
        f = f * f if s == 0 else f
        return stops[s] * (1 - f) + stops[s + 1] * f
    q = PACKED[i] * ease(t, t0 + .37, t0 + .37 + .10 + .22 * abs(PACKED[i]) / 1.5)
    q += (EVEN[i] - PACKED[i]) * ease(t, C["spread"] - .15, C["spread"] + .85)
    return on_ring(q + (.42 * (turned_by[min(TOTAL, round(t * FPS))] - turned_by[round(C["spread"] * FPS)])))


CAM = {
    "intro": ((4.6, -16.6, 3.4), (0, 0, -.35), (2.0, -13.6, 2.0), (0, 0, -.25), 42),
    "nogap": ((2.4, -8.6, 4.2), (.1, -.3, 1.55), (1.3, -6.4, 3.4), (0, -.3, 1.75), 42),
    "trick": ((-3.6, -17.5, 4.4), (0, 0, 1.0), (-1.8, -17.0, 3.4), (0, 0, 1.5), 42),
    "gap": ((1.2, -16.5, 3.8), (0, 0, 1.6), (.5, -14.2, 3.0), (0, 0, 1.5), 42),
    "center": ((-2.4, -14.6, 2.8), (0, 0, -.1), (-.9, -13.2, 1.8), (0, 0, -.2), 42),
    "cage": ((4.4, -14.6, 3.8), (0, 0, -.1), (2.0, -11.4, 2.8), (0, 0, -.1), 42),
    "finale": ((-1.6, -8.2, 1.8), (0, 0, .2), (4.6, -16.6, 3.4), (0, 0, -.35), 42),
}
cam.data.clip_start, cam.data.shift_y = .05, -.05
light("AREA", (-6, -9, 9), (0, 0, 0), (1, .97, .92), 1500, 4)
light("AREA", (8, -7, 1), (0, 0, 0), (.45, .65, 1), 900, 3, shadow=False)
light("AREA", (-7, -4, -5), (0, 0, 0), (1, .50, .28), 700, 3, shadow=False)
light("AREA", (0, 7, 7), (0, 0, 1), (.60, .75, 1), 900, 5, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
wt = sc.world.node_tree
co, sep, ramp = (wt.nodes.new(k_) for k_ in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
wt.links.new(co.outputs["Generated"], sep.inputs[0])
add = wt.nodes.new("ShaderNodeMath")                      # z from -1..1 to 0..1
add.operation, add.inputs[1].default_value, add.inputs[2].default_value = "MULTIPLY_ADD", .5, .5
wt.links.new(sep.outputs[2], add.inputs[0])
wt.links.new(add.outputs[0], ramp.inputs[0])
wt.links.new(ramp.outputs[0], wt.nodes["Background"].inputs[0])
while len(ramp.color_ramp.elements) < 6:                  # a studio to mirror: dark floor, warm low strip, bright softbox, blue top
    ramp.color_ramp.elements.new(.5)
for el, (at_, col) in zip(ramp.color_ramp.elements, ((0, (.02, .025, .04)), (.34, (.10, .07, .06)), (.49, (.34, .38, .46)),
                                                      (.60, (.16, .24, .40)), (.74, (1.5, 1.55, 1.65)), (.90, (.08, .16, .36)))):
    el.position, el.color = at_, (*col, 1)
wt.nodes["Background"].inputs[1].default_value = .8


def pose(t):
    fly(CAM, t)
    i = min(TOTAL, round(t * FPS))
    spun = float(turned_by[i])
    # The inner ring: out of the way, back in, down until it touches, and later up to the middle again.
    out = between(t, C["apart"] - .10, C["slide"] - .35, .35)
    e = SHIFT * ease(t, C["slide"] + .02, C["slide"] + .50) * (1 - ease(t, C["push"] - .1, C["push"] + .5))
    inner.location = (0, -2.9 * out, -e)
    inner.rotation_euler = (0, spun, 0)
    # The cage: two halves, one in front and one behind.
    off = ease(t, C["apart"] - .25, C["apart"] + .45) * (1 - ease(t, C["cage"] - .1, C["snap"] + .12))
    start = spun if t < C["spread"] else spun - float(turned_by[round(C["spread"] * FPS)])
    for ob, side in zip(cages, (-1, 1)):
        ob.location = (0, side * 6.5 * off ** 1.4, 0)
        ob.rotation_euler = (0, .42 * start, 0)
        for part in (ob, *ob.children):
            part.hide_render = bool(off > .985)
    for k, ob in enumerate(balls):
        ob.location = [float(c) for c in ball_at(k, t)]
    # A spare ball tries to get in at the top, and bounces off.
    seen = between(t, SHOTS["nogap"][0] - .1, C["apart"] - .3, .25)
    spare.hide_render = bool(seen < .02 or t < SHOTS["nogap"][0])
    touch = -HALF - .30
    beat = (t - C["try"] + .15) % .62
    hit_ = touch - .95 * abs(math.sin(math.pi * beat / .62)) if t > C["try"] - .15 else -1.2 - 2.2 * (1 - ease(t, SHOTS["nogap"][0], C["try"] - .1))
    if t > C["small"] + .55:
        hit_ -= 5 * (t - C["small"] - .55) ** 1.5
    spare.location, spare.scale = (0, hit_ - .1, PITCH), (max(.02, seen),) * 3
    red = between(t, C["small"] - .15, C["small"] + .75, .15)
    yellow = between(t, C["gap"] - .1, DROP0 + .1, .18)
    space.hide_render = bool(max(red, yellow) < .03)
    if not space.hide_render:
        mark_space(e, .60 if red > yellow else 1.35)
        em = glow_m.node_tree.nodes["Emission"]
        em.inputs[0].default_value = (1, .06, .03, 1) if red > yellow else (1, .72, .05, 1)
        em.inputs[1].default_value = float(max(red, yellow) * (1.3 + .5 * math.sin(14 * t)))


render_all(pose)
