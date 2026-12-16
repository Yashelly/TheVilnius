"""Summary of intro recordings (docs/evidence/massing-draw/REPORT.md, "Opening sequence").

    python game/scripts/intro-summary.py DIR [DIR ...] --out summary.json

Per DIR/<profile>-<label>.json from intro-record.mjs: the performance marks (first frame, intro first frame,
package, playable), the intro's own marks, the time the sequence ended, the first requests, and over the samples
taken while the sequence ran (phase not 'done'): draw calls, triangles, render CPU, frame interval p95, massing GPU MB.
"""
import argparse
import json
import statistics
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('dirs', nargs='+')
p.add_argument('--out', required=True)
a = p.parse_args()


def stat(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    values.sort()
    return {'median': round(statistics.median(values), 2), 'p95': round(values[min(len(values) - 1, int(0.95 * len(values)))], 2), 'max': round(max(values), 2)}


rows = []
for d in a.dirs:
    for path in sorted(Path(d).glob('*.json')):
        r = json.loads(path.read_text())
        if 'samples' not in r:
            continue
        running = [s for s in r['samples'] if s.get('intro') and s['intro']['phase'] != 'done']
        # Today has no intro: compare over the same seconds (from 1 s to the intro's typical end, 8 s).
        window = running or [s for s in r['samples'] if 1 <= s['t'] <= 8]
        last = next((s['intro'] for s in reversed(r['samples']) if s.get('intro')), None)
        rows.append({'file': f"{Path(d).name}/{path.name}", 'profile': r['profile'], 'mode': r['mode']['label'], 'throttle': r.get('throttleMbit'),
                     'load': [r['loadBefore'], r['loadAfter']], 'marks': r['marks'], 'intro': last, 'skipped': r.get('skipped'),
                     'requests': r['requests'][:12],
                     'notice': any(s.get('notice') for s in r['samples']),
                     'endMinusPlayableS': round(((last or {}).get('marks', {}).get('end', 0) - r['marks'].get('playable', 0)) / 1000, 2) if (last or {}).get('marks', {}).get('end') and r['marks'].get('playable') else None,
                     'during': {'samples': len(window), 'calls': stat([s['calls'] for s in window]), 'tileMB': stat([s.get('tileMB') for s in window]),
                                'trianglesM': stat([s['triangles'] / 1e6 for s in window]), 'renderMs': stat([s['renderMs'] for s in window]),
                                'frameP95': stat([s['frameP95'] for s in window]), 'massingGpuMb': stat([s['massingGpuMb'] for s in window])}})
        m, i = r['marks'], last or {}
        print(rows[-1]['file'], 'first', m.get('first-frame'), 'intro', m.get('intro-first-frame'), 'pkg', m.get('intro-package'), 'playable', m.get('playable'),
              'end', (i.get('marks') or {}).get('end'), 'end-playable', rows[-1]['endMinusPlayableS'], 'notice', rows[-1]['notice'], 'form', i.get('form'), 'tileMB', rows[-1]['during']['tileMB'], 'calls', rows[-1]['during']['calls'], 'tri', rows[-1]['during']['trianglesM'],
              'cpu', rows[-1]['during']['renderMs'], 'gpu', rows[-1]['during']['massingGpuMb'], 'load', r['loadBefore'])
Path(a.out).write_text(json.dumps(rows, indent=1))
