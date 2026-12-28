"""In this city, nothing has friction: a toy-like block city where people, cars and houses can't hold on to anything.

blender -b --factory-startup -P friction.py -- --timing timing.json --out DIR [--frames 0,100] [--width 720]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from blockcity import *  # noqa: E402,F403

# ---------- what happens when ----------
S = {k: v[0] for k, v in SHOTS.items()}
E = {k: v[1] for k, v in SHOTS.items()}


def flail(t, k=0.0, fast=11):
    return dict(arms=(1.5 + .9 * math.sin(fast * t + k), 1.5 + .9 * math.sin(fast * t + k + 2.2)), out=(.6 + .3 * math.sin(fast * .8 * t + k), .6 + .3 * math.cos(fast * .8 * t + k)),
                legs=(.35 * math.sin(fast * .9 * t + k), -.35 * math.sin(fast * .9 * t + k)))


def street_life(t, u):
    """People and cars that drift along the street for ever. u is the time since the shot began."""
    taxi.pose((17 - 3.2 * u, -1.6 + .35 * u, 0), 2.6 + .55 * u)
    redcar.pose((34 - 2.0 * u, 2.4 - .2 * u, 0), .5 - .45 * u)
    van.pose((52 - 1.5 * u, -1.8, 0), 1.2 + .3 * u)
    cast[0].pose((9.5 - 1.1 * u, 2.7 - .25 * u, .22), 2.6 + .9 * u, back=math.pi / 2, open_=.9, brows=1, **flail(t, 1))
    cast[1].pose((13 - 1.5 * u, -3.4 + .2 * u, 0), 3.0 - .5 * u, back=.12 * math.sin(5 * t), open_=1, brows=1, **flail(t, 3))
    cast[2].pose((21 - 2.1 * u, .9 + .1 * u, .24), .4 - 1.1 * u, back=-math.pi / 2, open_=1, brows=1, **flail(t, 5, 8))
    cast[3].pose((26 - 1.7 * u, -3.6, 0), 2.2 + .8 * u, open_=1, brows=1, **flail(t, 2))
    for i, (x, y) in enumerate(((15.5, 3.2), (24, 2.6), (11.5, -2.6))):
        crates[i].location, crates[i].rotation_euler = (x - (1.3 + .3 * i) * u, y, 0), (0, 0, .6 * u + i)
    cart.location, cart.rotation_euler = (30 - 1.6 * u, -.6, 0), (0, 0, .5 + .5 * u)


# on the hill: who slides when, from where (metres up the slope), to which place in the pile
RIDE = [(taxi, 24, -2.2, (-3.6, -12.6, .35), -.35), (cast[0], 14, 1.2, (-.6, -11.6, .30), .0), (cart, 30, 2.4, (3.3, -12.8, .10), .0), (cast[4], 20, -3.1, (1.2, -13.0, .55), .0),
        (crates[0], 11, 3.0, (4.9, -10.6, .0), .0), (redcar, 41, 1.6, (.4, -13.3, 1.15), .0), (cast[5], 27, .2, (-1.9, -10.6, .28), .0), (crates[1], 17, -1.0, (-5.6, -10.9, .0), .0),
        (cast[1], 36, -3.0, (3.0, -10.4, .28), .0), (crates[2], 33, 3.3, (1.2, -9.9, .0), .0), (bluecar, 55, -1.4, (5.2, -13.2, 1.1), .0), (cast[2], 46, 2.8, (-3.4, -9.8, .30), .0)]


def ride(i, t):
    """Constant pull downhill, then coasting on the flat, then it runs into the pile."""
    ob, up, side, rest, _ = RIDE[i]
    g_down, t0 = 9.8 * math.sin(SLOPE) * 3.4, C["slide"] - .75
    v0 = 1.0
    u = t - t0
    s_ = v0 * u + .5 * g_down * u * u if u > 0 else .25 * u
    dist = max(.0, up) - s_
    if dist > 0:                                          # still on the slope
        y = dist * math.cos(SLOPE)
        return np.array((side, y, slope_z(y))), SLOPE, 0.0, s_
    v = math.sqrt(v0 ** 2 + 2 * g_down * up)
    flat = (-dist) / 1.0
    need = max(1.0, -rest[1])
    k = min(1.0, flat / need)
    hop = math.sin(math.pi * min(1, max(0, (flat - need) / (need * .6)))) * .6 if flat > need else 0
    at = np.array((side + (rest[0] - side) * k ** 1.5, rest[1] * k, rest[2] * k ** 4 + hop))
    return at, 0.0, k, s_


def body_on(ob, at, tilt, yaw, t, k, seed):
    """Place a person, car or thing on the slope or in the pile."""
    q = Quaternion((1, 0, 0), tilt)
    if isinstance(ob, Person):
        ob.pose(at + np.array((0, 0, .24)), yaw, back=(1 if seed % 2 else -1) * math.pi / 2, open_=1, brows=1, **flail(t * (1 - .75 * k), seed))
        ob.root.rotation_quaternion = q @ ob.root.rotation_quaternion
    elif isinstance(ob, Car):
        ob.pose(at, yaw, pitch=.18 * k * math.sin(seed), roll=.35 * k * math.cos(seed * 1.7))
        ob.root.rotation_quaternion = q @ ob.root.rotation_quaternion
    else:
        ob.location, ob.rotation_mode = at, "QUATERNION"
        ob.rotation_quaternion = q @ Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), .5 * k * math.sin(seed))


CAM = {
    "walk": ((5.6, -3.6, 1.55), (.1, 0, .80), (4.3, -3.1, 1.75), (.1, 0, .35), 38),
    "hill": ((-3.5, -23.5, 9.5), (0, 6, 4.6), (-3.0, -25.0, 12.5), (0, -13.4, 0), 47),
}


def pose(t):
    k = shot_at(t)
    # the sun shines along each street, so nothing important stands in the shade
    ray = {'hill': (-2.5, -8, 8), 'house': (-6, -8, 9)}.get(k, (-9, -2.6, 7.5))
    sun.rotation_euler = Vector(ray).to_track_quat('Z', 'Y').to_euler()
    u = t - S[k]
    main, hill, yard = k in ("intro", "walk", "car", "end"), k == "hill", k == "house"
    for group, on in ((STREET, main), (HILLSET, hill), (YARDSET + FURNITURE + BIRD, yard)):
        for o in group:
            o.hide_render = not on
    for o, *_ in planks:
        o.hide_render = not yard
    for o, *_ in nail_obs:
        o.hide_render = o.children[0].hide_render = not yard
    everyone = {"intro": cast[:4], "walk": [], "car": cast[1:3], "hill": [cast[i] for i in (0, 1, 2, 4, 5)], "house": [cast[3]], "end": cast[:3]}[k]
    for p_ in cast:
        p_.show(p_ in everyone)
    hero.show(k in ("intro", "walk", "end"))
    for c_ in cars:
        c_.show({"intro": c_ is not bluecar, "walk": c_ is bluecar, "car": c_ in (taxi,), "hill": c_ in (taxi, redcar, bluecar), "house": False, "end": c_ is not bluecar}[k],
                k == "car" and t > C["brake"])
    for o in PARTS:
        o.hide_render = not (k in ("intro", "end", "hill"))
    for ob in SLIDERS:
        ob.rotation_mode = "XYZ"
    red_glow.node_tree.nodes["Emission"].inputs[1].default_value = 5.0 * ease(t, C["brake"], C["brake"] + .08)

    if k in ("intro", "end"):
        # The end runs into the opening: at the last frame everything stands where the first frame begins.
        v = u if k == "intro" else t - E["end"]
        street_life(t, v)
        if k == "intro":
            hero.pose((3.9 - .55 * u, .55 - .30 * u, 0), math.pi + .25 * math.sin(2.2 * u) + .5 * u, back=.16 * math.sin(7 * t), open_=1, brows=1, **flail(t))
            aim((-3.6 + .30 * u, -1.0, 1.75), (6, -.05, 1.75), 47)
        else:
            settle = ease(t, S["end"], C["start"])          # he has given up: on his back, arms folded, sliding along
            hero.pose((3.9 - 2.3 * v * .55, .55 - .05 * v, .22), math.pi * .92 + .16 * v, back=math.pi / 2, arms=(1.15, 1.15), out=(-.35, -.35), legs=(.06, .02), open_=.12 + .1 * (1 - settle), brows=-.4,
                      head=(-.25, 0))
            a0 = ease(t, S["end"] + .2, E["end"] - .1)
            hx = 3.9 - 2.3 * v * .55
            near, near_look = Vector((hx - 1.3, -3.6, 2.2)), Vector((hx + .7, .3, .55))
            aim(near.lerp(Vector((-3.6, -1.0, 1.75)), a0), near_look.lerp(Vector((6, -.05, 1.75)), a0), 44 + 3 * a0)
    elif k == "walk":
        fly(CAM | {"walk": CAM["walk"]}, t)
        run_ = ease(t, S["walk"] + .1, S["walk"] + .5)
        fall = ease(t, C["slip"] - .12, C["slip"] + .22)
        fast = 9 + 16 * ease(t, C["push"], C["slip"])
        ph = fast * u
        sw = .95 * run_ * (1 - .6 * ease(t, C["slip"] + .2, C["slip"] + .7))
        hop = .42 * math.sin(math.pi * min(1, max(0, (t - C["slip"] + .12) / .34)))
        bounce = .07 * abs(math.sin(9 * (t - C["slip"]))) * math.exp(-5 * max(0, t - C["slip"] - .2)) if t > C["slip"] + .2 else 0
        yaw = -.35 + 1.0 * fall * max(0, t - C["slip"])
        hero.pose((.85 * fall * math.cos(yaw), .85 * fall * math.sin(yaw), .02 * abs(math.sin(ph)) * run_ + .22 * fall + hop + bounce), yaw, back=(math.pi / 2) * fall - .16 * run_ * (1 - fall),
                  arms=(-sw * math.sin(ph) * (1 - fall) + 1.9 * fall, sw * math.sin(ph) * (1 - fall) + 2.2 * fall), out=(.15 + .8 * fall, .15 + .8 * fall),
                  legs=(sw * math.sin(ph) + .5 * fall, -sw * math.sin(ph) + .3 * fall), open_=.2 + .8 * ease(t, C["push"], C["slip"]), brows=ease(t, C["push"], C["slip"]))
        bluecar.pose((16, 3.2, 0), 2.9)
    elif k == "car":
        go, x_car = 9.5, -9 + 9.5 * u                     # the same speed before and after the brakes
        spin = go / .36 * min(t, C["lock"] - .02) - go / .36 * S["car"]
        turn = .42 * max(0, t - C["lock"]) ** 1.6
        taxi.pose((x_car, 1.5 - .30 * max(0, t - C["lock"]) ** 1.5, 0), -turn * .6, turn=spin, pitch=.035 * between(t, C["brake"], C["lock"], .15))
        cast[1].pose((CROSS + 5.0, 5.0, .15), -1.75, open_=.25 + .75 * ease(t, C["lock"], C["doesnt"]), brows=ease(t, C["lock"], C["doesnt"]), arms=(2.6 * ease(t, C["lock"], C["doesnt"]),) * 2, head=(0, .5 - 1.1 * ease(t, C["lock"], C["doesnt"] + .3)))
        cast[2].pose((CROSS + 6.4, 5.4, .15), -1.9, open_=.25 + .7 * ease(t, C["doesnt"] - .3, C["doesnt"]), brows=ease(t, C["doesnt"] - .3, C["doesnt"]), head=(0, .5 - 1.0 * ease(t, C["lock"], C["doesnt"] + .3)))
        a0, a1 = ease(t, S["car"], C["lock"]), ease(t, C["lock"], E["car"])
        low = Vector((x_car + 4.2 - 5.2 * a0, -5.2, 1.5 - .5 * a0))
        aim(low.lerp(Vector((x_car - 7.6, -2.6, 2.7)), a1), Vector((x_car + .1 + 1.4 * a1, 1.3 + .5 * a1, .95)), 54)
    elif k == "hill":
        for i, (ob, up, side, rest, _) in enumerate(RIDE):
            at, tilt, kk, s_ = ride(i, t)
            body_on(ob, HILL + at, tilt, (.35 * i + .10 * s_ * (-1) ** i) if not isinstance(ob, Car) else -math.pi / 2 + .035 * s_ * (-1) ** i, t, kk, i)
        path = {a_: (b_ if a_ != "hill" else tuple(tuple(np.array(q) + HILL) for q in b_[:4]) + (b_[4],)) for a_, b_ in CAM.items()}
        p0, q0, p1, q1, fov = path["hill"]
        g = ease(t, C["slide"] + .3, C["bottom"] + .1)
        aim(Vector(p0).lerp(Vector(p1), g), Vector(q0).lerp(Vector(q1), g), fov)
    else:
        house(t)


def house(t):
    grip, burst = between(t, C["grip"] - .1, C["bird"] - .1, .25), t - C["fall"]
    nail_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.3 * grip * (.7 + .3 * math.sin(9 * t))
    land = C["bird"] + .12
    shake = .035 * math.sin(60 * (t - land)) * math.exp(-5 * (t - land)) if t > land else 0
    where = {}
    for ob, at, out, delay, size, k in planks:
        q0 = Quaternion((0, 1, 0), ob["tilt"]) if "tilt" in ob else Quaternion()
        d_ = burst - delay
        if d_ <= 0:
            pos, q = at + (shake, 0, 0), q0
        else:
            r_ = np.random.default_rng(k)
            push = (1.3 + 1.1 * r_.random()) * (2.3 if "tilt" in ob else 1)
            z = at[2] + 1.2 * out[2] * d_ - 4.9 * d_ * d_
            thin = int(np.argmin(size))
            floor = size[thin] / 2 + .03 + .012 * (k % 9)
            hit_ = z <= floor
            axis = np.cross((0, 0, 1), out)
            axis = axis / max(1e-6, np.linalg.norm(axis))
            fall_t = math.sqrt(max(.02, (at[2] - floor)) / 4.9) + .02
            lay = min(1, d_ / max(.18, fall_t))
            if thin == 2:                                 # roof boards only have to lose their tilt
                q = q0.slerp(Quaternion(), lay)
            else:
                q = Quaternion(Vector(axis), math.pi / 2 * lay) @ q0
            q = Quaternion((0, 0, 1), (r_.random() - .5) * .9 * d_) @ q
            pos = at + np.array((out[0], out[1], 0)) * push * d_ + np.array((r_.random() - .5, r_.random() - .5, 0)) * .5 * d_
            pos[2] = floor + (.10 * math.sin(math.pi * min(1, (d_ - fall_t) / .25)) if fall_t < d_ < fall_t + .25 else 0) if hit_ else z
        ob.location, ob.rotation_quaternion = YARD + pos, q
        where[k] = (pos, q, d_)
    for ob, k, at, out in nail_obs:
        pos, q, d_ = where[k]
        slip = .02 + .20 * grip + (.5 * max(0, d_ + .25) if burst > -.2 else 0)
        rot = q @ Vector(at + out * min(slip, .55))
        p_ = pos + np.array(rot)
        if d_ > .1:
            p_[2] = max(.06, p_[2] - 2.5 * (d_ - .1) ** 2)
        ob.location = YARD + p_
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = q @ Vector(out).to_track_quat("Z", "Y")
    # the owner sat on the sofa the whole time
    seen = ease(t, C["fall"] + .5, C["fall"] + .8)
    who = cast[3]
    blink = -.6 if t > C["fall"] + 1.0 else 0
    who.pose(YARD + np.array((0, -.12, .05)), -math.pi / 2, arms=(.9, .9), out=(.05, .05), legs=(1.45, 1.45), open_=.12 + .5 * between(t, C["fall"] + .5, C["fall"] + 1.1, .15), brows=seen + blink,
             head=(0, .5 * math.sin(3.2 * max(0, t - C["fall"] - 1.0)) if t > C["fall"] + 1.0 else 0))
    # the bird glides in and lands on the roof; when the roof goes, it hovers
    come = ease(t, C["bird"] - .9, land)
    top = np.array((0, -2.4, HH + 2.10))
    after = ease(t, C["fall"], C["fall"] + .4)
    pos = (np.array((-5.5, -5.5, 7.6)) * (1 - come) + top * come) + np.array((0, 0, 1.0 * math.sin(math.pi * come) * .4)) + np.array((.25, -.2, .55)) * after
    bird.location, bird.rotation_euler = YARD + pos, (0, 0, .75 - 1.9 * come * .6)
    flap = 1.0 * math.sin(30 * t) if come < .97 or after > 0 else -.9
    for s, w in zip((-1, 1), wings):
        w.rotation_euler = (s * flap, 0, 0)
    a0, a1, a2 = ease(t, S["house"] + .9, C["grip"] + .1), ease(t, C["grip"] + .8, C["bird"]), ease(t, C["fall"] + .2, E["house"])
    pos_, look = Vector((5.2, -14.5, 3.8)), Vector((0, 0, 2.5))
    pos_, look = pos_.lerp(Vector((4.4, -7.2, 2.6)), a0), look.lerp(Vector((2.2, -2.6, 2.1)), a0)
    pos_, look = pos_.lerp(Vector((-3.8, -14.0, 4.6)), a1), look.lerp(Vector((0, -.8, 2.8)), a1)
    pos_, look = pos_.lerp(Vector((-.8, -8.6, 2.5)), a2), look.lerp(Vector((0, 0, 1.0)), a2)
    aim(pos_ + Vector(YARD), look + Vector(YARD), 46)


render_all(pose, transparent=False, exposure=-.05)
