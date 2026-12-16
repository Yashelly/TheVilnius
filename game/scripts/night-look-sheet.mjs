// Contact sheets for the night look review: rows of captures side by side with numbered marks (circles at given
// pixel positions of the source images) and a caption. Rendered as HTML in Chrome and saved as one PNG per sheet.
// Usage: node game/scripts/night-look-sheet.mjs --spec sheets.json --dir <captures dir> --out <dir>
// sheets.json: [{"file": "sheet.png", "title": "...", "columns": ["Old", "?night=2"],
//   "rows": [{"label": "00:00", "images": ["old-x-0000.png", "new-x-0000.png"], "marks": [[{"n":1,"x":640,"y":300}], []]}]}]
import {readFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {launch, parseArgs} from './lib/browser.mjs';

const opts = parseArgs(process.argv.slice(2), {gpu: 'default', browser: 'chrome', width: '640'});
for (const key of ['spec', 'dir', 'out']) if (!opts[key]) throw new Error(`--${key} is required`);
const sheets = JSON.parse(readFileSync(String(opts.spec), 'utf8'));
const dir = resolve(String(opts.dir)), width = +opts.width;
const escape = text => String(text).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'})[c]);

const {instance} = await launch(opts);
try {
  const page = await instance.newPage({viewport: {width: 400, height: 300}});
  for (const sheet of sheets) {
    const scale = width / 1280;
    const rows = sheet.rows.map(row => `<div class="row"><div class="label">${escape(row.label)}</div>${row.images.map((image, i) => `
      <div class="cell"><img src="data:image/png;base64,${readFileSync(join(dir, image)).toString('base64')}" width="${width}">
      ${(row.marks?.[i] ?? []).map(m => `<b style="left:${m.x * scale - 13}px;top:${m.y * scale - 13}px">${m.n}</b>`).join('')}</div>`).join('')}</div>`).join('');
    await page.setContent(`<!doctype html><meta charset="utf-8"><style>
      body{margin:0;background:#111;color:#eee;font:14px/1.3 -apple-system,Helvetica,sans-serif;padding:10px;display:inline-block}
      h1{font-size:16px;margin:0 0 8px} .head,.row{display:flex;gap:6px;margin-bottom:6px;align-items:center}
      .head div{width:${width}px;font-weight:600} .label{width:70px;flex:none} .head .label{width:70px}
      .cell{position:relative;width:${width}px;line-height:0}
      .cell b{position:absolute;width:22px;height:22px;border:2px solid #fff;border-radius:50%;background:#e0245e;color:#fff;
        font:700 13px/22px sans-serif;text-align:center;box-shadow:0 0 0 1px #000}
    </style><h1>${escape(sheet.title)}</h1><div class="head"><div class="label"></div>${sheet.columns.map(c => `<div>${escape(c)}</div>`).join('')}</div>${rows}`);
    await page.waitForFunction(() => [...document.images].every(img => img.complete));
    const size = await page.evaluate(() => ({width: document.body.scrollWidth + 20, height: document.body.scrollHeight + 20}));
    await page.setViewportSize(size);
    await page.locator('body').screenshot({path: join(String(opts.out), sheet.file)});
    process.stderr.write(`sheet ${sheet.file}\n`);
  }
} finally {
  await instance.close();
}
