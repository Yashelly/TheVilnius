import assert from 'node:assert/strict';
import test from 'node:test';
import {buildChunk, decodeChunk, NO_OWNER, objectJitter, ownerCode, readObject, SOFT_JITTER, softenColour} from '../src/massing-decode.js';
import {HAZE2, haze2At, haze2Length, patchFogChunk} from '../src/haze2.js';
import {currentMassingJob, visibleLevel, chooseLevel, coveredChunks, coveredRectangle, drawnLeaves, openingRequested} from '../src/massing.js';
import {BACKDROP_CUT_GLSL, backdropMaterial} from '../src/massing-arrive.js';

// A chunk in the docs/MASSING-FORMAT.md draft 2 layout, from plain objects (synthetic, for these tests only).
function encode({layer = 1, column = 0, row = 0, objects}) {
  const rings = objects.flatMap(o => o.rings), vertices = objects.flatMap(o => o.vertices), triangles = objects.flatMap(o => o.triangles);
  const align = n => n + ((4 - n % 4) % 4);
  const ringsAt = 32 + 28 * objects.length, verticesAt = align(ringsAt + 2 * rings.length), trianglesAt = align(verticesAt + 6 * vertices.length);
  const buffer = new ArrayBuffer(trianglesAt + 6 * triangles.length), view = new DataView(buffer);
  [...'VTMS'].forEach((c, i) => view.setUint8(i, c.charCodeAt(0)));
  view.setUint16(4, 1, true); view.setUint8(6, layer); view.setInt32(8, column, true); view.setInt32(12, row, true);
  view.setUint32(16, objects.length, true); view.setUint32(20, vertices.length, true); view.setUint32(24, triangles.length, true); view.setUint32(28, rings.length, true);
  objects.forEach((o, i) => {
    const at = 32 + 28 * i;
    view.setUint16(at, o.vertices.length, true); view.setUint16(at + 2, o.triangles.length, true); view.setUint8(at + 4, o.rings.length);
    view.setInt16(at + 8, o.base, true);
    o.roof.forEach((v, k) => view.setUint8(at + 10 + k, v)); o.wall.forEach((v, k) => view.setUint8(at + 13 + k, v));
    view.setUint16(at + 16, o.eave ?? 0, true); view.setInt16(at + 18, o.leaf?.[0] ?? NO_OWNER, true); view.setInt16(at + 20, o.leaf?.[1] ?? NO_OWNER, true);
  });
  rings.forEach((v, i) => view.setUint16(ringsAt + 2 * i, v, true));
  vertices.forEach(([x, z, y], i) => { view.setInt16(verticesAt + 6 * i, x, true); view.setInt16(verticesAt + 6 * i + 2, z, true); view.setInt16(verticesAt + 6 * i + 4, y, true); });
  triangles.forEach(([a, b, c], i) => { view.setUint16(trianglesAt + 6 * i, a, true); view.setUint16(trianglesAt + 6 * i + 2, b, true); view.setUint16(trianglesAt + 6 * i + 4, c, true); });
  return buffer;
}

// A 10 m square as the format stores it: ring counter-clockwise in (x, z), roof triangles counter-clockwise seen
// from above (z south, so clockwise in (x, z)); 6 m flat roof, base 2 m above datum.
const square = {rings: [4], vertices: [[0, 0, 60], [100, 0, 60], [100, 100, 60], [0, 100, 60]], triangles: [[0, 2, 1], [0, 3, 2]],
  base: 20, roof: [200, 100, 50], wall: [220, 210, 190], leaf: [1, 2]};

