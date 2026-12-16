import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import {Worker} from 'node:worker_threads';
import v8 from 'node:v8';
import vm from 'node:vm';
import * as THREE from 'three';
import {computeTile, transferables} from '../src/geometry.js';
import {wrapV1, tileInfo, createSharedResources, makeTile, createTileBuilder, workerCount} from '../src/tile-build.js';
import {ROOT, exportCentred, signatures, compareSignatures} from './lib/tile-signatures.mjs';

// docs/PERFORMANCE.md 2.2 and 2.3. The frozen Phase 0 inputs are local (output/ is not committed); the
// comparisons skip when they are absent.
const scenes = {
  pilot: path.join(ROOT, 'output/performance/frozen/generated/pilot/scene.json'),
  west: path.join(ROOT, 'output/performance/frozen/generated/west/scene.json'),
};
const load = file => JSON.parse(fs.readFileSync(file));

// Where a footprint has two candidates that tie to ~1e-15 (equal opposite walls of a generated rectangle,
// equal triangles), fabric-roofs.js picks the roof axis or the stack triangle by rounding, which differs
// between two frames. Known cases in the frozen west scene; every other feature must match.
const frameTies = new Set([
  'batch|fabric:roof|building-osm-way-125438954',
  'batch|fabric:roof|building-osm-way-125438961',
  'batch|fabric:roof|building-osm-way-125438969',
]);

function splitProblems(scene, {order}) {
  const v1 = wrapV1(scene);
  const expected = signatures(computeTile(v1, tileInfo(v1.manifest)), v1);
  const {manifest, tiles, dir} = exportCentred(scene);
  fs.rmSync(dir, {recursive: true, force: true});
  if (order) {
    // The scene order the harness would record on each render feature (see street-space.js junctions).
    const index = new Map(scene.geography.features.map((f, i) => [f.id, i]));
    for (const tile of tiles) for (const f of [...tile.geography, ...tile.context]) f.order = index.get(f.id);
  }
  const info = tileInfo(manifest);
  const actual = new Map();
  for (const tile of tiles) signatures(computeTile(tile, info), tile, actual);
  assert.ok(tiles.length > 1, 'the scene spans several tiles');
  assert.equal(actual.size, expected.size);
  return compareSignatures(expected, actual).filter(problem => !frameTies.has(problem.key));
}

for (const [name, file] of Object.entries(scenes)) {
  test(`${name}: generator output from the version 3 split (render + context) equals the version 1 scene`, {skip: !fs.existsSync(file)}, () => {
    assert.deepEqual(splitProblems(load(file), {order: true}), []);
  });
}

test('pilot: without a scene order, tiles still draw every junction once; only tree pit paving can differ', {skip: !fs.existsSync(scenes.pilot)}, () => {
  const problems = splitProblems(load(scenes.pilot), {order: false});
  // pavingAt returns the first paving strip found; without the scene order, a tile's own strips come
  // before its neighbours', so a tree between two strips can sit on the other one.
  assert.deepEqual(problems.filter(p => !/^(tree|stem|pit)\|/.test(p.key)), []);
  assert.ok(problems.length <= 3);
});

