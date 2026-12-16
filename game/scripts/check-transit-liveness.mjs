import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readdir,readFile,writeFile} from 'node:fs/promises';
import {dirname,join} from 'node:path';
import {createTrafficState} from '../src/traffic-sim.js';
import {serviceIndex,transitStateWithTraffic} from '../src/transit-service.js';
import {transitRig} from '../src/transit-footprints.js';
import {stopInset} from '../src/traffic-network.js';
import {parseArgs} from './lib/browser.mjs';

const options=parseArgs(process.argv.slice(2),{
  scene:'generated/pilot/scene.json',start:28800,seconds:480,
  output:'output/playwright/traffic-scenarios/transit-liveness.json',
});
const start=Number(options.start),duration=Number(options.seconds),step=.5;
assert.ok(Number.isInteger(start)&&Number.isInteger(duration)&&duration>0,'Expected integer service seconds');
const bridge=[25.2798834,54.690826],mindaugas=[25.28826,54.6890];
const center=options.bridges?[(bridge[0]+mindaugas[0])/2,(bridge[1]+mindaugas[1])/2]:bridge;
const radius=options.bridges?820:900,carLimit=options.bridges?Infinity:500;
const fixtures=[
  {id:'A1G-15-1-260901-ab-0750',checkpoint:'Green Bridge northbound',axis:1,value:54.691,other:bridge[0],tolerance:.0009},
  {id:'T2-02-1-261112-ba-0750',checkpoint:'Žygimantų Street eastbound exit',axis:0,value:25.2805,other:54.69078,tolerance:.0003},
];
if(options.bridges)fixtures.push(
  {id:'A33-09-1-261007-ab3-0740',checkpoint:'Mindaugas Bridge southbound',
    axis:1,value:54.6890,other:mindaugas[0],tolerance:.00075,direction:-1},
  {id:'A89-01-1-261109-b1a1-0740',checkpoint:'Mindaugas north signal exit',
    axis:1,value:54.68965,other:mindaugas[0],tolerance:.00075});

const read=async file=>JSON.parse(await readFile(file,'utf8'));
const scene=await read(options.scene);
const local=file=>join(dirname(options.scene),file);
const [network,service]=await Promise.all([
  read(local(scene.trafficNetwork.file)),read(local(scene.liveTransit.file)),
]);
const sourceDirectory=new URL('../src/',import.meta.url);
const sourceFiles=(await readdir(sourceDirectory)).filter(name=>/^(?:traffic|transit|road-flow)(?:[.-]).*\.js$/.test(name)).sort();
const sources=Object.fromEntries(await Promise.all(sourceFiles.map(async name=>[name,
  createHash('sha256').update(await readFile(new URL(name,sourceDirectory))).digest('hex'),
])));
const models=scene.liveTransit.models;
const simulation=createTrafficState(network,scene.roadTraffic,scene.clock.date);
simulation.attachService(service,models);
const index=serviceIndex(service,simulation,models);

function checkpointMetre(shape,{axis,value,other,tolerance,direction=1}){
  for(let i=1;i<shape.length;i++){
    const a=shape[i-1],b=shape[i];
    if(direction*(a[axis]-value)>=0 || direction*(b[axis]-value)<0)continue;
    const fraction=(value-a[axis])/(b[axis]-a[axis]),cross=1-axis;
    if(Math.abs(a[cross]+fraction*(b[cross]-a[cross])-other)<tolerance)return a[2]+fraction*(b[2]-a[2]);
  }
  return null;
}
const trips=fixtures.map(fixture=>{
  const {id,checkpoint}=fixture;
  const trip=index.byId.get(id);
  assert.ok(trip,'Expected dated trip '+id);
  const pattern=service.patterns[trip[4]], shape=service.shapes[pattern.shape];
  const crossingMetre=checkpointMetre(shape,fixture);
  assert.ok(crossingMetre!==null,'Expected route checkpoint for '+id);
  const nearStops=new Map(pattern.stops.map((stop,i)=>[stop,{
    name:service.stops[stop][0],metre:pattern.matches[i]?.[0],publishedArrival:trip[5][i*2],
  }]).filter(([,stop])=>stop.metre!=null && Math.abs(stop.metre-crossingMetre)<=300));
  return {id,route:trip[1],trip,model:index.body(trip),checkpoint,crossingMetre,nearStops,comparedPairs:0,earliestCrossing:null,nominalCrossing:null,lastNominalMetre:null,
    visible:0,hidden:0,unrepresented:0,stationary:0,held:0,resumes:0,
    firstMetre:null,lastMetre:null,lastPose:null,maxStepM:0,maxBacktrackM:0,maxHoldSeconds:0,roadWait:false,stopEvents:new Map(),expectedGaps:0};
});

