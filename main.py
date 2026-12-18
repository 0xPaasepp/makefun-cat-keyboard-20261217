#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Pure-stdlib flat-vector illustration rendered in code: a big orange tabby
caught sitting on a keyboard, one paw still planted on the depressed keys,
the other paw raised in denial, wide innocent eyes, and the gibberish it
typed glowing on the monitor behind it. Drawn at 2x and box-downsampled
to a 1024x1024 PNG at /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = H = 1024 * SS      # internal canvas; output is 1024x1024


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# palette
INK = C("#2b1d3a")        # cartoon outline, deep plum
WALL_TOP = C("#241b4d")
WALL_BOT = C("#3a2560")
GLOW = C("#ffb45e")
DESK = C("#7a4a2b")
DESK_D = C("#5d3720")
MON_BEZEL = C("#1d1a33")
SCREEN = C("#dff6ff")
SCREEN_BAR = C("#9fd8ef")
PAGE = C("#ffffff")
GLYPH = C("#274b73")
GLYPH_HOT = C("#e5484d")
KB_BODY = C("#33304f")
KB_EDGE = C("#211e3a")
KEY = C("#f4ead8")
KEY_SH = C("#cbb894")  # warm key shadow
KEY_DOWN = C("#ffb45e")
KEY_DOWN_SH = C("#e07b39")
FUR = C("#f59b3c")
FUR_D = C("#d97a26")
FUR_L = C("#ffc478")
CREAM = C("#fff1dc")
PINK = C("#ff8fab")
PINK_D = C("#e56b8c")
NOSE = C("#e5484d")
EYE_W = C("#ffffff")
PUPIL = C("#241832")
BLUSH = C("#ff9e7a")


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[i:i + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            b = self.buf
            r, g, bl = col
            for k in range(i, i + n * 3, 3):
                b[k] = int(b[k] + (r - b[k]) * a)
                b[k + 1] = int(b[k + 1] + (g - b[k + 1]) * a)
                b[k + 2] = int(b[k + 2] + (bl - b[k + 2]) * a)

    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=255):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = y0 + r - y
                dx = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif y > y1 - r:
                dy = y - (y1 - r)
                dx = r - math.sqrt(max(0.0, r * r - dy * dy))
            else:
                dx = 0
            self.span(y, x0 + dx, x1 - dx, col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], col, alpha)

    def line(self, x0, y0, x1, y1, width, col, alpha=255):
        """Thick round-capped segment, stamped as small ellipses."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, width * 0.4)))
        px = py = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
            if px is not None:
                self.line(px, py, x, y, width, col, alpha)
            px, py = x, y

    def outlined_ellipse(self, cx, cy, rx, ry, col, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, col)

    def outlined_poly(self, pts, col, grow=9):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        big = []
        for x, y in pts:
            d = math.hypot(x - cx, y - cy) or 1
            big.append((x + (x - cx) / d * grow, y + (y - cy) / d * grow))
        self.poly(big, INK)
        self.poly(pts, col)


def S(v):
    """Scale a 1024-space coordinate to the supersampled canvas."""
    return v * SS


# 5x7 bitmap glyphs for the gibberish on screen (rows top->bottom).
FONT = {
    "a": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "s": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "d": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "f": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "g": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "h": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "j": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "k": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "l": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "w": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "e": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "r": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "t": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "u": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "i": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "o": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "p": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "x": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "c": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "v": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "b": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "n": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "m": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    ";": ["..#..", "..#..", ".....", "..#..", "..#..", ".#...", "....."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "[": [".####", ".#...", ".#...", ".#...", ".#...", ".#...", ".####"],
    "]": ["####.", "...#.", "...#.", "...#.", "...#.", "...#.", "####."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "/": ["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
}


def draw_text(cv, x, y, text, scale, col):
    """Draw bitmap text; x,y,scale in 1024-space."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph:
            for row, line in enumerate(glyph):
                for col_i, px in enumerate(line):
                    if px == "#":
                        cv.rect(S(cx + col_i * scale), S(y + row * scale),
                                S(cx + (col_i + 1) * scale) - 1,
                                S(y + (row + 1) * scale) - 1, col)
        cx += 6 * scale
    return cx


