"""The cells that eat your skeleton, and the ones that build it again.

Sets (all around the origin, shown one at a time): hand = an X-ray of a hand, maze = spongy bone from inside,
patch = a piece of bone surface, cut open for the acid shot.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403
from kit3d import *  # noqa: E402,F403

S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
rng = np.random.default_rng(8)
SETS = {k: [] for k in SHOTS}


def only(shots, *obs):
    for k in shots.split():
        SETS[k] += obs
    return obs[0]


def smooth(x, lo=0.0, hi=1.0):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


bone_m = wet(material("bone", (1, 1, 1), .55, 0, tint=True, bump=.30, scale=7, coat=.25))
cell_m = wet(material("cell", (1, 1, 1), .22, 0, tint=True, strength=.10, bump=.22, scale=5, coat=.9))
acid_m, acid_on = additive("acid", (.55, 1.0, .12), 1.5)
dust_m, dust_on = additive("dust", (1.0, .62, .50), .6)


# ---------- turning a field of numbers into a surface ----------
def surface(f, xs, ys, zs):
    """Surface where f crosses zero (solid where f > 0): one point in every mixed cell, one face for every crossed edge."""
    n, m, k = f.shape
    ins = f > 0
    pos, cnt = np.zeros((n - 1, m - 1, k - 1, 3)), np.zeros((n - 1, m - 1, k - 1))
    corner = lambda a, i, j, q: a[i:n - 1 + i, j:m - 1 + j, q:k - 1 + q]                     # noqa: E731
    for ax in range(3):
        for u in (0, 1):
            for v in (0, 1):
                c0 = [0, 0, 0]
                c0[(ax + 1) % 3], c0[(ax + 2) % 3] = u, v
                c1 = list(c0)
                c1[ax] = 1
                fa, fb = corner(f, *c0), corner(f, *c1)
                hit = (fa > 0) != (fb > 0)
                w = np.where(hit, fa / np.where(hit, fa - fb, 1), 0)
                for d in range(3):
                    pos[..., d] += hit * (w if d == ax else c0[d])
                cnt += hit
    mixed = cnt > 0
    index = np.full(mixed.shape, -1)
    index[mixed] = np.arange(mixed.sum())
    at = np.argwhere(mixed) + pos[mixed] / cnt[mixed][:, None]
    verts = np.column_stack([g[0] + at[:, d] * (g[1] - g[0]) for d, g in enumerate((xs, ys, zs))])
    faces = []
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        lo, hi = [slice(None)] * 3, [slice(None)] * 3
        lo[ax], hi[ax] = slice(0, -1), slice(1, None)
        for o in (o1, o2):
            lo[o] = hi[o] = slice(1, -1)
        a_, b_ = ins[tuple(lo)], ins[tuple(hi)]
        e = np.argwhere(a_ != b_)
        flip = a_[a_ != b_]
        e[:, o1] += 1
        e[:, o2] += 1
        quad = []
        for d1, d2 in ((0, 0), (1, 0), (1, 1), (0, 1)):
            q = e.copy()
            q[:, o1] -= d1
            q[:, o2] -= d2
            quad.append(index[q[:, 0], q[:, 1], q[:, 2]])
        quad = np.stack(quad, 1)
        quad[~flip] = quad[~flip][:, ::-1]
        faces += quad.tolist()
    return verts, faces


# ---------- the maze inside a bone ----------
xs, ys, zs = np.linspace(-5, 5, 92), np.linspace(-6, 15, 190), np.linspace(-6.5, 6.5, 118)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
wx, wy, wz = X + .55 * np.sin(.7 * Y + 1) + .3 * np.sin(1.7 * Z), Y + .6 * np.sin(.6 * Z) + .3 * np.sin(1.3 * X), Z + .55 * np.sin(.8 * X + 2) + .3 * np.sin(1.1 * Y)
q = 1.55
F = np.sin(q * wx) * np.cos(q * wy) + np.sin(q * wy) * np.cos(q * wz) + np.sin(q * wz) * np.cos(q * wx) - .42
F = F + .07 * np.sin(5 * X + 3 * Z) * np.sin(4 * Y + 2 * X)
PATHX, PATHZ = lambda y: .35 * np.sin(.5 * y), lambda y: .30 * np.cos(.4 * y)                 # noqa: E731
_way = (np.hypot(X - PATHX(Y), Z - PATHZ(Y)) - 1.05) * 1.2
F = -np.log(np.exp(-4.5 * F) + np.exp(-4.5 * _way)) / 4.5                         # room for the camera
mv, mf = surface(F, xs, ys, zs)
k = fbm(mv[:, 0] * .8 + mv[:, 2] * .5, mv[:, 1] * .8, 5, 5)[:, None]
maze = only("inside cell", mesh("maze", mv, mf, bone_m, tint=np.clip(np.array((.80, .62, .44)) * (1 + .28 * k) + np.array((.10, -.05, -.06)) * smooth(-k, 0, .5), 0, 1)))

# ---------- the eater: many cells fused into one, with a ruffled edge ----------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1)
_o = bpy.context.object
BALL_V, BALL_F = np.array([v.co for v in _o.data.vertices]), [tuple(p_.vertices) for p_ in _o.data.polygons]
bpy.data.objects.remove(_o)
NUC = []                                                                                         # where the nuclei sit
for i in range(13):
    a_, r_ = i * 2.39996 + .4, .16 + .62 * math.sqrt((i + .5) / 13)
    NUC.append((r_ * math.cos(a_), r_ * math.sin(a_), math.sqrt(max(.05, 1 - r_ * r_))))
NUC = np.array(NUC)
near = np.max(np.exp(-((BALL_V[:, None] - NUC[None]) ** 2).sum(-1) / .016), 1)
TH, EDGE = np.arctan2(BALL_V[:, 1], BALL_V[:, 0]), smooth(-np.abs(BALL_V[:, 2] + .15), -.75, -.02)
CELL_C = np.array((.78, .10, .20)) * (1 + .25 * fbm(BALL_V[:, 0] * 3 + 9, BALL_V[:, 1] * 3 + 2 * BALL_V[:, 2], 4, 4))[:, None]
CELL_C = CELL_C * (1 - .25 * EDGE[:, None]) + np.array((.34, .20, .10)) * EDGE[:, None]
CELL_C = np.clip(CELL_C * (1 - near[:, None]) + np.array((.20, .03, .34)) * near[:, None], 0, 1)


def eater(t, walk=1.0):
    """It is never still: the edge feels its way forward."""
    v = BALL_V.copy()
    arms = .10 * np.sin(7 * TH + 2.6 * t) + .07 * np.sin(13 * TH - 3.4 * t) + .05 * np.sin(23 * TH + 5 * t)
    r = 1 + EDGE * (.12 + walk * arms) + .04 * np.sin(2.2 * t + 2 * TH)
    v[:, :2] *= r[:, None] * (1 + .10 * near[:, None])
    v[:, 2] = np.where(v[:, 2] > 0, v[:, 2] * (.60 + .05 * math.sin(3 * t)) * (1 + .13 * near) + .03 * np.sin(5 * v[:, 0] + 3 * t), v[:, 2] * .10)
    return v


beast = only("cell hole", mesh("eater", eater(0), BALL_F, cell_m, tint=CELL_C))

# ---------- the piece of bone it sits on ----------
DEEP = 1.15


def pit(x, y, r=1.25):
    d = np.hypot(x, y) / (r * (1 + .07 * np.sin(5 * np.arctan2(y, x) + 1)))
    return np.exp(-d ** 4) * (1 + .16 * np.sin(6 * x + 2) * np.sin(5 * y))


def ground(x, y):
    return .16 * fbm(x * .5, y * .5, 5, 11) + .035 * fbm(x * 3, y * 3, 3, 12)


def bone_tint(x, y):
    return np.array((.82, .66, .48)) * (1 + .20 * fbm(x * .9, y * .9, 5, 13))[..., None]


cx, cy = np.meshgrid(np.linspace(-5, 5, 230), np.linspace(0, 8, 130) ** 1.0, indexing="ij")
CUT_Z, CUT_P, CUT_C = ground(cx, cy), pit(cx, cy), bone_tint(cx, cy).reshape(-1, 3)
cut = only("acid", mesh("cut", np.stack([cx, cy, CUT_Z], -1).reshape(-1, 3), grid_faces(230, 130), bone_m, tint=CUT_C))
fx, fz = np.meshgrid(np.linspace(-5, 5, 230), np.linspace(0, 1, 70), indexing="ij")
layers_ = .5 + .5 * np.sin(13 * (fz * 5 + .25 * np.sin(fx * .8)))                                # bone is laid down in layers
FACE_C = (np.array((.86, .68, .50)) * (.72 + .28 * layers_)[..., None]).reshape(-1, 3)
face = only("acid", mesh("face", np.stack([fx, 0 * fx, -5 * fz], -1).reshape(-1, 3), grid_faces(230, 70), bone_m, tint=FACE_C))
half = only("acid", mesh("half", eater(0), BALL_F, cell_m, tint=CELL_C))
seeds = [only("acid", ball("nucleus", cell_m, .15, 3)) for _ in range(6)]
for o in seeds:
    set_tint(o, np.tile((.22, .03, .40), (len(o.data.vertices), 1)))
drops = [only("acid", glow_disc("drop", acid_m)) for _ in range(34)]
DROP = rng.uniform(0, 1, (34, 4))
pool = only("acid hole", glow_disc("pool", acid_m))
acid_light = light("POINT", (0, -.5, -.3), (0, 0, -1), (.55, 1, .15), 0, .3, shadow=False)

gx_, gy_ = np.meshgrid(np.linspace(-6, 6, 230), np.linspace(-5, 8, 240), indexing="ij")
OPEN_Z, OPEN_P, OPEN_C = ground(gx_, gy_), pit(gx_, gy_), bone_tint(gx_, gy_)
patch = only("hole build", mesh("patch", np.stack([gx_, gy_, OPEN_Z], -1).reshape(-1, 3), grid_faces(230, 240), bone_m, tint=OPEN_C.reshape(-1, 3)))

# ---------- the builders ----------
v = BALL_V[:, :] / (np.sum(np.abs(BALL_V) ** 5, 1) ** (1 / 5))[:, None] * (.30, .24, .22)
k = np.exp(-((BALL_V - (0.2, -.5, .84)) ** 2).sum(1) / .10)[:, None]
builder = mesh("builder", v, BALL_F, cell_m, tint=np.array((.05, .50, .62)) * (1 - k) + np.array((.85, .95, .90)) * k)
builders = [builder] + [copy_of(builder) for _ in range(27)]
only("build", *builders)
SEAT = [(.28 + 1.05 * math.sqrt((i + .5) / 28), i * 2.39996, rng.uniform(.8, 1.15)) for i in range(28)]

# ---------- the hand ----------
xr = bpy.data.materials.new("xray")                                                              # bright where a bone turns away from us
xr.use_nodes, xr.surface_render_method = True, "BLENDED"
t_ = xr.node_tree
t_.nodes.clear()
at_, lw, pw, mad, em_, tr_, ad_, out_ = (t_.nodes.new(k_) for k_ in ("ShaderNodeAttribute", "ShaderNodeLayerWeight", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeEmission",
                                                                "ShaderNodeBsdfTransparent", "ShaderNodeAddShader", "ShaderNodeOutputMaterial"))
at_.attribute_name = "tint"
pw.operation, pw.inputs[1].default_value = "POWER", 2.0
mad.operation, mad.inputs[1].default_value, mad.inputs[2].default_value = "MULTIPLY_ADD", 1.55, .13
for p_, q_ in ((lw.outputs["Facing"], pw.inputs[0]), (pw.outputs[0], mad.inputs[0]), (mad.outputs[0], em_.inputs[1]), (at_.outputs["Color"], em_.inputs[0]), (em_.outputs[0], ad_.inputs[0]),
               (tr_.outputs[0], ad_.inputs[1]), (ad_.outputs[0], out_.inputs[0])):
    t_.links.new(p_, q_)
OLD, NEW = np.array((.22, .50, .95)), np.array((1.0, .66, .20))


def long_bone(length, thick):
    k_ = np.linspace(0, 1, 26)
    r_ = thick * (.60 + .55 * np.exp(-(k_ / .13) ** 2) + .48 * np.exp(-((1 - k_) / .12) ** 2)) * np.sqrt(np.clip(1 - (2 * k_ - 1) ** 12, .03, 1))
    return Build().sweep([(0, 0, length * u) for u in k_], r_, OLD, 20).done("handbone", xr)


#            angle, knuckle x and z, palm bone, three finger bones, thickness
FINGERS = [(-19, -.62, 1.62, (1.22, .78, .46, .33), .105), (-6, -.22, 1.78, (1.32, .88, .56, .36), .115), (5, .18, 1.72, (1.24, .82, .52, .35), .110),
           (17, .55, 1.52, (1.12, .64, .38, .30), .095), (-54, -.86, .62, (.86, .66, .50), .125)]
hand = []
for ang, kx, kz, lengths, thick in FINGERS:
    chain = [only("intro end", long_bone(L_, thick * (1.1 if j == 0 else 1 - .12 * j))) for j, L_ in enumerate(lengths)]
    hand.append((ang, kx, kz, lengths, thick, chain))
wrist = []
for i, (x_, z_, r_) in enumerate(((-.42, .42, .19), (-.14, .50, .17), (.13, .48, .18), (.38, .36, .18), (-.34, .12, .20), (-.02, .16, .19), (.28, .06, .17))):
    o = only("intro end", Build().blob((0, 0, 0), (r_, r_ * .8, r_ * .9), OLD, 20, 14).done("wristbone", xr))
    o.location = (x_, 0, z_)
    wrist.append(o)
for x_, r_ in ((-.27, .20), (.30, .14)):
    o = only("intro end", long_bone(3.2, r_))
    o.location = (x_, 0, -3.28)
    wrist.append(o)
tiny = mesh("tiny", eater(0), BALL_F, cell_m, tint=CELL_C)
crawl = [tiny] + [copy_of(tiny) for _ in range(23)]
only("intro end", *crawl)
WHERE = [(1, 1, .45), (1, 0, .60), (2, 1, .30), (0, 1, .55), (3, 0, .5), (4, 1, .4), (2, 2, .5), (1, 2, .4)] + [(int(rng.integers(5)), int(rng.integers(2)), float(rng.uniform(.15, .85))) for _ in range(16)]
motes = [only("inside cell hole build acid", glow_disc("mote", dust_m)) for _ in range(26)]
MOTE = rng.uniform(0, 1, (26, 4))


def pose_hand(t, curl, sweep):
    """curl bends the fingers towards us. sweep: how far new bone has come, from wrist to fingertips."""
    places = {}
    for i, (ang, kx, kz, lengths, thick, chain) in enumerate(hand):
        end_ = Vector((kx, 0, kz))
        way = Vector((math.sin(math.radians(ang * .5)), 0, math.cos(math.radians(ang * .5))))
        p_ = end_ - way * lengths[0]
        for j, (L_, ob) in enumerate(zip(lengths, chain)):
            if j:
                bend = math.radians(curl * (26 + 22 * j) * (1 + .22 * math.sin(1.3 * t + .8 * i)) + 3 * math.sin(1.5 * t + i + j))
                a_ = math.radians(ang)
                way = Vector((math.sin(a_) * math.cos(bend), -math.sin(bend), math.cos(a_) * math.cos(bend)))
            ob.location, ob.rotation_mode = p_, "QUATERNION"
            ob.rotation_quaternion = way.to_track_quat("Z", "Y")
            places[i, j] = (p_.copy(), way.copy(), L_, thick)
            z_ = p_.z + L_ * .5
            k_ = smooth(sweep - z_, 0, .7)
            set_tint(ob, np.tile(OLD * (1 - k_) + NEW * k_, (len(ob.data.vertices), 1)))
            p_ = p_ + way * (L_ + .035)
    for o in wrist:
        k_ = smooth(sweep - o.location.z - (1.5 if o.location.z < -1 else 0), 0, .7)
        set_tint(o, np.tile(OLD * (1 - k_) + NEW * k_, (len(o.data.vertices), 1)))
    return places


# ---------- words ----------
label("what1", "INSIDE YOUR HIP", (1, .92, .80))
label("name", "OSTEOCLAST", (1, .45, .50))
label("name2", "THE BONE EATER", (1, .92, .85))
label("weeks", "2 TO 4 WEEKS", (1, .80, .12))
label("blast", "OSTEOBLASTS", (.45, .95, 1))
label("blast2", "THE BUILDERS", (1, .95, .88))
label("year", "ABOUT 10% A YEAR", (1, .80, .12))

# ---------- light ----------
key = light("AREA", (-3, -4, 5), (0, 0, 0), (1, .90, .78), 0, 2.2)
fill = light("AREA", (5, -4, 2), (0, 0, 0), (.95, .30, .28), 0, 5, shadow=False)
back = light("AREA", (1, 7, 3), (0, 0, 0), (1, .42, .30), 0, 4, shadow=False)
lamp = light("POINT", (0, 0, 0), (0, 1, 0), (1, .85, .70), 0, .4, shadow=False)
sc.world = bpy.data.worlds.new("dark")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"].inputs
cam.data.clip_start, cam.data.clip_end = .03, 200
a.samples = min(a.samples, 10)
ALL = {o for v_ in SETS.values() for o in v_}


def air(colour, reach):
    bg[0].default_value, bg[1].default_value = (*colour, 1), 1
    for per, c_ in fogs:
        per.default_value, c_.default_value = -1 / reach, (*colour, 1)


def aim_light(ob, loc, target, energy):
    ob.location, ob.data.energy = loc, energy
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def float_dust(t, lo, hi, size=.05):
    for i, o in enumerate(motes):
        m_ = MOTE[i]
        o.location = [lo[d] + (hi[d] - lo[d]) * ((m_[d] + .03 * t * (1 + m_[3])) % 1) for d in range(3)]
        face_cam(o, size * (.5 + m_[3]))


def pose(t):
    k = shot_at(t)
    u, x = t - S[k], (t - S[k]) / (E[k] - S[k])
    for o in ALL:
        o.hide_render = o not in SETS[k]
    for key_ in labels:
        labels[key_].hide_render = True
    for l_ in (key, fill, back, lamp, acid_light):
        l_.data.energy = 0
    roll = .6 * math.sin(.8 * t)

    if k in ("intro", "end"):
        air((.0015, .004, .012), 60)
        last = k == "end"
        sweep = -3.5 + 8.5 * ease(t, C["tenth"] - .3, C["tenth"] + 2.3) if last else -9
        places = pose_hand(t, .10 + (.55 * ease(t, C["you"] - .5, C["you"] + .4) if last else .05 * math.sin(t)), sweep)
        shape_ = eater(t)
        move(tiny, shape_)
        count = len(crawl) if last else 3 + int(21 * ease(t, C["eating"] + .2, E[k] - .1))
        for i, o in enumerate(crawl):
            f_, j_, s_ = WHERE[i]
            p_, way, L_, thick = places[f_, min(j_, len(places) and 2)]
            s_ = (s_ + .05 * math.sin(.9 * t + i) + .03 * t) % .9 + .05
            o.location = p_ + way * (L_ * s_) + Vector((0, -thick * .78, 0))
            o.rotation_mode, o.rotation_quaternion = "QUATERNION", Vector((0, -1, 0)).to_track_quat("Z", "Y")
            o.scale = (thick * 1.05 * (1 if i < 8 else .75),) * 3
            o.hide_render = i >= count
        aim_light(key, (-2.5, -5, 4), (0, 0, 1), 420)
        if last:
            aim((1.2 - 1.6 * x, -9.0 + 1.9 * x, 1.1), (-.1, 0, 1.25), 41, roll)
            put("year", 0, .84, .125, ease(t, C["tenth"], C["tenth"] + .25) * (1 - ease(t, C["you"] - .5, C["you"] - .2)))
        else:
            near_ = ease(t, C["eating"] - .5, E[k])
            p_, way, L_, _ = places[1, 1]
            spot = p_ + way * (L_ * .5)
            aim(Vector((.9, -8.4, 1.3)).lerp(spot + Vector((.25, -1.9, -.1)), near_), Vector((0, 0, 1.0)).lerp(spot, near_), 44, roll)
    elif k == "inside":
        air((.045, .008, .006), 7.5)
        y = -5.2 + 5.8 * (.4 * x + .6 * ease(x, 0, 1))
        aim((PATHX(y), y, PATHZ(y)), (PATHX(y + 2.2) + .1, y + 2.2, PATHZ(y + 2.2) - .05), 74, 5 * math.sin(.6 * t))
        aim_light(key, (PATHX(y) - .5, y - .4, PATHZ(y) + .6), (0, y + 4, 0), 42)
        lamp.location, lamp.data.energy = (PATHX(y + 5), y + 5.5, PATHZ(y + 5)), 210
        float_dust(t, (-1, y + 1, -1.4), (1, y + 7, 1.4), .05)
        put("what1", 0, .72, .125, between(t, S[k] + .25, E[k] - .5, .2))
    elif k == "cell":
        air((.040, .006, .006), 9)
        seen = ease(t, C["this"] - .9, C["this"] + .1)
        move(beast, eater(t))
        y0 = 4.2
        beast.location = (PATHX(y0) - .15 + .9 * (1 - seen), y0 + 1.6 - 1.3 * seen - .12 * max(0, t - C["this"]), PATHZ(y0) - 1.02)
        beast.rotation_euler = (.34, -.10 + .05 * math.sin(2 * t), .2 * math.sin(.7 * t))
        beast.scale = (.92,) * 3
        y = 1.05 + .75 * x
        aim((PATHX(y), y, PATHZ(y) + .42), (PATHX(y0) - .05, y0, PATHZ(y0) - .55), 54, roll)
        aim_light(key, (PATHX(y) - .6, y + .3, PATHZ(y) + .8), (PATHX(y0), y0, -.8), 20 + 50 * seen)
        lamp.location, lamp.data.energy = (PATHX(7.4), 7.6, .3), 170
        float_dust(t, (-1, y + .6, -1.2), (1, y + 5, 1.5), .035)
        put("name", 0, .74, .17, ease(t, C["fused"] - .1, C["fused"] + .15))
        put("name2", 0, .58, .075, ease(t, C["fused"] + .15, C["fused"] + .4))
    elif k == "acid":
        air((.020, .006, .008), 16)
        eat = ease(t, C["acid"] - .2, E[k] + .5)
        sit = ease(t, S[k] - .1, C["seals"] + .15)
        z_ = CUT_Z - .62 * DEEP * eat * CUT_P
        move(cut, np.stack([cx, cy, z_], -1).reshape(-1, 3))
        move(face, np.stack([fx, 0 * fx, z_[:, :1] + (-5 - z_[:, :1]) * fz], -1).reshape(-1, 3))
        wet_ = np.exp(-((fx / 1.5) ** 2)) * np.exp(-fz * 9) * eat
        set_tint(face, FACE_C * (1 - wet_.reshape(-1, 1) * .8) + np.array((.45, .75, .10)) * wet_.reshape(-1, 1) * .8)
        v_ = eater(t, .5) * (1.75, 1.75, 1.9)
        v_[:, 1] = np.maximum(v_[:, 1], .012)                                                  # the cell is cut open as well
        v_[:, 2] += .10 + .9 * (1 - sit) - .05 * eat
        under = (BALL_V[:, 2] < 0) & (np.hypot(v_[:, 0], v_[:, 1]) < 1.5)
        v_[under, 2] += -.16 * eat * np.abs(np.sin(9 * v_[under, 0] + 2 * t))                     # the frilled mouth
        move(half, v_)
        for i, o in enumerate(seeds):
            o.location = (-1.1 + .44 * i, .0, .52 + .9 * (1 - sit) + .20 * math.sin(2.4 * i) - .10 * abs(i - 2.5) + .02 * math.sin(2 * t + i))
            o.scale = (1, .25, 1)
        for i, o in enumerate(drops):
            d_ = DROP[i]
            life = (t * (.9 + .6 * d_[1]) + d_[2]) % 1
            x_ = (d_[0] - .5) * 2.1
            top_, low_ = .05, float(np.interp(x_, cx[:, 0], z_[:, 0]))
            o.location = (x_, -.06, top_ + (low_ - top_) * life ** 1.6)
            face_cam(o, (.07 + .09 * d_[3]) * math.sin(math.pi * life) * ease(t, C["acid"] - .35, C["acid"] + .1) + .001)
        pool.location = (0, -.12, -.30)
        face_cam(pool, 2.3 * eat ** .5 + .001)
        acid_on.default_value = 1.3
        acid_light.location, acid_light.data.energy = (0, -.7, -.25), 65 * eat
        aim_light(key, (-3.5, -5, 4.5), (0, 0, 0), 520)
        aim_light(fill, (5, -4, 2), (0, 0, 0), 150)
        aim_light(back, (1, 6, 4), (0, 0, 0), 260)
        float_dust(t, (-3, -2, .6), (3, 5, 3), .05)
        aim((-.5 + .5 * x, -6.6 + 1.9 * x, .95 - .35 * x), (0, 0, .05), 46, roll)
    elif k == "hole":
        air((.022, .006, .008), 17)
        off = ease(t, S[k] + .05, C["hole"] + .15)
        move(patch, np.stack([gx_, gy_, OPEN_Z - DEEP * OPEN_P], -1).reshape(-1, 3))
        set_tint(patch, (OPEN_C * (1 - .55 * OPEN_P[..., None]) + np.array((.10, .05, .02)) * OPEN_P[..., None]).reshape(-1, 3))
        move(beast, eater(t) * (1.7, 1.7, 1.7))
        beast.location, beast.rotation_euler, beast.scale = (.1 + 3.0 * off, .2 + 1.7 * off, .12), (0, 0, .5 * off), (1,) * 3
        pool.location = (0, 0, -.75)
        face_cam(pool, 1.5)
        acid_on.default_value = .55 * (1 - .6 * ease(t, C["hole"], E[k]))
        acid_light.location, acid_light.data.energy = (0, 0, -.1), 26 * (1 - .6 * x)
        aim_light(key, (-4, -2, 3.2), (0, 0, -.3), 520)
        aim_light(back, (2, 7, 3), (0, 1, 0), 240)
        float_dust(t, (-3, -2, .5), (3, 4, 3), .05)
        aim((-.5, -4.7 + .9 * x, 4.0 - .5 * x), (.1, .25, -.25), 46, roll)
        put("weeks", 0, .72, .14, ease(t, S[k] + .15, S[k] + .4))
    else:
        air((.022, .012, .010), 17)
        come = ease(t, C["builders"] - .9, C["builders"] + .3)
        fills = ease(t, C["builders"] + .2, C["new"] + .7)
        away = ease(t, C["new"] + .1, C["new"] + 1.0)
        left = OPEN_P * (1 - fills)
        move(patch, np.stack([gx_, gy_, OPEN_Z - DEEP * left + .05 * OPEN_P * fills], -1).reshape(-1, 3))
        fresh = (OPEN_P * fills)[..., None]
        set_tint(patch, np.clip((OPEN_C * (1 - .55 * OPEN_P[..., None] * (1 - fills))) * (1 - fresh) + np.array((1.0, .84, .55)) * fresh, 0, 1).reshape(-1, 3))
        for i, o in enumerate(builders):
            r0, a0, s_ = SEAT[i]
            r1 = r0 + 5.5 * (1 - ease(come, .012 * i, .66 + .012 * i)) + (1.6 + .6 * (i % 3)) * away
            a1 = a0 + .7 * (1 - come)
            x_, y_ = r1 * math.cos(a1), r1 * math.sin(a1)
            inside_ = float(pit(np.array(x_), np.array(y_)))
            o.location = (x_, y_, float(ground(np.array(x_), np.array(y_))) - DEEP * inside_ * (1 - fills) + .20 + .05 * abs(math.sin(7 * t + i)))
            o.rotation_euler, o.scale = (.10 * math.sin(6 * t + i), .10 * math.cos(5 * t + i), a1 + 1.57), (s_ * (1 + .05 * math.sin(9 * t + i)),) * 3
        aim_light(key, (-4, -3, 4.5), (0, 0, 0), 640)
        aim_light(fill, (5, -4, 2), (0, 0, 0), 90)
        aim_light(back, (2, 7, 3), (0, 1, 0), 260)
        lamp.location, lamp.data.energy = (0, 0, .8), 30 * fills
        float_dust(t, (-3, -2, .5), (3, 4, 3), .05)
        aim((.5 - .5 * x, -4.6, 3.8 - .5 * x), (0, .2, -.15), 46, roll)
        put("blast", 0, .74, .16, ease(t, C["builders"] - .1, C["builders"] + .15))
        put("blast2", 0, .59, .075, ease(t, C["builders"] + .15, C["builders"] + .4))


render_all(pose, transparent=False, exposure=.1)
