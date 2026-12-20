#!/usr/bin/env python3
"""Wordless comedy image: a dopey guard dog lifts a raccoon to the cookie jar.

Pure standard library. Hand-written PNG encoder (zlib + struct) and a small
scanline rasterizer (rect / ellipse / polygon / thick-line helpers on a byte
canvas). Deterministic: no randomness at all. Writes /output/entry.png
(fallback ./entry.png), exactly 1024x1024.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- canvas
canvas = bytearray(W * H * 3)


def _span(y, x0, x1, rgb):
    """Fill one horizontal run with rgb (clamped to the canvas)."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    base = (y * W + x0) * 3
    canvas[base:base + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)


def rect(x0, y0, x1, y1, rgb):
    for y in range(int(y0), int(y1)):
        _span(y, int(x0), int(x1), rgb)


def ellipse(cx, cy, rx, ry, rgb):
    """Filled ellipse via per-row spans."""
    if rx <= 0 or ry <= 0:
        return
    y0 = int(cy - ry)
    y1 = int(cy + ry) + 1
    for y in range(y0, y1):
        t = (y - cy) / ry
        if t < -1.0 or t > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(y, int(cx - dx), int(cx + dx) + 1, rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def ring_ellipse(cx, cy, rx, ry, thick, rgb):
    """Ellipse outline: outer fill minus a shrunken inner fill needs the bg,
    so instead stamp small circles along the rim."""
    steps = max(24, int((rx + ry) * 1.2))
    for i in range(steps + 1):
        a = 2.0 * math.pi * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), thick, rgb)


def arc(cx, cy, rx, ry, a0, a1, thick, rgb):
    """Elliptical arc from angle a0 to a1 (radians), stamped with circles."""
    sweep = abs(a1 - a0)
    steps = max(8, int(sweep * (rx + ry) * 0.6))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), thick, rgb)


def thick_line(x0, y0, x1, y1, thick, rgb):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, int(dist / max(1.0, thick * 0.5)))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, thick, rgb)


def polygon(points, rgb):
    """Filled polygon via scanline edge intersections."""
    ys = [p[1] for p in points]
    y0 = int(min(ys))
    y1 = int(max(ys)) + 1
    n = len(points)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            xa, ya = points[i]
            xb, yb = points[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]) + 1, rgb)


def poly_outline(points, thick, rgb):
    n = len(points)
    for i in range(n):
        xa, ya = points[i]
        xb, yb = points[(i + 1) % n]
        thick_line(xa, ya, xb, yb, thick, rgb)


def star(cx, cy, r_out, r_in, rgb, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, rgb)


def rounded_rect(x0, y0, x1, y1, r, rgb):
    rect(x0 + r, y0, x1 - r, y1, rgb)
    rect(x0, y0 + r, x1, y1 - r, rgb)
    circle(x0 + r, y0 + r, r, rgb)
    circle(x1 - r, y0 + r, r, rgb)
    circle(x0 + r, y1 - r, r, rgb)
    circle(x1 - r, y1 - r, r, rgb)


# ---------------------------------------------------------------- palette
INK = (58, 36, 28)
WALL = (255, 233, 199)
WALL_SH = (244, 212, 168)
FLOOR = (176, 116, 72)
FLOOR_D = (150, 94, 56)
COUNTER_TOP = (255, 250, 238)
CABINET = (94, 168, 160)
CABINET_D = (70, 138, 132)
DOG = (240, 178, 92)
DOG_D = (196, 128, 62)
DOG_EAR = (128, 74, 42)
CREAM = (255, 244, 222)
NOSE = (66, 40, 36)
TONGUE = (244, 120, 140)
VEST = (64, 110, 190)
VEST_D = (46, 82, 150)
GOLD = (252, 196, 52)
RAC = (150, 152, 160)
RAC_D = (92, 94, 104)
RAC_MASK = (52, 52, 62)
COOKIE = (214, 150, 84)
COOKIE_D = (120, 72, 36)
CHEESE = (255, 205, 66)
CHEESE_D = (230, 168, 34)
GLASS = (205, 236, 245)
BAG = (232, 84, 92)
BAG_D = (196, 56, 68)
CHIP = (255, 214, 120)
WHITE = (255, 255, 255)
BLUSH = (250, 160, 140)
WOOD = (150, 98, 58)
WOOD_D = (118, 74, 42)


