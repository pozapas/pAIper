"""Draw the pAIper icon (paper + magnifier) and save it as a multi-size .ico."""

import sys
from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((0, 0, S - 1, S - 1), radius=64, fill="#0a0e1a")
k = S / 24  # the web favicon uses a 24-unit viewBox
w = int(2.2 * k)
cyan = "#22d3ee"
d.line([(7 * k, 4 * k), (13 * k, 4 * k), (17 * k, 8 * k), (17 * k, 20 * k), (7 * k, 20 * k), (7 * k, 4 * k)],
       fill=cyan, width=w, joint="curve")
r = 2.6 * k
d.ellipse((12 * k - r, 13 * k - r, 12 * k + r, 13 * k + r), outline=cyan, width=w)
d.line([(13.9 * k, 14.9 * k), (16 * k, 17 * k)], fill=cyan, width=w)
img.save(sys.argv[1], sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
