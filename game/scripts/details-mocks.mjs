// Step 1 of the details work: two ways of holding a block of text on the map without a box, as MOCKUPS over the real
// game (not production code). The page is real, the selection is a real click, the numbers and names are the scene's
// own; the markup is injected into the running page, shot, and removed.
//   A  a text column at the left edge (the phone: at the bottom) in the rhythm of the search results; the city untouched
//   B  the same column, and the scene quietly dimmed and defocused only while it is open, with a clear hole around the
//      selected thing so it stays sharp and lit
// Usage: node game/scripts/details-mocks.mjs --url <preview url> --out <dir> [--only day,golden,night] [--sizes desktop,phone]
//        [--kinds building,stop,vehicle] [--golden 15:10]
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '180', sizes: 'desktop,phone', only: 'day,golden,night'});
if (!opts.url || !opts.out) throw new Error('--url and --out are required');
mkdirSync(String(opts.out), {recursive: true});

const HOURS = {day: '12:00', golden: String(opts.golden ?? '15:10'), night: '20:00'};
const SIZES = {
  desktop: {viewport: {width: 800, height: 600}, dpr: 1, touch: false, params: {}},
  phone: {viewport: {width: 390, height: 780}, dpr: 2, touch: true, params: {profile: 'low'}},
};

// What each mock shows. Values marked "scene" are the selected thing's own attributes (read in the explore pass);
// the story and the stop's routes are written for the layout only.
const MODELS = {
  building: {
    kind: 'Cathedral', title: 'Vilniaus Šv. Stanislovo ir Šv. Vladislovo arkikatedra bazilika', address: 'Katedros a. 2',
    rows: [['Place of worship', 'Use', 'd'], ['About 20 m', 'Height', 'e'], ['1', 'Floors', ''], ['Gabled', 'Roof', ''], ['Religious', 'Registered purpose', '']],
    story: 'A temple of the old Lithuanian faith stood here before the first church. Under the Soviets the building was a picture gallery; it was given back to the faithful in 1989. The bell tower beside it began as a tower of the city wall.',
  },
  stop: {
    kind: 'Stop', title: 'Arkikatedra', address: 'Platform 0203',
    rows: [['1G · 3G · 11', 'Routes', ''], ['14:12 · 14:19 · 14:31', 'Next', ''], ['Shelter, bench, bin, lighting', 'Equipment', ''], ['One advertising panel, lit', 'Advertising', '']],
    story: 'Wait here at dusk and the cathedral bell tower lights up behind the shelter. Locals say the number 3 never comes when it rains.',
  },
  vehicle: {
    kind: 'Bus', title: '1G · Stotis', address: 'Solaris Urbino 12',
    rows: [['Vinco Kudirkos aikštė', 'Next stop', ''], ['Stotis', 'Towards', ''], ['At stop', 'Now', 'd']],
    story: 'This is a scheduled trip; the bus is placed on its route by the simulation and is not a live position.',
  },
};
const NOTE = '≈ derived · ~ estimated · the rest observed';

const CSS = `
.mk { position: absolute; z-index: 6; pointer-events: none; font-family: var(--ui-font); color: var(--ui-ink); }
.mk .kind { font-size: 12.5px; font-weight: 600; letter-spacing: .24em; text-transform: uppercase; color: var(--ui-accent); }
.mk .title { margin-top: 4px; font-size: 25px; font-weight: 600; line-height: 1.05; letter-spacing: .005em; overflow-wrap: anywhere; }
.mk .addr { margin-top: 5px; font-size: 17px; font-weight: 500; color: var(--ui-ink-soft); }
.mk .rows { margin-top: 12px; }
.mk .row { display: flex; align-items: baseline; gap: 12px; padding: 3px 0; }
.mk .val { flex: 0 1 auto; font-size: 19px; font-weight: 500; line-height: 1.16; overflow-wrap: anywhere; }
.mk .lab { flex: none; font-size: 12.5px; font-weight: 500; letter-spacing: .2em; text-transform: uppercase; color: var(--ui-ink-soft); white-space: nowrap; }
.mk .sign { color: var(--ui-accent); font-weight: 600; margin-left: -6px; }
.mk .story { position: relative; margin-top: 14px; padding-top: 12px; font-size: 16.5px; font-weight: 500; line-height: 1.38; color: var(--ui-ink); max-width: 31ch; }
.mk .story::before { content: ''; position: absolute; left: 0; top: 0; width: 36px; height: 2px; background: var(--ui-accent); box-shadow: 0 0 8px var(--ui-accent-glow); }
.mk .note { margin-top: 14px; font-size: 12.5px; letter-spacing: .12em; color: var(--ui-ink-faint); }
.mk .close { position: absolute; right: 0; top: -4px; width: 36px; height: 36px; display: grid; place-items: center; color: var(--ui-ink); }
.mk .close svg { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: var(--ui-stroke); stroke-linecap: round; filter: var(--ui-icon-shadow); }
.mk.desktop { left: 18px; top: 62px; width: min(330px, 44%); }
.mk.phone { left: 16px; right: 64px; bottom: 104px; }
.mk.phone .story { font-size: 15.5px; line-height: 1.36; }
.mk.phone .row { padding: 2px 0; }
.mk.phone .note { display: none; }
.mk.phone .title { font-size: 22px; }
.mk.phone .val { font-size: 19px; }
.mk-veil { position: absolute; inset: 0; z-index: 0; pointer-events: none; }
.sel.mk-hidden .sel-text { opacity: 0; }
`;

