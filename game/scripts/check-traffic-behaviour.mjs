import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join} from 'node:path';
import {createTrafficState} from '../src/traffic-sim.js';
import {canvasInfo, gpuInfo, installReplayClock, launch, parseArgs, withParams} from './lib/browser.mjs';

const options = parseArgs(process.argv.slice(2), {
  url: 'http://127.0.0.1:8995',
  output: 'output/playwright/traffic-validation',
  gpu: 'metal',
  frames: 360,
  minSampleMs: 6000,
  recordingFrames: 72,
  recordingIntervalMs: 250,
  scene: 'generated/pilot/scene.json',
  seconds: 600,
});
const output = options.output;
const bridge = [25.2798834, 54.690826];
const approachWay = 4914201;
const exitWay = 4925914;
const round = value => Math.round(value * 100) / 100;

async function validateTrajectories() {
  const built = JSON.parse(await readFile(options.scene, 'utf8'));
  const raw = JSON.parse(await readFile(join(dirname(options.scene), built.trafficNetwork.file), 'utf8'));
  const transit = built.liveTransit;
  const service = transit && JSON.parse(await readFile(join(dirname(options.scene), transit.file), 'utf8'));
  const rush = replayWindow(raw, built, 28800, service);
  const overnight = replayWindow(raw, built, 10800, service);
  const rushByDetector = new Map(rush.detectorProbes.map(probe => [probe.measurementpoint, probe.passCount]));
  const overnightToRushFraction = Object.fromEntries(overnight.detectorProbes.map(probe => {
    const morning = rushByDetector.get(probe.measurementpoint);
    return [probe.measurementpoint, morning ? round(probe.passCount / morning) : null];
  }));
  return {...rush, overnight, overnightToRushFraction};
}

