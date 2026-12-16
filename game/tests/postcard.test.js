import test from 'node:test';
import assert from 'node:assert/strict';
import {liftProgress} from '../src/postcard.js';
import {openingCopy,selectPostcard} from '../src/postcard-page.js';

const settings={scene:'/city/game.json',absence_days:14,shots:[{},{}]};
const day=86400000;

test('the tower shot starts pulling away on its first frame and reaches the home orbit once',()=>{
  assert.equal(liftProgress(0),0);
  assert.ok(liftProgress(1/60)>.001);
  for(let i=1;i<=150;i++) assert.ok(liftProgress(i/60)>liftProgress((i-1)/60));
  assert.equal(liftProgress(2.5),1);
  assert.equal(liftProgress(20),1);
});
function choose(search,options={}) {
  return selectPostcard(settings,new URLSearchParams(search),{now:100*day,...options});
}

test('show the first shot, skip on return, rotate only after the configured absence',()=>{
  assert.equal(choose(''),0);
  assert.equal(choose('',{last:90*day,index:0}),-1);
  assert.equal(choose('',{last:86*day,index:0}),1);
  assert.equal(choose('',{last:85*day,index:1}),0);
  assert.equal(choose('intro=3',{last:99*day,index:0}),1);
});

test('never intercept shared views, other scenes, reduced motion or research modes',()=>{
  for(const key of ['cam=1','shots=1','bench=1','walk=soak','view=river','intro=0','intro=1','intro=2','scene=/other.json'])
    assert.equal(choose(key),-1,key);
  assert.equal(choose('intro=3',{reduced:true}),-1);
  assert.equal(choose('',{survey:true}),-1);
  assert.equal(choose('scene=/city/game.json'),0);
});

test('both lines use the city clock from first paint, including the previous evening before dawn',()=>{
  const board={title:'Vilnius',greetings:[
    {from:'05:00',text:'Labas rytas'},{from:'11:00',text:'Laba diena'},{from:'18:00',text:'Labas vakaras'}
  ]};
  assert.equal(openingCopy(board,4.99).greeting,'LABAS VAKARAS');
  assert.equal(openingCopy(board,5).greeting,'LABAS RYTAS');
  assert.deepEqual(openingCopy(board,11),{title:'VILNIUS',ink:'#ffffff',greeting:'LABA DIENA',accent:'#ffe683'});
  assert.equal(openingCopy(board,18).greeting,'LABAS VAKARAS');
  assert.equal(openingCopy(board,21).ink,'#dceaff');
});
