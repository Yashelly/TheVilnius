// Opening shots, rendered as the check (harness/opening.py, docs/evidence/massing-draw/REPORT.md "Opening sequence"):
// for each shot of the scene's experience.opening block, the game opens without the intro, the camera is put at the
// shot (eye and look-at from the block), the tiles settle, and a picture is taken.
//
//   node game/scripts/opening-shots.mjs --url "<preview URL>" --out DIR [--profile high] [--time 13:00] [--scene URL]
//     [--massing-url /massing/massing.json] [--settle 40] [--closeup] [--only id,id]   (--closeup: the ripple's close-up cameras)
// Writes DIR/<profile>-<shot>.jpg and DIR/opening-shots.json (status, scores, settle time, load).
import {mkdirSync, writeFileSync} from 'node:fs';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {out: 'opening-shots', profile: 'high', time: '13:00', settle: '40'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(out, {recursive: true});
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};
const view = VIEWPORTS[String(args.profile)] ?? VIEWPORTS.high;
const {instance} = await launch();
const query = new URLSearchParams({survey: '0', perf: 'loop', profile: String(args.profile), time: String(args.time), massing: '1'});
if (args.massingUrl) query.set('massingUrl', String(args.massingUrl));
if (args.scene) query.set('scene', String(args.scene));
const url = `${args.url}${String(args.url).includes('?') ? '&' : '?'}${query}`;
const context = await instance.newContext(view);
const page = await context.newPage();
await page.goto(url);
await page.waitForFunction(() => window.__viewer?.debug?.streaming?.manager?.records?.size > 0, null, {timeout: 180000});
const sceneJson = await (await fetch(new URL(String(args.scene ?? '/generated/vilnius-tiles/scene.json'), String(args.url)))).json();
const list = sceneJson.experience.opening.shots;
const datum = sceneJson.terrain?.datum_m ?? 0;  // shot heights are above sea level; scene y is above the datum
const results = [];
for (const shot of list.filter(s => !args.only || String(args.only).split(',').includes(s.id))) {
  await page.evaluate(s => {
    const d = window.__viewer.debug, m = d.streaming.manager;
    const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
    const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
    const p = ([lon, lat]) => ({x: x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z: z1 + (lat - la0) / (la1 - la0) * (z0 - z1)});
    const e = p(s.camera.eye), t = p(s.camera.look_at);
    d.controls.moveTo({x: e.x, y: s.camera.eye_m, z: e.z}, {x: t.x, y: s.camera.look_at_m, z: t.z}, {instant: true});
  }, (cam => ({...shot, camera: {...cam, eye_m: cam.eye_m - datum, look_at_m: cam.look_at_m - datum}}))(
    args.closeup && shot.closeup ? (view.viewport.width < view.viewport.height && shot.closeup_portrait ? shot.closeup_portrait : shot.closeup)
      : view.viewport.width < view.viewport.height && shot.camera_portrait ? shot.camera_portrait : shot.camera));
  const t0 = Date.now();
  let idle = null;
  while (Date.now() - t0 < Number(args.settle) * 1000) {
    const busy = await page.evaluate(() => [...window.__viewer.debug.streaming.manager.records.values()].some(r => r.state === 'fetching' || r.state === 'building'));
    if (!busy && Date.now() - t0 > 3000) { idle ??= Date.now(); if (Date.now() - idle > 2500) break; } else idle = null;
    await page.waitForTimeout(500);
  }
  const file = join(out, `${args.profile}-${shot.id}.jpg`);
  await page.screenshot({path: file, quality: 85, type: 'jpeg'});
  results.push({id: shot.id, status: shot.status, scores: shot.scores, settledMs: Date.now() - t0, load: +loadavg()[0].toFixed(2), file});
  console.log(`${shot.id}: ${shot.status}, settled in ${Date.now() - t0} ms`);
}
writeFileSync(join(out, 'opening-shots.json'), JSON.stringify(results, null, 1));
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
