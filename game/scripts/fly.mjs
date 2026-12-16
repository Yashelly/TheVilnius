// Streaming check (docs/PERFORMANCE.md 2.4): open the viewer with perf instruments, wait for the first view,
// then fly a straight line across the scene bbox and back at a fixed speed and height, and report main-thread
// long tasks after the complete frame, the load milestones (game/src/perf.js) and the tile memory estimate.
// Usage: node game/scripts/fly.mjs --url <preview url> [--speed 50] [--height 60] [--margin 100]
//        [--budget-mb 1024] [--return] [--hide-vegetation] [--warm] [--width 1024 --height-px 768 --dpr 1] [--gpu metal] [--out file.json]
import {writeFileSync} from 'node:fs';
import {gpuInfo, launch, parseArgs, watchConsole, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {speed: '50', height: '60', margin: '100', width: '1024',
  heightPx: '768', dpr: '1', gpu: 'metal', browser: 'chrome', timeout: '600'});
if (!opts.url) throw new Error('--url is required');

const {instance, launch: launchInfo} = await launch(opts);
try {
  const context = await instance.newContext({viewport: {width: +opts.width, height: +opts.heightPx}, deviceScaleFactor: +opts.dpr});
  const page = await context.newPage();
  const consoleMessages = watchConsole(page);
  await page.addInitScript(() => {
    window.__longTasks = [];
    new PerformanceObserver(list => {
      for (const entry of list.getEntries()) window.__longTasks.push({start: entry.startTime, duration: entry.duration});
    }).observe({type: 'longtask', buffered: true});
  });
  const params = {perf: '1'};
  if (opts.budgetMb) params.tileBudgetMb = String(opts.budgetMb);
  const started = Date.now();
  await page.goto(withParams(opts.url, params), {waitUntil: 'load'});
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.debug, null, {timeout: +opts.timeout * 1000, polling: 100});
  if (opts.warm) {
    // Second load from the HTTP cache: time to first interactive frame with a warm cache.
    await page.evaluate(() => window.__sceneReady);
    await page.reload({waitUntil: 'load'});
    await page.waitForFunction(() => window.__sceneReady && window.__viewer?.debug, null, {timeout: +opts.timeout * 1000, polling: 100});
  }
  await page.evaluate(() => window.__sceneReady);
  if (opts.hideVegetation) await page.evaluate(() => document.getElementById('show-vegetation').click());
  const result = await page.evaluate(async ({speed, height, margin, back}) => {
    const {camera, controls, streaming, render} = window.__viewer.debug;
    const markAt = name => performance.getEntriesByName(name, 'mark')[0]?.startTime ?? null;
    // 'complete-frame' was named 'first-frame' before 2026-12-05; long tasks are counted after it, as before.
    const firstPaint = markAt('first-frame'), playable = markAt('playable'), complete = markAt('complete-frame');
    const ready = markAt('scene-ready');
    const model = streaming.model;
    const half = [model.width / 2 - margin, model.depth / 2 - margin];
    // Diagonal from the north-west corner to the south-east corner of the bbox (world frame, centred).
    const legs = [[[-half[0], -half[1]], [half[0], half[1]]]];
    if (back) legs.push([[half[0], half[1]], [-half[0], -half[1]]]);
    controls.enabled = false;
    const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
    const samples = [];
    let peakBytes = 0, peakLoaded = 0;
    const flyStart = performance.now();
    for (const [[x0, z0], [x1, z1]] of legs) {
      const length = Math.hypot(x1 - x0, z1 - z0);
      const seconds = length / speed;
      const dx = (x1 - x0) / length, dz = (z1 - z0) / length;
      const start = performance.now();
      for (;;) {
        const t = Math.min(1, (performance.now() - start) / (seconds * 1000));
        const x = x0 + (x1 - x0) * t, z = z0 + (z1 - z0) * t;
        const ground = model.elevation(x, z);
        camera.position.set(x, ground + height, z);
        controls.target.set(x + dx * 200, model.elevation(x + dx * 200, z + dz * 200) + 2, z + dz * 200);
        camera.lookAt(controls.target);
        render();
        await frame();
        const stats = streaming.stats();
        peakBytes = Math.max(peakBytes, stats.bytes);
        peakLoaded = Math.max(peakLoaded, stats.loaded);
        if (samples.length < 100000 && (samples.length === 0 || performance.now() - samples.at(-1).t > 1000))
          samples.push({t: performance.now(), x: Math.round(x), z: Math.round(z), ...stats});
        if (t >= 1) break;
      }
    }
    const flyEnd = performance.now();
    await streaming.ready();
    const after = window.__longTasks.filter(task => task.start > (complete ?? 0));
    const during = window.__longTasks.filter(task => task.start >= flyStart && task.start <= flyEnd);
    const round = value => Math.round(value);
    return {
      first_frame_ms: round(firstPaint), playable_ms: round(playable), complete_frame_ms: round(complete), scene_ready_ms: round(ready),
      fly_seconds: Math.round((flyEnd - flyStart) / 100) / 10,
      long_tasks_after_complete_frame: {count: after.length, max_ms: round(Math.max(0, ...after.map(t => t.duration))),
        over_50: after.filter(t => t.duration > 50).length},
      long_tasks_during_fly: {count: during.length, max_ms: round(Math.max(0, ...during.map(t => t.duration))),
        over_50: during.filter(t => t.duration > 50).length, durations: during.map(t => round(t.duration))},
      tiles: {...streaming.stats(), peak_bytes: peakBytes, peak_loaded: peakLoaded},
      samples,
      js_heap_mb: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null,
    };
  }, {speed: +opts.speed, height: +opts.height, margin: +opts.margin, back: Boolean(opts.return)});
  const output = {url: opts.url, browser: launchInfo, gpu: await gpuInfo(page), wall_clock_s: (Date.now() - started) / 1000,
    console: consoleMessages, ...result};
  const text = JSON.stringify(output, null, 2) + '\n';
  if (opts.out) writeFileSync(opts.out, text);
  process.stdout.write(text);
} finally {
  await instance.close();
}
