import test from 'node:test';
import assert from 'node:assert/strict';
import {compileLaneSequences,laneSequenceMismatch,laneSequenceState} from '../src/transit-lane-path-v2.js';
import {shapeHash} from '../src/transit-lane-path.js';
import {createTrafficState} from '../src/traffic-sim.js';
import {createTrafficFrames} from '../src/traffic-frames.js';
import {pointAlong,serviceIndex,transitStateWithTraffic} from '../src/transit-service.js';
import {buildNetwork} from '../src/traffic-network.js';

const xy = (x, z) => [x / 111320, -z / 111132];
const profile = {weekly: Array.from({length: 7}, () => Array(24).fill(.25))};
const date = '2026-12-13';
const model = {length: 12, width: 2.55};
const lane = (id, from, to, start, end, offsetM = 0) => ({
  id, way: 1, from, to, lengthM: end - start, coordinates: [xy(start, 0), xy(end, 0)], speedKph: 50,
  direction: 'forward', highway: 'primary', offsetM,
});
function fixture() {
  const shape = [[...xy(0, 0), 0], [...xy(300, 0), 300]];
  const lanes = [lane('a', 1, 2, 0, 120, 4), lane('b', 1, 2, 0, 120, 8),
    lane('c', 3, 4, 150, 300, 8), lane('d', 5, 6, 215, 300, 8)];
  const raw = {version: 1, bbox: [-.03, -.002, .03, .002], lanes, crossings: [], controls: [],
    movements: lanes.slice(1).map((l, i) => ({from: lanes[i].id, to: l.id, turn: 'through'}))};
  const net = buildNetwork(raw, profile, date);
  const inputs = {network: {file: 'network.json', sha256: 'abc'}, timetable: 'timetable.json'};
  const file = {version: 2, network: inputs.network, timetable: inputs.timetable,
    lanes: Object.fromEntries(lanes.map(l => [l.id, {lengthM: l.lengthM}])),
    connectors: [{id: 'bc', from: 'b', to: 'c', points: [[...xy(120, 8), 0], [...xy(150, 8), 30]]}],
    laneSequences: {s: {shapeHash: shapeHash(shape), stops: [{shapeM: 60, lane: 'a', standM: 60}], pieces: [
      ['lane', 'a', null, 50, 60, 50, 60],
      ['lane', 'a', null, 60, 90, 60, 90],
      ['change', 'a', 'b', 90, 110, 90, 110, 'estimated', 'right'],
      ['lane', 'b', null, 110, 120, 110, 120],
      ['conn', 'bc', null, 0, 30, 120, 150],
      ['lane', 'c', null, 0, 25, 150, 175],
      ['off', null, null, null, null, 175, 215],
      ['lane', 'd', null, 0, 25, 215, 240],
      ['join', 'd', 'c', null, null, 240, 250],
      ['lane', 'c', null, 100, 145, 250, 295],
    ]}}};
  const trip = ['t', '7', 'bus', 'End', 0, [0, 5, 60, 65, 150, 155]];
  const timetable = {version: 1, date, shapes: {s: shape}, trips: [trip], stops: {a: ['A', ...xy(0, 0)],
    b: ['B', ...xy(60, 0)], c: ['C', ...xy(300, 0)]},
    patterns: [{shape: 's', stops: ['a', 'b', 'c'], matches: [[0, 0], [60, 0], [300, 0]]}]};
  return {shape, raw, net, inputs, file, trip, timetable};
}

const projectZ = lat => -lat * 111132;
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-5, a + ' versus ' + b);

test('v2 requires the shipped timetable filename, network filename and SHA, and exact shape geometry', () => {
  const {shape, net, inputs, file} = fixture();
  assert.equal(laneSequenceMismatch(file, inputs), null);
  const cases = [
    {...inputs, timetable: 'stale.json'},
    {...inputs, network: {...inputs.network, file: 'stale.json'}},
    {...inputs, network: {...inputs.network, sha256: 'stale'}},
  ];
  for (const input of cases) assert.equal(compileLaneSequences(file, net, input).pathFor('s', shape), null);
  const staleShape = [[...xy(1, 0), 0], shape[1]];
  assert.equal(compileLaneSequences(file, net, inputs).pathFor('s', staleShape), null);
});

