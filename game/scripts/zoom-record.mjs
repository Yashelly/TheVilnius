// Zoom recording (docs/evidence/massing-draw/REPORT.md, follow-up 2): one continuous zoom from --from metres over a
// point to the camera's top distance, recorded as video, for one or more modes side by side.
//
//   node game/scripts/zoom-record.mjs --url "<preview URL>" --out DIR [--profile low] [--modes "today:;new:massing=1&haze=2"]
//     [--at 54.6812,25.2875] [--from 300] [--seconds 45] [--hold 4] [--settle 60] [--massing-url /massing/massing.json]
//
// Each mode is "label:query". The camera settles at --from metres (tiles and massing idle), then the distance grows
// exponentially to controls.maxDistance over --seconds (the rig's auto-tilt follows as in play). Writes
// DIR/<profile>-<label>.mp4 (DevTools screencast frames from the start of the zoom, assembled by the system
// ffmpeg at 25 fps), DIR/<profile>-side-by-side.mp4 (labelled) and
// DIR/<profile>-zoom.json (distance against time, settle times, load averages).
import {mkdirSync, rmSync, writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {loadavg} from 'node:os';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {out: 'zoom-record', profile: 'low', modes: 'today:;new:massing=1&haze=2',
  at: '54.6812,25.2875', from: '300', seconds: '45', hold: '4', settle: '60', time: '13:00'});
if (!args.url) { console.error('--url is required'); process.exit(2); }
const out = resolve(String(args.out));
mkdirSync(out, {recursive: true});
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};
const profile = String(args.profile), view = VIEWPORTS[profile] ?? VIEWPORTS.high;
const [lat, lon] = String(args.at).split(',').map(Number);
const modes = String(args.modes).split(';').map(spec => { const i = spec.indexOf(':'); return {label: spec.slice(0, i), query: spec.slice(i + 1)}; });
const load = () => +loadavg()[0].toFixed(2);

