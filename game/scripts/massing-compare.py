"""Compare two massing-ladder runs step by step (docs/evidence/massing-draw/REPORT.md, follow-up 2: flag-off proof).

    python game/scripts/massing-compare.py A_DIR B_DIR --out OUT_DIR

For every (profile, mode, position, distance) present in both massing-ladder.jsonl files it prints draw calls and
triangles of both, and for the captures present in both: the mean absolute pixel difference (0-255) and the share of
pixels that differ by more than 24 in any channel, plus a diff picture (differences amplified x4) and a side-by-side
sheet per profile. The perf HUD (bottom right) and the clock differ between runs; that corner is masked.
Writes OUT_DIR/compare.json and OUT_DIR/compare-<profile>.jpg.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

parser = argparse.ArgumentParser()
parser.add_argument('a')
parser.add_argument('b')
parser.add_argument('--out', required=True)
parser.add_argument('--labels', default='parent,branch')
args = parser.parse_args()
labels = args.labels.split(',')
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)


def rows(directory):
    found = {}
    for line in (Path(directory) / 'massing-ladder.jsonl').read_text().splitlines():
        r = json.loads(line)
        found[(r['profile'], r['mode'], r['position'], r['distance'])] = r
    return found


def masked(image):
    # The perf HUD box (bottom right) shows timings and the build that differ every run: from 66 % of the width in
    # landscape, 27 % in portrait, and the lowest 23 % of the height.
    image = image.convert('RGB')
    w, h = image.size
    ImageDraw.Draw(image).rectangle([int(w * (0.27 if h > w else 0.66)), int(h * 0.77), w, h], fill=(0, 0, 0))
    return image


A, B = rows(args.a), rows(args.b)
results, sheets = [], {}
for key in sorted(set(A) & set(B), key=lambda k: (k[0], k[2], k[3])):
    a, b = A[key], B[key]
    item = {'profile': key[0], 'mode': key[1], 'position': key[2], 'distance': key[3],
            'calls': [a['calls'], b['calls']], 'triangles': [a['triangles'], b['triangles']],
            'haze': [a['haze'], b['haze']], 'tileMB': [a['tileMB'], b['tileMB']], 'load': [a['load'][0], b['load'][0]]}
    if a.get('file') and b.get('file'):
        ia, ib = masked(Image.open(Path(args.a) / a['file'])), masked(Image.open(Path(args.b) / b['file']))
        diff = ImageChops.difference(ia, ib)
        item['meanAbsDiff'] = round(sum(ImageStat.Stat(diff).mean) / 3, 2)
        big = diff.convert('L').point(lambda v: 255 if v > 24 else 0)
        item['shareOver24'] = round(ImageStat.Stat(big).mean[0] / 255, 4)
        name = f"diff-{key[0]}-{key[2]}-{key[3]}.jpg"
        diff.point(lambda v: min(255, v * 4)).save(out / name, quality=80)
        item['diff'] = name
        sheets.setdefault(key[0], []).append((item, ia, ib, diff.point(lambda v: min(255, v * 4))))
    results.append(item)
    print(f"{key[0]} {key[2]} {key[3]}: calls {item['calls'][0]} / {item['calls'][1]}, tri {item['triangles'][0]} / {item['triangles'][1]}"
          + (f", pixels mean |d| {item['meanAbsDiff']}, >24: {item['shareOver24'] * 100:.2f} %" if 'meanAbsDiff' in item else ''))
(out / 'compare.json').write_text(json.dumps(results, indent=1))

for profile, entries in sheets.items():
    w, h = entries[0][1].size
    scale = 360 / w
    cw, ch = int(w * scale), int(h * scale)
    sheet = Image.new('RGB', (3 * cw + 40, len(entries) * (ch + 34) + 30), 'white')
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 8), f'Flag-off proof, {profile}: {labels[0]} | {labels[1]} | difference x4 (perf HUD masked)', fill='black')
    for i, (item, ia, ib, d) in enumerate(entries):
        y = 30 + i * (ch + 34)
        for j, image in enumerate((ia, ib, d)):
            sheet.paste(image.resize((cw, ch)), (10 + j * (cw + 10), y))
        draw.text((10, y + ch + 4), f"{item['position']} {item['distance']} m: calls {item['calls'][0]} / {item['calls'][1]}, "
                  f"mean |d| {item['meanAbsDiff']}, >24 {item['shareOver24'] * 100:.2f} %", fill='black')
    sheet.save(out / f'compare-{profile}.jpg', quality=80)
