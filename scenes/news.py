"""VAADA NEWS: our reporter Vee interviews things that never get asked. One studio, many guests.

An episode is only a story file: who says what, in which mood, with which picture card. The guest is the part of the
file name after "news_". Mouths follow the recorded voice. To add a guest, write one function and add it to GUESTS.
"""
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import flat  # noqa: E402
from flat import *  # noqa: E402,F403

KEY = Path(opt.timing).resolve().parent.name.replace("news_", "")
STORY = json.loads((Path(__file__).resolve().parent.parent / f"stories/news_{KEY}.json").read_text(encoding="utf-8"))
LINES = timing["lines"]
INK, WHITE, YELLOW = (38, 24, 26), (252, 248, 238), (255, 206, 60)
TOP = 1420                                                 # the top of the counter the guest sits on

# wall, lower wall, counter, accent
SETS = {"mosquito": ((74, 84, 140), (58, 64, 112), (122, 84, 92), (250, 200, 120)),
        "roach": ((246, 214, 150), (226, 168, 106), (150, 84, 62), (214, 66, 52)),
        "onion": ((190, 226, 206), (112, 180, 150), (176, 108, 66), (240, 130, 60)),
        "goldfish": ((250, 200, 180), (232, 146, 132), (128, 84, 110), (70, 150, 190)),
        "battery": ((176, 198, 236), (122, 150, 206), (104, 84, 124), (250, 120, 110))}
WALL, LOW, COUNTER, ACCENT = SETS[KEY]


def voice_level():
    """How loud the voice is in every picture, 0-1."""
    with wave.open(str(Path(opt.timing).with_name("voice.wav"))) as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    n = sr // FPS
    x = np.pad(x, (0, n * (TOTAL + 3) - len(x))) if len(x) < n * (TOTAL + 3) else x
    level = np.array([np.sqrt(np.mean(x[k * n:(k + 1) * n] ** 2)) for k in range(TOTAL + 2)])
    return np.clip(level / np.percentile(level[level > .01], 85), 0, 1.15) ** .7


LEVEL = voice_level()


def ink(path, fill, edge=7.0, a=1.0):
    shape(path, fill, edge, a, INK, 1)


def line(points, rgb=INK, wide=7.0, a=1.0):
    g["c"].drawPath(curve(points), paint(rgb, a, stroke=wide))


def arm(points, wide, fill, edge=7.0):
    p = curve(points)
    g["c"].drawPath(p, paint(INK, stroke=wide + 2 * edge))
    g["c"].drawPath(p, paint(fill, stroke=wide))


def box_(x0, y0, x1, y1, r=18):
    return skia.Path.RRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), r, r)


def text(s, x, y, size, rgb=INK, a=1.0):
    font = skia.Font(FONT, size)
    g["c"].drawString(s, x - font.measureText(s) / 2, y, font, paint(rgb, a))


def since(name, t, default=-1.0):
    return t - C[name] if name in C and t >= C[name] else default


def pop_in(k):
    """0-1 with a little bounce past 1."""
    k = min(1, max(0, k))
    return 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2 if k else 0


# ---------- faces ----------
# lids: how far closed (top), brow: slope (+ is angry) and height, pupil size, mouth curve (+ smiles), tears
MOODS = {"flat": (.34, 0, 0, 1.0, 0, 0), "smug": (.46, 6, -4, 1.0, .8, 0), "angry": (.22, 20, 8, .85, -.5, 0), "sad": (.26, -18, -8, 1.15, -.8, 0),
         "shock": (0, -6, -30, .55, -.1, 0), "happy": (.05, -4, -14, 1.15, 1, 0), "evil": (.40, 22, 8, .7, 1, 0), "cry": (.30, -22, -10, 1.2, -1, 1)}


def blend(a, b, k):
    return tuple(p + (q - p) * k for p, q in zip(MOODS[a], MOODS[b]))


def eyes(x, y, r, gap, mood, look=(0, 0), blink=0.0, brow=INK, lid=(230, 180, 150), white=WHITE, t=0.0, thick=7.0):
    top, slope, high, pupil, _, tears = mood
    top = max(top, blink)
    c = g["c"]
    for side in (-1, 1):
        ex = x + side * gap
        ball = oval(ex, y, r, r * 1.12)
        c.drawPath(ball, paint(white))
        c.save()
        c.clipPath(ball, True)
        c.drawCircle(ex + look[0] * r * .42, y + look[1] * r * .42, r * .44 * pupil, paint(INK))
        c.drawCircle(ex + look[0] * r * .42 + r * .14, y + look[1] * r * .42 - r * .16, r * .13, paint((255, 255, 255)))
        edge = y - r * 1.2 + top * r * 2.4
        tilt = side * slope * .012 * r
        if top > .02:
            c.drawPath(poly([(ex - r * 1.3, y - r * 2), (ex + r * 1.3, y - r * 2), (ex + r * 1.3, edge - tilt), (ex - r * 1.3, edge + tilt)]), paint(lid))
            c.drawLine(ex - r * 1.3, edge + tilt, ex + r * 1.3, edge - tilt, paint(INK, stroke=thick * .8))
        c.restore()
        c.drawPath(ball, paint(INK, stroke=thick))
        by = y - r * 1.42 + high * r / 46
        line([(ex - r * .85, by + side * slope * r / 46), (ex, by - r * .15), (ex + r * .85, by - side * slope * r / 46)], brow, r * .26)
        if tears:
            for k in range(2):
                q = (t * .9 + .5 * k + .2 * side) % 1
                c.drawPath(curve([(ex + side * r * .5, y + r * (1.0 + 1.9 * q)), (ex + side * r * .5 - r * .17, y + r * (1.38 + 1.9 * q)), (ex + side * r * .5, y + r * (1.55 + 1.9 * q)), (ex + side * r * .5 + r * .17, y + r * (1.38 + 1.9 * q))], True), paint((120, 196, 246), 1 - q * .6))


