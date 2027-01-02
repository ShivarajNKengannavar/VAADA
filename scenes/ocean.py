"""A dive to the deepest place on Earth. Realistic, and every number in it is real.

Every shot has its own set around the origin; the camera mostly looks along +Y and +Z is up. One unit is one metre,
only in the cutaway with Mount Everest it is one kilometre.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
rng = np.random.default_rng(4)
SETS = {k: [] for k in SHOTS}


def only(shots, *obs):
    for k in shots.split():
        SETS[k] += obs
    return obs[0]


# ---------- water: everything fades into it ----------
fogs = []


def wet(m):
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    old = out.inputs[0].links[0].from_socket
    view, over, exp, inv = t.nodes.new("ShaderNodeCameraData"), *(t.nodes.new("ShaderNodeMath") for _ in range(3))
    sea, both = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeMixShader")
    over.operation, exp.operation, inv.operation = "MULTIPLY", "EXPONENT", "MULTIPLY_ADD"
    inv.inputs[1].default_value, inv.inputs[2].default_value = -1, 1
    for p_, q_ in ((view.outputs["View Distance"], over.inputs[0]), (over.outputs[0], exp.inputs[0]), (exp.outputs[0], inv.inputs[0]), (inv.outputs[0], both.inputs[0]),
                   (old, both.inputs[1]), (sea.outputs[0], both.inputs[2]), (both.outputs[0], out.inputs[0])):
        t.links.new(p_, q_)
    fogs.append((over.inputs[1], sea.inputs[0]))
    return m


def additive(name, colour, strength=1.0, soft=False):
    """Light without a body: it only adds brightness. The mesh's own tint says how much, where."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    t = m.node_tree
    t.nodes.clear()
    at, em, tr, add, out = (t.nodes.new(k) for k in ("ShaderNodeAttribute", "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeAddShader", "ShaderNodeOutputMaterial"))
    at.attribute_name = "tint"
    mul = t.nodes.new("ShaderNodeVectorMath")
    mul.operation, mul.inputs[1].default_value = "MULTIPLY", colour
    t.links.new(at.outputs["Color"], mul.inputs[0])
    t.links.new(mul.outputs[0], em.inputs[0])
    t.links.new(em.outputs[0], add.inputs[0])
    t.links.new(tr.outputs[0], add.inputs[1])
    t.links.new(add.outputs[0], out.inputs[0])
    em.inputs[1].default_value = strength
    if soft:                                                # a cone of light has no edge
        face, inv, sq, amount = t.nodes.new("ShaderNodeLayerWeight"), *(t.nodes.new("ShaderNodeMath") for _ in range(3))
        inv.operation, sq.operation, amount.operation = "SUBTRACT", "POWER", "MULTIPLY"
        inv.inputs[0].default_value, sq.inputs[1].default_value, amount.inputs[1].default_value = 1, 2.4, strength
        t.links.new(face.outputs["Facing"], inv.inputs[1])
        t.links.new(inv.outputs[0], sq.inputs[0])
        t.links.new(sq.outputs[0], amount.inputs[0])
        t.links.new(amount.outputs[0], em.inputs[1])
        return m, amount.inputs[1]
    return m, em.inputs[1]


# ---------- shapes ----------
class Build:
    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def add(self, v, f, c):
        v = np.asarray(v, float)
        self.v.append(v)
        self.f += [tuple(self.n + i for i in q) for q in f]
        self.c.append(np.broadcast_to(np.asarray(c, float), (len(v), 3)))
        self.n += len(v)
        return self

    def sweep(self, points, radii, colour, n=14, flat=(1, 1)):
        """A tube through the points; flat makes it oval."""
        p_ = np.asarray(points, float)
        r_ = np.broadcast_to(radii, len(p_))
        d = np.gradient(p_, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        up = np.array((0, 0, 1.0)) if abs(d[:, 2]).mean() < .8 else np.array((0, 1.0, 0))
        a_ = np.cross(d, up)
        a_ /= np.linalg.norm(a_, axis=1, keepdims=True) + 1e-9
        b_ = np.cross(a_, d)
        q = np.linspace(0, 2 * np.pi, n, endpoint=False)
        v = (p_[:, None] + r_[:, None, None] * (flat[0] * np.cos(q)[None, :, None] * a_[:, None] + flat[1] * np.sin(q)[None, :, None] * b_[:, None])).reshape(-1, 3)
        m = len(p_)
        f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n)]
        f += [tuple(range(n))[::-1], tuple(range((m - 1) * n, m * n))]
        c = np.repeat(np.asarray(colour, float), n, 0) if np.ndim(colour) == 2 else colour
        return self.add(v, f, c)

    def blob(self, at, size, colour, n=18, m=12):
        th, ph = np.linspace(0, np.pi, m), np.linspace(0, 2 * np.pi, n, endpoint=False)
        v = np.stack([np.outer(np.sin(th), np.cos(ph)), np.outer(np.sin(th), np.sin(ph)), np.outer(np.cos(th), np.ones(n))], -1).reshape(-1, 3) * size + at
        return self.add(v, [(i * n + k, (i + 1) * n + k, (i + 1) * n + (k + 1) % n, i * n + (k + 1) % n) for i in range(m - 1) for k in range(n)], colour)

    def box(self, at, size, colour):
        v = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * size + at
        return self.add(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], colour)

    def done(self, name, mat, smooth=True):
        ob = mesh(name, np.concatenate(self.v), self.f, mat, smooth=smooth, tint=np.concatenate(self.c))
        if smooth:
            ob.data.set_sharp_from_angle(angle=math.radians(50))
        return ob


def empty(name):
    return link(bpy.data.objects.new(name, None))


def glow_disc(name, mat, n=40):
    """A soft round shine; it always turns to the camera."""
    rings, q = np.linspace(0, 1, 12), np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = np.stack([np.outer(rings, np.cos(q)), np.outer(rings, np.sin(q)), np.zeros((12, n))], -1).reshape(-1, 3)
    c = np.repeat((np.exp(-(rings * 2.6) ** 2) * (1 - rings) + .35 * np.exp(-(rings * 9) ** 2))[:, None], n, 1).reshape(-1, 1) * np.ones(3)
    return mesh(name, v, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(11) for k in range(n)], mat, tint=c)


