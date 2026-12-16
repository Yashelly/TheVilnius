import test from 'node:test';
import assert from 'node:assert/strict';
import {laneOccupancy,scheduledLeaders} from '../src/traffic-transit-occupancy.js';
import {serviceIndex} from '../src/transit-service.js';
import {bodyFootprints,transitFootprints} from '../src/transit-footprints.js';

import {SETBACK_VERSION,setbackLanes,shippedTransitSetback,staticTransitSetback} from '../src/transit-stop-clearance.js';

const project=([lon,lat])=>[(lon-25)*65000,(54-lat)*111132];

test('scheduled road leaders keep the same lanes and speed on a seek',()=>{
  const trip=['local','7','trolleybus','Terminal',0,[10,20,120,120]];
  const outside=['outside','7','trolleybus','Terminal',1,[10,20,120,120]];
  const service={date:'2026-12-04',trips:[trip,outside],
    shapes:{local:[[25,54,0],[25.01,54,650]],outside:[[24,54,0],[24.01,54,650]]},
    patterns:[
      {shape:'local',stops:['a','b'],matches:[[0,2],[650,0]]},
      {shape:'outside',stops:['a','b'],matches:[[0,0],[650,0]]},
    ]};
  const lane={id:'lane east',offsetM:0,parts:[{x:-100,z:0,dx:1,dz:0,length:900,at:0}]};
  let snaps=0;
  const leaders=scheduledLeaders(service,[{trolley:true,length:18}],{
    covered:([lon])=>lon>=25 && lon<=25.02,
    maxLegDelay:60,
    net:{project,lanes:new Map([[lane.id,lane]]),raw:{bbox:[25,53.99,25.02,54.01]},snap(xy,yaw){
      assert.ok(yaw===0);
      snaps++;
      return {lane,m:(xy[0]-25)*65000};
    }},
    transitLeg(from,to,start,free,context){
      assert.equal(context.tripId,'local');
      assert.equal(context.vehicleLength,18);
      return {matched:false};
    },
  });
  const [boarding]=leaders(15);
  assert.equal(boarding.busId,'local');
  assert.equal(boarding.lane,lane);
  assert.ok(Math.abs(boarding.length-18)<.01);
  assert.equal(boarding.speed,0);
  assert.ok(boarding.xy[1]<54);
  const moving=leaders(50);
  assert.ok(moving[0].speed>0);
  assert.notEqual(leaders(50.9)[0].m,moving[0].m);
  assert.deepEqual(leaders.forTrip('local',50),moving);
  assert.deepEqual(leaders(125),[]);
  assert.deepEqual(leaders(50),moving);
  assert.equal(snaps,0);
});

test('a bus signals at a marked curb and occupies the adjacent lane while pulling out',()=>{
  const trip=['local','21','bus','Terminal',0,[10,20,120,120]];
  const service={date:'2026-12-04',trips:[trip],shapes:{s:[[25,54,0],[25.01,54,650]]},
    patterns:[{shape:'s',stops:['a','b'],matches:[[0,0],[650,0]]}]};
  const parts=[{x:0,z:0,dx:1,dz:0,length:650,at:0}];
  const through={id:'through',offsetM:0,parts};
  const curb={id:'curb',offsetM:3,parts,siblings:[through]};
  const net={
    raw:{bbox:[25,53.99,25.02,54.01],platforms:[
      {gtfsStopId:'a',lanes:['curb'],xy:[25,53.99994]},
      {gtfsStopId:'b',lanes:['curb'],xy:[25.01,53.99994]},
    ]},
    lanes:new Map([[curb.id,curb],[through.id,through]]),
    project,
    snap:()=>({lane:through,m:0,distance:0}),
  };
  const api={net,covered:()=>true,maxLegDelay:60,transitLeg:()=>({matched:false})};
  const index=serviceIndex(service,api);
  const leaders=scheduledLeaders(service,[{length:12,width:2.55}],api);
  assert.equal(index.state(trip,16).indicator,null);
  assert.equal(index.state(trip,19).indicator,'left');
  assert.deepEqual(leaders(19).map(v=>v.lane.id),['curb']);
  assert.deepEqual(leaders(24).map(v=>v.lane.id).sort(),['curb','through']);
  assert.equal(index.state(trip,30).indicator,null);
  assert.deepEqual(leaders(30).map(v=>v.lane.id),['through']);
  assert.equal(index.state(trip,119).indicator,'right');
  assert.deepEqual(leaders(119).map(v=>v.lane.id),['curb']);
});

