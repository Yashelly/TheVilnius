// Near-ground review (docs/NEAR-GROUND.md, docs/evidence/near-ground/REPORT.md): the game camera flown to each place at
// each distance, one PNG per place and distance. With --debug the page runs with ?groundDebug=1 and the script also
// counts, per frame, the share of pixels each ground layer supplied (the flat source colours of land-cover.js).
// Usage: node game/scripts/near-ground.mjs --url <preview url> --out <dir> --tag prod|g2 [--query ground=2]
//        [--distances 150,400,1000] [--places places.json] [--width 1280 --height 800] [--debug] [--frames 0]
// A place: {"id", "lon", "lat", "heading_deg", "tilt_deg"}; {"id": "far", ..., "distance_m": 2000} fixes the distance.
// --frames N also times N rendered frames per view (median and p90 ms, a forced render per animation frame);
// --cpu N throttles the page's CPU N times.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {PNG} from 'pngjs';
import {canvasInfo, gpuInfo, launch, parseArgs, watchConsole, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {width: '1280', height: '800', gpu: 'metal', browser: 'chrome',
  timeout: '600', distances: '150,400,1000', time: '13:00', wait: '2500', frames: '0'});
for (const key of ['url', 'out', 'tag']) if (!opts[key]) throw new Error(`--${key} is required`);
export const PLACES = [
  {id: 'zemaites-yards', lon: 25.2588, lat: 54.6738, heading_deg: 20, tilt_deg: 55},
  {id: 'lazdynai-court', lon: 25.21412, lat: 54.67995, heading_deg: 30, tilt_deg: 55},
  {id: 'old-town-yard', lon: 25.2862, lat: 54.6800, heading_deg: 10, tilt_deg: 55},
];
// Kept in step with GROUND_DEBUG_COLORS in game/src/land-cover.js.
const SOURCES = {
  tile_unknown_swatch: [0, 255, 255], tile_unknown_local_window: [255, 0, 255], tile_unknown_overview: [128, 0, 128],
  base_local_window: [255, 255, 0], base_overview: [128, 128, 0],
  mapped_paved: [255, 0, 0], mapped_loose: [255, 128, 0], mapped_lawn: [0, 255, 0], mapped_meadow_wood: [0, 128, 0],
  mapped_paving: [0, 0, 255], mapped_setts: [0, 0, 128], near_ground_detail: [255, 128, 192],
};
const places = opts.places ? JSON.parse(readFileSync(String(opts.places), 'utf8')) : PLACES;
const distances = String(opts.distances).split(',').map(Number);
const out = String(opts.out);
mkdirSync(out, {recursive: true});

function shares(png) {
  const {data, width, height} = PNG.sync.read(png);
  const counts = Object.fromEntries(Object.keys(SOURCES).map(k => [k, 0]));
  const entries = Object.entries(SOURCES);
  for (let i = 0; i < data.length; i += 4) {
    for (const [key, [r, g, b]] of entries) {
      if (Math.abs(data[i] - r) <= 3 && Math.abs(data[i + 1] - g) <= 3 && Math.abs(data[i + 2] - b) <= 3) { counts[key]++; break; }
    }
  }
  const n = width * height;
  return Object.fromEntries(Object.entries(counts).map(([k, v]) => [k, +(v / n).toFixed(4)]));
}

