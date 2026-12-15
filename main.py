#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, no regrets.

Pure Python 3.13 standard library. Draws one editorial cartoon as a PNG
to /output/entry.png (1024x768) with a hand-written rasteriser and PNG
encoder -- no Pillow, no network, fully deterministic.
"""
import math
import os
import struct
import zlib

W, H = 1024, 768
SS = 2  # supersampling factor, box-downscaled for anti-aliasing
CW, CH = W * SS, H * SS

# Palette: warm room, teal sofa (so the white fluff pops), golden dog.
CREAM = (246, 233, 205)
WALL_DARK = (236, 217, 182)
FLOOR = (176, 124, 82)
FLOOR_DARK = (150, 102, 64)
RUG = (196, 84, 72)
RUG_EDGE = (168, 64, 56)
TEAL = (38, 122, 124)
TEAL_DARK = (27, 94, 98)
TEAL_LIGHT = (62, 150, 150)
INK = (43, 36, 32)
FLUFF = (255, 252, 246)
FLUFF_SHADE = (224, 220, 208)
GOLD = (232, 170, 74)
GOLD_DARK = (198, 132, 48)
GOLD_LIGHT = (248, 203, 118)
CREAM_FUR = (252, 233, 190)
NOSE = (52, 40, 38)
PINK = (232, 140, 140)

canvas = bytearray(CW * CH * 3)


def put(x, y, color):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        canvas[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    row = bytes(color) * max(0, x1 - x0)
    for y in range(max(0, y0), min(CH, y1)):
        i = (y * CW + max(0, x0)) * 3
        canvas[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = int(cx - dx), int(cx + dx)
        row = bytes(color) * max(0, x1 - x0)
        if 0 <= y < CH:
            i = (y * CW + max(0, x0)) * 3
            canvas[i:i + len(row)] = row


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            row = bytes(color) * max(0, int(b) - int(a))
            if 0 <= y < CH:
                i = (y * CW + max(0, int(a))) * 3
                canvas[i:i + len(row)] = row


def line(x0, y0, x1, y1, width, color):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
    for s in range(steps + 1):
        t = s / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color)


def arc(cx, cy, r, a0, a1, width, color):
    steps = max(8, int(abs(a1 - a0) * r))
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, color)


def rrect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color)


def outline_ellipse(cx, cy, rx, ry, width, color):
    steps = 140
    for s in range(steps + 1):
        a = 2 * math.pi * s / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2, color)


def fluff(cx, cy, r, seed=0):
    """One cloud of cushion stuffing: shaded base, white lobes, ink wisps."""
    ellipse(cx, cy + r * 0.18, r, r * 0.62, FLUFF_SHADE)
    lobes = [(-0.55, 0.1, 0.52), (-0.2, -0.28, 0.6), (0.25, -0.32, 0.64),
             (0.6, 0.05, 0.5), (0.0, 0.12, 0.66)]
    for i, (dx, dy, s) in enumerate(lobes):
        wob = math.sin(seed * 3.1 + i * 1.7) * r * 0.06
        circle(cx + dx * r + wob, cy + dy * r, r * s, FLUFF)
    arc(cx - r * 0.2, cy - r * 0.05, r * 0.34, math.pi * 1.05,
        math.pi * 1.75, 2.2, FLUFF_SHADE)
    arc(cx + r * 0.3, cy + r * 0.08, r * 0.26, math.pi * 1.1,
        math.pi * 1.8, 2.2, FLUFF_SHADE)


def draw_room():
    rect(0, 0, W, 560, CREAM)
    rect(0, 560, W, H, FLOOR)
    for i in range(9):  # floorboards
        y = 566 + i * 24
        line(0, y, W, y, 2, FLOOR_DARK)
    rect(0, 548, W, 562, WALL_DARK)  # skirting
    # A crooked picture frame: even the wall noticed.
    polygon([(96, 84), (268, 66), (282, 196), (110, 214)], INK)
    polygon([(108, 96), (258, 80), (270, 186), (120, 202)], (188, 216, 222))
    circle(196, 128, 26, (244, 196, 92))
    polygon([(120, 200), (178, 140), (224, 200)], (110, 160, 110))
    polygon([(196, 200), (240, 152), (268, 196)], (88, 140, 96))
    # Rug under the crime scene.
    ellipse(512, 700, 430, 58, RUG_EDGE)
    ellipse(512, 696, 414, 52, RUG)
    ellipse(512, 696, 330, 38, (208, 104, 88))


def draw_sofa():
    # Back, seat base, arms -- big teal stage for the white explosion.
    rrect(150, 252, 874, 560, 46, TEAL_DARK)
    rrect(168, 268, 856, 548, 40, TEAL)
    # Intact side back-cushions.
    rrect(196, 292, 392, 470, 30, TEAL_LIGHT)
    rrect(632, 292, 828, 470, 30, TEAL_LIGHT)
    outline_ellipse(294, 381, 92, 84, 3, TEAL_DARK)
    outline_ellipse(730, 381, 92, 84, 3, TEAL_DARK)
    # The middle back-cushion: burst open, dark hollow, torn flaps.
    rrect(404, 292, 620, 470, 30, TEAL_LIGHT)
    ellipse(512, 392, 86, 76, (24, 62, 66))
    polygon([(448, 330), (512, 392), (436, 442), (420, 372)], TEAL)
    polygon([(576, 330), (512, 392), (588, 442), (604, 372)], TEAL)
    polygon([(470, 318), (512, 392), (554, 318)], TEAL_DARK)
    # Seat cushions; the middle one is a crater of stuffing.
    rrect(196, 452, 400, 540, 24, TEAL_LIGHT)
    rrect(624, 452, 828, 540, 24, TEAL_LIGHT)
    rrect(404, 452, 620, 540, 24, TEAL_DARK)
    # Arms and feet.
    rrect(118, 372, 226, 580, 42, TEAL)
    rrect(798, 372, 906, 580, 42, TEAL)
    ellipse(172, 392, 50, 30, TEAL_LIGHT)
    ellipse(852, 392, 50, 30, TEAL_LIGHT)
    rect(196, 576, 226, 616, INK)
    rect(798, 576, 828, 616, INK)
    rect(150, 540, 874, 584, TEAL_DARK)


def draw_dog():
    """Sitting bolt upright in the crater, radiating innocence."""
    # Tail thumping happily against the fluff (he is NOT sorry).
    arc(612, 540, 66, -0.5, 0.9, 30, GOLD_DARK)
    arc(612, 540, 66, -0.5, 0.9, 18, GOLD)
    # Haunches and body.
    ellipse(438, 528, 62, 48, GOLD_DARK)
    ellipse(586, 528, 62, 48, GOLD_DARK)
    ellipse(512, 452, 96, 118, GOLD)
    ellipse(512, 482, 62, 88, CREAM_FUR)  # chest
    # Front legs planted neatly side by side, like a good boy.
    rrect(462, 486, 500, 576, 18, GOLD)
    rrect(524, 486, 562, 576, 18, GOLD)
    ellipse(481, 580, 30, 15, GOLD_LIGHT)
    ellipse(543, 580, 30, 15, GOLD_LIGHT)
    for x in (470, 481, 492, 532, 543, 554):  # toe beans lines
        line(x, 570, x, 584, 2.4, GOLD_DARK)
    # Ears first (behind the head), long and floppy.
    ellipse(424, 268, 40, 88, GOLD_DARK)
    ellipse(600, 268, 40, 88, GOLD_DARK)
    ellipse(430, 282, 24, 66, (176, 112, 40))
    ellipse(594, 282, 24, 66, (176, 112, 40))
    # Head held high.
    ellipse(512, 262, 98, 92, GOLD)
    ellipse(512, 216, 78, 54, GOLD_LIGHT)
    # Muzzle.
    ellipse(512, 316, 56, 44, CREAM_FUR)
    ellipse(512, 292, 27, 19, NOSE)
    ellipse(503, 286, 9, 6, (120, 104, 100))  # nose shine
    line(512, 310, 512, 330, 4, INK)
    # The smug, unbothered half-smile (y grows downward: 0..pi is the
    # bottom half of the circle, which is what makes it a smile).
    arc(497, 330, 15, 0.15, math.pi - 0.15, 4.5, INK)
    arc(527, 330, 15, 0.15, math.pi - 0.15, 4.5, INK)
    # Calm eyes glancing sideways, lids at half-mast: total denial.
    for cx in (466, 558):
        ellipse(cx, 252, 17, 15, (255, 255, 255))
        circle(cx + 7, 256, 8, INK)          # pupils look away
        circle(cx + 10, 252, 2.6, (255, 255, 255))
        ellipse(cx, 240, 18, 9, GOLD)        # heavy, sleepy eyelid
        arc(cx, 246, 19, math.pi * 1.08, math.pi * 1.92, 5, GOLD_DARK)
    # One raised eyebrow: "Really? You're asking ME?"
    arc(466, 222, 24, math.pi * 1.15, math.pi * 1.85, 5, GOLD_DARK)
    arc(558, 230, 24, math.pi * 1.15, math.pi * 1.85, 5, GOLD_DARK)
    # Rosy cheek, because he is adorable and knows it.
    ellipse(436, 306, 16, 10, PINK)
    ellipse(588, 306, 16, 10, PINK)


def draw_explosion_back():
    """Stuffing BEHIND the dog: burst seam and the crater he sits in."""
    # Torn seam: dashed white stitching ripped apart around the hole.
    for a in range(0, 360, 18):
        rad = math.radians(a)
        x, y = 512 + 104 * math.cos(rad), 392 + 92 * math.sin(rad)
        if abs(x - 512) < 78 and y < 470:
            continue  # hidden behind the dog anyway
        line(x - 6 * math.sin(rad), y + 6 * math.cos(rad),
             x + 6 * math.sin(rad), y - 6 * math.cos(rad), 3.4, FLUFF)
    # Stuffing erupting either side of him, never over his face.
    fluff(404, 380, 54, 4)
    fluff(620, 380, 54, 5)
    fluff(392, 470, 58, 6)
    fluff(632, 470, 58, 7)
    # Jagged torn cushion flaps flung outward, teal fabric against fluff.
    polygon([(398, 452), (322, 486), (368, 500), (318, 534), (402, 536)],
            TEAL_DARK)
    polygon([(626, 452), (702, 486), (656, 500), (706, 534), (622, 536)],
            TEAL_DARK)
    polygon([(398, 452), (340, 482), (402, 512)], TEAL)
    polygon([(626, 452), (684, 482), (622, 512)], TEAL)
    # The crater mound, low enough that his neat front paws stay visible.
    fluff(408, 548, 62, 1)
    fluff(616, 548, 62, 2)
    fluff(512, 576, 66, 3)


def draw_explosion_front():
    """Airborne and floor fluff, drawn over the room but clear of the dog."""
    airborne = [(300, 210, 34), (724, 196, 38), (196, 330, 28),
                (832, 322, 30), (392, 128, 26), (646, 116, 28),
                (512, 84, 22), (128, 470, 30), (900, 466, 32)]
    for i, (x, y, r) in enumerate(airborne):
        arc(x - r - 14, y + 10, 20, math.pi * 0.9, math.pi * 1.6, 3, FLUFF_SHADE)
        fluff(x, y, r, 10 + i)
    # Drifts on the floor and rug: the evidence trail.
    for i, (x, y, r) in enumerate([(210, 636, 46), (820, 640, 50),
                                   (330, 676, 38), (700, 682, 40),
                                   (512, 656, 30), (120, 596, 30),
                                   (908, 600, 32)]):
        fluff(x, y, r, 30 + i)
    # One incriminating tuft worn as a hat. He has not noticed. Or has he?
    fluff(512, 166, 32, 41)
    # A few loose strands still clinging to his chest.
    for x, y in ((486, 452), (532, 478), (505, 508)):
        fluff(x, y, 13, x)


# Tiny 5x7 bitmap font, only the glyphs the denial needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": ["....."] * 7,
}


def draw_text(cx, cy, text, scale, color):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for row_i, row in enumerate(glyph):
            for col_i, px in enumerate(row):
                if px == "#":
                    rect(x + col_i * scale, cy + row_i * scale,
                         x + (col_i + 1) * scale, cy + (row_i + 1) * scale,
                         color)
        x += 6 * scale


def draw_speech():
    """The denial, delivered deadpan, in a neat editorial speech bubble."""
    polygon([(668, 150), (612, 252), (706, 168)], INK)       # tail outline
    polygon([(672, 146), (620, 244), (702, 162)], FLUFF)     # tail fill
    rrect(656, 44, 972, 158, 34, INK)
    rrect(662, 50, 966, 152, 30, FLUFF)
    draw_text(814, 74, "IT WAS LIKE THIS", 2.8, INK)
    draw_text(814, 108, "WHEN I GOT HERE.", 2.8, INK)


def render():
    draw_room()
    draw_sofa()
    draw_explosion_back()
    draw_dog()
    draw_explosion_front()
    draw_speech()


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def png_bytes(rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    render()
    data = png_bytes(downscale())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    # Self-check: a real PNG, within the picture caps, exactly as drawn.
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (W, H)
    assert len(data) <= 1024 * 1024
    print(f"wrote {path}: {W}x{H}, {len(data)} bytes")


if __name__ == "__main__":
    main()
