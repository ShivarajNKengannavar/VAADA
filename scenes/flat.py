"""Drawn stories: a dark, moonlit world in flat shapes with thin cream outlines. No Blender needed.

A scene file imports * from here, writes one function per shot, and calls render_all({shot name: function}).
World units are pixels of a 1080 x 1920 picture; x = 0 is the middle, y grows downwards, the ground starts at HORIZON.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import skia

W, H, HORIZON = 1080, 1920, 1130
CREAM, NIGHT, GOLD, AMBER, RED = (226, 212, 184), (7, 10, 19), (255, 186, 60), (255, 170, 30), (200, 40, 38)
FONT = skia.Typeface.MakeFromFile(str(Path(__file__).resolve().parent.parent / "fonts/Anton-Regular.ttf"))
g = {"c": None, "tone": 1.0, "cam": (0, 960, 1.0), "dawn": 0.0}          # what is being drawn on, how lit things are, the camera


def ease(x, lo=0.0, hi=1.0):
    x = min(1.0, max(0.0, (x - lo) / (hi - lo)))
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    return tuple(p + (q - p) * k for p, q in zip(a, b))


def rnd(*seed):
    return np.random.default_rng([abs(int(s)) for s in seed])


# ---------- paint ----------
def colour(rgb, a=1.0):
    return skia.Color(*(int(min(255, max(0, v * g["tone"]))) for v in rgb), int(255 * min(1, max(0, a))))


def paint(rgb=None, a=1.0, stroke=0, glow=0, blur=0):
    p = skia.Paint(AntiAlias=True, Dither=True)
    if rgb is not None:
        p.setColor(colour(rgb, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if glow or blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, glow or blur))
    return p


def fade_paint(p0, p1, colours, stops=None):
    p = paint()
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], [colour(c[:3], c[3] if len(c) > 3 else 1) for c in colours], stops))
    return p


def halo(x, y, r, rgb, a):
    p = paint()
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [colour(rgb, a), colour(rgb, a * .35), colour(rgb, 0)], [0, .35, 1]))
    g["c"].drawCircle(x, y, r, p)


def shape(path, fill, edge=3.5, a=1.0, ink=CREAM, ink_a=.85):
    g["c"].drawPath(path, fill if isinstance(fill, skia.Paint) else paint(fill, a))
    if edge:
        g["c"].drawPath(path, paint(ink, a * ink_a, stroke=edge))


def poly(points, closed=True):
    p = skia.Path()
    p.moveTo(*points[0])
    for q in points[1:]:
        p.lineTo(*q)
    if closed:
        p.close()
    return p


def curve(points, closed=False):
    """A smooth line through the points."""
    n, p = len(points), skia.Path()
    at = (lambda i: points[i % n]) if closed else (lambda i: points[min(n - 1, max(0, i))])
    p.moveTo(*points[0])
    for i in range(n if closed else n - 1):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        p.cubicTo(b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, *c)
    if closed:
        p.close()
    return p


def limb(points, wide, fill, edge=3.5):
    path = curve(points)
    if edge:
        g["c"].drawPath(path, paint(CREAM, .85, stroke=wide + 2 * edge))
    g["c"].drawPath(path, paint(fill, stroke=wide))


def oval(x, y, rx, ry):
    return skia.Path.Oval(skia.Rect.MakeLTRB(x - rx, y - ry, x + rx, y + ry))


@contextmanager
def at(x=0, y=0, sx=1.0, sy=None, turn=0.0, tone=None):
    c, was = g["c"], g["tone"]
    c.save()
    c.translate(x, y)
    c.rotate(turn)
    c.scale(sx, sx if sy is None else sy)
    if tone is not None:
        g["tone"] = was * tone
    try:
        yield c
    finally:
        g["tone"] = was
        c.restore()


@contextmanager
def ghost(a):
    """Everything inside is drawn as one see-through picture."""
    g["c"].saveLayerAlpha(None, int(255 * min(1, max(0, a))))
    try:
        yield
    finally:
        g["c"].restore()


# ---------- camera ----------
def camera(x=0.0, y=960.0, zoom=1.0, t=0.0, sway=1.0):
    """A camera held by hand: it never stands completely still."""
    g["cam"] = (x + sway * 5 * math.sin(.9 * t), y + sway * 4 * math.sin(1.3 * t + 1), zoom)


@contextmanager
def layer(depth=1.0):
    """depth 0 is infinitely far away, 1 is the ground everyone stands on, more than 1 is close to the lens."""
    c, (x, y, z) = g["c"], g["cam"]
    c.save()
    c.translate(W / 2, H / 2)
    c.scale(1 + (z - 1) * depth, 1 + (z - 1) * depth)
    c.translate(-x * depth, -(960 + (y - 960) * depth))
    try:
        yield c
    finally:
        c.restore()


# ---------- the world ----------
STARS = rnd(1).uniform(0, 1, (150, 4))
HILLS = [[(x, base - high * (.5 + .5 * math.sin(x / wide + k)) - .3 * high * math.sin(x / (wide * .37) + 2 * k)) for x in range(-2000, 2001, 80)]
         for k, (base, high, wide) in enumerate(((1010, 190, 420), (1070, 150, 300), (1130, 90, 380)))]
TREES = [(float(x), float(s)) for x, s in zip(rnd(5).uniform(-1900, 1900, 22), rnd(6).uniform(.6, 1.3, 22))]
GRASS = rnd(8).uniform(0, 1, (900, 4))


def lit(night, day):
    return mix(night, day, g["dawn"])


def sky(t, moon=(250, 430), size=62):
    c = g["c"]
    c.drawRect(skia.Rect.MakeWH(W, H), fade_paint((0, 0), (0, 1250), [lit((6, 9, 19), (26, 32, 58)), lit((14, 24, 42), (92, 70, 82)), lit((30, 48, 68), (206, 128, 84))], [0, .55, 1]))
    with layer(.04):
        for x, y, s, k in STARS:
            c.drawCircle((x - .5) * 1500, y * 1050, .8 + 1.9 * s * s, paint(CREAM, (.25 + .6 * k) * (.7 + .3 * math.sin(2 * t + 40 * k)) * (1 - g["dawn"])))
    if moon and g["dawn"] < .95:
        with layer(.10), ghost(1 - g["dawn"]):
            x, y = moon
            halo(x, y, size * 6.5, (150, 185, 225), .34)
            c.drawCircle(x, y, size, paint((238, 232, 214)))
            for dx, dy, r in ((-.3, -.2, .22), (.28, .25, .30), (.1, -.45, .13), (-.35, .42, .12)):
                c.drawCircle(x + dx * size, y + dy * size, r * size, paint((205, 200, 186)))


def tree(x, y, s):
    with at(x, y, s) as c:
        c.drawPath(curve([(-9, 10), (-5, -60), (0, -130)]), paint(lit((8, 13, 20), (34, 28, 36)), stroke=15))
        for dx, dy, r in ((0, -190, 62), (-46, -150, 46), (48, -148, 48), (-18, -238, 40), (24, -232, 36)):
            c.drawCircle(dx, dy, r, paint(lit((8, 13, 20), (34, 28, 36))))


def land(t):
    """Far hills, trees, mist and the meadow."""
    c = g["c"]
    for k, (hill, depth) in enumerate(zip(HILLS, (.22, .36, .55))):
        with layer(depth):
            path = curve(hill)
            path.lineTo(2000, 2400)
            path.lineTo(-2000, 2400)
            path.close()
            shape(path, lit(((17, 28, 42), (13, 22, 33), (10, 17, 25))[k], ((104, 78, 88), (76, 60, 72), (50, 44, 56))[k]), 0)
            c.drawPath(curve(hill), paint(CREAM, .20 + .05 * k, stroke=2))
            if k == 1:
                for x, s in TREES:
                    tree(x, HILLS[1][min(50, max(0, round((x + 2000) / 80)))][1] + 8, s)
    with layer(.7):
        for k in range(6):
            halo(-1200 + 480 * k + 60 * math.sin(.2 * t + k), 1120, 420, lit((90, 120, 150), (230, 160, 120)), .10)
    with layer(1):
        c.drawRect(skia.Rect.MakeLTRB(-3000, HORIZON, 3000, 3200), fade_paint((0, HORIZON), (0, 1900), [lit((27, 42, 44), (98, 82, 62)), lit((13, 21, 25), (48, 44, 40)), lit((6, 9, 13), (22, 22, 25))], [0, .4, 1]))
        c.drawLine(-3000, HORIZON, 3000, HORIZON, paint(CREAM, .30, stroke=2))
        for x, y, s, k in GRASS:
            y = HORIZON + 12 + 900 * y ** 1.4
            size = (.35 + .9 * (y - HORIZON) / 700) * (12 + 20 * s)
            x = (x - .5) * 3600
            bend = 5 * math.sin(1.4 * t + x / 160)
            c.drawPath(curve([(x, y), (x + bend * .4 + 5 * (k - .5), y - size * .6), (x + bend + 14 * (k - .5), y - size)]), paint(lit((86, 116, 104), (190, 160, 110)), .16 + .28 * k, stroke=2.2))


def scale_at(y):
    """How big something is that stands at height y of the picture."""
    return .42 + .62 * (y - HORIZON) / 520


def mist(t, a=.12, y=1250):
    with layer(1.1):
        for k in range(7):
            halo(-1300 + 430 * k + 90 * math.sin(.17 * t + 2 * k), y + 60 * math.sin(k * 1.7), 460, lit((120, 150, 175), (240, 180, 140)), a)


def front_grass(t, a=1.0):
    """Dark, pointed blades right in front of the lens. They stay at the bottom, whatever the camera does."""
    for x, y, s, k in GRASS[:170]:
        x = (x * 3400 - g["cam"][0] * 1.7) % 3400 - 200
        if x > W + 120:
            continue
        tall, wide = 70 + 230 * s * s, 9 + 12 * k
        lean = 90 * (y - .5) + 14 * math.sin(1.1 * t + x / 200)
        blade = skia.Path()
        blade.moveTo(x - wide, H + 10)
        blade.quadTo(x - wide * .5 + lean * .2, H - tall * .6, x + lean, H - tall)
        blade.quadTo(x + wide * .6 + lean * .3, H - tall * .5, x + wide, H + 10)
        blade.close()
        g["c"].drawPath(blade, paint(mix((4, 7, 11), (10, 17, 21), k), a))


def beam(x, y, angle, long, wide, rgb=(170, 195, 225), a=.12):
    with at(x, y, turn=angle) as c:
        c.drawPath(poly([(-wide * .12, 0), (wide * .12, 0), (wide, long), (-wide, long)]), fade_paint((0, 0), (0, long), [(*rgb, a), (*rgb, 0)]))


# ---------- animals ----------
def _wool():
    body = oval(0, -118, 104, 66)
    for k in range(12):
        q = 2 * math.pi * k / 12
        body = skia.Op(body, oval(100 * math.cos(q), -118 + 60 * math.sin(q), 36, 33), skia.kUnion_PathOp)
    return body


def _wool_front():
    body = oval(0, -122, 78, 76)
    for k in range(11):
        q = 2 * math.pi * k / 11 + .2
        body = skia.Op(body, oval(74 * math.cos(q), -122 + 72 * math.sin(q), 31, 30), skia.kUnion_PathOp)
    return body


WOOL, WOOL_FRONT = _wool(), _wool_front()
CURLS = [(-58, -140), (-8, -160), (44, -138), (-30, -108), (20, -100), (-78, -100), (66, -98)]
FACE = curve([(-26, -26), (6, -34), (40, -20), (66, 12), (60, 30), (30, 34), (-8, 24), (-30, 2)], True)
SKIN = (38, 34, 42)


def bell(x, y, s, swing=0.0, shine=1.0):
    with at(x, y, s, turn=swing) as c:
        if shine > 1:
            halo(0, 18, 60, GOLD, .35 * (shine - 1))
        shape(curve([(-5, 0), (-13, 12), (-17, 30), (0, 34), (17, 30), (13, 12), (5, 0)], True), mix((150, 96, 24), GOLD, .75), 2.5)
        c.drawCircle(0, 35, 5, paint((120, 74, 18)))
        c.drawPath(curve([(-7, 10), (-9, 24)]), paint((255, 236, 180), .9, stroke=3))


def sheep(x, y, s=None, face=1, walk=0.0, head=0.0, look=(0, 0), wide=.0, wool=(196, 192, 184), lamb=False, blink=0.0, tone=None, bells=True, shine=1.0, sleep=False, kneel=0.0):
    """Feet at (x, y). face 1 looks right, -1 left. walk counts steps. head turns it up (minus) or down."""
    s = scale_at(y) if s is None else s
    s *= .62 if lamb else 1
    wool = (232, 226, 212) if lamb else wool
    big = 1.28 if lamb else 1
    hop = abs(math.sin(math.pi * walk)) * 7
    with at(x, y, s * face, s, tone=tone) as c:
        c.drawOval(skia.Rect.MakeLTRB(-125, -14, 135, 16), paint((0, 0, 0), .42, blur=9))
        drop = 52 if sleep else 26 * kneel
        if not sleep:
            for k, (lx, far) in enumerate(((-62, 1), (54, 1), (-48, 0), (68, 0))):
                q = math.sin(math.pi * walk + (0, math.pi, math.pi, 0)[k])
                up = max(0, math.cos(math.pi * walk + (0, math.pi, math.pi, 0)[k])) * 12 * (walk % 1 > 0)
                limb([(lx, -70 + drop), (lx + 4 + 9 * q, -34 + drop * .4 - up), (lx + 20 * q, -4 - up)], 15, mix(SKIN, (0, 0, 0), .35 * far), 3)
        c.translate(0, drop - hop)
        shape(WOOL, fade_paint((-30, -210), (30, -40), [wool, mix(wool, (58, 66, 92), .72)]), 4)
        for cx, cy in CURLS:
            c.drawPath(curve([(cx - 15, cy + 4), (cx - 6, cy - 9), (cx + 9, cy - 5), (cx + 8, cy + 7)]), paint((92, 92, 104), .55, stroke=3))
        c.drawPath(curve([(-122, -128), (-140, -116), (-134, -98)]), paint(wool, stroke=20))
        with at(98, -158 + (46 if sleep else 0), big, turn=head + (26 if sleep else 0)):
            if bells:
                bell(-4, 40, .95, 9 * math.sin(2 * math.pi * walk) if walk % 1 else 0, shine)
            for side in (0, 1):
                shape(curve([(-20, -16 + 5 * side), (-52, -20 + 14 * side), (-62, 2 + 14 * side), (-30, 4 + 6 * side)], True), mix(SKIN, (90, 60, 66), .4 * side), 3)
            shape(FACE, SKIN, 3.5)
            for dx, dy, r in ((-14, -34, 19), (8, -38, 17), (-32, -22, 15)):
                c.drawCircle(dx, dy, r, paint(mix(wool, (70, 78, 100), .25)))
            c.drawPath(curve([(44, 21), (53, 24), (61, 20)]), paint(CREAM, .6, stroke=2.5))
            c.drawCircle(59, 8, 2.6, paint(CREAM, .7))
            if sleep or blink > .5:
                c.drawPath(curve([(4, -2), (14, 4), (24, -1)]), paint(CREAM, stroke=3.5))
            else:
                r = 9.5 + 3.5 * wide + (2 if lamb else 0)
                c.drawCircle(15, -4, r, paint((245, 240, 226)))
                c.drawCircle(15 + 4 * look[0] + 1.5, -4 + 4 * look[1], 5 - 1.4 * wide + (1.3 if lamb else 0), paint((12, 11, 16)))
                c.drawCircle(17 + 4 * look[0], -7 + 4 * look[1], 1.7, paint((255, 255, 255)))


def sheep_front(x, y, s=None, walk=0.0, glow=0.0, wool=(172, 170, 168), tone=None, tilt=0.0, bells=True):
    """The same sheep, staring straight at us. glow lights up its eyes."""
    s = scale_at(y) if s is None else s
    sway = 5 * math.sin(math.pi * walk)
    with at(x, y, s, tone=tone) as c:
        c.drawOval(skia.Rect.MakeLTRB(-105, -14, 105, 16), paint((0, 0, 0), .45, blur=9))
        for k, lx in enumerate((-40, 40)):
            up = max(0, math.sin(math.pi * walk + math.pi * k)) * 16
            limb([(lx, -60), (lx * 1.05, -4 - up)], 17, SKIN, 3)
        c.translate(sway, -abs(sway) * .8)
        shape(WOOL_FRONT, fade_paint((-20, -220), (20, -40), [wool, mix(wool, (40, 46, 68), .8)]), 4)
        with at(0, -152, turn=tilt + sway * .5):
            if bells:
                bell(0, 58, 1, 2 * sway)
            for side in (-1, 1):
                shape(curve([(side * 26, -16), (side * 62, -26), (side * 76, -4), (side * 34, 6)], True), SKIN, 3)
            shape(curve([(0, -36), (30, -24), (31, 8), (20, 46), (0, 56), (-20, 46), (-31, 8), (-30, -24)], True), SKIN, 3.5)
            for dx, dy, r in ((-17, -34, 17), (17, -34, 17), (0, -42, 20)):
                c.drawCircle(dx, dy, r, paint(mix(wool, (60, 66, 90), .3)))
            dim, g["tone"] = g["tone"], g["tone"] + (1 - g["tone"]) * min(1, glow)
            for side in (-1, 1):
                if glow:
                    halo(side * 16, -3, 50, (215, 230, 255), .62 * glow)
                c.drawCircle(side * 16, -3, 8.5, paint(mix((236, 230, 216), (255, 255, 255), glow)))
                c.drawCircle(side * 16, -3, 3.6 - 1.5 * glow, paint((10, 10, 14)))
            g["tone"] = dim
            c.drawPath(curve([(-9, 44), (0, 41), (9, 44)]), paint(CREAM, .6, stroke=2.5))


FUR, FUR_LIGHT = (30, 30, 39), (74, 72, 84)


def dog_head(x, y, turn=0.0, jaw=0.0, eye=1.0, blink=0.0, s=1.0, fur=FUR, edge=3.5):
    with at(x, y, s, turn=turn) as c:
        if jaw:
            with at(26, 16, turn=26 * jaw):
                shape(curve([(-14, -4), (30, 2), (66, 2), (60, 14), (20, 20), (-12, 14)], True), mix(fur, (0, 0, 0), .3), edge)
        for k in (1, 0):
            shape(poly([(-26 + 20 * k, -34), (-26 + 24 * k, -98 + 6 * k), (14 + 14 * k, -44)]), mix(fur, (0, 0, 0), .35 * k), edge)
        shape(curve([(-44, 26), (-40, -20), (-10, -46), (24, -42), (52, -24), (98, -14), (108, -2), (98, 12), (56, 18), (24, 26), (0, 46)], True), fur, edge)
        c.drawPath(curve([(-16, 34), (4, 20), (40, 12)]), paint(FUR_LIGHT, .55, stroke=5))
        c.drawCircle(103, -7, 9, paint((8, 8, 11)))
        dim, g["tone"] = g["tone"], max(g["tone"], min(1, eye))       # eyes glow even when the animal is in the dark
        if eye:
            halo(30, -20, 58, AMBER, .6 * eye)
        if blink > .5:
            c.drawPath(curve([(20, -18), (30, -14), (40, -17)]), paint(AMBER, stroke=4))
        else:
            c.drawPath(curve([(18, -20), (30, -29), (43, -16), (30, -13)], True), paint(mix((150, 100, 40), AMBER, min(1, eye))))
            c.drawCircle(32, -20, 4.4, paint((10, 8, 8)))
        g["tone"] = dim


def dog(x, y, s=None, face=1, sit=True, walk=0.0, head=0.0, jaw=0.0, eye=1.0, blink=0.0, tail=0.0, tone=None, fur=FUR, edge=3.5, shadow=True):
    s = 1.18 * scale_at(y) if s is None else s
    with at(x, y, s * face, s, tone=tone) as c:
        if shadow:
            c.drawOval(skia.Rect.MakeLTRB(-150, -14, 130, 18), paint((0, 0, 0), .5, blur=9))
        far = mix(fur, (0, 0, 0), .35)
        if sit:
            limb([(-84, -26), (-150, -14), (-196, -34 - 26 * tail), (-222, -78 - 40 * tail)], 26, fur, edge)
            limb([(48, -130), (62, -60), (58, -8), (76, -4)], 25, far, edge)
            shape(curve([(-96, -4), (-118, -56), (-92, -124), (-34, -190), (16, -262), (74, -270), (98, -206), (88, -140), (66, -74), (30, -44), (6, -6)], True),
                  fade_paint((-60, -270), (30, 0), [mix(fur, FUR_LIGHT, .55), fur]), edge)
            limb([(-20, -10), (24, -8)], 22, fur, edge)
            limb([(74, -150), (90, -70), (86, -8), (104, -4)], 25, fur, edge)
            c.drawPath(curve([(-60, -92), (-16, -84), (6, -40), (-10, -10)]), paint(CREAM, .5, stroke=3))
            c.drawPath(curve([(66, -226), (84, -176), (74, -128)]), paint(FUR_LIGHT, .8, stroke=16))
            dog_head(52, -278, head, jaw, eye, blink, fur=fur, edge=edge)
        else:
            limb([(-122, -170), (-168, -160), (-210, -120 - 40 * tail)], 26, fur, edge)
            for k, (lx, back) in enumerate(((-92, 1), (70, 1), (-74, 0), (88, 0))):
                q = math.sin(math.pi * walk + (0, math.pi, math.pi, 0)[k])
                up = max(0, math.cos(math.pi * walk + (0, math.pi, math.pi, 0)[k])) * 18 * (walk % 1 > 0)
                bend = -16 if k % 2 == 0 else 8
                limb([(lx, -130), (lx + bend + 14 * q, -66 - up * .5), (lx + 34 * q, -6 - up), (lx + 34 * q + 16, -4 - up)], 24, far if back else fur, edge)
            shape(curve([(-136, -168), (-100, -204), (-20, -196), (60, -214), (108, -236), (128, -190), (106, -128), (50, -104), (-30, -122), (-110, -112)], True),
                  fade_paint((0, -236), (0, -100), [mix(fur, FUR_LIGHT, .55), fur]), edge)
            dog_head(118, -232, head, jaw, eye, blink, fur=fur, edge=edge)


def paw(x, y, s, turn=90.0, a=1.0, rgb=(4, 6, 9)):
    """One paw print, seen from above on the ground."""
    with at(x, y, s, s * .55) as c:
        c.rotate(turn)
        for k, (rim, col, al) in enumerate(((3.5, CREAM, .55 * a), (0, rgb, .95 * a))):
            for dx, dy, rx, ry in ((0, 8, 17, 14), (-19, -11, 7, 10), (-7, -22, 7, 11), (7, -22, 7, 11), (19, -11, 7, 10)):
                c.drawPath(oval(dx, dy, rx + rim, ry + rim), paint(col, al))


# ---------- the fence: every spike leans towards the flock ----------
WOOD, WOOD_DARK = (74, 56, 46), (40, 31, 31)


def back_fence(x0, x1, y, high, step=44, seed=3):
    c, r = g["c"], rnd(seed)
    for rail in (.35, .72):
        c.drawRect(skia.Rect.MakeLTRB(x0, y - high * rail - 7, x1, y - high * rail + 7), paint(lit(WOOD_DARK, (84, 60, 50))))
    for x in np.arange(x0, x1 + 1, step):
        tall, lean = high * (1 + .06 * r.normal()), 3 * r.normal()
        shape(poly([(x - 13, y + 4), (x - 13 + lean, y - tall + 26), (x + lean, y - tall), (x + 13 + lean, y - tall + 26), (x + 13, y + 4)]),
              fade_paint((0, y - tall), (0, y), [lit(WOOD, (134, 94, 68)), lit(WOOD_DARK, (74, 54, 46))]), 2.5, ink_a=.6)


def side_fence(x, inward, high, posts=6, y0=1150, y1=1860, arms=3):
    """A row of tall posts that runs towards us. The spiked arms on top point to the inside (inward = 1 right, -1 left)."""
    c, tops = g["c"], []
    for k in range(posts):
        y = y0 + (y1 - y0) * (k / (posts - 1)) ** 1.25
        s = scale_at(y)
        px, tall = x - inward * (y - y0) * .16, high * s
        shape(poly([(px - 15 * s, y), (px - 12 * s, y - tall), (px + 12 * s, y - tall), (px + 15 * s, y)]), fade_paint((px - 15 * s, 0), (px + 15 * s, 0), [lit(WOOD, (150, 104, 74)), lit(WOOD_DARK, (66, 48, 42))]), 3)
        for j in range(arms):
            ay = y - tall + (14 + 46 * j) * s
            tip = (px + inward * (118 - 10 * j) * s, ay + (4 - 34) * s)
            shape(poly([(px + inward * 6 * s, ay - 9 * s), tip, (px + inward * 6 * s, ay + 11 * s)]), lit((120, 116, 118), (190, 170, 150)), 2.5)
        tops.append((px, y, tall))
    for (ax, ay, at_), (bx, by, bt) in zip(tops, tops[1:]):
        for level in (.25, .5, .75):
            c.drawLine(ax, ay - at_ * level, bx, by - bt * level, paint(CREAM, .45, stroke=3))


def kennel(x, y, s, name=True):
    with at(x, y, s) as c:
        c.drawOval(skia.Rect.MakeLTRB(-230, -16, 230, 24), paint((0, 0, 0), .5, blur=12))
        shape(poly([(-170, 0), (-170, -210), (170, -210), (170, 0)]), fade_paint((-170, 0), (170, 0), [lit((78, 58, 50), (140, 98, 72)), lit((42, 32, 34), (74, 54, 48))]), 4)
        for k in range(1, 5):
            c.drawLine(-168, -42 * k, 168, -42 * k, paint(CREAM, .16, stroke=2))
        shape(poly([(-215, -196), (0, -350), (215, -196), (190, -176), (0, -312), (-190, -176)]), lit((92, 44, 42), (150, 70, 58)), 4)
        shape(poly([(-172, -208), (0, -312), (172, -208)]), lit((56, 42, 42), (96, 68, 58)), 3)
        door = skia.Path()
        door.moveTo(-74, 0)
        door.lineTo(-74, -96)
        door.arcTo(skia.Rect.MakeLTRB(-74, -170, 74, -22), 180, 180, False)
        door.lineTo(74, 0)
        door.close()
        shape(door, (5, 5, 9), 4)


# ---------- people ----------
def person(x, y, s, coat=(70, 66, 74), skin=(196, 150, 118), arm=None, face=1, look=0.0, tone=None, hair=(44, 32, 30)):
    with at(x, y, s * face, s, tone=tone) as c:
        c.drawOval(skia.Rect.MakeLTRB(-46, -8, 46, 10), paint((0, 0, 0), .45, blur=6))
        for lx in (-13, 13):
            limb([(lx, -86), (lx * 1.1, -4)], 19, (28, 27, 36), 2.5)
        if arm:
            limb([(18, -178), (18 + .55 * (arm[0] - 18), -178 + .5 * (arm[1] + 178) + 10), arm], 15, mix(coat, (0, 0, 0), .2), 2.5)
        shape(curve([(-30, -76), (-34, -140), (-28, -190), (0, -200), (28, -190), (34, -140), (30, -76), (0, -72)], True), fade_paint((0, -200), (0, -70), [coat, mix(coat, (0, 0, 0), .45)]), 3)
        if not arm:
            limb([(28, -178), (37, -130), (32, -92)], 14, mix(coat, (0, 0, 0), .2), 2.5)
        with at(0, -226, turn=look):
            shape(oval(0, 0, 21, 25), skin, 3)
            shape(curve([(-22, 4), (-24, -16), (0, -31), (22, -18), (20, -8), (0, -14), (-14, -6)], True), hair, 2)


def words(text, y, size, rgb=CREAM, a=1.0, spread=0.0, shadow=True):
    """Big letters in the picture itself, centred on the screen."""
    font = skia.Font(FONT, size)
    wide = font.measureText(text) + spread * (len(text) - 1)
    x = (W - wide) / 2
    for ch in text:
        if shadow:
            g["c"].drawString(ch, x, y + 5, font, paint((0, 0, 0), .8 * a, blur=9))
        g["c"].drawString(ch, x, y, font, paint(rgb, a))
        x += font.measureText(ch) + spread


def shade(a, rgb=(0, 0, 0)):
    g["c"].drawPaint(paint(rgb, a))                      # the whole picture, wherever the camera is


# ---------- making the pictures ----------
ap = argparse.ArgumentParser()
ap.add_argument("--timing", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--frames", default="")
ap.add_argument("--width", type=int, default=1080)
ap.add_argument("--share", default="")                     # "1/3": only every third picture, starting with the second
opt = ap.parse_args()
timing = json.loads(Path(opt.timing).read_text(encoding="utf-8"))
FPS, C = timing["fps"], timing["cues"]
SHOTS = {s["shot"]: (s["start"], s["start"] + s["frames"] / FPS) for s in timing["shots"]}
TOTAL = sum(s["frames"] for s in timing["shots"])


def render_all(shots, over=None):
    """shots: name -> function(t, seconds since the shot began, 0-1 through the shot). over(t) is drawn on top of every shot."""
    out, size = Path(opt.out), (opt.width, opt.width * 16 // 9)
    out.mkdir(parents=True, exist_ok=True)
    if not opt.frames and not opt.share:                   # three at once; each needs little memory
        jobs = [subprocess.Popen([sys.executable, "-W", "ignore", *sys.argv, "--share", f"{k}/3"]) for k in range(3)]
        sys.exit(max(j.wait() != 0 for j in jobs))
    first, step = map(int, (opt.share or "0/1").split("/"))
    surface = skia.Surface(*size)
    for f in ([int(x) for x in opt.frames.split(",")] if opt.frames else range(first, TOTAL, step)):
        path, began, t = out / f"f_{f:04d}.png", time.time(), f / FPS
        if not opt.frames and path.exists():
            continue
        name = next((k for k, (_, e) in SHOTS.items() if t < e - 1e-6), list(SHOTS)[-1])
        s, e = SHOTS[name]
        c = surface.getCanvas()
        c.save()
        c.scale(size[0] / W, size[0] / W)
        g.update(c=c, tone=1.0, dawn=0.0)
        camera()
        c.clear(skia.Color(*NIGHT))
        shots[name](t, t - s, (t - s) / (e - s))
        if over:
            over(t)
        c.restore()
        tmp = out / f"_partial_{os.getpid()}.png"
        surface.makeImageSnapshot().save(str(tmp), skia.kPNG)
        os.replace(tmp, path)
        print(f"FRAME {f} {time.time() - began:.2f}s", flush=True)