def mouth(x, y, w, opened, smile, thick=7.0, inside=(110, 26, 34), teeth=True):
    """A line that opens with the voice."""
    lift = smile * w * .20
    if opened < .10:
        line([(x - w / 2, y - lift), (x, y + lift * .8), (x + w / 2, y - lift)], INK, thick)
        return
    h = w * (.16 + .50 * opened)
    wide = w * (.5 - .07 * opened)
    p = curve([(x - wide, y - lift * .6), (x, y - h * .22 + lift * .3), (x + wide, y - lift * .6), (x + wide * .62, y + h * .62), (x, y + h * .86), (x - wide * .62, y + h * .62)], True)
    c = g["c"]
    c.drawPath(p, paint(inside))
    c.save()
    c.clipPath(p, True)
    if teeth:
        c.drawRect(skia.Rect.MakeLTRB(x - w, y - h, x + w, y + h * .08), paint(WHITE))
    c.drawPath(oval(x, y + h * .92, wide * .6, h * .36), paint((232, 104, 104)))
    c.restore()
    c.drawPath(p, paint(INK, stroke=thick))


# ---------- Vee, the reporter ----------
SKIN_, HAIR, BLAZER, SHIRT = (214, 154, 116), (52, 32, 44), (238, 168, 44), (250, 246, 236)


def vee(x, y, t, talk, mood, look, blink, reach=0.0, shake=0.0):
    """Waist up; (x, y) is where the neck meets the collar. reach 0-1 moves the microphone towards the guest."""
    c = g["c"]
    bob = 5 * math.sin(2.1 * t) + 7 * talk
    with at(x, y):
        ink(curve([(-235, 760), (-236, 330), (-204, 130), (-110, 52), (0, 34), (110, 52), (204, 130), (236, 330), (235, 760)], True), BLAZER)
        ink(poly([(-58, 40), (58, 40), (16, 330), (-16, 330)]), SHIRT, 6)
        ink(poly([(-64, 30), (-124, 84), (-60, 250), (-8, 340), (-22, 180)]), mix(BLAZER, (160, 90, 20), .28), 6)
        ink(poly([(64, 30), (124, 84), (60, 250), (8, 340), (22, 180)]), mix(BLAZER, (160, 90, 20), .28), 6)
        for k in range(2):
            c.drawCircle(0, 430 + 110 * k, 13, paint(INK))
        line([(-30, 60), (-52, 220), (-96, 380)], (60, 150, 170), 10)
        ink(box_(-152, 372, -44, 510, 12), WHITE, 6)
        c.drawRect(skia.Rect.MakeLTRB(-146, 378, -50, 410), paint((214, 52, 58)))
        c.drawCircle(-98, 446, 20, paint(SKIN_))
        c.drawRect(skia.Rect.MakeLTRB(-128, 480, -68, 488), paint(INK, .7))
        ink(box_(-40, -70, 40, 62, 26), mix(SKIN_, (120, 60, 40), .25))
        with at(0, -150 - bob, turn=2.2 * math.sin(1.3 * t) + shake * 3 * math.sin(44 * t)):
            ink(oval(-34, -222, 88, 78), HAIR)                                                   # the bun, with a pencil in it
            line([(-140, -262), (50, -196)], (250, 200, 70), 15)
            ink(curve([(-150, 60), (-168, -60), (-130, -168), (0, -206), (130, -168), (166, -60), (150, 70), (100, 130), (-100, 130)], True), HAIR)
            for side in (-1, 1):
                ink(oval(side * 132, 6, 24, 34), SKIN_, 6)
                c.drawCircle(side * 138, 52, 11, paint((60, 150, 170)))
            ink(curve([(-126, -70), (-128, 20), (-84, 116), (0, 152), (84, 116), (128, 20), (126, -70), (60, -128), (-60, -128)], True), SKIN_)
            ink(curve([(-134, -40), (-122, -140), (0, -182), (124, -140), (136, -34), (96, -92), (20, -108), (-40, -84)], True), HAIR)
            for side in (-1, 1):
                c.drawCircle(side * 82, 62, 24, paint((232, 110, 96), .35))
            eyes(0, -6, 42, 56, mood, look, blink, HAIR, SKIN_, t=t)
            for side in (-1, 1):                                                                 # big round glasses
                c.drawCircle(side * 56, -4, 56, paint((214, 52, 58), stroke=10))
            line([(-5, -10), (0, -16), (5, -10)], (214, 52, 58), 10)
            line([(-4, 26), (-14, 50), (8, 54)], INK, 6)
            mouth(0, 90, 78, talk, mood[4])
        hx, hy = 168 + 92 * reach + 4 * math.sin(3 * t), 190 - 24 * reach                           # the hand with the microphone
        with at(hx, hy, turn=-16 + 44 * reach):
            ink(box_(-15, -40, 15, 130, 12), (50, 48, 60), 6)
            ink(oval(0, -78, 42, 50), (70, 68, 84))
            for k in range(-2, 3):
                line([(-36 + abs(k) * 5, -78 + 17 * k), (36 - abs(k) * 5, -78 + 17 * k)], (116, 114, 132), 3)
            ink(box_(-56, -34, 56, 32, 10), (214, 52, 58), 6)
            text("VAADA", 0, 18, 44, WHITE)
        arm([(196, 210), (250 + 20 * reach, 420), (hx - 4, hy + 128)], 74, mix(BLAZER, (160, 90, 20), .12))
        ink(oval(hx, hy + 92, 40, 36), SKIN_, 6)
        for k in range(3):
            line([(hx - 20 + 18 * k, hy + 76), (hx - 22 + 18 * k, hy + 104)], INK, 5)


