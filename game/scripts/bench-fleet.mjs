// Start the normal Vite dev server before running. Measures visible fleet geometry alone.
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {cpus} from 'node:os';
import {launch,parseArgs,gpuInfo} from './lib/browser.mjs';
import assert from 'node:assert/strict';
const args=parseArgs(process.argv.slice(2),{url:'http://127.0.0.1:8993',output:'output/playwright/vehicle-fleet'});
const profile=JSON.parse(await readFile(new URL('../../configs/vilnius-vehicle-fleet.json',import.meta.url)));
const {instance,launch:browser}=await launch();
try {
  const page=await instance.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:1});
  await page.route('**/fleet-benchmark',route=>route.fulfill({contentType:'text/html',body:'<body style="margin:0"></body>'}));
  await page.goto(args.url+'/fleet-benchmark');
  const results=await page.evaluate(async profile=>{
    const T=await import('/node_modules/three/build/three.module.js');
    const {vehicleTemplate,variation,fleetInstances}=await import('/src/vehicle-fleet.js');
    const r=new T.WebGLRenderer({antialias:true});document.body.append(r.domElement);r.setSize(1920,1080);
    const results=[];
    for(const n of [100,500,2000]){
      const scene=new T.Scene(),camera=new T.OrthographicCamera(-150,150,84.375,-84.375,.1,600);
      camera.position.set(0,200,125);camera.lookAt(0,0,0);
      scene.add(new T.HemisphereLight(0xffffff,0x8999aa,2));
      const spec=profile.models.find(m=>m.id==='estate'),template=vehicleTemplate(spec);
      const placements=Array.from({length:n},(_,i)=>({transform:new T.Matrix4().makeTranslation((i%40-19.5)*6,0,(Math.floor(i/40)-(Math.ceil(n/40)-1)/2)*3),paint:variation(profile.palette,i).paint}));
      const batch=fleetInstances(template,placements);scene.add(batch);
      const samples=[];let last;
      for(let j=0;j<90;j++){
        const now=await new Promise(requestAnimationFrame);if(j>20)samples.push(now-last);last=now;
        r.render(scene,camera);
      }
      samples.sort((a,b)=>a-b);
      results.push({vehicles:n,p95Ms:samples[Math.ceil(samples.length*.95)-1],drawCalls:r.info.render.calls,triangles:r.info.render.triangles});
      batch.children.forEach(b=>b.dispose());template.dispose();
    }
    r.dispose();return results;
  },profile);
  assert.equal(results[0].drawCalls,results[2].drawCalls);
  const report={cpu:cpus()[0]?.model,gpu:await gpuInfo(page),browser,viewport:'1920x1080 DPR 1',results};
  await mkdir(args.output,{recursive:true});await writeFile(args.output+'/benchmark.json',JSON.stringify(report,null,2)+'\n');
  console.log(results);
}finally{await instance.close();}
