import test from 'node:test';
import assert from 'node:assert/strict';
import {deriveCrossingYields} from '../scripts/derive-transit-crossings.mjs';

const lat = 54.68, lon = 25.28, mx = 111320 * Math.cos(lat * Math.PI / 180), mz = 111132;
const point = (x, y) => [lon + x / mx, lat + y / mz];
const shape = points => {
  let metre = 0;
  return points.map(([x, y], i) => {
    if (i) metre += Math.hypot(x - points[i - 1][0], y - points[i - 1][1]);
    return [...point(x, y), metre];
  });
};
const shapes = {
  east: shape([[-50, 0], [0, 0], [50, 0]]),
  eastDuplicate: shape([[-50, 0], [0, 0], [50, 0]]),
  north: shape([[0, -50], [0, 0], [0, 50]]),
};
const service = {
  shapes,
  patterns: Object.keys(shapes).map(key => ({shape: key})),
  trips: Object.keys(shapes).map((_, i) => ['trip' + i, 'line', 'bus', '', i]),
};
const network = {lanes: [{way: 42, coordinates: [point(-50, 0), point(50, 0)]}]};
const config = {version: 1, intersections: [{id: 'junction', bbox: [...point(-8, -8), ...point(8, 8)], atGradeWays: [42]}]};

test('bakes offset crossings in the reviewed footprint and ignores the two coincident eastbound paths', () => {
  const {crossingYields, intersections} = deriveCrossingYields(service, network, config);
  assert.deepEqual(intersections, [{id: 'junction', shapes: 3, pairs: 2}]);
  assert.deepEqual(crossingYields.map(pair => pair.map(leg => leg[0])), [['east', 'north'], ['eastDuplicate', 'north']]);
  for (const pair of crossingYields) for (const [id, from, to] of pair) {
    const metre = id === 'north' ? 48.25 : 51.75;
    assert.ok(from <= metre && to > metre, 'covers centre crossing on the offset paths');
  }
});

test('skips crossings near a mapped grade separation and outside the configured junction', () => {
  const elevated = {lanes: [...network.lanes, {way: 80, bridge: true, layer: 1, coordinates: [point(0, -50), point(0, 50)]}]};
  assert.deepEqual(deriveCrossingYields(service, elevated, config).crossingYields, []);
  const away = {version: 1, intersections: [{...config.intersections[0], bbox: [...point(18, -8), ...point(25, 8)]}]};
  assert.deepEqual(deriveCrossingYields(service, network, away).crossingYields, []);
  assert.throws(() => deriveCrossingYields(service, {lanes: []}, config), /No mapped at-grade/);
});


test('a turn that only merges onto the same directed path is not a crossing', () => {
  const merge = shape([[-25, -25], [0, 0], [50, 0]]);
  const merging = {...service, shapes: {east: shapes.east, merge},
    patterns: [{shape: 'east'}, {shape: 'merge'}], trips: service.trips.slice(0, 2)};
  assert.deepEqual(deriveCrossingYields(merging, network, config).crossingYields, []);
  const reviewed = {version:1, intersections:[{...config.intersections[0],turnNode:point(0,0)}]};
  const result = deriveCrossingYields(merging, network, reviewed);
  assert.equal(result.crossingYields.length,1);
  for (const [id, from, to] of result.crossingYields[0]) {
    const m=merging.shapes[id][1][2];
    assert.ok(from<=m-6 && to>=m+9);
  }
});

test('a reviewed turn protects both passes of a simplified straight route without a node vertex', () => {
  const turn = shape([[0, -50], [0, 0], [50, 0]]);
  const twice = shape([[-50, 0], [50, 0], [50, 50], [-50, 50], [-50, 0], [50, 0]]);
  const fixture = {...service, shapes: {turn, twice},
    patterns: [{shape: 'turn'}, {shape:'twice'}], trips:service.trips.slice(0,2)};
  const reviewed = {version:1, intersections:[{...config.intersections[0],turnNode:point(0,0)}]};
  const {crossingYields} = deriveCrossingYields(fixture, network, reviewed);
  assert.equal(crossingYields.length, 2);
  for (const m of [50, 350]) {
    assert.ok(crossingYields.some(pair => pair.some(([id,from,to]) => id==='twice' && from<=m-6 && to>=m+9)));
  }
});
