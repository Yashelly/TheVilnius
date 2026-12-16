// Prefetch of HLOD parent inputs (parent-prefetch.js, R8 follow-up): downloads start when the manager selects
// the parents, a bounded number at a time and nearest first; a parent job reaches a worker only once its inputs
// have arrived, with the bodies transferred; nothing is kept after a job takes them; unwanted or aborted inputs
// are dropped.
import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {createPrefetcher, workerFetch} from '../src/parent-prefetch.js';
import {createTileBuilder} from '../src/tile-build.js';
import {createTileManager} from '../src/tiles.js';

const flush = () => new Promise(resolve => setTimeout(resolve, 0));

// A fetch stub: each URL answers when released; bodies are 100 bytes.
function network() {
  const started = [], aborted = [], pending = new Map();
  const fetch = (url, signal) => new Promise((resolve, reject) => {
    started.push(url);
    pending.set(url, {resolve: () => resolve(new TextEncoder().encode(JSON.stringify({url, pad: 'x'.repeat(80)})).buffer), reject});
    signal.addEventListener('abort', () => { aborted.push(url); reject(Object.assign(new Error('abort'), {name: 'AbortError'})); });
  });
  const release = async (urls = [...pending.keys()], ok = true) => {
    for (const url of urls) {
      const p = pending.get(url);
      pending.delete(url);
      if (ok) p?.resolve(); else p?.reject(new Error('404'));
    }
    await flush();
  };
  return {fetch, started, aborted, pending, release};
}

test('prefetcher downloads wanted inputs nearest first, at most `concurrency` at a time', async () => {
  const net = network();
  let readyCalls = 0;
  const p = createPrefetcher({fetch: net.fetch, concurrency: 2, onReady: () => readyCalls++});
  p.want(['a', 'b', 'c', 'd']);
  assert.deepEqual(net.started, ['a', 'b']);
  await net.release(['a']);
  assert.deepEqual(net.started, ['a', 'b', 'c']);
  assert.equal(readyCalls, 1);
  assert.ok(p.ready(['a']));
  assert.ok(!p.ready(['a', 'b']));
  assert.ok(p.bytes > 0);
  // Inputs of a queued job jump ahead of merely wanted ones.
  p.claim(['e']);
  await net.release(['b']);
  assert.deepEqual(net.started, ['a', 'b', 'c', 'e']);
});

test('taking inputs hands over the bodies and keeps nothing; a taken input is not downloaded again', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch, concurrency: 8});
  p.want(['a', 'b']);
  p.claim(['a', 'b']);
  await net.release();
  const held = p.bytes;
  assert.ok(held > 0);
  const [a, b] = p.take(['a', 'b']);
  assert.ok(a instanceof ArrayBuffer && b instanceof ArrayBuffer);
  assert.equal(a.byteLength + b.byteLength, held);
  assert.equal(p.bytes, 0);
  // Still wanted (the parent is building): the same list does not start the download again.
  p.want(['a', 'b']);
  assert.deepEqual(net.started, ['a', 'b']);
  // Once no longer wanted, the markers go too.
  p.want([]);
  assert.equal(p.size, 0);
  // A new job for the same input (rebuilt after an abort) downloads it again.
  p.want(['a']);
  p.claim(['a']);
  assert.equal(net.started.filter(url => url === 'a').length, 2);
  p.want([]);
  assert.equal(p.size, 1);   // claimed: kept
});

test('inputs no longer wanted are dropped (running downloads aborted) unless a queued job claims them', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch, concurrency: 8});
  p.want(['a', 'b', 'c']);
  p.claim(['c']);
  await net.release(['a']);
  p.want(['d']);
  assert.deepEqual(net.aborted, ['b']);
  assert.equal(p.state('a'), null);
  assert.equal(p.state('b'), null);
  assert.equal(p.state('c'), 'loading');
  assert.equal(p.bytes, 0);
  await net.release(['c']);
  assert.ok(p.bytes > 0);
  p.release(['c']);
  assert.equal(p.state('c'), null);
  assert.equal(p.bytes, 0);
  assert.equal(p.loading, 1);   // d
  p.clear();
  assert.equal(p.size, 0);
  assert.equal(p.loading, 0);
});

test('a failed download counts as arrived and is taken as null (the worker fetches it itself)', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch});
  p.claim(['a', 'b']);
  await flush();   // claims start downloads after the current task
  await net.release(['a'], false);
  await net.release(['b']);
  assert.ok(p.ready(['a', 'b']));
  const [a, b] = p.take(['a', 'b']);
  assert.equal(a, null);
  assert.ok(b instanceof ArrayBuffer);
  assert.equal(p.size, 0);
});