paint_m = wet(material("paint", (1, 1, 1), .32, 0, tint=True, coat=.6))
skin_m = wet(material("skin", (1, 1, 1), .30, 0, tint=True, bump=.35, scale=5, coat=.35))
pale_m = wet(material("pale", (1, 1, 1), .28, 0, tint=True, coat=.5))
snow_m = wet(material("snow", (1, 1, 1), .5, 0, tint=True, strength=.05))
glass_m = wet(material("glass", (.02, .04, .06), .04, .6, coat=1))
rock_m = wet(material("rock", (1, 1, 1), .92, 0, tint=True, bump=.5, scale=.35))
silt_m = wet(material("silt", (1, 1, 1), .95, 0, tint=True, bump=.25, scale=5))
lamp_m = glowing("lamp", (1, .95, .82), 14)
beam_m, beam_on = additive("beam", (.75, .90, 1.0), .5, soft=True)
ray_m, ray_on = additive("rays", (.45, .85, 1.0), .5)
shine_m, shine_on = additive("shine", (.85, .95, 1.0), 1.2)
live_m, live_on = additive("live", (.10, .75, 1.0), 2.2)

# ---------- the submarine ----------
sub = empty("sub")
YEL, DARKC, STEEL = (.95, .46, .02), (.03, .035, .045), (.45, .48, .52)
b = Build()
b.sweep([(0, y, .95) for y in np.linspace(-1.25, 1.55, 15)], .62 * np.sqrt(np.clip(1 - np.linspace(-1, 1, 15) ** 4 * .92, .02, 1)), YEL, 28, (1.35, .62))
b.sweep([(0, y, -.15) for y in np.linspace(.1, 1.7, 9)], [.55, .72, .74, .70, .62, .52, .42, .32, .20], YEL, 24)
for s in (-1, 1):
    b.sweep([(s * .78, y, -1.02) for y in np.linspace(-1.1, 1.3, 9)], .085, DARKC)
    for y in (-.6, .9):
        b.sweep([(s * .78, y, -1.0), (s * .66, y, -.45)], .055, DARKC)
    b.sweep([(s * 1.02, y, .45) for y in np.linspace(.75, 1.45, 6)], [.20, .25, .25, .25, .24, .20], DARKC, 20)
    b.sweep([(s * .60, .95, .45), (s * .95, .95, .45)], .07, STEEL)
    b.sweep([(s * .55, -.85, .62), (s * .74, -1.20, .66)], .05, STEEL)
    b.sweep([(s * .74, y, .66) for y in (-1.10, -1.20, -1.36)], [.10, .16, .18], STEEL, 18)
    b.sweep([(s * .42, -.70, -.85), (s * .52, -1.25, -.95), (s * .34, -1.62, -.72)], [.06, .05, .035], STEEL)
b.box((0, 1.55, 1.05), (.07, .62, .62), YEL).box((0, .2, 1.40), (.30, .5, .22), DARKC)
for a_ in np.linspace(0, 2 * np.pi, 21)[:-1]:
    b.blob((.80 * math.cos(a_), -.06, -.15 + .80 * math.sin(a_)), .035, STEEL, 8, 6)
b.sweep([(.80 * math.cos(a_), -.02, -.15 + .80 * math.sin(a_)) for a_ in np.linspace(0, 2 * np.pi, 41)], .055, DARKC, 10)
SUB = [b.done("hull", paint_m)]
cabin = ball("cabin", glass_m, .80, 5)
cabin.location = (0, -.08, -.15)
inside = ball("inside", glowing("inside", (1, .55, .22), .9), .20, 3)
inside.location = (0, -.62, -.28)
pilot = Build().blob((0, -.30, .02), (.13, .13, .16), (.05, .03, .03)).blob((0, -.26, -.34), (.24, .16, .26), (.05, .03, .03)).done("pilot", paint_m)
lamps = Build()
for s in (-1, 1):
    lamps.blob((s * .74, -1.37, .66), (.15, .05, .15), (1, 1, 1))
lamps = lamps.done("lamps", lamp_m)
SUB += [cabin, pilot, lamps, inside]
inside.hide_render = True
beams = []
for s in (-1, 1):
    k, n = np.linspace(0, 1, 26), 32
    q = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = np.stack([s * .74 + np.outer(.14 + 3.3 * k, np.cos(q)), np.repeat(-1.42 - 12 * k, n).reshape(26, n), .66 + np.outer(.14 + 3.3 * k, np.sin(q)) - np.repeat(2.2 * k, n).reshape(26, n)], -1).reshape(-1, 3)
    c = np.repeat(.34 * (1 - k) ** 2.2 * np.exp(-2.0 * k), n)[:, None] * np.ones(3)
    beams.append(mesh("beam", v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(25) for j in range(n)], beam_m, tint=c))
SUB += beams
flares = [glow_disc("flare", shine_m) for _ in (-1, 1)]
SUB += flares
for o in SUB:
    o.parent = sub
spot = light("SPOT", (0, -1.5, .66), (0, -12, -1.6), (1, .95, .85), 0, .12)
spot.data.spot_size, spot.data.spot_blend = math.radians(50), .7
spot.parent = sub

