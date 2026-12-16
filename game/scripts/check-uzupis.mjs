import fs from 'node:fs';
import {launch} from './lib/browser.mjs';
import {bodyOverlap} from '../src/traffic-collisions.js';

// Only drawn cars, with an inner viewport margin to exclude exits at the screen edge.
function audit(rows) {
  let last=[], lost=0, overlaps=0, lane=0, flow=0;
  for (const [,frame] of rows) {
    const ids=new Set(frame.map(c=>c[0])), bodies=[];
    for (const c of last) if (c.inside && !ids.has(c.id)) lost++;
    for (const [id,x,z,y,dx,dz,,length,width,u,v,mode] of frame) {
      const body={id,x,z,y,dx,dz,length:length??4.5,width:width??1.8,inside:Math.max(Math.abs(u),Math.abs(v))<.7};
      if (mode==='lane') lane++;
      else flow++;
      for (const other of bodies) {
        if ((body.inside||other.inside) && Math.abs(y-other.y)<1.7 && bodyOverlap(body,other,-.08)>0) overlaps++;
      }
      bodies.push(body);
    }
    last=bodies;
  }
  return {samples:rows.length,lane,flow,lost,overlaps};
}
const [base,out]=process.argv.slice(2);
if (!base || !out) throw Error('Expected the local game URL and a new output directory');
fs.mkdirSync(out,{recursive:true});
const {instance}=await launch();
const places=[
 ['old',25.2926244,54.6804686,144,.89,-.68,1],
 ['bern',25.2935636,54.6817508,147,.88,1.08,0],
 ['small',25.2940430,54.6824137,136,.86,.62,0],
 ['incubator',25.2954734,54.6819584,125,.78,3.8,0],
 ['paupys',25.2956928,54.6792567,137,.74,2.1,0],
 ['east',25.2978779,54.6793247,145,.88,1.1,1],
 ['paths',25.29753,54.67836,165,.67,.2,0],
 ['down',25.304016,54.6800498,145,.73,.6,0],
 ['south',25.292490,54.678748,343,.48,.21,1],
 ['main',25.295575,54.680689,320,.47,.03,1],
 ['road',25.297573,54.67547,420,.54,.35,1],
 ['cat',25.29988988,54.68127551,192,.94,.33,0],
 ['access',25.30205,54.67794,142,.52,.1,0],
 ['angel',25.2955036,54.68063915,184,.87,-.35,0],
];
try{
 const page=await instance.newPage({viewport:{width:520,height:738},deviceScaleFactor:1,hasTouch:true,isMobile:true});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.log('error',e.message)});
 page.on('console',m=>{if(/failed|error|estimated traffic/i.test(m.text()))console.log(m.text().slice(0,170));});
 await page.addInitScript(()=>localStorage.setItem('entry-hint-seen','1'));
 await page.route('**/*',r=>r.request().url().startsWith('http')&&!r.request().url().startsWith(base)?r.abort():r.continue());
 await page.goto(base+'?profile='+(process.env.PROFILE||'low')+'&time='+(process.env.TIME||'08:15')+'&speed=1&survey=0&perf=1&intro=0&cam=25.29262,54.68047,160,40,52'+(process.env.QUERY||''));
 await page.waitForFunction(()=>window.__viewer?.camera&&window.__sceneReady,null,{timeout:85000});
 await page.evaluate(()=>window.__sceneReady);
 if (process.env.NO_BUILDINGS) await page.evaluate(()=>{
   const toggle=document.querySelector('#show-buildings');
   if (toggle.checked) toggle.click();
   if (toggle.checked) throw Error('Could not hide buildings');
 });
 await page.addStyleTag({content:'body>pre,.hud,.map-tools,.map-bottom{visibility:hidden!important}'});
 for(const [name,lon,lat,distance,polar,azimuth,check] of places){
   if(process.env.ONLY&&!process.env.ONLY.split(',').includes(name))continue;
   await page.evaluate(async({lon,lat,distance,polar,azimuth})=>{
    const c=window.__viewer.camera,[x,z]=c.projectLonLat(lon,lat);
    await c.flyTo({target:{x,z,y:c.elevation(x,z)+1},distance,polar,azimuth},{instant:true});
    await c.settle();
    window.__viewer.debug.traffic.recordDrawn(true);
   },{lon,lat,distance,polar,azimuth});
   await page.waitForTimeout(900);
   const get=()=>page.evaluate(()=>{
     const {camera:rig,debug:d}=window.__viewer,m=d.streaming.manager;
     const t=d.traffic;
     return {mode:document.getElementById('traffic-state')?.dataset.network,transit:t.busFootprints().length,
       bubble:!!t.simulation?.bubbleLanePaths,sec:t.seconds(),pos:rig.pose(),drawn:t.drawn().length,stats:m.stats().failed};
   });
   const info=await get();console.log(name,info.mode,info.bubble,info.sec,info.drawn,info.stats);
   await page.screenshot({path:out+'/'+name+'.jpg',quality:94});
   if(check && !process.env.LOOK){
     const rows=await page.evaluate(async ms=>{
       const {debug:d}=window.__viewer,t=d.traffic, v=new d.THREE.Vector3(),rows=[];
       const end=performance.now()+ms;let last=-1;
       while(performance.now()<end){
         await new Promise(requestAnimationFrame);
         const sec=t.seconds();
         if(sec-last<.12)continue;last=sec;
         const drawn=new Map(t.drawn().map(c=>[c[0],c[4]])), cars=[];
         for(const c of t.snapshot()){
           if(!drawn.has(c.id))continue;
           v.set(c.x,c.y+.43,c.z).project(d.camera);
           if(Math.abs(v.x)>1.01 || Math.abs(v.y)>1.01)continue;
           cars.push([c.id,c.x,c.z,c.y,c.dx,c.dz,c.speed,c.length,c.width,v.x,v.y,drawn.get(c.id),c.deck]);
         }
         rows.push([sec,cars]);
       }
       return rows;
     },Number(process.env.MS||6500));
     const result=audit(rows);
     fs.writeFileSync(out+'/'+name+'.json',JSON.stringify({info,rows,errors,result}));
     console.log(name,result);
     if (!result.lane || result.flow || result.lost || result.overlaps || info.stats) process.exitCode=1;
     console.log(name,rows.length,rows[0]?.[1].length,rows.at(-1)?.[0]);
   }
 }
 fs.writeFileSync(out+'/errors.json',JSON.stringify(errors));
 if (errors.length) process.exitCode=1;
}finally{await instance.close()}
