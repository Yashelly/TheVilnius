// Contact sheets of the direction mockups: per direction one sheet at 800x600 and one at phone width, each with the
// closed state above the open state (search and time control open) and day, dusk and night across.
// Usage: node game/scripts/direction-sheets.mjs --shots <dir of mockup shots> --out <dir>
import {mkdtempSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'metal', browser: 'chrome'});
const shots = resolve(String(opts.shots)), out = resolve(String(opts.out));
const NAMES = {A: 'A  Bare', B: 'B  Glass', C: 'C  Sky'};
const NOTE = {A: 'Barlow Semi Condensed, amber of the street lamps', B: 'Bricolage Grotesque, red of the old-town roofs, glass tinted by the sky',
  C: 'DM Mono Light, steel blue of the river holding the sky'};
const {instance} = await launch(opts);
for (const d of ['A', 'B', 'C']) {
  for (const [size, w, h, gap] of [['800x600', 520, 390, 10], ['phone', 270, 584, 10]]) {
    const cell = (hour, state) => `<figure><img src="${pathToFileURL(join(shots, `${d}-${size}-${hour}-${state}.png`))}" width="${w}" height="${h}"><figcaption>${hour} · ${state === 'open' ? 'search and time open' : 'closed'}</figcaption></figure>`;
    const html = `<body style="margin:0;background:#111;color:#ddd;font:13px/1.3 -apple-system,sans-serif;padding:14px 14px 4px">
      <h2 style="margin:0 0 2px;font-weight:600">${NAMES[d]} · ${size}</h2><div style="margin:0 0 10px;color:#999">${NOTE[d]}</div>
      <div style="display:grid;grid-template-columns:repeat(3,${w}px);gap:${gap}px">${['closed', 'open'].flatMap(state => ['day', 'dusk', 'night'].map(hour => cell(hour, state))).join('')}</div>
      <style>figure{margin:0}figcaption{padding:4px 2px 6px;color:#888;font-size:12px}img{display:block;border-radius:3px}</style></body>`;
    const page = await instance.newPage({viewport: {width: w * 3 + gap * 2 + 28, height: 200}});
    const file = join(mkdtempSync(join(tmpdir(), 'sheet-')), 'sheet.html');
    writeFileSync(file, html);
    await page.goto(pathToFileURL(file).href);
    await page.waitForTimeout(400);
    await page.screenshot({path: join(out, `sheet-${d}-${size}.png`), fullPage: true});
    await page.close();
  }
}
await instance.close();