# ---------- the surface seen from below ----------
n = 150
g = np.linspace(-1, 1, n)
g = np.sign(g) * np.abs(g) ** 1.7 * 90
WX, WY = np.meshgrid(g, g, indexing="ij")
top_m = bpy.data.materials.new("top")
top_m.use_nodes = True
t_ = top_m.node_tree
t_.nodes.clear()
at_, em_, out_ = (t_.nodes.new(k) for k in ("ShaderNodeAttribute", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
at_.attribute_name = "tint"
t_.links.new(at_.outputs["Color"], em_.inputs[0])
t_.links.new(em_.outputs[0], out_.inputs[0])
wet(top_m)
top = only("surface", mesh("top", np.stack([WX, WY, 0 * WX], -1).reshape(-1, 3), grid_faces(n, n), top_m, tint=np.ones((n * n, 3))))
rays = []
for i in range(16):                                         # sunlight coming down
    a_, r_ = rng.uniform(0, 6.28), rng.uniform(1, 11)
    x, y, w_ = r_ * math.cos(a_), 9 + r_ * math.sin(a_), rng.uniform(.3, 1.1)
    k = np.linspace(0, 1, 14)
    v = np.concatenate([np.column_stack([x + s * w_ * (1 + 1.6 * k) + 5 * k, np.full(14, y), -26 * k]) for s in np.linspace(-1, 1, 9)])
    c = np.concatenate([(1 - k) ** 1.3 * math.cos(s * math.pi / 2) ** 2 for s in np.linspace(-1, 1, 9)])[:, None] * np.ones(3)
    rays.append(only("surface twilight", mesh("ray", v, [(j * 14 + i_, (j + 1) * 14 + i_, (j + 1) * 14 + i_ + 1, j * 14 + i_ + 1) for j in range(8) for i_ in range(13)], ray_m, tint=c)))

# ---------- snow: bits that always sink in the deep sea ----------
flakes = []
for layer_, (count, size) in enumerate(((420, .008), (160, .013))):
    c_ = rng.uniform((-5, -7, -6), (5, 9, 6), (count, 3))
    oct_ = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]) * size
    v = (c_[:, None] + oct_[None] * rng.uniform(.5, 1.5, (count, 1, 1))).reshape(-1, 3)
    faces = [tuple(6 * i + j for j in q_) for i in range(count) for q_ in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))]
    for half in (0, 1):
        o = mesh("snow", v, faces, snow_m, tint=np.full((len(v), 3), .55))
        flakes.append((o, layer_, half))
SNOW_ON = snow_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]

# ---------- twilight: a school of fish and two jellyfish ----------
b = Build()
x = np.linspace(-.34, .34, 15)
b.sweep([(u_, 0, 0) for u_ in x], .085 * np.sin(np.pi * np.clip((x + .36) / .74, .02, 1)) ** .7 + .004, [(.20, .26, .32)] * 15, 12, (.42, 1))
b.add([(.30, 0, 0), (.46, 0, .11), (.42, 0, 0), (.46, 0, -.11)], [(0, 1, 2), (0, 2, 3)], (.20, .26, .32)).blob((-.25, 0, .015), (.018, .042, .018), (.9, .9, .85), 8, 6)
fish0 = b.done("fish", paint_m)
school = [fish0] + [copy_of(fish0) for _ in range(54)]
seat = rng.normal(0, 1, (55, 3)) * (1.7, 1.3, .75)
only("twilight", *school)
jel_m, jel_on = additive("jelly", (.45, .60, 1.0), .9)


def jelly_shape(t, phase):
    """The bell opens and closes; the arms trail behind."""
    beat = .5 + .5 * math.sin(2.6 * t + phase)
    n_, th, q = 40, np.linspace(0, 1.72, 18), np.linspace(0, 2 * np.pi, 40, endpoint=False)
    r_ = np.sin(th)[:, None] * (.50 + .09 * beat) * (1 + .06 * np.cos(8 * q)[None] * (th[:, None] > 1.2))
    z = np.cos(th)[:, None] * (.44 - .07 * beat) * np.ones(n_)
    parts = [np.stack([r_ * np.cos(q), r_ * np.sin(q), z], -1).reshape(-1, 3)]
    k = np.linspace(0, 1, 16)
    for i in range(14):
        a_ = i * 2.39996
        rad = .40 if i % 2 else .16
        sway = .10 * k * np.sin(3 * t + 5 * k + i)
        px, py, pz = rad * math.cos(a_) * (1 - .25 * k) + sway, rad * math.sin(a_) * (1 - .25 * k) + .6 * sway, -.05 - (1.7 if i % 2 else 1.15) * k
        w_ = (.012 if i % 2 else .045) * (1 - .8 * k)
        parts.append(np.concatenate([np.column_stack([px - w_, py, pz]), np.column_stack([px + w_, py, pz])]))
    return np.concatenate(parts)


jf = [(i * 40 + k, i * 40 + (k + 1) % 40, (i + 1) * 40 + (k + 1) % 40, (i + 1) * 40 + k) for i in range(17) for k in range(40)]
jf += [(720 + 32 * m_ + i, 720 + 32 * m_ + i + 1, 720 + 32 * m_ + 16 + i + 1, 720 + 32 * m_ + 16 + i) for m_ in range(14) for i in range(15)]
jc = np.concatenate([np.repeat(.16 + .75 * (np.linspace(0, 1, 18) ** 3), 40), np.tile(np.tile(.75 * (1 - np.linspace(0, 1, 16)) ** .8, 2), 14)])[:, None] * np.ones(3)
jellies = [only("twilight dark", mesh("jelly", jelly_shape(0, i), jf, jel_m, tint=jc)) for i in range(2)]

