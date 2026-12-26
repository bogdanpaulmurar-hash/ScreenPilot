"""Clipboard image encodings (pure Python + Pillow, testable on any OS)."""

from __future__ import annotations

import struct

from screenpilot.capture.image import CapturedImage


def dib_from_image(image: CapturedImage) -> bytes:
    """BITMAPINFOHEADER + 24-bit bottom-up pixel rows (padded to 4 bytes)."""
    row_bytes = image.width * 3
    padding = (4 - row_bytes % 4) % 4
    header = struct.pack("<IiiHHIIiiII", 40, image.width, image.height, 1, 24, 0, 0, 2835, 2835, 0, 0)
    pixels = image.to_pil().tobytes("raw", "BGR", row_bytes + padding, -1)  # -1 = bottom-up
    return header + pixels


def png_from_image(image: CapturedImage) -> bytes:
    """PNG bytes for the registered "PNG" clipboard format.

    Office, Teams, Outlook and browsers prefer it over ``CF_DIB``: a pasted
    PNG stays lossless, while a pasted bitmap is often recompressed as JPEG.
    The bytes are shared with the saved file, so copying and saving encode once.
    """
    return image.png_bytes()
