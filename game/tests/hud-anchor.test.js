import test from 'node:test';
import assert from 'node:assert/strict';
import {anchorFor, footprintsOf, inRing, matchFootprint, roofCentre, tallestPart} from '../src/hud/landmark-anchor.js';
import {declutter} from '../src/hud/labels.js';

const square = (x, z, size) => [[x, z], [x + size, z], [x + size, z + size], [x, z + size], [x, z]];
const feature = (id, ring, height) => ({id, properties: {height_m: height}, geometry: {type: 'Polygon', coordinates: [ring]}});
const identity = p => p;

test('a point is in a ring or not', () => {
  const ring = square(0, 0, 10);
  assert.ok(inRing(5, 5, ring) && !inRing(15, 5, ring) && !inRing(5, -1, ring));
});

test('the roof centre is the centroid, and stays inside a U-shaped footprint', () => {
  assert.deepEqual(roofCentre(square(0, 0, 10)).map(v => +v.toFixed(6)), [5, 5]);
  const u = [[0, 0], [30, 0], [30, 30], [20, 30], [20, 10], [10, 10], [10, 30], [0, 30], [0, 0]];
  const [x, z] = roofCentre(u);
  assert.ok(inRing(x, z, u), `${x}, ${z} lies in the U`);
});

test('a landmark point takes the footprint that holds it, else the nearest within reach, else none', () => {
  const footprints = footprintsOf([feature('hall', square(0, 0, 40), 25), feature('annex', square(45, 0, 10), 8), feature('far', square(500, 0, 10), 8)], identity);
  assert.equal(matchFootprint([20, 20], footprints).footprint.id, 'hall');
  assert.equal(matchFootprint([20, 20], footprints).distance, 0);
  assert.equal(matchFootprint([58, 5], footprints, 20).footprint.id, 'annex');
  assert.equal(matchFootprint([300, 300], footprints, 20), null);
  // Overlapping footprints: the taller one.
  const stacked = footprintsOf([feature('low', square(0, 0, 40), 6), feature('tower', square(10, 10, 10), 60)], identity);
  assert.equal(matchFootprint([15, 15], stacked).footprint.id, 'tower');
});

test('the anchor is the roof centre at the height of the tallest part', () => {
  const footprints = footprintsOf([feature('b1', square(0, 0, 20), 18)], identity);
  const records = [{target: 'b1', parts: [{center: [0, 10, 0], height: 8}, {center: [0, 30, 0], size: [2, 10, 2]}]}, {target: 'other', parts: [{center: [0, 99, 0], height: 4}]}];
  assert.equal(tallestPart(records, 'b1'), 35);
  const anchor = anchorFor([3, 3], footprints, records);
  assert.deepEqual([anchor.x, anchor.z, anchor.top], [10, 10, 35]);
  assert.equal(anchorFor([3, 3], footprints, []).top, 18);
  assert.equal(anchorFor([300, 3], footprints, records), null);
});

test('multipolygons give a footprint each; degenerate rings are skipped', () => {
  const multi = {id: 'm', properties: {height_m: 9}, geometry: {type: 'MultiPolygon', coordinates: [[square(0, 0, 5)], [square(20, 0, 5)]]}};
  const point = {id: 'p', geometry: {type: 'Point', coordinates: [1, 1]}};
  const tiny = {id: 't', geometry: {type: 'Polygon', coordinates: [[[0, 0], [1, 1]]]}};
  assert.equal(footprintsOf([multi, point, tiny, null], identity).length, 2);
});

test('declutter names a street once, and again only where the street runs a long way across the screen', () => {
  const box = (id, x, y) => ({id, group: 'Gedimino pr.', x, y, w: 60, h: 14, priority: 1});
  const near = declutter([box('a', 100, 100), box('b', 300, 100)], {cap: 4, width: 800, height: 600, groupGap: 400});
  assert.deepEqual(near.map(c => c.id), ['a']);
  const far = declutter([box('a', 100, 100), box('b', 600, 100)], {cap: 4, width: 800, height: 600, groupGap: 400});
  assert.deepEqual(far.map(c => c.id), ['a', 'b']);
  const other = declutter([box('a', 100, 100), {...box('b', 300, 100), group: 'Other g.'}], {cap: 4, width: 800, height: 600, groupGap: 400});
  assert.equal(other.length, 2);
});
