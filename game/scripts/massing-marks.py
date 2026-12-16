"""Stills with numbered marks (docs/evidence/massing-draw/REPORT.md, follow-up 2): pairs of ladder captures (today and
haze 2) per distance, with numbered circles at given places. The legend is in the report and the closing message.

    python game/scripts/massing-marks.py MARKS.json --out OUT.jpg

MARKS.json: {"title": "...", "rows": [{"label": "...", "left": "path.jpg", "right": "path.jpg",
  "marks": [{"n": 1, "side": "right", "x": 0.5, "y": 0.2}]}]}   (x, y as shares of the picture)
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

parser = argparse.ArgumentParser()
parser.add_argument('marks')
parser.add_argument('--out', required=True)
parser.add_argument('--width', type=int, default=0)
args = parser.parse_args()
spec = json.loads(Path(args.marks).read_text())
base = Path(args.marks).parent
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 22)
small = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 16)
first = Image.open(base / spec['rows'][0]['left'])
w = args.width or (360 if first.height > first.width else 640)
h = round(first.height * w / first.width)
sheet = Image.new('RGB', (2 * w + 30, 40 + len(spec['rows']) * (h + 30)), 'white')
draw = ImageDraw.Draw(sheet)
draw.text((10, 10), spec['title'], font=small, fill='black')
for i, row in enumerate(spec['rows']):
    y = 40 + i * (h + 30)
    for j, side in enumerate(('left', 'right')):
        x = 10 + j * (w + 10)
        sheet.paste(Image.open(base / row[side]).convert('RGB').resize((w, h)), (x, y))
        for mark in row.get('marks', []):
            if mark['side'] != side:
                continue
            cx, cy, r = x + mark['x'] * w, y + mark['y'] * h, 16
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(200, 20, 20), outline='white', width=3)
            draw.text((cx, cy), str(mark['n']), font=font, fill='white', anchor='mm')
    draw.text((10, y + h + 6), row['label'], font=small, fill='black')
sheet.save(args.out, quality=82)
print(args.out)
