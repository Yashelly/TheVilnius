// Side-by-side check of mid-level crowns and their impostors (PERFORMANCE.md Phase 3.2).
// Served by Vite; driven by scripts/check-impostors.mjs. Lighting matches main.js at noon.
import * as THREE from 'three';
import {buildVegetation} from '../src/vegetation.js';
import {
  addDitherFade,
  bakeImpostorAtlas,
  createFadeUniforms,
  createImpostorCaster,
  createImpostorMesh,
  midCrownSources,
  pixelScale,
  switchDistance,
  updateFadeUniforms,
} from '../src/tree-impostors.js';

const params = new URLSearchParams(location.search);
const width = Number(params.get('w') ?? 1360),
  height = Number(params.get('h') ?? 840);
const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
renderer.setPixelRatio(1);
renderer.setSize(width, height);
renderer.shadowMap.enabled = params.get('shadows') !== '0';
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.append(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#dce5e9');
const hemisphere = new THREE.HemisphereLight('#eef2fa', '#78766e', 2.12);
const sun = new THREE.DirectionalLight('#fff6ea', 2.13);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, {left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 200});
sun.shadow.camera.updateProjectionMatrix();
// main.js uses normalBias 1.1 for ~1.2 m texels; these texels are ~1.2 cm, so scale it down.
sun.shadow.normalBias = 0.02;
sun.shadow.bias = -0.0001;
sun.position.set(-0.65, 0.9, -0.38).multiplyScalar(60);
scene.add(hemisphere, sun, sun.target);
if (params.get('lights') === 'ambient') {
  hemisphere.visible = sun.visible = false;
  scene.add(new THREE.AmbientLight('#ffffff', 2.5));
}
const ground = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({color: '#8a8f7a', roughness: 1}));
ground.receiveShadow = true;
scene.add(ground);
const camera = new THREE.PerspectiveCamera(42, width / height, 1, 5000);

const t0 = performance.now();
const sources = await midCrownSources();
const atlas = bakeImpostorAtlas(renderer, sources, {msaa: Number(params.get('msaa') ?? 4), normalMipmaps: params.get('nmip') === '1', coverageFill: Number(params.get('fill') ?? 0.5), keepPixels: true});
const bakeMs = performance.now() - t0;
const fade = createFadeUniforms({threshold: 24, band: 8});
const impostorOptions = {alphaTest: Number(params.get('alphaTest') ?? 0.3), blend: params.get('blend') !== '0'};
// Thin dead branches need coverage, not a cut-out (see createImpostorMaterial).
const coverageFor = (name) => (params.has('a2c') ? params.get('a2c') === '1' : name === 'dead');

const trees = {};
for (const {name} of sources) {
  const feature = {id: 'demo-' + name, geometry: {type: 'Point', coordinates: [0, 0]}, properties: {kind: 'tree', form: name, height_m: 10}};
  const {vegetation} = buildVegetation([feature], (p) => p, () => 0);
  const overview = vegetation.children.find((m) => m.name === name + ' overview');
  const matrix = new THREE.Matrix4(),
    color = new THREE.Color();
  overview.getMatrixAt(0, matrix);
  overview.getColorAt(0, color);
  // The mid crown with the 'near' dither (a clone, so the shared near-spray material stays untouched).
  const form = atlas.forms[name];
  const midDither = overview.material.clone();
  midDither.onBeforeCompile = overview.material.onBeforeCompile;
  addDitherFade(midDither, {role: 'mid', useNear: false, shared: fade, center: form.unit.center, span: form.unit.span});
  const options = {...impostorOptions, alphaToCoverage: coverageFor(name)};
  const impostor = createImpostorMesh(atlas, name, 1, options);
  const impostorDither = createImpostorMesh(atlas, name, 1, {...options, fade: {shared: fade}});
  const caster = createImpostorCaster(atlas, name, 1);
  for (const mesh of [impostor, impostorDither, caster]) {
    mesh.setMatrixAt(0, matrix);
    mesh.setColorAt?.(0, color);
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }
  const trunk = vegetation.children.find((m) => m.name === 'Trunks');
  scene.add(vegetation, impostor, impostorDither, caster);
  trees[name] = {vegetation, overview, trunk, impostor, impostorDither, caster, midDither, midMaterial: overview.material, matrix, color, form};
}