# ---------- the guests: each draws itself around (0, 0) = the middle of its feet on the counter ----------
def mosquito(t, talk, mood, look, blink):
    c = g["c"]
    flap = math.sin(70 * t)
    with at(0, -70 + 16 * math.sin(3.2 * t)):
        for side in (-1, 1):
            with at(44, -330, turn=side * (34 + 15 * flap) + 20):
                ink(curve([(0, 0), (-52, -150), (-20, -290), (40, -300), (62, -150)], True), paint((226, 240, 255), .62), 5)
                line([(4, -20), (8, -150), (12, -270)], (150, 170, 200), 4)
        for k, (kx, fx) in enumerate(((-70, -130), (-20, -62), (30, 20), (80, 96), (112, 168))):
            sway = 9 * math.sin(3.2 * t + k)
            line([(10 + 12 * k, -210), (kx, -60 + 8 * (k % 2)), (fx + sway, 62)], INK, 11)
        ink(curve([(0, -300), (86, -300), (164, -220), (176, -110), (116, -34), (36, -46), (-14, -140)], True), (214, 84, 92))     # the belly
        for k in range(4):
            line([(24 + 32 * k, -62 + 6 * k - 10 * k), (62 + 30 * k, -150 - 14 * k), (52 + 22 * k, -292 + 14 * k)], (140, 36, 56), 9)
        ink(oval(10, -318, 72, 66), (96, 86, 118))
        line([(-40, -286), (6, -262), (52, -284)], WHITE, 17)                                     # pearls
        for k in range(5):
            c.drawCircle(-38 + 22 * k, -282 + 14 * math.sin(math.pi * k / 4), 11, paint(WHITE))
        with at(-26, -428, turn=3 * math.sin(2 * t)):
            line([(-30, -84), (-70, -170), (-126, -196)], INK, 7)
            line([(34, -84), (62, -176), (26, -226)], INK, 7)
            ink(oval(0, 0, 108, 98), (120, 108, 146))
            line([(-78, 42), (-170, 74 + 12 * talk), (-262, 96 + 18 * talk)], INK, 26)
            line([(-78, 42), (-170, 74 + 12 * talk), (-262, 96 + 18 * talk)], (172, 160, 200), 12)
            eyes(-12, -18, 46, 50, mood, look, blink, INK, (150, 110, 170), t=t)
            for side in (-1, 1):                                                                  # lashes
                for k in range(3):
                    line([(-12 + side * (68 + 11 * k), -48 + 12 * k), (-12 + side * (90 + 12 * k), -66 + 15 * k)], INK, 6)
            mouth(10, 58, 56, talk, mood[4], inside=(150, 30, 50), teeth=False)
            with at(66, -92, turn=20):
                ink(curve([(0, 0), (-44, -28), (-40, 26)], True), (250, 120, 150), 5)
                ink(curve([(0, 0), (44, -28), (40, 26)], True), (250, 120, 150), 5)
                c.drawCircle(0, 0, 12, paint(INK))


def roach(t, talk, mood, look, blink):
    c = g["c"]
    lost = since("boing", t, 9)
    off = math.sin(math.pi * min(1, lost / 1.5)) if lost < 1.5 else 0
    shell, dark = (154, 78, 40), (104, 46, 28)
    for side in (-1, 1):
        for k in range(2):
            line([(side * 90, -150 - 60 * k), (side * (170 + 20 * k), -120 - 50 * k), (side * (150 + 26 * k), -4)], INK, 20)
            line([(side * 90, -150 - 60 * k), (side * (170 + 20 * k), -120 - 50 * k), (side * (150 + 26 * k), -4)], dark, 9)
    ink(curve([(0, -4), (-104, -60), (-132, -230), (-96, -380), (0, -420), (96, -380), (132, -230), (104, -60)], True), shell)
    ink(curve([(0, -24), (-56, -70), (-70, -230), (-44, -370), (0, -392), (44, -370), (70, -230), (56, -70)], True), (214, 146, 92), 5)
    for k in range(4):
        line([(-64 + 4 * k, -92 - 64 * k), (0, -78 - 64 * k), (64 - 4 * k, -92 - 64 * k)], dark, 6)
    for side in (-1, 1):                                                                         # a leather jacket, open
        ink(curve([(side * 26, -398), (side * 108, -372), (side * 142, -230), (side * 120, -96), (side * 62, -92), (side * 72, -240)], True), (46, 44, 58))
        ink(poly([(side * 26, -400), (side * 92, -350), (side * 44, -300)]), (74, 70, 90), 5)
        wave = 10 * math.sin(2 * t + side)
        arm([(side * 120, -330), (side * 176, -250), (side * (74 - 130 * off * (side > 0) * .2), -196 + wave - 250 * off)], 32, (46, 44, 58), 6)
        c.drawCircle(side * 70, -196 + wave - 250 * off, 20, paint(dark))
    if off:
        line([(-16, -424), (0, -446), (16, -424)], dark, 12)
    with at(20 * off, -494 - 190 * off, turn=3 * math.sin(2 * t) - 26 * off):
        for side in (-1, 1):
            line([(side * 30, -84), (side * 96, -230 + 14 * math.sin(3 * t + side)), (side * 196, -262 + 26 * math.sin(3 * t + side))], INK, 8)
        ink(curve([(0, 92), (-92, 52), (-112, -24), (-66, -94), (0, -108), (66, -94), (112, -24), (92, 52)], True), shell)
        eyes(0, -20, 42, 48, mood, look, blink, INK, (190, 104, 56), t=t)
        mouth(0, 50, 70, talk, mood[4])
        line([(36, 48), (76, 40)], (226, 190, 120), 8)                                           # a toothpick


