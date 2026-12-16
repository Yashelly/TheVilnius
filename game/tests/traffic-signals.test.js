import assert from 'node:assert/strict';
import test from 'node:test';
import {makeController, matchHead, signalHeadAspect, stageGroups} from '../src/traffic-signals.js';

const lane = (id, dx, dz, x = 0, z = 0) => ({id, load: 3, parts: [{dx, dz, x, z, length: 10}]});
const fixture = (plan, detectors) => {
  const east = lane('east', 1, 0, -10);
  const north = lane('north', 0, -1, 0, 10);
  const walk = {id: 'walk', xy: [0, 0], paths: [east]};
  const controller = makeController({
    id: 'junction', paths: [east, north], crosswalks: [walk], clock: () => ({level: .5}),
    fraction: () => 0, plan, detectors,
  });
  east.signal = north.signal = controller;
  return {controller, east, north, walk};
};

test('actuation extends flowing approaches, gaps out, and serves a requested crossing', () => {
  const detectors = {
    vehicle: (a, t) => a.id === 'east' ? t >= 3 && t <= 19 : t === 6,
    pedestrian: (c, t) => c.id === 'walk' && t === 9,
  };
  const {controller: c, east, north, walk} = fixture(undefined, detectors);
  assert.equal(c.aspect(east, 2), 'red');
  assert.equal(c.aspect(east, 16), 'green');
  assert.equal(c.aspect(north, 16), 'red');
  assert.equal(c.aspect(east, 21), 'amber');
  assert.equal(c.aspect(north, 25), 'red');
  assert.equal(c.walk(walk, 27), 0);
  assert.equal(c.walk(walk, 35), 8 / 9);
  assert.equal(c.walk(walk, 36), null);
  assert.equal(c.aspect(north, 39), 'green');
  assert.equal(c.aspect(north, 46), 'amber');
  for (let t = -120; t < 360; t += .5) {
    const active = lane => ['green', 'amber'].includes(c.aspect(lane, t));
    assert.ok(!(active(east) && active(north)));
    assert.ok(c.walk(walk, t) == null || (!active(east) && !active(north)));
  }
  assert.equal(c.aspect(east, 16), 'green');
});

test('idle directions stay red and an activated direction can operate across frame seeks', () => {
  const detectors = {vehicle: (a, t) => a.id === 'north' && t === 119, pedestrian: () => false};
  const {controller: c, east, north} = fixture(undefined, detectors);
  assert.equal(c.aspect(north, 119), 'red');
  assert.equal(c.aspect(north, 123), 'green');
  assert.equal(c.aspect(north, 119), 'red');
  assert.equal(c.aspect(east, 123), 'red');
});

test('fixed source plans keep clearance and rejecting schema errors prevents conflicting phases', () => {
  const plan = {mode: 'fixed', phases: [
    {approach: 'north', green: 10},
    {walk: ['walk'], seconds: 10},
    {approach: 'east', green: 10},
  ]};
  const {controller: c, east, north, walk} = fixture(plan);
  assert.equal(c.aspect(north, 0), 'green');
  assert.equal(c.aspect(north, 10), 'amber');
  assert.equal(c.aspect(east, 14), 'red');
  assert.equal(c.walk(walk, 18), .2);
  assert.equal(c.aspect(east, 29), 'green');
  assert.throws(() => fixture({mode: 'fixed', phases: [{approach: ['east', 'north'], green: 10}]}));
  assert.throws(() => fixture({mode: 'fixed', phases: [{approach: 'east', green: 10, clearance: 1}]}));
});

test('head matches a single compatible approach bearing and flashing or off applies sign fallback', () => {
  for (const mode of ['off', 'flashing']) {
    const {controller, east, walk} = fixture({mode});
    const head = matchHead({xy: [0, 0], bearing: 270, purpose: 'Vehicle'}, controller, [walk], p => p);
    assert.equal(head.lane, east);
    assert.equal(controller.aspect(east, 0), null);
    assert.equal(signalHeadAspect(head, 0), mode === 'off' ? 'off' : 'amber');
    assert.equal(signalHeadAspect(head, .5), 'off');
    assert.equal(matchHead({xy: [0, 0], purpose: 'Vehicle'}, controller, [walk], p => p), null);
    assert.equal(matchHead({xy: [0, 0], bearing: 0, purpose: 'Vehicle'}, controller, [walk], p => p), null);
  }
});

