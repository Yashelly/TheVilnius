// Soak walk on the phone page (low): the old town -> skyscrapers -> Uzupis -> Paupys route of wroute.mjs, looped for
// --minutes, no forced GC and no sampling. Every 5 s: the traffic worker's used heap, the page's used heap, the
// main-thread ms per road tick spent in road traffic and in scheduled transit (debug.traffic.cost(), ?perf=1), the
// frame interval, lane cars and drawn cars. Prints a per-minute table.
// Usage: node game/scripts/soak-traffic-cost.mjs <url> <out.json> [minutes=12] (REPORT.md section 30)
import {writeFileSync} from 'node:fs';
import {launch} from './lib/browser.mjs';
const [url, out, minutes = '12'] = process.argv.slice(2);
const {instance} = await launch({});
const ctx = await instance.newContext({viewport: {width: 393, height: 852}, deviceScaleFactor: 3, isMobile: true, hasTouch: true});
const page = await ctx.newPage();
const cdp = await ctx.newCDPSession(page);
const errors = [];
page.on('pageerror', e => errors.push(String(e).slice(0, 200)));
await page.goto(url + (url.includes('?') ? '&' : '?') + 'profile=low&survey=0&perf=1');
await page.waitForFunction(() => window.__viewer?.debug?.traffic?.snapshot?.().length > 0, null, {timeout: 240000});
await page.waitForTimeout(5000);
let id = 1; const pending = new Map();
cdp.on('Target.receivedMessageFromTarget', ({message}) => { const m = JSON.parse(message); pending.get(m.id)?.(m.result ?? m.error); pending.delete(m.id); });
const call = (sessionId, method, params = {}) => new Promise(r => { const i = id++; pending.set(i, r); cdp.send('Target.sendMessageToTarget', {sessionId, message: JSON.stringify({id: i, method, params})}); });
const {targetInfos} = await cdp.send('Target.getTargets');
const worker = targetInfos.find(t => t.type === 'worker' && /traffic-worker/.test(t.url));
const {sessionId} = await cdp.send('Target.attachToTarget', {targetId: worker.targetId, flatten: false});
await cdp.send('Runtime.enable');
// Frame intervals in the page.
await page.evaluate(() => { window.__frames = []; const step = t => { window.__frames.push(t); requestAnimationFrame(step); }; requestAnimationFrame(step); });
const fit = await page.evaluate(() => {
  const rs = window.__viewer.debug.streaming.manager.loaded().filter(r => !r.entry.parent && r.entry.bbox);
  const pts = rs.map(r => { const c = r.defaultBox.getCenter(new window.__viewer.debug.THREE.Vector3());
    const [w, s, e, n] = r.entry.bbox; return {lon: (w + e) / 2, lat: (s + n) / 2, x: c.x, z: c.z}; });
  const lin = (xs, ys) => { const n = xs.length, mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
    let num = 0, den = 0; for (let i = 0; i < n; i++) { num += (xs[i] - mx) * (ys[i] - my); den += (xs[i] - mx) ** 2; }
    const k = num / den; return [k, my - k * mx]; };
  return {x: lin(pts.map(p => p.lon), pts.map(p => p.x)), z: lin(pts.map(p => p.lat), pts.map(p => p.z))};
});
const world = ([lon, lat]) => ({x: fit.x[0] * lon + fit.x[1], z: fit.z[0] * lat + fit.z[1]});
const route = [
  ['old town', [25.2870, 54.6820]], ['cathedral', [25.2880, 54.6858]], ['skyscrapers', [25.2790, 54.6935]],
  ['skyscrapers north', [25.2805, 54.6975]], ['old town south', [25.2895, 54.6780]], ['uzupis west', [25.2945, 54.6810]],
  ['uzupis east', [25.3010, 54.6825]], ['paupys west', [25.2950, 54.6770]], ['paupys east', [25.3060, 54.6765]],
  ['paupys centre', [25.3000, 54.6772]],
];
const t0 = Date.now(), samples = [];
let last = await page.evaluate(() => window.__viewer.debug.traffic.cost());
let stop = false;
const sampler = (async () => {
  while (!stop) {
    await new Promise(r => setTimeout(r, 5000));
    const h = await call(sessionId, 'Runtime.getHeapUsage');
    const m = await cdp.send('Runtime.getHeapUsage');
    const s = await page.evaluate(() => {
      const d = window.__viewer.debug, f = window.__frames.splice(0), gaps = f.slice(1).map((t, i) => t - f[i]).sort((a, b) => a - b);
      return {cost: d.traffic.cost(), drawn: d.traffic.snapshot().length, lane: d.traffic.simulation?.frames?.carsAt ? null : null,
        frameMedian: gaps[gaps.length >> 1] ?? null, frameP95: gaps[Math.floor(gaps.length * .95)] ?? null};
    });
    const dt = s.cost.ticks - last.ticks;
    samples.push({t: (Date.now() - t0) / 1000, workerMb: +(h.usedSize / 1048576).toFixed(1), pageMb: +(m.usedSize / 1048576).toFixed(1),
      trafficMs: dt ? +((s.cost.trafficMs - last.trafficMs) / dt).toFixed(2) : null, transitMs: dt ? +((s.cost.transitMs - last.transitMs) / dt).toFixed(2) : null,
      ticks: dt, drawn: s.drawn, frameMedian: s.frameMedian && +s.frameMedian.toFixed(1), frameP95: s.frameP95 && +s.frameP95.toFixed(1)});
    last = s.cost;
  }
})();
let lap = 0;
while (Date.now() - t0 < +minutes * 60000) {
  for (const [, ll] of route) {
    const w = world(ll);
    await page.evaluate(w => window.__viewer.camera.flyTo({target: {x: w.x, z: w.z}}), w);
    await page.waitForTimeout(5000);
    if (Date.now() - t0 >= +minutes * 60000) break;
  }
  lap++;
}
stop = true;
await sampler;
const perMinute = [];
for (let m = 0; m < +minutes; m++) {
  const ss = samples.filter(s => s.t >= m * 60 && s.t < (m + 1) * 60);
  if (!ss.length) continue;
  const avg = k => +(ss.reduce((a, s) => a + (s[k] ?? 0), 0) / ss.length).toFixed(2);
  perMinute.push({minute: m + 1, trafficMs: avg('trafficMs'), transitMs: avg('transitMs'), drawn: Math.round(avg('drawn')),
    workerMb: [Math.min(...ss.map(s => s.workerMb)), Math.max(...ss.map(s => s.workerMb))],
    pageMb: [Math.min(...ss.map(s => s.pageMb)), Math.max(...ss.map(s => s.pageMb))], frameMedian: avg('frameMedian'), frameP95: avg('frameP95')});
}
console.log(JSON.stringify({laps: lap, errors}));
for (const r of perMinute) console.log(JSON.stringify(r));
writeFileSync(out, JSON.stringify({perMinute, samples, errors}, null, 1));
await instance.close();
