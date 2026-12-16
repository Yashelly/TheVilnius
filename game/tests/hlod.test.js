import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import {buildQuadtree, dropSize, levelDistance, mergeTiles, parentInfo, pixelScale, roots, selectNodes} from '../src/hlod.js';
import {computeTile} from '../src/geometry.js';
import {tileInfo} from '../src/tile-build.js';
import {ROOT, exportCentred} from './lib/tile-signatures.mjs';

test('drop size doubles per level and a level is shown where it projects below one pixel', () => {
  assert.equal(dropSize(0), 0);
  assert.equal(dropSize(1), 0.5);
  assert.equal(dropSize(4), 4);
  const scale = pixelScale(1400, 42);
  assert.ok(Math.abs(scale - 1823.6) < 0.5);
  // A 0.5 m marking is one pixel at 912 m: level 1 is not shown closer.
  assert.ok(Math.abs(levelDistance(1, scale) - 911.8) < 0.5);
});

test('quadtree over sparse leaves: parents group 2 x 2 leaves up to at most four roots', () => {
  const tiles = [];
  for (let c = -3; c < 5; c++) for (let r = -2; r < 3; r++) if ((c + r) % 3) tiles.push({column: c, row: r, file: `t${c},${r}`});
  const nodes = buildQuadtree(tiles);
  assert.ok(roots(nodes).length <= 4);
  const leafCount = [...nodes.values()].filter(n => !n.level).length;
  assert.equal(leafCount, tiles.length);
  for (const node of nodes.values()) {
    if (!node.level) continue;
    assert.ok(node.children.length >= 1 && node.children.length <= 4);
    assert.equal(node.leaves.length, node.children.reduce((sum, key) => sum + nodes.get(key).leaves.length, 0));
  }
  // Far away everything is one of the roots; next to a leaf that leaf is taken.
  const far = selectNodes(nodes, {visible: () => true, distance: () => 1e6, scale: 1800});
  assert.deepEqual(far.map(n => n.key).sort(), roots(nodes).map(n => n.key).sort());
  const near = selectNodes(nodes, {visible: () => true, distance: () => 10, scale: 1800});
  assert.equal(near.length, tiles.length);
  assert.ok(near.every(n => n.level === 0));
  // With a level cap, a far node above the cap is left out (the base layer draws there), never split instead.
  const capped = selectNodes(nodes, {visible: () => true, distance: () => 1e6, scale: 1800, maxLevel: 1});
  assert.deepEqual(capped.map(n => n.key).sort(), roots(nodes).filter(n => n.level <= 1).map(n => n.key).sort());
});

const pilot = path.join(ROOT, 'output/performance/frozen/generated/pilot/scene.json');
test('a parent built from its leaves keeps shells and roofs, drops thin elements and merges single meshes', {skip: !fs.existsSync(pilot)}, () => {
  const scene = JSON.parse(fs.readFileSync(pilot));
  const {manifest, tiles, dir} = exportCentred(scene);
  fs.rmSync(dir, {recursive: true, force: true});
  const info = tileInfo(manifest);
  const leaves = tiles.filter(t => Math.floor(t.column / 2) === 0 && Math.floor(t.row / 2) === 0);
  const parent = mergeTiles(leaves, {level: 1, column: 0, row: 0});
  const computed = computeTile(parent, parentInfo(info, {level: 1, leaves}));
  const leafResults = leaves.map(t => computeTile(t, info));
  const kinds = c => new Set(c.street.surfaces.map(s => s.kind));
  assert.ok(leafResults.some(c => kinds(c).has('marking')));
  assert.ok(!kinds(computed).has('marking'), 'markings (< 0.5 m) are dropped');
  assert.ok(!kinds(computed).has('wire'));
  // Every building of the leaves is in the parent's batches or merged meshes.
  const leafBuildings = leaves.reduce((n, t) => n + t.buildings.length, 0);
  assert.equal(parent.buildings.length, leafBuildings);
  const batchTriangles = c => c.items.filter(i => i.type === 'batch').reduce((n, i) => n + i.geometry.attributes.position.array.length / 9, 0);
  assert.ok(batchTriangles(computed) > 0.95 * leafResults.reduce((n, c) => n + batchTriangles(c), 0));
  // One draw per shared material for the single meshes.
  const singles = computed.items.filter(i => i.type === 'mesh').map(i => JSON.stringify(i.material));
  assert.ok(singles.length < 40);
  assert.equal(computed.counts.trees, leafResults.reduce((n, c) => n + c.counts.trees, 0));
});

