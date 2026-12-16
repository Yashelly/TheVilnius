// Cost of the estimated flow at one view (docs/evidence/ux-mobile/REPORT.md section 37): paths from the leaf tiles within
// the flow's keep radius on low (2 x 1.4 x 1.1 x 1,600 m), then 600 localTraffic calls at 20 Hz from 08:00 with queue
// history; reports the paths, the longest, cars per call and milliseconds per call (the first 100 calls warm up).
// usage: node game/scripts/bench-flow-view.mjs <scene dir> <lon> <lat> [game src]
import {readFileSync, readdirSync} from 'node:fs';
const [dir, lonS, latS, srcArg] = process.argv.slice(2);
const src = srcArg ?? new URL('../src', import.meta.url).pathname;
const {trafficLanes, localTraffic, trafficClock} = await import(src + '/road-flow.js');
const scene = JSON.parse(readFileSync(dir + '/scene.json', 'utf8'));
const [olon, olat] = scene.origin, mLon = 111320 * Math.cos(olat * Math.PI / 180), mLat = 111132;
const project = ([lon, lat]) => [(lon - olon) * mLon, (olat - lat) * mLat];
const [ex, ez] = project([+lonS, +latS]);
const keep = 2 * 1.4 * 1.1 * 1600, reach = 1600, features = [];
for (const f of readdirSync(dir).filter(f => /^tile-.*\.json$/.test(f))) {
  const t = JSON.parse(readFileSync(dir + '/' + f, 'utf8'));
  const [w, s, e, n] = t.bbox, [x0, z1] = project([w, s]), [x1, z0] = project([e, n]);
  if (Math.hypot(Math.max(x0 - ex, 0, ex - x1), Math.max(z0 - ez, 0, ez - z1)) > keep) continue;
  for (const g of t.geography ?? []) if (g.properties.kind === 'signal' || g.properties.motorDirections?.some(Boolean)) features.push(g);
}
const paths = trafficLanes(features, project, scene.roadTraffic.behaviour?.ambientDemand);
const clock = trafficClock(scene.roadTraffic, scene.clock.date), history = {};
const lengths = paths.map(p => p.length).sort((a, b) => b - a);
let ms = 0, cars = 0;
for (let i = 0; i < 600; i++) {
  const t = 8 * 3600 + i * .05, at = {...clock(t), seconds: t};
  const t0 = performance.now();
  const r = localTraffic(paths, at, ex, ez, 1.4 * reach, Infinity, {profile: scene.roadTraffic, history});
  if (i >= 100) ms += performance.now() - t0;
  cars += r.length;
}
console.log(JSON.stringify({at: [+lonS, +latS], features: features.length, paths: paths.length, longestPathsM: lengths.slice(0, 3).map(Math.round),
  carsPerCall: +(cars / 600).toFixed(0), msPerCall: +(ms / 500).toFixed(2)}));
