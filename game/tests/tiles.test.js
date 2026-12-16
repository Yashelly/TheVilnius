import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {LEAF_COST_PER_FILE_BYTE, PARENT_COST_MARGIN, parentCostModel, provisionalCamera,
  createTileManager, estimateBytes, farPlane, heapBytes, HEAP_PER_RENDER_BYTE, HEAP_PER_TREE, legendCounts, mergeFeature, mergeRecord, nearPlane, propsRecord,
  openingTiles, sceneFrame, selectWanted, tileSquare, wrapScene,
} from '../src/tiles.js';
import {releaseAfterUpload, requestFrame} from '../src/gpu-upload.js';
import {PROFILES, drawingHeight} from '../src/device-profile.js';

// A 4 × 4 grid of 500 m tiles around the city origin, bbox exactly covering it.
const origin = [25.255, 54.7];
const metresLon = 111320 * Math.cos(origin[1] * Math.PI / 180);
const lon = x => origin[0] + x / metresLon, lat = z => origin[1] - z / 111132;
const manifest = {
  version: 3, kind: 'city-tiles', origin, tile_size_m: 500,
  bbox: [lon(0), lat(2000), lon(2000), lat(0)],
  tiles: [],
};
for (let column = 0; column < 4; column++) {
  for (let row = 0; row < 4; row++) {
    manifest.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`, props: `props-${column}-${row}.json`});
  }
}

test('scene frame centres the bbox and tiles land on the 500 m grid', () => {
  const frame = sceneFrame(manifest);
  assert.ok(Math.abs(frame.center[0] - 1000) < 1e-6 && Math.abs(frame.center[1] - 1000) < 1e-6);
  const [x, z] = frame.project([lon(1250), lat(250)]);
  assert.ok(Math.abs(x - 250) < 1e-6 && Math.abs(z + 750) < 1e-6);
  tileSquare(frame, manifest.tiles[0]).forEach((value, i) => assert.ok(Math.abs(value - [-1000, -1000, -500, -500][i]) < 1e-6));
});

test('wrapped version 1 scenes keep their geometryFor frame', () => {
  const scene = {version: 1, bbox: [25.27, 54.68, 25.29, 54.70], buildings: {features: [{id: 'a'}]}, landmarks: [{id: 'v'}],
    geography: {features: [{properties: {kind: 'water'}}]}, architecture: [{target: 'a'}]};
  const wrapped = wrapScene(scene);
  const frame = sceneFrame(wrapped);
  assert.deepEqual(frame.center, [0, 0]);
  assert.deepEqual(frame.project([25.28, 54.69]), [0, 0]);
  assert.equal(wrapped.tiles.length, 1);
  assert.equal(wrapped.tiles[0].scene, scene);
  assert.equal(wrapped.tiles[0].render.v1, true);
  assert.equal(wrapped.has_water_or_bridge, true);
  assert.equal(wrapped.has_architecture, true);
  assert.equal(wrapped.buildings, undefined);
  assert.deepEqual(wrapped.landmarks, scene.landmarks);
});

function lookingCamera(position, target, far = 5000) {
  const camera = new THREE.PerspectiveCamera(42, 1, 1, far);
  camera.position.copy(position);
  camera.lookAt(target);
  camera.updateMatrixWorld();
  return camera;
}

test('opening priority includes the slope between camera and landmark, once per tile', () => {
  const shot = {landmark:{lon:lon(750),lat:lat(485),height_m:20},study:{distance:2,bearing:180}};
  assert.deepEqual(openingTiles(sceneFrame(manifest),shot,true),['1,0','1,1']);
  shot.study.bearing=0;
  assert.deepEqual(openingTiles(sceneFrame(manifest),shot,false),['1,0']);
  assert.deepEqual(openingTiles(sceneFrame(manifest),null,false),[]);
});

test('opening reorder stays within the selected leaves and clears after the shot', () => {
  const camera = lookingCamera(new THREE.Vector3(500,200,900),new THREE.Vector3(500,0,-500));
  camera.userData.viewportHeight=1042;
  const manager=createTileManager({manifest,builder:{buildParent(){},prefetch(){}}});
  const get=()=>manager.prefetchFor(camera,new THREE.Vector3(500,0,-500),2700);
  const original=get();
  const leaf=original.filter(key=>!key.startsWith('L')).at(-1);
  assert.ok(leaf && original.indexOf(leaf)>0);
  manager.prioritizeOpening(['9,9',leaf,leaf]);
  assert.deepEqual(get(),[leaf,...original.filter(k=>k!==leaf)]);
  manager.prioritizeOpening([]);
  assert.deepEqual(get(),original);
  manager.dispose();
});

function tileList() {
  const frame = sceneFrame(manifest);
  return manifest.tiles.map(entry => {
    const [x0, z0, x1, z1] = tileSquare(frame, entry);
    return {key: `${entry.column},${entry.row}`, column: entry.column, row: entry.row,
      box: new THREE.Box3(new THREE.Vector3(x0, -50, z0), new THREE.Vector3(x1, 300, z1))};
  });
}

test('wanted set: frustum within the load radius plus one ring around the target, nearest first', () => {
  // Eye level in the north-west tile looking east along row 0.
  const target = new THREE.Vector3(-600, 2, -900);
  const camera = lookingCamera(new THREE.Vector3(-950, 2, -900), target);
  const frustum = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  const keys = selectWanted({tiles: tileList(), frustum, eye: camera.position, target, loadRadius: 5000, targetCell: [0, 0]});
  for (const key of ['0,0', '1,0', '0,1', '1,1', '2,0', '3,0']) assert.ok(keys.includes(key), key);
  assert.ok(!keys.includes('0,3') && !keys.includes('3,3'));
  assert.equal(keys[0], '0,0');
  // The load radius cuts off tiles beyond it.
  const near = selectWanted({tiles: tileList(), frustum, eye: camera.position, target, loadRadius: 1000, targetCell: [0, 0]});
  assert.ok(near.includes('2,0') && !near.includes('3,0'));
  // Required tiles are always wanted.
  const required = selectWanted({tiles: tileList(), frustum, eye: camera.position, target, loadRadius: 700, targetCell: [0, 0], required: ['3,3']});
  assert.ok(required.includes('3,3'));
});

test('depth range follows the camera height and the farthest wanted tile', () => {
  assert.equal(nearPlane(1.6), 0.5);
  assert.equal(nearPlane(1000), 20);
  assert.equal(nearPlane(NaN), 0.5);
  const box = new THREE.Box3(new THREE.Vector3(0, 0, 0), new THREE.Vector3(300, 40, 400));
  const far = farPlane(new THREE.Vector3(0, 40, 0), [box]);
  assert.ok(Math.abs(far - Math.hypot(300, 40, 400) * 1.02) < 1e-6);
  assert.equal(farPlane(new THREE.Vector3(), []), 100);
});

test('properties merge is the inverse of the exporter split', () => {
  const render = {type: 'Feature', id: 'b', geometry: {type: 'Point', coordinates: [1, 2]}, context: true, order: 7,
    properties: {height_m: 12, fabric: {family: 'brick', roof: 'flat'}, finish: {wall_color: '#fff'}}};
  const rest = {properties: {name: 'House', fabric: {context: 'office'}, finish: {source: 'osm'}}};
  const merged = mergeFeature(render, rest);
  assert.equal(merged.context, undefined);
  assert.equal(merged.order, undefined);
  assert.deepEqual(merged.properties, {height_m: 12, fabric: {family: 'brick', roof: 'flat', context: 'office'},
    finish: {wall_color: '#fff', source: 'osm'}, name: 'House'});
  assert.deepEqual(mergeFeature({id: 'x', properties: {a: 1}}, {no_properties: true}), {id: 'x'});
  assert.deepEqual(mergeRecord({target: 't', parts: [1]}, {name: 'Cathedral', sources: ['a']}),
    {target: 't', parts: [1], name: 'Cathedral', sources: ['a']});
  assert.equal(propsRecord({vegetation: {t1: rest}}, 't1'), rest);
  assert.equal(propsRecord({vegetation: {}}, 'missing'), null);
});

test('legend counts sum height status counts over merged bundles', () => {
  assert.deepEqual(legendCounts({metrics: {buildings: {height_status_counts: {Observed: 3, Estimated: 5}}}}), {Observed: 3, Estimated: 5});
  assert.deepEqual(legendCounts({metrics: {a: {buildings: {height_status_counts: {Observed: 1}}}, b: {buildings: {height_status_counts: {Observed: 2, Synthetic: 4}}}}}),
    {Observed: 3, Synthetic: 4});
  assert.equal(legendCounts({}), null);
});

test('memory estimate counts geometry and textures once and skips shared ones', () => {
  const group = new THREE.Group();
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(30), 3));
  const texture = new THREE.DataTexture(new Uint8Array(16 * 16 * 4), 16, 16);
  texture.generateMipmaps = false;
  const material = new THREE.MeshBasicMaterial({map: texture});
  group.add(new THREE.Mesh(geometry, material), new THREE.Mesh(geometry, material));
  assert.equal(estimateBytes(group), 120 + 16 * 16 * 4);
  assert.equal(estimateBytes(group, new Set([material])), 120);
});

test('heap estimate: typed arrays once, both height-mode colour sets, texture data, BVHs, trees and the render file', () => {
  const group = new THREE.Group();
  const geometry = new THREE.BufferGeometry();
  const positions = new Float32Array(3 * 3 * 300);  // 300 triangles: a pick BVH will be built (>= 256)
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const fabric = new THREE.BufferAttribute(new Float32Array(positions.length), 3);
  geometry.setAttribute('color', fabric);
  const height = new THREE.BufferAttribute(new Float32Array(positions.length), 3);
  const texture = new THREE.DataTexture(new Uint8Array(16 * 16 * 4), 16, 16);
  const sharedTexture = new THREE.DataTexture(new Uint8Array(64 * 64 * 4), 64, 64);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({map: texture, alphaMap: sharedTexture}));
  mesh.userData.colorAttributes = {fabric, height};
  const sharedGeometry = new THREE.BufferGeometry();
  sharedGeometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(999), 3));
  group.add(mesh, new THREE.Mesh(geometry, mesh.material), new THREE.Mesh(sharedGeometry, mesh.material));
  const arrays = 3 * positions.byteLength + 16 * 16 * 4;
  const result = {group, selectables: [mesh], counts: {trees: 5}, lightField: {pixels: new Uint8Array(1000)}};
  const shared = new Set([sharedGeometry, sharedTexture]);
  assert.equal(heapBytes(result, {shared, renderBytes: 100}), arrays + 300 * 17 + 1000 + 5 * HEAP_PER_TREE + 100 * HEAP_PER_RENDER_BYTE);
  // A built BVH is measured instead of estimated; released texture data no longer counts.
  geometry.boundsTree = {_roots: [new ArrayBuffer(640)], _indirectBuffer: new Uint32Array(300)};
  texture.image.data = null;
  result.lightField.pixels = null;
  assert.equal(heapBytes(result, {shared}), 3 * positions.byteLength + 640 + 1200 + 5 * HEAP_PER_TREE);
});

test('manager: a tile costs the larger of its GPU and heap estimates', async () => {
  const one = {...manifest, tiles: [{...manifest.tiles[0], file: 'tile-0-0.json', bytes: 1000}]};
  const builder = {build: async () => ({group: new THREE.Group(), bytes: 500, counts: {trees: 0}, dispose() {}})};
  const manager = createTileManager({manifest: one, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
    fetchJson: async () => ({version: 3, column: 0, row: 0, buildings: []})});
  const target = new THREE.Vector3(-750, 0, -750);
  manager.update(lookingCamera(new THREE.Vector3(-750, 500, -400), target, 10000), target, 20000);
  await manager.ready();
  const record = manager.loaded()[0];
  assert.equal(record.gpuBytes, 500);
  assert.equal(record.heapBytes, 1000 * HEAP_PER_RENDER_BYTE);
  assert.equal(manager.stats().bytes, 1000 * HEAP_PER_RENDER_BYTE);
  assert.equal(manager.stats().heapBytes, 1000 * HEAP_PER_RENDER_BYTE);
});

test('releaseAfterUpload drops texture data after a real upload, not after a storage-only allocation', () => {
  const texture = releaseAfterUpload(new THREE.DataTexture(new Uint8Array(4), 1, 1));
  texture.source.dataReady = false;
  texture.onUpdate(texture);
  assert.ok(texture.image.data);
  texture.source.dataReady = true;
  texture.onUpdate(texture);
  assert.equal(texture.image.data, null);
  const plain = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  assert.ok(!plain.onUpdate);
});

test('requestFrame: animation frames while visible, a task while the page is hidden', async () => {
  const saved = {document: globalThis.document, raf: globalThis.requestAnimationFrame, caf: globalThis.cancelAnimationFrame};
  const listeners = [];
  const frames = new Map();
  let nextId = 1;
  globalThis.document = {hidden: false, addEventListener: (type, fn) => listeners.push(fn)};
  globalThis.requestAnimationFrame = fn => { frames.set(nextId, fn); return nextId++; };
  globalThis.cancelAnimationFrame = id => frames.delete(id);
  try {
    const calls = [];
    requestFrame(time => calls.push(['visible', time]));
    await new Promise(resolve => setTimeout(resolve, 5));
    assert.deepEqual(calls, []);  // waits for the frame
    for (const [id, fn] of frames) { frames.delete(id); fn(123); }
    assert.deepEqual(calls, [['visible', 123]]);
    // Requested while visible, then the page is hidden before the frame: runs anyway, once.
    requestFrame(() => calls.push(['hidden later']));
    globalThis.document.hidden = true;
    for (const fn of listeners) fn();
    await new Promise(resolve => setTimeout(resolve, 5));
    assert.equal(frames.size, 0);
    // Requested while hidden: no animation frame at all.
    requestFrame(() => calls.push(['hidden']));
    assert.equal(frames.size, 0);
    await new Promise(resolve => setTimeout(resolve, 5));
    assert.deepEqual(calls.map(call => call[0]), ['visible', 'hidden later', 'hidden']);
  } finally {
    globalThis.document = saved.document;
    globalThis.requestAnimationFrame = saved.raf;
    globalThis.cancelAnimationFrame = saved.caf;
  }
});

// A builder stub: every tile is a 1 MB result; builds resolve when released.
// sizes: {'column,row': MB} built size per tile, also written into the manifest as its render file size (cost / 20).
function harness({budgetBytes = 1024 ** 3, maxFetches = 6, ceilingBytes, onLimited, idleUnloadMs, graceMs = 1500, ceilingGraceMs,
  sizes = null, maxHeavyBuilds, onEvent, startAllowanceBytes, ceilingMode} = {}) {
  const sized = sizes ? {...manifest, tiles: manifest.tiles.map(t => {
    const mb = sizes[`${t.column},${t.row}`] ?? 1;
    return {...t, bytes: mb * 1024 ** 2 / LEAF_COST_PER_FILE_BYTE};
  })} : manifest;
  let time = 0;
  const fetched = [], aborted = [], disposed = [];
  const pending = new Map();
  const fetchJson = (url, signal) => new Promise((resolve, reject) => {
    const file = url.split('/').pop();
    fetched.push(file);
    if (file.startsWith('props-')) { resolve({buildings: {b1: {properties: {name: 'Props name'}}}}); return; }
    pending.set(file, () => resolve({column: 0, row: 0, version: 3, buildings: [{id: file === 'tile-1-1.json' ? 'b1' : file, properties: {}}]}));
    signal?.addEventListener('abort', () => { aborted.push(file); reject(Object.assign(new Error('abort'), {name: 'AbortError'})); });
  });
  const builder = {
    async build(render, {key}) {
      return {group: new THREE.Group(), bytes: (sizes?.[key] ?? 1) * 1024 ** 2, dispose: () => disposed.push(key)};
    },
  };
  const parent = new THREE.Group();
  const manager = createTileManager({manifest: sized, baseUrl: 'http://localhost/generated/x/scene.json', builder, parent,
    budgetBytes, maxFetches, fetchJson, now: () => (time += 1000), graceMs, ceilingBytes, onLimited, idleUnloadMs, ceilingGraceMs,
    maxHeavyBuilds, onEvent, startAllowanceBytes, ceilingMode});
  const flush = () => new Promise(resolve => setTimeout(resolve, 0));
  const release = async files => {
    for (const file of files ?? [...pending.keys()]) { pending.get(file)?.(); pending.delete(file); }
    await flush(); await flush();
  };
  return {manager, fetched, aborted, disposed, pending, release, parent, flush};
}

test('manager fetches nearest first, at most six at a time, and becomes ready when all are built', async () => {
  const h = harness();
  const target = new THREE.Vector3(-250, 0, -250);
  const camera = lookingCamera(new THREE.Vector3(-250, 2500, 1500), target, 10000);
  h.manager.update(camera, target, 20000);
  const wanted = h.manager.wanted().length;
  assert.equal(wanted, 16);
  assert.equal(h.fetched.length, 6);
  assert.equal(h.fetched[0], 'tile-1-1.json');
  let ready = false;
  h.manager.ready().then(() => { ready = true; });
  for (let i = 0; i < 4 && h.pending.size; i++) await h.release();
  assert.equal(h.fetched.filter(f => f.startsWith('tile-')).length, 16);
  assert.ok(ready);
  assert.equal(h.parent.children.length, 16);
  assert.equal(h.manager.stats().loaded, 16);
});

test('a tile that leaves the wanted set before it is built is cancelled', async () => {
  const h = harness();
  const target = new THREE.Vector3(-750, 2, -750);
  const wide = lookingCamera(new THREE.Vector3(-250, 2500, 1500), new THREE.Vector3(-250, 0, -250), 10000);
  h.manager.update(wide, target, 20000);
  assert.equal(h.fetched.length, 6);
  // Now an eye-level camera in the north-west corner looking north-west, out of the grid: only the ring stays.
  const corner = lookingCamera(new THREE.Vector3(-990, 2, -990), new THREE.Vector3(-2000, 2, -2000), 10000);
  h.manager.update(corner, new THREE.Vector3(-990, 2, -990), 20000);
  await h.flush();
  const keep = new Set(h.manager.wanted().map(r => r.entry.file));
  assert.ok(h.aborted.length > 0);
  for (const file of h.aborted) assert.ok(!keep.has(file), file);
  await h.release();
  await h.release();
  for (const record of h.manager.loaded()) assert.ok(keep.has(record.entry.file));
});

test('eviction: least recently wanted first once the estimate exceeds the budget', async () => {
  const h = harness({budgetBytes: 5 * 1024 ** 2});
  const all = lookingCamera(new THREE.Vector3(-250, 2500, 1500), new THREE.Vector3(-250, 0, -250), 10000);
  // Load the ring around the north-west tile (4 tiles), then the ring around the south-east tile.
  const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  h.manager.update(away, nw, 20000);
  await h.release(); await h.release();
  assert.equal(h.manager.stats().loaded, 4);
  const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
  h.manager.update(away2, se, 20000);
  await h.release(); await h.release();
  const stats = h.manager.stats();
  assert.ok(stats.bytes <= 5 * 1024 ** 2, `${stats.bytes}`);
  // The south-east ring is all loaded; north-west tiles were evicted first.
  for (const record of h.manager.wanted()) assert.equal(record.state, 'built');
  assert.equal(h.disposed.length, 3);
  assert.ok(h.disposed.every(key => ['0,0', '0,1', '1,0', '1,1'].includes(key)), h.disposed.join(' '));
  void all;
});

test('ceiling: no tile starts above it, the view still settles, and room comes back when the view moves', async () => {
  let limited = 0;
  const h = harness({budgetBytes: 2 * 1024 ** 2, ceilingBytes: 3 * 1024 ** 2, maxFetches: 1, onLimited: () => limited++});
  const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  let ready = false;
  h.manager.update(away, nw, 20000);
  h.manager.ready().then(() => { ready = true; });
  for (let i = 0; i < 6; i++) { await h.release(); h.manager.update(away, nw, 20000); }
  assert.equal(h.manager.stats().loaded, 3);
  assert.equal(h.manager.wanted().length, 4);
  assert.equal(limited, 1);
  assert.equal(h.manager.heldBack(), true);
  await h.flush();
  assert.ok(ready, 'a tile held back by the ceiling does not block readiness');
  const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
  for (let i = 0; i < 8; i++) { h.manager.update(away2, se, 20000); await h.release(); }
  const southEast = h.manager.wanted().filter(r => r.state === 'built').length;
  assert.ok(southEast >= 2, `${southEast}`);
  assert.ok(h.manager.stats().bytes <= 3 * 1024 ** 2);
  assert.ok(h.disposed.every(key => ['0,0', '0,1', '1,0', '1,1'].includes(key)), h.disposed.join(' '));
});

test('opening terrain can settle when the phone ceiling leaves wanted tiles idle', async () => {
  const h = harness({budgetBytes: 2 * 1024 ** 2, ceilingBytes: 3 * 1024 ** 2, maxFetches: 1});
  const target = new THREE.Vector3(-750, 0, -750);
  const camera = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  h.manager.update(camera, target, 20000);
  const opening = h.manager.wanted().map(record => record.key);
  h.manager.pin(opening);
  let settled = false;
  h.manager.whenBuilt(opening).then(() => { settled = true; });
  for (let built = 0; built < 3; built++) {
    await h.flush();
    assert.equal(h.manager.stats().loaded, built);
    assert.equal(h.pending.size, 1);
    assert.equal(settled, false, 'still waits for the admitted tile and ordinary queued work');
    await h.release();
  }
  assert.equal(h.manager.stats().loaded, 3);
  assert.equal(h.pending.size, 0);
  assert.equal(h.manager.heldBack(), true);
  assert.equal(settled, true);
});

test('at the ceiling, hidden tiles past a short floor make room for wanted ones before their grace ends', async () => {
  for (const ceilingGraceMs of [1500, 1e9]) {
    const h = harness({budgetBytes: 1024 ** 2, ceilingBytes: 4 * 1024 ** 2, maxFetches: 1, graceMs: 1e9, ceilingGraceMs});
    const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
    const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
    for (let i = 0; i < 6; i++) { h.manager.update(away, nw, 20000); await h.release(); }
    assert.equal(h.manager.stats().loaded, 4);
    const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
    for (let i = 0; i < 8; i++) { h.manager.update(away2, se, 20000); await h.release(); }
    const southEast = h.manager.wanted().filter(r => r.state === 'built').length;
    if (ceilingGraceMs === 1500) {
      assert.equal(southEast, 4, 'the place the camera came to fills');
      assert.ok(h.manager.stats().bytes <= 4 * 1024 ** 2);
    } else assert.equal(southEast, 0, 'without the floor the grace period holds the ceiling');
  }
});

test("ceiling 'own': a pending tile counts at its own predicted cost, so a heavy one waits for room", async () => {
  // The north-west ring: three 1 MB tiles and one of 40 MB. Ceiling 30 MB: at the mean cost the heavy tile would
  // start beside them; at its own cost it never fits and is held back, and nothing else is starved behind it.
  const events = [];
  const h = harness({budgetBytes: 20 * 1024 ** 2, ceilingBytes: 30 * 1024 ** 2, maxFetches: 6, ceilingMode: 'own',
    sizes: {'0,0': 1, '0,1': 1, '1,0': 1, '1,1': 40}, onEvent: e => events.push(e)});
  const nw = new THREE.Vector3(-750, 0, -750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  for (let i = 0; i < 6; i++) { h.manager.update(away, nw, 20000); await h.release(); }
  const heavy = h.manager.wanted().find(r => r.key === '1,1');
  assert.equal(heavy.state, 'idle');
  assert.ok(h.manager.heldBack());
  assert.ok(h.manager.stats().bytes <= 30 * 1024 ** 2);
  const held = events.find(e => e.type === 'held');
  assert.equal(held.key, '1,1');
  assert.equal(Math.round(held.predicted / 1024 ** 2), 40);
  assert.ok(events.filter(e => e.type === 'built').length >= 1);
});

test('ceiling: the start allowance lets a tile overshoot the ceiling by that much, no more', async () => {
  for (const [allowance, starts] of [[15, true], [5, false]]) {
    const h = harness({budgetBytes: 20 * 1024 ** 2, ceilingBytes: 30 * 1024 ** 2, maxFetches: 6, startAllowanceBytes: allowance * 1024 ** 2, ceilingMode: 'own',
      sizes: {'0,0': 1, '0,1': 1, '1,0': 1, '1,1': 40}});
    const nw = new THREE.Vector3(-750, 0, -750);
    const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
    for (let i = 0; i < 6; i++) { h.manager.update(away, nw, 20000); await h.release(); }
    // Three 1 MB tiles built: 3 + 40 = 43 MB against 30 MB plus the allowance.
    assert.equal(h.manager.wanted().find(r => r.key === '1,1').state === 'built', starts, `allowance ${allowance} MB`);
  }
});

test("ceiling 'mean' (the default): the heavy tile starts while the load is below the ceiling, as before", async () => {
  const h = harness({budgetBytes: 20 * 1024 ** 2, ceilingBytes: 30 * 1024 ** 2, maxFetches: 6,
    sizes: {'0,0': 1, '0,1': 1, '1,0': 1, '1,1': 40}});
  const nw = new THREE.Vector3(-750, 0, -750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  for (let i = 0; i < 6; i++) { h.manager.update(away, nw, 20000); await h.release(); }
  assert.equal(h.manager.wanted().find(r => r.key === '1,1').state, 'built');
});

test('maxHeavyBuilds: one heavy tile builds at a time, light ones go beside it', async () => {
  const sizes = {};
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) sizes[`${c},${r}`] = (c + r) % 2 ? 30 : 2;
  const h = harness({sizes, maxHeavyBuilds: 1, maxFetches: 6});
  const target = new THREE.Vector3(-250, 0, -250);
  const camera = lookingCamera(new THREE.Vector3(-250, 2500, 1500), target, 10000);
  h.manager.update(camera, target, 20000);
  const heavyInFlight = () => h.manager.wanted().filter(r => r.state !== 'idle' && r.state !== 'built' && sizes[r.key] === 30).length;
  assert.equal(heavyInFlight(), 1);
  assert.equal(h.fetched.length, 6, 'light tiles fill the other fetch slots');
  for (let i = 0; i < 20 && h.pending.size; i++) { await h.release(); h.manager.update(camera, target, 20000); assert.ok(heavyInFlight() <= 1); }
  assert.equal(h.manager.stats().loaded, 16);
  const free = harness({sizes, maxFetches: 6});
  free.manager.update(camera, target, 20000);
  assert.ok(free.manager.wanted().filter(r => r.state !== 'idle' && sizes[r.key] === 30).length > 1, 'no cap without the option');
});

test('a rebuilt tile is predicted at what it cost the last time', async () => {
  const events = [];
  const h = harness({sizes: {'0,0': 7, '0,1': 7, '1,0': 7, '1,1': 7}, budgetBytes: 1, onEvent: e => events.push(e)});
  const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
  h.manager.update(away, nw, 20000); await h.release(); await h.release();
  for (let i = 0; i < 6; i++) { h.manager.update(away2, se, 20000); await h.release(); }
  assert.ok(events.some(e => e.type === 'unload' && e.key === '0,0'));
  h.manager.update(away, nw, 20000);
  const restart = events.filter(e => e.type === 'start' && e.key === '0,0').at(-1);
  assert.equal(restart.predicted, 7 * 1024 ** 2);
});

test('idle unload: a tile unwanted for idleUnloadMs goes under the budget; without it the tile stays', async () => {
  for (const idleUnloadMs of [60000, undefined]) {
    const h = harness({idleUnloadMs});
    const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
    const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
    h.manager.update(away, nw, 20000);
    await h.release(); await h.release();
    const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
    h.manager.update(away2, se, 20000);
    await h.release(); await h.release();
    const leftBehind = () => h.manager.loaded().filter(r => !r.wanted).length;
    assert.equal(leftBehind(), 4, 'kept within the idle time');
    for (let i = 0; i < 40; i++) h.manager.update(away2, se, 20000);   // the test clock advances 1 s per read
    assert.equal(leftBehind(), idleUnloadMs ? 0 : 4);
    assert.equal(h.manager.releaseDue(), false);
  }
});

test('unload distance is 1.3 times the load distance', async () => {
  const h = harness();
  const nw = new THREE.Vector3(-750, 0, -750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  h.manager.update(away, nw, 300);
  await h.release(); await h.release();
  const se = new THREE.Vector3(750, 0, 750);
  const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
  h.manager.update(away2, se, 300);
  // Tile 0,0 is about 1,600 m from the eye: beyond 1.3 × 300 m, so it is unloaded without memory pressure.
  assert.ok(h.disposed.includes('0,0'));
});

test('inspector details merge the props file, fetched once per tile', async () => {
  const h = harness();
  const target = new THREE.Vector3(-250, 0, -250);
  const camera = lookingCamera(new THREE.Vector3(-250, 2, -250), new THREE.Vector3(-250, 2, -5000), 10000);
  h.manager.update(camera, target, 100);
  await h.release(); await h.release();
  const feature = {id: 'b1', properties: {height_m: 9}};
  assert.equal(h.manager.detailsNow(feature), null);
  const full = await h.manager.details(feature);
  assert.deepEqual(full.feature.properties, {height_m: 9, name: 'Props name'});
  assert.deepEqual(h.manager.detailsNow(feature).feature.properties, {height_m: 9, name: 'Props name'});
  await h.manager.details(feature);
  assert.equal(h.fetched.filter(f => f.startsWith('props-')).length, 1);
});

test('ordered manager attaches tiles in the order their loads started, whatever order builds finish in', async () => {
  const resolvers = [];
  const builder = {build: () => new Promise(resolve => resolvers.push(() => resolve({group: new THREE.Group(), bytes: 1, dispose() {}})))};
  const order = [];
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(), ordered: true,
    fetchJson: async () => ({version: 3}), onChange: event => event.type === 'added' && order.push(event.record.key)});
  const target = new THREE.Vector3(-250, 0, -250);
  manager.update(lookingCamera(new THREE.Vector3(-250, 2500, 1500), target, 10000), target, 20000);
  const started = manager.wanted().map(r => r.key);
  for (let i = 0; i < 6; i++) await new Promise(r => setTimeout(r, 0));
  // Finish the builds in reverse order of their start.
  while (resolvers.length) {
    for (const done of resolvers.splice(0).reverse()) done();
    for (let i = 0; i < 6; i++) await new Promise(r => setTimeout(r, 0));
  }
  assert.equal(order.length, 16);
  assert.deepEqual(order, started);
});

test('model elevation: the grid lookup picks the same tile as a scan of the loaded tiles, edges and overlaps included', async () => {
  const {createTileModel, sceneFrame: frameOf} = await import('../src/tiles.js');
  const manifest = {version: 3, origin: [25.25, 54.7], tile_size_m: 500, bbox: [25.2, 54.68, 25.3, 54.72], tiles: []};
  const frame = frameOf(manifest);
  const size = 500, [cx, cz] = frame.center;
  const square = (c, r, span = 1) => [c * size - cx, r * size - cz, (c + span) * size - cx, (r + span) * size - cz];
  // Leaves, then parents covering some of them (loaded() order: leaves first), as the manager keeps them.
  const records = [];
  for (const [c, r] of [[0, 0], [1, 0], [0, 1], [3, 3], [-2, 1]]) records.push({square: square(c, r), result: {elevation: () => `leaf ${c},${r}`}});
  records.push({square: square(0, 0, 2), result: {elevation: () => 'L1 0,0'}});
  records.push({square: square(2, 2, 4), result: {elevation: () => 'L2 2,2'}});
  const model = createTileModel({frame, loaded: () => records, pickable: () => [], records: new Map()}, manifest);
  const scan = (x, z) => {
    let best = null, distance = Infinity;
    for (const record of records) {
      const [x0, z0, x1, z1] = record.square;
      const d = Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(z0 - z, 0, z - z1));
      if (d < distance) { distance = d; best = record; }
      if (d === 0) break;
    }
    return best.result.elevation(x, z);
  };
  const points = [];
  for (let c = -3; c <= 7; c++) for (let r = -3; r <= 7; r++) {
    for (const [fx, fz] of [[0, 0], [0.5, 0.5], [1, 0.3], [0.999999, 0], [0.25, 1]]) points.push([(c + fx) * size - cx, (r + fz) * size - cz]);
  }
  for (let i = 0; i < 500; i++) points.push([(Math.random() * 12 - 4) * size - cx, (Math.random() * 12 - 4) * size - cz]);
  for (const [x, z] of points) assert.equal(model.elevation(x, z), scan(x, z), `at ${x}, ${z}`);
});

test('model elevation snapshot keeps its terrain after opening tiles are evicted and rebuilt', async () => {
  const {createTileModel, sceneFrame: frameOf} = await import('../src/tiles.js');
  const manifest = {version: 3, origin: [25.25, 54.7], tile_size_m: 500, bbox: [25.2, 54.68, 25.3, 54.72], tiles: []};
  const frame = frameOf(manifest);
  const [x, z] = frame.center.map(axis => -axis);
  const record = {square: [x, z, x + 500, z + 500], result: {elevation: () => 17}};
  let loaded = [record];
  const model = createTileModel({frame, loaded: () => loaded}, manifest);
  model.setBaseElevation(() => 8);
  const opening = model.elevationSnapshot();
  record.result = null;
  loaded = [];
  model.setBaseElevation(() => 9);
  assert.equal(opening(x + 250, z + 250), 17);
  assert.equal(opening(x + 750, z + 250), 8);
  assert.equal(model.elevation(x + 250, z + 250), 9);
  record.result = {elevation: () => 23};
  loaded = [record];
  assert.equal(opening(x + 250, z + 250), 17);
  assert.equal(model.elevation(x + 250, z + 250), 23);
});

// A drawn stand-in gives way only when every wanted tile under it is ready. At the ceiling, the last of them waited
// for room the stand-ins held, until the camera moved (REPORT.md section 20). releaseStandIns lets a tile under a
// drawn stand-in start past the ceiling, one at a time, within the overflow allowance.
test('tiles under a drawn stand-in start past the ceiling, so the stand-in gives way', async () => {
  const origin = [25.255, 54.7];
  const metresLon = 111320 * Math.cos(origin[1] * Math.PI / 180);
  const lon = x => origin[0] + x / metresLon, lat = z => origin[1] - z / 111132;
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(2000), lon(2000), lat(0)], tiles: []};
  for (let column = 0; column < 4; column++) for (let row = 0; row < 4; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`});
  }
  const MB = 1024 ** 2;
  const flush = () => new Promise(resolve => setTimeout(resolve, 0));
  const view = (position, target, height) => {
    const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
    camera.userData.viewportHeight = height;
    camera.position.set(...position);
    camera.lookAt(...target);
    camera.updateMatrixWorld(true);
    return camera;
  };
  async function walk(releaseStandIns) {
    const builder = {
      async build() { return {group: new THREE.Group(), bytes: 20 * MB, dispose() {}}; },
      async buildParent() { return {group: new THREE.Group(), bytes: 60 * MB, dispose() {}}; },
    };
    let time = 0;
    const events = [];
    const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
      fetchJson: async () => ({version: 3, buildings: []}), now: () => (time += 10), budgetBytes: 160 * MB, ceilingBytes: 220 * MB,
      graceMs: 1e9, idleUnloadMs: 1e9, releaseStandIns, keepRecentSelections: false, onEvent: event => events.push(event)});
    const far = view([1000, 60000, 60000], [1000, 0, 1000], 200);
    for (let i = 0; i < 6; i++) { manager.update(far, new THREE.Vector3(1000, 0, 1000), 1e6); await flush(); }
    assert.equal(manager.loaded().filter(record => record.displayed).length, 4);
    const near = view([250, 400, 900], [250, 0, 250], 1000);
    for (let i = 0; i < 60; i++) { manager.update(near, new THREE.Vector3(250, 0, 250), 1e6); await flush(); }
    const leaves = manager.wanted().filter(record => !record.entry.parent);
    return {manager, leaves, events, drawn: manager.loaded().filter(record => record.displayed && !record.wanted).map(record => record.key)};
  }
  const before = await walk(false);
  assert.ok(before.leaves.some(record => record.state === 'idle'));
  assert.equal(before.drawn.length, 2);              // the two stand-ins stay, whatever the wait
  const after = await walk(true);
  assert.ok(after.leaves.every(record => record.displayed));
  assert.deepEqual(after.drawn, []);
  assert.ok(after.events.some(event => event.type === 'start' && event.releases));
  // Wanted tiles alone stay within the overflow allowance over the ceiling (220 + 60 MB).
  const wanted = after.manager.wanted().reduce((sum, record) => sum + record.bytes, 0);
  assert.ok(wanted <= 280 * MB, `${wanted / MB} MB`);
});

