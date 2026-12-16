// The built details block at the thing (C1), in the real game: frames for review, draw calls per frame, the click-to-name time of a far
// pick, and two placement risks (a click on the map under the block; map labels under the block after it moved).
//   frames   800×600 day and night: the cathedral's bell tower (short, More), an anonymous block, the thing at the left, right and top edge, a street,
//            a moving trolleybus; 390 px phone on ?profile=low, day and night: the short block at the thing and More as the bottom sheet.
//   draws    ?profile=low&perf=1, the camera still: main and shadow draw calls per frame with nothing selected, the bell tower selected,
//            the short block, the unfolded block (median over 90 frames each).
//   latency  clicks on far surfaces at a wide view: the time from the click to the name, the refine waits and fallbacks (pickStats).
//   risks    a click on a screen point under the block: does it reach the map; labels whose boxes overlap the block after an orbit.
// Usage: node game/scripts/c1-shots.mjs --url <preview url with &facts=...> --out <dir> [--do frames,draws,latency,risks]
//        (frames = belfry,block,edges,street,trolleybus,phone; any of them alone; edge-left and fill: the left edge and the block of
//        flats filling the frame, by day only; also draws, cost, legibility, latency, risks)
import {mkdirSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {PNG} from 'pngjs';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '180', do: 'frames,draws,latency,risks'});
if (!opts.url || !opts.out) throw new Error('--url and --out are required');
const out = String(opts.out);
mkdirSync(out, {recursive: true});
const todo = new Set(String(opts.do).split(','));
const SIZES = {s800: {viewport: {width: 800, height: 600}, dpr: 1, touch: false, params: {}},
  phone: {viewport: {width: 390, height: 780}, dpr: 2, touch: true, params: {profile: 'low'}}};
const THINGS = {
  // The cathedral's bell tower on Cathedral Square, by its id in the scene (configs/vilnius-landmarks.json, "Vilnius Cathedral Bell Tower").
  belfry: {kind: 'building', lonlat: [25.2866932, 54.6857004], id: 'building-grpk-b95feca9-eb69-43a4-8414-5a7df1c3276b', distance: 150},
  cathedral: {kind: 'building', lonlat: [25.28735, 54.68582], id: 'building-grpk-dfa25394-3e0c-4a7c-a7ff-895c887cfc0a', distance: 250},
  block: {kind: 'building', lonlat: [25.217447, 54.677496], id: 'building-osm-way-104032563', distance: 110},
  street: {kind: 'street', lonlat: [25.28162, 54.694424], want: /Kalvarij/, distance: 140},
};
const notes = [], result = {};
const note = (line) => { notes.push(line); console.log(line); };

