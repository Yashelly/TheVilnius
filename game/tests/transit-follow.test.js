import test from 'node:test';
import assert from 'node:assert/strict';
import {serviceIndex} from '../src/transit-service.js';
import {followIndex} from '../src/transit-follow.js';
import {terminalBend,transitFootprints} from '../src/transit-footprints.js';

// A straight street east from A to B (about 1290 m) and back, and a stop C 500 m north of B (a deadhead away).
const lat = 54.68, east = (m, n = 0) => [25.28 + m / (111320 * Math.cos(lat * Math.PI / 180)), lat + n / 111132];
const line = (from, to) => [[...east(from), 0], [...east(to), Math.abs(to - from)]];
const C = east(1290, 500);
const data = {
  date: '2026-12-04',
  stops: {A: ['A', ...east(0)], B: ['B', ...east(1290)], C: ['C', ...C]},
  shapes: {ab: line(0, 1290), ba: line(1290, 0), cb: [[...C, 0], [...east(1290), 500], [...east(0), 1790]]},
  patterns: [{shape: 'ab', stops: ['A', 'B'], matches: [[0, 0], [1290, 0]]},
    {shape: 'ba', stops: ['B', 'A'], matches: [[0, 0], [1290, 0]]},
    {shape: 'cb', stops: ['C', 'A'], matches: [[0, 0], [1790, 0]]}],
  trips: [],
};
const t0 = 8 * 3600, trip = (id, pattern, depart, arrive, block) => [id, '1', 'bus', 'x', pattern, [depart, depart, arrive, arrive], ...(block == null ? [] : [block])];

function make(trips, options, fixture = data) {
  const raw = serviceIndex({...fixture, trips}, null, []);
  return {raw, index: followIndex(raw, options)};
}

test('two trips on one timetable follow one another a body length plus the gap apart', () => {
  const {index} = make([trip('t1', 0, t0, t0 + 200), trip('t2', 0, t0, t0 + 200)]);
  for (let t = t0 - 5; t < t0 + 60; t++) index.active(t);
  const a = index.state(index.byId.get('t1'), t0 + 60), b = index.state(index.byId.get('t2'), t0 + 60);
  assert.ok(a.meter - b.meter >= 14 + a.speed*.8 - 1e-6, `${a.meter} ${b.meter}`);
  // The leader by the tie-break (smaller id) keeps its timetable position.
  const alone = serviceIndex({...data, trips: [trip('t1', 0, t0, t0 + 200)]}, null, []);
  assert.ok(Math.abs(a.meter - alone.state(alone.byId.get('t1'), t0 + 60).meter) < 1e-6);
});

test('a follower is never shown further back than the timetable had it 45 seconds earlier', () => {
  // t1 departs at t0 but its timetable crawls (1290 m in 3000 s); t2 runs the same street fast behind it.
  const trips = [trip('t1', 0, t0, t0 + 3000), trip('t2', 0, t0 + 10, t0 + 140)];
  const {raw, index} = make(trips);
  for (let t = t0; t < t0 + 140; t++) {
    index.active(t);
    const s = index.state(index.byId.get('t2'), t), floor = raw.state(index.byId.get('t2'), t - 45)?.meter ?? -Infinity;
    if (s) assert.ok(s.meter >= floor - 1e-6, `t ${t}: ${s.meter} < ${floor}`);
  }
});

test('a block keeps its vehicle at the terminal between trips; first trip appears, last trip goes', () => {
  // Block 7: A->B 08:00-08:02, then B->A departing 08:10.
  const trips = [trip('x1', 0, t0, t0 + 120, 7), trip('x2', 1, t0 + 600, t0 + 720, 7)];
  const {index} = make(trips);
  const shownAt = t => index.active(t).map(x => x[0]);
  assert.deepEqual(shownAt(t0 - 30), []);                 // from the depot: shown from its first stop on
  assert.deepEqual(shownAt(t0 + 1), ['x1']);
  const slot = (shownAt(t0 + 300), index.state(index.byId.get('x1'), t0 + 300));
  assert.equal(slot.layover, 'slot');
  assert.equal(slot.nextTrip, 'x2');
  assert.ok(slot.meter <= 1290 - 6 + 1e-6);               // laid back along its own arriving shape
  assert.equal(slot.speed, 0);
  // It drives to the first stop (x2 departs on arrival here: its timetable has no dwell at A) and is x2 from then.
  assert.deepEqual(shownAt(t0 + 595), ['x1']);
  assert.equal(index.state(index.byId.get('x1'), t0 + 595).layover, 'drive');
  assert.deepEqual(shownAt(t0 + 601), ['x2']);
  assert.deepEqual(shownAt(t0 + 730), []);                // to the depot on arrival
});

