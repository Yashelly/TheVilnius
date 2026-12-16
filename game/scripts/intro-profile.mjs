// Frame-time profile of the opening sequence (docs/evidence/massing-draw/REPORT.md, "The ripple, tuning"): the render
// CPU time of every frame (perf.js sink), not 250 ms samples, for several modes, cold.
//
//   node game/scripts/intro-profile.mjs --url "<preview URL>" --out FILE.json [--profile high] [--seconds 9]
//     [--modes "today:;ripple:massing=1&intro=2&introForm=full&introShot=gediminas;flight:massing=1&flight=1"]
// A mode with flight=1 has no intro: once the page is playable it flies the camera from the ripple's close-up of
// --shot to the home view in 3.6 s (the same move as the sequence), to separate the cost of the move from the
// cost of the sequence. Writes per mode: render ms median / p90 / p99 over the frames from 1.5 s to the end, the
// count of frames over 16.7 ms, calls and triangles medians, and the load average.
import {writeFileSync} from 'node:fs';
import {loadavg} from 'node:os';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {profile: 'high', seconds: '9', out: 'intro-profile.json', shot: 'gediminas'});
const VIEWPORTS = {high: {viewport: {width: 1280, height: 800}, deviceScaleFactor: 1},
  low: {viewport: {width: 420, height: 746}, deviceScaleFactor: 1.5, isMobile: true, hasTouch: true}};
const view = VIEWPORTS[String(args.profile)];
const modes = String(args.modes ?? 'today:;ripple:massing=1&intro=2&introForm=full&introShot=gediminas;flight:massing=1&flight=1')
  .split(';').map(s => { const i = s.indexOf(':'); return {label: s.slice(0, i), query: s.slice(i + 1)}; });
const {instance} = await launch();
const out = [];
for (const mode of modes) {
  const context = await instance.newContext(view);
  const page = await context.newPage();
  await page.addInitScript(() => {
    window.__frames = [];
    const hook = () => {
      if (!window.__perf) return setTimeout(hook, 5);
      window.__perf.setSink({interval() {}, rendered(main, shadow, ms) { window.__frames.push([performance.now(), ms, main.calls, main.triangles]); }});
    };
    hook();
  });
  const q = new URLSearchParams({survey: '0', perf: 'loop', profile: String(args.profile), time: '13:00'});
  for (const [k, v] of new URLSearchParams(mode.query)) if (k !== 'flight') q.set(k, v);
  if (q.get('massing') === '1' && args.massingUrl) q.set('massingUrl', String(args.massingUrl));
  const loadBefore = +loadavg()[0].toFixed(2);
  await page.goto(`${args.url}?${q}`, {waitUntil: 'commit'});
  if (mode.query.includes('flight=1')) {
    await page.waitForFunction(() => performance.getEntriesByName('playable').length && window.__viewer?.debug?.streaming, null, {timeout: 60000});
    await page.evaluate(async shot => {
      const d = window.__viewer.debug, m = d.streaming.manager;
      const scene = await (await fetch(new URL(new URLSearchParams(location.search).get('scene') ?? '/generated/vilnius-tiles/scene.json', location.href))).json();
      const s = scene.experience.opening.shots.find(x => x.id === shot);
      const r = [...m.records.values()].find(r => r.entry?.bbox && !r.entry.parent && r.square);
      const [lo0, la0, lo1, la1] = r.entry.bbox, [x0, z0, x1, z1] = r.square;
      const p = ([lon, lat]) => ({x: x0 + (lon - lo0) / (lo1 - lo0) * (x1 - x0), z: z1 + (lat - la0) / (la1 - la0) * (z0 - z1)});
      const c = s.closeup, datum = scene.terrain?.datum_m ?? 0, e = p(c.eye), t = p(c.look_at);
      const before = {target: d.controls.target.clone(), position: d.camera.position.clone()};
      d.controls.moveTo({x: e.x, y: c.eye_m - datum, z: e.z}, {x: t.x, y: c.look_at_m - datum, z: t.z}, {instant: true});
      await new Promise(r => setTimeout(r, 300));
      d.controls.moveTo(before.position, before.target, {duration: 3.6});
    }, String(args.shot));
  }
  await page.waitForTimeout(Number(args.seconds) * 1000);
  const frames = await page.evaluate(() => window.__frames);
  await context.close();
  const run = frames.filter(f => f[0] > 1500).map(f => f[1]).sort((a, b) => a - b);
  const pick = q => run.length ? +run[Math.min(run.length - 1, Math.floor(q * run.length))].toFixed(2) : null;
  const med = (i) => { const v = frames.filter(f => f[0] > 1500).map(f => f[i]).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };
  const row = {mode: mode.label, frames: run.length, renderMs: {median: pick(0.5), p90: pick(0.9), p99: pick(0.99)}, over16: run.filter(v => v > 16.7).length,
    calls: med(2), trianglesM: med(3) ? +(med(3) / 1e6).toFixed(2) : null, loadBefore, loadAfter: +loadavg()[0].toFixed(2)};
  out.push(row);
  console.log(JSON.stringify(row));
}
writeFileSync(String(args.out), JSON.stringify(out, null, 1));
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