// The opening tiles are chosen by a provisional camera before the viewer exists (prime, startDownloads). It must
// select at the game camera's pixel scale: chosen at innerHeight × devicePixelRatio, a 3× phone on `low` (pixel
// ratio capped at 1.5) took leaves where the game takes their parents, and built the same ground again as
// parents seconds later in every load (REPORT.md section 26).
test('the opening selection uses the game camera pixel scale, so a phone does not build its ground twice', async () => {
  const origin = [25.255, 54.7];
  const metresLon = 111320 * Math.cos(origin[1] * Math.PI / 180);
  const lon = x => origin[0] + x / metresLon, lat = z => origin[1] - z / 111132;
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(2000), lon(2000), lat(0)], tiles: []};
  for (let column = 0; column < 4; column++) for (let row = 0; row < 4; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`});
  }
  const select = camera => {
    const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', parent: new THREE.Group(),
      builder: {async build() { return {group: new THREE.Group(), bytes: 1, dispose() {}}; }, async buildParent() { return {group: new THREE.Group(), bytes: 1, dispose() {}}; }},
      fetchJson: () => new Promise(() => {})});
    manager.update(camera, new THREE.Vector3(1000, 0, 1000), 1e6);
    return manager.wanted().map(record => record.key).sort().join(' ');
  };
  const css = 746, dpr = 3, height = drawingHeight(PROFILES.low, css, dpr);
  assert.equal(height, 1119);
  const saved = {innerHeight: globalThis.innerHeight, devicePixelRatio: globalThis.devicePixelRatio};
  Object.assign(globalThis, {innerHeight: css, devicePixelRatio: dpr});
  try {
    let compared = 0;
    for (let distance = 600; distance <= 8000; distance += 200) {
      const view = {target: [1000, 0, 1000], position: [1000, distance * 0.8, 1000 + distance * 0.6]};
      const game = provisionalCamera(420 / css, view).camera;
      game.userData.viewportHeight = height;
      const opening = provisionalCamera(420 / css, {...view, viewportHeight: height}).camera;
      assert.equal(select(opening), select(game), `opening and game selections differ at ${distance} m`);
      // Without the drawing height the provisional camera falls back to innerHeight × devicePixelRatio.
      if (select(provisionalCamera(420 / css, view).camera) !== select(game)) compared++;
    }
    assert.ok(compared > 0, 'the fallback height should choose other tiles somewhere, or this test checks nothing');
  } finally {
    Object.assign(globalThis, saved);
  }
});

// A runtime parent merge in a worker runs to its end whatever the signal says (tile-build.js). Cancelling it when
// the parent stopped being wanted dropped the result, and the same parent was merged again when it was wanted
// seconds later: three starts of L1:2,1 in 7 s before the 102 s kill (REPORT.md section 29). A posted merge is no
// longer cancelled, its result is kept, and never more than one merge is alive at once.
test('a parent merge already in a worker is kept, not cancelled and merged again', async () => {
  const origin = [25.255, 54.7];
  const metresLon = 111320 * Math.cos(origin[1] * Math.PI / 180);
  const lon = x => origin[0] + x / metresLon, lat = z => origin[1] - z / 111132;
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(2000), lon(2000), lat(0)], tiles: []};
  for (let column = 0; column < 4; column++) for (let row = 0; row < 4; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`});
  }
  const MB = 1024 ** 2;
  let alive = 0, maxAlive = 0;
  const merges = [], events = [];
  const builder = {
    async build() { return {group: new THREE.Group(), bytes: 5 * MB, dispose() {}}; },
    buildParent(spec, {signal, onPosted} = {}) {
      const key = `L${spec.level}:${spec.column},${spec.row}`;
      merges.push(key);
      alive++; maxAlive = Math.max(maxAlive, alive);
      onPosted?.();
      return new Promise((resolve, reject) => setTimeout(() => {
        alive--;
        if (signal?.aborted) reject(Object.assign(new Error('abort'), {name: 'AbortError'}));
        else resolve({group: new THREE.Group(), bytes: 30 * MB, dispose() {}});
      }, 60));
    },
  };
  const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
    fetchJson: async () => ({version: 3, buildings: []}), budgetBytes: 220 * MB, ceilingBytes: 320 * MB, maxParentBuilds: 1,
    graceMs: 1e9, idleUnloadMs: 1e9, onEvent: event => events.push(event)});
  const view = (position, target, height) => {
    const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
    camera.userData.viewportHeight = height;
    camera.position.set(...position);
    camera.lookAt(...target);
    camera.updateMatrixWorld(true);
    return camera;
  };
  const far = view([1000, 60000, 60000], [1000, 0, 1000], 200), near = view([250, 400, 900], [250, 0, 250], 1000);
  for (let i = 0; i < 30; i++) {
    manager.update(i % 3 === 2 ? near : far, new THREE.Vector3(1000, 0, 1000), 1e6);
    await new Promise(resolve => setTimeout(resolve, 15));
  }
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.equal(maxAlive, 1, 'no more than one runtime-parent merge alive at once');
  const counts = merges.reduce((map, key) => map.set(key, (map.get(key) ?? 0) + 1), new Map());
  assert.ok([...counts.values()].every(n => n === 1), `a parent merged again: ${[...counts].join(' ')}`);
  assert.ok(!events.some(event => event.type === 'cancel'), 'a posted merge is not cancelled');
});

