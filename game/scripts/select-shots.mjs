// Screenshots of the selected name for a review (docs/evidence/ux-explore/REPORT.md, Round 4): a building, a street, a stop and
// a bus, by day and by night, at 800x600 and at phone width. The views and what is clicked come from the scene itself: the
// first featured places are visited at street level and each kind is taken from what the picker reports there.
// Usage: node game/scripts/select-shots.mjs --url <preview url> --out <dir> [--view "lon,lat,distance,heading,tilt"] [--busView "..."] [--only bus]
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '90'});
if (!opts.url || !opts.out) throw new Error('--url <preview url> and --out <dir> are required');
mkdirSync(String(opts.out), {recursive: true});
const {instance} = await launch(opts);
const SIZES = {'800x600': {width: 800, height: 600}, phone: {width: 390, height: 844, touch: true}};
const HOURS = {day: '14:05', night: '21:30'};
const KINDS = ['building', 'street', 'stop', 'bus'];

async function ready(page) {
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  await page.evaluate(() => window.__viewer.camera.settle());
  await page.waitForTimeout(1500);
}

// Where to click for a kind: the picker's own answer over a grid, the middle of what it finds (a vehicle: where it is now).
async function target(page, kind, margin) {
  if (kind === 'bus') {
    // A vehicle that exists now is framed: the camera goes to it, then it is looked for on the screen.
    let v = [];
    for (let i = 0; i < 12 && !v.length; i++) {
      const world = await page.evaluate(() => window.__viewer.camera.vehicleWorld());
      const near = world.find(w => w.kind === 'trolleybus' || w.kind === 'bus') ?? world[0];
      if (near) {
        await page.evaluate(w => window.__viewer.camera.flyTo({target: {x: w.x, z: w.z, y: w.y}, distance: 55, polar: 1.05, azimuth: .5}, {instant: true}), near);
        await page.evaluate(() => window.__viewer.camera.settle());
        await page.waitForTimeout(400);
      }
      v = await page.evaluate(() => window.__viewer.camera.vehicleTargets());
      if (!v.length) await page.waitForTimeout(700);
    }
    const inside = v.filter(p => p.y > margin.top && p.y < margin.bottom && p.x > 30 && p.x < margin.right).sort((a, b) => Math.abs(a.x - margin.cx) + Math.abs(a.y - margin.cy) - Math.abs(b.x - margin.cx) - Math.abs(b.y - margin.cy));
    return inside[0] ? [inside[0].x, inside[0].y] : null;
  }
  const type = kind;
  return page.evaluate(([type, m]) => {
    const camera = window.__viewer.camera, r = camera.rect(), hits = [];
    for (let y = m.top; y < m.bottom; y += 10) for (let x = 24; x < m.right; x += 10) {
      const p = camera.pickProbe(x, y);
      if (p && p.type === type) hits.push([r.left + x, r.top + y, Math.hypot(x - m.cx, y - m.cy), p.id]);
    }
    if (type === 'stop') {
      // The stop to show is the one that is most in the open: the one the picker finds on the most grid points (a shelter
      // behind a tree is found on few), its click at the middle of what was found.
      const byId = new Map();
      for (const hit of hits) byId.set(hit[3], [...(byId.get(hit[3]) ?? []), hit]);
      const best = [...byId.values()].sort((a, b) => b.length - a.length)[0];
      if (!best) return null;
      const mid = best.slice().sort((a, b) => a[0] - b[0])[Math.floor(best.length / 2)];
      return [mid[0], mid[1]];
    }
    hits.sort((a, b) => a[2] - b[2]);
    return hits.length ? [hits[Math.min(hits.length - 1, Math.floor(hits.length * 0.15))][0], hits[Math.min(hits.length - 1, Math.floor(hits.length * 0.15))][1]] : null;
  }, [type, margin]);
}

for (const [sizeName, size] of Object.entries(SIZES)) {
  for (const [hourName, hour] of Object.entries(HOURS)) {
    for (const kind of (opts.only ? String(opts.only).split(',') : KINDS)) {
      for (let attempt = 1; ; attempt++) {
        const context = await instance.newContext({viewport: {width: size.width, height: size.height}, hasTouch: Boolean(size.touch), isMobile: Boolean(size.touch), deviceScaleFactor: size.touch ? 2 : 1});
        const page = await context.newPage();
        try {
          await page.addInitScript(() => { try { sessionStorage.clear(); sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
          await page.goto(withParams(opts.url, {survey: '0', time: hour, cam: kind === 'bus' ? (opts.busView ?? opts.view ?? '25.28675,54.68667,110,20,62') : (opts.view ?? '25.28675,54.68667,110,20,62')}), {waitUntil: 'load'});
          await ready(page);
          const margin = {top: 90, bottom: size.height - 130, right: size.width - 24, cx: size.width / 2, cy: size.height * 0.55};
          const at = await target(page, kind, margin);
          if (!at) throw new Error(`no ${kind} in view`);
          if (size.touch) await page.touchscreen.tap(at[0], at[1]); else await page.mouse.click(at[0], at[1]);
          await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 6000});
          await page.mouse.move(2, 2);
          await page.waitForTimeout(700);
          if (!(await page.evaluate(() => window.__viewer.camera.selected()?.name))) throw new Error(`the ${kind} left before the picture`);
          const name = `${kind}-${hourName}-${sizeName}`;
          await page.screenshot({path: join(String(opts.out), `${name}.png`)});
          const selected = await page.evaluate(() => window.__viewer.camera.selected()?.name);
          process.stderr.write(`wrote ${name} ${JSON.stringify(selected)}\n`);
          await context.close();
          break;
        } catch (error) {
          await context.close();
          if (attempt >= 3) { process.stderr.write(`FAILED ${kind} ${hourName} ${sizeName}: ${error.message.split('\n')[0]}\n`); break; }
          process.stderr.write(`retrying ${kind} ${hourName} ${sizeName}: ${error.message.split('\n')[0]}\n`);
        }
      }
    }
  }
}
await instance.close();
