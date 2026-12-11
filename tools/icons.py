#!/usr/bin/env python3
"""Draw the site's mark (a hexagonal nut with a keyhole) as SVG, PNG and ICO.

The mark is described once, as shapes on a 64 x 64 grid, and written as
  src/static/favicon.svg       for browsers that take SVG icons
  src/static/favicon-96.png    for search results and older browsers
  src/root/apple-touch-icon.png  180 x 180, no transparency
  src/root/favicon.ico         a 32 x 32 PNG in an ICO container

Run it again only when the mark changes; the four files are kept in the repository.
Standard library only: the PNGs are rasterised here, with 5 x 5 samples per pixel.
"""
from __future__ import annotations

import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")

GRID = 64.0
DARK = (13, 17, 23)        # #0d1117
AMBER = (240, 162, 75)     # #f0a24b
RADIUS = 14.0
HEXAGON = [(32.0, 9.0), (51.92, 20.5), (51.92, 43.5), (32.0, 55.0), (12.08, 43.5), (12.08, 20.5)]
HOLE = (32.0, 27.5, 6.3)                                               # centre x, centre y, radius
SHAFT = [(29.2, 30.0), (34.8, 30.0), (37.8, 43.5), (26.2, 43.5)]


def svg() -> str:
    def points(shape):
        return " ".join("%g %g" % point for point in shape)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">\n'
        '<rect width="64" height="64" rx="%g" fill="#%02x%02x%02x"/>\n'
        '<path d="M%sZ" fill="#%02x%02x%02x"/>\n'
        '<circle cx="%g" cy="%g" r="%g" fill="#%02x%02x%02x"/>\n'
        '<path d="M%sZ" fill="#%02x%02x%02x"/>\n'
        "</svg>\n" % ((RADIUS,) + DARK + (points(HEXAGON),) + AMBER + HOLE + DARK + (points(SHAFT),) + DARK))


def in_polygon(x: float, y: float, shape) -> bool:
    inside = False
    for (x1, y1), (x2, y2) in zip(shape, shape[1:] + shape[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def in_rounded_square(x: float, y: float, radius: float) -> bool:
    if not (0 <= x <= GRID and 0 <= y <= GRID):
        return False
    cx = min(max(x, radius), GRID - radius)
    cy = min(max(y, radius), GRID - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2


def colour_at(x: float, y: float, radius: float):
    """The colour of the mark at one point of the grid, or None outside it."""
    if not in_rounded_square(x, y, radius):
        return None
    hx, hy, hr = HOLE
    if (x - hx) ** 2 + (y - hy) ** 2 <= hr ** 2 or in_polygon(x, y, SHAFT):
        return DARK
    if in_polygon(x, y, HEXAGON):
        return AMBER
    return DARK


def raster(size: int, radius: float = RADIUS, samples: int = 5) -> bytes:
    """RGBA pixels, row by row."""
    rows = []
    step = GRID / size
    for py in range(size):
        row = bytearray()
        for px in range(size):
            red = green = blue = covered = 0
            for sy in range(samples):
                for sx in range(samples):
                    colour = colour_at((px + (sx + 0.5) / samples) * step, (py + (sy + 0.5) / samples) * step, radius)
                    if colour:
                        red += colour[0]
                        green += colour[1]
                        blue += colour[2]
                        covered += 1
            if covered:
                row += bytes((round(red / covered), round(green / covered), round(blue / covered),
                              round(255 * covered / samples ** 2)))
            else:
                row += b"\x00\x00\x00\x00"
        rows.append(bytes(row))
    return b"".join(b"\x00" + row for row in rows)


def png(size: int, radius: float = RADIUS) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raster(size, radius), 9))
            + chunk(b"IEND", b""))


def ico(size: int) -> bytes:
    image = png(size)
    return (struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(image), 22) + image)


def main() -> None:
    outputs = {
        os.path.join(SRC, "static", "favicon.svg"): svg().encode("utf-8"),
        os.path.join(SRC, "static", "favicon-96.png"): png(96),
        os.path.join(SRC, "root", "apple-touch-icon.png"): png(180, radius=0.0),
        os.path.join(SRC, "root", "favicon.ico"): ico(32),
    }
    for path, data in outputs.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        print("%6d bytes  %s" % (len(data), os.path.relpath(path, os.path.dirname(SRC))))


if __name__ == "__main__":
    main()
