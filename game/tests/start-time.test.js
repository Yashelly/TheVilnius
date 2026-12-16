import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {buildingTime, civilInstant, clockFormatter, clockStorageKey, hexColor, lightAt, startInstant} from '../src/start-time.js';
import {startPage, surveyRequested} from '../src/start-page.js';
import {startLight} from '../src/city-clock.js';
import {setSkyLook} from '../src/sun.js';

const spec = {timeZone: 'Europe/Vilnius', date: '2026-12-04'};
const vilnius = clockFormatter('Europe/Vilnius');
const profile = {...spec, latitude: 54.7, longitude: 25.255};
const storageWith = entries => ({getItem: key => entries[key] ?? null});
const now = Date.parse('2026-12-10T20:30:00Z'); // 22:30 in Vilnius

test('the starting instant: ?time=, then the saved session, then the city\'s time now; the opening hour only without a time zone', () => {
  const at = time => civilInstant('2026-12-04', time, vilnius);
  assert.equal(startInstant({spec, search: '?time=22:00', openAt: '14:05', now}).instant, at('22:00'));
  assert.equal(startInstant({spec, search: '?time=22:00:30', now}).instant, at('22:00') + 30000);
  assert.equal(startInstant({spec, search: '?shots=1', now}).instant, at('12:00'));
  assert.equal(startInstant({spec, search: '?bench=1', transit: true, now}).instant, at('08:00'));
  const saved = {instant: at('21:00'), speed: 60, savedAt: now - 1000};
  const resumed = startInstant({spec, saved, openAt: '14:05', now});
  assert.equal(resumed.instant, at('21:00') + 60000);
  assert.equal(resumed.source, 'saved session');
  // The game opens at the city's time now, live (ux-explore b23760f): the opening hour does not apply with a zone.
  const opened = startInstant({spec, openAt: '14:05', now});
  assert.equal(opened.instant, now);
  assert.equal(opened.source, 'present');
  assert.ok(opened.live);
  // A clock without a time zone falls back to the opening hour on its date.
  const zoneless = startInstant({spec: {date: '2026-12-04'}, openAt: '14:05', now});
  assert.equal(zoneless.source, 'opening hour');
  assert.equal(zoneless.instant, civilInstant('2026-12-04', '14:05', clockFormatter(undefined)));
  const present = startInstant({spec, now});
  assert.equal(present.instant, now);
  assert.equal(present.source, 'present');
  assert.ok(present.live);
});

test('the start light is the clock light: night at 22:00, day at 13:00, in both looks', () => {
  const night = lightAt(civilInstant('2026-12-04', '22:00', vilnius), 54.7, 25.255);
  const day = lightAt(civilInstant('2026-12-04', '13:00', vilnius), 54.7, 25.255);
  assert.ok(night.night > .99 && day.night < .01);
  assert.ok(night.hemisphere.intensity < day.hemisphere.intensity / 4);
  assert.equal(hexColor(day.background), '#dce5e9');
  assert.notEqual(hexColor(night.background), '#dce5e9');
  setSkyLook(2);
  try {
    const cool = lightAt(civilInstant('2026-12-04', '22:00', vilnius), 54.7, 25.255);
    assert.equal(hexColor(cool.background), '#23304c');
  } finally {
    setSkyLook(1);
  }
  const time = buildingTime(civilInstant('2026-12-04', '22:30', vilnius), vilnius);
  assert.deepEqual(time, {day: 5, hour: 22.5});
});

test('startLight gives the clock\'s first paint before the clock exists', () => {
  const data = {bbox: [25.02, 54.56, 25.49, 54.84], clock: {...spec}, openAt: '14:05'};
  // 22:30 in Vilnius now: the first light is the night's, not the opening hour's daylight.
  const opening = startLight(data, {search: '', storage: storageWith({}), now, list: []});
  assert.equal(opening.source, 'present');
  assert.ok(opening.night > .99);
  const saved = startLight(data, {search: '', now, list: [],
    storage: storageWith({[clockStorageKey(spec.timeZone, spec.date)]: JSON.stringify({instant: civilInstant('2026-12-04', '23:00', vilnius), speed: 0, savedAt: now})})});
  assert.equal(saved.source, 'saved session');
  assert.ok(saved.night > .99);
  assert.equal(startLight({bbox: [0, 0, 1, 1]}, {list: []}), null);
});