const normalY = (p, a, b, c) => {
  const v = k => [p[3 * k], p[3 * k + 1], p[3 * k + 2]];
  const [A, B, C] = [v(a), v(b), v(c)], u = B.map((x, i) => x - A[i]), w = C.map((x, i) => x - A[i]);
  return [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
};

test('decode reads the header and object records in place', () => {
  const chunk = decodeChunk(encode({column: 3, row: -5, objects: [square]}));
  assert.deepEqual([chunk.header.column, chunk.header.row, chunk.header.objects, chunk.header.vertices, chunk.header.triangles, chunk.header.rings], [3, -5, 1, 4, 2, 1]);
  const o = readObject(chunk, 0);
  assert.equal(o.base, 20);
  assert.deepEqual(o.leaf, [1, 2]);
  assert.throws(() => decodeChunk(new ArrayBuffer(40)), /magic/);
});

test('build keeps roof vertices, adds a top and a foot per ring vertex, and faces roofs up and walls out', () => {
  const built = buildChunk(decodeChunk(encode({objects: [square]})));
  assert.equal(built.vertices, 4 + 2 * 4);
  assert.equal(built.triangles, 2 + 2 * 4);
  const p = built.positions;
  // Roof: y = base + top (decimetres above datum); walls go down to base - 0.5 m.
  assert.equal(p[1], 80);
  assert.equal(Math.min(...[...p].filter((_, i) => i % 3 === 1)), 15);
  for (let t = 0; t < 2; t++) assert.ok(normalY(p, ...built.index.slice(3 * t, 3 * t + 3))[1] > 0, 'roof faces up');
  // The first wall (edge from (0, 0) to (10, 0)): the square lies at +z, so its outward normal is -z.
  const n = normalY(p, ...built.index.slice(6, 9));
  assert.ok(n[2] < 0 && Math.abs(n[0]) < 1e-9 && Math.abs(n[1]) < 1e-9);
  // Colours: sRGB bytes, roof then wall; alpha is the owner code.
  assert.deepEqual([...built.colors.slice(0, 4)], [200, 100, 50, ownerCode(0, 0, 1, 2)]);
  assert.deepEqual([...built.colors.slice(16, 19)], [220, 210, 190]);
  assert.ok(built.index instanceof Uint16Array);
});

test('m2 softening moves colours toward the chunk mean, varies lightness per block and leaves m1 alone', () => {
  const red = {...square, roof: [200, 60, 40], leaf: null}, grey = {...square, roof: [120, 120, 120], leaf: null,
    vertices: square.vertices.map(([x, z, y]) => [x + 200, z, y])};
  const m2 = buildChunk(decodeChunk(encode({layer: 2, objects: [red, grey]})), {soften: true});
  const raw = buildChunk(decodeChunk(encode({layer: 2, objects: [red, grey]})));
  assert.deepEqual([...raw.colors.slice(0, 3)], [200, 60, 40]);
  const soft = [...m2.colors.slice(0, 3)];
  assert.ok(soft[0] < 200 && soft[1] > 60, `red softened toward the mean: ${soft}`);
  const m1 = buildChunk(decodeChunk(encode({layer: 1, objects: [red]})), {soften: true});
  assert.deepEqual([...m1.colors.slice(0, 3)], [200, 60, 40]);
  // Same colour and mean: only the per-block lightness changes, within +-SOFT_JITTER.
  for (let i = 0; i < 50; i++) {
    const j = objectJitter(3, -2, i);
    assert.ok(Math.abs(j - 1) <= SOFT_JITTER + 1e-9);
    const [r] = softenColour([100, 100, 100], [100, 100, 100], j);
    assert.ok(Math.abs(r - 100 * j) <= 0.5);
  }
  assert.notEqual(objectJitter(0, 0, 1), objectJitter(0, 0, 2));
});

test('haze 2: the target haze at the look point at every zoom, rising with depth and capped at the horizon', () => {
  for (const d of [300, 1200, 4800, 19200]) {
    assert.ok(Math.abs(haze2At(d, d) - HAZE2.target) < 1e-12);
    let previous = 0;
    for (let z = 0; z <= 200 * d; z += d / 4) { const h = haze2At(z, d); assert.ok(h >= previous && h <= HAZE2.cap); previous = h; }
    assert.ok(HAZE2.cap - haze2At(1e9, d) < 1e-9);
  }
  assert.ok(Math.abs(haze2Length(1000) - 1000 / -Math.log(0.75)) < 1e-9);
  // The shader chunk: a negative fogNear selects haze 2, a positive one keeps the linear band.
  const chunk = {fog_fragment: 'x\nfloat fogFactor = smoothstep( fogNear, fogFar, vFogDepth );\ny'};
  patchFogChunk(chunk, 0.5);
  assert.match(chunk.fog_fragment, /fogNear < 0\.0 \? 0\.5000 \* \( 1\.0 - exp\( vFogDepth \/ fogNear \) \) : smoothstep/);
  assert.throws(() => patchFogChunk({fog_fragment: 'changed'}), /fog chunk changed/);
});

test('owner codes cover the chunk leaves with one leaf of margin', () => {
  assert.equal(ownerCode(3, -5, NO_OWNER, NO_OWNER), 0);
  assert.equal(ownerCode(3, -5, 11, -21), 1);           // column 3 → leaves 12..15, window from 11; row -5 → -20..-17, from -21
  assert.equal(ownerCode(3, -5, 16, -16), 36);
  assert.equal(ownerCode(3, -5, 17, -18), -1);          // outside: counted, never hidden
  const built = buildChunk(decodeChunk(encode({column: 3, row: -5, objects: [{...square, leaf: [20, -18]}]})));
  assert.equal(built.ownerOutside, 1);
  assert.equal(built.colors[3], 0);
});

test('the level follows the projected geometric error, with hysteresis and m1 where a leaf is drawn', () => {
  const chunk = {m1: {geometric_error_m: 1.5}, m2: {geometric_error_m: 40}};
  const scale = 1207;
  assert.equal(chooseLevel(chunk, 1000, scale, 16), 'm1');
  assert.equal(chooseLevel(chunk, 10000, scale, 16), 'm2');
  const edge = 40 * scale / 16;  // projected error exactly at the target
  assert.equal(chooseLevel(chunk, edge * 1.05, scale, 16, 'm1'), 'm1');
  assert.equal(chooseLevel(chunk, edge * 1.05, scale, 16, 'm2'), 'm2');
  assert.equal(chooseLevel(chunk, 10000, scale, 16, null, true), 'm1');
  assert.equal(chooseLevel({m2: chunk.m2}, 100, scale, 16), 'm2');
});

test('overview keeps the near chunk until its landmark overlay is ready', () => {
  const ready = {state:'loaded'}, entry = {landmarks:{}};
  const layers = {m1:ready,m2:ready,landmarks:{state:'loading'}};
  assert.equal(visibleLevel('m2',entry,layers),'m1');
  assert.equal(visibleLevel('m2',{},layers),'m2');
  assert.equal(visibleLevel('m2',entry,{m2:ready}),'m2');
  layers.landmarks = ready;
  assert.equal(visibleLevel('m2',entry,layers),'m2');
  assert.equal(visibleLevel('m1',entry,layers),'m1');
  assert.equal(visibleLevel(null,entry,layers),null);
});

test('drawn leaves: built leaves, displayed parents, and a cross-fade only when both sides are there', () => {
  const leaf = (column, row, extra = {}) => ({state: 'built', displayed: true, entry: {column, row}, ...extra});
  const parent = {state: 'built', displayed: true, entry: {parent: true, leaves: [{column: 4, row: 4}, {column: 5, row: 4}]}};
  const keys = drawnLeaves([leaf(1, 1), leaf(2, 2, {displayed: false}), parent, leaf(7, 7, {fadingOn: true})]);
  assert.deepEqual([...keys].sort(), ['1,1', '4,4', '5,4']);
  const out = leaf(7, 7, {displayed: false, fadingOn: true, result: {group: {visible: true}}});
  assert.ok(drawnLeaves([leaf(7, 7, {fadingOn: true}), out]).has('7,7'));
  const partial = (x,y) => leaf(7,7,{fadingOn:true,fade:{value:{x,y}}});
  // Unsynchronised or reversed fades leave the fallback visible until the masks meet.
  assert.equal(drawnLeaves([partial(.2,0),partial(.6,1)]).size,0);
  assert.equal(drawnLeaves([partial(.8,0),partial(.6,0)]).size,0);
  assert.ok(drawnLeaves([partial(.8,0),partial(.6,1)]).has('7,7'));
  assert.equal(drawnLeaves([leaf(1,1,{prepared:false})]).size,0);
});

test('the densest sample chunk decodes and builds, when the harness sample is present', async t => {
  const {readdirSync, readFileSync, existsSync} = await import('node:fs');
  const dir = process.env.MASSING_SAMPLE;
  if (!dir || !existsSync(dir)) { t.skip('set MASSING_SAMPLE to a massing directory'); return; }
  for (const file of readdirSync(dir).filter(f => /^massing-(m1|m2|landmarks|canopy)-3--5-/.test(f))) {
    const bytes = readFileSync(`${dir}/${file}`);
    const built = buildChunk(decodeChunk(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)));
    assert.ok(built.triangles > 0, file);
    assert.equal(built.overflow, 0, file);
    for (const k of built.index) assert.ok(k < built.vertices);
    // Roofs face up as built (the format's winding) and walls are vertical. The harness build of 2026-12-09 has a
    // few mis-wound roof triangles (87 of 538 305 in m1 citywide, REPORT.md), so allow one in a thousand.
    let down = 0;
    for (let t = 0; t < built.triangles; t++) if (normalY(built.positions, ...built.index.slice(3 * t, 3 * t + 3))[1] < 0) down++;
    assert.ok(down <= built.triangles / 1000, `${file}: ${down} triangles face down`);
  }
});

