// Night look review (docs/evidence/night-look/REPORT.md): one page load per variant, the game camera flown to each
// place, the city clock seeked to each time, one PNG per place and time, plus the frame's mean luminance and the
// mean colour of three surface classes (roofs, lawn, the road under the camera target).
// Usage: node game/scripts/night-look.mjs --url <preview url> --out <dir> --tag old|new [--query night=2]
//        [--times 12:00,16:30,22:00,00:00,03:00] [--places places.json] [--width 1280 --height 800] [--wait 5000]
// A place: {"id", "lon", "lat", "distance_m", "heading_deg", "tilt_deg"}, or {"id", "from": "bounds"} for the
// whole city seen from above. The first time in --times is the reference (noon): its frame defines the lawn
// pixels (green-dominant) and the shares are taken against it.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {PNG} from 'pngjs';
import {canvasInfo, gpuInfo, launch, parseArgs, watchConsole, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {width: '1280', height: '800', gpu: 'metal', browser: 'chrome',
  timeout: '600', wait: '5000', times: '12:00,16:30,22:00,00:00,03:00'});
for (const key of ['url', 'out', 'tag']) if (!opts[key]) throw new Error(`--${key} is required`);
const DEFAULT_PLACES = [
  {id: 'cathedral-square', lon: 25.2875391, lat: 54.6851061, distance_m: 420, heading_deg: 20, tilt_deg: 55},
  {id: 'konstitucijos-towers', lon: 25.27826, lat: 54.695351, distance_m: 520, heading_deg: 200, tilt_deg: 58},
  {id: 'lazdynai-slabs', lon: 25.21412, lat: 54.67995, distance_m: 460, heading_deg: 30, tilt_deg: 55},
  {id: 'whole-city', from: 'bounds'},
];
const places = opts.places ? JSON.parse(readFileSync(String(opts.places), 'utf8')) : DEFAULT_PLACES;
const times = String(opts.times).split(',');
const out = String(opts.out);
mkdirSync(out, {recursive: true});

const toLinear = c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
const LIN = Array.from({length: 256}, (_, i) => toLinear(i / 255));
function decode(png) {
  return PNG.sync.read(png);
}
// Mean relative luminance (linear, Rec. 709) and mean luma of the sRGB values, both 0..1.
function frameStats({data, width, height}) {
  let y = 0, luma = 0;
  for (let i = 0; i < data.length; i += 4) {
    y += 0.2126 * LIN[data[i]] + 0.7152 * LIN[data[i + 1]] + 0.0722 * LIN[data[i + 2]];
    luma += (0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]) / 255;
  }
  const n = width * height;
  return {luminance: y / n, luma: luma / n};
}
function meanAt(image, pixels) {
  if (!pixels.length) return null;
  const sum = [0, 0, 0];
  for (const i of pixels) for (let c = 0; c < 3; c++) sum[c] += image.data[4 * i + c];
  const rgb = sum.map(v => Math.round(v / pixels.length));
  const luminance = 0.2126 * LIN[rgb[0]] + 0.7152 * LIN[rgb[1]] + 0.0722 * LIN[rgb[2]];
  return {rgb, hex: '#' + rgb.map(v => v.toString(16).padStart(2, '0')).join(''), luminance: +luminance.toFixed(4), pixels: pixels.length};
}
function lawnPixels({data, width, height}) {
  const list = [];
  for (let i = 0; i < width * height; i++) {
    const r = data[4 * i], g = data[4 * i + 1], b = data[4 * i + 2];
    if (g > 60 && g > r * 1.12 && g > b * 1.12) list.push(i);
  }
  return list;
}
function patch({width, height}, cx, cy, half) {
  const list = [];
  for (let y = Math.max(0, cy - half); y <= Math.min(height - 1, cy + half); y++)
    for (let x = Math.max(0, cx - half); x <= Math.min(width - 1, cx + half); x++) list.push(y * width + x);
  return list;
}

