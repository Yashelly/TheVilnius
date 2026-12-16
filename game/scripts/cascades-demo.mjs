// Standalone check of the cached cascaded shadows (src/cascades.js) on a synthetic scene.
//   node scripts/cascades-demo.mjs [--output DIR] [--gpu metal|swiftshader] [--browser chrome|headless-shell]
// Starts its own Vite dev server on the game folder, opens scripts/cascades-demo.html and checks:
//   - shimmer: moving the driving camera sub-texel renders no shadow maps and changes no pixel;
//     larger moves re-render snapped maps that must reproduce the same shadows (and do not with
//     snapping disabled, for contrast);
//   - acne and missing shadows against an exact ray-cast shadow mask, at three sun elevations,
//     in one cluster per cascade; contact gap (peter-panning) behind a building, a pole and a kerb;
//   - scheduling: static camera renders nothing, a sun step refreshes one cascade per frame.
import {mkdir, writeFile} from 'node:fs/promises';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
import {launch, parseArgs, watchConsole} from './lib/browser.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = parseArgs(process.argv.slice(2), {output: 'output/playwright/cascades', gpu: 'metal', browser: 'chrome'});
await mkdir(args.output, {recursive: true});
const server = await createServer({root, logLevel: 'error', server: {host: '127.0.0.1', port: 0, strictPort: false}});
await server.listen();
const base = server.resolvedUrls.local[0].replace(/\/$/, '');
const {instance, launch: launchInfo} = await launch({browser: args.browser, gpu: args.gpu});
const report = {launch: launchInfo, checks: {}};
const failures = [];
const check = (ok, message) => { if (!ok) failures.push(message); };

async function open(query = '') {
  const page = await instance.newPage({viewport: {width: 960, height: 600}, deviceScaleFactor: 1});
  const messages = watchConsole(page);
  await page.goto(`${base}/scripts/cascades-demo.html${query}`);
  await page.waitForFunction(() => window.demoReady === true, null, {timeout: 30000});
  return {page, messages};
}
async function savePng(page, view, name) {
  const url = await page.evaluate(v => window.demo.png(v), view);
  await writeFile(join(args.output, name + '.png'), Buffer.from(url.split(',')[1], 'base64'));
}
const DRIVER = [0, 30, 70, 0, 0, -60];

async function settle(page) {
  return page.evaluate(() => {
    const log = [];
    for (let i = 0; i < 8; i++) log.push(window.demo.frame('game'));
    return log;
  });
}

// Shimmer: sub-texel steps, then multi-texel steps with zero slack so every crossing re-renders.
async function shimmer(query, label) {
  const {page, messages} = await open(query);
  const result = await page.evaluate(([driver]) => {
    const d = window.demo;
    d.setSun(35, 210);
    d.setDriver(...driver);
    for (let i = 0; i < 4; i++) d.frame('game');
    for (const v of ['near', 'mid', 'far']) d.capture(v, 'ref-' + v);
    const texels = d.stats().cascades.map(c => c.texel);
    const sub = {renders: 0, changed: {near: 0, mid: 0, far: 0}};
    let [px, py, pz, tx, ty, tz] = driver;
    for (let i = 0; i < 10; i++) {
      px += texels[0] * 0.04; pz -= texels[0] * 0.03; tx += texels[0] * 0.04; tz -= texels[0] * 0.03;
      d.setDriver(px, py, pz, tx, ty, tz);
      sub.renders += d.frame('game').length;
      for (const v of ['near', 'mid', 'far']) sub.changed[v] = Math.max(sub.changed[v], d.diff(d.capture(v, 'cur'), 'ref-' + v).pixels);
    }
    const sweep = {renders: [0, 0, 0], changed: {near: 0, mid: 0, far: 0}, max_delta: {near: 0, mid: 0, far: 0}};
    for (let i = 0; i < 30; i++) {
      px += 0.93; pz -= 0.41; tx += 0.93; tz -= 0.41;
      d.setDriver(px, py, pz, tx, ty, tz);
      for (const c of d.frame('game')) sweep.renders[c]++;
      for (const v of ['near', 'mid', 'far']) {
        const r = d.diff(d.capture(v, 'cur'), 'ref-' + v);
        sweep.changed[v] = Math.max(sweep.changed[v], r.pixels);
        sweep.max_delta[v] = Math.max(sweep.max_delta[v], r.max);
      }
    }
    return {texels, sub, sweep};
  }, [DRIVER]);
  await savePng(page, 'near', `shimmer-${label}-near-after-sweep`);
  result.console = messages;
  await page.close();
  return result;
}

const extra = args.query ? '&' + String(args.query).replace(/^[?&]/, '') : '';
const snapped = await shimmer('?slack=0' + extra, 'snapped');
const unsnapped = await shimmer('?slack=0&snap=0' + extra, 'unsnapped');
report.checks.shimmer = {snapped, unsnapped};
check(snapped.sub.renders === 0, 'sub-texel moves rendered shadow maps');
check(Object.values(snapped.sub.changed).every(n => n === 0), 'sub-texel moves changed pixels');
check(snapped.sweep.renders.reduce((a, b) => a + b, 0) > 0, 'sweep did not re-render any cascade');
// Class A criterion of PERFORMANCE.md section 4: at most 0.1% of pixels differ by more than 2/255.
check(Object.values(snapped.sweep.changed).every(n => n <= 960 * 600 * 0.001), `snapped sweep changed pixels ${JSON.stringify(snapped.sweep.changed)}`);
check(Object.values(unsnapped.sweep.changed).some(n => n > 50), 'unsnapped control shows no shimmer (test not sensitive)');