// At the ceiling a held tile gets room from hidden tiles nobody wants. A tile wanted a moment ago is not one of
// them: a camera dragged back and forth unloaded leaves 0.1–2 s before they were wanted again (REPORT.md section
// 30). It goes once it has been unwanted for 6 s.
test('a tile wanted in the last seconds is not evicted to make room, and goes after six seconds', async () => {
  let time = 0;
  const unloads = [];
  const builder = {async build() { return {group: new THREE.Group(), bytes: 1024 ** 2, dispose() {}}; }};
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/generated/x/scene.json', builder, parent: new THREE.Group(),
    budgetBytes: 1024 ** 2, ceilingBytes: 4 * 1024 ** 2, maxFetches: 1, now: () => time, graceMs: 1e9,
    fetchJson: async () => ({version: 3, buildings: []}), onEvent: event => { if (event.type === 'unload') unloads.push(event.key); }});
  const flush = async () => { for (let i = 0; i < 6; i++) await new Promise(resolve => setTimeout(resolve, 0)); };
  const nw = new THREE.Vector3(-750, 0, -750), se = new THREE.Vector3(750, 0, 750);
  const away = lookingCamera(new THREE.Vector3(-750, 2, -750), new THREE.Vector3(-750, 2, -5000), 10000);
  const away2 = lookingCamera(new THREE.Vector3(750, 2, 750), new THREE.Vector3(750, 2, 5000), 10000);
  for (let i = 0; i < 8; i++) { time += 100; manager.update(away, nw, 20000); await flush(); }
  assert.equal(manager.stats().loaded, 4);
  for (let i = 0; i < 8; i++) { time += 250; manager.update(away2, se, 20000); await flush(); }
  assert.deepEqual(unloads, [], 'tiles wanted 2 s ago are kept');
  for (let i = 0; i < 8; i++) { time += 1000; manager.update(away2, se, 20000); await flush(); }
  assert.ok(unloads.length > 0, 'after 6 s the held tiles get their room');
  assert.ok(manager.wanted().filter(record => record.state === 'built').length > 0);
});