# ---------- the anglerfish ----------
angler = empty("angler")
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1)
body = bpy.context.object
v = np.array([q_.co for q_ in body.data.vertices])
nx, ny, nz = v.T
mid = -.16 + .30 * nx ** 2                                     # the grin: a curve that rises to the sides
open_ = .36 * np.sqrt(np.clip(1 - (nx / .86) ** 2, 0, 1))
lips = np.clip((open_ - np.abs(nz - mid)) / .07, 0, 1) * (ny < 0)
lips = lips * lips * (3 - 2 * lips)
rough_ = fbm(nx * 3 + 5 * ny, nz * 3 - 2 * ny, 5, 3)
p3 = v * (1.0, 1.28, .98) * (1 + .055 * rough_ + .03 * fbm(nx * 11 + 7 * ny, nz * 11, 3, 8))[:, None]
p3[:, 2] += .10 * np.exp(-((nz - .55) / .3) ** 2) * (ny < .2)          # brow
p3[:, 1] -= .16 * np.exp(-((nz - mid + open_) / .16) ** 2) * (ny < -.1)     # the lower jaw sticks out
p3[:, 1] += 1.55 * lips
p3[:, 0] *= 1 - .25 * lips
tail = np.clip((p3[:, 1] - .35) / .9, 0, 1)
p3[:, (0, 2)] *= (1 - .45 * tail)[:, None]
move(body, p3)
skin_c = np.array((.060, .040, .032)) * (1 + .9 * rough_)[:, None]
set_tint(body, np.clip(skin_c * (1 - lips[:, None]) + np.array((.035, .004, .004)) * lips[:, None], .003, 1))
body.data.materials.append(skin_m)
body.data.polygons.foreach_set("use_smooth", [True] * len(body.data.polygons))
b = Build()
for up_ in (-1, 1):
    for i, u_ in enumerate(np.linspace(-.72, .72, 15)):
        half = .36 * math.sqrt(max(0, 1 - (u_ / .86) ** 2))
        z_ = -.16 + .30 * u_ * u_ + up_ * half
        y_ = -1.28 * math.sqrt(max(.02, 1 - u_ * u_ - z_ * z_)) * .985 - (.13 if up_ < 0 else 0)
        long = (.13 + .20 * rng.random() + (.10 if i % 3 == 1 else 0)) * (1 - .45 * abs(u_))
        k = np.linspace(0, 1, 6)
        pts = np.column_stack([u_ + .05 * u_ * k, y_ + .03 + .11 * k ** 2 * (1 if up_ > 0 else 1.4), z_ * .98 - up_ * long * k])
        b.sweep(pts, .030 * (1 - k) + .002, (.62, .60, .50), 8)
TEETH = b.done("teeth", pale_m)
b = Build()
for s in (-1, 1):
    b.blob((s * .50, -.93, .46), .078, (.30, .36, .33), 20, 14).blob((s * .508, -.992, .462), (.016, .020, .016), (.005, .005, .006), 14, 10)
    k = np.linspace(0, 1, 9)
    for j in range(7):                                          # side fins
        b.sweep(np.column_stack([s * (.85 + .45 * k), .25 + .12 * j + .10 * k, -.1 - .18 * k + .07 * (j - 3) * k]), .018 * (1 - .8 * k), (.05, .034, .028), 6)
EYES = b.done("eyes", pale_m)
k = np.linspace(0, 1, 24)
STEM = np.column_stack([.10 * np.sin(2.6 * k), -.55 - 1.35 * k ** 1.3, .88 + .62 * np.sin(2.5 * k)])
stem = Build().sweep(STEM, .035 * (1 - .6 * k) + .006, (.07, .045, .035), 10).done("stem", skin_m)
bulb = ball("bulb", glowing("bulb", (.25, .9, 1), 9), .075, 4)
bulb.location, bulb.visible_shadow = STEM[-1], False
bulb_em = bulb.data.materials[0].node_tree.nodes["Emission"].inputs[1]
bulb_shine = glow_disc("bulbshine", live_m)
ANG = [body, TEETH, EYES, stem, bulb, bulb_shine]
for o in ANG:
    o.parent = angler
bulb_shine.location = STEM[-1]
only("dark", *ANG)
lure = light("POINT", (0, 0, 0), (0, 0, -1), (.35, .85, 1), 0, .07)
lure.parent, lure.location = angler, STEM[-1] + np.array((0, -.06, -.02))
sparks = [only("dark", glow_disc("spark", live_m)) for _ in range(16)]
SPARK = rng.uniform((-2.6, 1, -3.4), (2.6, 9, 3.6), (16, 3))

# ---------- the cutaway with Mount Everest: one unit is one kilometre ----------
DEEP, EVER = 10.935, 8.849


def step(x, lo, hi):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


gx, gy = np.linspace(-16, 16, 300), np.linspace(-26, 24, 380)
X, Y = np.meshgrid(gx, gy, indexing="ij")
half = np.abs(X + .5 * np.sin(Y * .35)) + .5 * fbm(X * .3, Y * .3, 5, 2)
wall = np.clip((half - 4.7) / 5.2, 0, 1)
Z = -DEEP + 7.2 * wall ** .75 + (1.3 * (fbm(X * .45, Y * .45, 7, 12, ridged=True) - .6)) * np.minimum(1, .12 + 2 * wall) * step(wall, 0, .3)
Z = np.maximum(Z, -DEEP)
trench = only("everest", mesh("trench", np.stack([X, Y, Z], -1).reshape(-1, 3), grid_faces(300, 380), rock_m, tint=(np.array((.16, .15, .15)) * (.8 + .35 * fbm(X, Y, 5, 30))[..., None]).reshape(-1, 3)))
g2 = np.linspace(-5.6, 5.6, 260)
X, Y = np.meshgrid(g2, g2, indexing="ij")
r_, th = np.hypot(X, Y) + 1e-6, np.arctan2(Y, X)
ridge = np.max([np.maximum(0, np.cos(th - q + .16 * fbm(X * .5, Y * .5, 3, 21))) ** 7 for q in (-2.45, -.75, 1.45)], 0)
M = 8.9 * np.exp(-r_ / (2.1 + 2.3 * ridge)) * (1 - .06 * np.exp(-r_ / .3))
M = M + (fbm(X * .6 + 3, Y * .6, 8, 5, ridged=True) - .55) * np.minimum(M * .36, 1.1) * step(r_, 0, 1.2)
M = np.maximum(M - .9, 0) * step(5.6 - r_, 0, 2.4)
M *= EVER / M.max()
M -= .8 * step(r_, 3.9, 5.4)                                    # its foot sinks into the floor
snow_ = step(M + .9 * fbm(X * 1.7, Y * 1.7, 5, 33), 4.2, 5.8)[..., None]
peak = only("everest", mesh("peak", np.stack([X, Y, M], -1).reshape(-1, 3), grid_faces(260, 260), rock_m, tint=(np.array((.20, .18, .17)) * (1 - snow_) + np.array((.86, .90, .98)) * snow_).reshape(-1, 3)))
line_m = glowing("sealine", (.55, .88, 1), 2.4)
sea = only("everest", mesh("sealine", [(-20, -3.6, -.05), (20, -3.6, -.05), (20, -3.6, .05), (-20, -3.6, .05)], [(0, 1, 2, 3)], line_m, smooth=False))
sheet_m, sheet_on = additive("sheet", (.16, .50, .80), .18)
sheet = only("everest", mesh("sheet", [(-20, -3.6, 0), (20, -3.6, 0), (20, 22, 0), (-20, 22, 0)], [(0, 1, 2, 3)], sheet_m, tint=np.ones((4, 3))))
sky = only("everest", mesh("sky", [(-40, -3.55, 0), (40, -3.55, 0), (40, -3.55, 40), (-40, -3.55, 40)], [(0, 1, 2, 3)], glowing("sky", (.20, .46, .72), 1), smooth=False))
sky.visible_shadow = sheet.visible_shadow = sea.visible_shadow = False
gap = only("everest", Build().sweep([(0, -2.2, -.10), (0, -2.2, -1.98)], .045, (1, 1, 1), 8).sweep([(-.35, -2.2, -.10), (.35, -2.2, -.10)], .045, (1, 1, 1), 8).sweep([(-.35, -2.2, -1.98), (.35, -2.2, -1.98)], .045, (1, 1, 1), 8).done("gap", glowing("gapline", (1, .80, .12), 2.4)))

