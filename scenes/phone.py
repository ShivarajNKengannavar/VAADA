"""Inside your phone: the apps are people. The alarm tells the story of its life.

Everybody looks towards +X, where you are. The wall of icons stands behind them. All characters are our own designs.
"""
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from blockfolk import *  # noqa: E402,F403

FONT = bpy.data.fonts.load(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}
NAVY, METAL, GOLD, LIME = (.035, .04, .10), (.50, .53, .60), (1.0, .62, .08), (.25, .95, .30)

# ---------- how loud the voice is, for the mouth ----------
with wave.open(str(Path(a.timing).parent / "voice.wav")) as w_:
    _x, _sr = np.frombuffer(w_.readframes(w_.getnframes()), np.int16) / 32768, w_.getframerate()
LOUD = np.array([np.sqrt(np.mean(_x[int(f / FPS * _sr):int((f + 1.6) / FPS * _sr) + 1] ** 2)) for f in range(TOTAL)])
LOUD = LOUD / max(1e-6, np.percentile(LOUD, 92))


def talking(t):
    return float(np.clip(LOUD[min(TOTAL - 1, int(t * FPS))] * 1.05, .12, 1))


# ---------- things ----------
def sign(text, size, mat, deep=.06):
    """Letters that face you."""
    cu = bpy.data.curves.new("sign", "FONT")
    cu.body, cu.font, cu.size, cu.extrude, cu.align_x, cu.align_y = text, FONT, size, deep, "CENTER", "CENTER"
    cu.materials.append(mat)
    ob = link(bpy.data.objects.new("sign", cu))
    ob.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    return ob


def pixels(rows, size, mat, name="pixels", deep=1.0):
    """A little picture from rows of text, standing up and facing you."""
    b_, h = Boxes(), len(rows)
    for r_, row in enumerate(rows):
        for c_, ch in enumerate(row):
            if ch != ".":
                b_.add((0, (c_ - (len(row) - 1) / 2) * size, ((h - 1) / 2 - r_) * size), (size * deep, size * 1.01, size * 1.01), (1, 1, 1))
    return b_.build(name, 0, mat)


HEART = (".#.#.", "#####", "#####", ".###.", "..#..")
PICTURES = (("..##", "..#.", "..#.", "###.", "###."), ("#####", "##.##", "#.#.#", "#...#", "#####"), (".###.", "#####", "##.##", "#####", ".###."), ("#....", "###..", "#####", "###..", "#...."),
            ("#.#.#", "#.#.#", "#####", "..#..", "..#.."), ("#...#", ".#.#.", "..#..", ".#.#.", "#...#"), ("..#..", ".###.", "#####", ".#.#.", ".#.#."), ("#####", "#...#", "#####", "#...#", "#####"), HEART)

white = material("white", (.95, .95, .97), .35, coat=.3)
glowing_toy = material("glowtoy", (1, 1, 1), .4, 0, tint=True, strength=.55)
time_m, pink_m, lime_m, blue_m = glowing("time", (1, .90, .72), 2.2), glowing("pink", (1, .16, .42), 2.4), glowing("lime", (.25, 1, .30), 1.6), glowing("blue", (.20, .55, 1), 2.0)
floor_m = material("floor", (.030, .034, .085), .16, .0, coat=.6)
wall_m = material("wall", (.045, .05, .13), .55)

mesh("floor", [(-7, -14, 0), (14, -14, 0), (14, 14, 0), (-7, 14, 0)], [(0, 1, 2, 3)], floor_m, smooth=False)
back = Boxes().add((-6.6, 0, 5), (.6, 28, 16), NAVY).build("back", 0, wall_m)
ICON = (RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK)
tiles, n_ = Boxes(), 0
for r_ in range(7):
    for c_ in range(-5, 6):
        if r_ == 0 and c_ in (-1, 0, 1):
            continue
        tiles.add((-6.15, c_ * 1.75, 1.0 + 1.75 * r_), (.34, 1.28, 1.28), ICON[(r_ * 3 + c_ * 5 + 40) % 8])
        o = pixels(PICTURES[(r_ * 4 + c_ * 7 + 70) % 9], .13, white)
        o.location = (-5.96, c_ * 1.75, 1.0 + 1.75 * r_)