# ---------------------------------------------------------------- scene
def draw_background():
    # wall with a soft horizontal band
    rect(0, 0, W, 640, WALL)
    rect(0, 470, W, 640, WALL_SH)
    # floor planks
    rect(0, 640, W, H, FLOOR)
    for y in range(690, H, 64):
        rect(0, y, W, y + 5, FLOOR_D)
    for x in (140, 420, 700, 940):
        rect(x, 640, x + 5, H, FLOOR_D)
    # simple round window, plain (no markings), warm light disc
    circle(150, 140, 86, INK)
    circle(150, 140, 76, (255, 222, 140))
    circle(126, 116, 26, (255, 240, 190))
    thick_line(150, 66, 150, 214, 5, INK)
    thick_line(76, 140, 224, 140, 5, INK)
    # a plain wall clock with hands only (no numerals)
    circle(905, 120, 52, INK)
    circle(905, 120, 44, WHITE)
    thick_line(905, 120, 905, 88, 5, INK)
    thick_line(905, 120, 930, 132, 5, INK)
    circle(905, 120, 6, INK)


def draw_counter():
    # cabinet body
    rect(540, 402, W, 730, CABINET)
    rect(540, 402, W, 730, CABINET)  # base
    # cabinet doors
    for x0 in (566, 716, 866):
        rounded_rect(x0, 440, x0 + 128, 692, 10, CABINET_D)
        rounded_rect(x0 + 10, 450, x0 + 118, 682, 8, CABINET)
        circle(x0 + 104, 566, 9, GOLD)
    # countertop slab with dark front edge
    rect(520, 368, W, 404, COUNTER_TOP)
    rect(520, 396, W, 410, INK)
    rect(520, 368, W, 376, WHITE)
    # floor shadow under counter
    ellipse(780, 742, 260, 22, FLOOR_D)


def draw_cookie(cx, cy, r):
    circle(cx, cy, r, COOKIE_D)
    circle(cx, cy, r - 4, COOKIE)
    for dx, dy, rr in ((-0.4, -0.3, 0.16), (0.35, -0.45, 0.13), (0.05, 0.05, 0.18),
                       (-0.45, 0.35, 0.13), (0.45, 0.3, 0.15), (-0.1, -0.55, 0.1)):
        circle(cx + dx * r, cy + dy * r, max(3, rr * r), COOKIE_D)


def draw_snacks_on_counter():
    # --- cookie jar (glass), close to the raccoon so the reach reads
    jx, jy = 806, 368          # jar base center, sits on countertop
    # glass body with rounded shoulders
    rounded_rect(jx - 68, jy - 146, jx + 68, jy, 22, GLASS)
    # cookies visible inside the glass
    draw_cookie(jx - 34, jy - 58, 32)
    draw_cookie(jx + 30, jy - 74, 34)
    draw_cookie(jx - 2, jy - 28, 30)
    # glass shine
    thick_line(jx - 46, jy - 124, jx - 46, jy - 26, 6, WHITE)
    # rounded outline: sides + bottom + shoulder arcs
    thick_line(jx - 68, jy - 120, jx - 68, jy - 22, 5, INK)
    thick_line(jx + 68, jy - 120, jx + 68, jy - 22, 5, INK)
    thick_line(jx - 46, jy - 2, jx + 46, jy - 2, 5, INK)
    arc(jx - 46, jy - 124, 22, 22, math.pi, math.pi * 1.5, 5, INK)
    arc(jx + 46, jy - 124, 22, 22, math.pi * 1.5, math.pi * 2, 5, INK)
    arc(jx - 46, jy - 22, 22, 22, math.pi * 0.5, math.pi, 5, INK)
    arc(jx + 46, jy - 22, 22, 22, 0, math.pi * 0.5, 5, INK)
    # open mouth: dark rim ellipse (lid is off!)
    ellipse(jx, jy - 146, 58, 14, INK)
    ellipse(jx, jy - 148, 50, 10, (90, 60, 40))
    # the lid the dog helpfully removed, dropped on the floor by the counter
    ellipse(jx + 96, 742, 44, 13, INK)
    ellipse(jx + 96, 738, 44, 13, (190, 90, 70))
    circle(jx + 96, 728, 9, INK)
    # --- cheese wedge at the right end of the counter
    cx0, cy0 = 902, 368
    polygon([(cx0, cy0), (cx0 + 92, cy0), (cx0 + 92, cy0 - 50)], CHEESE)
    poly_outline([(cx0, cy0), (cx0 + 92, cy0), (cx0 + 92, cy0 - 50)], 4, CHEESE_D)
    circle(cx0 + 60, cy0 - 15, 10, CHEESE_D)
    circle(cx0 + 78, cy0 - 32, 7, CHEESE_D)
    circle(cx0 + 36, cy0 - 8, 6, CHEESE_D)
    # crumbs on the counter
    for dx, dy, rr in ((700, 358, 5), (724, 364, 4), (884, 356, 5), (660, 362, 4)):
        circle(dx, dy, rr, COOKIE_D)