// A minimal tile in the city frame: one owned road crossing the tile's east edge, a neighbour road as
// context, a building and a tree. Nothing here needs a canvas, so makeTile runs under Node.
const ORIGIN = [25.255, 54.7];
const metresLon = 111320 * Math.cos(ORIGIN[1] * Math.PI / 180), metresLat = 111132;
const lonLat = (x, z) => [ORIGIN[0] + x / metresLon, ORIGIN[1] - z / metresLat];
function syntheticTile() {
  const square = (x0, z0, x1, z1) => [[lonLat(x0, z0), lonLat(x1, z0), lonLat(x1, z1), lonLat(x0, z1), lonLat(x0, z0)]];
  const terrainBbox = [...lonLat(900, 1100), ...lonLat(1600, 400)];
  const rows = 8, columns = 8;
  return {
    version: 3, column: 2, row: 1, bbox: [...lonLat(1000, 1000), ...lonLat(1500, 500)],
    buildings: [{type: 'Feature', id: 'house', geometry: {type: 'Polygon', coordinates: square(1200, 700, 1220, 712)},
      properties: {height_m: 9, height_status: 'Observed'}}],
    geography: [{type: 'Feature', id: 'street', geometry: {type: 'LineString', coordinates: [lonLat(1300, 760), lonLat(1530, 760)]},
      properties: {kind: 'road', surface: 'asphalt', width: 8, lanes: 2, sidewalk: {left: 'yes', right: 'yes'}}}],
    context: [{type: 'Feature', id: 'beyond', context: true, geometry: {type: 'LineString', coordinates: [lonLat(1530, 760), lonLat(1600, 760)]},
      properties: {kind: 'road', surface: 'asphalt', width: 8, lanes: 2}}],
    vegetation: [{type: 'Feature', id: 'lime', geometry: {type: 'Point', coordinates: lonLat(1400, 770)},
      properties: {kind: 'tree', form: 'lime', height_m: 8}}],
    land_cover: null, architecture: [],
    terrain: {bbox: [terrainBbox[0], terrainBbox[3], terrainBbox[2], terrainBbox[1]], rows, columns,
      elevations: Array.from({length: rows * columns}, (_, i) => 120 + (i % columns) * 0.5)},
  };
}
const syntheticManifest = {version: 3, origin: ORIGIN, tile_size_m: 500, bbox: [...lonLat(0, 2000), ...lonLat(2000, 0)],
  terrain: {datum_m: 100}, totals: {land_cover: 0}};

test('a version 3 tile is placed at its origin, picks its own features and skips context geometry', () => {
  const tile = syntheticTile();
  const shared = createSharedResources(syntheticManifest);
  const computed = computeTile(tile, shared.info);
  const result = makeTile(computed, tile, shared);
  // World is the city frame minus the manifest bbox centre (tiles.js sceneFrame): here (1000, 1000).
  const [cx, cz] = shared.info.center;
  assert.ok(Math.abs(cx - 1000) < 1e-6 && Math.abs(cz - 1000) < 1e-6);
  assert.deepEqual(result.group.position.toArray().map(v => Math.round(v * 1e6) / 1e6 + 0), [0, 0, -500]);
  // Vertices are tile-relative: the ground spans the tile square from its corner.
  const ground = result.group.children[0];
  ground.geometry.computeBoundingBox();
  assert.ok(ground.geometry.boundingBox.min.x >= -1e-6 && ground.geometry.boundingBox.max.x <= 500 + 1e-6);
  // Height is above the manifest datum, the same at the same world point from any tile.
  assert.ok(Math.abs(result.elevation(1250 - cx, 700 - cz) - (120 + 0.5 * (1250 - 900) / 100 - 100)) < 1e-6);
  assert.ok(result.bounds.min.x >= 1000 - cx - 1e-6 && result.bounds.max.x > 1500 - cx);
  const owned = new Set(result.streetMeshes.flatMap(mesh => {
    const count = mesh.isInstancedMesh ? mesh.count : mesh.geometry.attributes.position.count / 3;
    return Array.from({length: count}, (_, i) => mesh.userData.featureAt(mesh.isInstancedMesh ? {instanceId: i} : {faceIndex: i})?.id);
  }));
  assert.deepEqual([...owned], ['street']);
  const building = result.buildingBatches[0];
  assert.equal(building.userData.featureAt({faceIndex: 0}).id, 'house');
  assert.deepEqual(result.buildingFeatures.map(f => f.id), ['house']);
  const tree = result.vegetation.children.find(mesh => mesh.name === 'Trunks');
  assert.equal(tree.userData.featureAt({instanceId: 0}).id, 'lime');
  // World-space outline for the selection: translated by the tile origin.
  const outline = result.buildingOutlines(building.userData.entries[0].feature)[0];
  outline.computeBoundingBox();
  assert.ok(outline.boundingBox.min.x > 1199 - cx && outline.boundingBox.max.x < 1221 - cx);
  result.dispose();
  assert.equal(result.group.parent, null);
});