tint_ = np.concatenate(tiles.c) ** 1.4
tiles = tiles.build("tiles", .16, glowing_toy)
set_tint(tiles, tint_)
for s in (-1, 1):                                             # the metal rim of the phone
    Boxes().add((-2, 9.6 * s, 6), (12, .6, 14), METAL).build("rim", .2)
clock = {k: sign(k, 1.75, time_m) for k in ("6:00", "3:07", "10:42")}
for o in clock.values():
    o.location = (-5.2, 0, 4.9)
shade_ = Boxes().add((-5.55, 0, 4.9), (.3, 4.6, 2.3), (.01, .01, .03)).build("board", .18)


class App(Person):
    def add(self, ob, where, at=(0, 0, 0)):
        child(ob, {"head": self.head, "body": self.body}[where], at)
        self.parts = [o for o in self.root.children_recursive if o.type in ("MESH", "FONT")]
        return ob


SK = SKIN
alarm = App(RED, (.12, .05, .07), SK[0], RED)
for s in (-1, 1):                                             # two bells and a hammer
    o = alarm.add(ball("bell", material("bell", (1.0, .60, .05), .25, .25, coat=.5), .22, 3), "head", (0, .20 * s, .80))
    o.scale = (1, 1, .78)
hammer = alarm.add(Boxes().add((0, 0, .13), (.05, .05, .26), METAL).add((0, 0, .28), (.13, .20, .10), METAL).build("hammer", .02), "head", (0, 0, .68))
face = alarm.add(disc("dial", .20, .05, WHITE), "body", (.19, 0, .80))
face.rotation_euler = (0, 0, math.pi / 2)
set_tint(face, np.tile((.88, .88, .86), (len(face.data.vertices), 1)))
hands = [alarm.add(Boxes().add((0, 0, l_ / 2), (.02, .03, l_), DARK).build("hand", 0), "body", (.232, 0, .80)) for l_ in (.15, .10)]
hands[1].rotation_euler = (2.1, 0, 0)

calc = App((.34, .36, .42), (.16, .17, .21), SK[1], DARK)
keys = Boxes()
for i in range(4):
    for j in range(3):
        keys.add((.19, -.14 + .14 * j, .56 + .10 * i), (.05, .10, .07), ORANGE if j == 2 else WHITE)
calc.add(keys.build("keys", .012), "body")
calc.add(Boxes().add((.315, -.15, .37), (.03, .26, .24), DARK).add((.315, .15, .37), (.03, .26, .24), DARK).add((.315, 0, .40), (.03, .1, .04), DARK).build("frames", .0), "head")
calc.add(Boxes().add((.325, -.15, .37), (.03, .20, .18), WHITE).add((.325, .15, .37), (.03, .20, .18), WHITE).add((.34, -.15, .35), (.03, .07, .10), DARK).add((.34, .15, .35), (.03, .07, .10), DARK).build("lens", 0), "head")
web = Boxes()
for k in range(5):                                            # cobwebs from the head to the shoulder and the floor
    web.add((.05 * k - .1, .52 + .05 * k, .75 - .10 * k), (.012, .55 - .08 * k, .012), (.85, .87, .92), turn=(.6, 0, 0)).add((.05 * k - .1, .40 + .10 * k, .80 - .05 * k), (.012, .012, .75 - .1 * k), (.85, .87, .92), turn=(-.35 + .1 * k, 0, 0))
calc.add(web.build("web", 0), "body", (0, 0, .45))

HAIR = (1.0, .22, .62)
scroll = App(PURPLE, (.16, .06, .40), SK[2], HAIR)
scroll.brows.scale = (1, 1, .55)
scroll.add(Boxes().add((-.02, -.41, .10), (.40, .17, 1.06), HAIR).add((-.02, .41, .10), (.40, .17, 1.06), HAIR).add((-.32, 0, -.02), (.16, .86, 1.2), HAIR).add((.27, -.16, .60), (.12, .34, .12), HAIR, turn=(.25, 0, 0)).build("long hair", .06), "head")
crown = Boxes().add((0, 0, .70), (.50, .56, .10), GOLD)
for k in range(5):
    crown.add((.22 if k % 2 else .24, -.23 + .115 * k, .82), (.06, .08, .20), GOLD)
scroll.add(crown.build("crown", .015, material("gold", GOLD, .2, .9)), "head")
scroll.add(pixels(("#..", "##.", "###", "##.", "#.."), .075, white, deep=.5), "body", (.20, .0, .80))
lash = Boxes()
for s in (-1, 1):
    lash.add((.325, .15 * s, .455), (.03, .19, .04), DARK).add((.325, .25 * s, .485), (.03, .07, .03), DARK, turn=(.6 * s, 0, 0)).add((.318, .23 * s, .20), (.02, .11, .07), (1.0, .36, .42))
