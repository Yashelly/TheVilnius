// Where the details stand: variant C (short at the thing, long on demand) as MOCKUPS over the real game (not production code), in two
// versions of where the long form goes, for Viktoryia to confirm by eye (docs/evidence/ux-details/placement/PLACEMENT.md). The page is
// real, the selection is a real click, the text is the real details model of that selection (camera.details().model, its `short` ids
// chosen per kind in details-kinds.js); only the placement is mocked. Bare style: the interface's own type, glyph outline and shadow,
// no panel, box or patch. The existing left-edge column is not used on desktop.
//   C   at the thing: the name on its leader and the two or three most telling lines of the kind, then "More"
//   C1  "More" unfolds the rest in place, under the short lines (lines, city line, story, sources folded under a mark)
//   C2  "More" opens the rest in a block beside the thing, on the side with more free screen, top-aligned with the roof, on a leader
// Every block follows its anchor with transforms only: the anchor is read from the name element's own transform (a string, no layout),
// block sizes are measured once per selection. `--measure` records, over a moving camera, style recalcs and layouts per frame
// (CDP Performance.getMetrics) for the current name, the current column, and C, C1, C2.
// Usage: node game/scripts/placement-mocks.mjs --url <preview url with &facts=...> --out <dir> [--variants C1,C2]
//        [--shots belfry,block,edges,street,trolleybus,story,phone] [--measure]
import {mkdirSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '180', variants: 'C1,C2', shots: 'belfry,block,edges,street,trolleybus,story,phone'});
if (!opts.url || !opts.out) throw new Error('--url and --out are required');
const out = String(opts.out);
mkdirSync(out, {recursive: true});
const variants = String(opts.variants).split(','), shots = new Set(String(opts.shots).split(','));
const SIZES = {s800: {viewport: {width: 800, height: 600}, dpr: 1, touch: false, params: {}}, s1280: {viewport: {width: 1280, height: 800}, dpr: 1, touch: false, params: {}},
  phone: {viewport: {width: 390, height: 780}, dpr: 2, touch: true, params: {profile: 'low'}}};
// The things. The belfry is found by its title near its point; the block by its feature id (the one of the pass 5 views).
const THINGS = {
  belfry: {kind: 'building', lonlat: [25.28838, 54.68569], want: /varpin|belfry|bell/i, distance: 150},
  block: {kind: 'building', lonlat: [25.217447, 54.677496], id: 'building-osm-way-104032563', distance: 110},
  street: {kind: 'street', lonlat: [25.28162, 54.694424], want: /Kalvarij/, distance: 140},
};

