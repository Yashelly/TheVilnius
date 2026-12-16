import test from 'node:test';
import assert from 'node:assert/strict';
import {civilInstant, solarPosition} from '../src/city-clock.js';

const local = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Vilnius',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

test('Vilnius civil time follows winter and summer UTC offsets', () => {
  assert.equal(
    new Date(civilInstant('2026-12-04', '12:00', local)).toISOString(),
    '2026-12-04T10:00:00.000Z',
  );
  assert.equal(
    new Date(civilInstant('2026-06-21', '12:00', local)).toISOString(),
    '2026-06-21T09:00:00.000Z',
  );
});

test('winter sun is low in the south at noon and crosses the lighting band before evening', () => {
  const at = (t) => solarPosition(civilInstant('2026-12-04', t, local), 54.69, 25.28);
  assert.ok(at('12:00').north < 0 && at('12:00').altitude > 10 && at('12:00').altitude < 15);
  assert.ok(at('16:05').altitude < 1 && at('16:05').altitude > -6);
  assert.ok(at('22:00').altitude < -25);
});

import {radiationAt, solarEvents} from '../src/daylight.js';

test('irradiance interpolates adjacent UTC samples and expires across gaps', () => {
  const ms = Date.parse('2026-12-05T08:00Z');
  const rows = [['2026-12-05T08:00Z', 20, 10, 5], ['2026-12-05T09:00Z', 40, 30, 15]];
  assert.deepEqual(radiationAt(rows, ms + 1800000), [30, 20, 10]);
  assert.equal(radiationAt(rows, ms - 1), null);
  assert.equal(radiationAt(rows, ms + 7200000), null);
});

test('winter sunrise and sunset occur within the local Vilnius day', () => {
  const start = civilInstant('2026-12-05', '00:00', local);
  const {rise, set} = solarEvents(start, start + 86400000, 54.7, 25.255);
  assert.match(local.format(rise), /08:2[0-5]/);
  assert.match(local.format(set), /15:5[2-6]/);
});
