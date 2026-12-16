import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {
  createLandmarkBatches, landmarkBatchMesh, landmarkGeometry, landmarkMaterial, highlightLandmarks, clearLandmarkHighlight,
  entryGeometry, LANDMARK_HIGHLIGHT_EMISSIVE,
} from '../src/architecture.js';
import {computeTile} from '../src/geometry.js';
import {createSharedResources, makeTile} from '../src/tile-build.js';

// docs/PERFORMANCE.md 1.2 and section 10: landmarks are batched per shared material, picked through
// entries/ends and highlighted with a temporary mesh over the selected landmark's own triangles.
const project = ([x, z]) => [x, z];
const spec = (target, origin, extra = []) => ({target, origin, parts: [
  {kind: 'box', size: [4, 6, 4], center: [0, 3, 0], color: '#a05040'},
  {kind: 'cylinder', top: 1, bottom: 1.5, height: 3, sides: 8, center: [0, 7.5, 0], color: '#406080'},
  ...extra,
]});

// World triangles (9 numbers each) of an indexed or non-indexed geometry, triangles [from, to).
function triangleList(geometry, from = 0, to = Infinity) {
  const position = geometry.getAttribute('position').array, index = geometry.index?.array;
  const count = (index ? index.length : position.length / 3) / 3;
  const out = [];
  for (let t = from; t < Math.min(to, count); t++) {
    for (let k = 0; k < 3; k++) {
      const v = index ? index[t * 3 + k] : t * 3 + k;
      out.push(position[v * 3], position[v * 3 + 1], position[v * 3 + 2]);
    }
  }
  return out;
}

test('landmarks with one material share a batch; every landmark keeps its triangles, order and normals', () => {
  const a = landmarkGeometry(spec('a', [0, 0]), project, () => 0);
  const b = landmarkGeometry(spec('b', [20, 5]), project, () => 2);
  const batches = createLandmarkBatches();
  const ea = {name: 'a'}, eb = {name: 'b'};
  const expected = [triangleList(a.geometry), triangleList(b.geometry)];
  const normals = [a.geometry.getAttribute('normal').array, b.geometry.getAttribute('normal').array];
  batches.add(a.geometry, 'landmark', {entry: ea, castShadow: true, receiveShadow: true, list: 'buildings', assumed: false});
  batches.add(b.geometry, 'landmark', {entry: eb, castShadow: true, receiveShadow: true, list: 'buildings', assumed: false});
  const [record, ...rest] = batches.finish();
  assert.equal(rest.length, 0);
  assert.deepEqual(record.entries, [ea, eb]);
  assert.deepEqual(triangleList(record.geometry, 0, record.ends[0]), expected[0]);
  assert.deepEqual(triangleList(record.geometry, record.ends[0], record.ends[1]), expected[1]);
  const batchNormals = record.geometry.getAttribute('normal').array;
  assert.deepEqual([...batchNormals.subarray(0, normals[0].length)], [...normals[0]]);
  assert.deepEqual([...batchNormals.subarray(normals[0].length)], [...normals[1]]);
  assert.equal(record.vertexEnds[1], record.geometry.getAttribute('position').count);
  assert.ok(record.geometry.boundingSphere.radius > 10);
});

test('batch keys keep viewer toggles, shadow flags, lighting receivers and vertex layouts apart', () => {
  const batches = createLandmarkBatches();
  const geometry = () => landmarkGeometry(spec('x', [0, 0]), project, () => 0).geometry;
  const base = {castShadow: true, receiveShadow: true, list: 'buildings', assumed: false};
  batches.add(geometry(), 'landmark', {...base, entry: {}});
  batches.add(geometry(), 'landmark', {...base, entry: {}, assumed: true});
  batches.add(geometry(), 'landmark', {...base, entry: {}, list: 'detailed', assumed: undefined});
  batches.add(geometry(), 'landmark', {...base, entry: {}, list: 'detailed', assumed: undefined, bankSamples: true});
  batches.add(geometry(), 'landmark', {...base, entry: {}, list: 'detailed', assumed: undefined, lightingReceiver: 'bridge-1'});
  batches.add(geometry(), 'landmark', {...base, entry: {}, receiveShadow: false});
  batches.add(geometry(), 'shell:metal', {...base, entry: {}});
  const lit = landmarkGeometry(spec('lit', [0, 0], [{kind: 'box', size: [1, 1, 1], center: [0, 1, 2], color: '#ffffff', illumination: 'window'}]), project, () => 0);
  batches.add(lit.geometry, 'landmark', {...base, entry: {}});
  assert.equal(batches.finish().length, 8);
});

