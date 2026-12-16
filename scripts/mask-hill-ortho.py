"""Make the hand-masked slope luminance from the cached ORT10LT export.

Usage: python3 scripts/mask-hill-ortho.py /path/to/cached-export.png
The exact source extent and licence are recorded in configs/terrain/overlays.json.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

source = Image.open(sys.argv[1]).convert('RGB')
if source.size != (1400, 800):
    raise ValueError('Expected the documented 1400 x 800 export')
region = Image.new('L', source.size)
draw = ImageDraw.Draw(region)
# Open south-western slope, including the pale reinforced-soil patches. The
# polygon stays below the courtyard, away from buildings and the tree belt.
draw.polygon([(238, 350), (365, 357), (450, 365), (590, 380), (735, 370),
              (820, 359), (875, 367), (876, 390), (834, 412), (772, 451),
              (700, 491), (665, 518), (350, 515), (274, 492), (235, 465)], fill=255)
# Northern grass between the arsenal, the funicular and the upper courtyard.
draw.polygon([(310, 168), (477, 165), (526, 135), (540, 126), (570, 202),
              (535, 220), (480, 250), (435, 274), (380, 272), (265, 253)], fill=255)
draw.polygon([(582, 105), (740, 92), (905, 78), (1006, 90), (1040, 130),
              (1035, 151), (990, 148), (940, 136), (870, 120), (790, 131),
              (720, 155), (662, 187), (620, 201)], fill=255)
# Exclude construction on the eastern face and the dark linear cast shadow.
draw.polygon([(770, 372), (876, 357), (900, 395), (855, 425), (800, 432), (758, 408)], fill=0)
draw.polygon([(690, 445), (795, 423), (798, 435), (693, 458)], fill=0)
draw.polygon([(245, 255), (338, 265), (447, 296), (442, 332), (345, 315), (246, 290)], fill=0)
mask = region.filter(ImageFilter.GaussianBlur(4))
src = source.load()
def to_linear(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def to_srgb(v):
    return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))


linear = [to_linear(i) for i in range(256)]
grey = Image.new('L', source.size)
grey_pixels, alpha_pixels = grey.load(), mask.load()
for y in range(source.height):
    for x in range(source.width):
        if alpha_pixels[x, y]:
            r, g, b = src[x, y]
            grey_pixels[x, y] = to_srgb(0.2126 * linear[r] + 0.7152 * linear[g] + 0.0722 * linear[b])
source = Image.merge('LA', (grey, mask))
target = Path(__file__).resolve().parents[1] / 'game/public/terrain/vilnius-hill-grass.png'
target.parent.mkdir(parents=True, exist_ok=True)
source.save(target, optimize=True)
print(target)
