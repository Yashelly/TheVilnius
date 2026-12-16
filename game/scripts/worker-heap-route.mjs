// REPORT.md section 20.
// Traffic worker heap and allocation while the camera moves (phone page, low): the old town, the skyscrapers on the
// right bank, then Užupis and Paupys, by camera flights, as on the iPhone walk that was killed. Records the worker's
// used heap every 150 ms with the flight phase, the main thread's target time and the shown traffic time, and the
// worker's allocation rate (sampling, collected objects included) for the home view and for the route.
// Usage: node game/scripts/worker-heap-route.mjs <url> <out.json> [laps=2] [homeSeconds=20]
import {writeFileSync} from 'node:fs';
import {launch} from './lib/browser.mjs';
const [url, out, laps = '2', homeSeconds = '20'] = process.argv.slice(2);
const {instance} = await launch({});
const ctx = await instance.newContext({viewport: {width: 393, height: 852}, deviceScaleFactor: 3, isMobile: true, hasTouch: true});
const page = await ctx.newPage();
const cdp = await ctx.newCDPSession(page);
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(url + (url.includes('?') ? '&' : '?') + 'profile=low&survey=0&perf=1' + (process.env.EXTRA ?? ''));
await page.waitForFunction(() => window.__viewer?.debug?.traffic?.snapshot?.().length > 0, null, {timeout: 240000});
await page.waitForTimeout(8000);
let id = 1; const pending = new Map();
cdp.on('Target.receivedMessageFromTarget', ({message}) => { const m = JSON.parse(message); pending.get(m.id)?.(m.result ?? m.error); pending.delete(m.id); });
const call = (sessionId, method, params = {}) => new Promise(r => { const i = id++; pending.set(i, r); cdp.send('Target.sendMessageToTarget', {sessionId, message: JSON.stringify({id: i, method, params})}); });
const {targetInfos} = await cdp.send('Target.getTargets');
const worker = targetInfos.find(t => t.type === 'worker' && /traffic-worker/.test(t.url));
const {sessionId} = await cdp.send('Target.attachToTarget', {targetId: worker.targetId, flatten: false});
await call(sessionId, 'HeapProfiler.enable');
await call(sessionId, 'HeapProfiler.collectGarbage');
const t0 = Date.now();
let phase = 'home';
const samples = [];
const timer = setInterval(async () => {
  const t = Date.now() - t0, p = phase;
  const h = await call(sessionId, 'Runtime.getHeapUsage');
  const clock = await page.evaluate(() => { const tr = window.__viewer.debug.traffic; return {shown: tr.displayTime?.() ?? null}; }).catch(() => ({}));
  if (h?.usedSize != null) samples.push({t, phase: p, mb: +(h.usedSize / 1048576).toFixed(1), total: +(h.totalSize / 1048576).toFixed(1), ...clock});
}, 150);
const opts = {samplingInterval: 16384, includeObjectsCollectedByMajorGC: true, includeObjectsCollectedByMinorGC: true};
function summarize(profile, seconds) {
  const self = new Map(); let total = 0;
  (function walk(n) { const f = n.callFrame, k = (f.functionName || '(anon)') + ' ' + f.url.split('/').pop().replace(/-[A-Za-z0-9_]{8}\.js/, '.js') + ':' + (f.lineNumber + 1);
    total += n.selfSize; self.set(k, (self.get(k) ?? 0) + n.selfSize); n.children.forEach(walk); })(profile.head);
  return {mbPerSecond: +(total / 1048576 / seconds).toFixed(1),
    top: [...self].sort((a, b) => b[1] - a[1]).slice(0, 20).map(([k, v]) => [(v / 1048576 / seconds).toFixed(2), k])};
}
// Home view, still camera.
await call(sessionId, 'HeapProfiler.startSampling', opts);
await page.waitForTimeout(+homeSeconds * 1000);
const home = summarize((await call(sessionId, 'HeapProfiler.stopSampling')).profile, +homeSeconds);
// lon/lat -> world from the loaded tiles' bboxes and boxes (as the tile session's route.mjs).
const fit = await page.evaluate(() => {
  const rs = window.__viewer.debug.streaming.manager.loaded().filter(r => !r.entry.parent && r.entry.bbox);
  const pts = rs.map(r => { const c = r.defaultBox.getCenter(new window.__viewer.debug.THREE.Vector3());
    const [w, s, e, n] = r.entry.bbox; return {lon: (w + e) / 2, lat: (s + n) / 2, x: c.x, z: c.z}; });
  const lin = (xs, ys) => { const n = xs.length, mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
    let num = 0, den = 0; for (let i = 0; i < n; i++) { num += (xs[i] - mx) * (ys[i] - my); den += (xs[i] - mx) ** 2; }
    const k = num / den; return [k, my - k * mx]; };
  return {x: lin(pts.map(p => p.lon), pts.map(p => p.x)), z: lin(pts.map(p => p.lat), pts.map(p => p.z)), n: pts.length};
});
const world = ([lon, lat]) => ({x: fit.x[0] * lon + fit.x[1], z: fit.z[0] * lat + fit.z[1]});
const route = [
  ['old town', [25.2870, 54.6820]], ['cathedral', [25.2880, 54.6858]], ['skyscrapers', [25.2790, 54.6935]],
  ['skyscrapers north', [25.2805, 54.6975]], ['old town south', [25.2895, 54.6780]], ['uzupis west', [25.2945, 54.6810]],
  ['uzupis east', [25.3010, 54.6825]], ['paupys west', [25.2950, 54.6770]], ['paupys east', [25.3060, 54.6765]],
  ['paupys centre', [25.3000, 54.6772]],
];
const routeStart = Date.now();
await call(sessionId, 'HeapProfiler.startSampling', opts);
for (let lap = 0; lap < +laps; lap++) {
  for (const [name, ll] of route) {
    phase = `${lap}:${name}`;
    const w = world(ll);
    await page.evaluate(w => window.__viewer.camera.flyTo({target: {x: w.x, z: w.z}}), w);
    await page.waitForTimeout(5000);
  }
}
const routeSeconds = (Date.now() - routeStart) / 1000;
const moving = summarize((await call(sessionId, 'HeapProfiler.stopSampling')).profile, routeSeconds);
phase = 'after';
await page.waitForTimeout(3000);
clearInterval(timer);
const homeHeap = samples.filter(s => s.phase === 'home').map(s => s.mb);
const routeHeap = samples.filter(s => s.phase !== 'home' && s.phase !== 'after');
const peak = routeHeap.reduce((a, s) => s.mb > a.mb ? s : a, {mb: 0});
const summary = {fit_points: fit.n, home: {mbPerSecond: home.mbPerSecond, heapMin: Math.min(...homeHeap), heapMax: Math.max(...homeHeap)},
  route: {seconds: routeSeconds, mbPerSecond: moving.mbPerSecond, heapMin: Math.min(...routeHeap.map(s => s.mb)), peak},
  errors};
console.log(JSON.stringify(summary, null, 1));
console.log('home top:'); for (const [v, k] of home.top.slice(0, 12)) console.log('  ' + v.padStart(6) + ' MB/s ' + k);
console.log('route top:'); for (const [v, k] of moving.top.slice(0, 12)) console.log('  ' + v.padStart(6) + ' MB/s ' + k);
writeFileSync(out, JSON.stringify({summary, home, moving, samples}, null, 1));
await instance.close();
