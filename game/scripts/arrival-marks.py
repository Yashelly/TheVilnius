"""Marked still sheets for the arrival look (docs/evidence/massing-draw/REPORT.md, "Arrival look").

    python game/scripts/arrival-marks.py SPEC.json --out OUT.jpg

SPEC.json: {"title": "...", "cols": 3, "width": 320, "crop": [x0, y0, x1, y1] (shares, optional),
  "cells": [{"image": "path.jpg", "label": "...", "sub": "optional line under the picture", "marks": [{"n": 1, "x": 0.5, "y": 0.2}]}]}
Paths are relative to the spec; x, y are shares of the (cropped) picture. The legend is in the report.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument('spec')
p.add_argument('--out', required=True)
a = p.parse_args()
spec = json.loads(Path(a.spec).read_text())
base = Path(a.spec).parent
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 22)
small = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 15)
cols, width = spec.get('cols', 3), spec.get('width', 320)
images = []
for cell in spec['cells']:
    im = Image.open(base / cell['image']).convert('RGB')
    if spec.get('crop'):
        x0, y0, x1, y1 = spec['crop']
        im = im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))
    images.append(im.resize((width, round(im.height * width / im.width))))
h = images[0].height
rows = (len(images) + cols - 1) // cols
sub = 18 if any(c.get('sub') for c in spec['cells']) else 0  # optional second line under each picture ("sub")
sheet = Image.new('RGB', (cols * (width + 10) + 10, 34 + rows * (h + 30 + sub)), 'white')
draw = ImageDraw.Draw(sheet)
draw.text((10, 9), spec['title'], font=small, fill='black')
for i, (cell, im) in enumerate(zip(spec['cells'], images)):
    x, y = 10 + (i % cols) * (width + 10), 34 + (i // cols) * (h + 30 + sub)
    draw.text((x, y), cell['label'], font=small, fill='black')
    sheet.paste(im, (x, y + 22))
    if cell.get('sub'):
        tiny = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 12)
        draw.text((x, y + 24 + im.height), cell['sub'], font=tiny, fill=(170, 30, 30))
    for m in cell.get('marks', []):
        cx, cy, r = x + m['x'] * width, y + 22 + m['y'] * h, 15
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(230, 40, 40), outline='white', width=2)
        t = str(m['n'])
        draw.text((cx - draw.textlength(t, font=font) / 2, cy - 13), t, font=font, fill='white')
sheet.save(a.out, quality=88)
print(a.out)