const {instance} = await launch({browser: opts.browser, gpu: opts.gpu});
try {
  async function openPage(sizeName, time, extra = {}) {
    const size = SIZES[sizeName];
    const context = await instance.newContext({viewport: size.viewport, deviceScaleFactor: size.dpr, hasTouch: size.touch, isMobile: size.touch});
    const page = await context.newPage();
    await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
    await page.goto(withParams(String(opts.url), {survey: '0', time, ...size.params, ...extra}), {waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
    await page.evaluate(() => window.__sceneReady); await page.evaluate(() => window.__viewer.camera.settle());
    await page.evaluate(() => document.querySelector('#device-notice button')?.click());
    return {context, page};
  }
  const fly = async (page, lon, lat, distance, azimuth = 0.35, polar = 1.0) => {
    const [x, z] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [lon, lat]);
    await page.evaluate(([x, z, d, az, po]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: po, azimuth: az}, {instant: true}), [x, z, distance, azimuth, polar]);
    await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(2000);
  };
  async function selectThing(page, thing, touch) {
    const found = await page.evaluate(([kind]) => { const c = window.__viewer.camera, r = c.rect(), f = []; for (let y = 60; y < r.height - 100; y += 6) for (let x = 20; x < r.width - 60; x += 6) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type === kind) f.push([x, y, p.id]); } return f; }, [thing.kind]);
    const ids = [...new Set(found.map(p => p[2]))];
    const ordered = thing.id ? found.filter(p => p[2] === thing.id).slice(Math.floor(found.filter(p => p[2] === thing.id).length / 2)) : ids.map(id => found.filter(p => p[2] === id)[Math.floor(found.filter(p => p[2] === id).length / 2)]);
    for (const p of ordered.slice(0, thing.id ? 1 : 16)) {
      if (touch) await page.touchscreen.tap(p[0], p[1]); else await page.mouse.click(p[0], p[1]);
      await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 6000}).catch(() => {});
      const title = await page.evaluate(() => window.__viewer.camera.selected()?.name?.title ?? '');
      if (!thing.want || thing.want.test(title)) {
        await page.waitForFunction(() => { const d = window.__viewer.camera.details(); return d?.shown && d.model; }, null, {timeout: 8000}).catch(() => {});
        await page.waitForTimeout(500);
        return {id: p[2], title};
      }
      await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    }
    return null;
  }
  async function bringTo(page, tx, ty) {
    const anchorNow = () => page.evaluate(() => window.__viewer.camera.thingScreen().anchor && [window.__viewer.camera.thingScreen().anchor.x, window.__viewer.camera.thingScreen().anchor.y]);
    const move = async (dx, dz) => { await page.evaluate(([dx, dz]) => { const p = window.__viewer.camera.pose(); window.__viewer.camera.flyTo({...p, target: {x: p.target.x + dx, z: p.target.z + dz, y: p.target.y}}, {instant: true}); }, [dx, dz]); await page.waitForTimeout(250); return anchorNow(); };
    const a0 = await anchorNow(); if (!a0) return false;
    const ax = await move(10, 0), az = await move(-10, 10); await move(0, -10);
    if (!ax || !az) return false;
    const j = [[(ax[0] - a0[0]) / 10, (az[0] - a0[0]) / 10], [(ax[1] - a0[1]) / 10, (az[1] - a0[1]) / 10]], det = j[0][0] * j[1][1] - j[0][1] * j[1][0];
    if (Math.abs(det) < 1e-6) return false;
    const ex = tx - a0[0], ey = ty - a0[1];
    await move((j[1][1] * ex - j[0][1] * ey) / det, (-j[1][0] * ex + j[0][0] * ey) / det);
    await page.waitForTimeout(1200);
    return true;
  }
  // The block's rect, the thing's screen box and the placement, as the page sees them now.
  const state = (page) => page.evaluate(() => {
    const c = window.__viewer.camera, d = c.details(), t = c.thingScreen(), el = document.querySelector('.det'), r = el && !el.hidden ? el.getBoundingClientRect() : null;
    return {state: d?.state, placement: d?.placement?.mode ?? d?.placement ?? null, clear: d?.placement?.clear ?? null, block: r && {left: r.left, top: r.top, right: r.right, bottom: r.bottom}, thing: t.box};
  });
  const overlap = (a, b) => a && b ? Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)) : 0;
  const shot = async (page, name) => {
    await page.waitForTimeout(500);
    await page.screenshot({path: join(out, `${name}.png`)});
    const s = await state(page), vp = page.viewportSize();
    const inside = s.block ? s.block.left >= -1 && s.block.top >= -1 && s.block.right <= vp.width + 1 && s.block.bottom <= vp.height + 1 : null;
    note(`${name}: ${JSON.stringify({state: s.state, placement: s.placement, clear: s.clear, coversPx: Math.round(overlap(s.block, s.thing)), inside, heightShare: s.block ? +((s.block.bottom - s.block.top) / vp.height).toFixed(3) : null, block: s.block && Object.values(s.block).map(Math.round), thing: s.thing && Object.values(s.thing).map(Math.round)})}`);
  };
  // A copy of the frame with numbered marks on the parts of the block (the clean frame stays as it is), and one line per mark in the
  // notes: 1 name, 2 address, 3 short lines, 4 More / Less, 5 Sources, 6 city line, 7 leader, 8 the thing (its screen box).
  const markShot = async (page, name) => {
    const marks = await page.evaluate(() => {
      const q = sel => { const n = document.querySelector(sel); if (!n || n.hidden || !n.getClientRects().length) return null; const r = n.getBoundingClientRect(); return r.width && r.height ? r : null; };
      const t = window.__viewer.camera.thingScreen(), v = window.__viewer.camera.rect();
      const parts = [
        ['name (title of the block)', q('#details .det-title')],
        ['address', q('#details .det-address')],
        ['short lines (the rows of the short form)', q('#details .det-rows')],
        ['More / Less', q('#details .det-more') ?? q('#details .det-less')],
        ['Sources N (folded source lines)', q('#details .det-sources-toggle')],
        ['city line', q('#details .det-city')],
        ['leader (from the thing to the block)', q('.det-leader')],
        ['the thing (its screen box)', t.box && {left: t.box.left + v.left, top: t.box.top + v.top, right: t.box.right + v.left, bottom: t.box.bottom + v.top}],
      ];
      const layer = document.createElement('div');
      layer.id = 'c1-marks'; layer.style.cssText = 'position:fixed;inset:0;z-index:99;pointer-events:none;font:700 13px system-ui,sans-serif';
      const out = [];
      parts.forEach(([what, r], i) => {
        if (!r) { out.push({n: i + 1, what, shown: false}); return; }
        const n = i + 1, box = document.createElement('div'), dot = document.createElement('div');
        box.style.cssText = `position:absolute;left:${r.left}px;top:${r.top}px;width:${r.right - r.left}px;height:${r.bottom - r.top}px;outline:1.5px dashed #ff4fd8;outline-offset:1px`;
        // Beside the text, never on it. The controls row (4 More / Less, 5 Sources) holds two controls side by side: their marks go under
        // each control. The thing (8) is marked inside its own box, at its lower right, away from the block. The rest: left of the box,
        // else right of it, else above it.
        const cy = Math.min(Math.max((r.top + r.bottom) / 2 - 10, 2), innerHeight - 22), clampX = v => Math.min(Math.max(v, 2), innerWidth - 22), clampY = v => Math.min(Math.max(v, 2), innerHeight - 22);
        const [x, y] = n === 4 || n === 5 ? [clampX((r.left + r.right) / 2 - 10), clampY(r.bottom + 3)]
          : n === 8 ? [clampX(Math.min(r.right, innerWidth) - 30), clampY(Math.min(r.bottom, innerHeight) - 30)]
          : r.left - 26 >= 2 ? [r.left - 26, cy] : r.right + 6 <= innerWidth - 22 ? [r.right + 6, cy] : [clampX(r.left), Math.max(2, r.top - 24)];
        dot.textContent = String(n);
        dot.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:20px;height:20px;border-radius:50%;background:#ff4fd8;color:#000;display:grid;place-items:center;box-shadow:0 0 0 1.5px #000`;
        layer.append(box, dot);
        out.push({n, what, shown: true, at: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]});
      });
      document.body.append(layer);
      return out;
    });
    await page.screenshot({path: join(out, `${name}-marked.png`)});
    await page.evaluate(() => document.getElementById('c1-marks')?.remove());
    note(`${name}-marked.png:`);
    for (const m of marks) note(`  ${m.n}  ${m.what}: ${m.shown ? `[${m.at.join(', ')}]` : 'not shown'}`);
  };
  const more = (page) => page.evaluate(() => document.querySelector('.det-more')?.click()).then(() => page.waitForTimeout(700));
  const less = (page) => page.evaluate(() => document.querySelector('.det-less')?.click()).then(() => page.waitForTimeout(500));
  const clear = async (page) => { await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(300); };
  async function shortAndMore(page, base, marked = false) {
    await shot(page, `${base}-short`); if (marked) await markShot(page, `${base}-short`);
    await more(page);
    await shot(page, `${base}-more`); if (marked) await markShot(page, `${base}-more`);
    await less(page);
  }

  // --do frames takes every frame; or pick: belfry, block, edges, street, trolleybus, phone.
  const wants = k => todo.has('frames') || todo.has(k);
  const desk = ['belfry', 'block', 'edges', 'edge-left', 'fill', 'street', 'trolleybus'];
  if ([...desk, 'phone'].some(wants)) {
    for (const [time, tag] of [['12:00', 'day'], ['22:00', 'night']].filter(([, g]) => ['belfry', 'block', 'edges', 'street', 'trolleybus'].some(wants) || (g === 'day' && ['edge-left', 'fill'].some(wants)))) {
      const {context, page} = await openPage('s800', time);
      for (const name of ['belfry', 'block'].filter(n => wants(n) || (n === 'block' && wants('fill') && tag === 'day'))) {
        const t = THINGS[name];
        await fly(page, ...t.lonlat, t.distance);
        const s = await selectThing(page, t, false);
        if (!s) { note(`not found: ${name} ${tag}`); continue; }
        note(`${name}-${tag}: ${s.title}`);
        await shortAndMore(page, `c1-${name}-${tag}`, true);
        await clear(page);
      }
      if (tag === 'day') {
        const t = THINGS.block;
        for (const [edge, tx, ty] of [['left', 60, 330], ['right', 740, 330], ['top', 400, 90]].filter(([e]) => wants('edges') || (e === 'left' && wants('edge-left')))) {
          await fly(page, ...t.lonlat, t.distance);
          const s = await selectThing(page, t, false);
          if (!s || !(await bringTo(page, tx, ty))) { note(`edge ${edge}: not placed`); await clear(page); continue; }
          await shortAndMore(page, `c1-edge-${edge}-${tag}`, true);
          await clear(page);
        }
        if (wants('street')) {
        const st = THINGS.street;
        await fly(page, ...st.lonlat, st.distance);
        const s = await selectThing(page, st, false);
        if (s) { note(`street: ${s.title}`); await shortAndMore(page, `c1-street-${tag}`); } else note('not found: street');
        await clear(page);
        }
        const places = await page.evaluate(() => window.__viewer.camera.hud.places.map(p => ({lon: p.lon, lat: p.lat})));
        let hit = null;
        for (const p of places.slice(0, wants('trolleybus') ? 12 : 0)) {
          await fly(page, p.lon, p.lat, 120);
          hit = (await page.evaluate(() => window.__viewer.camera.vehicleTargets())).find(v => v.kind === 'trolleybus');
          if (hit) break;
        }
        if (hit) {
          await page.mouse.click(hit.x, hit.y);
          await page.waitForFunction(() => window.__viewer.camera.details()?.shown, null, {timeout: 6000}).catch(() => {});
          const modes = [];
          for (const k of [1, 2, 3]) { await page.waitForTimeout(600); await page.screenshot({path: join(out, `c1-trolleybus-${tag}-${k}.png`)}); const s2 = await state(page); modes.push({placement: s2.placement, coversPx: Math.round(overlap(s2.block, s2.thing))}); }
          note(`trolleybus: ${await page.evaluate(() => window.__viewer.camera.selected()?.name?.title)} ${JSON.stringify(modes)}`);
          await more(page); await shot(page, `c1-trolleybus-${tag}-more`);
        } else if (wants('trolleybus')) note('not found: trolleybus');
        await clear(page);
      }
      await context.close();
    }
    // 390 px phone on ?profile=low: the short block at the thing, then More as the bottom sheet (day and night).
    for (const [time, tag] of [['12:00', 'day'], ['22:00', 'night']].filter(() => wants('phone'))) {
      const {context, page} = await openPage('phone', time);
      const t = THINGS.belfry;
      await fly(page, ...t.lonlat, 170);
      const s = await selectThing(page, t, true);
      if (s) {
        note(`belfry-phone-${tag}: ${s.title}`);
        await shot(page, `c1-belfry-phone-${tag}-short`); await markShot(page, `c1-belfry-phone-${tag}-short`);
        await page.evaluate(() => document.querySelector('.det-more')?.click()); await page.waitForTimeout(1200);
        await shot(page, `c1-belfry-phone-${tag}-sheet`); await markShot(page, `c1-belfry-phone-${tag}-sheet`);
      } else note(`not found: belfry phone ${tag}`);
      await context.close();
    }
  }

  if (todo.has('draws')) {
    const {context, page} = await openPage('s800', '12:00', {profile: 'low', perf: '1'});
    const t = THINGS.belfry;
    await fly(page, ...t.lonlat, t.distance);
    const sample = () => page.evaluate(() => new Promise(done => {
      const main = [], shadow = []; let n = 0;
      const tick = () => { const s = window.__perf?.snapshot(); if (s) { main.push(s.main.calls); shadow.push(s.shadow.calls); } if (++n < 90) requestAnimationFrame(tick); else { const med = a => a.sort((x, y) => x - y)[a.length >> 1] ?? null; done({main: med(main), shadow: med(shadow), min: Math.min(...main), max: Math.max(...main)}); } };
      requestAnimationFrame(tick);
    }));
    // Tiles first: the camera settles and the loads it wants arrive before the first count; after each step the same, and the pose is
    // recorded, so a camera nudge (the pose moved) is told from tiles arriving (the count moved with the pose still).
    const settle = async () => { await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(1500); await page.evaluate(() => window.__viewer.camera.settle()); };
    const pose = () => page.evaluate(() => { const p = window.__viewer.camera.pose(); return {x: +p.target.x.toFixed(2), z: +p.target.z.toFixed(2), d: +(p.distance ?? 0).toFixed(1), az: +(p.azimuth ?? 0).toFixed(4)}; });
    const step = async label => { await settle(); return {step: label, ...await sample(), pose: await pose(), state: (await state(page)).state ?? 'off'}; };
    const draws = [await step('nothing selected')];
    const s = await selectThing(page, t, false);
    if (s) {
      draws.push(await step('selected, short'));
      for (const k of [1, 2]) {
        await more(page); draws.push(await step(`More ${k}`));
        await less(page); draws.push(await step(`Less ${k}`));
      }
      for (const d of draws) d.camMoved = JSON.stringify(d.pose) !== JSON.stringify(draws[0].pose);
    } else note('draws: belfry not found');
    result.draws = draws;
    note('draws (low, 800×600, the camera still, tiles settled before each count):');
    for (const d of draws) note(`  ${d.step}: main ${d.main} (${d.min}–${d.max}), shadow ${d.shadow}, state ${d.state}, camera moved since the first count: ${d.camMoved ?? false}`);
    await context.close();
  }

  if (todo.has('legibility')) {
    // The short block on the bell tower by day, 800×600: the contrast of each row's text with what is behind it, in the screenshot itself
    // (check-hud's ring method: the 75th percentile of the pixels 2 to 4 px from the ink), and against the lightest ground under the row
    // with the block hidden (its 95th percentile: the brightest roof under the text, without the glyph shadow). Need: 4.5 for text.
    const relative = (r, g, b) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
    const {context, page} = await openPage('s800', '12:00');
    const t = THINGS.belfry;
    await fly(page, ...t.lonlat, t.distance);
    const s = await selectThing(page, t, false);
    if (s) {
      await page.waitForTimeout(800);
      const load = (await import('node:os')).loadavg()[0].toFixed(2);
      result.legibility = {view: 'bell tower, 800×600, 12:00', load1: +load};
      // The short block, then More (the city row, "In Vilnius", only shows unfolded).
      for (const form of ['short', 'more']) {
        if (form === 'more') { await more(page); await page.waitForTimeout(400); }
        const rows = await page.evaluate(() => [...document.querySelectorAll('#details .det-title, #details .det-address, #details .det-row')]
          .filter(n => n.getClientRects().length && getComputedStyle(n).display !== 'none')
          .map(n => { const v = n.querySelector('.det-val') ?? n, r = v.getBoundingClientRect(), c = getComputedStyle(v).color.match(/[\d.]+/g).map(Number);
            let o = 1; for (let a = v; a && a.id !== 'details'; a = a.parentElement) o *= +getComputedStyle(a).opacity;
            return {label: n.querySelector('.det-lab')?.textContent ?? (n.classList.contains('det-title') ? 'title' : 'address'), text: v.textContent.slice(0, 40), r: {left: r.left, top: r.top, right: r.right, bottom: r.bottom}, ink: c.slice(0, 3), opacity: +o.toFixed(2), fade: document.querySelector('#details .det-body')?.dataset.fade ?? ''}; }));
        await page.screenshot({path: join(out, `c1-legibility-belfry-day-${form}.png`)});
        const shown = PNG.sync.read(await page.screenshot());
        await page.evaluate(() => { document.getElementById('details').style.visibility = 'hidden'; document.querySelector('.det-leader').style.visibility = 'hidden'; });
        await page.waitForTimeout(300);
        const under = PNG.sync.read(await page.screenshot());
        await page.evaluate(() => { document.getElementById('details').style.visibility = ''; document.querySelector('.det-leader').style.visibility = ''; });
        const lum = (png, x, y) => { const i = (y * png.width + x) * 4; return relative(png.data[i], png.data[i + 1], png.data[i + 2]); };
        const legibility = rows.map(row => {
          const inkL = relative(...row.ink), x0 = Math.max(0, Math.floor(row.r.left - 6)), x1 = Math.min(shown.width, Math.ceil(row.r.right + 6)), y0 = Math.max(0, Math.floor(row.r.top - 6)), y1 = Math.min(shown.height, Math.ceil(row.r.bottom + 6));
          const ink = new Set(), ring = [], ground = [], inkSeen = [];
          for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const l = lum(shown, x, y); if (l >= 0.62) ink.add(y * shown.width + x); if (x >= row.r.left && x < row.r.right && y >= row.r.top && y < row.r.bottom) inkSeen.push(l); }
          for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
            if (x >= row.r.left && x < row.r.right && y >= row.r.top && y < row.r.bottom) ground.push(lum(under, x, y));
            if (ink.has(y * shown.width + x)) continue;
            let near = false, touching = false;
            for (let dy = -4; dy <= 4 && !touching; dy++) for (let dx = -4; dx <= 4; dx++) { if (!ink.has((y + dy) * shown.width + x + dx)) continue; if (Math.abs(dx) <= 1 && Math.abs(dy) <= 1) { touching = true; break; } near = true; }
            if (near && !touching) ring.push(lum(shown, x, y));
          }
          ring.sort((a, b) => a - b); ground.sort((a, b) => a - b); inkSeen.sort((a, b) => a - b);
          const q = (a, f) => a[Math.min(a.length - 1, Math.floor(a.length * f))];
          // The ink as drawn: the 97th percentile of the row's own pixels (a faded or dimmed row reads darker than its colour says).
          const drawn = inkSeen.length ? q(inkSeen, .97) : inkL;
          return {label: row.label, text: row.text, opacity: row.opacity, fade: row.fade, ring: ring.length >= 12 ? +((drawn + 0.05) / (q(ring, .75) + 0.05)).toFixed(2) : null,
            againstLightestGround: ground.length ? +((drawn + 0.05) / (q(ground, .95) + 0.05)).toFixed(2) : null, inkDrawn: +drawn.toFixed(3), inkColour: +inkL.toFixed(3), need: 4.5};
        });
        result.legibility[form] = legibility;
        note(`legibility, ${form} (bell tower, day, 800×600, load ${load}; ring = with the glyph shadow, as check-hud reads; lightest ground = the 95th percentile under the row with the block hidden; ink as drawn; need 4.5):`);
        for (const l of legibility) note(`  ${l.label}: ring ${l.ring}, against the lightest ground ${l.againstLightestGround}, ink drawn ${l.inkDrawn} of ${l.inkColour}, opacity ${l.opacity}, body fade '${l.fade}' — "${l.text}"`);
      }
    } else note('legibility: belfry not found');
    await context.close();
  }

  if (todo.has('cost')) {
    // What the open block costs per frame while the camera orbits, on ?profile=low at 800×600: style recalcs and layouts per frame and
    // their time (CDP Performance.getMetrics), for the name alone, the short block and the unfolded block, over the same orbit.
    const {context, page} = await openPage('s800', '12:00', {profile: 'low'});
    const cdp = await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const t = THINGS.belfry;
    await fly(page, ...t.lonlat, t.distance);
    const s = await selectThing(page, t, false);
    if (s) {
      const metrics = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
      const orbit = async sign => {
        await page.evaluate(() => window.__viewer.camera.settle());
        const before = await metrics();
        const frames = await page.evaluate(sign => new Promise(done => { const c = window.__viewer.camera, p = c.pose(); c.flyTo({...p, azimuth: p.azimuth + 0.9 * sign}, {duration: 3}); let n = 0; const end = performance.now() + 3200; const tick = () => { n++; if (performance.now() < end) requestAnimationFrame(tick); else done(n); }; requestAnimationFrame(tick); }), sign);
        const after = await metrics(), d = k => (after[k] - before[k]) / frames;
        return {frames, stylePerFrame: +d('RecalcStyleCount').toFixed(2), layoutPerFrame: +d('LayoutCount').toFixed(2), styleMsPerFrame: +(d('RecalcStyleDuration') * 1000).toFixed(3), layoutMsPerFrame: +(d('LayoutDuration') * 1000).toFixed(3), scriptMsPerFrame: +(d('ScriptDuration') * 1000).toFixed(2), taskMsPerFrame: +(d('TaskDuration') * 1000).toFixed(2)};
      };
      const cost = {};
      await page.evaluate(() => window.__viewer.camera.details().off_()); await page.waitForTimeout(400);
      cost.nameOnly = await orbit(1);
      await page.evaluate(() => window.__viewer.camera.details().close_()); await page.waitForTimeout(600);
      cost.short = await orbit(-1);
      await page.evaluate(() => window.__viewer.camera.details().open_()); await page.waitForTimeout(900);
      cost.full = await orbit(1);
      result.cost = cost;
      note('orbit cost (low, 800×600, azimuth 0.9 over 3 s):');
      for (const [k, c] of Object.entries(cost)) note(`  ${k}: ${JSON.stringify(c)}`);
    } else note('cost: belfry not found');
    await context.close();
  }

  if (todo.has('latency')) {
    // A wide home-like view; probe points on far buildings, click each on a fresh page (first load) and once more when settled.
    const runs = [];
    for (const [label, extra, wait] of [['first-load', {}, 6000], ['first-load-low', {profile: 'low'}, 6000], ['settled', {}, 0]]) {
      const {context, page} = await openPage('s800', '12:00', extra);
      if (wait === 0) await page.waitForTimeout(3000);
      await fly(page, 25.2870, 54.6870, 1400, 0.35, 1.15);
      const targets = await page.evaluate(() => { const c = window.__viewer.camera, r = c.rect(), f = []; for (let y = 120; y < r.height - 120; y += 40) for (let x = 60; x < r.width - 60; x += 60) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type === 'building') f.push([x, y]); } return f.filter((_, i) => i % 3 === 0).slice(0, 10); });
      for (const [x, y] of targets) {
        const before = await page.evaluate(() => ({...window.__viewer.camera.pickStats()}));
        const t0 = Date.now();
        await page.mouse.click(x, y);
        const named = await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 8000}).then(() => Date.now() - t0).catch(() => null);
        const after = await page.evaluate(() => ({...window.__viewer.camera.pickStats(), title: window.__viewer.camera.selected()?.name?.title}));
        runs.push({label, ms: named, refined: (after.refines ?? 0) - (before.refines ?? 0), waited: (after.refineWaits ?? 0) - (before.refineWaits ?? 0), fellBack: (after.refineFallbacks ?? 0) - (before.refineFallbacks ?? 0), title: after.title});
        await clear(page);
      }
      await context.close();
    }
    const by = {};
    for (const r of runs) (by[r.label] ??= []).push(r);
    result.latency = Object.fromEntries(Object.entries(by).map(([k, rs]) => { const ms = rs.map(r => r.ms).filter(v => v !== null).sort((a, b) => a - b); return [k, {clicks: rs.length, named: ms.length, medianMs: ms[ms.length >> 1] ?? null, worstMs: ms.at(-1) ?? null, refined: rs.reduce((a, r) => a + r.refined, 0), waited: rs.reduce((a, r) => a + r.waited, 0), fellBack: rs.reduce((a, r) => a + r.fellBack, 0)}]; }));
    result.latencyRuns = runs;
    note(`latency: ${JSON.stringify(result.latency)}`);
  }

  if (todo.has('risks')) {
    const {context, page} = await openPage('s800', '12:00');
    const t = THINGS.cathedral;
    await fly(page, ...t.lonlat, t.distance);
    const s = await selectThing(page, t, false);
    if (s) {
      // 1. A click on a point under the block (a row's empty right part, then the gap between rows): what does it hit, does the selection stay.
      const st = await state(page);
      const points = st.block ? [[st.block.right - 6, (st.block.top + st.block.bottom) / 2], [st.block.left + 8, st.block.bottom - 4]] : [];
      const clicks = [];
      for (const [x, y] of points) {
        const top = await page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return e ? `${e.tagName.toLowerCase()}.${[...e.classList].join('.')}` : null; }, [x, y]);
        await page.mouse.click(x, y); await page.waitForTimeout(500);
        clicks.push({x: Math.round(x), y: Math.round(y), top, stillSelected: (await page.evaluate(() => window.__viewer.camera.selected()?.id)) === s.id});
      }
      result.clickUnder = clicks;
      note(`click under the block: ${JSON.stringify(clicks)}`);
      // 2. Map labels under the block after an orbit (the reserved rect is taken when the block shows).
      await more(page);
      const labelsUnder = () => page.evaluate(() => { const b = document.querySelector('.det')?.getBoundingClientRect(); if (!b) return null; return [...document.querySelectorAll('.map-label, .district-label')].filter(e => e.offsetParent && getComputedStyle(e).opacity !== '0').map(e => ({t: e.textContent.trim().slice(0, 30), r: e.getBoundingClientRect()})).filter(({r}) => r.width && !(r.right < b.left || r.left > b.right || r.bottom < b.top || r.top > b.bottom)).map(e => e.t); });
      const at0 = await labelsUnder();
      await page.evaluate(() => { const c = window.__viewer.camera, p = c.pose(); c.flyTo({...p, azimuth: p.azimuth + 0.9}, {duration: 3}); });
      await page.waitForTimeout(3400);
      await page.screenshot({path: join(out, 'c1-risk-labels-after-orbit.png')});
      const at1 = await labelsUnder();
      result.labelsUnder = {atShow: at0, afterOrbit: at1};
      note(`labels under the block: ${JSON.stringify(result.labelsUnder)}`);
    } else note('risks: cathedral not found');
    await context.close();
  }
} finally { await instance.close(); }
writeFileSync(join(out, 'c1-notes.txt'), notes.join('\n') + '\n');
writeFileSync(join(out, 'c1-measure.json'), JSON.stringify(result, null, 2) + '\n');
