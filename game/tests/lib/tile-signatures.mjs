// Comparison of computeTile output between a version 1 scene and its version 3 split
// (docs/PERFORMANCE.md 2.2: "a property missing from the render file is a silent visual regression").
// Geometry is grouped by what drew it (material key and feature id) and reduced to additive statistics in the
// common world frame, so a feature split over tiles, or merged surfaces spread over tiles, add up.
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const SECTION = 2 ** 24;

function python() {
  const venv = path.join(ROOT, '.venv/bin/python');
  return fs.existsSync(venv) ? venv : 'python3';
}

// Version 3 export of a version 1 scene with the city origin at the scene's bbox centre, so the two frames
// coincide and tile vertices differ from the scene's only by the tile offset.
export function exportCentred(scene, size = 500) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tiles-'));
  const scenePath = path.join(dir, 'scene-v1.json');
  fs.writeFileSync(scenePath, JSON.stringify(scene));
  const out = path.join(dir, 'v3');
  execFileSync(python(), ['-c', `
import json, sys
from harness import scene_tiles as t
scene = json.load(open(sys.argv[1]))
w, s, e, n = scene['bbox']
t.export([t.Source(scene, 0)], sys.argv[2], [(w + e) / 2, (s + n) / 2], size=int(sys.argv[3]))
`, scenePath, out, String(size)], {cwd: ROOT, stdio: ['ignore', 'ignore', 'inherit']});
  const manifest = JSON.parse(fs.readFileSync(path.join(out, 'scene.json')));
  const tiles = manifest.tiles.map(entry => JSON.parse(fs.readFileSync(path.join(out, entry.file))));
  return {manifest, tiles, dir};
}

function resolver(tile) {
  const sections = [tile.buildings ?? [], tile.geography ?? [], tile.context ?? [], tile.vegetation ?? tile.geography ?? []];
  return ref => ref < 0 ? undefined : sections[Math.floor(ref / SECTION)][ref % SECTION];
}

// Weighted sums of positions. Triangles are weighted by area, so a different triangulation of the same
// surface (or added slivers of zero area, as the roof clipper makes when a vertex lies exactly on a plane in
// one frame and 1e-13 m off it in another) compares equal; instances are points of weight 1.
class Stats {
  constructor() {
    this.n = 0;
    this.sum = [0, 0, 0];
    this.square = [0, 0, 0];
  }
  add(x, y, z, w = 1) {
    this.n += w;
    const v = [x, y, z];
    for (let i = 0; i < 3; i++) {
      this.sum[i] += w * v[i];
      this.square[i] += w * v[i] * v[i];
    }
  }
}

