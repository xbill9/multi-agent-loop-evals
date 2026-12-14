#!/usr/bin/env python3
"""Cover for the evals article: ten cases by twenty runs, one row with misses.

Textless, in the publishing kit's palette. Each cell is one run of one case;
blue passed, orange missed. A lens sits over the row that is not all blue.
Writes devto (1376x578) and builder (1200x675) covers, named by a hash of the bytes.

usage: python3 article/make_cover.py
"""

import hashlib
import io
from pathlib import Path

from PIL import Image
from PIL import ImageDraw

SURFACE = (26, 26, 25)
PAPER = (236, 233, 226)
RULE = (58, 58, 55)
MUTED = (128, 127, 120)
BLUE = (57, 135, 229)
ORANGE = (217, 89, 38)
S = 2  # draw at 2x, then downsample
HERE = Path(__file__).resolve().parent
ROWS, COLS = 10, 20
MISS_ROW, MISSES = 5, (3, 9, 12)


def draw(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w * S, h * S), SURFACE)
    d = ImageDraw.Draw(img)
    cell = int(min(w * 0.62 / COLS, h * 0.70 / ROWS)) * S
    gap = cell // 4
    side = cell - gap
    gw, gh = COLS * cell - gap, ROWS * cell - gap
    x0 = (w * S - gw) // 2 - int(w * 0.06) * S
    y0 = (h * S - gh) // 2
    for r in range(ROWS):
        for c in range(COLS):
            x, y = x0 + c * cell, y0 + r * cell
            colour = ORANGE if r == MISS_ROW and c in MISSES else (BLUE if r != MISS_ROW else PAPER)
            d.rounded_rectangle((x, y, x + side, y + side), radius=side // 5, fill=colour)
    # lens over the row with misses, handle down and to the right
    cy = y0 + MISS_ROW * cell + side // 2
    cx = x0 + gw + int(cell * 2.6)
    rad = int(cell * 1.9)
    d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=PAPER, width=int(cell * 0.28))
    big = side // 2 + side // 3
    for i in range(2):
        mx = cx - rad // 2 + i * int(rad * 0.75)
        d.rounded_rectangle((mx - side // 2, cy - side // 2, mx + big, cy + big),
                            radius=side // 4, fill=ORANGE if i == 0 else PAPER)
    hx, hy = cx + int(rad * 0.72), cy + int(rad * 0.72)
    d.line((hx, hy, hx + int(rad * 0.9), hy + int(rad * 0.9)), fill=PAPER, width=int(cell * 0.45))
    # baseline rule
    d.line((x0, y0 + gh + cell, x0 + gw, y0 + gh + cell), fill=RULE, width=max(2, cell // 8))
    return img.resize((w, h), Image.LANCZOS)


def save(img: Image.Image, stem: str) -> Path:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92, optimize=True)
    data = buf.getvalue()
    out = HERE / f"{stem}.{hashlib.sha256(data).hexdigest()[:8]}.jpg"
    out.write_bytes(data)
    print(f"wrote {out.name}  {img.width}x{img.height}  {len(data) // 1024} KB")
    return out


if __name__ == "__main__":
    save(draw(1376, 578), "devto-cover")
    save(draw(1200, 675), "builder-cover")
