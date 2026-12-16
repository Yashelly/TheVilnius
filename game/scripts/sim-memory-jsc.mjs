// Allocation and heap of the road traffic and transit simulation in JavaScriptCore, the engine of Safari on iOS
// (docs/evidence/ux-mobile/REPORT.md section 13). Bundles two workloads from a game source tree and runs them in the
// macOS JavaScriptCore shell with the concurrent collector off (so the numbers do not depend on machine load) and
// the GC log on:
//  - worker: what traffic-worker.js does (network, the timetable part it receives, the first sample, then --seconds
//    of game time: samples at 30 per game second for the home view, each reply copied, in source trees before the
//    snapshot protocol; a packed snapshot of the whole network every 0.5 s tick from it on, with the scene's
//    shipped setbacks when the tree reads them);
//  - main: what the main thread does for transit (network, coupled timetable index, planning of every trip of the
//    day so far, 60 s of frames at 10 Hz).
// Prints JavaScriptCore's own allocation accounting (bytes allocated between collections) per phase and the
// largest heap before a collection. Run it on two source trees to compare (for example a `git archive` of the base).
// --ram-mb sizes the collector's heuristics for a device's memory instead of this Mac's (JavaScriptCore's
// forceRAMSize), so the heap before a collection is closer to what a phone lets grow.
// --live: a full collection after each phase (and every 120 game seconds) and the surviving heap (gcHeapSize), to split
// what each part keeps; the forced collections change the saw-tooth, so heap peaks of a --live run do not count.
// Usage: node game/scripts/sim-memory-jsc.mjs [--src game/src] [--scene generated/vilnius-tiles] [--seconds 10] [--ram-mb 6144]
//        [--profile low] [--follow]
// --follow: the default path since 13 December (main.js): no worker at all, and on the main thread the timetable
// index without traffic and transitFollow (transit-follow.js), its start-up warm-up, a seek and 60 s of frames at
// 60 Hz (ticks sliced as in the game).
import {spawnSync} from 'node:child_process';
import {mkdtempSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {build} from 'esbuild';
import {parseArgs} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {src: 'game/src', scene: 'generated/vilnius-tiles', seconds: '10',
  jsc: '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'});
const src = resolve(opts.src), scene = resolve(opts.scene);
// --profile low: the device profile's traffic bounds (device-profile.js trafficLimits), as the game passes them.
const limits = opts.profile ? (({trafficLimits, PROFILES}) => trafficLimits(PROFILES[opts.profile]))(await import(src + '/device-profile.js')) : {};

const worker = `
import {createTrafficState} from '${src}/traffic-sim.js';
import * as occupancy from '${src}/traffic-transit-occupancy.js';
const [dir, secondsArg] = globalThis.arguments;
const live = name => { if (LIVE) { fullGC(); debug('LIVE ' + name + ' ' + gcHeapSize()); } };
const scene = JSON.parse(readFile(dir + '/scene.json'));
live('scene');
debug('MARK network');
const sim = createTrafficState(JSON.parse(readFile(dir + '/' + scene.trafficNetwork.file)), scene.roadTraffic, scene.clock.date, null, null, {limits: LIMITS});
live('network');
debug('MARK timetable');
let service = JSON.parse(readFile(dir + '/' + scene.liveTransit.file));
// Before the change the worker received the whole timetable, after it the part for the lane network.
const sent = occupancy.networkService ? occupancy.networkService(service, sim.net) : service;
service = null;
// Setbacks shipped with the scene (REPORT.md section 17), when the source tree reads them and the scene has them.
let setbacks = null;
if (scene.transitSetbacks && sim.leaders !== undefined) setbacks = {lanes: JSON.parse(readFile(dir + '/' + scene.transitSetbacks.file)).lanes};
sim.attachService(sent, scene.liveTransit.models, setbacks);
live('timetable');
debug('MARK first-sample');
const home = [scene.experience.home.lon, scene.experience.home.lat], start = 50700, rate = 30;
const drivers = sim.drivers;
if (drivers?.pack) {
  // Snapshot protocol (REPORT.md section 16): seek, then every tick a packed snapshot of the whole network, its
  // buffers copied once as a transfer would hand them over.
  const names = new Map(), name = id => { let n = names.get(id); if (n === undefined) names.set(id, n = names.size + 1); return n; };
  drivers.seekTo(start);
  let packed = drivers.pack(name);
  live('seek');
  debug('MARK steady');
  for (let t = start + .5; t <= start + +secondsArg; t += .5) {
    drivers.stepToward(t, Infinity);
    packed = drivers.pack(name);
    new Float64Array(packed.cars); new Float64Array(packed.transit);
    if (LIVE && (t - start) % 120 === 0) live('after ' + (t - start) + ' s');
  }
} else for (let i = 0; i <= +secondsArg * rate; i++) {
  const cars = sim.carsForView(home, 300, start + i / rate, 256, false), frame = sim.transitFrame;
  JSON.parse(JSON.stringify({cars, transit: {time: frame?.time, poses: [...(frame?.poses ?? [])]}}));
  if (i === 0) debug('MARK steady');
}
debug('MARK end');
`;
const main = `
import {createTrafficState} from '${src}/traffic-sim.js';
import {serviceIndex, transitStateWithTraffic, transitRosterWithTraffic} from '${src}/transit-service.js';
const [dir] = globalThis.arguments;
const live = name => { if (LIVE) { fullGC(); debug('LIVE ' + name + ' ' + gcHeapSize()); } };
const scene = JSON.parse(readFile(dir + '/scene.json'));
live('scene');
debug('MARK network');
const sim = createTrafficState(JSON.parse(readFile(dir + '/' + scene.trafficNetwork.file)), scene.roadTraffic, scene.clock.date, {postMessage() {}}, null, {limits: LIMITS});
live('network');
debug('MARK timetable');
const service = JSON.parse(readFile(dir + '/' + scene.liveTransit.file));
const index = serviceIndex(service, sim, scene.liveTransit.models);
live('timetable');
debug('MARK planning');
const start = 50700;
// As the index's own preparation does (serviceIndex ready()): every trip of the day so far, except trips that ended
// more than the profile's timetable window before the clock.
const window = Math.min(LIMITS.timetableWindow ?? Infinity, LIMITS.lateWindow ?? Infinity);
for (const trip of [...service.trips].sort((a, b) => a[5][0] - b[5][0])) { if (trip[5][0] > start + 180) break; if (trip[5].at(-1) + window <= start) continue; index.plan(trip); }
live('planning');
debug('MARK frames');
for (let f = 0; f <= 600; f++) {
  const t = start + f / 10;
  for (const trip of transitRosterWithTraffic(index, t, sim)) transitStateWithTraffic(index, trip, t, sim);
}
live('frames');
debug('MARK end');
`;