def draw_monitor(cv):
    # stand + neck behind the desk line
    cv.poly([(S(215), S(470)), (S(300), S(470)), (S(330), S(610)),
             (S(185), S(610))], MON_BEZEL)
    cv.rrect(S(120), S(596), S(395), S(626), S(14), MON_BEZEL)
    # bezel + glowing screen
    cv.rrect(S(38), S(66), S(522), S(492), S(26), INK)
    cv.rrect(S(50), S(78), S(510), S(480), S(20), MON_BEZEL)
    cv.rrect(S(72), S(100), S(488), S(442), S(12), SCREEN)
    # window chrome
    cv.rrect(S(72), S(100), S(488), S(146), S(12), SCREEN_BAR)
    cv.rect(S(72), S(132), S(488), S(146), SCREEN_BAR)
    for i, col in enumerate([C("#e5484d"), C("#ffb45e"), C("#3ecf8e")]):
        cv.ellipse(S(102 + i * 34), S(123), S(11), S(11), col)
    cv.rrect(S(210), S(112), S(400), S(134), S(10), PAGE)
    # document page
    cv.rrect(S(96), S(164), S(464), S(424), S(8), PAGE)
    # a couple of innocent real lines, then the cat's gibberish takes over
    cv.rrect(S(118), S(182), S(330), S(196), S(7), C("#b9d4e8"))
    cv.rrect(S(118), S(208), S(272), S(222), S(7), C("#b9d4e8"))
    lines = [
        ("asdfghjkl;;;;", GLYPH),
        ("qwertyuiop[]", GLYPH),
        ("zxcvbnm,,,,", GLYPH_HOT),
        (";;;;lkjhgfds", GLYPH),
        ("1234567890-=", GLYPH),
    ]
    y = 240
    for text, col in lines:
        draw_text(cv, 118, y, text, 3.6, col)
        y += 36
    # blinking cursor after the last line
    cv.rect(S(118 + 13 * 6 * 3.6), S(y - 36), S(118 + 13 * 6 * 3.6 + 12),
            S(y - 36 + 25), GLYPH_HOT)


def draw_keyboard(cv):
    # desk
    cv.rect(0, S(742), W, H, DESK)
    cv.rect(0, S(742), W, S(758), DESK_D)
    for i in range(5):
        cv.line(S(-40), S(820 + i * 46), S(1064), S(796 + i * 46), S(3),
                DESK_D, alpha=90)
    # keyboard body: perspective trapezoid in the foreground
    body = [(S(96), S(726)), (S(928), S(726)), (S(1006), S(1024)),
            (S(18), S(1024))]
    cv.poly([(x, y + S(16)) for x, y in body], KB_EDGE)
    cv.poly(body, KB_BODY)
    # key rows in perspective: (top y, height, left x, right x, count)
    rows = [
        (742, 34, 150, 874, 14),
        (786, 40, 138, 886, 14),
        (836, 47, 124, 900, 13),
        (893, 55, 108, 916, 12),
    ]
    # keys under the planted paw (row, index) get pressed down + lit
    pressed = {(2, 3), (2, 4), (2, 5), (2, 6), (3, 3), (3, 4), (3, 5), (3, 6)}
    for ri, (ty, kh, lx, rx, count) in enumerate(rows):
        kw = (rx - lx) / count
        for ki in range(count):
            kx = lx + ki * kw
            down = (ri, ki) in pressed
            off = 7 if down else 0
            face = KEY_DOWN if down else KEY
            shade = KEY_DOWN_SH if down else KEY_SH
            cv.rrect(S(kx + 4), S(ty + 5 + off), S(kx + kw - 4),
                     S(ty + kh + off), S(8), shade)
            cv.rrect(S(kx + 4), S(ty + off), S(kx + kw - 4),
                     S(ty + kh - 6 + off), S(8), face)
            # letter nub
            cv.ellipse(S(kx + kw / 2), S(ty + kh / 2 - 3 + off), S(5), S(4),
                       shade)
    # spacebar row
    cv.rrect(S(300), S(962), S(724), S(1012), S(10), KEY_SH)
    cv.rrect(S(300), S(956), S(724), S(1006), S(10), KEY)
    for kx in (128, 196, 752, 830):
        cv.rrect(S(kx), S(962), S(kx + 58), S(1012), S(10), KEY_SH)
        cv.rrect(S(kx), S(956), S(kx + 58), S(1006), S(10), KEY)