// REPORT.md section 35: the unbuilt box (-200 to 500 m) of a tile beside the camera touched the view while its built
// box did not, so a still camera built, dropped and rebuilt it every few seconds.
test('an unloaded tile keeps the box it was built with, so a still camera does not rebuild it', async () => {
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(1000), lon(1000), lat(0)], tiles: []};
  for (let column = 0; column < 2; column++) for (let row = 0; row < 2; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)], file: `t-${column}-${row}.json`});
  }
  const MB = 1024 ** 2;
  const builder = {async build() { return {group: new THREE.Group(), bytes: 5 * MB, bounds: new THREE.Box3(new THREE.Vector3(-500, 0, -500), new THREE.Vector3(0, 40, 0)), dispose() {}}; }};
  const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(), hlod: false,
    fetchJson: async () => ({version: 3, buildings: []}), unloadFactor: 1});
  const record = manager.records.get('0,0');
  const unbuilt = record.box.max.y;
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e5);
  camera.position.set(-250, 30, -250); camera.lookAt(-250, 0, -260); camera.updateMatrixWorld(true);
  manager.update(camera, new THREE.Vector3(-250, 0, -260), 2000);
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(record.state, 'built');
  // Far away: unloaded by distance.
  const away = new THREE.PerspectiveCamera(42, 1, 1, 1e5);
  away.position.set(50000, 30, 50000); away.lookAt(50000, 0, 50100); away.updateMatrixWorld(true);
  manager.update(away, new THREE.Vector3(50000, 0, 50100), 100);
  manager.evict?.();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(record.state, 'idle');
  assert.ok(record.box.max.y < unbuilt, `${record.box.max.y} < ${unbuilt}`);
  assert.equal(record.box.max.y, 40);
});