test('parent ground keeps the leaf grid at every level', () => {
  const ground = {x0: 0, z0: 0, x1: 4000, z1: 4000, columns: 401, rows: 401, raster: [6400, 6400]};
  const info = {tile_size_m: 500, ground};
  for (const level of [1, 2, 3, 4]) {
    assert.equal(parentInfo(info, {level, leaves: [{column: 0, row: 0}]}).ground.stride, 1);
  }
});

test('curved ground agrees at a leaf and parent boundary', t => {
  const bbox = [0, -800 / 111132, 800 / 111320, 0];
  const terrain = {bbox, rows: 81, columns: 81, elevations: Array.from({length: 6561}, (_, i) =>
    Math.sin((i % 81) / 4) * 4 + Math.cos(Math.floor(i / 81) / 5) * 3)};
  const ground = {x0: 0, z0: 0, x1: 800, z1: 800, columns: 81, rows: 81, bbox, raster: [1280, 1280]};
  const info = {origin: [0, 0], bbox, tile_size_m: 100, datum_m: 0, ground};
  const leaves = [0, 1, 2, 3].flatMap(column => [0, 1, 2, 3].map(row => ({column, row, bbox, terrain, land_cover: []})));
  const parent = computeTile(mergeTiles(leaves, {level: 2, column: 0, row: 0}), parentInfo(info, {level: 2, leaves}));
  const leaf = computeTile({column: 4, row: 0, terrain, land_cover: []}, info);
  const parentVertices = parent.items.find(item => item.material === 'tile:landcover').geometry.attributes.position.array.length / 3;
  assert.ok(parentVertices < 40 * 40 * 6 * 0.8, `parent ground has ${parentVertices} vertices`);
  const edge = (result, x) => {
    const geometry = result.items.find(item => item.material === 'tile:landcover').geometry;
    const p = geometry.attributes.position.array, n = geometry.attributes.normal.array, map = new Map();
    for (let k = 0; k < p.length; k += 3) if (Math.abs(p[k] - x) < 1e-4 && p[k+2] <= 100.0001) {
      map.set(Math.round(p[k+2] * 1000), [p[k+1], n[k], n[k+1], n[k+2]]);
    }
    return map;
  };
  const a = edge(parent, 400), b = edge(leaf, 0);
  let height = 0, normal = 0, matches = 0;
  for (const [z, v] of a) if (b.has(z)) {
    const w = b.get(z); matches++; height = Math.max(height, Math.abs(v[0]-w[0]));
    normal = Math.max(normal, ...v.slice(1).map((value, k) => Math.abs(value-w[k+1])));
  }
  t.diagnostic(`shared=${matches}, max height difference=${height} m, max normal component difference=${normal}, parent vertices=${parentVertices}`);
  assert.ok(matches >= 10, `only ${matches} shared edge vertices`);
  assert.ok(height < 1e-4, `height difference ${height} m`);
  assert.ok(normal < 1e-4, `normal difference ${normal}`);
});

test('far parents from L2 up carry the coarse roof grid; L1 and the leaves keep the full form', () => {
  const info = {tile_size_m: 500};
  assert.equal(parentInfo(info, {level: 1, leaves: []}).roofGrid, 0);
  assert.equal(parentInfo(info, {level: 2, leaves: []}).roofGrid, 4 * dropSize(2));
  assert.equal(parentInfo(info, {level: 3, leaves: []}).roofGrid, 4 * dropSize(3));
});

test('lean parents bound parcel texture size while keeping the terrain lattice and roof policy', () => {
  const ground = {x0: 0, z0: 0, x1: 4000, z1: 4000, raster: [6400, 6400]};
  for (const level of [1, 2]) {
    const spec = {level, leaves: [{column: 0, row: 0}]};
    const regular = parentInfo({ground, tile_size_m: 500}, spec);
    const phone = parentInfo({ground, tile_size_m: 500, lean: true}, spec);
    const pixels = info => info.ground.raster[0] * info.tile_size_m / 4000;
    assert.equal(pixels(phone), 1024);
    assert.equal(pixels(regular), level === 1 ? 1600 : 2000);
    assert.deepEqual({...phone.ground, raster: regular.ground.raster}, regular.ground);
    assert.equal(phone.roofGrid, regular.roofGrid);
  }
  assert.deepEqual(ground.raster, [6400, 6400]);
});
