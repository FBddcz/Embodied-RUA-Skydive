import struct
import zlib

import numpy as np


def encode_png(array):
    """Encode RGB8, gray8 or gray16 PNG without another image dependency."""
    array = np.asarray(array)
    if array.dtype == np.uint8 and array.ndim == 3 and array.shape[2] == 3:
        bit_depth, colour_type = 8, 2
    elif array.dtype == np.uint8 and array.ndim == 2:
        bit_depth, colour_type = 8, 0
    elif array.dtype == np.uint16 and array.ndim == 2:
        bit_depth, colour_type = 16, 0
        array = array.astype(">u2")
    else:
        raise ValueError("PNG requires RGB8, gray8 or gray16 pixels")
    height, width = array.shape[:2]

    def chunk(name, value):
        return struct.pack(">I", len(value)) + name + value + struct.pack(">I", zlib.crc32(name + value) & 0xffffffff)

    raw = b"".join(b"\0" + row.tobytes() for row in array)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, bit_depth, colour_type, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 3)) + chunk(b"IEND", b""))
