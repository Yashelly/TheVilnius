import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir, mkdtemp, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {installReplayClock,launch, parseArgs, withParams} from './lib/browser.mjs';

const options = parseArgs(process.argv.slice(2), {
  url: 'http://127.0.0.1:8996', output: 'output/playwright/vehicle-overlap',
  seconds: 32, sampleMs: 120, pilotTime: '08:00', atlasTime: '07:25',
});
const bridge = [25.2798834, 54.690826];
const mindaugasTrip = options.trip||'A33-09-1-261007-ab3-0740';
const result = {entries: {}, errors: [], modules: []};
const temporary = [];
await mkdir(options.output, {recursive: true});
const {instance} = await launch();
const page = await instance.newPage({viewport: {width: 1440, height: 900}, deviceScaleFactor: 1});
await installReplayClock(page);
page.on('pageerror', err => result.errors.push(err.message));
page.on('response', r => {
  const path = new URL(r.url()).pathname;
  if (/assets\/(?:index|traffic-worker)-[^/]+\.js$/.test(path) && !result.modules.includes(path)) result.modules.push(path);
});

function sampleGeometry({includeStaged = false}) {
  const debug = window.__viewer.debug;
  const {scene, camera, THREE: T, traffic} = debug;
  const bodyMeshes = new Set(['paint', '#304854', 'cabin']);
  const bound = (geometry, matrix) => {
    geometry.computeBoundingBox();
    const box = geometry.boundingBox;
    const points = [];
    for (const x of [box.min.x, box.max.x])
      for (const y of [box.min.y, box.max.y])
        for (const z of [box.min.z, box.max.z]) points.push(new T.Vector3(x, y, z).applyMatrix4(matrix).toArray());
    return points;
  };
  const vehicles = [], buses = [];
  const screen = (x,y,z) => {
    const v = new T.Vector3(x,y,z).project(camera);
    return Math.abs(v.x) <= 1 && Math.abs(v.y) <= 1 && Math.abs(v.z) <= 1;
  };
  const sampled = traffic.simulation?.sampledSeconds;
  const time = traffic.seconds();
  const bodies = traffic.snapshot();
  const known = new Map(bodies.map(car => [car.id, car]));
  const matrix = new T.Matrix4(), world = new T.Matrix4(), position = new T.Vector3();
  scene.updateMatrixWorld(true);
  scene.traverseVisible(object => {
    let staged;
    if (includeStaged && object.isGroup && object.parent === scene && object.name === '') {
      staged=object.userData.inspectMoving?.({instanceId:-1})?.read?.()?.id;
    }
    const stagedBus=staged?.startsWith('display-');
    if (stagedBus || !includeStaged && object.name.startsWith('Scheduled ')) {
      const bySection = new Map();
      object.traverseVisible(mesh => {
        if (!mesh.isMesh || !bodyMeshes.has(mesh.name)) return;
        if (!bySection.has(mesh.parent)) bySection.set(mesh.parent, new T.Box3());
        mesh.geometry.computeBoundingBox();
        bySection.get(mesh.parent).union(mesh.geometry.boundingBox);
      });
      const sections = [];
      for (const [section, box] of bySection) sections.push(bound({
        boundingBox: box, computeBoundingBox() {},
      }, section.matrixWorld));
      const [x, y, z] = object.getWorldPosition(position).toArray();
      if (sections.length) buses.push({id:stagedBus?staged:object.name.slice(10), x, y, z, xy:debug.streaming.model.unproject(x,z), sections, centerOnScreen:screen(x,y+1,z)});
      return;
    }
    const far = object.name.startsWith('Far road traffic ');
    const parent = far ? object : object.parent;
    if (!object.isInstancedMesh || (!far && (object.name !== 'paint' || !parent?.name.startsWith('Road traffic ')))) return;
    for (let i = 0; i < object.count; i++) {
      const hit = parent.userData.inspectMoving?.({instanceId:i})?.read?.();
      const id = hit?.id?.slice('traffic-'.length);
      if (!id) continue;
      object.getMatrixAt(i, matrix);
      world.multiplyMatrices(object.matrixWorld, matrix);
      const [x, y, z] = position.setFromMatrixPosition(world).toArray();
      const sections = [bound(object.geometry, world)];
      const car = known.get(id);
      const lane=traffic.simulation?.net.lanes.get(car?.lane);
      const heading = new T.Vector3(1,0,0).transformDirection(world);
      vehicles.push({id, x, y, z, sections, speed:car?.speed, lane:car?.lane, deck:car?.deck??lane?.deck, braking:car?.braking,
        predicted:car && {x:car.x,z:car.z,xy:car.xy,dx:car.dx,dz:car.dz,length:car.length,m:car.m},
        laneContext:lane&&{from:lane.from,to:lane.to,way:lane.way,next:lane.next.map(move=>[move.lane.id,move.turn])},
        dx:heading.x, dz:heading.z, laneSpeedKph:lane?.speedKph, centerOnScreen:screen(x,y+.7,z)});
    }
  });
  const mode=document.getElementById('traffic-state')?.dataset.network;
  return {time, sampled, mode, buses, vehicles, busFootprints:traffic.busFootprints?.()??[]};
}

