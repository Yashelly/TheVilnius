import test from 'node:test';
import assert from 'node:assert/strict';
import {continuousService,pointAlong,serviceIndex,transitRosterWithTraffic,transitStateWithTraffic,tripState} from '../src/transit-service.js';

const trip=['v','7','trolleybus','Terminal',0,[86350,86360,86460,86460,86580,86580]];
const data={trips:[trip],shapes:{s:[[25,54,0],[25.01,54,650],[25.02,54,1300]]},
  patterns:[{shape:'s',stops:['a','b','c'],matches:[[0,0],[650,0],[1300,0]]}]};
test('one trip survives the midnight boundary, seeks and exclusive end',()=>{
  const index=serviceIndex(data);
  assert.deepEqual(index.active(86580),[]);
  assert.equal(index.active(86401)[0],trip);
  assert.equal(index.active(86350)[0],trip);
  assert.deepEqual(index.active(86349),[]);
});
test('vehicle dwells, accelerates and stops on its timed geometry',()=>{
  assert.equal(tripState(data,trip,86355).meter,0);
  assert.ok(tripState(data,trip,86410).meter>0);
  assert.ok(tripState(data,trip,86459).braking);
  assert.equal(tripState(data,trip,86461).meter,650);
  assert.equal(tripState(data,trip,86580),null);
});
test('unmatched stop retains timetable without drawing the adjacent leg',()=>{
  const missing={...data,patterns:[{...data.patterns[0],matches:[[0,0],null,[1300,0]]}]};
  const state=tripState(missing,trip,86410);
  assert.equal(state.nextStop,'b');
  assert.equal(state.xy,undefined);
});

test('a shared road queue holds the vehicle, delays arrival and preserves stop dwell on seek',()=>{
  const starts=[];
  const traffic={maxLegDelay:60,transitLeg(from,to,start,free,context){
    starts.push({from,to,start,stop:context.stopId});
    if(context.stopId!=='a')return {matched:false};
    return {matched:true,duration:free+30,progress:elapsed=>
      elapsed<40?elapsed/free:elapsed<70?40/free:(elapsed-30)/free};
  }};
  const index=serviceIndex(data,traffic);
  const held=index.state(trip,86415);
  assert.equal(held.meter,260);
  assert.equal(held.speed,0);
  assert.equal(held.stopped,false);
  assert.equal(held.braking,true);
  assert.equal(held.eta,86490);
  assert.equal(held.scheduledEta,86460);
  assert.equal(held.delay,30);
  assert.equal(index.state(trip,86491).meter,650);
  assert.equal(starts[1].start,86493);
  assert.equal(index.state(trip,86495).trafficMatched,false);
  assert.equal(index.state(trip,86495).delay,30);
  assert.equal(index.active(86609)[0],trip);
  assert.deepEqual(index.active(86610),[]);
  assert.deepEqual(index.state(trip,86415),held);
  assert.equal(starts.length,2);
  assert.deepEqual(trip[5],[86350,86360,86460,86460,86580,86580]);
});

test('an unmatched platform uses the timetable without calling the road model',()=>{
  const missing={...data,patterns:[{...data.patterns[0],matches:[[0,0],null,[1300,0]]}]};
  const index=serviceIndex(missing,{maxLegDelay:60,transitLeg(){assert.fail('Unmatched leg sent to traffic');}});
  const state=index.state(trip,86410);
  assert.equal(state.eta,state.scheduledEta);
  assert.equal(state.nextStop,'b');
  assert.equal(state.xy,undefined);
  assert.equal(state.trafficMatched,false);
});

test('faster legs recover delays and early arrivals hold for posted departures',()=>{
  const late=serviceIndex(data,{maxLegDelay:60,transitLeg(from,to,start,free,context){
    return {matched:true,duration:free+(context.stopId==='a'?30:-20)};
  }});
  assert.equal(late.state(trip,86400).delay,30);
  assert.equal(late.state(trip,86500).delay,10);
  assert.equal(late.plan(trip).times.at(-2),86590);
  const early=serviceIndex(data,{maxLegDelay:60,transitLeg(from,to,start,free){
    return {matched:true,duration:free-20};
  }});
  const held=early.state(trip,86445);
  assert.equal(held.stop,'b');
  assert.equal(held.holding,true);
  assert.equal(held.departure,86463);
  assert.equal(early.plan(trip).times.at(-2),86560);
  assert.deepEqual(early.active(86580),[]);
});

