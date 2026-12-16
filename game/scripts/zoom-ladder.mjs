// Zoom ladder (docs/VIEW-CONTINUUM.md, R0): the acceptance check for a seamless view from street to city. At each
// position the camera flies out in doubling distances from --from to the camera's maximum, at each --times hour.
// Per step it records the arrival (frame gaps and long tasks from the moment the flight starts until the tiles
// settle), then steady frames, then a capture, and:
//   haze     the fog factor at the view centre (linear fog at the target's distance), near and far
//   drawn    the tiles drawn under the view centre (leaf key, HLOD parent key, or "base")
//   tiles    tile MB (manager.totalBytes), draw calls (perf panel), wanted, building, waiting (wanted and idle:
//            held by the ceiling or queued), and the manager's running count of holds
//   load     the machine's load average when the step was taken (keep measurements only under about 4)
//
//   node game/scripts/zoom-ladder.mjs --url "<preview URL>" [--out DIR] [--profile low] [--times 13:00,23:00,08:00]
//     [--from 150] [--to <max>] [--positions "name:lat,lon;..."] [--settle 30] [--throttle 1] [--quiet 4] [--quiet-wait 600]
//
// Before each step it waits up to --quiet-wait seconds for the 1-minute load average to fall under --quiet, and
// marks the step `quiet: false` when it did not; such steps' timings are not evidence.
//
// Writes DIR/ladder.jsonl (one line per step), DIR/<position>-<time>-<distance>.jpg and one contact sheet per
// position, DIR/sheet-<position>.jpg (rows: times; columns: distances; each caption has haze share, drawn level,
// MB, calls, frame p50 and the worst arrival gap). One page load per time of day. About 3 min per position and time.
import {mkdirSync, writeFileSync, appendFileSync} from 'node:fs';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {launch, parseArgs} from './lib/browser.mjs';