def draw_cat(cv):
    # tail curling up on the right, striped, tip flicking
    tail_pts = [(880, 830), (948, 780), (962, 660), (930, 545), (862, 478)]
    for i in range(len(tail_pts) - 1):
        cv.line(S(tail_pts[i][0]), S(tail_pts[i][1]),
                S(tail_pts[i + 1][0]), S(tail_pts[i + 1][1]), S(64), INK)
    for i in range(len(tail_pts) - 1):
        cv.line(S(tail_pts[i][0]), S(tail_pts[i][1]),
                S(tail_pts[i + 1][0]), S(tail_pts[i + 1][1]), S(48), FUR)
    for tx, ty, ang in [(950, 712, 0.5), (945, 600, 0.9), (905, 512, 1.2)]:
        cv.line(S(tx - 26 * math.cos(ang)), S(ty - 26 * math.sin(ang)),
                S(tx + 26 * math.cos(ang)), S(ty + 26 * math.sin(ang)),
                S(15), FUR_D)
    cv.ellipse(S(862), S(478), S(30), S(30), FUR_L)

    # haunches / sitting body on the keyboard
    cv.outlined_ellipse(S(648), S(712), S(272), S(218), FUR, S(7))
    # cream belly
    cv.ellipse(S(630), S(742), S(168), S(168), CREAM)
    # body stripes on the flanks
    for sx, sy, ln in [(452, 640, 66), (438, 706, 74), (842, 636, 62),
                       (856, 702, 70)]:
        cv.arc(S(sx), S(sy), S(ln), S(30), math.pi * 0.15, math.pi * 0.85,
               S(15), FUR_D)
    # hind foot peeking out right, toes up
    cv.outlined_ellipse(S(862), S(878), S(86), S(52), FUR, S(6))
    for i in range(3):
        cv.line(S(822 + i * 40), S(842), S(822 + i * 40), S(876), S(7), INK)
    cv.ellipse(S(862), S(892), S(34), S(20), PINK)

    # planted front leg: shoulder down to the paw squashing the keys
    cv.line(S(520), S(648), S(452), S(856), S(104), INK)
    cv.line(S(520), S(648), S(452), S(856), S(86), FUR)
    cv.line(S(492), S(712), S(548), S(730), S(15), FUR_D)
    cv.line(S(472), S(782), S(528), S(800), S(15), FUR_D)
    # the guilty paw, flat on the keys, toes splayed
    cv.outlined_ellipse(S(448), S(892), S(98), S(56), FUR, S(6))
    for i, tx in enumerate([384, 428, 472, 514]):
        cv.outlined_ellipse(S(tx), S(932), S(27), S(24), FUR_L, S(5))
    for tx in (406, 450, 493):
        cv.line(S(tx), S(884), S(tx), S(920), S(7), INK)
    # pressure marks: little impact ticks around the squashed keys
    for ax, ay, bx, by in [(322, 856, 296, 832), (578, 852, 606, 828),
                           (338, 946, 310, 962), (566, 944, 594, 960)]:
        cv.line(S(ax), S(ay), S(bx), S(by), S(9), C("#ffd166"))

    # ears (behind head)
    cv.outlined_poly([(S(452), S(268)), (S(430), S(96)), (S(612), S(178))], FUR, S(8))
    cv.poly([(S(478), S(238)), (S(466), S(140)), (S(570), S(190))], PINK)
    cv.poly([(S(492), S(224)), (S(486), S(168)), (S(544), S(198))], PINK_D)
    cv.outlined_poly([(S(716), S(176)), (S(884), S(92)), (S(862), S(276))], FUR, S(8))
    cv.poly([(S(748), S(192)), (S(852), S(138)), (S(834), S(244))], PINK)
    cv.poly([(S(770), S(200)), (S(836), S(166)), (S(822), S(228))], PINK_D)

    # huge head
    cv.outlined_ellipse(S(656), S(392), S(252), S(228), FUR, S(7))
    # forehead tabby stripes
    for sx in (576, 656, 736):
        cv.line(S(sx), S(182), S(sx + (656 - sx) * 0.12), S(252), S(20), FUR_D)
    cv.line(S(438), S(330), S(502), S(346), S(17), FUR_D)
    cv.line(S(874), S(330), S(810), S(346), S(17), FUR_D)
    # cream muzzle
    cv.ellipse(S(656), S(508), S(150), S(104), CREAM)
    # blush
    cv.ellipse(S(486), S(486), S(46), S(26), BLUSH, alpha=170)
    cv.ellipse(S(826), S(486), S(46), S(26), BLUSH, alpha=170)

    # raised brows: the innocent act
    cv.arc(S(556), S(330), S(74), S(46), math.pi * 1.08, math.pi * 1.82,
           S(13), INK)
    cv.arc(S(756), S(330), S(74), S(46), math.pi * 1.18, math.pi * 1.92,
           S(13), INK)

    # enormous wide eyes, pupils slid sideways toward the viewer: caught!
    for ex in (556, 756):
        cv.outlined_ellipse(S(ex), S(404), S(72), S(88), EYE_W, S(6))
        cv.ellipse(S(ex - 26), S(392), S(37), S(52), PUPIL)
        cv.ellipse(S(ex - 38), S(366), S(15), S(19), EYE_W)
        cv.ellipse(S(ex - 12), S(420), S(8), S(10), EYE_W)
    # upper lids, slightly raised
    cv.arc(S(556), S(404), S(74), S(90), math.pi * 1.12, math.pi * 1.88,
           S(10), INK)
    cv.arc(S(756), S(404), S(74), S(90), math.pi * 1.12, math.pi * 1.88,
           S(10), INK)

    # tiny nose + small wobbly "who, me?" mouth
    cv.poly([(S(630), S(486)), (S(682), S(486)), (S(656), S(516))], NOSE)
    cv.line(S(656), S(516), S(656), S(532), S(8), INK)
    cv.arc(S(630), S(532), S(27), S(20), math.pi * 0.05, math.pi * 0.95,
           S(8), INK)
    cv.arc(S(682), S(532), S(27), S(20), math.pi * 0.05, math.pi * 0.95,
           S(8), INK)
    # one fang peeking out, because of course
    cv.poly([(S(692), S(540)), (S(712), S(540)), (S(702), S(572))], EYE_W)

    # whiskers
    for wy, tilt in [(478, -16), (506, 2), (534, 20)]:
        cv.line(S(540), S(wy), S(356), S(wy + tilt), S(7), CREAM)
        cv.line(S(772), S(wy), S(956), S(wy + tilt), S(7), CREAM)

    # screen-glow rim light down the cat's left side
    cv.arc(S(656), S(392), S(246), S(222), math.pi * 0.72, math.pi * 1.28,
           S(7), C("#bfeaff"), alpha=130)
    cv.arc(S(648), S(712), S(266), S(212), math.pi * 0.78, math.pi * 1.2,
           S(7), C("#bfeaff"), alpha=100)

    # the denying paw: raised beside the face, toe beans to camera, "stop!"
    cv.line(S(824), S(660), S(902), S(470), S(98), INK)
    cv.line(S(824), S(660), S(902), S(470), S(80), FUR)
    cv.line(S(852), S(566), S(906), S(548), S(14), FUR_D)
    cv.outlined_ellipse(S(912), S(402), S(76), S(88), FUR, S(6))
    for tx, ty in [(862, 330), (906, 314), (950, 330)]:
        cv.outlined_ellipse(S(tx), S(ty), S(25), S(30), FUR, S(5))
        cv.ellipse(S(tx), S(ty + 2), S(13), S(16), PINK)
    cv.ellipse(S(912), S(424), S(36), S(30), PINK)      # main pad
    cv.ellipse(S(866), S(396), S(15), S(19), PINK)
    cv.ellipse(S(958), S(396), S(15), S(19), PINK)
    # denial wave ticks
    for ax, ay, bx, by in [(806, 300, 776, 272), (1002, 292, 1020, 258),
                           (1014, 392, 1044, 384)]:
        cv.line(S(ax), S(ay), S(bx), S(by), S(9), C("#ffd166"))

    # a keycap popped clean off, flying, with motion arcs
    cv.arc(S(268), S(700), S(58), S(40), math.pi * 1.05, math.pi * 1.6,
           S(7), C("#ffd166"))
    cv.arc(S(252), S(716), S(84), S(56), math.pi * 1.05, math.pi * 1.55,
           S(7), C("#ffd166"), alpha=170)
    cap = [(S(286), S(618)), (S(348), S(600)), (S(366), S(652)),
           (S(304), S(672))]
    cv.poly([(x, y + S(9)) for x, y in cap], KEY_DOWN_SH)
    cv.poly(cap, KEY_DOWN)
    draw_text(cv, 312, 622, "x", 3.2, INK)


