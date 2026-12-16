import {launch} from './lib/browser.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const [base,out]=process.argv.slice(2);
const {instance}=await launch();
try {
  const page=await instance.newPage({viewport:{width:1250,height:800}});
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  const start=base+'?survey=0&intro=0&cam=25.28745,54.67895,170,0,45&time=13:00&profile=low&perf=1&shots=1';
  await page.goto(start);
  await page.waitForSelector('.secret-count',{state:'attached',timeout:85000});
  await page.waitForFunction(()=>window.__viewer?.camera&&window.__sceneReady,null,{timeout:85000});
  await page.evaluate(()=>window.__sceneReady);
  await page.addStyleTag({content:'body>pre{display:none!important}'});
  const step=key=>page.waitForFunction(k=>document.querySelector('#control-goals span:only-child')?.dataset.step===k,key,{timeout:5500});
  const count=page.locator('.secret-count');
  await step('move');console.log('started');
  assert.equal(await count.isVisible(),false);
  await page.mouse.move(620,395);await page.mouse.down();await page.mouse.move(658,403,{steps:5});await page.mouse.up();
  await step('zoom');await page.mouse.wheel(0,-95);await step('select');console.log('lesson ready');
  await page.evaluate(async()=>{
    const c=window.__viewer.camera,[x,z]=c.projectLonLat(25.28745249,54.67895082);
    await c.flyTo({target:{x,z,y:c.elevation(x,z)+2.4},distance:155,polar:.73,azimuth:0},{instant:true});await c.settle();
  });
  assert.equal(await page.evaluate(()=>localStorage.getItem('vilnius:secrets:v1')),null);
  await page.waitForTimeout(500);await page.screenshot({path:out+'/mouse-start.jpg',quality:90});
  await page.mouse.click(625,400);
  await page.locator('.secret-reveal').waitFor({state:'visible',timeout:4500});
  await count.waitFor({state:'visible',timeout:6500});
  assert.equal(await count.innerText(),'01 / 20');
  await count.click();assert.equal(await page.locator('.secrets-cell:disabled').count(),19);
  await page.keyboard.press('Escape');
  await page.waitForSelector('.secrets-book',{state:'hidden',timeout:3500});
  await page.evaluate(async()=>{
    const c=window.__viewer.camera,[x,z]=c.projectLonLat(25.2877,54.6857);
    await c.flyTo({target:{x,z,y:c.elevation(x,z)},distance:720,polar:.95,azimuth:3.98},{instant:true});await c.settle();
  });
  await page.waitForTimeout(600);
  assert.equal(await page.evaluate(()=>window.__viewer.debug.scene.children.some(g=>g.userData.discovery)),false);
  await page.screenshot({path:out+'/desktop.jpg',quality:92});
  await count.click();await page.screenshot({path:out+'/collection.jpg',quality:90});
  await page.locator('.secrets-share').first().click();await page.locator('.secrets-card canvas').waitFor({timeout:4000});
  fs.writeFileSync(out+'/challenge.png',Buffer.from(await page.locator('.secrets-card canvas').evaluate(c=>c.toDataURL().split(',')[1]),'base64'));
  assert.deepEqual(errors,[]);
  console.log('Mouse, onboarding, gesture rejection, zoom release, Escape and score card passed');
}finally{await instance.close();}
