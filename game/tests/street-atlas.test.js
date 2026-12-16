import assert from 'node:assert/strict';
import test from 'node:test';
import {existsSync, readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {network} from '../src/street-routing.js';

const root = new URL('../../generated/vilnius/', import.meta.url);
const bundle = new URL('scene.json', root);
test('published municipal map, district access and scheduled journey', {skip: !existsSync(bundle)}, () => {
  const scene = JSON.parse(readFileSync(bundle));
  assert.equal(scene.kind, 'street-atlas');
  const ids = new Set(),
    totals = {};
  function checked(entry, file = entry.file) {
    const bytes = readFileSync(new URL(file, root));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), entry.sha256);
    return JSON.parse(bytes);
  }
  for (const entry of scene.tiles)
    for (const f of checked(entry)) {
      assert.ok(!ids.has(f.id), 'Duplicate tile feature ' + f.id);
      ids.add(f.id);
      const p = f.properties;
      totals[p.kind] = (totals[p.kind] ?? 0) + 1;
      if (['signal', 'sign', 'regulated'].includes(p.kind)) assert.ok(p.source && p.evidence && p.position);
    }
  assert.deepEqual(totals, scene.stats.features);
  for (const detail of scene.details) {
    checked(detail, detail.scene);
    checked(detail.sources);
  }
  checked(scene.overview);
  const graph = network(checked(scene.graph));
  assert.equal(scene.access_checks.length, scene.districts.length);
  for (const probe of scene.access_checks) assert.ok(graph.route(...probe.walk).distance > 0, probe.district);
  const j = scene.journey;
  for (const leg of [
    [j.start, j.board.xy, 1, null, j.board_walk_way],
    [j.alight.xy, j.entrance, 1, j.alight_walk_way],
  ]) {
    const p = graph.route(...leg);
    assert.ok(p.distance > 30 && p.distance < 1000);
    assert.ok(p.offsets.every((offset) => offset < 10));
  }
  for (const [a, b] of [
    [0, 1],
    [1, 2],
  ])
    assert.ok(graph.route(j.interchange[a].xy, j.interchange[b].xy, 1).distance > 0);
  assert.ok(j.shape.length > 5 && j.departure < j.arrival);
  for (const mode of [1, 2, 4]) {
    // End the bicycle probe on the mapped cycle facility serving the outer corridor.
    const p =
      mode === 2
        ? graph.route([25.2864894, 54.6777602], [25.3169405, 54.718738], mode, 1128000304, 1072810241)
        : graph.route(j.start, j.interchange[0].xy, mode);
    assert.ok(p.distance > 5000 && p.distance < 20000, 'Cross-district trip ' + mode);
  }
});