# ---------- the snailfish ----------
FX = np.linspace(0, 1, 40) ** 1.25
FR = .30 * np.interp(FX, np.linspace(0, 1, 11), (1.0, .97, 1.0, .90, .74, .56, .40, .27, .17, .09, .03)) * np.sqrt(np.clip(1 - (1 - np.minimum(FX / .11, 1)) ** 2, .004, 1))
snail_c = np.array((.90, .60, .60))[None] * (1 - .25 * FX[:, None] + .07 * np.sin(95 * FX[:, None]) * (FX[:, None] > .25)) + np.array((.10, .12, .16))[None] * FX[:, None] ** 2


def snail_shape(t):
    wave = .17 * FX ** 1.7 * np.sin(5.2 * t - 6.5 * FX)
    return np.column_stack([-1.0 + 2.5 * FX, wave, -.10 * FX + .03 * np.sin(2 * t) * FX]), wave


def snail_mesh(t):
    pts, wave = snail_shape(t)
    b_ = Build().sweep(pts, FR, snail_c, 28, (.80, 1.0))
    for up_ in (-1, 1):                                          # thin fins above and below the tail
        k_ = slice(12, 40)
        root = pts[k_] + np.column_stack([0 * FX[k_], 0 * FX[k_], up_ * FR[k_] * .9])
        edge = root + np.column_stack([.05 + 0 * FX[k_], .05 * np.sin(7 * t - 9 * FX[k_]), up_ * .16 * np.sin(np.pi * np.linspace(.0, .97, 28)) ** .8])
        b_.add(np.concatenate([root, edge]), [(i, i + 1, 29 + i, 28 + i) for i in range(27)], (.74, .56, .58))
    for s_ in (-1, 1):                                           # wide, feathery side fins
        q_, r0 = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 1, 8))
        r1 = r0 * np.sin(np.pi * (.12 + .80 * q_)) ** .55 * (1 + .04 * np.cos(14 * q_) * r0)
        fan = np.stack([-.60 + .22 * q_ + .46 * r1 * np.cos(1.9 - 1.7 * q_), s_ * (.19 + .34 * r1), -.10 - .34 * r1 * np.sin(1.9 - 1.5 * q_) + .07 * r1 * np.sin(4 * t + 4 * q_)], -1).reshape(-1, 3)
        b_.add(fan, grid_faces(8, 26), (.90, .68, .68))
        b_.blob((-.86, s_ * .165, .075), (.032, .022, .032), (.01, .01, .012), 12, 8)
    b_.sweep([(-.962 + 2.6 * y_ * y_, y_, -.085) for y_ in np.linspace(-.10, .10, 9)], .008, (.42, .20, .20), 6)
    return b_


snail = only("fish", snail_mesh(0).done("snailfish", pale_m))

# ---------- the bottom ----------
g3 = np.linspace(-1, 1, 320)
g3 = np.sign(g3) * np.abs(g3) ** 1.6 * 40
X, Y = np.meshgrid(g3, g3, indexing="ij")


def bed(x_, y_):
    return .30 * fbm(np.asarray(x_) * .16, np.asarray(y_) * .16, 5, 41) + .035 * fbm(np.asarray(x_) * 1.6, np.asarray(y_) * 1.6, 4, 42)


Z = bed(X, Y)
floor_ = only("bottom end", mesh("bed", np.stack([X, Y, Z], -1).reshape(-1, 3), grid_faces(320, 320), silt_m, tint=(np.array((.42, .34, .24)) * (.85 + .25 * fbm(X * .7, Y * .7, 5, 44))[..., None]).reshape(-1, 3)))
for i in range(26):                                             # a few stones
    x_, y_ = rng.uniform(-9, 9), rng.uniform(-4, 14)
    if math.hypot(x_, y_) < 1.5:
        continue
    o = only("bottom", ball("stone", silt_m, 1, 3, .25, i))
    set_tint(o, np.tile((.20, .17, .14), (len(o.data.vertices), 1)))
    s_ = .05 + .22 * rng.random() ** 3
    o.location, o.scale = (x_, y_, float(bed(x_, y_)) + .2 * s_), (s_, s_, .6 * s_)
puff_m, puff_on = additive("puff", (.62, .54, .42), .16)
puffs = [only("bottom end", glow_disc("puff", puff_m)) for _ in range(26)]
PUFF = rng.uniform(0, 1, (26, 4))

# ---------- amphipods ----------
b = Build()
k = np.linspace(0, 1, 12)
arch = np.column_stack([-.5 + k, 0 * k, .16 * np.sin(np.pi * k) + .02])
for i in range(11):                                             # overlapping shell plates
    b.blob(arch[i], (.085, .085 * (1 - .45 * abs(i / 10 - .35)), .135 * (1 - .75 * max(0, i / 10 - .3))), np.array((.90, .74, .62)) * (1 - .10 * (i % 2)), 16, 10)
