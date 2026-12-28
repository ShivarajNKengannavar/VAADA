"""In this city, gravity doubles every hour: each hour a bigger weight falls from the sky, until everything is flat.

blender -b --factory-startup -P gravity.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from blockcity import *  # noqa: E402,F403

FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
FONT_EM = 1.16                                            # height of a capital letter is about 1 / 1.16 of the size
for o in HILLSET + YARDSET + FURNITURE + BIRD + PARTS + [p_[0] for p_ in planks]:
    o.hide_render = True
for o, *_ in nail_obs:
    o.hide_render = o.children[0].hide_render = True
ink = material("ink", (.97, .95, .90), .4, 0, glow=(1, .97, .9), strength=.35)
blood = material("blood", (1, .02, .03), .3, 0, glow=(1, .02, .03), strength=.45)
pipe = material("pipe", (.03, .035, .08), .35, 0)
brain_m = material("brain", (1, .32, .45), .45, 0, glow=(1, .25, .40), strength=.35)
ground = Boxes().add((60, 0, -.62), (700, 700, .5), GRASS).build("ground")


# ---------- the weights ----------
class Weight:
    """A kettle weight with its number on the side that looks to -X. It stands on z = 0 of the root."""
    def __init__(self, text, size, color, wide=1.12, tall=1.0, handle=True):
        self.root, self.size = empty("weight"), size
        b_ = Boxes().add((0, 0, .5 * tall), (.8, wide, tall), color, .90).add((0, 0, .05), (.90, wide + .10, .10), tuple(.6 * np.array(color)))
        if handle:
            for y_ in (-.26, .26):
                b_.add((0, y_, tall + .13), (.16, .14, .30), (.10, .11, .15))
            b_.add((0, 0, tall + .32), (.18, .66, .14), (.10, .11, .15))
        child(b_.build("weight", .05), self.root)
        cu = bpy.data.curves.new("number", "FONT")
        cu.body, cu.font, cu.align_x, cu.align_y, cu.extrude, cu.bevel_depth = text, FONT, "CENTER", "CENTER", .03, .006
        cu.size = 1
        cu.materials.append(ink)
        num = link(bpy.data.objects.new("number", cu))
        bpy.context.view_layer.update()
        cu.size = min(.74 * tall * FONT_EM, .86 * wide / max(.1, num.dimensions.x))
        child(num, self.root, (-.4, 0, .47 * tall))
        num.rotation_euler = (math.pi / 2 - .05 / tall, 0, -math.pi / 2)
        self.parts = [o for o in self.root.children_recursive]

    def show(self, on):
        for o in self.parts:
            o.hide_render = not on

    def pose(self, at, yaw=0.0, squash=1.0):
        self.root.location, self.root.rotation_euler, self.root.scale = at, (0, 0, yaw), (self.size, self.size, self.size * squash)


w2, w4, w8, w16 = Weight("2×", 1.75, (.95, .36, .02)), Weight("4×", 2.1, (.90, .10, .05)), Weight("8×", 2.7, (.62, .05, .30)), Weight("16×", 3.7, (.30, .06, .62), wide=1.35)
day1, day2 = Weight("16,777,216×", 1.0, (.05, .055, .10), 4.7, 1.45, False), Weight("33,554,432×", 1.0, (.75, .03, .05), 4.7, 1.45, False)
WEIGHTS = [w2, w4, w8, w16, day1, day2]


def toward(at, eye):
    """The turn that makes the number face a camera at eye."""
    return math.atan2(eye[1] - at[1], eye[0] - at[0]) - math.pi


def falling(t, hit, g, top=30.0):
    """Height above the ground of something that lands at time hit."""
    return min(top, .5 * g * max(0.0, hit - t) ** 2)


def shake(t, hit, size):
    return size * math.exp(-6 * (t - hit)) * np.array((math.sin(71 * t), math.sin(83 * t + 1), math.sin(97 * t + 2))) if t >= hit else np.zeros(3)


# ---------- dust ----------
puff = Boxes().add((0, 0, 0), (1, 1, 1), (.80, .74, .66)).build("puff", .16)
puffs = [puff] + [copy_of(puff) for _ in range(63)]
for o in puffs[1:]:
    for m in puff.modifiers:
        n_ = o.modifiers.new(m.name, m.type)
        n_.width, n_.segments, n_.limit_method, n_.harden_normals = m.width, m.segments, m.limit_method, m.harden_normals
dr = np.random.default_rng(5)
WAY = dr.uniform(0, 2 * np.pi, 64)
FAR = dr.uniform(.6, 1.5, 64)
SPIN = dr.uniform(-2, 2, (64, 3))


def dust(t, hit, at, size, n=26):
    """A ring of dust cubes that shoots out where something lands."""
    u = t - hit
    for i, o in enumerate(puffs):
        o.hide_render = not (0 < u < 1.3 and i < n)
        if not o.hide_render:
            r_ = size * (.45 + 1.1 * FAR[i] * (1 - math.exp(-4 * u)))
            o.location = np.array(at) + (r_ * math.cos(WAY[i]), r_ * math.sin(WAY[i]), .12 * size + .55 * size * FAR[i] * u * math.exp(-1.6 * u))
            o.scale = (max(.001, .30 * size * FAR[i] * min(1, 9 * u) * (1 - u / 1.3)),) * 3
            o.rotation_euler = SPIN[i] * (1 + u)


# ---------- buildings that come down floor by floor ----------
town, windows, trees = STREET
REST = {o: np.array([v.co for v in o.data.vertices]) for o in (town, windows)}
state = {"down": False}
order = np.random.default_rng(8).uniform(0, .45, len(BUILDINGS))


def collapse(t, t0):
    """The lowest floors are crushed first and the rest rides down on top of them."""
    if t < t0 and not state["down"]:
        return
    for ob, k in ((town, 0), (windows, 2)):
        v = REST[ob].copy()
        for i, b_ in enumerate(BUILDINGS):
            u = t - t0 - order[i] - .010 * abs(b_[4] - 12)
            if u > 0:
                part = v[8 * b_[k]:8 * b_[k + 1]]
                drop = 10 * u * u + .6 * u
                part[:, 2] = np.maximum(part[:, 2] - drop, .10 * part[:, 2])
                part[:, 0] += .05 * min(drop, 9) * math.sin(3 * i) * np.clip(part[:, 2] / 6, 0, 1)
        move(ob, v)
    state["down"] = t >= t0


def ruins(t, t0):
    """Dust that rolls out of the falling buildings into the street."""
    u = t - t0
    for i, o in enumerate(puffs):
        o.hide_render = u < .15
        if u >= .15:
            s = 1 if i % 2 else -1
            x = 7 + .9 * i + 1.5 * math.sin(i)
            v = max(0.0, u - .10 - .25 * FAR[i] - .008 * x)
            o.location = (x, s * (8.6 - 2.6 * FAR[i] * (1 - math.exp(-2.2 * v))), .5 + 1.5 * FAR[i] * (1 - math.exp(-1.6 * v)))
            o.scale = (max(.001, 1.15 * FAR[i] * (1 - math.exp(-3.0 * v))),) * 3
            o.rotation_euler = SPIN[i] * (1 + .35 * u)


# ---------- the heart, the pipe and the brain ----------
def pixels(name, rows, size, mat):
    b_ = Boxes()
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != ".":
                b_.add((0, -(i - (len(row) - 1) / 2) * size, ((len(rows) - 1) / 2 - j) * size), (size * (1.5 if ch == "#" else 1.1), size, size), (1, 1, 1))
    return b_.build(name, 0, mat)


heart = pixels("heart", (".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."), .062, blood)
BRAIN = ("...##+###...", ".##+##+##+#.", "##+##+##+###", "#+##+###+##+", "##+#++##+###", ".###+##+##+.", "...##..+##..")
brain = pixels("brain", [row.replace("+", ".") for row in BRAIN], .068, brain_m)
folds = child(pixels("folds", ["".join(ch if ch == "+" else "." for ch in row) for row in BRAIN], .068, material("folds", (.42, .04, .14), .5, 0)), brain)
AWAY = -.66                                               # how far in front of the body the drawing floats
WAYPOINTS = np.array(((0, .90), (0, 1.0), (-.64, 1.0), (-.64, 2.16), (-.40, 2.16)))
LEGS = np.r_[0, np.cumsum(np.linalg.norm(np.diff(WAYPOINTS, axis=0), axis=1))]
tube = Boxes()
for (y0, z0), (y1, z1) in zip(WAYPOINTS[:-1], WAYPOINTS[1:]):
    tube.add((AWAY + .03, (y0 + y1) / 2, (z0 + z1) / 2), (.05, abs(y1 - y0) + .15, abs(z1 - z0) + .15), (1, 1, 1))
tube = tube.build("tube", 0, pipe)
drop_ = Boxes().add((0, 0, 0), (.09, .085, .085), (1, 1, 1)).build("drop", .012, blood)
drops = [drop_] + [copy_of(drop_) for _ in range(20)]
XRAY = [heart, brain, folds, tube, *drops]

# ---------- the cast ----------
twin = Person(BLUE, (.10, .11, .20), SKIN[0], (.20, .08, .03), tie=RED)
everyone = [hero, twin, *cast]

S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
FAINT = C["brain"] + .50
L8, L16 = S["eight"] + .35, S["sixteen"] + .30


def flat(who, at, yaw, thin=.07):
    """Pressed as flat as a pancake, still blinking."""
    who.pose(at, yaw, back=math.pi / 2, arms=(.0, .0), out=(.9, .9), legs=(0, 0), open_=.35, brows=1)
    who.root.scale = (thin, 1.25, 1.12)


def blink(who, t, k=0.0):
    who.eyes.scale = (1, 1, .12) if (t + k) % 1.35 < .11 else (1, 1, 1)


def pose(t):
    k = shot_at(t)
    u = t - S[k]
    sun.rotation_euler = Vector((2.5, -3.6, 9) if k == "two" else (-9, -2.6, 7.5)).to_track_quat("Z", "Y").to_euler()
    for who in everyone:
        who.root.scale, who.eyes.scale, who.eyes.location = (who.size,) * 3, (1, 1, 1), (0, 0, 0)
    for c_ in cars:
        c_.root.scale = (1, 1, 1)
        for i, w in enumerate(c_.wheels):
            w.location = (1.25 * (-1, -1, 1, 1)[i], .84 * (-1, 1, -1, 1)[i], .36)
    seen = {"intro": [hero, *cast[:4]], "two": [hero] + [twin] * (t > C["carry"] - .28), "four": [hero, cast[0], cast[4], cast[1]], "eight": [hero], "sixteen": [hero, cast[2]],
            "end": [hero, *cast[:5]]}[k]
    for who in everyone:
        who.show(who in seen)
    for c_ in cars:
        c_.show(c_ in {"intro": (taxi, redcar), "two": (bluecar,), "four": (taxi, redcar), "eight": (van,), "sixteen": (taxi, redcar, bluecar), "end": (taxi, redcar, bluecar)}[k])
    for w in WEIGHTS:
        w.show(w in {"intro": (w2,), "two": (w2,), "four": (w4, w2), "eight": (w8,), "sixteen": (w16,), "end": (day1,) if t < C["again"] else (day2,)}[k])
    for o in XRAY:
        o.hide_render = k != "eight" or t > FAINT + .10
    ground.hide_render = k not in ("sixteen", "end")
    if k != "sixteen":
        collapse(t if k == "end" else -9, C["crush"] - .05)
    for o in STREET:
        o.scale = (1, 1, 1)
    jolt = np.zeros(3)

    if k == "intro":
        hit = C["doubles"]
        at = (4.4, -1.02, .02)
        w2.pose((at[0], at[1], at[2] + min(3.5, falling(t, hit, 9.0)) + .10 * abs(math.sin(9 * (t - hit))) * math.exp(-6 * max(0, t - hit)) * (t > hit)), toward(at, (-3.4, -.5)) * .9)
        after = ease(t, hit, hit + .14)
        jump = .55 * math.sin(math.pi * min(1, max(0, (t - hit) / .32))) * (t > hit)
        heavy = ease(t, hit + .30, hit + .5)
        hero.pose((2.0, .78, jump), math.pi - .25 + .5 * heavy, back=-.30 * heavy + .10 * (1 - after), arms=(2.3 * (1 - heavy) - .1 * heavy, 2.5 * (1 - heavy) - .1 * heavy), out=(.45 - .4 * heavy, .45 - .4 * heavy),
                  legs=(.5 * jump, -.5 * jump), open_=1 - .3 * heavy, brows=1, head=(-.42 * (1 - after) + .28 * heavy, -.25 * (1 - after)))
        for i, (x, y, w) in enumerate(((7.2, 2.6, 2.7), (8.2, -3.2, 3.6), (11.5, 1.6, 2.9), (13.5, -2.7, 3.3))):
            walk = .7 * math.sin(7 * t + i) * (1 - after)
            cast[i].pose((x - .7 * min(t, hit), y, .5 * jump), w, back=-.45 * heavy, arms=(walk, -walk), legs=(-walk, walk), open_=.2 + .8 * after, brows=after, head=(-.3 * (1 - after), 0))
        taxi.pose((17 - 2.5 * min(t, hit), 1.7, -.10 * heavy + .3 * jump), math.pi)
        redcar.pose((24, -1.9, -.10 * heavy + .2 * jump), 0)
        dust(t, hit, at, 1.25)
        jolt = shake(t, hit, .16)
        aim(np.array((-3.4 + .25 * u, -.35, 1.45)) + jolt, Vector((4, -.05, 2.0 - .45 * after)) + Vector(jolt), 53)
    elif k == "two":
        eye = Vector((5.0, -3.9, 1.7)).lerp(Vector((4.3, -3.5, 1.45)), ease(t, S[k], E[k]))
        hit = C["carry"]
        on = ease(t, hit - .04, hit + .10)
        ph, sw = 5.2 * u, .42 - .16 * on
        yaw = -.35
        bend = -.12 - .42 * on + .03 * math.sin(17 * t) * on
        x = -.7 + .42 * u
        base = np.array((x * math.cos(yaw), x * math.sin(yaw), .02 * abs(math.sin(ph))))
        hero.pose(base, yaw, back=bend, arms=(-sw * math.sin(ph) * (1 - on) - .35 * on, sw * math.sin(ph) * (1 - on) - .35 * on), out=(.10, .10), legs=(sw * math.sin(ph) - bend * .8, -sw * math.sin(ph) - bend * .8),
                  open_=.15 + .75 * on, brows=.2 + .8 * on, head=(-.30 * on, 0))
        fall = 9.8 * max(0, hit - t) ** 2
        q = np.array(Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), -bend) @ Vector((-.40, 0, .62)))
        twin.pose(base + q + (0, 0, fall), yaw, back=bend * .8, arms=(1.35, 1.35), out=(-.10, -.10), legs=(1.15, 1.15), open_=.35, brows=.6, head=(0, -.5 * ease(t, hit + .25, hit + .55)))
        w2.pose((-3.4, 1.3, .0), toward((-3.4, 1.3), eye))
        bluecar.pose((-9, -1.8, -.10), .2)
        dust(t, hit, base, .8, 14)
        jolt = shake(t, hit, .07)
        aim(eye + Vector(jolt), Vector((-.05, .05, .98)) + Vector(jolt), 42)
    elif k == "four":
        hit, low = C["four"], C["barely"]
        at = (6.4, 1.75, 0)
        eye = Vector((-3.7, -1.2, 1.55)).lerp(Vector((-3.0, -1.45, 1.0)), ease(t, hit + .4, low + .5))
        w4.pose((at[0], at[1], falling(t, hit, 22, 9)), toward(at, eye))
        w2.pose((10.5, -2.4, 0), toward((10.5, -2.4), eye))
        slam = ease(t, hit, hit + .16)
        push = ease(t, low - .75, low + .35) * (1 - ease(t, low + .62, low + .75))          # he tries to get up, and drops again
        done = ease(t, low + .62, low + .75)
        lean = -(.15 + 1.02 * slam - .42 * push + .40 * done)
        tremble = .035 * math.sin(38 * t) * push
        hero.pose((.75, .05, .03 + .20 * done), -math.pi / 2 - .62, back=lean + tremble, arms=((-lean + .05) * slam * (1 - done) + 2.4 * done, (-lean - .12) * slam * (1 - done) + 2.2 * done), out=(.16 + .5 * done, .16 + .5 * done),
                  legs=(.10 * slam, -.12 * slam), open_=.35 + .6 * max(slam * (1 - push), push), brows=.3 + .7 * slam - 1.3 * push, head=(-.75 * slam - .50 * done, .25))
        for i, (who, x, y, w, back) in enumerate(((cast[0], 3.0, -1.9, 2.5, math.pi / 2), (cast[4], 4.6, 2.9, 3.6, -math.pi / 2), (cast[1], 8.0, -.4, 2.9, math.pi / 2))):
            who.pose((x, y, .24 * slam), w, back=back * slam, arms=(1.2 * slam, .4 * slam), out=(.12 + .7 * slam, .12 + .7 * slam), open_=.15 + .8 * slam, brows=slam)
        taxi.pose((12, 2.0, -.16 * slam), math.pi)
        redcar.pose((17, -1.8, -.16 * slam), math.pi)
        dust(t, hit, at, 2.2)
        jolt = shake(t, hit, .20) + shake(t, low + .72, .06)
        aim(eye + Vector(jolt), Vector((3.1, .15, 1.30)).lerp(Vector((1.2, -.12, .62)), ease(t, hit + .4, low + .5)) + Vector(jolt), 48)
    elif k == "eight":
        eye = Vector((-5.0, -.35, 1.55)).lerp(Vector((-4.4, -.25, 1.6)), ease(t, S[k] + .6, E[k]))
        at = (9.5, 1.75, 0)
        w8.pose((at[0], at[1], falling(t, L8, 40, 11)), toward(at, eye))
        van.pose((15, -2.2, -.2), math.pi)
        rise = ease(t, S[k] + .9, C["heart"] - .75)
        dizzy = ease(t, C["heart"] + .2, C["brain"] + .3)
        drop = min(1.0, max(0.0, (t - FAINT) / .28)) ** 2
        squat = 1 - rise
        hero.pose((0, 0, .20 * drop), math.pi, back=-.55 * squat + .12 * dizzy * math.sin(5 * t) * (1 - drop) + (math.pi / 2) * drop, arms=(-.15 + .5 * squat, -.15 + .5 * squat), out=(.12 + .6 * drop, .12 + .6 * drop),
                  legs=(-.5 * squat * (1 - drop), .35 * squat * (1 - drop)), open_=.55 - .35 * dizzy, brows=.9 - 1.5 * dizzy, head=(-.35 * squat + .22 * dizzy * (1 - drop), .10 * math.sin(2.2 * t) * dizzy), roll=.06 * math.sin(4 * t) * dizzy * (1 - drop))
        hero.eyes.scale = (1, 1, 1 - .88 * ease(t, C["brain"] - .1, C["brain"] + .35))
        # blood climbs, stalls, and sinks back; the brain goes pale
        pop = ease(t, C["heart"] - 1.15, C["heart"] - .85)
        thump = max(0.0, math.sin(2 * math.pi * (t - S[k]) / (.62 + .35 * dizzy))) ** 4
        heart.location, heart.scale = (AWAY - .08, 0, .74), ((1 + .22 * thump) * pop + .001,) * 3
        brain.location, brain.scale = (AWAY - .02, 0, 2.16), (pop + .001,) * 3
        tube.scale = (1, 1, 1) if pop > .5 else (.001,) * 3
        level = LEGS[-1] * (.42 + .05 * thump + .55 * (1 - ease(t, C["heart"] - .05, C["heart"] + .45)) - .24 * ease(t, C["brain"] - .1, C["brain"] + .4))
        if pop < .98:
            level = 0
        for i, o in enumerate(drops):
            s_ = (i + .5) / len(drops) * LEGS[-1]
            y, z = (np.interp(s_, LEGS, WAYPOINTS[:, j]) for j in (0, 1))
            o.location, o.scale = (AWAY - .035, y, z), ((1.0 if s_ < level else .001),) * 3
        grey = ease(t, C["heart"] + .1, C["brain"] + .3)
        bs = brain_m.node_tree.nodes["Principled BSDF"].inputs
        colour = (1 - .62 * grey, .22 + .16 * grey, .36 + .06 * grey, 1)
        bs["Base Color"].default_value, bs["Emission Color"].default_value, bs["Emission Strength"].default_value = colour, colour, .40 - .33 * grey
        dust(t, L8, at, 2.4)
        jolt = shake(t, L8, .22) + shake(t, FAINT + .28, .10)
        aim(eye + Vector(jolt), Vector((0, 0, 1.28 - .42 * ease(t, FAINT, FAINT + .5))) + Vector(jolt), 40)
    elif k == "sixteen":
        at = (13.5, .7, 0)
        g1 = ease(t, C["cars"] + .75, C["crush"] + .35)
        eye = Vector((-1.6, -1.9, 1.5)).lerp(Vector((-4.6, -.4, 2.5)), g1)
        w16.pose((at[0], at[1], falling(t, L16, 80, 14)), toward(at, eye))
        down_ = min(1.0, max(0.0, (t - C["cars"] - .02) / .10)) ** 2
        for i, (c_, x, y, w) in enumerate(((taxi, 6.4, -1.35, math.pi + .55), (redcar, 9.6, 2.9, math.pi - .4), (bluecar, 16.5, -2.6, .3))):
            c_.pose((x, y, -.30 * down_), w)
            for j, wheel in enumerate(c_.wheels):              # the wheels fold outwards under the load
                s = (-1, 1)[j % 2]
                wheel.rotation_euler = (s * 1.35 * down_, 0, 0)
                wheel.location = (1.25 * (-1, 1)[j // 2], s * (.84 + .36 * down_), .36 + .06 * down_)
        hero.pose((1.7, 1.15, .22), 2.6, back=math.pi / 2, arms=(.1, .1), out=(1.2, 1.2), open_=.5, brows=1, head=(0, -.3))
        cast[2].pose((7.2, -3.0, .22), .5, back=-math.pi / 2, arms=(2.4, 2.4), out=(.8, .8), open_=.6, brows=1)
        blink(hero, t)
        collapse(t, C["crush"] - .05)
        if t < C["crush"]:
            dust(t, L16, at, 3.4)
            if t > C["cars"] + .1:
                dust(t, C["cars"] + .12, (6.4, -1.35, 0), 1.5)
        else:
            ruins(t, C["crush"])
        jolt = shake(t, L16, .22) + shake(t, C["cars"] + .12, .12)
        if t > C["crush"] + .15:
            jolt = jolt + .05 * np.array((math.sin(61 * t), math.sin(73 * t), math.sin(89 * t))) * (1 - ease(t, C["crush"] + 1.2, C["crush"] + 1.8))
        aim(eye + Vector(jolt), Vector((6.2, -.9, 1.25)).lerp(Vector((12, .3, 4.3)), g1) + Vector(jolt), 46 + 14 * g1)
    else:
        for o in STREET:                                  # everything as thin as paper
            o.scale = (1, 1, .045)
        now = C["again"] if t >= C["again"] - .6 else C["million"]
        for i, (who, x, y, w) in enumerate(((hero, 1.9, .75, 2.75), (cast[0], 4.4, -1.6, 1.2), (cast[1], 3.9, 2.8, -2.2), (cast[2], 6.5, 3.3, .6), (cast[3], 8.4, -3.3, 2.0), (cast[4], .9, -1.75, -.7))):
            flat(who, (x, y, .05), w)
            blink(who, t, .41 * i)
        for c_, x, y, w in ((taxi, 5.4, 1.0, 2.6), (redcar, 11.5, 3.0, .4), (bluecar, 13.0, -3.1, 1.9)):
            c_.pose((x, y, .02), w)
            c_.root.scale = (1.15, 1.25, .035)
        eye = Vector((-2.6, -.35, 4.3)).lerp(Vector((-2.2, -.2, 3.5)), ease(t, S[k], E[k]))
        at = (8.0, -.25, .03)
        first = day1 if t < C["again"] else day2
        when = C["million"] if first is day1 else C["again"]
        first.pose((at[0], at[1], falling(t, when, 120, 16)), toward(at, eye))
        if first is day1 and t > C["again"] - .14:        # the old number is crushed as the new one arrives
            day1.pose(at, toward(at, eye), squash=max(.03, (C["again"] - t) / .14))
        if t >= C["again"] - .30:
            day2.show(True)
            day2.pose((at[0], at[1], falling(t, C["again"], 120, 16)), toward(at, eye))
        dust(t, now if t >= now else C["million"], at, 1.9, 34)
        jolt = shake(t, C["million"], .26) + shake(t, C["again"], .30)
        aim(eye + Vector(jolt), Vector((4.6, .0, .35)) + Vector(jolt), 50)


render_all(pose, transparent=False, exposure=-.05)
