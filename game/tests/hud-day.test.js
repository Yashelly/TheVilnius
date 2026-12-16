import test from 'node:test';
import assert from 'node:assert/strict';
import {dayProfile, formatMinutes, fractionToMinute, minuteToFraction, parseMinutes, phaseName, quickMoments, skyGradient} from '../src/hud/day-model.js';
import {createTimeDriver} from '../src/hud/time-driver.js';

// A winter day at Vilnius' latitude: the sun is above the horizon from 08:00 to 16:00, highest (12.5°) at 12:00.
const elevationAt = minute => 12.5 * Math.cos((minute - 720) / 480 * Math.PI / 2) - (Math.abs(minute - 720) > 480 ? 6 : 0);
const profile = {noon: 720, maxElevation: 12.5, rise: 485, set: 945};

test('minutes format and parse', () => {
  assert.equal(formatMinutes(0), '00:00');
  assert.equal(formatMinutes(845), '14:05');
  assert.equal(formatMinutes(2000), '23:59');
  assert.equal(formatMinutes(-5), '00:00');
  assert.equal(parseMinutes('14:05'), 845);
  assert.equal(parseMinutes('24:00'), null);
  assert.equal(parseMinutes(null), null);
});

test('the fraction of the strip and the minute are inverse', () => {
  for (const minute of [0, 1, 485, 845, 1439]) assert.equal(fractionToMinute(minuteToFraction(minute)), minute);
  assert.equal(fractionToMinute(-1), 0);
  assert.equal(fractionToMinute(2), 1439);
});

test('the day profile finds the highest sun', () => {
  const found = dayProfile(elevationAt, {rise: 485, set: 945});
  assert.equal(found.noon, 720);
  assert.ok(Math.abs(found.maxElevation - 12.5) < 1e-9);
  assert.equal(found.rise, 485);
});

test('phases follow the sun and the side of noon', () => {
  const phase = (elevation, minute) => phaseName(elevation, profile, minute);
  assert.equal(phase(-12, 60), 'Night');
  assert.equal(phase(-3, 470), 'Dawn');
  assert.equal(phase(-3, 960), 'Dusk');
  assert.equal(phase(2, 500), 'Early morning');
  assert.equal(phase(2, 930), 'Golden hour');
  assert.equal(phase(7, 600), 'Morning');
  assert.equal(phase(7, 840), 'Afternoon');
  assert.equal(phase(12, 720), 'Midday');
  assert.equal(phaseName(-20, {noon: 720, maxElevation: -4}, 720), 'Night');
});

test('quick moments come from the day, with fixed hours when the sun never crosses the horizon', () => {
  assert.deepEqual(quickMoments(profile), {dawn: 485, noon: 720, dusk: 945, night: 1260});
  assert.deepEqual(quickMoments({noon: 720, maxElevation: -2, rise: null, set: null}), {dawn: 360, noon: 720, dusk: 1080, night: 1260});
  assert.equal(quickMoments({noon: 780, maxElevation: 40, rise: 240, set: 1310}).night, 1430);
  assert.ok(quickMoments({noon: 780, maxElevation: 40, rise: 240, set: 1430}).night <= 1439);
});

