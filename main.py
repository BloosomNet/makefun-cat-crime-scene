#!/usr/bin/env python3
"""Wordless comedy: a proudly innocent cat beside the mess it clearly made.

Pure standard library. Renders a 1024x1024 PNG (drawn at 2x, box-downsampled
for anti-aliasing) to /output/entry.png, or to argv[1] / $MAKEFUN_OUTPUT_DIR.
No text, no lettering, no speech bubbles anywhere in the picture.
"""
import math
import os
import random
import struct
import sys
import zlib

S = 2                 # supersample factor
W = 1024 * S
px = bytearray(W * W * 3)
INK = (74, 44, 32)


def blend(x, y, c, a):
    if a >= 1.0:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(c)
    elif a > 0.0:
        i = (y * W + x) * 3
        px[i] = int(px[i] * (1 - a) + c[0] * a)
        px[i + 1] = int(px[i + 1] * (1 - a) + c[1] * a)
        px[i + 2] = int(px[i + 2] * (1 - a) + c[2] * a)


def span(y, x0, x1, c, a=1.0):
    if y < 0 or y >= W:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    if a >= 1.0:
        i = (y * W + x0) * 3
        px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, c, a)


def poly(pts, c, a=1.0):
    """Scanline polygon fill; pts in 1024-space."""
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(W - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]; x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, int(math.ceil(xs[i])), int(math.floor(xs[i + 1])), c, a)


def ellipse_pts(cx, cy, rx, ry, rot=0.0, a0=0.0, a1=2 * math.pi, n=72):
    cr, sr = math.cos(rot), math.sin(rot)
    out = []
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    return out


def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    poly(ellipse_pts(cx, cy, rx, ry, rot), c, a)


def line(p, q, w, c, a=1.0):
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    poly([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
          (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)], c, a)
    ellipse(p[0], p[1], w / 2, w / 2, c, a)
    ellipse(q[0], q[1], w / 2, w / 2, c, a)


def path(pts, w, c, a=1.0):
    for p, q in zip(pts, pts[1:]):
        line(p, q, w, c, a)


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def outline(pts, w=6, c=INK, a=1.0, close=True):
    seq = pts + [pts[0]] if close else pts
    path(seq, w, c, a)


def shape(pts, c, a=1.0, w=6):
    poly(pts, c, a)
    if w:
        outline(pts, w, INK, a)


def blob(cx, cy, rx, ry, c, a=1.0, w=6, rot=0.0):
    pts = ellipse_pts(cx, cy, rx, ry, rot)
    poly(pts, c, a)
    if w:
        outline(pts, w, INK, a)


def leaf(cx, cy, length, width, ang, c):
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    tip = (cx + dx * length, cy + dy * length)
    pts = (bez((cx, cy), (cx + dx * length * .3 + nx * width, cy + dy * length * .3 + ny * width),
               (cx + dx * length * .75 + nx * width * .7, cy + dy * length * .75 + ny * width * .7), tip)
           + bez(tip, (cx + dx * length * .75 - nx * width * .7, cy + dy * length * .75 - ny * width * .7),
                 (cx + dx * length * .3 - nx * width, cy + dy * length * .3 - ny * width), (cx, cy)))
    shape(pts, c, w=5)
    line((cx, cy), (cx + dx * length * .88, cy + dy * length * .88), 4, (46, 110, 62))


def paw(cx, cy, s, rot, c, a=1.0):
    cr, sr = math.cos(rot), math.sin(rot)
    def tr(dx, dy):
        return cx + (dx * cr - dy * sr) * s, cy + (dx * sr + dy * cr) * s
    x, y = tr(0, 8)
    ellipse(x, y, 17 * s, 13 * s, c, a, rot)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        x, y = tr(dx, dy)
        ellipse(x, y, 7 * s, 9 * s, c, a, rot)


def sparkle(cx, cy, r, c=(255, 214, 90)):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.28
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(pts, c)