const {instance} = await launch();
const record = {profile, at: [lat, lon], from: Number(args.from), seconds: Number(args.seconds), modes: []};
for (const mode of modes) {
  const dir = join(out, `.frames-${mode.label}`);
  rmSync(dir, {recursive: true, force: true});
  mkdirSync(dir, {recursive: true});
  const context = await instance.newContext(view);
  const opened = Date.now();
  const page = await context.newPage();
  const query = new URLSearchParams({survey: '0', perf: 'loop', profile, time: String(args.time)});
  for (const [k, v] of new URLSearchParams(mode.query)) query.set(k, v);
  if (query.get('massing') === '1' && args.massingUrl) query.set('massingUrl', String(args.massingUrl));
  const url = String(args.url);
  await page.goto(`${url}${url.includes('?') ? '&' : '?'}${query}`);
  await page.waitForFunction(() => window.__viewer?.debug?.streaming?.manager, null, {timeout: 180000});
  if (query.get('massing') === '1') await page.waitForFunction(() => window.__viewer.debug.massing?.(), null, {timeout: 60000});
  await page.evaluate(() => document.querySelectorAll('.onboarding, [class*=goal], [class*=notice]').forEach(e => e.style.display = 'none'));
  await page.evaluate(([lat, lon, distance]) => {
    const d = window.__viewer.debug, m = d.streaming.manager;
    const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
    const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
    d.controls.flyTo({target: {x: x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z: z1 + (lat - la0) / (la1 - la0) * (z0 - z1)}, distance}, {duration: 1});
  }, [lat, lon, Number(args.from)]);
  const settleStart = Date.now();
  let idleSince = null;
  while (Date.now() - settleStart < Number(args.settle) * 1000) {
    const busy = await page.evaluate(() => {
      const d = window.__viewer.debug, s = d.massing?.()?.stats();
      return [...d.streaming.manager.records.values()].some(r => r.state === 'fetching' || r.state === 'building') || Boolean(s && (s.queued || s.inFlight));
    });
    if (!busy && Date.now() - settleStart > 3000) { idleSince ??= Date.now(); if (Date.now() - idleSince > 3000) break; } else idleSince = null;
    await page.waitForTimeout(500);
  }
  const settledMs = Date.now() - settleStart;
  await page.waitForTimeout(1500);
  const start = (Date.now() - opened) / 1000, loadBefore = load();
  // Frames: the DevTools screencast, each frame acknowledged and written with its timestamp.
  const cdp = await context.newCDPSession(page), frames = [];
  cdp.on('Page.screencastFrame', ({data, metadata, sessionId}) => {
    const name = `f${String(frames.length).padStart(5, '0')}.jpg`;
    writeFileSync(join(dir, name), Buffer.from(data, 'base64'));
    frames.push({name, t: metadata.timestamp});
    cdp.send('Page.screencastFrameAck', {sessionId}).catch(() => {});
  });
  const scale = view.deviceScaleFactor ?? 1;
  await cdp.send('Page.startScreencast', {format: 'jpeg', quality: 80, maxWidth: Math.round(view.viewport.width * scale), maxHeight: Math.round(view.viewport.height * scale), everyNthFrame: 1});
  // The zoom: distance from --from to the rig's maximum, exponential in time, set every frame.
  const samples = await page.evaluate(([from, seconds]) => new Promise(done => {
    const c = window.__viewer.debug.controls, to = c.maxDistance, t0 = performance.now(), samples = [];
    const step = now => {
      const t = Math.min(1, (now - t0) / (seconds * 1000)), distance = from * Math.pow(to / from, t);
      c.flyTo({distance}, {instant: true});
      if (samples.length === 0 || now - samples.at(-1).ms - t0 > 500) samples.push({ms: Math.round(now - t0), distance: Math.round(distance)});
      if (t < 1) requestAnimationFrame(step); else done(samples);
    };
    requestAnimationFrame(step);
  }), [Number(args.from), Number(args.seconds)]);
  await page.waitForTimeout(Number(args.hold) * 1000);
  await cdp.send('Page.stopScreencast').catch(() => {});
  await context.close();
  // Each frame lasts until the next one (the screencast sends frames only when the page changes).
  const list = frames.map((f, i) => `file '${f.name}'\nduration ${Math.max(0.001, ((frames[i + 1]?.t ?? f.t + 0.04) - f.t)).toFixed(4)}`).join('\n')
    + (frames.length ? `\nfile '${frames.at(-1).name}'\n` : '');
  writeFileSync(join(dir, 'frames.txt'), list);
  const file = join(out, `${profile}-${mode.label}.mp4`);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(dir, 'frames.txt'),
    '-vf', 'fps=25,scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '24', file]);
  const seconds = frames.length > 1 ? frames.at(-1).t - frames[0].t : 0;
  rmSync(dir, {recursive: true, force: true});
  record.modes.push({...mode, file, frames: frames.length, frameRate: +(frames.length / Math.max(1e-6, seconds)).toFixed(1), settledMs, startSeconds: start, loadBefore, loadAfter: load(), maxDistance: samples.at(-1)?.distance, samples});
  console.log(`${profile} ${mode.label}: settled in ${settledMs} ms, zoom to ${samples.at(-1)?.distance} m, load ${loadBefore} -> ${load()}`);
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);

// Side by side, each column labelled (the label is a PNG from PIL overlaid: the system ffmpeg may lack drawtext).
// Kept at most 1920 px wide; the single-mode files are removed afterwards.
const sideBySide = join(out, `${profile}-side-by-side.mp4`);
stack(record.modes.map(m => ({file: m.file, label: m.label})), sideBySide, out);
for (const m of record.modes) rmSync(m.file, {force: true});
record.sideBySide = sideBySide;
writeFileSync(join(out, `${profile}-zoom.json`), JSON.stringify(record, null, 1));
console.log(sideBySide);
process.exit(0);

function stack(columns, target, dir) {
  const inputs = [], filters = [];
  columns.forEach((c, i) => {
    const png = join(dir, `.label-${i}.png`);
    execFileSync('python3', ['-c', `import sys
from PIL import Image, ImageDraw, ImageFont
f = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 30)
t = sys.argv[1]; w = int(f.getlength(t)) + 24
im = Image.new('RGBA', (w, 48), (0, 0, 0, 150)); ImageDraw.Draw(im).text((12, 7), t, font=f, fill='white'); im.save(sys.argv[2])`, c.label, png]);
    inputs.push('-i', c.file, '-i', png);
    filters.push(`[${2 * i}:v][${2 * i + 1}:v]overlay=12:12[v${i}]`);
  });
  filters.push(`${columns.map((_, i) => `[v${i}]`).join('')}hstack=inputs=${columns.length},scale='min(1920,iw)':-2[out]`);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...inputs, '-filter_complex', filters.join(';'), '-map', '[out]',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '30', '-preset', 'slow', '-shortest', target]);
  columns.forEach((_, i) => rmSync(join(dir, `.label-${i}.png`), {force: true}));
}
