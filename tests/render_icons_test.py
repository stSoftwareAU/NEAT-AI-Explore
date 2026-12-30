"""Tests for the raster helpers and the icons of `scripts/render_icons.py`."""

import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "render_icons.py"
sys.path.insert(0, str(SCRIPT.parent))

from render_icons import box_blur, encode_png, resize_bicubic  # noqa: E402

CHECKSUMS = json.loads(
    (REPO_ROOT / "tests" / "fixtures" / "icon_rgba_sha256.json").read_text("utf-8")
)


def solid(w, h, value):
    return [value] * (w * h * 4)


def red(data):
    return list(data[::4])


def decode_png(data):
    """The size and RGBA pixels of a PNG with unfiltered scanlines.

    Refuses a chunk whose checksum is wrong, as every PNG reader must.
    """
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    chunks = {}
    at = 8
    while at < len(data):
        (length,) = struct.unpack_from(">I", data, at)
        end = at + 8 + length
        kind, body = data[at + 4 : at + 8], data[at + 8 : end]
        if struct.unpack_from(">I", data, end) != (zlib.crc32(kind + body),):
            raise ValueError(f"wrong checksum of {kind}")
        chunks[kind] = chunks.get(kind, b"") + body
        at = end + 4
    if kind != b"IEND":
        raise ValueError(f"ends with {kind}")
    w, h, *rest = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
    # 8 bits, RGBA, deflate, the one filter method, not interlaced.
    if rest != [8, 6, 0, 0, 0]:
        raise ValueError(f"another kind of PNG: {rest}")
    raw = zlib.decompress(chunks[b"IDAT"])
    row = w * 4 + 1
    if len(raw) != row * h or any(raw[::row]):
        raise ValueError("scanlines missing or filtered")
    return w, h, b"".join(raw[y * row + 1 : (y + 1) * row] for y in range(h))


class BoxBlur(unittest.TestCase):
    def test_leaves_a_flat_image_unchanged(self):
        out = box_blur(solid(8, 6, 200), 8, 6, 2)
        self.assertEqual(list(out), solid(8, 6, 200))

    def test_spreads_a_bright_pixel_evenly_over_its_window(self):
        data = solid(9, 1, 0)
        data[4 * 4] = 90  # red channel of the centre pixel
        self.assertEqual(red(box_blur(data, 9, 1, 1)), [0, 0, 0, 30, 30, 30, 0, 0, 0])

    def test_blurs_both_axes(self):
        data = solid(3, 3, 0)
        data[(1 * 3 + 1) * 4] = 90  # red channel of the centre pixel
        self.assertEqual(red(box_blur(data, 3, 3, 1)), [10] * 9)

    def test_rejects_a_negative_or_fractional_radius(self):
        for radius in (-1, 1.5):
            with self.subTest(radius=radius), self.assertRaises(ValueError):
                box_blur(solid(2, 2, 0), 2, 2, radius)


class ResizeBicubic(unittest.TestCase):
    def test_keeps_a_flat_colour_and_hits_the_target_size(self):
        out = resize_bicubic(solid(64, 64, 123), 64, 64, 16, 16)
        self.assertEqual(list(out), solid(16, 16, 123))

    def test_resamples_a_gradient_on_each_axis(self):
        data = solid(8, 4, 0)
        for y in range(4):
            for x in range(8):
                data[(y * 8 + x) * 4] = x * 32
                data[(y * 8 + x) * 4 + 1] = y * 64
        out = list(resize_bicubic(data, 8, 4, 4, 2))
        self.assertEqual(out[0::4], [16, 80, 144, 208] * 2)
        self.assertEqual(out[1::4], [33] * 4 + [159] * 4)

    def test_rejects_a_target_without_a_size(self):
        with self.assertRaises(ValueError):
            resize_bicubic(solid(4, 4, 0), 4, 4, 0, 4)


class EncodePng(unittest.TestCase):
    def test_the_file_decodes_to_the_same_pixels(self):
        pixels = bytes(
            [255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 255, 255]
            + [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
        )
        self.assertEqual(decode_png(encode_png(pixels, 3, 2)), (3, 2, pixels))

    def test_the_decoder_here_refuses_a_wrong_checksum(self):
        data = bytearray(encode_png(bytes(solid(3, 2, 7)), 3, 2))
        data[32] ^= 0xFF  # the last byte of the header's checksum
        with self.assertRaisesRegex(ValueError, "wrong checksum of b'IHDR'"):
            decode_png(bytes(data))

    def test_rejects_pixels_that_do_not_match_the_size(self):
        with self.assertRaises(ValueError):
            encode_png(bytes(4), 2, 2)


class RenderIcons(unittest.TestCase):
    def test_draws_the_pinned_pixels_and_the_same_bytes_each_run(self):
        with tempfile.TemporaryDirectory() as root:
            runs = [
                subprocess.Popen(
                    [sys.executable, str(SCRIPT), f"{root}/{name}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                for name in ("a", "b")
            ]
            for done in runs:
                words = done.communicate()[1]
                self.assertEqual(done.returncode, 0, words)
            first, second = (
                {
                    file.relative_to(f"{root}/{name}").as_posix(): file.read_bytes()
                    for file in Path(root, name).rglob("*")
                    if file.is_file()
                }
                for name in ("a", "b")
            )
        self.assertEqual(first, second)

        # The checksums are of the RGBA pixels that the TypeScript generator
        # drew before #733 replaced it. PNG bytes would also depend on zlib.
        self.assertEqual(
            sorted(first), sorted(["favicon.ico", *(f"icons/{n}" for n in CHECKSUMS)])
        )
        for name, checksum in CHECKSUMS.items():
            pixels = decode_png(first[f"icons/{name}"])[2]
            with self.subTest(icon=name):
                self.assertEqual(hashlib.sha256(pixels).hexdigest(), checksum)

        # The favicon holds the three smallest icons as they are.
        favicon = first["favicon.ico"]
        self.assertEqual(struct.unpack_from("<HHH", favicon), (0, 1, 3))
        for i, size in enumerate((16, 32, 48)):
            entry = struct.unpack_from("<BB6xII", favicon, 6 + i * 16)
            self.assertEqual(entry[:2], (size, size))
            image = favicon[entry[3] : entry[3] + entry[2]]
            self.assertEqual(image, first[f"icons/icon-{size}x{size}.png"])


if __name__ == "__main__":
    unittest.main()
