"""More colour facts for the brush world, all made for the same song: violet, blue, green, red.

Every story is a list of moments: when, sky, ground, horizon, thing, small words, big word, light words?, tint.
"""
from brushkit import *  # noqa: F401,F403

COPPER, IRON_, BONE, GLASS, WOODEN = (206, 112, 52), (142, 150, 166), (240, 232, 212), (206, 226, 236), (150, 96, 54)


# ---------- helpers ----------
def drop_path(x, y, s):
    p = skia.Path()
    p.moveTo(x, y - 300 * s)
    p.cubicTo(x + 40 * s, y - 190 * s, x + 190 * s, y - 40 * s, x + 190 * s, y + 90 * s)
    p.cubicTo(x + 190 * s, y + 200 * s, x + 105 * s, y + 280 * s, x, y + 280 * s)
    p.cubicTo(x - 105 * s, y + 280 * s, x - 190 * s, y + 200 * s, x - 190 * s, y + 90 * s)
    p.cubicTo(x - 190 * s, y - 40 * s, x - 40 * s, y - 190 * s, x, y - 300 * s)
    p.close()
    return p


def ellipse_ring(x, y, rx, ry, turn, wide):
    a_ = np.linspace(0, 2 * np.pi, 40)
    c_, s_ = math.cos(turn), math.sin(turn)
    return capsule([(x + rx * math.cos(q) * c_ - ry * math.sin(q) * s_, y + rx * math.cos(q) * s_ + ry * math.sin(q) * c_) for q in a_], wide)