test('the v2 path uses the baked shape metres and preserves the exact stop, change and connector', () => {
  const {shape, net, inputs, file} = fixture();
  const path = compileLaneSequences(file, net, inputs).pathFor('s', shape);
  assert.deepEqual(path.xyAt(40), pointAlong(shape, 40, 1.75));
  assert.deepEqual(path.xyAt(195), pointAlong(shape, 195, 1.75));
  close(projectZ(path.xyAt(60)[1]), 4);
  close(projectZ(path.xyAt(100)[1]), 6);
  close(projectZ(path.xyAt(135)[1]), 8);
  assert.equal(path.pathAt(60).lane.id, 'a');
  assert.equal(path.pathAt(100).indicator, 'right');
  assert.equal(path.pathAt(135).kind, 'conn');
  assert.equal(path.pathAt(245).kind, 'join');
  for (const m of [50, 60, 90, 110, 120, 150, 175, 215, 240, 250, 295]) {
    const a = net.project(path.xyAt(m - .001)), b = net.project(path.xyAt(m + .001));
    assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1]) < .02, 'continuous position at ' + m);
  }
});

test('the bubble draws and reserves the same lane path, including during camera moves', () => {
  const {raw, inputs, file, trip, timetable} = fixture();
  const opt = {limits: {carBubble: true, transitFollow: true, bubbleBusHeld: false},
    junctions: file, laneSequenceInputs: inputs};
  const state = createTrafficState(raw, profile, date, null, null, opt);
  const bare = serviceIndex(timetable, null, [model]);
  state.attachService(timetable, [model]);
  state.setBubble(xy(100, 0));
  const shown = transitStateWithTraffic(bare, trip, 95, state);
  const row = state.drivers.transitStates().get('t');
  assert.deepEqual(shown.xy, row.st.xy);
  assert.ok(row.st.xyAt, 'the worker uses the same path for the full body');
  const ahead = state.drivers.transitStates().get('t').st.xyAt(shown.meter + 4);
  close(projectZ(ahead[1]), projectZ(shown.xyAt(shown.meter + 4)[1]));
  state.setBubble(xy(900, 0));
  assert.deepEqual(transitStateWithTraffic(bare, trip, 95, state).xy, shown.xy);
  assert.equal(state.runsTrip('t'), false, 'the timetable remains authoritative for the roster');
  const off = createTrafficState(raw, profile, date, null, null, {junctions: file, laneSequenceInputs: inputs});
  assert.equal(off.bubbleLanePaths, null);
  assert.deepEqual(transitStateWithTraffic(bare, trip, 95, off).xy, bare.state(trip, 95).xy);
  const atStop = laneSequenceState(state.bubbleLanePaths, timetable, trip, bare.state(trip, 62));
  assert.equal(atStop.meter, 60);
  close(projectZ(atStop.xy[1]), 4);
});

test('worker snapshots interpolate the timetable metre only in the experimental mode', () => {
  const {net} = fixture();
  for (const bubbleTransit of [false, true]) {
    const frames = createTrafficFrames(net, {bubbleTransit});
    frames.receive({time: 10, generation: 1, cars: new Float64Array(0), names: [[1, 't']],
      transit: Float64Array.of(1, 24, 53, Math.PI-.2, 20, 0, 2, 0, 0)});
    frames.receive({time: 10.5, generation: 1, cars: new Float64Array(0), names: [],
      transit: Float64Array.of(1, 26, 55, .2-Math.PI, 22, 0, 4, 0, 0)});
    frames.advance(10.25);
    const pose = frames.transitPose('t', 10.25);
    assert.equal(pose?.meter, bubbleTransit ? 21 : undefined);
    assert.equal(pose?.speed, bubbleTransit ? 3 : undefined);
    if(bubbleTransit){
      assert.deepEqual(pose.xy.slice(0,2),[25,54]);
      close(pose.xy[2],Math.PI);
      const slot={xy:[25,53,0],meter:120,layover:'slot'};
      const moved=laneSequenceState(null,null,null,slot,pose);
      assert.equal(moved.meter,21);
      assert.deepEqual(moved.xy,pose.xy);
      assert.notEqual(moved.xy,pose.xy);
    }else assert.equal(pose?.xy,undefined);
  }
});