def render():
    cv = Canvas(W, H)
    # wall: vertical gradient
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        cv.span(y, 0, W - 1, col)
    # warm halo behind the cat so the silhouette pops at thumbnail size;
    # solid rings pre-blended toward the wall colour (fast, no banding alpha)
    wall_mid = tuple((WALL_TOP[i] + WALL_BOT[i]) // 2 for i in range(3))
    for i in range(14, 0, -1):
        t = 0.34 * (1 - i / 15) ** 1.6
        col = tuple(int(wall_mid[j] + (GLOW[j] - wall_mid[j]) * t)
                    for j in range(3))
        cv.ellipse(S(640), S(470), S(290 + i * 34), S(290 + i * 34), col)
    # a few sleepy stars / dust on the wall: it is 3 a.m., obviously
    for sx, sy, r in [(120, 560, 7), (940, 150, 8), (70, 300, 6),
                      (560, 84, 7), (980, 560, 6)]:
        cv.line(S(sx - r * 2), S(sy), S(sx + r * 2), S(sy), S(5),
                C("#ffd166"), alpha=190)
        cv.line(S(sx), S(sy - r * 2), S(sx), S(sy + r * 2), S(5),
                C("#ffd166"), alpha=190)

    draw_monitor(cv)
    draw_keyboard(cv)
    draw_cat(cv)

    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to 1024x1024 RGB rows."""
    out = bytearray(1024 * 1024 * 3)
    src, sw = cv.buf, cv.w
    # soft vignette factors per axis (1.0 centre -> 0.82 at the corners)
    fac = []
    for i in range(1024):
        d = abs(i - 512) / 512
        fac.append(1.0 - 0.18 * max(0.0, d - 0.55) / 0.45)
    for y in range(1024):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            f = fac[x] * fac[y]
            out[o] = int(((src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3])
                          >> 2) * f)
            out[o + 1] = int(((src[i0 + 1] + src[i0 + 4] + src[i1 + 1] +
                               src[i1 + 4]) >> 2) * f)
            out[o + 2] = int(((src[i0 + 2] + src[i0 + 5] + src[i1 + 2] +
                               src[i1 + 5]) >> 2) * f)
            o += 3
    return bytes(out)


def write_png(path, rgb, w=1024, h=1024):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    rgb = downsample(render())
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = write_png(path, rgb)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        size = write_png(path, rgb)
    assert 0 < size <= 1048576, size  # RULES cap: entry.png at most 1 MiB
    print(f"wrote {path} 1024x1024 {size} bytes")


if __name__ == "__main__":
    main()
