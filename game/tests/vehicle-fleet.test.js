import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {variation} from '../src/vehicle-fleet.js';
const profile=JSON.parse(readFileSync(new URL('../../configs/vilnius-vehicle-fleet.json',import.meta.url)));
test('catalogue and reproducible city paint distribution',()=>{
  assert.equal(new Set(profile.models.map(m=>m.id)).size,20);
  for(const m of profile.models)assert.ok(m.length>m.width && m.height>0);
  const counts=new Map();
  for(let id=0;id<20000;id++){
    const v=variation(profile.palette,id);
    assert.deepEqual(v,variation(profile.palette,id));
    counts.set(v.family,(counts.get(v.family)??0)+1);
  }
  for(const p of profile.palette)assert.ok(Math.abs(counts.get(p.family)/200-p.weight)<1);
});
test('Vilnius liveries distinguish city buses, modern and historic trolleybuses',()=>{
  const models=Object.fromEntries(profile.models.map(m=>[m.id,m]));
  for(const model of profile.models.filter(m=>m.body==='transit')){
    const scheme=profile.liveries[model.livery];
    assert.match(scheme.reference,/^https:/);
    for(const zone of ['body','crown','skirt','glazing','roof'])assert.match(scheme[zone],/^#[0-9a-f]{6}$/i);
  }
  assert.notEqual(models.urbino12.livery,models['32tr'].livery);
  assert.notEqual(models['32tr'].livery,models['14tr'].livery);
  assert.equal(models['14tr'].bodyStyle,'high-floor');
});

test('short bodies stay on configured routes and do not enter the generic draw',async()=>{
  const {selectBody}=await import('../src/transit-service.js');
  const {runningGear}=await import('../src/fleet-motion.js');
  const {transitFootprints}=await import('../src/transit-footprints.js');
  const models=profile.models.filter(m=>m.body==='transit');
  const original=models.filter(m=>!m.estimatedRoutes);
  const day='2026-12-04';
  for(const [route,id,base] of [['89','jest-electric',3.75],['11','citibus',4.435],['88','citibus',4.435]]){
    const body=selectBody(models,['A',route,'bus'],day);
    assert.equal(body.id,id);
    assert.ok(Math.abs(runningGear(body).base-base)<1e-6);
    const parts=transitFootprints({xy:[0,0,0],meter:0,trip:['A']},body,xy=>xy);
    assert.deepEqual(parts.map(p=>[p.length,p.width]),[[body.length,body.width]]);
    assert.equal(selectBody(models,['T',route,'trolleybus'],day).trolley,true);
  }
  for(let i=0;i<200;i++){
    const trip=['other-'+i,'1G','bus'];
    assert.equal(selectBody(models,trip,day),selectBody(original,trip,day));
  }
  const compact={...models.find(m=>m.id==='jest-electric'),estimatedTrips:['mixed']};
  assert.equal(selectBody([...original,compact],['previous-day:mixed','58','bus'],day),compact);
  assert.equal(selectBody(original,['A','89','bus'],day).estimatedRoutes,undefined);
});
