import test from 'node:test';
import assert from 'node:assert/strict';
import {addressLookup,looksLikeAddress} from '../src/hud/address-search.js';

const scene='/generated/example/scene.json',origin=[25,54];
const data={version:1,scene,origin,streets:[
  ['Gedimino pr.', 'Vilnius', '18,25279101,54687065;180,25280001,54687999;18A,25280011,54687999'],
  ['Žiemos g.', 'Vilnius', '1,25322653,54687991;5 K2,25322123,54687990'],
  ['Paupio g.', 'Vilnius', '10,25322000,54685000'],
  ['Paupio g.', 'Grigiškės', '10,25111000,54682000'],
  ['A. Mickevičiaus g.', 'Vilnius', '29,25249040,54690832']
]};
const find=addressLookup(data,scene,origin);
test('house number and unit queries preserve the registered spelling, exact number first',()=>{
  assert.equal(looksLikeAddress('Gediminas'),false);
  assert.equal(looksLikeAddress('3G'),false);
  assert.ok(looksLikeAddress('Žiemos 1'));
  const [hit]=find('Gedimino prospektas 18, Vilnius');
  assert.equal(hit.place.name,'Gedimino pr. 18, Vilnius');
  assert.deepEqual([hit.place.lon,hit.place.lat],[25.279101,54.687065]);
  assert.equal(find('gedimino 18a')[0].place.name,'Gedimino pr. 18A, Vilnius');
  assert.equal(find('ziemos g. 1')[0].place.name,'Žiemos g. 1, Vilnius');
  assert.equal(find('žiemos gatvė 5 k2')[0].place.name,'Žiemos g. 5 K2, Vilnius');
  assert.equal(find('Mickeviciaus 29')[0].place.name,'A. Mickevičiaus g. 29, Vilnius');
  assert.deepEqual(find('Mickeviciaus 77'),[]);
});
test('locality disambiguates streets and mismatched scenes are rejected',()=>{
  assert.equal(find('Paupio 10').length,2);
  assert.equal(find('Grigiskes, Paupio 10')[0].place.name,'Paupio g. 10, Grigiškės');
  assert.throws(()=>addressLookup(data,'another scene',origin));
  assert.throws(()=>addressLookup(data,scene,[0,0]));
});
