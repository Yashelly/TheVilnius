// Frame cost of the night look at fixed places: draw calls, triangles, frame interval and render CPU time with the
// camera held still, for each place and each query (the default look and ?night=2), on one device profile.
// Usage: node game/scripts/night-look-cost.mjs --url <preview url> --places places.json --out cost.json
//        [--profile low] [--time 22:00] [--queries ",night=2"] [--settle 6000] [--measure 6000] [--runs 2]
//        [--width 1024 --height 768 --dpr 2] [--uncapped]
// Every run is a fresh page load. Places as for night-look.mjs ({id, lon, lat, distance_m, heading_deg, tilt_deg}).
import {readFileSync, writeFileSync} from 'node:fs';
import {cpus, loadavg} from 'node:os';
import {gpuInfo, launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {profile: 'low', time: '22:00', queries: ',night=2', settle: '6000',
  measure: '6000', runs: '2', width: '1024', height: '768', dpr: '2', gpu: 'metal', browser: 'chrome', timeout: '600'});
for (const key of ['url', 'places', 'out']) if (!opts[key]) throw new Error(`--${key} is required`);
const places = JSON.parse(readFileSync(String(opts.places), 'utf8'));
const queries = String(opts.queries).split(',');
const percentile = (list, p) => {
  const sorted = [...list].sort((a, b) => a - b);
  return sorted.length ? +sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))].toFixed(2) : null;
};

const {instance, launch: launchInfo} = await launch(opts);
const results = [];
let gpu = null;
try {
  for (let run = 1; run <= +opts.runs; run++) for (const place of places) for (const query of queries) {
    const context = await instance.newContext({viewport: {width: +opts.width, height: +opts.height}, deviceScaleFactor: +opts.dpr});
    const page = await context.newPage();
    await page.addInitScript(() => localStorage.setItem('control-goals-v1', '["move","zoom","select","select-transit"]'));
    const extra = query ? Object.fromEntries(new URLSearchParams(query)) : {};
    await page.goto(withParams(String(opts.url), {time: String(opts.time), profile: String(opts.profile), perf: 'loop', survey: '0', ...extra}),
      {waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera && window.__perf, null, {timeout: +opts.timeout * 1000, polling: 250});
    await page.evaluate(() => window.__sceneReady);
    gpu ??= await gpuInfo(page);
    await page.evaluate(async place => {
      const cam = window.__viewer.camera, exp = cam.experience, rad = Math.PI / 180, home = exp.manifest.home;
      const x = exp.home.target.x + (place.lon - home.lon) * 111320 * Math.cos(54.7 * rad);
      const z = exp.home.target.z + (home.lat - place.lat) * 111132;
      await cam.flyTo({target: {x, y: cam.elevation(x, z), z}, distance: place.distance_m, azimuth: -place.heading_deg * rad, polar: place.tilt_deg * rad});
      await cam.settle();
    }, place);
    await page.waitForTimeout(+opts.settle);
    const load = loadavg()[0];
    const sample = await page.evaluate(ms => new Promise(resolve => {
      const intervals = [], cpu = [], calls = [], triangles = [];
      window.__perf.setSink({interval: v => intervals.push(v), rendered: (main, shadow, ms) => {
        cpu.push(ms); calls.push(main.calls + shadow.calls); triangles.push(main.triangles + shadow.triangles);
      }});
      setTimeout(() => { window.__perf.setSink(null); resolve({intervals, cpu, calls, triangles}); }, ms);
    }), +opts.measure);
    const entry = {run, place: place.id, query: query || '(default)', profile: opts.profile, time: opts.time, load_1min: +load.toFixed(2),
      frames: sample.intervals.length, interval_p50_ms: percentile(sample.intervals, .5), interval_p95_ms: percentile(sample.intervals, .95),
      render_cpu_p50_ms: percentile(sample.cpu, .5), render_cpu_p95_ms: percentile(sample.cpu, .95),
      draw_calls_p50: percentile(sample.calls, .5), draw_calls_max: Math.max(...sample.calls),
      triangles_p50: percentile(sample.triangles, .5)};
    results.push(entry);
    process.stderr.write(`${entry.run} ${entry.place} ${entry.query}: ${entry.draw_calls_p50} calls, ${entry.interval_p50_ms}/${entry.interval_p95_ms} ms, cpu ${entry.render_cpu_p50_ms} ms, load ${entry.load_1min}\n`);
    await context.close();
  }
} finally {
  await instance.close();
}
writeFileSync(String(opts.out), JSON.stringify({url: String(opts.url), browser: launchInfo, gpu, cores: cpus().length,
  viewport: [+opts.width, +opts.height, +opts.dpr], results}, null, 2) + '\n');