test('a late trip can extend past the last published service hour and be sought backwards',()=>{
  const index=serviceIndex(data,{transitLeg(from,to,start,free){
    return {matched:true,duration:free+3*3600};
  }});
  assert.equal(index.active(100000)[0],trip);
  assert.deepEqual(index.active(110000),[]);
  assert.equal(index.active(100000)[0],trip);
  assert.deepEqual(index.active(86349),[]);
});

test('a permanently unserved approach holds the vehicle and its downstream timetable',()=>{
  const index=serviceIndex(data,{maxLegDelay:60,canHoldIndefinitely:true,transitLeg(from,to,start,free,context){
    assert.equal(context.stopId,'a');
    return {matched:true,duration:Infinity,progress:elapsed=>Math.min(elapsed/free,.4)};
  }});
  const held=index.state(trip,90000);
  assert.equal(held.serviceHeld,true);
  assert.equal(held.eta,Infinity);
  assert.equal(held.scheduledEta,86460);
  assert.equal(held.meter,260);
  assert.equal(held.speed,0);
  assert.deepEqual(index.plan(trip).times.slice(2),[Infinity,Infinity,Infinity,Infinity]);
  assert.equal(index.active(100000)[0],trip);
  assert.deepEqual(index.state(trip,100000).xy,held.xy);
});

test('preparing a cold seek yields before publishing the exact held roster',async()=>{
  let calls=0;
  const index=serviceIndex(data,{transitLeg(from,to,start,free,context){
    calls++;
    assert.equal(context.stopId,'a');
    return {matched:true,duration:Infinity,progress:elapsed=>Math.min(elapsed/free,.4)};
  }});
  assert.equal(index.ready(100000),false);
  assert.equal(calls,0);
  await new Promise(resolve=>setTimeout(resolve,0));
  assert.equal(index.ready(100000),true);
  assert.deepEqual(index.active(100000),[trip]);
  assert.equal(index.state(trip,100000).serviceHeld,true);
  assert.equal(index.ready(86415),true);
  assert.equal(index.state(trip,86415).meter,260);
  assert.equal(calls,1);
});

test('a bus delayed by private traffic stays in the drawn roster beyond its nominal end',()=>{
  const index=serviceIndex(data);
  const time=86590, elapsedDelay=30, nominal=index.state(trip,time-elapsedDelay);
  const hold={xy:nominal.xy,elapsedDelay,speed:0,braking:true,holding:true};
  const traffic={transitFrame:{time,poses:new Map([[trip[0],hold]])},transitPose:(id,at)=>
    id===trip[0] && at===time ? hold : null};
  assert.deepEqual(index.active(time),[]);
  assert.deepEqual(transitRosterWithTraffic(index,time,traffic),[trip]);
  const actual=transitStateWithTraffic(index,trip,time,traffic);
  assert.deepEqual(actual.xy,nominal.xy);
  assert.equal(actual.eta,nominal.eta+elapsedDelay);
  assert.equal(actual.speed,0);
  assert.equal(actual.trafficYielding,true);
  assert.equal(actual.holding,false);
});

test('opposing buses on one published centreline follow separate travel lanes',()=>{
  const outbound=['out','7','bus','East',0,[10,20,120,120]];
  const inbound=['in','7','bus','West',1,[10,20,120,120]];
  const lane=(x,dx)=>({offsetM:1.65,parts:[{x,z:0,dx,dz:0,length:650,at:0}]});
  const east=lane(0,1),west=lane(650,-1);
  const source={trips:[outbound,inbound],
    shapes:{east:[[25,54,0],[25.01,54,650]],west:[[25.01,54,0],[25,54,650]]},
    patterns:[
      {shape:'east',stops:['a','b'],matches:[[0,0],[650,0]]},
      {shape:'west',stops:['b','a'],matches:[[0,0],[650,0]]},
    ]};
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132];
  const index=serviceIndex(source,{net:{project,near:()=>new Set([east,west])},
    transitLeg:()=>({matched:false})});
  const [out,inboundPos]=[index.state(outbound,70),index.state(inbound,70)].map(state=>project(state.xy));
  assert.ok(Math.abs(out[0]-inboundPos[0])<1e-8);
  assert.ok(Math.abs(out[1]-1.65)<1e-8);
  assert.ok(Math.abs(inboundPos[1]+1.65)<1e-8);
});

