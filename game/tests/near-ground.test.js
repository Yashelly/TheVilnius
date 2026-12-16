import assert from 'node:assert/strict';
import test from 'node:test';
import {deflateSync} from 'node:zlib';
import table from '../../configs/near-ground.json' with {type: 'json'};
import {atlasPixels, srgbToLinear} from '../src/near-ground-atlas.js';
import {decodeClassMap} from '../src/near-ground.js';

test('atlas layers keep the class reference colour as their linear mean, deterministically', () => {
  const size = 32, layers = table.classes.length;
  const a = atlasPixels(table.classes, size), b = atlasPixels(table.classes, size);
  assert.deepEqual(a, b);
  assert.equal(a.length, size * size * 4 * layers * 2);
  table.classes.forEach(({reference}, layer) => {
    const target = [1, 3, 5].map(i => srgbToLinear(parseInt(reference.slice(i, i + 2), 16) / 255));
    const mean = [0, 0, 0];
    for (let i = 0; i < size * size; i++) for (let c = 0; c < 3; c++) mean[c] += srgbToLinear(a[(layer * size * size + i) * 4 + c] / 255);
    mean.forEach((m, c) => assert.ok(Math.abs(m / (size * size) - target[c]) < 0.02, `layer ${layer} channel ${c}`));
    // Slope layers are centred on flat.
    let sx = 0;
    for (let i = 0; i < size * size; i++) sx += a[((layers + layer) * size * size + i) * 4];
    assert.ok(Math.abs(sx / (size * size) - 127.5) < 12, `slope ${layer}`);
  });
});

test('class maps decode to one RGBA texel per cell: class byte and resampled tint', async () => {
  const n = 8, tintN = 2;
  const header = Buffer.alloc(20);
  header.write('NGC1', 0, 'latin1');
  header.writeUInt8(1, 4); header.writeUInt8(2, 5); header.writeUInt16LE(n, 6); header.writeUInt16LE(tintN, 8);
  header.writeUInt8(8, 10); header.writeFloatLE(-10, 12); header.writeFloatLE(20, 16);
  const classes = Array.from({length: n * n}, (_, i) => (i % 3) | 64);
  const tint = Array.from({length: tintN * tintN}, () => [128, 140, 120]).flat();
  const file = Buffer.concat([header, deflateSync(Buffer.from([...classes, ...tint]))]);
  const map = await decodeClassMap(file.buffer.slice(file.byteOffset, file.byteOffset + file.length));
  assert.deepEqual([map.n, map.cell, map.tintN, map.tintCell, map.x0, map.z0], [n, 2, tintN, 8, -10, 20]);
  assert.equal(map.texels.length, n * n * 4);
  for (let i = 0; i < n * n; i++) {
    assert.equal(map.texels[i * 4], classes[i]);
    assert.deepEqual([...map.texels.slice(i * 4 + 1, i * 4 + 4)], [128, 140, 120]);
  }
});