function show(name, variant) {
  for (const [key, t] of Object.entries(trees)) {
    const on = key === name;
    t.vegetation.visible = on && variant !== 'none';
    t.overview.visible = on && variant !== 'impostor';
    t.overview.material = variant === 'dither' ? t.midDither : t.midMaterial;
    t.overview.castShadow = variant === 'mid' || variant === 'dither';
    t.impostor.visible = on && variant === 'impostor';
    t.impostorDither.visible = on && variant === 'dither';
    t.caster.visible = on && variant === 'impostor' && params.get('caster') !== '0';
  }
}

// Places the camera so the crown projects to `px` device pixels, at `elevation` degrees above the crown
// centre and `azimuth` degrees around it, then renders one variant.
function render({name, variant, px = 24, elevation = 2, azimuth = 20}) {
  const t = trees[name];
  show(name, variant);
  const crownHeight = t.form.unit.span * new THREE.Vector3().setFromMatrixColumn(t.matrix, 1).length();
  const centre = t.form.unit.center.clone().applyMatrix4(t.matrix);
  const distance = switchDistance(crownHeight, renderer.getDrawingBufferSize(new THREE.Vector2()).y, camera.fov, px);
  const e = THREE.MathUtils.degToRad(elevation),
    a = THREE.MathUtils.degToRad(azimuth);
  camera.position.set(centre.x + distance * Math.cos(e) * Math.sin(a), centre.y + distance * Math.sin(e), centre.z + distance * Math.cos(e) * Math.cos(a));
  camera.lookAt(centre);
  camera.near = Math.max(0.5, distance * 0.2);
  camera.far = distance * 4;
  camera.updateProjectionMatrix();
  updateFadeUniforms(fade, renderer, camera);
  renderer.shadowMap.needsUpdate = true;
  renderer.render(scene, camera);
  // Screen-space box of the tree (crown sphere and trunk base) for cropping.
  const box = new THREE.Box3();
  const r = t.form.unit.radius;
  for (const corner of [
    [-1, -1, -1],
    [1, 1, 1],
    [-1, 1, -1],
    [1, -1, 1],
    [1, 1, -1],
    [-1, -1, 1],
    [1, -1, -1],
    [-1, 1, 1],
  ]) {
    const p = t.form.unit.center.clone().add(new THREE.Vector3(...corner).multiplyScalar(r)).applyMatrix4(t.matrix).project(camera);
    box.expandByPoint(p);
  }
  const toPx = (v) => [((v.x + 1) / 2) * width, ((1 - v.y) / 2) * height];
  const rectOf = (b, pad) => {
    const [x0, y1] = toPx(b.min),
      [x1, y0] = toPx(b.max);
    return [Math.floor(x0) - pad, Math.floor(y0) - pad, Math.ceil(x1) + pad, Math.ceil(y1) + pad];
  };
  const crownRect = rectOf(box, 1);
  box.expandByPoint(new THREE.Vector3().setFromMatrixPosition(t.matrix).project(camera));
  return {distance, crownHeight, crownPx: crownHeight * pixelScale(height, camera.fov) / distance, rect: rectOf(box, 3), crownRect};
}

window.__impostors = {
  ready: true,
  bakeMs,
  forms: Object.keys(trees),
  layout: {width: atlas.layout.width, height: atlas.layout.height, views: atlas.layout.views, cell: atlas.layout.cell},
  render,
  // Atlas preview: draws the albedo or normal atlas to a 2D canvas data URL.
  atlasPNG(kind = 'albedo') {
    const {width: w, height: h} = atlas.layout;
    const data = atlas.pixels[kind];
    const canvas = document.createElement('canvas');
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext('2d');
    const image = ctx.createImageData(w, h);
    for (let y = 0; y < h; y++)
      for (let x = 0; x < w; x++) {
        const s = ((h - 1 - y) * w + x) * 4,
          d = (y * w + x) * 4;
        image.data[d] = data[s];
        image.data[d + 1] = data[s + 1];
        image.data[d + 2] = data[s + 2];
        image.data[d + 3] = kind === 'albedo' ? Math.max(data[s + 3], 40) : 255;
      }
    ctx.putImageData(image, 0, 0);
    return canvas.toDataURL('image/png');
  },
};
window.__impostors.trees = trees;
window.__impostors.renderer = renderer;
window.__impostors.atlas = atlas;
window.__impostors.THREE = THREE;
