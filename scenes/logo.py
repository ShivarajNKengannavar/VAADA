"""The VAADA mark: a solid V holding a small planet. One still picture with a see-through background.

blender -b --factory-startup -P logo.py -- --timing timing.json --out DIR --frames 0 --width 1080
The mark sits in the middle square of the tall picture; pipeline/brand.py cuts it out and builds every logo and banner.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

TOP, IN_Z, BOTTOM, R = 1.10, -.45, -1.35, .62
cream = material("cream", (1.0, .97, .92), .30, 0, coat=.6)
planet = material("planet", (1, .4, .1), .42, 0, tint=True, coat=.35)

# The V: its outer and inner edges are parallel, so both arms are equally thick.
outline = [(-1.55, TOP), (-.72, TOP), (0, IN_Z), (.72, TOP), (1.55, TOP), (.42, BOTTOM), (-.42, BOTTOM)]
cu = bpy.data.curves.new("v", "CURVE")
cu.dimensions, cu.fill_mode, cu.extrude, cu.bevel_depth, cu.bevel_resolution = "2D", "BOTH", .26, .07, 5
sp = cu.splines.new("POLY")
sp.points.add(len(outline) - 1)
for pt, (x, z) in zip(sp.points, outline):
    pt.co = (x, z, 0, 1)
sp.use_cyclic_u = True
cu.offset = -.07                                          # the bevel must not make it fatter
cu.materials.append(cream)
vee = link(bpy.data.objects.new("v", cu))
vee.rotation_euler = (math.pi / 2, 0, 0)

# The planet touches both arms.
slope = math.hypot(.72, TOP - IN_Z)
ball_ob = ball("planet", planet, R, 7)
ball_ob.location = (0, -.04, IN_Z + R * slope / .72)
v = np.array([p_.co for p_ in ball_ob.data.vertices]) / R
tilt = math.radians(-20)
h = v[:, 2] * math.cos(tilt) + v[:, 0] * math.sin(tilt)
around = np.arctan2(v[:, 1], v[:, 0])
h = h + .03 * np.sin(5 * around + 9 * h) + .015 * np.sin(11 * around - 14 * h)
stops = [(-1.1, (.42, .07, .015)), (-.62, (.90, .20, .03)), (-.40, (1.0, .52, .16)), (-.16, (.86, .15, .02)), (.10, (1.0, .66, .30)),
         (.30, (.95, .24, .03)), (.58, (1.0, .45, .10)), (1.1, (.62, .11, .02))]
set_tint(ball_ob, np.stack([np.interp(h, [s for s, _ in stops], [c[k] for _, c in stops]) for k in range(3)], -1))

light("AREA", (-4, -6, 6), (0, 0, 0), (1, .98, .95), 1150, 4)
light("AREA", (5, -4, -1), (0, 0, 0), (1, .55, .28), 200, 3, shadow=False)
light("AREA", (-3, 4, 3), (0, 0, .4), (.45, .60, 1), 500, 3, shadow=False)
light("AREA", (4, 4, 4), (0, 0, .6), (1, .55, .25), 600, 3, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.10, .11, .17, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = .7


def pose(t):
    aim((2.6, -12.8, 2.0), (0, 0, .13), 32)


render_all(pose)
