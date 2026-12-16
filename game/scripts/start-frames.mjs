// Frame-by-frame record of a cold start: every frame the browser composites (CDP screencast) from navigation until
// scene-ready (+ --tail ms), with its time from the page's time origin, the loading marks (perf.js MILESTONES) and the
// frames where the picture changes. Each run is a fresh browser context (empty HTTP cache, empty session storage).
// Usage: node game/scripts/start-frames.mjs --url <preview url> --out <dir> --tag <name> [--query time=22:00]
//        [--runs 1] [--width 1280 --height 800] [--tail 1500] [--throttle <Mbit/s> [--latency 40]] [--cpu <rate>]
//        [--clock 2026-12-10T21:00:00Z] [--timezone Europe/Vilnius]
// --throttle puts the throttling proxy of the bench (lib/throttle.mjs, one shared link for the page and its workers)
// in front of the preview server, as a phone on a mobile link would load the page. --cpu <rate> slows the page's main
// thread by that factor (CDP Emulation.setCPUThrottlingRate; workers are not slowed), as a phone's CPU would.
// --clock <ISO instant> sets the device's clock (Date only, shifted by a constant offset in the page; performance
// marks and timers are untouched) and --timezone <IANA zone> the device's time zone, to start as on a device at
// that moment.
// Writes <dir>/<tag>-run<n>/frame-<ms>.jpg and <dir>/<tag>-run<n>.json ({marks, frames: [{t, file}]}). A video is
// assembled from the frames at their recorded times (ffmpeg concat), not recorded separately.
import {mkdirSync, writeFileSync} from 'node:fs';
import {loadavg} from 'node:os';
import {join} from 'node:path';
import {launch, parseArgs, withParams} from './lib/browser.mjs';
import {startThrottle} from './lib/throttle.mjs';

const opts = parseArgs(process.argv.slice(2), {width: '1280', height: '800', runs: '1', tail: '1500',
  gpu: 'metal', browser: 'chrome', timeout: '300'});
for (const key of ['url', 'out', 'tag']) if (!opts[key]) throw new Error(`--${key} is required`);
const out = String(opts.out);
mkdirSync(out, {recursive: true});
const {instance, launch: launchInfo} = await launch(opts);
const summary = [];
try {
  for (let run = 1; run <= +opts.runs; run++) {
    const dir = join(out, `${opts.tag}-run${run}`);
    mkdirSync(dir, {recursive: true});
    const size = {width: +opts.width, height: +opts.height};
    const proxy = opts.throttle !== undefined ? await startThrottle(String(opts.url), {mbit: Number(opts.throttle), latencyMs: Number(opts.latency ?? 40)}) : null;
    const context = await instance.newContext({viewport: size, deviceScaleFactor: 1, ...(opts.timezone ? {timezoneId: String(opts.timezone)} : {})});
    const page = await context.newPage();
    if (opts.clock) await page.addInitScript(target => {
      const RealDate = Date, offset = target - RealDate.now();
      class DeviceDate extends RealDate {
        constructor(...args) { if (args.length) super(...args); else super(RealDate.now() + offset); }
        static now() { return RealDate.now() + offset; }
      }
      globalThis.Date = DeviceDate;
    }, Date.parse(String(opts.clock)));
    const cdp = await context.newCDPSession(page);
    const frames = [];
    cdp.on('Page.screencastFrame', ({data, metadata, sessionId}) => {
      frames.push({wall: metadata.timestamp * 1000, data});
      cdp.send('Page.screencastFrameAck', {sessionId}).catch(() => {});
    });
    if (opts.cpu) await cdp.send('Emulation.setCPUThrottlingRate', {rate: Number(opts.cpu)});
    await cdp.send('Page.startScreencast', {format: 'jpeg', quality: 80, maxWidth: size.width, maxHeight: size.height, everyNthFrame: 1});
    const load = loadavg()[0];
    const extra = opts.query ? Object.fromEntries(new URLSearchParams(String(opts.query))) : {};
    await page.goto(withParams(proxy?.url ?? String(opts.url), {survey: '0', ...extra}), {waitUntil: 'commit'});
    await page.waitForFunction(() => window.__sceneReady, null, {timeout: +opts.timeout * 1000, polling: 100});
    await page.evaluate(() => window.__sceneReady);
    await page.waitForTimeout(+opts.tail);
    await cdp.send('Page.stopScreencast');
    const {origin, marks} = await page.evaluate(() => ({origin: performance.timeOrigin,
      marks: Object.fromEntries(performance.getEntriesByType('mark').map(m => [m.name, Math.round(m.startTime)]))}));
    await context.close();
    await proxy?.close();
    // The frames are analysed by the caller (luma, changes); here only their times and files are recorded.
    const list = frames.map(f => {
      const t = Math.round(f.wall - origin), file = `frame-${String(Math.max(0, t)).padStart(6, '0')}.jpg`;
      writeFileSync(join(dir, file), Buffer.from(f.data, 'base64'));
      return {t, file};
    });
    const entry = {tag: opts.tag, run, query: opts.query ?? '', throttle_mbit: proxy ? Number(opts.throttle) : null, cpu_rate: Number(opts.cpu ?? 1), device_clock: opts.clock ?? null, device_zone: opts.timezone ?? null, load_1min: +load.toFixed(2), marks, frames: list};
    writeFileSync(join(out, `${opts.tag}-run${run}.json`), JSON.stringify(entry, null, 1) + '\n');
    summary.push({run, load_1min: entry.load_1min, first_frame: marks['first-frame'], playable: marks.playable,
      scene_ready: marks['scene-ready'], frames: list.length});
    process.stderr.write(`${opts.tag} run ${run}: first-frame ${marks['first-frame']} ms, playable ${marks.playable} ms, ` +
      `scene-ready ${marks['scene-ready']} ms, ${list.length} frames, load ${entry.load_1min}\n`);
  }
} finally {
  await instance.close();
}
writeFileSync(join(out, `${opts.tag}-summary.json`), JSON.stringify({browser: launchInfo, runs: summary}, null, 1) + '\n');