test('a long deadhead follows its baked link and retains one physical vehicle', () => {
  // Block 3: A->B, then C->A where C is 500 m from B.
  const trips = [trip('d1', 0, t0, t0 + 120, 3), trip('d2', 2, t0 + 600, t0 + 900, 3)];
  const {index} = make(trips, {recordEvents: true, joins: {'0:2': [east(1390),east(1390,500)]}});
  let last, maxEast = 0;
  for (let t = t0 - 20; t < t0 + 610; t++) {
    const shown = index.active(t).filter(x => index.state(x, t)).map(x => x[0]);
    if (t < t0 + 121) continue;
    assert.equal(shown.length, 1);
    const xy = index.state(index.byId.get(shown[0]), t).xy;
    if (last) assert.ok(Math.hypot((xy[0]-last[0])*64500,(xy[1]-last[1])*111132)<17);
    maxEast = Math.max(maxEast, xy[0]);
    last = xy;
  }
  const kinds = index.follow.events.filter(e => e[1] > t0 + 200).map(e => e[0]);
  assert.deepEqual(kinds, []);
  assert.ok(maxEast > east(1380)[0]);
});

test('zero dwell changes trip identity without a block position jump or double', () => {
  const change = {...data, shapes:{...data.shapes, other:line(1340,0)},
    patterns:[...data.patterns,{shape:'other',stops:['B','A'],matches:[[0,0],[1340,0]]}]};
  const {index} = make([trip('i',0,t0,t0+150,0),trip('o',3,t0+150,t0+350,0)],{warmUp:false},change);
  let previous;
  for(let t=t0+146;t<t0+160;t+=.25){
    const hits=index.active(t).map(trip=>index.state(trip,t)).filter(Boolean);
    assert.equal(hits.length,1);
    const xy=hits[0].xy;
    if(previous)assert.ok(Math.hypot((xy[0]-previous[0])*64500,(xy[1]-previous[1])*111132)<5);
    previous=xy;
  }
});

test('the same seek gives the same positions, whatever came before', () => {
  const trips = [trip('t1', 0, t0, t0 + 200, 1), trip('t2', 0, t0, t0 + 200, 2), trip('t3', 0, t0 + 20, t0 + 180, 3),
    trip('t4', 1, t0 + 400, t0 + 600, 1), trip('t5', 1, t0 + 420, t0 + 600, 2)];
  const a = make(trips).index, b = make(trips).index;
  for (let t = t0 - 100; t < t0 + 500; t += 7) b.active(t);   // b has a history; a seeks directly
  const at = t0 + 150.25;
  const shown = index => index.active(at).map(x => [x[0], index.state(x, at).meter.toFixed(6)]);
  assert.deepEqual(shown(a), shown(b));
});

test('without the flag the timetable index is untouched', () => {
  const trips = [trip('t1', 0, t0, t0 + 200), trip('t2', 0, t0, t0 + 200)];
  const raw = serviceIndex({...data, trips}, null, []);
  const wrapped = followIndex(raw);
  assert.notEqual(wrapped.active, raw.active);
  // The raw index still gives the timetable: both trips at the same metre.
  assert.equal(raw.state(raw.byId.get('t1'), t0 + 60).meter, raw.state(raw.byId.get('t2'), t0 + 60).meter);
});

test('trips without a block (no seventh field) appear at their first stop and go on arrival', () => {
  const at = (t0 + 30) * 1, trips = [[...trip('n1', 0, t0, t0 + 200)].slice(0, 5).concat([[t0 - 120, t0, t0 + 200, t0 + 260]])];
  const {index} = make(trips);
  const shown = t => index.active(t).filter(x => index.state(x, t)).map(x => x[0]);
  assert.deepEqual(shown(t0 - 60), []);          // dwelling at its first stop, more than 15 s before departure
  assert.deepEqual(shown(t0 - 10), ['n1']);
  assert.deepEqual(shown(at), ['n1']);
  assert.deepEqual(shown(t0 + 230), []);         // dwelling at its last stop: gone
  assert.equal(index.follow.blocks, 0);
});

