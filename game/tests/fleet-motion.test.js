import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runningGear,initialDrive,advanceDrive,lap} from '../src/fleet-motion.js';
const fleet=JSON.parse(readFileSync(new URL('../../configs/vilnius-vehicle-fleet.json',import.meta.url)));
for(const m of fleet.models)for(const turn of [-1,1])test(m.name+' completes '+(turn===1?'right':'left')+' turns',()=>{
  const gear=runningGear(m),s=initialDrive();
  let bend=0,braked=false,lastRear;
  for(let i=0;i<6000;i++){
    const prev=s.speed;
    advanceDrive(s,gear,1/120,turn);
    assert.ok(s.speed>=0 && s.speed<=5.001 && Math.abs(s.speed-prev)<.04);
    braked||=s.braking;
    if(m.joint){
      const x=s.x-gear.hitch*Math.cos(s.yaw)-gear.drawbar*Math.cos(s.tailYaw);
      const z=s.z-gear.hitch*Math.sin(s.yaw)-gear.drawbar*Math.sin(s.tailYaw);
      if(lastRear){
        const lateral=-(x-lastRear.x)*Math.sin(s.tailYaw)+(z-lastRear.z)*Math.cos(s.tailYaw);
        assert.ok(Math.abs(lateral)<.0006,'Rear axle rolls without lateral sliding');
      }
      lastRear={x,z};bend=Math.max(bend,Math.abs(s.yaw-s.tailYaw));
    }
  }
  assert.ok(Math.abs(s.distance-lap)<.00001 && Math.hypot(s.x,s.z)<.001);
  assert.ok(braked && s.speed===0);
  if(m.joint)assert.ok(bend>.20 && bend<.9);
});