test('network override keeps mapped priority signs for disabled signals and resolves directional heads', async () => {
  const {buildNetwork} = await import('../src/traffic-network.js');
  const raw = {
    bbox: [25, 54, 25.1, 54.1],
    lanes: [{
      id: 'five', way: 5, from: 6, to: 7, highway: 'primary',
      coordinates: [[25.01, 54.01], [25.02, 54.01]],
    }],
    movements: [],
    controls: [
      {id: 'regulated', kind: 'signal', controller: 'junction', lanes: ['five']},
      {id: 'give-way', kind: 'yield', lanes: ['five']},
      {id: 'head', kind: 'signalHead', control: 'regulated', purpose: 'Vehicle', bearing: 270,
        xy: [25.02, 54.01], lanes: []},
      {id: 'uncertain', kind: 'signalHead', control: 'regulated', purpose: 'Vehicle',
        xy: [25.02, 54.01], lanes: []},
    ],
  };
  const profile = {weekly: Array.from({length: 7}, () => Array(24).fill(.5))};
  raw.signalPlans = {junction: {mode: 'fixed', offsetSeconds: 0, phases: [{approach: 'five', green: 10}]}};
  let net = buildNetwork(raw, profile, '2026-12-04');
  assert.equal(net.lamp(net.lanes.get('five'), 3), 'green');
  assert.equal(net.headAspect('head', 3), 'green');
  assert.equal(net.headAspect('uncertain', 3), null);
  raw.signalPlans = {junction: {mode: 'flashing'}};
  net = buildNetwork(raw, profile, '2026-12-04');
  const approach = net.lanes.get('five');
  assert.equal(net.lamp(approach, 3), null);
  assert.ok(approach.controls.some(control => control.kind === 'yield'));
  assert.equal(net.headAspect('head', 3), 'amber');
});

test('supplied directional detector timestamps replace synthetic arrivals', () => {
  const {controller: c, east, north, walk} = fixture({
    vehicleCalls: {north: [8, 10, 12, 14]},
    pedestrianCalls: {walk: [7]},
  });
  assert.equal(c.aspect(east, 4), 'red');
  assert.equal(c.walk(walk, 7), 0);
  assert.equal(c.aspect(north, 17), 'red');
  assert.equal(c.aspect(north, 19), 'green');
  assert.throws(() => fixture({vehicleCalls: {unknown: [7]}}));
});

test('sustained directional vehicle calls and pedestrian calls keep every active approach live', () => {
  const paths = [lane('east', 1, 0), lane('north', 0, -1), lane('west', -1, 0), lane('south', 0, 1)];
  const walk = {id: 'walk', xy: [0, 0], paths: [paths[0]]};
  const controller = makeController({
    id: 'four-arms', paths, crosswalks: [walk], clock: () => ({level: 1}), fraction: () => 0,
    detectors: {vehicle: () => true, pedestrian: () => true},
  });
  const lastGreen = new Map(paths.map(l => [l.id, 0]));
  let lastWalk = 0;
  for (let t = 0; t < 480; t++) {
    const active = paths.filter(l => ['green', 'amber'].includes(controller.aspect(l, t)));
    assert.ok(active.length <= 1);
    if (controller.walk(walk, t) != null) {
      assert.equal(active.length, 0);
      lastWalk = t;
    }
    for (const l of paths) {
      if (controller.aspect(l, t) === 'green') lastGreen.set(l.id, t);
      assert.ok(t - lastGreen.get(l.id) < 150, l.id + ' starved under sustained calls');
    }
    assert.ok(t - lastWalk < 150);
  }
  for (const t of lastGreen.values()) assert.ok(t > 330);
});