const participants=new Map(), samples=[];
const pairRecords = new Map(), previousCars = new Map(), activeEntries = new Map();
const stopLinePasses=[], releases=[], nodeEntryAspects=new Map(), concurrentEntryAspects=new Map();
const passedStopLines=new Map();
function count(map,key){map.set(key,(map.get(key)??0)+1);}
const watchedNodes = new Set([31295275,31294794]);
const countsByNode = new Map();
const turnContacts = new Map(), opposingDeckContacts=new Map();
let comparedEntryPairs=0,opposingDeckPairs=0;

// Independent footprint calculation from reported pose and builder dimensions.
function carBox(car) {
  const [x,z]=simulation.net.project(car.xy),lane=simulation.net.lanes.get(car.lane);
  return {x,z,dx:car.dx,dz:car.dz,length:car.length,width:car.width??1.8,id:car.id,lane:car.lane,
    deck:car.deck??lane?.deck,way:lane?.way,layer:lane?.layer??(lane?.bridge?1:0)};
}
function busBoxes(state,spec) {
  const rig=transitRig(state,spec),[x,z]=simulation.net.project(rig.xy),yaw=rig.xy[2];
  const dx=Math.cos(yaw),dz=-Math.sin(yaw);
  const lane=state.boardingLane??state.alignedLane??simulation.net.snap(state.xy,yaw,12)?.lane;
  const grade={deck:lane?.deck,layer:lane?.layer??(lane?.bridge?1:0),lane:lane?.id};
  const width=spec.width??2.55,length=spec.length??12;
  if(!spec.joint)return [{x,z,dx,dz,length,width,...grade}];
  const {bend}=rig;
  const rdx=Math.cos(yaw+bend),rdz=-Math.sin(yaw+bend);
  const hinge=-length*.045,front=length/2-hinge,rear=length/2+hinge;
  return [{x:x+dx*(hinge+front/2),z:z+dz*(hinge+front/2),dx,dz,length:front,width,...grade},
    {x:x+dx*hinge-rdx*rear/2,z:z+dz*hinge-rdz*rear/2,dx:rdx,dz:rdz,length:rear,width,...grade}];
}
function footprintDepth(a,b) {
  if(a.layer!==b.layer && (!a.deck || a.deck!==b.deck))return 0;
  if(Math.hypot(a.x-b.x,a.z-b.z)>25)return 0;
  const reach=(body,u,v)=>Math.abs(body.dx*u+body.dz*v)*body.length/2+
    Math.abs(-body.dz*u+body.dx*v)*body.width/2;
  const axes=[[a.dx,a.dz],[-a.dz,a.dx],[b.dx,b.dz],[-b.dz,b.dx]];
  return Math.max(0,Math.min(...axes.map(([u,v])=>reach(a,u,v)+reach(b,u,v)
    -Math.abs((b.x-a.x)*u+(b.z-a.z)*v))));
}
for(let time=start;time<=start+duration;time+=step){
  const cars=simulation.carsForView(center,radius,time,carLimit);
  const boxes=options.bridges?cars.map(carBox):[];
  if(options.bridges){
    const deck=boxes.filter(box=>box.way===386060652);
    for(let i=0;i<deck.length;i++)for(let j=i+1;j<deck.length;j++){
      const a=deck[i],b=deck[j];
      if(a.dx*b.dx+a.dz*b.dz>-.5 || Math.hypot(a.x-b.x,a.z-b.z)>25)continue;
      opposingDeckPairs++;
      const depth=footprintDepth(a,b);
      if(depth<=.15)continue;
      const key=[a.id,b.id].sort().join('/');
      if(!opposingDeckContacts.has(key) || opposingDeckContacts.get(key).depth<depth)
        opposingDeckContacts.set(key,{time,a,b,depth});
    }
    const current=new Map();
    for(const c of cars){
      const lane=simulation.net.lanes.get(c.lane),old=previousCars.get(c.id);
      current.set(c.id,c);previousCars.set(c.id,c);
      if(!old)continue;
      const incoming=simulation.net.lanes.get(old.lane);
      if(incoming?.signal && watchedNodes.has(incoming.to)){
        const after=old.lane===c.lane?c.m:lane?.from===incoming.to?incoming.length+c.m:old.m;
        const stopAt=Math.max(0,incoming.length-stopInset(incoming,c.length));
        if(old.m<stopAt && after>=stopAt){
          const crossing=time-step+step*(stopAt-old.m)/(after-old.m);
          const aspect=simulation.net.lamp(incoming,crossing);
          const pass={node:incoming.to,lane:incoming.id,signal:incoming.signal.id,crossing,aspect,
            aspectBefore:simulation.net.lamp(incoming,time-step),aspectAfter:simulation.net.lamp(incoming,time)};
          stopLinePasses.push({...pass,id:c.id});
          passedStopLines.set(c.id,pass);
        }
      }
      if(old.lane===c.lane || !watchedNodes.has(lane?.from))continue;
      const turn=incoming?.next.find(move=>move.lane.id===c.lane)?.turn;
      if(incoming?.to!==lane.from || !turn)continue;
      const key=lane.from+'/'+turn;
      countsByNode.set(key,(countsByNode.get(key)??0)+1);
      const pass=passedStopLines.get(c.id);
      if(pass?.lane===old.lane)passedStopLines.delete(c.id);
      const permit=c.lastEntry?.from===old.lane && c.lastEntry.to===c.lane?c.lastEntry.permit:undefined;
      const event={id:c.id,node:lane.from,from:old.lane,to:c.lane,turn,time,
        permit,
        approachSignal:incoming.signal?.id,approachAspect:simulation.net.lamp(incoming,time),
        mappedLineAspect:pass?.lane===old.lane?pass.aspect:undefined,releaseAspect:permit?.aspect};
      releases.push(event);
      count(nodeEntryAspects,[event.node,event.releaseAspect??'unknown',event.approachAspect??'uncontrolled'].join('/'));
      activeEntries.set(c.id,event);
    }
    const crowd=[];
    for(const [id,event] of activeEntries){
      const car=current.get(id);
      if(!car || event.to!==car.lane || car.m>14 || time-event.time>6){
        activeEntries.delete(id);continue;
      }
      crowd.push({event,box:carBox(car)});
    }
    for(let i=0;i<crowd.length;i++)for(let j=i+1;j<crowd.length;j++){
      const a=crowd[i],b=crowd[j];
      if(a.event.node!==b.event.node || a.event.from===b.event.from)continue;
      comparedEntryPairs++;
      count(concurrentEntryAspects,[a.event.node,...[a.event,b.event].map(event=>(
        (event.releaseAspect??'unknown')+' '+event.turn)).sort()].join('/'));
      const depth=footprintDepth(a.box,b.box);
      if(depth<=.15)continue;
      const key=[a.event.id,b.event.id].sort().join('/');
      const prior=turnContacts.get(key);
      if(!prior || prior.depth<depth)turnContacts.set(key,{time,node:a.event.node,depth,
        first:a.event,second:b.event,firstBox:a.box,secondBox:b.box});
    }
    for(const id of previousCars.keys())if(!current.has(id)){
      previousCars.delete(id);
      passedStopLines.delete(id);
    }
  }
  const frame=simulation.transitFrame, observed=frame.poses;
  for(const [id,pose] of observed){
    const summary=participants.get(id)??{visible:false,hidden:false,maxHoldSeconds:0};
    summary.visible||=!pose.hidden;summary.hidden||=Boolean(pose.hidden);
    summary.maxHoldSeconds=Math.max(summary.maxHoldSeconds,pose.elapsedDelay??0);
    participants.set(id,summary);
  }
  const tracked=[];
  for(const row of trips){
    const pose=observed.get(row.id),nominal=index.state(row.trip,time);
    const actual=pose&&!pose.hidden?transitStateWithTraffic(index,row.trip,time,simulation):null;
    const visible=Boolean(actual?.xy);
    if(visible)row.visible++;
    else if(pose?.hidden)row.hidden++;
    else row.unrepresented++;
    if(!visible && nominal?.xy && simulation.covered(nominal.xy))row.expectedGaps++;
    if(visible && options.bridges){
      const bodies=busBoxes(actual,row.model??{});
      for(const car of boxes){
        if(!bodies.some(body=>Math.hypot(body.x-car.x,body.z-car.z)<=25))continue;
        row.comparedPairs++;
        const depth=Math.max(...bodies.map(body=>footprintDepth(body,car)));
        if(depth<=.15)continue;
        const key=row.id+'/'+car.id;
        const record=pairRecords.get(key)??{bus:row.id,car:car.id,samples:0,first:time,maxDepth:0};
        record.samples++;record.last=time;
        if(depth>record.maxDepth)Object.assign(record,{maxDepth:depth,time,privateBody:car,busBodies:bodies});
        pairRecords.set(key,record);
      }
    }
    if(pose?.holding){row.held++;row.roadWait=true;}
    if(visible && actual.speed<.35)row.stationary++;
    if(visible && !pose.holding && actual.speed>=.35 && row.roadWait){
      row.resumes++;row.roadWait=false;
    }
    if(visible){
      const xy=simulation.net.project(actual.xy);
      if(row.lastPose && time-row.lastPose.time===step){
        row.maxStepM=Math.max(row.maxStepM,Math.hypot(xy[0]-row.lastPose.xy[0],xy[1]-row.lastPose.xy[1]));
        row.maxBacktrackM=Math.max(row.maxBacktrackM,row.lastMetre-actual.meter);
      }
      row.lastPose={time,xy};
      row.firstMetre??=actual.meter;
      if(row.lastMetre!=null && row.lastMetre<row.crossingMetre && actual.meter>=row.crossingMetre)
        row.earliestCrossing??=time;
      row.lastMetre=actual.meter;
      if(actual.stopped && row.nearStops.has(actual.stop)){
        const stop=row.nearStops.get(actual.stop);
        const event=row.stopEvents.get(actual.stop)??{...stop,stopId:actual.stop,firstSample:time};
        event.lastSample=time;
        row.stopEvents.set(actual.stop,event);
      }
    }
    row.maxHoldSeconds=Math.max(row.maxHoldSeconds,pose?.elapsedDelay??0);
    if(nominal?.meter!=null){
      if(row.lastNominalMetre!=null && row.lastNominalMetre<row.crossingMetre && nominal.meter>=row.crossingMetre)
        row.nominalCrossing??=time;
      row.lastNominalMetre=nominal.meter;
    }
    tracked.push({id:row.id,visible,hidden:Boolean(pose?.hidden),holding:Boolean(pose?.holding),
      meter:actual?.meter??null,speed:actual?.speed??null,nominalMeter:nominal?.meter??null,
      roadHoldSeconds:pose?.elapsedDelay??null});
  }
  if(options.progress && (time-start)%60===0){
    console.log('Replay',time-start,'s',tracked.map(row=>[row.id,Math.round(row.meter)]));
  }
  samples.push({time,localTransit:observed.size,cars:cars.length,movingCars:cars.filter(car=>car.speed>=.35).length,tracked});
}
const round=value=>value==null?null:Math.round(value*100)/100;
const summaries=trips.map(row=>({
  id:row.id,route:row.route,model:row.model?.name,articulated:!!row.model?.joint,comparedPairs:row.comparedPairs,checkpoint:row.checkpoint,crossingMetre:round(row.crossingMetre),
  firstMetre:round(row.firstMetre),lastMetre:round(row.lastMetre),
  netProgressMetres:row.firstMetre==null?null:round(row.lastMetre-row.firstMetre),maxStepM:round(row.maxStepM),maxBacktrackM:round(row.maxBacktrackM),
  visible:row.visible,hidden:row.hidden,unrepresented:row.unrepresented,expectedGaps:row.expectedGaps,stationary:row.stationary,
  held:row.held,resumes:row.resumes,maxHoldSeconds:round(row.maxHoldSeconds),
  earliestCrossing:row.earliestCrossing,nominalCrossing:row.nominalCrossing,
  crossingDelaySeconds:row.earliestCrossing==null||row.nominalCrossing==null?null:row.earliestCrossing-row.nominalCrossing,
  nearbyPublishedStops:[...row.nearStops.values()],nearbyStopsObserved:[...row.stopEvents.values()],
}));
const all=[...participants.values()];
const result={
  serviceDate:service.date,scene:options.scene,network:scene.trafficNetwork.file,timetable:scene.liveTransit.file,
  start,duration,step,bridge,fixtures,radius,carLimit:Number.isFinite(carLimit)?carLimit:'unlimited',sources,
  basis:'Headless accepted local traffic poses. Visibility is admission to the local model, distinct from browser rendering. An unrepresented sample may be outside the supported road network.',
  participants:{total:all.length,visible:all.filter(p=>p.visible).length,hidden:all.filter(p=>p.hidden).length,
    neverVisible:all.filter(p=>!p.visible).length,maxHoldSeconds:round(Math.max(0,...all.map(p=>p.maxHoldSeconds)))},
  trips:summaries,samples,
  ...(options.bridges && {physicalContacts:[...pairRecords.values()].sort((a,b)=>b.maxDepth-a.maxDepth),
    mindaugas:{center:mindaugas,nodes:[...watchedNodes],crossingEntries:Object.fromEntries(countsByNode),
      comparedEntryPairs,conflictingEntryContacts:[...turnContacts.values()],
      signalAudit:{basis:'Release aspect is recorded at the driving decision, including upstream grants through short pockets. Stop-line samples are interpolated at the mapped line. Node entry can take place later while clearing the junction.',
        stopLinePasses,releases,nodeEntryAspects:Object.fromEntries(nodeEntryAspects),
        concurrentEntryAspects:Object.fromEntries(concurrentEntryAspects)},
      opposingDeckPairs,opposingDeckContacts:[...opposingDeckContacts.values()]}}),
};
await mkdir(dirname(options.output),{recursive:true});
await writeFile(options.output,JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify({output:options.output,participants:result.participants,trips:summaries},null,2));