test('a straight trip chooses the through lane beside a closer mandatory turn lane',()=>{
  const outbound=['out','7','bus','East',0,[10,20,120,120]];
  const source={trips:[outbound],shapes:{s:[[25,54,0],[25.01,54,650]]},
    patterns:[{shape:'s',stops:['a','b'],matches:[[0,0],[650,0]]}]};
  const parts=[{x:0,z:0,dx:1,dz:0,length:650,at:0}];
  const turn={turns:['right'],offsetM:0,parts}, through={turns:['through'],offsetM:-3.2,parts};
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132];
  const index=serviceIndex(source,{net:{project,near:()=>new Set([turn,through])},
    transitLeg:()=>({matched:false})});
  const state=index.state(outbound,70);
  assert.equal(state.alignedLane,through);
  assert.ok(Math.abs(project(state.xy)[1]+3.2)<1e-8);
});

test('a through trip chooses the lane with the smallest shift at a shared junction node',()=>{
  const trip=['out','7','bus','East',0,[10,20,120,120]];
  const source={trips:[trip],shapes:{s:[[25,54,0],[25.01,54,650]]},
    patterns:[{shape:'s',stops:['a','b'],matches:[[0,0],[650,0]]}]};
  function lane(way,x,length,offsetM,turn){
    return {way,from:way,to:way+1,direction:'forward',offsetM,turns:[turn],
      parts:[{x,z:0,dx:1,dz:0,length,at:0}],next:[],incoming:[]};
  }
  const inner=lane(1,0,325,-1.6,'through'),outer=lane(1,0,325,1.6,'through');
  const exit=lane(1,0,325,4.8,'right'),bridge=lane(2,325,325,3.2,'through');
  inner.next=[{lane:bridge,turn:'through'}];outer.next=[{lane:bridge,turn:'through'}];
  bridge.incoming=[inner,outer];
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132];
  const index=serviceIndex(source,{net:{project,near:()=>new Set([inner,outer,exit,bridge])},
    transitLeg:()=>({matched:false})});
  const {alignment,road}=index.plan(trip);
  assert.equal(alignment(290,0).lane,outer);
  assert.equal(alignment(350,0).lane,bridge);
  assert.ok(Math.abs(road.xyAt(325)[2])<.3);
});

test('an offset on the inside of a sharp vertex holds at the mitre point and never runs backwards',()=>{
  // East 100 m, then a right-angle turn south: a 5 m offset to the right lies on the inside of the corner.
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132],unproject=(x,z)=>[25+x/65000,54-z/111132];
  const shape=[[0,0],[100,0],[100,100]].map((p,i)=>[...unproject(...p),i*100]);
  let previous=null;
  for(let m=85;m<=115;m+=.25){
    const xz=project(pointAlong(shape,m,5));
    // Along the first leg x grows, along the second z grows; neither ever goes back.
    if(previous){assert.ok(xz[0]>=previous[0]-1e-6,'x back at metre '+m);assert.ok(xz[1]>=previous[1]-1e-6,'z back at metre '+m);}
    previous=xz;
  }
  const mitre=project(pointAlong(shape,100,5));
  assert.ok(Math.hypot(mitre[0]-95,mitre[1]-5)<.1,'mitre point '+mitre);
  // On the outside of the corner the offset keeps today's continuous normal.
  const outside=project(pointAlong(shape,100,-5));
  assert.ok(Math.hypot(outside[0]-100,outside[1])>4.9);
});