def main():
    rng = random.Random(7)
    # ---- room: warm wall, wooden floor -------------------------------------
    for y in range(W):
        t = y / W
        if y < 700 * S:
            c = (int(250 - 22 * t), int(231 - 34 * t), int(199 - 48 * t))
        else:
            f = (y / S - 700) / 324
            c = (int(196 - 46 * f), int(132 - 34 * f), int(84 - 22 * f))
        span(y, 0, W - 1, c)
    # wall panel lines + baseboard
    for x in range(128, 1024, 128):
        line((x, 0), (x, 700), 3, (232, 196, 152))
    poly([(0, 668), (1024, 668), (1024, 706), (0, 706)], (255, 244, 224))
    line((0, 668), (1024, 668), 5, INK)
    line((0, 706), (1024, 706), 5, INK)
    # floor planks
    for y in (756, 822, 896, 978):
        line((0, y), (1024, y), 4, (140, 88, 52))
    for x, y in ((180, 706), (560, 706), (880, 706), (90, 756), (430, 756),
                 (760, 756), (260, 822), (640, 822), (940, 822), (150, 896),
                 (520, 896), (850, 896), (330, 978), (700, 978)):
        line((x, y), (x, y + 52), 4, (140, 88, 52))

    # ---- crooked picture of a fish on the wall (another clue) --------------
    cx, cy, rot = 812, 205, 0.16
    def rpt(dx, dy):
        return (cx + dx * math.cos(rot) - dy * math.sin(rot),
                cy + dx * math.sin(rot) + dy * math.cos(rot))
    shape([rpt(-128, -92), rpt(128, -92), rpt(128, 92), rpt(-128, 92)], (146, 92, 58), w=7)
    shape([rpt(-108, -72), rpt(108, -72), rpt(108, 72), rpt(-108, 72)], (196, 230, 238), w=4)
    fish = [rpt(-62, 0), rpt(-18, -34), rpt(38, -26), rpt(66, 0), rpt(38, 26), rpt(-18, 34)]
    shape(fish, (240, 140, 70), w=5)
    shape([rpt(60, 0), rpt(96, -30), rpt(96, 30)], (240, 140, 70), w=5)
    ex, ey = rpt(-38, -8)
    ellipse(ex, ey, 6, 6, INK)
    for dx in (-70, -30, 20, 62):
        bx, by = rpt(dx, 48)
        ellipse(bx, by, 7, 7, (255, 255, 255), 0.85)

    # ---- rug ----------------------------------------------------------------
    blob(512, 872, 478, 132, (43, 128, 128), w=7)
    blob(512, 872, 420, 106, (58, 152, 148), w=0)
    blob(512, 872, 350, 82, (43, 128, 128), w=0)
    for i in range(26):
        ang = i / 26 * 2 * math.pi
        ellipse(512 + 385 * math.cos(ang), 872 + 94 * math.sin(ang), 9, 6, (244, 205, 120))

    # shadows
    ellipse(360, 884, 225, 42, (90, 50, 30), 0.28)
    ellipse(768, 838, 240, 44, (90, 50, 30), 0.28)

    # ---- chalk outline around the mess --------------------------------------
    chalk = []
    for i in range(90):
        t = i / 90 * 2 * math.pi
        r = 1 + 0.07 * math.sin(3 * t + 1)
        chalk.append((742 + 268 * r * math.cos(t), 800 + 128 * r * math.sin(t)))
    for i in range(0, 90, 3):                     # dashed
        path([chalk[i], chalk[(i + 1) % 90], chalk[(i + 2) % 90]], 9, (255, 252, 240), 0.95)

    # ---- spilled soil + coffee puddle (under the props) ---------------------
    soil = [(600, 806), (660, 762), (748, 748), (828, 776), (856, 824),
            (800, 858), (688, 862), (612, 844)]
    shape(soil, (96, 64, 42), w=6)
    blob(712, 796, 92, 40, (116, 80, 50), w=0)
    for _ in range(90):
        x = rng.gauss(725, 95); y = rng.gauss(805, 34)
        if 585 < x < 875 and 735 < y < 875:
            ellipse(x, y, rng.uniform(3, 9), rng.uniform(2, 6),
                    rng.choice([(70, 46, 30), (140, 100, 64), (52, 36, 24)]))
    coffee = [(742, 918), (820, 884), (922, 890), (968, 928), (930, 968),
              (824, 980), (752, 958)]
    shape(coffee, (92, 52, 30), w=6)
    blob(852, 928, 78, 30, (122, 74, 42), w=0)
    blob(818, 918, 34, 12, (168, 116, 76), w=0)
    for x, y in ((700, 940), (972, 896), (940, 972), (716, 884)):
        ellipse(x, y, 13, 8, (92, 52, 30))

    # ---- overturned flowerpot, plant sprawled -------------------------------
    # stems + leaves first (behind pot rim)
    for (ex, ey) in ((930, 640), (958, 706), (910, 770), (860, 612)):
        path(bez((822, 716), (870, 680), (900, 660), (ex, ey)), 9, (52, 122, 68))
    leaf(918, 628, 96, 34, -0.7, (74, 160, 84))
    leaf(946, 700, 92, 32, -0.1, (58, 142, 74))
    leaf(902, 772, 88, 30, 0.55, (74, 160, 84))
    leaf(852, 606, 80, 28, -1.25, (58, 142, 74))
    leaf(884, 668, 76, 26, -0.45, (96, 178, 96))
    # drooping flower
    for k in range(6):
        ang = k * math.pi / 3
        blob(936 + 30 * math.cos(ang), 612 + 30 * math.sin(ang), 26, 17,
             (244, 114, 140), w=5, rot=ang)
    blob(936, 612, 19, 19, (255, 205, 84), w=5)
    blob(862, 806, 15, 15, (244, 114, 140), w=4)   # fallen petal-bud in soil
    # pot body lying on its side, mouth facing right
    shape([(648, 676), (806, 640), (838, 724), (820, 806), (664, 822), (630, 748)],
          (196, 96, 58), w=7)
    shape([(648, 676), (706, 664), (700, 818), (664, 822), (630, 748)], (172, 78, 46), w=0)
    blob(824, 722, 42, 92, (214, 116, 72), w=7)          # rim
    blob(824, 722, 26, 70, (96, 64, 42), w=5)            # soil inside mouth
    path(bez((676, 700), (730, 686), (780, 680), (812, 684)), 6, (150, 66, 40))
    path(bez((668, 786), (726, 796), (780, 792), (814, 776)), 6, (150, 66, 40))
    # broken shard
    shape([(586, 872), (640, 846), (664, 884), (622, 906)], (196, 96, 58), w=6)
    line((606, 880), (644, 868), 5, (150, 66, 40))

    # ---- tipped coffee mug ----------------------------------------------------
    shape([(800, 856), (896, 838), (928, 902), (908, 958), (818, 950), (788, 904)],
          (250, 248, 244), w=7)
    blob(906, 898, 30, 58, (238, 232, 222), w=6, rot=0.25)   # mug mouth
    blob(906, 898, 18, 40, (92, 52, 30), w=4, rot=0.25)      # coffee inside
    path(bez((806, 862), (752, 856), (736, 916), (796, 940)), 17, INK)       # handle outline
    path(bez((806, 862), (752, 856), (736, 916), (796, 940)), 9, (250, 248, 244))
    blob(846, 900, 17, 17, (244, 114, 140), w=4)             # plain heart-ish dot motif
    for x, y in ((724, 902), (748, 928), (706, 932)):        # coffee beans
        blob(x, y, 13, 9, (92, 52, 30), w=4, rot=0.6)
        line((x - 8, y - 4), (x + 8, y + 4), 3, (52, 30, 18))

    # ---- evidence markers (blank yellow triangles, no numbers) -------------
    for (mx, my) in ((588, 694), (962, 838)):
        shape([(mx, my - 46), (mx + 40, my + 26), (mx - 40, my + 26)], (250, 204, 52), w=6)
        shape([(mx, my - 24), (mx + 20, my + 14), (mx - 20, my + 14)], (255, 226, 110), w=0)

    # ---- paw-print trail: from the mess straight to the cat -----------------
    trail = [(646, 892, 0.9), (600, 924, 0.7), (664, 852, 1.0)]
    for x, y, r in trail:
        paw(x, y, 1.25, r, (92, 60, 38), 0.95)

    # ============================ THE CAT ====================================
    ORANGE, DARK, CREAM = (246, 158, 74), (214, 116, 44), (255, 238, 214)
    # haunches + body, sitting very upright and proud
    blob(238, 760, 108, 118, ORANGE, w=7)
    blob(478, 760, 108, 118, ORANGE, w=7)
    body = (bez((252, 862), (228, 640), (268, 500), (358, 468))
            + bez((358, 468), (448, 500), (488, 640), (464, 862))
            + bez((464, 862), (400, 884), (316, 884), (252, 862)))
    shape(body, ORANGE, w=7)
    chest = (bez((302, 856), (296, 660), (316, 540), (358, 516))
             + bez((358, 516), (400, 540), (420, 660), (414, 856))
             + bez((414, 856), (378, 872), (338, 872), (302, 856)))
    poly(chest, CREAM)
    # body stripes
    for (x, y, a) in ((262, 600, .5), (256, 668, .4), (456, 600, -.5), (462, 668, -.4)):
        line((x, y), (x + 34 * math.sin(a), y + 26), 13, DARK)
    # front legs, placed neatly together
    for lx in (322, 394):
        shape([(lx - 27, 700), (lx + 27, 700), (lx + 30, 856), (lx - 30, 856)], ORANGE, w=6)
        line((lx - 24, 742), (lx + 24, 742), 11, DARK)
    # paws: left spotless, right covered in soil (the smoking gun)
    blob(322, 862, 44, 27, CREAM, w=6)
    blob(394, 862, 44, 27, (150, 104, 66), w=6)
    for dx in (-16, 0, 16):
        line((322 + dx, 846), (322 + dx, 866), 5, INK)
        line((394 + dx, 846), (394 + dx, 866), 5, INK)
    paw(394, 856, 0.72, 0.15, (92, 60, 38), 0.9)
    # hind paws peeking out
    blob(206, 866, 52, 28, CREAM, w=6, rot=-0.15)
    blob(512, 866, 52, 28, CREAM, w=6, rot=0.15)

    # tail curling round the front, tip pointing at the soil
    tail = bez((170, 742), (150, 880), (330, 928), (566, 884))
    path(tail, 56, INK)
    path(tail, 44, ORANGE)
    for t in (0.55, 0.72, 0.88):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        line((x - 6, y - 22), (x + 6, y + 22), 13, DARK)
    # soil paw-print stamped on the cream chest
    paw(358, 640, 1.0, 0.2, (120, 82, 50), 0.85)
    # ears
    shape([(248, 330), (222, 196), (338, 262)], ORANGE, w=7)
    shape([(468, 330), (494, 196), (378, 262)], ORANGE, w=7)
    shape([(262, 308), (248, 232), (314, 272)], (248, 178, 178), w=4)
    shape([(454, 308), (468, 232), (402, 272)], (248, 178, 178), w=4)
    # head, chin lifted high
    blob(358, 378, 158, 138, ORANGE, w=7)
    blob(358, 438, 104, 76, CREAM, w=0)                    # muzzle/chin
    for dx in (-52, 0, 52):                                # forehead stripes
        line((358 + dx, 252), (358 + dx, 292), 13, DARK)
    for (x, y) in ((222, 392), (494, 392)):                # cheek stripes
        line((x, y), (x + (30 if x < 358 else -30), y + 8), 11, DARK)
    # smug closed eyes, angled up; raised innocent brows
    path(bez((262, 378), (292, 356), (322, 356), (344, 372)), 11, INK)
    path(bez((372, 372), (394, 356), (424, 356), (454, 378)), 11, INK)
    path(bez((268, 330), (298, 314), (330, 316), (346, 328)), 8, DARK)
    path(bez((370, 328), (386, 316), (418, 314), (448, 330)), 8, DARK)
    # nose + tiny self-satisfied smirk
    shape([(342, 414), (374, 414), (358, 434)], (232, 110, 128), w=5)
    path(bez((358, 434), (358, 448), (344, 456), (328, 450)), 7, INK)
    path(bez((358, 434), (360, 450), (378, 458), (396, 448)), 7, INK)
    ellipse(272, 434, 30, 17, (250, 170, 150), 0.75)       # blush
    ellipse(444, 434, 30, 17, (250, 170, 150), 0.75)
    # whiskers, fanned with pride
    for sgn in (-1, 1):
        for dy, tilt in ((-16, -26), (2, -4), (20, 20)):
            path(bez((358 + sgn * 62, 424 + dy), (358 + sgn * 130, 420 + dy + tilt * .4),
                     (358 + sgn * 190, 418 + dy + tilt), (358 + sgn * 238, 416 + dy + tilt * 1.2)),
                 5, (120, 84, 60))
    # one leaf stuck on the head, unnoticed
    leaf(452, 262, 74, 26, -0.9, (74, 160, 84))
    # tilted halo of pure innocence
    halo = ellipse_pts(358, 168, 104, 30, rot=-0.14)
    path(halo + [halo[0]], 17, (196, 138, 30))
    path(halo + [halo[0]], 10, (255, 214, 90))
    sparkle(150, 250, 26); sparkle(566, 300, 20); sparkle(190, 470, 17)
    sparkle(540, 150, 16)

    # ---- crime-scene tape across the top corners (plain stripes, no words) --
    for (x0, y0, x1, y1) in ((-30, 96, 300, -30), (1054, 96, 724, -30)):
        line((x0, y0), (x1, y1), 54, INK)
        line((x0, y0), (x1, y1), 44, (250, 204, 52))
        for t in [i / 9 for i in range(10)]:
            x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
            line((x - 16, y + 16), (x + 16, y - 16), 15, INK)

    # ---- downsample 2x and write PNG ---------------------------------------
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3; r1 = (2 * y + 1) * W * 3; ro = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; io = ro + 3 * x
            for ch in range(3):
                out[io + ch] = (px[i0 + ch] + px[i0 + 3 + ch] +
                                px[i1 + ch] + px[i1 + 3 + ch] + 2) // 4
    raw = b''.join(b'\x00' + bytes(out[y * 3072:(y + 1) * 3072]) for y in range(1024))

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    if len(sys.argv) > 1:
        dest = sys.argv[1]
    elif os.environ.get('MAKEFUN_OUTPUT_DIR'):
        dest = os.path.join(os.environ['MAKEFUN_OUTPUT_DIR'], 'entry.png')
    else:
        dest = '/output/entry.png'
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(png)
    print(dest, len(png))


if __name__ == '__main__':
    main()
