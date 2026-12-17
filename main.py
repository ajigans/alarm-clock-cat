#!/usr/bin/env python3
"""The world's most useless alarm clock tries everything to wake a sleepy orange cat. No text.

Pure standard library. Renders at 2x and downsamples for smooth edges,
then writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW, CH = W * SS, H * SS

# Palette: limited, punchy, editorial.
INK = (43, 32, 40)
WALL = (250, 231, 199)
WALL_D = (244, 214, 172)
FLOOR = (196, 132, 92)
FLOOR_D = (172, 108, 74)
RUG = (176, 62, 66)
RUG_D = (148, 46, 54)
SOFA = (38, 128, 134)
SOFA_D = (27, 98, 106)
SOFA_L = (74, 158, 160)
CUSHION = (238, 172, 62)
CUSHION_D = (205, 138, 40)
FLUFF = (255, 252, 244)
FLUFF_SH = (232, 222, 205)
GOLD = (232, 164, 76)
GOLD_D = (196, 122, 48)
GOLD_L = (247, 196, 116)
CREAM = (255, 236, 205)
PINK = (244, 140, 140)
RED = (205, 52, 56)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def fill_all(self, color):
        self.px[:] = bytes(color) * (CW * CH)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
        exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
        for y in range(int(cy - exty), int(cy + exty) + 1):
            dy = y - cy
            # Solve ellipse equation for x at this y.
            a = (cr / rx) ** 2 + (sr / ry) ** 2
            b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            c = (sr * dy / rx) ** 2 + (cr * dy / ry) ** 2 - 1
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self._span(y, cx + (-b - sq) / (2 * a), cx + (-b + sq) / (2 * a), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def line(self, pts, width, color):
        r = width / 2
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
            for i in range(steps + 1):
                t = i / steps
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def bezier(self, p0, p1, p2, p3=None, n=40):
        pts = []
        for i in range(n + 1):
            t = i / n
            if p3 is None:
                x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
                y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
            else:
                x = ((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0]
                     + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0])
                y = ((1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1]
                     + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        return pts

    def curve(self, p0, p1, p2, width, color, p3=None):
        self.line(self.bezier(p0, p1, p2, p3), width, color)

    def shape(self, pts, fill, outline=INK, ow=7):
        """Filled polygon with a confident ink outline."""
        self.polygon(pts, fill)
        self.line(pts + [pts[0]], ow, outline)

    def blob(self, cx, cy, r, fill=FLUFF, outline=INK, ow=6, seed=1):
        """A cloud of cushion fluff: overlapping circles, inked silhouette."""
        bumps = []
        for i in range(9):
            a = i / 9 * math.tau + seed
            d = r * (0.55 + 0.18 * math.sin(seed * 7 + i * 2.3))
            bumps.append((cx + d * math.cos(a), cy + d * 0.72 * math.sin(a),
                          r * (0.42 + 0.13 * math.cos(seed * 3 + i * 1.7))))
        for x, y, br in bumps:
            self.circle(x, y, br + ow / 2, outline)
        self.circle(cx, cy, r * 0.72 + ow / 2, outline)
        for x, y, br in bumps:
            self.circle(x, y, br, fill)
        self.circle(cx, cy, r * 0.72, fill)
        # A couple of soft inner curls so it reads as stuffing, not snow.
        self.curve((cx - r * 0.35, cy + r * 0.1), (cx - r * 0.1, cy - r * 0.25),
                   (cx + r * 0.2, cy + r * 0.05), 4, FLUFF_SH)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=INK, ow=7):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.shape(pts, fill, outline, ow)


# --- Tiny stroke font for the speech bubble -------------------------------
GLYPHS = {
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'C': [[(.95, .18), (.55, 0), (.12, .18), (0, .5), (.12, .82), (.55, 1), (.95, .82)]],
    'D': [[(0, 0), (0, 1)], [(0, 0), (.55, 0), (.95, .3), (.95, .7), (.55, 1), (0, 1)]],
    'E': [[(.9, 0), (0, 0), (0, 1), (.9, 1)], [(0, .5), (.7, .5)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5), (.1, .12), (.5, 0)]],
    'P': [[(0, 1), (0, 0), (.62, 0), (.95, .22), (.62, .48), (0, .48)]],
    'S': [[(.92, .15), (.5, 0), (.12, .15), (.15, .42), (.85, .58), (.88, .85), (.5, 1), (.08, .85)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'V': [[(0, 0), (.5, 1), (1, 0)]],
    'W': [[(0, 0), (.22, 1), (.5, .35), (.78, 1), (1, 0)]],
    'R': [[(0, 1), (0, 0), (.62, 0), (.95, .22), (.62, .48), (0, .48)], [(.5, .48), (.95, 1)]],
    'Y': [[(0, 0), (.5, .45), (1, 0)], [(.5, .45), (.5, 1)]],
    'U': [[(0, 0), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, 0)]],
    'F': [[(.9, 0), (0, 0), (0, 1)], [(0, .48), (.68, .48)]],
    'J': [[(.85, 0), (.85, .78), (.6, 1), (.2, .95), (0, .72)]],
    'K': [[(0, 0), (0, 1)], [(.92, 0), (0, .52), (.95, 1)]],
    'L': [[(0, 0), (0, 1), (.9, 1)]],
    'Q': [[(.5, 0), (.9, .12), (1, .5), (.9, .88), (.5, 1), (.1, .88), (0, .5), (.1, .12), (.5, 0)], [(.62, .72), (1, 1)]],
    'Z': [[(0, 0), (1, 0), (0, 1), (1, 1)]],
    'X': [[(0, 0), (1, 1)], [(1, 0), (0, 1)]],
    'G': [[(.95, .18), (.55, 0), (.12, .18), (0, .5), (.12, .82), (.55, 1), (.95, .82), (.95, .55), (.55, .55)]],
    'B': [[(0, 0), (0, 1)], [(0, 0), (.6, 0), (.9, .2), (.6, .46), (0, .46)], [(0, .46), (.68, .46), (.95, .7), (.68, 1), (0, 1)]],
    '%': [[(.95, 0), (.05, 1)], [(.22, .05), (.42, .2), (.22, .35), (.02, .2), (.22, .05)],
          [(.78, .65), (.98, .8), (.78, .95), (.58, .8), (.78, .65)]],
    '1': [[(.3, .18), (.58, 0), (.58, 1)], [(.3, 1), (.85, 1)]],
    '0': [[(.5, 0), (.88, .12), (.95, .5), (.88, .88), (.5, 1), (.12, .88), (.05, .5), (.12, .12), (.5, 0)]],
    '.': [[(.5, .97), (.52, .97)]],
    '!': [[(.5, 0), (.5, .72)], [(.5, .97), (.52, .97)]],
}


def draw_text(cv, text, cx, cy, size, color=INK):
    """Centered hand-lettered text; size is cap height in px."""
    adv = size * 0.78
    width = adv * len(text) - size * 0.18
    x = cx - width / 2
    for ch in text:
        if ch != ' ':
            for stroke in GLYPHS[ch]:
                pts = [(x + gx * size * 0.6, cy - size / 2 + gy * size) for gx, gy in stroke]
                cv.line(pts, max(4, size * 0.13), color)
        x += adv


def draw():
    cv = Canvas()
    WALL = (70, 78, 128)
    WALL_D = (54, 60, 104)
    FLOOR = (150, 104, 74)
    FLOOR_D = (122, 80, 56)
    BED = (96, 140, 210)
    BED_D = (70, 108, 176)
    BLANKET = (240, 120, 130)
    BLANKET_D = (208, 90, 104)
    ORANGE = (240, 150, 64)
    ORANGE_D = (206, 108, 40)
    ORANGE_L = (252, 196, 128)
    CLOCK = (232, 84, 84)
    CLOCK_D = (196, 58, 58)
    BELL = (250, 196, 64)
    cv.fill_all(WALL)
    # Window with dawn breaking: it is morning and the cat does not care.
    cv.rrect(700, 60, 970, 330, 20, (252, 214, 140), INK, 8)
    cv.circle(900, 260, 62, (252, 170, 80))
    cv.circle(900, 260, 48, (255, 196, 96))
    cv.line([(835, 60), (835, 330)], 8, INK)
    cv.line([(700, 195), (970, 195)], 8, INK)
    # Wall picture, tilted by all the ringing.
    cv.shape([(96, 96), (300, 76), (314, 230), (110, 250)], CREAM, INK, 7)
    cv.circle(196, 150, 34, BELL)
    cv.shape([(120, 236), (190, 168), (244, 214), (278, 182), (302, 224)], (120, 190, 140), INK, 5)
    # Floor.
    cv.rect(0, 760, 1024, 1024, FLOOR)
    cv.line([(0, 760), (1024, 760)], 9, INK)
    for i in range(3):
        cv.line([(0, 832 + i * 66), (1024, 820 + i * 66)], 4, FLOOR_D)
    # Rug.
    cv.ellipse(560, 940, 380, 56, (120, 90, 150))
    cv.ellipse(560, 940, 320, 44, (146, 112, 176))

    # ---- Bed with the impossibly sleepy cat --------------------------------
    cv.rrect(420, 560, 990, 800, 30, BED_D, INK, 8)          # headboard side
    cv.rrect(400, 660, 1000, 830, 26, BED, INK, 8)           # mattress
    cv.rrect(400, 730, 1000, 830, 24, BLANKET, INK, 7)       # blanket
    for i in range(5):
        cv.curve((470 + i * 110, 736), (510 + i * 110, 786), (470 + i * 110, 824), 6, BLANKET_D)
    cv.rrect(440, 596, 660, 690, 40, WHITE, INK, 7)          # pillow
    cv.rrect(452, 606, 648, 680, 34, CREAM)
    # Cat body sprawled on its back across pillow and blanket, belly up.
    body = cv.bezier((560, 620), (700, 596), (830, 640), (876, 724), n=20)
    body += cv.bezier((876, 724), (820, 788), (640, 792), (548, 748), n=14)[1:]
    body += cv.bezier((548, 748), (508, 688), (512, 636), (560, 620), n=16)[1:]
    cv.shape(body, ORANGE, INK, 9)
    cv.ellipse(712, 712, 118, 58, ORANGE_L, rot=-0.08)       # belly
    for sx, sy in ((640, 648), (760, 640), (830, 676)):
        cv.curve((sx - 24, sy), (sx, sy + 16), (sx + 24, sy), 10, ORANGE_D)
    # Hind legs kicked out, utterly relaxed.
    cv.curve((852, 730), (930, 716), (966, 660), 56, INK)
    cv.curve((852, 730), (930, 716), (966, 660), 42, ORANGE)
    cv.ellipse(972, 646, 40, 30, INK, rot=0.5)
    cv.ellipse(972, 646, 33, 24, ORANGE_L, rot=0.5)
    cv.curve((820, 762), (900, 782), (950, 756), 52, INK)
    cv.curve((820, 762), (900, 782), (950, 756), 38, ORANGE)
    cv.ellipse(962, 748, 38, 28, INK, rot=-0.3)
    cv.ellipse(962, 748, 31, 22, ORANGE_L, rot=-0.3)
    # Tail draped off the bed, tip twitching in a dream.
    cv.curve((880, 760), (952, 820), (920, 916), 44, INK)
    cv.curve((880, 760), (952, 820), (920, 916), 32, ORANGE)
    cv.curve((920, 916), (906, 950), (866, 946), 32, INK)
    cv.curve((920, 916), (906, 950), (866, 946), 22, ORANGE_L)
    # Front paws curled in the air.
    for px, py in ((636, 640), (724, 624)):
        cv.curve((px, py + 40), (px - 6, py), (px + 16, py - 30), 44, INK)
        cv.curve((px, py + 40), (px - 6, py), (px + 16, py - 30), 32, ORANGE)
        cv.ellipse(px + 20, py - 40, 30, 26, INK)
        cv.ellipse(px + 20, py - 40, 24, 20, ORANGE_L)
    # Head flopped sideways on the pillow, eyes shut, tongue out.
    cv.shape([(452, 560), (430, 462), (526, 512)], ORANGE, INK, 8)
    cv.shape([(462, 536), (452, 484), (502, 514)], PINK, INK, 5)
    cv.shape([(596, 548), (650, 466), (540, 500)], ORANGE, INK, 8)
    cv.shape([(586, 530), (618, 486), (558, 510)], PINK, INK, 5)
    cv.ellipse(540, 606, 104, 92, INK, rot=0.18)
    cv.ellipse(540, 602, 97, 86, ORANGE, rot=0.18)
    cv.ellipse(540, 640, 56, 40, CREAM, rot=0.18)
    cv.shape([(524, 618), (556, 618), (540, 636)], PINK, INK, 5)
    # Tongue lolling out.
    cv.ellipse(566, 662, 20, 30, PINK, rot=0.4)
    cv.line([(558, 642), (574, 684)], 5, (220, 120, 140))
    # Closed happy eyes.
    cv.curve((462, 586), (486, 602), (512, 588), 10, INK)
    cv.curve((566, 580), (592, 596), (616, 580), 10, INK)
    for sx in (510, 540, 570):
        cv.line([(sx, 528), (sx - 4, 556)], 9, ORANGE_D)
    for wy, tilt in ((622, -10), (642, 4)):
        cv.line([(486, wy), (404, wy + tilt)], 6, WHITE)
        cv.line([(594, wy - 8), (676, wy - 8 + tilt)], 6, WHITE)
    cv.ellipse(462, 628, 22, 13, PINK, rot=0.3)
    # Sleep bubbles drifting up.
    for bx, by, br in ((452, 440, 16), (486, 392, 24), (534, 330, 34)):
        cv.circle(bx, by, br, (190, 220, 250))
        cv.circle(bx - br // 3, by - br // 3, max(4, br // 3), WHITE)

    # ---- The useless alarm clock, giving everything it has ------------------
    # Sound arcs blasting toward the cat.
    for r in (70, 116, 162):
        pts = []
        for i in range(13):
            a = -0.9 + i * (1.8 / 12)
            pts.append((352 + r * 0.92 * __import__("math").cos(a),
                        520 + r * __import__("math").sin(a)))
        cv.line(pts, 12, BELL)
    # Legs straining, one foot braced.
    cv.curve((196, 700), (168, 782), (140, 842), 40, INK)
    cv.curve((196, 700), (168, 782), (140, 842), 28, CLOCK_D)
    cv.ellipse(132, 856, 48, 22, INK)
    cv.curve((292, 700), (330, 776), (372, 824), 40, INK)
    cv.curve((292, 700), (330, 776), (372, 824), 28, CLOCK_D)
    cv.ellipse(388, 834, 48, 22, INK)
    # Bells, one cracked and drooping.
    cv.line([(168, 392), (116, 322)], 18, INK)
    cv.ellipse(104, 300, 66, 44, INK, rot=-0.6)
    cv.ellipse(104, 300, 58, 37, BELL, rot=-0.6)
    cv.line([(322, 392), (384, 330)], 18, INK)
    cv.ellipse(402, 322, 62, 40, INK, rot=0.9)
    cv.ellipse(402, 322, 54, 33, (206, 164, 92), rot=0.9)
    cv.line([(378, 296), (402, 322), (390, 348)], 7, INK)  # crack
    # Hammer between bells, mid-ring, motion lines.
    cv.line([(244, 404), (244, 330)], 16, INK)
    cv.circle(244, 318, 26, INK)
    cv.circle(244, 318, 19, CLOCK)
    for mx, my in ((196, 286), (244, 262), (292, 286)):
        cv.line([(mx, my), (mx + (mx - 244) // 3, my - 26)], 9, BELL)
    # Body.
    cv.circle(244, 552, 168, INK)
    cv.circle(244, 552, 158, CLOCK)
    cv.circle(244, 552, 128, INK)
    cv.circle(244, 552, 120, CREAM)
    # Hour ticks.
    import math
    for i in range(12):
        a = i * math.pi / 6
        r1 = 96 if i % 3 == 0 else 104
        cv.line([(244 + r1 * math.sin(a), 552 - r1 * math.cos(a)),
                 (244 + 114 * math.sin(a), 552 - 114 * math.cos(a))],
                10 if i % 3 == 0 else 6, INK)
    # Hands at seven, second hand spinning.
    cv.line([(244, 552), (244, 462)], 16, INK)
    cv.line([(244, 552), (318, 592)], 13, INK)
    cv.line([(244, 552), (172, 486)], 7, RED)
    cv.circle(244, 552, 17, INK)
    cv.circle(244, 552, 10, BELL)
    # Exhausted face on the dial: squeezed eyes, wailing open mouth.
    cv.line([(178, 506), (206, 522)], 11, INK)
    cv.line([(178, 522), (206, 506)], 11, INK)
    cv.line([(282, 506), (310, 522)], 11, INK)
    cv.line([(282, 522), (310, 506)], 11, INK)
    cv.ellipse(244, 632, 40, 34, INK)
    cv.ellipse(244, 644, 26, 18, PINK)
    cv.ellipse(168, 584, 24, 15, PINK, rot=0.3)
    cv.ellipse(320, 584, 24, 15, PINK, rot=-0.3)
    # Sweat drops flying off.
    for dx, dy in ((96, 430), (392, 446), (120, 640), (372, 628)):
        cv.shape([(dx, dy - 26), (dx + 15, dy + 8), (dx, dy + 20), (dx - 15, dy + 8)],
                 (140, 200, 250), INK, 5)
    # One arm banging a tiny cymbal, the other waving a feather at the cat.
    cv.curve((110, 580), (52, 640), (44, 716), 38, INK)
    cv.curve((110, 580), (52, 640), (44, 716), 26, CLOCK_D)
    cv.ellipse(48, 742, 58, 20, INK, rot=0.25)
    cv.ellipse(48, 738, 52, 16, BELL, rot=0.25)
    cv.curve((378, 560), (446, 520), (486, 452), 38, INK)
    cv.curve((378, 560), (446, 520), (486, 452), 26, CLOCK_D)
    # Feather.
    feather = cv.bezier((492, 448), (540, 380), (560, 320), (548, 262), n=16)
    feather += cv.bezier((548, 262), (506, 300), (484, 380), (492, 448), n=16)[1:]
    cv.shape(feather, (150, 210, 250), INK, 6)
    cv.curve((492, 448), (516, 360), (540, 280), 6, INK)
    # Spent props on the floor: fallen mallet and a deflated party horn.
    cv.line([(120, 920), (210, 884)], 16, (150, 104, 74))
    cv.rrect(196, 850, 258, 896, 14, CLOCK, INK, 6)
    cv.shape([(300, 936), (392, 908), (392, 952)], BELL, INK, 6)
    cv.curve((392, 930), (436, 922), (452, 946), 10, RED)
    return cv


def write_png(cv, path):
    raw = bytearray()
    px, stride = cv.px, CW * 3
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * stride
        r1 = r0 + stride
        for x in range(W):
            i = r0 + 6 * x
            j = r1 + 6 * x
            raw.append((px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2)
            raw.append((px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2)
            raw.append((px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    write_png(draw(), "/output/entry.png")
