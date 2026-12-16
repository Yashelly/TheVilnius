import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {dirname} from 'node:path';
import {installReplayClock,launch,parseArgs,withParams} from './lib/browser.mjs';

const options=parseArgs(process.argv.slice(2),{
  url:'http://127.0.0.1:8996',output:'output/playwright/traffic-scenarios/clock-rates.json',
});
const bridge=[25.2798834,54.690826],viewport={width:1920,height:1080};
const detailed='lane simulation',estimate='time-lapse estimate';
const round=n=>Math.round(n*100)/100;
const range=values=>values.length?[round(Math.min(...values)),round(Math.max(...values))]:null;
const {instance,launch:browser}=await launch();
try{
  const page=await instance.newPage({viewport});
  await installReplayClock(page,'2026-12-04T08:00:00+02:00');
  const assets=new Set(),errors=[];
  function asset(url){
    const path=new URL(url).pathname;
    if(/\/assets\/(index|traffic-worker)-[^/]+\.js$/.test(path))assets.add(path.split('/').at(-1));
  }
  page.on('response',response=>asset(response.url()));
  page.on('worker',worker=>asset(worker.url()));
  page.on('pageerror',error=>errors.push(error.message));
  const mode=expected=>page.waitForFunction(mode=>
    document.querySelector('#traffic-state')?.dataset.network===mode,expected,{timeout:60000});
  const exact=()=>page.waitForFunction(()=>{
    const traffic=window.__viewer?.debug?.traffic, label=document.querySelector('#traffic-state');
    const sampled=label?.dataset.sampledSeconds;
    return traffic && label.dataset.network==='lane simulation' && Number(label.dataset.count)>0 &&
      sampled!==undefined && sampled!=='' && Math.abs(traffic.seconds()-Number(sampled))<1e-6;
  },null,{timeout:60000});

  await page.goto(withParams(options.url,{scene:'/generated/pilot/scene.json',view:'green-bridge',time:'08:00',perf:1,survey:1}));
  await page.waitForFunction(()=>window.__viewer?.debug?.traffic,null,{timeout:60000});
  await page.evaluate(([lon,lat])=>{
    const {camera,controls,streaming,render}=window.__viewer.debug;
    const [x,z]=streaming.model.project([lon,lat]),y=streaming.model.elevation(x,z);
    controls.target.set(x,y,z);
    camera.position.set(x-25,y+23,z+28);
    controls.update();
    render();
  },bridge);
  await exact();

  const rates=[];
  for(const speed of [1,60,600]){
    await page.locator('#clock-speed').selectOption(String(speed));
    const expected=speed===600?estimate:detailed;
    await mode(expected);
    const samples=await page.evaluate(async()=>{
      const traffic=window.__viewer.debug.traffic, label=document.querySelector('#traffic-state');
      const start=performance.now(), rows=[];
      do{
        const time=traffic.seconds(), sampled=label.dataset.sampledSeconds;
        rows.push({time,sampled:sampled?Number(sampled):null,mode:label.dataset.network,
          cars:Number(label.dataset.count),nearby:traffic.snapshot().length,text:label.textContent});
        await new Promise(resolve=>setTimeout(resolve,100));
      }while(performance.now()-start<8000);
      return rows;
    });
    const first=samples[0],last=samples.at(-1),visible=samples.filter(row=>row.cars>0);
    const modes=[...new Set(samples.map(row=>row.mode))];
    assert.deepEqual(modes,[expected]);
    assert.ok(visible.length===samples.length,speed+'× keeps private traffic visible');
    if(speed===600)assert.ok(samples.every(row=>row.text.includes(estimate)));
    const resumed=await page.evaluate(()=>{
      const start=performance.now(),select=document.querySelector('#clock-speed');
      select.value='0';select.dispatchEvent(new Event('change'));
      return start;
    });
    await exact();
    const settled=await page.evaluate(start=>{
      const traffic=window.__viewer.debug.traffic, label=document.querySelector('#traffic-state');
      return {elapsedMs:performance.now()-start,requestedSeconds:traffic.seconds(),
        sampledSeconds:Number(label.dataset.sampledSeconds),mode:label.dataset.network,cars:Number(label.dataset.count)};
    },resumed);
    rates.push({speed,modes,samples:samples.length,visibleSamples:visible.length,
      displayedCars:range(samples.map(row=>row.cars)),nearbyCars:range(samples.map(row=>row.nearby)),
      requestedSeconds:[round(first.time),round(last.time)],
      displaySampleAgeSeconds:range(samples.filter(row=>row.sampled!==null).map(row=>row.time-row.sampled)),
      ...(speed===600?{sampleBasis:'demand estimate time'}:{sampleBasis:'lane worker time'}),settled});
  }

  await page.goto(withParams(options.url,{scene:'/generated/vilnius/scene.json',lon:bridge[0],lat:bridge[1],time:'08:00',survey:1}));
  await page.waitForFunction(()=>Number(document.querySelector('#traffic-state')?.dataset.count)>0,null,{timeout:60000});
  await page.locator('#clock-speed').selectOption('600');
  await page.waitForFunction(()=>document.querySelector('#traffic-state')?.textContent.includes('time-lapse estimate'));
  const atlas=await page.locator('#traffic-state').evaluate(label=>({text:label.textContent,cars:Number(label.dataset.count)}));
  assert.ok(atlas.cars>0);
  await page.locator('#clock-speed').selectOption('0');
  await page.waitForFunction(()=>!document.querySelector('#traffic-state')?.textContent.includes('time-lapse estimate'));
  assert.deepEqual(errors,[]);

  const result={browser,viewport,bridge,assets:[...assets],sampleIntervalMs:100,sampleWindowMs:8000,rates,atlas};
  await mkdir(dirname(options.output),{recursive:true});
  await writeFile(options.output,JSON.stringify(result,null,2)+'\n');
  console.log(JSON.stringify({assets:result.assets,rates,atlas},null,2));
}finally{await instance.close();}
