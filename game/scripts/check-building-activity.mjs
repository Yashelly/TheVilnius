// Run against ./city preview after building pilot, west and st-anne (with --tiles).
import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';
import {PNG} from 'pngjs';
import {inspectKind,inspectDistantBuilding} from './lib/pick-canvas.mjs';

const args = parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8765',output:'output/playwright/building-activity'});
const {instance} = await launch();
const errors=[], report=[], cards={}, picks={};
await mkdir(args.output,{recursive:true});
try {
  const page = await instance.newPage({viewport:{width:1360,height:840},deviceScaleFactor:1});
  page.setDefaultTimeout(75000);
  const props=[];
  let injectedFailure=false;
  page.on('request',req => { if (/\/props-/.test(req.url())) props.push(req.url()); });
  page.on('pageerror',err=>{errors.push(err.message); console.error(page.url(),err.stack);});
  page.on('console',msg=>{if(msg.type()==='error' && !(injectedFailure && msg.text().includes('503'))) {errors.push(msg.text()); console.error(msg.text());}});
  await page.route(/^https?:/,route => new URL(route.request().url()).origin === new URL(args.url).origin ?
    route.continue() : Promise.reject(Error('External request '+route.request().url())));
  const frames = () => page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  async function time(value) {
    await page.locator('#city-time').fill(value);
    await page.locator('#city-time').dispatchEvent('change');
    await frames();
  }
  async function open(area,view,extra={}) {
    props.length=0;
    const url=new URL(args.url);
    url.search=new URLSearchParams({scene:'/generated/'+area+'/scene.json',view,time:'12:00',perf:'loop',...extra});
    await page.goto(url.href);
    await page.waitForFunction(()=>window.__viewer?.debug);
    await page.evaluate(()=>window.__sceneReady);
    await page.evaluate(()=>{const pre=document.querySelector('pre[aria-hidden]');if(pre)pre.hidden=true;});
    await frames();
    assert.equal(props.length,0,'Details fetched before selection');
  }
  const canvas=page.locator('#viewport canvas');
  const capture = name => canvas.screenshot({path:join(args.output,name+'.png'),style:'.map-top,.map-bottom,.map-credit { visibility:hidden !important; }'});
  async function clickAt(id,waitForDetails=true) {
    const candidates=await page.evaluate(id=>{
      const {THREE,camera,streaming}=window.__viewer.debug;
      // Landmarks are batched (architecture.js landmarkBatchMesh): sample the landmark's own vertex range.
      const mesh=streaming.model.buildings.find(o=>o.userData.landmarkBatch && o.userData.entries.some(e=>e.feature?.id===id && e.architecture));
      if(!mesh)throw Error('Missing model '+id);
      const k=mesh.userData.entries.findIndex(e=>e.feature?.id===id && e.architecture);
      const first=k?mesh.userData.vertexEnds[k-1]:0, last=mesh.userData.vertexEnds[k];
      const pos=mesh.geometry.getAttribute('position');
      const box=new THREE.Box3();
      for(let i=first;i<last;i++) box.expandByPoint(mesh.localToWorld(new THREE.Vector3().fromBufferAttribute(pos,i)));
      const center=box.getCenter(new THREE.Vector3());
      const r=document.querySelector('#viewport canvas').getBoundingClientRect();
      const points=[center];
      for(let i=first;i<last;i+=Math.max(1,Math.floor((last-first)/80))) {
        points.push(mesh.localToWorld(new THREE.Vector3().fromBufferAttribute(pos,i)));
      }
      return points.map(p=>p.project(camera)).filter(p=>Math.abs(p.x)<.92 && Math.abs(p.y)<.82)
        .map(p=>[r.left+(p.x+1)*r.width/2,r.top+(1-p.y)*r.height/2]);
    },id);
    const start=performance.now();
    let found=false;
    for(const pt of candidates) {
      await page.mouse.click(...pt);
      if ((await page.locator('#inspection').textContent()).includes(id)) {found=true;break;}
    }
    assert.ok(found,'No visible click selected '+id+' · '+await page.locator('#inspection').textContent());
    if (waitForDetails) await page.waitForFunction(()=>!document.querySelector('#inspection')?.textContent.includes('Loading sources'));
    return Math.round(performance.now()-start);
  }
  for(const [area,view,target] of [['pilot','europa','building-grpk-d1866950-e94c-43c7-8d05-b9f6d9d5fe51'],
      ['west','lazdynai-family',null],['st-anne','st-anne','building-osm-way-387669997']]){
    for (const tiled of [false,true]) {
      await open(area+(tiled?'-tiles':''),view);
      const tag=area+(tiled?'-tiles':'');
      const info={scene:tag};
      if(target){
        info.first_click_ms=await clickAt(target);
        info.cached_click_ms=await clickAt(target);
        info.details_requests=props.length;
        if(tiled) assert.equal(props.length,1);
        cards[tag]=await page.locator('#inspection').textContent();
        if(tiled) assert.equal(cards[tag],cards[area]);
        if(area==='pilot') {
          assert.match(cards[tag],/Konstitucijos pr\. 7/);
          assert.match(cards[tag],/Registered purpose/);
        }
      }
      if(!tiled) {
        await page.keyboard.press('Escape');
        const shots={};
        for(const [label,h] of [['morning','07:00'],['noon','12:00'],['evening','18:30'],['night','02:00']]){
          await time(h);
          shots[label]=await capture(tag+'-'+label);
        }
        // Count materially changed pixels between two fully dark hours at the same camera.
        const a=PNG.sync.read(shots.evening),b=PNG.sync.read(shots.night);
        let count=0;
        for(let i=0;i<a.data.length;i+=4) if(a.data[i]-b.data[i]>18) count++;
        info.evening_brighter_pixels=count;
        if(area!=='st-anne')assert.ok(count>60,tag+' has no evening/night contrast');
      }
      report.push(info); console.log(info);
    }
  }
  await open('pilot','cathedral');
  await time('21:00');
  const bell='building-grpk-b95feca9-eb69-43a4-8414-5a7df1c3276b';
  await clickAt(bell);
  assert.match(await page.locator('#inspection').textContent(),/facade lit/);
  const state=await page.locator('[data-building-lighting]').textContent();
  await page.locator('#street-lights-on').uncheck();
  await frames();
  assert.equal(await page.locator('[data-building-lighting]').textContent(),state);
  await page.locator('#street-lights-on').check();
  await page.keyboard.press('Escape');
  await capture('cathedral-bell-tower-night');
  await time('12:00');
  await capture('cathedral-bell-tower-day');
  await open('pilot','europa',{time:'08:00'});
  for(const kind of ['building','abandoned','road','path','crossing','tree','platform','signal','sign','court','plaza','memorial','bridge','water','street_lighting','land cover']) {
    picks[kind]=await inspectKind(page,kind);
    console.log(kind,picks[kind].id);
  }
  await open('pilot','green-bridge',{time:'08:00'});
  await page.waitForFunction(()=>Number(document.querySelector('#traffic-state').dataset.count)>0);
  picks.vehicle=await inspectKind(page,'vehicle');
  await open('pilot','green-bridge',{time:'08:00'});
  await page.waitForFunction(()=>window.__viewer.debug.scene.children.some(o=>o.name.startsWith('Scheduled ')));
  const mode=await page.evaluate(()=>window.__viewer.debug.scene.children.find(o=>o.name.startsWith('Scheduled ')).userData.inspectMoving().read().properties.kind);
  picks.transit=await inspectKind(page,mode);
  await open('pilot','green-bridge',{time:'08:00'});
  const crossingTime=await page.evaluate(()=>{
    const {traffic,streaming,controls}=window.__viewer.debug;
    const center=streaming.model.unproject(controls.target.x,controls.target.z);
    for(let minute=480;minute<600;minute++) {
      if(traffic.simulation.walkers(center,300,minute*60,true).length) {
        return String(Math.floor(minute/60)).padStart(2,'0')+':'+String(minute%60).padStart(2,'0');
      }
    }
    throw Error('No simulated crossing in the morning window');
  });
  await time(crossingTime);
  await page.waitForFunction(()=>window.__viewer.debug.scene.getObjectByName('Pedestrians on crossings')?.count>0);
  picks.pedestrian=await inspectKind(page,'pedestrian');
  await open('pilot','green-bridge',{fleet:'urbino12',drive:'1'});
  await page.locator('#fleet-pause').check();
  await canvas.click();
  await page.waitForFunction(()=>document.querySelector('#inspection').textContent.includes('display-urbino12'));
  picks.fleet=await page.locator('#inspection h3').textContent();
  await open('pilot','neris-ferry',{time:'12:00',season:'summer',shots:'1'});
  picks.ferry=await inspectKind(page,'ferry');
  await open('stotis','overview');
  picks.rail=await inspectKind(page,'rail');
  await open('pilot-tiles','green-bridge');
  picks.tiledPlatform=await inspectKind(page,'platform');
  assert.match(await page.locator('#inspection').textContent(),/Boarding point/);
  picks.tiledLamp=await inspectKind(page,'street_lighting');
  assert.match(await page.locator('#inspection').textContent(),/Height/);
  await open('pilot-tiles','overview');
  picks.distantBuilding=await inspectDistantBuilding(page);
  const europa='building-grpk-d1866950-e94c-43c7-8d05-b9f6d9d5fe51';
  await open('pilot-tiles','europa');
  await page.route(/\/props-/, async route => {
    injectedFailure=true;
    await route.fulfill({status:503,body:'test'});
  },{times:1});
  await clickAt(europa);
  await page.getByRole('button',{name:'Retry'}).click();
  await page.waitForFunction(()=>document.querySelector('#inspection').textContent.includes('Konstitucijos pr. 7'));
  injectedFailure=false;
  await open('pilot-tiles','europa');
  let release;
  const gate=new Promise(resolve=>{release=resolve;});
  await page.route(/\/props-/,async route=>{await gate;await route.continue();},{times:1});
  await clickAt(europa,false);
  await page.waitForFunction(()=>document.querySelector('#inspection').textContent.includes('Loading sources'));
  await page.keyboard.press('Escape');
  const done=page.waitForResponse(r=>r.url().includes('/props-'));
  release();
  await done; await frames();
  assert.match(await page.locator('#inspection').textContent(),/Select an object/);
  await open('west','lazdynai-family');
  picks.residential=await inspectKind(page,'residential');
  await open('vilnius','europa',{street:'1',detail:'pilot',lon:'25.27792',lat:'54.69643'});
  await clickAt('building-grpk-d1866950-e94c-43c7-8d05-b9f6d9d5fe51');
  assert.match(await page.locator('#inspection').textContent(),/Konstitucijos pr\. 7/);
  assert.deepEqual(errors,[]);
} finally {
  await writeFile(join(args.output,'inspection.json'),JSON.stringify({report,cards,picks,errors},null,2)+'\n');
  await instance.close();
}
