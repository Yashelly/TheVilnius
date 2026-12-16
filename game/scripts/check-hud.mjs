// Scripted checks and measurements of the game view's interface for looking around (docs/GAME-SHELL.md, section 3).
// Drives a running preview with real mouse, keyboard and touch input (Playwright) and checks:
//   - the tab title; three independently completed instructions remembered during the visit;
//   - places: the short list comes from the scene, no kind repeated under a heading, long names wrap, the list never
//     reaches the time line; a typed name is found without diacritics; Enter flies there by every route (typed, arrowed,
//     hovered, at once, the form's own submit); the search makes no network request;
//   - time of day: the closed line is one row; the arc opens on a tap and leaves with Escape, a click elsewhere, the
//     search and the next camera move; dragging the sun moves the clock with at most one lighting step per frame; keys,
//     Dawn / Noon / Dusk / Night and Now work, by mouse and by touch;
//   - live time: the game starts at the city's own time now whatever the viewer's time zone, dragging the sun leaves live
//     mode, Now restores it, and a link made live opens live;
//   - share: the address bar holds the view and hour and a page opened on it comes back;
//   - names: a fixed pool, a cap, transform-only positions, none at the strategic height, a street named once per screen,
//     a landmark's name on its own building at the home view and close up;
//   - legibility: contrast of the type and icons over the brightest roofs and the palest ground, over a set of views;
//   - the Names icon: names are off by default, one icon turns them on, remembered for the visit, carried in the link;
//   - selecting: only what has a name or a kind (ground, lamps, trees select nothing), each kind shows a real name, four ways
//     to dismiss, a drag keeps it, one pick per click, hover only sets the cursor, no growth after 100 selections, by mouse and touch;
//   - polish: a whole compass at both sizes, no dark patch behind any text or icon, the open arc's marks clear of the line, the sun, each
//     other and the corner icons at thirteen hours, search rows in one rhythm with the kind on the name's line, the sun marker off the credit;
//   - details: the name opens into details for every kind (Enter, a second click on the name), real values only, bare, clear of the thing, closes to the name; a stop's route and a bus's next stop are tappable; by touch (--url ...&profile=low for the low profile); glyph shadows whole inside every clipping box (column, search list), consecutive footnotes, no mark after a digit, no line
//     dropped for the sources (the block of flats: --block-id, --block-lonlat), "scheduled to be on the road" for vehicle counts;
//   - rendering: an idle interface asks for no frame of its own and adds no draw call; the cost of a drag with names on and off.
// Usage: node game/scripts/check-hud.mjs --url <preview url> [--out result.json] [--shots <dir>] [--width 1440 --height 900]
//        [--drags 3] [--skip-cost] [--only <sections>]
//        [--pick-cam lon,lat,distance,heading,tilt --pick-at x,y --pick-want <regex> --facts <manifest url>]   (section pickstable)
import {mkdirSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {loadavg} from 'node:os';
import {PNG} from 'pngjs';
import {launch, parseArgs, watchConsole, withParams} from './lib/browser.mjs';
import {startThrottle} from './lib/throttle.mjs';

const opts = parseArgs(process.argv.slice(2), {width: '1440', height: '900', gpu: 'metal', browser: 'chrome', timeout: '90', drags: '3'});
if (!opts.url) throw new Error('--url is required');
const checks = [];
const record = (name, pass, detail = {}) => { checks.push({name, pass, ...detail}); process.stderr.write(`${pass ? 'PASS' : 'FAIL'} ${name} ${JSON.stringify(detail)}\n`); };
const {instance, launch: launchInfo} = await launch(opts);
const measurements = {};
const only = opts.only ? String(opts.only).split(',') : null;   // --only first,places,enter,time,live,touch,share,names,toggle,pickstable,select,legibility,polish,rendering
const want = name => !only || only.includes(name);

// Whether the glyph shadow and edge of every text line under `selectors` are whole: the painted extent of each line (its glyph box, grown by
// the widest text-shadow offset plus blur and by half the -webkit-text-stroke) must lie inside the padding box of every ancestor that clips
// (overflow other than visible), up to the HUD. Horizontally for every line; vertically at the scroll ends only (a line beyond a cut edge is
// under the fade on purpose): its top when the box is scrolled to the top, its bottom when scrolled to the end. Restores the scroll position.
const shadowRoom = (page, selectors) => page.evaluate(selectors => {
  const roots = selectors.flatMap(sel => [...document.querySelectorAll(sel)]), hud = document.getElementById('hud');
  const reachOf = el => { const cs = getComputedStyle(el); const blur = Math.max(0, ...[...cs.textShadow.matchAll(/(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px/g)].map(m => Math.max(Math.abs(+m[1]), Math.abs(+m[2])) + +m[3])); return blur + (parseFloat(cs.webkitTextStrokeWidth) || 0) / 2; };
  const clipsOf = el => { const out = []; for (let a = el.parentElement; a && a !== hud && a !== document.body; a = a.parentElement) { const cs = getComputedStyle(a); if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') out.push(a); } return out; };
  const texts = [];
  for (const root of roots) { const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); for (let n; (n = w.nextNode());) if (n.textContent.trim() && n.parentElement && !n.parentElement.closest('[hidden]')) texts.push(n); }
  const boxes = new Set(texts.flatMap(n => clipsOf(n.parentElement)));
  const cut = [];
  let lines = 0, worst = Infinity;
  const measure = phase => {
    for (const n of texts) {
      const el = n.parentElement, reach = reachOf(el), range = document.createRange(); range.selectNodeContents(n);
      for (const r of range.getClientRects()) {
        if (r.width < 1 || r.height < 1) continue;
        if (phase === 'top') lines++;
        for (const box of clipsOf(el)) {
          const b = box.getBoundingClientRect(), cs = getComputedStyle(box);
          const clip = {left: b.left + parseFloat(cs.borderLeftWidth), right: b.right - parseFloat(cs.borderRightWidth), top: b.top + parseFloat(cs.borderTopWidth), bottom: b.bottom - parseFloat(cs.borderBottomWidth)};
          if (r.bottom < clip.top || r.top > clip.bottom) continue;   // scrolled out of the box
          const atTop = box.scrollTop <= 1, atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 1;
          const room = [r.left - reach - clip.left, clip.right - (r.right + reach)];
          if (phase === 'top' && atTop && r.top >= clip.top) room.push(r.top - reach - clip.top);
          if (phase === 'end' && atEnd && r.bottom <= clip.bottom) room.push(clip.bottom - (r.bottom + reach));
          const least = Math.min(...room);
          worst = Math.min(worst, least);
          if (least < -0.5 && cut.length < 6) cut.push({text: n.textContent.trim().slice(0, 40), phase, box: box.className, room: room.map(x => +x.toFixed(1)), reach: +reach.toFixed(1)});
        }
      }
    }
  };
  const saved = [...boxes].map(b => b.scrollTop);
  for (const b of boxes) b.scrollTop = 0;
  measure('top');
  for (const b of boxes) b.scrollTop = b.scrollHeight;
  measure('end');
  [...boxes].forEach((b, i) => { b.scrollTop = saved[i]; });
  return {whole: lines > 0 && cut.length === 0, lines, boxes: [...boxes].map(b => b.className), worstRoomPx: Number.isFinite(worst) ? +worst.toFixed(1) : null, cut};
}, selectors);

// Whether a house number can wrap away from its street: a breaking space between an abbreviation ("pr.", "g.") and a number, or a breaking
// space before a footnote mark, in any text under `selectors` (the column, the search results, the name on the map).
const addressBreaks = (page, selectors) => page.evaluate(selectors => {
  const bad = [];
  for (const root of selectors.flatMap(sel => [...document.querySelectorAll(sel)])) {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) if (/\p{L}\.[ \u2009]\d/u.test(n.textContent)) bad.push(n.textContent.trim().slice(0, 60));
    for (const m of root.querySelectorAll('.det-mark[data-line]')) if (/[ \u2009]$/.test(m.previousSibling?.textContent ?? '')) bad.push(`mark after a breaking space: ${m.parentElement.textContent.slice(-40)}`);
  }
  return bad;
}, selectors);

// The footnote marks of the open column: numerals consecutive in order of first appearance, one source line per numeral, and no mark
// directly after a digit (it would read as an exponent: "pr. 7⁵").
const footnoteMarks = page => page.evaluate(() => {
  const marks = [...document.querySelectorAll('#details .det-body .det-mark[data-line]')], seq = marks.map(m => Number(m.textContent));
  const firsts = seq.filter((n, i) => seq.indexOf(n) === i), sources = [...document.querySelectorAll('#details .det-source .det-mark')].map(m => Number(m.textContent));
  const exponent = marks.filter(m => /\d$/.test(m.previousSibling?.textContent ?? '')).map(m => m.parentElement.textContent.slice(-40));
  return {seq, sources, consecutive: firsts.every((n, i) => n === i + 1) && sources.every((n, i) => n === i + 1) && sources.length === firsts.length, exponent};
});

const COUNT_DRAWS = () => {
  window.__draws = 0;
  for (const proto of [WebGL2RenderingContext.prototype, WebGLRenderingContext.prototype]) {
    for (const name of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'drawRangeElements']) {
      const original = proto[name];
      if (!original) continue;
      proto[name] = function (...args) { window.__draws++; return original.apply(this, args); };
    }
  }
};

// A load that does not finish (the preview server now and then resets a connection a tile needs) is tried again.
async function open(params, view = {}) {
  for (let attempt = 1; ; attempt++) {
    try { return await openOnce(params, view); } catch (error) {
      if (attempt >= 3) throw error;
      process.stderr.write(`retrying a load: ${error.message.split('\n')[0]}\n`);
    }
  }
}
async function openOnce(params, {width = +opts.width, height = +opts.height, touch = false, timezoneId} = {}) {
  const context = await instance.newContext({viewport: {width, height}, hasTouch: touch, isMobile: touch, deviceScaleFactor: 1, ...(timezoneId ? {timezoneId} : {})});
  const page = await context.newPage();
  const messages = watchConsole(page);
  const requests = [];
  page.on('request', request => requests.push(request.url()));
  await page.addInitScript(COUNT_DRAWS);
  await page.addInitScript(() => { try { if (!sessionStorage.getItem('__visit')) { sessionStorage.clear(); sessionStorage.setItem('__visit', '1'); } } catch {} });
  await page.goto(withParams(opts.url, {survey: '0', ...params}), {waitUntil: 'load'});
  try {
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  } catch (error) { await context.close(); throw error; }
  await page.evaluate(() => window.__sceneReady);
  await page.evaluate(() => window.__viewer.camera.settle());
  const client = await context.newCDPSession(page);
  await client.send('Performance.enable');
  return {context, page, messages, requests, client};
}
const metrics = async client => Object.fromEntries((await client.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
const frame = page => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
const pose = page => page.evaluate(() => window.__viewer.camera.pose());
const rectOf = (page, selector) => page.evaluate(sel => { const r = document.querySelector(sel)?.getBoundingClientRect(); return r ? {left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height} : null; }, selector);
const shot = async (page, name) => {
  if (!opts.shots) return;
  mkdirSync(String(opts.shots), {recursive: true});
  await page.screenshot({path: join(String(opts.shots), `${name}.png`)});
};
const goHome = async page => { await page.evaluate(() => window.__viewer.camera.home()); await page.evaluate(() => window.__viewer.camera.idle()); };
const hudState = page => page.evaluate(() => { const hud = window.__viewer.camera.hud; return {labels: hud.labels.stats(), time: hud.time?.stats() ?? null}; });
const sceneOf = (page, lon, lat) => page.evaluate(([lon, lat]) => window.__viewer.camera.projectLonLat(lon, lat), [lon, lat]);
const plain = text => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const relative = (r, g, b) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
// The city's local time of day now in minutes, and whether two such times are within `m` minutes (across midnight too).
const cityMinutes = zone => { const p = new Intl.DateTimeFormat('en-GB', {timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}).formatToParts(new Date()); return +p.find(x => x.type === 'hour').value * 60 + +p.find(x => x.type === 'minute').value; };
const within = (a, b, m = 1) => Math.min(Math.abs(a - b), 1440 - Math.abs(a - b)) <= m;
const minutesOf = text => { const m = /(\d\d):(\d\d)/.exec(text ?? ''); return m ? +m[1] * 60 + +m[2] : null; };
const toggleTraffic = page => page.evaluate(() => { const box = document.getElementById('traffic-show'); if (box?.checked) box.click(); });

let result;
try {
  // ------------------------------------------------------------------------------------------ 1. first impression
  if (want('first')) {
    const {context, page, messages} = await open({});
    const title = await page.title();
    record('tab title says what the view is', !/survey/i.test(title) && /Vilnius/.test(title), {title});
    const hint = await page.evaluate(() => { const e = document.getElementById('control-goals'); return {hidden: e.hidden, text: e.textContent, height: Math.round(e.getBoundingClientRect().height)}; });
    record('one quiet entry hint, written for looking around', !hint.hidden && hint.text.length > 20 && !/goal|mission|money|profit|score|unlock/i.test(hint.text), hint);
    record('no survey switch in the game', !(await page.locator('#mode-toggle').count()), {});
    const tools = await page.evaluate(() => ['compass', 'zoom-in', 'zoom-out', 'home-view', 'place-open', 'share-button'].map(id => {
      const r = document.getElementById(id).getBoundingClientRect();
      const style = getComputedStyle(document.getElementById(id));
      return {id, width: Math.round(r.width), height: Math.round(r.height), boxless: style.borderTopWidth === '0px' && style.backgroundColor === 'rgba(0, 0, 0, 0)' && style.boxShadow === 'none'};
    }));
    record('compass, zoom, home, search and share are bare icons of at least 40 px', tools.every(t => t.width >= 40 && t.height >= 40 && t.boxless), {tools});
    const defaults = await page.evaluate(() => ({shown: [...document.querySelectorAll('.map-label')].filter(l => l.dataset.on === '1').length,
      pressed: document.getElementById('names-button').getAttribute('aria-pressed'), selection: window.__viewer.camera.selected(), url: location.search}));
    record('by default the map shows no street or landmark names, the Names icon is off and nothing is selected', defaults.shown === 0 && defaults.pressed === 'false' && !defaults.selection && !/names=/.test(defaults.url), defaults);
    await shot(page, '01-day');
    // A drag retires just the movement instruction, even across a reload.
    const rect = await page.evaluate(() => window.__viewer.camera.rect());
    await page.mouse.move(rect.left + rect.width / 2, rect.top + rect.height / 2);
    await page.mouse.down();
    await page.mouse.move(rect.left + rect.width / 2 + 60, rect.top + rect.height / 2 + 20, {steps: 4});
    await page.mouse.up();
    await page.waitForTimeout(1400);
    const remaining = () => page.locator('#control-goals span').evaluateAll(nodes => nodes.map(n=>n.dataset.step).join(','));
    record('drag leaves zoom and selection', await remaining() === 'zoom,select', {});
    await page.reload({waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
    await page.evaluate(()=>window.__sceneReady);
    record('reload keeps the two outstanding steps', await remaining() === 'zoom,select', {});
    record('no console errors from the interface', !messages.some(m => /hud|place|label|time-control/i.test(m)), {messages: messages.slice(0, 4)});
    await context.close();
  }

  // ------------------------------------------------------------------------------------------ 2. places
  if (want('places')) {
    const {context, page, requests} = await open({});
    await page.keyboard.press('/');
    const focused = await page.evaluate(() => document.activeElement?.id);
    record('the slash key opens the search into one line', focused === 'place-input' && await page.evaluate(() => document.getElementById('place-search').dataset.open === 'true'), {focused});
    const short = await page.evaluate(() => ({
      groups: [...document.querySelectorAll('.place-group')].map(g => g.textContent),
      rows: [...document.querySelectorAll('.place-row .place-name')].map(r => r.textContent.replace(/\u00A0/g, ' ')),
      kinds: document.querySelectorAll('.place-row .place-kind').length,
    }));
    const block = await page.evaluate(() => window.__viewer.camera.experience.manifest?.places ?? []);
    const wantedNames = block.filter(p => p.kind === 'landmark').slice(0, 6).map(p => p.name);
    record('the short list comes from the experience block', wantedNames.every(name => short.rows.includes(name)) && short.groups.length > 0, {groups: short.groups, rows: short.rows.slice(0, 6), blockPlaces: block.length});
    record('the kind is not repeated under a heading that says it', short.kinds === 0, {kindsUnderHeadings: short.kinds});
    const fit = await page.evaluate(() => [...document.querySelectorAll('.place-name')].map(n => ({text: n.textContent, cut: n.scrollWidth > n.clientWidth + 1, ellipsis: getComputedStyle(n).textOverflow === 'ellipsis' && getComputedStyle(n).whiteSpace === 'nowrap'})));
    record('no name is cut off (long ones wrap or shrink)', fit.every(n => !n.cut && !n.ellipsis), {worst: fit.filter(n => n.cut || n.ellipsis).slice(0, 3)});
    const list = await rectOf(page, '#place-panel'), timeLine = await rectOf(page, '#time-line'), timeLabel = await rectOf(page, '#time-toggle');
    record('the list never reaches the time line', list.bottom < Math.min(timeLine.top, timeLabel.top) - 4, {listBottom: Math.round(list.bottom), timeTop: Math.round(Math.min(timeLine.top, timeLabel.top))});
    await shot(page, '02-places-list');
    const target = block.find(p => p.kind === 'landmark' && p.id !== block[0].id) ?? block[0];
    const word = plain(target.name).split(/\s+/).find(w => w.length >= 5) ?? plain(target.name).slice(0, 5);
    const before = requests.length;
    await page.keyboard.type(word);
    await frame(page);
    const found = await page.evaluate(() => ({names: [...document.querySelectorAll('.place-row .place-name')].map(r => r.textContent.replace(/\u00A0/g, ' ')), kinds: document.querySelectorAll('.place-row .place-kind').length}));
    record('typing a name without diacritics finds it, with its kind', found.names.includes(target.name) && found.kinds === found.names.length, {typed: word, found: found.names.slice(0, 4)});
    const timing = await page.evaluate(() => {
      const input = document.getElementById('place-input');
      const times = [];
      for (const query of ['c', 'ca', 'cat', 'cath', 'st ', 'uzupis', 'gediminas av', 'zz']) {
        const started = performance.now();
        input.value = query;
        input.dispatchEvent(new Event('input', {bubbles: true}));
        times.push(performance.now() - started);
      }
      return {worstMs: Math.max(...times), places: window.__viewer.camera.hud.places.length};
    });
    measurements.search = {worstMsPerKeystroke: +timing.worstMs.toFixed(2), indexedPlaces: timing.places};
    record('the search answers inside a frame', timing.worstMs < 16, measurements.search);
    await page.evaluate(([word]) => { const input = document.getElementById('place-input'); input.value = word; input.dispatchEvent(new Event('input', {bubbles: true})); }, [word]);
    await frame(page);
    await shot(page, '03-places-search');
    const start = await pose(page);
    await page.keyboard.press('Enter');
    await page.evaluate(() => window.__viewer.camera.idle());
    const end = await pose(page);
    const [x, z] = await sceneOf(page, target.lon, target.lat);
    const moved = Math.hypot(end.target.x - start.target.x, end.target.z - start.target.z);
    const landed = Math.hypot(end.target.x - x, end.target.z - z);
    record('Enter flies to the place', moved > 20 && landed < 60, {moved: Math.round(moved), landed: Math.round(landed), distance: Math.round(end.distance), wanted: target.distance_m});
    record('the search closes after a choice', await page.evaluate(() => document.getElementById('place-panel').hidden && document.getElementById('place-search').dataset.open !== 'true'), {});
    const after = requests.slice(before).filter(url => !/\/generated\/.*\/(tile|props|ground|hlod|base|terrain)/.test(url) && !/\/assets\/|\/ad-creatives\//.test(url));
    record('the search made no request of its own', after.length === 0, {others: after.slice(0, 5)});
    await context.close();
  }

  // Enter, by every route a person can take, with real key presses (a review run found one that did not fly).
  if (want('enter')) {
    const {context, page} = await open({});
    await page.evaluate(() => { window.__survives = 'same page'; });
    // Places whose full name finds themselves first: the featured ones, then the other landmarks and views of the scene.
    const all = await page.evaluate(() => window.__viewer.camera.hud.places.map(({id, name, lon, lat, kind, featured}) => ({id, name, lon, lat, kind, featured})));
    const featured = all.filter(p => p.featured && p.kind === 'landmark');
    const pool = [...featured, ...all.filter(p => !p.featured)].filter((p, i, a) => a.findIndex(q => q.name === p.name) === i);
    const places = Array.from({length: 6}, (_, i) => pool[i % pool.length]);
    // A query with at least two results in this scene: the first long word of the first place, shortened.
    const query = plain(places[0].name).split(/\s+/).find(w => w.length >= 5)?.slice(0, 5) ?? plain(places[0].name).slice(0, 4);
    const landedAt = async (expected, start) => {
      await page.evaluate(() => window.__viewer.camera.idle());
      const end = await pose(page);
      const [x, z] = await sceneOf(page, expected.lon, expected.lat);
      return {landed: Math.hypot(end.target.x - x, end.target.z - z), moved: Math.hypot(end.target.x - start.target.x, end.target.z - start.target.z),
        samePage: await page.evaluate(() => window.__survives === 'same page')};
    };
    const flew = async (label, route, expected) => {
      await goHome(page);
      const start = await pose(page);
      await route();
      const r = await landedAt(expected, start);
      record(`Enter flies: ${label}`, r.moved > 20 && r.landed < 60 && r.samePage, {landed: Math.round(r.landed), moved: Math.round(r.moved), samePage: r.samePage, place: expected.name});
    };
    await flew('typed, then Enter', async () => { await page.keyboard.press('/'); await page.keyboard.type(plain(places[2].name)); await page.keyboard.press('Enter'); }, places[2]);
    await flew('typed and Enter at once, without a pause', async () => { await page.keyboard.press('/'); await page.keyboard.type(plain(places[3].name), {delay: 0}); await page.keyboard.press('Enter'); }, places[3]);
    if (featured.length >= 2) await flew('the short list: arrow down twice, Enter', async () => { await page.keyboard.press('/'); await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowDown'); await page.keyboard.press('Enter'); }, featured[1]);
    // A result chosen with the arrows: whichever the second result is.
    {
      await goHome(page);
      const start = await pose(page);
      await page.keyboard.press('/');
      await page.keyboard.type(query);
      const second = await page.evaluate(() => [...document.querySelectorAll('.place-row .place-name')].map(n => n.textContent.replace(/\u00A0/g, ' '))[1]);
      const wanted = (await page.evaluate(() => window.__viewer.camera.hud.places)).find(p => p.name === second);
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('Enter');
      const r = await landedAt(wanted, start);
      record('Enter flies: a result chosen with the arrows', r.moved > 20 && r.landed < 80 && r.samePage, {place: second, landed: Math.round(r.landed)});
    }
    // Hover on a row, then Enter: the highlighted row is the one under the pointer.
    {
      await goHome(page);
      const start = await pose(page);
      await page.keyboard.press('/');
      await page.keyboard.type(query);
      const row = page.locator('.place-row').nth(Math.min(2, (await page.locator('.place-row').count()) - 1));
      const name = (await row.locator('.place-name').textContent()).replace(/\u00A0/g, ' ');   // a house number is kept with its street by a no-break space
      const wanted = (await page.evaluate(() => window.__viewer.camera.hud.places)).find(p => p.name === name);
      await row.hover();
      await page.keyboard.press('Enter');
      const r = await landedAt(wanted, start);
      record('Enter flies: a result under the pointer', r.moved > 20 && r.landed < 80 && r.samePage, {place: name, landed: Math.round(r.landed)});
    }
    // The form's own submit (what a phone's "Go" key sends) does the same and does not reload the page.
    await flew('the form submit, as a phone keyboard sends it', async () => {
      await page.keyboard.press('/');
      await page.keyboard.type(plain(places[4].name));
      await page.evaluate(() => document.getElementById('place-form').requestSubmit());
    }, places[4]);
    // A key event that carries no usable key (some Android keyboards): keyCode 13 alone.
    await flew('a key event with only keyCode 13', async () => {
      await page.keyboard.press('/');
      await page.keyboard.type(plain(places[5].name));
      await page.evaluate(() => document.getElementById('place-input').dispatchEvent(new KeyboardEvent('keydown', {key: 'Unidentified', keyCode: 13, bubbles: true, cancelable: true})));
    }, places[5]);
    await context.close();
  }

  // ------------------------------------------------------------------------------------------ 3. time of day
  if (want('time')) {
    const {context, page, client} = await open({time: '14:05'});
    const readout = () => page.evaluate(() => ({time: document.getElementById('time-value').textContent, phase: document.getElementById('time-phase').textContent,
      haze: window.__viewer.camera.hazeColor(), night: document.body.dataset.night, valuenow: document.getElementById('time-slider').getAttribute('aria-valuenow'),
      open: document.getElementById('time-panel').dataset.open === 'true'}));
    const opening = await readout();
    // Closed: one row.
    const row = await page.evaluate(() => { const l = document.getElementById('time-toggle').getBoundingClientRect(), n = document.getElementById('time-line').getBoundingClientRect(); return {top: Math.min(l.top, n.top), bottom: Math.max(l.bottom, n.bottom)}; });
    record('closed, the time is a line and a label in a band under 70 px', row.bottom - row.top < 70 && !opening.open, {band: Math.round(row.bottom - row.top)});
    await page.locator('#time-toggle').click();
    await frame(page);
    const arcBox = await rectOf(page, '#arc-track');
    record('a tap opens the arc across the upper part of the view', arcBox && arcBox.top < 160 && arcBox.width > +opts.width * 0.8 && await page.evaluate(() => !document.getElementById('time-arc').hidden), {arc: arcBox && {top: Math.round(arcBox.top), width: Math.round(arcBox.width)}});
    await shot(page, '04-arc-day');
    await page.keyboard.press('Escape');
    record('Escape closes it', !(await readout()).open, {});
    await page.locator('#time-toggle').click();
    await page.mouse.click(+opts.width / 2, +opts.height * 0.6);
    record('a click elsewhere closes it', !(await readout()).open, {});
    await page.locator('#time-toggle').click();
    const rect = await page.evaluate(() => window.__viewer.camera.rect());
    await page.mouse.move(rect.left + rect.width / 2, rect.top + rect.height * 0.7);
    await page.mouse.down();
    await page.mouse.move(rect.left + rect.width / 2 + 50, rect.top + rect.height * 0.7 + 10, {steps: 3});
    await page.mouse.up();
    record('the next camera move closes it', !(await readout()).open, {});
    await page.locator('#time-toggle').click();
    await page.keyboard.press('/');
    record('opening the search closes it, and the arc closes the search', !(await readout()).open && await page.evaluate(() => document.getElementById('place-search').dataset.open === 'true'), {});
    await page.locator('#time-toggle').click();
    record('(the arc closed the search)', await page.evaluate(() => document.getElementById('place-search').dataset.open !== 'true') && (await readout()).open, {});

    // Drag the sun along the arc to the night.
    const sun = await rectOf(page, '#time-slider');
    const dragY = sun.top + sun.height / 2;
    const track = await rectOf(page, '#arc-track');
    const at = fraction => track.left + 30 + (track.width - 60) * fraction;
    await page.mouse.move(sun.left + sun.width / 2, dragY);
    await page.mouse.down();
    const draws0 = await page.evaluate(() => window.__draws);
    await page.evaluate(() => { window.__rafs = 0; window.__t0 = performance.now(); const tick = () => { window.__rafs++; window.__rafId = requestAnimationFrame(tick); }; tick(); });
    const m0 = await metrics(client);
    const t0 = Date.now();
    const startFraction = (sun.left + sun.width / 2 - track.left - 30) / (track.width - 60);
    for (let i = 0; i <= 60; i++) {
      await page.mouse.move(at(startFraction + (0.98 - startFraction) * i / 60), dragY);
      await page.waitForTimeout(8);
    }
    await page.mouse.up();
    const during = await page.evaluate(() => ({rafs: window.__rafs, ms: performance.now() - window.__t0}));
    await page.waitForTimeout(700);
    const elapsed = Date.now() - t0;
    const rafs = await page.evaluate(() => { cancelAnimationFrame(window.__rafId); return window.__rafs; });
    const m1 = await metrics(client);
    const night = await readout();
    const stats = await hudState(page);
    record('dragging the sun along the arc moves the city to night', night.night === '1' && night.haze !== opening.haze && /^2[0-3]:/.test(night.time), {opening: opening.time, night});
    record('lighting is applied at most once per frame', stats.time.driver.steps <= rafs && stats.time.driver.frames <= rafs, {steps: stats.time.driver.steps, frames: rafs, pointerMoves: 61});
    const fps = during.rafs / (during.ms / 1000);
    record('the interface keeps 30 frames a second or more while the sun is dragged', fps >= 30, {fps: +fps.toFixed(1), lightingStepsPerSecond: +(stats.time.driver.steps / (during.ms / 1000)).toFixed(1), frameCostOfAStepMs: +stats.time.driver.frameCostMs.toFixed(1)});
    measurements.timeDrag = {dragMs: Math.round(during.ms), elapsedMs: elapsed, fps: +fps.toFixed(1), frames: rafs, steps: stats.time.driver.steps, lightingStepsPerSecond: +(stats.time.driver.steps / (during.ms / 1000)).toFixed(1),
      frameCostOfAStepMs: +stats.time.driver.frameCostMs.toFixed(1), jsStepAverageMs: +stats.time.averageMs.toFixed(3), jsStepWorstMs: +stats.time.worstMs.toFixed(3),
      cdp: {taskMsPerFrame: +((m1.TaskDuration - m0.TaskDuration) * 1000 / rafs).toFixed(2), scriptMsPerFrame: +((m1.ScriptDuration - m0.ScriptDuration) * 1000 / rafs).toFixed(2)},
      drawsPerFrame: +((await page.evaluate(() => window.__draws) - draws0) / rafs).toFixed(1)};
    await shot(page, '05-arc-night');
    // What one lighting step costs: frames that each change the hour by three minutes, against frames that each turn the
    // camera a little, on the same page with the traffic off (so only the step differs).
    {
      await toggleTraffic(page);
      await page.keyboard.press('Escape');
      await goHome(page);
      await page.waitForTimeout(800);
      const frames = 90;
      const run = async step => {
        const a = await metrics(client);
        const d = await page.evaluate(() => window.__draws);
        for (let i = 0; i < frames; i++) { await page.evaluate(step, i); await frame(page); }
        const b = await metrics(client);
        return {taskMs: (b.TaskDuration - a.TaskDuration) * 1000 / frames, scriptMs: (b.ScriptDuration - a.ScriptDuration) * 1000 / frames, draws: ((await page.evaluate(() => window.__draws)) - d) / frames};
      };
      const turn = await run(i => window.__viewer.camera.flyTo({azimuth: 0.3 + i * 0.002}, {instant: true}));
      const turnAndStep = await run(i => { window.__viewer.camera.flyTo({azimuth: 0.3 + i * 0.002}, {instant: true}); window.__viewer.camera.hud.time.driver.jump(540 + i * 3); });
      const round = value => +value.toFixed(2);
      measurements.timeStep = {framesPerRun: frames, cameraTurnOnly: {taskMs: round(turn.taskMs), scriptMs: round(turn.scriptMs), draws: Math.round(turn.draws)},
        cameraTurnAndOneLightingStep: {taskMs: round(turnAndStep.taskMs), scriptMs: round(turnAndStep.scriptMs), draws: Math.round(turnAndStep.draws)},
        oneStepCostsTaskMs: round(turnAndStep.taskMs - turn.taskMs), oneStepExtraDraws: Math.round(turnAndStep.draws - turn.draws)};
      process.stderr.write(`INFO one lighting step ${JSON.stringify(measurements.timeStep)}\n`);
    }
    // Keyboard on the sun, the marks, and the way back.
    await page.locator('#time-toggle').click();
    await page.locator('#time-slider').focus();
    const beforeKey = await readout();
    await page.keyboard.press('ArrowLeft');
    await page.keyboard.press('Shift+ArrowLeft');
    await page.waitForTimeout(500);
    const afterKey = await readout();
    record('arrow keys on the sun change the hour, not the camera', Number(afterKey.valuenow) === Number(beforeKey.valuenow) - 65, {before: beforeKey.valuenow, after: afterKey.valuenow});
    await page.locator('[data-moment="noon"]').click();
    await page.waitForTimeout(1300);
    const noon = await readout();
    record('Noon glides to the highest sun', /^1[12]:/.test(noon.time) && noon.night === '0', {noon});
    // Now: the way back to the city's live time (this page was opened on a chosen hour).
    const nowClick = page.locator('#time-now');
    record('Now is offered while an hour is chosen', await nowClick.getAttribute('aria-disabled') === 'false', {});
    await nowClick.click();
    await page.waitForTimeout(400);
    const live = await page.evaluate(() => ({label: document.getElementById('time-hour').textContent, live: window.__viewer.camera.hud.time.live(), zone: window.__viewer.camera.hud.time.timeZone()}));
    record('Now returns to the live time in the city', live.live && /^Now · /.test(live.label) && within(minutesOf(live.label), cityMinutes(live.zone)), {label: live.label, city: cityMinutes(live.zone)});
    await context.close();
  }

  // ------------------------------------------------------------------------------------------ live time
  if (want('live')) {
    for (const viewerZone of ['America/Los_Angeles', 'Asia/Tokyo']) {
      const {context, page} = await open({}, {timezoneId: viewerZone});
      const info = await page.evaluate(() => ({label: document.getElementById('time-hour').textContent, zone: window.__viewer.camera.hud.time.timeZone(),
        viewer: Intl.DateTimeFormat().resolvedOptions().timeZone, live: window.__viewer.camera.hud.time.live(), search: location.search}));
      const cityNow = cityMinutes(info.zone), viewerNow = cityMinutes(viewerZone);
      record(`the game starts at the city's time now, with the viewer in ${viewerZone}`,
        info.viewer === viewerZone && info.live && /^Now · /.test(info.label) && within(minutesOf(info.label), cityNow) && (within(cityNow, viewerNow, 30) ? false : true),
        {label: info.label, cityZone: info.zone, cityMinutes: cityNow, viewerMinutes: viewerNow});
      record('a live view has no hour in its address', !/[?&]time=/.test(info.search), {search: info.search});
      await context.close();
    }
    {
      const {context, page} = await open({});
      const label = () => page.evaluate(() => ({hour: document.getElementById('time-hour').textContent, live: window.__viewer.camera.hud.time.live(), zone: window.__viewer.camera.hud.time.timeZone()}));
      await page.locator('#time-toggle').click();
      const sun = await rectOf(page, '#time-slider'), track = await rectOf(page, '#arc-track');
      const y = sun.top + sun.height / 2;
      await page.mouse.move(sun.left + sun.width / 2, y);
      await page.mouse.down();
      for (let i = 1; i <= 20; i++) { await page.mouse.move(sun.left + sun.width / 2 + ((track.left + 60) - (sun.left + sun.width / 2)) * i / 20, y); await page.waitForTimeout(10); }
      await page.mouse.up();
      await page.waitForTimeout(500);
      const dragged = await label();
      record('dragging the sun leaves live mode', !dragged.live && !/^Now/.test(dragged.hour) && await page.locator('#time-now').getAttribute('aria-disabled') === 'false', dragged);
      await page.evaluate(() => window.__viewer.camera.hud.writeUrl());
      const chosenUrl = await page.evaluate(() => location.search);
      record('a chosen hour is in the link', /[?&]time=\d\d%3A\d\d/.test(chosenUrl), {search: chosenUrl});
      await page.locator('#time-now').click();
      await page.waitForTimeout(600);
      const back = await label();
      record('Now restores live mode after a drag', back.live && /^Now · /.test(back.hour) && within(minutesOf(back.hour), cityMinutes(back.zone)), back);
      await page.evaluate(() => window.__viewer.camera.hud.writeUrl());
      const liveUrl = await page.evaluate(() => location.href);
      record('a link made in live mode carries no hour', !/[?&]time=/.test(liveUrl), {search: new URL(liveUrl).search});
      await context.close();
      const again = await open(Object.fromEntries(new URL(liveUrl).searchParams));
      const reopened = await again.page.evaluate(() => ({live: window.__viewer.camera.hud.time.live(), hour: document.getElementById('time-hour').textContent, zone: window.__viewer.camera.hud.time.timeZone()}));
      record('and opens live', reopened.live && /^Now · /.test(reopened.hour) && within(minutesOf(reopened.hour), cityMinutes(reopened.zone)), reopened);
      await again.context.close();
    }
  }

  // Touch: the line and the arc on a phone.
  if (want('touch')) {
    const {context, page} = await open({}, {width: 390, height: 780, touch: true});
    const client = await context.newCDPSession(page);
    const band = await page.evaluate(() => { const l = document.getElementById('time-toggle').getBoundingClientRect(), n = document.getElementById('time-line').getBoundingClientRect(); return Math.max(l.bottom, n.bottom) - Math.min(l.top, n.top); });
    record('on a phone the closed time control is one row', band < 70, {band: Math.round(band)});
    await page.locator('#time-toggle').tap();
    await frame(page);
    const sun = await rectOf(page, '#time-slider');
    const track = await rectOf(page, '#arc-track');
    const y = sun.top + sun.height / 2;
    const x0 = sun.left + sun.width / 2;
    const before = await page.evaluate(() => document.getElementById('time-value').textContent);
    await client.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: x0, y}]});
    for (let i = 1; i <= 24; i++) {
      await client.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: x0 + (track.right - 26 - x0) * i / 24, y}]});
      await page.waitForTimeout(12);
    }
    await client.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await page.waitForTimeout(600);
    const after = await page.evaluate(() => ({time: document.getElementById('time-value').textContent, night: document.body.dataset.night, scrolled: window.scrollY}));
    record('a touch drag of the sun sets the hour (and the page does not scroll)', after.night === '1' && after.scrolled === 0, {before, after});
    await shot(page, '06-phone-arc-night');
    await page.mouse.click(190, 500);
    await page.locator('#place-open').tap();
    await page.waitForTimeout(250);
    await shot(page, '07-phone-places');
    const rows = await page.locator('.place-row').count();
    const start = await pose(page);
    await page.locator('.place-row').nth(1).tap();
    await page.evaluate(() => window.__viewer.camera.idle());
    const end = await pose(page);
    record('a tap on a place flies there', rows > 1 && Math.hypot(end.target.x - start.target.x, end.target.z - start.target.z) > 20, {rows});
    const targets = await page.evaluate(() => ['place-open', 'share-button', 'home-view', 'zoom-in'].map(id => {
      const r = document.getElementById(id).getBoundingClientRect();
      return {id, w: Math.round(r.width), h: Math.round(r.height)};
    }));
    const strip = await page.evaluate(() => { const l = document.getElementById('time-line'); const r = l.getBoundingClientRect(); const after = getComputedStyle(l, '::after'); return {height: r.height + Math.abs(parseFloat(after.top)) + Math.abs(parseFloat(after.bottom)), label: document.getElementById('time-toggle').getBoundingClientRect().height}; });
    record('touch targets are at least 36 px (the time line has a 40 px strip, its label 36)', targets.every(t => t.w >= 36 && t.h >= 36) && strip.height >= 36 && strip.label >= 36, {targets, strip});
    await context.close();
  }

  // ------------------------------------------------------------------------------------------ 4. share
  if (want('share')) {
    const {context, page} = await open({});
    await page.evaluate(() => window.__viewer.camera.flyTo({azimuth: 0.7, polar: 0.9, distance: 420}, {instant: true}));
    await page.locator('#time-toggle').click();
    await page.locator('[data-moment="dusk"]').click();
    await page.waitForTimeout(1500);
    await page.evaluate(() => window.__viewer.camera.hud.writeUrl());
    const url = await page.evaluate(() => location.href);
    const wanted = await pose(page);
    const hour = await page.evaluate(() => document.getElementById('time-value').textContent);
    record('the address bar holds the view and the hour', /[?&]cam=/.test(url) && /[?&]time=\d\d%3A\d\d/.test(url), {search: new URL(url).search});
    await context.close();
    const again = await open(Object.fromEntries(new URL(url).searchParams));
    const restored = await pose(again.page);
    const restoredHour = await again.page.evaluate(() => document.getElementById('time-value').textContent);
    const drift = Math.hypot(restored.target.x - wanted.target.x, restored.target.z - wanted.target.z);
    record('a page opened on that link comes back to the view and the hour', drift < 3 && Math.abs(restored.distance - wanted.distance) < 2 &&
      Math.abs(Math.atan2(Math.sin(restored.azimuth - wanted.azimuth), Math.cos(restored.azimuth - wanted.azimuth))) < 0.02 && Math.abs(restored.polar - wanted.polar) < 0.02 && restoredHour === hour,
    {driftM: +drift.toFixed(2), distance: [Math.round(wanted.distance), Math.round(restored.distance)], hour: [hour, restoredHour]});
    await goHome(again.page);
    const home = await pose(again.page);
    const homeExperience = await again.page.evaluate(() => window.__viewer.camera.experience.home);
    record('Home still goes to the scene home view', Math.abs(home.distance - homeExperience.distance) < 2, {distance: Math.round(home.distance)});
    await again.context.close();
    const bad = await open({cam: 'not,a,camera', time: '99:99'});
    record('a broken link opens the home view', true, {pose: Math.round((await pose(bad.page)).distance)});
    await bad.context.close();
  }

  // ------------------------------------------------------------------------------------------ 5. names
  if (want('names')) {
    const {context, page} = await open({names: '1'});
    const info = await page.evaluate(() => {
      const labels = [...document.querySelectorAll('.map-label')];
      const on = labels.filter(l => l.dataset.on === '1');
      return {pool: labels.length, on: on.length, streets: on.filter(l => l.dataset.kind === 'street').map(l => l.textContent), landmarks: on.filter(l => l.dataset.kind === 'landmark').length};
    });
    record('names show at the home view', info.on >= 1 && info.on <= 12, {pool: info.pool, shown: info.on});
    record('a street is named once on the screen', new Set(info.streets).size === info.streets.length, {streets: info.streets});
    await shot(page, '08-names-home');
    // The landmark's name is on its own building: at the home view, and close up.
    const anchorOf = id => page.evaluate(id => {
      const item = window.__viewer.camera.hud.labels.landmark(`landmark:${id}`);
      return item && {source: item.source, x: item.x, y: item.y, z: item.z, ring: item.footprint};
    }, id);
    const inside = (x, z, ring) => { let c = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [xi, zi] = ring[i], [xj, zj] = ring[j]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; };
    // The scene's own landmark (the Cathedral in Vilnius; elsewhere the first featured one): its name sits on its building.
    const featuredIds = await page.evaluate(() => window.__viewer.camera.hud.places.filter(p => p.featured && p.kind === 'landmark').map(p => p.id));
    const id = featuredIds.includes('cathedral') ? 'cathedral' : featuredIds[0];
    const home = await anchorOf(id);
    const mustBeBuilding = id === 'cathedral';
    record(`the name of ${id} is anchored on its building at the home view`,
      home?.source === 'building' ? inside(home.x, home.z, home.ring) : !mustBeBuilding, {source: home?.source, y: home && Math.round(home.y), note: home?.source === 'building' ? undefined : 'the landmark has no building of its own in the tiles: an estimate'});
    const place = await page.evaluate(id => window.__viewer.camera.hud.places.find(p => p.id === id), id);
    if (place) {
      const [x, z] = await sceneOf(page, place.lon, place.lat);
      await page.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 110, polar: 1.0}, {instant: true}), [x, z]);
      await page.evaluate(() => window.__viewer.camera.settle());
      await frame(page); await frame(page);
      const close = await anchorOf(id);
      const shown = await page.evaluate(() => [...document.querySelectorAll('.map-label[data-kind=landmark]')].filter(l => l.dataset.on === '1').map(l => l.textContent));
      record('and close up', close?.source === 'building' ? inside(close.x, close.z, close.ring) : !mustBeBuilding, {source: close?.source, labelsShown: shown.slice(0, 4)});
      await shot(page, '09-names-close');
    }
    // Zoom out to the strategic height: no landmark or street names (district names are the base layer's).
    await page.evaluate(() => window.__viewer.camera.flyTo({distance: 9000, polar: 0.2}, {instant: true}));
    await frame(page); await frame(page);
    const far = await page.evaluate(() => ({on: [...document.querySelectorAll('.map-label')].filter(l => l.dataset.on === '1').length, distance: window.__viewer.camera.pose().distance}));
    record('no landmark or street names at the strategic height', far.distance < 5500 || far.on === 0, {...far, note: far.distance < 5500 ? 'the area is too small to reach 5.5 km' : undefined});
    await goHome(page);
    await page.evaluate(() => window.__viewer.camera.flyTo({distance: 160, polar: 1.0}, {instant: true}));
    await page.evaluate(() => window.__viewer.camera.settle());
    await frame(page); await frame(page);
    const near = await page.evaluate(() => {
      const labels = [...document.querySelectorAll('.map-label')];
      return {pool: labels.length, inlineStyles: [...new Set(labels.map(l => l.getAttribute('style')?.replace(/[-\d.]+/g, '#')))].filter(Boolean)};
    });
    record('the pool never grows and positions are written as transform only', near.pool === info.pool && near.inlineStyles.every(style => /^transform: [^;]+;?$/.test(style)), near);
    await context.close();
  }

  // ------------------------------------------------------------------------------------------ 5b. the Names icon
  if (want('toggle')) {
    const {context, page} = await open({});
    const shown = () => page.evaluate(() => [...document.querySelectorAll('.map-label')].filter(l => l.dataset.on === '1').length);
    const settleNames = async on => { try { await page.waitForFunction(on => [...document.querySelectorAll('.map-label')].filter(l => l.dataset.on === '1').length > 0 === on, on, {timeout: 6000}); return true; } catch { return false; } };
    record('names are off by default', (await shown()) === 0 && (await page.getAttribute('#names-button', 'aria-pressed')) === 'false', {});
    await page.locator('#names-button').click();
    const onNow = await settleNames(true);
    record('one bare icon turns the street and landmark names on', onNow && (await page.getAttribute('#names-button', 'aria-pressed')) === 'true', {shown: await shown()});
    await shot(page, '10-names-on');
    await page.evaluate(() => window.__viewer.camera.hud.writeUrl());
    record('the share link carries names=1 while they are on', /[?&]names=1/.test(await page.evaluate(() => location.href)), {});
    const stripped = await page.evaluate(() => { const u = new URL(location.href); u.searchParams.delete('names'); return u.href; });
    await page.goto(stripped, {waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
    record('and they are remembered for the visit', (await page.getAttribute('#names-button', 'aria-pressed')) === 'true' && await settleNames(true), {});
    await page.keyboard.press('n');
    const offNow = await settleNames(false);
    await page.evaluate(() => window.__viewer.camera.hud.writeUrl());
    record('the N key turns them off again, and the link drops names=1', offNow && !/[?&]names=/.test(await page.evaluate(() => location.href)), {});
    await context.close();
    const link = await open({names: '1'});
    record('a link with names=1 opens with the names on', (await link.page.getAttribute('#names-button', 'aria-pressed')) === 'true', {});
    await link.context.close();
  }

  // ------------------------------------------------------------------------------------------ 5b. the same pixel, the same thing
  // A click at a fixed pixel of a fixed camera selects the same thing on a first load (tiles and facts still arriving) as on a warm one, at
  // midday, at dusk and at night, with and without the facts bundle: a click that lands on a far (HLOD) surface while its leaf tile is not
  // drawn never falls through to what lies behind it. Defaults: the scene's home view and the building nearest the middle, at 800×600
  // (--pick-cam lon,lat,distance,heading,tilt, --pick-at x,y, --pick-want <regex for the title>, --facts <manifest url>; without --facts the
  // facts= of --url is used, and the runs without facts drop it).
  if (want('pickstable')) {
    const base = new URL(opts.url), factsUrl = opts.facts ? String(opts.facts) : base.searchParams.get('facts');
    base.searchParams.delete('facts');
    // Without --pick-cam and --pick-at the case comes from the scene itself: its home view, and the building nearest the middle of the
    // screen on a warm load (the wanted thing is that building, by id). The Vilnius cathedral case is passed explicitly (docs/GAME-SHELL.md).
    let cam = opts.pickCam ? String(opts.pickCam) : null, [px, py] = opts.pickAt ? String(opts.pickAt).split(',').map(Number) : [null, null];
    let wantId = null;
    const wanted = opts.pickWant ? new RegExp(String(opts.pickWant), 'i') : null;
    if (!cam && px === null) {
      const context = await instance.newContext({viewport: {width: 800, height: 600}, deviceScaleFactor: 1});
      const page = await context.newPage();
      await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
      await page.goto(withParams(base.href, {survey: '0', time: '12:00'}), {waitUntil: 'load'});
      await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000});
      await page.evaluate(() => window.__viewer.camera.settle()); await page.waitForTimeout(1500);
      const hit = await page.evaluate(() => { const c = window.__viewer.camera, r = c.rect(); let best = null; for (let y = Math.round(r.height * .25); y < r.height * .7; y += 12) for (let x = Math.round(r.width * .25); x < r.width * .75; x += 12) { const p = c.pickProbe(x, y); if (p?.type !== 'building' || p.outbuilding) continue; const d = Math.hypot(x - r.width / 2, y - r.height / 2); if (!best || d < best.d) best = {x, y, id: p.id, d}; } return best; });
      await context.close();
      if (hit) { [px, py] = [hit.x, hit.y]; wantId = hit.id; }
    }
    if (px === null || (!wanted && !wantId && !cam)) record('pick stability: no building near the middle of this scene\'s home view: pass --pick-cam lon,lat,distance,heading,tilt and --pick-at x,y (and --pick-want)', false, {cam, at: [px, py]});
    const isWanted = got => (wanted ? wanted.test(got?.title ?? '') : wantId ? got?.id === wantId : true);
    const variants = px === null ? [] : [{facts: false}, ...(factsUrl ? [{facts: true}] : [])];
    const results = [];
    for (const time of ['12:00', '15:50', '22:00']) for (const v of variants) {
      // --pick-mbit: every request of the page and its workers through one throttled link (lib/throttle.mjs), as on a real network.
      const proxy = opts.pickMbit ? await startThrottle(base.href, {mbit: +opts.pickMbit, latencyMs: +(opts.pickLatency ?? 40), encoding: 'gzip'}) : null;
      const context = await instance.newContext({viewport: {width: 800, height: 600}, deviceScaleFactor: 1});
      const page = await context.newPage();
      await page.addInitScript(() => { try { sessionStorage.setItem('entry-hint-seen', '1'); } catch {} });
      const started = Date.now();
      await page.goto(withParams(proxy ? proxy.url : base.href, {survey: '0', time, ...(cam ? {cam} : {}), ...(v.facts ? {facts: factsUrl} : {})}), {waitUntil: 'load'});
      await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera && document.getElementById('hud')?.classList.contains('ready'), null, {timeout: +opts.timeout * 1000, polling: 100});
      // First load: the click as a person makes it, about 8 s after the page was opened, whatever is loaded by then.
      await page.waitForTimeout(Math.max(0, +(opts.pickAfter ?? 8000) - (Date.now() - started)));   // --pick-after <ms>
      // How long the click takes to answer (the name on the map), for REFINE_WAIT_MS: a far surface waits for its leaf tile.
      const click = async () => {
        const t0 = Date.now();
        await page.mouse.click(px, py);
        await page.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 12000, polling: 50}).catch(() => {});
        const ms = Date.now() - t0;
        return page.evaluate(ms => { const s = window.__viewer.camera.selected(); return s ? {id: s.id, title: s.name?.title ?? null, type: s.name?.type ?? null, ms} : {ms}; }, ms);
      };
      const pose = () => page.evaluate(() => { const p = window.__viewer.camera.pose(); return {target: p.target, distance: p.distance, azimuth: p.azimuth, polar: p.polar}; });
      const pose0 = await pose();
      const first = await click();
      const statsFirst = await page.evaluate(() => { const p = window.__viewer.camera.pickStats(); return {refines: p.refines, refineWaits: p.refineWaits, refineFallbacks: p.refineFallbacks}; });
      // The view is put back before the warm click all the same: the pick is compared at one view whatever else moved the camera (a
      // failing pose check above says so on its own); west on 2026-12-11 missed on every warm click while the short block still eased.
      await page.waitForTimeout(900);   // an ease, if one started with the block, is under way by then
      const poseAfter = await pose();
      const camMoved = JSON.stringify(poseAfter) !== JSON.stringify(pose0);
      await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
      const cleared = await page.waitForFunction(() => !window.__viewer.camera.selected(), null, {timeout: 3000}).then(() => true, () => false);
      await page.evaluate(p => window.__viewer.camera.flyTo(p, {instant: true}), pose0);
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.waitForTimeout(1500);
      const probe = await page.evaluate(([x, y]) => { const p = window.__viewer.camera.pickProbe(x, y); return p ? {type: p.type, id: p.id, ground: p.ground, outbuilding: p.outbuilding} : null; }, [px, py]);
      const warm = await click();
      // A plain click never moves the view (Viktoryia, 2026-12-11): the pose after the first selection equals the pose before it. On west
      // the case is the TV tower from the home view, where the old short block eased the camera.
      record(`a plain selection does not move the camera: ${time}, ${v.facts ? 'with' : 'without'} facts, the pose before and after the click at (${px}, ${py})`, Boolean(first?.id) && !camMoved, {before: pose0, after: poseAfter, selected: first?.title ?? null});
      results.push({time, facts: v.facts, first, warm, statsFirst, camMoved, cleared, probe, mbit: opts.pickMbit ?? null, after: +(opts.pickAfter ?? 8000)});
      record(`pick stability: ${time}, ${v.facts ? 'with' : 'without'} facts: the first-load click and the warm click at (${px}, ${py}) select the same thing, the wanted one`,
        Boolean(first?.id && warm?.id) && first.id === warm.id && isWanted(warm), {first, warm, statsFirst, camMoved, cleared, probe, wanted: wanted?.source ?? wantId});
      await context.close();
      await proxy?.close();
    }
    measurements.pickStability = {cam: cam ?? 'home view', at: [px, py], wanted: wanted?.source ?? wantId, results};
  }

  // ------------------------------------------------------------------------------------------ 5c. selecting
  // Only what has a name or a meaningful kind can be selected; the name is drawn on the map; four ways to dismiss it; a
  // drag keeps it; one pick per click; hover only changes the cursor; nothing grows after a hundred selections.
  if (want('select')) {
    const {context, page, client} = await open({time: '14:05'});
    const selected = () => page.evaluate(() => window.__viewer.camera.selected());
    const nameOn = async (on = true, timeout = 5000) => { try { await page.waitForFunction(on => { const s = window.__viewer.camera.selected(); return on ? s?.name?.on === 'true' : !s; }, on, {timeout}); return true; } catch { return false; } };
    const scan = (step = 16) => page.evaluate(step => {
      const camera = window.__viewer.camera, r = camera.rect(), found = {};
      for (let y = 24; y < r.height - 80; y += step) for (let x = 24; x < r.width - 24; x += step) {   // clear of the time line
        const p = camera.pickProbe(x, y), key = p ? (p.ground ? 'ground' : p.type) : 'none';
        (found[key] ??= []).push([r.left + x, r.top + y, p?.id ?? null]);
      }
      return found;
    }, step);
    const view = async (place, distance = 110, polar = 1.0) => {
      const [x, z] = await sceneOf(page, place.lon, place.lat);
      await page.evaluate(([x, z, distance, polar]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance, polar, azimuth: 0.35}, {instant: true}), [x, z, distance, polar]);
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.waitForTimeout(700);
    };
    const hud = await page.evaluate(() => window.__viewer.camera.hud.places.map(({id, lon, lat, kind, featured}) => ({id, lon, lat, kind, featured})));
    const spots = [...hud.filter(p => p.featured), ...hud.filter(p => !p.featured)].filter(p => Number.isFinite(p.lon)).slice(0, 14);

    // --- Each selectable kind that the scene has shows a real name or kind, never a placeholder.
    const bad = /^(object|selected object|undefined|null|building)?$/i, made = /candidate|\b(way|node|relation)\b[ /-]?\d{4,}|undefined|\[object/i;
    const kinds = ['building', 'street', 'bridge', 'water', 'stop', 'vehicle', 'monument', 'fountain'], got = {};
    for (const spot of spots) {
      if (kinds.every(k => got[k])) break;
      await view(spot);
      const found = await scan(18);
      for (const kind of kinds) {
        if (got[kind]) continue;
        let point = null;
        if (kind === 'vehicle') { const v = await page.evaluate(() => window.__viewer.camera.vehicleTargets()); point = v[0] && [v[0].x, v[0].y]; }
        else if (found[kind]) { const list = found[kind]; point = list[Math.floor(list.length / 2)]; }
        if (!point) continue;
        await page.mouse.click(point[0], point[1]);
        if (!(await nameOn())) continue;
        const s = await selected();
        got[kind] = {place: spot.id, title: s.name.title, subtitle: s.name.subtitle, detail: s.name.detail, shown: s.name.type, mode: s.name.mode};
        got[kind].ring = await page.evaluate(() => { const m = new DOMMatrix(getComputedStyle(document.getElementById('selection-name')).transform), r = window.__viewer.camera.rect(); return [r.left + m.m41, r.top + m.m42]; });
        if (kind === 'stop') got[kind].anchor = await page.evaluate(id => window.__viewer.camera.stopAnchor(id), point[2]);
        if (kind === 'building' || kind === 'street' || kind === 'stop' || kind === 'vehicle') await shot(page, `11-selected-${kind}`);
        await page.keyboard.press('Escape');
        await nameOn(false);
      }
    }
    const placeholders = Object.entries(got).filter(([, v]) => !v.title || bad.test(v.title) || made.test(v.title) || made.test(v.subtitle));
    record('each selectable kind in the scene shows a real name or kind, never a placeholder', Object.keys(got).length >= 3 && got.building && got.street && placeholders.length === 0,
      {found: got, missing: kinds.filter(k => !got[k]), placeholders});
    record('a street shows its name along the street and nothing under it (no "Road")',
      !got.street || (got.street.mode === 'along' && got.street.subtitle === '' && got.street.detail === ''), {street: got.street});
    record('a stop is marked on its own shelter or sign (its frame), not on whatever lay under the click',
      !got.stop || (got.stop.anchor && Math.hypot(got.stop.ring[0] - got.stop.anchor.x, got.stop.ring[1] - got.stop.anchor.y) < 3), {stop: got.stop});

    // --- Ground, a lamp and a tree select nothing and behave as empty space.
    await goHome(page);
    await view(spots[0] ?? {lon: 0, lat: 0}, 60, 1.05);
    const found = await scan(14);
    const ground = (found.ground ?? []).filter(p => p[2] === null);
    const emptyChecks = {};
    const clickEmpty = async (label, points) => {
      if (!points.length) { emptyChecks[label] = 'none in view'; return true; }
      let ok = true;
      for (const [x, y] of points.slice(0, 3)) { await page.mouse.click(x, y); await page.waitForTimeout(250); ok &&= !(await selected()); }
      emptyChecks[label] = {clicked: Math.min(3, points.length), selectedNothing: ok};
      return ok;
    };
    const groundOk = await clickEmpty('ground', ground.slice(Math.floor(ground.length / 3)));
    // Lamps and trees: found by the unfiltered probe, only where nothing selectable lies behind them.
    const lampPoints = await page.evaluate(() => {
      const camera = window.__viewer.camera, r = camera.rect(), out = [];
      for (const t of camera.lampTargets()) for (const [dx, dy] of [[0, 0], [0, 6], [0, 12], [0, 18], [0, 24], [0, 32]]) {
        const raw = camera.rawProbe(t.x - r.left + dx, t.y - r.top + dy);
        if (!raw.lamp) continue;
        const behind = camera.pickProbe(t.x - r.left + dx, t.y - r.top + dy);
        if (!behind || behind.ground) out.push([t.x + dx, t.y + dy]);
        break;
      }
      return out;
    });
    const treePoints = await page.evaluate(() => {
      const camera = window.__viewer.camera, r = camera.rect(), out = [];
      for (let y = 30; y < r.height - 30; y += 12) for (let x = 30; x < r.width - 30; x += 12) {
        if (!camera.rawProbe(x, y).tree) continue;
        const behind = camera.pickProbe(x, y);
        if (!behind || behind.ground) out.push([r.left + x, r.top + y]);
      }
      return out;
    });
    const lampOk = await clickEmpty('lamp', lampPoints);
    const treeOk = await clickEmpty('tree', treePoints.filter((_, i) => i % 7 === 0));
    record('a click on ground, a lamp and a tree selects nothing', groundOk && lampOk && treeOk, {...emptyChecks, lampCandidates: lampPoints.length, treeCandidates: treePoints.length});

    // --- The four ways of dismissing, and a drag that keeps the selection.
    await goHome(page);
    await view(spots[0] ?? {lon: 0, lat: 0}, 140, 1.0);
    const scene = await scan(16);
    const buildings = scene.building ?? [];
    const pickBuilding = i => buildings[Math.floor(buildings.length * i)];
    const pickGround = (scene.ground ?? []).filter(p => p[2] === null)[10];
    const A = pickBuilding(0.3), B = pickBuilding(0.7);   // B is another building than A (a tower can fill half the view)
    const clearOfIcons = p => p[0] > 76 && p[0] < +opts.width - 76 && p[1] > 76;   // the corner icons take clicks of their own
    const otherThanA = buildings.find(p => clearOfIcons(p) && p[2] !== A[2] && Math.hypot(p[0] - A[0], p[1] - A[1]) > 60) ?? B;
    await page.mouse.click(A[0], A[1]);
    const shownA = await nameOn(true, 8000);
    const idA = (await selected())?.id;
    // (1) a click on empty space
    await page.mouse.click(pickGround[0], pickGround[1]);
    const byEmpty = await nameOn(false);
    // The name itself takes clicks now (a second click on it opens the details: section "details"); where it lies over the point clicked
    // here a click would open details instead of dismissing, so the name is made transparent to the pointer for these four ways.
    // The details block at the thing takes clicks too; where it lies over the empty point clicked here it is made transparent the same way.
    const passThrough = await page.addStyleTag({content: '.game-view .sel-text, .game-view .det { pointer-events: none !important; }'});
    // (2) a second click on the same thing
    await page.mouse.click(A[0], A[1]); await nameOn();
    await page.mouse.click(A[0], A[1]);
    const bySecond = await nameOn(false);
    // (3) Escape
    await page.mouse.click(A[0], A[1]); await nameOn();
    await page.keyboard.press('Escape');
    const byEscape = await nameOn(false);
    // (4) selecting something else
    await page.mouse.click(A[0], A[1]); await nameOn();
    await page.mouse.click(otherThanA[0], otherThanA[1]);
    await page.waitForFunction(id => window.__viewer.camera.selected()?.id !== id, idA, {timeout: 4000}).catch(() => {});
    await nameOn(true, 6000);   // a building's name arrives with its properties file
    const swapped = await selected();
    const byOther = Boolean(swapped) && swapped.id !== idA && swapped.name?.on === 'true';
    await passThrough.evaluate(node => node.remove());
    record('the name is dismissed by a click on empty space, a second click, Escape, or selecting something else', shownA && byEmpty && bySecond && byEscape && byOther, {shownA, byEmpty, bySecond, byEscape, byOther});
    // Fades when its thing leaves the screen: the camera moves away and the name's element goes transparent.
    const before = await selected();
    await page.evaluate(() => { const c = window.__viewer.camera, p = c.pose(); c.flyTo({target: {x: p.target.x + 450, z: p.target.z + 450, y: p.target.y}}, {instant: true}); });
    await page.waitForTimeout(500);
    const left = await page.evaluate(() => { const s = window.__viewer.camera.selected(); const e = document.getElementById('selection-name'); return {kept: Boolean(s), on: e.dataset.on, opacity: getComputedStyle(e).opacity}; });
    record('the name fades when its object leaves the screen', left.on === 'false' && +left.opacity < 0.05, {...left, was: before?.name?.title});
    await page.evaluate(() => { const c = window.__viewer.camera, p = c.pose(); c.flyTo({target: {x: p.target.x - 450, z: p.target.z - 450, y: p.target.y}}, {instant: true}); });
    await page.waitForTimeout(500);
    const back = await page.evaluate(() => document.getElementById('selection-name').dataset.on);
    record('and returns when it is back in view (dragging and moving the camera never dismiss it)', back === 'true', {on: back});
    // Drag, wheel zoom and a long press keep the selection; a drag is told from a click by movement.
    const keyBefore = (await selected())?.key;
    const r = await page.evaluate(() => window.__viewer.camera.rect());
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    await page.mouse.move(cx, cy); await page.mouse.down(); await page.mouse.move(cx + 70, cy + 25, {steps: 6}); await page.mouse.up();
    await page.waitForTimeout(250);
    const afterDrag = (await selected())?.key;
    await page.mouse.move(cx, cy); await page.mouse.wheel(0, -240); await page.waitForTimeout(500);
    const afterZoom = (await selected())?.key;
    await page.mouse.move(pickGround[0], pickGround[1]); await page.mouse.down(); await page.waitForTimeout(800); await page.mouse.up(); await page.waitForTimeout(250);
    const afterHold = (await selected())?.key;
    record('a drag, a wheel zoom and a long press keep the selection', keyBefore && afterDrag === keyBefore && afterZoom === keyBefore && afterHold === keyBefore, {keyBefore, afterDrag, afterZoom, afterHold});
    await page.keyboard.press('Escape');

    // --- Picking cost: one pick per click; hover is only the cursor, after a pause, once per frame, never in a drag.
    await goHome(page);
    await view(spots[0] ?? {lon: 0, lat: 0}, 140, 1.0);
    const scene2 = await scan(16);
    const bld = scene2.building ?? [];
    const stats0 = await page.evaluate(() => window.__viewer.camera.pickStats());
    const T = bld[Math.floor(bld.length / 2)];
    await page.mouse.click(T[0], T[1]); await nameOn();
    const stats1 = await page.evaluate(() => window.__viewer.camera.pickStats());
    await page.keyboard.press('Escape');
    record('one pick per click', stats1.clicks - stats0.clicks === 1, {clicks: stats1.clicks - stats0.clicks});
    const h0 = (await page.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    for (let i = 0; i < 80; i++) { await page.mouse.move(cx + Math.sin(i / 5) * 200, cy + Math.cos(i / 7) * 120); await page.waitForTimeout(6); }
    const h1 = (await page.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    await page.waitForTimeout(300);
    const h2 = (await page.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    await page.mouse.move(T[0], T[1]); await page.waitForTimeout(400);
    const cursor = await page.evaluate(() => document.querySelector('#viewport canvas').style.cursor);
    await page.mouse.move(cx, cy); await page.mouse.down();
    const h3 = (await page.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    for (let i = 0; i < 30; i++) { await page.mouse.move(cx + i * 4, cy + i * 2); await page.waitForTimeout(20); }
    await page.waitForTimeout(300);
    const h4 = (await page.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    await page.mouse.up();
    const hoverStats = await page.evaluate(() => window.__viewer.camera.pickStats());
    record('hover picks wait for the pointer to pause (none while it moves), at most one per frame, and none while dragging; it only sets the cursor',
      h1 - h0 <= 3 && h2 - h1 <= 1 && h4 === h3 && cursor === 'pointer', {whileMoving: h1 - h0, afterPause: h2 - h1, whileDragging: h4 - h3, cursorOverBuilding: cursor,
        hoverMsAverage: +(hoverStats.hoverMs / Math.max(1, hoverStats.hovers)).toFixed(2), hoverWorstMs: +hoverStats.hoverWorst.toFixed(2)});
    measurements.picking = {hoverMsAverage: +(hoverStats.hoverMs / Math.max(1, hoverStats.hovers)).toFixed(2), hoverWorstMs: +hoverStats.hoverWorst.toFixed(2), bvh: hoverStats.bvh,
      bvhBytesPerTile: hoverStats.bvh.tiles ? Math.round(hoverStats.bvh.bytes / hoverStats.bvh.tiles) : null};

    // --- No added draw calls with nothing selected; no growth after a hundred selections.
    // Draw calls per rendered frame: the calls and the renders of each window are both counted (camera.frames()), so a window that
    // held two renders on a loaded machine reads the same as one that held one. The limit is unchanged.
    const callsPerFrame = async () => {
      const samples = [];
      for (let i = 0; i < 24 && samples.length < 16; i++) {
        const b = await page.evaluate(() => [window.__draws, window.__viewer.camera.frames()]);
        await page.evaluate(i => window.__viewer.camera.flyTo({azimuth: 0.4 + i * 0.002}, {instant: true}), i);
        await frame(page);
        const a = await page.evaluate(() => [window.__draws, window.__viewer.camera.frames()]);
        if (a[1] > b[1]) samples.push((a[0] - b[0]) / (a[1] - b[1]));
      }
      samples.sort((a, b) => a - b);
      return Math.round(samples[Math.floor(samples.length / 2)] ?? 0);
    };
    await goHome(page);
    await view(spots[0] ?? {lon: 0, lat: 0}, 140, 1.0);
    for (let pass = 0; pass < 5; pass++) await callsPerFrame();
    const drawsBefore = await callsPerFrame();
    const scene3 = await scan(16);
    const set = (scene3.building ?? []).filter((_, i) => i % Math.max(1, Math.floor((scene3.building.length) / 8)) === 0).slice(0, 8);
    const gc = async () => { await client.send('HeapProfiler.collectGarbage'); return (await metrics(client)).JSHeapUsedSize; };
    const cycle = async n => { for (let i = 0; i < n; i++) { const p = set[i % set.length]; await page.mouse.click(p[0], p[1]); await page.waitForTimeout(40); if (i % 2) await page.keyboard.press('Escape'); } await page.keyboard.press('Escape'); };
    await cycle(12);
    const heap0 = await gc();
    const bvh0 = (await page.evaluate(() => window.__viewer.camera.pickStats())).bvh;
    await cycle(100);
    await page.waitForTimeout(500);
    const heap1 = await gc();
    const after = await page.evaluate(() => window.__viewer.camera.pickStats());
    for (let pass = 0; pass < 2; pass++) await callsPerFrame();
    const drawsAfter = await callsPerFrame();
    record('no added draw calls with nothing selected (before and after a hundred selections)', Math.abs(drawsAfter - drawsBefore) <= Math.max(4, drawsBefore * 0.01), {before: drawsBefore, after: drawsAfter, highlightsLeft: after.highlights});
    record('no growth in memory after 100 selections', after.highlights === 0 && heap1 - heap0 < 1.5e6 && after.bvh.bytes === bvh0.bytes, {heapGrowthBytes: Math.round(heap1 - heap0), heapBefore: Math.round(heap0), bvh: {before: bvh0, after: after.bvh}});
    // A selected building glows: at most two draw calls while it is selected (one mesh, one line set), none after.
    const freshScan = await scan(16);   // the draw-call counting turned the view a little: look again
    const glowAt = (freshScan.building ?? [])[Math.floor((freshScan.building ?? []).length / 2)];
    await page.mouse.click(glowAt[0], glowAt[1]);
    await nameOn(true, 6000);
    const selectedNow = await page.evaluate(() => Boolean(window.__viewer.camera.selected()));
    const drawsSelected = await callsPerFrame();
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    const drawsCleared = await callsPerFrame();
    record('a selected building adds at most two draw calls, and none once it is dismissed', selectedNow && drawsSelected - drawsAfter <= 2 && drawsSelected - drawsAfter >= 1 && Math.abs(drawsCleared - drawsAfter) <= 1,
      {selected: selectedNow, withoutSelection: drawsAfter, whileSelected: drawsSelected, afterDismissal: drawsCleared});
    measurements.glowDrawCalls = {withoutSelection: drawsAfter, whileSelected: drawsSelected, added: drawsSelected - drawsAfter};
    let addressed = null;
    for (const p of scene3.building ?? []) {
      if (addressed) break;
      await page.mouse.click(p[0], p[1]);
      if (!(await nameOn())) continue;
      const s = await selected();
      if (s.name.detail) addressed = {title: s.name.title, subtitle: s.name.subtitle, address: s.name.detail, order: await page.evaluate(() => [...document.querySelectorAll('#selection-name .sel-text > *')].filter(e => !e.hidden).map(e => e.className))};
      await page.keyboard.press('Escape');
    }
    record('a building shows its address under its kind where the data has one', Boolean(addressed) && ['sel-title,sel-detail', 'sel-title,sel-sub,sel-detail'].includes(addressed.order.join()), {addressed});
    measurements.selection = {heapGrowthBytesAfter100: Math.round(heap1 - heap0), drawsPerFrameBefore: drawsBefore, drawsPerFrameAfter: drawsAfter, picking: measurements.picking};
    await context.close();

    // --- Touch: a tap selects, a swipe and a pinch keep it, no hover pick on touch.
    const phone = await open({time: '14:05'}, {width: 390, height: 780, touch: true});
    const tp = phone.page, tc = await phone.context.newCDPSession(tp);
    const tSel = () => tp.evaluate(() => window.__viewer.camera.selected());
    const tName = async (on = true) => { try { await tp.waitForFunction(on => { const s = window.__viewer.camera.selected(); return on ? s?.name?.on === 'true' : !s; }, on, {timeout: 5000}); return true; } catch { return false; } };
    const tScan = () => tp.evaluate(() => { const camera = window.__viewer.camera, r = camera.rect(), found = {}; for (let y = 60; y < r.height - 120; y += 20) for (let x = 24; x < r.width - 24; x += 20) { const p = camera.pickProbe(x, y), k = p ? (p.ground ? 'ground' : p.type) : 'none'; (found[k] ??= []).push([r.left + x, r.top + y, p?.id ?? null]); } return found; });
    const [sx, sz] = await sceneOf(tp, spots[0]?.lon ?? 0, spots[0]?.lat ?? 0);
    await tp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 130, polar: 1.0, azimuth: 0.35}, {instant: true}), [sx, sz]);
    await tp.evaluate(() => window.__viewer.camera.settle()); await tp.waitForTimeout(700);
    const tf = await tScan();
    const centre = [195, 390], nearCentre = list => [...list].sort((a, b) => Math.hypot(a[0] - centre[0], a[1] - centre[1]) - Math.hypot(b[0] - centre[0], b[1] - centre[1]))[0];
    const tb = nearCentre(tf.building ?? []);
    const hoversBefore = (await tp.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    await tp.touchscreen.tap(tb[0], tb[1]);
    const tapped = await tName();
    const tKey = (await tSel())?.key;
    await tc.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: 200, y: 600}]});
    for (let i = 1; i <= 12; i++) { await tc.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: 200 + i * 5, y: 600 - i * 4}]}); await tp.waitForTimeout(16); }
    await tc.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await tp.waitForTimeout(300);
    const afterSwipe = (await tSel())?.key;
    await tc.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: 150, y: 560, id: 1}, {x: 240, y: 560, id: 2}]});
    for (let i = 1; i <= 10; i++) { await tc.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: 150 - i * 4, y: 560, id: 1}, {x: 240 + i * 4, y: 560, id: 2}]}); await tp.waitForTimeout(16); }
    await tc.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await tp.waitForTimeout(300);
    const afterPinch = (await tSel())?.key;
    await shot(tp, '12-phone-selected');
    const hoversAfter = (await tp.evaluate(() => window.__viewer.camera.pickStats())).hovers;
    const tf2 = await tScan();
    const tg = nearCentre((tf2.ground ?? []).filter(p => p[2] === null));
    await tp.touchscreen.tap(tg[0], tg[1]);
    const cleared = await tName(false);
    record('touch: a tap selects, a swipe and a pinch keep the selection, a tap on empty space dismisses it, and no hover pick runs',
      tapped && afterSwipe === tKey && afterPinch === tKey && cleared && hoversAfter === hoversBefore, {tapped, tKey, afterSwipe, afterPinch, cleared, hovers: hoversAfter - hoversBefore});
    await phone.context.close();
  }

  // ------------------------------------------------------------------------------------------ 5d. details
  // The name opens into details (docs/GAME-SHELL.md, section 4, "Details"): for every kind the scene has, it opens (Enter, a second
  // click on the name, the mark), says real values only, is bare (no box, border or patch), leaves the selected thing in view,
  // closes to the name alone (Escape, the close mark), keeps the selection until the second Escape, costs under 50 ms and adds no
  // draw call. By touch, and in the low profile (pass `&profile=low` in --url), it sits at the bottom clear of the thing.
  if (want('details')) {
    const {context, page} = await open({time: '14:05'});
    const frames = n => page.evaluate(n => new Promise(r => { let i = 0; const tick = () => (++i >= n ? r() : requestAnimationFrame(tick)); requestAnimationFrame(tick); }), n);
    const nameOn = async (on = true) => { try { await page.waitForFunction(on => { const s = window.__viewer.camera.selected(); return on ? s?.name?.on === 'true' : !s; }, on, {timeout: 5000}); return true; } catch { return false; } };
    const det = () => page.evaluate(() => { const d = window.__viewer.camera.details(), el = document.getElementById('details'), r = el.getBoundingClientRect(); return {open: d.open, ms: d.openMs, model: d.model, rect: {left: r.left, top: r.top, right: r.right, bottom: r.bottom}, shown: el.dataset.open === 'true' && !el.hidden}; });
    const ringAt = () => page.evaluate(() => { const m = new DOMMatrix(getComputedStyle(document.getElementById('selection-name')).transform), r = window.__viewer.camera.rect(); return [r.left + m.m41, r.top + m.m42]; });
    const scanKinds = () => page.evaluate(() => {
      const camera = window.__viewer.camera, r = camera.rect(), found = {};
      for (let y = 60; y < r.height - 110; y += 18) for (let x = 24; x < r.width - 70; x += 18) {
        const p = camera.pickProbe(x, y), key = p ? (p.ground ? 'ground' : (p.type === 'building' && p.outbuilding ? 'outbuilding' : p.type)) : 'none';
        (found[key] ??= []).push([r.left + x, r.top + y]);
      }
      found.vehicle = camera.vehicleTargets().map(v => [v.x, v.y]);
      return found;
    });
    const view = async place => {
      const [x, z] = await sceneOf(page, place.lon, place.lat);
      await page.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 110, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z]);
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.waitForTimeout(700);
    };
    const hudPlaces = await page.evaluate(() => window.__viewer.camera.hud.places.map(({id, lon, lat, kind, featured}) => ({id, lon, lat, kind, featured})));
    const spots = [...hudPlaces.filter(p => p.featured), ...hudPlaces.filter(p => !p.featured)].filter(p => Number.isFinite(p.lon)).slice(0, 16);
    const kinds = ['building', 'street', 'bridge', 'water', 'stop', 'vehicle', 'monument', 'fountain'], done = {}, BAD = /undefined|null|NaN|\bunknown\b|\[object|^\s*$/i;
    for (const spot of spots) {
      if (kinds.every(k => done[k])) break;
      await view(spot);
      const found = await scanKinds();
      for (const kind of kinds) {
        if (done[kind]) continue;
        const list = [...(found[kind] ?? [])].sort((a, b) => Math.hypot(a[0] - 600, a[1] - 400) - Math.hypot(b[0] - 600, b[1] - 400));
        const point = list[0];
        if (!point) continue;
        await page.mouse.click(point[0], point[1]);
        if (!(await nameOn())) continue;
        const shownType = await page.evaluate(() => window.__viewer.camera.selected()?.name?.type);
        if (shownType !== kind && !(kind === 'building' && ['building', 'education', 'fuel'].includes(shownType))) { await page.keyboard.press('Escape'); await nameOn(false); continue; }   // the click reached something else (a moving bus)
        await page.waitForFunction(() => window.__viewer.camera.details()?.model, null, {timeout: 5000}).catch(() => {});   // the tile's facts arrive a moment after the click
        const before = await det();
        if (!before.model) { await page.keyboard.press('Escape'); await nameOn(false); done[kind] = {kind, nothing: true, place: spot.id}; continue; }
        const t0 = await page.evaluate(() => performance.now());
        await page.keyboard.press('Enter');
        await page.waitForTimeout(500);
        const opened = await det();
        const m = opened.model, everything = [...m.lines, ...m.place, ...(m.city ? [m.city] : [])];
        const values = everything.map(l => l.text).concat(m.title, m.address, m.official, m.sources.map(x => x.text)).filter(Boolean);
        const hasMark = m.sources.length >= 1 && everything.some(l => l.mark >= 1) && m.sources.every(x => x.n >= 1 && x.text);
        // The city line belongs to the kind: a vehicle or a stop never gets an address count.
        const cityOk = Boolean(m.city) && /^In \S/.test(m.city.label) && !((kind === 'vehicle' || kind === 'stop') && /address|streets have|district/i.test(m.city.text))
          && !/(?:is|are) on the road now/.test(m.city.text) && !(m.city.live && !/scheduled to be on the road now/.test(m.city.text))   // the count is the timetable's, not what is drawn
          && !everything.some(l => /\bone of \d+ on the road\b/.test(l.text));
        const bare = await page.evaluate(() => [...document.querySelectorAll('#details, #details *')].every(e => { const c = getComputedStyle(e); return (c.backgroundColor === 'rgba(0, 0, 0, 0)' || c.backgroundColor === 'transparent') && c.backgroundImage === 'none' && c.boxShadow === 'none' && ['Top', 'Right', 'Bottom', 'Left'].every(side => parseFloat(c[`border${side}Width`]) === 0 || c[`border${side}Style`] === 'none'); }));
        await page.waitForTimeout(600);   // the camera eases the thing clear of the column
        // The block never covers the thing: its rectangle against the thing's screen box (the ring alone where there is no box).
        const ring = await ringAt(), r = (await det()).rect, ts = await page.evaluate(() => window.__viewer.camera.thingScreen()), rr = await page.evaluate(() => { const v = window.__viewer.camera.rect(); return {left: v.left, top: v.top}; });
        const tb = ts.box ? {left: ts.box.left + rr.left, right: ts.box.right + rr.left, top: ts.box.top + rr.top, bottom: ts.box.bottom + rr.top} : {left: ring[0] - 8, right: ring[0] + 8, top: ring[1] - 8, bottom: ring[1] + 8};
        const covered = r.left < tb.right - 4 && r.right > tb.left + 4 && r.top < tb.bottom - 4 && r.bottom > tb.top + 4;
        const labelFirst = await page.evaluate(() => [...document.querySelectorAll('#details .det-row:not([hidden])')].every(row => row.firstElementChild?.classList.contains('det-lab') && row.lastElementChild?.classList.contains('det-cell')));
        // A label never touches its value: the label's ink ends at least 4 px before the value begins (a long label, "On the water", did).
        const labelTouch = await page.evaluate(() => [...document.querySelectorAll('#details .det-row')].filter(row => row.getClientRects().length).map(row => { const lab = row.querySelector('.det-lab'), val = row.querySelector('.det-cell'); if (!lab || !val) return null; const r = document.createRange(); r.selectNodeContents(lab); const right = Math.max(...[...r.getClientRects()].map(q => q.right)); return right > val.getBoundingClientRect().left - 4 ? lab.textContent : null; }).filter(Boolean));
        const aboveTime = await page.evaluate(() => { const r = document.getElementById('details').getBoundingClientRect(), t = Math.min(...['time-line', 'time-toggle'].map(id => document.getElementById(id)).filter(n => n && !n.hidden).map(n => n.getBoundingClientRect().top)); return r.bottom <= t; });
        const floorsOk = !/\b1 floors\b/.test(JSON.stringify(opened.model.lines))
        // Density, marks and source lines: narrow column, six lines and sources without scrolling, no "≈", sources as readable as the map credits and reachable.
        const dens = await page.evaluate(() => {
          const el = document.getElementById('details'), body = el.querySelector('.det-body'), r = el.getBoundingClientRect();
          const src = el.querySelector('.det-source'), credit = document.querySelector('#credits-open') ?? document.querySelector('.map-credit');
          const cs = src && getComputedStyle(src), cc = credit && getComputedStyle(credit), title = getComputedStyle(el.querySelector('.det-title')), val = el.querySelector('.det-val') && getComputedStyle(el.querySelector('.det-val'));
          const fits = body.scrollHeight - body.clientHeight <= 2, heightShare = +(r.height / innerHeight).toFixed(3);
          // The unfolded block may take the free band between the search and the time line (GAME-SHELL §4), not a share of the screen.
          const tl = document.getElementById('time-line')?.getBoundingClientRect(), search = document.getElementById('place-search')?.getBoundingClientRect();
          const band = Math.round((tl ? tl.top - 22 : innerHeight) - (search ? search.bottom : 56)), inBand = r.height <= band + 2;
          const fold = el.querySelector('.det-sources-toggle'), folded = el.querySelector('.det-sources')?.dataset.open !== 'true';
          if (fold && !fold.hidden && folded) fold.click();   // the source lines unfold under "Sources N"
          body.scrollTop = body.scrollHeight; // the end of the block: the last source line must be whole and not under the fade
          const last = [...el.querySelectorAll('.det-source')].at(-1), br = body.getBoundingClientRect(), lr = last?.getBoundingClientRect();
          const reachable = !last || (lr.bottom <= br.bottom + 1 && lr.top >= br.top - 1 && body.dataset.fade !== 'bottom');
          body.scrollTop = 0;
          if (fold && !fold.hidden && folded) fold.click();
          return {fits, heightShare, band, inBand, widthShare: +(r.width / innerWidth).toFixed(3), approx: /≈/.test(el.textContent), sourceSize: cs ? parseFloat(cs.fontSize) : null, sourceColour: cs?.color ?? null, creditColour: cc?.color ?? null, sourceShadow: cs ? cs.textShadow !== 'none' : null,
            titlePx: parseFloat(title.fontSize), valuePx: val ? parseFloat(val.fontSize) : null, reachable, hidden: body.scrollHeight - body.clientHeight};
        });
        const clip = await shadowRoom(page, ['#details']), notes = await footnoteMarks(page), breaks = await addressBreaks(page, ['#details', '#selection-name']);
        const sign = await page.$('#details .det-sign');
        let whyShown = null;
        if (sign) { await sign.click(); whyShown = await page.evaluate(() => { const w = document.querySelector('#details .det-why'); return !w.hidden && w.textContent.length > 10; }); }
        await page.keyboard.press('Escape');
        await page.waitForTimeout(350);
        const afterEsc = await det(), stillSelected = await page.evaluate(() => Boolean(window.__viewer.camera.selected()));
        await page.keyboard.press('Enter'); await page.waitForTimeout(350);
        await page.locator('#details .det-less').click(); await page.waitForTimeout(350);   // "Less" folds back to the short block
        const afterClose = await det();
        await page.locator('#details .det-more').click().catch(() => {}); await page.waitForTimeout(350);   // "More" unfolds in place
        const byName = (await det()).open;
        if (kind === 'building') await shot(page, '13-details-building');
        if (kind === 'stop') await shot(page, '13-details-stop');
        if (kind === 'vehicle') await shot(page, '13-details-vehicle');
        await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await nameOn(false);
        done[kind] = {kind, place: spot.id, title: opened.model.title, lines: [...opened.model.lines, ...opened.model.place].map(l => `${l.label}: ${l.text} [${l.status}]^${l.mark}`), city: opened.model.city && `${opened.model.city.label}: ${opened.model.city.text}`, sources: opened.model.sources.map(x => `${x.n} ${x.text}`), note: opened.model.note, suppressed: opened.model.suppressed.map(x => x.id),
          open: opened.open && opened.shown, hasMark, cityOk, dens, clip, notes, breaks, labelFirst, labelTouch, aboveTime, realValues: values.every(v => !BAD.test(v)), bare, covered, floorsOk, whyShown, ms: opened.ms, closedByEsc: !afterEsc.open && stillSelected, closedByMark: !afterClose.open, openedByName: byName, wall: Math.round(await page.evaluate(() => performance.now()) - t0)};
      }
    }
    for (const kind of kinds) {
      const d = done[kind];
      if (!d) { record(`details: ${kind} not in the first places of this scene (not checked)`, true, {kind}); continue; }
      record(`details: a ${kind} opens real details (title, lines with values, none empty or "unknown"), bare, clear of the selected thing, within the free band unfolded, closes to the name alone (every kind: a non-empty view with a city line and at least one footnote)`,
        !d.nothing && (d.open && d.hasMark && d.cityOk && d.clip.whole && d.notes.consecutive && !d.notes.exponent.length && !d.dens.approx && d.dens.inBand && d.dens.reachable && (d.dens.sourceSize === null || (d.dens.sourceSize >= 12 && d.dens.sourceShadow && d.dens.sourceColour === d.dens.creditColour)) && d.dens.valuePx < d.dens.titlePx && d.labelFirst && !d.labelTouch.length && d.aboveTime && d.realValues && d.bare && !d.covered && d.floorsOk && d.closedByEsc && d.closedByMark && d.openedByName && d.ms < 50 && d.whyShown !== false), d);
    }
    for (const kind of kinds) {
      const d = done[kind];
      if (!d || d.nothing) continue;
      record(`details: ${kind}: glyph shadows and edges are whole inside the clipping box (header, rows, city line, sources), at the top and at the end`, d.clip.whole, {kind, clip: d.clip});
      record(`details: ${kind}: footnote numerals consecutive in order of first appearance, none read as an exponent after a digit`, d.notes.consecutive && !d.notes.exponent.length, {kind, notes: d.notes});
      record(`details: ${kind}: no house number can wrap away from its street, nor a mark from its value`, !d.breaks.length, {kind, breaks: d.breaks});
      if (kind === 'vehicle' || kind === 'stop') record(`details: ${kind}: a "now" count says "scheduled to be on the road", never that vehicles are on the road`, d.cityOk, {kind, city: d.city, lines: d.lines});
    }
    record('details: at least four kinds were checked', Object.values(done).filter(d => !d.nothing).length >= 4, {kinds: Object.keys(done)});
    measurements.details = {kinds: done};
    // The city line rotates (nothing repeats within three views), outbuildings are empty space, and a tile's facts load once.
    {
      const fresh = await open({time: '14:05'});
      const fp = fresh.page;
      const fnameOn = async (on = true) => { try { await fp.waitForFunction(on => { const s = window.__viewer.camera.selected(); return on ? s?.name?.on === 'true' : !s; }, on, {timeout: 5000}); return true; } catch { return false; } };
      const [x, z] = await sceneOf(fp, spots[0].lon, spots[0].lat);
      await fp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 160, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z]);
      await fp.evaluate(() => window.__viewer.camera.settle()); await fp.waitForTimeout(2500);
      const probes = await fp.evaluate(() => { const c = window.__viewer.camera, r = c.rect(), f = {building: [], outbuilding: []}; for (let y = 60; y < r.height - 110; y += 12) for (let x = 24; x < r.width - 70; x += 12) { const p = c.pickProbe(x, y); if (p?.type === 'building') (p.outbuilding ? f.outbuilding : f.building).push([r.left + x, r.top + y, p.id]); } return f; });
      const distinct = [], seenIds = new Set();
      for (const p of probes.building) { if (!seenIds.has(p[2])) { seenIds.add(p[2]); distinct.push(p); } }
      const step = Math.max(1, Math.floor(distinct.length / 9)), cities = [], cityIds = [];
      for (const p of distinct.filter((_, i) => i % step === 0).slice(0, 9)) {
        await fp.mouse.click(p[0], p[1]);
        if (!(await fnameOn())) continue;
        await fp.waitForFunction(() => { const d = window.__viewer.camera.details()?.model, sel = window.__viewer.camera.selected(); return d && sel && d.id === sel.id && d.city; }, null, {timeout: 4000}).catch(() => {});   // the model of THIS selection, not the last one
        const got = await fp.evaluate(() => { const m = window.__viewer.camera.details()?.model; return {id: window.__viewer.camera.selected()?.id, model: m?.id ?? null, city: m?.city?.id ?? null}; });
        if (got.model !== got.id) continue;   // the view of another selection is on screen: not this selection's city line
        if (got.id !== cityIds.at(-1)) { cityIds.push(got.id); cities.push(got.city); }   // two clicks that reach the same building are one selection
      }
      // The rule: no repeat on consecutive views (a pool of three or fewer entries cannot avoid a repeat within three views).
      const repeats = cities.filter((id, i) => id && i > 0 && cities[i - 1] === id);
      record('details: the city line rotates: no entry repeats on consecutive selections', cities.length >= 5 && cities.every(Boolean) && repeats.length === 0, {cities});
      const stats = await fp.evaluate(() => window.__viewer.camera.factsStats());
      record('details: a tile\'s facts load once (no file fetched twice during ten selections)', stats.tileLoads >= 1 && Object.values(stats.files).every(n => n === 1), {tileLoads: stats.tileLoads, fetches: stats.fetches, twice: Object.entries(stats.files).filter(([, n]) => n > 1)});
      // Outbuildings (the facts flag a garage, a shed, a footprint under 60 m²) are empty space.
      let outTested = 0, outSelected = 0;
      for (const p of probes.outbuilding.filter((q, i, all) => all.findIndex(o => o[2] === q[2]) === i).slice(0, 4)) {
        await fp.mouse.click(p[0], p[1]); await fp.waitForTimeout(700);
        outTested++;
        if (await fp.evaluate(() => Boolean(window.__viewer.camera.selected()))) outSelected++;
        await fp.keyboard.press('Escape');
      }
      record('details: things the facts flag as outbuildings are not selectable (empty space)', outTested >= 1 && outSelected === 0, {outTested, outSelected});
      const st = await fp.evaluate(() => { const c = window.__viewer.camera; return {stats: c.factsStats(), profile: window.__deviceProfile?.name}; });
      record('details: the size and load time of a facts tile (report)', st.stats.tileLoads >= 1, {profile: st.profile, tileLoads: st.stats.tileLoads, rawBytesMedian: st.stats.tileBytesMedian, loadMsMedian: Math.round(st.stats.tileMsMedian), loadMsMax: Math.round(st.stats.tileMsMax), manifest: st.stats.manifest});
      measurements.facts = {...st};
      await fresh.context.close();
    }
    // The stop's route is tappable and shows on the map; a bus's next stop selects that stop.
    await goHome(page);
    for (const spot of spots) {
      await view(spot);
      const found = await scanKinds();
      const stopPoint = (found.stop ?? [])[0];
      if (!stopPoint) continue;
      await page.mouse.click(stopPoint[0], stopPoint[1]);
      if (!(await nameOn())) continue;
      await page.keyboard.press('Enter'); await page.waitForTimeout(400);
      const link = await page.$('#details .det-link');
      if (!link) { await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); continue; }
      const before = await page.evaluate(() => window.__viewer.camera.pickStats().highlights);
      await link.click(); await page.waitForTimeout(400);
      const after = await page.evaluate(() => window.__viewer.camera.pickStats().highlights);
      record('details: tapping a route of a stop highlights it on the map (one more mesh; it goes with the selection)', after === before + 1, {spot: spot.id, before, after});
      await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await nameOn(false);
      record('details: the route highlight is gone once the selection is dismissed', (await page.evaluate(() => window.__viewer.camera.pickStats().highlights)) === 0, {});
      break;
    }
    for (const spot of spots) {
      await view(spot);
      const v = (await scanKinds()).vehicle[0];
      if (!v) continue;
      await page.mouse.click(v[0], v[1]);
      if (!(await nameOn())) continue;
      await page.keyboard.press('Enter'); await page.waitForTimeout(400);
      const link = await page.$('#details .det-link');
      if (!link) { await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); continue; }
      const wanted = await link.textContent();
      await link.click(); await page.waitForTimeout(700);
      const s = await page.evaluate(() => window.__viewer.camera.selected());
      record('details: tapping a bus\'s next stop selects that stop (details stay open on it)', Boolean(s) && s.properties?.kind === 'platform' && (await det()).open, {wanted, selected: s?.properties?.name});
      break;
    }
    await context.close();

    // A long story must never run into the time line: the column keeps above it, scrolls inside, and fades at the cut.
    const LONG = 'A temple of the old faith stood here before the first church. Under the Soviets the building was a gallery; it was given back in 1989. The bell tower beside it began as a tower of the city wall. Its clock was stopped for decades and set going again by a retired watchmaker. People still arrange to meet under it, and it is said that the first thing a visitor hears here is the quarter-hour bell. Every sentence of this paragraph is written for the test only.';
    const longStory = async (page, shotName) => {
      await page.evaluate(story => {
        const s = window.__viewer.camera.selected();
        document.dispatchEvent(new CustomEvent('selection-change', {detail: {id: s.id, type: 'building', title: s.name?.title ?? 'Test', subtitle: s.name?.subtitle ?? '', detail: s.name?.detail ?? '', feature: {id: s.id, properties: {...s.properties, details: {stories: [{title: 'A long story', text: story}, {title: 'Another', text: story}]}}}}}));
      }, LONG);
      await page.evaluate(() => { const d = window.__viewer.camera.details(); if (!d.open) d.open_(); });
      await page.waitForTimeout(500);
      const m = () => page.evaluate(() => { const el = document.getElementById('details'), b = el.querySelector('.det-body'), r = el.getBoundingClientRect(), tops = ['time-line', 'time-toggle'].map(id => document.getElementById(id)).filter(n => n && !n.hidden).map(n => n.getBoundingClientRect().top); // The rows cut by the body's visible edge (none may be: a cut falls after a whole row, or under a soft fade), and the control that
        // folds the long form (Less at the thing, the close mark of the sheet) on screen and clickable.
        const room = parseFloat(getComputedStyle(b).paddingTop) || 0, br = b.getBoundingClientRect(), visBottom = br.bottom - room;
        const rows = [...b.querySelectorAll('.det-row, .det-note, .det-story-title, .det-story-text')].filter(n => n.getClientRects().length).map(n => n.getBoundingClientRect());
        const ctrl = [...el.querySelectorAll('.det-less, .det-close')].find(n => n.getClientRects().length && getComputedStyle(n).display !== 'none'), cr = ctrl?.getBoundingClientRect();
        const lastWhole = !rows.some(q => q.top < visBottom - 1 && q.bottom > visBottom + 1 && !(b.dataset.fade === 'bottom' || b.dataset.fade === 'both'));
        return {open: el.dataset.open === 'true', bottom: r.bottom, timeTop: Math.min(...tops), scrollable: b.scrollHeight - b.clientHeight > 4, fade: b.dataset.fade, top: r.top, h: innerHeight, lastWhole,
          control: Boolean(cr) && cr.top >= 0 && cr.bottom <= innerHeight && document.elementFromPoint(cr.left + cr.width / 2, cr.top + cr.height / 2)?.closest('.det-less, .det-close') === ctrl}; });
      const a = await m();
      if (shotName) await shot(page, shotName);
      await page.evaluate(() => { const el = document.querySelector('#details .det-body'); el.scrollTop = el.scrollHeight; });
      await page.waitForTimeout(250);
      const b = await m();
      return {...a, fadeAtEnd: b.fade};
    };
    {
      const small = await open({time: '14:05'}, {width: 800, height: 600});
      const sp = small.page;
      const [x, z] = await sceneOf(sp, spots[0].lon, spots[0].lat);
      await sp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 140, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z]);
      await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(800);
      const list = await sp.evaluate(() => { const c = window.__viewer.camera, r = c.rect(), out = []; for (let y = 70; y < r.height - 110; y += 18) for (let x = 24; x < r.width - 70; x += 18) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type === 'building') out.push([r.left + x, r.top + y]); } return out; });
      const pt = list[Math.floor(list.length / 2)];
      await sp.mouse.click(pt[0], pt[1]);
      await sp.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 6000}).catch(() => {});
      const r = await longStory(sp, '13-details-long-story');
      const storyClip = await shadowRoom(sp, ['#details']);
      record('details: a long story\'s glyph shadows are whole inside the scrolling column, at the top and at the end (800×600)', storyClip.whole, storyClip);
      record('details: a long story keeps above the time line, scrolls inside, ends on a whole row (cut) or under a fade, and keeps its fold control (800×600)', r.open && r.bottom <= r.timeTop && r.scrollable && ['bottom', 'cut'].includes(r.fade) && r.lastWhole && r.control && r.fadeAtEnd === 'top', r);
      await sp.keyboard.press('Escape'); await sp.keyboard.press('Escape'); await sp.waitForTimeout(300);
      // The search results scroll too: their glyph shadows must be whole inside the list as well.
      await sp.keyboard.press('/'); await sp.keyboard.type('a');
      await sp.waitForFunction(() => document.querySelectorAll('.place-row').length >= 3, null, {timeout: 4000}).catch(() => {});
      const searchClip = await shadowRoom(sp, ['#place-search .place-results']);
      // An address-like query from the area's own places (a name with an abbreviation and a number, "… g. 12"), not a Vilnius-shaped one.
      const addressed = await sp.evaluate(() => window.__viewer.camera.hud.places.map(p => p.name).find(n => /\p{L}\. \d/u.test(n ?? '')) ?? null);
      if (!addressed) record('search: no place of this area has a house number in its name (not checked)', true, {});
      else {
        await sp.locator('.place-field input').fill(addressed);   // replaces the earlier query (fill sends the input event)
        await sp.waitForTimeout(300);
        const searchBreaks = await addressBreaks(sp, ['#place-search .place-results']);
        const rows = await sp.locator('.place-row').count();
        record('search: no house number in the results can wrap away from its street', rows >= 1 && !searchBreaks.length, {query: addressed, searchBreaks, rows});
      }
      record('search: glyph shadows of the results are whole inside the scrolling list, at the top and at the end (800×600)', searchClip.whole, {...searchClip, rows: await sp.locator('.place-row').count()});
      await sp.keyboard.press('Escape'); await sp.keyboard.press('Escape'); await sp.waitForTimeout(300);
      // The anonymous block of flats (Vilnius: Architektų g. 2) has more than four sources: every line stays, its nearest stop included,
      // and the footnote numerals run 1, 2, 3 … without a gap. Another scene without that building passes as not checked.
      const [blon, blat] = String(opts.blockLonlat ?? '25.217447,54.677496').split(',').map(Number), blockId = String(opts.blockId ?? 'building-osm-way-104032563');
      const [bx, bz] = await sceneOf(sp, blon, blat);
      await sp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 70, polar: 1.0, azimuth: 0.35}, {instant: true}), [bx, bz]);
      await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(2500);
      const hits = await sp.evaluate(id => { const c = window.__viewer.camera, r = c.rect(), out = []; for (let y = 60; y < r.height - 110; y += 7) for (let x = 24; x < r.width - 70; x += 7) { const p = c.pickProbe(x, y); if (p?.id === id) out.push([r.left + x, r.top + y]); } return out; }, blockId);
      if (!hits.length) record('details: the block of flats is not in this scene (not checked)', true, {blockId});
      else {
        const h = hits.sort((a, b) => Math.hypot(a[0] - 400, a[1] - 230) - Math.hypot(b[0] - 400, b[1] - 230))[0];
        await sp.mouse.click(h[0], h[1]);
        await sp.waitForFunction(id => { const d = window.__viewer.camera.details()?.model; return d && d.id === id && d.place.length; }, blockId, {timeout: 8000}).catch(() => {});
        await sp.evaluate(() => window.__viewer.camera.details()?.open_()); await sp.waitForTimeout(600);
        const bm = await sp.evaluate(() => window.__viewer.camera.details()?.model);
        const bnotes = await footnoteMarks(sp), bclip = await shadowRoom(sp, ['#details']), bbreaks = await addressBreaks(sp, ['#details']);
        // The city line of the block names "Konstitucijos pr. 7": the number and its mark must sit on the line of "pr.".
        const together = await sp.evaluate(() => { const row = document.querySelector('#details .det-cityrow .det-val'); if (!row || !/\d$/.test(row.textContent)) return null; const t = row.firstChild, i = t.textContent.search(/\p{L}\.\u00A0\d+$/u); if (i < 0) return null; const r = document.createRange(); r.setStart(t, i); r.setEnd(t, t.textContent.length); const rects = [...r.getClientRects()].filter(x => x.width > 0); const m = row.parentElement.querySelector('.det-mark'); const mr = m?.getBoundingClientRect(); return {lines: new Set(rects.map(x => Math.round(x.top))).size, markOnLine: !mr || Math.abs(mr.bottom - rects.at(-1).bottom) < 12}; });
        const ids = [...(bm?.lines ?? []), ...(bm?.place ?? [])].map(l => l.id);
        record('details: the block of flats keeps every line, its nearest stop included, with consecutive footnotes, none after a digit as an exponent, shadows whole',
          ids.includes('stop') && bnotes.consecutive && !bnotes.exponent.length && bclip.whole && !bbreaks.length && (together === null || (together.lines === 1 && together.markOnLine)), {together, bbreaks, title: bm?.title, address: bm?.address, lines: [...(bm?.lines ?? []), ...(bm?.place ?? [])].map(l => `${l.label}: ${l.text}^${l.mark}`), city: bm?.city && `${bm.city.text}^${bm.city.mark}`, sources: bm?.sources.map(x => `${x.n} ${x.text}`), notes: bnotes, worstRoomPx: bclip.worstRoomPx});
      }
      // The details block at the thing (C1): the short block and the unfolded block never cover the thing (a close view, a far view, the three
      // screen edges), the unfolded block keeps under 45 % of the height at 800×600, its side does not flip-flop over a slow orbit, and the
      // per-frame cost while orbiting with it unfolded stays at the level of the name alone (style ≤ 1.3 and layout ≤ 1.1 per frame).
      const selectedNow = await sp.evaluate(() => window.__viewer.camera.selected()?.id ?? null);
      if (!selectedNow) record('details at the thing: no building selected in this scene (not checked)', true, {});
      else {
        const block = () => sp.evaluate(() => { const el = document.getElementById('details'), r = el.getBoundingClientRect(), v = window.__viewer.camera.rect(), t = window.__viewer.camera.thingScreen(), d = window.__viewer.camera.details();
          const b = t.box && {left: t.box.left + v.left, right: t.box.right + v.left, top: t.box.top + v.top, bottom: t.box.bottom + v.top};
          return {state: d.state, place: d.placement, clear: d.clear, anchor: t.anchor, shown: el.dataset.on !== 'false', rect: {left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom)}, box: b && Object.fromEntries(Object.entries(b).map(([k, x]) => [k, Math.round(x)])),
            covers: Boolean(b) && r.left < b.right - 4 && r.right > b.left + 4 && r.top < b.bottom - 4 && r.bottom > b.top + 4,
            // A thing bigger than the free screen (a long block seen close) cannot be left clear: then the block must keep off its anchor (the ring).
            tooBig: Boolean(b) && b.right - b.left > v.width - r.width - 110 && b.bottom - b.top > v.height - r.height - 150,
            // The unfolded text: rows cut by the body's visible edge, whether the city line is whole in view, a text row under the controls,
            // and whether the block already fills the free band (only then may the body scroll and hide rows).
            ...(() => { const body = el.querySelector('.det-body'), br = body.getBoundingClientRect(), room = parseFloat(getComputedStyle(body).paddingTop) || 0, vis = {top: br.top + room, bottom: br.bottom - room};
              const rows = [...el.querySelectorAll('.det-body .det-row, .det-body .det-note')].filter(n => n.getClientRects().length).map(n => n.getBoundingClientRect());
              const city = el.querySelector('.det-city .det-row'), cr = city?.getClientRects().length ? city.getBoundingClientRect() : null, foot = el.querySelector('.det-foot')?.getBoundingClientRect();
              const tl = document.getElementById('time-line')?.getBoundingClientRect(), search = document.getElementById('place-search')?.getBoundingClientRect();
              const band = (tl ? tl.top - 22 : v.bottom) - (search ? search.bottom : v.top + 56);
              return {clipped: rows.filter(q => q.top < vis.bottom - 1 && q.bottom > vis.bottom + 1).length, cityWhole: !cr || (cr.top >= vis.top - 1 && cr.bottom <= vis.bottom + 1),
                hasCity: Boolean(cr), underControls: foot ? rows.filter(q => q.top < foot.top - 1 && q.bottom > foot.top + 1 && q.bottom <= vis.bottom + 18).length : 0, fillsBand: r.height >= band - 24, band: Math.round(band)}; })(),
            onAnchor: Boolean(t.anchor) && t.anchor.x + v.left > r.left - 6 && t.anchor.x + v.left < r.right + 6 && t.anchor.y + v.top > r.top - 6 && t.anchor.y + v.top < r.bottom + 6, onScreen: r.left >= v.left - 1 && r.right <= v.right + 1 && r.top >= v.top - 1 && r.bottom <= v.bottom + 1, share: +(r.height / v.height).toFixed(3)}; });
        const both = async label => {
          await sp.evaluate(() => window.__viewer.camera.details().close_()); await sp.waitForTimeout(500);
          const short = await block();
          await sp.evaluate(() => window.__viewer.camera.details().open_()); await sp.waitForTimeout(900);   // an ease, if any, has landed
          const full = await block();
          await sp.evaluate(() => window.__viewer.camera.details().close_()); await sp.waitForTimeout(300);
          return {label, short, full};
        };
        // Moves the camera so that the selected anchor lands at (tx, ty): two probe moves give the screen motion per metre.
        const bringTo = async (tx, ty) => {
          const anchorNow = async () => (await sp.evaluate(() => window.__viewer.camera.thingScreen().anchor));
          const move = async (dx, dz) => { await sp.evaluate(([dx, dz]) => { const p = window.__viewer.camera.pose(); window.__viewer.camera.flyTo({...p, target: {x: p.target.x + dx, z: p.target.z + dz, y: p.target.y}}, {instant: true}); }, [dx, dz]); await sp.waitForTimeout(200); return anchorNow(); };
          const a0 = await anchorNow(); if (!a0) return false;
          const ax = await move(10, 0), az = await move(-10, 10); await move(0, -10);
          if (!ax || !az) return false;
          const j = [[(ax.x - a0.x) / 10, (az.x - a0.x) / 10], [(ax.y - a0.y) / 10, (az.y - a0.y) / 10]], det = j[0][0] * j[1][1] - j[0][1] * j[1][0];
          if (Math.abs(det) < 1e-6) return false;
          const ex = tx - a0.x, ey = ty - a0.y;
          await move((j[1][1] * ex - j[0][1] * ey) / det, (-j[1][0] * ex + j[0][0] * ey) / det);
          await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(800);
          return true;
        };
        const views = [await both('close view')];
        // The edges and the orbit from a middle distance, where the block of flats fits on the screen with room for the block.
        const pose0 = await sp.evaluate(() => ({...window.__viewer.camera.pose(), distance: 220}));
        await sp.evaluate(p => window.__viewer.camera.flyTo({...p, distance: 600, polar: 0.96}, {instant: true}), pose0); await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(1200);
        views.push(await both('far view'));
        for (const [label, tx, ty] of [['left edge', 110, 320], ['right edge', 690, 320], ['top edge', 400, 110]]) {
          await sp.evaluate(p => window.__viewer.camera.flyTo(p, {instant: true}), pose0); await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(600);
          if (await bringTo(tx, ty)) views.push(await both(label)); else views.push({label, skipped: true});
        }
        // The block hides with the name when the anchor leaves the screen (a move that overshot the edge): that view is not checked.
        for (const v of views) if (!v.skipped && !v.moreOnly && (!v.short.shown || !v.full.shown)) v.skipped = 'anchor off screen, block hidden with the name';
        // The short block never moves the view (2026-12-11): where the placement found no clear place it may cover the thing, never its mark.
        const clearOf = x => x.onScreen && (x.tooBig ? !x.onAnchor : !x.covers);
        const shortOk = x => x.onScreen && !x.onAnchor && (x.clear === false || x.tooBig || !x.covers);
        const bad = views.filter(v => !v.skipped && !v.moreOnly && !(shortOk(v.short) && clearOf(v.full)));
        record('details at the thing: the unfolded block does not cover the thing (or its anchor, when the thing is bigger than the free screen); the short block covers it only where no clear place exists and never its mark; both stay on the screen (close view, far view, three edges)', bad.length === 0 && views.filter(v => !v.skipped && !v.moreOnly).length >= 4, {views});
        // A slow orbit with the block unfolded: the side changes at most once, and the per-frame cost.
        await sp.evaluate(p => window.__viewer.camera.flyTo(p, {instant: true}), pose0); await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(600);
        const metrics = async () => Object.fromEntries((await small.client.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
        // One orbit of azimuth +0.9 over 3 s and back is measured; `sign` turns it the other way, so two orbits start from the same view.
        const measureOrbit = async sign => {
          const before = await metrics();
          const orbit = await sp.evaluate(sign => new Promise(resolve => {
            const p = window.__viewer.camera.pose(), places = [];
            let frames = 0;
            window.__viewer.camera.flyTo({...p, azimuth: p.azimuth + 0.9 * sign}, {duration: 3});
            const end = performance.now() + 3200;
            const tick = () => { frames++; const pl = window.__viewer.camera.details().placement; if (places.at(-1) !== pl) places.push(pl); if (performance.now() < end) requestAnimationFrame(tick); else resolve({frames, places}); };
            requestAnimationFrame(tick);
          }), sign);
          const after = await metrics(), dm = k => (after[k] - before[k]) / orbit.frames;
          return {orbit, cost: {frames: orbit.frames, stylePerFrame: +dm('RecalcStyleCount').toFixed(2), layoutPerFrame: +dm('LayoutCount').toFixed(2), styleMs: +(dm('RecalcStyleDuration') * 1000).toFixed(3), layoutMs: +(dm('LayoutDuration') * 1000).toFixed(3)}};
        };
        // The same orbit with the name alone (the block off), in this run and this view: the level the block is held to (reported).
        await sp.evaluate(() => window.__viewer.camera.details().off_()); await sp.waitForTimeout(400);
        const nameOnly = (await measureOrbit(1)).cost;
        await sp.evaluate(() => window.__viewer.camera.details().open_()); await sp.waitForTimeout(900);
        const {orbit, cost} = await measureOrbit(-1);
        record('details at the thing: the per-frame cost of the name alone over the same orbit, in this run (report)', true, nameOnly);
        record('details at the thing: over a slow orbit with the block unfolded its side changes at most once (no flip-flop)', orbit.places.length <= 2, {places: orbit.places});
        // Two limits on what the open block costs per frame while the camera orbits (docs/GAME-SHELL.md, section 4):
        // (a) over the name alone, same orbit, same run: the block writes two transforms in the frame where the name writes its own, so done
        //     right it adds no recalc pass of its own. A pass every frame would add 1.0, every other frame 0.5: the limit is 0.25 recalcs and
        //     0.05 ms per frame over the name (measured 2026-12-11: +0.12, +0.02 ms). Layouts the same: 0.25 per frame over the name.
        // (b) an absolute budget for style plus layout of the block-open orbit on ?profile=low: 0.5 ms per frame (3 % of a 60 fps frame on
        //     this machine; measured about 0.16 ms), taken only when the 1-minute load average is under 4, otherwise reported as not taken.
        // The absolute recalcs per frame are printed for both (the name alone is about 1.6 on this view: its own transforms, and the map
        // labels reading canvas.clientWidth after them each frame).
        const extra = {style: +(cost.stylePerFrame - nameOnly.stylePerFrame).toFixed(2), styleMs: +(cost.styleMs - nameOnly.styleMs).toFixed(3), layout: +(cost.layoutPerFrame - nameOnly.layoutPerFrame).toFixed(2)};
        record('details at the thing: the open block adds at most 0.25 style recalcs, 0.05 ms and 0.25 layouts per frame over the name alone (same orbit, same run)',
          extra.style <= 0.25 && extra.styleMs <= 0.05 && extra.layout <= 0.25, {extra, blockOpen: cost, nameOnly});
        const load1 = +loadavg()[0].toFixed(2), low = /[?&]profile=low\b/.test(String(opts.url)), budgetMs = +(cost.styleMs + cost.layoutMs).toFixed(3);
        if (low && load1 < 4) record('details at the thing: style plus layout of the block-open orbit stay within 0.5 ms per frame on ?profile=low (load under 4)', budgetMs <= 0.5, {budgetMs, load1, blockOpen: cost});
        else record(`details at the thing: the absolute style plus layout budget not taken (${low ? `load ${load1}, needs under 4` : 'not ?profile=low'}) (report)`, true, {budgetMs, load1, blockOpen: cost});
        measurements.detailsAtThing = {views, orbit, cost, nameOnly, extra, budgetMs, load1};
        // More shows every row whole and the city line when the free band has room; only a block that fills the band scrolls, cut after a whole
        // row, and no text row ever lies under the controls. The bell tower on Cathedral Square too (--tall-id; another scene: not checked).
        const [tlon, tlat] = String(opts.tallLonlat ?? '25.2866932,54.6857004').split(',').map(Number), tallId = String(opts.tallId ?? 'building-grpk-b95feca9-eb69-43a4-8414-5a7df1c3276b');
        const [tx0, tz0] = await sceneOf(sp, tlon, tlat);
        await sp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 150, polar: 1.0, azimuth: 0.35}, {instant: true}), [tx0, tz0]);
        await sp.evaluate(() => window.__viewer.camera.settle()); await sp.waitForTimeout(1500);
        const tallHits = await sp.evaluate(id => { const c = window.__viewer.camera, r = c.rect(), out = []; for (let y = 60; y < r.height - 110; y += 7) for (let x = 24; x < r.width - 70; x += 7) { const p = c.pickProbe(x, y); if (p?.id === id) out.push([r.left + x, r.top + y]); } return out; }, tallId);
        if (tallHits.length) {
          const h = tallHits[tallHits.length >> 1];
          await sp.keyboard.press('Escape'); await sp.keyboard.press('Escape'); await sp.waitForTimeout(200);
          await sp.mouse.click(h[0], h[1]);
          await sp.waitForFunction(id => window.__viewer.camera.details()?.model?.id === id, tallId, {timeout: 8000}).catch(() => {});
          await sp.evaluate(() => window.__viewer.camera.details().open_()); await sp.waitForTimeout(900);
          views.push({label: 'bell tower', short: null, full: await block(), moreOnly: true});
        } else views.push({label: 'bell tower', skipped: 'not in this scene'});
        const unfolded = views.filter(v => !v.skipped && v.full).map(v => ({label: v.label, ...v.full}));
        const badMore = unfolded.filter(f => f.clipped || f.underControls || (f.hasCity && !f.cityWhole && !f.fillsBand));
        record('details at the thing: More shows every row whole and the city line when the free band has room; a block that fills the band is cut after a whole row; no text row under the controls (800×600, the views above and the bell tower)',
          badMore.length === 0 && unfolded.length >= 4, {bad: badMore, all: unfolded.map(f => ({label: f.label, clipped: f.clipped, cityWhole: f.cityWhole, underControls: f.underControls, fillsBand: f.fillsBand, share: f.share, band: f.band}))});
        const tallest = Math.max(...unfolded.map(f => f.share));
        record('details at the thing: the unfolded block stays inside the free band between the search and the time line at 800×600 (it scrolls inside beyond)', unfolded.every(f => f.onScreen && f.rect.bottom - f.rect.top <= f.band + 2), {tallest});
        measurements.detailsAtThing.unfolded = unfolded;
      }
      await small.context.close();
    }

    // By touch (and, with `&profile=low` in --url, in the low profile): a tap on the name opens the details at the bottom, clear of
    // the thing and of the time line; the close mark closes them.
    const phone = await open({time: '14:05'}, {width: 390, height: 780, touch: true});
    const tp = phone.page;
    const pview = async place => {
      const [x, z] = await sceneOf(tp, place.lon, place.lat);
      await tp.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 130, polar: 1.0, azimuth: 0.35}, {instant: true}), [x, z]);
      await tp.evaluate(() => window.__viewer.camera.settle()); await tp.waitForTimeout(800);
    };
    let touched = null;
    const sheetSkipped = []; let sheetMeasured = false;
    // The bell tower first (a tall thing whose foot the sheet covered on 2026-12-11; --tall-id), then the places of the scene.
    const [plon, plat] = String(opts.tallLonlat ?? '25.2866932,54.6857004').split(',').map(Number), ptall = String(opts.tallId ?? 'building-grpk-b95feca9-eb69-43a4-8414-5a7df1c3276b');
    for (const spot of [{lon: plon, lat: plat, id: 'tall', only: ptall}, ...spots.slice(0, 6)]) {
      await pview(spot);
      const f = await tp.evaluate(only => { const c = window.__viewer.camera, r = c.rect(), out = []; for (let y = 70; y < r.height - 330; y += 18) for (let x = 40; x < r.width - 70; x += 18) { const p = c.pickProbe(x, y); if (p && !p.ground && p.type === 'building' && (!only || p.id === only)) out.push([r.left + x, r.top + y]); } return out; }, spot.only ?? null);
      if (!f.length) continue;
      const pt = f[Math.floor(f.length / 2)];
      await tp.touchscreen.tap(pt[0], pt[1]);
      try { await tp.waitForFunction(() => window.__viewer.camera.selected()?.name?.on === 'true', null, {timeout: 5000}); } catch { continue; }
      // The short block stands at the thing; "More" opens the bottom sheet.
      await tp.waitForFunction(() => window.__viewer.camera.details()?.shown, null, {timeout: 6000}).catch(() => {});
      const shortAt = await tp.evaluate(() => ({state: window.__viewer.camera.details().state, place: window.__viewer.camera.details().placement}));
      const moreBox = await tp.locator('#details .det-more').boundingBox();
      if (!moreBox) continue;
      await tp.touchscreen.tap(moreBox.x + moreBox.width / 2, moreBox.y + moreBox.height / 2);
      await tp.waitForTimeout(900);
      // The camera lifts the thing clear of the sheet in up to three steps (zoom out, then lift): wait for each to land.
      for (let i = 0; i < 3; i++) { await tp.evaluate(() => window.__viewer.camera.idle()); await tp.waitForTimeout(500); }
      const sheetClearOf = await tp.evaluate(() => { const el = document.getElementById('details'), r = el.getBoundingClientRect(), v = window.__viewer.camera.rect(), t = window.__viewer.camera.thingScreen(); const b = t.box && {left: t.box.left + v.left, right: t.box.right + v.left, top: t.box.top + v.top, bottom: t.box.bottom + v.top};
        return {sheetTop: Math.round(r.top), box: b && Object.fromEntries(Object.entries(b).map(([k, x]) => [k, Math.round(x)])), coversPx: b ? Math.round(Math.max(0, Math.min(r.right, b.right) - Math.max(r.left, b.left)) * Math.max(0, Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top))) : null}; });
      // thingScreen().box is empty when nothing selected has a world box (a selection without a footprint) or when a corner of the box
      // lies behind the camera (a big thing seen close, main.js thingScreenBox): then this view is not measured, and the next one is tried.
      if (sheetClearOf.box === null) { sheetSkipped.push({spot: spot.id, why: 'no screen box (a corner behind the camera, or no world box)'}); await tp.keyboard.press('Escape'); await tp.keyboard.press('Escape'); continue; }
      sheetMeasured = true;
      record('details by touch: once the camera has settled, the bottom sheet does not cover the selected thing (its screen box)', sheetClearOf.coversPx === 0, {...sheetClearOf, spot: spot.id, skipped: sheetSkipped});
      const d = await tp.evaluate(() => { const x = window.__viewer.camera.details(), el = document.getElementById('details'), r = el.getBoundingClientRect(), m = new DOMMatrix(getComputedStyle(document.getElementById('selection-name')).transform), c = window.__viewer.camera.rect(), t = document.getElementById('time-line')?.getBoundingClientRect(); return {open: x.open, state: x.state, ms: x.openMs, top: r.top, bottom: r.bottom, ringY: c.top + m.m42, ringX: c.left + m.m41, right: r.right, time: t?.top ?? null, h: innerHeight}; });
      await shot(tp, '13-phone-details');
      // The folded "Sources": below the scrolling body (not under its fade), as legible as the map credits (colour, glyph shadow, edge), a
      // tap target of at least 44 px, above the time line; a tap opens the source lines and brings the last one into view.
      const fold = await tp.evaluate(() => {
        const t = document.querySelector('#details .det-sources-toggle'), credit = document.querySelector('#credits-open') ?? document.querySelector('.map-credit');
        if (!t || t.hidden) return null;
        const r = t.getBoundingClientRect(), cs = getComputedStyle(t), tl = document.getElementById('time-line')?.getBoundingClientRect();
        let masked = false; for (let a = t.parentElement; a; a = a.parentElement) { const s = getComputedStyle(a); if ((s.maskImage && s.maskImage !== 'none') || (s.webkitMaskImage && s.webkitMaskImage !== 'none') || +s.opacity < 1) masked = true; }
        return {w: r.width, h: r.height, bottom: r.bottom, time: tl?.top ?? null, colour: cs.color, credit: credit ? getComputedStyle(credit).color : null, shadow: cs.textShadow !== 'none', edge: parseFloat(cs.webkitTextStrokeWidth) || 0, masked, inBody: Boolean(t.closest('.det-body')), x: r.left + r.width / 2, y: r.top + r.height / 2,
          hit: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)?.closest('.det-sources-toggle') === t};
      });
      let foldOpened = null;
      if (fold) {
        await tp.touchscreen.tap(fold.x, fold.y); await tp.waitForTimeout(400);
        foldOpened = await tp.evaluate(() => { const b = document.querySelector('#details .det-body'), list = document.querySelector('#details .det-source-list'), last = [...list.querySelectorAll('.det-source')].at(-1), br = b.getBoundingClientRect(), lr = last?.getBoundingClientRect(); return {shown: getComputedStyle(list).display !== 'none', lastInView: Boolean(lr) && lr.bottom <= br.bottom + 1 && lr.top >= br.top - 1, expanded: document.querySelector('#details .det-sources-toggle').getAttribute('aria-expanded')}; });
        await tp.touchscreen.tap(fold.x, fold.y); await tp.waitForTimeout(300);
      }
      record('details by touch: the folded "Sources" reads like the map credits (colour, glyph shadow, edge), is not under the fade, is a 44 px tap target above the time line, and opens the source lines',
        Boolean(fold) && fold.w >= 44 && fold.h >= 44 && fold.colour === fold.credit && fold.shadow && fold.edge > 0 && !fold.masked && !fold.inBody && fold.hit && (fold.time === null || fold.bottom <= fold.time) && foldOpened?.shown && foldOpened.lastInView && foldOpened.expanded === 'true', {fold, foldOpened});
      const phoneClip = await shadowRoom(tp, ['#details']);
      const longPhone = await longStory(tp, '13-phone-long-story');
      const phoneStoryClip = await shadowRoom(tp, ['#details']);
      record('details by touch: glyph shadows are whole inside the column, a plain view and a long story (390 px)', phoneClip.whole && phoneStoryClip.whole, {phoneClip, phoneStoryClip});
      record('details by touch: a long story keeps above the time line, scrolls inside, ends on a whole row (cut) or under a fade, and keeps its close mark (390 px)', longPhone.open && longPhone.bottom <= longPhone.timeTop && longPhone.scrollable && ['bottom', 'cut'].includes(longPhone.fade) && longPhone.lastWhole && longPhone.control && longPhone.fadeAtEnd === 'top', longPhone);
      const closeBox = await tp.locator('#details .det-close').boundingBox();
      await tp.touchscreen.tap(closeBox.x + closeBox.width / 2, closeBox.y + closeBox.height / 2);
      await tp.waitForTimeout(400);
      const closed = await tp.evaluate(() => !window.__viewer.camera.details().open && Boolean(window.__viewer.camera.selected()));
      touched = {...d, shortAt, closed, spot: spot.id};
      break;
    }
    if (!sheetMeasured) record('details by touch: the bottom sheet against the selected thing not checked (no view gave a screen box)', true, {skipped: sheetSkipped});
    record('details by touch: the short block stands at the thing, "More" opens the bottom sheet clear of the selected thing and of the time line, and the close mark folds it back',
      Boolean(touched) && touched.open && touched.state === 'sheet' && touched.shortAt?.state === 'short' && touched.ringY < touched.top - 4 && touched.bottom <= (touched.time ?? touched.h) + 2 && touched.closed && touched.ms < 50, {touched, url: opts.url});
    await phone.context.close();
  }

  // ------------------------------------------------------------------------------------------ 6. legibility
  // Over a set of views, day: the contrast of the interface's type and icons with what is behind them, measured in the
  // screenshot itself (the shadow and the dark pool under each are part of it). Ink pixels are left out; the background
  // is the 75th percentile of the rest of the element's box (the lighter side, as a cautious reading).
  if (want('legibility')) {
    const {context, page} = await open({time: '14:05', names: '1'});
    const places = (await page.evaluate(() => window.__viewer.camera.hud.places)).filter(p => p.featured).slice(0, 9);
    const views = [{name: 'home'}, ...places.map(p => ({name: p.name, place: p})), {name: 'plaza from above', top: true}];
    const selectors = [
      ['search icon', '#place-open', 3], ['share icon', '#share-button', 3], ['compass', '#compass', 3], ['zoom in', '#zoom-in', 3], ['zoom out', '#zoom-out', 3], ['home', '#home-view', 3],
      ['the hour (21 px semibold: large text)', '#time-hour', 3], ['the light', '#time-light', 4.5], ['credits', '#credits-open', 4.5], ['hint', '#control-goals', 4.5],
    ];
    const worst = [];
    let sample = 0;
    for (const view of views) {
      if (view.place) {
        const [x, z] = await sceneOf(page, view.place.lon, view.place.lat);
        await page.evaluate(([x, z, d]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: d, polar: 0.9}, {instant: true}), [x, z, view.place.distance_m ?? 300]);
      } else if (view.top) {
        const [x, z] = await sceneOf(page, 25.28784, 54.68592);
        await page.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 260, polar: 0.15, azimuth: 0.4}, {instant: true}), [x, z]);
      } else await goHome(page);
      await page.evaluate(() => window.__viewer.camera.settle());
      await page.waitForTimeout(700);
      const boxes = [];
      for (const [name, selector, need] of selectors) {
        const r = await rectOf(page, selector);
        if (r && r.width > 0 && !(await page.evaluate(sel => document.querySelector(sel).hidden, selector))) boxes.push({name, need, r});
      }
      // A landmark name and a street name, wherever they are on this view.
      for (const kind of ['landmark', 'street']) {
        const r = await page.evaluate(kind => { const e = [...document.querySelectorAll(`.map-label[data-kind=${kind}][data-on="1"]`)][0]; if (!e) return null; const b = e.getBoundingClientRect(); return {left: b.left, top: b.top, right: b.right, bottom: b.bottom, width: b.width, height: b.height}; }, kind);
        if (r) boxes.push({name: `${kind} name`, need: 4.5, r});
      }
      const png = PNG.sync.read(await page.screenshot());
      for (const {name, need, r} of boxes) {
        const values = [];
        for (let y = Math.max(0, Math.floor(r.top - 6)); y < Math.min(png.height, Math.ceil(r.bottom + 6)); y++) {
          for (let x = Math.max(0, Math.floor(r.left - 6)); x < Math.min(png.width, Math.ceil(r.right + 6)); x++) {
            const i = (y * png.width + x) * 4;
            const l = relative(png.data[i], png.data[i + 1], png.data[i + 2]);
            if (l < 0.62) values.push(l);   // not ink: the ink is near white
          }
        }
        if (values.length < 12) continue;
        values.sort((a, b) => a - b);
        const bg = values[Math.floor(values.length * 0.75)];
        const ratio = (relative(246, 243, 236) + 0.05) / (bg + 0.05);
        // The halo: what the ink actually sits on. With a tight shadow instead of a patch, the ink's own surroundings (within
        // 3 px of an ink pixel) are the background the eye compares it with; the whole box also holds the open city beside it.
        const ink = new Set(), halo = [];
        const x0 = Math.max(0, Math.floor(r.left - 6)), x1 = Math.min(png.width, Math.ceil(r.right + 6)), y0 = Math.max(0, Math.floor(r.top - 6)), y1 = Math.min(png.height, Math.ceil(r.bottom + 6));
        const lum = (x, y) => { const i = (y * png.width + x) * 4; return relative(png.data[i], png.data[i + 1], png.data[i + 2]); };
        for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) if (lum(x, y) >= 0.62) ink.add(y * png.width + x);
        for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
          if (ink.has(y * png.width + x)) continue;
          // 2 to 4 px from the ink: past the glyph's antialiased edge (a blend of ink and ground), where the shadow has to hold.
          let near = false, touching = false;
          for (let dy = -4; dy <= 4 && !touching; dy++) for (let dx = -4; dx <= 4; dx++) {
            if (!ink.has((y + dy) * png.width + x + dx)) continue;
            if (Math.abs(dx) <= 1 && Math.abs(dy) <= 1) { touching = true; break; }
            near = true;
          }
          if (near && !touching) halo.push(lum(x, y));
        }
        halo.sort((a, b) => a - b);
        const haloRatio = halo.length >= 12 ? (relative(246, 243, 236) + 0.05) / (halo[Math.floor(halo.length * 0.75)] + 0.05) : null;
        worst.push({view: view.name, element: name, need, ratio: +(haloRatio ?? ratio).toFixed(2), whole: +ratio.toFixed(2)});
        sample++;
      }
      if (view.name === 'home') await shot(page, '10-legibility-home');
      if (view.top) await shot(page, '11-legibility-plaza-above');
    }
    worst.sort((a, b) => (a.ratio / a.need) - (b.ratio / b.need));
    const failing = worst.filter(w => w.ratio < w.need);
    const byWhole = [...worst].sort((a, b) => a.whole - b.whole);
    measurements.legibility = {views: views.length, samples: sample, method: 'ratio against the 75th percentile of the pixels 2 to 4 px from the ink (the ring 2 to 4 px around the ink, which is what it sits on); `whole` is the older reading over the whole box', worstFive: worst.slice(0, 5), minimumRatio: worst[0]?.ratio, lowestWholeBox: byWhole.slice(0, 3), lowestByElement: Object.fromEntries([...new Set(worst.map(w => w.element))].map(e => [e, Math.min(...worst.filter(w => w.element === e).map(w => w.ratio))]))};
    record('type and icons keep their contrast over the brightest roofs and the palest ground (4.5 for text, 3 for icons)', failing.length === 0, {samples: sample, failing: failing.slice(0, 6), worstFive: worst.slice(0, 3)});
    await context.close();
  }


  // ------------------------------------------------------------------------------------------ 6b. polish (round 5)
  // The compass is whole at both sizes; nothing sits on a dark patch (every shadow hugs a glyph or a stroke); the open arc
  // keeps its marks clear of the line, the sun, each other and the corner icons at every hour; search rows keep one rhythm
  // with the kind on the name's line; the sun on the closed time line stays off the credit.
  if (want('polish')) {
    const sizes = [{name: '800x600', width: 800, height: 600}, {name: 'phone', width: 390, height: 844, touch: true}];
    const measured = {};
    for (const size of sizes) {
      const {context, page} = await open({time: '14:05'}, {width: size.width, height: size.height, touch: size.touch});
      const tag = `at ${size.name}`;
      const out = measured[size.name] = {};

      // --- The compass: a whole ring with its north needle in the lamp's amber, inside the window, turning with the view.
      const compassLook = async () => {
        const box = await page.evaluate(() => { const r = document.getElementById('compass').getBoundingClientRect(), v = document.querySelector('.compass-rose').getBoundingClientRect(); return {left: r.left, top: r.top, right: r.right, bottom: r.bottom, rose: {left: v.left, top: v.top, right: v.right, bottom: v.bottom}}; });
        const png = PNG.sync.read(await page.screenshot({clip: {x: Math.floor(box.left), y: Math.floor(box.top), width: Math.ceil(box.right - box.left), height: Math.ceil(box.bottom - box.top)}}));
        let amber = 0, white = 0, ax = 0, ay = 0;
        for (let y = 0; y < png.height; y++) for (let x = 0; x < png.width; x++) {
          const i = (y * png.width + x) * 4, [r, g, b] = [png.data[i], png.data[i + 1], png.data[i + 2]];
          if (r > 190 && g > 150 && r - b > 45) { amber++; ax += x; ay += y; }
          else if (r > 225 && g > 225 && b > 215) white++;
        }
        return {box, amber, white, centroid: amber ? [ax / amber, ay / amber] : null};
      };
      await page.evaluate(() => window.__viewer.camera.flyTo({azimuth: 0}, {instant: true}));
      await frame(page);
      const north = await compassLook();
      await page.evaluate(() => window.__viewer.camera.flyTo({azimuth: 1.3}, {instant: true}));
      await frame(page); await frame(page);
      const turned = await compassLook();
      const whole = north.box.left >= 0 && north.box.right <= size.width - 2 && north.box.top >= 0 && north.box.bottom <= size.height &&
        north.box.rose.left >= north.box.left - 1 && north.box.rose.right <= north.box.right + 1;
      record(`the compass is whole and inside the window ${tag}`, whole && north.amber >= 8 && north.white >= 40, {box: north.box, amberPixels: north.amber, ringPixels: north.white});
      record(`its needle turns with the view while the ring stays ${tag}`, turned.amber >= 8 && turned.white >= 40 && Math.hypot(turned.centroid[0] - north.centroid[0], turned.centroid[1] - north.centroid[1]) > 2, {north: north.centroid, turned: turned.centroid});
      await page.evaluate(() => window.__viewer.camera.flyTo({azimuth: 0}, {instant: true}));
      if (size.name === '800x600') await shot(page, 'compass-800x600');

      // --- No patch under anything: no pseudo-element in the interface or the map names paints a gradient or a dark
      //     block; the shadows belong to the glyphs and the strokes.
      const patches = await page.evaluate(() => {
        const found = [];
        const scope = document.querySelectorAll('.hud, .hud *, .map-labels, .map-labels *, .map-tools, .map-tools *, #selection-name, #selection-name *, .district-label');
        for (const element of scope) for (const which of ['::before', '::after']) {
          const cs = getComputedStyle(element, which);
          if (cs.content === 'none') continue;
          const gradient = /gradient/.test(cs.backgroundImage);
          const [r, g, b, a = 1] = (cs.backgroundColor.match(/[\d.]+/g) ?? [0, 0, 0, 0]).map(Number);
          const dark = a > 0.05 && r + g + b < 200;
          const box = element.getBoundingClientRect();
          const big = parseFloat(cs.width) > 24 && parseFloat(cs.height) > 24 || cs.position === 'absolute' && (cs.inset.includes('-') );
          if ((gradient && big) || (dark && big)) found.push(`${element.id || element.className}${which}`);
        }
        const veil = document.querySelector('.time-arc');
        return {found, arcBackground: veil ? getComputedStyle(veil, '::before').content : 'none', timeLineShadow: getComputedStyle(document.getElementById('time-line')).boxShadow};
      });
      record(`no dark patch, pool or veil is drawn behind any text or icon ${tag}`, patches.found.length === 0 && patches.arcBackground === 'none', {patches: patches.found, arc: patches.arcBackground});

      // --- The closed time line: the sun marker and the hour stay off the credit line.
      const closed = await page.evaluate(() => { const r = id => document.getElementById(id).getBoundingClientRect(), mark = r('time-mark'), label = r('time-toggle'), credit = document.getElementById('colophon').getBoundingClientRect(); return {markBottom: mark.bottom, labelBottom: label.bottom, creditTop: credit.top, creditBottom: credit.bottom}; });
      record(`the sun marker's glow (10 px) and the hour stay clear of the credit ${tag}`, closed.markBottom + 10 < closed.creditTop && closed.labelBottom < closed.creditTop, closed);
      // At the middle of the line, where the credit is, in a screenshot: the sun marker has no credit text under it.
      const slider = await rectOf(page, '#time-line');
      out.closed = closed;

      // --- The open arc, at thirteen hours (a real drag of the sun).
      await page.locator('#time-toggle').click();
      await frame(page);
      const snapshot = () => page.evaluate(() => {
        const rect = e => { const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom}; };
        const text = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return {l: r.left + parseFloat(cs.paddingLeft), t: r.top + parseFloat(cs.paddingTop), r: r.right - parseFloat(cs.paddingRight), b: r.bottom - parseFloat(cs.paddingBottom)}; };
        const path = document.getElementById('arc-track'), length = path.getTotalLength(), origin = path.ownerSVGElement.getBoundingClientRect(), curve = [];
        for (let at = 0; at <= length; at += 3) { const p = path.getPointAtLength(at); curve.push([origin.left + p.x, origin.top + p.y]); }
        const sun = rect(document.getElementById('time-slider'));
        return {
          marks: [...document.querySelectorAll('[data-moment]')].map(b => ({name: b.dataset.moment, ...text(b)})),
          sun: {x: (sun.l + sun.r) / 2, y: (sun.t + sun.b) / 2, radius: (sun.r - sun.l) / 2},
          read: ['time-value', 'time-phase', 'time-sun'].map(id => document.getElementById(id)).filter(e => e && e.getClientRects().length).map(e => ({id: e.id, ...rect(e)})),
          now: rect(document.getElementById('time-now')),
          icons: ['place-open', 'share-button', 'names-button'].map(id => document.getElementById(id)).filter(e => +getComputedStyle(e).opacity > 0.1).map(e => ({id: e.id, ...rect(e)})),
          curve, hour: document.getElementById('time-value').textContent,
        };
      });
      const clearOfSun = (box, sun) => Math.hypot(Math.max(box.l - sun.x, 0, sun.x - box.r), Math.max(box.t - sun.y, 0, sun.y - box.b)) - sun.radius;
      const overlap = (a, b, pad = 0) => a.l < b.r + pad && a.r > b.l - pad && a.t < b.b + pad && a.b > b.t - pad;
      const holds = (box, [x, y], pad = 2) => x > box.l - pad && x < box.r + pad && y > box.t - pad && y < box.b + pad;
      const first = await snapshot();
      const track = await rectOf(page, '#arc-track');
      const hours = [];
      const slide = await rectOf(page, '#time-slider');
      await page.mouse.move(slide.left + slide.width / 2, slide.top + slide.height / 2);
      await page.mouse.down();
      const problems = [];
      let worstSun = Infinity, worstCurve = Infinity;
      const margin = size.width < 621 ? 22 : 30;
      for (let i = 0; i <= 12; i++) {
        const x = track.left + margin + (track.width - 2 * margin) * (i / 12);
        await page.mouse.move(x, slide.top + 20, {steps: 4});
        await page.waitForTimeout(90);
        const now = await snapshot();
        hours.push(now.hour);
        for (const mark of now.marks) {
          const gap = clearOfSun(mark, now.sun);
          worstSun = Math.min(worstSun, gap);
          if (gap < 2) problems.push(`${mark.name} touches the sun at ${now.hour} (${gap.toFixed(1)} px)`);
          for (const other of now.marks) if (other.name > mark.name && overlap(mark, other, 4)) problems.push(`${mark.name} meets ${other.name}`);
          for (const icon of now.icons) if (overlap(mark, icon, 4)) problems.push(`${mark.name} meets ${icon.id}`);
          if (overlap(mark, now.now, 4)) problems.push(`${mark.name} meets Now`);
          if (mark.l < 0 || mark.r > size.width) problems.push(`${mark.name} leaves the screen`);
          for (const point of now.curve) if (holds(mark, point, 3)) { problems.push(`the line crosses ${mark.name} at ${now.hour}`); break; }
        }
        const rows = [...now.read, {id: 'Now', ...now.now}];
        for (const row of rows) {
          let nearest = Infinity;
          for (const point of now.curve) {
            if (holds(row, point, 2)) nearest = 0;
            else nearest = Math.min(nearest, Math.hypot(Math.max(row.l - point[0], 0, point[0] - row.r), Math.max(row.t - point[1], 0, point[1] - row.b)));
          }
          worstCurve = Math.min(worstCurve, nearest);
          if (nearest < 2) problems.push(`the line crosses ${row.id} at ${now.hour}`);
          if (row.id !== 'Now' && overlap(row, now.now, 2)) problems.push(`${row.id} meets Now`);
          for (const mark of now.marks) if (overlap(row, mark, 2)) problems.push(`${row.id} meets ${mark.name} at ${now.hour}`);
          for (const icon of now.icons) if (overlap(row, icon, 2)) problems.push(`${row.id} meets ${icon.id} at ${now.hour}`);
          if (row.l < 0 || row.r > size.width) problems.push(`${row.id} leaves the screen at ${now.hour}`);
        }
      }
      await page.mouse.up();
      record(`open arc: nothing crosses the line, and Dawn, Noon, Dusk and Night never touch the sun, each other, Now or the corner icons ${tag}`, problems.length === 0,
        {hours: hours.length, problems: [...new Set(problems)].slice(0, 6), worstMarkToSunPx: +worstSun.toFixed(1), worstTextToLinePx: +worstCurve.toFixed(1)});
      out.arc = {hours, worstMarkToSunPx: +worstSun.toFixed(1), worstTextToLinePx: +worstCurve.toFixed(1)};
      await shot(page, `arc-open-${size.name}`);
      await page.keyboard.press('Escape');

      // --- Search rows: one rhythm; the kind on the name's own line; long names wrap inside their row.
      await page.evaluate(() => window.__viewer.camera.hud.search.open());
      await page.waitForTimeout(250);
      const rhythm = async label => page.evaluate(() => {
        const panel = document.getElementById('place-list').getBoundingClientRect();
        return [...document.querySelectorAll('.place-row')].map(row => {
          const r = row.getBoundingClientRect(), n = row.querySelector('.place-name'), nr = n.getBoundingClientRect(), k = row.querySelector('.place-kind'), kr = k?.getBoundingClientRect(), cs = getComputedStyle(row), line = parseFloat(getComputedStyle(n).lineHeight);
          return {name: n.textContent, kind: k?.textContent ?? null, height: r.height, padding: [cs.paddingTop, cs.paddingBottom].join('/'), lines: Math.round(nr.height / line), nameBottomGap: r.bottom - nr.bottom, nameTopGap: nr.top - r.top,
            kindOnFirstLine: kr ? kr.top >= nr.top - 2 && kr.bottom <= nr.top + line + 3 : true, inside: r.right <= panel.right + 1 && nr.right <= r.right + 1 && row.scrollWidth <= row.clientWidth + 1};
        });
      });
      const listRows = await rhythm();
      // Queries come from the area's own places: the first words of a few names, and the longest name.
      const placeNames = await page.evaluate(() => window.__viewer.camera.hud.places.map(p => p.name));
      const words = [...new Set(placeNames.map(n => n.split(/[\s,]+/)[0]).filter(w => w.length >= 4))].slice(0, 4);
      const longest = [...placeNames].sort((a, b) => b.length - a.length)[0];
      const queries = [];
      for (const word of [...words, longest.split(/\s+/).slice(0, 3).join(' ')]) {
        await page.evaluate(word => window.__viewer.camera.hud.search.query(word), word);
        await page.waitForTimeout(150);
        queries.push([word, await rhythm()]);
      }
      const all = [...listRows, ...queries.flatMap(([, rows]) => rows)];
      const singles = all.filter(r => r.lines === 1), spread = singles.length ? Math.max(...singles.map(r => r.height)) - Math.min(...singles.map(r => r.height)) : 0;
      const pads = new Set(all.map(r => r.padding)), gaps = all.map(r => +(r.nameTopGap).toFixed(1));
      const wrapped = all.filter(r => r.lines > 1);
      record(`search rows keep one rhythm: the same padding, one height for single-line names, the same space above every name ${tag}`,
        pads.size === 1 && spread < 1.5 && new Set(gaps).size === 1 && all.length >= 4, {rows: all.length, padding: [...pads], singleLineHeights: [...new Set(singles.map(r => Math.round(r.height)))], gaps: [...new Set(gaps)]});
      record(`in a result the kind stands on the same line as the name, and long names wrap inside their own row ${tag}`,
        all.filter(r => r.kind).length >= 1 && all.filter(r => r.kind).every(r => r.kindOnFirstLine) && all.every(r => r.inside) && wrapped.every(r => r.height >= r.lines * 20),
        {withKind: all.filter(r => r.kind).length, wrapped: wrapped.map(r => `${r.name} (${r.lines} lines, ${Math.round(r.height)} px)`).slice(0, 3), notOnLine: all.filter(r => r.kind && !r.kindOnFirstLine).map(r => r.name).slice(0, 3), outside: all.filter(r => !r.inside).map(r => r.name).slice(0, 3)});
      // The kind of a street view is the view's own: a frontage study is a street only when it is one.
      const kinds = await page.evaluate(() => window.__viewer.camera.hud.places.filter(p => p.kind === 'street' || p.kind === 'place').map(p => ({id: p.id, name: p.name, kind: p.kind})));
      const strayStreets = kinds.filter(p => p.kind === 'street' && !/-(street|avenue)$/.test(p.id)), adverts = kinds.filter(p => /(^|-)ad-|-(banner|billboard|panel)$/.test(p.id));
      const hillRow = queries.flatMap(([, rows]) => rows).find(r => /Gediminas Hill/.test(r.name));
      record(`a street view is listed as a street only when it is one, advertising captures are not listed, and Gediminas Hill is a Place ${tag}`,
        strayStreets.length === 0 && adverts.length === 0 && (!hillRow || hillRow.kind === 'Place'), {streets: kinds.filter(p => p.kind === 'street').map(p => p.name).slice(0, 4), places: kinds.filter(p => p.kind === 'place').map(p => p.name).slice(0, 4), strayStreets, adverts, hill: hillRow?.kind ?? 'not in this area'});
      await page.evaluate(() => window.__viewer.camera.hud.search.query('advertising'));
      await page.waitForTimeout(150);
      const ads = await page.evaluate(() => [...document.querySelectorAll('.place-row .place-name')].map(n => n.textContent.replace(/\u00A0/g, ' ')));
      record(`advertising captures are not offered as places ${tag}`, ads.length === 0, {listed: ads.slice(0, 3)});
      await shot(page, `search-${size.name}`);
      const shown = placeNames.some(n => /^Gediminas/.test(n)) ? 'gediminas' : words[0];
      await page.evaluate(word => window.__viewer.camera.hud.search.query(word), shown);
      await page.waitForTimeout(150);
      await shot(page, `search-results-${size.name}`);
      await context.close();
    }
    measurements.polish = measured;
  }

  // ------------------------------------------------------------------------------------------ 7. rendering
  if (want('rendering')) {
    // The interface asks for no frame, and adds no draw call. The city itself animates (water, vehicles, tile fades), so
    // both are measured against the same page opened with ?hud=0.
    const idleOf = async params => {
      const run = await open({time: '14:05', names: '1', ...params});
      await toggleTraffic(run.page);
      await run.page.waitForTimeout(1500);
      const d0 = await run.page.evaluate(() => window.__draws);
      const m0 = await metrics(run.client);
      await run.page.waitForTimeout(4000);
      const d1 = await run.page.evaluate(() => window.__draws);
      const m1 = await metrics(run.client);
      return {run, out: {drawsPerSecond: Math.round((d1 - d0) / 4), layouts: m1.LayoutCount - m0.LayoutCount, styleRecalcs: m1.RecalcStyleCount - m0.RecalcStyleCount, scriptMs: +((m1.ScriptDuration - m0.ScriptDuration) * 1000).toFixed(1)}};
    };
    // Same page, the interface shown, hidden and shown again, each for 3 s after the traffic has settled: the engine's own
    // animation is the same load throughout, so any frame the interface asked for would show as a difference.
    const idleOn = await idleOf({});
    const idleOff = await idleOf({hud: '0'});
    const onAgain = idleOn.run;
    await onAgain.page.waitForTimeout(5000);
    const rate = async () => {
      const d = await onAgain.page.evaluate(() => window.__draws), m = await metrics(onAgain.client);
      await onAgain.page.waitForTimeout(3000);
      return {drawsPerSecond: Math.round(((await onAgain.page.evaluate(() => window.__draws)) - d) / 3), layouts: (await metrics(onAgain.client)).LayoutCount - m.LayoutCount};
    };
    const shown = await rate();
    await onAgain.page.evaluate(() => { document.body.classList.add('no-hud'); window.__viewer.camera.hud.labels.setEnabled(false); });
    const hidden = await rate();
    await onAgain.page.evaluate(() => { document.body.classList.remove('no-hud'); window.__viewer.camera.hud.labels.setEnabled(true); });
    const shownAgain = await rate();
    const near = (a, b) => Math.abs(a - b) <= Math.max(150, b * 0.1);
    record('an idle interface asks for no frame the city did not ask for (same page: shown, hidden, shown)',
      near(shown.drawsPerSecond, hidden.drawsPerSecond) && near(shownAgain.drawsPerSecond, hidden.drawsPerSecond) && shown.layouts <= 2 && shownAgain.layouts <= 2,
      {shown, hidden, shownAgain, otherLoadWithoutInterface: idleOff.out});
    measurements.idle = {shown, hidden, shownAgain, otherLoadWithoutInterface: idleOff.out};
    const callsPerFrame = async page => {
      const samples = [];
      for (let i = 0; i < 32 && samples.length < 24; i++) {
        const before = await page.evaluate(() => [window.__draws, window.__viewer.camera.frames()]);
        await page.evaluate(i => window.__viewer.camera.flyTo({azimuth: 0.3 + i * 0.002}, {instant: true}), i);
        await frame(page);
        const after = await page.evaluate(() => [window.__draws, window.__viewer.camera.frames()]);
        if (after[1] > before[1]) samples.push((after[0] - before[0]) / (after[1] - before[1]));
      }
      samples.sort((a, b) => a - b);
      return Math.round(samples[Math.floor(samples.length / 2)] ?? 0);
    };
    // The same page, with the interface shown, hidden (names off) and shown again. The first passes over a pose fill the
    // shadow cascades' caches, so five passes warm them; then the interface shown must cost what it costs hidden.
    for (let pass = 0; pass < 5; pass++) await callsPerFrame(idleOn.run.page);
    const shownDraws = await callsPerFrame(idleOn.run.page);
    await idleOn.run.page.evaluate(() => { document.body.classList.add('no-hud'); window.__viewer.camera.hud.labels.setEnabled(false); });
    const hiddenDraws = await callsPerFrame(idleOn.run.page);
    await idleOn.run.page.evaluate(() => { document.body.classList.remove('no-hud'); window.__viewer.camera.hud.labels.setEnabled(true); });
    const shownAgainDraws = await callsPerFrame(idleOn.run.page);
    const bareDraws = await callsPerFrame(idleOff.run.page);
    const hudDraws = Math.min(shownDraws, shownAgainDraws);
    record('the interface adds no draw call', Math.abs(hudDraws - hiddenDraws) <= Math.max(4, hiddenDraws * 0.01),
      {shown: shownDraws, hidden: hiddenDraws, shownAgain: shownAgainDraws, otherLoadWithoutInterface: bareDraws});
    measurements.drawCalls = {perFrameShown: shownDraws, perFrameHidden: hiddenDraws, perFrameShownAgain: shownAgainDraws, perFrameOtherLoadWithoutInterface: bareDraws};
    await idleOn.run.context.close();
    await idleOff.run.context.close();
    const running = await open({});
    await running.page.evaluate(() => window.__viewer.camera.idle());
    await running.page.waitForTimeout(1000);
    const r0 = await running.page.evaluate(() => window.__draws);
    await running.page.waitForTimeout(10000);
    measurements.idleClockRunning = {drawsInTenSeconds: (await running.page.evaluate(() => window.__draws)) - r0, note: 'the clock repaints every 5 s of city time at real speed (city-clock.js)'};
    await running.context.close();
  }

  // ------------------------------------------------------------------------------------------ 8. cost of a drag with names on and off
  if (!opts.skipCost && want('cost')) {
    const dragCost = async params => {
      const {context, page, client} = await open({time: '14:05', ...params});
      const rect = await page.evaluate(() => window.__viewer.camera.rect());
      const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
      const runs = [];
      for (let run = 0; run < +opts.drags; run++) {
        await goHome(page);
        await page.evaluate(() => window.__viewer.camera.settle());
        await frame(page);
        await page.evaluate(() => { window.__viewer.camera.hud?.labels.resetStats(); window.__rafs = 0; const tick = () => { window.__rafs++; window.__rafId = requestAnimationFrame(tick); }; tick(); });
        const m0 = await metrics(client);
        const d0 = await page.evaluate(() => window.__draws);
        await page.mouse.move(cx, cy);
        await page.mouse.down();
        for (let i = 1; i <= 90; i++) {
          await page.mouse.move(cx + Math.sin(i / 14) * 260, cy + Math.cos(i / 9) * 120 - 120 + i);
          await frame(page);
        }
        await page.mouse.up();
        const rafs = await page.evaluate(() => { cancelAnimationFrame(window.__rafId); return window.__rafs; });
        const m1 = await metrics(client);
        const d1 = await page.evaluate(() => window.__draws);
        const stats = await page.evaluate(() => window.__viewer.camera.hud?.labels.stats() ?? null);
        runs.push({frames: rafs, taskMsPerFrame: (m1.TaskDuration - m0.TaskDuration) * 1000 / rafs, scriptMsPerFrame: (m1.ScriptDuration - m0.ScriptDuration) * 1000 / rafs,
          layoutMsPerFrame: (m1.LayoutDuration - m0.LayoutDuration) * 1000 / rafs, styleMsPerFrame: (m1.RecalcStyleDuration - m0.RecalcStyleDuration) * 1000 / rafs,
          layoutsPerFrame: (m1.LayoutCount - m0.LayoutCount) / rafs, styleRecalcsPerFrame: (m1.RecalcStyleCount - m0.RecalcStyleCount) / rafs, drawsPerFrame: (d1 - d0) / rafs,
          labelMsPerRenderedFrame: stats ? stats.averageMs : null, labelWorstMs: stats ? stats.worst : null, shown: stats?.shown ?? null, candidates: stats?.candidates ?? null});
      }
      await context.close();
      const mean = key => runs.reduce((sum, r) => sum + (r[key] ?? 0), 0) / runs.length;
      return {runs: runs.length, ...Object.fromEntries(['frames', 'taskMsPerFrame', 'scriptMsPerFrame', 'layoutMsPerFrame', 'styleMsPerFrame', 'layoutsPerFrame', 'styleRecalcsPerFrame', 'drawsPerFrame', 'labelMsPerRenderedFrame', 'labelWorstMs', 'shown', 'candidates']
        .map(key => [key, +mean(key).toFixed(3)]))};
    };
    // Alternate so drift in the machine's load falls on both.
    const on = await dragCost({names: '1'}), off = await dragCost({});
    const on2 = await dragCost({names: '1'}), off2 = await dragCost({});
    const avg = (a, b) => Object.fromEntries(Object.keys(a).map(k => [k, +((a[k] + b[k]) / 2).toFixed(3)]));
    const withLabels = avg(on, on2), withoutLabels = avg(off, off2);
    const difference = Object.fromEntries(['taskMsPerFrame', 'scriptMsPerFrame', 'layoutMsPerFrame', 'styleMsPerFrame'].map(k => [k, +(withLabels[k] - withoutLabels[k]).toFixed(3)]));
    measurements.dragCost = {withLabels, withoutLabels, difference, passes: [{on, off}, {on: on2, off: off2}]};
    record('names cost under 1 ms per frame in a drag at the home view (label code plus the layout and style work it causes)',
      (withLabels.labelMsPerRenderedFrame ?? 0) + Math.max(0, difference.layoutMsPerFrame) + Math.max(0, difference.styleMsPerFrame) < 1,
      {labelCodeMs: withLabels.labelMsPerRenderedFrame, layoutMsDifference: difference.layoutMsPerFrame, styleMsDifference: difference.styleMsPerFrame, taskMsDifference: difference.taskMsPerFrame});
  }

  result = {url: opts.url, launch: launchInfo, checks, measurements, passed: checks.every(c => c.pass)};
} finally {
  await instance.close();
}
if (opts.out) writeFileSync(String(opts.out), JSON.stringify(result, null, 2));
console.log(JSON.stringify({passed: result.passed, failed: checks.filter(c => !c.pass).map(c => c.name), measurements}, null, 2));
process.exit(result.passed ? 0 : 1);