test('arrival: the foot flag marks only wall feet and keeps the owner code', async () => {
  const {FOOT_FLAG} = await import('../src/massing-decode.js');
  const plain = buildChunk(decodeChunk(encode({column: 3, row: -5, objects: [{...square, leaf: [13, -19]}]})));
  const flagged = buildChunk(decodeChunk(encode({column: 3, row: -5, objects: [{...square, leaf: [13, -19]}]})), {footFlag: true});
  assert.deepEqual(flagged.positions, plain.positions);
  for (let v = 0; v < plain.vertices; v++) {
    const a = plain.colors[4 * v + 3], b = flagged.colors[4 * v + 3], foot = plain.positions[3 * v + 1] === 15;
    assert.equal(b & 127, a);
    assert.equal(Boolean(b & FOOT_FLAG), foot);
  }
});

test('arrival: leaves start at most ARRIVE_PER_WINDOW per duration, ghosts wait, the opening view does not animate', async () => {
  const {ARRIVE_PER_WINDOW, ARRIVE_VARIANTS, arriveVariant, createArrivalClock, scanLeaves} = await import('../src/massing-arrive.js');
  assert.equal(arriveVariant('b'), 'b');
  assert.equal(arriveVariant('x'), null);
  assert.equal(arriveVariant('1'), 'h', '?arrive=1 is the hybrid');
  assert.ok(ARRIVE_VARIANTS.h.seconds <= 0.5 && ARRIVE_VARIANTS.h.hybrid);
  const rect = [0, 0, 8, 8];
  const leaf = (column, row, extra = {}) => ({state: 'built', displayed: true, entry: {column, row}, ...extra});
  const present = new Uint8Array(64), awaited = new Uint8Array(64);
  scanLeaves([leaf(1, 1), {state: 'idle', wanted: true, entry: {parent: true, leaves: [{column: 2, row: 2}, {column: 1, row: 1}]}}], rect, present, awaited);
  assert.equal(present[9], 1);
  assert.equal(awaited[18], 1);
  assert.equal(awaited[9], 0, 'a present leaf is not waiting');

  const clock = createArrivalClock(rect, 'c');
  clock.update([leaf(0, 0)], 5, true);
  assert.ok(clock.leafState(0).end <= 5, 'the opening view is already arrived');
  clock.update([leaf(0, 0), {state: 'idle', wanted: true, entry: {column: 7, row: 7}}], 6, false);
  assert.equal(clock.ghosts, 1);
  assert.equal(clock.leafState(63).waiting, 6);
  // Ten leaves at once: starts spaced by seconds / ARRIVE_PER_WINDOW, at most one second late.
  const many = Array.from({length: 10}, (_, k) => leaf(k % 8, 1 + Math.floor(k / 8)));
  clock.update([leaf(0, 0), ...many, {state: 'idle', wanted: true, entry: {column: 7, row: 7}}], 7, false);
  const starts = many.map(r => clock.leafState(r.entry.row * 8 + r.entry.column).start).sort((a, b) => a - b);
  const gap = ARRIVE_VARIANTS.c.seconds / ARRIVE_PER_WINDOW;
  for (let k = 1; k < starts.length; k++) assert.ok(starts[k] - starts[k - 1] <= gap + 1e-5);
  assert.equal(starts[0], 7);
  assert.ok(starts.at(-1) <= 8 + 1e-5);
  assert.ok(clock.inProgress(7.01) <= ARRIVE_PER_WINDOW);
  // The waiting leaf arrives: its waiting time is kept (it was a ghost), the start is set.
  clock.update([leaf(0, 0), ...many, leaf(7, 7)], 9, false);
  assert.equal(clock.leafState(63).waiting, 6);
  assert.ok(clock.leafState(63).start >= 9);
  // It goes away: no start, no waiting.
  clock.update([leaf(0, 0)], 20, false);
  assert.ok(clock.leafState(63).start < -1000 && clock.leafState(63).waiting < -1000);
  clock.dispose();
});

