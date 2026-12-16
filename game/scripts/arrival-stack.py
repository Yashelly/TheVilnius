"""Labelled side-by-side videos of arrival recordings (docs/evidence/massing-draw/REPORT.md, "Arrival look").

    python game/scripts/arrival-stack.py --dir DIR --name low-cold --modes today,off,a,b,c --cols 5 --out OUT.mp4
        [--labels "today,arrive off,a quiet,b materialise,c ghost"] [--width 1920] [--crf 30]

Takes DIR/<name>-<mode>.mp4 for each mode, labels each tile (a PNG drawn with PIL: the system ffmpeg has no
drawtext), arranges them in rows of --cols (xstack) and scales the result to at most --width.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument('--dir', required=True)
p.add_argument('--name', required=True)
p.add_argument('--modes', required=True)
p.add_argument('--labels')
p.add_argument('--cols', type=int, default=2)
p.add_argument('--out', required=True)
p.add_argument('--width', type=int, default=1920)
p.add_argument('--crf', type=int, default=30)
a = p.parse_args()
modes = a.modes.split(',')
labels = a.labels.split(',') if a.labels else modes
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 34)
tmp = Path(tempfile.mkdtemp())
inputs, filters, tiles = [], [], []
for i, (mode, label) in enumerate(zip(modes, labels)):
    png = tmp / f'label-{i}.png'
    w = int(font.getlength(label)) + 28
    im = Image.new('RGBA', (w, 52), (0, 0, 0, 160))
    ImageDraw.Draw(im).text((14, 7), label, font=font, fill='white')
    im.save(png)
    inputs += ['-i', str(Path(a.dir) / f'{a.name}-{mode}.mp4'), '-i', str(png)]
    filters.append(f'[{2 * i}:v][{2 * i + 1}:v]overlay=14:14,setpts=PTS-STARTPTS[v{i}]')
    tiles.append(f'[v{i}]')
n = len(modes)
cols = min(a.cols, n)
layout = '|'.join(f"{'+'.join(['w0'] * (k % cols)) or '0'}_{'+'.join(['h0'] * (k // cols)) or '0'}" for k in range(n))
filters.append(f"{''.join(tiles)}xstack=inputs={n}:layout={layout}:fill=black,scale='min({a.width},iw)':-2[out]")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *inputs, '-filter_complex', ';'.join(filters), '-map', '[out]',
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', str(a.crf), '-preset', 'slow', '-shortest', a.out], check=True)
print(a.out)