test('two claims on one input: the first take copies, the second takes the body', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch});
  p.claim(['a']);
  p.claim(['a']);
  await flush();
  await net.release();
  const [first] = p.take(['a']);
  assert.ok(p.bytes > 0);
  const [second] = p.take(['a']);
  assert.equal(first.byteLength, second.byteLength);
  assert.equal(p.bytes, 0);
  assert.equal(p.size, 0);
  assert.equal(net.started.length, 1);
});

// Builder with stub workers: tile workers record what each job posts and answer with an error (no real build
// needed); the prefetch worker (parent-fetch-worker.js) downloads through `net`.
function stubWorkers(net) {
  const posts = [];
  class StubWorker {
    constructor(url) {
      this.onmessage = null;
      this.fetcher = String(url).endsWith('parent-fetch-worker.js');
      this.controllers = new Map();
    }
    postMessage(data, transfer = []) {
      if (this.fetcher) {
        if (data.abort !== undefined) return this.controllers.get(data.abort)?.abort();
        const controller = new AbortController();
        this.controllers.set(data.id, controller);
        net.fetch(data.url, controller.signal).then(buffer => this.onmessage?.({data: {id: data.id, buffer}}),
          error => this.onmessage?.({data: {id: data.id, error: error.message}}));
        return;
      }
      posts.push({data, transfer});
      setTimeout(() => this.onmessage?.({data: {id: data.id, error: 'stub'}}), 0);
    }
    terminate() {}
  }
  return {posts, StubWorker};
}

test('builder posts a runtime parent job only once its prefetched inputs arrived, transferring them', async (t) => {
  const net = network();
  const {posts, StubWorker} = stubWorkers(net);
  const saved = globalThis.Worker;
  globalThis.Worker = StubWorker;
  t.after(() => { globalThis.Worker = saved; });
  const builder = createTileBuilder({manifest: {}, shared: {info: {}}, workers: 2});
  const spec = {urls: ['http://x/tile-0-0.json', 'http://x/tile-0-1.json'], level: 1, column: 0, row: 0, baked: null};
  builder.prefetch([spec]);
  await flush();
  assert.deepEqual(net.started, spec.urls);
  const built = builder.buildParent(spec).catch(error => error.message);
  await flush();
  assert.equal(posts.length, 0);   // inputs not there yet
  await net.release([spec.urls[0]]);
  assert.equal(posts.length, 0);
  assert.ok(builder.prefetchStats().bytes > 0);
  await net.release([spec.urls[1]]);
  assert.equal(posts.length, 1);
  const {data, transfer} = posts[0];
  assert.equal(data.parent.buffers.length, 2);
  assert.deepEqual(transfer, data.parent.buffers);
  assert.deepEqual(JSON.parse(new TextDecoder().decode(data.parent.buffers[1])).url, spec.urls[1]);
  assert.equal(builder.prefetchStats().bytes, 0);
  assert.equal(await built, 'stub');
  // A queued parent aborted before its inputs arrive releases them (download aborted).
  const controller = new AbortController();
  const other = {...spec, urls: ['http://x/tile-1-0.json'], column: 1};
  const aborted = builder.buildParent(other, {signal: controller.signal}).catch(error => error.name);
  await flush();
  controller.abort();
  assert.equal(await aborted, 'AbortError');
  builder.prefetch([]);
  assert.deepEqual(net.aborted, ['http://x/tile-1-0.json']);
  assert.equal(builder.prefetchStats().entries, 0);
  builder.dispose();
});

// 4 × 4 grid of 500 m tiles: a far camera selects HLOD parents.
const origin = [25.255, 54.7];
const metresLon = 111320 * Math.cos(origin[1] * Math.PI / 180);
const lon = x => origin[0] + x / metresLon, lat = z => origin[1] - z / 111132;
const manifest = {version: 3, kind: 'city-tiles', origin, tile_size_m: 500, bbox: [lon(0), lat(2000), lon(2000), lat(0)], tiles: []};
for (let column = 0; column < 4; column++) {
  for (let row = 0; row < 4; row++) {
    manifest.tiles.push({column, row, bbox: [lon(column * 500), lat((row + 1) * 500), lon((column + 1) * 500), lat(row * 500)],
      file: `tile-${column}-${row}.json`});
  }
}

