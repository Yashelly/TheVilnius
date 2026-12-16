import assert from 'node:assert/strict';
import test from 'node:test';
import {chooseIntro, greetingFor} from '../src/intro.js';

const greetings = [{from: '05:00', text: 'Labas rytas'}, {from: '11:00', text: 'Laba diena'}, {from: '18:00', text: 'Labas vakaras'}];
const opening = {absence_days: 14, shots: [{id: 'gediminas', status: 'proposed'}, {id: 'tv-tower', status: 'proposed'}, {id: 'x', status: 'rejected'}]};
const store = (values = {}) => ({values, getItem(k) { return this.values[k] ?? null; }, setItem(k, v) { this.values[k] = v; }});
const params = (q = '') => new URLSearchParams(q);

test('greeting follows the hour; the evening greeting carries through the night', () => {
  assert.equal(greetingFor(greetings, 7.5), 'Labas rytas');
  assert.equal(greetingFor(greetings, 11), 'Laba diena');
  assert.equal(greetingFor(greetings, 21), 'Labas vakaras');
  assert.equal(greetingFor(greetings, 2), 'Labas vakaras');
  assert.equal(greetingFor([], 9), '');
});

test('the full form plays on a first visit, on Gediminas, and again only after the absence', () => {
  const storage = store();
  const day = 86400e3, now = 1_800_000_000_000;
  const first = chooseIntro(opening, {params: params(), storage, now});
  assert.equal(first.form, 'full');
  assert.equal(first.shot.id, 'gediminas');
  first.remember();
  assert.equal(chooseIntro(opening, {params: params(), storage, now: now + 3 * day}).form, 'short');
  const later = chooseIntro(opening, {params: params(), storage, now: now + 15 * day});
  assert.equal(later.form, 'full');
  assert.equal(later.shot.id, 'tv-tower', 'the next full play takes the next shot');
  assert.equal(chooseIntro(opening, {params: params(), storage: store(), now, reducedMotion: true}).form, 'short');
  assert.equal(chooseIntro(opening, {params: params('introForm=short&introShot=tv-tower'), storage: store(), now}).shot.id, 'tv-tower');
  assert.equal(chooseIntro({shots: [{id: 'x', status: 'rejected'}]}, {params: params(), storage: store(), now}), null);
  // Storage that throws (private mode) still gives the full form.
  const broken = {getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }};
  const choice = chooseIntro(opening, {params: params(), storage: broken, now});
  assert.equal(choice.form, 'full');
  choice.remember();
});