test('the compute result survives a structured clone with its buffers transferred', () => {
  const tile = syntheticTile();
  const computed = computeTile(tile, tileInfo(syntheticManifest));
  const buffers = transferables(computed);
  assert.ok(buffers.size > 10);
  const copy = structuredClone(computed, {transfer: [...buffers]});
  const shared = createSharedResources(syntheticManifest);
  const result = makeTile(copy, tile, shared);
  assert.equal(result.buildingBatches.length, 1);
  assert.ok(result.streetMeshes.length > 2);
});

// tile-worker.js under node:worker_threads: the same compute in another thread must give the same arrays.
function inWorker(tile, info) {
  const source = `
    import {parentPort} from 'node:worker_threads';
    globalThis.self = globalThis;
    globalThis.postMessage = (message, transfer) => parentPort.postMessage(message, transfer);
    parentPort.on('message', data => globalThis.onmessage({data}));
    await import(${JSON.stringify(new URL('../src/tile-worker.js', import.meta.url).href)});
  `;
  const worker = new Worker(new URL(`data:text/javascript,${encodeURIComponent(source)}`));
  return new Promise((resolve, reject) => {
    worker.once('message', message => {
      worker.terminate();
      message.error ? reject(new Error(message.error)) : resolve(message.result);
    });
    worker.once('error', reject);
    worker.postMessage({id: 1, tile, info});
  });
}

function sameArrays(a, b, where = 'result') {
  if (ArrayBuffer.isView(a)) {
    assert.ok(ArrayBuffer.isView(b) && a.constructor === b.constructor, where);
    assert.ok(Buffer.from(a.buffer, a.byteOffset, a.byteLength).equals(Buffer.from(b.buffer, b.byteOffset, b.byteLength)), where);
  } else if (a && typeof a === 'object') {
    assert.deepEqual(Object.keys(a).sort(), Object.keys(b).sort(), where);
    for (const key of Object.keys(a)) sameArrays(a[key], b[key], `${where}.${key}`);
  } else {
    assert.ok(Object.is(a, b), `${where}: ${a} != ${b}`);
  }
}

test('worker and main-thread compute give bit-identical arrays', async () => {
  const tile = syntheticTile();
  const info = tileInfo(syntheticManifest);
  const direct = computeTile(tile, info);
  sameArrays(direct, await inWorker(tile, info));
});

test('pilot tile: worker and main-thread compute give bit-identical arrays', {skip: !fs.existsSync(scenes.pilot)}, async () => {
  const scene = load(scenes.pilot);
  const {manifest, tiles, dir} = exportCentred(scene);
  fs.rmSync(dir, {recursive: true, force: true});
  const tile = tiles.reduce((a, b) => (a.buildings.length + a.geography.length > b.buildings.length + b.geography.length ? a : b));
  const info = tileInfo(manifest);
  sameArrays(computeTile(tile, info), await inWorker(tile, info));
});

test('builder: pool size, inline fallback and cancellation', async () => {
  assert.ok(workerCount() >= 1 && workerCount() <= 4);
  const builder = createTileBuilder({manifest: syntheticManifest, workers: 0});
  const result = await builder.build(syntheticTile());
  assert.ok(result.group.isGroup && result.timings.compute >= 0);
  const controller = new AbortController();
  const pending = builder.build(syntheticTile(), {signal: controller.signal});
  controller.abort();
  await assert.rejects(pending, {name: 'AbortError'});
  builder.dispose();
});

test('a version 1 scene builds as one tile in its own frame', () => {
  const tile = wrapV1({
    version: 1, bbox: [25.27, 54.69, 25.28, 54.695], title: 'Test',
    buildings: {features: [{type: 'Feature', id: 'b', geometry: {type: 'Polygon', coordinates: [[[25.274, 54.692], [25.2742, 54.692], [25.2742, 54.6921], [25.274, 54.6921], [25.274, 54.692]]]}, properties: {height_m: 6, height_status: 'Estimated'}}]},
    geography: {features: []},
  });
  assert.equal(tile.v1, true);
  assert.equal(tile.manifest.title, 'Test');
  const shared = createSharedResources(tile.manifest);
  const result = makeTile(computeTile(tile, tileInfo(tile.manifest)), tile, shared);
  assert.deepEqual(result.group.position.toArray(), [0, 0, 0]);
  const box = new THREE.Box3().setFromObject(result.buildingBatches[0]);
  assert.ok(Math.abs(box.getCenter(new THREE.Vector3()).x - (25.2741 - 25.275) * 111320 * Math.cos(54.6925 * Math.PI / 180)) < 0.5);
});

