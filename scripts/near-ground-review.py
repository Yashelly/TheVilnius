"""Render near-ground class maps of a bundle as PNGs beside the orthophoto (docs/NEAR-GROUND.md).

    .venv/bin/python scripts/near-ground-review.py <bundle> <out_dir> 0,6 [-5,1 ...]

Per tile: <key>-classes.png (class colours, hatched where estimated, dark where reserved), <key>-photo.png (the
orthophoto over the same grid) and <key>-tint.png (reference colours times the stored tint).
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.near_ground import Frame, Grid, Orthophoto, decode, hex_rgb  # noqa: E402

PALETTE = {0: '#202020', 1: '#4caf50', 2: '#c0ca33', 3: '#8d6e63', 4: '#ffe082', 5: '#bdbdbd', 6: '#424242',
           7: '#e0e0e0', 8: '#90a4ae', 9: '#1b5e20', 10: '#9c27b0', 11: '#795548', 12: '#26c6da', 13: '#607d8b'}


def main(bundle, out, keys):
    bundle, out = Path(bundle), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    index = json.loads((bundle / 'near-ground' / 'index.json').read_text())
    manifest = json.loads((bundle / 'scene.json').read_text())
    photo = Orthophoto(bundle, manifest['base']['ground_imagery'])
    refs = np.array([hex_rgb(c['reference']) for c in index['classes']])
    for key in keys:
        entry = index['tiles'][key]
        cls, status, tint, head = decode((bundle / 'near-ground' / entry['file']).read_bytes())
        n = head['n']
        rgb = np.array([hex_rgb(PALETTE[int(c)]) for c in range(16) if c in PALETTE] + [[1, 0, 1]] * 2)[cls]
        yy, xx = np.mgrid[0:n, 0:n]
        rgb[(status == 3) & ((xx + yy) % 4 == 0)] *= 0.55
        rgb[status == 0] = rgb[status == 0] * 0.35
        Image.fromarray((rgb * 255).astype(np.uint8)).resize((n * 3, n * 3), Image.NEAREST).save(out / f'{key}-classes.png')
        grid = Grid(head['x0'], head['z0'], head['cell_m'] / 3, n * 3)
        gx, gz = grid.centres()
        image = photo.sample(gx, gz)[..., :3]
        Image.fromarray((np.clip(image, 0, 1) * 255).astype(np.uint8)).save(out / f'{key}-photo.png')
        ratio = 2 ** ((tint.astype(float) - 128) / 128)
        k = head['tint_cell_m'] // head['cell_m']
        lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)
        up = np.repeat(np.repeat(ratio, k, 0), k, 1)
        m = up.shape[0]
        tinted = srgb(np.clip(lin(refs[cls[:m, :m]]) * up, 0, 1))
        Image.fromarray((tinted * 255).astype(np.uint8)).resize((m * 3, m * 3), Image.NEAREST).save(out / f'{key}-tint.png')
        print(key, entry['class_share'], entry['status_share'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
