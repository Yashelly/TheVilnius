import test from 'node:test';
import assert from 'node:assert/strict';
import {CLICK, describe, isClick, nearestOnLine, selectableType, textAngle} from '../src/hud/selectable.js';

const feature = (id, properties) => ({id, properties});

test('buildings, named streets, bridges, stops, monuments, fountains, named water and transit vehicles are selectable', () => {
  assert.equal(selectableType(feature('building-osm-way-1', {height_m: 12})), 'building');
  assert.equal(selectableType(feature('x', {}), {name: 'Cathedral', parts: []}), 'building');
  assert.equal(selectableType(feature('osm-way-2-road-0', {kind: 'road', name: 'Gedimino pr.', highway: 'primary'})), 'street');
  assert.equal(selectableType(feature('osm-way-3-bridge-0', {kind: 'bridge'})), 'bridge');
  assert.equal(selectableType(feature('osm-node-4-platform-0', {kind: 'platform', name: 'Arkikatedra'})), 'stop');
  assert.equal(selectableType(feature('osm-node-5-memorial-0', {kind: 'memorial'})), 'monument');
  assert.equal(selectableType(feature('fountain-way-6', {kind: 'fountain'})), 'fountain');
  assert.equal(selectableType(feature('7', {kind: 'water', name: 'Neris', waterType: 'river'})), 'water');
  for (const kind of ['bus', 'trolleybus', 'tram', 'ferry', 'vehicle']) assert.equal(selectableType(null, null, {properties: {kind}}), 'vehicle', kind);
});

test('ground, grass, unnamed water, unnamed street surface, lamps, trees and other small things are empty space', () => {
  assert.equal(selectableType(feature('osm-relation-1-cover', {cover: 'meadow'})), null);
  assert.equal(selectableType(feature('vilnius-mowing-1', {cover: 'lawn'})), null);
  assert.equal(selectableType(feature('osm-way-8-water-0', {kind: 'water'})), null);
  assert.equal(selectableType(feature('osm-way-8-road-0', {kind: 'road', highway: 'service'})), null);
  assert.equal(selectableType(feature('osm-way-9-path-0', {kind: 'path', highway: 'footway'})), null);
  assert.equal(selectableType(feature('va-lamp', {height: 4.5, style: 'bowl'})), null);
  assert.equal(selectableType(feature('osm-lamp-1', {kind: 'street_lamp'})), null);
  assert.equal(selectableType(feature('osm-node-1-tree-0', {kind: 'tree', height_m: 9})), null);
  for (const kind of ['crossing', 'signal', 'sign', 'plaza', 'billboard', 'poster-column', 'rail', 'regulated', 'court']) assert.equal(selectableType(feature('f', {kind})), null, kind);
  for (const kind of ['pedestrian', 'car', 'van']) assert.equal(selectableType(null, null, {properties: {kind}}), null, kind);
  assert.equal(selectableType(null), null);
});

test('a named thing leads with its name and carries its kind; an unnamed one leads with its kind and carries its address', () => {
  const named = describe('building', feature('building-1', {height_m: 10, activity: {mappedName: 'Town Hall', addresses: [{label: 'Didžioji g. 31'}]}, building_type: 'government'}));
  assert.deepEqual([named.title, named.subtitle, named.detail], ['Town Hall', 'Government building', 'Didžioji g. 31']);
  const plain = describe('building', feature('building-2', {height_m: 10, building_type: 'apartments', activity: {addresses: [{label: 'Tilto g. 7'}], use: 'residential'}}));
  assert.deepEqual([plain.title, plain.subtitle, plain.detail], ['Apartment building', '', 'Tilto g. 7']);
  const bare = describe('building', feature('building-3', {height_m: 6, building_type: 'yes'}));
  assert.deepEqual([bare.title, bare.subtitle, bare.detail], ['Building', '', '']);
  const byUse = describe('building', feature('building-4', {height_m: 6, building_type: 'yes', activity: {use: 'office', addresses: []}}));
  assert.equal(byUse.title, 'Office building');
  assert.equal(describe('building', feature('b', {height_m: 5, building_type: 'school', name: 'Gymnasium'})).family, 'education');
  assert.equal(describe('building', feature('b', {height_m: 5, building_type: 'kindergarten'})).title, 'Kindergarten');
  const fuel = describe('building', feature('b', {height_m: 5, activity: {premises: [{category: 'fuel'}], addresses: [{label: 'Savanorių pr. 1'}]}}));
  assert.deepEqual([fuel.title, fuel.subtitle, fuel.detail, fuel.family], ['Fuel station', '', 'Savanorių pr. 1', 'fuel']);
  const landmark = describe('building', feature('b', {height_m: 30}), {name: 'Vilnius Cathedral'});
  assert.equal(landmark.title, 'Vilnius Cathedral');
  // The curated name leads and the register's long name is kept for the details; where they are the same there is nothing to add.
  const cathedral = describe('building', feature('b', {height_m: 20, name: 'Vilnius Cathedral', activity: {mappedName: 'Vilniaus Šv. Stanislovo ir Šv. Vladislovo arkikatedra bazilika'}}));
  assert.deepEqual([cathedral.title, cathedral.official], ['Vilnius Cathedral', 'Vilniaus Šv. Stanislovo ir Šv. Vladislovo arkikatedra bazilika']);
  assert.equal(describe('building', feature('b', {height_m: 20, name: 'Town Hall', activity: {mappedName: 'Town Hall'}})).official, '');
  // A street says only its name: the kind under it ("Main road") adds nothing.
  assert.deepEqual(describe('street', feature('r', {kind: 'road', highway: 'primary', name: 'Kalvarijų g.'})), {type: 'street', family: 'street', title: 'Kalvarijų g.', subtitle: '', detail: '', official: ''});
  assert.equal(describe('bridge', feature('r', {kind: 'bridge'})).title, 'Bridge');
  assert.equal(describe('bridge', feature('r', {kind: 'bridge', name: 'Green Bridge'})).subtitle, 'Bridge');
  assert.deepEqual(describe('stop', feature('p', {kind: 'platform', name: 'Rotušė'})).title, 'Rotušė');
  assert.equal(describe('stop', feature('p', {kind: 'platform'})).title, 'Stop');
  assert.equal(describe('monument', feature('m', {kind: 'memorial'})).title, 'Memorial');
  assert.equal(describe('water', feature('w', {kind: 'water', name: 'Neris', waterType: 'river'})).subtitle, 'River');
  const bus = describe('vehicle', null, null, {properties: {kind: 'trolleybus', name: '4 · Žemieji Paneriai'}});
  assert.deepEqual([bus.title, bus.subtitle], ['4 · Žemieji Paneriai', 'Trolleybus']);
});