test('a scene loads v2 only behind the bubble flags and verifies the downloaded network bytes', async () => {
  const {createHash} = await import('node:crypto');
  const {loadTrafficState} = await import('../src/traffic-sim.js');
  const {raw, file, inputs} = fixture();
  const bytes = JSON.stringify(raw), hash = createHash('sha256').update(bytes).digest('hex');
  const base = 'https://test.invalid/';
  const good = {...inputs.network, version: 1, sha256: hash};
  const bad = {...good, file: 'stale.json', sha256: 'a'.repeat(64)};
  const originalFetch = globalThis.fetch, originalLocation = globalThis.location;
  let fetched = [];
  globalThis.fetch = async url => {
    const name = new URL(url).pathname.slice(1);
    fetched.push(name);
    if (name === 'lane.json') return new Response(JSON.stringify({...file, network: good}));
    if (name === 'bad-lane.json') return new Response(JSON.stringify({...file, network: bad}));
    return new Response(bytes);
  };
  const scene = ref => ({trafficNetwork: ref, liveTransit: {file: inputs.timetable}, roadTraffic: profile, clock: {date},
    transitJunctions: {version: 2, sha256:createHash('sha256').update(JSON.stringify({...file,network:ref})).digest('hex'), file: ref === good ? 'lane.json' : 'bad-lane.json'}});
  try {
    globalThis.location = new URL(base + '?shots=1');
    assert.equal((await loadTrafficState(scene(good), base)).bubbleLanePaths, null);
    assert.deepEqual(fetched, ['network.json']);
    globalThis.location = new URL(base + '?shots=1&carBubble=1&transitFollow=1');
    assert.ok((await loadTrafficState(scene(good), base)).bubbleLanePaths);
    const corrupt = scene(good);
    corrupt.transitJunctions.sha256 = 'f'.repeat(64);
    assert.equal((await loadTrafficState(corrupt, base)).bubbleLanePaths, null);
    const stale = await loadTrafficState(scene(bad), base);
    assert.equal(stale.bubbleLanePaths, null);
    assert.equal(stale.setBubble, null);
  } finally {
    globalThis.fetch = originalFetch;
    if (originalLocation === undefined) delete globalThis.location; else globalThis.location = originalLocation;
  }
});

test('lane metres are spread between stops, with a timetable fallback for unsafe windows',()=>{
  const {shape,net,inputs,file}=fixture(), s=file.laneSequences.s;
  s.pieces[1][6]=80;
  s.pieces[2][5]=80;
  let path=compileLaneSequences(file,net,inputs).pathFor('s',shape);
  assert.equal(path.timing.fallback,0);
  close(projectZ(path.xyAt(60)[1]),4);
  close(projectZ(path.xyAt(100)[1]),6);
  s.pieces[1][6]=70;
  s.pieces[2][5]=70;
  path=compileLaneSequences(file,net,inputs).pathFor('s',shape);
  assert.equal(path.timing.fallback,1);
  assert.equal(path.pathAt(100).kind,'timetable');
  assert.equal(path.pathAt(60).lane.id,'a');
  close(projectZ(path.xyAt(60)[1]),4);
  for(const delta of [-.001,.001])assert.ok(Math.abs(projectZ(path.xyAt(60+delta)[1])-4)<.02);
});

