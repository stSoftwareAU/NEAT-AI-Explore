#!/usr/bin/env python3
"""Draw the app icons and the favicon.

Usage (from the repository root):
  python3 scripts/render_icons.py [DOCS_DIR]

Writes to DOCS_DIR (default `docs/`):
  icons/icon-source.png         the 1024 pixel drawing
  icons/icon-<size>x<size>.png  one for each of ICON_SIZES
  favicon.ico                   one image for each of FAVICON_SIZES

The drawing is seeded, so every run writes the same bytes with the same zlib.
Pixels are flat RGBA, 4 bytes per pixel. Only the standard library is used.
"""

import math
import struct
import sys
import zlib
from functools import reduce
from itertools import accumulate
from operator import add, mul
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SOURCE_SIZE = 1024
ICON_SIZES = (16, 32, 48, 72, 96, 128, 144, 152, 192, 384, 512)
FAVICON_SIZES = (16, 32, 48)

BG_TOP = (10, 14, 26)
BG_BOTTOM = (2, 6, 14)
ACCENT = (96, 165, 250)
ACCENT2 = (45, 212, 191)
PALE = (229, 231, 235)


def round_half_up(value):
    """Python's own `round` sends halves to the nearest even number."""
    whole = math.floor(value)
    return whole + (value - whole >= 0.5)


# --- Raster helpers ---------------------------------------------------------


def map_lines(data, w, h, horizontal, length, fn):
    """Apply `fn` to each channel of every row, or of every column.

    `fn` takes one line of samples and returns `length` of them.
    """
    stride = w * 4
    out = bytearray(length * (h if horizontal else w) * 4)
    for line in range((h if horizontal else w) * 4):
        if horizontal:
            y, channel = divmod(line, 4)
            source = slice(y * stride + channel, (y + 1) * stride, 4)
            target = slice(y * length * 4 + channel, (y + 1) * length * 4, 4)
        else:
            source = target = slice(line, None, stride)
        out[target] = bytes(fn(data[source]))
    return out


def pad(line, count):
    """`line` with its first and last samples repeated `count` times."""
    return line[:1] * count + line + line[-1:] * count


def box_blur(data, w, h, radius):
    """Blur each axis with a window `2 * radius + 1` wide, clamped at the edges."""
    if not isinstance(radius, int) or radius < 0:
        raise ValueError(f"blur radius must be a non-negative integer: {radius}")
    window = 2 * radius + 1

    def blur(line):
        sums = list(accumulate(pad(line, radius), initial=0))
        # The window is odd, so adding `radius` rounds to the nearest.
        return [
            (end - start + radius) // window
            for start, end in zip(sums, sums[window:])
        ]

    across = map_lines(bytearray(data), w, h, True, w, blur)
    return map_lines(across, w, h, False, h, blur)


def cubic(x):
    """The Catmull-Rom kernel (Keys, a = -0.5)."""
    a = abs(x)
    if a < 1:
        return 1.5 * a * a * a - 2.5 * a * a + 1
    if a < 2:
        return -0.5 * a * a * a + 2.5 * a * a - 4 * a + 2
    return 0


def resampler(length, target):
    """A function that resamples `length` samples to `target`."""
    scale = length / target
    # The kernel widens when shrinking, so it low-pass filters.
    widen = max(1, scale)
    support = widen * 2
    margin = math.ceil(support) + 1
    taps = []
    for out in range(target):
        centre = (out + 0.5) * scale - 0.5
        first = math.floor(centre - support) + 1
        last = math.floor(centre + support)
        weights = [cubic((s - centre) / widen) for s in range(first, last + 1)]
        taps.append((first + margin, weights, reduce(add, weights)))

    def resample(line):
        padded = pad(line, margin)
        # `reduce` adds in order. `sum` rounds floats differently from 3.12 on.
        values = (
            reduce(add, map(mul, weights, padded[at : at + len(weights)])) / total
            for at, weights, total in taps
        )
        return [min(255, max(0, round_half_up(value))) for value in values]

    return resample


def resize_bicubic(data, w, h, to_w, to_h):
    """Resize with a bicubic filter."""
    if to_w < 1 or to_h < 1:
        raise ValueError(f"invalid resize target: {to_w}x{to_h}")
    across = map_lines(bytearray(data), w, h, True, to_w, resampler(w, to_w))
    return map_lines(across, to_w, h, False, to_h, resampler(h, to_h))


