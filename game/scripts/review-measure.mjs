// Independent review measurement: counts WebGL draw calls and triangles with a prototype hook
// (not the viewer's own perf module), records long tasks and frame intervals during real input.
// Used for the review in docs/PERFORMANCE.md section 11.
// Usage: node game/scripts/review-measure.mjs <base url> <bundle> [bundle...] > result.json
import {launch} from './lib/browser.mjs';

const [base, ...bundles] = process.argv.slice(2);
const {instance} = await launch({});

const hook = () => {
  const g = (window.__gl = {calls: 0, tris: 0});
  const P = WebGL2RenderingContext.prototype;
  for (const n of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'drawRangeElements']) {
    const o = P[n];
    P[n] = function (...a) {
      g.calls++;
      const cnt = n === 'drawRangeElements' ? a[3] : n.startsWith('drawElements') ? a[1] : a[2];
      const ic = n.endsWith('Instanced') ? a[a.length - 1] : 1;
      g.tris += (cnt / 3) * ic;
      return o.apply(this, a);
    };
  }
  const ge = P.getExtension;
  P.getExtension = function (name) {
    const ext = ge.call(this, name);
    if (ext && name === 'WEBGL_multi_draw' && !ext.__hooked) {
      ext.__hooked = true;
      for (const n of ['multiDrawElementsWEBGL', 'multiDrawArraysWEBGL', 'multiDrawElementsInstancedWEBGL', 'multiDrawArraysInstancedWEBGL']) {
        const o = ext[n];
        ext[n] = function (...a) {
          g.calls++;
          g.multi = (g.multi ?? 0) + 1;
          return o.apply(this, a);
        };
      }
    }
    return ext;
  };
  window.__lt = [];
  new PerformanceObserver((l) => {
    for (const e of l.getEntries()) window.__lt.push([Math.round(e.startTime), Math.round(e.duration)]);
  }).observe({type: 'longtask', buffered: true});
  window.__frames = [];
  let last = performance.now();
  const tick = () => {
    const now = performance.now();
    window.__frames.push([now, now - last, g.calls, Math.round(g.tris)]);
    g.calls = 0;
    g.tris = 0;
    last = now;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

function summarise(frames) {
  const drawn = frames.filter((f) => f[2] > 0);
  const sort = (i, rows = drawn) => rows.map((f) => f[i]).sort((a, b) => a - b);
  const calls = sort(2), tris = sort(3), dt = sort(1, frames);
  const at = (a, q) => (a.length ? a[Math.min(a.length - 1, Math.floor(a.length * q))] : null);
  return {
    frames: frames.length, drawn: drawn.length,
    calls_med: at(calls, 0.5), calls_max: at(calls, 1),
    tris_med: at(tris, 0.5), tris_max: at(tris, 1),
    dt_med: +at(dt, 0.5)?.toFixed(1), dt_p95: +at(dt, 0.95)?.toFixed(1), dt_max: +at(dt, 1)?.toFixed(1),
  };
}

const out = {};
for (const bundle of bundles) {
  const context = await instance.newContext({viewport: {width: 1024, height: 700}, deviceScaleFactor: 2});
  const page = await context.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text().slice(0, 200)); });
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 200)));
  await page.addInitScript(hook);
  const t0 = Date.now();
  await page.goto(`${base}/?scene=/generated/${bundle}/scene.json`);
  await page.waitForFunction(() => performance.getEntriesByType('mark').some((m) => m.name === 'scene-ready'), null, {timeout: 180000});
  const wall = Date.now() - t0;
  const marks = await page.evaluate(() => Object.fromEntries(performance.getEntriesByType('mark').map((m) => [m.name, Math.round(m.startTime)])));
  const box = await page.locator('#viewport canvas').boundingBox();
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  const seg = async (name, fn) => {
    const start = await page.evaluate(() => performance.now());
    await fn();
    const {frames, lt} = await page.evaluate((s) => ({frames: window.__frames.filter((f) => f[0] > s), lt: window.__lt.filter((e) => e[0] > s && e[1] > 50)}), start);
    return {...summarise(frames), long_tasks: lt.map((e) => e[1])};
  };
  const result = {wall_ms: wall, marks, canvas: [box.width * 2, box.height * 2]};
  result.load_long_tasks = await page.evaluate((r) => window.__lt.filter((e) => e[0] <= r && e[1] > 50).map((e) => e[1]), marks['scene-ready']);
  await page.waitForTimeout(3000);
  await page.mouse.move(cx, cy);
  result.hold = await seg('hold', () => page.waitForTimeout(2000));
  result.orbit = await seg('orbit', async () => {
    await page.mouse.down();
    for (let i = 0; i < 120; i++) { await page.mouse.move(cx + i * 4 - 240, cy + Math.sin(i / 10) * 20); await page.waitForTimeout(16); }
    await page.mouse.up();
    await page.waitForTimeout(500);
  });
  result.dolly_in = await seg('dolly_in', async () => {
    for (let i = 0; i < 160; i++) { await page.mouse.wheel(0, -120); await page.waitForTimeout(25); }
    await page.waitForTimeout(1500);
  });
  result.low_orbit = await seg('low_orbit', async () => {
    await page.mouse.down();
    for (let i = 0; i < 180; i++) { await page.mouse.move(cx + i * 3 - 270, cy - Math.min(i, 60)); await page.waitForTimeout(16); }
    await page.mouse.up();
    await page.waitForTimeout(1000);
  });
  result.low_pan = await seg('low_pan', async () => {
    await page.mouse.down({button: 'right'});
    for (let i = 0; i < 200; i++) { await page.mouse.move(cx - i * 3 + 300, cy + (i % 40) - 20); await page.waitForTimeout(16); }
    await page.mouse.up({button: 'right'});
    await page.waitForTimeout(1500);
  });
  result.dolly_out = await seg('dolly_out', async () => {
    for (let i = 0; i < 160; i++) { await page.mouse.wheel(0, 120); await page.waitForTimeout(25); }
    await page.waitForTimeout(1500);
  });
  result.heap_mb = await page.evaluate(() => Math.round(performance.memory.usedJSHeapSize / 1e6));
  result.multi_draw = await page.evaluate(() => window.__gl.multi ?? 0);
  result.errors = errors.slice(0, 8);
  result.error_count = errors.length;
  out[bundle] = result;
  await context.close();
  console.error('done', bundle);
}
await instance.close();
console.log(JSON.stringify(out, null, 1));
