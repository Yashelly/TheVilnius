// ?night=2 (docs/evidence/night-look/REPORT.md): night grade, window shares by use and hour, facade wash codes.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {setSkyLook, skyState} from '../src/sun.js';
import {landmarkMaterial} from '../src/architecture.js';
import {activityIndex, activityMap, inHousing, lightState, nightTone, noteHousing, setBuildingTime, setNightLook} from '../src/building-light.js';
import {recordWash, splitCatalog} from '../src/night-look.js';
import {bridgeStrips, pointGlow} from '../src/night-structures.js';

const config = JSON.parse(readFileSync(new URL('../../configs/vilnius-building-activity.json', import.meta.url), 'utf8'));
const luma = hex => [16, 8, 0].map(s => (hex >> s) & 255).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0) / 255;

test('the cool night keeps the day, lifts the night fill and stays blue', () => {
  setSkyLook(1);
  const oldNight = skyState(-30), oldDay = skyState(40);
  setSkyLook(2);
  try {
    assert.deepEqual(skyState(40), {...oldDay, ...skyState(40)});  // same keys of the day look keep their values
    for (const key of Object.keys(oldDay)) assert.deepEqual(skyState(40)[key], oldDay[key], key);
    const night = skyState(-30);
    assert.ok(night.nightFill > 2 * oldNight.hemisphereIntensity);
    assert.ok(luma(night.fog) > luma(oldNight.fog));
    const blue = hex => (hex & 255) > ((hex >> 16) & 255);
    assert.ok(blue(night.fog) && blue(night.zenith) && blue(night.hemisphereSky));
    assert.ok(night.moonIntensity > 0 && skyState(1.5).moonIntensity === 0);
    // Blue hour: the haze darkens monotonically between sunset and night while the fill comes up.
    let last = Infinity, fill = -1;
    for (let e = 0; e >= -14; e -= 1) {
      const s = skyState(e);
      assert.ok(luma(s.fog) <= last + 1e-9 && s.nightFill >= fill);
      last = luma(s.fog); fill = s.nightFill;
    }
  } finally {
    setSkyLook(1);
  }
});

test('window shares come from the configured table by use and hour', () => {
  setNightLook({...config, lit: new Map([['building-osm-way-111866535', {tint: 'warm', strength: 0.8, falloff: 'up'}]])});
  try {
    const at = (profile, hour, day = 3, other = {}) => lightState({profile, ...other}, {hour, day, night: 1}).fraction;
    assert.ok(at('office', 2) < 0.05 && at('office', 10) > 0.6);
    assert.ok(at('residential', 20) > 0.4 && at('residential', 3) < 0.06);
    assert.ok(at('hotel', 2) > at('office', 2) && at('hotel', 20) < at('residential', 20));
    assert.ok(at('residential', 22, 3, {tall: true}) < at('residential', 22));
    assert.ok(Math.abs(at('residential', 21.5) - (at('residential', 21) + at('residential', 22)) / 2) < 1e-9);
    assert.equal(lightState({profile: 'office'}, {hour: 2, day: 3, night: 1}).byFloor, true);
    // A tower with a facade wash and its own lit floors: B carries the strength, A the codes.
    const i = activityIndex({profile: 'office'}, {id: 'building-osm-way-111866535', properties: {height_m: 20}});
    setBuildingTime(3, 23, 1);
    const data = activityMap.value.image.data;
    assert.equal(data[4 * i + 2], Math.round(0.8 * 255));
    assert.equal(data[4 * i + 3], 0 | 1 << 2 | 128);
  } finally {
    setNightLook({});
  }
  assert.equal(lightState({profile: 'office'}, {hour: 2, day: 3, night: 1}).byFloor, undefined);
});

test('with the sun up the cool night look is the default look', () => {
  for (const e of [1.5, 2, 5, 9.2, 13, 40]) {
    setSkyLook(1);
    const before = skyState(e);
    setSkyLook(2);
    const after = skyState(e);
    setSkyLook(1);
    for (const key of Object.keys(before)) assert.deepEqual(after[key], before[key], `${key} at ${e}°`);
    assert.equal(after.nightFill, 0);
    assert.equal(after.waterFloor, 0.12);
    assert.equal(after.moonIntensity, 0);
    assert.equal(after.glow, 0);
  }
});

