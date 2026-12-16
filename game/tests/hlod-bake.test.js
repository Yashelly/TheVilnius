// Baked HLOD parents (docs/PERFORMANCE.md 2.7): the codec is lossless, a baked parent decodes to the runtime
// build byte for byte (Node against Node; Chrome: game/scripts/check-baked.mjs), a viewer of another generator
// refuses it, and an unchanged bundle is not baked again.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import zlib from 'node:zlib';
import {buildQuadtree, parentInfo} from '../src/hlod.js';
import {tileInfo, bakedParents, createTileBuilder} from '../src/tile-build.js';
import {MeshoptEncoder} from 'meshoptimizer';
import {parentOutput, encodeBaked, decodeBaked, bakedHeader, faceNormals, firstDifference, BAKE_FORMAT} from '../src/hlod-bake.js';
import {generatorHash, moduleClosure} from '../scripts/lib/generator-hash.mjs';
import {ROOT} from './lib/tile-signatures.mjs';
import {parentJobs, MIN_BAKE_LEVEL} from '../scripts/bake-parents.mjs';

// Every value in key order; typed arrays by type, length and bytes; numbers by their exact text (-0 included).
function digest(value) {
  const hash = crypto.createHash('sha256');
  const visit = v => {
    if (ArrayBuffer.isView(v)) {
      hash.update(`<${v.constructor.name}:${v.length}>`);
      hash.update(new Uint8Array(v.buffer, v.byteOffset, v.byteLength));
    } else if (v instanceof Map || v instanceof Set) {
      hash.update(v.constructor.name);
      visit([...v]);
    } else if (Array.isArray(v)) {
      hash.update('[');
      v.forEach(visit);
      hash.update(']');
    } else if (v && typeof v === 'object') {
      hash.update('{');
      for (const [key, item] of Object.entries(v)) {
        hash.update(JSON.stringify(key) + ':');
        visit(item);
      }
      hash.update('}');
    } else {
      hash.update(typeof v === 'number' ? `n${Object.is(v, -0) ? '-0' : String(v)}` : JSON.stringify(v) ?? 'undefined');
    }
  };
  visit(value);
  return hash.digest('hex');
}

test('the codec round-trips plain data, special numbers, maps, sets and typed arrays', async () => {
  const shared = new Float32Array([1, 2, 3]);
  const nan = new Float64Array([NaN, -0, 0, Infinity, -Infinity, 5e-324]);
  const colours = new Float32Array(3 * 500).map((_, i) => [0.2, 0.4, 0.6][i % 3] + (i > 900 ? 0.1 : 0));
  const value = {
    a: 1.5, b: -0, c: NaN, d: Infinity, e: -Infinity, f: undefined, g: null, h: 'text', i: true, nested: [undefined, -0, [1, {x: 2}]],
    map: new Map([['k', new Int32Array([1, -2])], ['m', {deep: shared}]]), set: new Set([1, 'two']),
    arrays: {shared, again: shared, nan, colours, bytes: new Uint8Array(4096), u16: new Uint16Array([1, 1, 1, 2, 2]),
      i8: new Int8Array(300).fill(-1), offset: new Float32Array(new ArrayBuffer(64), 16, 4).fill(7)},
  };
  const bytes = encodeBaked(value, {generator: 'g1', key: 'k1'});
  const {value: back, generator, key} = await decodeBaked(bytes, {generator: 'g1'});
  assert.equal(generator, 'g1');
  assert.equal(key, 'k1');
  assert.equal(digest(back), digest(value));
  assert.deepEqual(Object.keys(back), Object.keys(value));
  assert.ok('f' in back && back.f === undefined);
  assert.ok(Object.is(back.b, -0) && Number.isNaN(back.c));
  assert.equal(back.arrays.shared, back.arrays.again, 'one array referenced twice stays one array');
  assert.equal(back.map.get('m').deep, back.arrays.shared);
  // Each decoded array has a buffer of its own (released one by one after upload, counted by tiles.js heapBytes).
  assert.equal(back.arrays.colours.buffer.byteLength, back.arrays.colours.byteLength);
  assert.notEqual(back.arrays.colours.buffer, back.arrays.nan.buffer);
  // Run-length coding shrinks repeated tuples and is lossless (NaN payloads and -0 by bit pattern).
  const {header} = bakedHeader(bytes);
  const coded = header.arrays.filter(entry => entry.c === 'runs');
  assert.ok(coded.some(({t, w}) => t === 'Float32Array' && w === 3), 'colours as runs of three');
  assert.ok(coded.some(({t}) => t === 'Uint8Array'), 'empty bytes as one run');
  assert.ok(bytes.length < 4096, `${bytes.length} bytes`);
});