const DEFAULT_POSITIONS = [
  // REPORT.md sections 33–35: her Old Town and Žvėrynas positions, the Old Town Neris and a coverage border.
  'p14:54.6886,25.2620', 'p12:54.6798,25.2883', 'p13:54.6704,25.2951', 'neris:54.6905,25.2790', 'border:54.7050,25.2500',
].join(';');
const args = parseArgs(process.argv.slice(2), {out: 'zoom-ladder', profile: 'low', times: '13:00,23:00,08:00', from: '150',
  positions: DEFAULT_POSITIONS, settle: '30', throttle: '1', quiet: '4', quietWait: '600'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(out, {recursive: true});
const positions = String(args.positions).split(';').map(spec => {
  const [name, at] = spec.split(':'); const [lat, lon] = at.split(',').map(Number); return {name, lat, lon};
});
const times = String(args.times).split(',');
const jsonl = join(out, 'ladder.jsonl');
writeFileSync(jsonl, '');
const load = () => loadavg().map(v => +v.toFixed(2));

const {instance} = await launch();
for (const time of times) {
  const context = await instance.newContext({viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true});
  const page = await context.newPage();
  const url = String(args.url);
  await page.goto(`${url}${url.includes('?') ? '&' : '?'}survey=0&perf=1&profile=${args.profile}&time=${time}`);
  await page.waitForFunction(() => window.__viewer?.debug?.streaming?.manager, null, {timeout: 180000});
  await page.waitForTimeout(10000);
  const cdp = await context.newCDPSession(page);
  if (Number(args.throttle) > 1) await cdp.send('Emulation.setCPUThrottlingRate', {rate: Number(args.throttle)});
  // Frame gaps and long tasks, kept in the page and read per step.
  await page.evaluate(() => {
    const s = window.__ladder = {gaps: [], long: []};
    let last = performance.now();
    const tick = now => { s.gaps.push(now - last); last = now; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
    try { new PerformanceObserver(list => { for (const e of list.getEntries()) s.long.push(e.duration); }).observe({type: 'longtask', buffered: false}); } catch {}
    document.querySelectorAll('.onboarding, [class*=goal], [class*=notice]').forEach(e => e.style.display = 'none');
  });
  const maxDistance = await page.evaluate(() => window.__viewer.debug.controls.maxDistance);
  const to = Math.min(Number(args.to ?? maxDistance), maxDistance);
  const distances = [];
  for (let d = Number(args.from); d < to; d *= 2) distances.push(Math.round(d));
  distances.push(Math.round(to));
  for (const position of positions) {
    for (const distance of distances) {
      const waitStart = Date.now();
      while (loadavg()[0] >= Number(args.quiet) && Date.now() - waitStart < Number(args.quietWait) * 1000) await new Promise(r => setTimeout(r, 5000));
      const quiet = loadavg()[0] < Number(args.quiet);
      await page.evaluate(() => { window.__ladder.gaps.length = 0; window.__ladder.long.length = 0; });
      await page.evaluate(([lat, lon, distance]) => {
        const d = window.__viewer.debug, m = d.streaming.manager;
        const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
        const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
        const x = x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z = z1 + (lat - la0) / (la1 - la0) * (z0 - z1);
        d.controls.flyTo({target: {x, z}, distance}, {duration: 1.2});
      }, [position.lat, position.lon, distance]);
      // Arrival: until nothing is fetching or building for 2 s (tiles held by the ceiling stay wanted and idle), or
      // --settle seconds.
      const started = Date.now();
      let quietSince = null;
      while (Date.now() - started < Number(args.settle) * 1000) {
        const busy = await page.evaluate(() => [...window.__viewer.debug.streaming.manager.records.values()]
          .some(r => r.state === 'fetching' || r.state === 'building'));
        if (!busy && Date.now() - started > 2500) { quietSince ??= Date.now(); if (Date.now() - quietSince > 2000) break; }
        else quietSince = null;
        await page.waitForTimeout(250);
      }
      const arrival = await page.evaluate(() => {
        const g = window.__ladder.gaps.slice(), l = window.__ladder.long.slice();
        window.__ladder.gaps.length = 0;
        return {maxGapMs: +Math.max(0, ...g).toFixed(1), gapsOver50: g.filter(v => v > 50).length, longTasks: l.length, longestTaskMs: +Math.max(0, ...l).toFixed(1)};
      });
      await page.waitForTimeout(2000);
      const step = await page.evaluate(() => {
        const d = window.__viewer.debug, {camera, controls, scene, streaming} = d, m = streaming.manager;
        const g = window.__ladder.gaps.slice().sort((a, b) => a - b), q = p => g.length ? +g[Math.floor(p * (g.length - 1))].toFixed(1) : null;
        const t = controls.target, depth = camera.position.distanceTo(t), fog = scene.fog;
        const haze = fog ? Math.min(1, Math.max(0, (depth - fog.near) / Math.max(1e-6, fog.far - fog.near))) : 0;
        const drawn = [...m.records.values()].filter(r => r.state === 'built' && r.displayed !== false && r.result?.group?.visible !== false && r.square
          && r.square[0] <= t.x && t.x < r.square[2] && r.square[1] <= t.z && t.z < r.square[3]).map(r => r.key);
        const panel = document.body.innerText, calls = /main\s+(\d+)\s+calls/.exec(panel);
        const records = [...m.records.values()];
        return {haze: +haze.toFixed(3), fogNear: fog ? Math.round(Math.min(fog.near, 1e7)) : null, fogFar: fog ? Math.round(Math.min(fog.far, 1e7)) : null,
          drawn: drawn.length ? drawn.join('+') : 'base', tileMB: +(m.totalBytes() / 1048576).toFixed(1), calls: calls ? Number(calls[1]) : null,
          frameP50: q(0.5), frameP90: q(0.9), waiting: records.filter(r => r.wanted && r.state === 'idle').length, building: records.filter(r => r.state === 'building' || r.state === 'fetching').length,
          wanted: records.filter(r => r.wanted).length, heldTotal: m.stats().limited};
      });
      const file = `${position.name}-${time.replace(':', '')}-${distance}.jpg`;
      await page.screenshot({path: join(out, file), type: 'jpeg', quality: 70});
      const row = {position: position.name, lat: position.lat, lon: position.lon, time, distance, ...step, arrival, load: load(), quiet, file};
      appendFileSync(jsonl, JSON.stringify(row) + '\n');
      console.log(JSON.stringify(row));
    }
  }
  await context.close();
}

// Contact sheets: one per position, rows by time, columns by distance.
const rows = (await import('node:fs')).readFileSync(jsonl, 'utf8').trim().split('\n').filter(Boolean).map(line => JSON.parse(line));
const sheetContext = await instance.newContext({viewport: {width: 1200, height: 800}});
const sheetPage = await sheetContext.newPage();
for (const position of positions) {
  const mine = rows.filter(r => r.position === position.name);
  const cols = [...new Set(mine.map(r => r.distance))];
  await sheetPage.setViewportSize({width: 90 + cols.length * 158, height: 800});
  const cell = r => r ? `<td><img src="${pathToFileURL(join(out, r.file)).href}"><div>${r.distance} m · haze ${Math.round(r.haze * 100)} % · ${r.drawn}<br>
    ${r.tileMB} MB · ${r.calls ?? '?'} calls · ${r.frameP50} ms · arrival ${r.arrival.maxGapMs} ms · load ${r.load[0]}${r.quiet ? '' : ' (not quiet)'}</div></td>` : '<td></td>';
  const html = `<html><body style="font:11px Helvetica;margin:8px"><h3 style="margin:4px">${position.name} ${position.lat}, ${position.lon}</h3><table>
    ${times.map(time => `<tr><th>${time}</th>${cols.map(d => cell(mine.find(r => r.time === time && r.distance === d))).join('')}</tr>`).join('')}
    </table><style>img{width:150px;display:block}td{vertical-align:top;width:150px}</style></body></html>`;
  const htmlPath = join(out, `sheet-${position.name}.html`);
  writeFileSync(htmlPath, html);
  await sheetPage.goto(pathToFileURL(htmlPath).href);
  await sheetPage.waitForTimeout(500);
  await sheetPage.screenshot({path: join(out, `sheet-${position.name}.jpg`), type: 'jpeg', quality: 80, fullPage: true});
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
