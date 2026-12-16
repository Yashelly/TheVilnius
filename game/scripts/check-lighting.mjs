// Exercise the same viewer and municipal atlas that ./city preview serves.
import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {PNG} from 'pngjs';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {
  url: 'http://127.0.0.1:8765',
  output: 'output/playwright/street-lighting',
});
const {instance} = await launch();
const errors = [],
  network = [],
  measurements = [];
try {
  const page = await instance.newPage({viewport: {width: 1360, height: 840}, deviceScaleFactor: 1});
  page.setDefaultTimeout(90000);
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  await page.route(/^https?:/, (route) => {
    if (new URL(route.request().url()).origin === new URL(args.url).origin) return route.continue();
    network.push(route.request().url());
    return route.abort();
  });
  const canvas = page.locator('#viewport canvas');
  await mkdir(args.output, {recursive: true});
  async function visit(area, params = {}) {
    const url = new URL(args.url);
    url.search = new URLSearchParams({scene: '/generated/' + area + '/scene.json', ...params});
    await page.goto(url.href);
    await page.waitForFunction(() => window.__sceneReady !== undefined);
    await page.evaluate(() => window.__sceneReady);
  }
  async function frames(n = 3) {
    await page.evaluate(
      (n) =>
        new Promise((resolve) => {
          function next() {
            if (--n === 0) resolve();
            else requestAnimationFrame(next);
          }
          requestAnimationFrame(next);
        }),
      n,
    );
  }
  async function time(value) {
    await page.locator('#city-time').fill(value);
    await page.locator('#city-time').dispatchEvent('change');
    await frames();
  }
  async function capture(name) {
    return canvas.screenshot({path: join(args.output, name + '.png')});
  }
  function change(on, off) {
    const a = PNG.sync.read(on),
      b = PNG.sync.read(off);
    let count = 0,
      sum = 0;
    for (let i = 0; i < a.data.length; i += 4) {
      const gain =
        (a.data[i] - b.data[i]) * 0.21 +
        (a.data[i + 1] - b.data[i + 1]) * 0.72 +
        (a.data[i + 2] - b.data[i + 2]) * 0.07;
      if (gain > 8) count++;
      sum += gain;
    }
    return {brighter_pixels: count, mean_gain: sum / (a.width * a.height)};
  }
  function pixel(png, u, v) {
    const {width, height, data} = PNG.sync.read(png);
    const offset = 4 * (Math.floor(v * height) * width + Math.floor(u * width));
    return [...data.subarray(offset, offset + 3)];
  }
  for (const [area, view] of [
    ['pilot', 'gedimino-road'],
    ['west', 'lazdynai-family'],
  ]) {
    await visit(area, {view, time: '12:00', perf: 'loop'});
    await page.evaluate(() => {
      const pre = document.querySelector('pre[aria-hidden]');
      if (pre) pre.hidden = true;
    });
    await time('15:00');
    await page.locator('#clock-speed').selectOption('600');
    await page.waitForFunction(() => document.querySelector('#city-time').value !== '15:00');
    await page.locator('#clock-speed').selectOption('0');
    for (const [name, value] of [
      ['day', '12:00'],
      ['twilight', '16:05'],
      ['night', '22:00'],
    ]) {
      await time(value);
      await capture(area + '-' + name);
      await page.evaluate((id) => window.__viewer.show(id + ':approach'), view);
      const on = await capture(area + '-' + name + '-approach');
      await frames(130);
      const measure = {area, time: name, ...(await page.evaluate(() => window.__perf.snapshot()))};
      if (name === 'night') {
        await page.locator('#street-lights-on').uncheck();
        await frames();
        const off = await capture(area + '-night-off');
        measure.change = change(on, off);
        assert.ok(measure.change.brighter_pixels > 200, JSON.stringify(measure.change));
        await page.locator('#street-lights-on').check();
        await page.locator('#road-test').click();
        await page.evaluate((id) => window.__viewer.show(id), view);
        await capture(area + '-blind');
      }
      measurements.push(measure);
      await page.evaluate((id) => window.__viewer.show(id), view);
    }
  }
  await visit('vilnius');
  await page.locator('#detail-area').selectOption('study/green-bridge');
  await page.waitForURL(/street=1/);
  await page.evaluate(() => window.__sceneReady);
  assert.equal(await page.locator('#city-time').inputValue(), '22:00');
  const bridgeOn = await capture('green-bridge-night');
  await page.locator('#street-lights-on').uncheck();
  await frames();
  const bridgeOff = await capture('green-bridge-off');
  // Same fixed camera. Two fixed river samples and a patch spanning the central carriageway.
  for (const [u, v] of [
    [0.92, 0.78],
    [0.08, 0.38],
  ])
    assert.deepEqual(pixel(bridgeOn, u, v), pixel(bridgeOff, u, v));
  const roadOn = PNG.sync.read(bridgeOn), roadOff = PNG.sync.read(bridgeOff);
  let roadGain = 0, roadSamples = 0;
  for (let y = Math.floor(roadOn.height * 0.45); y < roadOn.height * 0.55; y += 3) {
    for (let x = Math.floor(roadOn.width * 0.42); x < roadOn.width * 0.54; x += 3) {
      const i = 4 * (y * roadOn.width + x);
      roadGain += roadOn.data[i] - roadOff.data[i];
      roadSamples++;
    }
  }
  assert.ok(roadGain / roadSamples > 15, 'Bridge carriageway should brighten under the surviving lamps');
  await visit('vilnius', {
    street: '1',
    lon: '25.293969',
    lat: '54.6787563',
    time: '22:00',
    view: 'street-focus',
  });
  const crossingOn = await capture('maironio-crossing-night');
  await page.locator('#street-lights-on').uncheck();
  await frames();
  const crossingOff = await capture('maironio-crossing-off');
  assert.ok(change(crossingOn, crossingOff).brighter_pixels > 200);
  await visit('vilnius', {street: '1', detail: 'pilot', view: 'street-focus', lon: '25.28491', lat: '54.68621', time: '12:00', perf: '1'});
  const conflicts = await page.evaluate(() => window.__viewer.debug.streaming.v1Scene.street_lighting.features
    .filter(f => f.properties.buildingConflict === 'building-grpk-0b87b2b8-6a62-405c-9c41-b6be13b1c6a1')
    .map(f => [f.properties.style, f.properties.heads.length]));
  assert.ok(conflicts.length > 0 && conflicts.every(([style, heads]) => style === 'unresolved-mount' && heads === 0));
  await capture('gediminas-roof');
  await visit('pilot', {view: 'bridge', time: '22:00'});
  await capture('white-bridge-railing');
  assert.deepEqual(network, []);
  assert.deepEqual(errors, []);
  await writeFile(join(args.output, 'measurements.json'), JSON.stringify(measurements, null, 2) + '\n');
  console.log(
    JSON.stringify(measurements.map((m) => [m.area, m.time, m.main.calls, m.frame.p95_ms, m.change])),
  );
} finally {
  await instance.close();
}