// --- In the page: the mock block, its styles and its per-frame placement ------------------------------------------------------
function installMock() {
  if (window.__pm) return;
  const style = document.createElement('style');
  style.textContent = `
    .game-view .pm { position: absolute; left: 0; top: 0; z-index: 6; pointer-events: none; will-change: transform; width: var(--pm-w, 250px); }
    .game-view .pm .det-title { font-size: 21px; margin: 0; }
    .game-view .pm .pm-kind { display: block; font-size: 11.5px; font-weight: 600; letter-spacing: .24em; text-transform: uppercase; color: var(--ui-accent); margin-bottom: 2px; }
    .game-view .pm .det-address { margin-top: 2px; }
    .game-view .pm .det-rows { margin-top: 5px; }
    .game-view .pm .det-row { grid-template-columns: 64px minmax(0, 1fr); }
    .game-view .pm .det-val { font-size: 15px; }
    .game-view .pm .det-city { margin-top: 4px; }
    .game-view .pm .det-story { margin-top: 10px; padding-top: 9px; }
    .game-view .pm .det-story-text { font-size: 14px; line-height: 1.34; }
    .game-view .pm .det-note { margin-top: 4px; }
    .game-view .pm .pm-more { margin-top: 5px; font-size: 12px; font-weight: 600; letter-spacing: .2em; text-transform: uppercase; color: var(--ui-ink-soft); display: flex; align-items: center; gap: 8px; }
    .game-view .pm .pm-more::after { content: ''; width: 6px; height: 6px; border-right: 2px solid var(--ui-accent); border-bottom: 2px solid var(--ui-accent); transform: rotate(45deg); margin-top: -4px; filter: drop-shadow(0 0 2px #000); }
    .game-view .pm .pm-more.pm-less::after { transform: rotate(-135deg); margin-top: 4px; }
    .game-view .pm-lead { position: absolute; left: 0; top: 0; z-index: 6; width: 1px; height: 1.5px; transform-origin: 0 50%; background: var(--ui-line, #f6f3ec); box-shadow: 0 0 0 1px rgba(0,0,0,.55), 0 0 4px rgba(0,0,0,.7); pointer-events: none; will-change: transform; }
    .game-view .sel.pm-quiet .sel-text { opacity: 0 !important; }`;
  document.head.append(style);
  const hud = document.getElementById('hud'), block = document.createElement('div'), side = document.createElement('div'), lead = document.createElement('div');
  block.className = side.className = 'pm'; lead.className = 'pm-lead'; block.hidden = side.hidden = lead.hidden = true;
  hud.append(block, side, lead);
  const sel = document.getElementById('selection-name');
  const state = {mode: null, w: 0, h: 0, sw: 0, sh: 0, box: null, frames: 0, last: ''};
  const anchor = () => { const m = /translate3d\(([-\d.]+)px,\s*([-\d.]+)px/.exec(sel.style.transform); return m ? [Number(m[1]), Number(m[2])] : null; };
  const make = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const gap = (t) => (/\d$/.test(t) ? ' ' : '');
  const row = (l, withMark, cls = '') => { const r = make('div', `det-row${cls ? ` ${cls}` : ''}`); const cell = make('span', 'det-cell'); cell.append(make('span', 'det-val', l.text)); if (withMark && l.mark) cell.append(gap(l.text), make('sup', 'det-mark', String(l.mark))); r.append(make('span', 'det-lab', l.label), cell); return r; };
  // Places the blocks from the anchor: transforms only (no layout read here).
  function place() {
    const a = anchor();
    if (!a || !state.mode) return;
    const key = `${a[0].toFixed(1)},${a[1].toFixed(1)}`;
    if (key === state.last) return;
    state.last = key; state.frames++;
    const W = innerWidth, H = innerHeight, M = 12, REACH = 40, BOTTOM = 96, TOP = 58, [x, y] = a;
    // The block at the thing (name first) stands above the anchor on the leader; under the thing's screen box when the top is too near.
    let by = y - REACH - state.h;
    if (by < TOP) by = Math.min(H - BOTTOM - state.h, (state.box ? state.box.bottom : y) + REACH);
    const bx = Math.min(Math.max(x - state.w / 2, M), W - state.w - M);
    block.style.transform = `translate3d(${bx}px, ${by}px, 0)`;
    if (state.mode !== 'C2') return;
    // C2: the rest beside the thing, on the side with more free screen, clear of the thing's screen box and of the short block.
    const box = state.box ?? {left: x - 30, right: x + 30, top: y, bottom: y + 60};
    const L = Math.min(box.left, bx), R = Math.max(box.right, bx + state.w), toRight = W - R >= L;
    let sx = toRight ? R + 24 : L - 24 - state.sw;
    sx = Math.min(Math.max(sx, M), W - state.sw - M);
    const sy = Math.min(Math.max(by, TOP), H - BOTTOM - state.sh);
    side.style.transform = `translate3d(${sx}px, ${sy}px, 0)`;
    const fromX = toRight ? bx + state.w + 2 : bx - 2, fromY = by + 14, toX = toRight ? sx - 4 : sx + state.sw + 4, toY = sy + 10;
    lead.style.transform = `translate3d(${fromX}px, ${fromY}px, 0) rotate(${Math.atan2(toY - fromY, toX - fromX)}rad) scaleX(${Math.hypot(toX - fromX, toY - fromY)})`;
  }
  let raf = 0;
  const loop = () => { place(); raf = requestAnimationFrame(loop); };
  window.__pm = {
    // mode: 'C' (short), 'C1' (short + rest in place), 'C2' (short + rest beside). `box`: the thing's screen box (or null).
    show(mode, box, width) {
      const d = window.__viewer.camera.details(), m = d?.model, s = window.__viewer.camera.selected();
      if (!m || !s) return false;
      state.mode = mode; state.box = box; state.last = '';
      const all = [...m.lines, ...m.place], short = (m.short ?? []).map(id => all.find(l => l.id === id)).filter(Boolean), rest = all.filter(l => !short.includes(l));
      // The rest: the remaining lines, the city line, the story, the note, the sources folded under one mark.
      const restNodes = () => {
        const nodes = [];
        if (rest.length) { const rows = make('div', 'det-rows'); for (const l of rest) rows.append(row(l, true)); nodes.push(rows); }
        if (m.city) { const c = make('div', 'det-city'); c.append(row(m.city, true, 'det-cityrow')); nodes.push(c); }
        for (const st of m.stories) { const n = make('div', 'det-story'); if (st.title) n.append(make('p', 'det-story-title', st.title)); n.append(make('p', 'det-story-text', st.text)); nodes.push(n); }
        if (m.note) nodes.push(make('p', 'det-note', m.note));
        if (m.sources.length) nodes.push(make('div', 'pm-more', `Sources ${m.sources.length}`));
        return nodes;
      };
      block.replaceChildren(); side.replaceChildren();
      block.style.setProperty('--pm-w', `${width}px`); side.style.setProperty('--pm-w', `${width + 20}px`);
      block.append(make('p', 'det-title', m.title));
      if (m.address) block.append(make('p', 'det-address', m.address));
      const rows = make('div', 'det-rows');
      for (const l of short) rows.append(row(l, mode === 'C1'));
      block.append(rows);
      if (mode === 'C') block.append(make('div', 'pm-more', 'More'));
      if (mode === 'C1') { block.append(...restNodes()); block.append(make('div', 'pm-more pm-less', 'Less')); }
      if (mode === 'C2') { block.append(make('div', 'pm-more pm-less', 'Less')); side.append(make('span', 'pm-kind', m.kind), ...restNodes()); }
      block.hidden = false; side.hidden = lead.hidden = mode !== 'C2';
      sel.classList.add('pm-quiet');   // the mock draws the name itself, at the top of the block at the thing
      state.w = block.offsetWidth; state.h = block.offsetHeight; state.sw = side.offsetWidth; state.sh = side.offsetHeight;   // once per selection
      cancelAnimationFrame(raf); loop();
      return {short: short.map(l => l.id), rest: rest.length, city: Boolean(m.city), sources: m.sources.length, story: m.stories.length, h: state.h, sideH: mode === 'C2' ? state.sh : 0};
    },
    hide() { state.mode = null; block.hidden = side.hidden = lead.hidden = true; sel.classList.remove('pm-quiet'); cancelAnimationFrame(raf); },
    rects() { const r = e => { if (e.hidden) return null; const b = e.getBoundingClientRect(); return {left: b.left, top: b.top, right: b.right, bottom: b.bottom}; }; return [r(block), r(side)].filter(Boolean); },
    frames: () => state.frames,
  };
}

const {instance} = await launch({browser: opts.browser, gpu: opts.gpu});
const notes = [];
try {
  async function openPage(sizeName, time) {
    const size = SIZES[sizeName];
    const context = await instance.newContext({viewport: size.viewport, deviceScaleFactor: size.dpr, hasTouch: size.touch, isMobile: size.touch});
    const page = await context.newPage();
    await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
    await page.goto(withParams(String(opts.url), {survey: '0', time, ...size.params}), {waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
    await page.evaluate(() => window.__sceneReady); await page.evaluate(() => window.__viewer.camera.settle());
    await page.evaluate(installMock);
    await page.evaluate(() => document.querySelector('#device-notice button')?.click());
    return {context, page, size};
  }
  const fly = async (page, lon, lat, distance, azimuth = 0.35) => {
    const [x, z] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [lon, lat]);
    await page.evaluate(([x, z, d, az]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: 1.0, azimuth: az}, {instant: true}), [x, z, distance, azimuth]);
    await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(2500);
  };
  // Where the thing is on screen: a probe grid over the viewport, the box of the cells that hit its id.
  const screenBox = (page, id) => page.evaluate(id => { const c = window.__viewer.camera, r = c.rect(); let b = null; for (let y = 50; y < r.height - 60; y += 6) for (let x = 6; x < r.width - 6; x += 6) { const p = c.pickProbe(x, y); if (p?.id === id) b = b ? {left: Math.min(b.left, x), right: Math.max(b.right, x), top: Math.min(b.top, y), bottom: Math.max(b.bottom, y)} : {left: x, right: x, top: y, bottom: y}; } return b; }, id);
  async function selectThing(page, thing, touch) {
    const found = await page.evaluate(([kind]) => { const c = window.__viewer.camera, r = c.rect(), f = []; for (let y = 60; y < r.height - 100; y += 6) for (let x = 20; x < r.width - 60; x += 6) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type === kind) f.push([r.left + x, r.top + y, p.id]); } return f; }, [thing.kind]);
    const ids = [...new Set(found.map(p => p[2]))];
    const ordered = thing.id ? found.filter(p => p[2] === thing.id) : ids.map(id => found.filter(p => p[2] === id)[Math.floor(found.filter(p => p[2] === id).length / 2)]);
    for (const p of ordered.slice(0, thing.id ? 1 : 16)) {
      if (touch) await page.touchscreen.tap(p[0], p[1]); else await page.mouse.click(p[0], p[1]);
      await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 6000}).catch(() => {});
      const title = await page.evaluate(() => window.__viewer.camera.selected()?.name?.title ?? '');
      if (!thing.want || thing.want.test(title)) {
        await page.waitForFunction(() => { const d = window.__viewer.camera.details()?.model, s = window.__viewer.camera.selected(); return d && s && d.id === s.id; }, null, {timeout: 8000}).catch(() => {});
        return {id: p[2], title};
      }
      await page.keyboard.press('Escape'); await page.waitForTimeout(200);
    }
    return null;
  }
  // Moves the camera target so that the selected anchor lands at screen point (tx, ty): two probe moves give the screen motion per metre.
  async function bringTo(page, tx, ty) {
    const anchorNow = () => page.evaluate(() => { const m = /translate3d\(([-\d.]+)px,\s*([-\d.]+)px/.exec(document.getElementById('selection-name').style.transform); return m ? [Number(m[1]), Number(m[2])] : null; });
    const move = async (dx, dz) => { await page.evaluate(([dx, dz]) => { const p = window.__viewer.camera.pose(); window.__viewer.camera.flyTo({...p, target: {x: p.target.x + dx, z: p.target.z + dz, y: p.target.y}}, {instant: true}); }, [dx, dz]); await page.waitForTimeout(250); return anchorNow(); };
    const a0 = await anchorNow(); if (!a0) return false;
    const ax = await move(10, 0), az = await move(-10, 10); await move(0, -10);
    if (!ax || !az) return false;
    const j = [[(ax[0] - a0[0]) / 10, (az[0] - a0[0]) / 10], [(ax[1] - a0[1]) / 10, (az[1] - a0[1]) / 10]], det = j[0][0] * j[1][1] - j[0][1] * j[1][0];
    if (Math.abs(det) < 1e-6) return false;
    const ex = tx - a0[0], ey = ty - a0[1];
    await move((j[1][1] * ex - j[0][1] * ey) / det, (-j[1][0] * ex + j[0][0] * ey) / det);
    await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(1500);
    return true;
  }
  const shot = async (page, name) => { await page.waitForTimeout(400); await page.screenshot({path: join(out, `${name}.png`)}); notes.push(name); };
  // At one view: the short form (C) once, then each long version (C1, C2); notes say whether the blocks stay on screen and clear of the thing.
  async function variantsHere(page, base, width, box) {
    for (const v of ['C', ...variants]) {
      const info = await page.evaluate(([v, box, w]) => window.__pm.show(v, box, w), [v, box, width]);
      if (!info) { notes.push(`  ${v}-${base}: no model`); continue; }
      await shot(page, `${v}-${base}`);
      const rects = await page.evaluate(() => window.__pm.rects()), vp = page.viewportSize();
      const covers = box ? rects.some(r => !(r.right < box.left + 4 || r.left > box.right - 4 || r.bottom < box.top + 4 || r.top > box.bottom - 4)) : null;
      const inside = rects.every(r => r.left >= 0 && r.top >= 0 && r.right <= vp.width && r.bottom <= vp.height);
      notes.push(`  ${v}-${base}: ${JSON.stringify({...info, inside, coversThing: covers})}`);
      await page.evaluate(() => window.__pm.hide());
    }
  }

  const sizes = String(opts.sizes ?? 's800,s1280').split(',');   // --sizes s800: no 1280×800 frames
  for (const [sizeName, time, tag] of [['s800', '12:00', 'day-800'], ['s1280', '12:00', 'day-1280'], ['s800', '22:00', 'night-800'], ['s1280', '22:00', 'night-1280']].filter(([n]) => sizes.includes(n))) {
    const width = sizeName === 's800' ? 240 : 270;
    const {context, page} = await openPage(sizeName, time);
    for (const name of ['belfry', 'block'].filter(n => shots.has(n))) {
      const t = THINGS[name];
      await fly(page, ...t.lonlat, t.distance);
      const s = await selectThing(page, t, false);
      if (!s) { notes.push(`not found: ${name} ${tag}`); continue; }
      await variantsHere(page, `${name}-${tag}`, width, await screenBox(page, s.id));
      await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    }
    if (tag === 'day-800' && shots.has('edges')) {
      const t = THINGS.block;
      for (const [edge, tx, ty] of [['left', 70, 330], ['right', 730, 330], ['top', 400, 120]]) {
        await fly(page, ...t.lonlat, t.distance);
        const s = await selectThing(page, t, false);
        if (!s || !(await bringTo(page, tx, ty))) { notes.push(`edge ${edge}: not placed`); continue; }
        await variantsHere(page, `edge-${edge}-${tag}`, width, await screenBox(page, s.id));
        await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
      }
    }
    if (tag === 'day-800' && shots.has('street')) {
      const t = THINGS.street;
      await fly(page, ...t.lonlat, t.distance);
      const s = await selectThing(page, t, false);
      if (s) await variantsHere(page, `street-${tag}`, width, null); else notes.push('not found: street');
      await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
    }
    if (tag === 'day-800' && shots.has('trolleybus')) {
      // A moving trolleybus: three frames 0.6 s apart for each variant (does the block follow, is it readable).
      const places = await page.evaluate(() => window.__viewer.camera.hud.places.map(p => ({lon: p.lon, lat: p.lat})));
      let hit = null;
      for (const p of places.slice(0, 10)) {
        await fly(page, p.lon, p.lat, 120);
        hit = (await page.evaluate(() => window.__viewer.camera.vehicleTargets())).find(v => v.kind === 'trolleybus');
        if (hit) break;
      }
      if (hit) {
        await page.mouse.click(hit.x, hit.y);
        await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 6000}).catch(() => {});
        await page.waitForFunction(() => window.__viewer.camera.details()?.model, null, {timeout: 6000}).catch(() => {});
        for (const v of ['C', ...variants]) {
          await page.evaluate(([v, w]) => window.__pm.show(v, null, w), [v, width]);
          for (const k of [1, 2, 3]) { await page.waitForTimeout(600); await page.screenshot({path: join(out, `${v}-trolleybus-${tag}-${k}.png`)}); }
          notes.push(`  ${v}-trolleybus: block moved ${await page.evaluate(() => window.__pm.frames())} times in 1.8 s`);
          await page.evaluate(() => window.__pm.hide());
        }
      } else notes.push('not found: trolleybus');
    }
    await context.close();
  }
  // The long story and five source lines: the block of flats (five sources) with a long story in the open slot (written for the test).
  if (shots.has('story')) {
    const {context, page} = await openPage('s800', '12:00');
    const t = THINGS.block;
    await fly(page, ...t.lonlat, t.distance);
    const s = await selectThing(page, t, false);
    if (s) {
      await page.evaluate(() => { const x = window.__viewer.camera.selected(); const story = 'A long story for the layout only: this block was among the first of its district, its builders lived in it, and the courtyard still has the poplars they planted. People here still say the corner shop sold bread before the tram was laid.';
        document.dispatchEvent(new CustomEvent('selection-change', {detail: {id: x.id, type: 'building', title: x.name?.title ?? 'Apartment building', subtitle: x.name?.subtitle ?? '', detail: x.name?.detail ?? '', feature: {id: x.id, properties: {...x.properties, details: {stories: [{title: 'A long story', text: story}]}}}}})); });
      await page.waitForTimeout(1500);
      await variantsHere(page, 'story-block-day-800', 240, await screenBox(page, s.id));
    } else notes.push('not found: block for the story');
    await context.close();
  }
  if (shots.has('phone')) {
    const {context, page} = await openPage('phone', '12:00');
    const t = THINGS.belfry;
    await fly(page, ...t.lonlat, t.distance);
    const s = await selectThing(page, t, true);
    if (s) {
      await variantsHere(page, 'belfry-day-phone', 250, await screenBox(page, s.id));
      // The phone's long form as today: the short block at the thing, "More" opens the bottom sheet.
      await page.evaluate(() => window.__viewer.camera.details().open_()); await page.waitForTimeout(900);
      await shot(page, 'sheet-belfry-day-phone');
    } else notes.push('not found: belfry phone');
    await context.close();
  }

  // --- The per-frame cost while the camera moves: style recalcs and layouts per rendered frame (CDP), for the current name alone, the
  // current column open, and each mock. A placement that moves by transforms only adds no layout per frame.
  if (opts.measure) {
    const {context, page} = await openPage('s800', '12:00');
    const cdp = await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const t = THINGS.belfry;
    await fly(page, ...t.lonlat, t.distance);
    await selectThing(page, t, false);
    const metrics = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
    const orbit = async () => {
      const before = await metrics(), frames0 = await page.evaluate(() => new Promise(r => { let n = 0; const end = performance.now() + 2000; const tick = () => { n++; if (performance.now() < end) requestAnimationFrame(tick); else r(n); }; const p = window.__viewer.camera.pose(); window.__viewer.camera.flyTo({...p, azimuth: p.azimuth + 0.6}, {duration: 1.8}); requestAnimationFrame(tick); }));
      const after = await metrics();
      const d = k => after[k] - before[k];
      return {frames: frames0, stylePerFrame: +(d('RecalcStyleCount') / frames0).toFixed(2), layoutPerFrame: +(d('LayoutCount') / frames0).toFixed(2), styleMsPerFrame: +(d('RecalcStyleDuration') * 1000 / frames0).toFixed(3), layoutMsPerFrame: +(d('LayoutDuration') * 1000 / frames0).toFixed(3), scriptMsPerFrame: +(d('ScriptDuration') * 1000 / frames0).toFixed(2)};
    };
    const result = {nameOnly: await orbit()};
    await page.evaluate(() => window.__viewer.camera.details().open_()); await page.waitForTimeout(800);
    result.columnOpen = await orbit();
    await page.evaluate(() => window.__viewer.camera.details().close_()); await page.waitForTimeout(400);
    for (const v of ['C', ...variants]) { await page.evaluate(([v]) => window.__pm.show(v, null, 240), [v]); result[`mock${v}`] = await orbit(); await page.evaluate(() => window.__pm.hide()); }
    notes.push(`measure: ${JSON.stringify(result)}`);
    writeFileSync(join(out, 'measure.json'), JSON.stringify(result, null, 2) + '\n');
    await context.close();
  }
} finally { await instance.close(); }
writeFileSync(join(out, 'notes.txt'), notes.join('\n') + '\n');
console.log(notes.join('\n'));
