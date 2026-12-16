import assert from 'node:assert/strict';
import test from 'node:test';
import {bearing, derivedHome, resolveExperience} from '../src/experience.js';

const project = ([lon, lat]) => [(lon - 25) * 64000, (54.7 - lat) * 111320];
const close = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} != ${b}`);
const BBOX = [25.2, 54.65, 25.3, 54.75];

test('bearing points along compass directions', () => {
  close(bearing([25, 54], [25, 55]), 0);
  close(bearing([25, 54], [26, 54]), 90, 0.5);
  close(bearing([25, 54], [25, 53]), 180);
  close(bearing([25, 54], [24, 54]), 270, 0.5);
  const b = bearing([25, 54], [24.9, 53.9]);
  assert.ok(b > 180 && b < 270);
});

test('home derives from the first landmark inside the bbox', () => {
  const data = {bbox: BBOX, landmarks: [
    {id: 'far', lon: 26, lat: 54.7},
    {id: 'near', lon: 25.25, lat: 54.7, camera: {eye: [25.25, 54.69], look_at: [25.25, 54.7]}},
    {id: 'other', lon: 25.22, lat: 54.68},
  ]};
  const r = resolveExperience(data, project);
  assert.match(r.home.source, /near/);
  const [x, z] = project([25.25, 54.7]);
  close(r.home.target.x, x); close(r.home.target.z, z);
  close(r.home.azimuth, 0, 1e-9);
  const home = derivedHome(data, 8000);
  close(home.heading_deg, bearing([25.25, 54.69], [25.25, 54.7]));
  assert.equal(r.source.startsWith('derived'), true);
});

test('home heading follows the landmark camera', () => {
  const data = {bbox: BBOX, landmarks: [{id: 'a', lon: 25.25, lat: 54.7, camera: {eye: [25.24, 54.7], look_at: [25.25, 54.7]}}]};
  const home = derivedHome(data, 8000);
  close(home.heading_deg, 90, 0.5);
  assert.equal(home.lon, 25.25);
});

test('home falls back to the bbox centre', () => {
  for (const data of [{bbox: BBOX}, {bbox: BBOX, landmarks: [{id: 'out', lon: 30, lat: 50}]}]) {
    const r = resolveExperience(data, project);
    const [x, z] = project([25.25, 54.7]);
    close(r.home.target.x, x); close(r.home.target.z, z);
    assert.match(r.home.source, /centre/);
    assert.equal(r.home.azimuth, -0);
  }
});

test('a version 1 manifest block is used verbatim', () => {
  const data = {bbox: BBOX, experience: {
    version: 1,
    home: {lon: 25.21, lat: 54.66, distance_m: 400, heading_deg: 90, tilt_deg: 50, source: 'configured: x'},
    bounds: {bbox: [25.21, 54.66, 25.29, 54.74]},
    zoom: {min_distance_m: 10, max_distance_m: 9000, strategic_distance_m: 4000},
    default_hour: '15:30',
  }};
  const r = resolveExperience(data, project);
  assert.equal(r.source, 'manifest');
  const [x, z] = project([25.21, 54.66]);
  close(r.home.target.x, x); close(r.home.target.z, z);
  close(r.home.azimuth, -Math.PI / 2);
  close(r.home.polar, 50 * Math.PI / 180);
  assert.equal(r.home.distance, 400);
  assert.equal(r.home.source, 'configured: x');
  assert.equal(r.minDistance, 10);
  assert.equal(r.maxDistance, 9000);
  assert.equal(r.strategicDistance, 4000);
  assert.equal(r.defaultHour, '15:30');
  const [x0, z0] = project([25.21, 54.66]), [x1, z1] = project([25.29, 54.74]);
  close(r.bounds.minX, Math.min(x0, x1)); close(r.bounds.maxX, Math.max(x0, x1));
  close(r.bounds.minZ, Math.min(z0, z1)); close(r.bounds.maxZ, Math.max(z0, z1));
});

test('zoom range defaults and home distance clamp', () => {
  const small = resolveExperience({bbox: [25.2, 54.69, 25.21, 54.70]}, project);
  const large = resolveExperience({bbox: [25.0, 54.5, 25.5, 54.9]}, project);
  assert.equal(small.minDistance, 6);
  assert.ok(large.maxDistance > small.maxDistance);
  assert.ok(small.maxDistance >= 24);
  for (const r of [small, large]) {
    assert.ok(r.home.distance >= r.minDistance && r.home.distance <= r.maxDistance);
    assert.ok(r.boundsMargin >= 150 && r.boundsMargin <= 1500);
  }
  const clampedHigh = resolveExperience({bbox: BBOX, experience: {version: 1, home: {lon: 25.25, lat: 54.7, distance_m: 99999, heading_deg: 0, tilt_deg: 55}, zoom: {max_distance_m: 5000}}}, project);
  assert.equal(clampedHigh.home.distance, 5000);
  const clampedLow = resolveExperience({bbox: BBOX, experience: {version: 1, home: {lon: 25.25, lat: 54.7, distance_m: 1, heading_deg: 0, tilt_deg: 55}}}, project);
  assert.equal(clampedLow.home.distance, 6);
});

test('invalid default_hour is ignored', () => {
  for (const hour of ['25:00', '7:30', 'noon', 12, undefined, '12:60']) {
    const r = resolveExperience({bbox: BBOX, experience: {version: 1, default_hour: hour}}, project);
    assert.equal(r.defaultHour, null, String(hour));
  }
  assert.equal(resolveExperience({bbox: BBOX}, project).defaultHour, null);
});

test('version 2 block is ignored', () => {
  const data = {bbox: BBOX, experience: {version: 2, home: {lon: 25.21, lat: 54.66, distance_m: 400, heading_deg: 90, tilt_deg: 50}, default_hour: '15:30'}};
  const r = resolveExperience(data, project);
  assert.notEqual(r.source, 'manifest');
  assert.equal(r.defaultHour, null);
  const [x] = project([25.25, 54.7]);
  close(r.home.target.x, x);
});
