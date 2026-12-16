import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import {computeTile} from '../src/geometry.js';
import {wrapV1, tileInfo} from '../src/tile-build.js';
import {exportCentred} from './lib/tile-signatures.mjs';

test('deck finish stays below the upper asphalt and both bank joins survive tiled export', () => {
  const point = (x, y) => [25 + x / 64000, 54 + y / 111132];
  const bbox = [...point(-100,-100), ...point(100,100)];
  const line = (id, coordinates, properties) => ({
    type: 'Feature', id, geometry: {type: 'LineString', coordinates}, properties,
  });
  const ends = [point(-20,0),point(20,0)];
  const road = {kind: 'road', highway: 'primary', surface: 'asphalt', width: 7, lanes: 2};
  const pavement = {kind: 'path', highway: 'footway', surface: 'paving_stones', width: 2};
  const foot = [point(-20,18),point(0,18),point(20,18)];
  const deck = {
    type: 'Feature', id: 'raised-deck',
    geometry: {type: 'Polygon', coordinates: [[point(-20,-8),point(20,-8),point(20,8),point(-20,8),point(-20,-8)]]},
    properties: {kind: 'bridge', structure: 'deck-outline', deck_axis: ends, deck_lift_m: 5, surface: 'grass'},
  };
  const features = [deck,
    line('upper', ends, {...road, kind: 'bridge', deck_outline_id: deck.id}),
    line('approach', [point(-65,0),ends[0]], {...road, end_deck_join: {target: deck.id, width_m: 7}}),
    line('footbridge', foot, {...pavement, kind: 'bridge', standalone_deck: true,
      deck_profile: foot.map((p,i) => [...p,i === 1 ? 2 : 0])}),
    line('foot-approach', [foot[2],point(65,18)], {...pavement, start_deck_join: {target: 'footbridge', width_m: 2}}),
    line('underpass', [point(0,-50),point(0,50)], road),
  ];
  const collection = features => ({type: 'FeatureCollection', features});
  const scene = {version: 1, title: 'Bridge finish fixture', bbox, buildings: collection([]),
    geography: collection(features), terrain: {bbox, rows: 2, columns: 2, elevations: [0,0,0,0]}, landmarks: []};
  const tile = wrapV1(scene);
  const split = exportCentred(scene);
  const heights = geometry => geometry.attributes.position.array.filter((_,i) => i % 3 === 1);
  try {
    for (const [tiles,manifest] of [[[tile],tile.manifest],[split.tiles,split.manifest]]) {
      const results = tiles.map(t => computeTile(t,tileInfo(manifest)));
      const meshes = results.flatMap(r => r.items.filter(i => i.type === 'mesh'));
      const finish = meshes.find(i => i.material === 'geo:court');
      assert.ok(finish, 'exposed deck median must use turf');
      assert.ok(heights(finish.geometry).every(y => Math.abs(y - 5.5) < .001));
      const decks = results.flatMap(r => r.decks);
      const upper = decks.find(d => d.id === deck.id).street.surfaces.find(s => s.kind === 'asphalt');
      assert.ok(heights(upper.geometry).every(y => Math.abs(y - 5.62) < .001));
      const street = results.flatMap(r => r.street.surfaces);
      const roadway = street.filter(s => s.kind === 'asphalt').flatMap(s => [...heights(s.geometry)]);
      assert.ok(Math.max(...roadway) > 5.6 && Math.min(...roadway) < .7, 'road approach reaches deck and ground');
      const walking = street.filter(s => s.kind === 'pavement').flatMap(s => [...heights(s.geometry)]);
      // The footbridge rises 2 m at its middle and meets its approach at the ground: its ends rise 0 and a deck no
      // longer stands 2.8 m above its approaches (docs/BRIDGES-TUNNELS.md).
      const footDeck = decks.find(d => d.id === 'footbridge').street.surfaces.flatMap(s => [...heights(s.geometry)]);
      assert.ok(Math.max(...footDeck) > 2.5, 'footbridge deck rises over its middle');
      assert.ok(Math.min(...walking) < 1 && Math.max(...walking) < 1.2, 'paved path meets the footbridge end at the ground');
      assert.ok(Math.abs(Math.min(...footDeck) - Math.max(...walking)) < 0.25, 'no step between path and footbridge end');
    }
  } finally {
    fs.rmSync(split.dir,{recursive: true,force: true});
  }
});
