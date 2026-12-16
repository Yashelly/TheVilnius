// Massing ladder (docs/evidence/massing-draw/REPORT.md): what drawing the city massing (?massing=1, massing.js) costs
// and how it looks, against the flag off. For each --profile, --mode, position and distance it flies the camera to the
// position (the zoom ladder's flight, zoom-ladder.mjs), waits until no tile and no massing chunk is loading, renders
// continuously (?perf=loop) for --frames seconds and records:
//   frame       rAF interval p50 / p95 and the render call's CPU time p50 / p95 (perf.js sink)
//   main        draw calls and triangles of the main pass (perf.js snapshot, the last frame)
//   massing     resident geometry MB, meshes and triangles; meshes and triangles in the frustum; levels chosen
//   chunks      per chunk fetch / decode / build / mesh times of the chunks that arrived during this step
//   tiles       tile MB and the haze at the view centre, as the zoom ladder
//   load        the 1-minute load average (steps above --quiet are marked quiet: false; their timings are indicative)
//
//   node game/scripts/massing-ladder.mjs --url "<preview URL>" --massing-url /massing/massing.json [--out DIR]
//     [--profiles high,low] [--modes off,on,off-nohaze,on-nohaze] [--distances 2400,4800,9600,19200] [--positions "name:lat,lon;..."]
//     [--time 13:00] [--frames 3] [--settle 40] [--quiet 4] [--quiet-wait 120] [--shots 4800,9600] [--shot-positions a,b]
//
// Writes DIR/massing-ladder.jsonl and DIR/<profile>-<mode>-<position>-<distance>.jpg for the --shots distances at the
// --shot-positions (all positions when omitted). Modes: off, on (?massing=1), haze2 (?massing=1&haze=2, haze2.js), with
// optional suffixes -nohaze (?haze=0, a debug parameter: label such pictures as haze off), -raw (?massingLook=raw: the
// data colours) and -canopy<metres> (?canopyFar=).
import {appendFileSync, mkdirSync, writeFileSync} from 'node:fs';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const LADDER = ['p14:54.6886,25.2620', 'p12:54.6798,25.2883', 'p13:54.6704,25.2951', 'neris:54.6905,25.2790', 'border:54.7050,25.2500'];
const args = parseArgs(process.argv.slice(2), {out: 'massing-ladder', profiles: 'high,low', modes: 'off,on', time: '13:00',
  distances: '2400,4800,9600,19200', positions: LADDER.join(';'), frames: '3', settle: '40', quiet: '4', quietWait: '120', shots: '4800,9600'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(out, {recursive: true});
const jsonl = join(out, 'massing-ladder.jsonl');
writeFileSync(jsonl, '');
const positions = String(args.positions).split(';').map(spec => { const [name, at] = spec.split(':'); const [lat, lon] = at.split(',').map(Number); return {name, lat, lon}; });
const distances = String(args.distances).split(',').map(Number);
const shots = new Set(String(args.shots).split(',').filter(Boolean).map(Number));
const shotPositions = args.shotPositions ? new Set(String(args.shotPositions).split(',')) : null;
const load = () => loadavg().map(v => +v.toFixed(2));
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};

const {instance} = await launch();
for (const profile of String(args.profiles).split(',')) {
  for (const mode of String(args.modes).split(',')) {
    const context = await instance.newContext(VIEWPORTS[profile] ?? VIEWPORTS.high);
    const page = await context.newPage();
    page.on('console', message => { if (message.type() === 'warning' || message.type() === 'error') console.error(`[page ${message.type()}] ${message.text()}`); });
    const url = String(args.url), query = new URLSearchParams({survey: '0', perf: 'loop', profile, time: String(args.time)});
    const [kind, ...suffixes] = mode.split('-');
    const massingOn = kind === 'on' || kind === 'haze2';
    if (massingOn) { query.set('massing', '1'); if (args.massingUrl) query.set('massingUrl', String(args.massingUrl)); }
    if (kind === 'haze2') query.set('haze', '2');
    for (const suffix of suffixes) {
      if (suffix === 'nohaze') query.set('haze', '0');
      else if (suffix === 'raw') query.set('massingLook', 'raw');
      else if (suffix.startsWith('canopy')) query.set('canopyFar', suffix.slice(6));
    }
    await page.goto(`${url}${url.includes('?') ? '&' : '?'}${query}`);
    await page.waitForFunction(() => window.__viewer?.debug?.streaming?.manager && window.__perf, null, {timeout: 180000});
    if (massingOn) await page.waitForFunction(() => window.__viewer.debug.massing?.(), null, {timeout: 60000});
    await page.waitForTimeout(8000);
    await page.evaluate(() => {
      const s = window.__mladder = {gaps: [], cpu: []};
      window.__perf.setSink({interval: ms => s.gaps.push(ms), rendered: (main, shadow, cpu) => s.cpu.push(cpu)});
      document.querySelectorAll('.onboarding, [class*=goal], [class*=notice]').forEach(e => e.style.display = 'none');
    });
    for (const position of positions) {
      for (const distance of distances) {
        const waitStart = Date.now();
        while (loadavg()[0] >= Number(args.quiet) && Date.now() - waitStart < Number(args.quietWait) * 1000) await new Promise(r => setTimeout(r, 5000));
        const quiet = loadavg()[0] < Number(args.quiet);
        const timingsBefore = await page.evaluate(() => window.__viewer.debug.massing?.()?.timings().length ?? 0);
        await page.evaluate(([lat, lon, distance]) => {
          const d = window.__viewer.debug, m = d.streaming.manager;
          const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
          const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
          const x = x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z = z1 + (lat - la0) / (la1 - la0) * (z0 - z1);
          d.controls.flyTo({target: {x, z}, distance}, {duration: 1.2});
        }, [position.lat, position.lon, distance]);
        const started = Date.now();
        let quietSince = null;
        while (Date.now() - started < Number(args.settle) * 1000) {
          const busy = await page.evaluate(() => {
            const d = window.__viewer.debug, s = d.massing?.()?.stats();
            return [...d.streaming.manager.records.values()].some(r => r.state === 'fetching' || r.state === 'building') || Boolean(s && (s.queued || s.inFlight));
          });
          if (!busy && Date.now() - started > 2500) { quietSince ??= Date.now(); if (Date.now() - quietSince > 2000) break; } else quietSince = null;
          await page.waitForTimeout(250);
        }
        const settled = Date.now() - started < Number(args.settle) * 1000;
        await page.evaluate(() => { window.__mladder.gaps.length = 0; window.__mladder.cpu.length = 0; });
        await page.waitForTimeout(Number(args.frames) * 1000);
        const step = await page.evaluate(before => {
          const d = window.__viewer.debug, {camera, controls, scene, streaming} = d, m = streaming.manager, massing = d.massing?.();
          const q = (list, p) => { const s = list.slice().sort((a, b) => a - b); return s.length ? +s[Math.floor(p * (s.length - 1))].toFixed(2) : null; };
          const g = window.__mladder.gaps, c = window.__mladder.cpu;
          const depth = camera.position.distanceTo(controls.target), fog = scene.fog;
          // Haze 2 passes -L in fog.near (haze2.js): cap (1 - exp(-z / L)); else today's linear band.
          const cap = massing?.stats().hazeCap ?? 0.6;
          const at = z => fog.near < 0 ? cap * (1 - Math.exp(z / fog.near)) : Math.min(1, Math.max(0, (z - fog.near) / Math.max(1e-6, fog.far - fog.near)));
          const haze = fog ? at(depth) : 0, hazeFar = fog ? at(camera.far) : 0;
          const snap = window.__perf.snapshot();
          return {haze: +haze.toFixed(3), hazeFar: +hazeFar.toFixed(3), tileMB: +(m.totalBytes() / 1048576).toFixed(1), calls: snap.main.calls, triangles: snap.main.triangles,
            frameP50: q(g, 0.5), frameP95: q(g, 0.95), renderCpuP50: q(c, 0.5), renderCpuP95: q(c, 0.95), frames: g.length,
            geometries: snap.memory.geometries, canvas: snap.canvas,
            massing: massing ? massing.stats(camera) : null, chunks: massing ? massing.timings().slice(before) : []};
        }, timingsBefore);
        let file = null;
        if (shots.has(distance) && (!shotPositions || shotPositions.has(position.name))) {
          file = `${profile}-${mode}-${position.name}-${distance}.jpg`;
          await page.screenshot({path: join(out, file), type: 'jpeg', quality: 80});
        }
        const row = {profile, mode, position: position.name, lat: position.lat, lon: position.lon, distance, time: args.time, ...step, settled, load: load(), quiet, file};
        appendFileSync(jsonl, JSON.stringify(row) + '\n');
        const s = row.massing;
        console.log(`${profile} ${mode} ${position.name} ${distance}: calls ${row.calls} tri ${(row.triangles / 1e6).toFixed(2)}M frame ${row.frameP50}/${row.frameP95} cpu ${row.renderCpuP50}/${row.renderCpuP95}`
          + (s ? ` massing ${s.resident.mb} MB, drawn ${s.drawn.meshes} meshes ${(s.drawn.triangles / 1e6).toFixed(2)}M, levels ${JSON.stringify(s.levels)}, chunks +${row.chunks.length}` : '') + ` load ${row.load[0]}`);
      }
    }
    await context.close();
  }
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