def onion(t, talk, mood, look, blink, s=1.0, cut=False):
    c = g["c"]
    with at(0, 0, s):
        for side in (-1, 1):
            line([(side * 46, -40), (side * 56, -4), (side * 88, -2)], INK, 20)
        wave = 16 * math.sin(3 * t) * (1 + 2 * talk)
        for side in (-1, 1):
            line([(side * 176, -190), (side * 236, -170 - wave * side), (side * 222, -250 - wave)], INK, 18)
        for k, lean in enumerate((-60, 0, 62)):
            ink(curve([(-18, -400), (lean - 22 + 6 * math.sin(2 * t + k), -500), (lean * 1.5 + 8 * math.sin(2 * t + k), -590), (lean + 18, -500), (20, -400)], True), (112, 176, 84), 6)
        body = curve([(0, -14), (-110, -36), (-196, -140), (-180, -262), (-84, -350), (-26, -420), (26, -420), (84, -350), (180, -262), (196, -140), (110, -36)], True)
        ink(body, fade_paint((-180, -300), (160, 0), [(244, 200, 236), (178, 84, 150)]))
        for side in (-1, 1):
            for k, w in enumerate((60, 118, 162)):
                line([(side * 12, -404), (side * w * .86, -290), (side * w, -160), (side * w * .62, -34)], (136, 46, 112), 5, .55)
        for k in range(7):
            line([(-18 + 6 * k, -14), (-30 + 10 * k, 12)], (150, 110, 80), 4)
        eyes(0, -222, 48, 58, mood, look, blink, INK, (220, 150, 204), t=t)
        mouth(0, -116, 88, talk, mood[4])


def goldfish(t, talk, mood, look, blink):
    c = g["c"]
    loop = since("boing", t, 9)
    q = loop / 1.3 if loop < 1.3 else 0
    fx, squash = 74 * math.sin(2 * math.pi * q), math.cos(2 * math.pi * q)
    bowl = curve([(-150, -400), (-232, -290), (-240, -160), (-176, -34), (-96, -4), (96, -4), (176, -34), (240, -160), (232, -290), (150, -400)])
    c.drawPath(bowl, paint((196, 232, 250), .45))
    c.save()
    c.clipPath(bowl, True)
    c.drawRect(skia.Rect.MakeLTRB(-260, -338 + 5 * math.sin(3 * t), 260, 20), paint((104, 186, 226), .75))
    for k in range(26):
        gx = -200 + 16 * k
        c.drawCircle(gx, -14 - 9 * (k % 3), 15, paint(((250, 150, 120), (250, 214, 120), (150, 120, 190))[k % 3]))
    for k in range(4):
        b = (t * .5 + .25 * k) % 1
        c.drawCircle(-150 + 18 * math.sin(6 * b + k) + 12 * k, -40 - 280 * b, 7 + 3 * (k % 3), paint(WHITE, .8 * (1 - b), stroke=4))
    for k in range(2):
        line([(178 - 30 * k, -20), (166 - 30 * k + 12 * math.sin(2 * t + k), -110), (182 - 30 * k + 20 * math.sin(2 * t + k), -200 + 50 * k)], (74, 160, 104), 17)
    with at(fx - 10, -190 + 8 * math.sin(2.4 * t), max(.18, abs(squash)) * (1 if squash >= 0 else -1), 1, turn=3 * math.sin(2 * t)):
        ink(curve([(96, 0), (184, -92 + 14 * math.sin(8 * t)), (196, -10), (184, 86 + 14 * math.sin(8 * t))], True), (255, 176, 70))
        ink(curve([(-20, -96), (30, -152), (92, -120), (80, -66)], True), (255, 176, 70), 6)
        ink(oval(0, 0, 134, 104), fade_paint((0, -100), (0, 100), [(255, 170, 60), (244, 112, 40)]))
        for k in range(5):
            line([(56 + 16 * (k % 2), -52 + 25 * k), (72 + 16 * (k % 2), -40 + 25 * k), (56 + 16 * (k % 2), -28 + 25 * k)], (206, 82, 30), 5, .8)
        ink(curve([(36, 30), (92, 20 + 12 * math.sin(7 * t)), (88, 66)], True), (255, 190, 90), 6)
        eyes(-44, -28, 38, 42, mood, look, blink, INK, (246, 150, 60), t=t)
        mouth(-52, 42, 60, talk, mood[4], teeth=False)
        with at(-40, 96):                                                                          # a bow tie, because it is television
            ink(curve([(0, 0), (-42, -24), (-40, 26)], True), (214, 52, 58), 5)
            ink(curve([(0, 0), (42, -24), (40, 26)], True), (214, 52, 58), 5)
    c.restore()
    c.drawPath(bowl, paint(INK, stroke=8))
    c.drawPath(oval(0, -400, 152, 24), paint((220, 244, 255), .6))
    c.drawPath(oval(0, -400, 152, 24), paint(INK, stroke=7))
    line([(-196, -270), (-206, -180), (-184, -110)], (255, 255, 255), 15, .75)


