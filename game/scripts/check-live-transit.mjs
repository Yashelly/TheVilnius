import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {installReplayClock,launch,parseArgs} from './lib/browser.mjs';
const {url,output}=parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8992',output:'output/playwright/live-transit'});
await mkdir(output,{recursive:true});
const {instance}=await launch();
try {
  const page=await instance.newPage({viewport:{width:1360,height:840}});
  const errors=[], bundles=new Set();
  await installReplayClock(page,'2026-12-04T08:00:00+02:00');
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
  page.on('response',response=>{
    const path=new URL(response.url()).pathname;
    if(/\/assets\/(index|traffic-worker)-[^/]+\.js$/.test(path))bundles.add(path.split('/').at(-1));
  });
  const ready=()=>page.locator('#transit-trip option').first().waitFor({state:'attached',timeout:90000});
  const selectedPosition=()=>page.locator('#transit-info').getAttribute('data-position');
  const arrival=()=>page.locator('#transit-info').evaluate(el=>({
    simulated:Number(el.dataset.eta),scheduled:Number(el.dataset.scheduledEta),
    position:el.dataset.position,
  }));
  const rendered=()=>page.locator('#transit-info[data-rendered="true"]').waitFor({timeout:30000});
  const atlas=url+'/?scene=/generated/vilnius/scene.json';
  await page.goto(url+'/?scene=/generated/pilot/scene.json&view=green-bridge&perf=1');
  await ready();
  await page.waitForFunction(()=>window.__viewer?.debug?.traffic);
  assert.equal(await page.inputValue('#clock-speed'),'1');
  assert.equal(await page.inputValue('#city-time'),'08:00');
  const readTime=()=>page.evaluate(()=>window.__viewer.debug.traffic.seconds()*1000);
  const a=await readTime(), start=Date.now();
  await page.waitForTimeout(1400);
  assert.ok(Math.abs((await readTime())-a-(Date.now()-start))<350,'real-time clock rate');
  await page.locator('#clock-speed').selectOption('0');
  const paused=await readTime();
  await page.waitForTimeout(300);
  assert.equal(await readTime(),paused);
  for(const speed of [60,600]){
    const before=await readTime();
    const wall=Date.now();
    await page.locator('#clock-speed').selectOption(String(speed));
    await page.waitForTimeout(550);
    const elapsed=((await readTime())-before)/speed;
    assert.ok(elapsed>=150 && Math.abs(elapsed-(Date.now()-wall))<500,speed+'× clock rate');
    await page.locator('#clock-speed').selectOption('0');
    await ready();
  }
  await page.goto(atlas);
  await ready();
  await page.locator('#city-time').fill('08:00');
  await page.locator('#city-time').dispatchEvent('change');
  await page.waitForFunction(()=>parseInt(document.querySelector('#transit-count')?.textContent)>=543,null,{timeout:60000});
  await page.goto(atlas+'&time=07%3A07&trip=A1G-08-1-260901-ab-0710');
  await ready();
  assert.match(await page.textContent('#transit-info'),/Stotis/);
  await page.goto(atlas+'&time=07%3A20&trip=A1G-08-1-260901-ab-0710');
  await ready();
  for(let minute=21;minute<=27 && !(await page.textContent('#transit-info')).includes('Žaliasis tiltas');minute++){
    await page.locator('#city-time').fill('07:'+minute);
    await page.locator('#city-time').dispatchEvent('change');
    await page.waitForTimeout(120);
  }
  const bridgeTime=await page.inputValue('#city-time');
  assert.match(await page.textContent('#transit-info'),/Simulated arrival.*Scheduled/);
  assert.match(await page.textContent('#transit-info'),/Žaliasis tiltas/);
  const later=await arrival();
  assert.ok(later.position && later.simulated>later.scheduled);
  const id=await page.inputValue('#transit-trip');
  await page.locator('#city-time').fill('07:07');
  await page.locator('#city-time').dispatchEvent('change');
  await page.waitForFunction(()=>document.getElementById('transit-info')?.textContent.includes('Stotis'));
  await page.locator('#city-time').fill(bridgeTime);
  await page.locator('#city-time').dispatchEvent('change');
  await page.waitForFunction(position=>document.getElementById('transit-info')?.dataset.position===position,later.position);
  assert.deepEqual(await arrival(),later);
  await page.locator('#transit-follow').check();
  await rendered();
  await page.locator('#traffic-show').uncheck();
  await page.waitForFunction(()=>document.getElementById('traffic-state')?.dataset.count==='0');
  assert.deepEqual(await arrival(),later);
  await page.locator('#traffic-show').check();
  await page.screenshot({path:output+'/atlas.png'});
  await page.click('#transit-open');
  await ready();
  assert.equal(await page.inputValue('#clock-speed'),'0');
  assert.equal(await page.inputValue('#city-time'),bridgeTime);
  assert.equal(await page.inputValue('#transit-trip'),id);
  await rendered();
  // The street opens its own scene with its own lane network and a world started at this time, while the atlas
  // world ran from 07:20 over five coverage areas. Since a trip keeps the delay it built up on one timeline
  // (REPORT.md section 16), the simulated arrival may differ between the two; the trip and its schedule may not.
  // Upper bound: both worlds plan the trip from the same timetable and differ only in the waits at signals and in
  // queues on the leg to the next stop. The synthetic signal plans serve every stage once in each 120 s window
  // (traffic-signals.js WINDOW; the longest wait for green on an arterial approach is 104 s at 08:00,
  // check-signal-greens.mjs), so on one leg the two can differ by at most about one window; more would mean a
  // delay reset or counted twice between the timelines. Measured: 20 s with the old plans, 51 s with the
  // synthetic split (REPORT.md section 19).
  const street=await arrival();
  assert.equal(street.scheduled,later.scheduled);
  assert.ok(street.position && street.simulated>=street.scheduled);
  assert.ok(Math.abs(street.simulated-later.simulated)<=120,
    'street arrival '+street.simulated+' within one signal window of the map arrival '+later.simulated);
  console.log('Arrival on the map',later.simulated,'in the street',street.simulated);
  await page.evaluate(time=>window.setReplayWallTime('2026-12-04T'+time+':00+02:00'),bridgeTime);
  await page.locator('#clock-speed').selectOption('1');
  const p95=await page.evaluate(()=>new Promise(resolve=>{
    const intervals=[];let previous;
    function frame(now){
      if(previous!==undefined)intervals.push(now-previous);
      previous=now;
      if(intervals.length===80)resolve(intervals.sort((a,b)=>a-b)[75]);
      else requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }));
  console.log('Following 1G at 1x, 1360 x 840, frame interval p95 (ms):',p95);
  await page.locator('#clock-speed').selectOption('60');
  for(let i=0;i<8;i++){
    await page.waitForTimeout(180);
    await page.locator('#viewport').screenshot({path:output+'/frame-'+i+'.png'});
  }
  await page.locator('#clock-speed').selectOption('0');
  await page.locator('.atlas-back').click();
  await ready();
  assert.equal(await page.inputValue('#transit-trip'),id);
  for(const area of ['pilot','west']){
    await page.goto(url+'/?scene=/generated/'+area+'/scene.json&time=22%3A00');
    await ready();
    assert.equal(await page.inputValue('#clock-speed'),'0');
    assert.equal(await page.inputValue('#city-time'),'22:00');
    assert.ok(parseInt(await page.textContent('#transit-count'))>0);
  }
  async function checkWest(trip,start,file){
    await page.goto(url+'/?scene=/generated/west/scene.json&survey=1&time=08%3A'+start+'&trip='+trip+'&follow=1');
    await ready();
    for(let minute=start;minute<=45;minute++){
      await page.locator('#city-time').fill('08:'+minute);
      await page.locator('#city-time').dispatchEvent('change');
      await page.waitForTimeout(100);
      const position=await selectedPosition();
      if(!position)continue;
      const [lon,lat]=position.split(',').map(Number);
      if(lon<25.208 || lon>25.2185 || lat<54.675 || lat>54.689)continue;
      await rendered();
      const west=await arrival();
      assert.ok(west.simulated>0 && west.scheduled>0);
      await page.screenshot({path:output+'/'+file+'.png'});
      return west.simulated-west.scheduled;
    }
    assert.fail(trip+' did not render inside west');
  }
  // The route 21 platform at Paukščių takas is outside west. The route 16 platform is inside.
  const busDelta=await checkWest('A21-01-1-261109-ab1-0810',19,'west');
  const trolleyDelta=await checkWest('T16-02-1-261122-ab-0800',22,'west-trolleybus');
  await page.goto(atlas+'&street=1&lon=25.28349&lat=54.67025&perf=1&time=07%3A07&trip='+id+'&follow=1');
  await rendered();
  await page.evaluate(()=>window.setReplayWallTime('2026-12-04T07:07:00+02:00'));
  await page.locator('#clock-speed').selectOption('1');
  await page.waitForFunction(trip=>{
    const viewer=window.__viewer?.debug;
    const bus=viewer?.scene.getObjectByName('Scheduled '+trip);
    return bus?.getObjectByName('indicatorLeft')?.material.emissiveIntensity>1
      && viewer.traffic.seconds()<25623;
  },id,{timeout:15000});
  await page.locator('#clock-speed').selectOption('0');
  await page.screenshot({path:output+'/stotis-indicator.png'});
  assert.deepEqual(errors,[]);
  console.log('Viewer bundles:',[...bundles].join(', '));
  console.log('Arrival deviation (s): 1G',later.simulated-later.scheduled,'· west bus 21',busDelta,'· west trolleybus 16',trolleyDelta);
  console.log('Passed 1×/60×/600× clock rates, pause and seek, 1G map/street pose and arrival continuity, curb indicator, two night areas and two west fleet meshes.');
} finally {await instance.close();}
