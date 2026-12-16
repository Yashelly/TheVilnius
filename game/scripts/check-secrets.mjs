import {launch} from './lib/browser.mjs';
import {profile} from '../src/vilnius-secrets.js';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const [base,out]=process.argv.slice(2);
fs.mkdirSync(out,{recursive:true});
const {instance}=await launch();
const evidence={views:[],errors:[],external:[]};
try{
  const ctx=await instance.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,deviceScaleFactor:1});
  await ctx.addInitScript(()=>{localStorage.setItem('entry-hint-seen','1');});
  await ctx.addInitScript(()=>{
    Object.defineProperty(navigator,'share',{value:undefined});
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.challengeText=text;}}});
  });
  const page=await ctx.newPage();
  page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')console.log('fetch failed',r.failure()?.errorText,r.url());});
  page.on('pageerror',err=>{console.log('error',err.message);evidence.errors.push(err.message);});
  page.on('console',m=>{if(['warning','error'].includes(m.type())&&/secret|discover|THREE|Error/.test(m.text()))console.log(m.text().slice(0,200));});
  page.on('response',resp=>{if(resp.status()>=400)evidence.errors.push([resp.status(),resp.url()]);});
  await page.route('**/*',r=>{const u=r.request().url();if(!u.startsWith('http')||u.startsWith(base))return r.continue();evidence.external.push(u);return r.abort();});
  const time=process.env.NIGHT?'21:30':'13:00';
  await page.goto(base+'?survey=0&profile=low&intro=0&shots=1&perf=1&speed=0&time='+time+'&cam=25.254285,54.70914,175,10,52');
  await page.waitForSelector('.secret-count',{timeout:85000});
  await page.evaluate(()=>window.__sceneReady);
  await page.addStyleTag({content:'body>pre,#perf,.perf-hud{display:none!important}'});
  const shot=key=>page.screenshot({path:out+'/'+key+'.jpg',type:'jpeg',quality:94});
  const visible=async tag=>page.locator(tag).isVisible();
  const tap=async tag=>page.locator(tag).first().tap({timeout:5000});
  await shot('counter');await tap('.secret-count');await shot('empty');
  assert.equal(await page.locator('.secrets-cell:disabled').count(),20);
  await tap('.secrets-exit');
  for(const [index,item] of profile.items.entries()){
    if (process.env.ONLY&&!process.env.ONLY.split(',').includes(item.id))continue;
    const [lon,lat,yaw=0,height=0]=item.site;
    const distance=item.id==='hoop'?305: +(process.env.DIST||157);
    const polar=item.id==='hoop'?1.26:+(process.env.POLAR||.85);
    await page.evaluate(async({lon,lat,yaw,height,distance,polar})=>{
      const c=window.__viewer.camera,[x,z]=c.projectLonLat(lon,lat);
      await c.flyTo({target:{x,z,y:c.elevation(x,z)+height+1.6},distance,polar,azimuth:yaw*Math.PI/180+.22},{instant:true});
      await c.settle();
    },{lon,lat,yaw,height,distance,polar});
    await page.waitForTimeout(540);
    const report=await page.evaluate(({lon,lat})=>{
      const {camera:rig,debug:d}=window.__viewer;
      const [x,z]=rig.projectLonLat(lon,lat);
      const root=d.scene.children.find(g=>g.userData.discovery && Math.abs(g.position.x-x)<.1 && Math.abs(g.position.z-z)<.1);
      const stats=d.streaming.manager.stats();
      const info={tiles:stats.failed,mb:Math.round(stats.bytes/1048576),peak:Math.round(stats.peakBytes/1048576),draws:d.renderer.info.render.calls};
      if (!root) return info;
      const T=d.THREE,box=new T.Box3().setFromObject(root),centre=box.getCenter(new T.Vector3()).project(d.camera);
      const px=(centre.x+1)*innerWidth/2,py=(1-centre.y)*innerHeight/2;
      const ray=new T.Raycaster();
      let meshes=0,bytes=0;
      root.traverse(o=>{if(o.isMesh){meshes++;for(const a of Object.values(o.geometry.attributes))bytes+=a.array.byteLength;}});
      const radii=[0,3,7,12,17,23,29,39,49,60,74,90];
      for(const r of radii) for(let j=0;j<(r?16:1);j++){
        const sx=px+r*Math.sin(j*Math.PI/8),sy=py+r*Math.cos(j*Math.PI/8);
        ray.setFromCamera(new T.Vector2(sx/innerWidth*2-1,1-sy/innerHeight*2),d.camera);
        const h=ray.intersectObject(root,true).find(h=>{for(let node=h.object;node;node=node.parent)if(!node.visible)return false;return true;});
        if(h) return {...info,meshes,bytes,px,py,sx,sy,r};
      }
      return {...info,meshes,bytes,px,py};
    },{lon,lat});
    await shot(item.id);
    if(report.sx && !process.env.LOOK){
      await page.touchscreen.tap(report.sx,report.sy);await page.waitForTimeout(240);
      report.notice=await page.locator('.secret-reveal').innerText();
      if(index===0||index===19||!report.notice.includes(item.title.toUpperCase()))await shot(item.id+'-response');
      if(index===19 && report.notice){
        await page.touchscreen.tap(report.sx,report.sy);
        await page.waitForTimeout(180);
        report.repeat=await page.locator('.secret-reveal').innerText();
      }
    }
    const row={id:item.id,...report};evidence.views.push(row);
    console.log(item.id,report.meshes,Math.round(report.px),Math.round(report.py),report.r,report.notice?.split('\n')[1]||'-',report.mb);
    fs.writeFileSync(out+'/run.json',JSON.stringify(evidence,null,2));
  }
  if (!process.env.LOOK) {
    await page.waitForTimeout(3970);await shot('award');
    await page.locator('.secret-count').waitFor({state:'visible',timeout:8500});
    await tap('.secret-count');await shot('book');await tap('.secrets-cell:enabled');await shot('page');
    await tap('.secrets-share');await page.locator('.secrets-card canvas').waitFor({timeout:8000});await shot('challenge');
    await tap('.secrets-card .secrets-share');
    const challengeText=await page.evaluate(()=>window.challengeText);
    assert.ok(challengeText.endsWith('https://thevilnius.com/'));
    assert.doesNotMatch(challengeText,/cam=|time=|view\/|\?scene|names=|profile=/);
    await tap('.secrets-back');await tap('.secrets-exit');
    if (!process.env.ONLY) {
      const wrong=evidence.views.filter(v=>!v.notice?.includes(profile.items.find(i=>i.id===v.id).title.toUpperCase()));
      assert.deepEqual(wrong.map(v=>v.id),[]);
      assert.ok(evidence.views.every(v=>v.tiles===0));
      assert.match(evidence.views.at(-1).repeat,/15 years/);
      assert.equal(await page.locator('.secret-count').innerText(),'20 / 20');
      assert.deepEqual(evidence.errors,[]); assert.deepEqual(evidence.external,[]);
      await page.reload();await page.waitForSelector('.secret-count',{timeout:85000});
      assert.equal(await page.locator('.secret-count').innerText(),'20 / 20');
    }
    console.log('score',await page.locator('.secret-count').innerText());
  }
  console.log('errors',evidence.errors,'external',evidence.external);
}finally{await instance.close();}