// A non-indexed mesh as geometry.js packGeometry writes it: shared corners, face normals with a few overrides
// (smooth roof normals), a Uint16 layer. Stored as unique vertices, an index and only the overridden normals.
test('meshes are stored as unique vertices with derived normals and decode bit for bit', async () => {
  await MeshoptEncoder.ready;
  const quads = 400, count = quads * 6;
  const position = new Float32Array(count * 3), uv = new Float32Array(count * 2), layer = new Uint16Array(count);
  for (let q = 0; q < quads; q++) {
    const x = q * 1.37, corners = [[x, 0, 0], [x + 1.37, 0, 0], [x + 1.37, 3.1, 0], [x, 0, 0], [x + 1.37, 3.1, 0], [x, 3.1, 0]];
    corners.forEach((corner, k) => {
      position.set(corner, (q * 6 + k) * 3);
      uv.set([corner[0] / 1.37, corner[1] / 3.1], (q * 6 + k) * 2);
      layer[q * 6 + k] = q % 7;
    });
  }
  const normal = faceNormals(position).slice();
  normal.set([0.6, 0.8, 0], 3 * 10);
  normal.set([-0, 1, 0], 3 * 11);
  const geometry = () => ({attributes: {position: {array: position, itemSize: 3, normalized: false}, uv: {array: uv, itemSize: 2, normalized: false},
    fabricLayer: {array: layer, itemSize: 1, normalized: false}, normal: {array: normal, itemSize: 3, normalized: false}},
  index: null, groups: [], sphere: [1, 2, 3, 4]});
  const value = {items: [{geometry: geometry()}]};
  for (const options of [{}, {encoder: MeshoptEncoder}, {encoder: MeshoptEncoder, measure: bytes => zlib.gzipSync(bytes).length}]) {
    const bytes = encodeBaked(value, options);
    const {header} = bakedHeader(bytes);
    const tag = header.value.items[0].geometry.attributes;
    assert.equal(tag['\u0000'], 'geometry');
    assert.equal(header.arrays[tag.streams[0]].n, (quads * 4 + 1) * 3, 'four corners per quad, one more for an overridden normal');
    assert.equal(header.arrays[tag.normal.values].n, 6, 'two stored normals');
    const back = (await decodeBaked(bytes)).value;
    assert.equal(firstDifference(value, back), null);
    assert.equal(digest(back), digest(value));
    assert.deepEqual(Object.keys(back.items[0].geometry.attributes), ['position', 'uv', 'fabricLayer', 'normal']);
    if (options.encoder) assert.ok(header.arrays.some(entry => entry.c === 'mindex'), 'meshopt index sequence');
  }
  // An attribute array referenced twice is left as it is (the geometry step would duplicate it).
  const shared = {items: [{geometry: geometry()}], again: position};
  const {header} = bakedHeader(encodeBaked(shared));
  assert.equal(header.value.items[0].geometry.attributes.position.array['\u0000'], 'Float32Array');
  const back = (await decodeBaked(encodeBaked(shared))).value;
  assert.equal(back.items[0].geometry.attributes.position.array, back.again);
});