const closeIcon = '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>';
const html = (m, {story, size}) => `
  <span class="close">${closeIcon}</span>
  <div class="kind">${m.kind}</div><div class="title">${m.title}</div><div class="addr">${m.address}</div>
  <div class="rows">${m.rows.map(([v, l, p]) => `<div class="row"><span class="val">${v}</span>${p ? `<span class="sign">${p === 'd' ? '≈' : '~'}</span>` : ''}<span class="lab">${l}</span></div>`).join('')}</div>
  ${story ? `<div class="story">${m.story}</div>` : ''}
  ${story ? '' : `<div class="note">${NOTE}</div>`}`;

const frame = page => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
const ringOf = page => page.evaluate(() => { const m = new DOMMatrix(getComputedStyle(document.getElementById('selection-name')).transform), r = window.__viewer.camera.rect(); return [r.left + m.m41, r.top + m.m42]; });

// Moves the camera target on the ground until the selected thing's ring is at (tx, ty) on the screen.
async function placeRing(page, tx, ty) {
  const shift = async (dx, dz) => {
    await page.evaluate(([dx, dz]) => { const c = window.__viewer.camera, p = c.pose(); c.flyTo({target: {x: p.target.x + dx, z: p.target.z + dz, y: p.target.y}}, {instant: true}); }, [dx, dz]);
    await frame(page); await page.waitForTimeout(120);
  };
  for (let pass = 0; pass < 10; pass++) {
    const a = await ringOf(page);
    await shift(3, 0); const b = await ringOf(page); await shift(-3, 0);
    await shift(0, 3); const c = await ringOf(page); await shift(0, -3);
    const jx = [(b[0] - a[0]) / 3, (b[1] - a[1]) / 3], jz = [(c[0] - a[0]) / 3, (c[1] - a[1]) / 3];
    const det = jx[0] * jz[1] - jx[1] * jz[0];
    if (Math.abs(det) < 1e-6) return;
    const ex = tx - a[0], ey = ty - a[1];
    const dx = (ex * jz[1] - ey * jz[0]) / det, dz = (jx[0] * ey - jx[1] * ex) / det;
    const k = pass < 6 ? 0.5 : 0.9;
    await shift(dx * k, dz * k);
    const now = await ringOf(page);
    if (Math.hypot(now[0] - tx, now[1] - ty) < 8) return;
  }
}

const find = {
  building: async page => (await scan(page)).building,
  stop: async page => (await scan(page)).stop,
};
const scan = page => page.evaluate(() => { const c = window.__viewer.camera, r = c.rect(), f = {}; for (let y = 60; y < r.height - 120; y += 14) for (let x = 24; x < r.width - 24; x += 14) { const p = c.pickProbe(x, y); const k = p ? (p.ground ? 'ground' : p.type) : 'none'; (f[k] ??= []).push([r.left + x, r.top + y, p?.id ?? null]); } return f; });

