// Run against the normal local preview after building vilnius, pilot and west.
import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const args = parseArgs(process.argv.slice(2), {
  url: 'http://127.0.0.1:8765',
  output: 'output/playwright/transport-stops',
});
const origin = new URL(args.url).origin;
const origins = new Set([
  origin,
  ...[args.pilotUrl, args.westUrl].filter(Boolean).map((url) => new URL(url).origin),
]);
const {instance} = await launch();
const errors = [],
  external = [];
try {
  const page = await instance.newPage({viewport: {width: 1360, height: 840}, deviceScaleFactor: 1});
  page.on('pageerror', (e) => errors.push(e.message));
  await page.route(/^https?:/, (route) => {
    if (origins.has(new URL(route.request().url()).origin)) return route.continue();
    external.push(route.request().url());
    return route.abort();
  });
  const scene = (key) => origin + '/?scene=/generated/' + key + '/scene.json';
  const picker = page.locator('#platform-choice');
  async function ready() {
    await page.waitForFunction(() => window.__sceneReady !== undefined);
    await page.evaluate(() => window.__sceneReady);
    await picker.waitFor({state: 'visible'});
  }
  async function choose(code) {
    const id = await picker
      .locator('option')
      .evaluateAll((opts, code) => opts.find((o) => o.textContent.endsWith(' · ' + code))?.value, code);
    assert.ok(id, 'Missing platform ' + code);
    await picker.selectOption(id);
    await page.waitForFunction(
      (code) => document.querySelector('#inspection')?.innerText.includes(code),
      code,
    );
    return id;
  }
  await mkdir(args.output, {recursive: true});
  await page.goto(scene('vilnius'));
  await ready();
  const id = await choose('0210');
  // Select the actual blue map point, then follow the normal 3D action.
  const canvas = page.locator('#viewport canvas');
  const box = await canvas.boundingBox();
  await canvas.click({position: {x: box.width / 2, y: box.height / 2}});
  if (!(await page.locator('#inspection').innerText()).includes('0210'))
    await canvas.click({position: {x: box.width / 2, y: box.height / 2}});
  assert.match(await page.locator('#inspection').innerText(), /0210/);
  await Promise.all([page.waitForURL(/street=1/), page.locator('#street-open').click()]);
  await ready();
  assert.equal(await picker.inputValue(), id);
  assert.match(await page.locator('#inspection').innerText(), /VIL10758BS/);
  for (const [area, codes] of [
    ['pilot', ['0210', '0222', '0226', '0431']],
    ['west', ['1635', '1636', '1607', '1608', '1605']],
  ]) {
    await page.goto(args[area + 'Url'] ?? scene(area));
    await ready();
    for (const code of codes) {
      await choose(code);
      await page.locator('#stop-light').selectOption('day');
      const detail = await page.locator('#inspection').innerText();
      if (code === '1608') assert.match(detail, /Passenger display\s+planned/);
      if (code === '0226' || code === '0431') assert.match(detail, /Area lighting\s+no/);
      if (code === '0226') assert.match(detail, /VIL00007BS · illuminated/);
      if (code === '1605') assert.match(detail, /Area lighting\s+unknown/);
      if (code === '0222') assert.match(detail, /Shelter\s+no/);
      for (const time of ['day', 'night']) {
        await page.locator('#stop-light').selectOption(time);
        await page.evaluate(
          () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
        );
        await canvas.screenshot({path: join(args.output, area + '-' + code + '-' + time + '.png')});
      }
    }
    await choose(codes[0]);
    await page.locator('#stop-light').selectOption('day');
    await page.locator('#show-buildings').uncheck();
    await page.locator('#stop-names').uncheck();
    await canvas.screenshot({path: join(args.output, area + '-recognition.png')});
  }
  await page.goto(scene('vilnius'));
  await ready();
  const outer = await choose('1118');
  await Promise.all([page.waitForURL(/street=1/),page.locator('#street-open').click()]);
  await ready();
  assert.equal(await picker.inputValue(),outer);
  assert.match(await page.locator('#inspection').innerText(),/Antakalnio žiedas/);
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log(
    'Atlas to 3D, nine platforms, day/night, two buildings-off views. Zero external requests.',
  );
} finally {
  await instance.close();
}