// Map of group key -> Stats over world-frame vertex positions (instances: their translation and the
// transformed unit axes, which carry rotation and scale).
export function signatures(computed, tile, groups = new Map()) {
  const [ox, oz] = computed.frame.offset;
  const resolve = resolver(tile);
  const id = ref => resolve(ref)?.id ?? '-';
  const stats = key => {
    if (!groups.has(key)) groups.set(key, new Stats());
    return groups.get(key);
  };
  const triangles = (key, position, index = null, from = 0, to = (index?.length ?? position.length / 3) / 3) => {
    const s = stats(key);
    const at = k => (index ? index[k] : k) * 3;
    for (let t = from; t < to; t++) {
      const a = at(t * 3), b = at(t * 3 + 1), c = at(t * 3 + 2);
      const ux = position[b] - position[a], uy = position[b + 1] - position[a + 1], uz = position[b + 2] - position[a + 2];
      const vx = position[c] - position[a], vy = position[c + 1] - position[a + 1], vz = position[c + 2] - position[a + 2];
      const area = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2;
      if (!area) continue;
      s.add((position[a] + position[b] + position[c]) / 3 + ox, (position[a + 1] + position[b + 1] + position[c + 1]) / 3,
        (position[a + 2] + position[b + 2] + position[c + 2]) / 3 + oz, area);
    }
  };
  const ranged = (prefix, position, refs, ends) => {
    // Non-indexed triangle batches: entry i owns triangles [ends[i-1], ends[i]).
    let start = 0;
    refs.forEach((ref, i) => {
      triangles(`${prefix}|${ref}`, position, null, start, ends[i]);
      start = ends[i];
    });
  };
  const instances = (key, m) => {
    const s = stats(key);
    for (let i = 0; i < m.length; i += 16) {
      s.add(m[i + 12] + ox, m[i + 13], m[i + 14] + oz);
      s.add(m[i], m[i + 1], m[i + 2]);
      s.add(m[i + 4], m[i + 5], m[i + 6]);
      s.add(m[i + 8], m[i + 9], m[i + 10]);
    }
  };
  const entryIds = Array.from(computed.entries.refs, id);
  for (const item of computed.items) {
    if (!item.geometry) continue;
    const material = String(item.material).replace(/^tile:plaza:\d+$/, 'tile:plaza');
    if (material === 'tile:landcover') continue;
    const position = item.geometry.attributes.position.array;
    if (item.type === 'batch') {
      ranged(`batch|${material}`, position, Array.from(item.entries, e => entryIds[e]), item.ends);
    } else if (item.type === 'landmarks') {
      // Indexed landmark batches (architecture.js createLandmarkBatches): entry i owns triangles [ends[i-1], ends[i]).
      Array.from(item.entries).forEach((e, i) => triangles(`landmark|${material}|${id(computed.landmarks.refs[e])}|${item.list}`,
        position, item.geometry.index, i ? item.ends[i - 1] : 0, item.ends[i]));
    } else {
      triangles(`mesh|${material}|${item.feature >= 0 ? id(item.feature) : '-'}|${item.visible === false ? 'hidden' : ''}`, position, item.geometry.index);
    }
  }
  const street = (prefix, packed) => {
    for (const {kind, geometry, features, ends} of packed.surfaces) {
      ranged(`${prefix}|${kind}`, geometry.attributes.position.array, Array.from(features, id), ends);
    }
    for (const {kind, matrices, features} of packed.furniture) {
      Array.from(features, id).forEach((fid, i) => instances(`${prefix}-furniture|${kind}|${fid}`, matrices.subarray(i * 16, i * 16 + 16)));
    }
  };
  street('street', computed.street);
  for (const deck of computed.decks) street(`deck:${deck.id}:${deck.blind}`, deck.street);
  for (const cell of computed.vegetation) {
    for (let i = 0; i < cell.n; i++) {
      const fid = id(cell.refs[i]);
      instances(`tree|${fid}`, cell.matrix.subarray(i * 16, i * 16 + 16));
      instances(`stem|${fid}`, cell.stem.subarray(i * 16, i * 16 + 16));
      if (cell.hasPit[i]) instances(`pit|${fid}`, cell.pit.subarray(i * 16, i * 16 + 16));
    }
  }
  return groups;
}

// Differences between two signature maps: total weight (area in m², or instance count) beyond 0.2% + 0.001,
// or a weighted centroid more than `tolerance` metres apart. Float32 storage of the same vertex differs by up
// to 6e-5 m between the two frames, which moves the area of thin strips by a few 1e-4.
export function compareSignatures(expected, actual, tolerance = 5e-3) {
  const problems = [];
  for (const key of new Set([...expected.keys(), ...actual.keys()])) {
    const a = expected.get(key), b = actual.get(key);
    if (!a || !b) {
      problems.push({key, issue: a ? 'missing in tiles' : 'only in tiles', weight: (a ?? b).n});
      continue;
    }
    if (Math.abs(a.n - b.n) > 2e-3 * a.n + 1e-3) {
      problems.push({key, issue: 'weight', expected: a.n, actual: b.n});
      continue;
    }
    if (!a.n) continue;
    for (let i = 0; i < 3; i++) {
      const offset = Math.abs(a.sum[i] / a.n - b.sum[i] / b.n);
      if (offset > tolerance) {
        problems.push({key, issue: 'position', axis: 'xyz'[i], offset});
        break;
      }
    }
  }
  return problems;
}
