"""One fall without a cut: an eye opens, we drop through its pupil into the sky, into the sea, and back out of the same eye.

Made to be used with a song: BEATS are seconds after the first sung word. The song is added when posting.
The eye is worked out for every pixel from textures; words, lashes and light are drawn on top. Unit of the eye: 1 = iris.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
from flat import *  # noqa: E402,F403

SERIF = skia.Typeface.MakeFromFile(str(Path(__file__).resolve().parent.parent / "fonts/DMSerifDisplay-Italic.ttf"))
LINES = timing["lines"]
DROP = LINES[-1]["end"] + .42
#        close  drain  flood  sky    sea    deep   out
BEATS = [0.0, 2.3, 4.4, 6.7, 9.3, 12.0, 14.0]
A, B, C_, D, E, F, G = (DROP + b for b in BEATS)
END = TOTAL / FPS
WORDS = [(LINES[0]["start"], "this eye", "isn't blue"), (LINES[1]["start"], "there is no blue in it", "none"), (LINES[2]["start"], "so what are you", "looking at?"),
         (A + .1, "blue eyes have", "no blue pigment"), (B, "look closer: only", "clear threads"), (C_, "white light goes in", "blue bounces back"),
         (D + .5, "a similar trick", "paints the sky"), (E + .5, "but the sea", "swallows the red"), (F, "and blue is", "what's left"),
         (G + .5, "three blues", "zero blue paint")]
CX, CY = 540, 830
PUPIL = .33

# ---------- the picture's own pixels ----------
PW, PH = opt.width, opt.width * 16 // 9
gx, gy = np.meshgrid((np.arange(PW, dtype=np.float32) + .5) * W / PW - CX, (np.arange(PH, dtype=np.float32) + .5) * W / PW - CY)
RAD, ANG = np.sqrt(gx * gx + gy * gy), np.arctan2(gy, gx)
hx, hy = (cv2.resize(a, (PW // 2, PH // 2), interpolation=cv2.INTER_AREA) for a in (gx, gy))


def smooth(a, lo=0.0, hi=1.0):
    a = np.clip((a - lo) / (hi - lo), 0, 1)
    return a * a * (3 - 2 * a)


def tile(n, m, seed, power=1.6, ax=1.0, ay=1.0, lowest=1.0):
    """Noise that repeats without a seam, from 0 to 1. ax and ay stretch it."""
    fy, fx = np.fft.fftfreq(n)[:, None] * n * ay, np.fft.rfftfreq(m)[None] * m * ax
    f = np.sqrt(fx * fx + fy * fy)
    amp = np.where(f >= lowest, 1 / np.maximum(f, .5) ** power, 0)
    a = np.fft.irfft2(np.fft.rfft2(rnd(seed).standard_normal((n, m))) * amp, (n, m))
    a = (a - a.mean()) / a.std()
    return (.5 + a * .22).clip(0, 1).astype(np.float32)


def look(tex, u, v):
    """The texture at (u, v), where 1 is once around."""
    n, m = tex.shape[:2]
    return cv2.remap(tex, (u % 1 * m).astype(np.float32), (v % 1 * n).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


# ---------- the iris: threads from the pupil to the rim, unrolled ----------
NR, NA = 700, 4096


def make_iris():
    r = np.linspace(.2, 1.1, NR, dtype=np.float32)[:, None]
    a = np.arange(NA, dtype=np.float32)[None] / NA
    warp = (tile(NR, NA, 3, 3.0, 1, 5, 3) - .5) * .022
    fine, mid = tile(NR, NA, 4, 1.25, 1, 90, 60), tile(NR, NA, 5, 1.5, 1, 46, 24)
    aa, rr = np.broadcast_to(a, (NR, NA)) + warp, np.broadcast_to((r - .2) / .9, (NR, NA)) * .999
    fine, mid = look(fine, aa, rr), look(mid, aa, rr)
    thread = (1 - np.abs(2 * mid - 1)) ** 2.2 * .62 + (1 - np.abs(2 * fine - 1)) ** 2 * .42
    holes = smooth(tile(NR, NA, 8, 2.6, 1, 11, 9), .62, .84) * smooth(r, .46, .56) * (1 - smooth(r, .80, .92))      # dark gaps between the threads
    frill = .46 + .035 * (tile(4, NA, 9, 1.0, 1, 1, 8)[:1] - .5) * 2                          # the ruffled ring near the pupil
    ring = np.exp(-((r - frill) / .035) ** 2)
    v = np.clip(thread * (1 - .75 * holes) + .34 * ring, 0, 1.25)
    relief = np.clip((np.roll(v, 3, 1) - np.roll(v, -3, 1)) * 1.1, -.5, .5)
    return np.stack([v + relief * .35, ring, holes, thread], -1).astype(np.float32)


IRIS = make_iris()
PORES = tile(1024, 1024, 21, .9, 1, 1, 14)
SOFT = tile(1024, 1024, 22, 1.9)
CLOUD = tile(1024, 1024, 31, 2.05, 1, 1.35, 2)
WATER = tile(1024, 1024, 41, 1.5, 1, 2.6, 3)


def lids(x, open_):
    """Where the upper and the lower lid are."""
    k = np.sqrt(np.clip(1 - (np.abs(x + .05 * x * x * .2) / 2.2) ** 2.1, 0, 1))
    shut = .50 * k
    return shut + (-.90 * k ** .85 - shut) * open_, shut + (.88 * k - shut) * (.35 + .65 * open_)


def eye(s, t, open_, blue, inside, turn):
    """The whole eye at s pixels per iris. blue(r) says how much colour there is; inside is what the pupil shows."""
    r = RAD / s
    pupil = PUPIL * (1 + .035 * math.sin(1.1 * t) + .05 * math.sin(.6 * t + 1))
    edge = 1.6 * W / PW / s
    stretch = .2 + .9 * np.clip((np.clip(r, pupil, 1.1) - pupil) / (1.1 - pupil) * .87 + .13, 0, 1)
    u, v_ = ANG / (2 * np.pi) + turn, np.clip((stretch - .2) / .9, 0, .998)
    q = look(IRIS, u, v_)
    v, ring, holes = q[..., 0:1], q[..., 1:2], q[..., 2:3]
    r1 = r[..., None]
    lit = .62 + .38 * smooth(-(gx * .5 + gy) / s, -1.1, .9)[..., None]                       # light from above
    deep, body, top = np.array((10, 44, 98.)), np.array((44, 132, 208.)), np.array((196, 232, 250.))
    colour_ = deep + (body - deep) * np.clip(v * 1.5, 0, 1) + (top - body) * np.clip(v * 1.5 - .72, 0, 1)
    colour_ = colour_ + np.array((34, 20, -22.)) * ring * .8
    grey = colour_ @ np.array((.25, .55, .20))
    clear = np.stack([grey * .78 + 20, grey * .76 + 17, grey * .74 + 15], -1) * (.45 + .75 * np.clip(v, 0, 1))
    k = np.asarray(blue(r), np.float32)[..., None]
    colour_ = clear + (colour_ - clear) * k
    rim = 1 - .86 * smooth(r1, .80, 1.0) ** 1.4
    colour_ = colour_ * rim * lit * 1.12 * (1 - .35 * np.exp(-((r1 - pupil) / .05) ** 2))

    white = np.array((196, 205, 214.)) * (1 - .55 * smooth(r1, 1.1, 2.3)) * (.90 + .18 * look(SOFT, gx / s * .2, gy / s * .2)[..., None]) * (1 - .30 * np.exp(-((r1 - 1.0) / .10) ** 2))
    ball = colour_ + (white - colour_) * smooth(r1, .985 - edge, 1.02 + edge)
    hole = 1 - smooth(r1, pupil - edge, pupil + edge * 1.5)
    ball = ball * (1 - hole) + (inside if inside is not None else np.array((3, 5, 9.))) * hole

    if s < 1500:
        x, y = gx / s, gy / s + .05 * gx / s
        up, low = lids(x, open_)
        ball = ball * (.30 + .70 * smooth(y - up, -.02, .50))[..., None]                       # the lid's own shadow
        light_ = np.exp(-((x + .5) ** 2 * .11 + (y + .5) ** 2 * .20))
        pores = look(PORES, x * .30, y * .30)
        skin = (.55 + .55 * light_) * (.84 + .32 * pores) * (.80 + .36 * look(SOFT, x * .13, y * .13))
        crease = up - .30 - .10 * open_
        skin = skin * (1 - .62 * np.exp(-((y - crease) / .055) ** 2) * (np.abs(x) < 2.6)) * (1 + .34 * np.exp(-((y - crease + .16) / .12) ** 2))
        skin = skin * (1 + .30 * np.exp(-((y - up + .13) / .09) ** 2)) * (1 - .42 * np.exp(-((y - low - .42) / .16) ** 2))
        skin = skin * (.16 + .84 * np.exp(-(x * x * .10 + y * y * .19)))                       # it fades into the dark
        skin = skin[..., None] * np.array((128, 86, 74.))
        rim_ = np.exp(-((y - low - .035) / .035) ** 2)[..., None] * (np.abs(x) < 2.1)[..., None] * (.25 + .75 * open_)
        skin = skin + rim_ * np.array((96, 62, 58.))
        skin = skin * (1 - .85 * np.exp(-(np.maximum(0, up - y) / .035) ** 2) * (y < up + .02) * (np.abs(x) < 2.2))[..., None]
        seen = (smooth(y - up, -edge, edge * 2) * smooth(low - y, -edge, edge * 2) * (np.abs(x) < 2.2))[..., None]
        ball = skin + (ball - skin) * seen
    return ball


LASH = rnd(7).uniform(0, 1, (150, 5))


def lashes(s, open_, t):
    """Upper lashes sweep up when the eye is open and down when it is shut."""
    c = g["c"]
    c.save()
    c.translate(CX, CY)
    c.skew(0, -.05)
    c.scale(s, s)
    for i, q in enumerate(LASH):
        upper = i < 104
        if not upper and s > 620:
            continue
        x = -2.06 + 4.12 * (i + q[0]) / 104 if upper else -1.9 + 3.8 * (i - 104 + q[0]) / 46
        up, low = (float(v) for v in lids(np.array(x), open_))
        y, lean = up if upper else low + .03, .20 * x + .16 * (q[1] - .5)
        long = (.34 + .22 * q[2]) * (1 - .30 * abs(x / 2.1) ** 3) if upper else .12 + .10 * q[2]
        rise = (1.5 * open_ - .75) if upper else -.9                                          # + is up
        x1, y1 = x + lean * .55, y + (.16 * long if upper else .3 * long)
        x2, y2 = x + lean * 1.5, y - long * rise
        w_ = (.019 if upper else .009) * (.7 + .6 * q[3])
        p = skia.Path()
        p.moveTo(x - w_, y)
        p.quadTo(x1 - w_ * .6, y1, x2, y2)
        p.quadTo(x1 + w_ * .6, y1, x + w_, y)
        p.close()
        c.drawPath(p, paint((9, 7, 9), .95))
    c.restore()


def shine(s, t, a):
    """A window reflected in the wet eye."""
    if a < .02:
        return
    c = g["c"]
    c.save()
    c.translate(CX - .30 * s + 5 * math.sin(.8 * t), CY - .34 * s)
    c.rotate(-8)
    c.scale(s, s)
    for x0, y0, x1, y1 in ((-.145, -.15, -.012, -.01), (.012, -.15, .135, -.01), (-.14, .012, -.012, .13), (.012, .012, .13, .125)):
        c.drawRoundRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), .018, .018, paint((236, 246, 255), .88 * a, blur=.006))
    c.drawCircle(.72, .86, .05, paint((220, 236, 255), .45 * a, blur=.02))
    c.restore()


# ---------- what is behind the pupil ----------
def sky_world(t):
    """Flying forward through clouds: every layer grows and is replaced by the next."""
    total, lightside = np.zeros_like(hx), np.zeros_like(hx)
    for k in range(4):
        z = ((t - D) * .34 + k / 4) % 1
        scale_ = .00125 * 2.0 ** (-2.6 * z)
        w_ = math.sin(math.pi * z) ** 1.2
        u, v = hx * scale_ + .27 * k + .1, (hy - 120) * scale_ + .41 * k
        a_ = smooth(look(CLOUD, u, v), .46, .92) * w_
        b_ = smooth(look(CLOUD, u - .014, v - .024), .46, .92) * w_
        lightside += np.clip(a_ - b_, -1, 1) * .6
        total = total + a_ * (1 - total)
    far = np.sqrt((hx - 60) ** 2 + (hy + 260) ** 2)
    k = smooth(hy, -900, 1100)[..., None]
    col = np.array((16, 74, 176.)) * (1 - k) + np.array((120, 190, 242.)) * k
    col = col + np.array((255, 246, 220.)) * (.60 * np.exp(-(far / 210) ** 2) + .24 * np.exp(-far / 420))[..., None]
    white = np.array((250, 250, 253.)) * (.88 + .17 * np.tanh(1.6 * lightside))[..., None]
    col = col + (white - col) * (total * .94)[..., None]
    return cv2.resize(col.astype(np.float32), (PW, PH), interpolation=cv2.INTER_LINEAR)


def sea_world(t):
    """Under water, sinking. Light comes down in moving shafts."""
    sink = ease(t, E, F + 1.4)
    y = hy + CY
    depth = np.clip(y / 1920 * .60 + .95 * sink - .25, 0, 1.4)[..., None]
    col = np.array((96, 214, 232.)) * np.exp(-3.4 * depth * np.array((1.9, .95, .55))) + np.array((2, 12, 34.))
    a_ = np.arctan2(hx - 60, y + 620)
    rays = look(WATER, a_ * .55 + .012 * t, np.full_like(a_, .2) + .035 * t) * .6 + look(WATER, a_ * 1.3 - .02 * t, np.full_like(a_, .6) + .05 * t) * .4
    rays = smooth(rays, .50, .82) * np.exp(-np.maximum(y, 0) / 1150) * (1 - .55 * sink)
    col = col + rays[..., None] * np.array((92, 158, 168.))
    top = smooth(look(WATER, hx * .0009, (y + 200) * .004 + .1 * t), .45, .75) * np.exp(-np.maximum(y, 0) / 120) * (1 - ease(t, E + .6, E + 2.2))
    col = col + top[..., None] * np.array((150, 190, 190.))
    return cv2.resize(col.astype(np.float32), (PW, PH), interpolation=cv2.INTER_LINEAR)


def waterline(t, x):
    """The surface rises past us as we go under."""
    k = ease(t, E - .15, E + .85)
    return 2150 - 2500 * k + (38 * np.sin(x / 150 + 3 * t) + 20 * np.sin(x / 61 - 5 * t)) * math.sin(math.pi * k)


def behind(t):
    if t < D - .2:
        return None
    if t < E - .15:
        return sky_world(t)
    sea = sea_world(t)
    if t > E + .85:
        return sea
    under = smooth(gy + CY - waterline(t, gx), -3, 3)[..., None]
    foam = np.exp(-np.abs(gy + CY - waterline(t, gx)) / 16)[..., None]
    sky_ = sky_world(t)
    return sky_ + (sea - sky_) * under + foam * 130


# ---------- light and colour that travel ----------
SPARK = rnd(12).uniform(0, 1, (150, 5))
BEAMS = [((255, 52, 48), 250, 520), ((255, 140, 40), 395, 720), ((255, 222, 70), 540, 930), ((70, 224, 120), 685, 1170), ((60, 140, 255), 830, 2300)]


def add(rgb, a, blur=0):
    p = paint(rgb, a, blur=blur)
    p.setBlendMode(skia.BlendMode.kPlus)
    return p


def sparks(t, s):
    """White light falls in; blue light comes back out."""
    c = g["c"]
    for q in SPARK:
        u = (t - C_ + .35) - 1.5 * q[1]
        if not 0 < u < .95:
            continue
        way, r_hit = 2 * math.pi * q[0], (.44 + .42 * q[2]) * s
        if u < .42:
            k = u / .42
            r, rgb, a = 1250 + (r_hit - 1250) * k, (255, 255, 246), .85
            r2 = r + 150 * (1 - .4 * k)
        else:
            k = (u - .42) / .53
            way += (q[3] - .5) * 1.5 * k
            r, rgb, a = r_hit + 820 * k, (70, 160, 255), .95 * (1 - k)
            r2 = r - 90
        x, y = math.cos(way), math.sin(way)
        p = add(rgb, a, 2)
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeWidth(4 + 4 * q[4])
        c.drawLine(CX + x * r, CY + y * r, CX + x * r2, CY + y * r2, p)
        if .36 < u < .56:
            c.drawCircle(CX + x * r_hit, CY + y * r_hit, 26, add((120, 190, 255), .8 * (1 - abs(u - .46) / .10), 9))


def beams(t):
    """Every colour of sunlight sinks until the water has swallowed it."""
    c = g["c"]
    a = ease(t, E + .55, E + 1.0) * (1 - ease(t, G - .5, G + .1))
    if a < .02:
        return
    for i, (rgb, x, deep) in enumerate(BEAMS):
        y1 = 2100 * ease(t, E + .6, E + 2.0)
        y1 = min(deep, y1)
        gone = 1 if i == 4 else 1 - ease(t, F - .5 + .12 * i, F + .2 + .12 * i)
        if y1 < 20 or gone < .02:
            continue
        sway = 9 * math.sin(1.3 * t + i)
        for wide, k, blur in ((116, .26, 26), (58, .62, 9), (16, .55, 4)):
            p = paint()
            p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, -60), skia.Point(0, y1)], [colour(rgb, k * a * gone), colour(rgb, k * a * gone), colour(rgb, 0)], [0, .62 if i < 4 else .9, 1]))
            p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
            p.setBlendMode(skia.BlendMode.kPlus)
            c.drawRect(skia.Rect.MakeLTRB(x - wide / 2 + sway, -80, x + wide / 2 + sway, y1), p)
    for q in SPARK[:70]:                                          # bubbles
        y = (q[1] * 2100 - (t - E) * (170 + 260 * q[2])) % 2100
        r = 3 + 11 * q[3] ** 2
        x = q[0] * 1080 + 14 * math.sin(2 * t + 9 * q[4])
        c.drawCircle(x, y, r, paint((210, 242, 255), .45 * a, stroke=2))
        c.drawCircle(x - r * .3, y - r * .3, r * .25, paint((255, 255, 255), .7 * a))


# ---------- words ----------
def words_(t):
    for i, (when, small, big) in enumerate(WORDS):
        end = WORDS[i + 1][0] if i + 1 < len(WORDS) else END + 9
        a, out = t - when, ease(t, end - .22, end)
        if a < 0 or t >= end:
            continue
        for s_, y, size, wait in ((small, 1326, 74, 0.0), (big, 1478, 158, .16)):
            font = skia.Font(SERIF, size)
            size *= min(1, 940 / font.measureText(s_))
            font = skia.Font(SERIF, size)
            x = 540 - font.measureText(s_) / 2
            for j, w in enumerate(s_.split(" ")):                  # word by word, out of a blur
                k = ease(a - wait - .11 * j, 0, .34) * (1 - out)
                if k > .01:
                    yy, soft = y + 26 * (1 - k) - 14 * out, 12 * (1 - k)
                    g["c"].drawString(w, x, yy + 3, font, paint((0, 6, 18), .62 * k, blur=15))
                    g["c"].drawString(w, x, yy + 2, font, paint((0, 6, 18), .50 * k, blur=4))
                    g["c"].drawString(w, x, yy, font, paint((255, 252, 244), k, blur=soft if soft > .4 else 0))
                x += font.measureText(w + " ")


# ---------- the fall ----------
def size_of(t):
    """Pixels per iris: how close we are. Everything moves by factors, so it feels like one even fall."""
    pts = [(0, 236), (A - .2, 276), (A + 1.5, 900), (B, 1000), (D - .35, 1240), (D + 1.15, 9000), (G - .1, 9000), (G + 1.5, 262), (END, 236)]
    for (t0, s0), (t1, s1) in zip(pts, pts[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            k = k * k * (3 - 2 * k) if s1 / s0 > 1.6 or s0 / s1 > 1.6 else k
            return s0 * (s1 / s0) ** k
    return pts[-1][1]


def lid(t):
    shut = lambda at_, q=.13: max(0.0, 1 - abs(t - at_) / q)                                  # noqa: E731
    o = ease(t, .10, .62) * (1 - ease(t, END - .42, END - .12))
    return o * (1 - .96 * ease(shut(LINES[1]["start"] - .12)))


def show(t, u, x):
    c, s = g["c"], size_of(t)
    o = lid(t)
    gone = 3.2 * ease(t, B - .1, B + 1.0)                          # colour leaves from the pupil outwards
    back = 3.2 * ease(t, C_ + .25, C_ + 1.7)

    def blue(r):
        return np.clip(1 - .97 * smooth(gone - r, 0, .5) + .97 * smooth(back - r, 0, .5), 0, 1.0)

    deep = behind(t)
    if s > 6500:
        img = deep
    else:
        inside = deep
        if deep is not None:
            k = ease(t, D - .2, D + .35) if t < F else 1 - ease(t, G + .55, G + 1.25)
            inside = np.array((3, 5, 9.)) * (1 - k) + deep * k
        img = eye(s, t, o, blue, inside, .012 * t + .05 * ease(t, A, D))
    dark = 1 - .30 * smooth(RAD, 620, 1250)[..., None]
    img = np.clip(img * dark + (rnd(int(t * FPS)).standard_normal((PH, PW, 1)).astype(np.float32) * 2.2), 0, 255).astype(np.uint8)
    pic = skia.Image.fromarray(np.dstack([img, np.full((PH, PW), 255, np.uint8)]).copy(), colorType=skia.kRGBA_8888_ColorType)
    c.drawImageRect(pic, skia.Rect.MakeWH(W, PH * W / PW), skia.SamplingOptions(skia.FilterMode.kLinear))
    if s < 1500:
        shine(s, t, o * (1 - .55 * ease(t, A, A + 1.5)) if t < D else ease(t, G + .8, G + 1.4) * o)
        lashes(s, o, t)
    if C_ - .4 < t < C_ + 2.3:
        sparks(t, s)
    if t > E:
        beams(t)
    words_(t)


render_all({"show": show})