test('night arterial rests green without missing service on quiet minor approaches', () => {
  const paths = [lane('east', 1, 0), lane('north', 0, -1), lane('west', -1, 0), lane('south', 0, 1)];
  const controller = makeController({
    id: 'arterial', paths, crosswalks: [], clock: () => ({level: .01}),
    fraction: () => .999, plan: {offsetSeconds: 0, restingGreen: {approach: 'north'}},
  });
  const greens = new Map(paths.map(l => [l.id, 0]));
  for (let t = 0; t < 120; t++) {
    // Opposing approaches at one node share a stage (synthetic split): never two crossing directions at once.
    const active = paths.filter(l => ['green', 'amber'].includes(controller.aspect(l, t))).map(l => l.id).sort().join();
    assert.ok(['', 'north,south', 'east,west'].includes(active), active);
    for (const l of paths) {
      if (controller.aspect(l, t) === 'green') greens.set(l.id, greens.get(l.id) + 1);
    }
  }
  assert.ok(greens.get('north') > 60);
  for (const l of paths) assert.ok(greens.get(l.id) >= 7);
});

test('uncontrolled crossing calls become rarer at night and reproduce on seek', async () => {
  const {buildNetwork} = await import('../src/traffic-network.js');
  const raw = {
    bbox: [25, 54, 25.1, 54.1], controls: [],
    lanes: [{
      id: 'five', way: 5, from: 6, to: 7, highway: 'primary',
      coordinates: [[25.01, 54.01], [25.02, 54.01]],
    }],
    crossings: [{id: 'crossing-7', xy: [25.02, 54.01], lanes: ['five']}], movements: [],
  };
  const profile = {weekly: Array.from({length: 7},
    () => Array.from({length: 24}, (_, h) => h < 6 ? .02 : .85))};
  const net = buildNetwork(raw, profile, '2026-12-04');
  const crossing = net.crossings.get('crossing-7');
  const count = hour => {
    let walkSeconds = 0;
    for (let t = hour * 3600; t < (hour + 1) * 3600; t++) {
      if (net.pedestrian(crossing, t) != null) walkSeconds++;
    }
    return walkSeconds;
  };
  const night = count(3), day = count(8);
  assert.ok(day > night * 4);
  assert.equal(count(3), night);
});

const armed = (id, dx, dz, to, load = 3) => ({id, load, to, parts: [{dx, dz, x: 0, z: 0, length: 10}]});
const share = (controller, lane, from, seconds) => {
  let green = 0;
  for (let t = from; t < from + seconds; t++) if (controller.aspect(lane, t) === 'green') green++;
  return green / seconds;
};

test('synthetic stages pair opposing approaches at one node and split green by load', () => {
  // A primary road (load 3, two lanes each way) across a residential street (load 1).
  const paths = [armed('east-a', 1, 0, 'n'), armed('east-b', 1, 0, 'n'), armed('west-a', -1, 0, 'n'), armed('west-b', -1, 0, 'n'),
    armed('north', 0, -1, 'n', 1), armed('south', 0, 1, 'n', 1)];
  const walk = {id: 'walk', xy: [0, 0], paths: [paths[0]]};
  const controller = makeController({id: 'split', paths, crosswalks: [walk], clock: () => ({level: .8}), fraction: () => 0,
    profile: () => .8, plan: {offsetSeconds: 0}});
  assert.deepEqual(controller.groups.map(g => g.map(a => a.id).sort()), [['east-a', 'west-a'], ['north', 'south']]);
  const main = share(controller, paths[0], 0, 1200), minor = share(controller, paths[4], 0, 1200);
  assert.ok(main > .45 && main > 2 * minor, `main ${main} minor ${minor}`);
  assert.ok(minor >= 7 / 120);
  for (let t = 0; t < 1200; t++) {
    const active = new Set(paths.filter(l => ['green', 'amber'].includes(controller.aspect(l, t))).map(l => l.id[0]));
    assert.ok(!(active.has('e') && active.has('n')), 'crossing directions are never served together');
    assert.equal(controller.aspect(paths[0], t), controller.aspect(paths[2], t), 'opposing approaches share their stage');
    if (controller.walk(walk, t) != null) assert.equal(active.size, 0);
  }
});