test('finish groups split into one batch per material; each piece keeps its own vertices', () => {
  const textured = spec('t', [0, 0], [{kind: 'box', size: [2, 0.2, 2], center: [0, 0.1, 4], color: '#808080', street_finish: 'setts'}]);
  const {geometry, finishes} = landmarkGeometry(textured, project, () => 0);
  assert.deepEqual(finishes, [null, 'setts']);
  const keys = finishes.map(name => name ? 'landmarkFinish:' + name : 'landmark');
  const groups = geometry.groups.map(({start, count}) => triangleList(geometry, start / 3, (start + count) / 3));
  const batches = createLandmarkBatches();
  const entry = {};
  batches.add(geometry, keys, {entry, castShadow: true, receiveShadow: true, list: 'detailed'});
  const records = batches.finish();
  assert.deepEqual(records.map(r => r.material), keys);
  records.forEach((record, i) => {
    assert.deepEqual(record.entries, [entry]);
    assert.deepEqual(triangleList(record.geometry), groups[i]);
    assert.ok(record.geometry.hasAttribute('uv'));
  });
  // A non-indexed shell enters as it is.
  const shell = new THREE.BoxGeometry(2, 2, 2).toNonIndexed();
  const shells = createLandmarkBatches();
  shells.add(shell, 'shell:felt', {entry, castShadow: true, receiveShadow: false, list: 'buildings', assumed: true});
  const [shellRecord] = shells.finish();
  assert.deepEqual(triangleList(shellRecord.geometry), triangleList(shell));
});

test('picking resolves the landmark of a hit; the highlight covers only that landmark with the shared look', () => {
  const batches = createLandmarkBatches();
  const entries = [{feature: {id: 'a'}, architecture: {target: 'a'}}, {feature: {id: 'b'}, architecture: {target: 'b'}}];
  batches.add(landmarkGeometry(spec('a', [0, 0]), project, () => 0).geometry, 'landmark', {entry: entries[0], castShadow: true, receiveShadow: true, list: 'buildings', assumed: false});
  batches.add(landmarkGeometry(spec('b', [30, 0]), project, () => 0).geometry, 'landmark', {entry: entries[1], castShadow: true, receiveShadow: true, list: 'buildings', assumed: false});
  const [record] = batches.finish();
  const mesh = landmarkBatchMesh({...record, material: landmarkMaterial()});
  assert.equal(mesh.userData.assumed, false);
  const ray = new THREE.Raycaster(new THREE.Vector3(30, 50, 0), new THREE.Vector3(0, -1, 0));
  const [hit] = ray.intersectObject(mesh);
  assert.equal(mesh.userData.entryAt(hit), entries[1]);
  assert.equal(mesh.userData.featureAt(hit).id, 'b');

  const made = highlightLandmarks([mesh], entry => entry === entries[1]);
  assert.equal(made.length, 1);
  const [highlight] = made;
  assert.equal(highlight.parent, mesh);
  assert.equal(highlight.material.emissive.getHex(), LANDMARK_HIGHLIGHT_EMISSIVE);
  assert.equal(highlight.material.roughness, landmarkMaterial().roughness);
  assert.equal(mesh.material, landmarkMaterial(), 'the batch keeps the shared material');
  assert.equal(landmarkMaterial().emissive.getHex(), 0);
  assert.equal(highlight.castShadow, false);
  assert.equal(highlight.renderOrder, 1);
  assert.deepEqual(triangleList(highlight.geometry), triangleList(mesh.geometry, record.ends[0], record.ends[1]));
  for (const name of Object.keys(mesh.geometry.attributes)) assert.ok(highlight.geometry.hasAttribute(name));
  assert.ok(ray.intersectObject(mesh, true).every(h => h.object === mesh), 'the highlight is not a picking target');
  clearLandmarkHighlight(made);
  assert.equal(mesh.children.length, 0);
});