test('forecast at an unbound call recovers the shape without poisoning later lookups',()=>{
  const {shape,net,inputs,file,trip,timetable}=fixture();
  const paths=compileLaneSequences(file,net,inputs);
  const state={xy:pointAlong(shape,60),meter:60,speed:1};
  const moved=laneSequenceState(paths,timetable,trip,state);
  assert.equal(moved.shape,shape);
  assert.equal(moved.alignedLane.id,'a');
  assert.ok(paths.pathFor('s',shape));
});

test('between-trip poses and vehicles outside lane coverage keep their scheduled positions', () => {
  const paths = {pathFor:()=>null};
  const data = {patterns:[{shape:'s'}]},trip=['t','7','bus','E',0];
  const state = {xy:[25,54,0],meter:90,shape:[[25,54,0],[25.01,54,300]]};
  assert.equal(laneSequenceState(paths,data,trip,state,{meter:95}),state);
  for(const layover of ['slot','drive']){
    const scheduled = {...state,layover};
    const reject = {pathFor:()=>assert.fail('stand positions already follow terminal geometry')};
    assert.equal(laneSequenceState(reject,data,trip,scheduled,{meter:95}),scheduled);
  }
});

test('a change across road sections uses distance in space and isolates an unsafe join',()=>{
  const {shape,raw,file,inputs}=fixture();
  const c=raw.lanes.find(l=>l.id==='c');
  Object.assign(c,lane('c',2,3,120,270,4));
  const net=buildNetwork(raw,profile,date);
  const seq=file.laneSequences.s;
  seq.stops=[];
  seq.pieces=[
    ['lane','a',null,0,119,0,119],
    ['change','a','c',119,1,119,121,'estimated','right'],
    ['lane','c',null,1,150,121,270],
  ];
  const compile=()=>compileLaneSequences(file,net,inputs).pathFor('s',shape);
  const path=compile();
  assert.equal(path.timing.fallback,0);
  assert.equal(path.pathAt(120).kind,'change');
  assert.ok(Math.abs(path.xyAt(120)[0]*111320-120)<.1);
  // A larger physical gap cannot be traversed in two metres. Blend just
  // that change back to the schedule and keep the two good lane segments.
  seq.pieces[1][4]=11;
  seq.pieces[2][3]=11;
  const safe=compile();
  assert.equal(safe.pathAt(120).kind,'timetable');
  assert.equal(safe.pathAt(80).lane.id,'a');
  assert.equal(safe.pathAt(180).lane.id,'c');
  for(const m of [119,121])assert.ok(Math.abs(projectZ(safe.xyAt(m+.001)[1])-projectZ(safe.xyAt(m-.001)[1]))<.01);
});

test('an isolated right bend outside the lane slice turns continuously and respects stops on every pattern', () => {
  const {net, file, inputs} = fixture();
  const shape = [[...xy(0,0),0],[...xy(300,0),300],[...xy(360,0),360],[...xy(360,60),420]];
  file.laneSequences.s.shapeHash = shapeHash(shape);
  const routes = compileLaneSequences(file,net,inputs);
  const pattern = {shape:'s',matches:[[0,0],[420,0]]};
  routes.setStops([pattern]);
  const path = routes.pathFor('s',shape);
  let previous = path.xyAt(335);
  for(let i=1;i<=500;i++){
    const pose=path.xyAt(335+i/10);
    const angle=pose[2]-previous[2];
    assert.ok(Math.abs(Math.atan2(Math.sin(angle),Math.cos(angle)))<.03);
    assert.ok(Math.hypot(...net.project(pose).map((v,j)=>v-net.project(previous)[j]))<.15);
    previous=pose;
  }
  assert.deepEqual(path.xyAt(335),pointAlong(shape,335,1.75));
  assert.deepEqual(path.xyAt(385),pointAlong(shape,385,1.75));
  assert.equal(path.pathAt(360).kind,'timetable');
  routes.setStops([pattern,{shape:'s',matches:[[360,0]]}]);
  assert.deepEqual(routes.pathFor('s',shape).xyAt(360),pointAlong(shape,360,1.75));
});