const dir = mkdtempSync(join(tmpdir(), 'sim-memory-'));
const MB = 1048576;
function run(name, code, args) {
  const entry = join(dir, name + '.entry.js'), out = join(dir, name + '.js');
  writeFileSync(entry, code);
  return build({entryPoints: [entry], bundle: true, format: 'iife', outfile: out, logLevel: 'error',
    define: {'performance.now': 'preciseTime', LIMITS: JSON.stringify(limits), LIVE: String(Boolean(opts.live))}}).then(() => {
    const result = spawnSync(opts.jsc, ['--useConcurrentGC=false', '--logGC=true', ...(opts.ramMb ? ['--forceRAMSize=' + Math.round(+opts.ramMb * MB)] : []), out, '--', ...args],
      {encoding: 'utf8', maxBuffer: 1 << 28});
    if (result.status !== 0) throw Error(name + ' failed: ' + (result.stdout + result.stderr.split('\n').filter(l => !/^\[GC|^Requesting|^GC END/.test(l)).join('\n')).slice(-2000));
    const log = result.stderr;
    const marks = [...log.matchAll(/MARK (\S+)/g)];
    const phases = {};
    for (let i = 0; i + 1 < marks.length; i++) {
      const part = log.slice(marks[i].index, marks[i + 1].index);
      phases[marks[i][1] + 'Mb'] = Math.round([...part.matchAll(/bytes allocated this cycle: (\d+)/g)].reduce((a, m) => a + +m[1], 0) / MB);
      // The largest heap before a collection within the phase (the steady phase is what the camera-independent
      // worker keeps doing while the player looks around, REPORT.md section 20).
      const heaps = [...part.matchAll(/START M (\d+)kb =>/g)].map(m => +m[1]);
      if (heaps.length) phases[marks[i][1] + 'MaxHeapMb'] = Math.round(Math.max(...heaps) / 1024);
      // The saw-tooth: each full collection's heap before and after, and how many eden collections came between.
      const cycles = [], events = [...part.matchAll(/START M (\d+)kb => (\w+)Collection.*?=> (\d+)kb, p=/g)];
      let edens = 0;
      for (const m of events) {
        if (m[2] === 'Full') { cycles.push([Math.round(+m[1] / 1024), Math.round(+m[3] / 1024), edens]); edens = 0; } else edens++;
      }
      if (cycles.length) phases[marks[i][1] + 'FullCollections'] = cycles;
    }
    const gcs = [...log.matchAll(/START M (\d+)kb => (\w+)Collection.*?=> (\d+)kb, p=/g)];
    if (opts.live) phases.liveMb = Object.fromEntries([...log.matchAll(/LIVE (.+) (\d+)$/gm)].map(m => [m[1], +(+m[2] / MB).toFixed(1)]));
    return {...phases, maxHeapBeforeGcMb: Math.round(Math.max(...gcs.map(m => +m[1])) / 1024),
      liveAfterFullGcMb: gcs.filter(m => m[2] === 'Full').map(m => Math.round(+m[3] / 1024)), collections: gcs.length};
  });
}
const follow = `
import {serviceIndex} from '${src}/transit-service.js';
import {followIndex} from '${src}/transit-follow.js';
const [dir] = globalThis.arguments;
const live = name => { if (LIVE) { fullGC(); debug('LIVE ' + name + ' ' + gcHeapSize()); } };
const scene = JSON.parse(readFile(dir + '/scene.json'));
live('scene');
debug('MARK timetable');
const service = JSON.parse(readFile(dir + '/' + scene.liveTransit.file));
const index = followIndex(serviceIndex(service, null, scene.liveTransit.models));
live('timetable');
debug('MARK warmup');
// The warm-up runs on timers in the game; here its slices are run to the end at once.
drainJobs?.();
debug('MARK seek');
const start = 50700;
index.active(start);
live('seek');
debug('MARK frames');
// 60 s at 10 Hz, every running trip's state each frame, as the main workload does for the coupled index.
for (let f = 0; f <= 600; f++) { const t = start + f / 10; for (const trip of index.active(t)) index.state(trip, t); }
live('frames');
debug('MARK end');
`;
const result = {src, scene, seconds: +opts.seconds, ...(opts.follow
  ? {worker: null, main: await run('follow', follow.replace('drainJobs?.();', ''), [scene])}
  : {worker: await run('worker', worker, [scene, opts.seconds]), main: await run('main', main, [scene])})};
console.log(JSON.stringify(result, null, 1));
