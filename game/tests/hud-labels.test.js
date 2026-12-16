import test from 'node:test';
import assert from 'node:assert/strict';
import {declutter, labelPolicy, streetAnchors} from '../src/hud/labels.js';

test('the policy shows fewer, larger things as the camera rises, and nothing from the strategic height', () => {
  const near = labelPolicy(60), street = labelPolicy(250), mid = labelPolicy(600), high = labelPolicy(1000);
  const city = labelPolicy(2500), far = labelPolicy(4000), strategic = labelPolicy(9000);
  assert.ok(street.streets > mid.streets && mid.streets > high.streets && high.streets > labelPolicy(2000).streets);
  assert.ok(near.streets > 0 && near.maxStreetRank === street.maxStreetRank);
  assert.equal(city.streets, 0);
  assert.ok(city.onlyFeatured && !near.onlyFeatured);
  assert.ok(far.landmarks < city.landmarks && far.landmarks > 0);
  assert.equal(strategic.landmarks + strategic.streets, 0);
  assert.equal(strategic.radius, 0);
  for (const d of [20, 60, 120, 250, 500, 1000, 2500]) assert.ok(labelPolicy(d).landmarkRadius <= labelPolicy(d).radius, `${d} m`);
  assert.ok(labelPolicy(160).landmarkRadius < 300, 'at street level a name behind the buildings in front is not shown');
  for (const d of [20, 120, 500, 900, 2000, 4500]) {
    const p = labelPolicy(d);
    assert.ok(p.landmarks + p.streets <= 26, `${d} m asks for ${p.landmarks + p.streets} labels: the pool holds 30`);
  }
});

const line = (name, highway, coordinates) => ({properties: {kind: 'road', name, highway}, geometry: {type: 'LineString', coordinates}});
const project = ([lon, lat]) => [lon * 100000, -lat * 100000];
const flat = () => 10;

test('street anchors: one per name, at the middle of the longest piece, with its direction', () => {
  const anchors = streetAnchors([
    line('Gedimino pr.', 'primary', [[0, 0], [0.002, 0], [0.004, 0]]),
    line('Gedimino pr.', 'primary', [[0.01, 0], [0.0102, 0]]),
    line('Short', 'residential', [[0, 0.01], [0.0001, 0.01]]),
    line('Lane', 'service', [[0, 0.02], [0.01, 0.02]]),
    line('', 'primary', [[0, 0.03], [0.01, 0.03]]),
    {properties: {kind: 'path', name: 'Walk', highway: 'footway'}, geometry: {type: 'LineString', coordinates: [[0, 0], [1, 1]]}},
    {properties: {kind: 'road', name: 'Pt', highway: 'primary'}, geometry: {type: 'Point', coordinates: [0, 0]}},
  ], project, flat, 'tile:');
  assert.equal(anchors.length, 1);
  const [a] = anchors;
  assert.equal(a.id, 'tile:street:Gedimino pr.');
  assert.equal(a.text, 'Gedimino pr.');
  assert.ok(Math.abs(a.x - 200) < 1e-6 && Math.abs(a.z) < 1e-6);
  assert.equal(a.y, 11.5);
  assert.deepEqual([a.dx, a.dz], [1, 0]);
  assert.equal(a.rank, 1);
  assert.ok(a.priority < streetAnchors([line('X', 'residential', [[0, 0], [0.004, 0]])], project, flat)[0].priority);
});

const box = (id, x, y, w, h, priority = 1) => ({id, x, y, w, h, priority});

test('declutter keeps the first of overlapping labels, respects the cap, the padding and the edges', () => {
  const kept = declutter([box('a', 100, 100, 80, 20), box('b', 130, 105, 80, 20), box('c', 100, 140, 80, 20), box('d', 400, 300, 80, 20)],
    {cap: 3, pad: 6, width: 800, height: 600});
  assert.deepEqual(kept.map(c => c.id), ['a', 'c', 'd']);
  assert.equal(declutter([box('a', 100, 100, 80, 20), box('d', 400, 300, 80, 20)], {cap: 1, width: 800, height: 600}).length, 1);
  // Boxes 12 px apart do not meet with a 6 px padding each side, 11 px apart do.
  assert.equal(declutter([box('a', 100, 100, 80, 20), box('b', 100, 132, 80, 20)], {cap: 2, pad: 6, width: 800, height: 600}).length, 2);
  assert.equal(declutter([box('a', 100, 100, 80, 20), box('b', 100, 131, 80, 20)], {cap: 2, pad: 6, width: 800, height: 600}).length, 1);
  assert.equal(declutter([box('edge', 5, 100, 80, 20)], {cap: 2, width: 800, height: 600}).length, 0);
});

test('declutter keeps clear of reserved interface rectangles', () => {
  const reserved = [{left: 0, top: 0, right: 300, bottom: 60}];
  const kept = declutter([box('under', 100, 30, 80, 20), box('free', 400, 30, 80, 20)], {cap: 5, reserved, width: 800, height: 600});
  assert.deepEqual(kept.map(c => c.id), ['free']);
});
