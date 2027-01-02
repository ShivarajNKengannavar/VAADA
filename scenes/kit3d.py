"""Shared 3D tools: haze, light without a body, a mesh builder, soft shines and words in front of the camera."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import *  # noqa: E402,F403

FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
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

    def sweep(self, points, radii, colour, n=14, flat=(1, 1), up=None):
        """A tube through the points; flat makes it oval."""
        p_ = np.asarray(points, float)
        r_ = np.broadcast_to(radii, len(p_))
        d = np.gradient(p_, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        up = np.array(up, float) if up else np.array((0, 0, 1.0)) if abs(d[:, 2]).mean() < .8 else np.array((0, 1.0, 0))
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


labels = {}


def label(key, text, colour=(1, 1, 1)):
    cu = bpy.data.curves.new(key, "FONT")
    cu.body, cu.font, cu.align_x, cu.align_y = text, FONT, "CENTER", "CENTER"
    cu.materials.append(glowing(key, colour, 1.0))
    ob = link(bpy.data.objects.new(key, cu))
    ob.parent = cam
    labels[key] = ob
    return ob


def put(key, x, y, size, on=1.0):
    """x and y: -1 to 1 across the height of the picture."""
    ob, h_ = labels[key], math.tan(cam.data.angle / 2)
    ob.hide_render = on < .02
    ob.location, ob.scale = (x * h_ * .2, y * h_ * .2, -.2), (size * h_ * .2 * (.75 + .25 * on),) * 3


def face_cam(o, size):
    """Turn a shine towards the camera."""
    m = cam.matrix_world.to_quaternion()
    if o.parent:
        m = o.parent.matrix_world.to_quaternion().inverted() @ m
    o.rotation_mode, o.rotation_quaternion, o.scale = "QUATERNION", m, (size,) * 3