def draw_stool():
    # wooden stool the dog steadies with one paw (under the raccoon's perch)
    sx, sy = 648, 520   # seat center
    # legs
    thick_line(sx - 46, sy + 14, sx - 62, sy + 190, 11, WOOD_D)
    thick_line(sx + 46, sy + 14, sx + 62, sy + 190, 11, WOOD_D)
    thick_line(sx - 58, sy + 130, sx + 58, sy + 130, 8, WOOD_D)
    # seat
    ellipse(sx, sy + 8, 78, 20, WOOD_D)
    ellipse(sx, sy, 78, 20, WOOD)
    ellipse(sx - 20, sy - 4, 30, 7, (196, 138, 84))


def draw_dog():
    # tail wagging: tail shape + two soft motion arcs in the tail's own tone
    arc(120, 700, 92, 120, -2.4, -0.7, 20, DOG)
    arc(120, 700, 92, 120, -2.4, -0.7, 8, DOG_D)
    arc(108, 668, 104, 134, -2.45, -1.5, 6, DOG_D)
    arc(88, 692, 122, 152, -2.45, -1.6, 6, DOG_D)

    # hind legs / feet
    ellipse(215, 925, 78, 34, DOG_D)
    ellipse(215, 918, 78, 30, DOG)
    ellipse(430, 925, 78, 34, DOG_D)
    ellipse(430, 918, 78, 30, DOG)
    for fx in (215, 430):
        for dx in (-30, 0, 30):
            thick_line(fx + dx, 900, fx + dx, 922, 4, DOG_D)

    # body (big rounded belly)
    ellipse(320, 690, 205, 250, DOG_D)
    ellipse(320, 682, 198, 243, DOG)
    ellipse(320, 730, 140, 165, CREAM)   # belly patch

    # too-small guard vest: two blue panels + gold star badge (no lettering)
    polygon([(215, 560), (305, 620), (300, 790), (200, 740)], VEST)
    polygon([(425, 560), (335, 620), (340, 790), (440, 740)], VEST)
    poly_outline([(215, 560), (305, 620), (300, 790), (200, 740)], 4, VEST_D)
    poly_outline([(425, 560), (335, 620), (340, 790), (440, 740)], 4, VEST_D)
    # collar band
    arc(320, 520, 150, 70, 0.15, math.pi - 0.15, 14, VEST_D)
    circle(320, 592, 30, INK)
    circle(320, 592, 25, GOLD)
    star(320, 592, 17, 7, (255, 240, 180))

    # raised right arm lifting the raccoon toward the jar (drawn before raccoon)
    thick_line(470, 560, 612, 430, 36, DOG_D)
    thick_line(466, 554, 608, 424, 30, DOG)
    # open paw platform under the raccoon
    ellipse(622, 416, 52, 24, DOG_D)
    ellipse(622, 410, 52, 22, DOG)
    for dx in (-30, -8, 16, 36):
        ellipse(622 + dx, 392, 11, 14, DOG_D)
        ellipse(622 + dx, 390, 9, 12, DOG)

    # left front leg reaching right, paw gripping the stool seat edge to steady it
    # (drawn after the raised arm so the grip stays visible)
    thick_line(438, 660, 580, 532, 34, DOG_D)
    thick_line(434, 654, 576, 526, 28, DOG)
    ellipse(584, 522, 32, 24, DOG_D)
    ellipse(584, 518, 28, 20, DOG)
    for dx in (-13, 1, 15):
        thick_line(584 + dx, 506, 584 + dx, 522, 4, DOG_D)

    # ---- head
    hx, hy = 310, 350
    # floppy ears
    ellipse(hx - 168, hy - 20, 62, 130, DOG_EAR)
    ellipse(hx - 160, hy - 16, 46, 112, (160, 96, 56))
    ellipse(hx + 168, hy - 20, 62, 130, DOG_EAR)
    ellipse(hx + 160, hy - 16, 46, 112, (160, 96, 56))
    # skull
    ellipse(hx, hy, 185, 165, DOG_D)
    ellipse(hx, hy - 4, 178, 158, DOG)
    # cream muzzle
    ellipse(hx, hy + 78, 112, 82, CREAM)
    # spot patch over one eye (dopey charm)
    ellipse(hx + 96, hy - 62, 52, 44, DOG_D)
    # happy closed eyes: thick upward arcs
    arc(hx - 82, hy - 34, 34, 26, math.pi * 1.05, math.pi * 1.95, 9, INK)
    arc(hx + 96, hy - 34, 34, 26, math.pi * 1.05, math.pi * 1.95, 9, INK)
    # raised proud eyebrows
    arc(hx - 82, hy - 92, 36, 20, math.pi * 1.1, math.pi * 1.9, 7, INK)
    arc(hx + 96, hy - 92, 36, 20, math.pi * 1.1, math.pi * 1.9, 7, INK)
    # big nose
    ellipse(hx, hy + 40, 42, 30, NOSE)
    ellipse(hx - 14, hy + 30, 13, 8, (140, 100, 96))
    # wide open grin with tongue lolling out
    arc(hx, hy + 66, 78, 56, 0.25, math.pi - 0.25, 9, INK)
    polygon([(hx - 34, hy + 96), (hx + 34, hy + 96), (hx + 26, hy + 158), (hx - 26, hy + 158)], TONGUE)
    ellipse(hx, hy + 158, 27, 12, TONGUE)
    thick_line(hx, hy + 104, hx, hy + 150, 4, (214, 86, 108))
    # rosy cheeks
    ellipse(hx - 128, hy + 52, 24, 15, BLUSH)
    ellipse(hx + 132, hy + 52, 24, 15, BLUSH)
    # pride sparkles around the head
    star(hx - 210, hy - 150, 22, 9, GOLD)
    star(hx + 214, hy - 168, 26, 11, GOLD)
    star(hx + 30, hy - 196, 18, 7, GOLD)


