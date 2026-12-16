// Run against the normal local preview. The bounded recording starts at the configured summer route position.
import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {mkdtemp} from 'node:fs/promises';
import {launch, parseArgs} from './lib/browser.mjs';

const options = parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8892',output:'output/playwright/water'});
const {instance} = await launch();
const result = {errors:[],externalRequests:[],frames:{},captures:[]};
const framesDir = await mkdtemp(join(tmpdir(),'neris-recording-'));
await mkdir(options.output,{recursive:true});
try {
  const page = await instance.newPage({viewport:{width:1360,height:840}, deviceScaleFactor:1});
  page.setDefaultTimeout(90000);
  const local = new URL(options.url).origin;
  let legacy=false;
  await page.route(/^https?:/, async route => {
    const url=new URL(route.request().url());
    if (url.origin !== local) {result.externalRequests.push(url.href); return route.abort();}
    if (legacy && url.pathname === '/generated/pilot/scene.json') {
      const response=await route.fetch(), scene=await response.json();
      delete scene.hydrography;
      for (const f of scene.geography.features) delete f.properties.hydroSurface;
      return route.fulfill({json:scene});
    }
    return route.continue();
  });
  page.on('pageerror',e=>result.errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error') result.errors.push(m.text());});
  const canvas=page.locator('#viewport canvas:not([aria-hidden=true])');
  async function ready() {
    await page.waitForFunction(()=>window.__sceneReady !== undefined);
    await page.evaluate(()=>window.__sceneReady);
    await page.addStyleTag({content:'#map > :not(#viewport), .map-top, .map-bottom, .status, pre[aria-hidden] {visibility:hidden!important}'});
  }
  async function visit(area,params={}) {
    const url=new URL(options.url);
    url.search=new URLSearchParams({scene:'/generated/'+area+'/scene.json',time:'12:00',...params});
    await page.goto(url.href); await ready();
  }
  async function capture(name) {
    await canvas.screenshot({path:join(options.output,name+'.png')});
    result.captures.push(name);
  }
  async function measure(key) {
    await page.evaluate(()=>new Promise(resolve=>{
      let n=135; const sample=()=>--n ? requestAnimationFrame(sample) : resolve(); requestAnimationFrame(sample);
    }));
    result.frames[key]=await page.evaluate(()=>window.__perf.snapshot().frame ?? window.__perf.snapshot().frames);
  }
  legacy=true; await visit('pilot',{perf:'loop',view:'neris-quay'}); await measure('legacy'); legacy=false;
  await visit('pilot',{perf:'loop',view:'neris-quay'});
  await capture('neris-survey-day'); await measure('hydrography');
  await page.locator('#city-time').fill('22:00'); await page.locator('#city-time').dispatchEvent('change');
  await capture('neris-survey-night');
  await page.locator('#water-season').click(); await page.waitForURL(/season=summer/); await ready();
  assert.match(await page.locator('#clock-date').innerText(),/2026-06-04/);
  await page.evaluate(()=>window.__viewer.show('neris-ferry'));
  const position=()=>page.evaluate(()=>{
    let hull;
    window.__viewer.debug.scene.traverse(o=>{if(o.isMesh && o.userData.feature?.properties.role==='route') hull=o.parent;});
    if(!hull?.visible) return null;
    return hull.position.toArray();
  });
  const first=await position();
  assert.ok(first,'Summer vessel visible');
  const start=Date.now();
  for(let i=0;i<36;i++) {
    await canvas.screenshot({path:join(framesDir,String(i).padStart(3,'0')+'.png')});
    await page.waitForTimeout(Math.max(0,start+(i+1)*800-Date.now()));
  }
  const last=await position();
  result.boat={start:first,end:last,seconds:(Date.now()-start)/1000};
  assert.ok(last && Math.hypot(last[0]-first[0],last[2]-first[2])>30,'Vessel moves');
  await capture('green-bridge-summer');
  const crossing = await page.evaluate(([first,last])=>{
    const {streaming} = window.__viewer.debug;
    return [first,last].map(p=>streaming.model.unproject(p[0],p[2]));
  },[first,last]);
  result.boat.lonLat = crossing;
  const deck = await page.evaluate(()=>{
    const {streaming} = window.__viewer.debug, model = streaming.model;
    const feature=streaming.v1Scene.geography.features.find(f=>f.properties.name==='Green Bridge' && f.properties.deck_axis);
    const xy=feature.properties.deck_axis[1];
    return {xy,level:model.roadDecks.get(feature.id)(...model.project(xy))};
  });
  assert.ok(crossing[0][0]>deck.xy[0] && crossing[1][0]<deck.xy[0],'The recording crosses Green Bridge');
  result.boat.deckAboveRoofM = deck.level-Math.max(first[1],last[1])-2.6;
  assert.ok(result.boat.deckAboveRoofM>0,'Catamaran fits below the modeled deck');

  execFileSync('ffmpeg',['-hide_banner','-loglevel','error','-y','-framerate','6','-i',join(framesDir,'%03d.png'),
    '-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-pix_fmt','yuv420p','-movflags','+faststart',join(options.output,'neris-summer.mp4')]);
  await visit('markuciai-manor',{view:'manor-water'}); await capture('manor-pond');
  await page.evaluate(()=>window.__viewer.show('manor-stream')); await capture('manor-stream');
  await page.evaluate(()=>window.__viewer.show('markuciai-manor')); await capture('manor-roof');
  await visit('pilot-tiles',{view:'neris-ferry',season:'summer',perf:'1'}); await capture('tiled-river');
  assert.ok(await position(),'Vessel visible in streamed scene');
  const samples=[];
  for (let i=0;i<32;i++) {
    samples.push(await position());
    if (i>0 && samples[0][0]*samples.at(-1)[0]<0) break;
    await page.waitForTimeout(600);
  }
  assert.ok(samples.every(Boolean),'Vessel is present throughout the tile crossing');
  assert.ok(samples[0][0]*samples.at(-1)[0]<0,'Vessel crosses the central tile boundary');
  const gaps=samples.slice(1).map((p,i)=>Math.hypot(...p.map((v,k)=>v-samples[i][k])));
  result.tileCrossing={samples:samples.length,firstX:samples[0][0],lastX:samples.at(-1)[0],largestStepM:Math.max(...gaps)};
  assert.ok(result.tileCrossing.largestStepM<4,'Continuous motion at the tile boundary');
  await visit('vilnius'); await page.locator('#water-route').check(); await capture('municipal-water');
  await visit('vilnius',{lon:'25.27932',lat:'54.69118'});
  await page.locator('#water-route').check();
  const b=await canvas.boundingBox();
  await canvas.click({position:{x:b.width/2,y:b.height/2}});
  result.atlasPick=await page.locator('#inspection').innerText();
  assert.match(result.atlasPick,/river|pier|seasonal/i);
  assert.deepEqual(result.errors,[]); assert.deepEqual(result.externalRequests,[]);
} finally {
  await writeFile(join(options.output,'browser.json'),JSON.stringify(result,null,2)+'\n');
  await instance.close();
}