function footprint(points) {
  const p = points.map(([x, ,z]) => [x,z]).sort((a,b) => a[0]-b[0] || a[1]-b[1]);
  const cross = (a,b,c) => (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
  const half = seq => {
    const out = [];
    for (const v of seq) {
      while (out.length >= 2 && cross(out.at(-2),out.at(-1),v) <= 1e-8) out.pop();
      out.push(v);
    }
    return out.slice(0,-1);
  };
  return [...half(p), ...half([...p].reverse())];
}

function penetration(a,b) {
  const ay = a.map(p => p[1]), by = b.map(p => p[1]);
  let depth = Math.min(Math.max(...ay)-Math.min(...by),Math.max(...by)-Math.min(...ay));
  if (depth <= .15) return 0;
  const aa = footprint(a), bb = footprint(b);
  for (const poly of [aa,bb]) for (let i=0; i<poly.length; i++) {
    const p = poly[i], q = poly[(i+1)%poly.length], dx=q[0]-p[0], dz=q[1]-p[1], length=Math.hypot(dx,dz);
    const project = ([x,z]) => (x*dz-z*dx)/length;
    const x=aa.map(project), y=bb.map(project);
    depth = Math.min(depth,Math.max(...x)-Math.min(...y),Math.max(...y)-Math.min(...x));
    if (depth <= .15) return 0;
  }
  return depth;
}

function projectedBusEnvelope(body, fallbackY) {
  const feet=body.y??fallbackY;
  return [-1,1].flatMap(a=>[-1,1].flatMap(b=>[feet+.35,feet+3.1].map(y=>{
    const f=a*body.length/2, s=b*body.width/2;
    return [body.x + f*body.dx - s*body.dz,y,body.z + f*body.dz + s*body.dx];
  })));
}

function quantify(samples) {
  const crossings=new Map();
  const checkpoints=new Map([['A1G-15-1-260901-ab-0750',[1,54.6910,25.2799,.0008]],
    ['T2-02-1-261112-ba-0750',[0,25.2805,54.69082,.0006]]]);
  const contacts = new Map(), previous = new Map(), travelSpeeds = [], busTravelSpeeds = [], busSpeeds = new Map(), cohorts = new Map(), fallbackPaths=new Map();
  let evaluatedPairs=0, matchedBusPoses=0, privatePoses=0, zeroBusSteps=0, movingBusSteps=0;
  let onScreenPairs=0, onScreenMovingPrivatePairs=0;
  const onScreenPairsByBus=new Map();
  let overlapPairs=0, stationaryBusOverlaps=0, movingBusOverlaps=0;
  const backwards = [], entries=[];
  const liveMindaugasEntries=new Map(),mindaugasEntryContacts=new Map();
  let mindaugasConcurrentPairs=0;
  const observedBusIds=new Set(),articulatedBusIds=new Set(),onScreenBusIds=new Set(),articulationSnapshots=new Map();
  for (const sample of samples) {
    for (const bus of sample.buses) {
      observedBusIds.add(bus.id);
      if(bus.centerOnScreen)onScreenBusIds.add(bus.id);
      if(bus.sections.length>1){
        articulatedBusIds.add(bus.id);
        const angle=section=>Math.atan2(section[4][2]-section[0][2],section[4][0]-section[0][0]);
        const angleDelta=(a,b)=>Math.abs(Math.atan2(Math.sin(a-b),Math.cos(a-b)))*180/Math.PI;
        const bendDegrees=angleDelta(angle(bus.sections[1]),angle(bus.sections[0]));
        const oldBend=articulationSnapshots.get(bus.id);
        if(bus.centerOnScreen && (!oldBend || oldBend.bendDegrees<bendDegrees)){
          const footprints=sample.busFootprints.filter(body=>body.id===bus.id);
          const yawDifferenceDegrees=bus.sections.map((section,i)=>footprints[i]?
            angleDelta(angle(section),Math.atan2(footprints[i].dz,footprints[i].dx)):null);
          articulationSnapshots.set(bus.id,{id:bus.id,time:sample.time,bendDegrees,yawDifferenceDegrees,
            sections:bus.sections});
        }
      }
      const old = previous.get(bus.id), dt=sample.time-(old?.time ?? sample.time);
      const checkpoint=checkpoints.get(bus.id);
      if(checkpoint && old?.xy && !crossings.has(bus.id) && dt>0 && dt<=1){
        const [axis,line,other,tolerance]=checkpoint;
        if(old.xy[axis]<line && bus.xy[axis]>=line && Math.abs(bus.xy[1-axis]-other)<tolerance){
          crossings.set(bus.id,{time:sample.time,onScreen:bus.centerOnScreen && old.centerOnScreen});
        }
      }
      if (dt >= .075 && dt <= 1) {
        const speed=Math.hypot(bus.x-old.x,bus.z-old.z)/dt;
        busSpeeds.set(bus.id,speed);
        zeroBusSteps+=Number(speed < .3);
        movingBusSteps+=Number(speed > 1);
        if(speed > 1 && speed < 40) busTravelSpeeds.push(speed*3.6);
      }
      previous.set(bus.id,{...bus,time:sample.time});
      matchedBusPoses++;
    }
    for (const car of sample.vehicles) {
      const old=previous.get(car.id), dt=sample.time-(old?.time ?? sample.time);
      if (old?.laneContext && car.laneContext && old.lane!==car.lane &&
        old.laneContext.to===car.laneContext.from && old.centerOnScreen && car.centerOnScreen) {
        const movement=old.laneContext.next.find(([id])=>id===car.lane);
        if(movement){
          const event={id:car.id,time:sample.time,node:car.laneContext.from,turn:movement[1],from:old.lane,to:car.lane};
          entries.push(event);
          if([31295275,31294794].includes(event.node))liveMindaugasEntries.set(car.id,event);
        }
      }
      if (dt >= .075 && dt <= 1) {
        const speed=Math.hypot(car.x-old.x,car.z-old.z)/dt;
        if (speed > .3 && speed < 40) travelSpeeds.push(speed*3.6);
        const forward = (car.x-old.x)*old.dx + (car.z-old.z)*old.dz;
        if (forward < -.5 && car.centerOnScreen && old.centerOnScreen && car.dx*old.dx + car.dz*old.dz > .96) {
          const nearest = sample.buses.reduce((best,bus)=>Math.min(best,Math.hypot(bus.x-car.x,bus.z-car.z)),Infinity);
          backwards.push({id:car.id,time:sample.time,meters:-forward,fromLane:old.lane,toLane:car.lane,fromDeck:old.deck,toDeck:car.deck,
            workerAge:sample.time-(sample.sampled??sample.time),nearestBusM:Number.isFinite(nearest)?nearest:null,
            from:[old.x,old.y,old.z],to:[car.x,car.y,car.z],
            previousSnapshot:old.predicted,currentSnapshot:car.predicted});
        }
        if (!car.braking && car.speed >= 2 && car.laneSpeedKph == null) {
          const key=car.id.slice(0,car.id.lastIndexOf(':'));
          if (!fallbackPaths.has(key)) fallbackPaths.set(key,new Map());
          const path=fallbackPaths.get(key);
          path.set(car.id,Math.max(path.get(car.id)??0,car.speed*3.6));
        }
        if (!car.braking && car.speed >= 2 && old.lane === car.lane && car.laneSpeedKph) {
          if (!cohorts.has(car.laneSpeedKph)) cohorts.set(car.laneSpeedKph,new Map());
          const cohort = cohorts.get(car.laneSpeedKph), prior = cohort.get(car.id);
          const reported = car.speed*3.6;
          if (!prior || reported > prior) cohort.set(car.id,reported);
        }
      }
      previous.set(car.id,{...car,time:sample.time});
      privatePoses++;
      for (const bus of sample.buses) {
        const nearRadius=bus.id.startsWith('display-')?45:22;
        if (Math.hypot(bus.x-car.x,bus.z-car.z)>nearRadius || Math.abs(bus.y-car.y)>5) continue;
        evaluatedPairs++;
        if (bus.centerOnScreen && car.centerOnScreen) {
          onScreenPairs++;
          onScreenPairsByBus.set(bus.id,(onScreenPairsByBus.get(bus.id)??0)+1);
          onScreenMovingPrivatePairs+=Number(car.speed > .5);
        }
        let depth=0;
        for (const a of bus.sections) for (const b of car.sections) depth=Math.max(depth,penetration(a,b));
        if (!depth) continue;
        overlapPairs++;
        stationaryBusOverlaps += Number(busSpeeds.get(bus.id) < .3);
        movingBusOverlaps += Number(busSpeeds.get(bus.id) > 1);
        const key=bus.id+' / '+car.id, old=contacts.get(key);
        if (!old || old.depthM < depth) {
          const modelFootprints=sample.busFootprints.filter(body=>body.id===bus.id);
          const proxyDepth=Math.max(0,...modelFootprints.flatMap(body=>car.sections.map(c=>
            penetration(projectedBusEnvelope(body,bus.y),c))));
          contacts.set(key,{
          bus:bus.id, car:car.id, lane:car.lane, depthM:depth, centersOnScreen:bus.centerOnScreen && car.centerOnScreen, busSpeedMps:busSpeeds.get(bus.id),
          carSpeedMps:car.speed, sampleTime:sample.time, workerAge:sample.time-(sample.sampled??sample.time),
          busPosition:[bus.x,bus.y,bus.z], carPosition:[car.x,car.y,car.z], busSections:bus.sections, carSections:car.sections,
          modelFootprints, modelFootprintsOverlapM:proxyDepth, carSnapshot:car.predicted,
          });
        }
      }
    }
    const privateById=new Map(sample.vehicles.map(car=>[car.id,car]));
    const newcomers=[];
    for(const [id,event] of liveMindaugasEntries){
      const car=privateById.get(id);
      if(!car || event.to!==car.lane || car.predicted?.m>14 || sample.time-event.time>6){
        liveMindaugasEntries.delete(id);continue;
      }
      newcomers.push({car,event});
    }
    for(let i=0;i<newcomers.length;i++)for(let j=i+1;j<newcomers.length;j++){
      const a=newcomers[i],b=newcomers[j];
      if(a.event.node!==b.event.node || a.event.from===b.event.from)continue;
      mindaugasConcurrentPairs++;
      const depth=Math.max(...a.car.sections.flatMap(first=>b.car.sections.map(second=>penetration(first,second))));
      if(!(depth>.15))continue;
      const key=[a.car.id,b.car.id].sort().join('/');
      if(!mindaugasEntryContacts.has(key) || mindaugasEntryContacts.get(key).depthM<depth)
        mindaugasEntryContacts.set(key,{time:sample.time,depthM:depth,first:a.event,second:b.event});
    }
  }
  const visibleDisappearances = new Set();
  for (let i=0; i<samples.length-1; i++) {
    const sample=samples[i], later=samples[i+1];
    if (later.time-sample.time > .6) continue;
    const present = new Set(later.vehicles.map(car=>car.id));
    for (const car of sample.vehicles) {
      if (car.centerOnScreen && !present.has(car.id) && sample.buses.some(bus=>
        bus.centerOnScreen && Math.hypot(bus.x-car.x,bus.z-car.z)<12 && Math.abs(bus.y-car.y)<3)) {
        visibleDisappearances.add(car.id);
      }
    }
  }
  const distribution = values => {
    const sorted=values.sort((a,b)=>a-b);
    const percentile = p => sorted.length ? Number(sorted[Math.floor((sorted.length-1)*p)].toFixed(2)) : null;
    return {n:sorted.length,p10:percentile(.1),median:percentile(.5),p90:percentile(.9)};
  };
  return {frameCount:samples.length, time:[samples[0].time,samples.at(-1).time],
    modes:[...new Set(samples.map(frame=>frame.mode))],
    maxWorkerAge:Math.max(...samples.map(frame=>frame.time-(frame.sampled??frame.time))),
    renderedCrossings:Object.fromEntries(crossings),evaluatedPairs,onScreenPairs,onScreenPairsByBus:Object.fromEntries(onScreenPairsByBus),onScreenMovingPrivatePairs,matchedBusPoses,observedBusIds:[...observedBusIds],
    onScreenBusIds:[...onScreenBusIds],articulatedBusIds:[...articulatedBusIds],
    onScreenArticulation:[...articulationSnapshots.values()],visibleMovementEntries:entries,
    mindaugasConcurrentPairs,mindaugasEntryContacts:[...mindaugasEntryContacts.values()],
    privatePoses, zeroBusSteps,movingBusSteps, overlapPairs,stationaryBusOverlaps,movingBusOverlaps,
    nearBusVisibleDisappearances:[...visibleDisappearances], backwardsSamples:backwards.length,
    biggestBackwardsSamples:backwards.sort((a,b)=>b.meters-a.meters).slice(0,6), privateMovingKmh:distribution(travelSpeeds),busMovingKmh:distribution(busTravelSpeeds),
    privateNonBrakingMaximumByLimit:[...cohorts].sort((a,b)=>a[0]-b[0]).map(([limitKph, cars]) => {
      const maxima=[...cars.values()].sort((a,b)=>a-b);
      return {limitKph,vehicles:maxima.length,distinctWholeKmh:new Set(maxima.map(Math.round)).size,
        p10:Math.round(maxima[Math.floor((maxima.length-1)*.1)]),p90:Math.round(maxima[Math.floor((maxima.length-1)*.9)])};
    }),
    estimatedPathSpeedVariation:[...fallbackPaths].filter(([,cars])=>cars.size>=3).map(([path,cars])=>({
      path,vehicles:cars.size,distinctWholeKmh:new Set([...cars.values()].map(Math.round)).size,
      rangeKmh:[Math.min(...cars.values()),Math.max(...cars.values())].map(Math.round),
    })).sort((a,b)=>b.vehicles-a.vehicles).slice(0,8),
    contacts:[...contacts.values()].sort((a,b)=>b.depthM-a.depthM)};
}

async function settle() {
  await page.waitForFunction(()=>window.__sceneReady!==undefined);
  await page.evaluate(()=>window.__sceneReady);
  await page.waitForFunction(()=>window.__viewer?.debug?.traffic?.simulation &&
    Number(document.getElementById('traffic-state')?.dataset.count)>0,null,{timeout:60000});
}
async function capture(key) {
  await settle();
  if (key === 'pilot' && !options.normalCamera) await page.evaluate(([lon,lat]) => {
    const {camera,controls,streaming,render}=window.__viewer.debug, model=streaming.model;
    const [x,z]=model.project([lon,lat]), y=model.elevation(x,z);
    controls.target.set(x,y,z);camera.position.set(x-62,y+43,z+65);
    controls.update();render();
  },bridge);
  if(options.landing){
    const landings=key==='pilot'?{south:bridge}:{north:[25.2884235,54.6895723],south:[25.2880433,54.6882582]};
    const landing=landings[options.landing];
    assert.ok(landing,'Expected a mapped bridge landing');
    // Pan the normal gameplay camera to the intersection; keep its zoom and pitch.
    await page.evaluate(xy=>{
      const {camera,controls,streaming,render}=window.__viewer.debug;
      const [x,z]=streaming.model.project(xy),y=streaming.model.elevation(x,z);
      camera.position.x+=x-controls.target.x;
      camera.position.y+=y-controls.target.y;
      camera.position.z+=z-controls.target.z;
      controls.target.set(x,y,z);controls.update();render();
    },landing);
  }
  const requested=key==='atlas'?options.atlasTime:options.pilotTime;
  const [hours,minutes]=requested.split(':').map(Number), expected=hours*3600+minutes*60;
  const clockSeconds=()=>page.evaluate(()=>window.__viewer.debug.traffic.seconds());
  assert.equal(await clockSeconds(),expected,'The requested scenario clock starts at the exact local minute.');
  const replayStart=Date.parse('2026-12-04T'+requested+':00+02:00');
  const stepped=Boolean(options.stepped && !options.pausedSample);
  if (!options.pausedSample) {
    await page.evaluate(([start,freeze])=>window.setReplayWallTime(new Date(start).toISOString(),freeze),[replayStart,stepped]);
    await page.locator('#clock-speed').selectOption('1');
    assert.ok(Math.abs((await clockSeconds())-expected)<1.5,'1× continues from the fixture minute.');
  }
  const duration = Number(options.seconds)*1000, interval=Number(options.sampleMs);
  const clipDir=options.clip ? await mkdtemp(join(tmpdir(),'vehicle-overlap-')) : null;
  if (clipDir) temporary.push(clipDir);
  const start=Date.now(), samples=[];
  let deepest=0, screenshotAt=0, overviewCaptured=false, witnessCaptured=false, clipFrames=0;
  const warmup=Number(options.warmupSeconds??0);
  assert.ok(!warmup || stepped,'Continuous warm-up needs stepped wall time.');
  async function advanceTo(seconds){
    await page.evaluate(time=>window.setReplayWallTime(new Date(time).toISOString(),true),replayStart+seconds*1000);
    await page.waitForFunction(time=>Math.abs(window.__viewer.debug.traffic.simulation.sampledSeconds-time)<.001,
      expected+seconds,{timeout:90000});
  }
  for(let second=5;second<warmup;second+=5)await advanceTo(second);
  const elapsed=()=>stepped?samples.length*interval:Date.now()-start;
  while (elapsed() < duration) {
    const sampleMs=elapsed();
    if(stepped){
      // Wait for the production worker and the next rendered frame before reading meshes.
      await advanceTo(warmup+sampleMs/1000);
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    }
    const sample=await page.evaluate(sampleGeometry,{includeStaged:key==='parked'});
    samples.push(sample);
    if(key==='mindaugas' && !witnessCaptured && sample.buses.some(bus=>bus.id===mindaugasTrip && bus.centerOnScreen)){
      await page.screenshot({path:join(options.output,'mindaugas-service.png')});
      witnessCaptured=true;
    }
    const frame=quantify([sample]), depth=frame.contacts[0]?.depthM??0;
    if (!overviewCaptured && frame.evaluatedPairs && sample.time > samples[0].time+3) {
      await page.screenshot({path:join(options.output,key+'-traffic.png')});
      overviewCaptured=true;
    }
    if (depth > deepest+.25) {
      deepest=depth;
      await page.screenshot({path:join(options.output,key+'-contact.png')});
      screenshotAt=sample.time;
    }
    if (clipDir && sampleMs >= clipFrames*(stepped?Math.max(250,interval):250)) {
      await page.screenshot({path:join(clipDir,String(clipFrames++).padStart(3,'0')+'.jpg'),quality:80,timeout:90000});
    }
    if(!stepped)await page.waitForTimeout(interval);
  }
  if (options.pausedSample) assert.ok(samples.every(sample=>sample.time===expected),'All paused samples use the exact requested instant.');
  if (clipDir) execFileSync('ffmpeg',['-hide_banner','-loglevel','error','-y','-framerate',String(stepped?1000/Math.max(250,interval):4),'-i',
    join(clipDir,'%03d.jpg'),'-pix_fmt','yuv420p','-movflags','+faststart',join(options.output,key+'-motion.mp4')]);
  result.entries[key] = {...quantify(samples),url:page.url(),clipFrames,
    selectedTrip:await page.locator('#transit-trip').inputValue(),screenshotAt};
  if (options.pausedSample && result.entries[key].contacts.length) {
    const roads=result.entries[key].contacts.map(contact=>contact.carPosition);
    result.entries[key].contactRoadGeometry=await page.evaluate(ids=>{
      const {streaming}=window.__viewer.debug;
      const features=streaming.manager.loaded().flatMap(tile=>tile.result.trafficRoads??[]);
      return features.map(feature=>({
        id:feature.id,properties:feature.properties,geometry:{type:feature.geometry.type,
          coordinates:feature.geometry.type==='Point'?streaming.model.project(feature.geometry.coordinates):
            feature.geometry.coordinates.map(point=>streaming.model.project(point))},
      })).filter(feature=>{
        const coords=feature.geometry.type==='Point'?[feature.geometry.coordinates]:feature.geometry.coordinates;
        return coords.some(([x,z])=>ids.some(([px,,pz])=>Math.hypot(x-px,z-pz)<400));
      });
    },roads);
  }
  console.log(key, JSON.stringify({...result.entries[key],contactRoadGeometry:undefined,visibleMovementEntries:undefined,onScreenArticulation:undefined,contacts:result.entries[key].contacts.slice(0,3)
    .map(({busSections,carSections,...contact})=>contact)}));
}

try {
  if (options.mindaugasOnly) {
    await page.goto(withParams(options.url,{scene:'/generated/pilot/scene.json',view:'mindaugas-bridge',
      perf:1,time:options.pilotTime,trip:mindaugasTrip}));
    await capture('mindaugas');
  } else if (options.parkedOnly) {
    await page.goto(withParams(options.url,{scene:'/generated/pilot/scene.json',fleet:'urbino18',perf:1,time:options.pilotTime}));
    await page.locator('#fleet-options').waitFor({state:'visible',timeout:60000});
    await page.locator('#fleet-view').selectOption('district');
    await capture('parked');
  } else if (!options.atlasOnly) {
    await page.goto(withParams(options.url,{scene:'/generated/pilot/scene.json',view:'green-bridge',perf:1,time:options.pilotTime,...(options.trip&&{trip:options.trip})}));
    await capture('pilot');
  }
  if (!options.pilotOnly && !options.parkedOnly && !options.mindaugasOnly) {
    await page.goto(withParams(options.url,{scene:'/generated/vilnius/scene.json',perf:1,time:options.atlasTime,
      trip:'A1G-08-1-260901-ab-0710'}));
    await page.locator('#transit-open').waitFor();
    await page.route(url=>url.searchParams.get('street')==='1' && !url.searchParams.has('perf'), async route=>{
      const openedStreet = new URL(route.request().url());
      openedStreet.searchParams.set('perf','1');
      await route.fulfill({status:302,headers:{location:openedStreet.toString()}});
    });
    await page.locator('#transit-open').click();
    await page.waitForURL(url=>url.searchParams.get('street')==='1' && url.searchParams.get('perf')==='1');
    await capture('atlas');
  }
  assert.deepEqual(result.errors,[]);
  for (const [key, area] of Object.entries(result.entries)) {
    assert.ok(area.evaluatedPairs > 30 && (options.pausedSample || options.parkedOnly || area.zeroBusSteps && area.movingBusSteps),
      key+' samples enough nearby bus and car pairs at the selected clock mode.');
    if (options.parkedOnly) assert.ok(area.onScreenMovingPrivatePairs>5 && area.zeroBusSteps>10 && !area.movingBusSteps,
      'The real staged bus is stationary next to visible moving private cars.');
    if (options.mindaugasOnly && options.acceptance){
      assert.ok(area.onScreenBusIds.includes(mindaugasTrip),'The selected real GTFS service is on screen at Mindaugas.');
      if(options.articulated){
        const body=area.onScreenArticulation.find(bus=>bus.id===mindaugasTrip);
        assert.ok(body && body.sections.length===2,'Both body sections of the selected articulated service are visible.');
        assert.ok(body.yawDifferenceDegrees.every(error=>error!=null && error<3),
          'The visible front and rear orientations agree with their respective rig sections.');
        assert.ok(area.onScreenPairsByBus[mindaugasTrip]>10,
          'The selected articulated vehicle is compared with nearby visible private cars.');
      }else assert.ok(area.visibleMovementEntries.some(event=>event.turn==='through') &&
        area.visibleMovementEntries.some(event=>event.turn==='left' || event.turn==='right'),
        'The normal Mindaugas camera witnesses through and turning vehicles.');
      assert.ok(area.mindaugasEntryContacts.every(sample=>sample.depthM<=.35),
        'Mindaugas concurrent entries have no visible private-body overlap deeper than 35 cm.');
    }
    if (options.acceptance) {
      if(options.checkCrossings){
        for(const id of ['A1G-15-1-260901-ab-0750','T2-02-1-261112-ba-0750'])
          assert.ok(area.renderedCrossings[id]?.onScreen,id+' visibly crosses its Green Bridge checkpoint');
      }
      assert.ok(!area.contacts.some(sample => sample.depthM > .35),
        key+' has no rendered vehicle-body overlap deeper than 35 cm.');
      assert.ok(!area.biggestBackwardsSamples.some(sample => sample.meters > 1),
        key+' has no private-car backward jump beyond 1 m.');
      if (!options.pausedSample && !options.parkedOnly) {
        const cohorts = [...area.privateNonBrakingMaximumByLimit,...area.estimatedPathSpeedVariation];
        assert.ok(cohorts.some(cohort=>cohort.vehicles>=8 && cohort.distinctWholeKmh>=6),
          key+' has observable private-car speed variation within one road class or path.');
      }
    }
  }
} catch (error) {
  result.failure = {message:error.message,url:page.url(), state:await page.evaluate(()=>({
    status:document.getElementById('scene-status')?.textContent,
    traffic:{...document.getElementById('traffic-state')?.dataset},
    debug:!!window.__viewer?.debug, simulation:!!window.__viewer?.debug?.traffic?.simulation,
    trip:document.getElementById('transit-info')?.textContent,
  })).catch(()=>null)};
  throw error;
} finally {
  await writeFile(join(options.output,'metrics.json'),JSON.stringify(result,null,2)+'\n');
  await instance.close();
  await Promise.all(temporary.map(path=>rm(path,{recursive:true,force:true})));
}
