// Arrival recording (docs/evidence/massing-draw/REPORT.md, "Arrival look"): how buildings arrive on a cold load and
// during a fast flight, recorded as video with counters, for one or more modes.
//
//   node game/scripts/arrival-record.mjs --url "<preview URL>" --out DIR [--profile low] [--scenario cold|flight]
//     [--modes "off:;a:massing=1&arrive=a"] [--seconds 10] [--massing-url /massing/massing.json]
//     [--at 54.6960,25.2760] [--from 54.6798,25.2883] [--to 54.6990,25.2780] [--distance 600] [--stills 1,2,4,8]
//
// cold    the page opens and the camera is put at --at, --distance metres, as soon as the tile manager exists; the
//         recording starts at that moment and runs --seconds.
// flight  the camera settles at --from (tiles and massing idle), then its target moves to --to in the first 60 % of
//         --seconds (a fast flight, constant speed) and stays there for the rest.
// Every 250 ms it samples: draw calls, triangles, render CPU (perf.js, last frame), frame interval p50 / p95 over the
// last second, tiles fetching / building / displayed / fading, massing m1 and m2 chunks shown and owner objects still
// standing in for leaves, and the arrival state (arrive.js: buildings mid-arrival, waiting ghosts).
// Writes DIR/<profile>-<scenario>-<label>.mp4 (DevTools screencast, 25 fps), DIR/<profile>-<scenario>-<label>.json and
// DIR/stills/<profile>-<scenario>-<label>-<s>s.jpg at the --stills seconds.
import {mkdirSync, rmSync, writeFileSync, copyFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {out: 'arrival-record', profile: 'low', scenario: 'cold', modes: 'off:',
  seconds: '10', at: '54.6960,25.2760', from: '54.6798,25.2883', to: '54.6990,25.2780', distance: '600', time: '13:00',
  stills: '1,2,3,5,8', settle: '60'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(join(out, 'stills'), {recursive: true});
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};
const profile = String(args.profile), view = VIEWPORTS[profile] ?? VIEWPORTS.high, scenario = String(args.scenario);
const point = spec => String(spec).split(',').map(Number);
const modes = String(args.modes).split(';').map(spec => { const i = spec.indexOf(':'); return {label: spec.slice(0, i), query: spec.slice(i + 1)}; });
const seconds = Number(args.seconds), distance = Number(args.distance);
const stillsAt = String(args.stills).split(',').filter(Boolean).map(Number);
const load = () => +loadavg()[0].toFixed(2);

// In the page: city metres for a lat / lon, from a leaf's bbox and square (as zoom-record.mjs).
const PLACE = `(([lat, lon]) => { const m = window.__viewer.debug.streaming.manager;
  const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
  const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
  return {x: x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z: z1 + (lat - la0) / (la1 - la0) * (z0 - z1)}; })`;

const {instance} = await launch();
for (const mode of modes) {
  const base = `${profile}-${scenario}-${mode.label}`;
  const dir = join(out, `.frames-${base}`);
  rmSync(dir, {recursive: true, force: true});
  mkdirSync(dir, {recursive: true});
  const context = await instance.newContext(view);
  const page = await context.newPage();
  page.on('console', m => { if (m.type() === 'error') console.error(`[page] ${m.text()}`); });
  const query = new URLSearchParams({survey: '0', perf: 'loop', profile, time: String(args.time)});
  for (const [k, v] of new URLSearchParams(mode.query)) query.set(k, v);
  if (query.get('massing') === '1' && args.massingUrl) query.set('massingUrl', String(args.massingUrl));
  const url = String(args.url);
  const loadBefore = load();
  await page.goto(`${url}${url.includes('?') ? '&' : '?'}${query}`);
  await page.waitForFunction(() => window.__viewer?.debug?.streaming?.manager?.records?.size > 0, null, {timeout: 180000, polling: 50});
  await page.evaluate(() => document.querySelectorAll('.onboarding, [class*=goal], [class*=notice]').forEach(e => e.style.display = 'none'));
  const [aLat, aLon] = point(scenario === 'cold' ? args.at : args.from), [bLat, bLon] = point(args.to);
  await page.evaluate(`(() => { const p = ${PLACE}([${aLat}, ${aLon}]); window.__viewer.debug.controls.flyTo({target: p, distance: ${distance}}, {instant: true}); })()`);
  let settledMs = 0;
  if (scenario === 'flight') {
    if (query.get('massing') === '1') await page.waitForFunction(() => window.__viewer.debug.massing?.(), null, {timeout: 60000});
    const t0 = Date.now();
    let idleSince = null;
    while (Date.now() - t0 < Number(args.settle) * 1000) {
      const busy = await page.evaluate(() => {
        const d = window.__viewer.debug, s = d.massing?.()?.stats();
        return [...d.streaming.manager.records.values()].some(r => r.state === 'fetching' || r.state === 'building') || Boolean(s && (s.queued || s.inFlight));
      });
      if (!busy && Date.now() - t0 > 3000) { idleSince ??= Date.now(); if (Date.now() - idleSince > 3000) break; } else idleSince = null;
      await page.waitForTimeout(500);
    }
    settledMs = Date.now() - t0;
    await page.waitForTimeout(1000);
  }
  const cdp = await context.newCDPSession(page), frames = [];
  cdp.on('Page.screencastFrame', ({data, metadata, sessionId}) => {
    const name = `f${String(frames.length).padStart(5, '0')}.jpg`;
    writeFileSync(join(dir, name), Buffer.from(data, 'base64'));
    frames.push({name, t: metadata.timestamp});
    cdp.send('Page.screencastFrameAck', {sessionId}).catch(() => {});
  });
  const scale = view.deviceScaleFactor ?? 1;
  await cdp.send('Page.startScreencast', {format: 'jpeg', quality: 82, maxWidth: Math.round(view.viewport.width * scale), maxHeight: Math.round(view.viewport.height * scale), everyNthFrame: 1});
  const wallStart = Date.now() / 1000;
  const samples = await page.evaluate(`new Promise(done => {
    const d = window.__viewer.debug, c = d.controls, m = d.streaming.manager, place = ${PLACE};
    const from = place([${aLat}, ${aLon}]), to = place([${bLat}, ${bLon}]), flight = ${scenario === 'flight'};
    const t0 = performance.now(), samples = [], intervals = [];
    let last = t0, lastSample = -1e9;
    const step = now => {
      intervals.push(now - last); last = now;
      const t = (now - t0) / 1000;
      if (flight) { const u = Math.min(1, t / (${seconds} * 0.6)); c.flyTo({target: {x: from.x + (to.x - from.x) * u, z: from.z + (to.z - from.z) * u}}, {instant: true}); }
      if (now - lastSample >= 250) {
        lastSample = now;
        const s = window.__perf.snapshot(), recent = intervals.splice(0).sort((a, b) => a - b);
        const tiles = {fetching: 0, building: 0, displayed: 0, fading: 0, parents: 0};
        for (const r of m.records.values()) {
          if (r.state === 'fetching') tiles.fetching++; else if (r.state === 'building') tiles.building++;
          if (r.displayed) { tiles.displayed++; if (r.entry?.parent) tiles.parents++; }
          if (r.fadingOn) tiles.fading++;
        }
        // Pale boxes: the base layer's backdrop buildings drawn now, estimated from their roof vertices in the frustum
        // over leaves no displayed tile covers (the base layer's mask), divided by the mean roof vertices per building.
        let paleBoxes = 0;
        const bd = d.scene.getObjectByName('Base building backdrop');
        if (bd && bd.visible && (bd.layers.mask & d.camera.layers.mask)) {
          if (!window.__paleRoofs) {
            const p = bd.geometry.attributes.position.array, n = bd.geometry.attributes.normal.array, pts = [];
            for (let i = 0; i < n.length / 3; i++) if (n[3 * i + 1] === 127 || n[3 * i + 1] > 0.99) pts.push(p[3 * i] + bd.position.x, p[3 * i + 1], p[3 * i + 2] + bd.position.z);
            const leaf = [...m.records.values()].find(r => !r.entry?.parent && r.square);
            window.__paleRoofs = {pts: new Float32Array(pts), perBuilding: pts.length / 3 / (window.__paleBuildings || 17143), cx: leaf.column * 500 - leaf.square[0], cz: leaf.row * 500 - leaf.square[1]};
          }
          const {pts, perBuilding, cx, cz} = window.__paleRoofs, T = d.THREE;
          const covered = new Set();
          for (const r of m.records.values()) if (r.state === 'built' && r.displayed) {
            if (r.entry.parent) for (const l of r.entry.leaves ?? []) covered.add((l.column ?? 0) + ',' + (l.row ?? 0)); else covered.add(r.column + ',' + r.row);
          }
          const f = new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(d.camera.projectionMatrix, d.camera.matrixWorldInverse));
          const v = new T.Vector3(); let k = 0;
          for (let i = 0; i < pts.length; i += 3) {
            v.set(pts[i], pts[i + 1], pts[i + 2]);
            if (!f.containsPoint(v)) continue;
            if (covered.has(Math.floor((v.x + cx) / 500) + ',' + Math.floor((v.z + cz) / 500))) continue;
            k++;
          }
          paleBoxes = Math.round(k / perBuilding);
        }
        const ms = d.massing?.()?.stats?.(d.camera);
        const arrive = d.massing?.()?.arrival?.();
        samples.push({t: +t.toFixed(2), calls: s.main.calls, triangles: s.main.triangles, renderMs: s.render_cpu_ms,
          frameP50: recent[Math.floor(recent.length / 2)] ?? null, frameP95: recent[Math.floor(recent.length * 0.95)] ?? null,
          tiles, massing: ms ? {levels: ms.levels, drawn: ms.drawn.meshes, drawnTri: ms.drawn.triangles, m1Drawn: ms.drawn.byLayer.m1?.meshes ?? 0,
            gpuMb: ms.resident.gpuMb, mb: ms.resident.mb, queued: ms.queued, inFlight: ms.inFlight, drawnLeaves: ms.drawnLeaves} : null,
          arrive: arrive ?? null, paleBoxes});
      }
      if (t < ${seconds}) requestAnimationFrame(step); else done(samples);
    };
    requestAnimationFrame(step);
  })`);
  await cdp.send('Page.stopScreencast').catch(() => {});
  await context.close();
  // Each frame lasts until the next one (the screencast sends frames only when the page changes).
  const list = frames.map((f, i) => `file '${f.name}'\nduration ${Math.max(0.001, ((frames[i + 1]?.t ?? f.t + 0.04) - f.t)).toFixed(4)}`).join('\n')
    + (frames.length ? `\nfile '${frames.at(-1).name}'\n` : '');
  writeFileSync(join(dir, 'frames.txt'), list);
  const file = join(out, `${base}.mp4`);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(dir, 'frames.txt'),
    '-vf', 'fps=25,scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '26', file]);
  const first = frames[0]?.t ?? wallStart;
  for (const s of stillsAt) {
    const f = [...frames].reverse().find(x => x.t - first <= s);
    if (f) copyFileSync(join(dir, f.name), join(out, 'stills', `${base}-${s}s.jpg`));
  }
  rmSync(dir, {recursive: true, force: true});
  const record = {profile, scenario, mode, seconds, distance, at: args.at, from: args.from, to: args.to, settledMs,
    frames: frames.length, frameRate: +(frames.length / seconds).toFixed(1), loadBefore, loadAfter: load(), samples};
  writeFileSync(join(out, `${base}.json`), JSON.stringify(record));
  console.log(`${base}: ${frames.length} frames, load ${loadBefore} -> ${record.loadAfter}`);
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