test('the sky strip is a gradient from the first minute to the last', () => {
  const css = skyGradient(minute => minute < 720 ? 0x182739 : 0xdce5e9, 4);
  assert.match(css, /^linear-gradient\(90deg, #182739 0\.00%/);
  assert.match(css, /#dce5e9 100\.00%\)$/);
  assert.equal(css.match(/#/g).length, 5);
});

// A fake frame loop: each tick advances 16 ms and runs the callbacks asked for.
function loop() {
  let time = 0, next = 1;
  const pending = new Map();
  return {
    now: () => time,
    request: callback => { const id = next++; pending.set(id, callback); return id; },
    cancel: id => pending.delete(id),
    tick(ms = 16) {
      time += ms;
      const callbacks = [...pending.values()];
      pending.clear();
      for (const callback of callbacks) callback(time);
      return callbacks.length;
    },
    get frames() { return pending.size; },
  };
}

test('dragging applies at most one step per frame and never an unchanged minute', () => {
  const clock = loop();
  const steps = [];
  const driver = createTimeDriver({apply: minute => steps.push(minute), ...clock});
  driver.sync(720);
  for (let move = 0; move < 40; move++) driver.setTarget(720 + move * 10);  // 40 pointer events inside one frame
  assert.equal(clock.frames, 1, 'one pending frame, however many pointer events');
  clock.tick();
  assert.equal(steps.length, 1);
  for (let frame = 0; frame < 120; frame++) clock.tick();
  assert.equal(steps.at(-1), 1110);
  assert.equal(new Set(steps).size, steps.length, 'no minute is applied twice in a row');
  assert.ok(steps.every((minute, i) => i === 0 || minute > steps[i - 1]));
  assert.equal(clock.frames, 0, 'no frame is requested once the shown time reached the target');
});

test('an expensive step lengthens the gap between steps', () => {
  const clock = loop();
  let cost = 0, steps = 0;
  const driver = createTimeDriver({apply: () => { steps++; }, now: (() => {
    let calls = 0;
    return () => (calls++ % 2 ? clock.now() + cost : clock.now());
  })(), request: clock.request, cancel: clock.cancel, budgetShare: 0.25});
  driver.sync(0);
  cost = 24;
  driver.setTarget(1000);
  for (let frame = 0; frame < 30; frame++) clock.tick();
  const stats = driver.stats();
  assert.ok(stats.skipped > 0, 'frames were skipped while a costly step recovered');
  assert.ok(stats.steps < 20, `${stats.steps} steps in 30 frames`);
  assert.ok(stats.averageMs >= 20);
  for (let frame = 0; frame < 200; frame++) clock.tick();
  assert.equal(driver.shown, 1000);
  assert.equal(clock.frames, 0);
});

test('slow frames space the steps even when each step is cheap', () => {
  const run = frameMs => {
    const clock = loop();
    let steps = 0;
    const driver = createTimeDriver({apply: () => { steps++; }, ...clock});
    driver.sync(0);
    driver.setTarget(1200);
    for (let frame = 0; frame < 40; frame++) clock.tick(frameMs);
    return steps;
  };
  const fast = run(16), slow = run(40);
  assert.ok(slow < fast, `${slow} steps at 40 ms frames, ${fast} at 16 ms`);
});

test('a glide reaches its target on an eased path and stops asking for frames', () => {
  const clock = loop();
  const steps = [];
  const driver = createTimeDriver({apply: minute => steps.push(minute), ...clock});
  driver.sync(0);
  driver.glideTo(600, 800);
  for (let frame = 0; frame < 80; frame++) clock.tick();
  assert.equal(steps.at(-1), 600);
  const half = steps[Math.floor(steps.length / 2)];
  assert.ok(half > 150 && half < 450, `midpoint ${half}`);
  assert.equal(clock.frames, 0);
  assert.equal(driver.busy, false);
});

test('sync follows a clock that ran by itself, but not during a move; jump applies at once', () => {
  const clock = loop();
  const steps = [];
  const driver = createTimeDriver({apply: minute => steps.push(minute), ...clock});
  driver.sync(100);
  assert.equal(driver.shown, 100);
  driver.setTarget(900);
  driver.sync(101);
  assert.equal(driver.target, 900, 'the pending move is not overwritten');
  driver.jump(30);
  assert.deepEqual(steps, [30]);
  assert.equal(clock.frames, 0);
  driver.jump(30);
  assert.deepEqual(steps, [30], 'the same minute is not applied again');
});

test('halt stops a glide where the caller has set the clock itself, without applying', () => {
  const clock = loop();
  const steps = [];
  const driver = createTimeDriver({apply: minute => steps.push(minute), ...clock});
  driver.sync(0);
  driver.glideTo(900, 800);
  for (let frame = 0; frame < 10; frame++) clock.tick();
  const before = steps.length;
  driver.halt(845);
  assert.equal(clock.frames, 0);
  for (let frame = 0; frame < 60; frame++) clock.tick();
  assert.equal(steps.length, before, 'nothing is applied after the halt');
  assert.equal(driver.shown, 845);
  assert.equal(driver.busy, false);
});
