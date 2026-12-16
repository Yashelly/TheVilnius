// Side-by-side review images for tree quality (docs/PERFORMANCE.md 3.2): the same preset from two
// `./city shots` runs (default trees and ?trees=impostor), cropped and placed left | right, plus the share of
// differing pixels over the whole image.
//   node scripts/tree-review.mjs --a <shots>/pilot/2x --b <shots>/pilot/2x --out <dir>
//        --crops overview:0,560,1428,1100 kudirka-rooftops:0,300,1428,1000 ...
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {PNG} from 'pngjs';

const args = process.argv.slice(2);
const opt = (name) => args[args.indexOf('--' + name) + 1];
const crops = args.slice(args.indexOf('--crops') + 1).filter((a) => !a.startsWith('--'));
const out = opt('out');
mkdirSync(out, {recursive: true});
const summary = [];
for (const spec of crops) {
  const [name, box] = spec.split(':');
  const a = PNG.sync.read(readFileSync(join(opt('a'), name + '.png')));
  const b = PNG.sync.read(readFileSync(join(opt('b'), name + '.png')));
  let differing = 0;
  for (let i = 0; i < a.data.length; i += 4) {
    const d = Math.max(Math.abs(a.data[i] - b.data[i]), Math.abs(a.data[i + 1] - b.data[i + 1]), Math.abs(a.data[i + 2] - b.data[i + 2]));
    if (d > 2) differing++;
  }
  const [x0, y0, x1, y1] = box ? box.split(',').map(Number) : [0, 0, a.width, a.height];
  const w = x1 - x0, h = y1 - y0, gap = 8;
  const image = new PNG({width: 2 * w + gap, height: h});
  image.data.fill(255);
  for (const [k, src] of [[0, a], [1, b]])
    for (let y = 0; y < h; y++)
      for (let x = 0; x < w; x++) {
        const s = ((y0 + y) * src.width + x0 + x) * 4, d = (y * image.width + k * (w + gap) + x) * 4;
        image.data[d] = src.data[s];
        image.data[d + 1] = src.data[s + 1];
        image.data[d + 2] = src.data[s + 2];
        image.data[d + 3] = 255;
      }
  const file = name + '.png';
  writeFileSync(join(out, file), PNG.sync.write(image, {colorType: 2}));
  summary.push({preset: name, crop: [x0, y0, x1, y1], file, share_differing_gt2: +(differing / (a.width * a.height)).toFixed(4)});
}
console.log(JSON.stringify(summary, null, 2));