def encode_png(data, w, h):
    """Encode as an 8-bit RGBA PNG."""
    if len(data) != w * h * 4:
        raise ValueError(
            f"pixel buffer is {len(data)} bytes, expected {w * h * 4} for {w}x{h}"
        )

    def chunk(kind, body):
        crc = zlib.crc32(kind + body)
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    row = w * 4
    # Each row starts with its filter type: 0, unfiltered.
    rows = b"".join(b"\0" + bytes(data[y * row : (y + 1) * row]) for y in range(h))
    return (
        b"\x89PNG\r\n\x1a\n"
        # Bit depth 8, colour type 6 (RGBA), then the only methods there are.
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def encode_ico(pngs):
    """Pack `{size: PNG}` into one icon file."""
    offset = 6 + 16 * len(pngs)
    entries = b""
    for size, png in pngs.items():
        # No palette, 1 colour plane, 32 bits per pixel.
        entries += struct.pack(
            "<BBBBHHII", size, size, 0, 0, 1, 32, len(png), offset
        )
        offset += len(png)
    return struct.pack("<HHH", 0, 1, len(pngs)) + entries + b"".join(pngs.values())


# --- Drawing ----------------------------------------------------------------


class SeededRng:
    """Mulberry32."""

    def __init__(self, seed):
        self.state = seed

    def next(self):
        """The next number in [0, 1)."""
        mask = 0xFFFFFFFF
        self.state = t = (self.state + 0x6D2B79F5) & mask
        t = (t ^ (t >> 15)) * (t | 1) & mask
        t ^= (t + (t ^ (t >> 7)) * (t | 61)) & mask
        return (t ^ (t >> 14)) / 4294967296

    def range(self, low, high):
        """An integer in [low, high)."""
        return math.floor(self.next() * (high - low)) + low


class Canvas:
    """A square drawing. A colour is (red, green, blue, alpha)."""

    def __init__(self, size):
        self.size = size
        self.data = bytearray(size * size * 4)

    def h_line(self, x0, x1, y, colour):
        """Draw from x0 to x1, both included, over what is there."""
        if not 0 <= y < self.size:
            return
        left, right = max(0, min(x0, x1)), min(self.size - 1, max(x0, x1))
        if left > right:
            return
        data = self.data
        start, end = ((y * self.size + x) * 4 for x in (left, right + 1))
        if colour[3] == 255:
            data[start:end] = bytes(colour) * (right - left + 1)
            return
        alpha = colour[3] / 255
        for i in range(start, end, 4):
            below = data[i + 3] / 255
            out = alpha + below * (1 - alpha)
            for channel in range(3):
                mixed = (
                    colour[channel] * alpha
                    + data[i + channel] * below * (1 - alpha)
                )
                data[i + channel] = round_half_up(mixed / out)
            data[i + 3] = round_half_up(out * 255)

    def ellipse(self, cx, cy, radius, colour):
        """Fill a circle."""
        for y in range(math.floor(cy - radius), math.ceil(cy + radius) + 1):
            dy = (y - cy) / radius
            inside = 1 - dy * dy
            if inside > 0:
                dx = radius * math.sqrt(inside)
                self.h_line(
                    round_half_up(cx - dx), round_half_up(cx + dx), y, colour
                )

    def ring(self, cx, cy, radius, width, colour):
        """Draw the outline of a circle."""
        outer, inner = radius + width / 2, radius - width / 2
        for y in range(math.floor(cy - outer), math.ceil(cy + outer) + 1):
            outside = 1 - ((y - cy) / outer) ** 2
            if outside <= 0:
                continue
            far = outer * math.sqrt(outside)
            hole = 1 - ((y - cy) / inner) ** 2
            left, right = round_half_up(cx - far), round_half_up(cx + far)
            if hole <= 0:
                self.h_line(left, right, y, colour)
            else:
                near = inner * math.sqrt(hole)
                self.h_line(left, round_half_up(cx - near), y, colour)
                self.h_line(round_half_up(cx + near), right, y, colour)

    def line(self, x0, y0, x1, y1, width, colour):
        """Draw a line by stamping a circle at every pixel along it."""
        dx, dy = x1 - x0, y1 - y0
        steps = max(1, math.ceil(math.sqrt(dx * dx + dy * dy)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + dx * t, y0 + dy * t, width / 2, colour)

    def polygon(self, points, colour):
        """Fill a convex polygon."""
        heights = [y for _, y in points]
        for y in range(min(heights), max(heights) + 1):
            crossings = sorted(
                x1 + (y - y1) / (y2 - y1) * (x2 - x1)
                for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1])
                if y1 <= y < y2 or y2 <= y < y1
            )
            for left, right in zip(crossings[::2], crossings[1::2]):
                self.h_line(round_half_up(left), round_half_up(right), y, colour)


