// Pictures of the built details (docs/evidence/ux-details/): a building, a stop and a bus by day, in golden hour and at night, at
// 800x600 and at phone width (390 px, low profile), each with its details open; plus one building with a long story in the
// harness's open slot (`properties.details.stories`, here supplied by this script because no scene carries one yet: the real
// selection is re-announced with the slot filled, so the picture shows the real column).
// Usage: node game/scripts/details-shots.mjs --url <preview url> --out <dir> [--only day,golden,night] [--sizes desktop,phone]
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '180', sizes: 'desktop,phone', only: 'day,golden,night'});
if (!opts.url || !opts.out) throw new Error('--url and --out are required');
mkdirSync(String(opts.out), {recursive: true});
const HOURS = {day: '12:00', golden: '15:30', night: '20:00'};
const SIZES = {desktop: {viewport: {width: 800, height: 600}, dpr: 1, touch: false, params: {}}, phone: {viewport: {width: 390, height: 780}, dpr: 2, touch: true, params: {profile: 'low'}}};
const PLACE = {building: 'cathedral', stop: 'gediminas', vehicle: 'green-bridge'};
const STORY = {title: 'Before the church', text: 'A temple of the old Lithuanian faith stood here before the first church. Under the Soviets the building was a picture gallery; it was given back to the faithful in 1989. The bell tower beside it began as a tower of the city wall.', status: 'observed'};

const {instance} = await launch({browser: opts.browser, gpu: opts.gpu});
const done = [];
try {
  for (const sizeName of String(opts.sizes).split(',')) {
    const size = SIZES[sizeName];
    for (const hour of String(opts.only).split(',')) {
      const context = await instance.newContext({viewport: size.viewport, deviceScaleFactor: size.dpr, hasTouch: size.touch, isMobile: size.touch});
      const page = await context.newPage();
      await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} document.addEventListener('selection-change', e => { window.__ev = e.detail; }); });
      await page.goto(withParams(String(opts.url), {survey: '0', time: HOURS[hour], ...size.params}), {waitUntil: 'load'});
      await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
      await page.evaluate(() => window.__sceneReady); await page.evaluate(() => window.__viewer.camera.settle());
      const places = await page.evaluate(() => Object.fromEntries(window.__viewer.camera.hud.places.map(p => [p.id, {lon: p.lon, lat: p.lat}])));
      for (const kind of ['building', 'stop', 'vehicle']) {
        for (const story of kind === 'building' && hour === 'golden' ? [false, true] : [false]) {
          const at = places[PLACE[kind]];
          const [x, z] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [at.lon, at.lat]);
          await page.evaluate(([x, z, d]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z, kind === 'building' ? 150 : 110]);
          await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(1200);
          const pts = await page.evaluate(() => { const c = window.__viewer.camera, r = c.rect(), f = {building: [], stop: []}; for (let y = 70; y < r.height - 330; y += 14) for (let x = 24; x < r.width - 70; x += 14) { const p = c.pickProbe(x, y); if (p?.type === 'building' || p?.type === 'stop') f[p.type].push([r.left + x, r.top + y]); } f.vehicle = c.vehicleTargets().map(v => [v.x, v.y]); return f; });
          const cx = size.viewport.width / 2, cy = size.viewport.height / 2;
          const pt = [...(pts[kind] ?? [])].sort((a, b) => Math.hypot(a[0] - cx, a[1] - cy) - Math.hypot(b[0] - cx, b[1] - cy))[0];
          if (!pt) { console.log('no', kind, sizeName, hour); continue; }
          if (size.touch) await page.touchscreen.tap(pt[0], pt[1]); else await page.mouse.click(pt[0], pt[1]);
          await page.waitForTimeout(800);
          if (story) await page.evaluate(story => { const d = window.__ev; document.dispatchEvent(new CustomEvent('selection-change', {detail: {...d, feature: {...d.feature, properties: {...d.feature.properties, details: {stories: [story]}}}}})); }, STORY);
          await page.keyboard.press('Enter');
          await page.waitForTimeout(1200);
          const open = await page.evaluate(() => window.__viewer.camera.details()?.open);
          const name = `${kind}${story ? '-story' : ''}-${hour}-${sizeName}.png`;
          await page.screenshot({path: join(String(opts.out), name)});
          done.push(`${name}${open ? '' : ' (details did not open)'}`);
          await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(300);
        }
      }
      await context.close();
    }
  }
} finally { await instance.close(); }
console.log(done.join('\n'));