function replayWindow(raw, built, start, service) {
  const simulation = createTrafficState(raw, built.roadTraffic, built.clock.date);
  if (service) simulation.attachService(service, built.liveTransit.models);
  const {net} = simulation;
  const wanted = raw.movements.filter(movement => movement.turn === 'right' &&
    net.lanes.get(movement.from)?.way === approachWay && net.lanes.get(movement.to)?.way === exitWay);
  assert.ok(wanted.length, 'Expected Green Bridge right turn exists in the exported lane network.');
  const wantedPairs = new Set(wanted.map(movement => movement.from + '>' + movement.to));
  const detectors = built.roadTraffic.detectors.flatMap(detector => {
    const path = detector.travelPaths[0];
    const candidates = path.slice(1).flatMap((point, index) => {
      const a = net.project(path[index]), b = net.project(point);
      const probe = net.unproject((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      const hit = net.snap(probe, Math.atan2(a[1] - b[1], b[0] - a[0]), 18);
      if (!hit || hit.lane.transit || Math.min(hit.m, hit.lane.length - hit.m) < .75) return [];
      return [{hit, probe, score: hit.distance + Math.abs(index - (path.length - 2) / 2)}];
    });
    candidates.sort((a, b) => a.score - b.score);
    const closest = candidates[0];
    if (!closest) return [];
    const {hit, probe} = closest;
    const lane = hit.lane;
    const parallels = [...net.lanes.values()].filter(other => !other.transit && other.way === lane.way &&
      other.from === lane.from && other.to === lane.to);
    return [{measurementpoint: detector.measurementpoint, way: lane.way, probe, meter: hit.m,
      lanes: new Set(parallels.map(other => other.id)), passages: [], speeds: []}];
  });
  let previous = new Map(), minimumGap = Infinity, overlappingPairs = 0, pairSamples = 0;
  let gapExample = null, rewindExample = null, backwardSamples = 0, maximumBackwardM = 0;
  const redWait = new Map(), redWaitEpisodes = [];
  const end = start + Number(options.seconds), radius = 420;
  let poseCount = 0, stoppedAtRed = 0, cumulativeSpeed = 0;
  let cumulativeQueued = 0, maximumQueued = 0, frames = 0;
  const observed = [];
  for (let second = start; second < end; second += .5) {
    const cars = simulation.carsForView(bridge, radius, second, Infinity);
    poseCount += cars.length;
    let queued = 0;
    const current = new Map();
    const lanes = new Map();
    for (const car of cars) {
      current.set(car.id, car);
      cumulativeSpeed += car.speed;
      const old = previous.get(car.id);
      if (old?.lane === car.lane && old.m - car.m > .1) {
        const backward = old.m - car.m;
        backwardSamples++;
        if (backward > maximumBackwardM) {
          maximumBackwardM = backward;
          rewindExample = {second, lane: car.lane, id: car.id, beforeM: round(old.m), afterM: round(car.m)};
        }
      }
      if (old && wantedPairs.has(old.lane + '>' + car.lane)) {
        const [x, z] = net.project(old.xy);
        const [nextX, nextZ] = net.project(car.xy);
        observed.push({second, id: car.id, from: old.lane, to: car.lane,
          approachAspect: net.lamp(net.lanes.get(old.lane), second),
          incomingIndicator: old.indicator, outgoingIndicator: car.indicator,
          position: car.xy, stepMeters: round(Math.hypot(nextX - x, nextZ - z))});
      }
      const lane = net.lanes.get(car.lane);
      const red = lane.signal && net.lamp(lane, second) === 'red';
      if (red && lane.length - car.m < 30 && car.speed < .25) queued++;
      if (red && lane.length - car.m < 12 && car.speed < .25) {
        stoppedAtRed++;
        if (!redWait.has(car.id)) redWait.set(car.id, second);
      } else if (redWait.has(car.id)) {
        redWaitEpisodes.push(second - redWait.get(car.id));
        redWait.delete(car.id);
      }
      if (old) for (const probe of detectors) {
        const previousAtProbe = probe.lanes.has(old.lane), currentAtProbe = probe.lanes.has(car.lane);
        if (!previousAtProbe && !currentAtProbe) continue;
        const oldLane = net.lanes.get(old.lane);
        const contiguous = oldLane.next.some(move => move.lane.id === car.lane);
        const passedWhileEntering = !previousAtProbe && currentAtProbe && contiguous && car.m >= probe.meter;
        const passedWhileLeaving = previousAtProbe && !currentAtProbe && contiguous && old.m < probe.meter;
        const passedWithinSegment = previousAtProbe && currentAtProbe && old.m < probe.meter && car.m >= probe.meter;
        if (passedWhileEntering || passedWhileLeaving || passedWithinSegment) {
          probe.passages.push(second);
          probe.speeds.push(car.speed * 3.6);
        }
      }
      if (!lanes.has(car.lane)) lanes.set(car.lane, []);
      lanes.get(car.lane).push(car);
    }
    frames++;
    cumulativeQueued += queued;
    maximumQueued = Math.max(maximumQueued, queued);
    for (const lane of lanes.values()) {
      lane.sort((a, b) => a.m - b.m);
      for (let index = 1; index < lane.length; index++) {
        const rear = lane[index - 1], front = lane[index];
        const gap = front.m - rear.m - (front.length + rear.length) / 2;
        if (gap < minimumGap) {
          minimumGap = gap;
          gapExample = {second, lane: front.lane, cars: [rear.id, front.id]};
        }
        overlappingPairs += Number(gap < -.1);
        pairSamples++;
      }
    }
    for (const id of redWait.keys()) {
      if (!current.has(id)) redWait.delete(id);
    }
    previous = current;
  }
  const median = values => {
    const sorted = [...values].sort((a, b) => a - b);
    if (!sorted.length) return null;
    return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.ceil((sorted.length - 1) / 2)]) / 2;
  };
  return {sceneDate: built.clock.date, network: built.trafficNetwork.sha256, scheduledLeaders: !!service, testedSeconds: [start, end],
    stepSeconds: .5, radiusM: radius, poseCount, stoppedAtRed, pairedSamples: pairSamples,
    meanPoseSpeedKph: round(cumulativeSpeed * 3.6 / poseCount),
    redQueueVehicles: {mean: round(cumulativeQueued / frames), max: maximumQueued},
    minimumSameLaneGapM: round(minimumGap), gapExample, overlappingPairs,
    backwardSamples, maximumBackwardM: round(maximumBackwardM), rewindExample,
    completedRedWaitEpisodes: redWaitEpisodes.length, medianRedWaitSeconds: median(redWaitEpisodes),
    allowedLanePairs: wanted.length, observed, detectorProbes: detectors.map(d => {
      const headways = d.passages.slice(1).map((second, index) => second - d.passages[index]);
      return {measurementpoint: d.measurementpoint, way: d.way, probe: d.probe, passCount: d.passages.length,
        approximateHourlyRate: Math.round(d.passages.length * 3600 / (end - start)),
        medianHeadwaySeconds: median(headways), medianProbeSpeedKph: d.speeds.length ? round(median(d.speeds)) : null};
    })};
}