for s in (-1, 1):
    b.blob((-.535, s * .050, .065), (.022, .020, .030), (.05, .01, .01), 10, 8)
    u_ = np.linspace(0, 1, 9)
    for long, lift in ((.55, .16), (.34, .02)):
        b.sweep(np.column_stack([-.55 - long * u_, s * (.03 + .20 * u_ ** 1.5), .07 + lift * np.sin(2.2 * u_)]), .011 * (1 - .8 * u_) + .001, (.85, .60, .48), 6)
    for j in range(7):
        x0 = -.38 + .10 * j
        lean = -.08 if j < 4 else .13
        b.sweep([(x0, s * .05, .03), (x0 + .4 * lean, s * .16, .01 + .02 * (j > 3)), (x0 + lean, s * .20, -.13), (x0 + 1.3 * lean, s * .19, -.19)], [.020, .016, .010, .003], (.84, .62, .50), 6)
    b.sweep([(.48, s * .03, .03), (.62, s * .05, -.01), (.74, s * .05, .02)], [.016, .010, .002], (.84, .62, .50), 6)
amphi = b.done("amphipod", pale_m)
crowd = [amphi] + [copy_of(amphi) for _ in range(23)]
only("end", *crowd)
SEAT = [(.24, -.50, 0.0, .62, .95), (-.75, .35, .06, .6, .8), (.85, .45, .1, 2.5, .85), (-.35, 1.2, .16, 4.2, .75), (.45, 1.5, .2, 5.5, .7), (-1.25, 1.0, .25, 1.4, .7), (1.35, 1.4, .3, 3.0, .75)]
SEAT += [(float(rng.uniform(-2.4, 2.4)), float(rng.uniform(1.6, 5.5)), float(rng.uniform(.3, 1.3)), float(rng.uniform(0, 6.28)), float(rng.uniform(.55, .9))) for _ in range(17)]

# ---------- words that hang in front of the camera ----------
labels = {}


def label(key, text, colour=(1, 1, 1)):
    cu = bpy.data.curves.new(key, "FONT")
    cu.body, cu.font, cu.align_x, cu.align_y = text, FONT, "CENTER", "CENTER"
    cu.materials.append(glowing(key, colour, 1.0))
    ob = link(bpy.data.objects.new(key, cu))
    ob.parent = cam
    labels[key] = ob
    return ob


label("depth", "0 m")
label("depthword", "DEPTH")
label("sea", "SEA LEVEL", (.01, .06, .16))
label("peakname", "MOUNT EVEREST\n8,849 m")
label("two", "2 KM", (1, .80, .12))
label("force", "1,000 TIMES", (1, .80, .12))


def put(key, x, y, size, on=1.0):
    """x and y: -1 to 1 across the height of the picture."""
    ob, h_ = labels[key], math.tan(cam.data.angle / 2)
    ob.hide_render = on < .02
    ob.location, ob.scale = (x * h_ * .2, y * h_ * .2, -.2), (size * h_ * .2 * (.75 + .25 * on),) * 3


def pin(key, at, size, on=1.0, dx=0.0, dy=0.0):
    """Like put, but beside a place in the scene."""
    q = cam.matrix_world.inverted() @ Vector(at)
    h_ = math.tan(cam.data.angle / 2)
    put(key, q.x / -q.z / h_ + dx, q.y / -q.z / h_ + dy, size, on)


def labels_y(at):
    q = cam.matrix_world.inverted() @ Vector(at)
    return q.y / -q.z / math.tan(cam.data.angle / 2)


# ---------- light ----------
sun = light("SUN", (2, -3, 10), (0, 2, 0), (.70, .92, 1), 0, .2)
fill = light("AREA", (-4, -6, 3), (0, 0, 0), (.35, .60, 1), 0, 5, shadow=False)
back = light("AREA", (4, 6, 4), (0, 0, 0), (.30, .65, 1), 0, 4, shadow=False)
sc.world = bpy.data.worlds.new("sea")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"].inputs
cam.data.clip_start, cam.data.clip_end = .03, 300
a.samples = min(a.samples, 10)
ALL = {o for v_ in SETS.values() for o in v_}


def water(colour, reach):
    """What the sea looks like here, and how far you can see."""
    bg[0].default_value, bg[1].default_value = (*colour, 1), 1
    for per, c_ in fogs:
        per.default_value, c_.default_value = -1 / reach, (*colour, 1)


def drift(t, speed, bright, at=(0, 0, 0), on=True):
    SNOW_ON.default_value = bright
    for o, layer_, half in flakes:
        o.hide_render = not on
        z = (t * speed * (1 if layer_ else .8)) % 12
        o.location = (at[0] + .12 * math.sin(.6 * t + layer_), at[1], at[2] + z - 12 * half)


def face_cam(o, size):
    """Turn a shine towards the camera."""
    m = cam.matrix_world.to_quaternion()
    if o.parent:
        m = o.parent.matrix_world.to_quaternion().inverted() @ m
    o.rotation_mode, o.rotation_quaternion, o.scale = "QUATERNION", m, (size,) * 3


def depth_now(t):
    """What the meter shows."""
    pts = [(0, 0), (S["twilight"], 60), (C["dim"], 200), (S["dark"] + .1, 420), (S["dark"] + 1.1, 1000), (S["everest"], 1480), (S["fish"], 8300), (C["fish"] - .2, 8336), (E["fish"] - .02, 8336), (S["bottom"], 10100), (C["press"] - 1.1, 10935), (END, 10935)]
    return float(np.interp(t, *zip(*pts)))


def sub_at(at, yaw=0.0, pitch=0.0, roll=0.0, lamp=1.0, size=1.0):
    sub.location, sub.rotation_euler, sub.scale = at, (pitch, roll, yaw), (size,) * 3
    for o in SUB:
        o.hide_render = False
    spot.data.energy = 2600 * lamp
    beam_on.default_value, shine_on.default_value = .9 * lamp, .9 * lamp