test('entry geometry of several entries concatenates their ranges', () => {
  const batches = createLandmarkBatches();
  const entries = [{}, {}, {}];
  entries.forEach((entry, i) => batches.add(landmarkGeometry(spec(String(i), [i * 20, 0]), project, () => 0).geometry, 'landmark', {entry}));
  const [record] = batches.finish();
  const geometry = entryGeometry(record.geometry, [0, 2], record.ends, record.vertexEnds);
  assert.deepEqual(triangleList(geometry), [
    ...triangleList(record.geometry, 0, record.ends[0]),
    ...triangleList(record.geometry, record.ends[1], record.ends[2]),
  ]);
});

test('luminous landmarks keep a light profile per landmark in one batch', () => {
  const window = [{kind: 'box', size: [1, 1, 1], center: [0, 1, 2], color: '#ffffff', illumination: 'window'}];
  const batches = createLandmarkBatches();
  const entries = ['x', 'y'].map(id => ({feature: {id, properties: {buildingLight: {profile: id === 'x' ? 'office' : 'home'}}}}));
  entries.forEach((entry, i) => batches.add(landmarkGeometry(spec(entry.feature.id, [i * 20, 0], window), project, () => 0).geometry, 'landmark', {entry}));
  const [record] = batches.finish();
  const mesh = landmarkBatchMesh({...record, material: landmarkMaterial()});
  assert.notEqual(mesh.material, landmarkMaterial());
  assert.equal(mesh.material.customProgramCacheKey(), 'authored-building-light-4');
  const keys = mesh.geometry.getAttribute('buildingKey').array;
  const first = record.vertexEnds[0];
  assert.notEqual(keys[1], keys[first * 2 + 1], 'each landmark has its own seed');
  assert.equal(keys[1], keys[(first - 1) * 2 + 1]);
});