async function browserEvidence(trajectory) {
  const {instance, launch: browser} = await launch({gpu: options.gpu, uncapped: !!options.uncapped});
  // At this breakpoint the layout reserves 310 px for survey and 68 px for the masthead.
  const viewport = options.fullHdCanvas ? {width: 2230, height: 1148} : {width: 1920, height: 1080};
  const context = await instance.newContext({viewport, deviceScaleFactor: 1});
  const page = await context.newPage();
  // In Survey mode 1x is the live clock (Date.now): a replayed wall time lets the recording run at 1x from a chosen
  // second instead of jumping to the present.
  await installReplayClock(page);
  // Run after the old page saves its clock and before the replacement reads it.
  await page.addInitScript(() => {
    const delta = new URLSearchParams(location.search).get('sampleDelta');
    if (delta === null) return;
    const storage = Object.keys(sessionStorage).find(key => key.startsWith('lighting-clock:'));
    if (!storage) return;
    const saved = JSON.parse(sessionStorage.getItem(storage));
    saved.instant += Number(delta) * 1000;
    sessionStorage.setItem(storage, JSON.stringify(saved));
  });
  let framesDir;
  const result = {browser, viewport, scenarios: {}, errors: [], externalRequests: [], workerURLs: []};
  page.on('worker', worker => result.workerURLs.push(new URL(worker.url()).pathname));
  page.on('pageerror', error => result.errors.push(error.message));
  page.on('request', request => {
    const requestUrl = request.url();
    if (requestUrl.startsWith('http') && new URL(requestUrl).origin !== new URL(options.url).origin) {
      result.externalRequests.push(requestUrl);
    }
  });

  const state = () => page.locator('#traffic-state').evaluate(el => ({
    ...el.dataset, text: el.textContent, count: Number(el.dataset.count),
  }));

  async function visit(area, view, time) {
    // The clock and traffic controls belong to the Survey panels: the game view hides them (main.js).
    const params = {scene: '/generated/' + area + '/scene.json', perf: '1', survey: '1'};
    if (time) params.time = time;
    if (view) params.view = view;
    await page.goto(withParams(options.url, params));
    await page.waitForFunction(() => window.__sceneReady !== undefined);
    await page.evaluate(() => window.__sceneReady);
    await page.waitForFunction(() => Number(document.querySelector('#traffic-state')?.dataset.count) > 0,
      null, {timeout: 60000});
  }

  async function seek(time) {
    await page.locator('#city-time').fill(time);
    await page.locator('#city-time').dispatchEvent('change');
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  }

  async function settledLightTraffic() {
    await seek('03:00');
    await page.waitForFunction(() => {
      const label = document.querySelector('#traffic-state');
      // The DOM count and this timestamp come from the same render tick.
      const sampled = label.dataset.sampledSeconds;
      return sampled !== '' && Math.abs(Number(sampled) - 10800) < .5 &&
        label.textContent.includes('light');
    });
    return state();
  }

  async function closeBridgeView() {
    await page.evaluate(([lon, lat]) => {
      const {camera, controls, streaming, render} = window.__viewer.debug;
      const model = streaming.model;
      const [x, z] = model.project([lon, lat]);
      const y = model.elevation(x, z);
      controls.target.set(x, y, z);
      camera.position.set(x - 25, y + 23, z + 28);
      controls.update();
      render();
    }, bridge);
  }

  async function setSecond(wholeMinute, delta) {
    // The exact second goes in the URL (time=HH:MM:SS): a time set on the previous page does not survive the
    // navigation, and the old sampleDelta parameter is no longer read by the viewer.
    const [h, m] = wholeMinute.split(':').map(Number), at = h * 3600 + m * 60 + delta;
    const pad = n => String(n).padStart(2, '0');
    await visit('pilot', 'green-bridge', pad(Math.floor(at / 3600)) + ':' + pad(Math.floor(at / 60) % 60) + ':' + pad(at % 60));
    await closeBridgeView();
  }

  async function sampleFrames(count, minSampleMs = 0) {
    return page.evaluate(({count, minSampleMs}) => new Promise(resolve => {
      const intervals = [];
      let start, last;
      function frame(stamp) {
        start ??= stamp;
        if (last !== undefined) intervals.push(stamp - last);
        last = stamp;
        if (intervals.length < count || stamp - start < minSampleMs) {
          requestAnimationFrame(frame);
          return;
        }
        const ordered = intervals.sort((a, b) => a - b);
        const percentile = fraction => Number(ordered[Math.ceil(ordered.length * fraction) - 1].toFixed(2));
        resolve({samples: ordered.length, durationMs: stamp - start, medianMs: percentile(.5), p95Ms: percentile(.95), worstMs: percentile(1)});
      }
      requestAnimationFrame(frame);
    }), {count, minSampleMs});
  }

  function summarizeStates(samples) {
    const values = {};
    for (const sample of samples) {
      for (const [key, value] of Object.entries(sample)) {
        if (key === 'text') continue;
        values[key] ??= new Set();
        values[key].add(value);
      }
    }
    return Object.fromEntries(Object.entries(values).map(([key, observed]) => {
      const items = [...observed];
      if (items.every(value => String(value).trim() !== '' && Number.isFinite(Number(value)))) {
        return [key, {min: Math.min(...items.map(Number)), max: Math.max(...items.map(Number))}];
      }
      return [key, items];
    }));
  }

  try {
    await visit('pilot', 'green-bridge', '08:00');
    result.gpu = await gpuInfo(page);
    result.viewerModule = await page.locator('script[type=module][src]').getAttribute('src');
    result.canvas = await canvasInfo(page);
    assert.equal(result.canvas.device_pixel_ratio, 1);
    if (options.fullHdCanvas) {
      assert.equal(result.canvas.canvas_width, 1920);
      assert.equal(result.canvas.canvas_height, 1080);
    }
    result.scenarios.greenBridgeMorning = await state();
    if (options.noTraffic) {
      await page.locator('#traffic-show').uncheck();
      await page.waitForFunction(() => document.querySelector('#traffic-state').dataset.count === '0');
      result.scenarios.trafficDisabled = await state();
    }
    await page.locator('#clock-speed').selectOption('1');
    await sampleFrames(120);
    if (!options.noBenchmark) {
      result.activeFrames = await sampleFrames(Number(options.frames), Number(options.minSampleMs));
      result.rendered = await page.evaluate(() => window.__perf.snapshot());
    }

    if (options.benchmarkOnly) {
      assert.deepEqual(result.errors, []);
      assert.deepEqual(result.externalRequests, []);
      return;
    }
    result.scenarios.greenBridgeNight = await settledLightTraffic();
    assert.ok(result.scenarios.greenBridgeMorning.count > result.scenarios.greenBridgeNight.count,
      'Rush hour has more vehicles near Green Bridge than 03:00.');
    await page.screenshot({path: join(output, 'green-bridge-night.png')});
    await page.locator('#traffic-show').uncheck();
    await page.waitForFunction(() => document.querySelector('#traffic-state').dataset.count === '0');
    await page.locator('#traffic-show').check();

    await visit('west', '', '08:00');
    result.scenarios.westMorning = await state();
    result.scenarios.westNight = await settledLightTraffic();

    await visit('pilot', 'green-bridge', '12:00');
    await page.screenshot({path: join(output, 'green-bridge-day.png')});
    if (!options.noRecording) {
      const crossingDelta = await page.evaluate(point => {
        const sim = window.__viewer.debug.traffic.simulation;
        for (let delta = 0; delta < 160; delta++) {
          const walkers = sim.walkers(point, 40, 43200 + delta);
          if (walkers.length && sim.walkers(point, 40, 43200 + delta + 6).length) return delta + 3;
        }
        return null;
      }, bridge);
      assert.notEqual(crossingDelta, null, 'A pedestrian crosses within 40 m of the south junction.');
      await setSecond('12:00', crossingDelta);
      const crossing = await page.evaluate(point => {
        const {traffic, scene} = window.__viewer.debug;
        const {simulation, seconds} = traffic;
        const lamps = [];
        const byId = new Map(simulation.net.raw.controls.map(control => [control.id, control]));
        const center = simulation.net.project(point);
        scene.traverse(mesh => {
          for (const [index, lens] of (mesh.userData.signalLenses ?? []).entries()) {
            const source = byId.get(lens.id);
            const aspect = mesh.userData.activeLenses?.[index];
            if (!source || !aspect || aspect === 'off') continue;
            const location = simulation.net.project(source.xy);
            if (Math.hypot(location[0] - center[0], location[1] - center[1]) <= 45) {
              lamps.push({id: lens.id, aspect, source: source.source ?? source.evidence ?? null});
            }
          }
        });
        return {second: seconds(), people: simulation.walkers(point, 40, seconds()),
          lamps: [...new Map(lamps.map(lamp => [lamp.id, lamp])).values()]};
      }, bridge);
      result.crossing = crossing;
      assert.ok(crossing.people.length && crossing.lamps.length, 'A local crossing and mapped signal heads are active.');
      await page.screenshot({path: join(output, 'green-bridge-crossing.png')});

      const targetTurn = trajectory.observed.find(turn => turn.second % 300 >= 7 && turn.second % 300 <= 285)
        ?? trajectory.observed[0];
      const startSecond = targetTurn.second;
      // The Node trajectory runs one world from 08:00: open the view at 08:00 (the worker seeds the same world)
      // and play forward from there, so the browser reaches the expected turn in that same world.
      await visit('pilot', 'green-bridge', '08:00');
      await closeBridgeView();
      const from = Math.floor(startSecond) - 7, pad = n => String(n).padStart(2, '0');
      // The scene clock is Europe/Vilnius; its service dates are in winter (UTC+2).
      await page.evaluate(iso => window.setReplayWallTime(iso), trajectory.sceneDate + 'T' + pad(Math.floor(from / 3600)) + ':' +
        pad(Math.floor(from / 60) % 60) + ':' + pad(from % 60) + '+02:00');
      await page.locator('#clock-speed').selectOption('1');
      const samples = [], vehicleSteps = [], joined = [];
      const previous = new Map();
      framesDir = await mkdtemp(join(tmpdir(), 'vilnius-traffic-'));
      const turnId = targetTurn.id;
      const count = Number(options.recordingFrames), interval = Number(options.recordingIntervalMs);
      const start = Date.now();
      for (let index = 0; index < count; index++) {
        const file = String(index).padStart(3, '0') + '.png';
        await page.screenshot({path: join(framesDir, file)});
        samples.push(await state());
        const closeTraffic = await page.evaluate(({from, to}) => {
          const traffic = window.__viewer.debug.traffic, net = traffic.simulation.net;
          return traffic.snapshot().flatMap(car => {
            const way = net.lanes.get(car.lane)?.way;
            return way === from || way === to ? [{second: traffic.seconds(), indicator: car.indicator,
              lane: car.lane, xy: car.xy, id: car.id, way}] : [];
          });
        }, {from: approachWay, to: exitWay});
        for (const vehicle of closeTraffic) {
          const before = previous.get(vehicle.id);
          if (before?.way === approachWay && vehicle.way === exitWay) joined.push({before, after: vehicle});
          if (vehicle.id === turnId) vehicleSteps.push(vehicle);
          previous.set(vehicle.id, vehicle);
        }
        await page.waitForTimeout(Math.max(0, start + (index + 1) * interval - Date.now()));
      }
      result.recording = {frameCount: count, wallSeconds: (Date.now() - start) / 1000,
        diagnostics: summarizeStates(samples), expectedTurnId: turnId, expectedVehicleSteps: vehicleSteps, turns: joined};
      assert.ok(joined.some(turn => turn.after.second - turn.before.second < 2),
        'A filmed vehicle traverses the expected approach and exit lanes.');
      execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-framerate', String(1000 / interval),
        '-i', join(framesDir, '%03d.png'), '-frames:v', String(count), '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart', join(output, 'green-bridge-traffic.mp4')]);
    }
    assert.deepEqual(result.errors, []);
    assert.deepEqual(result.externalRequests, []);
  } finally {
    await writeFile(join(output, 'metrics.json'), JSON.stringify(result, null, 2) + '\n');
    await instance.close();
    if (framesDir) await rm(framesDir, {recursive: true, force: true});
  }
}

await mkdir(output, {recursive: true});
const trajectory = options.trajectory ? JSON.parse(await readFile(options.trajectory, 'utf8')) : await validateTrajectories();
if (!options.trajectory) await writeFile(join(output, 'trajectory.json'), JSON.stringify(trajectory, null, 2) + '\n');
assert.ok(trajectory.observed.length, 'Vehicles execute the expected right turn in the measured replay.');
assert.ok(trajectory.observed.some(turn => turn.incomingIndicator === 'right' && turn.outgoingIndicator === 'right'),
  'At least one turning car indicates before and across the junction.');
assert.ok(trajectory.stoppedAtRed, 'The same simulation contains vehicles stopped on red approaches.');
if (!options.modelOnly) await browserEvidence(trajectory);
