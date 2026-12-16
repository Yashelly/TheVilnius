import assert from 'node:assert/strict';
import test from 'node:test';
import {carryOver, decide, reloadUrl, restoreHop} from '../src/version-check.js';
import {buildLabel, sameBuild} from '../src/build-id.js';
import {createFlightRecorder, describeFlight} from '../src/flight-recorder.js';

const memory = () => { const map = new Map(); return {getItem: k => map.get(k) ?? null, setItem: (k, v) => map.set(k, String(v)), removeItem: k => map.delete(k), map}; };
const old = {commit: 'e4ca548', time: '2026-12-07T16:47Z'}, fresh = {commit: 'abc1234', time: '2026-12-07T19:30Z'};

test('a stale page reloads once, then shows a notice for the same target', () => {
  const storage = memory();
  let now = 1000;
  assert.equal(decide({build: fresh, latest: fresh, storage}), 'current');
  assert.equal(decide({build: {commit: 'dev', time: null}, latest: fresh, storage}), 'unknown');
  assert.equal(decide({build: old, latest: null, storage}), 'unknown');
  assert.equal(decide({build: old, latest: fresh, storage, now: () => now}), 'reload');
  carryOver({latest: fresh, carried: {}, storage, now: () => now});
  assert.equal(decide({build: old, latest: fresh, storage, now: () => now + 5000}), 'notice');
  assert.equal(decide({build: old, latest: fresh, storage, now: () => now + 11 * 60 * 1000}), 'reload');
  assert.equal(reloadUrl('https://x.dev/?perf=1', fresh), 'https://x.dev/?perf=1&v=abc1234');
});

test('the reload carries the crash marker and the killed load\'s flight log across', () => {
  const storage = memory();
  carryOver({latest: fresh, carried: {'vt-load-guard-v1': '{"at":1,"profile":"low"}', 'vilnius-tycoon:flight': '{"started":1,"events":[]}'}, storage});
  storage.removeItem('vt-load-guard-v1');                    // pagehide of the stale page clears the marker
  storage.setItem('vilnius-tycoon:flight', '{"started":2,"events":[]}');  // and its recorder wrote its own log
  restoreHop(storage);
  assert.equal(storage.getItem('vt-load-guard-v1'), '{"at":1,"profile":"low"}');
  assert.equal(storage.getItem('vilnius-tycoon:flight'), '{"started":1,"events":[]}');
  storage.setItem('vilnius-tycoon:flight', '{"started":3,"events":[]}');
  restoreHop(storage);                                          // only once
  assert.equal(storage.getItem('vilnius-tycoon:flight'), '{"started":3,"events":[]}');
});

test('the flight recorder names the build that died', () => {
  const storage = memory();
  const recorder = createFlightRecorder({storage, build: old, now: () => 0});
  recorder.record({type: 'start', key: '3,3', predicted: 1});
  const next = createFlightRecorder({storage, build: fresh, now: () => 1});
  assert.match(describeFlight(next.previous)[0], /^previous load \(build e4ca548 12-07 16:47Z\) ended unexpectedly/);
  assert.ok(sameBuild(old, {...old}));
  assert.equal(buildLabel(fresh), 'abc1234 12-07 19:30');
});
