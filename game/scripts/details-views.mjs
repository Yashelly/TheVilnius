// Six real views of the details (docs/evidence/ux-details/views/): a trolleybus, a stop, a street, an anonymous block of flats, a church and a
// monument, by day and by night, at 800x600 and at phone width (390 px, low profile). Real clicks on the real things, real values from the
// facts bundle; nothing is written for the picture.
// Usage: node game/scripts/details-views.mjs --url <preview url with &facts=...> --out <dir> [--hours day,night] [--sizes desktop,phone] [--views block,church] [--phone-profile auto]
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '180', sizes: 'desktop,phone', hours: 'day,night'});
if (!opts.url || !opts.out) throw new Error('--url and --out are required');
mkdirSync(String(opts.out), {recursive: true});
const HOURS = {day: '12:00', night: '20:00'};
const SIZES = {desktop: {viewport: {width: 800, height: 600}, dpr: 1, touch: false, params: {}}, phone: {viewport: {width: 390, height: 780}, dpr: 2, touch: true, params: {profile: 'low'}}};

// What to look at. `at` is a place of the scene's experience block or a longitude and latitude; `id` the feature that is wanted (from the
// scene's own tile); `want` a pattern for the title when the thing is found by kind.
const VIEWS = [
  {name: 'trolleybus', kind: 'vehicle', places: ['green-bridge', 'gediminas', 'town-hall', 'cathedral', 'gate-of-dawn', 'europa', 'akropolis-mall', 'tv-tower'], mode: 'trolleybus', distance: 100},
  {name: 'stop', kind: 'stop', places: ['gediminas'], distance: 100},
  {name: 'street', kind: 'street', lonlat: [25.28162, 54.694424], want: /Kalvarij/, distance: 110},
  {name: 'block', kind: 'building', lonlat: [25.217447, 54.677496], id: 'building-osm-way-104032563', distance: 70},
  {name: 'church', kind: 'building', lonlat: [25.277785, 54.681353], id: 'building-osm-way-58887819', distance: 70},
  {name: 'monument', kind: 'monument', lonlat: [25.2792864, 54.6888994], id: 'osm-node-283241039-memorial-0', distance: 24, tight: true},
];