def battery(t, talk, mood, look, blink):
    c = g["c"]
    gone = ease(since("down", t), 0, .35)
    fall = ease(since("down", t), .3, .75) ** 2
    line([(-150, -230), (-196, -130), (-178, -8)], INK, 30)                                        # his walking stick
    line([(-150, -230), (-196, -130), (-178, -8)], (170, 110, 66), 15)
    with at(-142, -18, turn=-90 * fall + 1.5 * math.sin(9 * t) * (1 - gone)):                     # he tips over on his side
        c.translate(142, 18)
        for side in (-1, 1):
            line([(side * 50, -24), (side * 54, -2), (side * 84, 0)], INK, 20)
        ink(box_(-142, -560, 142, -18, 42), (52, 54, 70), 8)
        ink(box_(-120, -532, 120, -46, 24), mix((188, 224, 240), (14, 14, 20), gone), 5)
        c.drawRoundRect(skia.Rect.MakeLTRB(-32, -552, 32, -541), 5, 5, paint(INK))
        if gone < 1:
            with ghost(1 - gone):
                beat = .55 + .45 * math.sin(7 * t)
                ink(box_(-52, -512, 44, -462, 9), WHITE, 5)
                c.drawRect(skia.Rect.MakeLTRB(46, -498, 56, -476), paint(INK))
                c.drawRect(skia.Rect.MakeLTRB(-44, -504, -32, -470), paint((226, 46, 46), beat))
                text("1%", 8, -470, 40, (226, 46, 46))
                eyes(0, -344, 42, 52, mood, look, blink, (236, 236, 236), (150, 190, 208), t=t)
                for side in (-1, 1):
                    line([(side * 24, -284), (side * 52, -276), (side * 84, -288)], (110, 140, 160), 5)     # bags under his eyes
                ink(curve([(-96, -250), (-60, -266), (0, -240), (60, -266), (96, -250), (84, -140), (36, -72), (0, -56), (-36, -72), (-84, -140)], True), (240, 240, 240), 6)
                mouth(0, -196, 64, talk, mood[4])
        else:
            line([(-60, -360), (-28, -328)], (120, 124, 140), 9)
            line([(-28, -360), (-60, -328)], (120, 124, 140), 9)
            line([(28, -360), (60, -328)], (120, 124, 140), 9)
            line([(60, -360), (28, -328)], (120, 124, 140), 9)
            line([(-26, -236), (0, -246), (26, -236)], (120, 124, 140), 8)
        for k in range(4):                                                                        # a cracked corner
            line([(118, -500 + 6 * k), (86 - 14 * k, -470 - 12 * k)], (240, 250, 255), 4, .7)
        arm([(-140, -300), (-186, -270), (-156, -228)], 26, (52, 54, 70), 6)


GUESTS = {"mosquito": mosquito, "roach": roach, "onion": onion, "goldfish": goldfish, "battery": battery}
# where the middle of the guest's face is, above the counter; how close the camera comes
FACE_AT = {"mosquito": (-30, 500, 1.35), "roach": (0, 440, 1.35), "onion": (0, 250, 1.45), "goldfish": (-20, 230, 1.5), "battery": (0, 320, 1.4)}
GX, HX, HY = 262, -250, 1120                                                                       # the guest, and Vee


