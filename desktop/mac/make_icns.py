"""Draw the pAIper icon (paper + magnifier) as a macOS .iconset folder + a PNG.

Usage: python make_icns.py <out_dir>   ->  <out_dir>/pAIper.iconset/, <out_dir>/pAIper.png
Then:  iconutil -c icns <out_dir>/pAIper.iconset
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw


def draw(S: int) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = round(S * 0.09)  # macOS icon grid leaves a margin around the tile
    d.rounded_rectangle((pad, pad, S - 1 - pad, S - 1 - pad), radius=round(S * 0.2), fill="#0a0e1a")
    inner = S - 2 * pad
    k = inner / 24
    o = pad
    w = max(1, int(2.2 * k))
    cyan = "#22d3ee"
    P = lambda x, y: (o + x * k, o + y * k)  # noqa: E731
    d.line([P(7, 4), P(13, 4), P(17, 8), P(17, 20), P(7, 20), P(7, 4)], fill=cyan, width=w, joint="curve")
    r = 2.6 * k
    cx, cy = P(12, 13)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=cyan, width=w)
    d.line([P(13.9, 14.9), P(16, 17)], fill=cyan, width=w)
    return img


out = Path(sys.argv[1])
iconset = out / "pAIper.iconset"
iconset.mkdir(parents=True, exist_ok=True)
big = draw(1024)
for size in (16, 32, 128, 256, 512):
    big.resize((size, size), Image.LANCZOS).save(iconset / f"icon_{size}x{size}.png")
    big.resize((size * 2, size * 2), Image.LANCZOS).save(iconset / f"icon_{size}x{size}@2x.png")
big.resize((256, 256), Image.LANCZOS).save(out / "pAIper.png")
