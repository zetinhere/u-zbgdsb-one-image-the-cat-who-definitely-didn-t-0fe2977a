#!/usr/bin/env python3
"""One image: an innocent cat beside the sofa it definitely never touched.

Pure-stdlib PNG rendering (no Pillow in the grader). The scene is drawn
with flat shapes at 2x supersampling, box-downsampled for antialiasing,
and written as a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import sys
import zlib

SS = 2
W = H = 1024 * SS
buf = bytearray(W * H * 3)

# palette
INK = (58, 42, 38)
WALL_TOP = (250, 231, 199)
WALL_BOT = (244, 205, 164)
FLOOR = (176, 118, 74)
FLOOR_D = (146, 92, 54)
RUG = (196, 84, 66)
RUG_D = (164, 62, 52)
RUG_C = (238, 198, 145)
TEAL = (31, 122, 124)
TEAL_L = (52, 150, 148)
TEAL_XL = (82, 172, 164)
TEAL_D = (20, 88, 94)
TEAL_XD = (13, 62, 70)
CREAM = (255, 243, 220)
STUFF = (255, 250, 238)
STUFF_S = (224, 210, 188)
CAT = (242, 145, 52)
CAT_L = (250, 175, 92)
CAT_D = (196, 102, 30)
CAT_CREAM = (255, 231, 196)
PINK = (244, 138, 148)
GOLD = (250, 196, 64)
WHITE = (255, 255, 255)


def S(v):
    return int(round(v * SS))


def span(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(c) * n


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = S(x0), S(y0), S(x1), S(y1)
    for y in range(y0, y1 + 1):
        span(y, x0, x1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    if rx <= 0 or ry <= 0:
        return
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
        span(y, cx - dx, cx + dx, c)


def ring_ellipse(cx, cy, rx, ry, thick, c):
    cx, cy, rx, ry, thick = S(cx), S(cy), S(rx), S(ry), S(thick)
    irx, iry = rx - thick, ry - thick
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
        if iry > 0 and abs(y - cy) < iry:
            ti = (y - cy) / iry
            idx = int(irx * math.sqrt(max(0.0, 1.0 - ti * ti)))
            span(y, cx - dx, cx - idx, c)
            span(y, cx + idx, cx + dx, c)
        else:
            span(y, cx - dx, cx + dx, c)


def rrect(x0, y0, x1, y1, r, c):
    x0, y0, x1, y1, r = S(x0), S(y0), S(x1), S(y1), S(r)
    for y in range(y0, y1 + 1):
        if y < y0 + r:
            dy = y0 + r - y
            dx = r - int(math.sqrt(max(0, r * r - dy * dy)))
        elif y > y1 - r:
            dy = y - (y1 - r)
            dx = r - int(math.sqrt(max(0, r * r - dy * dy)))
        else:
            dx = 0
        span(y, x0 + dx, x1 - dx, c)


def polygon(pts, c):
    pts = [(S(x), S(y)) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(min(ys), max(ys) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, int(xs[i]), int(xs[i + 1]), c)


def line(x0, y0, x1, y1, w, c):
    x0, y0, x1, y1, w = S(x0), S(y0), S(x1), S(y1), S(w) / 2.0
    minx, maxx = int(min(x0, x1) - w - 1), int(max(x0, x1) + w + 1)
    miny, maxy = int(min(y0, y1) - w - 1), int(max(y0, y1) + w + 1)
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1
    pat = bytes(c)
    for y in range(max(0, miny), min(H - 1, maxy) + 1):
        run = None
        for x in range(max(0, minx), min(W - 1, maxx) + 1):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
            px, py = x0 + t * dx, y0 + t * dy
            inside = (x - px) ** 2 + (y - py) ** 2 <= w * w
            if inside and run is None:
                run = x
            elif not inside and run is not None:
                span(y, run, x - 1, c)
                run = None
        if run is not None:
            span(y, run, maxx, c)


def bezier(p0, p1, p2, p3, w, c, steps=40):
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        line(prev[0], prev[1], x, y, w, c)
        prev = (x, y)


def arc(cx, cy, rx, ry, a0, a1, w, c, steps=36):
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


def puff(x, y, r):
    """A burst of sofa stuffing."""
    for dx, dy, rr in ((-0.55, 0.15, 0.62), (0.55, 0.18, 0.6), (0, -0.35, 0.72),
                       (-0.25, 0.45, 0.55), (0.3, 0.45, 0.55), (0, 0.05, 0.8)):
        ellipse(x + dx * r, y + dy * r, rr * r, rr * r * 0.82, STUFF_S)
    for dx, dy, rr in ((-0.5, 0.05, 0.55), (0.5, 0.08, 0.52), (0, -0.42, 0.62),
                       (0, -0.02, 0.72)):
        ellipse(x + dx * r, y + dy * r, rr * r, rr * r * 0.82, STUFF)


def tuft(x, y, s, c=CAT, flip=1):
    """A clump of shed orange fur: a scalloped fluffy pile, like a mini puff."""
    for dx, dy, rr in ((-0.55, 0.12, 0.42), (0.55, 0.14, 0.4), (0, -0.3, 0.5),
                       (-0.28, 0.34, 0.38), (0.3, 0.34, 0.38), (0, 0.02, 0.56)):
        ellipse(x + flip * dx * s, y + dy * s, rr * s, rr * s * 0.78, c)
    for dx, dy, rr in ((-0.42, 0.02, 0.34), (0.42, 0.04, 0.32), (0, -0.36, 0.4),
                       (0, -0.06, 0.46)):
        ellipse(x + flip * dx * s, y + dy * s, rr * s, rr * s * 0.78, CAT_L)


def sparkle(x, y, s, c=GOLD):
    polygon([(x, y - s), (x + s * 0.22, y - s * 0.22), (x + s, y),
             (x + s * 0.22, y + s * 0.22), (x, y + s),
             (x - s * 0.22, y + s * 0.22), (x - s, y),
             (x - s * 0.22, y - s * 0.22)], c)


def gash(x, y, length, angle_deg, w=15):
    """One claw tear: a tapered jagged rip, pale frayed edge, dark inside,
    stuffing bulging out only where the rip gapes widest."""
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    jag = (0.0, 0.55, 0.3, 0.85, 0.45, 1.0, 0.5, 0.8, 0.35, 0.6, 0.0)
    for scale, c in ((1.0, STUFF), (0.62, TEAL_XD), (0.3, (8, 40, 46))):
        top, bot = [], []
        for i, j in enumerate(jag):
            t = i / (len(jag) - 1)
            half = w * scale * math.sin(math.pi * min(1.0, t * 1.06)) * (0.45 + 0.55 * j)
            cxp, cyp = x + ux * length * t, y + uy * length * t
            top.append((cxp + px * half, cyp + py * half))
            bot.append((cxp - px * half * 0.8, cyp - py * half * 0.8))
        polygon(top + bot[::-1], c)
    for t, r in ((0.38, 0.95), (0.68, 0.75)):
        puff(x + ux * length * t + px * w * 0.35,
             y + uy * length * t + py * w * 0.35, w * r)


def pawprint(x, y, s, c, angle=0):
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)

    def rot(dx, dy):
        return (x + dx * ca - dy * sa, y + dx * sa + dy * ca)
    px, py = rot(0, s * 0.25)
    ellipse(px, py, s * 0.52, s * 0.42, c)
    for dx, dy in ((-0.62, -0.32), (-0.22, -0.55), (0.22, -0.55), (0.62, -0.32)):
        px, py = rot(dx * s, dy * s)
        ellipse(px, py, s * 0.2, s * 0.26, c)


# ---------------------------------------------------------------- scene
def draw_room():
    for y in range(0, 716, 2):
        t = y / 716
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        rect(0, y, 1024, y + 2, c)
    rect(0, 700, 1024, 716, (222, 178, 132))          # skirting
    rect(0, 716, 1024, 1024, FLOOR)
    for i, y in enumerate(range(716, 1024, 52)):
        rect(0, y, 1024, y + 26, FLOOR if i % 2 else (186, 128, 82))
        line(0, y, 1024, y, 3, FLOOR_D)
        for x in range((i * 173) % 340, 1024, 340):
            line(x, y, x, y + 52, 3, FLOOR_D)
    # rug
    ellipse(540, 900, 478, 112, RUG_D)
    ellipse(540, 894, 462, 104, RUG)
    ellipse(540, 894, 392, 80, RUG_C)
    ellipse(540, 894, 330, 62, RUG)
    ellipse(540, 894, 250, 42, (206, 100, 80))
    # crooked picture frame, knocked askew
    cx, cy, ang = 205, 178, math.radians(-11)
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)
    polygon([rot(-118, -88), rot(118, -88), rot(118, 88), rot(-118, 88)], (122, 78, 46))
    polygon([rot(-102, -72), rot(102, -72), rot(102, 72), rot(-102, 72)], (168, 216, 222))
    # little fish portrait inside
    fx, fy = rot(0, 6)
    ellipse(fx, fy, 58, 30, (240, 150, 70))
    polygon([rot(48, 6), rot(88, -26), rot(88, 38)], (226, 122, 52))
    ex, ey = rot(-34, -6)
    ellipse(ex, ey, 7, 7, INK)
    for dx in (-70, -20, 30):
        bx, by = rot(dx, -48)
        ring_ellipse(bx, by, 10, 10, 3, WHITE)
    # untouched scratching post, pristine, far right
    ellipse(948, 762, 58, 16, (150, 96, 58))
    rrect(902, 730, 994, 762, 10, (176, 120, 76))
    rrect(928, 430, 968, 738, 12, (206, 164, 112))
    for y in range(448, 730, 22):
        line(930, y, 966, y + 8, 5, (178, 134, 84))
    rrect(896, 398, 1000, 436, 14, TEAL)
    rrect(896, 398, 1000, 420, 14, TEAL_L)
    line(986, 436, 986, 500, 4, INK)                  # toy mouse, never touched
    ellipse(986, 518, 17, 22, (150, 150, 162))
    ellipse(974, 500, 8, 8, (150, 150, 162))
    ellipse(998, 500, 8, 8, (150, 150, 162))
    sparkle(892, 392, 17)
    sparkle(1004, 452, 12)
    # wall shelf: books leaning, vase knocked on its side, flower drooping
    rrect(676, 228, 902, 244, 6, (146, 92, 54))
    for x, wdt, c, lean in ((692, 26, (196, 84, 66), 0), (722, 22, (52, 110, 150), 0),
                            (748, 24, (238, 178, 84), 10)):
        polygon([(x, 228), (x + wdt, 228), (x + wdt + lean, 156), (x + lean, 156)], c)
    ellipse(838, 210, 44, 24, (110, 160, 190))        # fallen vase
    ellipse(884, 206, 14, 17, (84, 132, 164))
    bezier((884, 200), (916, 186), (930, 214), (922, 246), 5, (84, 150, 92), steps=20)
    for dx, dy in ((0, 0), (-13, 8), (13, 8), (-7, -11), (8, -10)):
        ellipse(922 + dx, 252 + dy, 11, 11, (244, 138, 168))
    ellipse(922, 252, 8, 8, GOLD)
    ellipse(806, 252, 9, 13, (140, 196, 226))         # spilt water drops
    ellipse(846, 262, 7, 10, (140, 196, 226))


def draw_sofa():
    ellipse(588, 792, 372, 52, (146, 70, 58))         # shadow on rug
    for x in (300, 830):                              # legs
        polygon([(x, 748), (x + 34, 748), (x + 28, 792), (x + 6, 792)], (110, 68, 40))
    # back
    rrect(262, 292, 902, 628, 64, INK)
    rrect(272, 302, 892, 618, 56, TEAL_D)
    # back cushions (right one slumped)
    rrect(306, 330, 566, 572, 44, INK)
    rrect(314, 338, 558, 564, 38, TEAL_L)
    polygon([(590, 356), (852, 322), (868, 548), (606, 584)], INK)
    polygon([(598, 364), (844, 332), (859, 540), (614, 574)], TEAL)
    for x, y in ((436, 450), (724, 448)):             # buttons
        ellipse(x, y, 13, 13, TEAL_D)
        ellipse(x, y, 6, 6, TEAL_XD)
    # seat base + cushions
    rrect(282, 584, 884, 762, 42, INK)
    rrect(292, 592, 874, 752, 36, TEAL_D)
    rrect(330, 560, 574, 668, 34, INK)
    rrect(338, 568, 566, 660, 28, TEAL_XL)
    rrect(588, 560, 828, 668, 34, INK)
    rrect(596, 568, 820, 660, 28, TEAL_L)
    # arms
    rrect(238, 448, 366, 764, 52, INK)
    rrect(248, 458, 356, 754, 44, TEAL)
    ellipse(302, 472, 56, 34, TEAL_L)
    rrect(800, 448, 928, 764, 52, INK)
    rrect(810, 458, 918, 754, 44, TEAL)
    ellipse(864, 472, 56, 34, TEAL_L)

    # --- the evidence -------------------------------------------------
    # three great claw gashes across the left back cushion
    gash(352, 392, 168, 38, 17)
    gash(338, 446, 178, 38, 17)
    gash(330, 502, 164, 38, 15)
    # gashes on the seat front
    gash(386, 690, 150, 16, 13)
    gash(398, 722, 138, 16, 12)
    # stuffing bursting from the left arm, just peeking past the cat
    puff(342, 636, 30)
    # cat-shaped dent pressed into the right seat cushion, fur and all
    ellipse(700, 624, 66, 26, (26, 102, 106))         # curled body hollow
    ellipse(758, 614, 27, 20, (26, 102, 106))         # head hollow, no ears:
    arc(646, 626, 34, 16, 90, 320, 10, (26, 102, 106))  # a dent, not a 2nd cat
    for x, y, s in ((668, 606, 20), (716, 634, 24), (764, 620, 18), (700, 600, 16)):
        tuft(x, y, s)
    # fur absolutely everywhere on the sofa
    for x, y, s, f in ((420, 372, 26, 1), (520, 540, 30, -1), (640, 392, 24, 1),
                       (806, 512, 28, -1), (864, 600, 26, 1), (470, 622, 24, -1),
                       (356, 612, 22, 1), (760, 356, 22, -1), (560, 430, 20, 1)):
        tuft(x, y, s, flip=f)
    puff(842, 566, 30)                                # stuffing on right arm too
    gash(818, 520, 76, 58, 11)
    # loose threads curling from the tears
    bezier((500, 500), (540, 540), (492, 574), (528, 606), 4, CREAM, steps=28)
    bezier((452, 448), (486, 486), (440, 516), (472, 548), 4, CREAM, steps=28)
    bezier((320, 660), (292, 700), (330, 726), (306, 760), 4, CREAM, steps=28)
    # a seat spring has sprung, boinging out of the left cushion
    spring_pts = []
    for i in range(41):
        t = i / 40
        spring_pts.append((478 + 24 * math.sin(t * math.pi * 7) * (1 - t * 0.35),
                           602 - 92 * t))
    for (x0, y0), (x1, y1) in zip(spring_pts, spring_pts[1:]):
        line(x0, y0, x1, y1, 7, (120, 128, 138))
    puff(478, 606, 20)
    # toppled cushion leaning against the sofa front, clawed, with thickness
    polygon([(636, 728), (828, 700), (862, 830), (670, 862)], INK)
    polygon([(828, 700), (862, 830), (846, 848), (814, 722)], TEAL_D)
    polygon([(644, 736), (820, 710), (850, 822), (678, 852)], TEAL_L)
    polygon([(664, 752), (802, 730), (828, 808), (694, 834)], TEAL_XL)
    ellipse(748, 786, 11, 11, TEAL_D)                        # cushion button
    gash(682, 766, 104, 20, 12)
    gash(694, 796, 92, 20, 11)
    puff(820, 736, 26)
    tuft(738, 748, 26)
    # stuffing + fur scattered on rug and floor
    for x, y, r in ((430, 806, 26), (548, 846, 20), (356, 852, 18),
                    (880, 830, 22), (640, 886, 17), (474, 902, 15)):
        puff(x, y, r)
    for x, y, s, f in ((392, 822, 30, 1), (590, 812, 26, -1), (916, 884, 30, 1),
                       (300, 918, 26, -1), (700, 922, 24, 1), (520, 760, 22, -1)):
        tuft(x, y, s, flip=f)
    # dusty paw-print trail from the sofa straight to the cat
    for x, y, a in ((500, 824, -70), (448, 852, -95), (398, 874, -80), (352, 898, -100)):
        pawprint(x, y, 24, (248, 226, 192), a)


def draw_cat():
    cx = 196
    ellipse(cx + 6, 916, 150, 34, (146, 70, 58))      # shadow
    # tail curled primly around the front, cream tip resting by the paws
    bezier((cx + 116, 846), (cx + 186, 884), (cx + 150, 944), (cx + 52, 942),
           46, INK, steps=36)
    bezier((cx + 116, 846), (cx + 186, 884), (cx + 150, 944), (cx + 52, 942),
           36, CAT, steps=36)
    for x, y in ((cx + 162, 896), (cx + 138, 928), (cx + 96, 940)):
        line(x, y - 14, x - 8, y + 14, 9, CAT_D)
    ellipse(cx + 48, 940, 22, 13, CAT_L)
    # haunches + sitting body
    ellipse(cx - 92, 830, 66, 88, INK)
    ellipse(cx - 92, 828, 58, 80, CAT)
    ellipse(cx + 92, 830, 66, 88, INK)
    ellipse(cx + 92, 828, 58, 80, CAT)
    ellipse(cx, 762, 118, 158, INK)
    ellipse(cx, 758, 110, 150, CAT)
    ellipse(cx, 792, 66, 104, CAT_CREAM)              # chest
    for x, y, a in ((cx - 96, 716, 24), (cx + 98, 716, -24),
                    (cx - 104, 772, 16), (cx + 106, 772, -16)):
        line(x, y, x + a, y + 34, 10, CAT_D)          # body stripes
    # front legs together, paws neat
    for dx in (-38, 38):
        rrect(cx + dx - 29, 776, cx + dx + 29, 908, 27, INK)
        rrect(cx + dx - 22, 782, cx + dx + 22, 902, 21, CAT_L)
        ellipse(cx + dx, 906, 34, 20, INK)
        ellipse(cx + dx, 902, 28, 16, CAT_CREAM)
        line(cx + dx - 10, 892, cx + dx - 10, 908, 4, CAT_D)
        line(cx + dx + 10, 892, cx + dx + 10, 908, 4, CAT_D)
    # a tell-tale thread dangling from one innocent paw
    bezier((cx + 62, 896), (cx + 104, 872), (cx + 84, 838), (cx + 122, 820),
           4, CREAM, steps=26)
    puff(cx + 126, 816, 13)

    # ears
    polygon([(cx - 104, 512), (cx - 122, 392), (cx - 30, 448)], INK)
    polygon([(cx - 96, 500), (cx - 110, 412), (cx - 40, 456)], CAT)
    polygon([(cx - 92, 486), (cx - 100, 432), (cx - 54, 462)], PINK)
    polygon([(cx + 104, 512), (cx + 122, 392), (cx + 30, 448)], INK)
    polygon([(cx + 96, 500), (cx + 110, 412), (cx + 40, 456)], CAT)
    polygon([(cx + 92, 486), (cx + 100, 432), (cx + 54, 462)], PINK)
    # head
    ellipse(cx, 540, 132, 118, INK)
    ellipse(cx, 536, 124, 110, CAT)
    ellipse(cx - 62, 590, 44, 34, CAT_L)              # cheeks
    ellipse(cx + 62, 590, 44, 34, CAT_L)
    for dx in (-44, 0, 44):                           # forehead stripes
        line(cx + dx, 436, cx + dx, 464, 11, CAT_D)
    line(cx - 112, 520, cx - 82, 532, 9, CAT_D)
    line(cx + 112, 520, cx + 82, 532, 9, CAT_D)
    # muzzle
    ellipse(cx, 606, 62, 42, CAT_CREAM)
    polygon([(cx - 17, 584), (cx + 17, 584), (cx, 604)], (226, 96, 112))
    ellipse(cx, 626, 13, 16, INK)                     # tiny whistling 'o'
    ellipse(cx, 626, 7, 10, (120, 52, 52))
    # huge innocent eyes, gazing up and away from the sofa
    for dx in (-56, 56):
        ellipse(cx + dx, 532, 37, 44, INK)
        ellipse(cx + dx, 532, 32, 39, WHITE)
        ellipse(cx + dx - 9, 518, 21, 27, (62, 158, 92))
        ellipse(cx + dx - 11, 516, 11, 17, INK)
        ellipse(cx + dx - 17, 504, 7, 9, WHITE)
        ellipse(cx + dx - 2, 530, 4, 5, WHITE)
        arc(cx + dx, 486, 30, 16, 215, 325, 7, CAT_D)  # raised brows
    ellipse(cx - 96, 586, 24, 14, (248, 178, 158))    # blush
    ellipse(cx + 96, 586, 24, 14, (248, 178, 158))
    for sgn in (-1, 1):                               # whiskers
        for dy, tilt in ((-8, -14), (4, 0), (16, 14)):
            line(cx + sgn * 52, 600 + dy, cx + sgn * 138, 600 + dy + tilt, 4,
                 (140, 104, 80))
    # stuffing fluff stuck on one ear — the giveaway
    puff(cx + 118, 408, 24)
    # tilted halo of total innocence
    ring_ellipse(cx - 6, 372, 82, 24, 13, (196, 138, 28))
    ring_ellipse(cx - 6, 368, 82, 24, 11, GOLD)
    sparkle(cx - 118, 398, 15)
    sparkle(cx + 116, 356, 12)


def render():
    draw_room()
    draw_sofa()
    draw_cat()
    # drifting fur in the air
    for x, y, s, f in ((470, 300, 22, 1), (660, 268, 18, -1), (830, 300, 20, 1),
                       (380, 220, 16, -1)):
        tuft(x, y, s, flip=f)


def write_png(path):
    render()
    ow = oh = 1024
    raw = bytearray()
    for y in range(oh):
        raw.append(0)
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        for x in range(ow):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    if len(sys.argv) > 1:
        out = sys.argv[1]
    else:
        try:
            os.makedirs("/output", exist_ok=True)
            out = "/output/entry.png"
        except OSError:
            out = "entry.png"
    size = write_png(out)
    print(f"wrote {out} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    main()