test('the manager hands the inputs of the wanted parents to the builder in the update that selects them', () => {
  const calls = [];
  const builder = {
    async build() { return new Promise(() => {}); },
    buildParent(spec) { calls.push(['build', spec.urls]); return new Promise(() => {}); },
    prefetch(parents) { calls.push(['prefetch', parents.flatMap(p => p.urls)]); },
  };
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
    fetchJson: () => new Promise(() => {})});
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
  camera.userData.viewportHeight = 200;
  camera.position.set(0, 60000, 60000);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  manager.update(camera, new THREE.Vector3(), 1e6);
  const parents = manager.wanted().filter(record => record.entry.parent);
  assert.ok(parents.length > 0);
  // One prefetch per update, after the jobs are queued (claims start downloads only after the current task,
  // so the prefetch order, nearest first, decides).
  const prefetches = calls.filter(([kind]) => kind === 'prefetch');
  assert.equal(prefetches.length, 1);
  assert.equal(calls.at(-1)[0], 'prefetch');
  const builds = calls.filter(([kind]) => kind === 'build').flatMap(([, urls]) => urls);
  assert.deepEqual([...prefetches[0][1]].sort(), [...builds].sort());
  assert.ok(prefetches[0][1].every(url => url.startsWith('http://localhost/x/tile-')));
  // An unchanged view does not prefetch again.
  manager.update(camera, new THREE.Vector3(), 1e6);
  assert.equal(calls.filter(([kind]) => kind === 'prefetch').length, 1);
});

test('prefetchFor starts the downloads of the selection update makes for the same camera: leaves first, then parent inputs', () => {
  const calls = [];
  const builder = {
    async build() { return new Promise(() => {}); },
    buildParent() { return new Promise(() => {}); },
    prefetch(parents, options = {}) { calls.push({parents: parents.flatMap(p => p.urls), ...options}); },
  };
  const fetched = [];
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
    fetchJson: url => { fetched.push(url); return new Promise(() => {}); }});
  // Close enough to the grid's corner that some leaves and some parents are selected.
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
  camera.userData.viewportHeight = 1000;
  camera.position.set(-1000, 900, -1000);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  const keys = manager.prefetchFor(camera, new THREE.Vector3(), 1e6);
  assert.equal(fetched.length, 0);              // nothing loaded or built yet
  assert.equal(manager.wanted().length, 0);
  manager.update(camera, new THREE.Vector3(), 1e6);
  assert.deepEqual(keys, manager.wanted().map(record => record.key));
  const leaves = manager.wanted().filter(record => !record.entry.parent);
  const parents = manager.wanted().filter(record => record.entry.parent);
  assert.ok(leaves.length > 0 && parents.length > 0);
  const [early, prime] = calls;
  assert.deepEqual(early.lead, leaves.map(record => `http://localhost/x/${record.entry.file}`));
  assert.deepEqual(early.parents, prime.parents);
  assert.equal(prime.lead, undefined);
});

test('an input that becomes a wanted leaf is kept and adopted, not downloaded again', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch});
  p.want(['a', 'b', 'c']);
  await net.release(['a']);
  // Camera moved closer: a and b are now leaves, c is gone.
  p.want([], {keep: ['a', 'b']});
  assert.deepEqual(net.aborted, ['c']);
  const a = await p.adopt('a');
  assert.ok(a instanceof ArrayBuffer && a.byteLength > 0);
  assert.equal(p.bytes, 0);
  const pending = p.adopt('b');
  await net.release(['b']);
  assert.ok((await pending).byteLength > 0);
  assert.equal(p.size, 0);
  assert.equal(p.loading, 0);
  assert.equal(p.adopt('a'), null);
  assert.equal(net.started.length, 3);
  // Claimed inputs are not adopted.
  p.claim(['d']);
  await flush();
  await net.release(['d']);
  assert.equal(p.adopt('d'), null);
});

test('jobs claimed in any order download in the wanted (nearest-first) order of the same update', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch, concurrency: 2});
  p.claim(['d']);
  p.claim(['c']);
  p.claim(['b']);
  p.want(['b', 'c', 'd']);
  await flush();
  assert.deepEqual(net.started, ['b', 'c']);
});

test('workerFetch: bodies come back from the prefetch worker; an abort is forwarded; dispose rejects the rest', async () => {
  const messages = [];
  let created = 0;
  const worker = {postMessage: data => messages.push(data), terminate() { this.terminated = true; }};
  const fetchBody = workerFetch(() => { created++; return worker; });
  assert.equal(created, 0);   // started on the first download
  const a = fetchBody('http://x/a.json');
  const controller = new AbortController();
  const b = fetchBody('http://x/b.json', controller.signal);
  const c = fetchBody('http://x/c.json');
  assert.equal(created, 1);
  assert.deepEqual(messages, [{id: 1, url: 'http://x/a.json'}, {id: 2, url: 'http://x/b.json'}, {id: 3, url: 'http://x/c.json'}]);
  const body = new ArrayBuffer(4);
  worker.onmessage({data: {id: 1, buffer: body}});
  assert.equal(await a, body);
  controller.abort();
  assert.deepEqual(messages.at(-1), {abort: 2});
  await assert.rejects(b, {name: 'AbortError'});
  worker.onmessage({data: {id: 2, buffer: new ArrayBuffer(1)}});   // late answer: ignored
  fetchBody.dispose();
  await assert.rejects(c, {name: 'AbortError'});
  assert.ok(worker.terminated);
});