test('no placeholder ever reaches the screen: the words Object and Selected object are never produced', () => {
  const samples = [
    ['building', feature('b', {height_m: 1})], ['building', feature('b', {})], ['street', feature('s', {kind: 'road', name: 'X g.'})], ['bridge', feature('b', {kind: 'bridge'})],
    ['stop', feature('p', {kind: 'platform'})], ['monument', feature('m', {kind: 'monument'})], ['fountain', feature('f', {kind: 'fountain'})], ['water', feature('w', {kind: 'water', name: 'Lake'})],
  ];
  for (const [type, f] of samples) {
    const d = describe(type, f);
    assert.ok(d.title.length > 1, type);
    assert.doesNotMatch(`${d.title} ${d.subtitle} ${d.detail}`, /object|undefined|null/i, type);
  }
  assert.equal(describe('vehicle', null, null, {properties: {kind: 'vehicle'}}).title, 'Vehicle');
  assert.equal(describe('nothing', feature('x', {})), null);
});

test('an identifier the data builders made up is not a name', () => {
  assert.equal(describe('fountain', feature('f', {kind: 'fountain', name: 'Fountain candidate way 319795069'})).title, 'Fountain');
  assert.equal(describe('monument', feature('m', {kind: 'memorial', name: 'node 123456789'})).title, 'Memorial');
  assert.equal(describe('fountain', feature('f', {kind: 'fountain', name: 'Neptune Fountain'})).title, 'Neptune Fountain');
  assert.equal(selectableType(feature('w', {kind: 'water', name: 'way 4567890'})), null);
});

test('the nearest point of a street and its direction', () => {
  const line = [[0, 0], [100, 0], [100, 100]];
  const a = nearestOnLine(line, [40, 12]);
  assert.deepEqual([a.x, a.z, a.dx, a.dz], [40, 0, 1, 0]);
  assert.equal(a.distance, 12);
  const b = nearestOnLine(line, [130, 60]);
  assert.deepEqual([b.x, b.z, b.dx, b.dz], [100, 60, 0, 1]);
  assert.equal(nearestOnLine([[0, 0]], [1, 1]), null);
});

test('street names keep the text upright', () => {
  const deg = radians => Math.round(radians * 180 / Math.PI);
  assert.equal(deg(textAngle(0, 0, 10, 0)), 0);
  assert.equal(deg(textAngle(0, 0, 10, 10)), 45);
  assert.equal(deg(textAngle(10, 10, 0, 0)), 45);          // the same line read the other way round
  assert.equal(deg(textAngle(0, 0, -10, 10)), -45);
  assert.ok(Math.abs(textAngle(0, 0, 0, 10)) <= Math.PI / 2 + 1e-9);
});

test('a click is told from a drag by movement and time, for mouse, pen and touch', () => {
  assert.ok(isClick({dx: 1, dy: 2, ms: 120}));
  assert.ok(!isClick({dx: 8, dy: 0, ms: 80}), 'moved too far');
  assert.ok(!isClick({dx: 0, dy: 0, ms: 900}), 'held too long');
  assert.ok(isClick({dx: 8, dy: 0, ms: 120, pointerType: 'touch'}), 'a finger moves a little more than a mouse');
  assert.ok(!isClick({dx: 14, dy: 0, ms: 120, pointerType: 'touch'}));
  assert.ok(CLICK.touch.distance > CLICK.mouse.distance);
  assert.ok(isClick({dx: 0, dy: 0, ms: 100, pointerType: 'unknown'}), 'an unknown pointer is treated like a mouse');
});