def draw_raccoon():
    # perched on the dog's raised paw: one arm deep in the cookie jar,
    # the other hugging a stolen cookie, smug face
    rx, ry = 628, 292
    # striped tail curling up behind
    arc(rx + 84, ry + 72, 74, 100, -1.9, 0.9, 24, RAC)
    for a in (-1.5, -0.9, -0.3, 0.3, 0.8):
        circle(rx + 84 + 74 * math.cos(a), ry + 72 + 100 * math.sin(a), 14, RAC_D)
    # body
    ellipse(rx, ry + 44, 74, 82, RAC_D)
    ellipse(rx, ry + 40, 68, 76, RAC)
    ellipse(rx, ry + 64, 42, 50, (226, 228, 234))
    # feet gripping the paw platform
    ellipse(rx - 38, ry + 118, 22, 13, RAC_D)
    ellipse(rx + 38, ry + 118, 22, 13, RAC_D)
    # reaching arm: paw inside the jar mouth, pulling a cookie out
    thick_line(rx + 58, ry + 6, 776, 236, 15, RAC_D)
    thick_line(rx + 56, ry + 2, 774, 232, 11, RAC)
    draw_cookie(778, 206, 30)          # cookie half out of the jar
    circle(772, 224, 11, RAC_D)        # paw gripping it
    # head
    ellipse(rx, ry - 58, 72, 62, RAC_D)
    ellipse(rx, ry - 60, 66, 56, RAC)
    # ears
    polygon([(rx - 58, ry - 98), (rx - 38, ry - 136), (rx - 14, ry - 106)], RAC_D)
    polygon([(rx + 58, ry - 98), (rx + 38, ry - 136), (rx + 14, ry - 106)], RAC_D)
    polygon([(rx - 49, ry - 102), (rx - 38, ry - 122), (rx - 25, ry - 106)], (240, 200, 200))
    polygon([(rx + 49, ry - 102), (rx + 38, ry - 122), (rx + 25, ry - 106)], (240, 200, 200))
    # bandit mask
    ellipse(rx, ry - 66, 65, 29, RAC_MASK)
    # smug half-lidded eyes: white crescents + heavy lids + pupils looking sideways
    for ex in (rx - 27, rx + 27):
        ellipse(ex, ry - 66, 15, 12, WHITE)
        circle(ex + 5, ry - 64, 7, INK)
        rect(ex - 16, ry - 82, ex + 16, ry - 71, RAC_MASK)
        thick_line(ex - 15, ry - 71, ex + 15, ry - 71, 4, INK)
    # muzzle + smirk + tiny tongue tip of triumph
    ellipse(rx, ry - 28, 34, 22, (226, 228, 234))
    ellipse(rx, ry - 39, 11, 8, NOSE)
    arc(rx + 8, ry - 26, 22, 13, 0.3, 1.9, 5, INK)   # lopsided smirk
    ellipse(rx + 26, ry - 16, 8, 6, TONGUE)
    # stuffed cheek bulge
    ellipse(rx - 48, ry - 26, 18, 14, RAC)
    # big hugged cookie in front of belly
    draw_cookie(rx - 10, ry + 52, 52)
    # left arm wrapped around the hugged cookie
    thick_line(rx - 60, ry + 20, rx - 34, ry + 62, 14, RAC_D)
    circle(rx - 34, ry + 62, 11, RAC_D)
    # crumb on chin
    circle(rx + 10, ry - 12, 4, COOKIE_D)


