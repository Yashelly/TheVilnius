// Draw calls, triangles and frame times at structure stops for one device profile (docs/BRIDGES-TUNNELS.md).
// Opens the game with ?profile=<p>&perf=loop (continuous rendering), flies the normal camera to each stop of a
// stops.json (capture-structures.mjs format), waits for tiles and traffic, then reads window.__perf.snapshot()
// after `--seconds` of rendering at the stop (the rolling frame window of perf.js).
//   node game/scripts/perf-structures.mjs --url <preview url> --stops stops.json --only a,b,c --profile low --out perf.json
import {readFileSync, writeFileSync} from 'node:fs';
import {gpuInfo, launch, parseArgs, withParams} from './lib/browser.mjs';
import {loadavg} from 'node:os';

const opts = parseArgs(process.argv.slice(2), {width: '1280', height: '800', gpu: 'metal', browser: 'chrome',
  timeout: '300', time: '14:05', profile: 'low', seconds: '5'});
const only = opts.only ? new Set(String(opts.only).split(',')) : null;
const stops = JSON.parse(readFileSync(String(opts.stops), 'utf8')).filter(s => !only || only.has(s.id));
const {instance, launch: launchInfo} = await launch(opts);
const results = [];
try {
  const page = await (await instance.newContext({viewport: {width: +opts.width, height: +opts.height}, deviceScaleFactor: 1})).newPage();
  await page.addInitScript(() => localStorage.setItem('control-goals-v1', '["move","zoom","select","select-transit"]'));
  await page.goto(withParams(String(opts.url), {survey: '0', perf: 'loop', profile: String(opts.profile), time: String(opts.time)}), {waitUntil: 'load'});
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera && window.__perf, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  for (const stop of stops) {
    await page.evaluate(async stop => {
      const cam = window.__viewer.camera, rad = Math.PI / 180;
      const [x, z] = window.__viewer.debug.streaming.model.project([stop.lon, stop.lat]);
      await cam.flyTo({target: {x, y: cam.elevation(x, z), z}, distance: stop.distance_m, azimuth: -stop.heading_deg * rad, polar: stop.tilt_deg * rad}, {instant: true});
      await cam.settle();
    }, stop);
    await page.waitForTimeout(+opts.seconds * 1000);
    const snapshot = await page.evaluate(() => window.__perf.snapshot());
    results.push({id: stop.id, load_average: loadavg().map(v => +v.toFixed(2)), ...snapshot});
    process.stderr.write(`perf-structures ${stop.id}: ${snapshot.main.calls} calls, ${snapshot.main.triangles} triangles, median ${snapshot.frame.median_ms} ms, p95 ${snapshot.frame.p95_ms} ms\n`);
  }
  writeFileSync(String(opts.out), JSON.stringify({url: String(opts.url), profile: opts.profile, browser: launchInfo, gpu: await gpuInfo(page), results}, null, 1) + '\n');
} finally {
  await instance.close();
}