test('the page before the scene: game layout and the sky colour of the start, device time in Vilnius as fallback', () => {
  assert.equal(surveyRequested(new URLSearchParams('?survey=1')), true);
  assert.equal(surveyRequested(new URLSearchParams('?shots=1')), true);
  assert.equal(surveyRequested(new URLSearchParams('?shots=1&survey=0')), false);
  assert.equal(surveyRequested(new URLSearchParams('?view=old-town')), true);
  assert.equal(surveyRequested(new URLSearchParams('?time=22:00')), false);
  const night = startPage({search: '?time=22:00', now, profiles: [profile]});
  assert.equal(night.game, true);
  assert.equal(night.source, 'time parameter');
  assert.notEqual(night.color, '#dce5e9');
  assert.equal(startPage({search: '?time=13:00', now, profiles: [profile]}).color, '#dce5e9');
  assert.equal(startPage({search: '?time=22:00&night=2', now, profiles: [profile]}).color, '#23304c');
  // No time, nothing saved: the device's present time in Vilnius (22:30), not noon.
  const present = startPage({search: '', now, profiles: [profile]});
  assert.equal(present.source, 'present');
  assert.equal(present.color, night.color);
  assert.deepEqual(startPage({search: '?survey=1', now, profiles: [profile]}), {game: false, color: null, source: null});
});

test('the page script is inlined at the start of <body> by the build', () => {
  const config = readFileSync(new URL('../vite.config.js', import.meta.url), 'utf8');
  assert.match(config, /injectTo: 'body-prepend'/);
  assert.match(config, /applyStartPage\(document, window/);
  const css = readFileSync(new URL('../src/style.css', import.meta.url), 'utf8');
  assert.match(css, /\.game-view \.map \{ background: var\(--start-sky/);
});

test('two viewer time zones see the same start: the city\'s time now, not the viewer\'s', () => {
  // The same instant (20:30 UTC = 22:30 in Vilnius) on a device in New York and in Tokyo: the page colour, the source
  // and the clock's hour are the city's. Each runs in its own process, as the device's zone is fixed at start.
  const script = `
    const {startPage} = await import(${JSON.stringify(new URL('../src/start-page.js', import.meta.url).href)});
    const {startInstant, buildingTime} = await import(${JSON.stringify(new URL('../src/start-time.js', import.meta.url).href)});
    const profile = ${JSON.stringify(profile)}, now = ${now};
    const page = startPage({search: '', now, profiles: [profile]});
    const start = startInstant({spec: profile, openAt: '14:05', now});
    console.log(JSON.stringify({viewer: Intl.DateTimeFormat().resolvedOptions().timeZone, color: page.color,
      source: page.source, hour: buildingTime(start.instant, start.formatter).hour}));`;
  const run = zone => JSON.parse(execFileSync(process.execPath, ['--input-type=module', '-e', script],
    {env: {...process.env, TZ: zone}, encoding: 'utf8'}));
  const newYork = run('America/New_York'), tokyo = run('Asia/Tokyo');
  assert.equal(newYork.viewer, 'America/New_York');
  assert.equal(tokyo.viewer, 'Asia/Tokyo');
  for (const seen of [newYork, tokyo]) {
    assert.equal(seen.source, 'present');
    assert.equal(seen.hour, 22.5);
  }
  assert.equal(newYork.color, tokyo.color);
  assert.equal(newYork.color, startPage({search: '?time=22:30', now, profiles: [profile]}).color);
});

test('speed= keeps a forced instant running at that speed, never live (traffic checks)', () => {
  const spec = {timeZone: 'Europe/Vilnius', date: '2026-12-04'};
  assert.equal(startInstant({spec, search: '?time=08:00&speed=60'}).speed, 60);
  assert.equal(startInstant({spec, search: '?time=08:00&speed=7'}).speed, 0);
  assert.equal(startInstant({spec, search: '?time=08:00'}).speed, 0);
  assert.equal(startInstant({spec, search: '?time=08:00&speed=60'}).live, false);
});

test('date= moves a forced time to another day and does nothing alone', () => {
  const spec = {timeZone: 'Europe/Vilnius', date: '2026-12-04'};
  const june = startInstant({spec, search: '?time=19:00&date=2026-06-04'});
  assert.equal(new Date(june.instant).toISOString(), '2026-06-04T16:00:00.000Z');
  assert.equal(startInstant({spec, search: '?date=2026-06-04', now: 5}).instant, 5);
});
