import test from 'node:test';
import assert from 'node:assert/strict';
import {network} from '../src/street-routing.js';

const pts = [
  [1, [25, 55]],
  [2, [25.001, 55]],
  [3, [25.002, 55]],
  [4, [25.001, 55.001]],
  [5, [25.002, 55.001]],
];
const xy = (id) => new Map(pts).get(id);
const ways = [
  [10, 7, 3, [1, 2]],
  [20, 7, 7, [2, 3]],
  [30, 7, 7, [2, 4, 5, 3]],
];
const graph = (turns = [], barriers = []) => network({vertices: pts, ways, turns, barriers});

test('one-way, private barrier and mode-specific turn restriction', () => {
  const g = graph([{id: 88, via: 2, ways: [10, 20], modes: 4, rule: 'no_right_turn'}]);
  assert.deepEqual(g.route(xy(1), xy(3), 4).coordinates, [1, 2, 4, 5, 3].map(xy));
  assert.deepEqual(g.route(xy(1), xy(3), 1).coordinates, [1, 2, 3].map(xy));
  assert.throws(() => g.route(xy(2), xy(1), 4), /No connected/);
  assert.throws(() => graph([], [[2, 1]]).route(xy(1), xy(3), 2), /No connected/);
});
test('only-turn with a via way and mid-edge endpoint direction', () => {
  const g = network({
    vertices: pts,
    ways: [
      [10, 7, 7, [1, 2]],
      [20, 7, 7, [2, 3]],
      [30, 7, 7, [3, 5]],
      [40, 7, 7, [3, 4]],
    ],
    barriers: [],
    turns: [{id: 8, via: null, ways: [10, 20, 30], modes: 4, rule: 'only_straight_on'}],
  });
  assert.ok(g.route(xy(1), xy(4), 4).coordinates.some((p) => p[1] === xy(5)[1] && p[0] === xy(5)[0]));
  const first = [25.00025, 55],
    last = [25.00075, 55];
  assert.ok(graph().route(first, last, 4).distance < 35);
  assert.throws(() => graph().route(last, first, 4), /No connected/);
});
test('spatial crossing on a different level never creates a connection', () => {
  const g = network({
    vertices: [
      [1, [25, 55]],
      [2, [25.002, 55]],
      [3, [25.001, 54.999]],
      [4, [25.001, 55.001]],
    ],
    ways: [
      [10, 7, 7, [1, 2]],
      [20, 7, 7, [3, 4]],
    ],
    turns: [],
    barriers: [],
  });
  assert.throws(() => g.route([25, 55], [25.001, 55.001], 1), /No connected/);
  assert.throws(() => g.route([26, 55], [25.001, 55], 1), /within 55 m/);
});
