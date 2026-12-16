import test from 'node:test';
import assert from 'node:assert/strict';
import {prepareShare, views} from '../src/view-postcards.js';

test('postcard routes preserve the exact camera, names and time without exposing them in the path', () => {
  for (const [id,,lon,lat] of views) {
    for (const night of [true,false]) {
      const url = new URL('https://example.test/?names=1&time=13:42&cam='+(lon||25.1)+','+(lat||54.72)+',300,237,59');
      const search = url.search;
      prepareShare(url, night);
      assert.equal(url.pathname, '/view/'+id+(night?'-night/':'-day/'));
      assert.equal(url.search,search);
    }
  }
  const distant = new URL('https://example.test/view/sky-day/?cam=25.29046,54.6867,2300,0,45');
  prepareShare(distant, true);
  assert.equal(distant.pathname,'/view/river-night/');
});

test('direct scrubbing coalesces moves and releases on the last minute without gliding',async () => {
  const {createTimeDriver} = await import('../src/hud/time-driver.js');
  const times = [];
  let frame;
  const driver=createTimeDriver({apply:m=>times.push(m),request:fn=>{frame=fn;return 1;},cancel:()=>{frame=null;}});
  driver.sync(900);
  for (const m of [400,100,777]) driver.setTarget(m,{direct:true});
  assert.deepEqual(times,[]);
  frame(16);
  assert.deepEqual(times,[777]);
  driver.setTarget(123,{direct:true});
  driver.jump(123);
  assert.deepEqual(times,[777,123]);
  assert.equal(driver.busy,false);
});
