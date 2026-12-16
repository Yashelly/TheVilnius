import test from 'node:test';
import assert from 'node:assert/strict';
import {decodeCamera, encodeCamera, shareUrl, validTime} from '../src/hud/share.js';

const rad = Math.PI / 180;

test('a camera survives the round trip within the rounding of the format', () => {
  const camera = {lon: 25.28735, lat: 54.68582, distance: 912.4, azimuth: -35 * rad, polar: 55 * rad};
  const text = encodeCamera(camera);
  assert.equal(text, '25.28735,54.68582,912,35,55');
  const back = decodeCamera(text);
  assert.ok(Math.abs(back.lon - camera.lon) < 1e-5 && Math.abs(back.lat - camera.lat) < 1e-5);
  assert.equal(back.distance, 912);
  assert.ok(Math.abs(back.azimuth - camera.azimuth) < 1e-9);
  assert.ok(Math.abs(back.polar - camera.polar) < 1e-9);
});

test('headings wrap into 0-359 and the tilt stays below the horizon', () => {
  assert.equal(encodeCamera({lon: 1, lat: 2, distance: 5, azimuth: 10 * rad, polar: 95 * rad}), '1.00000,2.00000,5,350,89');
  assert.equal(encodeCamera({lon: 1, lat: 2, distance: 5, azimuth: -359.7 * rad, polar: 0}).split(',')[3], '0');
});

test('malformed or impossible cameras are ignored', () => {
  for (const bad of [null, undefined, '', '1,2,3', '1,2,3,4,5,6', 'a,b,c,d,e', '25,54,,10,50', '200,54,500,0,55',
    '25,95,500,0,55', '25,54,-5,0,55', '25,54,500,0,95']) assert.equal(decodeCamera(bad), null, String(bad));
  assert.ok(decodeCamera('25.2,54.7,500,370,55'));
});

test('times are HH:MM', () => {
  assert.ok(validTime('00:00') && validTime('23:59') && validTime('14:05'));
  for (const bad of ['24:00', '9:05', '14:5', '', null, '14:05:00']) assert.ok(!validTime(bad), String(bad));
});

test('the share URL changes only cam and time', () => {
  const href = 'http://127.0.0.1:8851/?scene=/generated/vilnius-tiles/scene.json&survey=0&cam=1,2,3,4,5';
  const url = shareUrl(href, {camera: {lon: 25.2, lat: 54.7, distance: 500, azimuth: 0, polar: 55 * rad}, time: '21:30'});
  assert.equal(url.searchParams.get('scene'), '/generated/vilnius-tiles/scene.json');
  assert.equal(url.searchParams.get('survey'), '0');
  assert.equal(url.searchParams.get('cam'), '25.20000,54.70000,500,0,55');
  assert.equal(url.searchParams.get('time'), '21:30');
  assert.equal(shareUrl(href, {time: 'bad'}).searchParams.get('time'), null);
});

test('a live view carries no hour, and drops one the address already had', () => {
  const camera = {lon: 25.2, lat: 54.7, distance: 500, azimuth: 0, polar: 0.9};
  const href = 'http://127.0.0.1:8851/?scene=/x.json&time=21:30';
  assert.equal(shareUrl(href, {camera, time: null}).searchParams.get('time'), null);
  assert.equal(shareUrl(href, {camera, time: undefined}).searchParams.get('time'), '21:30');
  assert.equal(shareUrl('http://h/?scene=/x.json', {camera, time: null}).searchParams.has('time'), false);
});

test('names=1 travels in the link only while the names are on', () => {
  const camera = {lon: 25.28, lat: 54.68, distance: 500, azimuth: 0, polar: 0.9};
  const on = shareUrl('https://example.test/?scene=a&names=0', {camera, time: null, names: true});
  assert.equal(on.searchParams.get('names'), '1');
  const off = shareUrl(on.href, {camera, names: false});
  assert.equal(off.searchParams.has('names'), false);
  assert.equal(off.searchParams.get('scene'), 'a');
  assert.equal(shareUrl(on.href, {camera}).searchParams.get('names'), '1', 'left alone when not given');
});