// A tile with two landmark buildings, an overlay building (shell and facade) and a landmark memorial.
test('a tile draws its landmarks as batches and the viewer lists keep working', () => {
  const ORIGIN = [25.255, 54.7];
  const metresLon = 111320 * Math.cos(ORIGIN[1] * Math.PI / 180), metresLat = 111132;
  const lonLat = (x, z) => [ORIGIN[0] + x / metresLon, ORIGIN[1] - z / metresLat];
  const square = (x0, z0, x1, z1) => ({type: 'Polygon', coordinates: [[lonLat(x0, z0), lonLat(x1, z0), lonLat(x1, z1), lonLat(x0, z1), lonLat(x0, z0)]]});
  const building = (id, x, status = 'Observed') => ({type: 'Feature', id, geometry: square(x, 700, x + 10, 710), properties: {height_m: 9, height_status: status}});
  const tile = {
    version: 3, column: 2, row: 1, bbox: [...lonLat(1000, 1000), ...lonLat(1500, 500)],
    buildings: [building('church', 1100), building('hall', 1150), building('frontage', 1200, 'Estimated')],
    geography: [{type: 'Feature', id: 'statue', geometry: {type: 'Point', coordinates: lonLat(1300, 800)}, properties: {kind: 'memorial'}}],
    context: [], vegetation: [], land_cover: null,
    architecture: [
      {...spec('church', lonLat(1105, 705)), name: 'Church'},
      {...spec('hall', lonLat(1155, 705)), name: 'Hall'},
      {...spec('frontage', lonLat(1205, 705)), name: 'Frontage', overlay: true, body_color: '#c0b090'},
      {...spec('statue', lonLat(1300, 800)), name: 'Statue'},
    ],
  };
  const manifest = {version: 3, origin: ORIGIN, tile_size_m: 500, bbox: [...lonLat(0, 2000), ...lonLat(2000, 0)], totals: {land_cover: 0}};
  globalThis.document ??= {
    createElement: () => ({width: 0, height: 0, getContext: () => new Proxy({}, {get: () => () => {}, set: () => true})}),
  };
  const shared = createSharedResources(manifest);
  const computed = computeTile(tile, shared.info);
  const landmarkItems = computed.items.filter(item => item.type === 'landmarks');
  assert.equal(computed.items.filter(item => item.type === 'mesh' && item.architecture >= 0).length, 0, 'no single landmark meshes');
  const result = makeTile(computed, tile, shared);
  const batches = result.group.children.filter(mesh => mesh.userData.landmarkBatch);
  assert.equal(batches.length, landmarkItems.length);
  const buildingLandmarks = batches.filter(mesh => result.buildingBatches.includes(mesh));
  const byTarget = mesh => mesh.userData.entries.map(entry => entry.architecture.target);
  const landmarkBatch = buildingLandmarks.find(mesh => mesh.material === landmarkMaterial() && mesh.userData.assumed === false);
  assert.deepEqual(byTarget(landmarkBatch), ['church', 'hall'], 'two landmark buildings, one draw');
  assert.ok(buildingLandmarks.some(mesh => byTarget(mesh).includes('frontage') && mesh.userData.assumed === true), 'overlay parts follow Hide assumptions');
  const detailed = result.detailedGeography;
  assert.equal(detailed.length, 1);
  assert.deepEqual(byTarget(detailed[0]), ['statue']);
  assert.equal(detailed[0].userData.entries[0].feature.id, 'statue');
  result.setStreetBlind(true);
  assert.equal(detailed[0].visible, false, 'street study hides landmark geography');
  result.setStreetBlind(false);
  assert.ok(result.selectables.includes(landmarkBatch) && result.selectables.includes(detailed[0]));
  assert.ok(result.buildingFeatures.some(feature => feature.id === 'frontage'));
  // Overlay highlight: every shell and facade range of the selected building, nothing else.
  const frontage = tile.buildings[2];
  const made = highlightLandmarks(result.buildingBatches, entry => entry.feature === frontage);
  assert.ok(made.length >= 2);
  for (const highlight of made) assert.ok(highlight.parent.userData.entries.some(entry => entry.feature === frontage));
  // The highlight copies normals (and finish UVs) from the batch, so they stay on the CPU after upload.
  for (const mesh of batches) {
    const normal = mesh.geometry.getAttribute('normal');
    normal.onUploadCallback.call(normal);
    assert.equal(normal.array.length, mesh.geometry.getAttribute('position').array.length);
  }
  for (const highlight of made) assert.ok(highlight.geometry.getAttribute('normal').array.some(value => value !== 0));
  clearLandmarkHighlight(made);
  assert.deepEqual(result.buildingOutlines(frontage), [], 'landmark batches have no edge outline');
});

test('a landmark with finishes is highlighted in every material batch it spans', () => {
  const textured = spec('bridge', [0, 0], [{kind: 'box', size: [2, 0.2, 2], center: [0, 0.1, 4], color: '#808080', street_finish: 'setts'}]);
  const {geometry, finishes} = landmarkGeometry(textured, project, () => 0);
  const total = geometry.index.count / 3;
  const batches = createLandmarkBatches();
  const entry = {feature: {id: 'bridge'}, architecture: textured};
  batches.add(geometry, finishes.map(name => name ? 'landmarkFinish:' + name : 'landmark'), {entry, castShadow: true, receiveShadow: true, list: 'detailed'});
  const meshes = batches.finish().map(record => landmarkBatchMesh({...record, material: new THREE.MeshStandardMaterial()}));
  const made = highlightLandmarks(meshes, part => part === entry);
  assert.equal(made.length, 2);
  assert.equal(made.reduce((sum, mesh) => sum + mesh.geometry.index.count / 3, 0), total);
  clearLandmarkHighlight(made);
});