test('a file of another generator or format is refused', async () => {
  const bytes = encodeBaked({x: new Float32Array(2)}, {generator: 'old', key: 'k'});
  await assert.rejects(decodeBaked(bytes, {generator: 'new'}), /generator old does not match/);
  await assert.rejects(decodeBaked(new Uint8Array(16)), /Not a baked HLOD parent/);
  const format1 = Uint8Array.from(bytes);
  format1.set([...'VTHLOD01'].map(c => c.charCodeAt(0)));
  await assert.rejects(decodeBaked(format1, {generator: 'old'}), /format 1, expected 2/);
  const warnings = [];
  const {warn, info} = console;
  console.warn = console.info = message => warnings.push(message);
  try {
    const manifest = {hlod: {format: BAKE_FORMAT, generator: 'old', parents: {'L1:0,0': {file: 'x.bin'}}}};
    assert.equal(bakedParents(manifest, 'old'), true);
    assert.equal(bakedParents(manifest, 'new'), false);
    assert.equal(bakedParents(manifest, null), false);
    assert.equal(bakedParents({hlod: {...manifest.hlod, format: BAKE_FORMAT + 1}}, 'old'), false);
    assert.equal(bakedParents({}, 'old'), false);
  } finally {
    Object.assign(console, {warn, info});
  }
  assert.equal(warnings.length, 3);
  assert.match(warnings[0], /made by generator old .* parents are built at runtime/);
});

test('the generator version covers every module the parent output is made by', () => {
  const files = moduleClosure().map(file => path.basename(file));
  for (const name of ['hlod-bake.js', 'geometry.js', 'hlod.js', 'hlod-light.js', 'land-cover.js', 'building-fabric.js',
    'fabric-roofs.js', 'roofs.js', 'street-space.js', 'vegetation.js', 'architecture.js', 'street-lighting.js']) {
    assert.ok(files.includes(name), name);
  }
  assert.match(generatorHash(), /^[0-9a-f]{16}$/);
});

// A builder without workers (Node): with a baked file of another generator it builds from the leaves and never
// requests the file; with a missing file of its own generator it falls back to the leaves too.
test('the builder ignores baked parents of another generator and falls back when a file is missing', async () => {
  const leaf = {version: 3, column: 0, row: 0, bbox: [25.27, 54.68, 25.271, 54.681], buildings: [], geography: [], vegetation: [],
    land_cover: [], street_lighting: [], street_lighting_context: [], architecture: [], context: [], terrain: null};
  const requested = [];
  const fetch = globalThis.fetch;
  const warn = console.warn;
  const warnings = [];
  globalThis.fetch = async url => {
    requested.push(String(url));
    if (String(url).endsWith('.bin')) return new Response('missing', {status: 404});
    return new Response(JSON.stringify(leaf));
  };
  console.warn = message => warnings.push(message);
  try {
    const manifest = {origin: [25.27, 54.68], tile_size_m: 500, bbox: leaf.bbox, tiles: [{column: 0, row: 0, file: 'leaf.json'}],
      hlod: {format: BAKE_FORMAT, generator: 'baked-by', parents: {'L1:0,0': {file: 'p.bin'}}}};
    const spec = {urls: ['http://x/leaf.json'], level: 1, column: 0, row: 0, leaves: manifest.tiles, baked: 'http://x/p.bin'};
    const other = createTileBuilder({manifest, workers: 0, generator: 'viewer'});
    const a = await other.buildParent(spec);
    assert.deepEqual(requested, ['http://x/leaf.json']);
    assert.equal(a.level, 1);
    requested.length = 0;
    const same = createTileBuilder({manifest, workers: 0, generator: 'baked-by'});
    const b = await same.buildParent(spec);
    assert.deepEqual(requested, ['http://x/p.bin', 'http://x/leaf.json']);
    assert.equal(b.level, 1);
    assert.equal(warnings.length, 2);
    assert.match(warnings[1], /L1:0,0 not used .*404.* building it at runtime/);
  } finally {
    globalThis.fetch = fetch;
    console.warn = warn;
  }
});

function bundle(name) {
  const dir = path.join(ROOT, 'generated', name);
  return fs.existsSync(path.join(dir, 'scene.json')) ? dir : null;
}

function outputOf(dir, manifest, node) {
  const children = node.leaves.map(entry => JSON.parse(fs.readFileSync(path.join(dir, entry.file))));
  const {result, slim, parcels} = parentOutput(children, node, parentInfo(tileInfo(manifest), node));
  return {result, slim, parcels};
}