test('inventory records become wall washes, bridge strips and point glows', () => {
  const catalog = {records: [
    {id: 'a', kind: 'building', footprint: 'building-osm-way-1', lit: 'facade', tint: 'warm', strength: .8, falloff: 'up', status: 'documented'},
    {id: 'b', kind: 'building', footprint: 'building-osm-way-2', lit: 'signage', tint: 'cool', strength: .45, status: 'estimated'},
    {id: 'c', kind: 'bridge', footprint: 'osm-way-3-bridge-0', lit: 'railing', tint: 'warm', strength: .6},
    {id: 'd', kind: 'monument', point: [25.28, 54.68], tint: 'warm', strength: .35},
    {id: 'e', kind: 'building', point: [25.3, 54.7], tint: 'warm', strength: .4},
  ]};
  const {lit, bridges, points} = splitCatalog(catalog);
  assert.deepEqual(lit.get('building-osm-way-1'), {tint: 'warm', strength: .8, falloff: 'up'});
  assert.equal(lit.get('building-osm-way-2').falloff, 'signage');
  assert.equal(bridges.get('osm-way-3-bridge-0').lit, 'railing');
  assert.deepEqual(points.map(p => p.id), ['d', 'e']);
  assert.equal(recordWash({lit: 'crown', tint: 'cool', strength: .4}).falloff, 'crown');
  // A 40 m by 12 m deck: strips on the two long edges only, at railing height above the deck.
  const ring = [[0, 0], [40, 0], [40, 12], [0, 12], [0, 0]];
  const strips = bridgeStrips(ring, () => 10, 'railing', [1, .7, .4]);
  const ys = strips.positions.filter((_, i) => i % 3 === 1);
  assert.ok(Math.min(...ys) >= 10.2 && Math.max(...ys) <= 11.8);
  assert.equal(strips.positions.length / 3, 2 * 7 * 12);
  const under = bridgeStrips(ring, () => 10, 'underside', [1, 1, 1]);
  assert.ok(Math.max(...under.positions.filter((_, i) => i % 3 === 1)) < 10);
  assert.equal(pointGlow(0, 0, 0, [1, 1, 1]).glow.length / 4, pointGlow(0, 0, 0, [1, 1, 1]).positions.length / 3);
});

test('crown and signage washes carry the storeys; unknown use in housing follows the housing profile', () => {
  setNightLook({...config, lit: new Map([['tower', {tint: 'cool', strength: .4, falloff: 'crown'}]])});
  try {
    const i = activityIndex({profile: 'office'}, {id: 'tower', properties: {height_m: 65}});
    setBuildingTime(3, 23, 1);
    const {data, width} = {data: activityMap.value.image.data, width: activityMap.value.image.width};
    assert.equal(activityMap.value.image.height, 2);
    assert.equal(data[4 * (width + i)], 20);
    assert.equal(data[4 * i + 3] >> 2 & 3, 2);
    assert.equal(nightTone.value, 1);
    // A tile feature with neither floors nor a height: the storeys measured on its wall, not one storey.
    const bare = activityIndex({profile: 'office'}, {id: 'tower', properties: {}}, 23.6);
    assert.equal(activityMap.value.image.data[4 * (activityMap.value.image.width + bare)], 24);
    const square = (id, x, profile) => ({id, geometry: {type: 'Polygon', coordinates: [[[x, 54.7], [x + 1e-4, 54.7], [x + 1e-4, 54.7001], [x, 54.7]]]},
      properties: {buildingLight: {profile}}});
    const homes = [0, 1, 2, 3].map(k => square('h' + k, 25.28 + k * 3e-4, 'residential'));
    const offices = [0, 1, 2, 3].map(k => square('o' + k, 25.30 + k * 3e-4, 'office'));
    const unknownHome = square('u1', 25.2805, 'unknown'), unknownOffice = square('u2', 25.3005, 'unknown');
    noteHousing([...homes, ...offices, unknownHome, unknownOffice]);
    assert.ok(inHousing(unknownHome) && !inHousing(unknownOffice));
    const a = activityIndex({profile: 'unknown'}, unknownHome), b = activityIndex({profile: 'residential'}, homes[0]);
    assert.equal(a, b);
  } finally {
    setNightLook({});
    setBuildingTime(3, 12, 0);
  }
  assert.equal(nightTone.value, 0);
});

test('authored landmarks take the night tone, and a dark finish is lifted at night only', () => {
  const shader = {uniforms: {}, fragmentShader: '#include <common>\n#include <emissivemap_fragment>'};
  landmarkMaterial().onBeforeCompile(shader);
  assert.equal(shader.uniforms.nightTone, nightTone);
  assert.match(shader.fragmentShader, /if \(nightTone > 0\.0\)/);
  assert.match(shader.fragmentShader, /toneLift/);
  assert.equal(landmarkMaterial().customProgramCacheKey(), 'landmark-tone-1');
});

// Twilight (docs/evidence/twilight-fill): near the horizon, with the daylight weaker than the night, the night is
// held on (fill, colours, exposure); a bright summer evening keeps the first version's values exactly.
test('the night is held through a dark twilight and leaves a bright evening alone', async () => {
  const {lightAt} = await import('../src/start-time.js');
  setSkyLook(2);
  try {
    const vilnius = [54.687, 25.28];
    const dusk = lightAt(Date.UTC(2026, 11, 4, 13, 45), ...vilnius, [0, 0, 0]);   // 15:45 local, 4 December
    const night = lightAt(Date.UTC(2026, 11, 4, 20, 0), ...vilnius, [0, 0, 0]);
    assert.ok(dusk.hemisphere.intensity >= night.hemisphere.intensity - 1e-9);
    assert.ok(dusk.exposure >= night.exposure - 1e-9);
    const june = lightAt(Date.UTC(2026, 5, 4, 16, 0), ...vilnius, [400, 300, 120]);  // 19:00 local, 4 June
    const plain = skyState(june.sun.elevation);
    assert.equal(june.hemisphere.sky, plain.hemisphereSky);
    assert.equal(june.exposure, plain.exposure);
    assert.equal(june.background, plain.fog);
    assert.equal(skyState(3).moonIntensity, 0);
  } finally { setSkyLook(1); }
});
