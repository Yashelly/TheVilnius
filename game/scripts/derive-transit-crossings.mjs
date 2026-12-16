// Bake the at-grade conflicts of explicitly reviewed junctions from the actual offset timetable paths.
// Usage: node game/scripts/derive-transit-crossings.mjs timetable.json traffic-network.json crossing-areas.json
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {pointAlong} from '../src/transit-service.js';

const SIDE = 1.75;
const HALF_BUS_WIDTH = 2.55 / 2;
const STEP = 2;
const LOOK = 7;
const MIN_SINE = Math.sin(25 * Math.PI / 180);
const cross = (a, b) => a[0] * b[1] - a[1] * b[0];
const minus = (a, b) => [a[0] - b[0], a[1] - b[1]];
const norm = v => Math.hypot(...v);
const intersectsBox = (a, b, [west, south, east, north]) =>
  Math.max(a[0], b[0]) >= west && Math.min(a[0], b[0]) <= east &&
  Math.max(a[1], b[1]) >= south && Math.min(a[1], b[1]) <= north;

function distanceTo(a, b, point) {
  const [dx, dz] = minus(b, a), [px, pz] = minus(point, a);
  const t = Math.max(0, Math.min(1, (px * dx + pz * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(px - t * dx, pz - t * dz);
}

function offsetSegments(shape, bbox, project, apron) {
  const segments = [];
  for (let i = 1; i < shape.length; i++) {
    const a = shape[i - 1], b = shape[i];
    if (!intersectsBox(a, b, apron) || b[2] <= a[2]) continue;
    const steps = Math.ceil((b[2] - a[2]) / STEP);
    let from = a[2], p = pointAlong(shape, from, SIDE);
    for (let k = 1; k <= steps; k++) {
      const to = a[2] + (b[2] - a[2]) * k / steps, q = pointAlong(shape, to, SIDE);
      if (intersectsBox(p, q, bbox)) {
        const start = project(p), end = project(q);
        segments.push({start, end, vector: minus(end, start), from, to});
      }
      from = to;
      p = q;
    }
  }
  return segments;
}

function onBoth(a, b) {
  const d = cross(a.vector, b.vector);
  if (Math.abs(d) < 1e-8) return null;
  const delta = minus(b.start, a.start), ta = cross(delta, b.vector) / d, tb = cross(delta, a.vector) / d;
  const tolerance = 1e-8;
  if (ta < -tolerance || ta > 1 + tolerance || tb < -tolerance || tb > 1 + tolerance) return null;
  return {a: a.from + ta * (a.to - a.from), b: b.from + tb * (b.to - b.from),
    point: [a.start[0] + ta * a.vector[0], a.start[1] + ta * a.vector[1]]};
}

function crossingSine(a, ma, b, mb, project) {
  if (ma < LOOK || mb < LOOK || ma + LOOK > a.at(-1)[2] || mb + LOOK > b.at(-1)[2]) return 0;
  const [a0, a1] = [-LOOK, LOOK].map(delta => project(pointAlong(a, ma + delta, SIDE)));
  const [b0, b1] = [-LOOK, LOOK].map(delta => project(pointAlong(b, mb + delta, SIDE)));
  const da = minus(a1, a0), db = minus(b1, b0);
  const oppositeSides = (start, direction, p, q) => {
    const s = cross(direction, minus(p, start)) / norm(direction);
    const t = cross(direction, minus(q, start)) / norm(direction);
    return Math.min(s, t) < -.2 && Math.max(s, t) > .2;
  };
  // The paths must continue across each other. Shared segments, merging turns and short offset artefacts do not qualify.
  if (!oppositeSides(a0, da, b0, b1) || !oppositeSides(b0, db, a0, a1)) return 0;
  return Math.abs(cross(da, db)) / (norm(da) * norm(db));
}

// Some movements join the same exit. Their offset polylines never cross but a turning body
// sweeps across the exit. Reserve a short interval only at a separately reviewed at-grade node.
function turnsAt(path, centre, project) {
  // A simplified straight approach may span the node without a vertex.
  // Keep separate visits when a route doubles back through the same node.
  const visits = [];
  for (let i=1; i<path.shape.length; i++) {
    const a=path.shape[i-1], b=path.shape[i];
    const start=project(a), [dx,dz]=minus(project(b),start);
    const [x,z]=minus(centre,start);
    const u=Math.max(0, Math.min(1, (x*dx+z*dz)/(dx*dx+dz*dz || 1)));
    const distance=Math.hypot(x-u*dx,z-u*dz);
    if (distance >= 2.5) continue;
    const m=a[2]+u*(b[2]-a[2]);
    if (m<14 || path.shape.at(-1)[2]<m+14) continue;
    const last=visits.at(-1);
    if (!last || m-last.m>14) visits.push({m,distance});
    else if (distance<last.distance) Object.assign(last,{m,distance});
  }
  return visits.map(({m})=>{
    const p=project(pointAlong(path.shape,m));
    const before=project(pointAlong(path.shape,m-14)), after=project(pointAlong(path.shape,m+14));
    const unit=vector=>vector.map(x=>x/(norm(vector)||1));
    return {turning:Math.abs(cross(unit(minus(p,before)),unit(minus(after,p)))) >= MIN_SINE,
      leg:[path.id, Math.floor(m-6), Math.ceil(m+9)]};
  });
}

export function deriveCrossingYields(service, network, config) {
  if (config.version !== 1 || !Array.isArray(config.intersections)) throw Error('Unsupported transit crossing configuration');
  const used = new Set(service.trips.map(trip => service.patterns[trip[4]].shape));
  const crossingYields = [], intersections = [];
  for (const zone of config.intersections) {
    if (!Array.isArray(zone.bbox) || zone.bbox.length !== 4 || !zone.bbox.every(Number.isFinite) ||
      zone.bbox[0] >= zone.bbox[2] || zone.bbox[1] >= zone.bbox[3] || !zone.atGradeWays?.length)
      throw Error(`Invalid at-grade crossing envelope: ${zone.id}`);
    const [west, south, east, north] = zone.bbox;
    const lon = (west + east) / 2, lat = (south + north) / 2;
    const mx = 111320 * Math.cos(lat * Math.PI / 180), mz = 111132;
    const project = p => [(p[0] - lon) * mx, (lat - p[1]) * mz];
    const apron = [west - 14 / mx, south - 14 / mz, east + 14 / mx, north + 14 / mz];
    const [left, bottom] = project([west, south]), [right, top] = project([east, north]);
    const atGrade = [], separated = [], expected = new Set(zone.atGradeWays.map(String));
    for (const lane of network.lanes) {
      const differentLevel = lane.bridge || lane.tunnel || lane.deck || Number(lane.layer ?? 0) !== 0;
      if (!differentLevel && !expected.has(String(lane.way))) continue;
      for (let i = 1; i < lane.coordinates.length; i++) {
        const a = lane.coordinates[i - 1], b = lane.coordinates[i];
        if (intersectsBox(a, b, apron)) (differentLevel ? separated : atGrade).push([project(a), project(b)]);
      }
    }
    if (!atGrade.length) throw Error(`No mapped at-grade approach in ${zone.id}`);
    const paths = [...used].sort().map(id => {
      const shape = service.shapes[id];
      return {id, shape, segments: offsetSegments(shape, zone.bbox, project, apron)};
    }).filter(path => path.segments.length);
    if (zone.turnNode) {
      const centre=project(zone.turnNode);
      if (centre[0]<left || centre[0]>right || centre[1]<top || centre[1]>bottom ||
          !atGrade.some(([p,q])=>distanceTo(p,q,centre)<10) ||
          separated.some(([p,q])=>distanceTo(p,q,centre)<=8)) throw Error('Unverified turn node: '+zone.id);
      for (const path of paths) path.turns = turnsAt(path,centre,project);
    }
    const first = crossingYields.length;
    for (let j = 0; j < paths.length; j++) for (let i = 0; i < j; i++) {
      const a = paths[i], b = paths[j], hits = [];
      const covered = [];
      for (const ta of a.turns ?? []) for (const tb of b.turns ?? []) {
        if (ta.turning || tb.turning) covered.push([ta.leg,tb.leg]);
      }
      crossingYields.push(...covered);
      for (const sa of a.segments) for (const sb of b.segments) {
        const hit = onBoth(sa, sb);
        if (!hit || hit.point[0] < left || hit.point[0] > right || hit.point[1] < top || hit.point[1] > bottom) continue;
        if (covered.some(([x,y])=>hit.a>=x[1] && hit.a<=x[2] && hit.b>=y[1] && hit.b<=y[2])) continue;
        if (hits.some(previous => Math.abs(hit.a - previous.a) < 2 && Math.abs(hit.b - previous.b) < 2)) continue;
        if (!atGrade.some(([p, q]) => distanceTo(p, q, hit.point) <= 12) ||
          separated.some(([p, q]) => distanceTo(p, q, hit.point) <= 8)) continue;
        const sine = crossingSine(a.shape, hit.a, b.shape, hit.b, project);
        if (sine < MIN_SINE) continue;
        const half = HALF_BUS_WIDTH / sine + .5;
        const leg = (path, m) => [path.id, Math.floor((m - half) * 10) / 10, Math.ceil((m + half) * 10) / 10];
        hits.push(hit);
        crossingYields.push([leg(a, hit.a), leg(b, hit.b)]);
      }
    }
    intersections.push({id: zone.id, shapes: paths.length, pairs: crossingYields.length - first});
  }
  return {crossingYields, intersections};
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const files = process.argv.slice(2);
  if (files.length !== 3) throw Error('Expected timetable, traffic network and crossing configuration JSON files');
  const built = files.map(file => {
    const data = readFileSync(file);
    return {parsed: JSON.parse(data), sha256: createHash('sha256').update(data).digest('hex')};
  });
  const [liveTransit, trafficNetwork, configuration] = built;
  const {crossingYields, intersections} = deriveCrossingYields(liveTransit.parsed, trafficNetwork.parsed, configuration.parsed);
  const inputs = {liveTransit: liveTransit.sha256, trafficNetwork: trafficNetwork.sha256, configuration: configuration.sha256};
  process.stdout.write(JSON.stringify({version: 1, inputs, intersections, crossingYields}) + '\n');
}