const {instance} = await launch({browser: opts.browser, gpu: opts.gpu});
const done = [];
try {
  for (const sizeName of String(opts.sizes).split(',')) {
    const size = SIZES[sizeName];
    for (const hour of String(opts.hours).split(',')) {
      const context = await instance.newContext({viewport: size.viewport, deviceScaleFactor: size.dpr, hasTouch: size.touch, isMobile: size.touch});
      const page = await context.newPage();
      await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
      await page.goto(withParams(String(opts.url), {survey: '0', time: HOURS[hour], ...(opts.phoneProfile === 'auto' ? {} : size.params)}), {waitUntil: 'load'});   // --phone-profile auto: the phone page without the forced low profile
      await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
      await page.evaluate(() => window.__sceneReady); await page.evaluate(() => window.__viewer.camera.settle());
      const places = await page.evaluate(() => Object.fromEntries(window.__viewer.camera.hud.places.map(p => [p.id, {lon: p.lon, lat: p.lat}])));
      const fly = async (lon, lat, distance) => {
        const [x, z] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [lon, lat]);
        await page.evaluate(([x, z, d]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z, distance]);
        await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(size.touch ? 4500 : 2500);
      };
      const scan = tight => page.evaluate(([low, tight]) => { const c = window.__viewer.camera, r = c.rect(), f = [], step = tight ? 3 : 7, x0 = tight ? r.width / 2 - 130 : 24, x1 = tight ? r.width / 2 + 130 : r.width - 70, y0 = tight ? r.height * .5 - 130 : 60, y1 = tight ? r.height * .5 + 130 : r.height - low; for (let y = y0; y < y1; y += step) for (let x = x0; x < x1; x += step) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type) f.push([r.left + x, r.top + y, p.type, p.id, p.outbuilding]); } return f; }, [60, Boolean(tight)]);
      for (const view of VIEWS.filter(v => !opts.views || String(opts.views).split(',').includes(v.name))) {
        let point = null, already = false;
        const base = view.places ? view.places.map(id => places[id]).filter(Boolean) : [{lon: view.lonlat[0], lat: view.lonlat[1]}];
        // A thing that falls under the map tools at the right edge is looked at again from a point a little to the side.
        const spots = size.touch ? base.flatMap(b => [[0, 0], [0.0006, 0], [-0.0006, 0], [0, 0.0004], [0, -0.0004]].map(([dx, dy]) => ({lon: b.lon + dx, lat: b.lat + dy}))) : base;
        for (const spot of spots) {
          await fly(spot.lon, spot.lat, view.distance);
          if (view.kind === 'vehicle') {
            const v = await page.evaluate(() => window.__viewer.camera.vehicleTargets());
            const hit = v.find(t => t.kind === view.mode);
            if (hit) { point = [hit.x, hit.y]; break; }
            // The probe sees buses the target list does not (a bus far from the camera): click them until one is the wanted mode.
            const cand = (await scan(false)).filter(p => p[2] === 'vehicle').filter((q, i, all) => all.findIndex(o => Math.hypot(o[0] - q[0], o[1] - q[1]) < 24) === i).slice(0, 10);
            for (const p of cand) {
              await page.mouse.click(p[0], p[1]); await page.waitForTimeout(500);
              const kind = await page.evaluate(() => window.__viewer.camera.selected()?.properties?.kind ?? window.__viewer.camera.selected()?.name?.subtitle?.toLowerCase());
              if (kind === view.mode) { point = [p[0], p[1]]; already = true; break; }
              await page.keyboard.press('Escape');
            }
            if (point) break;
            continue;
          }
          const found = (await scan(view.tight)).filter(p => p[2] === view.kind);
          const cx = size.viewport.width / 2, cy = size.viewport.height * .35;
          const sorted = (view.id ? found.filter(p => p[3] === view.id) : found).sort((a, b) => Math.hypot(a[0] - cx, a[1] - cy) - Math.hypot(b[0] - cx, b[1] - cy));
          if (view.want) {
            for (const p of sorted.filter((q, i, all) => all.findIndex(o => o[3] === q[3]) === i).slice(0, 14)) {
              await page.mouse.click(p[0], p[1]); await page.waitForTimeout(500);
              const title = await page.evaluate(() => window.__viewer.camera.selected()?.name?.title ?? '');
              if (view.want.test(title)) { point = [p[0], p[1]]; already = true; break; }
              await page.keyboard.press('Escape');
            }
            if (point) break;
          } else if (sorted[0]) { point = [sorted[0][0], sorted[0][1]]; break; }
        }
        if (!point) { console.log('not found', view.name, sizeName, hour); continue; }
        if (!already) { if (size.touch) await page.touchscreen.tap(point[0], point[1]); else await page.mouse.click(point[0], point[1]); }
        await page.waitForFunction(() => { const d = window.__viewer.camera.details()?.model, s = window.__viewer.camera.selected(); return d && s && d.id === s.id; }, null, {timeout: 8000}).catch(() => {});
        await page.waitForTimeout(500);
        await page.evaluate(() => window.__viewer.camera.details()?.open_());
        await page.waitForTimeout(1200);
        await page.evaluate(() => document.querySelector('#device-notice button')?.click());   // the low profile's own notice is dismissed for the picture
        await page.waitForTimeout(300);
        const info = await page.evaluate(() => { const d = window.__viewer.camera.details(); const b = document.querySelector('#details .det-body'); return {open: d?.open, hidden: b ? b.scrollHeight - b.clientHeight : null, title: d?.model?.title, lines: d?.model?.lines.length, place: d?.model?.place.length, city: d?.model?.city?.id, sources: d?.model?.sources.length}; });
        const file = `${view.name}-${hour}-${sizeName}.png`;
        await page.screenshot({path: join(String(opts.out), file)});
        done.push(`${file} ${JSON.stringify(info)}`);
        await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(300);
      }
      await context.close();
    }
  }
} finally { await instance.close(); }
console.log(done.join('\n'));
