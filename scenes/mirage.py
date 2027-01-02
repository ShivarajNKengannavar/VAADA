"""The water on a hot road is the sky: a poster desert in which the heat really bends the picture.

Made to be used with a song: BEATS are seconds after the first sung word. Everything is drawn flat on a picture of its own,
and that picture is then bent, row by row, like hot air does. A stronger bend melts one scene into the next: there are no cuts.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
from flat import *  # noqa: E402,F403

LINES = timing["lines"]
DROP = LINES[-1]["end"] + .42
#        chase  none  sky  bend  brain  flip  home
BEATS = [0.0, 2.6, 4.9, 7.4, 10.6, 12.8, 15.4]
A, B, K, D, M, F, H_ = (DROP + b for b in BEATS)
END = TOTAL / FPS
WORDS = [(LINES[0]["start"], "THAT PUDDLE ON", "A HOT ROAD?"), (LINES[1]["start"], "IT", "ISN'T THERE"), (LINES[2]["start"], "GO ON", "CHASE IT"),
         (A + .1, "YOU NEVER", "REACH IT"), (B, "BECAUSE THERE IS", "NO WATER"), (K, "YOU ARE LOOKING AT", "THE SKY"),
         (D + .3, "HOT AIR", "BENDS LIGHT"), (M, "SO YOUR BRAIN SAYS", "WATER"), (F + .1, "BUT IT'S THE SKY", "UPSIDE DOWN"), (H_ + .2, "NOT WATER", "JUST HEAT")]
PW, PH = opt.width, opt.width * 16 // 9
Z = W / PW
mx, my = np.meshgrid(np.arange(PW, dtype=np.float32), np.arange(PH, dtype=np.float32))
HOR = 1020                                                       # the horizon
INK, MILK = (58, 14, 52), (255, 244, 222)
SKYC = [(58, 30, 120), (196, 46, 128), (255, 104, 84), (255, 178, 74), (255, 224, 130)]
NOON = [(18, 110, 190), (60, 168, 220), (140, 214, 232), (214, 238, 226), (250, 244, 214)]
MESAS = [[(-700 + 52 * i, h) for i, h in enumerate(np.repeat(rnd(s).choice([.12, .22, .55, .82, 1.0, .9, .3], 16), 3) * high + 9 * rnd(s + 9).uniform(-1, 1, 48))] for s, high in ((3, 150), (8, 96))]
PAPERY = rnd(5).standard_normal((PH, PW)).astype(np.float32)
DOTS = ((np.sin(mx * Z * .42) * np.sin(my * Z * .42)) * .5 + .5).astype(np.float32)   # the dots of a printed poster


def smooth(x, lo=0.0, hi=1.0):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def pal(t):
    """From sunset to a white-hot noon and back."""
    k = ease(t, K - .5, K + .6) * (1 - ease(t, H_ - .3, H_ + .8))
    return [mix(a, b, k) for a, b in zip(SKYC, NOON)], k


def skyline(c, t, y0, flip=False, a=1.0):
    """Sky, sun and mesas above y0; flipped, the same thing hangs below it, as in a mirage."""
    cols, k = pal(t)
    s = -1 if flip else 1
    c.save()
    c.translate(540, y0)
    c.scale(1, s)
    c.drawRect(skia.Rect.MakeLTRB(-1400, -1500, 1400, 2), fade_paint((0, -1050), (0, 0), [(*q, a) for q in cols], [0, .34, .62, .84, 1]))
    sun_y, r = -300 + 20 * k, 168
    halo(0, sun_y, 620, MILK, .50 * a)
    c.drawCircle(0, sun_y, r + 10 * math.sin(2 * t), paint(mix((255, 236, 150), (255, 255, 246), k), a))
    for i in range(4):                                            # thin clouds
        y = -620 + 120 * i + 16 * math.sin(.4 * t + i)
        x = ((i * 530 + 26 * t * (1 + .3 * i)) % 1700) - 850
        c.drawRoundRect(skia.Rect.MakeXYWH(x - 190, y, 380, 15), 8, 8, paint(MILK, .46 * a))
        c.drawRoundRect(skia.Rect.MakeXYWH(x - 90, y + 21, 300, 10), 5, 5, paint(MILK, .32 * a))
    for m, (dx, rgb) in zip(MESAS, ((0, mix(cols[1], (120, 40, 110), .45)), (160, mix(cols[1], INK, .62)))):
        pts = [(-1400, 3), *[(x + dx * 1.0, -max(2, h)) for x, h in m], (1900, 3)]
        c.drawPath(poly(pts), paint(rgb, a))
    c.restore()


def spot(z, x):
    """Where a point on the ground is in the picture: z from 0 (here) to 1 (horizon), x in road widths."""
    k = 1 / (1 + 16 * z)
    return 540 + x * 620 * k, HOR + (1960 - HOR) * k, k


def cactus(c, x, y, s, rgb):
    for pts, w_ in (([(0, 0), (0, -190)], 44), ([(0, -70), (-66, -78), (-70, -140)], 28), ([(0, -100), (60, -106), (64, -168)], 26)):
        c.drawPath(curve([(x + p[0] * s, y + p[1] * s) for p in pts]), paint(rgb, stroke=w_ * s))


def truck(c, x, y, s, flip=False, a=1.0):
    c.save()
    c.translate(x, y)
    c.scale(s, -s if flip else s)
    c.drawRoundRect(skia.Rect.MakeLTRB(-74, -150, 74, -26), 12, 12, paint((238, 66, 74), a))
    c.drawRoundRect(skia.Rect.MakeLTRB(-60, -138, 60, -84), 8, 8, paint((70, 30, 82), a))
    c.drawRect(skia.Rect.MakeLTRB(-78, -52, 78, -24), paint(mix((238, 66, 74), INK, .4), a))
    for sx in (-1, 1):
        c.drawRect(skia.Rect.MakeLTRB(sx * 50 - 17, -26, sx * 50 + 17, 0), paint(INK, a))
        c.drawCircle(sx * 52, -66, 12, paint((255, 250, 214), a))
        halo(sx * 52, -66, 52, (255, 246, 190), .7 * a)
    c.restore()


def gone_by(t):
    """How far we have driven: faster while chasing, then we stop and bend down."""
    return 1.1 * t + 3.2 * ease(t, A - .6, A + 1.6) + 1.6 * max(0, min(t, K) - A) + 1.4 * max(0, t - H_)


def drive(c, t):
    cols, k = pal(t)
    skyline(c, t, HOR)
    sand, sand2 = mix((226, 112, 70), (238, 190, 120), k), mix((150, 52, 84), (206, 140, 92), k)
    c.drawRect(skia.Rect.MakeLTRB(-400, HOR, 1480, 2100), fade_paint((0, HOR), (0, 1960), [mix(sand, cols[4], .35), sand, sand2], [0, .25, 1]))
    far = gone_by(t)
    for i in range(46, -1, -1):                                   # bands of sand that come towards us
        z = ((i - far * 1.6) % 47) / 47
        if i % 2:
            _, y0, _ = spot(z ** 1.6, 0)
            _, y1, _ = spot((z + .008) ** 1.6, 0)
            c.drawRect(skia.Rect.MakeLTRB(-400, y1, 1480, y0), paint(mix(sand, sand2, .55), .35))
    road = mix((74, 32, 82), (112, 92, 112), k)
    c.drawPath(poly([(538, HOR), (542, HOR), (1220, 1990), (-140, 1990)]), paint(road))
    for sx in (-1, 1):
        c.drawPath(poly([(540 + sx * 2, HOR), (540 + sx * 3, HOR), (540 + sx * 650, 1990), (540 + sx * 600, 1990)]), paint(MILK, .85))
    for i in range(24):                                           # the dashes of the middle line
        z0 = ((i - far * 3) % 24) / 24
        x0, y0, k0 = spot(z0 ** 1.8, 0)
        x1, y1, k1 = spot((z0 + .020) ** 1.8, 0)
        if y0 < HOR + 8:
            continue
        c.drawPath(poly([(x0 - 15 * k0, y0), (x0 + 15 * k0, y0), (x1 + 15 * k1, y1), (x1 - 15 * k1, y1)]), paint((255, 206, 84)))

    near = ease(t, B - .3, K + .3) * (1 - ease(t, H_ - .2, H_ + .6))           # we bend down to the road, and it grows
    y, h_, w_ = HOR + 52 + 105 * near, 26 + 150 * near, 190 + 560 * near
    c.save()                                                      # the puddle: a piece of sky, upside down
    edge = [(540 + w_ * math.cos(q) * (1 + .05 * math.sin(5 * q + 3 * t)), y + h_ * math.sin(q) * (1 + .10 * math.sin(3 * q - 4 * t))) for q in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    c.clipPath(curve(edge, True), skia.ClipOp.kIntersect, True)
    skyline(c, t, y - h_ * .55, flip=True)
    c.drawRect(skia.Rect.MakeLTRB(-400, y - 400, 1480, y + 400), paint(MILK, .14))
    s = .34 + .62 * near
    ty = HOR + 20 + 46 * near
    truck(c, 540 - 30 * s, y - h_ * .55, s, flip=True, a=.85)
    c.restore()
    c.drawPath(curve(edge, True), paint(MILK, .75, stroke=3 + 3 * near))
    for i in range(7):
        q = (i / 7 + .13 * t) % 1
        c.drawLine(540 - w_ * .7 * math.sin(3.1 * i), y - h_ * .8 + 1.6 * h_ * q, 540 - w_ * .7 * math.sin(3.1 * i) + 90 + 90 * near, y - h_ * .8 + 1.6 * h_ * q, paint(MILK, .55 * math.sin(math.pi * q), stroke=2 + 3 * near))
    truck(c, 540 - 30 * s, min(ty, y - h_ * .55), s)
    for i in range(12, -1, -1):                                   # cacti fly past
        z = ((i * 1.0 - far * 1.5) % 13) / 13
        sx = 1 if i % 2 else -1
        x, y_, k0 = spot(z ** 1.7, sx * (1.75 + .5 * ((i * 7) % 5) / 5))
        if k0 > .13:
            cactus(c, x, y_, 3.0 * k0, mix(mix((44, 96, 84), (26, 60, 74), .4), sand, 1 - min(1, 3.4 * k0)))


def path_of(p):
    """The bent way of the light, from the sky down to the hot air and up to the eye."""
    x = 1120 - 900 * p
    v = (p - .56) / .56
    return x, 1296 - 560 * (1 - abs(p - .56) / .56 * 0) * 0 - (760 * max(0, -v) ** 2.0 + 235 * max(0, v / .785) ** 2.0)


def diagram(c, t):
    """From the side: layers of air, and one ray of light that never touches the road."""
    c.drawRect(skia.Rect.MakeLTRB(-300, -100, 1400, 2100), fade_paint((0, 0), (0, 1330), [(18, 110, 190), (74, 180, 222), (160, 222, 226), (255, 214, 120), (255, 132, 66), (236, 54, 62)], [0, .38, .62, .80, .91, 1]))
    for i in range(7):                                            # the air, layer by layer, the hottest at the bottom
        y = 1290 - 70 * i
        pts = [(x, y + (17 - 1.6 * i) * math.sin(x / (72 + 9 * i) + (5.5 - .5 * i) * t + i)) for x in range(-60, 1160, 30)]
        c.drawPath(curve(pts), paint(MILK, .50 - .055 * i, stroke=6 - .5 * i))
    c.drawRect(skia.Rect.MakeLTRB(-300, 1330, 1400, 2100), fade_paint((0, 1330), (0, 1950), [(84, 34, 84), (40, 14, 48)]))
    c.drawRect(skia.Rect.MakeLTRB(-300, 1330, 1400, 1344), paint((255, 206, 84)))
    c.save()                                                      # a car, seen from the side
    c.translate(168, 1330)
    c.drawPath(curve([(-190, -40), (-184, -128), (-104, -140), (-62, -226), (66, -230), (118, -146), (196, -128), (206, -44)], False), paint((238, 66, 74)))
    c.drawPath(poly([(-190, -40), (206, -44), (196, -128), (-184, -128)]), paint((238, 66, 74)))
    c.drawPath(curve([(-84, -142), (-50, -210), (58, -214), (98, -144)]), paint((208, 240, 240)))
    c.drawRect(skia.Rect.MakeLTRB(2, -214, 12, -142), paint((238, 66, 74)))
    for x in (-112, 128):
        c.drawCircle(x, -36, 46, paint(INK))
        c.drawCircle(x, -36, 20, paint(MILK))
    c.restore()
    eye_ = path_of(1.0)
    go = ease(t, D + .5, D + 1.9)
    pts = [path_of(p) for p in np.linspace(0, max(.01, go), 70)]
    line = curve(pts)
    for w_, a_ in ((46, .22), (24, .45), (10, 1.0)):
        c.drawPath(line, paint(MILK, a_, stroke=w_))
    for i in range(6):                                            # pulses that run along it
        p = (i / 6 + .55 * t) % 1
        if p < go:
            x, y = path_of(p)
            c.drawCircle(x, y, 15, paint((30, 128, 214)))
            c.drawCircle(x, y, 7, paint(MILK))
    halo(*pts[-1], 90, MILK, .9 * (go < 1))
    seen = ease(t, D + 2.1, M - .1)
    if go >= 1:
        c.drawCircle(*eye_, 21, paint(MILK))
        c.drawCircle(*eye_, 10, paint(INK))
    if seen > .01:                                                # the brain draws a straight line down to the road
        x1, y1 = eye_[0] + 560 * seen, eye_[1] + (1330 - eye_[1]) * seen
        p = paint(INK, .95, stroke=7)
        p.setPathEffect(skia.DashPathEffect.Make([22, 16], 0))
        c.drawLine(*eye_, x1, y1, p)
        k = ease(t, M - .4, M + .2)
        c.drawOval(skia.Rect.MakeLTRB(780 - 200 * k, 1340 - 18 * k, 780 + 200 * k, 1340 + 20 * k), paint((60, 176, 232), k))
        c.drawOval(skia.Rect.MakeLTRB(740 - 90 * k, 1334 - 5 * k, 740 + 90 * k, 1334 + 5 * k), paint(MILK, .8 * k))


def words_(c, t):
    for i, (when, small, big) in enumerate(WORDS):
        end = WORDS[i + 1][0] if i + 1 < len(WORDS) else END + 9
        a = t - when
        if a < 0 or t >= end:
            continue
        out = ease(t, end - .15, end)
        for s_, y, size, wait in ((small, 250, 66, 0), (big, 440, 190, .10)):
            font = skia.Font(FONT, size)
            fit = min(1, 940 / font.measureText(s_))
            font = skia.Font(FONT, size * fit)
            k = ease(a - wait, 0, .24)
            if k < .02:
                continue
            y = y - 190 * .44 * (1 - fit) * (s_ is big)
            c.save()                                              # it drips in like something hot
            c.translate(540, y)
            c.scale(1, (.25 + .75 * k) * (1 + .5 * out))
            x = -font.measureText(s_) / 2
            al = k * (1 - out)
            if s_ is big:
                for q in range(9, 0, -1):
                    c.drawString(s_, x + 1.5 * q, 1.5 * q, font, paint(mix((214, 40, 104), INK, q / 12), al))
            else:
                c.drawString(s_, x + 4, 4, font, paint(INK, .8 * al))
            c.drawString(s_, x, 0, font, paint(MILK if s_ is big else (255, 232, 150), al))
            c.restore()


SURF = skia.Surface(PW, PH)


def picture(draw_it, t, spin=0.0, zoom=1.0):
    c = SURF.getCanvas()
    c.save()
    c.scale(1 / Z, 1 / Z)
    c.clear(skia.Color(*INK))
    c.translate(540, 960)
    c.rotate(spin)
    c.scale(zoom, zoom)
    c.translate(-540, -960)
    g["c"] = c
    draw_it(c, t)
    c.restore()
    return SURF.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3].astype(np.float32)


def melt(t, at, wide=.42):
    return math.exp(-((t - at) / wide) ** 2 * 3)


def show(t, u, x):
    real = g["c"]
    to_d, to_h = ease(t, D - .22, D + .22), ease(t, F - .28, F + .20)
    spin = 180 * ease(t, F + .05, F + 1.15) + 180 * ease(t, H_ - .75, H_ + .35)
    zoom = 1.02 + .55 * math.sin(math.radians(spin % 180)) ** 1.0 * (0 < spin < 360)
    if to_d <= 0 or to_h >= 1:
        img = picture(drive, t, spin, zoom)
    elif 0 < to_d < 1:
        img = picture(drive, t) * (1 - to_d) + picture(diagram, t) * to_d
    elif to_h > 0:
        img = picture(diagram, t) * (1 - to_h) + picture(drive, t, spin, zoom) * to_h
    else:
        img = picture(diagram, t, 0, 1 + .04 * ease(t, D, F))
    hot = melt(t, D) + melt(t, F - .04) + .55 * melt(t, A, .3) + .35 * melt(t, K, .4)
    yy = my * Z
    flat_ = np.exp(-((yy - HOR - 40) / 190) ** 2) * (1 if spin % 180 < 2 else .4) * (to_d <= 0 or to_h >= 1)      # air shimmers most just above the road
    amp = (4.5 * flat_ + 1.2 + 58 * hot) / Z
    bend = (np.sin(yy / 23 + 9 * t) + .6 * np.sin(yy / 11.3 - 13 * t) + .5 * np.sin(yy / 61 + 5 * t + mx * Z / 210)) * amp
    lift = (np.sin(mx * Z / 90 + 7 * t) * (.25 * amp + 26 * hot / Z))
    img = cv2.remap(img, mx + bend, my + lift.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    lum = img.mean(-1, keepdims=True) / 255
    img = img * (1 - .10 * (DOTS[..., None] > lum * .9 + .16)) + PAPERY[..., None] * 4.5                         # printed on paper
    img = np.clip(img, 0, 255).astype(np.uint8)
    pic = skia.Image.fromarray(np.dstack([img, np.full((PH, PW), 255, np.uint8)]).copy(), colorType=skia.kRGBA_8888_ColorType)
    g["c"] = real
    real.drawImageRect(pic, skia.Rect.MakeWH(W, PH * Z), skia.SamplingOptions(skia.FilterMode.kLinear))
    words_(real, t)


render_all({"show": show})