const west = bundle('west-tiles');
test('a baked west-tiles parent decodes to the runtime build byte for byte', {skip: !west && 'generated/west-tiles missing'}, async () => {
  await MeshoptEncoder.ready;
  const manifest = JSON.parse(fs.readFileSync(path.join(west, 'scene.json')));
  const parents = [...buildQuadtree(manifest.tiles).values()].filter(node => node.level);
  assert.ok(parents.length);
  const generator = generatorHash();
  for (const node of parents) {
    const runtime = outputOf(west, manifest, node);
    const fresh = digest(outputOf(west, manifest, node));
    assert.equal(digest(runtime), fresh, `${node.key}: runtime build is deterministic`);
    for (const options of [{}, {encoder: MeshoptEncoder}]) {
      const decoded = (await decodeBaked(encodeBaked(runtime, {generator, key: node.key, ...options}), {generator})).value;
      assert.equal(digest(decoded), fresh, `${node.key}: encoded and decoded${options.encoder ? ' with meshopt' : ''}`);
    }
    // The file the harness baked, when it was baked by this generator.
    const entry = manifest.hlod?.generator === generator ? manifest.hlod.parents[node.key] : null;
    if (entry) {
      const stored = (await decodeBaked(zlib.gunzipSync(fs.readFileSync(path.join(west, entry.file))), {generator})).value;
      assert.equal(digest(stored), fresh, `${node.key}: ${entry.file}`);
    }
  }
});

test('only parents of the minimum level and up are baked, level 3 by default', {skip: !west && 'generated/west-tiles missing'}, () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(west, 'scene.json')));
  const levels = [...buildQuadtree(manifest.tiles).values()].map(node => node.level);
  assert.equal(MIN_BAKE_LEVEL, 3);
  assert.equal(parentJobs(manifest, 'g').length, levels.filter(level => level >= 3).length);
  assert.equal(parentJobs(manifest, 'g', {minLevel: 1}).length, levels.filter(level => level >= 1).length);
  assert.ok(parentJobs(manifest, 'g', {minLevel: 1}).length > 0);
});

test('an unchanged bundle is not baked again; a changed leaf re-bakes only its ancestors', {skip: !west && 'generated/west-tiles missing'}, () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bake-'));
  try {
    const manifest = JSON.parse(fs.readFileSync(path.join(west, 'scene.json')));
    delete manifest.hlod;
    for (const entry of manifest.tiles) fs.linkSync(path.join(west, entry.file), path.join(dir, entry.file));
    fs.writeFileSync(path.join(dir, 'scene.json'), JSON.stringify(manifest));
    // west-tiles has L1 parents only; the default minimum level (3) would bake none.
    const bake = () => JSON.parse(execFileSync('node', [path.join(ROOT, 'game/scripts/bake-parents.mjs'), dir, '--workers', '2', '--min-level', '1']));
    const first = bake();
    const count = Object.keys(first.hlod.parents).length;
    assert.ok(count >= 1);
    assert.equal(first.stats.baked, count);
    const stamps = Object.fromEntries(Object.values(first.hlod.parents).map(p => [p.file, fs.statSync(path.join(dir, p.file)).mtimeMs]));
    const second = bake();
    assert.equal(second.stats.baked, 0);
    assert.equal(second.stats.reused, count);
    assert.deepEqual(second.hlod, first.hlod);
    for (const [file, mtime] of Object.entries(stamps)) assert.equal(fs.statSync(path.join(dir, file)).mtimeMs, mtime, file);
    // One leaf under a new name (as a re-export with changed content would name it): its parents are baked again,
    // the others are kept, and the stale files are removed.
    const leaf = manifest.tiles[0];
    const renamed = leaf.file.replace(/-[0-9a-f]{16}\.json$/, '-0000000000000000.json');
    fs.linkSync(path.join(dir, leaf.file), path.join(dir, renamed));
    leaf.file = renamed;
    fs.writeFileSync(path.join(dir, 'scene.json'), JSON.stringify(manifest));
    const third = bake();
    const ancestors = [...buildQuadtree(manifest.tiles).values()].filter(node => node.level && node.leaves.includes(leaf)).length;
    assert.equal(third.stats.baked, ancestors);
    assert.equal(third.stats.reused, count - ancestors);
    assert.equal(third.stats.removed, ancestors);
  } finally {
    fs.rmSync(dir, {recursive: true, force: true});
  }
});
