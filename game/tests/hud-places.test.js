import test from 'node:test';
import assert from 'node:assert/strict';
import {buildPlaces, cameraPose, fold, kindLabel, searchPlaces, shortList} from '../src/hud/places.js';

const scene = {
  bbox: [25.0, 54.6, 25.4, 54.8],
  landmarks: [
    {id: 'a', name: 'Cathedral of the North', lon: 25.1, lat: 54.7},
    {id: 'b', name: 'Užupis Art Incubator', lon: 25.2, lat: 54.7},
    {id: 'c', name: 'Łopaciński Palace', lon: 25.3, lat: 54.7},
    {id: 'out', name: 'Outside', lon: 30, lat: 54.7},
  ],
  monument_views: [{id: 'm', name: 'Monument to Kudirka', lon: 25.15, lat: 54.69}],
  education_views: [{id: 'e', name: 'Philosophy Faculty', lon: 25.16, lat: 54.69}],
  road_views: [{id: 'r', name: 'Road study', lon: 25.15, lat: 54.69}],
  street_views: [
    {id: 'gedimino-street', name: 'Gediminas Avenue', lon: 25.17, lat: 54.69},
    {id: 'gediminas-hill', name: 'Gediminas Hill and Upper Castle', lon: 25.18, lat: 54.69},
    {id: 'old-town-family', name: 'Gaono Street courtyards', lon: 25.19, lat: 54.69},
    {id: 'stulginskio-ad-banner', name: 'Stulginskio Street · advertising banner', lon: 25.21, lat: 54.69},
    {id: 'kalvariju-ad-billboard', name: 'Kalvarijų Street · billboard', lon: 25.22, lat: 54.69},
    {id: 'tagged', name: 'A named square', kind: 'place', lon: 25.23, lat: 54.69},
    {id: 'tagged-street', name: 'Odd id street', kind: 'street', lon: 25.24, lat: 54.69},
  ],
  experience: {version: 1, places: [
    {id: 'b', kind: 'landmark', name: 'Užupis Art Incubator', view: 'b', lon: 25.2, lat: 54.7, distance_m: 200, heading_deg: 10, tilt_deg: 55},
    {id: 'district-old', kind: 'district', name: 'Senamiestis', lon: 25.29, lat: 54.68, distance_m: 1000, heading_deg: 0, tilt_deg: 55},
    {id: 'district-new', kind: 'district', name: 'Naujamiestis', lon: 25.26, lat: 54.68, distance_m: 1100, heading_deg: 0, tilt_deg: 55},
  ]},
};

test('fold removes diacritics one character for one', () => {
  assert.equal(fold('Užupis'), 'uzupis');
  assert.equal(fold('Łopaciński'), 'lopacinski');
  assert.equal(fold('Žvėrynas').length, 'Žvėrynas'.length);
});

test('the index starts with the experience places, then landmarks and named views; research views stay out', () => {
  const places = buildPlaces(scene);
  assert.deepEqual(places.slice(0, 3).map(p => p.id), ['b', 'district-old', 'district-new']);
  assert.ok(places.every(p => p.kind !== undefined));
  const ids = places.map(p => p.id);
  assert.ok(ids.includes('a') && ids.includes('m') && ids.includes('e'));
  assert.ok(!ids.includes('r'), 'road studies are not places');
  assert.ok(!ids.includes('out'), 'places outside the scene are not offered');
  assert.equal(new Set(ids).size, ids.length);
  assert.equal(places.find(p => p.id === 'm').kind, 'monument');
  assert.equal(places.find(p => p.id === 'b').view, 'b');
  assert.equal(places.find(p => p.id === 'district-old').view, null);
});

test('a frontage study is a street only when it is one: a hill, courtyards and advertising captures are not', () => {
  const places = buildPlaces(scene);
  const kindOf = id => places.find(p => p.id === id)?.kind;
  assert.equal(kindOf('gedimino-street'), 'street');
  assert.equal(kindOf('gediminas-hill'), 'place', 'the hill is not a street');
  assert.equal(kindOf('old-town-family'), 'place', 'a name with "Street" in it is not a street');
  assert.equal(kindOf('tagged'), 'place');
  assert.equal(kindOf('tagged-street'), 'street', 'the data can say so itself');
  assert.equal(kindOf('stulginskio-ad-banner'), undefined, 'advertising captures stay in Survey mode');
  assert.equal(kindOf('kalvariju-ad-billboard'), undefined);
  assert.equal(kindLabel('place'), 'Place');
});

