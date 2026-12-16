// Screenshots of the game view's interface for a review (docs/evidence/ux-explore/REPORT.md): by day and by night, at
// 800x600 and at phone width, with the places list and a search open, the loading card, the street-level names and a
// second area. The names on the map are off by default; the street-name and Cathedral shots turn them on (names=1). Usage: node game/scripts/hud-shots.mjs --vilnius <preview url> [--west <preview url>] --out <dir>
import {mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome', timeout: '60'});
if (!opts.vilnius || !opts.out) throw new Error('--vilnius <url> and --out <dir> are required');
mkdirSync(String(opts.out), {recursive: true});
const {instance} = await launch(opts);

const DESKTOP = {width: 800, height: 600};
const PHONE = {width: 390, height: 844, touch: true};
// The game starts live, at the city's time now; the screenshots pin the hours so they can be compared.
const DAY = '14:05', NIGHT = '21:30', GOLDEN = '15:45';

async function ready(page) {
  await page.waitForFunction(() => window.__sceneReady && window.__viewer?.camera, null, {timeout: +opts.timeout * 1000, polling: 250});
  await page.evaluate(() => window.__sceneReady);
  await page.evaluate(() => window.__viewer.camera.settle());
  await page.waitForTimeout(900);
}

// A load that does not finish (the preview server now and then resets a connection a tile needs) is tried again.
async function shoot(name, url, params, size, after = async () => {}, {early = 0, slow = false} = {}) {
  for (let attempt = 1; ; attempt++) {
    const context = await instance.newContext({viewport: {width: size.width, height: size.height}, hasTouch: Boolean(size.touch), isMobile: Boolean(size.touch), deviceScaleFactor: size.touch ? 2 : 1});
    const page = await context.newPage();
    try {
      await page.addInitScript(() => { try { sessionStorage.clear(); } catch {} });
      if (slow) {
        // A slow connection, so the first seconds of a visit can be looked at.
        const client = await context.newCDPSession(page);
        await client.send('Network.enable');
        await client.send('Network.emulateNetworkConditions', {offline: false, latency: 250, downloadThroughput: 1.5 * 1024 * 1024 / 8, uploadThroughput: 1024 * 1024 / 8});
      }
      await page.goto(withParams(url, {survey: '0', time: DAY, ...params}), {waitUntil: early ? 'commit' : 'load'});
      if (early) await page.waitForTimeout(early);
      else await ready(page);
      await after(page);
      await page.waitForTimeout(early ? 100 : 700);
      await page.screenshot({path: join(String(opts.out), `${name}.png`)});
      process.stderr.write(`wrote ${name}\n`);
      await context.close();
      return;
    } catch (error) {
      await context.close();
      if (attempt >= 3) throw error;
      process.stderr.write(`retrying ${name}: ${error.message.split('\n')[0]}\n`);
    }
  }
}

const typeQuery = text => async page => {
  await page.locator('#place-open').click();
  await page.keyboard.type(text);
  await page.waitForTimeout(300);
};
const openList = async page => { await page.locator('#place-open').click(); await page.waitForTimeout(300); };
const openArc = async page => { await page.locator('#time-toggle').click(); await page.waitForTimeout(450); };
const street = async page => {
  await page.evaluate(() => window.__viewer.camera.flyTo({distance: 170, polar: 1.0, azimuth: 0.5}, {instant: true}));
  await page.evaluate(() => window.__viewer.camera.settle());
  await page.waitForTimeout(900);
};
const cathedralClose = async page => {
  const place = await page.evaluate(() => window.__viewer.camera.hud.places.find(p => p.id === 'cathedral'));
  const [x, z] = await page.evaluate(([lon, lat]) => window.__viewer.camera.projectLonLat(lon, lat), [place.lon, place.lat]);
  await page.evaluate(([x, z]) => window.__viewer.camera.flyTo({target: {x, z, y: window.__viewer.camera.elevation(x, z)}, distance: 120, polar: 1.0, azimuth: 0.4}, {instant: true}), [x, z]);
  await page.evaluate(() => window.__viewer.camera.settle());
  await page.waitForTimeout(900);
};

const vilnius = String(opts.vilnius);
const HOURS = {day: DAY, golden: GOLDEN, night: NIGHT};
for (const [size, name] of [[DESKTOP, '800x600'], [PHONE, 'phone']]) {
  for (const [hour, time] of Object.entries(HOURS)) {
    const params = time ? {time} : {};
    await shoot(`vilnius-${hour}-${name}`, vilnius, params, size);
    await shoot(`vilnius-arc-${hour}-${name}`, vilnius, params, size, openArc);
  }
  await shoot(`vilnius-places-${name}`, vilnius, {}, size, openList);
  await shoot(`vilnius-search-day-${name}`, vilnius, {}, size, typeQuery('gedim'));
  await shoot(`vilnius-search-night-${name}`, vilnius, {time: NIGHT}, size, typeQuery('gedim'));
}
await shoot('vilnius-street-names-day-800x600', vilnius, {names: '1'}, DESKTOP, street);
await shoot('vilnius-street-names-night-800x600', vilnius, {time: NIGHT, names: '1'}, DESKTOP, street);
await shoot('vilnius-cathedral-close-800x600', vilnius, {names: '1'}, DESKTOP, cathedralClose);
await shoot('vilnius-cathedral-close-phone', vilnius, {names: '1'}, PHONE, cathedralClose);
await shoot('vilnius-loading-800x600', vilnius, {}, DESKTOP, async () => {}, {early: 1300, slow: true});
await shoot('vilnius-loading-phone', vilnius, {}, PHONE, async () => {}, {early: 1300, slow: true});
await shoot('vilnius-loading-base-800x600', vilnius, {}, DESKTOP, async () => {}, {early: 500});
if (opts.west) {
  const west = String(opts.west);
  await shoot('west-day-800x600', west, {}, DESKTOP);
  await shoot('west-arc-golden-800x600', west, {time: GOLDEN}, DESKTOP, openArc);
  await shoot('west-night-800x600', west, {time: NIGHT}, DESKTOP);
  await shoot('west-day-phone', west, {}, PHONE);
  await shoot('west-places-800x600', west, {}, DESKTOP, openList);
}
await instance.close();
