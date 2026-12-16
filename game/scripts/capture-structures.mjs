// Gameplay-camera pictures of bridges and tunnels with numbered marks (docs/BRIDGES-TUNNELS.md).
// Opens the game (not Survey mode) on a preview URL at a fixed city time, flies the normal camera to each stop,
// waits for the tiles and the traffic, and saves the canvas with the stop's numbered marks drawn over it.
//   node game/scripts/capture-structures.mjs --url http://127.0.0.1:8770/?scene=... --stops stops.json --out dir
//        [--time 08:00] [--width 1280 --height 800] [--only id,id] [--wait 6]
// stops.json: [{id, lon, lat, distance_m, heading_deg, tilt_deg, marks: [{n, lon, lat, h_m}]}]; h_m is metres above
// the terrain under the mark (the mark is placed in 3D and projected, so it moves with the camera).
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {gpuInfo, launch, parseArgs, watchConsole, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {width: '1280', height: '800', gpu: 'metal', browser: 'chrome',
  timeout: '300', time: '08:00', wait: '6'});
for (const key of ['url', 'stops', 'out']) if (!opts[key]) throw new Error(`--${key} is required`);
const only = opts.only ? new Set(String(opts.only).split(',')) : null;
const stops = JSON.parse(readFileSync(String(opts.stops), 'utf8')).filter(s => !only || only.has(s.id));
mkdirSync(String(opts.out), {recursive: true});
const HIDE_UI = '#map > :not(#viewport), .map-top, .map-bottom, .status, #control-goals, body > pre { visibility: hidden !important; }';

const {instance, launch: launchInfo} = await launch(opts);
const results = [];
try {
  const context = await instance.newContext({viewport: {width: +opts.width, height: +opts.height}, deviceScaleFactor: 1});
  const page = await context.newPage();
  const consoleMessages = watchConsole(page);
  await page.addInitScript(() => localStorage.setItem('control-goals-v1', '["move","zoom","select","select-transit"]'));
  await page.goto(withParams(String(opts.url), {survey: '0', perf: '1', time: String(opts.time)}), {waitUntil: 'load'});
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  await page.addStyleTag({content: HIDE_UI + ' .structure-mark{position:fixed;z-index:9999;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:13px;background:#ffd400;color:#111;font:700 15px/26px system-ui;text-align:center;box-shadow:0 0 0 2px #111}'});
  for (const stop of stops) {
    const started = Date.now();
    const pose = await page.evaluate(async stop => {
      const cam = window.__viewer.camera, rad = Math.PI / 180;
      const [x, z] = window.__viewer.debug?.streaming?.model.project([stop.lon, stop.lat]) ?? [0, 0];
      await cam.flyTo({target: {x, y: cam.elevation(x, z), z}, distance: stop.distance_m,
        azimuth: -stop.heading_deg * rad, polar: stop.tilt_deg * rad}, {instant: true});
      await cam.settle();
      // The target height after the tiles arrived (the first elevation may have come from the base layer).
      await cam.flyTo({target: {x, y: cam.surface(x, z) ?? cam.elevation(x, z), z}}, {instant: true});
      await cam.settle();
      return cam.pose();
    }, stop);
    await page.waitForFunction(() => Number(document.getElementById('traffic-state')?.dataset.count) > 0, null, {timeout: 30000}).catch(() => {});
    await page.waitForTimeout(+opts.wait * 1000);
    const marks = await page.evaluate(stop => {
      for (const old of document.querySelectorAll('.structure-mark')) old.remove();
      const cam = window.__viewer.camera, model = window.__viewer.debug.streaming.model, out = [];
      for (const mark of stop.marks ?? []) {
        const [x, z] = model.project([mark.lon, mark.lat]);
        const y = cam.elevation(x, z) + (mark.h_m ?? 0);
        const p = cam.project({x, y, z});
        if (!p) continue;
        const el = document.createElement('div');
        el.className = 'structure-mark';
        el.textContent = mark.n;
        el.style.left = p.x + 'px';
        el.style.top = p.y + 'px';
        document.body.append(el);
        out.push({n: mark.n, x: Math.round(p.x), y: Math.round(p.y)});
      }
      return out;
    }, stop);
    const counts = await page.evaluate(() => ({nearby: document.getElementById('traffic-state')?.dataset.count ?? null,
      network: document.getElementById('traffic-state')?.dataset.network ?? null}));
    const rect = await page.evaluate(() => window.__viewer.camera.rect());
    const png = await page.screenshot({clip: {x: rect.x, y: rect.y, width: rect.width, height: rect.height}});
    const file = `${stop.id}.png`;
    writeFileSync(join(String(opts.out), file), png);
    results.push({id: stop.id, file, pose, marks, traffic: counts, seconds: (Date.now() - started) / 1000});
    process.stderr.write(`capture-structures ${stop.id} (${counts.nearby} vehicles nearby, ${counts.network})\n`);
  }
  writeFileSync(join(String(opts.out), 'captures.json'), JSON.stringify({url: String(opts.url), time: opts.time,
    browser: launchInfo, gpu: await gpuInfo(page), console: consoleMessages.filter(m => m.type === 'error').slice(0, 20), results}, null, 1) + '\n');
} finally {
  await instance.close();
}
