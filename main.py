#!/usr/bin/env python3
"""One Image: golden retriever pretending the sofa cushion never exploded.

Stdlib-only flat-cartoon renderer. Draws at 2x and box-downsamples to a
1024x1024 PNG written to the absolute path /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
FW, FH = W * S, H * S
buf = bytearray(FW * FH * 3)

# palette
TEAL_D = (18, 66, 62)
TEAL = (26, 92, 84)
TEAL_L = (44, 122, 110)
FLOOR = (92, 58, 38)
FLOOR_D = (74, 44, 28)
SOFA = (178, 74, 48)
SOFA_D = (140, 52, 34)
SOFA_L = (204, 102, 66)
CREAM = (252, 244, 222)
FLUFF = (250, 238, 210)
FLUFF_S = (232, 214, 178)
GOLD = (222, 158, 74)
GOLD_L = (240, 188, 110)
GOLD_D = (176, 112, 44)
EAR = (190, 122, 52)
MUZZLE = (250, 226, 182)
INK = (46, 30, 22)
NOSE = (58, 38, 34)
WHITE = (255, 252, 246)
PINK = (232, 150, 140)


def px(x, y, c):
    if 0 <= x < FW and 0 <= y < FH:
        i = (y * FW + x) * 3
        buf[i:i + 3] = bytes(c)


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, y0), min(FH, y1)):
        i = (y * FW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry) + 1
    for y in range(max(0, y0), min(FH, y1)):
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        xa, xb = int(cx - dx), int(cx + dx)
        row = bytes(c) * max(0, xb - xa)
        i = (y * FW + max(0, xa)) * 3
        buf[i:i + len(row)] = row


def poly(points, c):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(FH, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa, xb = int(nodes[i]), int(nodes[i + 1])
            row = bytes(c) * max(0, xb - xa)
            j = (y * FW + max(0, xa)) * 3
            buf[j:j + len(row)] = row


def capsule(x1, y1, x2, y2, r, c):
    x1, y1, x2, y2, r = x1 * S, y1 * S, x2 * S, y2 * S, r * S
    xa, xb = int(min(x1, x2) - r), int(max(x1, x2) + r) + 1
    ya, yb = int(min(y1, y2) - r), int(max(y1, y2) + r) + 1
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1
    cb = bytes(c)
    for y in range(max(0, ya), min(FH, yb)):
        for x in range(max(0, xa), min(FW, xb)):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
            ddx, ddy = x - (x1 + t * dx), y - (y1 + t * dy)
            if ddx * ddx + ddy * ddy <= r * r:
                i = (y * FW + x) * 3
                buf[i:i + 3] = cb


def arc(cx, cy, rx, ry, a0, a1, r, c, steps=40):
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, c)
        prev = p


def fluff_clump(cx, cy, r, tone=FLUFF, shadow=FLUFF_S):
    ellipse(cx, cy + r * 0.18, r, r * 0.72, shadow)
    ellipse(cx - r * 0.45, cy + r * 0.1, r * 0.62, r * 0.52, tone)
    ellipse(cx + r * 0.45, cy + r * 0.08, r * 0.66, r * 0.55, tone)
    ellipse(cx, cy - r * 0.28, r * 0.72, r * 0.6, tone)
    ellipse(cx - r * 0.18, cy - r * 0.4, r * 0.24, r * 0.17, WHITE)
    # wispy stuffing fibres: short offset strokes, never a star pattern
    for k, (ox, oy, ln, ang) in enumerate(
            [(-0.5, 0.28, 0.42, 0.5), (0.08, 0.42, 0.5, -0.25),
             (0.52, 0.2, 0.36, 0.9), (-0.28, -0.05, 0.34, -0.7)]):
        capsule(cx + ox * r, cy + oy * r,
                cx + (ox + ln * math.cos(ang)) * r,
                cy + (oy + ln * 0.4 * math.sin(ang)) * r,
                max(2.0, r * 0.04), shadow)


# deterministic pseudo-random
_seed = [1234567]


def rnd():
    _seed[0] = (_seed[0] * 1103515245 + 12345) & 0x7FFFFFFF
    return _seed[0] / 0x7FFFFFFF


CLUMPS = [0]  # counted fluff clumps, advertised in the submit title


def counted_clump(cx, cy, r, tone=FLUFF):
    CLUMPS[0] += 1
    fluff_clump(cx, cy, r, tone)


def draw():
    # --- room: teal wall with a soft radial glow, wooden floor ---
    rect(0, 0, W, H, TEAL_D)
    for i in range(28, 0, -1):
        t = i / 28
        c = tuple(int(TEAL_D[k] + (TEAL_L[k] - TEAL_D[k]) * (1 - t) * 0.75)
                  for k in range(3))
        ellipse(512, 430, 620 * t + 60, 560 * t + 60, c)
    rect(0, 856, W, H, FLOOR)
    for x in range(-80, 1150, 150):
        capsule(x, 856, x - 60, 1024, 3, FLOOR_D)
    capsule(0, 856, 1024, 856, 4, FLOOR_D)
    # picture frame, knocked crooked by the blast
    poly([(96, 92), (268, 66), (282, 196), (110, 224)], (120, 84, 44))
    poly([(114, 108), (254, 88), (264, 184), (126, 206)], (196, 220, 205))
    ellipse(188, 138, 30, 30, (240, 200, 90))
    poly([(126, 206), (180, 150), (222, 186), (246, 162), (264, 184)],
         (90, 140, 110))
    # floor lamp, tilted, shade askew (right side)
    capsule(918, 856, 884, 470, 7, (60, 44, 34))
    ellipse(918, 862, 52, 12, (60, 44, 34))
    poly([(812, 478), (876, 356), (946, 392), (902, 512)], (244, 205, 130))
    poly([(812, 478), (902, 512), (890, 528), (826, 494)], (222, 176, 102))

    # --- explosion ring of fluff behind the dog (irregular, not a halo) ---
    ring = []
    for i in range(22):
        a = i / 22 * 2 * math.pi
        wob = 0.82 + 0.36 * rnd()
        cx = 512 + math.cos(a) * 372 * wob
        cy = 470 + math.sin(a) * 318 * wob
        r = (34 + rnd() * 34) * (0.72 if math.sin(a) < -0.55 else 1.0)
        ring.append((cx, cy, r))
    for cx, cy, r in ring:
        counted_clump(cx, cy, r)
    # burst shards of torn cushion fabric flying outward
    shards = [(150, 300, -30), (880, 260, 24), (120, 560, 18), (905, 540, -20),
              (250, 128, 40), (790, 120, -36), (180, 760, -14), (860, 740, 16)]
    for sx, sy, rot in shards:
        a = math.radians(rot)
        pts = []
        for dx, dy in [(-54, -16), (-18, -36), (6, -18), (40, -38), (58, 6),
                       (28, 16), (44, 34), (2, 26), (-24, 40), (-40, 12)]:
            pts.append((sx + dx * math.cos(a) - dy * math.sin(a),
                        sy + dx * math.sin(a) + dy * math.cos(a)))
        poly(pts, SOFA)
        poly(pts[:3], SOFA_L)
        counted_clump(sx + 8, sy + 16, 26)

    # --- sofa: rust, big, behind and below the dog ---
    # backrest
    poly([(118, 880), (118, 560), (150, 500), (874, 500), (906, 560),
          (906, 880)], SOFA_D)
    poly([(150, 860), (150, 560), (182, 528), (842, 528), (874, 560),
          (874, 860)], SOFA)
    # back cushions seams
    capsule(512, 536, 512, 700, 5, SOFA_D)
    capsule(330, 536, 330, 700, 4, SOFA_D)
    capsule(694, 536, 694, 700, 4, SOFA_D)
    # arms
    ellipse(150, 700, 86, 150, SOFA)
    ellipse(874, 700, 86, 150, SOFA)
    ellipse(150, 586, 80, 40, SOFA_L)
    ellipse(874, 586, 80, 40, SOFA_L)
    # seat cushions: left intact, right torn open
    poly([(196, 852), (196, 724), (500, 724), (500, 852)], SOFA_L)
    poly([(524, 852), (524, 724), (828, 724), (828, 852)], SOFA_L)
    capsule(512, 724, 512, 852, 5, SOFA_D)
    # jagged tear in the right seat cushion with stuffing bursting out
    tear = [(600, 800), (648, 748), (682, 792), (724, 742), (748, 798),
            (792, 770), (770, 830), (700, 812), (664, 842), (626, 820)]
    poly(tear, (96, 40, 28))
    counted_clump(724, 776, 58)
    counted_clump(640, 818, 40)
    counted_clump(748, 820, 44)
    # smaller tear on left back cushion
    poly([(238, 640), (276, 606), (296, 648), (330, 622), (318, 676),
          (268, 664), (246, 688)], (96, 40, 28))
    counted_clump(282, 646, 38)

    # big stuffing piles heaped on the seat either side of the dog
    for cx, cy, r in [(238, 726, 76), (300, 668, 56), (786, 726, 76),
                      (724, 664, 54), (196, 792, 58), (832, 792, 58)]:
        counted_clump(cx, cy, r)

    # --- the dog, sitting proudly in the middle ---
    # tail plume curling out to the left on the seat
    for i in range(9):
        t = i / 8
        ellipse(330 - 120 * t, 812 - 26 * math.sin(t * 2.4),
                58 - 20 * t, 34 - 10 * t, GOLD_L if i % 2 else GOLD)
    # haunches
    ellipse(368, 762, 96, 112, GOLD)
    ellipse(656, 762, 96, 112, GOLD)
    ellipse(356, 812, 68, 62, (202, 132, 58))
    ellipse(668, 812, 68, 62, (202, 132, 58))
    # body: proud upright chest
    poly([(392, 860), (398, 560), (446, 470), (578, 470), (626, 560),
          (632, 860)], GOLD)
    ellipse(512, 660, 128, 210, GOLD)
    # cream chest feathering (zigzag bib)
    bib = [(512, 500)]
    for i in range(7):
        y = 540 + i * 46
        wdt = 104 - i * 8
        bib.append((512 - wdt, y))
        bib.append((512 - wdt + 26, y + 30))
    bib.append((512, 856))
    for i in range(6, -1, -1):
        y = 540 + i * 46
        wdt = 104 - i * 8
        bib.append((512 + wdt - 26, y + 30))
        bib.append((512 + wdt, y))
    poly(bib, MUZZLE)
    # front legs straight down, paws planted
    capsule(442, 700, 438, 838, 40, GOLD)
    capsule(582, 700, 586, 838, 40, GOLD)
    capsule(406, 760, 404, 832, 5, GOLD_D)
    capsule(618, 760, 620, 832, 5, GOLD_D)
    ellipse(438, 852, 56, 30, GOLD_L)
    ellipse(586, 852, 56, 30, GOLD_L)
    for px_ in (414, 438, 462, 562, 586, 610):
        capsule(px_, 838, px_, 862, 4, GOLD_D)
    # one paw resting on a torn fabric scrap: the evidence
    poly([(540, 884), (640, 866), (668, 902), (566, 922)], SOFA)
    counted_clump(606, 892, 30)

    # ears first (behind head), long and floppy
    poly([(352, 250), (282, 330), (276, 520), (330, 596), (392, 540),
          (396, 340)], EAR)
    poly([(672, 250), (742, 330), (748, 520), (694, 596), (632, 540),
          (628, 340)], EAR)
    poly([(330, 330), (306, 480), (338, 556), (368, 500), (366, 360)], GOLD_D)
    poly([(694, 330), (718, 480), (686, 556), (656, 500), (658, 360)], GOLD_D)
    # head, chin high
    ellipse(512, 352, 196, 182, GOLD)
    ellipse(512, 300, 168, 140, GOLD_L)
    # forehead tuft
    poly([(462, 196), (492, 150), (516, 192), (544, 148), (562, 198),
          (512, 222)], GOLD_L)
    # cheeks
    ellipse(404, 430, 84, 92, GOLD)
    ellipse(620, 430, 84, 92, GOLD)
    # muzzle
    ellipse(512, 452, 108, 82, MUZZLE)
    ellipse(512, 424, 84, 58, (253, 236, 202))
    # nose
    ellipse(512, 414, 46, 34, NOSE)
    ellipse(496, 402, 16, 10, (122, 96, 92))
    # mouth: small flat innocent line, slight downturn at one corner
    capsule(512, 446, 512, 472, 6, INK)
    arc(482, 446, 30, 20, 20, 140, 6, INK)
    arc(542, 446, 30, 20, 40, 160, 6, INK)
    # eyes: wide, pupils glancing sideways-down (not at the wreckage)
    for ex in (428, 596):
        ellipse(ex, 338, 40, 46, WHITE)
        ellipse(ex - 17, 356, 21, 25, INK)
        ellipse(ex - 24, 346, 8, 10, WHITE)
        arc(ex, 330, 44, 50, 195, 345, 7, INK)      # upper lid line
    # raised innocent eyebrows
    arc(428, 268, 52, 30, 205, 335, 8, GOLD_D)
    arc(596, 268, 52, 30, 205, 335, 8, GOLD_D)
    # blush of innocence
    ellipse(386, 446, 30, 16, PINK)
    ellipse(638, 446, 30, 16, PINK)
    # fluff stuck on the dog: on the head, ear, chest, paw
    counted_clump(588, 196, 34)
    counted_clump(300, 470, 30)
    counted_clump(616, 612, 28)
    counted_clump(452, 820, 26)

    # --- foreground fluff: on the floor, drifting in the air ---
    for cx, cy, r in [(140, 940, 74), (300, 972, 58), (880, 946, 78),
                      (720, 978, 54), (512, 962, 46), (64, 830, 44),
                      (962, 826, 46)]:
        counted_clump(cx, cy, r)
    for i in range(14):
        cx = 70 + rnd() * 884
        cy = 60 + rnd() * 640
        if 300 < cx < 724 and 140 < cy < 560:
            continue
        counted_clump(cx, cy, 14 + rnd() * 20)
    print("fluff clumps:", CLUMPS[0])


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            rs = gs = bs = 0
            for dy in range(S):
                base = ((y * S + dy) * FW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    rs += buf[i]
                    gs += buf[i + 1]
                    bs += buf[i + 2]
            n = S * S
            raw += bytes((rs // n, gs // n, bs // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    print(path, len(png), "bytes")


if __name__ == "__main__":
    draw()
    write_png("/output/entry.png")
