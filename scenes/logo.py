"""The VAADA mark: a pinky promise (vaada means promise). The two arms make a V. One still, see-through background.

blender -b --factory-startup -P logo.py -- --timing timing.json --out DIR --frames 0 --width 1080
pipeline/brand.py cuts the mark out and builds every logo and banner.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

TILT, SIZE, KNUCKLE = math.radians(46), .86, np.array((-1.04, .04, .34))
cream = material("cream", (1.0, .90, .78), .42, 0, coat=.25)
orange = material("orange", (1.0, .25, .035), .42, 0, coat=.25)
nail_c = material("nail_c", (1.0, .62, .48), .2, 0, coat=.8)
nail_o = material("nail_o", (1.0, .70, .42), .2, 0, coat=.8)


def smooth_path(pts, step=.035):
    """A soft curve through the points (Catmull-Rom), as evenly spaced dots."""
    p_ = np.asarray(pts, float)
    p_ = np.vstack([2 * p_[0] - p_[1], p_, 2 * p_[-1] - p_[-2]])
    out = []
    for i in range(1, len(p_) - 2):
        for u in np.linspace(0, 1, max(2, int(np.linalg.norm(p_[i + 1] - p_[i]) / step)), endpoint=False):
            out.append(.5 * (2 * p_[i] + (p_[i + 1] - p_[i - 1]) * u + (2 * p_[i - 1] - 5 * p_[i] + 4 * p_[i + 1] - p_[i + 2]) * u ** 2
                             + (3 * p_[i] - p_[i - 1] - 3 * p_[i + 1] + p_[i + 2]) * u ** 3))
    return np.array(out + [p_[-2]])


def place(pts, side):
    """From the hand's own directions (x to the fingertips, z to the index finger) to the picture. side: 1 left, -1 right."""
    x, y, z = np.atleast_2d(np.asarray(pts, float)).T * SIZE
    w = np.stack([x * math.cos(TILT) + z * math.sin(TILT), y, -x * math.sin(TILT) + z * math.cos(TILT)], -1) + KNUCKLE
    return w * (side, 1, 1)


def clay(name, dots, mat):
    """Melt many balls (centre, radius) into one soft shape."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
    unit = bpy.context.object
    v = np.array([q.co for q in unit.data.vertices])
    f = np.array([list(q.vertices) for q in unit.data.polygons])
    bpy.data.objects.remove(unit)
    verts = np.concatenate([v * r_ + c for c, r_ in dots])
    faces = np.concatenate([f + len(v) * k for k in range(len(dots))])
    ob = mesh(name, verts, faces.tolist(), mat)
    m = ob.modifiers.new("melt", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", .026, True
    s = ob.modifiers.new("soft", "SMOOTH")
    s.factor, s.iterations = .5, 7
    return ob


def hand(side, mat, nail, cuff):
    dots = []

    def tube(pts, r_):
        dots.extend((c, r_ * SIZE) for c in place(smooth_path(pts), side))
    for x in np.linspace(-1.15, -.42, 15):                # palm, narrower towards the wrist
        half = np.interp(x, (-1.15, -.55), (.10, .40))
        for z in np.linspace(.52 - half, .52 + half, 15):
            dots.append((place((x, .10, z), side)[0], .32 * SIZE))
    for z, reach in ((.34, 0), (.67, .04), (.99, 0)):     # ring, middle and index finger, folded
        tube([(-.45, .14, z), (.02 + reach, .16, z), (.18 + reach, -.06, z), (.05 + reach, -.31, z), (-.40, -.33, z)], .172)
    tube([(-1.1, -.05, .74), (-.88, -.36, .86), (-.55, -.54, .84), (-.22, -.58, .72)], .18)       # thumb over them
    tube([(-.80, .08, .52), (-1.36, .08, .52)], .41)      # wrist
    base = place([(-.45, .08, 0), (-.12, .06, -.01)], side)
    s = side                                              # the right finger is the left one turned half a circle, so they lock
    hook = np.array([(-.42, .165, .19), (0, 0, .185), (.32, -.165, .14), (.50, -.20, -.10), (.38, -.19, -.40), (.06, -.17, -.52)]) * (1.22 * s, 1.15, 1.22 * s)
    line = smooth_path(np.vstack([base, hook]))
    dots.extend((c, .195) for c in line)
    clay("hand", dots, mat)
    tip, back = line[-1], line[-7]
    along = Vector(tip - back).normalized()
    n = ball("nail", nail, 1, 4)                          # the nail faces the viewer
    n.scale = (.145, .055, .112)
    n.location = Vector(tip) + Vector((0, -.168, 0))
    n.rotation_euler = (0, -math.atan2(along.z, along.x), 0)
    a_, b_ = place([(-1.42, .08, .52), (-1.92, .08, .52)], side)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=.56 * SIZE, depth=float(np.linalg.norm(b_ - a_)), location=(a_ + b_) / 2)
    c = bpy.context.object
    c.rotation_euler = Vector(b_ - a_).to_track_quat("Z", "Y").to_euler()
    c.data.materials.append(cuff)
    bevel = c.modifiers.new("round", "BEVEL")
    bevel.width, bevel.segments = .11, 6
    c.data.polygons.foreach_set("use_smooth", [True] * len(c.data.polygons))


hand(1, cream, nail_c, orange)
hand(-1, orange, nail_o, cream)

light("AREA", (-4, -7, 6), (0, 0, .6), (1, .98, .95), 900, 3)
light("AREA", (5, -5, 0), (0, 0, .6), (1, .70, .50), 180, 3, shadow=False)
light("AREA", (-3, 4, 4), (0, 0, .8), (.45, .60, 1), 500, 3, shadow=False)
light("AREA", (4, 4, 4), (0, 0, .8), (1, .60, .30), 500, 3, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.10, .11, .17, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = .8


def pose(t):
    aim((0, -18, 2.4), (0, 0, .72), 27)


render_all(pose)