test('the way back of a spur never pushes the way out off its offset',()=>{
  // East 100 m, a turn on the spot, back west 3 m to the south: the way out's 5 m offset to the right (south) lies
  // 2 m from the way back. Only the legs of one corner push, so the way out keeps its offset.
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132],unproject=(x,z)=>[25+x/65000,54-z/111132];
  const shape=[[0,0],[100,0],[100,3],[0,3]].map(([x,z],i)=>[...unproject(x,z),[0,100,103,203][i]]);
  for(const m of [30,50,70]){
    const [x,z]=project(pointAlong(shape,m,5));
    assert.ok(Math.abs(x-m)<.01 && Math.abs(z-5)<.01,'way out at metre '+m+': '+x.toFixed(2)+', '+z.toFixed(2));
  }
});

test('a bus on a lane inside a sharp corner swings through it without reversing or spinning',()=>{
  const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132],unproject=(x,z)=>[25+x/65000,54-z/111132];
  const shape=[[0,0],[100,0],[100,100]].map((p,i)=>[...unproject(...p),i*100]);
  for(const offset of [2,3.2,5,6.5]){
    const lane={way:1,from:1,to:2,direction:'forward',offsetM:0,next:[],incoming:[],
      parts:[{x:0,z:offset,dx:1,dz:0,length:100-offset,at:0},{x:100-offset,z:offset,dx:0,dz:1,length:100-offset,at:100-offset}]};
    const trip=['t','1','bus','S',0,[0,600]];
    const index=serviceIndex({trips:[trip],shapes:{s:shape},patterns:[{shape:'s',stops:['a','b'],matches:[[0,0],[200,0]]}]},
      {net:{project,near:()=>new Set([lane])},transitLeg:()=>({matched:false})});
    const {road}=index.plan(trip);
    let previous=null,direction=null;
    for(let m=80;m<=120;m+=.25){
      const [lon,lat,yaw]=road.xyAt(m),p=project([lon,lat]);
      if(previous){
        const step=[p[0]-previous.p[0],p[1]-previous.p[1]],length=Math.hypot(...step);
        if(length>1e-6){
          if(direction)assert.ok(step[0]*direction[0]+step[1]*direction[1]>=-1e-9,'offset '+offset+' reverses at metre '+m);
          direction=[step[0]/length,step[1]/length];
        }
        const turn=Math.abs(Math.atan2(Math.sin(yaw-previous.yaw),Math.cos(yaw-previous.yaw)))*4*180/Math.PI;
        assert.ok(turn<45,'offset '+offset+' turns '+turn.toFixed(0)+' degrees per metre at metre '+m);
      }
      previous={p,yaw};
    }
  }
});

test('offset positions remain continuous at a bend in a GTFS shape',()=>{
  const shape=[[25,54,0],[25.001,54,65],[25.001,54.00058,130]];
  const before=pointAlong(shape,64.99,3),after=pointAlong(shape,65.01,3);
  assert.ok(Math.hypot((after[0]-before[0])*65000,(after[1]-before[1])*111132)<.1);
});

test('looped timetable shows prior overnight service, fills internal gaps and keeps GTFS untouched',()=>{
  const source={...data,trips:[[...trip,0]],patterns:[{...data.patterns[0],matches:[[0,0],null,[1300,0]]}]};
  const copy=continuousService(source), index=serviceIndex(copy,null);
  assert.deepEqual(copy.patterns[0].estimatedCalls,[1]);
  assert.equal(source.patterns[0].matches[1],null);
  assert.equal(source.trips.length,1);
  assert.equal(index.active(61).length,1);
  const overnight=index.active(61)[0];
  assert.notEqual(overnight[6],0);
  assert.ok(index.state(overnight,61).xy);
  assert.equal(index.active(181).length,0);
  assert.equal(index.active(86370)[0][0],'v');
});

test('uncoupled plans expire on long runs and backward seeks without changing replay',()=>{
  const early=[...trip];early[0]='early';early[5]=trip[5].map(t=>t-3600);
  const index=serviceIndex({...data,trips:[early,trip]});
  index.active(82800);
  const original=index.plan(early), pose=index.state(early,82805);
  index.active(82860);
  assert.equal(index.plan(early),original);
  index.active(86400);
  const current=index.plan(trip);
  assert.notEqual(index.plan(early),original);
  index.active(82800);
  assert.notEqual(index.plan(trip),current);
  assert.deepEqual(index.state(early,82805),pose);
});
