// Fly-through from far above a version 3 bundle down to street level (docs/PERFORMANCE.md 3.1 acceptance:
// "no visible pop"). Records every frame, the per-frame mean absolute difference to the previous frame and
// the HLOD nodes on screen, and reports frames whose difference stands out from the local motion.
//   node scripts/hlod-flythrough.mjs --dist <built viewer> --bundle <v3 bundle dir> [--out dir] [--frames 300]
//     [--from 5000] [--to 2] [--tile c,r] [--query "&trees=impostor"] [--hold 6]
// With --hold k the camera stops at every step and k frames are taken about 60 ms apart: at a fixed camera the
// picture may only change by the HLOD cross-fade, so a pop shows as one large jump between consecutive
// frames instead of several small ones.
import {createServer} from 'node:http';
import {createReadStream, existsSync, statSync} from 'node:fs';
import {mkdir, writeFile} from 'node:fs/promises';
import {basename, extname, join, resolve} from 'node:path';
import {PNG} from 'pngjs';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {frames: '300', from: '5000', to: '2', out: 'output/playwright/hlod-flythrough', query: ''});
const dist = resolve(args.dist), bundle = resolve(args.bundle), out = resolve(args.out);
await mkdir(out, {recursive: true});
const types = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml'};
const server = createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, 'http://x').pathname);
  const prefix = `/generated/${basename(bundle)}/`;
  const file = path.startsWith(prefix) ? join(bundle, path.slice(prefix.length)) : join(dist, path === '/' ? 'index.html' : path);
  if (!existsSync(file) || !statSync(file).isFile()) { response.writeHead(404); response.end(); return; }
  response.writeHead(200, {'content-type': types[extname(file)] ?? 'application/octet-stream'});
  createReadStream(file).pipe(response);
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const base = `http://127.0.0.1:${server.address().port}/`;
const {instance} = await launch({gpu: args.gpu ?? 'metal'});
const errors = [];
const frames = [];
try {
  const page = await instance.newPage({viewport: {width: 1024, height: 768}, deviceScaleFactor: 1});
  page.on('pageerror', e => errors.push(e.message));
  // ?shots=1 (frozen clock) would make fades instant; keep them, slowed down so the held frames see them.
  if (args.fade) await page.addInitScript(seconds => { globalThis.__hlodFadeSeconds = seconds; }, Number(args.fade));
  await page.goto(`${base}?scene=/generated/${basename(bundle)}/scene.json&perf=1${args.query}`);
  await page.waitForFunction(() => window.__viewer?.debug, null, {timeout: 300000});
  // Target: the centre of the given leaf tile, or of the leaf with the most buildings.
  await page.evaluate(([tile]) => {
    const {streaming} = window.__viewer.debug;
    const leaves = [...streaming.manager.records.values()].filter(r => !r.entry.parent);
    const pick = tile ? leaves.find(r => r.key === tile) : leaves.sort((a, b) => (b.entry.counts?.buildings ?? 0) - (a.entry.counts?.buildings ?? 0))[0];
    const [x0, z0, x1, z1] = pick.square;
    window.__fly = {x: (x0 + x1) / 2, z: (z0 + z1) / 2, key: pick.key};
  }, [args.tile]);
  const count = Number(args.frames), from = Number(args.from), to = Number(args.to);
  let previous = null;
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    const state = await page.evaluate(async ([t, from, to]) => {
      const {camera, controls, streaming, render} = window.__viewer.debug;
      const {x, z} = window.__fly;
      const ground = streaming.model.elevation(x, z);
      const distance = from * (to / from) ** t;
      const pitch = (60 - 55 * t) * Math.PI / 180, yaw = 0.6;
      controls.target.set(x, ground + Math.min(distance * 0.2, 2), z);
      camera.position.set(x + Math.cos(pitch) * Math.sin(yaw) * distance, ground + Math.max(1.7, Math.sin(pitch) * distance), z + Math.cos(pitch) * Math.cos(yaw) * distance);
      controls.update();
      render();
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const records = [...streaming.manager.records.values()];
      return {distance, shown: records.filter(r => r.displayed).map(r => r.key).sort(), fading: streaming.animating()};
    }, [t, from, to]);
    let png = PNG.sync.read(await page.locator('#viewport canvas').screenshot());
    if (args.hold) {
      const shots = [png];
      for (let k = 1; k < Number(args.hold); k++) {
        const log = await page.evaluate(() => new Promise(r => setTimeout(() => { window.__viewer.debug.render(); requestAnimationFrame(() => requestAnimationFrame(() => r(
          [...window.__viewer.debug.streaming.manager.records.values()].filter(rec => rec.result?.group?.visible).map(rec => rec.key + ':' + rec.fade?.value.x.toFixed(2) + (rec.displayed ? '' : 'out')).join(' ')))); }, 60)));
        (state.holdLog ??= []).push(log);
        shots.push(PNG.sync.read(await page.locator('#viewport canvas').screenshot()));
      }
      const delta = (a, b) => { let d = 0; for (let k = 0; k < a.data.length; k += 4) d += Math.abs(a.data[k] - b.data[k]) + Math.abs(a.data[k + 1] - b.data[k + 1]) + Math.abs(a.data[k + 2] - b.data[k + 2]); return d / (a.data.length / 4 * 3); };
      const steps = shots.slice(1).map((shot, k) => delta(shots[k], shot));
      if (String(args.keepAt ?? '').split(',').includes(String(i))) {
        console.error(i, JSON.stringify(state.holdLog));
        for (const [k, shot] of shots.entries()) await writeFile(join(out, `hold-${i}-${k}.png`), PNG.sync.write(shot));
        state.keys = state.shown;
      }
      state.holdTotal = delta(shots[0], shots.at(-1));
      state.holdSteps = steps;
      state.holdMaxStep = Math.max(0, ...steps);
      png = shots.at(-1);
    }
    let diff = 0;
    if (previous) {
      for (let k = 0; k < png.data.length; k += 4) diff += Math.abs(png.data[k] - previous.data[k]) + Math.abs(png.data[k + 1] - previous.data[k + 1]) + Math.abs(png.data[k + 2] - previous.data[k + 2]);
      diff /= png.data.length / 4 * 3;
    }
    if (args.keep) await writeFile(join(out, `frame-${String(i).padStart(4, '0')}.png`), PNG.sync.write(png));
    frames.push({i, distance: state.distance, diff, holdTotal: state.holdTotal, holdMaxStep: state.holdMaxStep, holdSteps: state.holdSteps, shown: state.shown.length, levels: [...new Set(state.shown.map(k => k.startsWith('L') ? Number(k.slice(1, k.indexOf(':'))) : 0))].sort(), fading: state.fading,
      changed: previous ? state.shown.join() !== frames.at(-1)?.keys : false, keys: state.shown.join()});
    previous = png;
  }
} finally {
  await instance.close();
  server.close();
}
// A frame pops when its difference exceeds 2.5x the median of its 9 neighbours (camera motion alone changes
// slowly from frame to frame) and 1/255 in absolute terms.
const spikes = frames.filter((f, i) => {
  if (!i) return false;
  const near = frames.slice(Math.max(1, i - 4), i + 5).filter(g => g !== f).map(g => g.diff).sort((a, b) => a - b);
  const median = near[Math.floor(near.length / 2)] ?? 0;
  return f.diff > 2.5 * median && f.diff > 1;
}).map(({i, distance, diff, levels, changed, fading}) => ({i, distance: Math.round(distance), diff: +diff.toFixed(2), levels, changed, fading}));
// With --hold: a pop is a change at a fixed camera that happens in a single frame step (that step carries
// more than 80% of the summed steps) while it is visible at all (mean above 0.2/255). A dithered cross-fade
// spreads over two or more steps (its intermediate frames differ from both ends).
const sum = f => (f.holdSteps ?? []).reduce((a, b) => a + b, 0);
const pops = frames.filter(f => f.holdTotal > 0.2 && f.holdMaxStep > 0.8 * sum(f))
  .map(({i, distance, holdTotal, holdMaxStep, levels}) => ({i, distance: Math.round(distance), holdTotal: +holdTotal.toFixed(3), holdMaxStep: +holdMaxStep.toFixed(3), levels}));
const report = {bundle, frames: frames.length, errors, spikes, pops,
  heldChanges: frames.filter(f => f.holdTotal > 0.2).map(({i, distance, holdTotal, holdSteps}) => ({i, distance: Math.round(distance), holdTotal: +holdTotal.toFixed(3), steps: holdSteps.map(v => +v.toFixed(3))})), transitions: frames.filter(f => f.changed).length,
  maxDiff: Math.max(...frames.map(f => f.diff)), series: frames.map(({i, distance, diff, levels, fading}) => ({i, distance: Math.round(distance), diff: +diff.toFixed(2), levels, fading}))};
await writeFile(join(out, 'summary.json'), JSON.stringify(report, null, 1));
console.log(JSON.stringify({frames: report.frames, transitions: report.transitions, spikes: report.spikes, pops: report.pops, heldChanges: report.heldChanges.length, errors}, null, 1));