// A through route shares the last stretch of A–B, but neither end of it serves B's terminal.
const passing = {
  ...data,
  stops: {...data.stops, P: ['P', ...east(900)], Q: ['Q', ...east(1600)]},
  shapes: {...data.shapes, pq: [900, 1100, 1200, 1300, 1400, 1600].map(m => [...east(m), m - 900])},
  patterns: [...data.patterns, {shape: 'pq', stops: ['P', 'Q'], matches: [[0, 0], [700, 0]]}],
};
const twoLayovers = [trip('x1', 0, t0, t0 + 120, 1), trip('x2', 1, t0 + 600, t0 + 720, 1),
  trip('y1', 0, t0, t0 + 130, 2), trip('y2', 1, t0 + 640, t0 + 760, 2)];

function atTerminal(index, time = t0 + 300) {
  return index.active(time).map(trip => index.state(trip, time)).filter(state => state?.layover === 'slot');
}

test('terminal accepts a bay only for a certified centre and whole vehicle length', () => {
  const proof = {ab: [[1283, 1285, 12], [1269, 1271, 11]]};
  const {index} = make(twoLayovers, {warmUp: false}, {...passing, terminalBays: proof});
  const slots = atTerminal(index);
  assert.deepEqual(slots.map(s => s.trip[0]), ['x1', 'y1']);
  assert.deepEqual(slots.map(s => s.offset), [1.75 + 2.8, 1.75]);
  assert.equal(index.follow.stats.hiddenSlots, 0);
});

test('missing or unusable bay evidence leaves a visible in-lane terminal queue', () => {
  for (const terminalBays of [undefined, {ba: [[1283, 1285, 12]]}, {ab: [[0, 1, 12], [1283, 1285, null]]}]) {
    const {index} = make(twoLayovers, {warmUp: false, roomMetres: 0, cap: 1}, {...passing, terminalBays});
    const slots = atTerminal(index);
    assert.deepEqual(slots.map(s => s.trip[0]), ['x1', 'y1']);
    assert.deepEqual(slots.map(s => s.offset), [1.75, 1.75]);
    assert.ok(slots[0].meter - slots[1].meter >= 14);
    assert.ok(index.follow.stats.queued > 0);
    assert.equal(index.follow.stats.hiddenSlots, 0);
  }
});

test('a configured crossing yields without reversing, dropping a trip, or exceeding its timetable budget', () => {
  const crossing = {
    ...data,
    stops: {...data.stops, S: ['S', ...east(645, -645)], N: ['N', ...east(645, 645)]},
    shapes: {...data.shapes, sn: [[...east(645, -645), 0], [...east(645, 645), 1290]]},
    patterns: [...data.patterns, {shape: 'sn', stops: ['S', 'N'], matches: [[0, 0], [1290, 0]]}],
  };
  const trips = [trip('east', 0, t0, t0 + 200), trip('north', 3, t0, t0 + 200)];
  const {index} = make(trips, {warmUp: false}, {...crossing, crossingYields: [[['ab', 642, 648], ['sn', 642, 648]]]});
  const {index: baseline, raw} = make(trips, {warmUp: false}, crossing);
  function overlap(a, b) {
    const [ax, az] = index.follow.xz(...a.xy), [bx, bz] = index.follow.xz(...b.xy);
    return Math.abs(ax - bx) < 7.275 && Math.abs(az - bz) < 7.275;
  }
  let baselineOverlaps = 0;
  const previous = new Map();
  for (let t = t0 + 90; t < t0 + 115; t += .25) {
    const before = baseline.active(t).map(trip => baseline.state(trip, t));
    const after = index.active(t).map(trip => index.state(trip, t));
    assert.equal(after.length, 2);
    assert.ok(after.every(Boolean));
    if (overlap(...before)) baselineOverlaps++;
    assert.equal(overlap(...after), false, `vehicle bodies cross at t0+${t - t0}`);
    for (const state of after) {
      const floor = raw.state(state.trip, t - 45).meter;
      assert.ok(state.meter >= floor - 1e-6);
      assert.ok(state.meter >= (previous.get(state.trip[0]) ?? 0));
      previous.set(state.trip[0], state.meter);
    }
  }
  assert.ok(baselineOverlaps > 0);
  assert.ok(index.follow.stats.crossingHolds > 0);
  assert.ok([...previous.values()].every(metre => metre > 660), 'both vehicles cleared the crossing');
});

