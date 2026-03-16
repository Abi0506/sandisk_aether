"""K-map visualization helpers (SVG + PNG) for policy logic artifacts."""
from __future__ import annotations

import os
import struct
import zlib
from typing import Iterable


def _gray_order(bits: int) -> list[int]:
    if bits <= 0:
        return [0]
    if bits == 1:
        return [0, 1]
    if bits == 2:
        return [0, 1, 3, 2]
    # Fallback for larger maps, still deterministic.
    size = 1 << bits
    return [i ^ (i >> 1) for i in range(size)]


def _rows_cols(n_vars: int) -> tuple[list[int], list[int], int, int]:
    row_bits = n_vars // 2
    col_bits = n_vars - row_bits
    return _gray_order(row_bits), _gray_order(col_bits), row_bits, col_bits


def _truth_grid(minterms: set[int], n_vars: int) -> tuple[list[list[int]], list[int], list[int]]:
    rows, cols, row_bits, col_bits = _rows_cols(n_vars)
    grid = []
    for r in rows:
        row = []
        for c in cols:
            idx = (r << col_bits) | c
            row.append(1 if idx in minterms else 0)
        grid.append(row)
    return grid, rows, cols


def generate_kmap_svg(minterms: Iterable[int], n_vars: int, out_path: str, title: str = 'K-map') -> str:
    mset = set(int(m) for m in minterms)
    grid, rows, cols = _truth_grid(mset, n_vars)
    cell = 36
    margin = 40
    w = margin + len(cols) * cell + 20
    h = margin + len(rows) * cell + 40

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        f'<text x="{margin}" y="24" fill="#e5e7eb" font-size="14" font-family="monospace">{title}</text>',
    ]
    for ri, row in enumerate(grid):
        for ci, val in enumerate(row):
            x = margin + ci * cell
            y = margin + ri * cell
            fill = '#16a34a' if val else '#1f2937'
            lines.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{fill}" stroke="#334155"/>')
            lines.append(f'<text x="{x + cell/2}" y="{y + cell/2 + 5}" text-anchor="middle" fill="#f8fafc" font-size="14" font-family="monospace">{val}</text>')
    lines.append('</svg>')

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return out_path


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)


def _write_png_rgb(out_path: str, width: int, height: int, pixels: list[tuple[int, int, int]]):
    # pixels row-major RGB tuples
    raw = bytearray()
    i = 0
    for _y in range(height):
        raw.append(0)  # filter byte
        for _x in range(width):
            r, g, b = pixels[i]
            raw.extend((r, g, b))
            i += 1
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    png = b'\x89PNG\r\n\x1a\n' + _png_chunk(b'IHDR', ihdr) + _png_chunk(b'IDAT', idat) + _png_chunk(b'IEND', b'')
    with open(out_path, 'wb') as f:
        f.write(png)


def generate_kmap_png(minterms: Iterable[int], n_vars: int, out_path: str, title: str = 'K-map') -> str:
    # Minimal bitmap rendering for environments without matplotlib/Pillow.
    mset = set(int(m) for m in minterms)
    grid, rows, cols = _truth_grid(mset, n_vars)
    cell = 14
    width = len(cols) * cell
    height = len(rows) * cell
    pixels: list[tuple[int, int, int]] = []
    for ri in range(len(rows)):
        for _py in range(cell):
            for ci in range(len(cols)):
                val = grid[ri][ci]
                color = (22, 163, 74) if val else (31, 41, 55)
                for _px in range(cell):
                    pixels.append(color)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    _write_png_rgb(out_path, width, height, pixels)
    return out_path