if(options.acceptance){
  for(const trip of summaries){
    assert.notEqual(trip.earliestCrossing,null,trip.id+' physically passes '+trip.checkpoint);
    assert.equal(trip.hidden,0,trip.id+' is never hidden in the replay');
    assert.equal(trip.expectedGaps,0,trip.id+' remains represented within coverage');
    if(options.bridges){
      assert.ok(trip.comparedPairs>30,trip.id+' witnesses nearby private traffic');
      assert.ok(trip.maxStepM<=10 && trip.maxBacktrackM<=.5,trip.id+' has continuous chronological motion');
    }
  }
  assert.ok([...pairRecords.values()].every(pair=>pair.maxDepth<=.15),'Tracked buses avoid significant private envelope penetration.');
  assert.ok([...turnContacts.values()].every(pair=>pair.depth<=.15),'Mindaugas approach entries avoid physically conflicting simultaneous movement.');
  if(options.bridges){
    assert.ok(comparedEntryPairs>0,'The Mindaugas approach check compares concurrent private movements.');
    assert.ok(opposingDeckPairs>0,'The Mindaugas deck check witnesses vehicles passing in opposite directions.');
    assert.equal(opposingDeckContacts.size,0,'Opposing private bodies do not overlap on the Mindaugas deck.');
    for(const event of releases.filter(event=>event.approachSignal)){
      assert.ok(event.permit?.signal===event.approachSignal && ['green','amber'].includes(event.releaseAspect),
        event.id+' has a permitted release at '+event.node);
    }
    for(const node of watchedNodes){
      assert.ok(countsByNode.get(node+'/through')>0,'Observed through traffic at Mindaugas approach '+node);
      assert.ok((countsByNode.get(node+'/left')??0)+(countsByNode.get(node+'/right')??0)>0,
        'Observed turning traffic at Mindaugas approach '+node);
    }
  }
}
