import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {adDimensions, adEmission, creativePath, creativeVariant, createOutdoorAdvertising} from '../src/outdoor-advertising.js';
import {tileInfo, wrapV1} from '../src/tile-build.js';
import {computeTile} from '../src/geometry.js';
import {selectionName} from '../src/selection-label.js';

test('ad artwork uses physical aspect ratio and solar state', () => {
  assert.equal(creativeVariant(7.7 / 10.4), 'portrait');
  assert.equal(creativeVariant(Math.PI * 1.32 / (3 * 2.3)), 'portrait');
  assert.equal(creativeVariant(6 / 3), 'wide');
  assert.equal(creativeVariant(6 / 2), 'banner');
  assert.equal(creativePath('river-weekend', 'portrait'), '/ad-creatives/river-weekend-portrait.png');
  assert.equal(creativePath('../invalid', 'portrait'), null);
  assert.deepEqual(adDimensions({kind: 'banner', width_m: 7.7, height_m: 10.4, base_height_m: 0}), {
    width: 7.7, height: 10.4, base: 0,
  });
  assert.equal(adEmission('none', 1), 0);
  assert.equal(adEmission('unknown', 1), 0);
  assert.equal(adEmission('external', 0), 0);
  assert.equal(adEmission('backlit', 0.5), 0.36);
  assert.ok(adEmission('digital', 1) > adEmission('backlit', 1));
  assert.ok(adEmission('digital', 0) > 0);
});

function feature(id, properties) {
  return {type: 'Feature', id, geometry: {type: 'Point', coordinates: [1004, 2010]},
    properties: {kind: 'billboard', mount: 'freestanding', renderable: true, rotation_deg: 90, ...properties}};
}

test('leaf furniture is instanced, terrain-anchored and pickable from the sourced facing', () => {
  const valid = feature('survey', {height_m: 3, width_m: 6, base_height_m: 2});
  const withheld = feature('roof', {mount: 'unknown', renderable: false});
  const scene = {bbox: [0, 0, 1, 1], outdoor_advertising: {version: 1, features: [valid, withheld]}};
  const render = wrapV1(scene);
  assert.deepEqual(render.outdoor_advertising.map(item => item.id), ['survey', 'roof']);
  const group = new THREE.Group();
  group.position.set(1000, 0, 2000);
  const ad = createOutdoorAdvertising({project: xy => xy});
  const record = {render, result: {group, selectables: [], elevation: x => (x === 1004 ? 12 : 8)}};
  ad.add(record);
  assert.equal(group.children[0].name, 'Outdoor advertising');
  assert.equal(group.children[0].children.length, 3, 'one shared batch per box and face material');
  const face = group.children[0].children.find(mesh => mesh.geometry.type === 'PlaneGeometry');
  assert.equal(face.count, 1);
  assert.equal(face.userData.featureAt({instanceId: 0}).id, 'survey');
  assert.ok(record.result.selectables.includes(face));
  const transform = new THREE.Matrix4();
  face.getMatrixAt(0, transform);
  const normal = new THREE.Vector3(0, 0, 1).transformDirection(transform);
  assert.ok(normal.distanceTo(new THREE.Vector3(1, 0, 0)) < 1e-6);
  assert.ok(new THREE.Vector3().setFromMatrixPosition(transform).distanceTo(new THREE.Vector3(4.121, 15.5, 10)) < 1e-5);
});

test('facade banner uses the verified mount and no freestanding supports', () => {
  const banner = feature('wall', {kind: 'banner', mount: 'building', width_m: 7.7, height_m: 10.4,
    base_height_m: 2.3, lighting: 'external'});
  const group = new THREE.Group();
  createOutdoorAdvertising({project: xy => xy}).add({
    render: {outdoor_advertising: [banner]},
    result: {group, selectables: [], elevation: () => 6},
  });
  const meshes = group.children[0].children;
  assert.equal(meshes.find(mesh => mesh.geometry.type === 'PlaneGeometry').count, 1);
  assert.equal(meshes.reduce((sum, mesh) => sum + mesh.count, 0), 6, 'canvas, face and four floodlight parts');
});

test('a column starts just under its paved support surface', () => {
  const column = feature('column', {kind: 'poster-column', base_height_m: 1.19, cap: 'none'});
  const group = new THREE.Group();
  createOutdoorAdvertising({project: xy => xy}).add({
    render: {outdoor_advertising: [column]},
    result: {group, selectables: [], elevation: () => 6, adPaving: new Map([['column', {lift: 0.71, baseOffset: 0.71}]])},
  });
  const matrix = new THREE.Matrix4();
  group.children[0].children[0].getMatrixAt(0, matrix);
  const center = new THREE.Vector3().setFromMatrixPosition(matrix);
  const height = new THREE.Vector3().setFromMatrixScale(matrix).y;
  assert.ok(Math.abs(center.y - height / 2 - 6.69) < 1e-6);
});

test('tile compute sends the attached pavement height to its renderer', () => {
  const column = feature('column', {kind: 'poster-column'});
  column.geometry.coordinates = [25.27, 54.68];
  const edgeColumn = {...column, id: 'edge-column', geometry: {...column.geometry, coordinates: [25.27, 54.67998]}};
  const footway = {id: 'paving', type: 'Feature', properties: {kind: 'path', width_m: 4, surface: 'paving_stones'},
    geometry: {type: 'LineString', coordinates: [[25.269, 54.68], [25.271, 54.68]]}};
  const scene = {bbox: [25.269, 54.679, 25.271, 54.681],
    geography: {features: [footway]}, outdoor_advertising: {version: 1, features: [column, edgeColumn]}};
  const tile = wrapV1(scene);
  assert.deepEqual(computeTile(tile, tileInfo(tile.manifest)).adPaving, [
    ['column', {lift: 0.71, baseOffset: 0.71}], ['edge-column', {lift: 0.71, baseOffset: 0}],
  ]);
});

test('outdoor ads with model dimensions have ad-specific selection labels', () => {
  assert.equal(selectionName(feature('ad-wall', {kind: 'banner', height_m: 10.4})), 'Advertising banner');
  assert.equal(selectionName(feature('ad-column', {kind: 'poster-column', height_m: 3})), 'Poster column');
});
