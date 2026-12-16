// Comparison sheets for massing-ladder.mjs captures: one sheet per profile, rows by position and distance, columns by
// mode (flag off against flag on, and the haze-off pair when present). Each caption carries the step's numbers.
//
//   node game/scripts/massing-sheet.mjs --dir DIR [--dir DIR2 ...] --out DIR/sheets [--positions p12,konst] [--name sheet]
import {mkdirSync, readFileSync, writeFileSync, existsSync, unlinkSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {launch} from './lib/browser.mjs';

const argv = process.argv.slice(2), dirs = [];
let out = null, only = null, name = 'sheet';
for (let i = 0; i < argv.length; i += 2) {
  if (argv[i] === '--dir') dirs.push(resolve(argv[i + 1])); else if (argv[i] === '--out') out = resolve(argv[i + 1]);
  else if (argv[i] === '--positions') only = new Set(argv[i + 1].split(',')); else if (argv[i] === '--name') name = argv[i + 1];
}
if (!dirs.length || !out) { console.error('--dir and --out are required'); process.exit(2); }
mkdirSync(out, {recursive: true});
const rows = dirs.flatMap(dir => existsSync(join(dir, 'massing-ladder.jsonl'))
  ? readFileSync(join(dir, 'massing-ladder.jsonl'), 'utf8').trim().split('\n').filter(Boolean).map(l => ({...JSON.parse(l), dir})) : [])
  .filter(r => r.file && (!only || only.has(r.position)));
const LABEL = {off: 'flag off (today)', on: '?massing=1', 'off-nohaze': 'flag off · HAZE OFF (debug ?haze=0)', 'on-nohaze': '?massing=1 · HAZE OFF (debug ?haze=0)',
  haze2: '?massing=1&haze=2', 'haze2-raw': 'haze 2 · data colours (?massingLook=raw)', 'haze2-canopy6000': 'haze 2 · canopy within 6 km only'};
const ORDER = ['off', 'on', 'off-nohaze', 'on-nohaze', 'haze2', 'haze2-raw', 'haze2-canopy6000'];
const {instance} = await launch();
const page = await (await instance.newContext({viewport: {width: 1400, height: 900}})).newPage();
for (const profile of [...new Set(rows.map(r => r.profile))]) {
  const mine = rows.filter(r => r.profile === profile);
  const modes = ORDER.filter(m => mine.some(r => r.mode === m));
  const keys = [...new Set(mine.map(r => `${r.position}|${r.distance}`))];
  const width = profile === 'low' ? 210 : 420;
  const cell = r => r ? `<td><img src="${pathToFileURL(join(r.dir, r.file)).href}" style="width:${width}px"><div>${r.position} · ${r.distance} m · ${LABEL[r.mode] ?? r.mode}<br>
    haze ${Math.round(r.haze * 100)} % · ${r.calls} calls · ${(r.triangles / 1e6).toFixed(2)} M tri · cpu ${r.renderCpuP50} ms${r.massing ? `<br>massing ${r.massing.resident.mb} MB (gpu ${r.massing.resident.gpuMb ?? r.massing.resident.mb}) · ${r.massing.drawn.meshes} meshes · ${(r.massing.drawn.triangles / 1e6).toFixed(2)} M tri · m1 ${r.massing.levels.m1} / m2 ${r.massing.levels.m2} chunks` : ''} · load ${r.load[0]}</div></td>` : '<td></td>';
  const html = `<html><body style="font:11px Helvetica;margin:8px"><h3 style="margin:4px">Massing draw, ${profile} profile, 13:00</h3><table>
    ${keys.map(k => `<tr>${modes.map(m => cell(mine.find(r => `${r.position}|${r.distance}` === k && r.mode === m))).join('')}</tr>`).join('')}
    </table><style>img{display:block}td{vertical-align:top;width:${width}px;padding:2px}</style></body></html>`;
  const htmlPath = join(out, `${name}-${profile}.html`);
  writeFileSync(htmlPath, html);
  await page.setViewportSize({width: 40 + modes.length * (width + 8), height: 900});
  await page.goto(pathToFileURL(htmlPath).href);
  await page.waitForTimeout(800);
  await page.screenshot({path: join(out, `${name}-${profile}.jpg`), type: 'jpeg', quality: 80, fullPage: true});
  unlinkSync(htmlPath);
  console.log(join(out, `${name}-${profile}.jpg`));
}
await Promise.race([instance.close(), new Promise(r => setTimeout(r, 5000))]);
process.exit(0);