lash.add((.325, 0, .165), (.02, .13, .035), (.95, .05, .20))
scroll.add(lash.build("lashes", 0), "head")

battery = App((.10, .55, .20), DARK, SK[1], (.10, .55, .20))
battery.add(Boxes().add((0, 0, .72), (.34, .34, .16), METAL).build("cap", .03), "head")
bars = [battery.add(Boxes().add((.20, 0, .58 + .13 * k), (.04, .36, .09), LIME).build("bar", .015, lime_m), "body") for k in range(4)]
APPS = [alarm, calc, scroll, battery]

# your finger: a block, as tall as they are
finger = empty("finger")
child(Boxes().add((0, 0, 1.3), (.92, .92, 2.6), SK[0]).add((0, 0, 4.0), (1.02, 1.0, 2.9), SK[0]).add((0, 0, 7.5), (1.35, 1.35, 4.2), BLUE).build("finger", .22), finger)
child(Boxes().add((.47, 0, .62), (.08, .62, .80), (1.0, .76, .66)).build("nail", .05), finger)
child(Boxes().add((.455, 0, 2.55), (.03, .60, .035), (.72, .42, .25)).add((.455, 0, 2.68), (.03, .50, .035), (.72, .42, .25)).build("folds", 0), finger)

throne = Boxes().add((0, 0, .30), (1.7, 1.9, .60), PURPLE).add((0, 0, .66), (1.4, 1.6, .14), PINK).build("throne", .10)
heart_o = pixels(HEART, .075, pink_m, "heart")
hearts = [heart_o] + [copy_of(heart_o) for _ in range(13)]
sack = empty("sack")
child(Boxes().add((0, 0, .48), (.85, .95, .95), (.80, .66, .42), .72).add((0, 0, 1.04), (.34, .36, .20), (.80, .66, .42), 1.5).build("sack", .14), sack)
child(sign("SLEEP", .30, material("ink", (.05, .03, .10), .6), .01), sack, (.43, 0, .46))
bill = empty("bill")
child(Boxes().add((0, 0, -.75), (.03, .72, 1.6), WHITE).build("bill", .008), bill)
child(sign("BILL", .24, material("redink", (.85, .03, .05), .5), .01), bill, (.03, 0, -.16))
ink = Boxes()
for k in range(5):
    ink.add((.02, -.06, -.44 - .15 * k), (.01, .42, .045), (.35, .36, .42)).add((.02, .25, -.44 - .15 * k), (.01, .08, .045), RED)
child(ink.build("lines", 0), bill)
socket = Boxes().add((-5.3, 1.45, 1.0), (.5, 1.3, 1.5), WHITE).add((-5.03, 1.25, 1.05), (.05, .12, .40), DARK).add((-5.03, 1.65, 1.05), (.05, .12, .40), DARK).build("socket", .06)
plug = empty("plug")
child(Boxes().add((0, 0, 0), (.62, .80, .80), (.14, .15, .20)).add((-.42, -.2, 0), (.34, .09, .30), METAL).add((-.42, .2, 0), (.34, .09, .30), METAL).add((.60, 0, 0), (.70, .22, .22), (.14, .15, .20)).build("plug", .05), plug)
cord = [Boxes().add((0, 0, 0), (.36, .17, .17), (.14, .15, .20)).build("cord", .06)]
cord += [copy_of(cord[0]) for _ in range(17)]
badge = empty("badge")
child(ball("badge", material("grey", (.80, .82, .86), .4), .21, 3), badge)
child(sign("X", .28, material("x", (.05, .05, .07), .5), .02), badge, (.20, 0, 0))
chip = Boxes().add((0, 0, 0), (1, 1, 1), (1, 1, 1)).build("chip", .0, glowing_toy)
set_tint(chip, np.tile((1, .55, .1), (8, 1)))
chips = [chip] + [copy_of(chip) for _ in range(35)]
GROUPS = {"finger": finger, "sack": sack, "bill": bill, "plug": plug, "badge": badge}