# ---------- picture cards ----------
def draw_card(name, t):
    c = g["c"]
    if name == "eggs":
        c.drawRect(skia.Rect.MakeLTRB(-170, 30, 170, 130), paint((110, 180, 220)))
        for k in range(21):
            row, col = divmod(k, 7)
            ink(oval(-120 + 40 * col + 12 * (row % 2), 40 - 34 * row + 4 * math.sin(3 * t + col), 15, 30), (70, 62, 84), 4)
    elif name == "flower":
        line([(0, 130), (-8, 40), (0, -30)], (70, 150, 90), 15)
        for k in range(7):
            a = 2 * math.pi * k / 7 + .2 * math.sin(2 * t)
            ink(oval(58 * math.cos(a), -40 + 58 * math.sin(a), 34, 34), (246, 120, 150), 5)
        ink(oval(0, -40, 32, 32), YELLOW, 5)
        line([(58, -74), (150, -104)], INK, 5)                                                     # a straw
        ink(oval(150, -100, 32, 29), (130, 130, 170), 5)
        c.drawCircle(140, -104, 8, paint(WHITE))
        c.drawCircle(138, -103, 4, paint(INK))
    elif name == "holes":
        ink(curve([(0, 130), (-84, 80), (-96, -40), (0, -120), (96, -40), (84, 80)], True), (200, 130, 80), 6)
        for side in (-1, 1):
            for k in range(4):
                y = -40 + 42 * k
                c.drawPath(oval(side * 66, y, 11, 13), paint(INK))
                q = (t * .9 + .2 * k) % 1
                line([(side * (165 - 70 * q), y), (side * (132 - 56 * q), y)], (80, 160, 220), 9, 1 - abs(2 * q - 1))
    elif name == "water":
        ink(poly([(-70, -110), (70, -110), (52, 120), (-52, 120)]), (226, 244, 252), 7)
        c.drawPath(poly([(-58, 66), (58, 66), (52, 114), (-52, 114)]), paint((96, 176, 226)))
        line([(-120, -120), (120, 124)], (220, 40, 44), 22)
        line([(120, -120), (-120, 124)], (220, 40, 44), 22)
    elif name == "knife":
        with at(0, 10 * math.sin(7 * t), turn=-34):
            ink(curve([(-180, 10), (-70, -44), (62, -48), (62, 34), (-90, 34)], True), (214, 224, 234), 7)
            ink(box_(62, -42, 184, 20, 14), (120, 70, 50), 7)
            for k in range(3):
                c.drawCircle(88 + 34 * k, -10, 7, paint(WHITE))
    elif name == "gas":
        for k in range(5):
            q = (t * .6 + k / 5) % 1
            c.drawCircle(-90 + 46 * k + 18 * math.sin(5 * q + k), 110 - 190 * q, 26 + 34 * q, paint((150, 200, 90), .75 * (1 - q)))
        eyes(0, -40, 42, 54, MOODS["cry"], (0, .3), 0, INK, (246, 190, 190), (255, 214, 214), t, 6)
    elif name == "fridge":
        ink(box_(-84, -130, 84, 130, 16), (232, 242, 250), 7)
        line([(-82, -36), (82, -36)], INK, 6)
        line([(-58, -96), (-58, -58)], INK, 9)
        line([(-58, -10), (-58, 50)], INK, 9)
        for k in range(7):
            q = (t * .4 + k / 7) % 1
            text("*", -150 + 300 * ((k * .37) % 1), -100 + 260 * q, 64, (70, 150, 220), 1 - q)
    elif name == "months":
        for k in range(3):
            with at(-96 + 96 * k, 0, turn=-5 + 5 * k):
                ink(box_(-44, -78, 44, 74, 8), WHITE, 6)
                c.drawRect(skia.Rect.MakeLTRB(-40, -74, 40, -38), paint((214, 52, 58)))
                text(("JAN", "FEB", "MAR")[k], 0, 36, 46)
    elif name == "diet":
        ink(box_(-120, -130, 60, 130, 14), (232, 242, 250), 7)
        c.drawRect(skia.Rect.MakeLTRB(-104, -114, 44, 114), paint((255, 238, 170)))
        for y in (-40, 40):
            line([(-104, y), (44, y)], (150, 170, 190), 7)
        ink(curve([(-84, 104), (-30, 56), (26, 104)], True), (250, 180, 80), 5)
        ink(box_(-86, -32, -40, 34, 8), (240, 110, 90), 5)
        with at(124, 24 + 5 * math.sin(8 * t)):                                                     # the one who is on a diet
            ink(curve([(-44, 110), (-50, 20), (0, -6), (50, 20), (44, 110)], True), (110, 140, 210), 6)
            ink(oval(0, -46, 42, 46), (222, 170, 130), 6)
            ink(poly([(-60, -44), (-18, -58), (-14, -22)]), (250, 200, 80), 5)
            c.drawCircle(-12, -56, 6, paint(INK))
    elif name == "toilet":
        ink(box_(20, -130, 124, 0, 12), (240, 246, 250), 7)
        ink(curve([(-120, -4), (70, -4), (60, 66), (16, 96), (20, 130), (-56, 130), (-54, 92), (-106, 54)], True), (240, 246, 250), 7)
        ink(oval(-26, -6, 96, 21), (110, 190, 226), 6)
        k = ease(since("flush", t), .1, 1.2)
        with at(-26, -40 + 50 * k, .62 * (1 - .8 * k), turn=720 * k):
            ink(curve([(30, 0), (78, -36), (76, 36)], True), (255, 176, 70), 7)
            ink(oval(-6, 0, 52, 38), (250, 140, 50), 7)
            c.drawCircle(-28, -8, 9, paint(INK))
    elif name == "pillow":
        ink(box_(-76, 0, 86, 104, 14), (52, 54, 70), 6)
        ink(curve([(-160, -70), (0, -104), (160, -70), (172, 20), (150, 70), (0, 40), (-150, 70), (-172, 20)], True), (250, 236, 246), 7)
        for k in range(3):
            line([(-70 + 70 * k, -116), (-82 + 70 * k + 12 * math.sin(5 * t + k), -142), (-66 + 70 * k, -168)], (240, 90, 60), 10)
    elif name == "heat":
        ink(box_(-130, -70, 30, 90, 16), (52, 54, 70), 7)
        c.drawRect(skia.Rect.MakeLTRB(-112, -52, 12, 72), paint((232, 70, 50), .8 + .2 * math.sin(8 * t)))
        text("100%", -50, 30, 56, WHITE)
        ink(box_(84, -124, 124, 64, 20), WHITE, 7)
        c.drawRect(skia.Rect.MakeLTRB(96, 40 - 130 * ease(math.sin(2 * t), -1, 1), 112, 70), paint((226, 46, 46)))
        ink(oval(104, 88, 34, 34), (226, 46, 46), 7)


def card(name, k, t):
    """A framed picture that pops up above the two."""
    if k <= 0:
        return
    with at(540, 520, max(.01, pop_in(k)) * 1.35, turn=-3 + 2 * math.sin(1.5 * t)) as c:
        c.drawPath(box_(-196, -150, 212, 190, 24), paint((0, 0, 0), .25, blur=12))
        ink(box_(-204, -164, 204, 176, 24), WHITE, 8)
        ink(box_(-184, -144, 184, 156, 14), mix(ACCENT, WHITE, .72), 5)
        c.save()
        c.clipPath(box_(-182, -142, 182, 154, 14), True)
        draw_card(name, t)
        c.restore()


