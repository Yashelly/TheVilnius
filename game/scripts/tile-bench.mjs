// Per-tile build time of the version 3 worker pipeline (docs/PERFORMANCE.md 2.3) in Chrome, and worker vs
// main-thread equality of the compute arrays and the land-cover raster.
//   node scripts/tile-bench.mjs --bundle <v3 bundle dir> [--out summary.json] [--repeat 3] [--gpu metal]
import {readFile, writeFile} from 'node:fs/promises';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
import {launch, parseArgs} from './lib/browser.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const args = parseArgs(process.argv.slice(2), {gpu: 'metal', repeat: '3'});
if (!args.bundle) throw new Error('--bundle <dir with scene.json> is required');
const bundle = resolve(args.bundle);
const server = await createServer({root, logLevel: 'error', server: {host: '127.0.0.1', port: 0}});
await server.listen();
const base = server.resolvedUrls.local[0];
const {instance} = await launch({gpu: args.gpu});
const errors = [];
let report;
try {
  const page = await instance.newPage();
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => m.type() === 'error' && errors.push(m.text()));
  await page.route('**/bundle/**', async route => {
    const name = new URL(route.request().url()).pathname.split('/bundle/')[1];
    route.fulfill({body: await readFile(join(bundle, name)), contentType: 'application/json'});
  });
  await page.goto(new URL('scripts/tile-bench.html', base).href);
  await page.waitForFunction(() => window.__ready, null, {timeout: 60000});
  report = await page.evaluate(([url, repeat]) => window.__bench(url, {repeat}), [new URL('bundle/', base).href, Number(args.repeat)]);
} finally {
  await instance.close();
  await server.close();
}
report.errors = errors;
report.bundle = bundle;
const stats = values => {
  const sorted = [...values].sort((a, b) => a - b);
  return {median: sorted[Math.floor(sorted.length / 2)], max: sorted.at(-1), mean: values.reduce((a, b) => a + b, 0) / values.length};
};
report.summary = {
  workerCompute: stats(report.sequential.map(t => t.compute)),
  workerRaster: stats(report.sequential.map(t => t.raster)),
  mainMake: stats(report.sequential.map(t => t.make)),
  perTileTotal: stats(report.sequential.map(t => t.total)),
  inlineCompute: stats(report.inline.map(t => t.compute)),
  concurrentWall: report.concurrent.wall,
  longestTaskDuringConcurrent: Math.max(0, ...report.concurrent.longTasks.map(t => t.duration)),
  equal: report.equality.every(e => e.arrays && e.raster !== false),
};
if (args.out) await writeFile(resolve(args.out), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report.summary, null, 2));
for (const t of report.sequential) console.log(`${t.tile.padEnd(6)} compute ${t.compute.toFixed(0).padStart(5)} ms  raster ${t.raster.toFixed(0).padStart(4)} ms  make ${t.make.toFixed(0).padStart(4)} ms  total ${t.total.toFixed(0).padStart(5)} ms  triangles ${t.counts.triangles}`);
if (errors.length) console.log('errors', errors);
