"""Fast PNG encoder for screenshots (standard library only, no Qt, no Pillow).

Pillow compresses a PNG on one core and tries every row filter. A screenshot is
mostly flat colour and text, where that effort gains little. Here the picture is
cut into horizontal strips that are compressed at the same time (``zlib``
releases the GIL), then joined into one standard zlib stream, the way ``pigz``
does it. The result is an ordinary, lossless PNG that every program opens.

Each strip picks its own row filter by compressing a small sample both ways:
no filter (best for windows and text) or "Up" (best for photos and gradients).
"""

from __future__ import annotations

import os
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor

LEVEL = 6
MAX_WORKERS = 8
MIN_STRIP_ROWS = 96  # shorter strips compress worse and gain no time
SAMPLE_ROWS = 24
FILTER_NONE, FILTER_UP = 0, 2

_ADLER_BASE = 65521
_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def adler32_combine(first: int, second: int, second_length: int) -> int:
    """Adler-32 of two joined blocks, from the checksum of each (as zlib's ``adler32_combine``)."""
    a1, b1 = first & 0xFFFF, first >> 16
    a2, b2 = second & 0xFFFF, second >> 16
    a = (a1 + a2 - 1) % _ADLER_BASE
    b = (b1 + b2 + (second_length % _ADLER_BASE) * (a1 - 1)) % _ADLER_BASE
    return (b << 16) | a


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))


def _filtered(rows: bytes, stride: int, kind: int) -> bytes:
    """Prefix every row with its PNG filter byte."""
    marker = bytes((kind,))
    parts: list[bytes] = []
    for start in range(0, len(rows), stride):
        parts.append(marker)
        parts.append(rows[start : start + stride])
    return b"".join(parts)


def encode_png(size: tuple[int, int], rgb: bytes, up: bytes | None = None, *, workers: int | None = None) -> bytes:
    """PNG file bytes of packed 24-bit ``rgb`` rows.

    ``up`` is the same picture with the "Up" filter applied (each byte minus the
    byte above it, modulo 256); without it no filter is used.
    """
    width, height = size
    stride = width * 3
    if width <= 0 or height <= 0 or len(rgb) != stride * height or (up is not None and len(up) != len(rgb)):
        raise ValueError("Pixel buffer does not match the image size")
    workers = workers or min(MAX_WORKERS, os.cpu_count() or 1)
    count = max(1, min(workers, height // MIN_STRIP_ROWS))
    bounds = [height * i // count for i in range(count + 1)]

    def strip(index: int) -> tuple[bytes, int, int]:
        top, bottom = bounds[index], bounds[index + 1]
        kind, source = FILTER_NONE, rgb
        if up is not None:
            middle = (top + bottom) // 2 * stride
            sample = slice(middle, min(middle + SAMPLE_ROWS * stride, bottom * stride))
            if len(zlib.compress(up[sample], 1)) < len(zlib.compress(rgb[sample], 1)):
                kind, source = FILTER_UP, up
        data = _filtered(source[top * stride : bottom * stride], stride, kind)
        deflate = zlib.compressobj(LEVEL, zlib.DEFLATED, -zlib.MAX_WBITS)
        last = index == count - 1
        packed = deflate.compress(data) + deflate.flush(zlib.Z_FINISH if last else zlib.Z_SYNC_FLUSH)
        return packed, zlib.adler32(data), len(data)

    if count == 1:
        strips = [strip(0)]
    else:
        with ThreadPoolExecutor(count, thread_name_prefix="png") as pool:
            strips = list(pool.map(strip, range(count)))
    checksum = 1
    for _packed, adler, length in strips:
        checksum = adler32_combine(checksum, adler, length)
    stream = b"\x78\x9c" + b"".join(s[0] for s in strips) + struct.pack(">I", checksum)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return _SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", stream) + _chunk(b"IEND", b"")