def around(x, y, r, n, a0=0.0):
    return [(x + r * math.cos(a0 + 2 * math.pi * k / n), y + r * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]


def small_person():
    return thing_person()[:6]


# ---------- blood ----------
def thing_blood():
    return [(drop_path(540, 1220, 1.15), (212, 20, 34), 150), (curve([(408, 1290), (416, 1200), (470, 1110), (452, 1230), (440, 1330)], True), (255, 168, 160), 20)]


def tube(x, c):
    return [(capsule([(x, 1010), (x, 1440)], 120), GLASS, 34), (capsule([(x, 1190), (x, 1434)], 88), c, 40), (capsule([(x - 62, 996), (x + 62, 996)], 30), mix(GLASS, (90, 120, 140), .35), 12)]


def thing_tubes():
    out = []
    for x, c in ((216, (70, 66, 84)), (432, (212, 20, 34)), (648, (70, 66, 84)), (864, (70, 66, 84))):
        out += tube(x, c)
    return out + [(capsule([(110, 1330), (970, 1330)], 46), WOODEN, 20), (capsule([(110, 1520), (970, 1520)], 52), WOODEN, 20)]


def thing_molecule():
    out = [(capsule([(540, 1220), p], 30), (120, 124, 150), 12) for p in around(540, 1220, 250, 6, .3)]
    out += [(capsule([p, q], 26), (120, 124, 150), 12) for p, q in zip(around(540, 1220, 250, 6, .3), around(540, 1220, 250, 6, .3)[1:] + around(540, 1220, 250, 6, .3)[:1])]
    out += [(oval(x, y, 62, 62), c, 60) for (x, y), c in zip(around(540, 1220, 250, 6, .3), ((70, 110, 210), (236, 238, 244), (70, 110, 210), (236, 238, 244), (70, 110, 210), (236, 238, 244)))]
    return out + [(oval(540, 1220, 112, 112), (238, 150, 40), 110)]


def thing_darkdrop():
    crack = poly([(536, 960), (566, 1070), (524, 1160), (572, 1250), (530, 1340), (552, 1440), (508, 1340), (544, 1250), (498, 1160), (538, 1068)])
    return [(drop_path(540, 1200, 1.0), (72, 44, 104), 110), (crack, (230, 196, 255), 8)]


def thing_worm():
    line = [(150, 1420), (250, 1300), (360, 1330), (440, 1450), (560, 1460), (640, 1330), (620, 1180), (700, 1060), (830, 1040)]
    out = [(capsule(line, 150), (136, 70, 214), 75)]
    for x, y in ((210, 1344), (300, 1306), (396, 1390), (500, 1462), (606, 1410), (634, 1260), (652, 1112), (752, 1048)):
        out.append((oval(x, y, 15, 15), (206, 164, 252), 10))
    out += [(oval(880, 1030, 92, 84), (160, 94, 236), 80), (oval(862, 1000, 26, 30), (250, 248, 255), 14), (oval(926, 1002, 24, 28), (250, 248, 255), 14), (oval(868, 1004, 12, 15), (24, 12, 40), 6), (oval(932, 1006, 11, 14), (24, 12, 40), 6)]
    return out + [(capsule([(870, 1066), (900, 1078), (930, 1064)], 10), (64, 24, 110), 4)]


def thing_octopus():
    out = []
    for s in (-1, 1):
        for k, (a_, b_, c_, d_) in enumerate((((70, 1290), (150, 1440), (120, 1540), (210, 1560)), ((110, 1270), (270, 1380), (330, 1500), (430, 1450)), ((130, 1230), (330, 1270), (440, 1350), (430, 1230)))):
            out.append((capsule([(540 + s * x, y) for x, y in (a_, b_, c_, d_)], 74 - 8 * k), mix((36, 104, 226), (90, 170, 250), k / 3), 34))
    out += [(oval(540, 1090, 214, 236), (40, 112, 234), 200), (capsule([(400, 1270), (680, 1270)], 110), (40, 112, 234), 50)]
    for s in (-1, 1):
        out += [(oval(540 + s * 82, 1160, 54, 60), (250, 250, 255), 30), (capsule([(540 + s * 82 - 26, 1166), (540 + s * 82 + 26, 1166)], 24), (16, 18, 46), 10)]
    return out + [(oval(x, y, r, r * .8), (130, 200, 255), 16) for x, y, r in ((450, 950, 26), (540, 910, 20), (610, 970, 24), (500, 1010, 14))]


def thing_lizard():
    c, d = (48, 170, 74), (28, 122, 56)
    out = [(capsule([(560, 1330), (380, 1380), (230, 1330), (170, 1210), (250, 1130), (330, 1180)], 52), d, 26)]
    for pts in (((650, 1330), (600, 1440), (510, 1470)), ((800, 1290), (860, 1410), (960, 1440))):
        out.append((capsule(pts, 54), d, 24))
    for (x, y), a0 in (((510, 1470), 2.4), ((960, 1440), .2)):
        for k in range(3):
            q = a0 + .5 * k
            out.append((capsule([(x, y), (x + 54 * math.cos(q), y + 54 * math.sin(q))], 15), d, 7))
    out += [(capsule([(520, 1330), (680, 1280), (800, 1240)], 142), c, 70), (curve([(770, 1190), (850, 1100), (970, 1110), (1010, 1180), (960, 1250), (840, 1290)], True), c, 60)]
    out += [(oval(900, 1140, 30, 32), (250, 246, 190), 16), (oval(908, 1140, 11, 24), (16, 26, 16), 7), (capsule([(900, 1232), (960, 1222), (1000, 1194)], 8), (16, 70, 34), 4)]
    return out + [(oval(x, y, 20, 16), (150, 226, 120), 10) for x, y in ((560, 1290), (630, 1262), (700, 1236), (590, 1350), (670, 1330), (750, 1300))]


def thing_cells():
    out = []
    for x, y, r, k in ((300, 1060, 130, .62), (760, 1010, 112, .8), (560, 1260, 168, .70), (250, 1390, 116, .85), (850, 1370, 138, .6), (540, 1500, 92, .7)):
        out += [(oval(x, y, r, r * k), (222, 30, 44), r * .5), (oval(x, y - 4, r * .46, r * .40 * k), (150, 10, 26), 16)]
    return out


def thing_bubbles():
    out = []
    for x, y, r in ((540, 1230, 176), (270, 1080, 104), (830, 1060, 118), (250, 1390, 124), (820, 1420, 110), (560, 960, 66), (640, 1500, 52), (430, 1500, 44), (110, 1230, 46), (970, 1250, 50)):
        out += [(oval(x, y, r, r), (132, 206, 244), r * .9), (oval(x - r * .36, y - r * .38, r * .20, r * .15), (255, 255, 255), 10)]
    return out


def thing_copper():
    out = []
    for k in range(5):
        y = 1500 - 70 * k
        x = 540 + (18, -14, 10, -20, 6)[k]
        out += [(capsule([(x - 190, y), (x + 190, y)], 70), mix(COPPER, (120, 54, 20), .25), 26), (oval(x, y - 26, 222, 34), mix(COPPER, (255, 190, 130), .25), 18)]
    return out + [(oval(700, 1040, 128, 128), COPPER, 50), (ring(700, 1040, 104, 12), (255, 190, 132), 6), (poly(around(700, 1040, 54, 5, -math.pi / 2)), (255, 196, 140), 14)]


def thing_nail():
    return [(poly([(300, 1010), (372, 940), (800, 1440), (838, 1520), (756, 1484)]), IRON_, 34), (capsule([(262, 1030), (396, 898)], 62), mix(IRON_, (255, 255, 255), .2), 26)]


def thing_skull():
    out = [(oval(540, 1130, 250, 236), BONE, 190), (curve([(410, 1290), (670, 1290), (652, 1470), (540, 1496), (428, 1470)], True), BONE, 60)]
    for s in (-1, 1):
        out.append((oval(540 + s * 104, 1160, 70, 76), (38, 26, 46), 26))
    out.append((poly([(540, 1240), (572, 1310), (508, 1310)]), (38, 26, 46), 12))
    return out + [(capsule([(540 + 46 * k, 1390), (540 + 46 * k, 1470)], 9), (70, 54, 74), 4) for k in (-2, -1, 0, 1, 2)]


def thing_fourdrops():
    out = []
    for x, c in zip((180, 420, 660, 900), (VIOLET, BLUE, GREEN, RED_)):
        out += [(drop_path(x, 1250, .52), c, 60), (oval(x - 42, 1270, 15, 32), mix(c, (255, 255, 255), .7), 9)]
    return out


# ---------- fireworks ----------
def dusk(c, k=1.0):
    """A night sky with a breath of this colour."""
    return [mix(a_, c, k * v) for a_, v in zip(NIGHT_SKY, (.10, .20, .05, .34, .48))]


def dusk_land(c):
    return [mix(a_, c, v) for a_, v in zip(NIGHT_LAND, (.10, .18, .04, .28, .08))]


def rays(c, n, r0, r1, wide, droop=0.0, x=540, y=1160):
    out, w_ = [], mix(c, (255, 255, 255), .55)
    for k in range(n):
        q, long = 2 * math.pi * k / n, r1 * (1 if k % 2 else .78)
        pts = [(x + math.cos(q) * r, y + math.sin(q) * r + droop * (r / r1) ** 2.2) for r in np.linspace(r0, long, 6)]
        out.append((capsule(pts, wide), c if k % 2 else mix(c, (255, 255, 255), .25), wide / 2))
        out.append((oval(*pts[-1], wide * .95, wide * .95), w_, wide * .7))
    return out


def thing_rocket():
    out = [(capsule([(540, 1380), (540, 1660)], 18), WOODEN, 8), (curve([(480, 1400), (446, 1500), (500, 1480), (540, 1600), (584, 1480), (636, 1506), (600, 1400)], True), (255, 150, 40), 40), (curve([(506, 1400), (510, 1480), (540, 1530), (572, 1480), (574, 1400)], True), (255, 236, 150), 24)]
    out += [(poly([(440, 1060), (640, 1060), (640, 1400), (440, 1400)]), (236, 232, 226), 90)]
    out += [(poly([(440, 1110 + 110 * k), (640, 1070 + 110 * k), (640, 1122 + 110 * k), (440, 1162 + 110 * k)]), (216, 34, 52), 60) for k in range(3)]
    return out + [(poly([(410, 1070), (540, 850), (670, 1070)]), (216, 34, 52), 80)]


def thing_atom():
    out = [(ellipse_ring(540, 1210, 380, 128, t_, 20), (150, 176, 250), 10) for t_ in (0, math.pi / 3, -math.pi / 3)]
    out += [(oval(540 + 380 * math.cos(q) * math.cos(t_) - 128 * math.sin(q) * math.sin(t_), 1210 + 380 * math.cos(q) * math.sin(t_) + 128 * math.sin(q) * math.cos(t_), 36, 36), (255, 220, 90), 26) for t_, q in ((0, .5), (math.pi / 3, 2.6), (-math.pi / 3, 4.4))]
    return out + [(oval(540 + dx, 1210 + dy, 52, 52), c, 46) for dx, dy, c in ((-38, -24, (240, 96, 60)), (40, -28, (232, 226, 220)), (-30, 36, (232, 226, 220)), (38, 34, (240, 96, 60)), (0, 0, (255, 140, 80)))]


def thing_powders():
    out = []
    for x, c in zip((180, 420, 660, 900), (VIOLET, BLUE, GREEN, RED_)):
        out += [(curve([(x - 112, 1500), (x - 60, 1400), (x - 8, 1290), (x + 14, 1290), (x + 64, 1404), (x + 112, 1500)], True), mix((150, 150, 166), c, .42), 70), (capsule([(x - 116, 1512), (x + 116, 1512)], 34), (196, 200, 214), 14)]
    return out


def thing_bomb():
    return [(capsule([(600, 1010), (640, 930), (720, 900), (780, 940)], 20), (196, 160, 110), 9), (oval(540, 1250, 232, 232), (58, 54, 92), 200), (poly([(480, 1050), (600, 1006), (632, 1076), (510, 1120)]), (98, 92, 140), 30),
            (oval(450, 1150, 34, 24), (190, 190, 232), 16)] + [(capsule([(786, 944), (786 + 78 * math.cos(q), 944 + 78 * math.sin(q))], 13), (255, 214, 90), 6) for q in np.arange(8) * math.pi / 4] + [(oval(786, 944, 28, 28), (255, 250, 214), 18)]


def thing_fw_violet():
    return rays((150, 84, 255), 22, 60, 430, 20)


def thing_fw_blue():
    c = (44, 132, 255)
    return [(oval(x, y, 30, 30), c, 24) for x, y in around(540, 1170, 400, 24)] + [(oval(x, y, 24, 24), (130, 200, 255), 18) for x, y in around(540, 1170, 280, 18, .1)] + rays((90, 170, 255), 12, 40, 190, 15, y=1170)


def thing_fw_green():
    return rays((50, 220, 100), 20, 40, 420, 17, droop=210, y=1060)


def thing_fw_red():
    out = []
    for k in range(34):
        q = 2 * math.pi * k / 34
        x, y = 16 * math.sin(q) ** 3, 13 * math.cos(q) - 5 * math.cos(2 * q) - 2 * math.cos(3 * q) - math.cos(4 * q)
        out.append((capsule([(540 + 20 * x, 1180 - 20 * y), (540 + 25.5 * x, 1170 - 25.5 * y)], 25), (255, 54, 62), 12))
        if k % 2:
            out.append((oval(540 + 12 * x, 1190 - 12 * y, 15, 15), (255, 160, 150), 10))
    return out


def thing_fw_yellow():
    return rays((255, 196, 40), 16, 30, 400, 26)


def thing_fw_pale():
    return [(oval(x, y, 26, 26), (196, 208, 226), 18) for x, y in around(540, 1170, 400, 24)] + [(oval(x, y, 20, 20), (224, 230, 240), 14) for x, y in around(540, 1170, 280, 18, .1)] + rays((206, 214, 228), 12, 40, 190, 12, y=1170)


def thing_salt():
    out = [(curve([(420, 1120), (660, 1120), (710, 1500), (680, 1540), (400, 1540), (370, 1500)], True), (214, 232, 242), 70), (curve([(394, 1300), (686, 1300), (704, 1496), (676, 1526), (404, 1526), (376, 1496)], True), (252, 252, 252), 40)]
    out += [(curve([(420, 1130), (430, 1010), (540, 960), (650, 1010), (660, 1130)], True), IRON_, 60)]
    return out + [(oval(x, y, 12, 9), (40, 44, 60), 5) for x, y in ((480, 1040), (540, 1020), (600, 1040), (510, 1080), (570, 1080))]


def thing_skyline():
    out = []
    for x, w, h in ((60, 130, 320), (200, 110, 220), (330, 140, 400), (480, 110, 260), (610, 150, 460), (770, 120, 300), (900, 130, 380), (1030, 110, 240)):
        out.append((poly([(x - w / 2, 1640), (x - w / 2, 1640 - h), (x + w / 2, 1640 - h), (x + w / 2, 1640)]), (52, 50, 96), 30))
        out += [(poly([(x - 30 + 42 * i, 1620 - h + 70 * j), (x - 10 + 42 * i, 1620 - h + 70 * j), (x - 10 + 42 * i, 1652 - h + 70 * j), (x - 30 + 42 * i, 1652 - h + 70 * j)]), (255, 214, 120), 6) for i in range(2) for j in range(int(h / 90)) if (i + j + int(x)) % 3]
    for x, y, r, c in ((240, 960, 150, (150, 84, 255)), (560, 880, 170, (255, 60, 70)), (850, 1000, 150, (50, 220, 100))):
        out += rays(c, 12, 20, r, 12, x=x, y=y)
    return out


def thing_sparkler():
    return small_person() + rays((255, 206, 80), 14, 10, 150, 10, x=640, y=1300) + [(capsule([(624, 1372), (640, 1300)], 8), IRON_, 4)]


# ---------- cabbage ----------
def thing_cabbage():
    c = (126, 52, 158)
    out = [(oval(540, 1250, 270, 256), c, 200)]
    for s in (-1, 1):
        out += [(curve([(540 + s * x, y) for x, y in ((60, 1480), (230, 1420), (330, 1250), (300, 1080), (200, 1130), (190, 1290))], True), mix(c, (190, 110, 220), .35), 60), (curve([(540 + s * x, y) for x, y in ((10, 1040), (150, 1040), (190, 1180), (120, 1330), (30, 1400), (60, 1220))], True), mix(c, (170, 90, 205), .5), 46)]
        for pts in (((90, 1450), (230, 1350), (290, 1150)), ((160, 1410), (270, 1330)), ((30, 1380), (110, 1220), (120, 1080)), ((80, 1290), (150, 1200))):
            out.append((capsule([(540 + s * x, y) for x, y in pts], 11), (236, 214, 246), 5))
    return out


def thing_pot():
    out = [(capsule([(250, 1290), (150, 1290)], 44), (84, 88, 104), 20), (capsule([(830, 1290), (930, 1290)], 44), (84, 88, 104), 20), (curve([(260, 1180), (820, 1180), (810, 1480), (740, 1540), (340, 1540), (270, 1480)], True), (150, 158, 176), 130), (oval(540, 1184, 284, 56), (116, 52, 176), 30)]
    out += [(oval(x, y, r, r * .6), (186, 130, 232), 12) for x, y, r in ((430, 1180, 34), (560, 1196, 42), (660, 1174, 28))]
    return out + [(capsule([(x, 1100), (x + 34, 1040), (x - 10, 980), (x + 24, 900)], 24), (232, 222, 242), 10) for x in (400, 540, 680)]


def thing_spoon():
    return [(capsule([(300, 1480), (620, 1210)], 44), IRON_, 20), (curve([(560, 1250), (620, 1110), (780, 1030), (880, 1090), (840, 1230), (700, 1310)], True), mix(IRON_, (255, 255, 255), .2), 50), (curve([(600, 1200), (650, 1060), (760, 960), (850, 1040), (850, 1150), (720, 1240)], True), (252, 250, 244), 60)] + \
           [(oval(x, y, 15, 15), (252, 250, 244), 8) for x, y in ((820, 1290), (760, 1350), (860, 1390), (800, 1460), (740, 1480))]


def glass_cup(c, rim=True):
    return [(poly([(330, 960), (750, 960), (700, 1540), (380, 1540)]), GLASS, 40), (poly([(352, 1110), (728, 1110), (690, 1510), (390, 1510)]), c, 110), (oval(540, 1112, 186, 30), mix(c, (255, 255, 255), .4), 14), (capsule([(404, 1160), (424, 1430)], 16), mix(c, (255, 255, 255), .7), 7)]


def thing_darkcup():
    return glass_cup((56, 40, 84)) + [(poly([(536, 1150), (566, 1230), (524, 1300), (560, 1380), (540, 1470), (506, 1380), (540, 1300), (500, 1230)]), (226, 196, 255), 7)]


def thing_cup_violet():
    return glass_cup((128, 62, 224))


def thing_flask_blue():
    c = BLUE
    return [(poly([(474, 860), (606, 860), (606, 1120), (474, 1120)]), GLASS, 40), (oval(540, 1290, 268, 256), GLASS, 60), (curve([(300, 1250), (780, 1250), (772, 1390), (660, 1510), (540, 1532), (420, 1510), (308, 1390)], True), c, 130), (capsule([(456, 856), (624, 856)], 34), mix(GLASS, (90, 130, 160), .3), 14),
            (oval(540, 1250, 236, 30), mix(c, (255, 255, 255), .42), 14), (oval(400, 1350, 20, 50), mix(c, (255, 255, 255), .7), 9)]


def thing_flask_green():
    c = GREEN
    return [(poly([(470, 870), (610, 870), (610, 1080), (830, 1500), (800, 1550), (280, 1550), (250, 1500), (470, 1080)]), GLASS, 50), (poly([(412, 1240), (668, 1240), (800, 1500), (778, 1526), (302, 1526), (280, 1500)]), c, 120), (capsule([(450, 866), (630, 866)], 34), mix(GLASS, (90, 130, 160), .3), 14),
            (oval(540, 1242, 126, 20), mix(c, (255, 255, 255), .45), 10)] + [(oval(x, y, r, r), mix(c, (255, 255, 255), .6), 9) for x, y, r in ((470, 1400, 22), (580, 1340, 16), (620, 1450, 26), (420, 1470, 15))]


def thing_lemon_red():
    c, y_ = RED_, (255, 222, 60)
    out = glass_cup(c)[:4] + [(oval(740, 990, 150, 150), y_, 60), (oval(740, 990, 122, 122), (255, 250, 206), 20)]
    return out + [(poly([(740, 990), (740 + 108 * math.cos(q - .33), 990 + 108 * math.sin(q - .33)), (740 + 108 * math.cos(q + .33), 990 + 108 * math.sin(q + .33))]), (255, 232, 96), 18) for q in np.arange(7) * 2 * math.pi / 7]


def thing_gauge():
    out = []
    for k, c in enumerate((RED_, (236, 84, 150), VIOLET, BLUE, (30, 160, 160), GREEN)):
        q = np.linspace(math.pi * (1 + k / 6) + .03, math.pi * (1 + (k + 1) / 6) - .03, 7)
        out.append((capsule([(540 + 340 * math.cos(v), 1400 + 340 * math.sin(v)) for v in q], 110), c, 46))
    return out + [(poly([(520, 1394), (764, 1176), (556, 1420)]), (40, 34, 52), 14), (oval(540, 1404, 50, 50), (40, 34, 52), 30)]


def thing_berries():
    out = [(curve([(300, 1060), (420, 960), (560, 960), (460, 1060)], True), (60, 160, 80), 30), (curve([(600, 950), (740, 930), (840, 1010), (700, 1040)], True), (50, 140, 70), 30)]
    for x, y, r in ((360, 1190, 124), (700, 1160, 130), (530, 1120, 116), (270, 1400, 118), (800, 1390, 122), (520, 1380, 150)):
        out += [(oval(x, y, r, r), (62, 82, 196), r * .8), (poly([p for q in range(5) for p in ((x + r * .34 * math.cos(q * 1.2566), y - r * .3 + r * .26 * math.sin(q * 1.2566)), (x + r * .15 * math.cos(q * 1.2566 + .63), y - r * .3 + r * .12 * math.sin(q * 1.2566 + .63)))]), (28, 32, 104), 8)]
    return out


def thing_apple():
    return [(capsule([(540, 1060), (556, 960), (600, 900)], 24), (110, 66, 36), 10), (curve([(570, 980), (660, 890), (790, 900), (710, 990)], True), (70, 176, 76), 30),
            (curve([(540, 1060), (650, 1010), (780, 1070), (810, 1240), (740, 1430), (630, 1530), (540, 1510), (450, 1530), (340, 1430), (270, 1240), (300, 1070), (430, 1010)], True), (216, 32, 44), 190), (curve([(350, 1240), (364, 1140), (430, 1090), (404, 1180), (386, 1290)], True), (255, 180, 170), 18)]


def thing_leaf():
    half = ((0, 880), (50, 990), (130, 950), (118, 1100), (230, 1030), (262, 1090), (380, 1080), (330, 1190), (380, 1240), (230, 1330), (244, 1390), (90, 1370), (20, 1400))
    pts = [(540 + x, y) for x, y in half] + [(540 - x, y) for x, y in half[::-1]]
    out = [(capsule([(540, 1380), (546, 1500), (580, 1600)], 20), (140, 60, 30), 9), (poly(pts), (226, 62, 30), 80)]
    return out + [(capsule([(540, 1390), (540 + x, y)], 9), (255, 176, 90), 4) for x, y in ((0, 930), (200, 1100), (-200, 1100), (250, 1240), (-250, 1240))]


def thing_grapes():
    out = [(capsule([(540, 1010), (560, 900)], 26), (110, 76, 40), 11), (curve([(570, 950), (690, 860), (840, 900), (800, 1010), (660, 1030)], True), (80, 176, 80), 40)]
    for row, n in enumerate((5, 4, 5, 4, 3, 2, 1)):
        for k in range(n):
            out.append((oval(540 + (k - (n - 1) / 2) * 118, 1050 + 82 * row, 66, 66), mix((120, 40, 150), (166, 74, 206), ((k * 3 + row) % 4) / 3), 54))
    return out


def thing_fourcups():
    out = []
    for x, c in zip((180, 420, 660, 900), (VIOLET, BLUE, GREEN, RED_)):
        out += [(poly([(x - 100, 1080), (x + 100, 1080), (x + 78, 1480), (x - 78, 1480)]), GLASS, 26), (poly([(x - 88, 1170), (x + 88, 1170), (x + 70, 1462), (x - 70, 1462)]), c, 60), (oval(x, 1172, 86, 15), mix(c, (255, 255, 255), .45), 8)]
    return out


# ---------- the stories ----------
K, L = DARKWORD, LIGHTWORD
ROSE, TABLE, TILE = [(255, 240, 232), (250, 222, 212), (255, 250, 244), (240, 196, 186), (246, 210, 196)], [(222, 172, 124), (204, 150, 102), (186, 132, 86), (236, 192, 146), (168, 116, 76)], air((120, 210, 200))
SONG = (-.10, .50, .98, 1.48, 2.20, 3.05, 4.45, 5.15, 6.30, 7.80, 9.25)
STORIES = {
    "brush_blood": [
        (start(0), ROSE, tones((196, 60, 70), .25), hills(22, 8, 0, 1600), "blood", "BLOOD IS", "RED, RIGHT?", K, None),
        (start(1), PAPER, SAND, hills(20, 8, 1, 1580), "tubes", "THAT IS JUST", "THE KIND YOU KNOW", K, None),
        (start(2), air((90, 130, 220)), SAND, hills(20, 8, 2, 1600), "molecule", "OTHER ANIMALS USE", "OTHER CHEMISTRY", K, None),
        (start(3), NIGHT_SKY, NIGHT_LAND, hills(18, 8, 1, 1560), "darkdrop", "SO THEIR BLOOD", "CAN BE...", L, (200, 160, 255)),
        (SONG[0], air(VIOLET), tones(VIOLET), hills(40, 14, .4, 1540), "worm", "PEANUT WORM", "VIOLET", K, None),
        (SONG[1], air(BLUE), tones(BLUE), hills(30, 20, 2.2, 1600), "octopus", "OCTOPUS", "BLUE", K, None),
        (SONG[2], air(GREEN), tones(GREEN), hills(46, 10, 4.0, 1500), "lizard", "A RARE LIZARD", "GREEN", K, None),
        (SONG[3], air((250, 110, 90)), tones(RED_), hills(34, 16, 5.2, 1620), "cells", "AND YOU", "RED", K, None),
        (SONG[4], air((110, 200, 240)), tones((60, 150, 200)), hills(30, 12, 1, 1600), "bubbles", "ONE JOB: CARRY", "OXYGEN", K, None),
        (SONG[5], air((230, 150, 90)), tones((150, 80, 40)), hills(20, 8, 2, 1560), "copper", "BLUE BLOOD RUNS ON", "COPPER", K, None),
        (SONG[6], air((150, 165, 195)), tones((84, 94, 118)), hills(24, 10, 3, 1580), "nail", "YOURS RUNS ON", "IRON", K, None),
        (SONG[7], NIGHT_SKY, NIGHT_LAND, hills(20, 8, 1, 1560), "skull", "THAT GREEN STUFF", "WOULD KILL YOU", L, (130, 240, 140)),
        (SONG[8], air(GREEN), tones(GREEN), hills(46, 10, 4.0, 1500), "lizard", "THE LIZARD?", "TOTALLY FINE", K, None),
        (SONG[9], NIGHT_SKY, NIGHT_LAND, hills(18, 8, 2, 1560), "fourdrops", "RED WAS NEVER", "THE RULE", L, None),
        (SONG[10], ROSE, tones((196, 60, 70), .25), hills(22, 8, 0, 1600), "blood", "STILL THINK BLOOD IS", "RED?", K, None)],
    "brush_fire": [
        (start(0), dusk((70, 90, 220)), dusk_land((60, 70, 160)), hills(22, 8, 0, 1680), "rocket", "FIREWORK COLOURS ARE", "ALL METAL", L, None),
        (start(1), dusk((240, 120, 50)), dusk_land((200, 90, 40)), hills(20, 8, 1, 1620), "atom", "HEAT IT, AND ITS", "ATOMS GLOW", L, (255, 190, 90)),
        (start(2), dusk((120, 120, 200)), dusk_land((110, 110, 170)), hills(18, 8, 2, 1540), "powders", "EVERY METAL HAS", "ITS OWN COLOUR", L, None),
        (start(3), NIGHT_SKY, NIGHT_LAND, hills(18, 8, 1, 1560), "bomb", "THE FUSE IS LIT...", "YOU GET...", L, (255, 210, 100)),
        (SONG[0], dusk(VIOLET, 1.5), dusk_land(VIOLET), hills(40, 14, .4, 1640), "fw_violet", "STRONTIUM + COPPER", "VIOLET", L, (196, 156, 255)),
        (SONG[1], dusk(BLUE, 1.5), dusk_land(BLUE), hills(30, 20, 2.2, 1660), "fw_blue", "COPPER", "BLUE", L, (120, 190, 255)),
        (SONG[2], dusk(GREEN, 1.5), dusk_land(GREEN), hills(46, 10, 4.0, 1660), "fw_green", "BARIUM", "GREEN", L, (120, 240, 150)),
        (SONG[3], dusk(RED_, 1.5), dusk_land(RED_), hills(34, 16, 5.2, 1660), "fw_red", "STRONTIUM", "RED", L, (255, 120, 116)),
        (SONG[4], dusk((240, 180, 40), 1.4), dusk_land((220, 160, 40)), hills(30, 12, 1, 1660), "fw_yellow", "YELLOW?", "SODIUM", L, (255, 220, 100)),
        (SONG[5], air((120, 170, 220)), SAND, hills(20, 8, 2, 1560), "salt", "THE SAME SODIUM AS", "IN YOUR SALT", K, None),
        (SONG[6], dusk(BLUE, 1.5), dusk_land(BLUE), hills(24, 10, 3, 1660), "fw_blue", "BUT BLUE IS", "THE HARDEST", L, (120, 190, 255)),
        (SONG[7], dusk((150, 160, 180)), dusk_land((130, 140, 160)), hills(20, 8, 1, 1660), "fw_pale", "A LITTLE TOO HOT", "AND IT FADES", L, None),
        (SONG[8], dusk(BLUE, 1.8), dusk_land(BLUE), hills(30, 10, 4, 1660), "fw_blue", "SO A PERFECT BLUE", "IS PURE SKILL", L, (120, 190, 255)),
        (SONG[9], dusk((120, 60, 200), 1.2), NIGHT_LAND, hills(10, 4, 2, 1640), "skyline", "THE SHOW UP THERE", "IS CHEMISTRY", L, None),
        (SONG[10], dusk((240, 170, 60)), dusk_land((210, 150, 60)), hills(26, 10, 2, 1560), "sparkler", "NOW YOU CAN", "READ FIREWORKS", L, (255, 220, 120))],
    "brush_cabbage": [
        (start(0), TILE, TABLE, hills(8, 3, 0, 1500), "cabbage", "THIS CABBAGE IS", "A DETECTOR", K, None),
        (start(1), air((236, 160, 90)), TABLE, hills(8, 3, 1, 1520), "pot", "BOIL IT, AND", "KEEP THE WATER", K, None),
        (start(2), TILE, TABLE, hills(8, 3, 2, 1560), "spoon", "ADD THINGS FROM", "YOUR KITCHEN", K, None),
        (start(3), NIGHT_SKY, NIGHT_LAND, hills(8, 3, 1, 1530), "darkcup", "THE SAME WATER", "TURNS...", L, (200, 160, 255)),
        (SONG[0], air(VIOLET), tones(VIOLET), hills(40, 14, .4, 1530), "cup_violet", "NOTHING ADDED", "VIOLET", K, None),
        (SONG[1], air(BLUE), tones(BLUE), hills(30, 20, 2.2, 1540), "flask_blue", "BAKING SODA", "BLUE", K, None),
        (SONG[2], air(GREEN), tones(GREEN), hills(46, 10, 4.0, 1540), "flask_green", "WASHING SODA", "GREEN", K, None),
        (SONG[3], air((250, 110, 70)), tones(RED_), hills(34, 16, 5.2, 1540), "lemon_red", "LEMON", "RED", K, None),
        (SONG[4], PAPER, TABLE, hills(10, 4, 1, 1560), "gauge", "ACID OR NOT?", "IT KNOWS", K, None),
        (SONG[5], air((110, 130, 230)), tones((70, 86, 180)), hills(20, 8, 2, 1560), "berries", "THE SAME PIGMENTS", "PAINT BLUEBERRIES", K, None),
        (SONG[6], air((130, 200, 110)), tones((70, 150, 70)), hills(24, 10, 3, 1560), "apple", "RED", "APPLES", K, None),
        (SONG[7], air((250, 180, 70)), tones((206, 110, 40)), hills(30, 14, 4, 1580), "leaf", "RED AUTUMN", "LEAVES", K, None),
        (SONG[8], air((190, 120, 230)), tones((116, 70, 160)), hills(24, 8, 5, 1620), "grapes", "AND YOUR", "GRAPES", K, None),
        (SONG[9], NIGHT_SKY, NIGHT_LAND, hills(8, 3, 2, 1500), "fourcups", "ONE CABBAGE", "EVERY COLOUR", L, None),
        (SONG[10], TILE, TABLE, hills(8, 3, 0, 1500), "cabbage", "TRY IT", "THIS WEEKEND", K, None)],
}
for name_, beats in STORIES.items():                         # moments after the intro are counted from the first sung word
    STORIES[name_] = [(DROP + b[0], *b[1:]) if i > 3 else b for i, b in enumerate(beats)]
