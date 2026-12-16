// Opening-sequence recorder (docs/evidence/massing-draw/REPORT.md, "Opening sequence"): a cold start recorded from the
// navigation itself, with counters, for one or more modes; also today's start (a mode with no intro).
//
//   node game/scripts/intro-record.mjs --url "<preview URL>" --out DIR [--profile low] [--seconds 14]
//     [--modes "today:;full:massing=1&intro=1&introForm=full"] [--massing-url ...] [--throttle 20] [--skip-at 3.5]
//     [--strip 0.5,1,2,3,4,6,8] [--time 13:00] [--reduced]
// Each mode is "label:query". --throttle N emulates an N Mbit/s link (DevTools; 20 ms latency); --skip-at S taps the
// middle of the screen S seconds after navigation and measures how long until the home view is reached.
// Every 250 ms: draw calls, triangles, render CPU, frame interval p50 / p95, tiles fetching / building / displayed,
// massing GPU MB, and the intro's phase and marks (debug.intro()). Also the performance marks (first-frame,
// intro-package, playable) and the first 20 requests in order.
// Writes DIR/<profile>-<label>.mp4, .json and DIR/strip/<profile>-<label>-<s>s.jpg.
import {copyFileSync, mkdirSync, rmSync, writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {out: 'intro-record', profile: 'low', seconds: '14', modes: 'today:',
  time: '13:00', strip: '0.5,1,1.5,2,3,4,6,8,10,12'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(join(out, 'strip'), {recursive: true});
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};
const profile = String(args.profile), view = VIEWPORTS[profile] ?? VIEWPORTS.high;
const modes = String(args.modes).split(';').map(spec => { const i = spec.indexOf(':'); return {label: spec.slice(0, i), query: spec.slice(i + 1)}; });
const seconds = Number(args.seconds), strip = String(args.strip).split(',').map(Number);
const load = () => +loadavg()[0].toFixed(2);

const {instance} = await launch();
for (const mode of modes) {
  const base = `${profile}-${mode.label}`;
  const dir = join(out, `.frames-${base}`);
  rmSync(dir, {recursive: true, force: true});
  mkdirSync(dir, {recursive: true});
  // --reduced: the browser reports prefers-reduced-motion: reduce.
  const context = await instance.newContext({...view, ...(args.reduced ? {reducedMotion: 'reduce'} : {})});
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send('Network.enable');
  if (args.throttle) {
    const bytes = Number(args.throttle) * 1e6 / 8;
    await cdp.send('Network.emulateNetworkConditions', {offline: false, latency: 20, downloadThroughput: bytes, uploadThroughput: bytes});
  }
  const requests = [];
  cdp.on('Network.requestWillBeSent', ({request, timestamp}) => { if (requests.length < 20) requests.push({url: request.url.replace(/^https?:\/\/[^/]+/, ''), t: timestamp}); });
  const frames = [];
  cdp.on('Page.screencastFrame', ({data, metadata, sessionId}) => {
    const name = `f${String(frames.length).padStart(5, '0')}.jpg`;
    writeFileSync(join(dir, name), Buffer.from(data, 'base64'));
    frames.push({name, t: metadata.timestamp});
    cdp.send('Page.screencastFrameAck', {sessionId}).catch(() => {});
  });
  const scale = view.deviceScaleFactor ?? 1;
  await cdp.send('Page.startScreencast', {format: 'jpeg', quality: 82, maxWidth: Math.round(view.viewport.width * scale), maxHeight: Math.round(view.viewport.height * scale), everyNthFrame: 1});
  const query = new URLSearchParams({survey: '0', perf: 'loop', profile, time: String(args.time)});
  for (const [k, v] of new URLSearchParams(mode.query)) query.set(k, v);
  if (query.get('massing') === '1' && args.massingUrl) query.set('massingUrl', String(args.massingUrl));
  const loadBefore = load();
  const wallStart = Date.now() / 1000;
  const url = String(args.url);
  await page.goto(`${url}${url.includes('?') ? '&' : '?'}${query}`, {waitUntil: 'commit'});
  const samples = [];
  let skipped = null;
  while (Date.now() / 1000 - wallStart < seconds) {
    const t = Date.now() / 1000 - wallStart;
    if (args.skipAt && !skipped && t >= Number(args.skipAt)) {
      skipped = {at: +t.toFixed(2)};
      await page.mouse.click(view.viewport.width / 2, view.viewport.height / 2).catch(() => {});
    }
    const s = await page.evaluate(() => {
      const d = window.__viewer?.debug, perf = window.__perf?.snapshot?.();
      if (!d || !perf) return null;
      const tiles = {fetching: 0, building: 0, displayed: 0};
      for (const r of d.streaming?.manager?.records?.values() ?? []) {
        if (r.state === 'fetching') tiles.fetching++; else if (r.state === 'building') tiles.building++;
        if (r.displayed) tiles.displayed++;
      }
      const m = d.massing?.()?.stats?.(d.camera);
      const notice = document.getElementById('device-notice');
      return {tileMB: +((d.streaming?.manager?.totalBytes?.() ?? 0) / 1048576).toFixed(1), notice: Boolean(notice && !notice.hidden && notice.textContent.trim()),
        calls: perf.main.calls, triangles: perf.main.triangles, renderMs: perf.render_cpu_ms, frameP50: perf.frame.median_ms, frameP95: perf.frame.p95_ms,
        tiles, massingGpuMb: m?.resident?.gpuMb ?? null, intro: d.intro?.() ?? null,
        camera: {x: Math.round(d.camera.position.x), y: Math.round(d.camera.position.y), z: Math.round(d.camera.position.z)}};
    }).catch(() => null);
    if (s) samples.push({t: +t.toFixed(2), ...s});
    if (skipped && !skipped.endedAt && s?.intro?.phase === 'done') skipped.endedAt = +t.toFixed(2);
    await page.waitForTimeout(250);
  }
  const marks = await page.evaluate(() => Object.fromEntries(performance.getEntriesByType('mark').map(m => [m.name, Math.round(m.startTime)]))).catch(() => ({}));
  await cdp.send('Page.stopScreencast').catch(() => {});
  await context.close();
  const list = frames.map((f, i) => `file '${f.name}'\nduration ${Math.max(0.001, ((frames[i + 1]?.t ?? f.t + 0.04) - f.t)).toFixed(4)}`).join('\n')
    + (frames.length ? `\nfile '${frames.at(-1).name}'\n` : '');
  writeFileSync(join(dir, 'frames.txt'), list);
  const file = join(out, `${base}.mp4`);
  if (frames.length) execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(dir, 'frames.txt'),
    '-vf', 'fps=25,scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '26', file]);
  // Strip times are from the navigation (the screencast's clock and the wall clock agree to a few ms).
  for (const s of strip) {
    const f = [...frames].reverse().find(x => x.t - wallStart <= s);
    if (f) copyFileSync(join(dir, f.name), join(out, 'strip', `${base}-${s}s.jpg`));
  }
  rmSync(dir, {recursive: true, force: true});
  const first = requests[0]?.t ?? 0;
  const record = {profile, mode, seconds, throttleMbit: args.throttle ? Number(args.throttle) : null, loadBefore, loadAfter: load(), frames: frames.length,
    firstScreencastFrameS: frames.length ? +(frames[0].t - wallStart).toFixed(2) : null, marks, skipped,
    requests: requests.map(r => ({url: r.url.slice(0, 90), ms: Math.round((r.t - first) * 1000)})), samples};
  writeFileSync(join(out, `${base}.json`), JSON.stringify(record));
  console.log(`${base}: ${frames.length} frames, marks ${JSON.stringify(marks)}, load ${loadBefore} -> ${record.loadAfter}${skipped ? `, skip ${JSON.stringify(skipped)}` : ''}`);
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