test('backdrop cut: a chunk counts as covered as soon as its own massing shows, one chunk at a time', () => {
  const entries = [{column: -2, row: 0}, {column: -1, row: 0}, {column: 0, row: 1}];
  const rect = coveredRectangle(entries);
  assert.deepEqual(rect, [-2, 0, 3, 2]);
  const data = new Uint8Array(rect[2] * rect[3]);
  const chunks = entries.map(entry => ({entry, shown: null}));
  assert.equal(coveredChunks(chunks, rect, data), false);
  chunks[1].shown = 'm1';  // the nearest chunk arrives first: only its byte flips
  assert.equal(coveredChunks(chunks, rect, data), true);
  assert.deepEqual([...data], [0, 255, 0, 0, 0, 0]);
  chunks[2].shown = 'm2';
  coveredChunks(chunks, rect, data);
  assert.deepEqual([...data], [0, 255, 0, 0, 0, 255]);
  assert.equal(coveredChunks(chunks, rect, data), false, 'no change, no texture upload');
  chunks[1].shown = null;  // released: the pale boxes come back there
  coveredChunks(chunks, rect, data);
  assert.equal(data[1], 0);
  // A predicate can hold every chunk back (the intro's awaitAll).
  coveredChunks(chunks, rect, data, () => false);
  assert.deepEqual([...data], [0, 0, 0, 0, 0, 0]);
});