test('the short list groups the featured landmarks and districts in the block order', () => {
  const groups = shortList(buildPlaces(scene));
  assert.deepEqual(groups.map(g => g.title), ['Landmarks', 'Districts']);
  assert.deepEqual(groups[1].items.map(p => p.name), ['Senamiestis', 'Naujamiestis']);
  assert.equal(shortList(buildPlaces(scene), {districts: 1})[1].items.length, 1);
});

test('a scene without an experience block still gets a short list of its first landmarks', () => {
  const bare = {...scene, experience: undefined};
  const places = buildPlaces(bare);
  const groups = shortList(places);
  assert.equal(groups.length, 1);
  assert.deepEqual(groups[0].items.map(p => p.id), ['a', 'b', 'c']);
});

test('search ignores diacritics and case, prefers name starts, and highlights the match', () => {
  const places = buildPlaces(scene);
  const [first] = searchPlaces(places, 'uzup');
  assert.equal(first.place.id, 'b');
  assert.deepEqual(first.ranges, [[0, 4]]);
  assert.equal(searchPlaces(places, 'lopac')[0].place.id, 'c');
  const words = searchPlaces(places, 'art uzupis');
  assert.equal(words[0].place.id, 'b');
  assert.equal(words[0].ranges.length, 2);
  assert.deepEqual(searchPlaces(places, 'zzz'), []);
  assert.deepEqual(searchPlaces(places, '   '), []);
});

test('word starts beat substrings, featured places beat the rest, and the limit holds', () => {
  const places = buildPlaces({bbox: scene.bbox, landmarks: [
    {id: '1', name: 'Old Arsenal', lon: 25.1, lat: 54.7}, {id: '2', name: 'Arsenal Square', lon: 25.1, lat: 54.7},
    {id: '3', name: 'Barsenalx', lon: 25.1, lat: 54.7}]});
  assert.deepEqual(searchPlaces(places, 'arsenal').map(r => r.place.id), ['2', '1', '3']);
  assert.equal(searchPlaces(places, 'a', 2).length, 2);
});

test('kind labels', () => {
  assert.equal(kindLabel('district'), 'District');
  assert.equal(kindLabel('nonsense'), 'Place');
});

test('a curated camera gives a three-quarter pose that looks the way the camera looked', () => {
  // An eye 111 m south of its target looks due north from 178 m (1.6 times as far, within 120-700 m).
  const eye = cameraPose({eye: [25.25, 54.699], look_at: [25.25, 54.7]}, [25.25, 54.7]);
  assert.equal(eye.heading, 0);
  assert.equal(eye.tilt, 55);
  assert.ok(Math.abs(eye.distance - 178) <= 1, eye.distance);
  const east = cameraPose({eye: [25.249, 54.7], look_at: [25.25, 54.7]}, [25.25, 54.7]);
  assert.ok(Math.abs(east.heading - 90) < 1, east.heading);
  // An offset camera stands south-east of its target (x east, z south) and so looks north-west.
  const offset = cameraPose({offset: [215, 80, 440]}, [25.2, 54.7]);
  assert.ok(offset.heading > 320 && offset.heading < 340, offset.heading);
  assert.ok(offset.tilt >= 40 && offset.tilt <= 62);
  assert.ok(offset.distance >= 120 && offset.distance <= 700);
  assert.deepEqual(cameraPose(undefined, [1, 2]), {distance: 240, heading: 0, tilt: 55});
  assert.deepEqual(cameraPose({eye: [1, 2], look_at: [1, 2]}, [1, 2]), {distance: 240, heading: 0, tilt: 55});
});

test('views get their pose and the point their camera looks at', () => {
  const places = buildPlaces({bbox: [25, 54, 26, 55], monument_views: [
    {id: 'm', name: 'Monument', lon: 25.1, lat: 54.5, camera: {eye: [25.1, 54.499], look_at: [25.1, 54.5]}}]});
  const [monument] = places;
  assert.equal(monument.heading, 0);
  assert.ok(monument.distance >= 120);
  assert.equal(monument.tilt, 55);
});
