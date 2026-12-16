import test from 'node:test';
import assert from 'node:assert/strict';
import {parseFlags, frameStats, densestBlock, presetList, createPerf} from '../src/perf.js';

test('flags: none, perf, loop, bench and shots', () => {
  assert.deepEqual(parseFlags(''), {enabled: false, loop: false, bench: false, shots: false});
  assert.deepEqual(parseFlags('?perf=1'), {enabled: true, loop: false, bench: false, shots: false});
  assert.deepEqual(parseFlags('?perf=loop'), {enabled: true, loop: true, bench: false, shots: false});
  assert.deepEqual(parseFlags('?bench=1&scene=x'), {enabled: true, loop: true, bench: true, shots: false});
  assert.deepEqual(parseFlags('?shots=1'), {enabled: false, loop: false, bench: false, shots: true});
  assert.equal(parseFlags('?perf=0').enabled, false);
});

test('frame statistics use nearest-rank percentiles', () => {
  assert.equal(frameStats([]).frames, 0);
  const intervals = Array.from({length: 100}, (_, i) => i + 1);
  assert.deepEqual(frameStats(intervals), {frames: 100, median_ms: 50, p95_ms: 95, worst_ms: 100});
  assert.deepEqual(frameStats([8.333, 8.334, 30]), {frames: 3, median_ms: 8.33, p95_ms: 30, worst_ms: 30});
});

test('densest block picks the fullest grid cell', () => {
  const square = (x, z) => ({geometry: {type: 'Polygon', coordinates: [[[x, z], [x + 1, z], [x, z + 1]]]}});
  const features = [square(10, 10), square(20, 30), square(40, 40), square(500, 500),
    {geometry: {type: 'MultiPolygon', coordinates: [[[[30, 20], [31, 20], [30, 21]]]]}}];
  const block = densestBlock(features, ([x, z]) => [x, z], 150);
  assert.deepEqual(block, {x: 25, z: 25, buildings: 4});
  assert.deepEqual(densestBlock([], p => p), {x: 0, z: 0, buildings: 0});
});

test('presets cover overview, every view and its approach variant', () => {
  const views = [
    {id: 'cathedral', name: 'Cathedral'},
    {id: 'villa', name: 'Villa', approach: {eye: [0, 0]}},
    {id: 'gedimino', name: 'Gediminas Avenue'},
    {id: 'square', name: 'Square', approach: {eye: [0, 0]}}
  ];
  const kinds = {gedimino: 'street', square: 'road'};
  const presets = presetList(views, view => kinds[view.id] ?? 'landmark');
  assert.deepEqual(presets.map(p => p.id), ['overview', 'cathedral', 'villa', 'villa:approach', 'gedimino', 'square', 'square:approach']);
  assert.deepEqual(presets.at(-1), {id: 'square:approach', label: 'Square · Eye level', kind: 'road-approach'});
  assert.equal(presets[3].label, 'Villa · Street approach');
});

test('shadow pass is separated from the main pass', () => {
  const info = {autoReset: true, render: {calls: 0, triangles: 0}, memory: {geometries: 1, textures: 2},
    reset() { this.render.calls = 0; this.render.triangles = 0; }};
  const draw = (calls, triangles) => { info.render.calls += calls; info.render.triangles += triangles; };
  const renderer = {
    info,
    domElement: {width: 10, height: 10},
    getPixelRatio: () => 1,
    shadowMap: {needsUpdate: true, render() { if (this.needsUpdate) draw(7, 700); }},
    render() { this.shadowMap.render(); draw(3, 30); }
  };
  const perf = createPerf(renderer);
  assert.equal(info.autoReset, false);
  perf.render();
  assert.deepEqual(perf.snapshot().shadow, {calls: 7, triangles: 700});
  assert.deepEqual(perf.snapshot().main, {calls: 3, triangles: 30});
  renderer.shadowMap.needsUpdate = false;
  perf.render();
  assert.deepEqual(perf.snapshot().shadow, {calls: 0, triangles: 0});
  assert.deepEqual(perf.snapshot().main, {calls: 3, triangles: 30});
});

test('seeded random repeats its sequence and stays in [0, 1)', async () => {
  const {seededRandom} = await import('../src/perf.js');
  const a = seededRandom(7), b = seededRandom(7);
  const first = Array.from({length: 50}, a);
  assert.deepEqual(first, Array.from({length: 50}, b));
  assert.ok(first.every(v => v >= 0 && v < 1));
  assert.notDeepEqual(first, Array.from({length: 50}, seededRandom(8)));
});