// Acne, missing shadows and contact gaps.
{
  const {page, messages} = await open(extra ? '?' + extra.slice(1) : '');
  const quality = {};
  for (const elevation of [50, 20, 8]) {
    await page.evaluate(([driver, e]) => { window.demo.setDriver(...driver); window.demo.setSun(e, 210); }, [DRIVER, elevation]);
    const log = await settle(page);
    quality[elevation] = {refresh: log};
    for (const [view, cascade] of [['near', 0], ['mid', 1], ['far', 2]]) {
      const q = await page.evaluate(([v, c]) => window.demo.analyse(v, c), [view, cascade]);
      await writeFile(join(args.output, `quality-${elevation}deg-${view}-errors.png`), Buffer.from(q.debugPng.split(',')[1], 'base64'));
      delete q.debugPng;
      quality[elevation][view] = q;
      await savePng(page, view, `quality-${elevation}deg-${view}`);
    }
    await savePng(page, 'game', `quality-${elevation}deg-game`);
  }
  report.checks.quality = quality;
  for (const [elevation, views] of Object.entries(quality)) {
    for (const view of ['near', 'mid', 'far']) {
      const q = views[view];
      const lit = Object.values(q.lit).reduce((a, b) => a + b, 0);
      const acne = Object.values(q.acne).reduce((a, b) => a + b, 0);
      const shade = Object.values(q.shade).reduce((a, b) => a + b, 0);
      const missing = Object.values(q.missing).reduce((a, b) => a + b, 0);
      q.summary = {acne_share: acne / Math.max(1, lit), missing_share: missing / Math.max(1, shade)};
      check(q.summary.acne_share < 0.001, `acne ${elevation}° ${view}: ${JSON.stringify(q.acne)}`);
      check(q.summary.missing_share < 0.01, `missing shadow ${elevation}° ${view}: ${JSON.stringify(q.missing)}`);
    }
  }

  // Scheduling with a static camera, a sun step and moving content.
  const scheduling = await page.evaluate(() => {
    const d = window.demo;
    d.setSun(35, 210);
    for (let i = 0; i < 6; i++) d.frame('game');
    d.renderedLog();
    for (let i = 0; i < 60; i++) d.frame('game');
    const staticRenders = d.renderedLog().flat().length;
    d.setSun(35.3, 210);
    for (let i = 0; i < 5; i++) d.frame('game');
    const sunStep = d.renderedLog();
    d.setMoving(true);
    for (let i = 0; i < 5; i++) d.frame('game');
    const moving = d.renderedLog();
    d.setMoving(false);
    return {staticRenders, sunStep, moving, stats: d.stats()};
  });
  report.checks.scheduling = scheduling;
  check(scheduling.staticRenders === 0, 'static camera rendered shadows');
  check(JSON.stringify(scheduling.sunStep) === '[[0],[1],[2],[],[]]', `sun step ${JSON.stringify(scheduling.sunStep)}`);
  check(scheduling.moving.every(r => r.length === 1 && r[0] === 0), 'moving content');
  report.console = messages;
  await page.close();
}

await instance.close();
await server.close();
// Gap check: the building shadow must touch the wall within one texel of its cascade.
const texels = report.checks.shimmer.snapped.texels;
for (const [elevation, views] of Object.entries(report.checks.quality)) {
  for (const [view, cascade] of [['near', 0], ['mid', 1], ['far', 2]]) {
    const gap = views[view].gaps.building.gap_m;
    check(gap !== null && gap <= texels[cascade], `building contact gap ${elevation}° ${view}: ${gap}`);
  }
}
report.failures = failures;
await writeFile(join(args.output, 'report.json'), JSON.stringify(report, null, 2));
const brief = {
  texels: texels.map(t => +t.toFixed(4)),
  shimmer: {snapped: snapped.sweep, sub_texel: snapped.sub, unsnapped: unsnapped.sweep},
  quality: Object.fromEntries(Object.entries(report.checks.quality).map(([e, v]) => [e, Object.fromEntries(
    ['near', 'mid', 'far'].map(view => [view, {...v[view].summary, acne: v[view].acne, missing: v[view].missing,
      tip_shortening_m: +v[view].tip_shortening_m.toFixed(3),
      gaps: Object.fromEntries(Object.entries(v[view].gaps).map(([k, g]) => [k, g.gap_m === null ? null : +g.gap_m.toFixed(3)]))}]))])),
  scheduling: {static: report.checks.scheduling.staticRenders, sunStep: report.checks.scheduling.sunStep, moving: report.checks.scheduling.moving},
  failures,
};
console.log(JSON.stringify(brief, null, 1));
process.exitCode = failures.length ? 1 : 0;
