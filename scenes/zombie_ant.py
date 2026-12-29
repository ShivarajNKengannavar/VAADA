"""The fungus that takes over an ant: a dark macro story in a rainforest.

blender -b --factory-startup -P zombie_ant.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
The ant faces +X and stands on z = 0. Each shot has its own set; only that set is visible.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

rng = np.random.default_rng(21)
S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
ACID = (.45, 1.0, .10)


# ---------- materials ----------
def veined(name, rough=.34):
    """Dark shell. "infect" makes thin glowing veins show through it."""
    m = material(name, (1, 1, 1), rough, 0, tint=True, bump=.10, scale=38, coat=.7)
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    co, warp, vo, ramp, mul, mix = (t.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexNoise", "ShaderNodeTexVoronoi", "ShaderNodeMapRange", "ShaderNodeMath", "ShaderNodeVectorMath"))
    val = t.nodes.new("ShaderNodeValue")
    warp.inputs["Scale"].default_value = 3.0
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = (.35, .35, .35)
    t.links.new(co.outputs["Object"], warp.inputs["Vector"])
    t.links.new(warp.outputs["Color"], mix.inputs[0])
    t.links.new(co.outputs["Object"], mix.inputs[2])
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 7.5
    t.links.new(mix.outputs[0], vo.inputs["Vector"])
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .028, .0
    t.links.new(vo.outputs["Distance"], ramp.inputs["Value"])
    mul.operation = "MULTIPLY"
    t.links.new(ramp.outputs[0], mul.inputs[0])
    t.links.new(val.outputs[0], mul.inputs[1])
    val.outputs[0].default_value = 0
    b.inputs["Emission Color"].default_value = (*ACID, 1)
    t.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    return m, val.outputs[0]


def see_through(name, color, body=.05, edge=1.6):
    """Like an X-ray: only the outline glows."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    t = m.node_tree
    t.nodes.clear()
    lw, em, tr, mix, out, rng_ = (t.nodes.new(k) for k in ("ShaderNodeLayerWeight", "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial", "ShaderNodeMapRange"))
    lw.inputs["Blend"].default_value = .35
    em.inputs[0].default_value, em.inputs[1].default_value = (*color, 1), edge
    rng_.inputs["To Min"].default_value, rng_.inputs["To Max"].default_value = body, .75
    t.links.new(lw.outputs["Facing"], rng_.inputs["Value"])
    t.links.new(rng_.outputs[0], mix.inputs[0])
    t.links.new(tr.outputs[0], mix.inputs[1])
    t.links.new(em.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    return m


shell, infect = veined("shell")
limb = material("limb", (.13, .035, .014), .38, bump=.08, scale=50, coat=.5)
eye_m = material("eye", (.012, .010, .012), .16, coat=1, bump=.0)
hair_m = material("hair", (.85, .50, .20), .5, glow=(1, .55, .2), strength=.05)
mould_m = material("mould", (.86, .88, .78), .8, glow=(.8, .9, .7), strength=.06)
jaw_m = material("jaw", (.055, .014, .008), .26, coat=.9)
xray = see_through("xray", (.10, .55, 1.0))
fungus = material("fungus", (.55, .95, .20), .4, glow=ACID, strength=1.1)
spore_m = material("spore", (.88, .92, .62), .35, coat=.4, glow=(.75, 1, .35), strength=.55)
stalk_m = material("stalk", (.42, .17, .06), .5, bump=.35, scale=14, coat=.25, glow=(.9, .3, .05), strength=.05)
tip_m = material("tip", (.90, .62, .30), .55, bump=.5, scale=22, glow=(1, .6, .2), strength=.12)
nodes_ = eye_m.node_tree                                  # tiny facets on the eyes
vor, bmp, cor = (nodes_.nodes.new(k) for k in ("ShaderNodeTexVoronoi", "ShaderNodeBump", "ShaderNodeTexCoord"))
vor.inputs["Scale"].default_value, bmp.inputs["Strength"].default_value = 75, .55
nodes_.links.new(cor.outputs["Object"], vor.inputs["Vector"])
nodes_.links.new(vor.outputs["Distance"], bmp.inputs["Height"])
nodes_.links.new(bmp.outputs[0], nodes_.nodes["Principled BSDF"].inputs["Normal"])


# ---------- shapes ----------
def sweep(points, radii, sides=10):
    """A tube along points; radii may be one number per point or (sideways, upwards) pairs."""
    pts = np.asarray(points, float)
    r = np.asarray(radii, float)
    r = np.stack([r, r], 1) if r.ndim == 1 else r
    tan = np.gradient(pts, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    up = np.array((0, 0, 1.0)) if abs(tan[0][2]) < .8 else np.array((1.0, 0, 0))
    q = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    rows = []
    for p_, d_, (a_, b_) in zip(pts, tan, r):
        side = np.cross(d_, up)
        side /= np.linalg.norm(side)
        up = np.cross(side, d_)
        rows.append(p_ + np.outer(np.cos(q) * a_, side) + np.outer(np.sin(q) * b_, up))
    n = len(pts)
    f = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(n - 1) for k in range(sides)]
    return np.concatenate(rows), f + [tuple(range(sides))[::-1], tuple(range((n - 1) * sides, n * sides))]


def tube(name, points, radii, mat, sides=10, tint=None):
    v, f = sweep(points, radii, sides)
    return mesh(name, v, f, mat, tint=None if tint is None else np.tile(tint, (len(v), 1)))


def join(shapes):
    """[(verts, faces)] -> one pair."""
    v, f, n = [], [], 0
    for a_, b_ in shapes:
        v.append(a_)
        f += [tuple(n + i for i in q) for q in b_]
        n += len(a_)
    return np.concatenate(v), f


def fuzz(points, normals, n, length, seed, lean=(-.5, 0, 0), wide=.0045):
    """Many fine hairs. Returns the vertices, the vertices with no length yet, and the faces."""
    r_ = np.random.default_rng(seed)
    pick = r_.integers(0, len(points), n)
    p_, d_ = points[pick] + r_.normal(0, .012, (n, 3)), normals[pick] + np.asarray(lean) * r_.uniform(.3, 1, (n, 1)) + r_.normal(0, .22, (n, 3))
    d_ /= np.linalg.norm(d_, axis=1, keepdims=True)
    long_ = length * r_.uniform(.45, 1.1, (n, 1))
    side = np.cross(d_, (.3, .5, .8))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(d_, side)
    ring = [side * math.cos(q) + other * math.sin(q) for q in (0, 2.09, 4.19)]
    bend = np.array((0, 0, -.22)) * long_
    v = np.stack([p_ + wide * k for k in ring] + [p_ + d_ * long_ * .55 + .65 * wide * k for k in ring] + [p_ + d_ * long_ + bend], 1)
    zero = np.repeat(p_[:, None], 7, 1)
    f = []
    for i in range(0, 7 * n, 7):
        f += [(i, i + 1, i + 4, i + 3), (i + 1, i + 2, i + 5, i + 4), (i + 2, i, i + 3, i + 5), (i + 3, i + 4, i + 6), (i + 4, i + 5, i + 6), (i + 5, i + 3, i + 6)]
    return v.reshape(-1, 3), zero.reshape(-1, 3), f


def blob(name, mat, at, r, detail=5, shape=None, colour=None):
    """A smooth body part. shape(unit sphere points) may push it into form. Returns object, points, normals."""
    ob = ball(name, mat, 1.0, detail)
    u = np.array([v.co for v in ob.data.vertices])
    v = (shape(u) if shape else u) * np.asarray(r, float) + np.asarray(at, float)
    nrm = u / np.asarray(r, float)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    move(ob, v)
    if colour is not None:
        set_tint(ob, colour(u) if callable(colour) else np.tile(colour, (len(u), 1)))
    return ob, v, nrm


def empty(name):
    return link(bpy.data.objects.new(name, None))


def growing(name, lines, thick, mat):
    """Threads that can grow: set .data.bevel_factor_end from 0 to 1."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", thick, 2
    for ln in lines:
        s_ = cu.splines.new("POLY")
        s_.points.add(len(ln) - 1)
        s_.points.foreach_set("co", np.hstack([ln, np.ones((len(ln), 1))]).ravel())
    cu.materials.append(mat)
    return link(bpy.data.objects.new(name, cu))


# ---------- the ant ----------
DARK, WARM = np.array((.085, .020, .009)), np.array((.24, .066, .022))
HIPS = np.array(((.52, .15, .48), (.18, .17, .45), (-.16, .15, .46)))
REST = np.array(((1.30, .85, 0), (.10, 1.25, 0), (-1.20, 1.05, 0)))
LONG = (.80, .82)


def gaster_shape(u):
    ring = .5 + .5 * np.sin(11 * u[:, 0] + .8)
    return u * (1 + .022 * ring ** 6 - .10 * np.clip(-u[:, 0], 0, 1) ** 2)[:, None]


def head_shape(u):
    v = u.copy()
    v[:, 1] *= 1 - .20 * u[:, 0]                          # wide at the back, narrow at the mouth
    v[:, 0] += .16 * np.exp(-(u[:, 1] / .35) ** 2) * (u[:, 0] < 0) * u[:, 0] ** 2
    return v


def shade(u, light_=0.0):
    return DARK + (WARM - DARK) * np.clip(.35 + .45 * u[:, 2:3] * -1 + light_ + .15 * np.sin(7 * u[:, :1]), 0, 1)


class Ant:
    parts = None                                          # made once, then copied

    def __init__(self):
        self.root, self.head = empty("ant"), empty("head")
        self.head.parent, self.head.location = self.root, (.66, 0, .70)
        if Ant.parts is None:
            Ant.parts = self.make()
            obs = {k: v[0] for k, v in Ant.parts.items()}
        else:
            obs = {k: copy_of(v[0]) for k, v in Ant.parts.items()}
        self.ob = obs
        for k, (_, on_head) in Ant.parts.items():
            obs[k].parent = self.head if on_head else self.root
        for k, at in (("jaw0", (.66, -.17, -.07)), ("jaw1", (.66, .17, -.07)), ("feel0", (.60, -.13, .17)), ("feel1", (.60, .13, .17))):
            obs[k].location = at
        self.legs = [[obs[f"{n_}{i}"] for n_ in ("thigh", "shin", "foot", "hip")] for i in range(6)]

    def make(self):
        out, skin = {}, []

        def add(key, ob, on_head=False):
            out[key] = (ob, on_head)
        belly, p1, n1 = blob("belly", shell, (-1.42, 0, .66), (.80, .53, .52), 5, gaster_shape, lambda u: shade(u, .25 * (np.sin(11 * u[:, :1] + .8) > .93)))
        add("belly", belly)
        chest, p2, n2 = blob("chest", shell, (.34, 0, .66), (.40, .27, .27), 5, None, shade)
        add("chest", chest)
        rear, p3, n3 = blob("rear", shell, (-.12, 0, .60), (.38, .22, .24), 5, None, shade)
        add("rear", rear)
        waist, p4, n4 = blob("waist", shell, (-.56, 0, .56), (.11, .13, .24), 4, None, shade)
        add("waist", waist)
        add("link", tube("link", [(-.40, 0, .50), (-.56, 0, .46), (-.80, 0, .55)], [.07, .075, .08], limb))
        add("neck", tube("neck", [(.55, 0, .68), (.70, 0, .70), (.84, 0, .72)], [.11, .09, .12], limb))
        skin = np.concatenate([p1, p2, p3, p4]), np.concatenate([n1, n2, n3, n4])
        v, zero, f = fuzz(*skin, 1500, .17, 3)
        add("fur", mesh("fur", v, f, hair_m))
        v, zero, f = fuzz(*skin, 5200, .30, 9, (0, 0, .1), .006)
        mould = mesh("mould", v, f, mould_m)
        self.mould = (mould, v, zero)
        add("mould", mould)
        # the head, in its own space with the neck at the origin
        skull, p5, n5 = blob("skull", shell, (.38, 0, .03), (.44, .42, .33), 5, head_shape, shade)
        add("skull", skull, True)
        v, zero, f = fuzz(p5, n5, 520, .13, 4, (.3, 0, 0))
        add("face", mesh("face", v, f, hair_m), True)
        for i, s in enumerate((-1, 1)):
            add(f"eye{i}", blob("eye", eye_m, (.42, .345 * s, .13), (.125, .075, .15), 5)[0], True)
            u = np.linspace(0, 1, 26)
            arc = np.stack([.50 * u, s * (.15 * np.sin(np.pi * u ** .8) - .20 * u), -.05 * u], 1)
            shapes = [sweep(arc, np.stack([.105 * (1 - u) ** .8 + .018, .07 * (1 - u) + .02], 1), 14)]
            for k, w in enumerate((.42, .54, .66, .78, .90)):      # teeth on the inner side
                j = int(w * 25)
                base = arc[j] + (0, -s * (.105 * (1 - w) ** .8 - .005), 0)
                shapes.append(sweep([base, base + (.02, -s * .035, 0), base + (.045, -s * (.085 - .03 * w), 0)], [.028, .017, .003], 8))
            add(f"jaw{i}", mesh("jaw", *join(shapes), jaw_m), True)
            bend = np.array(((0, 0, 0), (.10, .20, .18), (.24, .40, .30), (.30, .46, .31))) * (1, s, 1)
            u2 = np.linspace(0, 1, 64)[:, None]
            whip = bend[-1] + np.hstack([.95 * u2, s * .22 * u2 + 0 * u2, .10 * np.sin(2.4 * u2) - .42 * u2 ** 2])
            knots = .021 * (1 + .34 * np.abs(np.sin(np.linspace(0, 11 * np.pi, 64)))) * np.linspace(.9, 1.25, 64)
            add(f"feel{i}", mesh("feel", *join([sweep(bend, [.030, .026, .028, .034], 10), sweep(whip, knots, 10)]), limb), True)
        z_ = np.linspace(0, 1, 15)[:, None]
        axis = np.hstack([0 * z_, 0 * z_, z_])
        thigh = sweep(axis, .048 + .048 * np.sin(np.pi * z_[:, 0] ** .8), 12)
        shin_r = .036 + .026 * np.sin(np.pi * z_[:, 0] ** 1.3)
        q = rng.uniform(0, 2 * np.pi, 90)
        at = rng.uniform(.08, .97, 90)
        pts = np.stack([.05 * np.cos(q), .05 * np.sin(q), at], 1)
        v, _, f = fuzz(pts, np.stack([np.cos(q), np.sin(q), 0 * q + .7], 1), 150, .11, 6, (0, 0, .5), .005)
        shin = join([sweep(axis, shin_r, 12), (v, f)])
        toe = sweep(axis, .024 * (1 + .35 * np.abs(np.sin(5 * np.pi * z_[:, 0]))), 8)
        made = {"thigh": mesh("thigh", *thigh, limb), "shin": mesh("shin", *shin, limb), "foot": mesh("foot", *toe, limb)}
        hip = blob("hip", limb, (0, 0, 0), (.11, .11, .13), 3)[0]
        for i in range(6):
            for k, ob in (*made.items(), ("hip", hip)):
                add(f"{k}{i}", ob if i == 0 else copy_of(ob))
        return out

    def show(self, on, mould=False):
        for k, o in self.ob.items():
            o.hide_render = not on or (k == "mould" and not mould)

    def dress(self, mat):
        """Another material for the shell and the limbs, or None for the usual one."""
        for k, o in self.ob.items():
            if k not in ("mould", "fur", "face"):
                o.material_slots[0].link = "OBJECT" if mat else "DATA"
                if mat:
                    o.material_slots[0].material = mat
            elif mat:
                o.hide_render = True

    def pose(self, at, turn, stride=0.0, reach=.34, feet=None, ground=None, body=(0, 0, 0), tilt=(0, 0, 0), look=(0, 0, 0), jaws=.35, feel=(0, 0), curl=0.0, front=0.0):
        """stride: how many steps so far. feet: tuck the feet in sideways. ground(x, y) gives the height of what it stands on."""
        self.root.matrix_world = Matrix.Translation(Vector(at)) @ (turn if isinstance(turn, Matrix) else Euler(turn).to_matrix().to_4x4())
        lift, tip = Vector(body), Euler(tilt).to_matrix()
        for k, (_, on_head) in Ant.parts.items():
            if not on_head and k[:-1] not in ("thigh", "shin", "foot", "hip"):
                self.ob[k].matrix_basis = Matrix.Translation(lift) @ tip.to_4x4()
        self.head.matrix_basis = Matrix.Translation(lift + tip @ Vector((.66, 0, .70))) @ (tip @ Euler(look).to_matrix()).to_4x4()
        for i, s in enumerate((-1, 1)):
            self.ob[f"jaw{i}"].rotation_euler = (0, 0, s * jaws)
            self.ob[f"feel{i}"].rotation_euler = (.12 * feel[1] * s, .35 * feel[0] + .1 * i * feel[1], s * .25 * feel[1])
        for i in range(6):
            pair, s = i % 3, -1 if i < 3 else 1
            ph = (stride + (.5 if (pair + (i < 3)) % 2 else 0)) % 1
            back = 1 - 2 * ph / .62 if ph < .62 else -1 + 2 * ease(ph, .62, 1)
            up = math.sin(math.pi * (ph - .62) / .38) if ph > .62 else 0
            foot = REST[pair] * (1, s, 1)
            if feet is not None:
                foot = foot * (1, feet, 1)
            foot = foot * (1 - .55 * curl) + np.array((reach * back, 0, .30 * up + .30 * curl))
            foot[0] -= front * (pair == 0)
            if ground:
                foot[2] += ground(foot[0], foot[1])
            hip = np.array(lift + tip @ Vector(HIPS[pair] * (1, s, 1)))
            ankle = foot + np.array((-.10 * (1 if pair else -1), -.13 * s, .20))
            d_ = ankle - hip
            dist = min(np.linalg.norm(d_), .985 * sum(LONG))
            d_ /= np.linalg.norm(d_)
            a_ = (LONG[0] ** 2 - LONG[1] ** 2 + dist ** 2) / (2 * dist)
            h_ = math.sqrt(max(0, LONG[0] ** 2 - a_ ** 2))
            pole = np.array((.10 * (1 - pair), .45 * s, 1.0))
            pole -= d_ * (pole @ d_)
            knee = hip + d_ * a_ + pole / np.linalg.norm(pole) * h_
            ankle = hip + d_ * dist
            for ob, p_, q_ in zip(self.legs[i][:3], (hip, knee, ankle), (knee, ankle, foot)):
                v = Vector(q_ - p_)
                ob.matrix_basis = Matrix.Translation(Vector(p_)) @ v.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, max(.05, v.length), 1))
            self.legs[i][3].location = hip


ant = Ant()
MOULD = ant.mould
others = [Ant() for _ in range(3)]

# ---------- the forest behind everything ----------
sets = {k: [] for k in ("dark", "slab", "muscle", "brain", "stem", "leaf", "floor")}


def keep(name, *obs):
    sets[name] += obs
    return obs[0]


woods = empty("woods")
for i in range(90):                                       # light between far leaves, blurred by the lens
    c_ = ((.10, .75, .55), (.25, .85, .30), (.95, .60, .18))[int(rng.choice(3, p=(.5, .35, .15)))]
    o = ball("bokeh", glowing("bokeh", c_, float(rng.uniform(.10, .55))), float(rng.uniform(.3, .9)), 2)
    a_, far = rng.uniform(0, 2 * math.pi), rng.uniform(15, 24)
    o.location, o.parent = (far * math.cos(a_), far * math.sin(a_), rng.uniform(-10, 13)), woods
    keep("dark", o)
mote = ball("mote", glowing("mote", (.75, 1, .7), 1.2), .012, 1)
motes = [mote] + [copy_of(mote) for _ in range(59)]
MOTE = rng.uniform(-1, 1, (60, 3)) * (4, 3, 3)

# ---------- set: a slice of the shell ----------
AT = {"slab": Vector((0, 60, 0)), "muscle": Vector((0, 120, 0)), "brain": Vector((0, 180, 0)), "stem": Vector((60, 0, 0)), "leaf": Vector((120, 0, 0)), "floor": Vector((180, 0, 0))}
slab_m = material("slab", (1, 1, 1), .42, tint=True, bump=.30, scale=9, coat=.45)
u_, w_ = np.linspace(-4, 4, 110), np.linspace(0, 3.4, 46)


def crust(x, y):
    return .10 * noise2(x * 1.1, y * 1.1 + 3, 5) + .035 * noise2(x * 4, y * 4, 6)


X, Y = np.meshgrid(u_, w_, indexing="ij")
top = np.stack([X, Y, crust(X, Y)], -1).reshape(-1, 3)
keep("slab", mesh("crust", top, grid_faces(110, 46), slab_m, tint=DARK * 2.6 + .05 * noise2(X * 2, Y * 2, 8).reshape(-1, 1) * np.array((1, .4, .2)))).location = AT["slab"]
Z = np.linspace(0, 1, 60)
X, K = np.meshgrid(u_, Z, indexing="ij")
face = np.stack([X, 0 * X, crust(X, 0 * X) - 4.2 * K], -1)
deep = 4.2 * K + .06 * noise2(X * 2, K * 9, 4)
stops = (0, .10, .12, .42, .45, .80, .84, 1.0, 4.2)
cols = np.array(((.10, .025, .01), (.16, .045, .015), (.42, .16, .05), (.30, .10, .03), (.55, .25, .08), (.40, .14, .05), (.12, .02, .02), (.50, .06, .05), (.20, .012, .02)))
paint = np.stack([np.interp(deep, stops, cols[:, i]) for i in range(3)], -1) * (1 + .16 * np.sin(38 * deep + 2 * noise2(X, K * 4, 2)) * (deep < .84))[..., None]
keep("slab", mesh("face", face.reshape(-1, 3), grid_faces(110, 60, flip=True), slab_m, tint=paint.reshape(-1, 3))).location = AT["slab"]
v, _, f = fuzz(top, np.tile((0, 0, 1.0), (len(top), 1)), 130, 1.1, 12, (.5, 0, 0), .022)
keep("slab", mesh("bristles", v, f, hair_m)).location = AT["slab"]
seed = keep("slab", blob("seed", spore_m, (0, 0, 0), (.34, .17, .17), 4, lambda u: u * (1 + .05 * np.sin(9 * u[:, :1])))[0])
z_ = np.linspace(0, 1, 40)[:, None]
drill = keep("slab", growing("drill", [np.hstack([.10 * np.sin(5 * z_) * z_, 0 * z_ - .06, .12 - 1.35 * z_])], .055, fungus))
drill.location = AT["slab"]
roots = []
for i in range(16):
    a_ = math.pi * (.06 + .88 * i / 15)
    p_ = np.array((-.10, -.07, -1.22))
    walk = [p_]
    for j in range(26):
        a_ += rng.normal(0, .20)
        p_ = p_ + .10 * np.array((math.cos(a_), 0, -abs(math.sin(a_)))) + (0, rng.normal(-.002, .004), 0)
        walk.append(p_)
    roots.append(np.array(walk))
branch = keep("slab", growing("branch", roots, .026, fungus))
branch.location = AT["slab"]

# ---------- set: between the muscle fibres ----------
flesh = material("flesh", (.50, .045, .04), .36, bump=.18, scale=6, coat=.6, glow=(.6, .03, .02), strength=.10)
FIB = [(y, z) for y, z in ((0, 0), (1.0, .28), (-1.0, .22), (.52, 1.02), (-.52, .98), (.48, -.86), (-.50, -.88), (1.52, 1.22), (-1.55, 1.15), (1.5, -.70), (-1.5, -.75), (0, 1.95), (0, -1.75))]
fibres = []
xs = np.linspace(-7, 7, 260)
for i, (y, z) in enumerate(FIB):
    line = np.stack([xs, y + .07 * np.sin(.7 * xs + i), z + .07 * np.cos(.6 * xs + 2 * i)], 1)
    o = keep("muscle", tube("fibre", line, .43 * (1 + .022 * np.sin(17 * xs)), flesh, 26))
    o.location = AT["muscle"]
    fibres.append(o)
web, cells = [], []
for i, (y, z) in enumerate(FIB):
    for k in range(11):
        x0, turn, a0 = rng.uniform(-5, 4), rng.choice((-1, 1)) * rng.uniform(1.0, 2.2), rng.uniform(0, 6.28)
        s_ = np.linspace(0, rng.uniform(1.5, 3.4), 60)
        rad = .455 + .012 * np.sin(9 * s_)
        web.append(np.stack([x0 + s_ * .9, y + .07 * np.sin(.7 * (x0 + s_ * .9) + i) + rad * np.cos(a0 + turn * s_), z + .07 * np.cos(.6 * (x0 + s_ * .9) + 2 * i) + rad * np.sin(a0 + turn * s_)], 1))
        cells += [web[-1][j] for j in range(3, 60, 9)]
bridges = []
for i in range(110):                                       # links from fibre to fibre: one network
    p_, q_ = (np.array(web[int(rng.integers(len(web)))][int(rng.integers(60))]) for _ in range(2))
    q_ = min((w[int(rng.integers(60))] for w in web), key=lambda c: abs(np.linalg.norm(np.array(c) - p_) - .75))
    s_ = np.linspace(0, 1, 16)[:, None]
    bridges.append(p_ * (1 - s_) + np.array(q_) * s_ + rng.normal(0, .10, 3) * np.sin(np.pi * s_))
net1, net2 = keep("muscle", growing("web", web, .026, fungus)), keep("muscle", growing("bridges", bridges, .019, fungus))
net1.location = net2.location = AT["muscle"]
bead = ball("bead", fungus, .062, 2)
beads = [bead] + [copy_of(bead) for _ in range(len(cells) - 1)]
BORN = rng.uniform(0, 1, len(cells))
for o, c in zip(beads, cells):
    o.location = Vector(c) + AT["muscle"]
    keep("muscle", o)

# ---------- set: inside the head ----------
calm = material("brain", (.95, .45, .60), .4, coat=.4, bump=.5, scale=9, glow=(1, .35, .55), strength=.65)
NECK = Vector((.66, 0, .70))
BR = np.array((.40, 0, .07))
for at, r_ in (((0, .085, .02), (.13, .105, .10)), ((0, -.085, .02), (.13, .105, .10)), ((.07, 0, -.05), (.10, .10, .07)), ((.02, .215, .035), (.06, .085, .07)), ((.02, -.215, .035), (.06, .085, .07))):
    keep("brain", blob("lobe", calm, np.array(NECK) + BR + at, r_, 4, lambda u: u * (1 + .06 * np.sin(8 * u[:, :1]) * np.sin(9 * u[:, 1:2])))[0]).location = AT["brain"]
hyphae, clumps = [], []
for i in range(40):                                       # threads that crawl round the brain, never into it
    p_ = np.array((-.35, rng.normal(0, .05), rng.normal(0, .05)))
    walk, d_ = [p_], np.array((1.0, 0, 0))
    aim_ = rng.normal(0, 1, 3)
    aim_ /= np.linalg.norm(aim_)
    for j in range(30):
        goal = BR + aim_ * (.34, .33, .25) + (.02, 0, -.02)
        d_ = .72 * d_ + .28 * (goal - p_) / max(.05, np.linalg.norm(goal - p_)) + rng.normal(0, .16, 3)
        d_ /= np.linalg.norm(d_)
        p_ = p_ + .040 * d_
        off = (p_ - BR) / (.215, .335, .185)              # stay outside the brain and inside the skull
        k = np.linalg.norm(off)
        if k < 1 and p_[0] > 0:
            p_ = BR + off / k * (.215, .335, .185)
        off = (p_ - (.38, 0, .03)) / (.40, .37, .29)
        k = np.linalg.norm(off)
        if k > 1 and p_[0] > .06:
            p_ = np.array((.38, 0, .03)) + off / k * (.40, .37, .29)
        walk.append(p_)
    hyphae.append(np.array(walk) + np.array(NECK))
    clumps += [walk[j] + np.array(NECK) for j in (12, 18, 24, 29)]
for i in range(90):                                       # and through the rest of the body
    c, r_ = ((-1.42, 0, .66), (.72, .46, .45)) if i % 3 else ((.12, 0, .63), (.55, .19, .20))
    p_ = np.array(c) + rng.uniform(-.7, .7, 3) * r_
    walk = [p_]
    d_ = rng.normal(0, 1, 3)
    for j in range(26):
        d_ = d_ + rng.normal(0, .5, 3)
        d_ /= np.linalg.norm(d_)
        p_ = p_ + .05 * d_
        k = np.linalg.norm((p_ - c) / r_)
        if k > 1:
            p_ = np.array(c) + (p_ - c) / k
        walk.append(p_)
    hyphae.append(np.array(walk))
threads = keep("brain", growing("threads", hyphae, .0075, fungus))
threads.location = AT["brain"]
bit = ball("bit", fungus, .017, 2)
bits = [bit] + [copy_of(bit) for _ in range(len(clumps) - 1)]
for o, c in zip(bits, clumps):
    o.location = Vector(c) + AT["brain"]
    keep("brain", o)

# ---------- sets: the plant, the leaf, the forest floor ----------
green = material("green", (1, 1, 1), .45, tint=True, bump=.12, scale=16, coat=.3)
STEM = .62


def leaf(length, width, colour, droop=.12, seed_=0, rib=.05):
    """A leaf along +X with veins raised on its lower side."""
    nu, nw = 120, 61
    u, w = np.meshgrid(np.linspace(0, 1, nu), np.linspace(-1, 1, nw), indexing="ij")
    half = width * np.sin(np.pi * np.clip(u, 0, 1) ** .75) ** .8 + .004
    x, y = length * u + .16 * length * np.abs(w) ** 1.5 * .5 * (1 - u), half * w
    side = np.abs(((u * 13 - np.abs(w) * 2.6) % 1) - .5)
    vein = np.maximum(np.exp(-(y / (.55 * rib)) ** 2), .45 * np.exp(-((side - .5) / .07) ** 2) * (1 - np.abs(w)) ** .3)
    z = -droop * length * (u - .5) ** 2 - .10 * np.abs(y) - rib * vein + .02 * noise2(x * 2 + seed_, y * 2, 3)
    c = np.asarray(colour) * (.75 + .5 * noise2(x * 1.5, y * 1.5 + seed_, 7)[..., None] * .4) + vein[..., None] * np.array((.16, .22, .05))
    return np.stack([x, y, z], -1).reshape(-1, 3), grid_faces(nu, nw), np.clip(c, 0, 1).reshape(-1, 3)


zz = np.linspace(-9, 14, 200)
stem = keep("stem", tube("stem", np.stack([.10 * np.sin(.5 * zz), .06 * np.cos(.4 * zz), zz], 1), STEM * (1 + .03 * np.sin(5 * zz)), green, 40, (.10, .26, .05)))
stem.location = AT["stem"]
q = rng.uniform(0, 2 * np.pi, 900)
pts = np.stack([STEM * np.cos(q), STEM * np.sin(q), rng.uniform(-8, 13, 900)], 1)
v, _, f = fuzz(pts, np.stack([np.cos(q), np.sin(q), 0 * q], 1), 900, .16, 8, (0, 0, .3), .006)
keep("stem", mesh("stemhair", v, f, material("stemhair", (.6, .8, .4), .6, glow=(.5, .8, .3), strength=.05))).location = AT["stem"]
v, f, c = leaf(7.5, 1.9, (.07, .24, .045), .05, 1, .15)
bitten = keep("leaf", mesh("bitten", v, f, green, tint=c))
bitten.location = AT["leaf"] + Vector((-3.4, 0, 0))
v, f, c = leaf(5.5, 1.5, (.05, .17, .05), .16, 4)
for i, (x, y, z, rot) in enumerate(((-5, 5.5, -3.5, (.2, -.3, .7)), (4, 6.5, 1.5, (-.4, .2, 2.4)), (2, 5, -5.5, (.3, .1, -.5)))):
    o = mesh("back", v, f, green, tint=c) if i == 0 else copy_of(o)
    o.location, o.rotation_euler = AT["leaf"] + Vector((x, y, z)), rot
    keep("leaf", o)
    o2 = copy_of(o)
    o2.location = AT["stem"] + Vector((x * .9, y + 1, z + 2))
    o2.rotation_euler = rot
    keep("stem", o2)
gx, gy = np.meshgrid(np.linspace(-14, 14, 150), np.linspace(-9, 16, 130), indexing="ij")
gz = .25 * noise2(gx * .35, gy * .35, 2) * (np.abs(gy) > 1.2) + .05 * noise2(gx * 1.7, gy * 1.7, 9)
soil = material("soil", (1, 1, 1), .85, tint=True, bump=.6, scale=5)
keep("floor", mesh("soil", np.stack([gx, gy, gz - .05], -1).reshape(-1, 3), grid_faces(150, 130), soil,
                   tint=np.array((.070, .042, .022)) * (1 + .7 * noise2(gx, gy, 5).reshape(-1, 1)))).location = AT["floor"]
litter = []
for k, col in enumerate(((.26, .11, .03), (.15, .055, .02), (.10, .16, .04))):
    v, f, c = leaf(3.0, .8, col, .22, 6 + k)
    litter.append(mesh("litter", v, f, green, tint=c))
for i in range(44):
    o = litter[i] if i < 3 else copy_of(litter[int(rng.integers(3))])
    y = float(rng.choice((-1, 1), p=(.35, .65)) * rng.uniform(1.9, 8))
    o.location = AT["floor"] + Vector((rng.uniform(-9, 9), y, .12 + .1 * rng.random()))
    o.rotation_euler = (rng.normal(0, .25), rng.normal(0, .25), rng.uniform(0, 6.28))
    keep("floor", o)

# ---------- the stalk that grows out, and its spores ----------
s_ = np.linspace(0, 1, 60)
STALK = np.stack([.50 + .10 * np.sin(2.4 * s_) - .85 * s_ ** 2, .30 * np.sin(2.2 * s_) * s_, .82 + 2.75 * s_ - .20 * s_ ** 2], 1)     # from behind the head, away from the leaf
stalk = growing("stalk", [STALK], .085, stalk_m)
stalk.data.splines[0].points.foreach_set("radius", 1.25 - .75 * s_ + .12 * np.sin(23 * s_))
cap = blob("cap", tip_m, (0, 0, 0), (.27, .24, .34), 4, lambda u: u * (1 + .09 * np.sin(17 * u[:, :1]) * np.sin(15 * u[:, 1:2]) * np.cos(13 * u[:, 2:3])))[0]
falling_ = blob("falling", spore_m, (0, 0, 0), (.055, .026, .026), 2)[0]
dustlike = [falling_] + [copy_of(falling_) for _ in range(149)]
DROP = rng.uniform(0, 1, (150, 5))

# ---------- light ----------
key = light("AREA", (0, 0, 5), (0, 0, 0), (1, .86, .66), 420, 3.0)
rim = light("AREA", (0, 0, 5), (0, 0, 0), (.25, .95, .85), 700, 2.5)
fill = light("AREA", (0, 0, 5), (0, 0, 0), (.45, .62, 1), 60, 5, shadow=False)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
back = sc.world.node_tree.nodes["Background"].inputs
cam.data.clip_start, cam.data.clip_end, cam.data.shift_y = .03, 200, -.05
cam.data.dof.use_dof = True


def lamps(at, k=(-3, -4, 5), r_=(2.5, 5, 4), f_=(4, -5, 0), power=(1, 1, 1)):
    for ob, off, e, p_ in ((key, k, 420, power[0]), (rim, r_, 700, power[1]), (fill, f_, 60, power[2])):
        ob.location = Vector(at) + Vector(off)
        ob.rotation_euler = (-Vector(off)).to_track_quat("-Z", "Y").to_euler()
        ob.data.energy = e * p_


def film(pos, look, fov, blur=.10, focus=None, roll=0.0):
    aim(pos, look, fov, roll)
    cam.data.dof.focus_distance = (Vector(focus if focus is not None else look) - Vector(pos)).length
    cam.data.dof.aperture_fstop = blur


def puppet(t, rate=3.2, seed_=0.0):
    """Time that moves in jerks, as if someone else pulled the strings."""
    n = math.floor(t * rate + seed_)
    f_ = t * rate + seed_ - n
    return (n + ease(f_, .12, .55 + .25 * math.sin(7.7 * n))) / rate


def twitch(t, seed_, size=1.0):
    n = math.floor(t * 5.5 + seed_)
    r_ = math.sin(127.1 * n + 311.7 * seed_) * 43758.5
    r_ -= math.floor(r_)
    return size * (r_ - .5) * 2 * math.exp(-5 * (t * 5.5 + seed_ - n)) * (r_ > .35)


def pose(t):
    k = shot_at(t)
    u = t - S[k]
    x_ = u / (E[k] - S[k])
    here = {"intro": "dark", "spore": "slab", "inside": "muscle", "brain": "brain", "climb": "stem" if t < C["lock"] - .55 else "leaf", "burst": "leaf", "rain": "floor"}[k]
    for name, obs in sets.items():
        on = name == here or (name == "dark" and here in ("stem", "leaf", "floor"))
        for o in obs:
            o.hide_render = not on
    ant.show(here not in ("slab", "muscle"), here == "leaf" and k == "burst")
    ant.dress(xray if here == "brain" else None)
    for o in others:
        o.show(here == "floor")
    for o in (stalk, cap):
        o.hide_render = k != "burst"
    for o in dustlike:
        o.hide_render = True
    for o in motes:
        o.hide_render = here in ("muscle", "brain")
    infect.default_value = 0
    back[0].default_value, back[1].default_value = (.003, .014, .016, 1), .9
    mid = Vector((0, 0, 0))
    woods.location = AT.get(here, mid)
    for o in sets["dark"]:
        o.hide_render = here in ("muscle", "brain")

    if k == "intro":
        # Face to face with it. The veins light up when we hear that it is not the ant.
        j = puppet(u, 3.4)
        glow = ease(t, C["isnt"] - .25, C["isnt"] + .25)
        infect.default_value = 3.2 * glow * (.75 + .25 * math.sin(9 * t)) + .25 * ease(t, .3, 1.0)
        walk = .55 * j
        ant.pose((walk - .5, 0, 0), (0, 0, .10 * math.sin(3 * j)), stride=j * 1.15, body=(0, 0, .05 * math.sin(8 * j)), look=(.16 * math.sin(5 * j) + twitch(t, 1, .30), .10 + twitch(t, 2, .15), .22 * math.sin(3.3 * j) + twitch(t, 3, .25)),
                 jaws=.42 + .30 * math.sin(6 * j) + twitch(t, 4, .3), feel=(math.sin(6 * j), math.cos(5 * j)))
        face_ = Vector((walk + .62, 0, .70))
        film(face_ + Vector((2.7, -1.15, .30)).lerp(Vector((3.7, -2.7, 1.0)), ease(t, .1, E[k])), face_ + Vector((-.35 * x_, 0, .24)), 42, .16, face_ + Vector((.1, -.25, .1)))
        lamps((.8, 0, .6), (2.0, -4, 4.2), (-3.5, 3, 3.5), (5, -1, -.5), (.95, 1.35, 1.2))
    elif k == "spore":
        o_ = AT["slab"]
        land = S[k] + .55
        fall_ = max(0, land - t) / .55
        seed.location = o_ + Vector((.9 * fall_, -.05 - .4 * fall_, .24 + 3.4 * fall_ ** 1.3))
        seed.rotation_euler = (1.5 * fall_, .10 + 3 * fall_, 2.2 * fall_)
        drill.data.bevel_factor_end = max(.001, ease(t, C["drill"] - .35, C["shell"] + .05))
        branch.data.bevel_factor_end = max(.001, ease(t, C["shell"] + .0, E[k] + .3))
        branch.hide_render = t < C["shell"]
        shake_ = .012 * math.sin(60 * t) * between(t, C["drill"] - .3, C["shell"], .1)
        eye = o_ + Vector((1.3, -4.4, 1.7)).lerp(Vector((-.4, -3.7, .15)), ease(t, S[k] + .3, C["shell"]))
        film(eye, o_ + Vector((shake_, 0, .25)).lerp(Vector((shake_, 0, -.85)), ease(t, C["drill"] - .4, C["shell"] + .3)), 44, .12, o_ + Vector((0, -.05, 0)))
        lamps(o_, (-2.5, -3.5, 4), (3, 4, 3.0), (2, -5, -1), (.9, 1.0, 3))
        mid = o_ + Vector((0, 0, 1))
    elif k == "inside":
        o_ = AT["muscle"]
        g1, g2 = ease(t, S[k] - .1, C["around"] + .5), ease(t, C["network"] - .7, C["network"] + .35)
        net1.data.bevel_factor_end, net2.data.bevel_factor_end = max(.001, g1), max(.001, g2)
        pull = 1 + .05 * between(t, C["network"], C["network"] + .15, .10)          # the muscles jerk: it can move them now
        for i, (o, (y, z)) in enumerate(zip(fibres, FIB)):
            o.scale = (1 / pull, 1, 1)
        for o, b_ in zip(beads, BORN):
            o.scale = (max(.001, ease(g1, .15 + .7 * b_, .3 + .7 * b_) * (1 + .15 * math.sin(6 * t + 20 * b_))),) * 3
        back[0].default_value, back[1].default_value = (.05, .006, .012, 1), .8
        eye = o_ + Vector((-3.2, -5.4, 1.9)).lerp(Vector((-1.0, -5.0, 1.0)), x_)
        film(eye, o_ + Vector((.2, .1, .15)).lerp(Vector((1.0, .1, .05)), x_), 48, .16, o_ + Vector((0, -1.5, .2)))
        lamps(o_, (-3, -3.5, 3.5), (3, 1.5, 4), (1, -4, -2.5), (1.0, .55, 2))
        flash = fungus.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        flash.default_value = 1.0 + 1.8 * between(t, C["network"], C["network"] + .2, .18)
    elif k == "brain":
        o_ = AT["brain"]
        fungus.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .95
        creep = .30 + .70 * ease(t, S[k] + .1, C["never"] + .2)
        threads.data.bevel_factor_end = creep
        for i, o in enumerate(bits):
            on = (12, 18, 24, 29)[i % 4] / 30
            o.scale = (max(.001, ease(creep, on, on + .06)),) * 3
        beat = 1 + .5 * ease(t, C["never"], C["never"] + .25) * (.6 + .4 * math.sin(7 * t))
        calm.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .55 * beat
        ant.pose(o_, (0, 0, 0), stride=.1, look=(0, 0, 0), jaws=.35 + .05 * math.sin(3 * t), feel=(.3 * math.sin(2 * t), .3))
        back[0].default_value, back[1].default_value = (.003, .010, .030, 1), 1
        eye = o_ + Vector((2.2, -4.6, 2.6)).lerp(Vector((2.35, -1.55, 1.55)), ease(t, S[k], C["never"] + .1))
        film(eye, o_ + Vector((-.1, 0, .62)).lerp(Vector((1.02, 0, .74)), ease(t, S[k], C["never"] - .3)), 42, .35)
        lamps(o_, power=(.25, .3, .5))
    elif here == "stem":
        # Up the plant in jerks.
        o_ = AT["stem"]
        j = puppet(u, 3.0)
        z0 = -2.2 + 1.45 * j
        infect.default_value = 1.5 + .7 * math.sin(8 * t)
        up = Matrix(((0, .5, -.866), (0, -.866, -.5), (1, 0, 0))).to_4x4()          # head up, back towards the camera's side
        out_ = Vector((-.866, -.5, 0))
        ant.pose(o_ + out_ * STEM + Vector((0, 0, z0)), up, stride=j * 1.9, feet=.50, ground=lambda x, y: math.sqrt(max(0, STEM ** 2 - min(abs(y), STEM * .98) ** 2)) - STEM,
                 body=(0, .04 * math.sin(9 * j), 0), look=(twitch(t, 5, .3), -.18 + twitch(t, 6, .2), .20 * math.sin(4 * j)), jaws=.5, feel=(math.sin(7 * j), math.cos(6 * j)))
        eye = o_ + Vector((-3.4, -5.0, -3.0 + .9 * u))
        film(eye, o_ + Vector((-.72, -.2, z0 + .45)), 50, .10, o_ + Vector((-.9, -.7, z0 + .5)))
        lamps(o_ + Vector((0, 0, z0)), (-5, -2.5, 3), (3.5, 3.5, 3), (-1, -6, -2), (1.0, 1.1, 1.6))
        mid = o_ + Vector((-1, -1, z0))
    elif here == "leaf":
        # Upside down below the leaf, jaws round the middle vein.
        o_ = AT["leaf"]
        dead = ease(t, S["burst"], C["dies"] + .25) if k == "burst" else 0.0
        bite = ease(t, C["lock"] - .06, C["lock"] + .02)
        jolt = .05 * math.exp(-9 * max(0, t - C["lock"])) * math.sin(70 * t) if t > C["lock"] else 0
        infect.default_value = (1.6 + .6 * math.sin(8 * t)) * (1 - dead) + .15
        flip = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1))).to_4x4()
        sag = .10 * dead
        ant.pose(o_ + Vector((0, 0, -.18 - sag)), flip, stride=.1 + .02 * jolt, reach=.12, body=(jolt * .3, 0, -.02 + .08 * dead), tilt=(0, .10 - .16 * dead, 0),
                 look=(.02 + jolt, .60 + .22 * bite, 0), jaws=.62 - .74 * bite, feel=(.7 - 1.3 * dead + .2 * math.sin(6 * t) * (1 - dead), .6), curl=.45 * dead, front=.75)
        if k == "climb":
            v_ = ease(t, C["lock"] - .55, E[k])
            film(o_ + Vector((3.3, -4.0, -1.55)).lerp(Vector((2.7, -3.0, -1.15)), v_), o_ + Vector((.95, 0, -.55)), 40, .14, o_ + Vector((1.0, -.35, -.5)))
            lamps(o_, (3, -4, -2.5), (-1, 4, -1.0), (4, -1, -4), (1.0, .28, 2.0))
        else:
            grow = ease(t, C["grows"] - .55, C["head"] + .45)
            days = .5 + .5 * math.cos(2 * math.pi * 5 * ease(t, C["dies"] + .35, C["head"] + .1))              # days and nights race past
            ob, full, zero = MOULD
            m_ = ease(t, C["dies"] + .3, C["head"])
            move(ob, zero + (full - zero) * (.02 + .98 * m_))
            place_ = ant.root.matrix_world
            stalk.matrix_world = cap.matrix_world = place_
            stalk.data.bevel_factor_end = max(.001, grow)
            stalk.hide_render = grow < .01
            i = min(59, int(grow * .68 * 59))
            size = ease(grow, .45, 1.0)
            cap.hide_render = size < .02
            cap.matrix_world = place_ @ Matrix.Translation(Vector(STALK[i])) @ Matrix.Diagonal((max(.01, size),) * 3 + (1,))
            v_ = ease(t, S[k], E[k])
            film(o_ + Vector((3.4, -4.6, -1.6)).lerp(Vector((3.1, -6.3, -2.6)), v_), o_ + Vector((.5, 0, -.8)).lerp(Vector((.10, 0, -1.55)), v_), 44, .11)
            lamps(o_ + Vector((0, 0, -1)), (3, -4.5, .3), (-2, 4, -1.5), (3, -3, -4), (.45 + .75 * days, .34 - .15 * days, 2.0))
            key.data.color = (1, .80 + .1 * days, .55 + .2 * days)
        mid = o_ + Vector((0, -1, -1.5))
    else:
        # Down with the spores to the path where other ants walk.
        o_ = AT["floor"]
        for i, o in enumerate((ant, *others)):
            x0, y0, v0 = ((1.4, 0, .95), (-3.6, .45, 1.0), (5.2, .55, .9), (-7.5, -.10, 1.05))[i]
            x = x0 + v0 * (u - (E[k] - S[k]))
            o.pose(o_ + Vector((x, y0, .02)), (0, 0, .10 * math.sin(1.3 * t + i)), stride=x * 1.35 + .3 * i, look=(0, .12 * math.sin(5 * t + i), .2 * math.sin(2.6 * t + 2 * i)), jaws=.3, feel=(math.sin(7 * t + i), math.cos(6 * t + 2 * i)))
        for i, o in enumerate(dustlike):
            r_ = DROP[i]
            q_ = (r_[0] + .30 * u) % 1
            o.hide_render = False
            o.location = o_ + Vector((-3.5 + 8 * r_[1] + .3 * math.sin(2 * t + 9 * r_[3]), -2.6 + 5 * r_[2] + .25 * math.cos(2.3 * t + 9 * r_[4]), 7.5 * (1 - q_)))
            o.rotation_euler, o.scale = (6 * r_[3] + 2 * t, 5 * r_[4], 3 * t), (.75 + .6 * r_[3],) * 3
        hit = C["walk"] + .15                             # one of them lands on the nearest ant
        n_ = max(0.0, hit - t)
        on_back = o_ + Vector((1.4 + .95 * (u - (E[k] - S[k])) + .30, -.10, .98))
        dustlike[0].location, dustlike[0].scale = on_back + Vector((.35 * n_, -.3 * n_, 1.9 * n_)), (2.0,) * 3
        g_ = ease(t, S[k], hit)
        film(o_ + Vector((1.8, -7.4, 6.6)).lerp(Vector((4.3, -5.2, 2.4)), g_), o_ + Vector((.2, .3, 2.4)).lerp(Vector((1.25, 0, .72)), g_), 54, .13, on_back)
        lamps(o_ + Vector((1, 0, .5)), (-3, -4, 5.5), (2, 5.5, 3.5), (5, -4, 1), (1.25, 1.5, 2))
        mid = o_ + Vector((1, -1, 2))
    if k != "burst":
        key.data.color = (1, .86, .66)
    for i, o in enumerate(motes):
        o.location = mid + Vector(MOTE[i]) + Vector((.25 * math.sin(.7 * t + i), .2 * math.cos(.5 * t + 2 * i), .3 * math.sin(.4 * t + 3 * i)))


render_all(pose, transparent=False, exposure=.25)
