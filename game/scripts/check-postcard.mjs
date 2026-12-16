// Run against the normal city preview of a build with OPENING_BOARD.
import {mkdirSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {loadavg} from 'node:os';
import {launch,parseArgs} from './lib/browser.mjs';
import assert from 'node:assert/strict';

const args=parseArgs(process.argv.slice(2));
const root=new URL(args.url), out=resolve(args.out);
if(!['localhost','127.0.0.1'].includes(root.hostname)) throw Error('Use city preview on localhost');
const {instance}=await launch();
const errors=[], report=[];
const cases=String(args.cases??'phone,wide,skip,shared,reduced').split(',');
try {
  for(const name of cases) {
    const phone=name!=='wide',record=['phone','wide','slow'].includes(name);
    const folder=join(out,name);
    mkdirSync(folder,{recursive:true});
    const context=await instance.newContext({viewport:phone?{width:412,height:796}:{width:1152,height:720},
      reducedMotion:name==='reduced'?'reduce':'no-preference',isMobile:phone,hasTouch:phone});
    const page=await context.newPage();
    const packets=[],tiles=[];
    let manifests=0;
    page.on('pageerror',e=>{errors.push(String(e));console.log(e.stack);});
    page.on('console',m=>{ if(m.type()==='error'||/GL_INVALID|INVALID_VALUE/.test(m.text())) errors.push(m.text()); if (['error','warning'].includes(m.type())) console.log(m.text().slice(0,600)); });
    page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()]);});
    await page.route('**/*',async r=>{
      const u=new URL(r.request().url());
      if(u.origin!==root.origin){errors.push(u.href);return r.abort();}
      if(u.pathname.endsWith('/scene.json')) {
        manifests++;
        if(name==='slow') await new Promise(resolve=>setTimeout(resolve,3000));
      }
      if(/\/tile-.*\.json$/.test(u.pathname) && tiles.length<6) tiles.push(u.pathname.split('/').pop());
      if(/postcard-.*json$/.test(u.pathname)) packets.push(u.pathname);
      return r.continue();
    });
    const data={name,load:loadavg(),packets,frames:[]};
    report.push(data);
    let cdp;
    if(record){
      await page.addInitScript(()=>{
        function watch() {
          const el=document.getElementById('postcard-greeting');
          if(el && Number(getComputedStyle(el).opacity)>.08) {
            window.__earlyGreeting={at:performance.now(),label:el.parentNode.getAttribute('aria-label')};
          } else if(performance.now()<10000) requestAnimationFrame(watch);
        }
        requestAnimationFrame(watch);
        function sample() {
          const el=document.querySelector('#postcard-glint');
          if(el?.firstElementChild) {
            const light=el.firstElementChild;
            const x=light.getBoundingClientRect().x;
            const scale=getComputedStyle(el.parentNode).scale;
            const samples=window.__glint??=[];
            if(!samples.length || Math.abs(samples.at(-1).x-x)>80)
              samples.push({x,scale,at:performance.now()});
          }
          if(!window.__postcard?.phase && performance.now()<9000) requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
      });
      cdp=await context.newCDPSession(page);
      cdp.on('Page.screencastFrame',({data:bytes,metadata,sessionId})=>{
        cdp.send('Page.screencastFrameAck',{sessionId}).catch(()=>{});
        const file=String(data.frames.length).padStart(4,'0')+'.jpg';
        writeFileSync(join(folder,file),Buffer.from(bytes,'base64'));
        data.frames.push({file,t:metadata.timestamp});
      });
      await cdp.send('Page.startScreencast',{format:'jpeg',quality:78,everyNthFrame:3});
    }
    const query=new URLSearchParams({profile:phone?'low':'high',time:name==='wide'?'22:00':'13:00',speed:0});
    if(name==='shared')query.set('cam','25.28735,54.68582,900,0,55');
    await page.goto(root.href+'?'+query,{waitUntil:'domcontentloaded'});
    if(name==='during'){
      await page.waitForFunction(()=>window.__postcard?.phase==='lift',null,{timeout:30000});
      await page.touchscreen.tap(155,303);
    }
    if (name==='skip') await page.touchscreen.tap(130,320);
    await page.waitForFunction(()=>window.__viewer?.camera && !window.__postcard,null,{timeout:55000});
    await page.waitForTimeout(500);
    if(cdp)await cdp.send('Page.stopScreencast');
    data.glint=await page.evaluate(()=>window.__glint);
    data.tiles=tiles;
    data.manifests=manifests;
    data.state=await page.evaluate(()=>({
      early:window.__earlyGreeting,
      marks:performance.getEntriesByType('mark').filter(e=>/first|playable|opening/i.test(e.name)).map(e=>[e.name,e.startTime]),
      phases:performance.getEntriesByType('mark').filter(e=>e.name.startsWith('postcard-')).map(e=>[e.name,e.startTime]),
      ui:!document.body.classList.contains('postcard-active') && !document.getElementById('postcard-title'),
      radius:window.__viewer.camera.pose().distance,
      shared:window.__viewer.camera.pose().target,
      ready:Boolean(window.__viewer.camera)
    }));
    console.log(name,JSON.stringify(data.state),data.frames.length);
    await page.screenshot({path:join(folder,'home.jpg'),type:'jpeg',quality:88});
    assert.ok(data.state.ui);
    if(record) {
      assert.deepEqual(data.state.phases.map(p=>p[0]),['postcard-tower','postcard-lift','postcard-scan']);
      assert.equal(manifests,1);
      if(name==='slow') {
        assert.ok(data.glint?.length>=3,'highlight crossed the loading title');
        assert.ok(Number(data.glint[0].scale)>Number(data.glint.at(-1).scale),'title receded while loading');
      }
      assert.ok(data.state.early?.at<data.state.phases[0][1]);
      assert.ok(data.state.early.label.endsWith(phone?'LABA DIENA':'LABAS VAKARAS'));
    }
    else if(name==='during')assert.equal(data.state.phases.at(-1)[0],'postcard-lift');
    else assert.equal(data.state.phases.length,0);
    assert.ok(Math.abs(data.state.radius-900)<.1);
    assert.equal(packets.length,0);
    if(name==='phone' || name==='skip'){
      const count=packets.length;
      await page.reload({waitUntil:'domcontentloaded'});
      assert.equal(await page.evaluate(()=>!!window.__postcard),false);
      assert.equal(packets.length,count);
    }
    await context.close();
  }
} finally {
  writeFileSync(join(out,'runs.json'),JSON.stringify({errors,report},null,2));
  await instance.close();
}
assert.deepEqual(errors,[]);