# ---------- the studio ----------
def studio(t):
    c = g["c"]
    c.drawRect(skia.Rect.MakeWH(W, H), paint(WALL))
    with layer(.55):
        c.drawCircle(60, 760, 620, paint(mix(WALL, WHITE, .16)))
        c.drawRect(skia.Rect.MakeLTRB(-2000, 1120, 2000, 2400), paint(LOW))
        c.drawLine(-2000, 1120, 2000, 1120, paint(INK, stroke=7))
        if KEY == "mosquito":                                                                    # a bedroom at night
            ink(box_(-520, 360, -190, 800, 12), (28, 32, 70), 9)
            c.drawCircle(-300, 480, 46, paint((250, 236, 190)))
            for sx, sy in ((-470, 440), (-420, 620), (-250, 680), (-350, 730)):
                c.drawCircle(sx, sy, 6, paint(WHITE))
            line([(-355, 364), (-355, 796)], INK, 8)
            ink(curve([(330, 1120), (350, 1010), (520, 980), (760, 1000), (780, 1120)], True), (232, 226, 240), 7)
        elif KEY == "battery":
            ink(box_(-540, 420, -180, 700, 14), (250, 236, 214), 8)
            text("HOME", -360, 590, 110, ACCENT)
            ink(poly([(400, 1120), (430, 860), (560, 860), (590, 1120)]), (240, 206, 120), 7)
        else:                                                                                    # a kitchen
            for k in range(-9, 10):
                line([(k * 130, 1124), (k * 130, 2000)], mix(LOW, INK, .25), 4)
            ink(box_(-640, 560, -120, 590, 6), mix(COUNTER, WHITE, .2), 7)
            for k, (col, tall) in enumerate((((226, 90, 70), 92), ((250, 206, 90), 120), ((90, 160, 130), 84), ((240, 240, 236), 106))):
                ink(box_(-600 + 118 * k, 556 - tall, -520 + 118 * k, 556, 14), col, 6)
            line([(480, -300), (480, 420)], INK, 8)
            ink(curve([(370, 520), (400, 430), (480, 404), (560, 430), (590, 520)], True), ACCENT, 8)
            halo(480, 560, 260, (255, 244, 200), .5)


def counter():
    c = g["c"]
    c.drawRect(skia.Rect.MakeLTRB(-2000, TOP + 26, 2000, 3200), paint(mix(COUNTER, INK, .22)))
    for k in range(-8, 9):
        line([(k * 170, TOP + 60), (k * 170, 3000)], mix(COUNTER, INK, .45), 6)
    ink(box_(-2000, TOP - 22, 2000, TOP + 46, 6), mix(COUNTER, WHITE, .18), 8)


def strap(t):
    """The name of the guest, as on television."""
    first = next(l["start"] for l in LINES if l["who"] == "guest")
    k = ease(t, first, first + .25) * (1 - ease(t, first + 2.6, first + 2.9))
    c = g["c"]
    with at(0, 0):                                                                                # the LIVE sign
        c.drawRoundRect(skia.Rect.MakeLTRB(60, 130, 378, 210), 14, 14, paint((214, 52, 58)))
        c.drawCircle(98, 168, 12, paint(WHITE, .45 + .55 * (math.sin(5 * t) > 0)))
        text("VAADA NEWS", 240, 189, 50, WHITE)
    if k > 0:
        name, role = STORY["guest"]
        with at(-1100 * (1 - k), 0):
            c.drawRect(skia.Rect.MakeLTRB(0, 1235, 740, 1330), paint((214, 52, 58)))
            c.drawRect(skia.Rect.MakeLTRB(0, 1330, 640, 1392), paint(WHITE))
            font = skia.Font(FONT, 74)
            c.drawString(name, 62, 1310, font, paint(WHITE))
            c.drawString(role.upper(), 62, 1379, skia.Font(FONT, 44), paint(INK))


