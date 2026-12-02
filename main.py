#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown.

A deterministic program that draws one endearing kitten picture and writes
it to /output/entry.png. Pure standard library: the picture is rasterised
by hand (supersampled shapes) and encoded as a PNG with zlib, so the same
bytes come out on every run, on any machine.
"""

import hashlib
import os
import struct
import zlib

W = H = 768
SS = 2  # supersampling factor: draw at 1536, downsample to 768


# ---------------------------------------------------------------- pixels
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(rgb)

    def blend(self, x, y, rgb, a):
        """Blend rgb over the pixel at (x, y) with opacity a (0..1)."""
        if not (0 <= x < self.w and 0 <= y < self.h) or a <= 0:
            return
        if a >= 1:
            self.set(x, y, rgb)
            return
        i = (y * self.w + x) * 3
        for c in range(3):
            self.buf[i + c] = int(self.buf[i + c] * (1 - a) + rgb[c] * a + 0.5)

    def circle(self, cx, cy, r, rgb, a=1.0):
        r2 = r * r
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y - cy
            dx = (max(0.0, r2 - dy * dy)) ** 0.5
            for x in range(int(cx - dx), int(cx + dx) + 1):
                self.blend(x, y, rgb, a)

    def ellipse(self, cx, cy, rx, ry, rgb, a=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            dx = rx * (max(0.0, 1 - dy * dy)) ** 0.5
            for x in range(int(cx - dx), int(cx + dx) + 1):
                self.blend(x, y, rgb, a)

    def poly(self, pts, rgb, a=1.0):
        """Scanline fill of a polygon given as [(x, y), ...]."""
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
            for j in range(0, len(xs) - 1, 2):
                for x in range(int(xs[j]), int(xs[j + 1]) + 1):
                    self.blend(x, y, rgb, a)

    def thick_line(self, x0, y0, x1, y1, w, rgb, a=1.0):
        steps = int(max(abs(x1 - x0), abs(y1 - y0), 1)) + 1
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, rgb, a)

    def bezier(self, p0, p1, p2, w, rgb, a=1.0, steps=40):
        prev = None
        for s in range(steps + 1):
            t = s / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            if prev is not None:
                self.thick_line(prev[0], prev[1], x, y, w, rgb, a)
            prev = (x, y)


# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 233, 198)
CREAM_BOT = (255, 215, 172)
SUN = (255, 213, 105)
CLOUD = (255, 250, 240)
RUG = (233, 182, 152)
RUG_IN = (241, 202, 172)
GINGER = (245, 166, 91)
GINGER_DARK = (216, 132, 58)
CREAM_FUR = (255, 226, 190)
PINK = (232, 122, 132)
PINK_SOFT = (245, 160, 165)
EYE_GREEN = (96, 158, 96)
EYE_RIM = (70, 120, 70)
BLACK = (40, 30, 25)
WHISKER = (130, 95, 70)
YARN = (216, 92, 112)
YARN_DARK = (178, 62, 84)
WHITE = (255, 255, 255)


def draw():
    c = Canvas(W * SS, H * SS)
    s = SS  # scale helper: all coordinates below are in 768-space

    # Warm cream background, vertical gradient.
    for y in range(H * SS):
        t = y / (H * SS)
        rgb = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                    for i in range(3))
        for x in range(W * SS):
            c.set(x, y, rgb)

    # Sun with a soft glow, top left.
    c.circle(110 * s, 105 * s, 72 * s, SUN, 0.30)
    c.circle(110 * s, 105 * s, 52 * s, SUN)

    # Clouds.
    for cx, cy, rx, ry in [(585, 92, 72, 26), (655, 122, 54, 20),
                           (170, 168, 60, 20), (222, 190, 44, 16)]:
        c.ellipse(cx * s, cy * s, rx * s, ry * s, CLOUD, 0.9)

    # Rug.
    c.ellipse(384 * s, 648 * s, 300 * s, 80 * s, RUG)
    c.ellipse(384 * s, 648 * s, 252 * s, 62 * s, RUG_IN)

    # Tail curling up behind the body, right side.
    c.bezier((512 * s, 640 * s), (610 * s, 620 * s), (606 * s, 500 * s),
             36 * s, GINGER, steps=48)
    c.circle(606 * s, 500 * s, 19 * s, CREAM_FUR)

    # Yarn ball and its loose thread, right of the kitten.
    c.circle(608 * s, 596 * s, 46 * s, YARN)
    for dx, dy in [(-18, -14), (4, -20), (20, 2), (-6, 18), (14, 20)]:
        c.thick_line((608 + dx - 14) * s, (596 + dy) * s,
                     (608 + dx + 14) * s, (596 + dy + 6) * s, 5 * s, YARN_DARK)
    c.bezier((566 * s, 606 * s), (500 * s, 660 * s), (452 * s, 668 * s),
             5 * s, YARN_DARK)

    # Body and belly.
    c.ellipse(384 * s, 622 * s, 150 * s, 96 * s, GINGER)
    c.ellipse(384 * s, 646 * s, 96 * s, 62 * s, CREAM_FUR)

    # Front paws.
    c.ellipse(302 * s, 692 * s, 56 * s, 30 * s, GINGER)
    c.ellipse(466 * s, 692 * s, 56 * s, 30 * s, GINGER)
    for px in (290, 306, 462, 478):
        c.thick_line(px * s, 682 * s, px * s, 700 * s, 3 * s, GINGER_DARK, 0.8)

    # Ears, drawn on top of the head so they sit on it with no gap.
    c.poly([(238 * s, 150 * s), (340 * s, 185 * s), (295 * s, 330 * s)], GINGER)
    c.poly([(530 * s, 150 * s), (428 * s, 185 * s), (473 * s, 330 * s)], GINGER)
    c.poly([(262 * s, 175 * s), (322 * s, 195 * s), (295 * s, 300 * s)], PINK_SOFT)
    c.poly([(506 * s, 175 * s), (446 * s, 195 * s), (473 * s, 300 * s)], PINK_SOFT)

    # Head.
    c.circle(384 * s, 382 * s, 185 * s, GINGER)

    # Forehead stripes.
    for x0, x1 in [(344, 348), (382, 384), (420, 424)]:
        c.thick_line(x0 * s, 226 * s, x1 * s, 268 * s, 13 * s, GINGER_DARK)
    # Cheek stripes.
    c.thick_line(216 * s, 400 * s, 246 * s, 408 * s, 10 * s, GINGER_DARK)
    c.thick_line(522 * s, 408 * s, 552 * s, 400 * s, 10 * s, GINGER_DARK)

    # Muzzle.
    c.ellipse(342 * s, 452 * s, 56 * s, 38 * s, CREAM_FUR)
    c.ellipse(426 * s, 452 * s, 56 * s, 38 * s, CREAM_FUR)

    # Big round eyes: white, green iris, pupil, highlights.
    for ex in (315, 453):
        c.circle(ex * s, 376 * s, 43 * s, WHITE)
        c.circle(ex * s, 378 * s, 31 * s, EYE_RIM)
        c.circle(ex * s, 378 * s, 28 * s, EYE_GREEN)
        c.circle(ex * s, 378 * s, 14 * s, BLACK)
        c.circle((ex - 10) * s, (378 - 12) * s, 9 * s, WHITE)
        c.circle((ex + 9) * s, (378 + 9) * s, 4 * s, WHITE)

    # Nose, mouth, whiskers, blush.
    c.poly([(384 * s, 452 * s), (358 * s, 428 * s), (410 * s, 428 * s)], PINK)
    c.thick_line(384 * s, 448 * s, 384 * s, 470 * s, 4 * s, GINGER_DARK)
    c.bezier((384 * s, 470 * s), (366 * s, 492 * s), (348 * s, 488 * s),
             4 * s, GINGER_DARK)
    c.bezier((384 * s, 470 * s), (402 * s, 492 * s), (420 * s, 488 * s),
             4 * s, GINGER_DARK)
    for y0, y1 in [(438, 420), (452, 446), (466, 472)]:
        c.thick_line(300 * s, y0 * s, 182 * s, y1 * s, 3 * s, WHISKER, 0.85)
        c.thick_line(468 * s, y0 * s, 586 * s, y1 * s, 3 * s, WHISKER, 0.85)
    c.circle(272 * s, 472 * s, 22 * s, PINK, 0.35)
    c.circle(496 * s, 472 * s, 22 * s, PINK, 0.35)

    # Downsample 2x2 -> 768x768.
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            for ch in range(3):
                total = 0
                for dy in range(SS):
                    for dx in range(SS):
                        i = ((y * SS + dy) * W * SS + (x * SS + dx)) * 3 + ch
                        total += c.buf[i]
                out[(y * W + x) * 3 + ch] = total // (SS * SS)
    return bytes(out)


def write_png(rgb, path):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return png


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    rgb = draw()
    png = write_png(rgb, path)
    print(f"wrote {path}: {W}x{H} PNG, {len(png)} bytes, "
          f"sha256={hashlib.sha256(png).hexdigest()}")


if __name__ == "__main__":
    main()
