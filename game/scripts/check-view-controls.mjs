import {launch} from './lib/browser.mjs';
import assert from 'node:assert/strict';
import {mkdirSync} from 'node:fs';

const [root, out] = process.argv.slice(2);
mkdirSync(out,{recursive:true});
const {instance}=await launch();
try {
 for (const mobile of [true,false]) {
  const name=mobile?'touch':'mouse', errors=[];
  const ctx=await instance.newContext({viewport:mobile?{width:390,height:844}:{width:1160,height:750},hasTouch:mobile,isMobile:mobile,deviceScaleFactor:1});
  await ctx.addInitScript(()=>{
    window.shared=[]; window.copied=[];
    Object.defineProperty(navigator,'share',{configurable:true,value:async data=>window.shared.push(data)});
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async url=>window.copied.push(url)}});
  });
  const page=await ctx.newPage();
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()])});
  await page.route('**/*',r=>r.request().url().startsWith('http')&&!r.request().url().startsWith(root)?r.abort():r.continue());
  const ready=async url=>{
    await page.goto(url);
    await page.waitForSelector('.hud.ready #time-line',{timeout:85000});
    await page.waitForTimeout(1100);
  };
  await ready(root+'?intro=0&profile=low&cam=25.28780,54.68565,452,132,57&time=13:00');
  const screenshot=tag=>page.screenshot({path:out+'/'+name+'-'+tag+'.jpg',quality:90});
  const label=()=>page.locator('#time-hour').innerText();
  const arc=()=>page.locator('#time-arc').isVisible();
  const step=async kind=>page.waitForFunction(k=>document.querySelector('#control-goals span:only-child')?.dataset.step===k,kind,{timeout:5000});
  await step('move');await screenshot('start');
  const cdp=await ctx.newCDPSession(page);
  async function drag(x,y,dx,dy=0) {
    if (mobile) {
      const touch=(type,i)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchEnd'?[]:[{x:x+i*dx,y:y+i*dy}]});
      await touch('touchStart',0);
      for(const i of [.25,.5,.75,1]) await touch('touchMove',i);
      await touch('touchEnd',1);
    } else {
      await page.mouse.move(x,y); await page.mouse.down();await page.mouse.move(x+dx,y+dy,{steps:5});await page.mouse.up();
    }
    await page.waitForTimeout(320);
  }
  const rect=await page.locator('#time-line').boundingBox(), y=rect.y+1;
  const x=f=>rect.x+f*rect.width;
  const start=await label();
  await (mobile?page.touchscreen.tap(x(.85),y):page.mouse.click(x(.85),y));
  await drag(x(.4),y,3);await drag(x(.25),y,3,-40);
  assert.equal(await label(),start);assert.equal(await arc(),false);
  const mark=await page.locator('#time-mark').boundingBox();
  await drag(mark.x+mark.width/2,y-9,.31*rect.width);
  assert.match(await label(),/^20:/);assert.equal(await arc(),false);
  await drag(x(.18),y,.1*rect.width);
  assert.match(await label(),/^06:/);await step('move');
  await drag(x(.55),y,.35*rect.width);
  assert.match(await label(),/^21:/);await screenshot('night');
  const activate=async s=>mobile?page.locator(s).tap():page.locator(s).click();
  await activate('#time-toggle');assert.ok(await arc());
  await page.keyboard.press('Escape');await page.waitForTimeout(330);assert.equal(await arc(),false);
  await activate('#share-button');await page.waitForTimeout(300);
  const {shared,copied}=await page.evaluate(()=>({shared,copied}));
  assert.equal(shared.length,mobile?1:0);assert.equal(copied.length,mobile?0:1);
  const link=mobile?shared[0].url:copied[0], saved=new URL(link);
  assert.ok(saved.searchParams.has('cam'));assert.equal(saved.searchParams.get('time'),await label());
  assert.equal(saved.pathname,'/view/old-night/');
  if(mobile){
    await page.evaluate(()=>Object.defineProperty(navigator,'share',{value:undefined}));
    await page.waitForTimeout(500);
    await activate('#share-button');await page.waitForTimeout(300);
  }
  assert.match(await page.locator('#hud-toast').innerText(),/Link copied/);
  await screenshot('copy');
  await drag(x(.45),320,50,30);
  await step('zoom');console.log(name,'tap, jitter, vertical swipe, dragging, arc, share and first step passed');
  await ready(link);await step('zoom');
  assert.equal(await label(),saved.searchParams.get('time'));
  await activate('#zoom-in');await step('select');
  await page.waitForTimeout(450);await screenshot('select');
  if (mobile) {
    await page.touchscreen.tap(155,420);
    await page.waitForFunction(()=>localStorage.getItem('entry-hint-seen')==='1',null,{timeout:5000});
    await page.close();
    const fresh=await ctx.newPage();
    await fresh.goto(link);
    await fresh.waitForSelector('.hud.ready #time-line',{timeout:85000});
    assert.equal(await fresh.locator('#control-goals').isVisible(),false);
    assert.equal(await fresh.evaluate(()=>sessionStorage.getItem('entry-hint-seen')),null);
    console.log('Finished hints stayed hidden in a new tab');
  }
  assert.deepEqual(errors,[]);
  console.log(name,'shared camera and progress restored',saved.href);
  await ctx.close();
 }
} finally { await instance.close(); }
