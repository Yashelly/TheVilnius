import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {launch,parseArgs} from './lib/browser.mjs';
const {url,output}=parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8995',output:'output/playwright/road-traffic'});
await mkdir(output,{recursive:true});
const {instance}=await launch();
try {
  const page=await instance.newPage({viewport:{width:1280,height:800}});
  const errors=[];page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
  const count=()=>page.locator('#traffic-state').evaluate(el=>Number(el.dataset.count));
  async function load(area,view,time){
    // The traffic toggle and the clock belong to the Survey panels: the game view hides them (main.js).
    await page.goto(url+'/?scene=/generated/'+area+'/scene.json&survey=1&'+view+'&time='+time);
    await page.waitForFunction(()=>Number(document.querySelector('#traffic-state').dataset.count)>0,null,{timeout:60000});
    // The estimated flow appears at once and the lane simulation with its first snapshots: wait for a steady count.
    let last=-1,steady=0;
    for(let i=0;i<40 && steady<3;i++){
      await page.waitForTimeout(500);
      const now=await count();steady=now===last?steady+1:0;last=now;
    }
  }
  for(const [area,view] of [['pilot','view=green-bridge'],['west',''],['vilnius','lon=25.27839&lat=54.69614']]){
    await load(area,view,'08:00');
    const peak=await count();
    await page.screenshot({path:output+'/'+area+'-morning.png'});
    await page.locator('#traffic-show').uncheck();
    await page.waitForFunction(()=>document.querySelector('#traffic-state').dataset.count==='0');
    await page.locator('#traffic-show').check();
    await page.waitForFunction(()=>Number(document.querySelector('#traffic-state').dataset.count)>0);
    await page.locator('#city-time').fill('03:00');
    await page.locator('#city-time').dispatchEvent('change');
    await page.waitForFunction(()=>document.querySelector('#traffic-state').textContent.includes('light'));
    const night=await count();assert.ok(peak>night,area+' peak '+peak+' night '+night);
    await page.screenshot({path:output+'/'+area+'-night.png'});
    console.log(area,{peak,night});
  }
  await load('pilot','view=green-bridge','12:00');
  await page.evaluate(()=>window.__sceneReady);
  const viewport=page.locator('#viewport');
  await viewport.screenshot({path:output+'/bridge-day.png'});
  const cars=await viewport.screenshot();
  await page.locator('#traffic-show').uncheck();
  await page.waitForFunction(()=>document.querySelector('#traffic-state').dataset.count==='0');
  assert.ok(!cars.equals(await viewport.screenshot()),'Visible cars change the street image');
  await page.locator('#traffic-show').check();
  await page.locator('#clock-speed').selectOption('1');
  const duration=await page.evaluate(()=>new Promise(resolve=>{
    const deltas=[];let last;
    function frame(t){
      if(last)deltas.push(t-last);last=t;
      if(deltas.length===90)resolve(deltas.sort((a,b)=>a-b)[85]);else requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }));
  console.log('Green Bridge, 1x, 1280x800, p95 frame interval (ms)',duration);
  assert.deepEqual(errors,[]);
} finally {await instance.close();}