# ---------- light ----------
key = light("AREA", (6.5, -4.5, 7.5), (0, 0, 1.2), (1, .93, .85), 900, 4)
rim1 = light("AREA", (-4.2, -5.5, 4.5), (0, 0, 1.2), (1, .25, .60), 420, 2.5)
rim2 = light("AREA", (-4.2, 5.5, 4.5), (0, 0, 1.2), (.20, .50, 1), 480, 2.5)
morning = light("AREA", (9, 2.5, 6), (-2, 0, 1.5), (1, .74, .40), 0, 5)
for l_ in (rim1, rim2, morning):                              # one light with shadows is enough, and twice as fast
    l_.data.use_shadow = False
a.samples = min(a.samples, 8)
sc.world = bpy.data.worlds.new("dark")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"].inputs
bg[0].default_value = (.10, .11, .26, 1)
cam.data.clip_start, cam.data.clip_end = .1, 100
tile_glow = glowing_toy.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
time_glow = next(n for n in time_m.node_tree.nodes if n.type == "EMISSION").inputs[1]


def lights(level=1.0, blue=0.0, sun_=0.0):
    """level: how bright the room is. blue: night. sun_: the morning comes in."""
    key.data.energy, key.data.color = 1500 * level * (1 - .62 * blue), (1 - .45 * blue, .93 - .25 * blue, .85 + .15 * blue)
    rim1.data.energy, rim2.data.energy, morning.data.energy = 420 * level, 480 * level, 1500 * sun_
    bg[1].default_value = .85 * level * (1 - .4 * blue) + .5 * sun_ + .012
    tile_glow.default_value, time_glow.default_value = (.55 - .25 * blue) * level + .1 * sun_, 2.2 * max(level, sun_) + .0


def point(tip, toward_):
    """Put the fingertip somewhere; the finger reaches back in this direction."""
    d = Vector(toward_).normalized()
    side = Vector((1, 0, 0)) - d * d.x                            # the nail looks towards you as far as it can
    side.normalize()
    m = np.array([side, d.cross(side), d]).T
    from mathutils import Matrix
    finger.rotation_mode = "QUATERNION"
    finger.rotation_quaternion = Matrix(m.tolist()).to_quaternion()
    finger.location = tip


def burst(t, t0, at, size=1.0):
    """Little glowing cubes thrown out."""
    u = t - t0
    r = np.random.default_rng(5)
    for o in chips:
        v = r.normal(0, 1, 3)
        v = v / np.linalg.norm(v) * r.uniform(2, 5.5) * size
        o.hide_render = not 0 <= u < .9
        p_ = np.array(at) + v * (1 - math.exp(-3 * max(u, 0))) / 3 + (0, 0, 1.6 * u - 4.5 * u * u)
        o.location = (p_[0], p_[1], max(.05, p_[2]))
        o.scale = (r.uniform(.06, .15) * max(.01, 1 - u / .9),) * 3
        o.rotation_euler = tuple(r.uniform(0, 6, 3) + 5 * u)


def float_hearts(t, t0, at, on=True):
    for i, o in enumerate(hearts):
        u = (t - t0) * .62 - i / len(hearts)
        o.hide_render = not on or u < 0
        u %= 1
        side = 1 if i % 2 else -1                              # past the sides of the face, never over it
        o.location = (at[0] + .30, at[1] + side * (.62 + .55 * ((i * .618) % 1)) + .10 * math.sin(4 * t + i), at[2] + 2.5 * u)
        o.scale = (math.sin(math.pi * u) ** .5 * (.65 + .5 * (i % 3) / 2) + .001,) * 3


def blink(who, t, k=0.0):
    who.eyes.scale = (1, 1, .12) if (t + k) % 2.3 < .12 else (1, 1, 1)


def idle(t, k=0.0):
    return .05 * math.sin(2.4 * t + k)


def jolt(t, t0, size):
    u = t - t0
    return Vector((0, math.sin(70 * u), math.sin(83 * u + 1))) * size * math.exp(-9 * u) if u > 0 else Vector((0, 0, 0))


