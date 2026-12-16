import assert from 'node:assert/strict';
import test from 'node:test';
import {signsGeometry, signsMode} from '../src/business-signs.js';
import {mergeTiles} from '../src/hlod.js';
import {slimTile} from '../src/hlod-bake.js';

const model = {
  kind: 'business_signs', origin: [25.28, 54.68],
  parts: [
    {kind: 'box', center: [2, 4.2, -1], size: [6, 0.45, 0.06], yaw: 0, color: '#d73b44', tier: 2},
    {kind: 'fascia-letters', center: [0, 18, 0], text: 'IKI', height: 1.2, yaw: Math.PI / 2, color: '#6e9a50', tier: 1},
  ],
  members: [{id: 'signs-building-a', start: 0, count: 2}],
};
const place = part => part.center;

test('the switch reads the URL first, then the device profile', () => {
  assert.equal(signsMode('?signs=0'), 0);
  assert.equal(signsMode('?signs=off', {businessSigns: 2}), 0);
  assert.equal(signsMode('?signs=1'), 1);
  assert.equal(signsMode('', {businessSigns: 1}), 1);
  assert.equal(signsMode(''), 2);
});

test('one geometry per leaf with vertex colours; tier 1 keeps only the name signs', () => {
  const both = signsGeometry(model, 2, place);
  const names = signsGeometry(model, 1, place);
  assert.equal(both.userData.parts, 2);
  assert.equal(names.userData.parts, 1);
  assert.equal(both.getAttribute('color').count, both.getAttribute('position').count);
  assert.ok(names.getAttribute('position').count < both.getAttribute('position').count);
  // The fascia box stays at its centre height: 4.2 m ± half its 0.45 m height.
  const ys = [];
  const p = both.getAttribute('position');
  for (let i = 0; i < 36; i++) ys.push(p.getY(i));
  assert.ok(Math.abs(Math.min(...ys) - 3.975) < 1e-6 && Math.abs(Math.max(...ys) - 4.425) < 1e-6);
  assert.equal(signsGeometry(model, 0, place), null);
  assert.equal(signsGeometry({parts: []}, 2, place), null);
});

test('signs never reach a parent tile', () => {
  const leaf = {bbox: [0, 0, 1, 1], level: 0, column: 0, row: 0, buildings: [], geography: [], land_cover: [], street_lighting: [],
                street_lighting_context: [], architecture: [], context: [], business_signs: model};
  const parent = mergeTiles([leaf], {level: 1, column: 0, row: 0});
  assert.equal(parent.business_signs, undefined);
  assert.equal(slimTile(parent, [leaf]).business_signs, undefined);
});

test('a leaf mesh hides with the buildings, is cut beyond the overview distance and is released on unload', async () => {
  const THREE = await import('three');
  const {createBusinessSigns, SIGNS_FAR_M} = await import('../src/business-signs.js');
  const signs = createBusinessSigns({project: () => [0, 0], mode: 2});
  const group = new THREE.Group();
  const record = {key: 'leaf-0-0', render: {business_signs: model}, result: {group, elevation: () => 0, buildingBatches: []}};
  signs.add(record);
  assert.equal(record.result.buildingBatches.length, 1);
  assert.equal(signs.stats().drawCalls, 1);
  const camera = new THREE.PerspectiveCamera();
  camera.position.set(0, 50, SIGNS_FAR_M + 100);
  signs.frame(camera);
  assert.equal(signs.stats().shown, 0);
  camera.position.set(0, 50, 100);
  signs.frame(camera);
  assert.equal(signs.stats().shown, 1);
  let disposed = false;
  record.result.buildingBatches[0].geometry.addEventListener('dispose', () => { disposed = true; });
  signs.remove(record);
  assert.ok(disposed);
  assert.equal(signs.stats().drawCalls, 0);
  assert.equal(group.children.length, 0);
});