test('lead downloads (near leaves at start-up) run alone: parent inputs start once every lead has arrived, even adopted ones', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch, concurrency: 8});
  p.want(['p1', 'p2'], {lead: ['a', 'b']});
  assert.deepEqual(net.started, ['a', 'b']);
  // The manager adopts a lead while it downloads (its leaf loads); the gate holds until it has arrived.
  const adopted = p.adopt('a');
  p.want(['p1', 'p2'], {keep: ['b']});
  await net.release(['b']);
  assert.deepEqual(net.started, ['a', 'b']);
  await net.release(['a']);
  assert.ok((await adopted).byteLength > 0);
  assert.deepEqual(net.started, ['a', 'b', 'p1', 'p2']);
  // A dropped lead does not hold the others back.
  const q = createPrefetcher({fetch: net.fetch, concurrency: 8});
  q.want(['p3'], {lead: ['c']});
  q.want(['p3']);
  assert.deepEqual(net.aborted, ['c']);
  assert.deepEqual(net.started.slice(4), ['c', 'p3']);
});

test('the builder sends near leaf jobs to the workers before runtime parents whose inputs are ready', async (t) => {
  const net = network();
  const {posts, StubWorker} = stubWorkers(net);
  const saved = globalThis.Worker;
  globalThis.Worker = StubWorker;
  t.after(() => { globalThis.Worker = saved; });
  const builder = createTileBuilder({manifest: {}, shared: {info: {}}, workers: 1});
  const spec = {urls: ['http://x/tile-0-0.json'], level: 1, column: 0, row: 0, baked: null};
  builder.prefetch([spec]);
  await net.release();
  // One worker, busy with a first leaf; then a parent (inputs ready) and a second leaf queue.
  builder.build({version: 3}).catch(() => {});
  builder.buildParent(spec).catch(() => {});
  builder.build({version: 3, second: true}).catch(() => {});
  for (let i = 0; i < 4; i++) await flush();
  assert.deepEqual(posts.map(({data}) => data.parent ? 'parent' : data.tile?.second ? 'leaf 2' : 'leaf 1'), ['leaf 1', 'leaf 2', 'parent']);
  builder.dispose();
});

test('nearReady resolves once the wanted leaves are built, while wanted parents still load', async () => {
  const parentJobs = [];
  const builder = {
    async build() { return {group: new THREE.Group(), bytes: 1}; },
    buildParent() { return new Promise(resolve => parentJobs.push(() => resolve({group: new THREE.Group(), bytes: 1}))); },
    prefetch() {},
  };
  const manager = createTileManager({manifest, baseUrl: 'http://localhost/x/scene.json', builder, parent: new THREE.Group(),
    fetchJson: async () => ({version: 3})});
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 1e6);
  camera.userData.viewportHeight = 1000;
  camera.position.set(-1000, 900, -1000);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  manager.update(camera, new THREE.Vector3(), 1e6);
  const leaves = manager.wanted().filter(record => !record.entry.parent);
  assert.ok(leaves.length > 0 && parentJobs.length > 0);
  let all = false;
  manager.ready().then(() => { all = true; });
  await manager.nearReady();
  assert.ok(leaves.every(record => record.state === 'built'));
  assert.ok(!manager.settled());
  assert.equal(all, false);
  for (const resolve of parentJobs) resolve();
  await manager.ready();
  assert.equal(all, true);
});

test('a hold (the base layer download) keeps parent inputs back until it settles; gate() resolves after leads and holds', async () => {
  const net = network();
  const p = createPrefetcher({fetch: net.fetch, concurrency: 8});
  let release;
  p.hold(new Promise(resolve => { release = resolve; }));
  p.want(['p1'], {lead: ['a']});
  let opened = false;
  p.gate().then(() => { opened = true; });
  await net.release(['a']);
  assert.deepEqual(net.started, ['a']);
  assert.equal(opened, false);
  release();
  await flush();
  assert.deepEqual(net.started, ['a', 'p1']);
  assert.equal(opened, true);
  // Without leads or holds the gate is open.
  assert.equal(await Promise.race([createPrefetcher({fetch: net.fetch}).gate().then(() => 'open'), flush().then(() => 'closed')]), 'open');
});