def pose(t):
    k = shot_at(t)
    u, x = t - S[k], (t - S[k]) / (E[k] - S[k])
    seen = {"face": [alarm], "home": [alarm, calc], "queen": [alarm, scroll], "night": [alarm, scroll], "plan": [alarm, battery], "dark": [alarm, calc, scroll, battery],
            "delete": [alarm], "still": [scroll]}[k]
    for who in APPS:
        who.show(who in seen)
        who.root.scale = (1, 1, 1)
        blink(who, t, APPS.index(who) * .7)
    things = {"face": ("finger",), "home": (), "queen": ("finger",), "night": ("sack", "bill"), "plan": ("plug",), "dark": (), "delete": ("finger", "badge"), "still": ("finger",)}[k]
    for name, g_ in GROUPS.items():
        for o in g_.children_recursive:
            o.hide_render = name not in things
    time_ = {"face": "6:00", "night": "3:07", "plan": "3:07", "dark": "10:42", "delete": "10:42"}.get(k)
    for name, o in clock.items():
        o.hide_render = name != time_
        o.location[1] = 0
    shade_.hide_render = time_ is None
    throne.hide_render = k not in ("queen", "still")
    socket.hide_render = k != "plan"
    for o in cord:
        o.hide_render = k != "plan"
    for o in (*hearts, *chips):
        o.hide_render = True
    lights()
    for h_, turn in zip(hands, (6.283 * t / 2.5, .52 * t)):
        h_.rotation_euler = (-turn, 0, 0)
    hammer.rotation_euler = (0, 0, 0)
    say = talking(t)

    if k == "face":
        hit = C["whack"]
        ring = 1 - ease(t, hit - .02, hit)
        gone = min(1.0, max(0.0, (t - hit) / .34))
        shake_ = .10 * math.sin(75 * t) * ring
        hammer.rotation_euler = (.9 * math.sin(60 * t) * ring, 0, 0)
        up = .10 * abs(math.sin(16 * t)) * ring
        spot = Vector((0, 0, up)).lerp(Vector((-4.6, -.5, .15)), gone) + Vector((0, 0, 1.5 * math.sin(math.pi * gone)))
        alarm.pose(spot, .25 * shake_, back=1.45 * ease(gone, 0, .6), roll=shake_ * .6, arms=(2.9 * ring + 1.6 * gone + .3 * math.sin(40 * t) * ring, 2.9 * ring + 1.6 * gone - .3 * math.sin(40 * t) * ring), out=(.45 + .6 * gone, .45 + .6 * gone),
                   legs=(.9 * gone, .4 * gone), open_=max(say, ring * .5) if gone < .01 else 1, brows=.3 + .7 * gone)
        alarm.eyes.scale = (1, 1, 1)
        near = ease(t, hit - .28, hit) ** 2
        back_ = ease(t, hit + .25, hit + .75)
        tip = Vector((3.4, 1.9, 3.4)).lerp(Vector((.42, .05, 1.42)), near) + Vector((-.5, 0, 0)) * ease(t, hit, hit + .08) + Vector((3, 2, 2.6)) * back_
        point(tip, (.62, .72, .62))
        burst(t, hit, (.3, 0, 1.4), 1.0)
        aim(Vector((4.6, -.25, 1.55)).lerp(Vector((3.8, -.15, 1.45)), ease(u, 0, hit - S[k])) + jolt(t, hit, .14), Vector((0, 0, 1.52)) + jolt(t, hit, .1), 47)
    elif k == "home":
        on = ease(t, C["pop1"] - .35, C["pop1"] + .25)
        wave_ = ease(t, C["rim"] - .9, C["rim"] - .6)
        drop = ease(t, C["rim"] + .1, C["rim"] + .55)
        walk = min(u * 1.05, 2.0)
        step = .55 * math.sin(8 * u) * (1 - ease(u, 1.7, 2.0))
        alarm.pose((-2.2 + walk, -1.0, 0), .25 + .55 * on, arms=(step + .2, -step + 1.0 * between(t, S[k] + .2, C["pop1"])), legs=(-step, step), open_=say, brows=-.2 + idle(t), head=(0, .35 * on))
        calc.pose((-.9, .95, 0), -.15 - .35 * drop, back=-.12 * drop, arms=(.0, 2.9 * wave_ * (1 - drop) + .25 * math.sin(14 * t) * wave_ * (1 - drop)), out=(.12, .25), open_=.3 * wave_ * (1 - drop) + .12, brows=.8 * wave_ - 1.5 * drop, head=(.42 * drop, 0))
        alarm_eye, his_eye = Vector((5.2, -1.3, 2.0)), Vector((2.6, .55, 1.55))
        aim(alarm_eye.lerp(his_eye, on), Vector((-1.2, -.15, 1.75)).lerp(Vector((-.9, .72, 1.30)), on), 52 - 6 * on)
    elif k == "queen":
        home = (-1.6, .35, .72)
        throne.location = (-1.6, .35, 0)
        stroke = 2 * math.pi * 1.25 * u
        scroll.pose(home, -.05 + .12 * math.sin(2.2 * t), arms=(.5 + .3 * math.sin(3 * t), 2.5 + .35 * math.sin(7 * t)), out=(.5, .4), open_=.45, brows=.5, head=(-.08, .15 * math.sin(2.2 * t)))
        point((-.35, .62 + .05 * math.sin(stroke), 1.55 + .34 * math.sin(stroke)), (.52, .74, .30))
        float_hearts(t, S[k] - .6, home)
        alarm.pose((.35, -1.25, 0), .95, arms=(1.15, 1.15), out=(-.42, -.42), open_=say, brows=-1.0, head=(0, -.55 + .9 * between(t, C["never"] - .2, E[k])))
        aim(Vector((5.0, -.9, 1.75)).lerp(Vector((4.1, -.7, 1.70)), x), Vector((-1.0, -.12, 1.62)), 50)
    elif k == "night":
        lights(1, .85)
        part = ease(t, C["pop2"] - .25, C["pop2"] + .1)
        sneak = 5.5 * u
        sx = -1.25 + .55 * u
        scroll.pose((-.9, sx, .05 * abs(math.sin(sneak))), .95, back=-.18, arms=(1.7, 1.6), out=(-.1, .0), legs=(.45 * math.sin(sneak), -.45 * math.sin(sneak)), open_=.3, brows=.7, head=(0, -.75))
        sack.location, sack.rotation_euler = (-1.25, sx - .55, .95 + .05 * abs(math.sin(sneak))), (.35, 0, .25)
        alarm.pose((1.25, -.25 + .0 * u, 0), -.10, arms=(.10, 1.75 * part), out=(.12, .18), open_=say, brows=-.7, head=(.05, 0))
        alarm.show(t > C["pop2"] - .28)
        for o in bill.children_recursive:
            o.hide_render = t < C["pop2"] - .05
        bill.location, bill.scale = (1.95, .13, 1.18), (1, 1, max(.05, ease(t, C["pop2"] - .05, C["pop2"] + .30)))
        bill.rotation_euler = (0, .12 * math.sin(5 * t), 0)
        aim(Vector((4.4, -.3, 1.7)).lerp(Vector((4.9, .0, 1.5)), part), Vector((-.9, sx - .20, 1.45)).lerp(Vector((1.0, -.05, 1.35)), part), 50)
    elif k == "plan":
        lights(1, .85)
        pull = C["down"]
        whisper = 1 - ease(t, pull - 1.15, pull - .75)
        out_ = ease(t, pull - .03, pull + .16)
        strain = ease(t, pull - .7, pull - .2) * (1 - out_)
        alarm.pose((-.6 + .1 * strain, -.95, 0), 1.05 - .4 * (1 - whisper), back=-.14 * whisper, arms=(.1, 1.9 * whisper + .2 + 2.6 * out_), out=(.1, .1), open_=say, brows=-.8 + 1.6 * out_, head=(0, .2))
        for i, o in enumerate(bars):
            o.hide_render = i > 1 or t > C["down"] + .1
        bx = Vector((-1.2, .55, 0)).lerp(Vector((-3.35, 1.45, 0)), ease(t, pull - 1.3, pull - .72))
        battery.pose(bx + Vector((.95, 0, .25 * math.sin(math.pi * out_))) * out_, math.pi * (1 - whisper) * (1 - .0) - 1.05 * whisper, back=.38 * strain + .5 * out_, arms=(1.45 * (1 - whisper) + .1, 1.45 * (1 - whisper) + .1), out=(.1, .1), legs=(-.3 * strain, .4 * strain),
                     open_=.2 + .7 * strain, brows=-1 * strain, head=(0, -.15 * whisper))
        at = Vector((-4.55 + 1.35 * out_, 1.45, 1.05 + .15 * out_))
        plug.location = at
        for i, o in enumerate(cord):
            q = i / (len(cord) - 1)
            p0, p1, p2 = at + Vector((1.0, 0, 0)), at + Vector((2.0, .2, -1.6)), Vector((-1.2, 5.2, .10))
            o.location = p0 * (1 - q) ** 2 + p1 * 2 * q * (1 - q) + p2 * q * q
            d = (p1 - p0) * (1 - q) + (p2 - p1) * q
            o.rotation_mode, o.rotation_quaternion = "QUATERNION", d.to_track_quat("X", "Z")
        burst(t, pull, (-4.9, 1.45, 1.1), .8)
        black = ease(t, pull + .30, pull + .42)
        lights(1 - black, .85)
        aim(Vector((3.6, -.9, 1.9)).lerp(Vector((-.6, -2.6, 2.0)), ease(t, pull - 1.3, pull - .5)) + jolt(t, pull, .06), Vector((-1.3, -.1, 1.45)).lerp(Vector((-4.0, 1.25, 1.25)), ease(t, pull - 1.3, pull - .6)), 52)
    elif k == "dark":
        dawn = ease(t, C["boing"] - 1.1, C["boing"] - .1)
        lights(.17 + .68 * dawn, .8 * (1 - dawn), .9 * dawn)
        for i, o in enumerate(bars):
            o.hide_render = i > 0 or dawn < .3
        for i, (who, x_, y, w) in enumerate(((alarm, .2, -.45, .1), (battery, -.5, .62, -.15), (calc, -1.6, -1.25, .2), (scroll, -2.0, 1.45, -.2))):
            who.pose((x_, y, .04 * abs(math.sin(5 * t + i)) * dawn), w, arms=(.2 + 2.6 * dawn * (who is alarm), .2 + 2.6 * dawn * (i < 3)), out=(.2, .3), open_=say if who is alarm else .15 + .5 * dawn * (i < 3), brows=1 - .6 * dawn if i < 3 else -1, head=(-.1 * dawn, 0))
        clock["10:42"].hide_render = shade_.hide_render = dawn < .25
        aim(Vector((3.9, -.1, 1.55)).lerp(Vector((5.4, .05, 1.9)), ease(u, .6, E[k] - S[k])), Vector((-.4, 0, 1.55)).lerp(Vector((-1.5, .05, 2.25)), dawn), 52)
    elif k == "delete":
        lights(.95, 0, .7)
        hit = C["whack2"]
        wig = .09 * math.sin(38 * t) * ease(t, S[k] + .5, S[k] + .7)
        alive_ = t < hit
        alarm.show(alive_)
        scared = ease(t, S[k] + .5, S[k] + .9)
        alarm.pose((0, 0, .04 * abs(math.sin(19 * t)) * scared), wig * .5, roll=wig, arms=(.2 + 1.2 * scared, .2 + 1.2 * scared), out=(.35, .35), open_=say, brows=1 * scared, head=(-.18 * scared, .25 * scared))
        pop_ = ease(t, S[k] + .5, S[k] + .68)
        badge.location, badge.scale = (.42, -.52, 2.02), (pop_ + .001,) * 3
        if not alive_:
            for o in badge.children_recursive:
                o.hide_render = True
        near = ease(t, hit - .75, hit) ** 1.5
        point(Vector((3.2, -2.3, 4.6)).lerp(Vector((.62, -.52, 2.06)), near) + Vector((2, -1.5, 2.4)) * ease(t, hit + .2, hit + .7), (.55, -.62, .70))
        burst(t, hit, (.1, 0, 1.2), 1.15)
        aim(Vector((5.0, .35, 1.6)).lerp(Vector((4.1, .2, 1.6)), ease(u, 0, hit - S[k])) + jolt(t, hit, .07), Vector((0, -.05, 1.62)), 48)
    else:
        lights(.9, .55)
        throne.location = (-1.0, .1, 0)
        home = (-1.0, .1, .72)
        smile = ease(t, C["sad"] - .1, C["sad"] + .4)
        stroke = 2 * math.pi * 1.1 * u
        scroll.pose(home, 0, arms=(.5, 2.6 * smile + .3 * math.sin(8 * t) * smile), out=(.45, .35), open_=.12 + .25 * smile, brows=-.9, head=(.12, .0))
        scroll.eyes.scale = (1, 1, .72)
        point((.2, .60, 1.45 + .32 * math.sin(stroke)), (.52, .78, .30))
        float_hearts(t, S[k] - .5, home)
        aim(Vector((4.4, -.3, 1.7)).lerp(Vector((1.95, -.12, 1.98)), ease(u, 0, E[k] - S[k])), Vector((-1.0, .06, 1.75)).lerp(Vector((-1.0, .04, 2.08)), ease(u, 0, E[k] - S[k])), 48)


render_all(pose, transparent=False, exposure=-.05)
