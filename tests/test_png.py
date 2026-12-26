"""Fast PNG encoder: standard, lossless files; one encoding shared by clipboard and file."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from PIL import Image

from screenpilot.capture import png
from screenpilot.capture.image import CapturedImage
from screenpilot.platform.dib import dib_from_image, png_from_image
from screenpilot.workflow.pipeline import clipboard_first


def noise(width: int, height: int) -> CapturedImage:
    return CapturedImage(width, height, os.urandom(width * height * 4))


def gradient(width: int, height: int) -> CapturedImage:
    image = Image.linear_gradient("L").resize((width, height))
    return CapturedImage.from_pil(Image.merge("RGB", (image, image.transpose(Image.Transpose.FLIP_TOP_BOTTOM), image)))


def screen(width: int, height: int) -> CapturedImage:
    image = Image.new("RGB", (width, height), "#f3f3f3")
    image.paste("#0067c0", (0, height // 2, width, height // 2 + 3))
    return CapturedImage.from_pil(image)


class PngTests(unittest.TestCase):
    def decoded(self, data: bytes) -> bytes:
        with Image.open(io.BytesIO(data)) as check:
            check.verify()  # chunk checksums
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual((image.format, image.mode), ("PNG", "RGB"))
            return image.tobytes()

    def test_round_trip_is_lossless(self):
        for make in (noise, gradient, screen):
            for size in ((1, 1), (3, 95), (7, 193), (641, 480), (333, 1000)):
                with self.subTest(make=make.__name__, size=size):
                    image = make(*size)
                    self.assertEqual(self.decoded(image.png_bytes()), image.to_pil().tobytes())

    def test_every_worker_count_gives_a_valid_stream(self):
        image = gradient(50, 900).to_pil()
        for workers in (1, 2, 3, 8, 64):
            with self.subTest(workers=workers):
                self.assertEqual(self.decoded(png.encode_png(image.size, image.tobytes(), workers=workers)), image.tobytes())

    def test_checksum_of_joined_blocks(self):
        a, b = os.urandom(70_001), b"\xff" * 131_072
        self.assertEqual(png.adler32_combine(zlib.adler32(a), zlib.adler32(b), len(b)), zlib.adler32(a + b))
        self.assertEqual(png.adler32_combine(1, zlib.adler32(a), len(a)), zlib.adler32(a))

    def test_wrong_buffer_is_refused(self):
        with self.assertRaises(ValueError):
            png.encode_png((10, 10), b"123")

    def test_clipboard_and_file_encode_once(self):
        image = screen(300, 300)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(png, "encode_png", wraps=png.encode_png) as encode:
            clip = png_from_image(image)
            path = image.save(Path(tmp) / "sub" / "a.png")
            self.assertEqual(path.read_bytes(), clip)
            self.assertEqual(encode.call_count, 1)

    def test_dib_is_bottom_up_bgr_with_padded_rows(self):
        image = noise(5, 3)  # 15 bytes per row -> 16
        dib = dib_from_image(image)
        self.assertEqual(len(dib), 40 + 16 * 3)
        for y in range(3):
            row = dib[40 + (2 - y) * 16 :][:15]
            for x in range(5):
                self.assertEqual(row[x * 3 : x * 3 + 3], image.bgra[(y * 5 + x) * 4 :][:3])


class ClipboardFirstTests(unittest.TestCase):
    def ids(self, *steps: str) -> list[str]:
        return [s["id"] for s in clipboard_first([{"id": s} for s in steps])]

    def test_copy_moves_before_the_save_right_in_front_of_it(self):
        self.assertEqual(self.ids("save", "copy_image"), ["copy_image", "save"])
        self.assertEqual(self.ids("save", "copy_image", "open_folder"), ["copy_image", "save", "open_folder"])

    def test_other_orders_are_kept(self):
        for steps in (("save", "copy_path", "copy_image"), ("save_as", "copy_image"), ("save", "copy_path"), ("copy_image",)):
            self.assertEqual(self.ids(*steps), list(steps))


if __name__ == "__main__":
    unittest.main()
