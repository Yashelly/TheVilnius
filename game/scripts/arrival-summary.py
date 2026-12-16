"""Summary of arrival recordings (docs/evidence/massing-draw/REPORT.md, "Arrival look").

    python game/scripts/arrival-summary.py DIR [DIR ...] --out summary.json

For each DIR/<profile>-<scenario>-<mode>.json from arrival-record.mjs:
  pale        the most backdrop buildings estimated in view, and the last second at which any was drawn
  cost        draw calls, triangles (M) and render CPU ms: median over the recording and over its settled part
              (t >= 7 s), and the maximum; frame interval p95 median
  arrive      most arrivals in progress at once, most overlay draws, most leaves waiting (ghosts in c), queue delay
  flash       from DIR/<...>.mp4 at 25 fps, 160 px wide, grey: the largest change of mean brightness between two
              frames (0-255) and the largest share of pixels changing by more than 40, with the HUD corner masked
"""
import argparse
import json
import statistics
import subprocess
from pathlib import Path

from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument('dirs', nargs='+')
parser.add_argument('--out', required=True)
args = parser.parse_args()


def med(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 2) if values else None


def flash(video):
    tmp = video.with_suffix('.frames')
    tmp.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(video), '-vf', 'fps=25,scale=160:-2,format=gray',
                    str(tmp / 'f%05d.png')], check=True)
    frames = sorted(tmp.glob('f*.png'))
    worst_mean, worst_share, at = 0.0, 0.0, None
    prev = None
    for i, f in enumerate(frames):
        im = Image.open(f)
        w, h = im.size
        px = list(im.getdata())
        # Mask the perf HUD (bottom right, about 45 % x 25 %).
        keep = [p for k, p in enumerate(px) if not (k % w > 0.5 * w and k // w > 0.72 * h)]
        if prev is not None and len(prev) == len(keep):
            mean = abs(sum(keep) / len(keep) - sum(prev) / len(prev))
            share = sum(1 for a, b in zip(keep, prev) if abs(a - b) > 40) / len(keep)
            if mean > worst_mean:
                worst_mean = mean
            if share > worst_share:
                worst_share, at = share, round(i / 25, 2)
        prev = keep
    for f in frames:
        f.unlink()
    tmp.rmdir()
    return {'maxMeanDelta': round(worst_mean, 2), 'maxChangedShare': round(worst_share, 4), 'at': at}


out = []
for d in args.dirs:
    for path in sorted(Path(d).glob('*-*-*.json')):
        r = json.loads(path.read_text())
        s = r['samples']
        settled = [x for x in s if x['t'] >= 7] or s
        pale = [x['paleBoxes'] for x in s]
        last_pale = max((x['t'] for x in s if x['paleBoxes'] > 0), default=None)
        arr = [x['arrive'] for x in s if x.get('arrive')]
        row = {'file': path.name, 'profile': r['profile'], 'scenario': r['scenario'], 'mode': r['mode']['label'],
               'query': r['mode']['query'], 'load': [r['loadBefore'], r['loadAfter']], 'frames': r['frames'],
               'pale': {'max': max(pale), 'lastSeconds': last_pale},
               'calls': {'median': med([x['calls'] for x in s]), 'settled': med([x['calls'] for x in settled]), 'max': max(x['calls'] for x in s)},
               'trianglesM': {'median': med([x['triangles'] / 1e6 for x in s]), 'settled': med([x['triangles'] / 1e6 for x in settled])},
               'renderMs': {'median': med([x['renderMs'] for x in s]), 'settled': med([x['renderMs'] for x in settled]), 'max': max(x['renderMs'] for x in s)},
               'frameP95': {'median': med([x['frameP95'] for x in s])},
               'massingGpuMb': {'max': max((x['massing']['gpuMb'] for x in s if x.get('massing')), default=None)}}
        if arr:
            row['arrive'] = {'inProgressMax': max(a['inProgress'] for a in arr), 'overlaysMax': max(a['overlaysVisible'] for a in arr),
                             'waitingLeavesMax': max(a['ghostLeaves'] for a in arr), 'started': arr[-1]['started'],
                             'queuedMaxS': max(a['queuedMaxS'] for a in arr), 'gainMin': min(a['gain'] for a in arr)}
        video = path.with_suffix('.mp4')
        if video.exists():
            row['flash'] = flash(video)
        out.append(row)
        print(row['file'], row['pale'], row['calls'], row['renderMs'], row.get('arrive'), row.get('flash'))
Path(args.out).write_text(json.dumps(out, indent=1))