test('a bus turning across a lane produces a measured obstacle and excludes the deck below',()=>{
  const parts=[{x:0,z:0,dx:1,dz:0,length:50,at:0}];
  const deck={id:'bridge',offsetM:0,layer:1,deck:'bridge',parts};
  const next={id:'approach',offsetM:0,layer:0,parts};
  const net={lanes:new Map([[deck.id,deck],[next.id,next]])};
  const xy=[25,54,-Math.PI/2];
  const bodies=bodyFootprints({x:20,z:0,yaw:xy[2],length:18,width:2.55,id:'turning',joint:true,bend:0});
  const rows=laneOccupancy(net,bodies,{anchor:deck,xy});
  assert.equal(rows.length,1);
  assert.equal(rows[0].lane,deck);
  assert.equal(rows[0].footprints.length,2);
  assert.ok(Math.abs(rows[0].length-2.55)<1e-8);
  assert.equal(rows[0].m,20);
});

test('a bus off the lane centre keeps a physical-only obstacle for a crossing sweep',()=>{
  const lane={id:'road',offsetM:0,parts:[{x:0,z:0,dx:1,dz:0,length:50,at:0}]};
  const net={lanes:new Map([[lane.id,lane]])};
  const xy=[25,54,0],footprints=bodyFootprints({x:20,z:4,yaw:0,length:12,width:2.55,id:'off-lane'});
  const [row]=laneOccupancy(net,footprints,{anchor:lane,xy});
  assert.equal(row.lane,null);
  assert.equal(row.busId,'off-lane');
  assert.equal(row.footprints[0].z,4);
});

test('the articulated rear follows its own lateral track while the front leaves the platform',()=>{
  const shape=[[25,54,0],[25.01,54,650]];
  const state={shape,meter:320,offset:0,roadOffset:()=>3,
    xy:[25+320/65000,54,0],trip:['pull-out'],speed:3};
  const [front,rear]=transitFootprints(state,{length:18,width:2.55,joint:true},project);
  assert.equal(front.z,0);
  assert.ok(rear.z>1.3);
  assert.ok(rear.dz<-.3);
});

test('a waiting car keeps the bus turn clear when the safe space is beyond its red line',()=>{
  const length=41, crossX=32, xy=m=>[25+crossX/65000,54+(m-30)/111132,Math.PI/2];
  const lane={from:1,to:2,length,junctionInset:6,offsetM:0,signal:{},next:[],
    parts:[{x:0,z:0,dx:1,dz:0,length,at:0}]};
  const shape=[xy(0),xy(60)].map(([lon,lat],i)=>[lon,lat,60*i]);
  const trip=['turning-bus','T','bus','Terminal',0];
  const road={xyAt:xy,offsetAt:()=>0},cross={from:2,to:3};
  const index={data:{patterns:[{shape:'turn'}],shapes:{turn:shape}},body:()=>({length:12,width:2.55}),
    roadFor:()=>({road,alignment:()=>({lane:cross})})};
  const net={project,raw:{bbox:[24.99,53.99,25.01,54.01]}};
  const front=length-staticTransitSetback(net,index,[trip])(lane);
  assert.ok(front<crossX-1.275 && front>crossX-3, 'front bumper stops upstream of the swept bus body');
});

test('shipped setbacks answer like the calculation, zero for lanes the file leaves out',()=>{
  const length=41, crossX=32, xy=m=>[25+crossX/65000,54+(m-30)/111132,Math.PI/2];
  const lane={id:'a',from:1,to:2,length,junctionInset:6,offsetM:0,signal:{},next:[],
    parts:[{x:0,z:0,dx:1,dz:0,length,at:0}]};
  const other={id:'b',from:4,to:5,length:30,junctionInset:6,offsetM:0,next:[],controls:[],
    parts:[{x:0,z:100,dx:1,dz:0,length:30,at:0}]};
  const shape=[xy(0),xy(60)].map(([lon,lat],i)=>[lon,lat,60*i]);
  const index={data:{patterns:[{shape:'turn'}],shapes:{turn:shape}},body:()=>({length:12,width:2.55}),
    roadFor:()=>({road:{xyAt:xy,offsetAt:()=>0},alignment:()=>({lane:{from:2,to:3}})})};
  const net={project,raw:{bbox:[24.99,53.99,25.01,54.01]},lanes:new Map([['a',lane],['b',other]])};
  const computed=staticTransitSetback(net,index,[['turning-bus','T','bus','Terminal',0]]);
  assert.deepEqual(setbackLanes(net),[lane,other]);
  const file={lanes:setbackLanes(net).map(l=>[l.id,computed(l)]).filter(([,m])=>m>0)};
  assert.equal(file.lanes.length,1);
  const shipped=shippedTransitSetback(file);
  for(const l of [lane,other])assert.equal(shipped(l),computed(l));
  assert.equal(typeof SETBACK_VERSION,'number');
});
