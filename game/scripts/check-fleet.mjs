import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {launch,parseArgs} from './lib/browser.mjs';
const args=parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8992',output:'output/playwright/vehicle-fleet'});
await mkdir(args.output,{recursive:true});
const {instance}=await launch(),errors=[];
try {
  const page=await instance.newPage({viewport:{width:1440,height:900}});
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
  for(const area of ['pilot','west']){
    await page.goto(args.url+'/?scene=/generated/'+area+'/scene.json&fleet=urbino12');
    await page.locator('#fleet-options').waitFor({state:'visible',timeout:90000});
    const choice=page.locator('#fleet-model'),canvas=page.locator('#viewport canvas');
    const ids=await choice.locator('option').evaluateAll(os=>os.map(o=>o.value).filter(Boolean));
    assert.equal(ids.length,18);
    for(const id of ids)await choice.selectOption(id);
    async function shot(id,name,pair=false,night=false){
      await choice.selectOption(id);
      await page.locator('#fleet-pair').setChecked(pair);
      await page.locator('#stop-light').selectOption(night?'night':'day');
      if(id==='trollino18')await page.locator('#fleet-joint').selectOption('22');
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
      await canvas.screenshot({path:args.output+'/'+area+'-'+name+'.png'});
    }
    await choice.selectOption('estate');
    await page.locator('#stop-light').selectOption('day');
    await page.locator('#fleet-color').selectOption('Blue');
    const blue=await canvas.screenshot();
    await page.locator('#fleet-color').selectOption('White');
    assert.ok(!blue.equals(await canvas.screenshot()),'Paint control changes the rendered scene');
    await page.locator('#fleet-generation').selectOption('older');
    const older=await canvas.screenshot();
    await page.locator('#fleet-generation').selectOption('newer');
    assert.ok(!older.equals(await canvas.screenshot()),'Generation changes the rendered scene');
    await page.locator('#fleet-color').selectOption('');
    await shot('urbino12','transit',true);
    await shot('14tr','legacy',true);
    await shot('14tr','legacy-detail');
    if(area==='pilot'){
      for(const view of ['front','side','rear','above','district']){
        await page.locator('#fleet-view').selectOption(view);
        await shot('32tr',view);
      }
      await page.locator('#fleet-view').selectOption('street');
      await shot('trollino18','articulation');await shot('bolt-ride','bolt',true);
      await shot('ambulance','ambulance-night',false,true);
      await shot('ambulance','ambulance');await shot('liftback','prius');
      await shot('urbino18','cabin-day');await shot('urbino18','cabin-night',false,true);
      await page.locator('#fleet-drive').check();
      const status=page.locator('#fleet-readout');
      if(args.frames){
        await mkdir(args.frames,{recursive:true});
        await page.waitForFunction(()=>Number(document.querySelector('#fleet-readout').textContent.match(/· (\d+) m/)?.[1])>=12);
        for(let i=0;i<24;i++){
          await canvas.screenshot({path:args.frames+'/'+String(i).padStart(3,'0')+'.png'});
          await page.waitForTimeout(100);
        }
      }
      await page.waitForFunction(()=>Number(document.querySelector('#fleet-readout').textContent.match(/articulation (\d+)/)?.[1])>15);
      await page.locator('#fleet-pause').check();
      const paused=await status.textContent();
      await canvas.screenshot({path:args.output+'/pilot-driving-night.png'});
      await page.waitForTimeout(120);
      assert.equal(await status.textContent(),paused);
      await page.locator('#fleet-direction').selectOption('-1');
      await page.waitForFunction(()=>/articulation -([2-9]\d)°/.test(document.querySelector('#fleet-readout').textContent));
      await page.locator('#fleet-drive').uncheck();
      await shot('fire','fire');await shot('police','police');
      await page.locator('#fleet-blue').check();
      await page.locator('#stop-light').selectOption('night');
      await canvas.screenshot({path:args.output+'/pilot-police-night.png'});
      await page.locator('#fleet-blue').uncheck();
    }
    await choice.selectOption('');assert.equal(await page.locator('#fleet-options').isVisible(),false);
  }
  assert.deepEqual(errors,[]);console.log('18 vehicles in both scenes, controls, captures and console passed.');
} finally {await instance.close();}
