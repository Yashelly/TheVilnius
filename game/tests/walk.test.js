import test from 'node:test';
import assert from 'node:assert/strict';
import {createWalk, streetGloss} from '../src/hud/walk.js';
import {buildDetails} from '../src/hud/details-kinds.js';

function setup() {
  const button = {addEventListener(event, handle) {this[event] = handle;}};
  const moves = [], restored = [];
  const walk = createWalk(button, pose => new Promise(resolve => moves.push({pose, resolve})),
    entry => restored.push(entry));
  return {button, moves, restored, walk};
}

test('Back works mid-flight and interruption leaves the same named return available', async () => {
  const {button, moves, restored, walk} = setup();
  const origin = {label:'Winter', pose:{target:{x:1,y:2,z:3}, distance:84, polar:1, azimuth:.35}, card:{open:true,scroll:40}};
  const flying = walk.visit(origin, {distance:100});
  assert.equal(button.textContent,'← Back to Winter');
  const back = button.click();
  button.click();
  assert.equal(moves.length,2);
  moves[0].resolve(false);
  await flying;
  assert.equal(walk.flying,true);
  moves[1].resolve(false);
  await back;
  assert.equal(walk.flying,false);
  assert.equal(button.hidden,false);
  assert.deepEqual(restored,[]);
  const retry = button.click();
  assert.deepEqual(moves[2].pose,origin.pose);
  moves[2].resolve(true);
  await retry;
  assert.deepEqual(restored,[origin]);
  assert.equal(button.hidden,true);
});

test('return path keeps the last twelve origins and unwinds one at a time', async () => {
  const {button, moves, restored, walk} = setup();
  for (let i=0; i<14; i++) {
    const visit = walk.visit({label:String(i),pose:i}, i+1);
    moves.at(-1).resolve(true);
    await visit;
  }
  for (let i=13; i>=2; i--) {
    assert.equal(button.textContent,'← Back to '+i);
    const back = button.click();
    assert.equal(moves.at(-1).pose,i);
    moves.at(-1).resolve(true);
    await back;
    assert.equal(restored.at(-1).pose,i);
  }
  assert.equal(button.hidden,true);
});

test('three seasons retain local names and add separate translations and distances', () => {
  const glosses = {'Žiemos g.':'Winter Street','Rudens g.':'Autumn Street','Vasaros g.':'Summer Street'};
  const card = {clue:'From autumn back to summer.',place:['Rudens g.',25.315476,54.692391,680,7,'osm'],
    compare:[25.308769,54.691274],compareName:'Vasaros g.'};
  const m = buildDetails({id:'home',type:'building',detail:'Žiemos g. 1',origin:[25.32267,54.68795],
    city:{cards:{version:2,glosses}},card});
  assert.equal(m.address,'Žiemos g. 1');
  assert.equal(m.addressGloss,'Winter Street');
  assert.equal(streetGloss(glosses,'beside Žiemos g. 1A'),'Winter Street');
  assert.equal(streetGloss(glosses,'Ilgos Žiemos g. 1'),'');
  const visits = m.lines.filter(r => r.action?.do==='visit');
  assert.deepEqual(visits.map(v=>v.gloss),['Autumn Street','Summer Street']);
  assert.deepEqual(visits.map(v=>v.destination),['Rudens g.','Vasaros g.']);
  assert.equal(visits[0].range,680);
  assert.ok(visits[1].range>950 && visits[1].range<990);
  assert.equal(visits[1].text,card.clue);
});