test('one-way queue is reserved on approach, clear of the running lane, with a gradual lane change', () => {
  const approach = {approaches:{0:[[1250,18,-1.55]]}};
  const {index} = make(twoLayovers, {warmUp:false, terminalSpaces:approach});
  let previous, observed=false;
  for(let t=t0+75;t<t0+170;t++){
    index.active(t);
    const st=index.state(index.byId.get('x1'),t);
    assert.ok(st);
    if(previous) assert.ok(Math.abs(st.offset-previous.offset)<1.9);
    if(st.offset<1.6 && st.offset>-1.5)observed=true;
    previous=st;
  }
  assert.ok(observed);
  const slots=atTerminal(index);
  assert.equal(slots.length,2);
  assert.equal(slots[0].offset,-1.55);
  assert.equal(slots[0].meter,1250);
  assert.equal(slots[1].offset,1.75);
  assert.equal(index.follow.stats.hiddenSlots,0);
});

test('bad lane evidence and short or impossible spaces cannot move a bus into another lane', () => {
  for(const rows of [null, [], [[1250,11,-1.55]], [[1250,18,3]], [[-10,18,-1.55]],
    [[1295,18,-1.55]], [[1250,Infinity,-1.55]], [null], [[1250,18]]]){
    const {index}=make(twoLayovers,{warmUp:false,terminalSpaces:{approaches:{0:rows}}});
    const slots=atTerminal(index);
    assert.deepEqual(slots.map(st=>st.offset),[1.75,1.75]);
  }
});

test('a reviewed loop continues forward after the last stop and ends at the next boarding point', () => {
  const turn = [[...east(1290),0],[...east(1490),200],[...east(1490,500),700],[...C,900]];
  const terminalSpaces = {approaches:{}, loops:{'0:2':{path:turn,spaces:[[120,12]]}}};
  const trips = [trip('loop',0,t0,t0+120,7),trip('return',2,t0+600,t0+850,7)];
  const {index} = make(trips,{warmUp:false,terminalSpaces});
  let previous, parked=false;
  for(let t=t0+117;t<=t0+601;t++){
    const active=index.active(t).map(trip=>index.state(trip,t)).filter(Boolean);
    assert.equal(active.length,1);
    const st=active[0];
    if(st.layover==='slot'){
      assert.deepEqual(st.xy.slice(0,2),east(1410));
      assert.equal(st.offset,0);
      parked=true;
    }
    if(previous)assert.ok(Math.hypot((st.xy[0]-previous[0])*64500,(st.xy[1]-previous[1])*111132)<17);
    previous=st.xy;
  }
  assert.ok(parked);
});

test('a junction inside the approach excludes both a proposed place and a fallback queue spot', () => {
  const terminalSpaces={approaches:{0:[[1284,12,-1.55]]},
    noWait:{B:[...east(1278,-4),...east(1290,4)]}};
  const {index}=make(twoLayovers,{terminalSpaces,warmUp:false});
  const slots=atTerminal(index);
  assert.equal(slots.length,2);
  assert.ok(slots.every(s=>s.meter+6<=1278));
});

test('transfers to simultaneous departures leave the stand separately and keep the published start', () => {
  const trips = [trip('first',0,t0,t0+120,1),trip('second',0,t0+30,t0+150,2),
    trip('a',2,t0+600,t0+780,1),trip('b',2,t0+600,t0+780,2)];
  const opts = {terminalSpaces:{approaches:{}},warmUp:false,sliceMs:0};
  const {index} = make(trips,opts);
  const started = new Map();
  for (let t=t0+440; t<t0+600; t++) {
    index.active(t);
    for (const id of ['first','second']) {
      const state = index.state(index.byId.get(id),t);
      assert.ok(state?.xy);
      if (state.layover==='drive' && !started.has(id)) started.set(id,t);
    }
  }
  assert.ok(started.get('first')+5<started.get('second'));
  assert.deepEqual(index.active(t0+600).map(t=>t[0]), ['a','b']);
  for (const id of ['a','b']) assert.equal(index.state(index.byId.get(id),t0+600).meter,0);
});

