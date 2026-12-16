import test from 'node:test';
import assert from 'node:assert/strict';
import {interpolateTransitRig,transitFootprints,transitRig} from '../src/transit-footprints.js';

const spec={body:'transit',joint:true,length:18,width:2.55};
const latitude=54.69,longitude=25.28,northScale=111132;
const eastScale=111320*Math.cos(latitude*Math.PI/180);
const project=([lon,lat])=>[(lon-longitude)*eastScale,(latitude-lat)*northScale];
const world=(x,north,yaw)=>[longitude+x/eastScale,latitude+north/northScale,yaw];
const wrap=value=>Math.atan2(Math.sin(value),Math.cos(value));
const state=(path,meter)=>({xyAt:path,xy:path(meter),meter,trip:['vehicle'],speed:3});

function measureAxle(previous,current,previousYaw,currentYaw){
  const [x,z]=project(previous),[X,Z]=project(current);
  const midYaw=previousYaw+wrap(currentYaw-previousYaw)/2;
  return Math.abs(wrap(Math.atan2(z-Z,X-x)-midYaw));
}

test('straight travel keeps the joint, axles and wheels straight in either seek order',()=>{
  const path=m=>world(m,0,0);
  const a=transitRig(state(path,48.01),spec),b=transitRig(state(path,47.99),spec);
  assert.equal(a.bend,0);
  assert.equal(a.steer,0);
  assert.equal(a.poweredAxle[1],a.tailAxle[1]);
  assert.deepEqual(transitRig(state(path,48.01),spec),a);
  assert.ok(Math.abs((project(a.tailAxle)[0]-project(b.tailAxle)[0])-.02)<1e-5);
});

test('both axles roll without lateral slip on ordinary left and right city turns',()=>{
  for(const direction of [-1,1]){
    const radius=18;
    const path=m=>world(radius*Math.sin(m/radius),direction*radius*(1-Math.cos(m/radius)),direction*m/radius);
    let prior=transitRig(state(path,19.5),spec);
    for(let i=196;i<570;i++){
      const rig=transitRig(state(path,i/10),spec);
      assert.ok(direction*rig.steer>0);
      assert.ok(direction*rig.bend<0);
      assert.ok(Math.abs(rig.bend)<.7);
      assert.ok(measureAxle(prior.poweredAxle,rig.poweredAxle,prior.xy[2],rig.xy[2])<.001);
      assert.ok(measureAxle(prior.tailAxle,rig.tailAxle,prior.tailAxle[2],rig.tailAxle[2])<.002);
      prior=rig;
    }
  }
});

test('accepted frame interpolation preserves the hinge and each section footprint',()=>{
  const path=m=>world(18*Math.sin(m/18),18*(1-Math.cos(m/18)),m/18);
  const a=transitRig(state(path,23.5),spec),b=transitRig(state(path,24.5),spec);
  const rig=interpolateTransitRig(a,b,.5);
  const [front,rear]=transitFootprints({...state(path,24),rig},spec,project);
  const [x,z]=project(rig.hinge);
  for(const [section,side] of [[front,-1],[rear,1]]){
    assert.ok(Math.abs(section.x+side*section.dx*section.length/2-x)<.001);
    assert.ok(Math.abs(section.z+side*section.dz*section.length/2-z)<.001);
  }
  assert.ok(Math.abs(Math.hypot(project(rig.tailAxle)[0]-x,project(rig.tailAxle)[1]-z)-rig.gear.drawbar)<.001);
});

test('a lane curve tighter than the articulated body is flagged at the hinge limit',()=>{
  const radius=5;
  const path=m=>world(radius*Math.sin(m/radius),radius*(1-Math.cos(m/radius)),m/radius);
  const rig=transitRig(state(path,20),spec);
  assert.equal(rig.limited,true);
  assert.ok(Math.abs(Math.abs(rig.bend)-.7)<1e-10);
});