def show(t, u, x):
    now = max((i for i, l in enumerate(LINES) if t >= l["start"] - .08), default=0)
    ln = LINES[now]
    prev = LINES[now - 1] if now else ln
    k = ease(t, ln["start"] - .08, ln["start"] + .14)
    speaker = ln["who"]

    def mood_of(who):
        a = prev.get("mood" if prev["who"] == who else "react", "flat")
        b = ln.get("mood" if speaker == who else "react", "flat")
        return blend(a, b, k)

    level = float(LEVEL[min(TOTAL + 1, int(t * FPS))]) if ln["start"] - .05 <= t <= ln["end"] + .08 else 0
    talk_h, talk_g = (level, 0) if speaker == "host" else (0, level)
    blink_h, blink_g = float((t * .31) % 1 < .035), float((t * .27 + .4) % 1 < .035)
    view = ln.get("view", speaker)
    hit_ = since("whack", t, 9)
    jolt = 26 * math.exp(-7 * hit_) * math.sin(60 * hit_)
    grow = .05 * ease(t, ln["start"], ln["end"] + .4)
    fx, fy, fz = FACE_AT[KEY]
    if view == "two":
        camera(0, 1010, 1.0 + grow, t, .6)
    elif view == "host":
        camera(HX + 50, HY - 60, 1.38 + grow, t, .6)
    else:
        camera(GX + fx - 20, TOP - fy + 50, fz + grow, t, .6)
    zoom_big = ease(since("big", t), 0, .12)
    if zoom_big and KEY in ("goldfish",):
        camera(GX + fx, TOP - fy + 30, fz + .35 + .1 * ease(since("big", t), 0, 2), t, .6)
    g["cam"] = (g["cam"][0] + jolt, g["cam"][1] + jolt * .6, g["cam"][2])
    studio(t)
    with layer() as c:
        bite = ease(since("buzz2", t), .25, .8) if KEY == "mosquito" else 0
        scared = MOODS["shock"] if "shock" in (ln.get("mood"), ln.get("react")) else None
        look_h = (.75, .05) if speaker == "guest" or view == "two" else (.35, .05)
        if KEY == "onion" and "chop" in C and t > C["chop"] - .6:
            look_h = (.2, .8)
        duck = ease(hit_, 0, .2) * 70 if hit_ < 9 else 0
        vee(HX - 40 * bite - duck * .4, HY + duck, t, talk_h, mood_of("host"), look_h, blink_h, reach=ease(1 - k if speaker == "host" else k) if now and prev["who"] != speaker else float(speaker == "guest"),
            shake=1.0 if MOODS["cry"] in (MOODS.get(ln.get("mood")), MOODS.get(ln.get("react"))) and speaker == "host" else 0)
        counter()
        hide = 0
        if KEY == "roach" and "whack" in C:                                                       # gone under the slipper, back on the other side
            hide = float(t > C["whack"])
        c.drawPath(oval(GX, TOP + 2, 190 * (1 - .9 * hide), 20), paint((0, 0, 0), .25, blur=8))
        gx, gy, gs, turn = GX, TOP, 1.0, 0.0
        if bite:                                                                                  # she flies to Vee's arm
            gx, gy, turn = GX - 168 * bite, TOP - 60 * bite + 30 * math.sin(math.pi * bite), -9 * bite
        if KEY == "roach" and hide:
            up = ease(since("missed", t), -.25, .1)
            gx, gy, gs = 335, TOP + 720 * (1 - up), .85
        look_g = (-.75, -.05)
        if KEY == "onion" and "chop" in C and t > C["chop"]:
            look_g = (.1, .9)
        if "shadow" in C and C["shadow"] < t < C.get("whack", 99):
            look_g = look_h = (-.1, -.95)
        if KEY == "goldfish" and zoom_big:
            look_g = (0, 0)
        if KEY == "roach" and hide:                                                                # he peeks out from behind the counter
            c.save()
            c.clipRect(skia.Rect.MakeLTRB(-2000, -2000, 2000, TOP - 22))
        with at(gx, gy, gs, turn=turn):
            GUESTS[KEY](t, talk_g, mood_of("guest"), look_g, blink_g)
        if KEY == "roach" and hide:
            c.restore()
        if "shadow" in C and t > C["shadow"]:                                                      # the slipper
            s = ease(t, C["shadow"], C["whack"] - .15)
            drop = ease(t, C["whack"] - .12, C["whack"] + .02) ** 2
            c.drawPath(oval(GX, TOP + 6, 120 + 170 * s, 30 + 14 * s), paint((0, 0, 0), .45 * s * (1 - hide), blur=10))
            away = ease(since("missed", t), -.5, -.2) * 1200
            with at(GX - 10, 560 - 300 * (1 - s) + drop * (TOP - 560 - 30) - away, 1.15, turn=-10 * (1 - drop)):
                ink(curve([(-250, 20), (-230, -30), (0, -44), (230, -36), (262, 10), (230, 44), (-200, 48)], True), (226, 74, 70), 8)
                ink(curve([(-190, -26), (-150, -150), (-30, -160), (30, -40)], True), (80, 140, 200), 8)
                ink(curve([(-22, -152), (6, -118), (30, -40), (-4, -60), (-34, -120)], True), (36, 30, 44), 6)            # where the foot goes in
                for q in range(6):
                    line([(-210 + 84 * q, 47), (-196 + 84 * q, 62)], INK, 8)
        if KEY == "onion" and "chop" in C:                                                         # what is left of the brother
            q = pop_in(ease(t, C["chop"] - .12, C["chop"] + .2))
            if q:
                with at(-165, TOP - 28, 1.0 * q):
                    ink(box_(-250, -40, 250, 50, 22), (226, 176, 116), 8)
                    for j in range(6):
                        rx = -180 + 62 * j
                        for r_, col in ((50, (236, 200, 232)), (34, WHITE), (18, (226, 170, 216))):
                            ink(oval(rx, -58 - 6 * (j % 2), r_ * .8, r_), col, 5)
                    with at(212, -70, turn=14):
                        ink(curve([(-20, 30), (-30, -60), (30, -60), (20, 30)], True), (112, 176, 84), 6)
    if "pop1" in C or "flush" in C:
        for i, l in enumerate(LINES):
            if l.get("card"):
                cues_ = [v for n, v in C.items() if n.startswith(("pop", "flush")) and l["start"] - .05 <= v <= l["end"] + .05]
                end = LINES[i + 1]["start"] - .1 if i + 1 < len(LINES) else 999
                if cues_ and cues_[0] - .05 <= t <= end + .15:
                    card(l["card"], min((t - cues_[0] + .05) / .22, (end + .15 - t) / .12), t)
    if KEY == "battery" and "down" in C:
        shade(.35 * ease(since("down", t), 0, .4))
    strap(t)


render_all({"show": show})