const {instance, launch: launchInfo} = await launch(opts);
let result;
try {
  const context = await instance.newContext({viewport: {width: +opts.width, height: +opts.height}, deviceScaleFactor: 1});
  const page = await context.newPage();
  const consoleMessages = watchConsole(page);
  // --cpu N: Chrome CPU throttling (the phone-profile measurements use ?profile=low with --cpu 4).
  if (+opts.cpu > 1) await (await context.newCDPSession(page)).send('Emulation.setCPUThrottlingRate', {rate: +opts.cpu});
  const nearLog = [];
  page.on('console', m => { if (m.text().startsWith('near-ground')) nearLog.push(m.text()); });
  const extra = opts.query ? Object.fromEntries(new URLSearchParams(String(opts.query))) : {};
  if (opts.debug) extra.groundDebug = '1';
  extra.perf ??= '1';
  await page.addInitScript(() => localStorage.setItem('control-goals-v1', '["move","zoom","select","select-transit"]'));
  await page.goto(withParams(String(opts.url), {time: opts.time, ...extra, survey: '0'}), {waitUntil: 'load'});
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  await page.addStyleTag({content: '#map > :not(#viewport), .map-top, .map-bottom, .status, #district-labels { visibility: hidden !important; }'});
  const canvas = page.locator('#viewport canvas');
  // Unless ?ground=1, wait for the city atlas (built in a worker) so that every view is captured with it.
  if (!String(opts.query ?? '').includes('ground=1')) {
    await page.waitForFunction(() => (window.__viewer.camera.nearGround?.()?.atlasGpuBytes ?? 0) > 0, null, {timeout: 120000, polling: 250})
      .catch(() => process.stderr.write('near-ground atlas did not arrive within 120 s\n'));
  }
  const entries = [];
  for (const place of places) {
    for (const distance of place.distance_m ? [place.distance_m] : distances) {
      const pose = await page.evaluate(async ({place, distance}) => {
        const cam = window.__viewer.camera, exp = cam.experience, rad = Math.PI / 180;
        // Scene frame (geometry.js): x east, z south, metres from the city origin.
        const home = exp.manifest.home, metresLat = 111132;
        const metresLon = 111320 * Math.cos(54.7 * rad);
        const x = exp.home.target.x + (place.lon - home.lon) * metresLon;
        const z = exp.home.target.z + (home.lat - place.lat) * metresLat;
        await cam.flyTo({target: {x, y: cam.elevation(x, z), z}, distance, azimuth: -place.heading_deg * rad, polar: place.tilt_deg * rad});
        await cam.settle();
        return cam.pose();
      }, {place, distance});
      // The base map's local window is painted in a worker after the camera stops: keep frames coming.
      await page.evaluate(ms => new Promise(resolve => {
        const end = performance.now() + ms;
        const step = () => performance.now() > end ? resolve() : (window.__viewer.debug?.render?.(), requestAnimationFrame(step));
        requestAnimationFrame(step);
      }), +opts.wait);
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const png = await canvas.screenshot({caret: 'hide', scale: 'device'});
      const file = `${opts.tag}-${place.id}-${distance}.png`;
      writeFileSync(join(out, file), png);
      const entry = {place: place.id, distance, file, pose: {distance: pose.distance, position: pose.position},
        near: await page.evaluate(() => window.__viewer.camera.nearGround?.() ?? null)};
      if (opts.debug) entry.shares = shares(png);
      if (+opts.frames > 0) {
        entry.frame_ms = await page.evaluate(async n => {
          const render = window.__viewer.debug?.render;
          const times = [];
          let last = performance.now();
          for (let i = 0; i < n + 5; i++) {
            await new Promise(r => requestAnimationFrame(r));
            const t0 = performance.now();
            render?.();
            // One-pixel readback so the GPU work is inside the timing.
            const gl = document.querySelector('#viewport canvas').getContext('webgl2');
            gl?.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
            const t1 = performance.now();
            if (i >= 5) times.push(t1 - t0);
            last = t1;
          }
          times.sort((a, b) => a - b);
          return {median: +times[Math.floor(times.length / 2)].toFixed(2), p90: +times[Math.floor(times.length * 0.9)].toFixed(2), n};
        }, +opts.frames);
      }
      entries.push(entry);
      process.stderr.write(`${opts.tag} ${place.id} ${distance} ${entry.shares ? JSON.stringify(entry.shares) : ''}${entry.frame_ms ? ' ' + JSON.stringify(entry.frame_ms) : ''}\n`);
    }
  }
  result = {url: page.url(), browser: launchInfo, gpu: await gpuInfo(page), canvas: await canvasInfo(page),
    entries, nearLog, console: consoleMessages.slice(0, 30)};
} finally {
  await instance.close();
}
writeFileSync(join(out, `${opts.tag}-metrics.json`), JSON.stringify(result, null, 2));
