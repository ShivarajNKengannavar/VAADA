"""Why plane windows have no corners: the jets that broke apart in 1954.

Every shot has its own set around the origin. The hull is a tube along X, its windows look towards -Y, up is +Z.
No airline, no people: only the machine.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403
from kit3d import *  # noqa: E402,F403

S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
rng = np.random.default_rng(14)
SETS = {k: [] for k in SHOTS}


def only(shots, *obs):
    for k in shots.split():
        SETS[k] += obs
    return obs[0]


def smooth(x, lo=0.0, hi=1.0):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


metal = wet(material("metal", (1, 1, 1), .30, .85, tint=True, bump=.04, scale=1.2))
painted = wet(material("painted", (1, 1, 1), .38, .1, tint=True, coat=.4))
heat_m = wet(material("heat", (1, 1, 1), .45, 0, tint=True, strength=.55))
dark_m = wet(material("dark", (.006, .006, .008), .6))
cloud_m = wet(material("cloud", (1, 1, 1), 1.0, 0, tint=True))
warm = glowing("cabin", (1, .62, .28), 2.2)
hot = glowing("hot", (1, .30, .08), 5)
line_m = glowing("lines", (.35, .85, 1), 2.6)
air_m, air_on = additive("air", (.55, .85, 1.0), 1.2)
mist_m, mist_on = additive("mist", (.85, .93, 1.0), .5)
R_ = 1.9                                                         # the hull's radius
W2, H2 = .36, .36                                                # half a window
CELL = 1.25                                                      # from one window to the next


def outline(p, n=96, w=W2, h=H2):
    """A window: p = 2 is an ellipse, a large p is a square with tight corners."""
    q = np.linspace(0, 2 * np.pi, n, endpoint=False) + 1e-4
    c, s = np.cos(q), np.sin(q)
    r = (np.abs(c) ** p + np.abs(s) ** p) ** (-1 / p)
    return np.column_stack([w * r * c, h * r * s])


def pane(p, half_w=CELL / 2, half_h=.80, m=26, n=96, w=W2, h=H2):
    """Flat skin around one window, from its edge to a square border. Returns points (u, v) and faces."""
    a_ = outline(p, n, w, h)
    q = np.arctan2(a_[:, 1] / h, a_[:, 0] / w)
    c, s = np.cos(q), np.sin(q)
    r = 1 / np.maximum(np.abs(c), np.abs(s))
    b_ = np.column_stack([half_w * r * c, half_h * r * s])
    k = np.linspace(0, 1, m)[:, None, None] ** 1.6
    pts = (a_[None] * (1 - k) + b_[None] * k).reshape(-1, 2)
    return pts, [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(m - 1) for j in range(n)]


def wrap(u, v, r=R_):
    """Flat skin bent around the hull."""
    return np.stack([u, -r * np.cos(v / R_), r * np.sin(v / R_)], -1)


def alu(pts, seed=3):
    return np.clip(np.array((.66, .69, .73))[None] * (1 + .16 * fbm(pts[:, 0] * .8, pts[:, 1] * .8, 4, seed))[:, None], 0, 1)


def rim(p, place, w=W2, h=H2, thick=.022, n=96):
    a_ = outline(p, n, w * 1.03, h * 1.03)
    a_ = np.vstack([a_[-2:], a_, a_[:3]])
    return Build().sweep([place(x_, y_) for x_, y_ in a_], thick, (.52, .55, .60), 8, up=(0, 1, 0))


# ---------- clouds under everything ----------
g_ = np.sign(np.linspace(-1, 1, 260)) * np.abs(np.linspace(-1, 1, 260)) ** 1.8 * 260
CX_, CY_ = np.meshgrid(g_, g_ + 90, indexing="ij")
CZ_ = 7.5 * np.sqrt(np.maximum(0, fbm(CX_ * .034, CY_ * .034, 5, 7) + .42)) + 5 * fbm(CX_ * .012, CY_ * .012, 3, 9)
clouds = only("intro end", mesh("clouds", np.stack([CX_, CY_, CZ_], -1).reshape(-1, 3), grid_faces(260, 260), cloud_m, tint=np.full((260 * 260, 3), .95)))

# ---------- the whole jet, in three pieces so that it can come apart ----------
jet = empty("jet")


def body_r(x_):
    return 1.55 * np.sqrt(np.clip(1 - np.clip((-x_ - 7.5) / 3.6, 0, 1) ** 2.2, .004, 1)) * (1 - .88 * smooth(x_, 5.5, 15.5) ** 1.3)


def hull(x0, x1):
    xs_ = np.linspace(x0, x1, 60)
    b_ = Build().sweep([(x_, 0, .9 * smooth(x_, 6, 15.5)) for x_ in xs_], body_r(xs_), (.80, .82, .86), 36)
    return b_


nose = hull(-11.1, -3.4).done("nose", metal)
mid = hull(-3.4, 3.2)
for s in (-1, 1):                                                # wings, with the engines inside their roots
    for (x0, x1, y0), (x2, x3, y1), z0, z1 in (((-3.0, 3.1, 1.0), (4.3, 6.1, 15.5), -.75, .15),):
        v_ = [(x_, s * y_, z_ + d * th) for x_, y_, z_, th in ((x0, y0, z0, .42), (x1, y0, z0, .10), (x3, y1, z1, .03), (x2, y1, z1, .09)) for d in (-1, 1)]
        mid.add(v_, [(0, 2, 4, 6), (1, 7, 5, 3), (0, 1, 3, 2), (4, 5, 7, 6), (0, 6, 7, 1), (2, 3, 5, 4)], (.74, .76, .80))
    for y_ in (2.1, 3.25):
        mid.sweep([(x_, s * y_, -.68) for x_ in np.linspace(-2.35, 3.0, 12)], np.array([.50, .56, .58, .58, .56, .54, .52, .50, .47, .44, .40, .36]), (.58, .60, .64), 20)
mid = mid.done("mid", metal)
rear = hull(3.2, 15.5)
rear.add([(11.2, d * .16, 1.0) for d in (-1, 1)] + [(14.8, d * .03, 1.0) for d in (-1, 1)] + [(15.6, d * .03, 5.0) for d in (-1, 1)] + [(14.1, d * .08, 5.0) for d in (-1, 1)],
         [(0, 2, 4, 6), (1, 7, 5, 3), (0, 6, 7, 1), (4, 5, 7, 6), (2, 3, 5, 4)], (.74, .76, .80))
for s in (-1, 1):
    rear.add([(x_, s * y_, 1.25 + d * th) for x_, y_, th in ((12.2, .3, .12), (14.8, .3, .03), (16.1, 5.0, .02), (15.0, 5.0, .05)) for d in (-1, 1)],
             [(0, 2, 4, 6), (1, 7, 5, 3), (0, 6, 7, 1), (4, 5, 7, 6), (2, 3, 5, 4)], (.74, .76, .80))
rear = rear.done("rear", metal)
lit_ = {k: Build() for k in "nmr"}
for x_ in np.arange(-7.4, 8.1, .78):
    for s in (-1, 1):
        r_ = float(body_r(np.array(x_)))
        lit_["n" if x_ < -3.4 else "m" if x_ < 3.2 else "r"].box((x_, s * r_ * .985, .28), (.34, .06, .34), (1, 1, 1))
PIECES = [(nose, lit_["n"].done("ln", warm, False)), (mid, lit_["m"].done("lm", warm, False)), (rear, lit_["r"].done("lr", warm, False))]
for pair in PIECES:
    for o in pair:
        o.parent = jet
        only("intro", o)
bits = [only("intro", Build().box((0, 0, 0), (.5, .05, .36), (.7, .72, .76)).done("bit", metal, False)) for _ in range(34)]
BIT = rng.uniform(-1, 1, (34, 6))
for o in bits:
    o.parent = jet
flash = only("intro rip", glow_disc("flash", mist_m))

# ---------- the hull close up: a row of windows, and a strip above them that can tear off ----------
ROW = range(-3, 4)
V0 = .80                                                         # the seam above the windows


def side(p, shots):
    b_ = Build()
    for i in ROW:
        uv, f_ = pane(p)
        uv = uv + (i * CELL, 0)
        b_.add(wrap(uv[:, 0], uv[:, 1]), f_, alu(uv))
    ob = b_.done("side", metal)
    only(shots, ob)
    r2 = Build()
    for i in ROW:
        a_ = rim(p, lambda x_, y_, i=i: wrap(np.array(x_ + i * CELL), np.array(y_), R_ + .012))
        r2.add(a_.v[0], a_.f, a_.c[0])
    only(shots, r2.done("rims", metal))
    return ob


side(9, "window breathe rip")
sheet_u, sheet_v = np.meshgrid(np.linspace(-3.5 * CELL, 3.5 * CELL, 190), np.linspace(0, 1, 30), indexing="ij")
TOP_UV = np.stack([sheet_u, V0 + sheet_v * 1.5], -1).reshape(-1, 2)
top = only("window breathe rip", mesh("top", wrap(TOP_UV[:, 0], TOP_UV[:, 1]), grid_faces(190, 30), metal, tint=alu(TOP_UV, 5)))
rest_v = np.linspace(V0 + 1.5, 2 * np.pi * R_ - V0, 90)
ru, rv = np.meshgrid(np.linspace(-3.5 * CELL, 3.5 * CELL, 60), rest_v, indexing="ij")
REST_UV = np.stack([ru, rv], -1).reshape(-1, 2)
rest = only("window breathe rip", mesh("rest", wrap(REST_UV[:, 0], REST_UV[:, 1]), grid_faces(60, 90), metal, tint=alu(REST_UV, 6)))
riv = Build()
for u_ in np.arange(-3.5 * CELL + .1, 3.5 * CELL, .145):
    for v_ in (-V0 + .07, V0 - .07, V0 + .09):
        riv.blob(wrap(np.array(u_), np.array(v_), R_ + .002), .021, (.50, .53, .58), 8, 5)
rivets = only("window breathe rip", riv.done("rivets", metal))
glow_in = only("window rip", Build().box((0, -R_ + .42, 0), (7 * CELL, .04, 1.3), (1, 1, 1)).done("glowin", warm, False))
only("breathe", Build().sweep([(-4.2, 0, 0), (-4.1, 0, 0)], R_ * .99, (.52, .36, .22), 60).done("bulk", painted))
balls = [only("breathe", glow_disc("puff", air_m)) for _ in range(90)]
BALL = rng.uniform(0, 1, (90, 5))

# ---------- round against square ----------
RAMP = np.array([(.02, .10, .42), (.02, .42, .72), (.10, .72, .46), (.98, .80, .10), (1.0, .30, .04), (1.0, .05, .03)])


def ramp(k):
    k = np.clip(k, 0, .9999) * 5
    i = k.astype(int)
    return RAMP[i] + (RAMP[np.minimum(i + 1, 5)] - RAMP[i]) * (k - i)[:, None]


PW_, PH_ = .42, .42
duel = []
for p, at_z in ((2.05, 1.16), (14, -1.16)):
    uv, f_ = pane(p, 1.22, 1.05, 60, 200, PW_, PH_)
    d = np.hypot(uv[:, 0], uv[:, 1])
    if p < 3:
        force = .20 + .34 * np.exp(-np.maximum(d - PW_, 0) / .20) * (.45 + .55 * np.abs(uv[:, 0]) / d)
    else:
        corner_ = np.min([np.hypot(uv[:, 0] - sx * PW_, uv[:, 1] - sz * PH_) for sx in (-1, 1) for sz in (-1, 1)], 0)
        force = .17 + .95 * np.exp(-corner_ / .17) + .10 * np.exp(-np.maximum(d - PW_, 0) / .25)
    ob = only("corner", mesh("duel", np.column_stack([uv[:, 0], 0 * d, uv[:, 1] + at_z]), f_, heat_m, tint=ramp(force)))
    only("corner", rim(p, lambda x_, y_, z_=at_z: (x_, -.02, y_ + z_), PW_, PH_, .016).done("rim", metal))
    duel.append((ob, force))
    lines = Build()
    for x0 in np.linspace(-1.08, 1.08, 15):
        z_ = np.linspace(-1.0, 1.0, 90)
        reach = np.clip(1 - (np.abs(z_) / (PH_ * 1.22)) ** (2.4 if p < 3 else 9), 0, 1) ** (1 / 2.4 if p < 3 else 1 / 5)
        soft_ = np.exp(-(np.arange(-14, 15) / (7.0 if p < 3 else 3.6)) ** 2)
        w_ = np.convolve(np.pad(PW_ * 1.10 * reach, 14), soft_ / soft_.sum(), 'valid')
        x_ = np.sign(x0 + 1e-9) * (np.abs(x0) ** 3.2 + w_ ** 3.2 * np.exp(-np.maximum(abs(x0) - .2, 0) * 1.1)) ** (1 / 3.2)
        lines.sweep(np.column_stack([x_, 0 * z_ - .035, z_ + at_z]), .0055, (1, 1, 1), 6)
    only("corner", lines.done("lines", line_m))

# ---------- one corner, very close ----------
uv, f_ = pane(11, 1.6, 1.6, 50, 320, .5, .5)
macro = only("crack", mesh("macro", np.column_stack([uv[:, 0], 0 * uv[:, 0], uv[:, 1]]), f_, metal, tint=alu(uv, 8)))
only("crack", rim(11, lambda x_, y_: (x_, .0, y_), .5, .5, .018, 200).done("mrim", metal))
only("crack", Build().box((0, .5, 0), (1.3, .02, 1.3), (1, 1, 1)).done("mglow", warm, False))
mr = Build()
for q in np.arange(-1.5, 1.55, .17):
    for w_ in (.74, .92):
        for a_, b2 in ((q, w_), (w_, q)):
            if (a_ == w_ and abs(q) > .70):
                continue
            if max(abs(a_), abs(b2)) <= 1.55 and (abs(a_) > .70 or abs(b2) > .70):
                mr.blob((a_, -.004, b2), (.032, .014, .032), (.55, .58, .62), 14, 8)
only("crack", mr.done("mriv", metal))
CRN = .5 * 2 ** (-1 / 11)
ck = np.linspace(0, 1, 70)
CRACK = np.column_stack([CRN + .78 * ck + .022 * np.cumsum(rng.normal(0, 1, 70)) * .35, CRN + .30 * ck + .030 * np.cumsum(rng.normal(0, 1, 70)) * .35])
crack_f = [(i, i + 1, 71 + i, 70 + i) for i in range(69)]
crack_ob = only("crack", mesh("crackline", np.zeros((140, 3)), crack_f, dark_m, smooth=False))
crack_lit = only("crack", mesh("crackglow", np.zeros((140, 3)), crack_f, hot, smooth=False))
tip = only("crack", glow_disc("tip", air_m))

# ---------- the tear along the hull ----------
TU = np.linspace(-3.4 * CELL, 3.4 * CELL, 240)
TV = V0 + .030 * np.interp(TU, np.linspace(TU[0], TU[-1], 60), rng.normal(0, 1, 60)) + .012 * rng.normal(0, 1, 240)
tear = only("rip", mesh("tear", np.zeros((480, 3)), [(i, i + 1, 241 + i, 240 + i) for i in range(239)], dark_m, smooth=False))
jets = [only("rip", glow_disc("jetair", mist_m)) for _ in range(70)]
JETS = rng.uniform(0, 1, (70, 5))

# ---------- your seat ----------
iuv, f_ = pane(2.7, 1.9, 2.5, 50, 200, .50, .70)
d = np.hypot(iuv[:, 0] / .5, iuv[:, 1] / .7)
inner = only("end", mesh("inner", np.column_stack([iuv[:, 0], .16 * (1 - smooth(d, 1.0, 1.55)) - .0 + .05 * iuv[:, 1] ** 2, iuv[:, 1]]), f_, painted, tint=np.full((len(iuv), 3), (.80, .79, .76))))
only("end", rim(2.7, lambda x_, y_: (x_, .16, y_), .50, .70, .030, 200).done("irim", painted))
only("end", rim(2.7, lambda x_, y_: (x_, .015, y_), .68, .90, .012, 200).done("irim2", painted))
shade_ = only("end", Build().box((0, .17, .86), (1.1, .02, .55), (.86, .85, .82)).done("blind", painted, False))
wing = only("end", Build().add([(-1.5, 3.2, -1.15), (3.4, 3.2, -1.15), (7.6, 22, .1), (5.6, 22, .1), (-1.5, 3.2, -1.45), (3.4, 3.2, -1.25), (7.6, 22, .0), (5.6, 22, .0)],
                               [(0, 1, 2, 3), (4, 7, 6, 5), (0, 3, 7, 4), (1, 5, 6, 2), (3, 2, 6, 7)], (.78, .80, .84)).add([(5.6, 22, .1), (7.6, 22, .1), (8.3, 23, 1.9), (7.3, 23, 1.9)], [(0, 1, 2, 3), (3, 2, 1, 0)], (.80, .12, .10)).done("wing", metal, False))

# ---------- words ----------
label("y1954", "1954", (1, .92, .82))
label("big", "SWELLING EXAGGERATED", (.75, .88, 1))
label("round", "ROUND", (.55, 1, .80))
label("square", "SQUARE", (1, .42, .30))
label("flightw", "FLIGHT", (1, .92, .82))
label("flight", "1", (1, .80, .12))
label("nocorner", "NO CORNERS", (1, .80, .12))

# ---------- light ----------
sun = light("SUN", (-6, -5, 4), (0, 0, 0), (1, .72, .46), 0, .05)
key = light("AREA", (-3, -6, 4), (0, 0, 0), (1, .93, .84), 0, 2.5)
fill = light("AREA", (4, -6, -2), (0, 0, 0), (.45, .65, 1), 0, 5, shadow=False)
sc.world = bpy.data.worlds.new("sky")
sc.world.use_nodes = True
wt = sc.world.node_tree
co, sep, rmp = (wt.nodes.new(k_) for k_ in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
wt.links.new(co.outputs["Generated"], sep.inputs[0])
wt.links.new(sep.outputs[2], rmp.inputs[0])
wt.links.new(rmp.outputs[0], wt.nodes["Background"].inputs[0])
LOW, HIGH = rmp.color_ramp.elements
LOW.position, HIGH.position = 0.0, .5
cam.data.clip_start, cam.data.clip_end = .03, 900
a.samples = min(a.samples, 10)
ALL = {o for v_ in SETS.values() for o in v_}


def sky(low, high, haze, reach, power=1.0):
    LOW.color, HIGH.color = (*low, 1), (*high, 1)
    wt.nodes["Background"].inputs[1].default_value = power
    for per, c_ in fogs:
        per.default_value, c_.default_value = -1 / reach, (*haze, 1)


def aim_light(ob, loc, target, energy):
    ob.location, ob.data.energy = loc, energy
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def pose(t):
    k = shot_at(t)
    u, x = t - S[k], (t - S[k]) / (E[k] - S[k])
    for o in ALL:
        o.hide_render = o not in SETS[k]
    for key_ in labels:
        labels[key_].hide_render = True
    sun.data.energy = key.data.energy = fill.data.energy = 0
    roll = .5 * math.sin(.8 * t)
    move(top, wrap(TOP_UV[:, 0], TOP_UV[:, 1]))

    if k == "intro":
        sky((.86, .46, .34), (.045, .11, .30), (.62, .42, .42), 150, .9)
        aim_light(sun, (-7, -3, 3.0), (0, 0, 0), 3.6)
        sun.data.color = (1, .78, .60)
        fill.location = (-4, -16, 10)
        aim_light(fill, (-4, -16, 10), (0, 0, 0), 2600)
        b_ = C["broke"]
        go = max(0.0, t - b_)
        clouds.location = (2.2 * t, 0, -30)
        jet.location, jet.rotation_euler = (0, 0, .25 * math.sin(.9 * t)), (.03 * math.sin(.8 * t), .03, 0)
        shake = .05 * math.sin(41 * t) * ease(t, b_ - .8, b_) * (go == 0) + .30 * math.exp(-4 * go) * math.sin(55 * t) * (go > 0)
        for i, (pair, drift, spin) in enumerate(zip(PIECES, ((-1.3, -.3, -.9), (.3, .1, -.5), (2.1, .5, -.2)), ((.10, .30, .22), (-.16, -.06, -.05), (.25, -.34, -.24)))):
            for o in pair:
                o.location = [drift[d_] * (go + .5 * go * go) for d_ in range(3)]
                o.rotation_euler = [spin[d_] * (go + .3 * go * go) for d_ in range(3)]
            pair[1].hide_render = go > 0 and (go > .5 or math.sin(60 * t) > 0)
        for i, o in enumerate(bits):
            q = BIT[i]
            o.hide_render = go <= 0
            x0 = -3.4 if i % 2 else 3.2
            o.location = (x0 + 5 * q[0] * go + 2.2 * go * go, 1.5 * q[1] + 6 * q[1] * go, 1.2 * q[2] + 5 * q[2] * go - 1.5 * go * go)
            o.rotation_euler = (9 * q[3] * go, 9 * q[4] * go, 9 * q[5] * go)
        aim((-29 + 5 * x + shake, -33 + 5 * x, 13 - 3 * x + shake), (1.0, 0, .6 + shake), 50, 3 - 3 * x + roll)
        flash.location = (-3.4, -1.8, .2)
        bpy.context.view_layer.update()
        face_cam(flash, 5.5 * math.exp(-5 * go) * (go > 0) + .001)
        mist_on.default_value = 1.3
        put("y1954", 0, .66, .30, between(t, .05, b_ - .35, .2))
    elif k in ("window", "breathe"):
        sky((.20, .24, .34), (.03, .05, .11), (.05, .07, .12), 60, .8)
        aim_light(key, (-4, -6, 4.5), (0, -1.5, 0), 620)
        aim_light(fill, (5, -6, -2), (0, -1.5, 0), 340)
        if k == "window":
            near = ease(t, S[k] + .1, C["shape"] + .3)
            aim(Vector((-4.6, -7.2, 1.4)).lerp(Vector((-.55, -4.15, .25)), near), Vector((0, -1.9, .1)).lerp(Vector((0, -1.9, 0)), near), 44, roll)
        else:
            full = ease(t, S[k] + .2, C["swell"]) * .35 + .65 * ease(t, C["swell"] - .1, C["swell"] + .45) + .05 * math.sin(5 * t) * (t > C["swell"])
            for o in SETS[k]:
                if o not in balls:
                    o.scale = (1, 1 + .13 * full, 1 + .13 * full)
            for i, o in enumerate(balls):
                q = BALL[i]
                life = (q[0] + t * (.5 + .3 * q[1])) % 1
                a_ = 6.283 * q[2]
                r_ = (R_ * .98) * life ** .7 * (1 + .13 * full)
                o.location = (3.5 * CELL + .05 + .3 * q[3], r_ * math.cos(a_), r_ * math.sin(a_))
            aim((8.3 - .9 * x, -5.2 - .5 * x, 1.3), (2.6, -.1, 0), 46, roll)
            bpy.context.view_layer.update()
            for i, o in enumerate(balls):
                life = (BALL[i][0] + t * (.5 + .3 * BALL[i][1])) % 1
                face_cam(o, (.10 + .14 * BALL[i][4]) * math.sin(math.pi * life) + .001)
            put("big", 0, .74, .085, ease(t, C["swell"], C["swell"] + .2))
        if k == "window":
            for o in SETS["breathe"]:
                if o not in balls:
                    o.scale = (1, 1, 1)
    elif k == "corner":
        sky((.006, .010, .022), (.004, .006, .014), (.006, .010, .022), 40)
        aim_light(key, (-3, -6, 4), (0, 0, 0), 190)
        for i, (ob, force) in enumerate(duel):
            on = ease(t, S[k] + .15, C["around"]) if i == 0 else ease(t, C["piles"] - .6, C["corners"] + .1)
            beat = 1 + .10 * math.sin(6 * t) * on
            set_tint(ob, ramp(.05 + (force - .05) * (.25 + .75 * on) * beat))
        down = ease(t, C["around"] + .55, C["piles"])
        near = ease(t, C["corners"] - .35, C["corners"] + .5)
        aim(Vector((.10, -4.5, 1.16 - 2.32 * down)).lerp(Vector((.34, -2.9, -.96)), near), Vector((0, 0, 1.16 - 2.32 * down)).lerp(Vector((.26, 0, -.98)), near), 42, roll)
        put("round", 0, .70, .20, 1 - ease(t, C["around"] + .55, C["around"] + .9))
        put("square", 0, .70, .20, ease(t, C["piles"] - .35, C["piles"]))
    elif k == "crack":
        sky((.030, .035, .05), (.01, .012, .02), (.02, .024, .035), 30)
        aim_light(key, (-2.2, -3.4, 3.2), (.6, 0, .6), 230)
        aim_light(fill, (3, -3, -1), (.6, 0, .6), 70)
        grow = (.06 + .40 * ease(t, S[k], C["crack"]) ** 1.4 + .54 * ease(t, C["crack"], E[k]) ** 1.2)
        m = np.clip(ck / grow, 0, 1)
        px, pz = np.interp(m * grow, ck, CRACK[:, 0]), np.interp(m * grow, ck, CRACK[:, 1])
        wide = .021 * grow ** .5 * np.sqrt(np.clip(1 - m, 0, 1))
        for ob, w_, y_ in ((crack_lit, wide * 1.9 + .0012, -.010), (crack_ob, wide, -.014)):
            move(ob, np.concatenate([np.column_stack([px + .3 * w_, 0 * px + y_, pz - w_]), np.column_stack([px - .3 * w_, 0 * px + y_, pz + w_])]))
        crack_lit.hide_render = False
        look_ = Vector((CRN + .30 + .22 * grow, 0, CRN + .12 + .05 * grow))
        aim(look_ + Vector((-.45 + .5 * x, -2.15 + .45 * x, .22)), look_, 42, roll)
        tip.location = (float(px[-1]), -.03, float(pz[-1]))
        bpy.context.view_layer.update()
        face_cam(tip, .10 + .05 * math.sin(9 * t))
        n_ = int(round(1 + 999 * ease(t, S[k] + .1, E[k] - .15) ** 1.5))
        labels["flight"].data.body = f"{n_:,}"
        put("flightw", 0, .84, .075)
        put("flight", 0, .68, .20)
    elif k == "rip":
        sky((.20, .24, .34), (.03, .05, .11), (.05, .07, .12), 60, .8)
        aim_light(key, (-4, -6, 4.5), (0, -1.5, 0), 620)
        aim_light(fill, (5, -6, -2), (0, -1.5, 0), 340)
        for o in SETS[k]:
            o.scale = (1, 1, 1)
        r0 = C["runs"]
        run = ease(t, r0 - .12, r0 + .22)
        m = np.clip((TU - .35) / (3.4 * CELL) / max(run, .001), -1, 1)
        half_ = (.006 + .03 * run) * np.sqrt(np.clip(1 - m ** 2, 0, 1)) * (run > .01)
        move(tear, np.concatenate([wrap(TU, TV - half_, R_ + .016), wrap(TU, TV + half_, R_ + .016)]))
        peel = ease(t, r0 + .12, r0 + .75)
        v_ = TOP_UV[:, 1] - V0
        lift = peel * (1 - v_ / 1.5) ** 1.6 * (1.1 + .25 * np.sin(1.8 * TOP_UV[:, 0] + 14 * t) + .2 * np.cos(.9 * TOP_UV[:, 0]))
        base = wrap(TOP_UV[:, 0], TOP_UV[:, 1])
        out_ = np.stack([.15 * lift, -np.cos(v_ / R_ + .2) * lift * 1.3, lift * 1.0], -1)
        move(top, base + out_)
        rivets.hide_render = peel > .02
        go = max(0.0, t - r0 - .1)
        shake = .10 * math.exp(-2.2 * go) * math.sin(57 * t) * (go > 0) + .010 * math.sin(43 * t)
        aim((-.4 + .2 * x + shake, -6.2 - .9 * peel, .9 + shake), (.1, -1.9, .55 + shake), 46, roll + 40 * shake)
        bpy.context.view_layer.update()
        for i, o in enumerate(jets):
            q = JETS[i]
            life = (go * (1.1 + q[0]) + q[1] * .3) % 1 if go > 0 else 0
            o.location = ((q[2] - .5) * 7 * CELL * .9, -1.6 - 4.2 * life, 1.0 + 2.2 * life * (q[3] + .1))
            face_cam(o, (.25 + 1.1 * life) * math.sin(math.pi * life) * (go > 0) + .001)
        mist_on.default_value = .22
        flash.location = (.35, -2.1, .8)
        face_cam(flash, 2.5 * math.exp(-6 * go) * (go > 0) + .001)
    else:
        sky((1.0, .55, .28), (.10, .24, .52), (.95, .58, .38), 210, 1.0)
        aim_light(sun, (4, 7, 2.2), (0, 0, 0), 4.5)
        sun.data.color = (1, .74, .48)
        aim_light(key, (-1.2, -2.6, 1.6), (0, 0, 0), 26)
        clouds.location = (-3 * t, 0, -24)
        aim((-.55 + .45 * x, -2.9 + .75 * ease(x, 0, 1), .10), (0, .1, -.02), 46, roll)
        put("nocorner", 0, .70, .17, ease(t, C["none"] - .05, C["none"] + .15))


render_all(pose, transparent=False, exposure=.05)