test('backdrop cut: the material drops fragments in covered chunks with and without ?arrive, and keeps the base look', async () => {
  const THREE = await import('three');
  for (const variant of [null, 'h']) {
    const original = new THREE.MeshLambertMaterial();
    original.onBeforeCompile = shader => { shader.fragmentShader = shader.fragmentShader.replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n// base mask'); };
    const material = backdropMaterial(original, variant, {massFrame: {value: new THREE.Vector2()}, massChunk: {value: 2000}});
    const shader = {uniforms: {}, vertexShader: '#include <project_vertex>', fragmentShader: '#include <clipping_planes_fragment>\n#include <color_fragment>\n#include <opaque_fragment>'};
    material.onBeforeCompile(shader);
    assert.ok(shader.fragmentShader.includes(BACKDROP_CUT_GLSL.trim().split('\n')[0].trim()));
    assert.ok(shader.fragmentShader.includes('// base mask'), 'the base layer\'s own patch still runs');
    assert.ok(shader.vertexShader.includes('vArriveWorld ='));
    // Without ?arrive the colour and output are untouched: no look change, only the cut.
    assert.equal(shader.fragmentShader.includes('massGround'), variant !== null);
    assert.equal(material.transparent, false);
    assert.match(material.customProgramCacheKey(), new RegExp(`backdrop-cut-${variant ?? 'none'}`));
  }
});

test('opening view: a chunk whose chosen level is requested counts as covered, so no pale box stands while it loads', () => {
  const chunk = state => ({entry: {column: 0, row: 0}, level: 'm1', shown: null, layers: state ? {m1: {state}} : {}});
  assert.equal(openingRequested(chunk('queued')), true);
  assert.equal(openingRequested(chunk('loading')), true);
  assert.equal(openingRequested(chunk('failed')), false, 'a failed chunk shows the backdrop');
  assert.equal(openingRequested(chunk(null)), false, 'not requested yet');
  assert.equal(openingRequested({...chunk('loading'), level: null}), false, 'out of range');
  const rect = coveredRectangle([{column: 0, row: 0}]);
  const data = new Uint8Array(1);
  coveredChunks([chunk('loading')], rect, data, c => Boolean(c.shown) || openingRequested(c));
  assert.equal(data[0], 255);
});

test('the massing index defaults to the bundle beside the tiles, and the primed camera selects at its own drawing height', async () => {
  const {resolveMassingIndex} = await import('../src/massing.js');
  globalThis.location ??= {href: 'http://example.test/'};
  const seen = [];
  const fetchJson = async url => { seen.push(url); return url.endsWith('massing.json') ? {file: 'massing-0123456789abcdef.json'} : {kind: 'city-massing', version: 1}; };
  const {url} = await resolveMassingIndex({manifest: {}, baseUrl: 'http://example.test/generated/vilnius-tiles/scene.json', fetchJson});
  assert.equal(seen[0], 'http://example.test/generated/vilnius-massing/massing.json');
  assert.equal(url, 'http://example.test/generated/vilnius-massing/massing-0123456789abcdef.json');
  assert.equal(await resolveMassingIndex({manifest: {}, baseUrl: 'http://example.test/scene.json', fetchJson}), null, 'no tiles folder, no guess');
  // The same chunk at the same distance picks the same level whether the height comes from the primed camera or the canvas.
  const chunk = {m1: {}, m2: {geometric_error_m: 20}};
  const scale = height => height / (2 * Math.tan(21 * Math.PI / 180));
  assert.equal(chooseLevel(chunk, 3000, scale(1119), 16), chooseLevel(chunk, 3000, scale(1119), 16));
  assert.notEqual(chooseLevel(chunk, 1500, scale(1119), 16), chooseLevel(chunk, 1500, scale(500), 16), 'a different height can change the level');
});

test('a clock tower replaces only one exact owner in the preview and far landmarks', async () => {
  const {readFileSync} = await import('node:fs');
  const catalog=JSON.parse(readFileSync(new URL('../../configs/vilnius-massing-profiles.json',import.meta.url)));
  const tower={...square,leaf:[4,3],eave:518,
    vertices:[[-9684,5817,518],[-9542,5817,518],[-9542,5959,518],[-9684,5959,518]]};
  for (const layer of [1,3]) {
    const raw=encode({layer,column:1,row:0,objects:[tower]});
    const chunk=decodeChunk(raw);
    assert.deepEqual(buildChunk(chunk,{catalog}),buildChunk(chunk),'ordinary geometry left alone');
    chunk.view.setUint8(38,255);
    const mesh=buildChunk(chunk,{catalog,datum:106.5,footFlag:true});
    assert.ok(mesh.vertices>100 && mesh.vertices<1000);
    assert.ok(mesh.index.every(i=>i<mesh.vertices));
    assert.equal(mesh.triangles*3,mesh.index.length);
    assert.equal(Math.max(...mesh.positions.filter((v,i)=>i%3===1)),446);
    assert.equal(mesh.owned,1);
    for(let i=3;i<mesh.colors.length;i+=4) assert.equal(mesh.colors[i]&63,ownerCode(1,0,4,3));
    const pair=decodeChunk(encode({layer,column:1,row:0,objects:[tower,tower]}));
    pair.view.setUint8(38,255); pair.view.setUint8(66,255);
    assert.deepEqual(buildChunk(pair,{catalog}),buildChunk(pair),'ambiguous match left alone');
  }
});

test('flight eviction cancels queued work and late replies even if the same layer is requested again', () => {
  for (const state of ['queued', 'loading']) {
    const slot = {state}, chunk = {layers: {m1: slot}};
    const job = {slot, chunk, layer: 'm1'};
    assert.equal(currentMassingJob(job, state), true);
    delete chunk.layers.m1;
    assert.equal(currentMassingJob(job, state), false);
    chunk.layers.m1 = {state};
    assert.equal(currentMassingJob(job, state), false);
    assert.equal(currentMassingJob({...job, slot: chunk.layers.m1}, state), true);
  }
});
