#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib renderer. Draws at 2x with scanline shapes, box-downsamples to
1024x1024, and writes a PNG to /output/entry.png (falling back to ./out
when /output is not available, e.g. a local run).
"""
import math
import os
import struct
import zlib

S = 2            # supersampling factor
W = 1024         # final size
CW = W * S       # canvas size


def C(hexcode):
    h = hexcode.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CW * 3)

    def span(self, y, x1, x2, color):
        if y < 0 or y >= CW:
            return
        x1 = max(0, int(round(x1)))
        x2 = min(CW - 1, int(round(x2)))
        if x2 < x1:
            return
        i = (y * CW + x1) * 3
        n = x2 - x1 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rot_ellipse(self, cx, cy, rx, ry, deg, color):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
        exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        # ((x ca + y sa)/rx)^2 + ((-x sa + y ca)/ry)^2 <= 1, solve for x per row
        qa = (ca / rx) ** 2 + (sa / ry) ** 2
        for yy in range(int(cy - exty), int(cy + exty) + 1):
            dy = yy - cy
            qb = 2 * dy * ca * sa * (1 / rx ** 2 - 1 / ry ** 2)
            qc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
            disc = qb * qb - 4 * qa * qc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self.span(yy, cx + (-qb - root) / (2 * qa),
                      cx + (-qb + root) / (2 * qa), color)

    def rrect(self, x, y, w, h, r, color):
        x, y, w, h, r = x * S, y * S, w * S, h * S, r * S
        r = min(r, w / 2, h / 2)
        for yy in range(int(y), int(y + h)):
            inset = 0.0
            if yy < y + r:
                d = y + r - yy
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif yy > y + h - r:
                d = yy - (y + h - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self.span(yy, x + inset, x + w - inset - 1, color)

    def poly(self, pts, color):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i], xs[i + 1], color)

    def capsule(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, color)

    def curve(self, p0, p1, p2, width, color, taper=1.0):
        steps = 60
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            r = width / 2 * (1 - t + t * taper)
            self.circle(x, y, max(1.5, r), color)

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, color)

    def heart(self, cx, cy, size, color):
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t)
                 - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * size / 16, cy - y * size / 16))
        self.poly(pts, color)


def gradient(cv, top, bottom):
    for yy in range(CW):
        t = yy / (CW - 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        cv.span(yy, 0, CW - 1, col)


def flour_puff(cv, cx, cy, scale):
    """A soft cluster of overlapping cream circles with a warm shadow."""
    for dx, dy, r in [(-38, 10, 30), (0, -12, 42), (40, 8, 32), (8, 16, 36)]:
        cv.circle(cx + dx * scale, cy + dy * scale + 7 * scale,
                  r * scale, C("#e8c39a"))
    for dx, dy, r in [(-38, 10, 30), (0, -12, 42), (40, 8, 32), (8, 16, 36)]:
        cv.circle(cx + dx * scale, cy + dy * scale, r * scale, C("#fffaf0"))


def draw():
    cv = Canvas()
    # ---- warm kitchen wall ---------------------------------------------
    gradient(cv, C("#ffe3ae"), C("#f4a261"))
    # faint wall tiles
    for x in range(64, 1024, 128):
        cv.rect(x, 0, 3, 800, C("#f7c489"))
    for y in range(96, 800, 128):
        cv.rect(0, y, 1024, 3, C("#f7c489"))

    # arched window behind the robot: the halo that frames the joke
    cv.rrect(222, 46, 580, 780, 290, C("#8a4f2a"))
    cv.rrect(240, 64, 544, 744, 272, C("#ffefc4"))
    cv.ellipse(512, 300, 250, 215, C("#ffe6a8"))
    cv.circle(660, 185, 58, C("#ffd166"))          # low sun
    cv.circle(660, 185, 44, C("#ffe29a"))
    cv.rect(504, 64, 16, 744, C("#c97b4a"))         # window mullions
    cv.rect(240, 380, 544, 14, C("#c97b4a"))
    # rolling hills through the window
    cv.ellipse(350, 830, 300, 150, C("#a7c796"))
    cv.ellipse(690, 845, 320, 165, C("#8fb573"))

    # hanging lamps
    for lx, shade in [(128, "#e4572e"), (896, "#2a9d8f")]:
        cv.rect(lx - 3, 0, 6, 118, C("#6b3a22"))
        cv.circle(lx, 168, 62, C("#fff3cf"))       # glow
        cv.poly([(lx - 58, 168), (lx + 58, 168), (lx + 26, 108),
                 (lx - 26, 108)], C(shade))
        cv.circle(lx, 176, 17, C("#ffd166"))

    # bunting across the top corners
    for i, col in enumerate(["#e4572e", "#2a9d8f", "#ffd166", "#ef6f9c"]):
        x = 36 + i * 52
        cv.poly([(x, 26 + i * 7), (x + 44, 34 + i * 7), (x + 22, 78 + i * 7)],
                C(col))
        x = 988 - i * 52
        cv.poly([(x, 26 + i * 7), (x - 44, 34 + i * 7), (x - 22, 78 + i * 7)],
                C(col))

    # ---- counter ---------------------------------------------------------
    cv.poly([(0, 806), (1024, 806), (1024, 1024), (0, 1024)], C("#8a4f2a"))
    cv.poly([(0, 776), (1024, 776), (1024, 826), (0, 826)], C("#c97b4a"))
    cv.rect(0, 776, 1024, 10, C("#e0a266"))
    for x in range(90, 1024, 170):
        cv.rect(x, 836, 5, 188, C("#74401f"))
    cv.rect(0, 918, 1024, 5, C("#74401f"))
    # the little oven it just used, glowing under the counter
    cv.rrect(386, 856, 252, 142, 20, C("#5c3312"))
    cv.rrect(402, 888, 220, 94, 16, C("#3a2410"))
    cv.rrect(416, 900, 192, 70, 12, C("#e4572e"))
    cv.rrect(430, 910, 164, 50, 10, C("#ffb703"))
    cv.ellipse(512, 946, 58, 20, C("#7c3f1d"))     # next loaf, rising
    cv.capsule(402, 872, 622, 872, 12, C("#e0a266"))
    for kx in (446, 512, 578):
        cv.circle(kx, 872, 9, C("#ffd166"))
    # checkered towel hanging beside the oven
    cv.rrect(682, 848, 74, 128, 8, C("#fffaf0"))
    for ty in range(868, 976, 26):
        cv.rect(682, ty, 74, 9, C("#ef6f9c"))
    cv.rect(712, 848, 10, 128, C("#f4a261"))
    # cabinet knobs
    for kx in (175, 300, 800):
        cv.circle(kx, 892, 10, C("#ffd166"))

    # spilt flour + robot shadow on the counter
    cv.ellipse(512, 862, 235, 34, C("#74401f"))
    cv.ellipse(250, 852, 150, 26, C("#fffaf0"))
    cv.ellipse(770, 858, 130, 22, C("#fff3df"))

    # ---- flour sack, tipped, bottom left ---------------------------------
    cv.poly([(118, 700), (262, 668), (292, 850), (104, 850)], C("#7c4a26"))
    cv.poly([(128, 706), (254, 676), (280, 844), (116, 844)], C("#f2e3c6"))
    cv.poly([(128, 706), (254, 676), (262, 716), (136, 746)], C("#e3cda3"))
    cv.rrect(150, 736, 96, 96, 18, C("#e4572e"))
    cv.rrect(158, 744, 80, 80, 14, C("#fff6e0"))
    for dx, dy in [(-16, -14), (16, -14), (-16, 6), (16, 6), (0, -28)]:
        cv.ellipse(198 + dx, 784 + dy, 10, 17, C("#d98a3d"))
    cv.capsule(198, 756, 198, 816, 7, C("#b86428"))
    flour_puff(cv, 300, 838, 0.75)

    # ---- mixing bowl + rolling pin, bottom right -------------------------
    cv.capsule(742, 826, 918, 772, 34, C("#7c4a26"))
    cv.capsule(742, 826, 918, 772, 24, C("#e0a266"))
    cv.capsule(726, 832, 756, 820, 16, C("#b86428"))
    cv.capsule(904, 778, 934, 766, 16, C("#b86428"))
    cv.ellipse(838, 742, 92, 30, C("#1d6f64"))
    cv.poly([(746, 742), (930, 742), (892, 816), (784, 816)], C("#2a9d8f"))
    cv.ellipse(838, 742, 92, 30, C("#57b8a9"))
    cv.ellipse(838, 736, 66, 22, C("#f6e7c8"))     # dough waiting its turn
    cv.circle(812, 726, 24, C("#f6e7c8"))
    cv.circle(862, 724, 20, C("#f2e3c6"))

    # ---- arms (behind head/body, reaching up to the board) ---------------
    # viewer-left arm, straighter; viewer-right arm straining under the sag
    for pts in [[(402, 668), (318, 560), (292, 424)],
                [(622, 668), (716, 584), (738, 470)]]:
        for i in range(len(pts) - 1):
            cv.capsule(*pts[i], *pts[i + 1], 62, C("#17453f"))
        for i in range(len(pts) - 1):
            cv.capsule(*pts[i], *pts[i + 1], 44, C("#2a9d8f"))
        cv.circle(pts[1][0], pts[1][1], 27, C("#e4572e"))
        cv.circle(pts[1][0], pts[1][1], 17, C("#ffd166"))

    # ---- legs and feet: one flat, one on tiptoe with effort --------------
    cv.capsule(462, 812, 452, 856, 40, C("#17453f"))
    cv.capsule(462, 812, 452, 856, 28, C("#2a9d8f"))
    cv.capsule(566, 812, 592, 848, 40, C("#17453f"))
    cv.capsule(566, 812, 592, 848, 28, C("#2a9d8f"))
    cv.ellipse(442, 864, 52, 20, C("#17453f"))
    cv.ellipse(442, 858, 52, 20, C("#e4572e"))
    cv.ellipse(612, 856, 48, 19, C("#17453f"))
    cv.ellipse(612, 850, 48, 19, C("#e4572e"))

    # ---- body and apron ----------------------------------------------------
    cv.rrect(388, 618, 248, 232, 84, C("#17453f"))
    cv.rrect(400, 628, 224, 214, 76, C("#2a9d8f"))
    cv.ellipse(512, 700, 86, 66, C("#57b8a9"))     # belly light
    # apron
    cv.poly([(438, 648), (586, 648), (622, 846), (402, 846)], C("#d9c9a8"))
    cv.poly([(446, 656), (578, 656), (612, 838), (412, 838)], C("#fffaf0"))
    cv.capsule(446, 656, 578, 656, 16, C("#e4572e"))       # apron bib trim
    cv.capsule(452, 640, 486, 610, 13, C("#e4572e"))       # straps
    cv.capsule(572, 640, 538, 610, 13, C("#e4572e"))
    # pocket with a wooden spoon
    cv.rrect(548, 742, 62, 66, 12, C("#f2e3c6"))
    cv.capsule(584, 752, 606, 700, 11, C("#b86428"))
    cv.ellipse(610, 692, 15, 20, C("#e0a266"))
    # heart patch
    cv.heart(478, 724, 30, C("#ef6f9c"))
    # flour handprint on the apron
    cv.ellipse(472, 798, 24, 28, C("#e9dcc0"))
    for dx, dy in [(-26, -26), (-9, -34), (9, -34), (26, -24), (34, 2)]:
        cv.ellipse(472 + dx, 798 + dy, 8, 15, C("#e9dcc0"))
    # flour dust across the apron hem
    for dx, dy, r in [(-70, 826, 20), (-18, 836, 16), (44, 828, 22),
                      (92, 820, 14)]:
        cv.circle(512 + dx, dy, r, C("#f6ecd7"))

    # ---- head --------------------------------------------------------------
    # ear knobs
    for ex in (330, 694):
        cv.circle(ex, 522, 34, C("#17453f"))
        cv.circle(ex, 522, 26, C("#e4572e"))
        cv.circle(ex, 522, 12, C("#ffd166"))
    cv.rrect(324, 376, 376, 282, 96, C("#17453f"))
    cv.rrect(336, 388, 352, 258, 88, C("#7fc8bc"))
    cv.ellipse(512, 430, 150, 44, C("#a8ddd2"))    # crown light
    # red headband, knot flying on the right
    cv.poly([(348, 452), (676, 452), (676, 408), (348, 408)], C("#c93b22"))
    cv.poly([(348, 444), (676, 444), (676, 408), (348, 408)], C("#e4572e"))
    cv.poly([(672, 420), (742, 386), (724, 452), (676, 446)], C("#e4572e"))
    cv.poly([(672, 446), (736, 470), (692, 502), (668, 462)], C("#c93b22"))
    cv.circle(672, 430, 17, C("#ffd166"))
    # face screen
    cv.rrect(368, 462, 288, 176, 76, C("#123330"))
    cv.rrect(380, 472, 264, 156, 68, C("#1d4a45"))
    cv.ellipse(462, 502, 86, 30, C("#27635c"))     # screen sheen
    # hopeful brows, raised high
    cv.curve((408, 486), (444, 462), (486, 484), 13, C("#ffd166"))
    cv.curve((540, 484), (578, 460), (618, 486), 13, C("#ffd166"))
    # left eye: big and glowing
    cv.ellipse(450, 532, 30, 40, C("#ffb703"))
    cv.ellipse(450, 538, 17, 26, C("#5c3312"))
    cv.circle(441, 520, 9, C("#ffffff"))
    cv.circle(459, 548, 5, C("#ffe29a"))
    # right eye: squinting with pride (a happy squeezed arc)
    cv.curve((540, 536), (578, 510), (616, 536), 17, C("#ffb703"))
    cv.curve((548, 544), (578, 526), (608, 544), 7, C("#ffe29a"))
    # proud open smile
    cv.ellipse(512, 594, 38, 30, C("#7c2d12"))
    cv.ellipse(512, 608, 25, 16, C("#ef6f9c"))
    cv.rrect(494, 570, 36, 13, 6, C("#ffffff"))
    # rosy cheeks
    cv.ellipse(408, 582, 24, 15, C("#f4a261"))
    cv.ellipse(618, 582, 24, 15, C("#f4a261"))
    # flour splats on the face and crown: it lost the fight with the bag
    for dx, dy, r in [(596, 478, 17), (622, 500, 12), (578, 462, 10),
                      (402, 612, 13), (430, 626, 9)]:
        cv.circle(dx, dy, r, C("#fffaf0"))
    for dx, dy, r in [(382, 404, 26), (424, 392, 20), (356, 430, 17),
                      (648, 398, 15)]:
        cv.circle(dx, dy, r, C("#fffaf0"))
    cv.circle(512, 646, 9, C("#ffd166"))           # chin light

    # ---- the board, tilting under the loaf --------------------------------
    cv.capsule(196, 392, 836, 462, 44, C("#6b3a22"))
    cv.capsule(196, 384, 836, 454, 36, C("#b86428"))
    cv.capsule(216, 380, 816, 448, 14, C("#e0a266"))
    for t in (0.18, 0.42, 0.66, 0.88):             # wood grain knots
        x = 216 + (816 - 216) * t
        y = 380 + (448 - 380) * t
        cv.ellipse(x, y, 16, 6, C("#8a4f2a"))
    # mitten hands gripping the underside
    for hx, hy in [(292, 424), (738, 470)]:
        cv.circle(hx, hy, 34, C("#17453f"))
        cv.circle(hx, hy, 27, C("#f6e7c8"))
        for dx in (-18, 0, 18):
            cv.circle(hx + dx, hy - 24, 11, C("#f6e7c8"))

    # ---- the loaf: huge, lopsided, sagging off the right end --------------
    cv.rot_ellipse(516, 272, 322, 142, 9, C("#7c3f1d"))     # crust outline
    cv.rot_ellipse(512, 262, 312, 134, 9, C("#d98a3d"))     # main body
    cv.rot_ellipse(404, 208, 196, 108, -7, C("#e8a24e"))    # high left dome
    cv.rot_ellipse(668, 316, 182, 108, 20, C("#cf7c32"))    # sagging right
    cv.ellipse(796, 390, 72, 58, C("#cf7c32"))              # drooping tip
    cv.ellipse(812, 418, 42, 36, C("#c06f2a"))
    cv.rot_ellipse(512, 372, 246, 32, 9, C("#b86428"))      # bottom crust
    cv.rot_ellipse(430, 182, 156, 54, -9, C("#f4bd6b"))     # top light
    cv.rot_ellipse(640, 262, 110, 42, 16, C("#e8a24e"))
    # scored slashes, pale and proud: wide openings in the crust
    for cx, cy in [(374, 222), (520, 204), (656, 240)]:
        cv.rot_ellipse(cx, cy, 58, 19, 26, C("#b86428"))
        cv.rot_ellipse(cx, cy - 3, 50, 14, 26, C("#f6e7c8"))
        cv.rot_ellipse(cx, cy - 4, 36, 7, 26, C("#fff6e0"))
    # flour dusting and speckles on the crust
    for dx, dy, r in [(330, 160, 22), (386, 142, 16), (560, 160, 14),
                      (712, 250, 13)]:
        cv.circle(dx, dy, r, C("#fff3df"))
    for dx, dy in [(280, 260), (380, 300), (500, 312), (620, 338),
                   (730, 330), (452, 262), (668, 286)]:
        cv.circle(dx, dy, 6, C("#9a5522"))
    # crumbs escaping the droop
    for dx, dy, r in [(858, 452, 11), (884, 502, 8), (838, 528, 7),
                      (902, 438, 6)]:
        cv.circle(dx, dy, r, C("#d98a3d"))
        cv.circle(dx - 3, dy - 3, r // 2, C("#f4bd6b"))
    # motion arcs by the sliding tip
    cv.curve((842, 356), (884, 392), (876, 442), 9, C("#fff3df"))
    cv.curve((868, 336), (922, 384), (912, 448), 9, C("#ffe6a8"))

    # steam curls and sparkles: fresh out of the oven, somehow
    cv.curve((392, 124), (356, 86), (402, 52), 20, C("#fff6e0"), taper=0.35)
    cv.curve((544, 110), (508, 72), (554, 40), 20, C("#fff6e0"), taper=0.35)
    cv.heart(668, 108, 26, C("#ef6f9c"))
    cv.star(238, 250, 30, C("#ffd166"))
    cv.star(806, 196, 24, C("#ffd166"))
    cv.star(160, 470, 20, C("#ffe29a"))
    cv.star(884, 586, 20, C("#ffe29a"))

    # flour clouds where the fight happened
    flour_puff(cv, 206, 420, 0.8)
    flour_puff(cv, 822, 500, 0.65)
    flour_puff(cv, 404, 852, 0.6)
    flour_puff(cv, 636, 858, 0.55)
    # stray flour specks in the air
    for dx, dy, r in [(268, 540, 7), (760, 620, 8), (318, 640, 6),
                      (706, 700, 6), (150, 600, 7), (880, 660, 7)]:
        cv.circle(dx, dy, r, C("#fffaf0"))

    return cv


def downsample(cv):
    """2x2 box average from the supersampled canvas to 1024x1024 RGB rows."""
    rows = []
    buf = cv.buf
    stride = CW * 3
    for y in range(W):
        row = bytearray(W * 3)
        base = (2 * y) * stride
        for x in range(W):
            i = base + 6 * x
            j = i + stride
            o = 3 * x
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    rows = downsample(draw())
    try:
        os.makedirs("/output", exist_ok=True)
        out = "/output/entry.png"
        size = write_png(out, rows)
    except OSError:
        os.makedirs("out", exist_ok=True)
        out = os.path.join("out", "entry.png")
        size = write_png(out, rows)
    print(f"wrote {out} {W}x{W} {size} bytes")


if __name__ == "__main__":
    main()