test('profiled ramps maintain their independent levels through a curved crossing', () => {
  const way = (id, coordinates, lifts) => ({
    id, geometry: {type: 'LineString', coordinates},
    properties: {kind: 'bridge', structure: 'centerline', standalone_deck: true,
      deck_profile: coordinates.map((xy, i) => [...xy, lifts[i]])},
  });
  const upper = way('upper', [[0, 0], [.0005, .0005], [.0015, .0005]], [0, 10, 4]);
  const next = way('exit', [[.0015, .0005], [.002, .0005]], [4, 0]);
  const lower = way('lower', [[.0005, 0], [.0005, .0005], [.0005, .001]], [0, 4, 0]);
  const {frame, roadDecks} = computeTile({v1: true, bbox: [-.001,-.001,.003,.003],
    geography: [upper, next, lower]}, {}, {decksOnly: true});
  const height = (id, xy) => roadDecks.get(id)(...frame.project(xy));
  assert.ok(Math.abs(height('upper', [.0005,.0005]) - height('lower', [.0005,.0005]) - 6) < 1e-8);
  assert.equal(height('upper', [.0015,.0005]), height('exit', [.0015,.0005]));
  assert.equal(height('upper', [0,0]), height('exit', [.002,.0005]));
});

test('a built tile does not keep the compute result alive (docs/PERFORMANCE.md 11, R1)', async () => {
  v8.setFlagsFromString('--expose-gc');
  const gc = vm.runInNewContext('gc');
  const tile = syntheticTile();
  const shared = createSharedResources(syntheticManifest);
  let computed = computeTile(tile, shared.info);
  const ref = new WeakRef(computed);
  const result = makeTile(computed, tile, shared);
  computed = null;
  for (let i = 0; i < 3; i++) {
    await new Promise(resolve => setImmediate(resolve));
    gc();
  }
  assert.equal(ref.deref(), undefined);
  // The result's callbacks still work (and keep it alive until here).
  assert.equal(result.buildingBatches[0].userData.featureAt({faceIndex: 0}).id, 'house');
  result.setNight(false);
});

test('measured slopes have a distinct shader cache key under the street lighting material', async () => {
  const {landCoverMaterial} = await import('../src/land-cover.js');
  const cover = {features: []};
  const frame = {originLon: 10, originLat: 20, metresLon: 100000};
  const patch = {bbox: [10, 19.999, 10.001, 20], width: 2, height: 2, rg8: 'gICAgICAgIA=', fade_m: 5};
  const plain = landCoverMaterial(cover);
  const measured = landCoverMaterial(cover, null, null, null, {relief: patch, frame});
  assert.notEqual(plain.customProgramCacheKey(), measured.customProgramCacheKey());
  const shader = {uniforms: {}, vertexShader: '', fragmentShader: '#include <normal_fragment_maps>'};
  measured.onBeforeCompile(shader);
  assert.deepEqual([...shader.uniforms.reliefMap.value.image.data], Array(8).fill(128));
  assert.equal(shader.uniforms.reliefRect.value.x, 0);
  assert.match(shader.fragmentShader, /mat3\(viewMatrix\) \* n/);
  plain.dispose();
  measured.dispose();
});

test('roof stacks on ordinary housing hit the roof in both worker profiles', () => {
  const tile = syntheticTile();
  const house = tile.buildings[0].properties;
  house.fabric = {family: 'panel', roof: 'flat'};
  for (const lean of [false, true]) {
    const info = {...tileInfo(syntheticManifest), lean};
    const vertices = () => computeTile(tile, info).items.reduce((n, item) =>
      n + (item.geometry?.attributes.position.array.length ?? 0) / 3, 0);
    house.roof_plan = {runs: [{kind: 'stacks', axis: [lonLat(1203, 706), lonLat(1217, 706)], width_m: 1.1, rise_m: 0.62}]};
    const withStack = vertices();
    // The same mesh path with a single box instead of a shaft and its cap.
    house.roof_plan.runs[0].kind = 'raised';
    assert.equal(withStack - vertices(), 30);
  }
});
