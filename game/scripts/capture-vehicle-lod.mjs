// Captures one road car and one bus at the level-of-detail switches, at the phone gameplay camera (auto tilt for the
// distance), clock paused (docs/evidence/ux-mobile/REPORT.md section 30). Pixel sizes from CAR and BUS (comma lists).
// usage: CAR=10,14,30,34 BUS=14,30,44,52 node game/scripts/capture-vehicle-lod.mjs <url> <outdir> [profile]
import {mkdirSync} from 'node:fs';
import {launch, withParams} from './lib/browser.mjs';
const [url, out, profile = 'low'] = process.argv.slice(2);
mkdirSync(out, {recursive: true});
const {instance} = await launch({});
const context = await instance.newContext({viewport: {width: 393, height: 852}, deviceScaleFactor: 3, isMobile: true, hasTouch: true});
const page = await context.newPage();
await page.goto(withParams(url, {survey: '0', perf: '1', profile}));
await page.waitForFunction(() => window.__viewer?.debug?.traffic?.snapshot().length > 0 &&
  window.__viewer.debug.traffic.busFootprints().length > 0, null, {timeout: 240000});
await page.waitForTimeout(4000);
// Pause the clock so the vehicles stay where they are.
await page.evaluate(() => { const s = document.getElementById('clock-speed'); s.value = '0'; s.dispatchEvent(new Event('change')); });
async function shoot(kind, pixels) {
  const info = await page.evaluate(async ({kind, pixels, anchors, process_bus_id}) => {
    const {camera: cam, debug} = window.__viewer;
    let v;
    if (kind === 'bus') {
      const byId = new Map();
      for (const f of debug.traffic.busFootprints()) { const g = byId.get(f.id) ?? {id: f.id, x: 0, z: 0, n: 0, length: 0}; g.x += f.x; g.z += f.z; g.n++; g.length += f.length; byId.set(f.id, g); }
      const want = process_bus_id;
      v = [...byId.values()].map(g => ({...g, x: g.x / g.n, z: g.z / g.n})).find(g => !want || g.id.startsWith(want)) ?? [...byId.values()][0];
    } else v = debug.traffic.snapshot().find(c => c.length > 4.3 && c.length < 4.8);
    window.__pick ??= {};
    const pick = window.__pick[kind] ??= {x: v.x, z: v.z, id: v.id, length: v.length};
    const camera = debug.camera, vh = debug.render?.domElement?.clientHeight ?? innerHeight;
    const scale = vh * camera.projectionMatrix.elements[5] / 2;
    const distance = pick.length * scale / pixels;
    const tiltDeg = (d => { const a = anchors, l = Math.log(Math.max(1, d));
      if (d <= a[0][0]) return a[0][1]; if (d >= a.at(-1)[0]) return a.at(-1)[1];
      for (let i = 1; i < a.length; i++) if (d <= a[i][0]) { const u = (l - Math.log(a[i - 1][0])) / (Math.log(a[i][0]) - Math.log(a[i - 1][0])); return a[i - 1][1] + u * (a[i][1] - a[i - 1][1]); } })(distance);
    await cam.flyTo({target: {x: pick.x, y: cam.pose().target.y, z: pick.z}, distance, polar: tiltDeg * Math.PI / 180}, {instant: true});
    await new Promise(r => setTimeout(r, 1200));
    return {id: pick.id, length: +pick.length.toFixed(1), distance: Math.round(distance), tilt: +tiltDeg.toFixed(1)};
  }, {kind, pixels, anchors: [[6, 80], [40, 68], [300, 58], [2500, 38]], process_bus_id: process.env.BUSID ?? ''});
  const crop = 120;
  await page.screenshot({path: `${out}/${kind}-${pixels}px.png`, clip: {x: 393 / 2 - crop / 2, y: 852 / 2 - crop / 2, width: crop, height: crop}});
  return {kind, pixels, ...info};
}
const shots = [];
for (const px of (process.env.CAR ?? '10,14,28,36').split(',').filter(Boolean).map(Number)) shots.push(await shoot('car', px));
for (const px of (process.env.BUS ?? '10,14,44,52').split(',').filter(Boolean).map(Number)) shots.push(await shoot('bus', px));
console.log(JSON.stringify(shots));
await instance.close();