test('a pressed leader gains at most eight seconds before a reviewed crossing and never reverses', () => {
  const trips = [trip('slow',0,t0,t0+400),trip('fast',0,t0+15,t0+215)];
  const {raw,index} = make(trips, {terminalSpaces:{approaches:{}},warmUp:false,sliceMs:0,
    crossingYields:[[['ab',435,450],['ba',840,855]]]});
  let previous=0, gain=0;
  for (let t=t0; t<t0+210; t++) {
    index.active(t);
    const m=index.state(trips[0],t).meter;
    assert.ok(m>=previous && m<=raw.state(trips[0],t+8).meter+.001);
    gain=Math.max(gain,m-raw.state(trips[0],t).meter);
    previous=m;
  }
  assert.ok(gain>1);
});

test('terminal queues stay on their chosen route and roll up only after the leader leaves', () => {
  const turn = [[...east(1290),0],[...east(1490),200],[...east(1490,500),700],[...C,900]];
  const other = [[...east(1290),0],[...east(1450),160],[...east(1450,500),660],[...C,820]];
  const terminalSpaces = {approaches:{}, loops:{'0:2':{
    path:turn,access:[100,750],spaces:[[500,12],[470,12]],
    alternatives:[{path:other,access:[100,710],spaces:[[410,12]]}],
  }}};
  const trips = [trip('one',0,t0,t0+120,1),trip('two',0,t0+60,t0+180,2),
    trip('three',0,t0+120,t0+240,3),trip('out1',2,t0+600,t0+830,1),
    trip('out2',2,t0+840,t0+1080,2),trip('out3',2,t0+900,t0+1100,3)];
  const {index} = make(trips,{warmUp:false,terminalSpaces});
  let previous, advanced=false;
  for(let t=t0+100;t<t0+650;t++){
    index.active(t);
    if(t===t0+400){
      const alternate=index.state(index.byId.get('two'),t);
      assert.equal(alternate.shape, other);
      assert.equal(alternate.meter,410);
    }
    if(t<t0+400)continue;
    const state=index.state(index.byId.get('three'),t);
    assert.equal(state.shape, turn);
    if(t<t0+600) assert.equal(state.meter,470);
    if(previous!=null){
      assert.ok(state.meter>=previous && state.meter<=previous+2);
      if(state.meter>previous)advanced=true;
    }
    previous=state.meter;
  }
  assert.ok(advanced);
  assert.equal(previous,500);
});

test('each section of an articulated turn follows its span without exceeding the hinge limit', () => {
  const corner = m => m<=0 ? east(m) : east(0,m);
  const centre = [...east(0),0];
  const bend=terminalBend(centre,corner,0,18,true);
  assert.ok(centre[2]>0 && centre[2]<Math.PI/2);
  assert.ok(Math.abs(bend+.7)<1e-8);
  const straight = [...east(0),1];
  assert.equal(terminalBend(straight,m=>east(m),0,18,true),0);
  assert.ok(Math.abs(straight[2])<1e-8);
  const rigid = [...east(0),0];
  assert.equal(terminalBend(rigid,corner,0,12,false),0);
  assert.ok(Math.abs(rigid[2]-Math.PI/4)<.003);
  const state={xy:centre, meter:10, trip:['bus'], shape:line(-10,10), turnBend:bend, offset:0};
  const spec={length:18,width:2.55,joint:true};
  const parts=transitFootprints(state,spec,()=>[0,0]);
  assert.ok(Math.abs(parts[1].dx-Math.cos(centre[2]+bend))<1e-8);
});

test('recovering from a car queue never teleports to the shorter normal delay floor',()=>{
  const bus=trip('deferred',0,t0,t0+180);
  const {index}=make([bus],{warmUp:false,terminalSpaces:{approaches:{}},carBudget:240,
    externalAhead:(e,t)=>t<t0+80 ? {ahead:0,length:5} : null});
  for(let t=t0;t<t0+80;t++)index.active(t);
  const last=index.state(bus,t0+79),next=index.state(bus,t0+80);
  assert.ok(last.meter<1);
  assert.ok(next.meter>last.meter && next.meter<=last.meter+16);
});