const {instance, launch: launchInfo} = await launch(opts);
let result;
try {
  const context = await instance.newContext({viewport: {width: +opts.width, height: +opts.height}, deviceScaleFactor: 1});
  const page = await context.newPage();
  const consoleMessages = watchConsole(page);
  const extra = opts.query ? Object.fromEntries(new URLSearchParams(String(opts.query))) : {};
  await page.addInitScript(() => localStorage.setItem('control-goals-v1', '["move","zoom","select","select-transit"]'));
  await page.goto(withParams(String(opts.url), {time: times[0], ...extra, survey: '0'}), {waitUntil: 'load'});
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  await page.addStyleTag({content: '#map > :not(#viewport), .map-top, .map-bottom, .status { visibility: hidden !important; }'});
  const canvas = page.locator('#viewport canvas');
  const entries = [];
  const seek = time => page.evaluate(time => {
    const input = document.getElementById('city-time');
    input.value = time;
    input.dispatchEvent(new Event('change'));
  }, time);
  for (const place of places) {
    await seek(times[0]);
    const pose = await page.evaluate(async place => {
      const cam = window.__viewer.camera, exp = cam.experience, rad = Math.PI / 180;
      let pose;
      if (place.from === 'bounds') {
        const b = exp.bounds;
        pose = {target: {x: (b.minX + b.maxX) / 2, y: 0, z: (b.minZ + b.maxZ) / 2}, distance: exp.maxDistance * 0.95, azimuth: 0, polar: 0};
      } else {
        // Scene frame (geometry.js): x east, z south, metres from the city origin.
        const home = exp.manifest.home, metresLat = 111132;
        const metresLon = 111320 * Math.cos(54.7 * rad);
        const x = exp.home.target.x + (place.lon - home.lon) * metresLon;
        const z = exp.home.target.z + (home.lat - place.lat) * metresLat;
        pose = {target: {x, y: cam.elevation(x, z), z}, distance: place.distance_m,
          azimuth: -place.heading_deg * rad, polar: place.tilt_deg * rad};
      }
      await cam.flyTo(pose);
      await cam.settle();
      return cam.pose();
    }, place);
    let lawn = null, roofs = null, reference = null;
    for (const time of times) {
      await seek(time);
      await page.evaluate(() => window.__viewer.camera.settle());
      // Street-light pools repaint in slices over several frames after the lamps switch on (tile-lighting.js):
      // keep frames coming for a few seconds before the capture.
      await page.evaluate(ms => new Promise(resolve => {
        const end = performance.now() + ms;
        const step = () => performance.now() > end ? resolve() : (window.__viewer.debug?.render?.(), requestAnimationFrame(step));
        requestAnimationFrame(step);
      }), +(opts.wait ?? 5000));
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const png = await canvas.screenshot({caret: 'hide', scale: 'device'});
      const file = `${opts.tag}-${place.id}-${time.replace(':', '')}.png`;
      writeFileSync(join(out, file), png);
      const image = decode(png);
      if (!lawn) {
        lawn = lawnPixels(image);
        const points = await page.evaluate(() => window.__viewer.camera.roofPoints(12));
        const rect = await page.evaluate(() => window.__viewer.camera.rect());
        roofs = points.map(p => Math.round(p.y - rect.top) * image.width + Math.round(p.x - rect.left));
      }
      const stats = frameStats(image);
      reference ??= stats;
      const lit = await page.evaluate(range => window.__viewer.camera.litInFrame?.(range, true) ?? null, place.lit_range_m ?? 2500);
      entries.push({place: place.id, time, file, ...stats, lit,
        luminance_share: +(stats.luminance / reference.luminance).toFixed(3), luma_share: +(stats.luma / reference.luma).toFixed(3),
        classes: {roof: meanAt(image, roofs), lawn: meanAt(image, lawn),
          road: place.from ? null : meanAt(image, patch(image, image.width >> 1, image.height >> 1, 6))}});
      process.stderr.write(`${opts.tag} ${place.id} ${time} Y=${stats.luminance.toFixed(4)} luma=${stats.luma.toFixed(3)}\n`);
    }
    entries.at(-1).pose = pose;
  }
  result = {url: page.url(), browser: launchInfo, gpu: await gpuInfo(page), canvas: await canvasInfo(page),
    console: consoleMessages.slice(0, 40), entries};
  await context.close();
} finally {
  await instance.close();
}
writeFileSync(join(out, `${opts.tag}-metrics.json`), JSON.stringify(result, null, 1) + '\n');