test('opposing approaches ending at different nodes of a divided junction keep their own stages', () => {
  const groups = stageGroups([{id: 'e', dx: 1, dz: 0, lanes: [{to: 'a'}]}, {id: 'w', dx: -1, dz: 0, lanes: [{to: 'b'}]},
    {id: 'n', dx: 0, dz: -1, lanes: [{to: 'a'}]}, {id: 's', dx: 0, dz: 1, lanes: [{to: 'a'}]}]);
  assert.deepEqual(groups.map(g => g.map(a => a.id)), [['e'], ['w'], ['n', 's']]);
});

test('every synthetic stage is served in every window, also at night', () => {
  const paths = [armed('east', 1, 0, 'n'), armed('west', -1, 0, 'n'), armed('north', 0, -1, 'n', 1), armed('south', 0, 1, 'm', 1)];
  for (const level of [.05, .9]) {
    const controller = makeController({id: 'served', paths, crosswalks: [], clock: () => ({level}), fraction: () => .3, profile: () => level});
    for (const lane of paths) for (let window = 0; window < 5; window++)
      assert.ok(share(controller, lane, window * 120 - 36, 120) >= 7 / 120, `${lane.id} at ${level}`);
  }
});

test('an internal link of a divided junction shows green with the entries it is fed from', () => {
  // East-west road whose eastbound entry feeds a short link inside the junction; a north-south street crosses.
  const east = armed('east', 1, 0, 'a'), west = armed('west', -1, 0, 'a'), north = armed('north', 0, -1, 'a', 1);
  const link = {...armed('link', 0, 1, 'b'), incoming: [east]};
  for (const lane of [east, west, north]) lane.incoming = [];
  const controller = makeController({id: 'divided', paths: [east, west, north, link], crosswalks: [], clock: () => ({level: .8}),
    fraction: () => 0, profile: () => .8, plan: {offsetSeconds: 0}});
  assert.ok(controller.approaches.every(a => a.lanes.every(lane => lane !== link)), 'the link is not a stage of its own');
  let linkOnly = 0;
  for (let t = 0; t < 600; t++) {
    const entry = controller.aspect(east, t), inside = controller.aspect(link, t);
    if (entry === 'green' || entry === 'amber') assert.equal(inside, 'green', 'green while its entry is served');
    if (inside === 'green' && entry === 'red') linkOnly++;
    if (controller.aspect(north, t) === 'green') assert.equal(inside, 'red', 'red while the crossing street is served');
  }
  assert.ok(linkOnly > 0 && linkOnly <= 5 * 3, 'held through the all-red after its entry only');
});

test('short synthetic cycles release both approaches twice without conflicting greens', () => {
  function count(shortCycle) {
    const east = lane('east', 1, 0), north = lane('north', 0, -1);
    const c = makeController({id:'j', paths:[east,north], shortCycle, crosswalks:[],
      fraction:()=>0, clock:()=>({level:.9})});
    const starts = [0,0];
    for(let t=0;t<120;t++){
      const green = [east,north].map((l,i)=>{
        if(c.aspect(l,t)!=='green')return false;
        if(c.aspect(l,t-1)!=='green')starts[i]++;
        return true;
      });
      assert.ok(!green.every(Boolean));
    }
    return starts;
  }
  assert.deepEqual(count(false),[1,1]);
  assert.deepEqual(count(true),[2,2]);
});

test('short-cycle preview keeps a full pedestrian stage on every busy synthetic cycle',()=>{
  const east=lane('east',1,0),north=lane('north',0,-1);
  const walk={id:'w',xy:[0,0],paths:[east]};
  const c=makeController({id:'j',paths:[east,north],shortCycle:true,crosswalks:[walk],
    fraction:()=>0,clock:()=>({level:1}),detectorStream:()=>()=>0});
  let seconds=0;
  for(let t=0;t<120;t++){
    if(c.walk(walk,t)==null)continue;
    seconds++;
    assert.equal(c.aspect(east,t),'walk');
    assert.equal(c.aspect(north,t),'walk');
  }
  assert.equal(seconds,18);
});