def draw_details():
    # paw-print trail across the floor toward the counter
    def paw(x, y, s):
        ellipse(x, y, 16 * s, 12 * s, FLOOR_D)
        for dx, dy in ((-18, -12), (-6, -18), (7, -18), (18, -12)):
            circle(x + dx * s, y + dy * s, 6 * s, FLOOR_D)
    paw(560, 880, 1.0)
    paw(650, 830, 0.9)
    paw(740, 880, 1.0)
    paw(830, 830, 0.85)
    # crumbs scattered under the raccoon
    for dx, dy, rr in ((600, 470, 5), (640, 500, 4), (580, 510, 4), (680, 480, 5), (620, 540, 3)):
        circle(dx, dy, rr, COOKIE_D)
    # tipped snack bag on the floor, chips spilling toward the paw prints
    bx, by = 726, 772
    polygon([(bx, by), (bx + 92, by - 30), (bx + 112, by + 10), (bx + 24, by + 34)], BAG)
    poly_outline([(bx, by), (bx + 92, by - 30), (bx + 112, by + 10), (bx + 24, by + 34)], 4, BAG_D)
    polygon([(bx + 10, by + 5), (bx + 86, by - 18), (bx + 98, by + 3), (bx + 24, by + 24)], BAG_D)
    # dark open mouth at the spilling end + crimped sealed end
    ellipse(bx + 12, by + 16, 16, 10, (90, 30, 36))
    for i in range(4):
        thick_line(bx + 96 + i * 5, by - 22 + i * 3, bx + 100 + i * 5, by - 6 + i * 3, 3, BAG_D)
    for dx, dy in ((-20, 26), (-38, 16), (-12, 36), (-52, 28), (-30, 44), (-58, 40)):
        ellipse(bx + dx, by + dy, 16, 9, CHIP)


def render():
    draw_background()
    draw_counter()
    draw_snacks_on_counter()
    draw_stool()
    draw_dog()
    draw_raccoon()
    draw_details()


# ---------------------------------------------------------------- PNG out
def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += canvas[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    try:
        size = write_png(out)
    except OSError:
        out = "entry.png"
        size = write_png(out)
    print(f"wrote {out}: {size} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