const {instance} = await launch({browser: opts.browser, gpu: opts.gpu});
const done = [];
try {
  for (const sizeName of String(opts.sizes).split(',')) {
    const size = SIZES[sizeName];
    for (const hour of String(opts.only).split(',')) {
      const context = await instance.newContext({viewport: size.viewport, deviceScaleFactor: size.dpr, hasTouch: size.touch, isMobile: size.touch});
      const page = await context.newPage();
      await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
      await page.goto(withParams(String(opts.url), {survey: '0', time: HOURS[hour], ...size.params}), {waitUntil: 'load'});
      await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
      await page.evaluate(() => window.__sceneReady); await page.evaluate(() => window.__viewer.camera.settle());
      const places = await page.evaluate(() => Object.fromEntries(window.__viewer.camera.hud.places.map(p => [p.id, {lon: p.lon, lat: p.lat}])));
      const target = sizeName === 'phone' ? [size.viewport.width / 2, size.viewport.height * 0.2] : [size.viewport.width * 0.7, size.viewport.height * 0.46];
      for (const kind of String(opts.kinds ?? 'building,stop,vehicle').split(',')) {
        const at = kind === 'vehicle' ? places['green-bridge'] : places.cathedral;
        const vehicleSpots = ['green-bridge', 'gediminas', 'town-hall', 'europa', 'akropolis-mall', 'cathedral'];
        const [x, z] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [at.lon, at.lat]);
        await page.evaluate(([x, z, d]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z, kind === 'building' ? 150 : 110]);
        await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(1200);
        let pt;
        if (kind === 'vehicle') {
          for (const id of vehicleSpots) {
            const w = places[id]; if (!w) continue;
            const [vx, vz] = await page.evaluate(([a, b]) => window.__viewer.camera.projectLonLat(a, b), [w.lon, w.lat]);
            await page.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 110, polar: 1.0, azimuth: 0.35}, {instant: true}), [vx, vz]);
            await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(900);
            const v = await page.evaluate(() => window.__viewer.camera.vehicleTargets()); pt = v[0] && [v[0].x, v[0].y]; if (pt) break;
          }
        }
        else { const l = (await find[kind](page)) ?? []; const cx = size.viewport.width / 2, cy = size.viewport.height / 2; pt = [...l].sort((a, b) => Math.hypot(a[0] - cx, a[1] - cy) - Math.hypot(b[0] - cx, b[1] - cy))[0]; }
        if (!pt) { console.log('no', kind, sizeName, hour); continue; }
        await page.mouse.click(pt[0], pt[1]); await page.waitForTimeout(600);
        if (kind === 'vehicle') {
          const r = await page.evaluate(() => window.__viewer.camera.selected()?.properties?.inspectionRows ?? {});
          const m = MODELS.vehicle; m.title = `${r.Route ?? '1G'} · ${r.Destination ?? ''}`; m.address = r.Vehicle ?? m.address;
          m.rows = [[r['Next stop'], 'Next stop', ''], [r.Destination, 'Towards', ''], [r['Operating state'], 'Now', '']].filter(row => row[0]);
        }
        console.log('clicked', kind, pt, await page.evaluate(() => ({on: document.getElementById('selection-name').dataset.on, sel: window.__viewer.camera.selected()?.id})));
        await placeRing(page, ...target);
        await page.waitForTimeout(500);
        const ring = await ringOf(page);
        console.log(kind, sizeName, hour, 'ring', ring.map(Math.round), 'target', target.map(Math.round), await page.evaluate(() => document.getElementById('selection-name').dataset.on));
        for (const variant of ['A', 'B']) for (const story of kind === 'building' && hour === 'golden' ? [false, true] : [false]) {
          await page.evaluate(({css, markup, variant, size, ring}) => {
            const hud = document.querySelector('.hud'), map = hud.parentElement;
            const style = document.createElement('style'); style.id = 'mk-style'; style.textContent = css; document.head.append(style);
            const box = document.createElement('div'); box.className = `mk ${size}`; box.id = 'mk-box'; box.innerHTML = markup; hud.append(box);
            document.getElementById('selection-name').classList.add('mk-hidden');
            if (variant === 'B') {
              const veil = document.createElement('div'); veil.className = 'mk-veil'; veil.id = 'mk-veil';
              const r = map.getBoundingClientRect(), x = ring[0] - r.left, y = ring[1] - r.top, hole = size === 'phone' ? 110 : 150;
              const edge = size === 'phone' ? 'linear-gradient(0deg, rgba(0,0,0,.45), rgba(0,0,0,0) 62%)' : 'linear-gradient(90deg, rgba(0,0,0,.42), rgba(0,0,0,0) 55%)';
              veil.style.cssText = `background:${edge}, rgba(10,14,20,.34);backdrop-filter:blur(2.6px) saturate(.75) brightness(.8);-webkit-backdrop-filter:blur(2.6px) saturate(.75) brightness(.8);` +
                `-webkit-mask-image:radial-gradient(circle at ${x}px ${y}px, transparent ${hole}px, #000 ${hole * 2.3}px);mask-image:radial-gradient(circle at ${x}px ${y}px, transparent ${hole}px, #000 ${hole * 2.3}px)`;
              map.insertBefore(veil, hud);
            }
          }, {css: CSS, markup: html(MODELS[kind], {story, size: sizeName}), variant, size: sizeName, ring});
          await page.waitForTimeout(350);
          const name = `${variant}-${kind}${story ? '-story' : ''}-${hour}-${sizeName}.png`;
          await page.screenshot({path: join(String(opts.out), name)});
          done.push(name);
          await page.evaluate(() => { for (const id of ['mk-box', 'mk-veil', 'mk-style']) document.getElementById(id)?.remove(); document.getElementById('selection-name').classList.remove('mk-hidden'); });
        }
        await page.keyboard.press('Escape'); await page.waitForTimeout(200);
      }
      await context.close();
    }
  }
} finally { await instance.close(); }
console.log(done.length, 'shots');
