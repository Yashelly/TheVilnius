import assert from 'node:assert/strict';
import test from 'node:test';
import {diffImages} from '../scripts/lib/shot-diff.mjs';

function image(width, height, fill = [10, 20, 30, 255]) {
  const data = new Uint8Array(width * height * 4);
  for (let i = 0; i < data.length; i += 4) data.set(fill, i);
  return {width, height, data};
}

test('identical images pass with no differing pixels', () => {
  const result = diffImages(image(10, 10), image(10, 10));
  assert.equal(result.differing_pixels, 0);
  assert.equal(result.max_channel_delta, 0);
  assert.equal(result.pass, true);
});

test('a channel delta of 2/255 is noise, 3/255 is a difference', () => {
  const a = image(4, 1), b = image(4, 1);
  b.data[0] += 2;          // pixel 0, red +2: tolerated
  b.data[4 + 2] += 3;      // pixel 1, blue +3: differs
  b.data[8 + 3] -= 3;      // pixel 2, alpha -3: differs (any channel counts)
  const result = diffImages(a, b);
  assert.equal(result.differing_pixels, 2);
  assert.equal(result.max_channel_delta, 3);
  assert.equal(result.share, 0.5);
  assert.equal(result.pass, false);
});

test('the 0.1% share threshold is inclusive', () => {
  const a = image(100, 100), b = image(100, 100);
  for (let p = 0; p < 10; p++) b.data[p * 4] = 200; // 10 of 10,000 pixels = 0.1%
  assert.equal(diffImages(a, b).pass, true);
  b.data[10 * 4] = 200;                              // 11 pixels = 0.11%
  const result = diffImages(a, b);
  assert.equal(result.differing_pixels, 11);
  assert.equal(result.pass, false);
});

test('size mismatch fails as fully different', () => {
  const result = diffImages(image(4, 4), image(4, 5));
  assert.equal(result.size_mismatch, true);
  assert.equal(result.share, 1);
  assert.equal(result.pass, false);
});

test('diff image marks differing pixels red and keeps the rest grey', () => {
  const a = image(2, 1), b = image(2, 1);
  b.data[4] = 255;
  const {diff} = diffImages(a, b, {diffImage: true});
  assert.deepEqual([...diff.data.slice(4, 8)], [255, 0, 0, 255]);
  assert.equal(diff.data[0], diff.data[1]);
  assert.equal(diff.data[0], diff.data[2]);
});

test('custom tolerance and share are honoured', () => {
  const a = image(10, 1), b = image(10, 1);
  b.data[0] += 5;
  assert.equal(diffImages(a, b, {tolerance: 5}).differing_pixels, 0);
  assert.equal(diffImages(a, b, {maxShare: 0.1}).pass, true);
});