// The kept box still covers the tile's whole square: a camera coming from the other side picks the tile up again.
test('a tile with a kept built box is wanted again from the opposite side', async () => {
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(1000), lon(1000), lat(0)], tiles: []};
  for (let column = 0; column < 2; column++) for (let row = 0; row < 2; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)], file: `t-${column}-${row}.json`});
  }
  const MB = 1024 ** 2;
  // The built content covers only one corner of the square.
  const builder = {async build() { return {group: new THREE.Group(), bytes: 5 * MB, bounds: new THREE.Box3(new THREE.Vector3(-500, 0, -500), new THREE.Vector3(-400, 40, -400)), dispose() {}}; }};
  const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(), hlod: false,
    fetchJson: async () => ({version: 3, buildings: []}), unloadFactor: 1});
  const record = manager.records.get('0,0');
  const look = (position, target) => {
    const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e5);
    camera.position.set(...position); camera.lookAt(...target); camera.updateMatrixWorld(true);
    return camera;
  };
  manager.update(look([-450, 30, -450], [-450, 0, -460]), new THREE.Vector3(-450, 0, -460), 2000);
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(record.state, 'built');
  manager.update(look([50000, 30, 50000], [50000, 0, 50100]), new THREE.Vector3(50000, 0, 50100), 100);
  manager.evict?.();
  await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(record.state, 'idle');
  assert.deepEqual([record.box.min.x, record.box.min.z, record.box.max.x, record.box.max.z], [record.square[0], record.square[1], record.square[2], record.square[3]]);
  // From the far corner, looking at the empty part of the square only.
  manager.update(look([-60, 30, -60], [-120, 0, -120]), new THREE.Vector3(-100, 0, -100), 2000);
  assert.ok(record.wanted, 'wanted from the other side');
});