def draw_icon():
    """The source drawing: a submersible's lamp shining into a deep-sea network."""
    size = SOURCE_SIZE
    canvas = Canvas(size)
    rng = SeededRng(1337)

    def scaled(fraction):
        return round_half_up(size * fraction)

    def mix(colour, other, share):
        """`share` of `colour`, and the rest of `other`."""
        return tuple(
            round_half_up(a * share + b * (1 - share)) for a, b in zip(colour, other)
        )

    # Deep-sea gradient.
    for y in range(size):
        canvas.h_line(0, size - 1, y, (*mix(BG_BOTTOM, BG_TOP, y / (size - 1)), 255))

    # Plankton.
    speck_colours = (ACCENT, ACCENT2, PALE)
    for _ in range(600):
        x, y, alpha = rng.range(0, size), rng.range(0, size), rng.range(10, 45)
        canvas.h_line(x, x, y, (*speck_colours[rng.range(0, 3)], alpha))

    # The lamp's beam: a wide cone and a brighter one inside it.
    lamp_x, lamp_y = scaled(0.28), scaled(0.72)
    tip_x, tip_y = scaled(0.74), scaled(0.36)

    def beam(near, far):
        return [
            (lamp_x, lamp_y - near),
            (lamp_x, lamp_y + near),
            (tip_x, tip_y + far),
            (tip_x, tip_y - far),
        ]

    near, far = scaled(0.08), scaled(0.42)
    wide = beam(near // 2, far // 2)
    canvas.polygon(wide, (*ACCENT2, 46))
    inner = beam(math.floor(near * 0.35), math.floor(far * 0.30))
    canvas.polygon(inner, (*ACCENT, 62))

    # How much of the blurred beam reaches each pixel.
    mask = Canvas(size)
    mask.polygon(wide, (255, 255, 255, 255))
    beam_light = box_blur(mask.data, size, size, scaled(0.018))[3::4]

    # The network, brighter within the beam.
    nodes = [
        (scaled(0.26 + 0.66 * rng.next()), scaled(0.18 + 0.68 * rng.next()))
        for _ in range(34)
    ]

    def brightness(node):
        x, y = node
        in_beam = beam_light[y * size + x] / 255
        return (0.22 + 0.65 * in_beam) * (1 - 0.35 * (y / (size - 1)))

    # Each node links to its two nearest neighbours.
    for node in nodes:
        x, y = node
        others = [other for other in nodes if other is not node]
        others.sort(key=lambda other: (other[0] - x) ** 2 + (other[1] - y) ** 2)
        for other in others[:2]:
            light = (brightness(node) + brightness(other)) / 2
            colour = mix((ACCENT[0], ACCENT2[1], ACCENT[2]), PALE, light)
            alpha = round_half_up(20 + 140 * light)
            canvas.line(*node, *other, scaled(0.006), (*colour, alpha))

    for node in nodes:
        light = brightness(node)
        colour = mix((*ACCENT2[:2], ACCENT[2]), (90, 120, 150), light)
        alpha = round_half_up(110 + 145 * light)
        canvas.ellipse(*node, scaled(0.012 + 0.010 * light), (*colour, alpha))

    # The submersible: hull, lamp glow and sonar rings.
    hull, outline = scaled(0.055), scaled(0.004)
    canvas.ellipse(lamp_x, lamp_y, hull, (17, 24, 39, 240))
    canvas.ring(lamp_x, lamp_y, hull, outline, (255, 255, 255, 18))
    canvas.ellipse(lamp_x, lamp_y, scaled(0.030), (*ACCENT2, 210))
    for k in range(1, 4):
        radius = round_half_up(hull * (1.25 + 0.55 * k))
        canvas.ring(lamp_x, lamp_y, radius, outline, (*ACCENT, 70 - 14 * k))

    return canvas.data


def render_icons(docs):
    """Write every icon under `docs`."""
    icons = Path(docs, "icons")
    icons.mkdir(parents=True, exist_ok=True)
    source = draw_icon()
    (icons / "icon-source.png").write_bytes(
        encode_png(source, SOURCE_SIZE, SOURCE_SIZE)
    )
    pngs = {}
    for size in ICON_SIZES:
        pixels = resize_bicubic(source, SOURCE_SIZE, SOURCE_SIZE, size, size)
        pngs[size] = encode_png(pixels, size, size)
        (icons / f"icon-{size}x{size}.png").write_bytes(pngs[size])
    favicon = encode_ico({size: pngs[size] for size in FAVICON_SIZES})
    Path(docs, "favicon.ico").write_bytes(favicon)


def main():
    args = sys.argv[1:]
    if len(args) > 1:
        print("Usage: python3 scripts/render_icons.py [DOCS_DIR]", file=sys.stderr)
        return 2
    render_icons(args[0] if args else REPO_ROOT / "docs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
