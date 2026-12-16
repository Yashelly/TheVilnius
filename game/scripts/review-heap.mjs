// Retained JS heap after forced garbage collection, after load and after three descents to street level
// and back. Used for the review in docs/PERFORMANCE.md section 11.
// Usage: node game/scripts/review-heap.mjs <base url> <bundle> ['&tileBudgetMb=256']
import {launch} from './lib/browser.mjs';
const [base, bundle, extra = ''] = process.argv.slice(2);
const {instance} = await launch({});
const context = await instance.newContext({viewport: {width: 1024, height: 700}, deviceScaleFactor: 2});
const page = await context.newPage();
const cdp = await context.newCDPSession(page);
await page.goto(`${base}/?scene=/generated/${bundle}/scene.json${extra}`);
await page.waitForFunction(() => performance.getEntriesByType('mark').some((m) => m.name === 'scene-ready'), null, {timeout: 180000});
const heap = async (label) => {
  const before = await page.evaluate(() => Math.round(performance.memory.usedJSHeapSize / 1e6));
  await cdp.send('HeapProfiler.collectGarbage'); await page.waitForTimeout(500); await cdp.send('HeapProfiler.collectGarbage');
  const after = await page.evaluate(() => Math.round(performance.memory.usedJSHeapSize / 1e6));
  console.log(label, 'heap before GC', before, 'after GC', after);
};
await page.waitForTimeout(3000);
await heap('after load');
const box = await page.locator('#viewport canvas').boundingBox();
const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
await page.mouse.move(cx, cy);
for (let round = 1; round <= 3; round++) {
  for (let i = 0; i < 160; i++) { await page.mouse.wheel(0, -120); await page.waitForTimeout(25); }
  await page.mouse.down({button: 'right'});
  for (let i = 0; i < 200; i++) { await page.mouse.move(cx - i * 3 + 300, cy + (i % 40) - 20); await page.waitForTimeout(16); }
  await page.mouse.up({button: 'right'});
  for (let i = 0; i < 160; i++) { await page.mouse.wheel(0, 120); await page.waitForTimeout(25); }
  await page.waitForTimeout(2000);
  await heap('after flight ' + round);
}
await instance.close();