// REPORT.md section 35: a parent's cost is predicted from its level's measured envelope (a fixed part plus a part
// per leaf file byte), not leaves' files × 12, and the ceiling still holds with several far parents wanted at once.
test('parents are predicted per level, the ceiling holds with four far parents wanted, and a still camera rebuilds nothing', async () => {
  const MB = 1024 ** 2;
  const grid = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(4000), lon(4000), lat(0)], tiles: []};
  for (let column = 0; column < 8; column++) for (let row = 0; row < 8; row++) {
    grid.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`, bytes: 0.25 * MB});
  }
  const flush = () => new Promise(resolve => setTimeout(resolve, 0));
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
  camera.userData.viewportHeight = 200;
  camera.position.set(2000, 30000, 30000); camera.lookAt(2000, 0, 2000); camera.updateMatrixWorld(true);
  const target = new THREE.Vector3(2000, 0, 2000);
  async function run(parentCost, parentMB) {
    const builder = {
      async build() { return {group: new THREE.Group(), bytes: 5 * MB, dispose() {}}; },
      async buildParent() { await flush(); return {group: new THREE.Group(), bytes: parentMB * MB, dispose() {}}; },
    };
    let time = 0;
    const events = [];
    const manager = createTileManager({manifest: grid, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
      fetchJson: async () => ({version: 3, buildings: []}), now: () => (time += 10), budgetBytes: 220 * MB, ceilingBytes: 320 * MB,
      startAllowanceBytes: 40 * MB, maxParentLevel: 2, maxParentBuilds: 1, maxHeavyBuilds: 1, graceMs: 1e9, idleUnloadMs: 1e9,
      parentCost, onEvent: event => events.push(event)});
    let peak = 0;
    for (let i = 0; i < 80; i++) { manager.update(camera, target, 1e6); await flush(); peak = Math.max(peak, manager.totalBytes()); }
    const rebuilt = manager.stats().rebuilt, built = manager.stats().built;
    for (let i = 0; i < 80; i++) { manager.update(camera, target, 1e6); await flush(); peak = Math.max(peak, manager.totalBytes()); }
    const parents = [...manager.records.values()].filter(record => record.entry.parent && record.level === 2);
    return {manager, events, peak, parents, still: manager.stats().rebuilt - rebuilt, stillBuilt: manager.stats().built - built};
  }
  // Four L2 parents of 16 leaves, 4 MB of files each: the envelope with its margin, 70.5 MB.
  const files = 16 * 0.25 * MB;
  const expected = parentCostModel(2, files) * PARENT_COST_MARGIN;
  const level = await run('level', 40);
  assert.equal(level.parents.length, 4);
  assert.ok(level.parents.every(record => record.wanted), 'all four far parents wanted at once');
  const starts = level.events.filter(event => event.type === 'start' && event.key.startsWith('L2:'));
  assert.ok(Math.abs(starts[0].predicted - expected) < 1, `${starts[0].predicted / MB} MB, expected ${expected / MB}`);
  // At 40 MB each, measured below the envelope: the next starts keep the envelope (the scale never goes under 1).
  assert.ok(starts.every(event => Math.abs(event.predicted - expected) < 1));
  // The ceiling holds: no start above ceiling + allowance at its own cost, and never two merges at once.
  for (const event of starts) assert.ok(event.total + event.pending + event.predicted <= 360 * MB + 1, JSON.stringify(event));
  assert.ok(level.peak <= 360 * MB, `${level.peak / MB} MB`);
  assert.equal(level.still, 0);
  assert.equal(level.stillBuilt, 0);
  // Measured above the envelope (another device): later predictions scale up by the measured ratio.
  const heavy = await run('level', 240);
  const heavyStarts = heavy.events.filter(event => event.type === 'start' && event.key.startsWith('L2:'));
  // The first L2 is measured at 240 MB, 4.3 times its envelope: the next ones are predicted at 300 MB and wait.
  assert.equal(heavyStarts.length, 1, JSON.stringify(heavyStarts));
  const held = heavy.events.filter(event => event.type === 'held' && event.key.startsWith('L2:'));
  assert.ok(held.length > 0 && held.every(event => event.predicted > 4 * expected), JSON.stringify(held.slice(0, 2)));
  assert.ok(heavy.peak <= 360 * MB, `${heavy.peak / MB} MB`);
  assert.equal(heavy.still, 0);
  // The former flat estimate, to compare: leaves' files × 12, 48 MB.
  const flat = await run('flat', 40);
  const flatStarts = flat.events.filter(event => event.type === 'start' && event.key.startsWith('L2:'));
  assert.ok(Math.abs(flatStarts[0].predicted - files * 12) < 1);
});

test('a stopped camera gets one wake-up at the budget deadline without releasing visible or pinned tiles', async () => {
  let time = 0;
  const MB = 1024 ** 2;
  const builder = {async build() { return {group: new THREE.Group(), bytes: MB, dispose() {}}; }};
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/', builder, parent: new THREE.Group(),
    now: () => time, budgetBytes: 4 * MB, graceMs: 10000, idleUnloadMs: 120000,
    fetchJson: async () => ({version: 3, buildings: []})});
  const move = async sign => {
    const camera = lookingCamera(new THREE.Vector3(sign*750, 2, sign*750), new THREE.Vector3(sign*750, 2, sign*5000), 10000);
    manager.update(camera, new THREE.Vector3(sign*750, 0, sign*750), 20000);
    await manager.ready();
  };
  await move(-1);
  const pin = manager.loaded()[0].key;
  manager.pin([pin]);
  time = 100;
  await move(1);
  assert.ok(manager.overBudget());
  time = 9999;
  assert.equal(manager.releaseDue(), false);
  time = 10001;
  assert.equal(manager.releaseDue(), true);
  await move(1);
  assert.ok(manager.loaded().every(r => r.wanted || r.key === pin));
  assert.equal(manager.records.get(pin).state, 'built');
  assert.equal(manager.releaseDue(), false);
  manager.unpin();
  await move(1);
  assert.equal(manager.overBudget(), false);
  assert.equal(manager.releaseDue(), false);
  manager.dispose();
});

test('phone selection avoids a temporary parent when mapped content crosses the detail threshold', () => {
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 5000);
  camera.userData.viewportHeight = 1042; // L1 threshold is about 679 m.
  const target = new THREE.Vector3(500, 0, -500);
  camera.position.set(500, 200, 900);
  camera.lookAt(target);
  camera.updateMatrixWorld(true);
  function select(bounds, ceilingBytes = 320 * 1048576) {
    const tiles = manifest.tiles.map(t => t.column === 3 && t.row === 1 ? {...t, content_bounds: bounds} : t);
    const manager = createTileManager({manifest: {...manifest, tiles}, ceilingBytes,
      builder: {buildParent() {}, prefetch() {}}});
    const keys = () => manager.prefetchFor(camera, target, 2700);
    return {keys, record: manager.records.get('L1:1,0')};
  }
  // 900 m to the square, but just 500 m horizontally to the mapped road.
  const road = [lon(1500), lat(1400), lon(1700), lat(900)];
  const {keys, record} = select(road);
  assert.ok(keys().includes('3,1'));
  assert.ok(!keys().includes('L1:1,0'));
  assert.ok(Math.abs(record.box.max.z) < 1e-6, 'the frustum box stays on the tile grid');
  record.builtBefore = true;
  assert.ok(keys().includes('L1:1,0'), 'a measured box supersedes the prediction');
  assert.ok(select(road, Infinity).keys().includes('L1:1,0'), 'desktop selection stays unchanged');
  for (const bounds of [null, [0, NaN, 1, 2], [lon(1500), lat(990), lon(1700), lat(900)]]) {
    assert.ok(select(bounds).keys().includes('L1:1,0'));
  }
});

test('a skipped parent outside the view still admits a measured child crossing the grid', () => {
  const tiles = manifest.tiles.map(t => t.column === 3 && t.row === 1
    ? {...t, content_bounds: [lon(1500), lat(1400), lon(1700), lat(900)]} : t);
  const manager = createTileManager({manifest: {...manifest, tiles}, ceilingBytes: 320 * 1048576,
    builder: {buildParent() {}, prefetch() {}}});
  const target = new THREE.Vector3(550, 0, 350);
  const camera = lookingCamera(new THREE.Vector3(550, 100, 400), target);
  camera.userData.viewportHeight = 1042;
  const keys = () => manager.prefetchFor(camera, target, 2700);
  assert.ok(!keys().includes('3,1'));
  const child = manager.records.get('3,1');
  child.builtBefore = true;
  child.box = new THREE.Box3(new THREE.Vector3(500, 0, -100), new THREE.Vector3(700, 10, 400));
  assert.ok(keys().includes('3,1'));
  assert.ok(!keys().includes('L1:1,0'));
});

test('long phone pans release only hidden unpinned tiles under pressure after the reversal buffer', async () => {
  let time = 0;
  const MB = 1024 ** 2;
  const builder = {async build() { return {group: new THREE.Group(), bytes: MB, dispose() {}}; }};
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/', builder, parent: new THREE.Group(),
    now: () => time, budgetBytes: 16 * MB, graceMs: 10000, idleUnloadMs: 120000, panRelease: true,
    fetchJson: async () => ({version: 3, buildings: []})});
  const move = async (side, focus) => {
    const camera = lookingCamera(new THREE.Vector3(side*750, 2, side*750), new THREE.Vector3(side*750, 2, side*5000), 10000);
    manager.update(camera, new THREE.Vector3(focus, 0, focus), 20000);
    await manager.ready();
  };
  await move(-1, -750);
  const old = manager.loaded().map(r => r.key);
  manager.pin([old[0]]);
  time = 100;
  await move(1, 750);
  time = 500;
  assert.equal(manager.releaseDue(), false, 'below budget');
  await move(1, -700);
  manager.setBudget(4 * MB);
  assert.equal(manager.releaseDue(), false, 'rotation with the target still nearby');
  assert.ok(old.every(key => manager.records.get(key).state === 'built'));
  await move(-1, -750);
  time = 600;
  await move(1, 750);
  time = 850;
  assert.equal(manager.releaseDue(), false);
  time = 851;
  assert.equal(manager.releaseDue(), true);
  await move(1, 750);
  assert.equal(manager.records.get(old[0]).state, 'built');
  assert.ok(manager.loaded().every(r => r.wanted || r.displayed || r.key === old[0]));
  assert.equal(manager.releaseDue(), false);
  manager.dispose();
});

test('phone returns reuse a crossed leaf beyond unload distance within the ordinary budget', async () => {
  const MB = 1024 ** 2;
  for (const [panRelease, ordered] of [[true, false], [false, false], [true, true]]) {
    let time = 0;
    const builder = {
      async build() { return {group: new THREE.Group(), bytes: MB, dispose() {}}; },
      buildParent() { throw new Error('near view'); },
    };
    const manager = createTileManager({manifest, builder, panRelease, ordered, maxParentLevel: 0,
      now: () => time, budgetBytes: 16 * MB, idleUnloadMs: 120000,
      fetchJson: async () => ({version: 3, buildings: []})});
    async function move(x) {
      const target = new THREE.Vector3(x, 0, 250);
      const camera = lookingCamera(new THREE.Vector3(x, 90, 251), target);
      camera.userData.viewportHeight = 740;
      manager.update(camera, target, 180);
      await manager.ready();
      assert.equal(manager.wanted().length, 1);
    }
    await move(-750);
    const first = manager.wanted()[0];
    time = 500;
    await move(750);
    const reuse = panRelease && !ordered;
    assert.equal(first.state, reuse ? 'built' : 'idle');
    assert.equal(first.displayed, false);
    time = 1000;
    await move(-750);
    assert.equal(manager.stats().rebuilt, reuse ? 0 : 1);
    assert.equal(first.displayed, true);
    time = 1600;
    manager.setBudget(MB);
    assert.equal(manager.loaded().length, 1);
    assert.equal(first.displayed, true);
    manager.setBudget(16 * MB);
    time = 1700;
    await move(750);
    if (reuse) {
      time = 30999;
      assert.equal(manager.releaseDue(), false);
      time = 31000;
      assert.equal(manager.releaseDue(), true);
      await move(750);
    }
    assert.equal(first.state, 'idle');
    manager.dispose();
  }
});

test('a phone keeps the visible parent through a crossfade even with no eviction grace', async () => {
  const MB = 1024 ** 2;
  let time = 0;
  const make = () => ({group:new THREE.Group(), bytes: MB, dispose() {}});
  const manager = createTileManager({manifest, panRelease:true, graceMs:0, idleUnloadMs:0,
    builder:{build:make,buildParent:make}, now:()=>time, budgetBytes:32*MB,
    fetchJson:async()=>({version:3,buildings:[]})});
  const target = new THREE.Vector3(250,0,250);
  const move = async far => {
    const camera=lookingCamera(new THREE.Vector3(250,far?30000:90,far?30000:251),target,1e6);
    camera.userData.viewportHeight=far?200:740;
    manager.update(camera,target,1e6);
    await manager.ready();
  };
  await move(true);
  const parent=manager.wanted()[0];
  assert.ok(parent.entry.parent && parent.displayed);
  time=500;
  await move(false);
  assert.ok(!parent.displayed && parent.result?.group.visible);
  time=650;
  manager.tickFades(time);
  assert.equal(parent.fade.value.x,.5);
  manager.setBudget(MB);
  assert.equal(parent.state,'built');
  time=800;
  assert.ok(manager.releaseDue());
  await move(false);
  assert.equal(parent.state,'idle');
  assert.ok(manager.wanted().every(r=>r.displayed));
  manager.dispose();
});

test('only hidden overview tiles yield after a short pinch under phone pressure', async () => {
  const MB = 1024 ** 2;
  let time = 0;
  const builder = {
    async build() { return {group: new THREE.Group(), bytes: MB, dispose() {}}; },
    async buildParent() { return {group: new THREE.Group(), bytes: 8 * MB, dispose() {}}; },
  };
  const manager = createTileManager({manifest, builder, panRelease: true, now: () => time,
    budgetBytes: 32 * MB, idleUnloadMs: 120000, graceMs: 10000,
    fetchJson: async () => ({version: 3, buildings: []})});
  const target = new THREE.Vector3(250, 0, 250);
  const move = async far => {
    const eye = far ? new THREE.Vector3(250, 30000, 30000) : new THREE.Vector3(250, 90, 251);
    const camera = lookingCamera(eye, target, 1e6);
    camera.userData.viewportHeight = far ? 200 : 740;
    manager.update(camera, target, 1e6);
    await manager.ready();
  };
  await move(true);
  const overview = manager.wanted()[0];
  assert.ok(overview.entry.parent && overview.displayed);
  await move(false);
  assert.equal(overview.displayed, false);
  time = 1199;
  manager.setBudget(2 * MB);
  assert.equal(manager.releaseDue(), false);
  assert.equal(overview.state, 'built');
  time = 1200;
  assert.equal(manager.releaseDue(), true);
  await move(false);
  assert.equal(overview.state, 'idle');
  assert.ok(manager.wanted().every(r => r.displayed));
  manager.dispose();
});

test('under pressure a steady phone pan gives up a side tile before the crossed tile', async () => {
  let time = 0;
  const MB = 1024 ** 2;
  const builder = {
    async build() { return {group: new THREE.Group(), bytes: MB, dispose() {}}; },
    buildParent() { throw new Error('near view'); },
  };
  const manager = createTileManager({manifest, builder, panRelease: true, maxParentLevel: 0,
    now: () => time, budgetBytes: 16 * MB, unloadFactor: 20,
    fetchJson: async () => ({version: 3, buildings: []})});
  async function move(x) {
    const target = new THREE.Vector3(x, 0, 250);
    const camera = lookingCamera(new THREE.Vector3(x, 90, 251), target);
    camera.userData.viewportHeight = 740;
    manager.update(camera, target, 180);
    await manager.ready();
  }
  manager.require(['0,1']);
  await move(-750);
  const side = manager.records.get('0,1'), crossed = manager.records.get('0,2');
  assert.ok(side.displayed && crossed.displayed);
  manager.require([]);
  for (const x of [-590, -430, -270]) {
    time += 70;
    await move(x);
  }
  assert.ok(!side.displayed && !crossed.displayed, manager.wanted().map(r => r.key).join(" "));
  assert.equal(side.state, 'built');
  // Requiring one remote leaf loads the four siblings of its parent.
  const sides = manager.loaded().filter(r => r.row < 2);
  assert.equal(sides.length, 4);
  manager.setBudget(manager.totalBytes() - sides.length * MB);
  assert.ok(sides.every(r => r.state === "idle"));
  assert.equal(side.state, 'idle');
  assert.equal(crossed.state, 'built');
  assert.ok(manager.wanted().every(r => r.displayed));
  manager.dispose();
});

test('a second distant phone merge waits when it would spend the zoom allowance', async () => {
  const MB = 1024 ** 2;
  const tiles = [];
  for (let column = 0; column < 8; column++) for (let row = 0; row < 8; row++) {
    tiles.push({column, row, bbox: [lon(column*500), lat((row+1)*500), lon((column+1)*500), lat(row*500)],
      file: column + '-' + row + '.json', bytes: MB / 4});
  }
  const camera = lookingCamera(new THREE.Vector3(2000, 30000, 30000), new THREE.Vector3(2000, 0, 2000), 1e6);
  camera.userData.viewportHeight = 200;
  for (const panRelease of [true, false]) {
    const builder = {
      async buildParent() { return {group: new THREE.Group(), bytes: 60 * MB, dispose() {}}; },
    };
    const manager = createTileManager({manifest: {...manifest, tiles}, builder, panRelease,
      maxParentBuilds: 1, maxParentLevel: 2, budgetBytes: 50 * MB, ceilingBytes: 130 * MB,
      startAllowanceBytes: 40 * MB});
    manager.update(camera, new THREE.Vector3(2000, 0, 2000), 1e6);
    await manager.ready();
    assert.equal(manager.wanted().length, 4);
    assert.equal(manager.loaded().length, panRelease ? 1 : 2);
    assert.ok(manager.heldBack());
    manager.dispose();
  }
});