def pose(t):
    k = shot_at(t)
    u, x = t - S[k], (t - S[k]) / (E[k] - S[k])
    for o in ALL:
        o.hide_render = o not in SETS[k]
    for o in SUB:
        o.hide_render = True
    for key in labels:
        labels[key].hide_render = True
    sun.data.energy = fill.data.energy = back.data.energy = spot.data.energy = lure.data.energy = 0
    ray_on.default_value = 0
    roll = .5 * math.sin(.9 * t)

    if k == "surface":
        z_ = .33 * np.sin(WX * .55 + 1.3 * t) * np.cos(WY * .42 - t) + .16 * np.sin(WX * 1.3 - WY * .9 + 2.1 * t) + .07 * np.sin(WX * 2.9 + WY * 2.3 - 3 * t)
        move(top, np.stack([WX, WY, z_], -1).reshape(-1, 3))
        gz = np.hypot(*np.gradient(z_, g, g))
        sun_ = np.exp(-((WX - 1.5) ** 2 + (WY - 7) ** 2) / 30)
        lit = (.16 + 1.5 * np.clip(gz - .12, 0, 1) ** 1.3 + 2.4 * sun_ * (.5 + 1.4 * np.clip(gz, 0, .8)))[..., None]
        set_tint(top, lit * np.array((.42, .85, 1.0)))
        water((.006, .155, .30), 24)
        ray_on.default_value = .34 + .05 * math.sin(3 * t)
        sun.data.energy, fill.data.energy = 3.2, 260
        down = ease(t, 0, E[k]) * .55 + .45 * (t / E[k]) ** 2
        sub_at((.15 + .1 * math.sin(t), 7.2 - 1.2 * down, -1.6 - 7.2 * down), .30 - .2 * down, .04 * math.sin(1.3 * t), .05 * math.sin(t), .45)
        drift(t, .9, .10, (0, 2, -6))
        aim((-.5, -1.6, -8.2), (.1, 7, -3.3 - 4.0 * down), 58, roll)
    elif k == "twilight":
        dim = ease(t, S[k], C["dim"] + .6)
        water(tuple(np.array((.004, .085, .20)) * (1 - dim) + np.array((.0012, .011, .034)) * dim), 15 - 4 * dim)
        ray_on.default_value = .13 * (1 - dim)
        for o in rays:
            o.location = (-2, 2, 14)
        sun.data.energy, fill.data.energy, back.data.energy = 1.6 * (1 - .9 * dim), 160 * (1 - .7 * dim), 300 * (1 - .6 * dim)
        sub_at((.25, 2.6, .55 - .5 * x + .08 * math.sin(1.6 * t)), .78 - .25 * x, .03 * math.sin(1.1 * t), .04 * math.sin(.9 * t), .35 + .65 * dim)
        for i, o in enumerate(school):
            s_ = seat[i]
            o.location = (4.6 - 2.1 * u + s_[0] + .12 * math.sin(2 * t + i), 1.1 + s_[1] * .8, -1.9 + s_[2] + .25 * math.sin(.8 * t + .3 * s_[0]))
            o.rotation_euler = (0, .08 * math.sin(3 * t + i), .16 * math.sin(11 * t + i * 1.7))
            o.scale = (.75 + .35 * ((i * 7) % 5) / 5,) * 3
        for i, o in enumerate(jellies):
            move(o, jelly_shape(t, i * 2))
            o.location, o.scale = ((-1.35, 1.2, .9 + .42 * u), (1.9, 6, -1.2 + .3 * u))[i], ((.85,) * 3, (1.3,) * 3)[i]
            o.rotation_euler = (.15, .2 * math.sin(.7 * t + i), 0)
        jel_on.default_value = .55
        drift(t, .8, .07, (0, 1, 0))
        aim((-.35 + .3 * x, -4.6 + .5 * x, .10), (.05, 2.6, .05), 52, roll)
    elif k == "dark":
        rev = C["alive"]
        water((.0001, .0006, .0022), 10)
        away = ease(t, S[k] + .9, rev - .8)
        sub_at((.3, 4.5 + 9 * away, .4 + 1.3 * away), .5 + 2.3 * away, 0, 0, max(0, 1 - 1.05 * ease(t, rev - 1.7, rev - 1.0)))
        if t > rev - .95:
            for o in SUB:
                o.hide_render = True
        for i, o in enumerate(sparks):
            at = SPARK[i] + np.array((.25 * math.sin(.5 * t + i), 0, .2 * math.sin(.7 * t + 2 * i)))
            o.location = at
            face_cam(o, (.10 + .12 * (i % 3) / 2) * ease(t, S[k] + 1.1 + .09 * i, S[k] + 1.6 + .09 * i) * (.65 + .35 * math.sin(3 * t + 2.1 * i)) * (1 - .6 * ease(t, rev - .1, rev + .3)) + .001)
        for i, o in enumerate(jellies):
            move(o, jelly_shape(t, i * 2))
            o.location, o.scale = ((-1.3, 4.2, 1.5 + .2 * u), (1.5, 6, -1.9 + .2 * u))[i], (.7,) * 3
        jel_on.default_value = .8 * ease(t, S[k] + 1.2, S[k] + 2) * (1 - ease(t, rev - .6, rev))
        grow, lunge = ease(t, rev - .10, rev + .10), ease(t, rev + .05, rev + .5)
        angler.location = (.10 * math.sin(1.1 * t), 4.1 - .8 * ease(t, rev - 1.8, rev) - .75 * lunge, -.50 + .05 * math.sin(1.7 * t))
        angler.rotation_euler = (.10 - .10 * lunge, .03 * math.sin(2 * t), .16 * math.sin(.9 * t) * (1 - lunge))
        seen = t > rev - 2.2
        for o in ANG:
            o.hide_render = not seen
        flick = 1 if t < rev + .02 else .86 + .14 * math.sin(33 * t) * math.exp(-3 * (t - rev))
        lure.data.energy = 210 * grow * flick
        fill.data.energy, back.data.energy = 70 * grow, 50 * grow
        bulb_em.default_value = (3 + 9 * grow) * ease(t, rev - 2.1, rev - 1.5)
        live_on.default_value = 1.5 + 1.2 * grow
        bpy.context.view_layer.update()
        if seen:
            face_cam(bulb_shine, (.24 + .20 * grow) * ease(t, rev - 2.1, rev - 1.4) + .001)
        drift(t, .5, .012 + .03 * grow, (0, 1, 0))
        shake = .035 * math.exp(-5 * (t - rev)) * math.sin(60 * t) if t > rev else 0
        aim((shake, -2.2, .12 + shake), (0, 3, .12 - .05 * grow), 50, roll)
    elif k == "everest":
        water((.0045, .035, .085), 95)
        sun.data.energy, fill.data.energy = 3.4, 0
        put_ = C["everest"]
        fall = ease(t, put_ - .42, put_ + .16)
        bob = .25 * math.exp(-5 * (t - put_ - .16)) * math.sin(16 * (t - put_)) if t > put_ + .16 else 0
        peak.location = (0, 3.6, -DEEP + 17 * (1 - fall) ** 1.6 + bob)
        peak.hide_render = fall < .01
        drift(t, 0, 0, on=False)
        near = ease(t, C["under"] - .9, C["under"] + .1)
        aim(Vector((-1.9 + 1.6 * x, -27.5 + 1.2 * x, -2.2)).lerp(Vector((.3, -15.5, -.6)), near), Vector((0, 2, -5.0)).lerp(Vector((0, 2, -2.1)), near), 42)
        bpy.context.view_layer.update()
        gap.location = (0, 1.2, 0)
        gap.hide_render = near < .55
        put("sea", -.36, labels_y((0, -3.6, 0)) + .055, .085)
        pin("peakname", (0, 3.6, -DEEP + EVER), .078, between(t, put_ + .2, C["under"] - .95, .2), 0, .13)
        pin("two", (.5, -1, -1.05), .17, ease(t, C["under"] - .12, C["under"] + .1), .19, 0)
    elif k == "fish":
        water((.0002, .0012, .0036), 11)
        seen = ease(t, C["fish"] - 1.0, C["fish"] + .3)
        sub_at((-2.1, 5.2, 1.5), -.62, -.10, 0, .75)
        new = snail_mesh(t)
        move(snail, np.concatenate(new.v))
        snail.location = (2.3 - 2.14 * seen - .02 * max(0, t - C["fish"]), .35, .06 * math.sin(1.4 * t) + .08)
        snail.rotation_euler, snail.scale = (.06 * math.sin(1.1 * t), .03, .62 + .10 * math.sin(.8 * t)), (.72,) * 3
        fill.location, fill.data.energy, fill.data.color = (-2.5, -4.5, 3.5), 210, (1, .93, .84)
        back.data.energy = 260
        drift(t, .35, .05, (0, 1, 0))
        aim((-.25 + .2 * x, -3.9 + .6 * x, .25), (.0, .3, .06), 46, roll)
    elif k == "bottom":
        water((.0003, .0014, .0038), 15)
        land = C["press"] - 1.1
        z_ = 1.10 + 2.6 * (1 - ease(t, S[k] - .6, land)) ** 1.5
        hard = ease(t, C["press"] - .05, C["press"] + .1)
        tremble = .012 * math.sin(50 * t) * math.exp(-2.2 * (t - C["press"])) if hard > .5 else 0
        sub_at((.1 + tremble, 2.6, z_ + float(bed(0, 2.6)) - .02), .52, .02, .02 + tremble, 1)
        for i, o in enumerate(puffs):
            a_, b_, c_, d_ = PUFF[i]
            v_ = max(0, t - land + .25 - .3 * d_)
            o.location = (.1 + math.cos(6.28 * a_) * (.5 + 1.9 * b_ * (1 - math.exp(-1.2 * v_))), 2.2 + math.sin(6.28 * a_) * (.5 + 1.3 * (1 - math.exp(-1.2 * v_))), .12 + .55 * c_ * (1 - math.exp(-.8 * v_)))
            face_cam(o, (.2 + 1.15 * (1 - math.exp(-1.5 * v_))) * (v_ > 0) + .001)
        puff_on.default_value = .05 * math.exp(-.35 * max(0, t - land))
        fill.location, fill.data.energy, fill.data.color = (-5, -4, 4), 300, (.62, .80, 1)
        back.data.energy = 330
        drift(t, .25, .05, (0, 1, 3))
        aim((-1.9 + .7 * x, -4.4 + 1.1 * x, 1.05 - .15 * x), (.05, 2.4, 1.25 - .15 * x), 52, roll)
        put("force", 0, .47, .17, hard)
    else:
        out_ = C["moving"]
        water((.0002, .0010, .0028), 5)
        for o in puffs:
            o.hide_render = True
        here = ease(t, S[k], S[k] + .5)
        fill.location, fill.data.energy, fill.data.color = (1.6, -2.6, 3.2), 85 + 20 * here, (1, .94, .84)
        back.data.energy = 120
        for i, o in enumerate(crowd):
            x_, y_, when, yaw, s_ = SEAT[i]
            go = ease(t, out_ - .75 + when, out_ - .25 + when)
            hop = abs(math.sin(4.2 * t + 1.9 * i)) ** 2 * (.16 if i else .05) * go
            walk = (.10 if i else .03) * max(0, t - out_ - when)
            px, py = x_ - walk * math.cos(yaw), y_ - walk * math.sin(yaw)
            o.hide_render = go < .02
            o.location = (px, py, float(bed(px, py)) + .17 * .62 * s_ - .30 * (1 - go) + hop)
            o.rotation_euler, o.scale = (.05 * math.sin(20 * t + i), .25 * hop + .03 * math.sin(23 * t + i), yaw + .12 * math.sin(3 * t + i)), (.62 * s_,) * 3
        drift(t, .15, .05, (0, 1, 2.5))
        aim((-.25 + .15 * x, -2.55 + .45 * x, .80 - .16 * x), (0, .35, .08), 46, roll)

    bpy.context.view_layer.update()
    if not SUB[0].hide_render:
        for s, o in zip((-1, 1), flares):
            o.location = (s * .74, -1.46, .66)
            toward = (cam.location - sub.location).normalized()
            facing = max(0.0, toward.dot(sub.matrix_world.to_quaternion() @ Vector((0, -1, -.15)).normalized()))
            face_cam(o, .25 + 1.5 * facing ** 3)
    if k != "everest":
        d = depth_now(t)
        labels["depth"].data.body = f"{d:,.0f} m"
        put("depth", 0, .735, .15)
        put("depthword", 0, .84, .062)


render_all(pose, transparent=False, exposure=.15)
