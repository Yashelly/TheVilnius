// Run against a local preview of the public build with a cached scene in dist/generated.
// Route the game locally and intercept all measurement traffic before it leaves the browser.
// node game/scripts/check-analytics.mjs http://127.0.0.1:4217 akropolis
import assert from 'node:assert/strict';
import {launch} from './lib/browser.mjs';

const [preview, area] = process.argv.slice(2);
const origin = 'https://thevilnius.com';
const query = '/?scene=/generated/' + area + '/scene.json&time=18:00';
const {instance} = await launch();
try {
  const page = await instance.newPage({viewport: {width: 375, height: 812}});
  const external = [];
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.origin === origin) {
      const response = await route.fetch({url: preview + url.pathname + url.search});
      return route.fulfill({response});
    }
    if (url.origin === preview) return route.continue();
    external.push(url.href);
    return route.fulfill({contentType: 'application/javascript', body: ''});
  });
  page.on('pageerror', e => console.error(e.message));
  const click = name => page.getByRole('button', {name, exact: true}).click();
  await page.goto(origin + query);
  const panel = page.locator('#analytics-choice');
  await panel.waitFor({state: 'visible', timeout: 60000});
  assert.deepEqual(external, []);
  const box = await panel.boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 375 && box.y > 0);
  if (process.env.SHOT) await page.screenshot({path: process.env.SHOT});
  await click('Decline');
  await page.reload();
  await page.locator('#cookies-open').waitFor();
  assert.equal(await panel.isVisible(), false);
  assert.deepEqual(external, []);
  await click('Cookies');
  const tag = page.waitForRequest('https://www.googletagmanager.com/gtag/js?*');
  await click('Allow');
  const id = new URL((await tag).url()).searchParams.get('id');
  const commands = await page.evaluate(() => window.dataLayer.map(args => [...args]));
  assert.equal(commands[0][2].ad_storage, 'denied');
  assert.equal(commands[1][2].analytics_storage, 'granted');
  assert.equal(commands.filter(cmd => cmd[0] === 'config').length, 1);
  assert.equal(commands.at(-1)[1], id);
  const settings = commands.findIndex(cmd => cmd[0] === 'set');
  assert.ok(settings >= 0 && settings < commands.findIndex(cmd => cmd[0] === 'js'));
  assert.equal(commands[settings][1].page_location, origin + '/');
  await page.context().addCookies([{url: origin, name: '_ga', value: 'test'}]);
  await click('Cookies');
  await click('Decline');
  assert.ok(await page.evaluate(id => window['ga-disable-' + id], id));
  assert.ok(!(await page.context().cookies()).some(c => c.name === '_ga'));
  await page.goto(preview + query);
  await page.locator('#hud.ready').waitFor({state: 'attached'});
  assert.equal(await page.locator('#cookies-open').isVisible(), false);
  assert.equal(external.length, 1);
  console.log('PASS', area, id, 'opt-in, decline, withdrawal, local preview');
} finally {
  await instance.close();
}
