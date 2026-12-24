// Water of the three outdoor pools, wet paving and the lane ropes. (The falling water of the fountains is in fountains.js.)
//
//   Waves             small tiles of moving water, added up from travelling waves on the graphics card every picture
//   PlanarReflection  mirrored view of the courtyard in the water plane, shared by water and wet ground
//   Water             pool surfaces: waves, mirror image, glitter of every lamp, and the body of the water below
//   wetGround()       hooks for patchMaterial() that put the same mirror image into damp and puddled paving
//   LaneRopes         red, white and green floats of the swim pool
//
// All output is linear HDR. Units: metres, seconds. "Slope" is the steepness of the water surface (rise over run); the smaller
// waves inside one pixel are kept as a slope variance, so nothing sparkles below the size of a pixel.
import * as THREE from 'three';
import LAYOUT from './layout.js';
import { LIGHT_GLSL, SPOT_N, patchMaterial } from './lighting.js';
import { FRAME } from './frame.js';
import { localLights } from './local_lights.js';
import { POOL_GLSL as MAP_GLSL, POOL_UNIFORMS, drawPoolMap, insideOf, polyEdge } from './poolmap.js';
import { FAN, STEAM_SEEN, fans, fanReach } from './fountains.js';
import { VIEWS } from './scene_data.js';

const G = 9.81;
const f = x => { const s = String(+(+x).toFixed(5)); return /[.e]/.test(s) ? s : s + '.0'; };   // number -> GLSL float
const NOISE_GLSL = /* glsl */`
#ifndef BATH_WNOISE
#define BATH_WNOISE
float wHash(vec2 p){ p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
float wNoise(vec2 p){ vec2 i = floor(p), q = fract(p); q = q * q * (3.0 - 2.0 * q);
  return mix(mix(wHash(i), wHash(i + vec2(1, 0)), q.x), mix(wHash(i + vec2(0, 1)), wHash(i + vec2(1, 1)), q.x), q.y); }
#endif
`;

// ================================================================== waves

// Tile A holds ripples of 15 cm to 1.3 m, tile B undulations of 0.6 to 6 m, tile C (strong cards) the finest ones, 3.4 to 12 cm.
// Each wave runs at the speed that real water gives its length (gravity plus surface tension). Texel: slope x, slope z, squared
// slope, height. The mipmaps of the squared slope tell the shader how much steepness a pixel has averaged away (LEAN mapping).
// Slopes are scaled to rms 1. The photographs, laid flat onto the water, show how steep it really is (MEDIA.slope).
// Part of the waves comes in trains: a few of nearly the same length and direction. They beat against each other, so here and there
// long parallel ripples run through water that lies still elsewhere, as behind a swimmer who has long passed.
// From the ripples follows the net of light on the floor of the swim pool: every patch of the surface throws its light to one side,
// a mesh carries the light along, and where the mesh folds the light adds up.
const WAVE_BIAS = -0.5, WAVE_N = 64, TILE_A = 4.6, TILE_B = 19.3, TILE_C = 2.1, UNF = 2.0;      // UNF: the lower levels have no tile for the finest ripples; the first tile, drawn so many times smaller, stands in for them
function waveSet(tile, l0, l1, n, seed, trains = 0, long = 1) {      // long: strength of the longest waves relative to those up to three times l0
  let s = seed; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647, out = [], seen = new Set(), T = Array.from({ length: trains }, () => [rnd() * 2 * Math.PI, 0.12 + 0.76 * rnd()]);
  for (let i = 0; i < n; i++) for (let t = 0; t < 30; t++) {
    const q = trains && i % 5 < 3 ? T[(i / 5 | 0) % trains] : null, l = l0 * Math.pow(l1 / l0, q ? q[1] + 0.09 * (rnd() - 0.5) : (i + rnd()) / n), a = q ? q[0] + 0.24 * (rnd() + rnd() - 1) : rnd() * 2 * Math.PI, x = Math.round(Math.cos(a) * tile / l), y = Math.round(Math.sin(a) * tile / l), key = x + ',' + y;
    if ((!x && !y) || seen.has(key) || seen.has(-x + ',' + -y)) continue;
    seen.add(key); const k = 2 * Math.PI * Math.hypot(x, y) / tile;
    out.push({ x, y, k, w: Math.sqrt(G * k + 7.3e-5 * k ** 3), p: rnd() * 2 * Math.PI, a: 1 + (long - 1) * Math.min(1, Math.max(0, Math.log(l / l0 / 3) / Math.log(l1 / l0 / 3))) }); break;
  }
  const r = Math.sqrt(out.reduce((q, w) => q + w.a * w.a / 2, 0)); for (const w of out) w.a /= r;
  return { waves: out, height: Math.sqrt(out.reduce((q, w) => q + (w.a / w.k) ** 2 / 2, 0)) };
}

export class Waves {
  // uniforms: uWaves, a texture array with the tiles A, B and (fine) C in layers 0, 1, 2; uCaustics, the net of light
  constructor() {
    this.mat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, vertexShader: FULL_VERT, fragmentShader: /* glsl */`
      uniform vec4 uW[${WAVE_N}]; uniform vec2 uInv;      // waves per tile (x, z), slope / |waves|, phase;  1 / texels, metres / rms height
      void main(){ vec2 u = gl_FragCoord.xy * uInv.x, s = vec2(0.0); float h = 0.0;
        for (int i = 0; i < ${WAVE_N}; i++){ vec4 w = uW[i]; if (w.z == 0.0) break; float a = 6.2831853 * fract(dot(u, w.xy)) + w.w; s += w.xy * (w.z * cos(a)); h += w.z * sin(a); }
        gl_FragColor = vec4(s, dot(s, s), h * uInv.y); }`,
      uniforms: { uW: { value: Array.from({ length: WAVE_N }, () => new THREE.Vector4()) }, uInv: { value: new THREE.Vector2() } } });
    this.netMat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, side: THREE.DoubleSide, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation,
      uniforms: { uWaves: { value: null }, uBend: { value: new THREE.Vector3() }, uArea: { value: 1 } },      // uBend: how far a slope of 1 throws the light (in tiles), layer of the ripples, mipmap
      vertexShader: 'uniform highp sampler2DArray uWaves; uniform vec3 uBend; varying vec2 o; void main(){ o = position.xy; vec2 q = o - textureLod(uWaves, vec3(o, uBend.y), uBend.z).xy * uBend.x; gl_Position = vec4(q * 2.0 - 1.0, 0.0, 1.0); }',
      fragmentShader: 'varying vec2 o; uniform float uArea; void main(){ vec2 a = dFdx(o), b = dFdy(o); gl_FragColor = vec4(min(abs(a.x * b.y - a.y * b.x) * uArea, 14.0)); }' });
    this.scene = fullScreen(this.mat); this.cam = new THREE.Camera(); this.time = 0; this.drawn = NaN; this.net = new THREE.Scene();
    this.uniforms = { uWaves: { value: null }, uWaveTime: { value: 0 }, uCaustics: { value: null } };
    this.setQuality(false);
  }
  // fine: twice the resolution, more and shorter waves, tile C
  setQuality(fine) {
    if (this.fine === fine) return; this.fine = fine; this.drawn = NaN; this.tiles?.dispose(); this.light?.dispose();
    const n = fine ? 512 : 256, m = fine ? 200 : 110, how = { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping };
    this.sets = [fine ? waveSet(TILE_A, 0.115, 1.0, 64, 11, 5, 0.15) : waveSet(TILE_A, 0.075, 1.3, 50, 11, 4, 0.8), waveSet(TILE_B, 0.62, 6.5, 28, 5, 3, 0.35)]; if (fine) this.sets.push(waveSet(TILE_C, 0.034, 0.12, 64, 23));
    this.tiles = new THREE.WebGLArrayRenderTarget(n, n, this.sets.length, { ...how, format: THREE.RGBAFormat }); this.tiles.texture.anisotropy = fine ? 16 : 8;
    this.light = new THREE.WebGLRenderTarget(n, n, { ...how, format: THREE.RedFormat }); this.light.texture.anisotropy = fine ? 8 : 4;
    this.uniforms.uWaves.value = this.netMat.uniforms.uWaves.value = this.tiles.texture; this.uniforms.uCaustics.value = this.light.texture;
    this.netMat.uniforms.uBend.value.set(...(fine ? [0.0042, 2, 1] : [0.0060, 0, 1])); this.netMat.uniforms.uArea.value = n * n;
    this.net.children[0]?.geometry.dispose(); this.net.clear();
    const g = new THREE.PlaneGeometry(1.12, 1.12, m, m); g.translate(0.5, 0.5, 0); const o = new THREE.Mesh(g, this.netMat); o.frustumCulled = false; this.net.add(o);      // a margin around the tile: light also comes in from the neighbours
  }
  render(renderer) {
    if (this.drawn === this.time) return; this.drawn = this.time;
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear, u = this.mat.uniforms, c0 = renderer.getClearColor(_c), a0 = renderer.getClearAlpha(); renderer.autoClear = false;
    this.sets.forEach((set, k) => {
      u.uW.value.forEach((v, j) => { const w = set.waves[j]; if (w) v.set(w.x, w.y, w.a / Math.hypot(w.x, w.y), (w.p - w.w * this.time) % (2 * Math.PI)); else v.set(0, 0, 0, 0); });
      u.uInv.value.set(1 / this.tiles.width, [TILE_A, TILE_B, TILE_C][k] / (2 * Math.PI * set.height)); this.mat.uniformsNeedUpdate = true;
      this.tiles.texture.generateMipmaps = k === this.sets.length - 1;                 // once, when all layers are drawn
      renderer.setRenderTarget(this.tiles, k); renderer.render(this.scene, this.cam);
    });
    renderer.setRenderTarget(this.light); renderer.setClearColor(0, 0); renderer.clear(true, false, false); renderer.render(this.net, this.cam); renderer.setClearColor(c0, a0);
    renderer.setRenderTarget(rt0); renderer.autoClear = auto; this.uniforms.uWaveTime.value = this.time % 1000;
  }
  dispose() { this.tiles.dispose(); this.light.dispose(); this.mat.dispose(); this.netMat.dispose(); }
}
const _c = new THREE.Color();
const FULL_VERT = 'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }';
function fullScreen(mat) {
  const s = new THREE.Scene(), g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const m = new THREE.Mesh(g, mat); m.frustumCulled = false; s.add(m); return s;
}

// ================================================================== planar reflection

export class PlanarReflection {
  // size: first target size in pixels (number = width at 16:9, or [w, h]); afterwards use setSize().
  // scale: target size relative to the drawing buffer given to setSize(). overscan: margin for distorted lookups and for turning
  // the head while the image is reused.
  constructor({ size = 640, scale = 0.33, y = LAYOUT.water_y, overscan = 1.2, samples = 0, clipBias = 0.004 } = {}) {
    const [w, h] = Array.isArray(size) ? size : [size, Math.round(size * 9 / 16)];
    this.scale = scale; this.y = y; this.overscan = overscan; this.clipBias = clipBias;
    this.enabled = true;
    // The image is drawn again after at most `every` + 1 pictures, sooner when the view turns or moves. Set valid = false after a cut.
    this.every = 1; this.valid = false; this.age = 0; this.eye = new THREE.Vector3(); this.dir = new THREE.Vector3(); this.steady = true;      // steady: without the subpixel shift of the picture
    this.waves = new Waves();
    this.prePasses = [r => this.waves.render(r)];        // callbacks(renderer) that run before the mirror image (waves, ripple simulation)
    this.rt = new THREE.WebGLRenderTarget(w, h, {
      type: THREE.HalfFloatType, samples, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter,
    });
    this.rt.texture.name = 'planarReflection';
    this.camera = new THREE.PerspectiveCamera(); this.camera.matrixAutoUpdate = false;
    this.black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); this.black.needsUpdate = true;
    this.uniforms = {
      uReflTex: { value: this.black },
      uReflMat: { value: new THREE.Matrix4() },          // world -> mirror image uv (before the w divide)
      uReflInfo: { value: new THREE.Vector4(w, h, 500, 0) }, // width, height, focal length in texels, 1 = image is valid
      ...this.waves.uniforms,
    };
    this.matrix = this.uniforms.uReflMat;
    this.lods = []; this.fine = false;         // { mesh, high, low }: simplified shapes that stand in during the mirror pass
  }
  get texture() { return this.rt.texture; }
  // fine: shapes keep a third of their triangles instead of a tenth
  setDetail(fine) { if (fine === this.fine) return; this.fine = fine; for (const l of this.lods) l.low.dispose(); this.lods = []; this.lodJob = null; }

  // w, h: drawing buffer size of the main view
  setSize(w, h) {
    this.full = [w, h];
    const a = Math.max(64, Math.round(w * this.scale)), b = Math.max(64, Math.round(h * this.scale));
    if (a !== this.rt.width || b !== this.rt.height) { this.rt.setSize(a, b); this.valid = false; }
  }

  // Is the last image still good enough? It keeps its own matrix, so whatever it shows still lands in the right place.
  fresh(camera) {
    const e = camera.matrixWorld.elements, margin = 0.45 * (Math.atan(this.overscan / camera.projectionMatrix.elements[5]) - Math.atan(1 / camera.projectionMatrix.elements[5]));
    const turned = Math.acos(Math.min(1, -(e[8] * this.dir.x + e[9] * this.dir.y + e[10] * this.dir.z)));
    const moved = Math.hypot(e[12] - this.eye.x, e[13] - this.eye.y, e[14] - this.eye.z);
    return this.valid && !FRAME.photo && turned < margin && moved < 0.25 && ++this.age <= this.every;
  }

  // Call once per frame before the main pass. hideList: objects to leave out (always include water.object).
  // needed: false when neither water nor paving is in view.
  render(renderer, scene, camera, hideList = [], needed = true) {
    for (const p of this.prePasses) p(renderer);
    const u = this.uniforms;
    if (!this.enabled) { u.uReflInfo.value.w = 0; u.uReflTex.value = this.black; this.valid = false; return; }
    if (!needed) { this.valid = false; return; }
    camera.updateMatrixWorld();
    if (this.fresh(camera)) return;
    const v = this.camera, y0 = this.y;
    // Mirrored camera. The x axis is negated so that the basis stays right-handed and culling still works.
    const e = camera.matrixWorld.elements, m = v.matrix.elements;
    this.valid = true; this.age = 0; this.eye.set(e[12], e[13], e[14]); this.dir.set(-e[8], -e[9], -e[10]);
    for (const c of [0, 4, 8]) { const s = c === 0 ? -1 : 1; m[c] = s * e[c]; m[c + 1] = -s * e[c + 1]; m[c + 2] = s * e[c + 2]; m[c + 3] = 0; }
    m[12] = e[12]; m[13] = 2 * y0 - e[13]; m[14] = e[14]; m[15] = 1;
    v.updateMatrixWorld(true);
    v.near = camera.near; v.far = camera.far; v.layers.mask = camera.layers.mask;

    const P = v.projectionMatrix.copy(camera.projectionMatrix), p = P.elements;
    // Every picture is drawn shifted by a part of a pixel (taa.js). Not the mirror image: it is drawn every second picture only and is coarser than the picture, so with the shift every
    // edge in it would look different after each drawing, and on water little of the past is kept that could even this out. (A photo adds up many shifted pictures: there it stays.)
    const jx = 2 * FRAME.jitter.x / FRAME.size.x, jy = 2 * FRAME.jitter.y / FRAME.size.y;
    if (this.steady && !FRAME.photo && Math.abs(p[8] + jx) < 1e-7 && Math.abs(p[9] + jy) < 1e-7) { p[8] = 0; p[9] = 0; }
    p[0] /= this.overscan; p[5] /= this.overscan; p[8] = -p[8];
    // Oblique near plane = water surface (Lengyel), so nothing below the water leaks into the image.
    const plane = _plane.setComponents(0, 1, 0, -(y0 + this.clipBias)).applyMatrix4(v.matrixWorldInverse);
    const c = _v4.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
    const q = _q4.set((Math.sign(c.x) + p[8]) / p[0], (Math.sign(c.y) + p[9]) / p[5], -1, (1 + p[10]) / p[14]);
    c.multiplyScalar(2 / c.dot(q));
    p[2] = c.x; p[6] = c.y; p[10] = c.z + 1; p[14] = c.w;
    v.projectionMatrixInverse.copy(P).invert();

    u.uReflMat.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(P).multiply(v.matrixWorldInverse);
    // While we draw into the target nobody may sample it.
    u.uReflTex.value = this.black; u.uReflInfo.value.set(this.rt.width, this.rt.height, 0.5 * this.rt.height * p[5], 0);

    if (!this.lodJob) this.lodJob = this.simplify(scene).catch(err => console.warn('mirror shapes:', err));
    const shown = hideList.map(o => o.visible); hideList.forEach(o => { o.visible = false; });
    for (const l of this.lods) if (l.mesh.geometry === l.high) l.mesh.geometry = l.low;
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear;
    renderer.autoClear = true; renderer.setRenderTarget(this.rt); CUT.value = MIRROR_TOP; renderer.render(scene, v); CUT.value = 0;
    renderer.setRenderTarget(rt0); renderer.autoClear = auto;
    for (const l of this.lods) if (l.mesh.geometry === l.low) l.mesh.geometry = l.high;
    hideList.forEach((o, i) => { o.visible = shown[i]; });
    u.uReflTex.value = this.rt.texture; u.uReflInfo.value.w = 1;
  }

  // The mirror image is small and wavy, so fewer triangles will do. Works in the background after the first picture: each shape
  // gets a second, shorter triangle list over the same vertices (quadric error metric, meshoptimizer).
  async simplify(scene) {
    const { MeshoptSimplifier: S } = await import('./lib/meshopt_simplifier.js'); await S.ready;
    const list = [], done = new Map(), fine = this.fine, lods = this.lods, rest = () => new Promise(r => setTimeout(r, 0));
    scene.traverse(o => { if (o.isMesh && o.geometry.index && o.geometry.index.count > 1500 && o.userData.mirrorFar !== 0 && !o.isSkinnedMesh) list.push(o); });
    for (const o of list) {
      const g = o.geometry;
      if (!done.has(g)) { await rest(); done.set(g, shorter(S, g, !!o.userData.arch, fine, o.isInstancedMesh ? null : o.matrixWorld)); }
      const low = done.get(g); if (low && o.geometry === g) lods.push({ mesh: o, high: g, low });
    }
  }
  dispose() { this.rt.dispose(); this.black.dispose(); this.waves.dispose(); }
}
// Lamps are cut off at MIRROR_TOP in the mirror image, or its mipmaps would smear their enormous brightness over everything around; the water draws them itself (lampGlitter).
// By how much each was cut goes into the alpha channel, so that the wet paving still gets all of their light.
const MIRROR_TOP = 2.2, CUT = { value: 0 };
export function cutLamps(root) {
  const done = new Set();
  root?.traverse?.(o => {
    const m = o.material; if (!o.isMesh || done.has(m) || m.userData?.cut || !/glass_lamp|flood_lens/.test(m?.name || '')) return; done.add(m); m.userData.cut = true;
    const compile = m.onBeforeCompile, key = m.customProgramCacheKey;
    m.onBeforeCompile = (s, r) => { compile.call(m, s, r); s.uniforms.uMirrorCut = CUT; s.fragmentShader = s.fragmentShader.replace('void main() {', 'uniform float uMirrorCut;\nvoid main() {')
      .replace('#include <opaque_fragment>', '#include <opaque_fragment>\n  if (uMirrorCut > 0.0){ float m = max(gl_FragColor.r, max(gl_FragColor.g, gl_FragColor.b)); if (m > uMirrorCut) gl_FragColor = vec4(gl_FragColor.rgb * (uMirrorCut / m), m / uMirrorCut); }'); };
    m.customProgramCacheKey = () => key.call(m) + '|cut'; m.needsUpdate = true;
  });
}
const _plane = new THREE.Plane(), _v4 = new THREE.Vector4(), _q4 = new THREE.Vector4();

function shorter(S, g, building, fine, matrix) {
  const ix = g.index.array, P = g.attributes.position, N = g.attributes.normal, U = g.attributes.uv1 || g.attributes.uv, map = new Map(), idx = new Uint32Array(ix.length), old = [], v = new THREE.Vector3();
  for (let i = 0; i < ix.length; i++) { let k = map.get(ix[i]); if (k === undefined) { k = old.length; map.set(ix[i], k); old.push(ix[i]); } idx[i] = k; }
  const pos = new Float32Array(old.length * 3), look = building && N && U ? new Float32Array(old.length * 5) : null, target = part => Math.min(ix.length, Math.max(240, Math.floor(ix.length * part / 3) * 3));
  old.forEach((q, i) => { v.fromBufferAttribute(P, q); if (matrix) v.applyMatrix4(matrix); v.toArray(pos, i * 3); if (look) { look[i * 5] = N.getX(q); look[i * 5 + 1] = N.getY(q); look[i * 5 + 2] = N.getZ(q); look[i * 5 + 3] = U.getX(q); look[i * 5 + 4] = U.getY(q); } });
  // errors are metres; on buildings normals and texture coordinates count too, or the baked light would be smeared over large triangles
  const n = fine ? 0.35 : 0.25, t = fine ? 15 : 12, [low] = look ? S.simplifyWithAttributes(idx, pos, 3, look, 5, [n, n, n, t, t], null, target(fine ? 0.35 : 0.2), fine ? 0.04 : 0.10, ['Prune', 'ErrorAbsolute'])
    : S.simplify(idx, pos, 3, target(fine ? 0.15 : 0.05), fine ? 0.02 : 0.04, ['Prune', 'ErrorAbsolute', 'Permissive']);
  if (!low.length || low.length > ix.length * 0.7) return null;
  const out = new ix.constructor(low.length); for (let i = 0; i < low.length; i++) out[i] = old[low[i]];
  const r = new THREE.BufferGeometry(); for (const k in g.attributes) r.setAttribute(k, g.attributes[k]);
  r.setIndex(new THREE.BufferAttribute(out, 1)); if (!g.boundingSphere) g.computeBoundingSphere(); r.boundingBox = g.boundingBox; r.boundingSphere = g.boundingSphere; return r;
}

// Lookup in the mirror image. A reflected ray p + r * dist is projected with the mirror camera: exact for a calm surface at any
// distance, right for waves when dist is about the distance of the reflected object. Tilting the surface along the plane of
// incidence moves the lookup along a straight line in the image; a few taps on that line draw everything out into the soft
// vertical columns known from water, and the mip level covers the much smaller sideways blur.
export const REFLECTION_GLSL = /* glsl */`
#ifndef BATH_REFLECTION
#define BATH_REFLECTION
#ifndef REFLECTION_TAPS
#define REFLECTION_TAPS 5
#endif
uniform sampler2D uReflTex;
uniform mat4 uReflMat;
uniform vec4 uReflInfo;
// sigma: rms slope (per axis) of the waviness inside the pixel, top: brightest value taken from the image. Above ${f(MIRROR_TOP)} the lamps count with their full light (cutLamps).
vec3 mirrorSmear(vec3 p, vec3 n, float sigma, float dist, float top){
  vec3 sum = vec3(0.0); float w = 1.0;
  if (uReflInfo.w >= 0.5){
  vec3 I = p - cameraPosition; float D = length(I); I /= D;
  vec3 h = vec3(I.x, 0.0, I.z); h /= max(length(h), 1e-3);
  vec3 m0 = normalize(n - h * (1.7 * sigma)), m1 = normalize(n + h * (1.7 * sigma)), r0 = reflect(I, m0), r1 = reflect(I, m1);
  r0.y = max(r0.y, 0.004); r1.y = max(r1.y, 0.004);
  vec4 c0 = uReflMat * vec4(p + r0 * dist, 1.0), c1 = uReflMat * vec4(p + r1 * dist, 1.0);
  vec2 a = c0.xy / max(c0.w, 1e-3), b = c1.xy / max(c1.w, 1e-3);
  float k = uReflInfo.z * dist / (D + dist), side = 2.0 * sigma * max(-dot(I, n), 0.06) * k;        // texels
  float lod = log2(max(max(side, length((b - a) * uReflInfo.xy) * 1.15 / float(REFLECTION_TAPS)), 1.0));
  float w0 = max(-dot(I, m0), 0.0) + 0.003, w1 = max(-dot(I, m1), 0.0) + 0.003; w = 0.0;
  for (int i = 0; i < REFLECTION_TAPS; i++){
    float t = (float(i) + 0.5) / float(REFLECTION_TAPS), x = (t * 2.0 - 1.0) * 1.7, g = exp(-0.5 * x * x) * mix(w0, w1, t);
    vec2 uv = mix(a, b, t), o = abs(uv - 0.5) * 2.0;
    float l = lod + clamp((max(o.x, o.y) - 0.97) * 30.0, 0.0, 5.0);                                 // soft beyond the edge of the image
    vec4 c = textureLod(uReflTex, clamp(uv, 0.004, 0.996), l); if (top > ${f(MIRROR_TOP)}) c.rgb += max(c.a - 1.0, 0.0) * vec3(${f(MIRROR_TOP)}, ${f(MIRROR_TOP * 0.81)}, ${f(MIRROR_TOP * 0.47)});
    sum += g * min(c.rgb, vec3(top)); w += g;
  }
  }
  return sum / w;                    // one way out only (Direct3D)
}
vec3 sampleReflection(vec3 worldPos, vec3 n, float roughness){
  return mirrorSmear(worldPos, n, 0.7 * roughness * roughness, 11.0, 24.0);
}
#endif
`;
// ================================================================== the pools: shape, light, optical properties

// Outlines of the water: corner points [x, z, kind of the edge that starts there: 0 upright wall, 1 steps under water], see poolmap.js.
// The first plan of the courtyard knew only a rectangle and half discs; they are turned into outlines here.
function outlines(L) {
  const out = {};
  for (const [name, P] of Object.entries(L.pools)) {
    if (P.pts) { out[name] = P; continue; }
    const pts = [];
    if (P.type === 'rect') {
      pts.push([P.x1, P.z1, 0], [P.x0, P.z1, 0], [P.x0, P.z0, 0]);
      for (const [c, w, front, back] of [[-7.6, 1.76, -8.668, -8.852], [0, 1.99, -8.568, -8.854], [7.6, 1.76, -8.668, -8.852]]) {      // round plinths of the parapet that stands in the water
        pts.push([c - w, P.z0, 0]); for (let i = -4; i <= 4; i++) { const x = i / 4; pts.push([c + x * w, back + (front - back) * Math.max(1 - Math.abs(x) ** 2.8, 0) ** 0.357, 0]); } pts.push([c + w, P.z0, 0]); }
      pts.push([P.x1, P.z0, 0]);
    } else for (let i = 0; i <= 72; i++) { const a = (i / 72 - 0.5) * Math.PI; pts.push([P.cx + P.side * Math.cos(a) * P.r, P.cz + Math.sin(a) * P.r, 0]); }
    out[name] = { ...P, pts };
  }
  return out;
}

// Optical properties. Swim pool: clear, tiled, short of red. Thermal pools: mineral water full of fine particles; light wanders
// about in it and comes back as a luminous mint turquoise, bodies fade out within an arm's length, tiles show on the upper steps.
//   absorb, haze  per metre   milk   share of the light that the water body returns   sky   light of the evening sky and of the
//   bright walls around   day   how the pool answers to one unit of daylight (photographs of 15:09: the warm pools as bright as the sky, the swim pool deep cyan)   wash   power of the floodlights on the roof opposite   flood   share of the other floodlight that enters   slope   rms slope of ripples, of undulations, near walls   fine   of the finest ripples
//   lights   underwater lamps: distance along the wall (step) or places on it (at: [x, z] of the wall nearest to them), depth, colour, power
const MEDIA = {
  swim: { absorb: [0.72, 0.070, 0.026], haze: 0.15, milk: [0.02, 0.27, 0.55], sky: [0.33, 0.52, 1.00], day: [1.0, 1.10, 0.99], wash: 290, mist: 0.022, flood: 0.24, caustics: 0.70, slope: [0.0170, 0.0070, 1.15, 0], fine: 0.0180,
    lights: { at: [[13.4, -8.85], [-13.4, -8.85], [23.2, -7.9], [-23.2, -7.9], [13.4, 9], [-13.4, 9], [23.2, 7.3], [-23.2, 7.3]], depth: 0.42, color: [0.03, 0.25, 1.0], power: 9 } },
  thermal: { absorb: [0.60, 0.12, 0.16], haze: 1.05, milk: [0.36, 0.70, 0.62], sky: [1.22, 1.34, 1.59], day: [1.58, 1.70, 1.66], flood: 0.80, caustics: 0.30, slope: [0.050, 0.018, 0.7, 1], fine: 0.010,
    lights: { step: 3.6, depth: 0.45, color: [0.84, 1.0, 0.92], power: 1.7 } },
  leisure: { absorb: [0.62, 0.11, 0.06], haze: 0.90, milk: [0.23, 0.63, 0.76], sky: [0.92, 1.18, 1.42], day: [1.64, 1.60, 1.38], flood: 0.80, caustics: 0.30, slope: [0.046, 0.017, 0.7, 0.7], fine: 0.010,
    lights: { step: 3.6, depth: 0.45, color: [0.56, 0.96, 1.06], power: 1.7 } },
};

// Underwater lamps: [x, z, direction into the water x, z, depth, share of the power]. They sit in the upright walls, a few also at the foot
// of the steps of the round pools; the cascade has none.
function fixtures(P, S, swim) {
  if (S.at) return S.at.map(([x, z]) => { const e = polyEdge(P, x, z); return [e.ex, e.ez, -e.nx, -e.nz, S.depth, 1]; }).slice(0, FIX_N);      // polyEdge: nearest point of the outline, normal out of the water
  const out = [], runs = [], n = P.pts.length; let run = null, last = null;
  for (let i = 0; i < n; i++) {
    const a = P.pts[i], b = P.pts[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l < 1e-6) continue; const t = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], kind = swim && a[1] < 0 && Math.abs(a[0] + b[0]) < 24.4 && l < 8 ? 2 : a[2] || 0;
    if (!run || kind !== run.kind || t[0] * last[0] + t[1] * last[1] < 0.70) runs.push(run = { kind, len: 0, parts: [] });
    run.parts.push({ a, t, l, at: run.len }); run.len += l; last = t;
  }
  for (const r of runs) {
    if (r.kind === 2 || (r.kind === 1 && swim) || r.len < 2.4) continue; const step = r.kind ? S.step * 2 : S.step, m = Math.max(1, Math.round(r.len / step));
    for (let k = 0; k < m; k++) {
      const s = (k + 0.5) / m * r.len, q = r.parts.find(p => s <= p.at + p.l) || r.parts.at(-1), x = q.a[0] + q.t[0] * (s - q.at), z = q.a[1] + q.t[1] * (s - q.at); let nx = -q.t[1], nz = q.t[0];
      if (!insideOf(P.pts, x + nx * 0.05, z + nz * 0.05)) { nx = -nx; nz = -nz; }
      const off = r.kind ? (P.step_n || 0) * (P.step_w || 0) : 0; out.push([x + nx * off, z + nz * off, nx, nz, r.kind ? P.depth * 0.8 : S.depth, r.kind ? 0.6 : 1]);
    }
  }
  return out.slice(0, FIX_N);
}
const FIX_N = 24;

// Every small warm lamp of the courtyard that one can see: { pos, color (x intensity), r }. root: the finished world, whose lamps are looked up.
const lampList = (L, root) => localLights(L, root).filter(l => l.kind === 'lamp' || l.kind === 'lantern');
// The lit glass of the floodlights: far from their beam it lights nothing any more, but it stays the brightest thing in sight, and in the photographs it draws the strongest columns
// into the swim pool. Panes that belong together count as one. power: radiant intensity far outside the beam. n: the way it faces.
const LENS = { color: [1.0, 0.77, 0.38], power: 70 };
function lensList(root) {
  const quads = [], out = [], M = new THREE.Matrix4(), I = new THREE.Matrix4(), [a, b, c, n] = [0, 0, 0, 0].map(() => new THREE.Vector3());
  root?.updateMatrixWorld?.(true);
  root?.traverse?.(o => {
    if (!o.isMesh || !/flood_lens/.test(o.material?.name || '')) return; const P = o.geometry.attributes.position, ix = o.geometry.index, m = (ix ? ix.count : P.count) / 3;
    for (let k = 0; k < (o.isInstancedMesh ? o.count : 1); k++) { M.copy(o.matrixWorld); if (o.isInstancedMesh) { o.getMatrixAt(k, I); M.multiply(I); }
      for (let t = 0; t < m; t++) { [a, b, c].forEach((v, j) => v.fromBufferAttribute(P, ix ? ix.getX(t * 3 + j) : t * 3 + j).applyMatrix4(M)); n.crossVectors(b.sub(a), c.sub(a)); quads.push({ p: a.clone().addScaledVector(b, 1 / 3).addScaledVector(c, 1 / 3), n: n.clone().multiplyScalar(0.5) }); } }
  });
  for (const q of quads) { const A = q.n.length(), g = out.find(g => g.p.distanceTo(q.p) < 1.0); if (g) { g.p.lerp(q.p, A / (g.A + A)); g.A += A; g.n.add(q.n); } else out.push({ p: q.p, n: q.n, A }); }
  return out.filter(g => g.A > 0.03).map(g => ({ kind: 'lens', pos: g.p.toArray(), n: g.n.normalize().toArray(), r: 0.5 * Math.sqrt(g.A / Math.PI), color: LENS.color.map(v => v * LENS.power * Math.min(1, g.A / 0.34)) }));
}

// Light that never changes, baked once per 25 cm of water. Thermal pools: light arriving at the water body (from the lamps above
// and, by diffusion, from the lights below). Swim pool: light arriving at the floor, alpha: the part that comes from the lights below.
const SPREAD = [1.35, 0.46, 0.54];         // per metre: how fast a lamp's glow dies away in the mineral water
const BAKE = { x0: -52, z0: -22, w: 104, d: 44, step: 0.25 };
function bakePoolLight(L, pools, lamps) {
  const nx = BAKE.w / BAKE.step, nz = BAKE.d / BAKE.step, data = new Uint16Array(nx * nz * 4), H = THREE.DataUtils.toHalfFloat, list = Object.entries(pools).map(([k, P]) => ({ P, med: MEDIA[k], swim: k === 'swim', fix: P.lamps }));
  const near = (P, x, z) => insideOf(P.pts, x, z) || insideOf(P.pts, x + 0.5, z) || insideOf(P.pts, x - 0.5, z) || insideOf(P.pts, x, z + 0.5) || insideOf(P.pts, x, z - 0.5);
  for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) {
    const x = BAKE.x0 + (i + 0.5) * BAKE.step, z = BAKE.z0 + (k + 0.5) * BAKE.step, q = list[Math.abs(x) < 27.4 ? 0 : x > 0 ? 1 : 2]; if (!near(q.P, x, z)) continue;
    const c = [0, 0, 0], S = q.med.lights;
    for (const l of lamps) { const h = l.pos[1] - L.water_y, d2 = (l.pos[0] - x) ** 2 + (l.pos[2] - z) ** 2 + h * h, w = h / (d2 * Math.sqrt(d2)); for (let j = 0; j < 3; j++) c[j] += l.color[j] * w; }
    let g = 0;
    for (const [fx, fz, nx_, nz_, deep, part] of q.fix) {
      const dx = x - fx, dz = z - fz, r2 = dx * dx + dz * dz; if (r2 > 260) continue;
      const depth = q.swim ? q.P.depth - deep : deep, d = Math.sqrt(r2 + depth * depth), front = (dx * nx_ + dz * nz_) / (Math.sqrt(r2) + 0.25);
      for (let j = 0; j < 3; j++) {
        const e = S.power * part * (q.swim ? Math.max(front, 0) ** 1.2 * (0.9 / (r2 + 0.7) + 0.30 / (1 + d)) * Math.exp(-(q.med.absorb[j] + 0.16) * d)
          : (0.45 + 0.55 * Math.max(front, 0)) * Math.exp(-SPREAD[j] * d) / (d + 0.12));
        c[j] += e * S.color[j]; if (j === 1) g += e * S.color[1];
      }
    }
    const o = (k * nx + i) * 4; for (let j = 0; j < 3; j++) data[o + j] = H(c[j]); data[o + 3] = H(g);
  }
  const t = new THREE.DataTexture(data, nx, nz, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; return t;
}

// ================================================================== glitter: which lamps can a piece of water throw at the eye?

// A lamp glitters only in a narrow strip of water between it and the visitor. The water around the visitor is divided into 128
// directions and 10 distances; every cell lists the four lamps that matter there. The list depends on the visitor's position only.
// Ten rows of the table: lamp numbers per cell (-1: none), then a row of positions and radii, then one of colour x intensity.
// steep: no wave is steeper than this (four and a half deviations of the slope), in the swim pool and in the warm pools.
const MOVERS = 4, LIMBS = 12, FACETS = 6, STEEP = 4.6, DIRS = 128, RINGS = 10, RING0 = 1.5, BODY_X = 208, BODY_Z = 88;      // the lists share one table with the map of the bathers
class LampGrid {
  constructor(L, lamps) {
    this.lamps = lamps.map(l => ({ x: l.pos[0], y: l.pos[1], z: l.pos[2], r: l.r, color: l.color, I: Math.max(...l.color), n: l.n, seen: 1, on: 1 })).slice(0, BODY_X); this.y0 = L.water_y; this.steep = [0.08, 0.2];
    // round things that hide the mirror image of a lamp: x, z, radius, height
    const A = L.court?.apse; this.blocks = [A ? [...A.slice(0, 2), A[2] + 0.4, 30] : [0, -30, 15.2, 30], ...L.statues.filter(s => /thermal|leisure/.test(s.node)).map(s => [s.x, s.z, L.platform ? L.platform.drum[2] : 1.35, s.pedestal_h])]; this.old = !A;
    this.data = new Float32Array(BODY_X * (BODY_Z + RINGS + 3) * 4); this.weight = new Float32Array(BODY_X * RINGS * 4); this.eye = new THREE.Vector3(NaN, 0, 0);
    this.texture = new THREE.DataTexture(this.data, BODY_X, BODY_Z + RINGS + 3, THREE.RGBAFormat, THREE.FloatType); this.texture.minFilter = this.texture.magFilter = THREE.NearestFilter; this.all = true; this.texture.onUpdate = () => { this.all = false; };
    this.lamps.forEach((l, i) => this.data.set([l.x, l.y, l.z, l.r * 0.72], ((BODY_Z + RINGS) * BODY_X + i) * 4));                                   // the bright heart of a globe; its rim is darker
  }
  // The table goes to the graphics card as a whole when lamps or bathers have changed, and only its last row when just the moving guests have.
  changed() { this.all = true; this.texture.clearUpdateRanges(); this.texture.needsUpdate = true; }
  limbs(i, list, n) { const at = ((BODY_Z + RINGS + 2) * BODY_X + i * LIMBS * 2) * 4; for (let k = 0; k < n * 8; k++) this.data[at + k] = list[k]; if (!this.all) this.texture.addUpdateRange(at, n * 8); this.texture.needsUpdate = true; }
  static around(x, z) { const m = Math.abs(x) + Math.abs(z) + 1e-9; return z >= 0 ? 1 - x / m : 3 + x / m; }   // 0..4 once around, no trigonometry
  // Does the mirror image of the lamp show, or is the apse, the loggia or a pedestal in the way?
  visible(l, eye) {
    const y = 2 * this.y0 - eye.y, dx = l.x - eye.x, dz = l.z - eye.z, a = dx * dx + dz * dz;
    const face = l.n ? THREE.MathUtils.smoothstep((-dx * l.n[0] + (y - l.y) * l.n[1] - dz * l.n[2]) / Math.hypot(dx, y - l.y, dz), 0.05, 0.30) : 1; if (!face) return 0;      // a floodlight seen from behind
    const hit = (cx, cz, r, top) => { const t = Math.min(1, Math.max(0, ((cx - eye.x) * dx + (cz - eye.z) * dz) / a)), ox = eye.x + dx * t - cx, oz = eye.z + dz * t - cz, s = r * r - ox * ox - oz * oz;
      return s > 0 && t < 1 && y + (l.y - y) * Math.min(1, t + Math.sqrt(s / a)) < top; };
    if (this.blocks.some(b => hit(...b))) return 0;
    if (this.old && dz > 0 && eye.z < 21.5 && l.z > 21.5) { const t = (21.5 - eye.z) / dz, x = eye.x + dx * t; if (Math.abs(x) < 11) return 0; }
    return face;
  }
  setLamps(f) { for (const l of this.lamps) { const v = f ? f(l.x, l.z, l.y) : 1; if (v !== l.on) { l.on = v; this.dirty = true; } } }
  update(eye, dt) {
    let ease = false; const k = Math.min(1, dt * 6);
    for (const l of this.lamps) { const v = this.visible(l, eye); if (Math.abs(v - l.seen) > 0.004) { l.seen += (v - l.seen) * (Number.isNaN(this.eye.x) ? 1 : k); ease = true; } else l.seen = v; }
    if (!ease && !this.dirty && this.eye.distanceToSquared(eye) < 0.0016) return; this.dirty = false;
    this.eye.copy(eye); const D = this.data, W = this.weight, base = BODY_Z * BODY_X * 4, h = Math.max(eye.y - this.y0, 0.05); D.fill(-1, base, base + BODY_X * RINGS * 4); W.fill(0);
    this.lamps.forEach((l, i) => {
      const s = l.seen * l.on, I = l.I * s; D.set([...l.color.map(c => c * s), s], ((BODY_Z + RINGS + 1) * BODY_X + i) * 4); if (I < 0.02) return;
      const x = l.x - eye.x, z = l.z - eye.z, R = Math.hypot(x, z) + 1e-3, zl = l.y - this.y0, a = Math.atan2(z, x), steep = d => this.steep[Math.abs(eye.x + x / R * d) < 27.4 ? 0 : 1];
      for (let r = 0; r < RINGS; r++) {
        const d0 = r ? RING0 * 2 ** (r / 2) : 0.2, d1 = RING0 * 2 ** ((r + 1) / 2); let spread = 0, w = 0;
        for (const d of [d0, (d0 + d1) / 2, d1]) {
          const g = R - d, ev = Math.hypot(d, h), el = Math.hypot(g, zl), sy = h / ev + zl / el, S = Math.max(steep(d0), steep(d1)) + l.r / el / sy, s = Math.abs((d / ev - g / el) / sy); if (s > S) continue;
          spread = Math.max(spread, Math.sqrt(1 - (s / S) ** 2) * S * sy * el / R + l.r / R); w = Math.max(w, I / (el * el) * Math.exp(-3 * (s / S) ** 2));
        }
        if (!w) continue;
        const cell = v => Math.floor(LampGrid.around(Math.cos(v), Math.sin(v)) * DIRS / 4), all = spread > 2.6, c0 = all ? 0 : cell(a - Math.min(spread, 2.6)), n = all ? DIRS : ((cell(a + spread) - c0 + DIRS) % DIRS) + 1;
        for (let q = 0; q < n; q++) {
          const o = (r * BODY_X + (c0 + q) % DIRS) * 4; let v = w, id = i;
          for (let j = 0; j < 4; j++) if (v > W[o + j]) { const tv = W[o + j], ti = D[base + o + j]; W[o + j] = v; D[base + o + j] = id; v = tv; id = ti; if (v === 0) break; }
        }
      }
    });
    this.changed();
  }
}

// ================================================================== water surface

const WATER_VERT = /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;

// Where the plan says that the copings of the whirl stand out of the water (top: their height over the deck), the walls go straight down from the surface: no ledge under water.
const ringTop = (L, deep) => L.whirl && L.whirl.top !== undefined && L.whirl.top > L.water_y ? 0 : deep;
// inner radius of the inner wall, its outer radius, inner radius of the outer wall
const WHIRL = L => L.whirl && L.whirl.inner_ring && ringTop(L, 1) === 0 ? [L.whirl.inner_ring.r_in, L.whirl.inner_ring.r_out, L.whirl.outer_wall.r_in] : [1.95, 2.0, 4.7];
const ring = (W, k, top) => W && [k === 0 ? W.inner_ring : W.outer_wall].map(r => `vec4(${[r.r_in, r.r_out, ...r.gap_deg.map(a => a * Math.PI / 180)].map(f)}), ${f(top)}`)[0];
// The fan of a fountain as the water under it sees it (fountains.js, launch()): the space between its lowest and its highest skin, and the lit mist where it comes down.
// x: metres from the slot outwards. Height of a skin: h + x * t - x * x * k.
const FAN_SEEN = L => {
  const q = fans(L)[0], h = q.y - L.water_y, sp = k => FAN.v0 + (FAN.v1 - FAN.v0) * k, par = (v, e) => [Math.tan(e), G / (2 * v * v * Math.cos(e) ** 2)], [t0, k0] = par(sp(0.2), FAN.e0), [t1, k1] = par(sp(0.75), FAN.e1);
  const land = (t, k) => (t + Math.sqrt(t * t + 4 * k * h)) / (2 * k), x0 = land(t0, k0), x1 = land(t1, k1);
  return { cx: Math.abs(q.x), r: q.r, h, t0, k0, t1, k1, top: h + t1 * t1 / (4 * k1) + 0.08, x1, reach: q.r + x1 + 1.6, ring: (x0 + x1) / 2 + 0.45, wide: 0.5 * (x1 - x0) + 0.55 };
};
const ROOF = L => ['roof_r', 'roof_l'].map((id, i) => `vec3(${(L.spots.find(s => s.id === id)?.pos || [i ? -13.2 : 13.2, 12.4, 21.2]).map(f)})`);
const WATER_FRAG = L => /* glsl */`
varying vec3 vW;
uniform vec4 uSlope;                 // rms slope of ripples, of undulations, share left near the walls, welling up of warm water
uniform vec4 uStep;                  // steps under water: how many, width and height of one; depth of the floor
uniform vec4 uRound;                 // half pools: centre x, z and radius of the round side; +1 thermal pool, -1 leisure pool
uniform vec3 uAbsorb, uMilk, uSky, uGlowCol, uDayIn;      // uDayIn: how this pool answers to daylight; only the strength of uSkyIn counts, the colour is that of the pool
uniform vec3 uDay, uSkyIn, uPoolOn;       // time of day (evening.js), 1, 0, 1 at 16:19: share of uSky that is there, daylight on top of it; lamps above, lamps below the surface, floodlights on the roof opposite
uniform float uDepth, uHaze, uFlood, uWash, uCausAmp, uTime, uFocal;
uniform vec4 uFix[${FIX_N}]; uniform int uFixN;     // underwater lamps: x, z, depth
uniform vec4 uSimWin;                // simulated patch: origin x, z, 1 / size, on
uniform highp sampler2DArray uWaves;  // layers: ripples, undulations, finest ripples
uniform sampler2D uSim, uBake, uCaustics;
uniform float uFineSlope;            // rms slope of the ripples under 16 cm
uniform float uMist;                  // mist that lies on the water: extinction x height
uniform float uFanSeen;              // how much of the fan the ripples keep together
uniform vec2 uGlare;                 // glints: strength, brightest value of a slice
uniform sampler2D uSteam; uniform mat4 uSteamMat; uniform float uSteamOn;      // steam of the picture before: light, share that passes; world -> its place
uniform vec4 uMover[${MOVERS}], uMoverTo[${MOVERS}]; uniform int uMovers;      // guests who move (setMovers): x, z, radius, limbs; direction x, z, speed, kick
uniform highp sampler2D uTable;      // rows 0..87: nearest bather per half metre of water, then the lamp lists of LampGrid, last row: the limbs of the guests who move
${LIGHT_GLSL}
${REFLECTION_GLSL}
${MAP_GLSL}
${NOISE_GLSL}
const float PI = 3.14159265;
const float WY = ${f(L.water_y)};
vec4 here = vec4(0.0);                         // poolMap() at this pixel
float lampsOn(vec4 bake){ return mix(uPoolOn.x, uPoolOn.y, clamp(bake.a / max(bake.g, 1e-4), 0.0, 1.0)); }      // uBake holds the light of the lamps above and below: how much of it burns

float fresnel(float c){              // unpolarised, air to water (n = 1.33)
  float g = sqrt(0.7769 + c * c), a = (g - c) / (g + c), b = (c * (g + c) - 1.0) / (c * (g - c) + 1.0);
  return min(0.5 * a * a * (1.0 + b * b), 1.0);
}

#ifdef POOL_HALF
// The fountain's fan of falling water and the lit mist along the ring where it comes down, as the reflected ray dir meets them from the surface point p. Neither the pools' mirror
// image nor the traced pools know them (they fly), so the water works them out itself, for both in the same way: eight steps through the space between the lowest and the highest skin.
// rgb: their light on its way down to the water; a: share of what lies behind them that still gets through. Lit as fountains.js lights them, with the shadows of the place that
// the ray meets: the reflection is dark where the skirt stands in the shadow of the statue. hl: length of dir.xz, rough: rms slope of the waves inside the pixel.
vec4 fanSeen(vec3 p, vec3 dir, float hl, float rough){
  vec4 res = vec4(0.0, 0.0, 0.0, 1.0);
  vec2 q0 = vec2(p.x * uRound.w - ${f(FAN_SEEN(L).cx)}, p.z), h = vec2(dir.x * uRound.w, dir.z) / hl;
  float k = max(dir.y / hl, 1.0e-3), b = dot(q0, h), disc = b * b - dot(q0, q0) + ${f(FAN_SEEN(L).reach ** 2)};
  if (disc > 0.0){
    float sq = sqrt(disc), sa = max(-b - sq, 0.0), sb = min(-b + sq, ${f(FAN_SEEN(L).top)} / k);
    if (sb > sa){
      float ds = (sb - sa) / 8.0, T = 1.0, mist = 0.0, ws = 0.0, wy = 0.0, wsum = 0.0;
      for (int i = 0; i < 8; i++){
        float s = sa + (float(i) + 0.5) * ds; vec2 q = q0 + h * s; float d = max(length(q), 0.05), x = max(d - ${f(FAN_SEEN(L).r)}, 0.0), si = q.y / d;
        float win = smoothstep(${f(Math.cos(FAN.half * 1.07))}, ${f(Math.cos(FAN.half * 0.92))}, q.x / d) * step(${f(FAN_SEEN(L).r * 0.8)}, d);
        float y1 = ${f(FAN_SEEN(L).h)} + x * (${f(FAN_SEEN(L).t1)} - ${f(FAN.tilt)} * si) - x * x * ${f(FAN_SEEN(L).k1)}, y0 = ${f(FAN_SEEN(L).h)} + x * (${f(FAN_SEEN(L).t0)} - ${f(FAN.tilt)} * si) - x * x * ${f(FAN_SEEN(L).k0)};
        float blur = 2.0 * rough * s + 0.03, top = y1 + blur, bot = max(y0, 0.0) - blur, ya = k * (s - 0.5 * ds), yb = k * (s + 0.5 * ds), ym = 0.5 * (ya + yb);
        float over = max(min(yb, top) - max(ya, bot), 0.0), a = 1.0 - exp(-mix(2.2, 0.9, clamp(x / ${f(FAN_SEEN(L).x1)}, 0.0, 1.0)) / max(top - bot, 0.05) * min(over / k, ds) * win), w = T * a;
        float ring = (x - ${f(FAN_SEEN(L).ring)}) / ${f(FAN_SEEN(L).wide)}, m = T * exp(-ring * ring - ym / 0.45) * win * ds;       // the mist: light only
        mist += m; wsum += w + 0.3 * m; ws += (w + 0.3 * m) * s; wy += w * clamp(ym, max(bot, 0.0), max(top, 0.0)) + 0.3 * m * ym; T *= 1.0 - a;
      }
      if (wsum > 0.003){
        float sm = ws / wsum; vec2 qm = q0 + h * sm; vec3 X = vec3(p.x + dir.x / hl * sm, WY + wy / wsum, p.z + dir.z / hl * sm), body = vec3(0.0), haze = vec3(0.0);
        for (int i = 0; i < ${SPOT_N}; i++){
          vec3 Ld = vec3(0.0); float dist = 0.0, at = spotAtten(i, X, Ld, dist);
          if (at > 1e-5){
            float sh = spotShadow(i, X, 0.00004), c = -dot(Ld, dir), g = 1.4225 + 1.3 * c, on = 0.0460 / (g * sqrt(g)), mm = 1.5625 + 1.5 * c;       // the lobes of fountains.js: skins and strings, mist
            vec3 E = uSpotCol[i] * at; E = mix(E, vec3(dot(E, vec3(0.3, 0.6, 0.1))), 0.3);
            body += E * (sh * (0.117 + 1.9 * on) + (1.0 - sh) * (0.014 + 0.95 * min(on, 0.45)));
            haze += E * (sh * min(0.0348 / (mm * sqrt(mm)), 0.5));
          }
        }
        // The skirt is strings of water with gaps between them, flying outwards. Waves smear a mirror image up and down and hardly sideways, so the strings that come towards the
        // eye stay columns of light in the water, and between them shows what lies behind the skirt.
        float az = atan(qm.y, max(qm.x, 1.0e-3)), rr = length(qm), s1 = wNoise(vec2(az * 26.0, rr * 0.6 - uTime * 2.5)), s2 = wNoise(vec2(az * 64.0 + 7.0, rr * 1.7 - uTime * 4.5));
        float strings = smoothstep(0.42, 0.74, 0.62 * s1 + 0.38 * s2), cov = (1.0 - T) * (0.22 + 0.78 * strings) * (1.0 - 0.9 * (az * uRound.w > 0.0 ? smoothstep(0.14, 0.72, az * uRound.w / ${f(FAN.half)}) : smoothstep(0.26, 0.88, abs(az) / ${f(FAN.half)})));      // thin towards its ends, as in fountains.js: full()
        cov *= uFanSeen;
        res = vec4((body * (0.55 + 1.25 * strings) + (uSky * uDay + uDayIn * dot(uSkyIn, vec3(0.3333))) * 0.10) * cov + haze * (0.9 * (1.0 - exp(-0.8 * mist))), 1.0 - cov);      // a long way through thin mist is no brighter than the veil itself
      }
    }
  }
  return res;
}
#endif
// Light that reaches the surface point p from the unit direction dir (upwards). n: wave normal, rough: rms slope per axis of the
// waves inside the pixel. This is the only place where the water looks at its surroundings; lamps are added by lampGlitter().
vec3 waterReflection(vec3 p, vec3 dir, vec3 n, float rough){
  // Distance to what is mirrored: the coping when the ray leaves the pool low, else something farther away.
  float hl = max(length(dir.xz), 1e-3), a = max(-here.x, 0.0) + 0.05; vec2 h = dir.xz / hl;
  float d1 = max(-poolMap(p.xz + h * a).x, 0.0), b = a + d1 + 0.05, d2 = max(-poolMap(p.xz + h * b).x, 0.0), te = b + d2 * (b - a) / max(d1 - d2, 0.25 * (b - a)), lift = te * dir.y / hl;
  vec3 c = mirrorSmear(p, n, rough, min(te, 14.0) + 0.1 + 9.0 * smoothstep(0.12, 0.7, lift), ${f(MIRROR_TOP)});
#ifdef POOL_HALF
  { vec4 fan = fanSeen(p, dir, hl, rough); c = c * fan.a + fan.rgb; }      // the falling water of the fountain and its mist stand before everything else that is mirrored
#endif
  // Steam is laid over the finished picture, so the mirror image has none. What one sees at the same height above the horizon serves instead.
  if (uSteamOn > 0.5){
    vec4 q = uSteamMat * vec4(p + dir * 20.0, 1.0); vec2 uv = q.xy / max(q.w, 0.1) * 0.5 + 0.5, o = abs(uv - 0.5) * 2.0;
    vec4 s = textureLod(uSteam, clamp(uv, 0.005, 0.995), 0.0); float k = step(0.1, q.w) * step(1e-5, s.r + s.a) * (1.0 - smoothstep(0.80, 1.25, max(o.x, o.y)));
    c = mix(c, c * s.a + max(s.rgb, 0.0), 0.9 * k);
  }
  return c;
}
// A breath of mist lies on the water, thinner than the steam of fog.js and lower than the eye. The mirrored ray creeps through it, the flatter the farther: walls lose some of their colour in it, as in the photographs.
vec3 lowMist(vec3 c, float up, vec3 light){ return mix(light, c, exp(-uMist / max(up, 0.02))); }      // light: what the mist itself sends to the eye

// ---- glitter
// A lamp shows wherever a piece of the surface happens to have just the slope that throws it into the eye. Seen at a slant a pixel is narrow
// but long: it holds several such pieces, one behind the other. So the shader looks at a few of them instead of a mean. Side by side the pieces of neighbouring pixels belong to the same
// waves, up and down they do not: the lamp falls into crisp horizontal slices, as in the photographs.
// The pieces lie on circles around the visitor that are spaced like the rows of the picture (evenly in 1 / distance). They stay where they are when he turns his head and when taa.js shifts the
// picture by a part of a pixel; a pixel only weighs them anew. So nothing twinkles that does not move in the water.
const int FACETS = ${FACETS};
vec4 facet[FACETS]; float facetAll = 1.0;      // slope x, z, variance per axis, weight; sum of the weights
vec3 facetAt(vec2 x, float size, float amp, float ampC){        // slope and variance of a piece of water, size: its width
  float n = float(textureSize(uWaves, 0).x) * size;
#ifdef FINE
  vec4 q = textureLod(uWaves, vec3(x * ${f(1 / TILE_A)}, 0.0), log2(max(n * ${f(1 / TILE_A)}, 1.0))); vec3 r = vec3(amp * q.xy, amp * amp * max(q.z - dot(q.xy, q.xy), 0.0));
  q = textureLod(uWaves, vec3(vec2(0.6 * x.x + 0.8 * x.y, -0.8 * x.x + 0.6 * x.y) * ${f(1 / TILE_C)}, 2.0), log2(max(n * ${f(1 / TILE_C)}, 1.0)));
  r += vec3(ampC * vec2(0.6 * q.x - 0.8 * q.y, 0.8 * q.x + 0.6 * q.y), ampC * ampC * max(q.z - dot(q.xy, q.xy), 0.0));
#else
  // one lookup has to do: the small ripples as the pixel itself sees them (main), with the strength of all
  vec4 q = textureLod(uWaves, vec3(vec2(0.83 * x.x + 0.5578 * x.y, -0.5578 * x.x + 0.83 * x.y) * ${f(UNF / TILE_A)} + 0.37, 0.0), log2(max(n * ${f(UNF / TILE_A)}, 1.0))); float a2 = amp * amp + ampC * ampC;
  vec3 r = vec3(sqrt(a2) * vec2(0.83 * q.x - 0.5578 * q.y, 0.5578 * q.x + 0.83 * q.y), a2 * max(q.z - dot(q.xy, q.xy), 0.0));
#endif
  r.z *= 0.5; return r;
}
// Slope that throws light from direction L to V (both upwards, away from the water), and how much of it the water mirrors at that angle.
vec3 aim(vec3 V, vec3 L){ vec3 H = V + L; return vec3(-H.xz / max(H.y, 0.02), fresnel(clamp(dot(V, H) * inversesqrt(dot(H, H)), 0.0, 1.0))); }
// The image of a round lamp in the slices of this pixel. need: the slope for it, rho: its angular radius, light: its radiance after the mirror. Tilting a facet along the view (to) moves the
// mirror image twice as far, tilting it sideways only by the sine of the view: in slopes the lamp is a flat spot, a few times wider across than along. The slopes inside a slice cover an even range.
// Lamps are hundreds of times brighter than white, and a camera (or the eye) sees every glint as white and no more: each slice is cut off by itself, so thin slices stay thin and gaps stay dark.
vec3 seen(vec2 need, float rho, float up, vec2 to, vec3 light){
  float sum = 0.0, m = max(max(light.r, max(light.g, light.b)), 1e-4), g = sqrt(m) * uGlare.x; vec2 R = vec2(0.5 * rho, rho / max(up, 0.10));
  for (int i = 0; i < FACETS; i++){ vec2 o = need - facet[i].xy, h = vec2(1.732 * sqrt(facet[i].z)), q = clamp(R + h - abs(vec2(dot(o, to), o.x * to.y - o.y * to.x)), vec2(0.0), 2.0 * min(R, h)) / (2.0 * h); sum += facet[i].w * min(q.x * q.y * g, uGlare.y); }
  return light * (sum / (facetAll * m));
}
// The lamps that matter here (LampGrid).
vec4 lampsAt(vec2 rel){
  float d = length(rel), m = abs(rel.x) + abs(rel.y) + 1e-5, q = rel.y >= 0.0 ? 1.0 - rel.x / m : 3.0 + rel.x / m;
  return texelFetch(uTable, ivec2(int(q * ${f(DIRS / 4)}) & ${DIRS - 1}, ${BODY_Z} + clamp(int(2.0 * log2(max(d, ${f(RING0)}) / ${f(RING0)})), 0, ${RINGS - 1})), 0);
}
vec3 lampGlitter(vec3 P, vec3 V, vec2 to, vec4 list, vec2 rest, float reach2){      // rest: slope of what is not in the facets, reach2: square of the steepest slope that occurs
  vec3 sum = vec3(0.0);
  for (int k = 0; k < 4; k++){
    float id = k == 0 ? list.x : k == 1 ? list.y : k == 2 ? list.z : list.w;
    if (id < 0.0) break;
    vec4 a = texelFetch(uTable, ivec2(int(id), ${BODY_Z + RINGS}), 0), c = texelFetch(uTable, ivec2(int(id), ${BODY_Z + RINGS + 1}), 0);
    vec3 L = a.xyz - P; float d2 = dot(L, L); L *= inversesqrt(d2);
    vec3 n = aim(V, L); vec2 o = n.xy - rest; if (dot(o, o) > reach2) continue;
    sum += seen(n.xy, a.w * inversesqrt(d2), V.y + L.y, to, c.rgb * vec3(2.2, 2.4, 2.5) * (0.165 * n.z / (a.w * a.w)));
  }
  return sum;
}

// The net of light under the waves (Waves), once as it is and once wider and turned, so that small meshes lie in large ones and no repetition shows. Mean 1. size: metres over which it is blurred.
float caustic(vec2 p, float size){
#ifdef FINE
  const float k = ${f(1 / TILE_C)}, wide = 0.41;
#else
  const float k = ${f(1 / TILE_A)}, wide = 0.71;
#endif
  const mat2 r = mat2(0.74, -0.6726, 0.6726, 0.74) * (k * wide); float l = log2(max(size * k * float(textureSize(uCaustics, 0).x), 1.0));
  return mix(1.0, textureLod(uCaustics, p * k, l).r, 0.70) * mix(1.0, textureLod(uCaustics, r * p + 0.4, max(l - 1.29, 0.0)).r, 0.60);
}

// ---- guests who move: swimmers, somebody who wades. Their limbs are capsules; everything here is worked out from them, so it is there at any distance.
int who = 0; float whoFar = 99.0;              // the nearest of them, metres to the circle that holds him
// One end of limb i (e = 0, with the radius) or the other (e = 1, with its kind: 0 skin, 1 dark cloth, 2 white cloth).
vec4 limbEnd(int i, int e){ return texelFetch(uTable, ivec2(who * ${LIMBS * 2} + i * 2 + e, ${BODY_Z + RINGS + 2}), 0); }
// Nearest limb on the way of the refracted ray d from the surface point p, at most reach away. at: normal, kind.
float limbHit(vec3 p, vec3 d, float reach, out vec4 at){
  at = vec4(0.0); int n = int(uMover[who].w);
  for (int i = 0; i < ${LIMBS}; i++){
    if (i >= n) break; vec4 a = limbEnd(i, 0), b = limbEnd(i, 1); vec3 e = b.xyz - a.xyz, q = p - a.xyz;
    float ee = max(dot(e, e), 1.0e-6), ed = dot(e, d), eq = dot(e, q), A = max(ee - ed * ed, 1.0e-6), B = ee * dot(d, q) - eq * ed, D = B * B - A * (ee * (dot(q, q) - a.w * a.w) - eq * eq);
    float t = (-B - sqrt(max(D, 0.0))) / A, y = eq + t * ed;                            // the long side, or else the round end
    vec3 r = y > 0.0 ? p - b.xyz : q; float k = dot(d, r), D2 = k * k - dot(r, r) + a.w * a.w; bool side = y > 0.0 && y < ee;
    if (!side) t = -k - sqrt(max(D2, 0.0));
    if (D > 0.0 && (side || D2 > 0.0) && t > 0.0 && t < reach){ reach = t; at = vec4((p + d * t - a.xyz - e * clamp(y / ee, 0.0, 1.0)) / a.w, b.w); }
  }
  return reach;
}
vec3 limbColor(float kind){ return kind < 0.5 ? vec3(0.58, 0.36, 0.27) : kind < 1.5 ? vec3(0.04, 0.05, 0.08) : vec3(0.72, 0.72, 0.70); }
// Metres to the nearest limb that breaks the surface.
float limbEdge(vec2 p){
  float best = 9.0; int n = int(uMover[who].w);
  for (int i = 0; i < ${LIMBS}; i++){
    if (i >= n) break; vec4 a = limbEnd(i, 0), b = limbEnd(i, 1); float ya = a.y - WY, dy = b.y - a.y, h = abs(dy) < 1.0e-3 ? 1.0e-3 : dy, t1 = (-0.95 * a.w - ya) / h, t2 = (0.95 * a.w - ya) / h;
    vec2 e = b.xz - a.xz; float t = clamp(clamp(dot(p - a.xz, e) / max(dot(e, e), 1.0e-6), min(t1, t2), max(t1, t2)), 0.0, 1.0), y = ya + h * t, c = a.w * a.w - y * y;      // only the part of the limb that is at the surface
    if (c > 0.0) best = min(best, length(p - a.xz - e * t) - sqrt(c));
  }
  return best;
}
// What the guests who move do to the surface at p: slope, foam. best: limbEdge().
vec3 movers(vec2 p, float best){
  vec3 r = vec3(0.0);
  if (best < 3.0){ vec2 o = p - uMover[who].xy; float q = max(best, 0.0); r.xy = o / (length(o) + 1.0e-3) * ((0.05 + 0.10 * uMoverTo[who].z) * exp(-q * 2.2) * cos(q * 34.0 - uTime * 18.5)); }              // rings from the skin
  for (int m = 0; m < ${MOVERS}; m++){
    if (m >= uMovers) break; vec4 F = uMoverTo[m]; vec2 o = p - uMover[m].xy; float u = -dot(o, F.xy), w = o.x * F.y - o.y * F.x, v = max(F.z, 0.05), back = max(u, 0.0);
    // The wake stands still behind the swimmer: two arms at 19.5 degrees with the short waves of that speed, longer ones across between them.
    float k0 = 9.81 / (v * v), g = min(k0 * 1.5, 70.0), arm = (abs(w) - 0.354 * u - 0.12) / (0.10 + 0.09 * back), fade = smoothstep(-0.3, 0.3, u) * exp(-back * 0.55) * F.z;
    r.xy += (0.8165 * F.xy + 0.5774 * sign(w) * vec2(F.y, -F.x)) * (0.16 * fade * exp(-arm * arm) * cos(g * (0.5774 * abs(w) - 0.8165 * u))) + F.xy * (0.05 * fade * exp(-w * w / (0.03 + 0.09 * back * back)) * cos(min(k0, 40.0) * u));
    vec2 q = o + F.xy * 0.9, q2 = o + F.xy * 1.35; r.z = max(r.z, F.w * (exp(-dot(q, q) / 0.09) + 0.45 * exp(-dot(q2, q2) / 0.22)));                                      // the feet beat air into the water
  }
  return r;
}

// ---- below the surface
struct Hit { float t, kind, s; };    // length of the way through the water; 0 floor or tread, 1 front of a step, 2 wall; metres to the stepped edge

// Where does the refracted ray d from the surface point p end? Over the short way that one sees into the water the distances to the
// walls and to the stepped edges change evenly, so two looks at the map are enough; the rest is arithmetic.
Hit under(vec3 p, vec3 d){
  float hl = max(length(d.xz), 1e-3), dn = -d.y, l = clamp(hl / dn * uStep.w, 0.2, 1.2), d0 = max(-here.x, 0.0);
  vec4 q = poolMap(p.xz + d.xz / hl * l);
  float v = ((q.x > 0.0 && abs(q.w - q.x) < 0.05 ? -q.w : q.w) - here.w) / l * hl, a = (-q.x - d0) / l * hl, i = clamp(floor(here.w / uStep.y), 0.0, uStep.x);
  Hit h = Hit(uStep.w / dn, 0.0, 99.0);
  for (int k = 0; k < 6; k++){
    float y = i < uStep.x ? (i + 1.0) * uStep.z : uStep.w, te = 1e5;
    if (v > 1e-3 && i < uStep.x) te = max(((i + 1.0) * uStep.y - here.w) / v, 0.0); else if (v < -1e-3 && i > 0.0) te = max((i * uStep.y - here.w) / v, 0.0);
    if (y / dn <= te){ h.t = y / dn; break; }
    if (v < 0.0){ i -= 1.0; if (te * dn > (i + 1.0) * uStep.z){ h.t = te; h.kind = 1.0; break; } } else i += 1.0;
  }
  if (a < -1e-3 && d0 < -a * h.t){ h.t = d0 / -a; h.kind = 2.0; }
  h.s = here.w + v * h.t; return h;
}
vec2 wallNormal(vec2 x){             // of the nearest wall, out of the water
  const vec2 e = vec2(0.08, 0.0); vec2 g = vec2(poolMap(x + e.xy).x - poolMap(x - e.xy).x, poolMap(x + e.yx).x - poolMap(x - e.yx).x); return g / max(length(g), 1e-4);
}
// Share of a pixel of size aa that is covered by a line of half width g at distance d.
float stripe(float d, float g, float aa){ return clamp(min(d + 0.5 * aa, g) - max(d - 0.5 * aa, -g), 0.0, aa) / aa; }

// How dark is the strip along the edge of a step? c: metres from its inner end, w: width of the step, u: metres along the edge.
float nosing(float c, float w, float u, float aa){ return stripe(w - c, 0.020, aa) * (0.55 + 0.45 * smoothstep(0.30, 0.55, wNoise(vec2(u * 3.1, 7.0)))); }
// Cream tiles, 24 x 12 cm, laid like bricks. aa: size of the pixel.
vec3 tiles(vec2 u, float aa){
  const vec2 c = vec2(0.24, 0.12); u.x += 0.5 * c.x * mod(floor(u.y / c.y), 2.0); vec2 i = floor(u / c), e = 0.5 * c - abs(u - (i + 0.5) * c);
  float joint = max(stripe(e.x, 0.0045, aa), stripe(e.y, 0.0045, aa)), tone = mix(wHash(mod(i, 511.0) + 3.7), 0.5, smoothstep(0.05, 0.22, aa));
  return mix(vec3(0.86, 0.775, 0.61) * (0.84 + 0.30 * tone), vec3(0.36, 0.35, 0.29), joint * 0.85);
}

#ifdef POOL_RECT
// Light blue tiles of 10 cm on the floor and the walls of the swim pool.
vec3 mosaic(vec2 u, float aa){
  vec2 i = floor(u * 10.0), e = 0.05 - abs(u - (i + 0.5) * 0.1); float joint = max(stripe(e.x, 0.002, aa), stripe(e.y, 0.002, aa)), tone = mix(wHash(mod(i, 511.0) + 1.3), 0.5, smoothstep(0.03, 0.12, aa));
  return mix(vec3(0.33, 0.64, 0.75) * (0.90 + 0.20 * tone), vec3(0.40, 0.58, 0.62), joint * 0.6);
}
// Metres from the point x to the middle of the nearest rope; the ropes wander a little, see LaneRopes.
float ropeAt(vec2 x){ float z = clamp(floor((x.y - ${f(ROPE_Z[0])}) / ${f(ROPE_Z[1] - ROPE_Z[0])} + 0.5), 0.0, 3.0) * ${f(ROPE_Z[1] - ROPE_Z[0])} + ${f(ROPE_Z[0])}; return abs(x.x) < ${f(ROPE_X)} ? abs(x.y - z - ROPE_WANDER(x.x, z)) : 9.0; }
// Light from direction L on its way to the floor at x, "down" metres below the surface: did it have to pass a rope? 1 = no.
float ropeShade(vec2 x, float down, vec3 L){ float si = 0.7519 * sqrt(max(1.0 - L.y * L.y, 0.0)); return 0.22 + 0.78 * smoothstep(0.010, 0.185, ropeAt(x + normalize(L.xz) * (down * si / sqrt(1.0 - si * si)))); }
// The tiled basin seen along d from the surface point p. q: where that ends, E: light from above that has entered the water, foot: size of the pixel.
vec3 basin(vec3 p, vec3 d, Hit q, vec3 E, float foot){
  vec3 h = vec3(p.x, WY, p.z) + d * q.t; float down = WY - h.y;
  vec4 fl = textureLod(uBake, (h.xz - vec2(${f(BAKE.x0)}, ${f(BAKE.z0)})) / vec2(${f(BAKE.w)}, ${f(BAKE.d)}), 0.0);
  fl.rgb *= lampsOn(fl); vec2 uv = h.xz; vec3 lit;
  if (q.kind > 0.5){ vec2 n = wallNormal(h.xz); uv = vec2(abs(n.x) > 0.7 ? h.z : h.x, down); }
  float ca = mix(1.0, caustic(uv, foot + 0.010), uCausAmp);
  vec3 alb = mosaic(uv, foot);
  lit = E * exp(-uAbsorb * down * 1.12) * ca + fl.rgb * mix(1.0, ca, 0.6);
#ifdef INTERIOR_FULL
  float w = uStep.y, n = uStep.x * w; bool ends = abs(h.x) > 20.0;
  if (q.kind < 1.5 && q.s < n + 0.01){                                       // steps are cream like those of the thermal pool, with a dark strip along the edge
    float c = fract(q.s / w) * w; vec2 u = q.kind < 0.5 ? (ends ? h.zx : h.xz) : vec2(ends ? h.z : h.x, down);
    alb = tiles(u, foot); if (q.kind < 0.5) alb *= 1.0 - 0.25 * exp(-9.0 * c); else lit *= 0.7;
    if (q.kind < 0.5) alb = mix(alb, vec3(0.08, 0.14, 0.17), 0.8 * nosing(c, w, u.x, foot));
  } else if (q.kind > 1.5){
    alb = mix(vec3(0.10, 0.26, 0.42), alb, smoothstep(0.24 - foot, 0.24 + foot, down)) * (0.75 + 0.25 * smoothstep(0.0, 0.012 + foot, abs(fract(uv.x / 0.15) - 0.5) * 0.15));
    float r2 = 1e3; for (int i = 0; i < ${FIX_N}; i++){ if (i >= uFixN) break; vec2 o = h.xz - uFix[i].xy; r2 = min(r2, dot(o, o) + (down - uFix[i].z) * (down - uFix[i].z)); }
    float r = sqrt(r2), aa = foot * 0.7 + 0.004;
    lit = lit * 0.8 + uGlowCol * exp(-uAbsorb * r) * (uPoolOn.y * 0.07 / (r2 + 0.05) * exp(-r * 1.4));
    float lens = (1.0 - smoothstep(0.08 - aa, 0.08 + aa, r)) * min(1.0, 0.011 / (aa * aa + 0.011));
    alb = mix(alb, vec3(0.35), lens); lit += lens * vec3(1.0, 13.0, 16.0) * (22.0 * uPoolOn.y);
  }
#endif
  if (whoFar < 1.3){                                                         // somebody swims between the surface and the floor
    vec4 at; float t = limbHit(p, d, q.t, at);
    if (t < q.t){ q.t = t; down = -d.y * t; alb = limbColor(at.w); lit = E * exp(-uAbsorb * down * 1.12) * (mix(1.0, caustic(p.xz + d.xz * t, foot + 0.02), 0.5 * uCausAmp) * (0.45 + 0.55 * max(at.y, 0.0))) + fl.rgb * (0.65 - 0.35 * at.y); }
  }
  vec3 k = exp(-(uAbsorb + uHaze) * q.t);
  return alb * lit / PI * k + uMilk * (E + fl.rgb * 0.7) / PI * (1.0 - exp(-uHaze * q.t));
}
#endif

#ifdef POOL_HALF
float alongEdge(vec2 x){             // metres along the nearest edge of the pool
  vec2 q = vec2((x.x - uRound.x) * uRound.w, x.y - uRound.y);
  float u = uRound.z - abs(q.y) < abs(x.x) - ${f(L.platform ? 29.4 : 30)} ? x.x : x.y;
  ${L.platform ? `vec2 b = vec2(abs(x.x) - ${f(L.platform.cx)}, x.y); if (dot(b, b) < ${f((L.platform.r + 0.5) ** 2)}) u = atan(b.y, b.x) * ${f(L.platform.r)};` : ''}
  if (q.x > 0.0) u = atan(q.y, q.x) * uRound.z;
  return u;
}
#ifdef POOL_WHIRL
const vec2 WC = vec2(${L.whirl ? `${f(L.whirl.cx)}, ${f(L.whirl.cz)}` : '0.0, 0.0'});
// A ring of masonry that stands in the pool, open on one side. a: inner and outer radius, opening from .. to (radians), top: metres below the surface.
void ringHit(vec2 p, vec3 d, vec4 a, float top, inout Hit h, inout vec2 uv){
  float tt = top / -d.y; vec2 q = p - WC, e = q + d.xz * tt; float r = length(e), g = atan(e.y, e.x); g += g < 0.0 ? 6.2831853 : 0.0;
  if (tt < h.t && r > a.x && r < a.y && !(g > a.z && g < a.w)){ h = Hit(tt, 3.0, r - a.x); uv = vec2(g * a.y, r); }
  else {
    // its upright faces: the outer one from outside, the inner one from inside
    float A = max(dot(d.xz, d.xz), 1e-5), b = dot(q, d.xz), l = length(q), R = l > a.y ? a.y : a.x, D = b * b - A * (l * l - R * R);
    if (D > 0.0 && !(l < a.y && l > a.x)){
      float t = (l > a.y ? -b - sqrt(D) : -b + sqrt(D)) / A;
      if (t > tt && t < h.t){
        e = q + d.xz * t; g = atan(e.y, e.x); g += g < 0.0 ? 6.2831853 : 0.0;
        if (!(g > a.z && g < a.w)){ h = Hit(t, 4.0, 99.0); uv = vec2(g * R, -d.y * t); }
      }
    }
  }
}
#endif

// The mineral water seen along d from the surface point p: the glow of the water itself, and through it what is near: steps, walls,
// floor, and the bather B (bl, bAx: place and half axes in his own frame). E: light on the water, net: how sharply the waves focus it.
vec3 mineral(vec3 p, vec3 d, vec3 E, float net, float foot, vec4 B, vec2 bl, vec2 bAx){
  Hit h = under(p, d); vec2 uv = vec2(0.0);
#ifdef POOL_WHIRL
  if (dot(p.xz - WC, p.xz - WC) < 42.0){ ringHit(p.xz, d, ${ring(L.whirl, 0, ringTop(L, 0.42)) || 'vec4(1.0), 9.0'}, h, uv); ringHit(p.xz, d, ${ring(L.whirl, 1, ringTop(L, 0.10)) || 'vec4(1.0), 9.0'}, h, uv); }
#endif
  float t = h.t, down = -d.y; vec3 ext = uAbsorb + uHaze, light = E * uMilk / PI * (1.0 + 0.30 * (net - 1.0)), col = light;
  if (ext.g * t < 4.5){
    vec3 x = p + d * t; float deep = WY - x.y, w = uStep.y, steps = uStep.x * w, shade = 1.0, lit = 1.0, c = fract(h.s / w) * w;
    if (h.kind < 0.5){                                                       // treads and floor
      bool tread = h.s < steps; uv = tread ? vec2(alongEdge(x.xz), h.s) : x.xz; shade = 1.0 - 0.34 * exp(-9.0 * (tread ? c : h.s - steps));
      lit = mix(1.0, caustic(x.xz, foot + 0.03), 0.8 * uCausAmp);
    } else if (h.kind < 2.5){ uv = vec2(alongEdge(x.xz), deep); lit = 0.62; shade = 1.0 - 0.30 * exp(-8.0 * max(uDepth - deep, 0.0)); }
    else if (h.kind > 3.5) lit = 0.62;
    vec3 alb = tiles(uv, foot);
    if (h.kind < 0.5 && h.s < steps) alb = mix(alb, vec3(0.09, 0.15, 0.15), 0.85 * nosing(c, w, uv.x, foot));       // dark strip along the edge of each step
    if (h.kind > 1.5 && h.kind < 2.5) alb = mix(vec3(0.16, 0.24, 0.24), alb, 0.45 + 0.55 * smoothstep(0.02, 0.10, deep));          // dirt and lime at the water line
    col = mix(light, alb * E * (exp(-0.42 * deep) * shade * lit) / PI, exp(-ext * t));
  }
  if (whoFar < 1.3){
    vec4 at; float th = limbHit(p, d, t, at);
    if (th < t){ col = mix(light, limbColor(at.w) * E * (exp(-0.42 * th * down) * (0.55 + 0.45 * at.y)) / PI, exp(-ext * th)); t = th; }
  }
  if (B.w > 0.0){
    // the bather goes on below the surface: chest, hips and legs, broken up by the waves
    float s = sin(B.z), k = cos(B.z); vec3 o = vec3(bl.x, 0.0, bl.y), e = vec3(k * d.x - s * d.z, d.y, s * d.x + k * d.z);
    for (int i = 0; i < 2; i++){
      vec3 ax = i == 0 ? vec3(bAx.x, 0.46, bAx.y) : vec3(bAx.x * 0.80, 0.62, bAx.y * 0.95), q = (o + vec3(0.0, i == 0 ? 0.26 : 0.84, i == 0 ? 0.0 : -0.05)) / ax, u = e / ax;
      float A = dot(u, u), b = dot(q, u), D = b * b - A * (dot(q, q) - 1.0); if (D <= 0.0) continue;
      float th = max((-b - sqrt(D)) / A, 0.0); if (-b + sqrt(D) <= 0.0 || th >= t) continue;
      vec3 n = normalize((q + u * th) / ax); float pants = smoothstep(0.62, 0.70, th * down);
      vec3 skin = mix(vec3(0.58, 0.36, 0.27), vec3(0.05, 0.06, 0.09), pants * step(0.35, fract(B.x * 7.3)));
      col = mix(light, skin * E * (exp(-0.42 * th * down) * (0.55 + 0.45 * n.y)) / PI, exp(-ext * th) * smoothstep(0.0, 0.12, D)); t = th;
    }
  }
  return col;
}
#endif

void main(){
  vec3 P = vec3(vW.x, WY, vW.z), V = cameraPosition - P; float D = length(V); V /= D; here = poolMap(P.xz);
  vec2 p = P.xz, gx = dFdx(p), gy = dFdy(p); float lx = dot(gx, gx), ly = dot(gy, gy), footL = sqrt(max(lx, ly)), footS = sqrt(min(lx, ly)) + 1e-5, nv = max(V.y, 0.035);
  float edge = max(-here.x, 0.0), touch = edge, foam = 0.0, churn = 0.0; vec2 go = vec2(0.0); float fa = 0.0, fr = 0.0;
#ifdef POOL_RECT
  touch = min(edge, ropeAt(p) - 0.066);
#else
  // where the fountain comes down: fq = metres from the middle of the fan, straight out and sideways
  vec2 fq = vec2(p.x * uRound.w - ${f(Math.abs(fans(L)[0].x))}, p.y); fr = length(fq); fa = fq.y / max(fr, 0.01); go = vec2(0.42 * uRound.w, 0.10) * uTime;
  if (fr < 10.0){
    float within = 1.0 - smoothstep(${f(FAN.half * 0.9)}, ${f(FAN.half * 1.15)}, acos(clamp(fq.x / max(fr, 0.01), -1.0, 1.0)));
    churn = within * smoothstep(${f(fanReach(L)[0] - 2)}, ${f(fanReach(L)[0])}, fr) * (1.0 - smoothstep(${f(fanReach(L)[1])}, 9.9, fr));                    // its white foam comes with the fountain (fountains.js)
  }
#ifdef POOL_WHIRL
  { // the whirl circle: air bubbles up over the ring of seats, and the water runs round between the two walls
    vec2 q = p - WC; float r = length(q);
    if (r < 5.4){
      // bubbles inside the inner wall, running water in the corridor between the two walls (the walls themselves stand out of the water: a prop of the model)
      float bub = smoothstep(${f(WHIRL(L)[0] - 0.9)}, ${f(WHIRL(L)[0] - 0.6)}, r) * (1.0 - smoothstep(${f(WHIRL(L)[0] - 0.25)}, ${f(WHIRL(L)[0])}, r)), run = smoothstep(${f(WHIRL(L)[1])}, ${f(WHIRL(L)[1] + 0.3)}, r) * (1.0 - smoothstep(${f(WHIRL(L)[2] - 0.3)}, ${f(WHIRL(L)[2])}, r)), a = atan(q.y, q.x);
      foam = max(foam, 0.62 * bub); churn = max(churn, max(0.8 * bub, 0.45 * run)); go = p - vec2(a * 3.2 - uTime * 0.24, r * 1.6); fr = r; fa = a * 0.5;
    }
  }
#endif
#endif
  // nearest bather: x, z, heading, size (0 = nobody within reach)
  float hard = 1.0;                                       // stone, tiles and plastic get the full contact line, skin only its dark side
  vec4 B = texelFetch(uTable, clamp(ivec2((p - vec2(${f(BAKE.x0)}, ${f(BAKE.z0)})) * 2.0), ivec2(0), ivec2(${BODY_X - 1}, ${BODY_Z - 1})), 0);
  vec2 bl = vec2(9.0), bAx = vec2(0.20, 0.12), rings = vec2(0.0);
  if (B.w > 0.0){
    vec2 b = p - B.xy; float c = cos(B.z), s = sin(B.z), bd; bl = vec2(c * b.x - s * b.y, s * b.x + c * b.y); bAx *= B.w;
    vec2 e = bl / bAx; float k = length(e) + 1e-4; bd = (k - 1.0) * k / length(e / bAx); hard = smoothstep(0.0, 0.05, bd - touch); touch = min(touch, bd);
    // small rings: nobody stands quite still
    float r = max(bd, 0.0), a = 0.075 * exp(-r * 1.7) * (0.35 + 0.65 * max(sin(uTime * 0.83 + B.x * 7.0), 0.0)) * exp(-footL * footL * 260.0);
    rings = b / (length(b) + 1e-3) * a * cos(r * 38.0 - uTime * 20.0);
  }

  vec3 stirred = vec3(0.0);
  if (uMovers > 0){
    for (int m = 0; m < ${MOVERS}; m++){ if (m >= uMovers) break; float d = length(p - uMover[m].xy) - uMover[m].z; if (d < whoFar){ whoFar = d; who = m; } }
    if (whoFar < 6.0){ float best = whoFar < 0.5 ? limbEdge(p) : 9.0; if (best < touch){ touch = best; hard = 0.35; } stirred = movers(p, best); rings += stirred.xy * exp(-footL * footL * 90.0); }
  }

  // ---- shape of the surface: mean slope of the pixel, and variance of the waves inside it
  // SHARP: the pictures before add detail (taa.js), so each of them may look closer than one pixel.
  const float SHARP = ${f(WAVE_BIAS)};
#ifdef FINE
  const float A2_SCALE = ${f(0.71 / TILE_A)};
#else
  const float A2_SCALE = ${f(UNF / TILE_A)};
#endif
  vec4 wb = texture(uWaves, vec3(p * ${f(1 / TILE_B)}, 1.0), SHARP);
  float near = mix(uSlope.z, 1.0, smoothstep(0.0, 1.8, edge)), stir = wNoise(p * 0.27 + vec2(uTime * 0.040, -uTime * 0.031)); stir = mix(stir, wNoise(p * 0.74 - vec2(uTime * 0.05, uTime * 0.06)), 0.4);      // 0..1: here somebody has just swum by, there it lies still
#ifdef POOL_RECT
  float amp = uSlope.x * near * (0.30 + 1.45 * stir) * (1.0 + 0.22 * wb.w), ampB = uSlope.y * near * (0.5 + stir);
#else
  float amp = uSlope.x * near * (1.0 + 0.22 * wb.w) * (1.0 + 1.5 * churn), ampB = uSlope.y * near * (1.0 + 1.2 * churn);
#endif
#ifdef POOL_HALF
  { float b = wNoise(p * 0.8 + vec2(uTime * 0.22, -uTime * 0.17)); amp *= 1.0 + uSlope.w * (1.3 * b * b * b - 0.12); }        // warm water welling up here and there
#endif
  // Without FINE (lower levels) there is no tile for the finest ripples: the second look at the first tile is taken ${f(UNF)} times smaller and stands in for them, at no cost.
  // (As a mere variance they would blur every lamp into one smooth pale column.)
  vec4 a1 = texture(uWaves, vec3(p * ${f(1 / TILE_A)}, 0.0), SHARP), a2 = texture(uWaves, vec3(vec2(0.83 * p.x + 0.5578 * p.y, -0.5578 * p.x + 0.83 * p.y) * A2_SCALE + 0.37, 0.0), SHARP);
  vec2 a2r = vec2(0.83 * a2.x - 0.5578 * a2.y, 0.5578 * a2.x + 0.83 * a2.y); float a1v = max(a1.z - dot(a1.xy, a1.xy), 0.0), a2v = max(a2.z - dot(a2.xy, a2.xy), 0.0);
#ifdef FINE
  vec2 rest = ampB * wb.xy + rings, s = amp * (0.8 * a1.xy + 0.6 * a2r);
  float var = amp * amp * (0.64 * a1v + 0.36 * a2v) + ampB * ampB * max(wb.z - dot(wb.xy, wb.xy), 0.0);
#else
  vec2 rest = ampB * wb.xy + rings, s = amp * a1.xy;
  float var = amp * amp * a1v + ampB * ampB * max(wb.z - dot(wb.xy, wb.xy), 0.0);
#endif
  vec2 broad = s;
  float ampC = uFineSlope * (0.62 + 0.36 * stir + 0.40 * wNoise(p * 0.7 + vec2(-uTime * 0.11, uTime * 0.07))) * near * (1.0 + 1.6 * churn);
#ifdef FINE
  { vec4 c1 = texture(uWaves, vec3(vec2(0.6 * p.x + 0.8 * p.y, -0.8 * p.x + 0.6 * p.y) * ${f(1 / TILE_C)}, 2.0), SHARP), c2 = texture(uWaves, vec3(vec2(0.2 * p.x - 0.9798 * p.y, 0.9798 * p.x + 0.2 * p.y) * ${f(0.73 / TILE_C)} + 0.41, 2.0), SHARP);
    s += ampC * (0.75 * vec2(0.6 * c1.x - 0.8 * c1.y, 0.8 * c1.x + 0.6 * c1.y) + 0.66 * vec2(0.2 * c2.x + 0.9798 * c2.y, -0.9798 * c2.x + 0.2 * c2.y));
    var += ampC * ampC * (0.56 * max(c1.z - dot(c1.xy, c1.xy), 0.0) + 0.44 * max(c2.z - dot(c2.xy, c2.xy), 0.0)); }
#else
  s += ampC * a2r; var += ampC * ampC * a2v;
#endif
  vec2 sq = (p - uSimWin.xy) * uSimWin.z, sb = smoothstep(vec2(0.0), vec2(0.12), sq) * (1.0 - smoothstep(vec2(0.88), vec2(1.0), sq)) * uSimWin.w;
  vec2 sw = clamp(textureLod(uSim, clamp(sq, 0.0, 1.0), 0.0).zw, -0.6, 0.6) * (sb.x * sb.y); float sa = exp(-120.0 * footL * footS), sv = dot(sw, sw) * (1.0 - sa * sa);
  rest += sw * sa; var += sv; vec2 own = s; s += rest;
  vec2 d1 = dFdx(sw), d2 = dFdy(sw);                      // the simulated rings have no mipmaps: what changes from this pixel to the next stands for their variance
  float v = 0.5 * var + 0.10 * (dot(d1, d1) + dot(d2, d2)) * sa + 4.0e-6, vAll = 0.5 * (amp * amp + ampB * ampB + ampC * ampC + sv) + 1.0e-5;
  s *= min(1.0, 0.55 / (length(s) + 1e-4));

  vec3 N = normalize(vec3(-s.x, 1.0, -s.y)); float c0 = dot(N, V);
  if (c0 < 0.03){ N = normalize(N + V * (0.03 - c0)); c0 = 0.03; }              // a facet turned away is hidden by the wave before it
  float rough = sqrt(v), F = fresnel(min(sqrt(c0 * c0 + 0.7 * v), 1.0));
  vec3 R = reflect(-V, N); R = normalize(vec3(R.x, abs(R.y) + 0.004, R.z));
  vec3 refl = waterReflection(P, R, N, rough);

#ifdef POOL_RECT
  // What lies below is seen mostly through the broader waves; the finest would fray every edge down there.
  vec2 sr = mix(broad, own, 0.35) + rest; vec3 T = refract(-V, normalize(vec3(-sr.x, 1.0, -sr.y)), 0.7519); T.y = min(T.y, -0.3); T = normalize(T);
#ifdef INTERIOR_FULL
  Hit bed = under(P, T);
#else
  Hit bed = Hit(uDepth / -T.y, 0.0, 99.0);
#endif
#endif

  // ---- lamps: glitter, and light that goes in
  vec2 to = -V.xz / max(length(V.xz), 1e-3); vec4 list = lampsAt(p - cameraPosition.xz); vec3 glint = vec3(0.0), flood = vec3(0.0), onTop = vec3(0.0);
  float reach2 = 2.0 * vAll * ${f(STEEP * STEEP / 2)}; bool lit = list.x >= 0.0, beam = false;
  for (int i = 0; i < ${SPOT_N}; i++){ vec3 Ld; float ds; if (spotAtten(i, P, Ld, ds) > 1e-5 && Ld.y >= 0.0){ beam = true; vec2 o = aim(V, Ld).xy - rest; lit = lit || dot(o, o) < reach2; } }
  liveNow = vec4(1.0); if (uLiveN > 0 && beam) liveNow = liveAll(P);      // guests who stand in a floodlight throw their shadow on the water (visitor.js): looked up once, and only where a floodlight reaches
  if (lit){
    // Close by all pieces of a pixel are the same bit of water and carry its true slope.
    vec2 rel = p - cameraPosition.xz; float r = max(length(rel), 0.05), far = smoothstep(0.012, 0.045, footL), q = footS * ${f(2 * Math.PI / 0.065)}, least = 6.0e-7 + (0.018 * ampC * ampC + 0.0010 * amp * amp) * min(q * q, 2.0) + 0.5 * sv;
    float k = inversesqrt(far * far + (1.0 - far) * (1.0 - far)); vec2 h = rest + own * ((1.0 - far) * k);
    float K = exp2(0.5 * floor(2.0 * log2(max(cameraPosition.y - WY, 0.05) * uFocal) + 0.5)) * 3.5, u = K / r, du = 0.6 * footL * u / r, j0 = floor(u - ${f(FACETS / 2 - 0.5)}), all = 0.0;      // u: number of the circle, du: circles that half a pixel (and a bit) covers
    for (int i = 0; i < FACETS; i++){
      float j = max(j0 + float(i), 0.5), w = clamp(min(j + 0.5, u + du) - max(j - 0.5, u - du), 1.0e-3, 1.0); vec3 q = facetAt(cameraPosition.xz + rel * (K / j / r), footS * 0.7, amp, ampC);
      all += w; facet[i] = vec4(h + q.xy * (far * k), mix(v, q.z + least, far), w);
    }
    facetAll = all;
    if (list.x >= 0.0) glint = lampGlitter(P, V, to, list, rest, reach2);
  }
  for (int i = 0; i < ${SPOT_N}; i++){
    vec3 Ld; float ds, at = spotAtten(i, P, Ld, ds);
    if (at < 1e-5 || Ld.y < 0.0) continue;
    float sh = spotShadowSoft(i, P + vec3(0.0, 0.015, 0.0), 0.00002, D > 30.0 ? 0.0 : SHADOW_BLUR);
    if (sh <= 0.0) continue;
    vec3 E = uSpotCol[i] * (at * sh), n = aim(V, Ld); vec2 o = n.xy - rest;
    if (dot(o, o) < reach2) glint += seen(n.xy, 0.16 / ds, V.y + Ld.y, to, E * (12.0 * ds * ds * n.z));
#ifdef POOL_RECT
    E *= ropeShade(P.xz + T.xz * bed.t, -T.y * bed.t, Ld);
#endif
    onTop += E * Ld.y; flood += E * (max(mix(Ld.y, dot(N, Ld), 0.65), 0.0) * (1.0 - fresnel(Ld.y)));      // slopes that face the lamp take in more
  }

  // ---- the body of the water
  vec3 dayE = uDayIn * dot(uSkyIn, vec3(0.3333)), sky = uSky * uDay + dayE, E = sky + flood * uFlood, body;
#ifdef POOL_RECT
  // The rows of floodlights on the roof opposite the cascade shine on the whole pool. They are too many for shadow maps; the ropes throw shadows on the floor.
  for (int i = 0; i < 2; i++){ vec3 Ld = (i == 0 ? ${ROOF(L)[0]} : ${ROOF(L)[1]}) - P; float d2 = dot(Ld, Ld); Ld *= inversesqrt(d2); E += vec3(1.0, 0.86, 0.66) * (uWash * uPoolOn.z * Ld.y / d2 * ropeShade(P.xz + T.xz * bed.t, -T.y * bed.t, Ld)); }
#endif
#ifdef POOL_RECT
  body = basin(P, T, bed, E, sqrt(footL * footS) + rough * uDepth * 0.25);
#else
  vec3 T = refract(-V, N, 0.7519); T.y = min(T.y, -0.35); T = normalize(T);
  vec4 st = textureLod(uBake, (p + T.xz * (0.35 / -T.y) - vec2(${f(BAKE.x0)}, ${f(BAKE.z0)})) / vec2(${f(BAKE.w)}, ${f(BAKE.d)}), 0.0);          // the glow of the lamps below wavers with the surface
  st.rgb *= lampsOn(st);
  E = (E + st.rgb) * (1.0 + 0.06 * wb.w + 0.12 * (wNoise(p * 0.55 + vec2(uTime * 0.03, 0.0)) - 0.5));                       // clouds of minerals
  body = mineral(P, T, E, caustic(p, max(footL * 3.0, 0.14)), sqrt(footL * footS) + rough * 0.3, B, bl, bAx);
  if (B.w > 0.0) body *= 1.0 - 0.18 * exp(-max(touch, 0.0) * 6.0);                                                    // the body shades the haze around it

  // ---- foam and bubbles where the fountain comes down
  if (churn > 0.01){
    // Mostly air beaten under: a pale cloud. On top of it strings of foam between the eddies, finer and finer the closer one looks.
    vec2 q = p - go; float n1 = wNoise(q * 1.9), n2 = wNoise(p * 5.3 - go * 1.6), n3 = wNoise(vec2(fa * 26.0, fr * 1.7 - uTime * 1.1)); vec2 bend = vec2(n1, n2) * 0.30;
    float r1 = 1.0 - abs(2.0 * wNoise((q + bend) * 3.3) - 1.0), r2 = 1.0 - abs(2.0 * wNoise((p + bend) * 9.1 - go * 4.0) - 1.0), r3 = mix(1.0 - abs(2.0 * wNoise(p * 25.0 - go * 9.0) - 1.0), 0.5, smoothstep(0.012, 0.04, footL)), r4 = mix(wNoise(p * 71.0 - go * 21.0), 0.5, smoothstep(0.004, 0.014, footL));
    float froth = clamp(foam * (0.34 + 0.62 * n1 + 0.42 * n3) + 0.30 * churn * (n1 + n3 - 0.75), 0.0, 1.0);
    float lace = 0.42 * r1 * r1 + 0.32 * r2 * r2 + 0.18 * r3 * r3 + 0.10 * r4, need = 0.93 - 0.30 * foam * (0.5 + 0.55 * n1 + 0.4 * n3) - 0.07 * churn;
    float white = smoothstep(need - 0.10, need + 0.13, lace + 0.10) * 0.80 * min(foam * 12.0, 1.0);
    vec3 light = onTop * 0.9 + st.rgb * 0.8 + sky * 1.1;
    body = mix(body, vec3(0.66, 0.84, 0.80) * light / PI, 0.46 * froth);
    F *= 1.0 - 0.8 * white; glint *= 1.0 - 0.7 * white; body = mix(body, vec3(0.90, 0.92, 0.90) * light * clamp(0.92 + 0.9 * dot(s, vec2(0.6, 0.8)), 0.72, 1.12) / PI, white);
  }
#endif

  if (stirred.z > 0.01){                                  // white water behind a kick
    float n = 0.55 * wNoise(p * 7.0 + vec2(0.0, uTime * 1.3)) + 0.45 * wNoise(p * 23.0 - vec2(uTime * 2.1, 0.0)), a = smoothstep(0.62 - 0.5 * stirred.z, 0.95 - 0.45 * stirred.z, n) * min(stirred.z * 2.0, 0.85);
    body = mix(body, vec3(0.80, 0.86, 0.90) * E * 1.1 / PI, a); F *= 1.0 - 0.8 * a; glint *= 1.0 - 0.6 * a;
  }
  refl = lowMist(refl, V.y, max(E - dayE, 0.0) * vec3(0.56, 0.40, 0.19) + dayE * 0.28);      // the angle of the calm water, or the mist would even out the ripples. At dusk the lamps and the lit walls colour the mist (far water in his photographs: 0.29 / 0.25 / 0.20), by day it is thin and grey
  // ---- contact line: the water climbs whatever stands in it. A dark wet line, and the bright edge of the meniscus.
  // Both are thinner than a pixel from a few metres on: each is the mean over the pixel's stretch of water (lo .. hi metres from the thing), cut off at the thing itself. A value taken at one
  // point of the pixel would change with the part of a pixel by which every picture is shifted, and the water line would alternate from picture to picture.
  float w = min(fwidth(touch), 2.0 * footL) + 1e-4, lo = max(touch - 0.5 * w, 0.0), hi = max(touch + 0.5 * w, lo + 1e-4);
  float rim = 0.020 * (exp(-lo / 0.020) - exp(-hi / 0.020)) / (hi - lo) * step(-0.05, touch);
  float men = hard * 0.0062 * (tanh(1.2 * (hi - 0.016) / 0.007) - tanh(1.2 * (lo - 0.016) / 0.007)) / (hi - lo);      // a bright line 7 mm wide, 16 mm out: the integral of exp(-x * x)
  body *= 1.0 - 0.45 * rim; refl *= 1.0 - 0.35 * rim;
  vec3 col = mix(body, refl, F) + glint + (E * vec3(0.20, 0.21, 0.20) + 0.05) * men;
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Height field around the visitor: wave equation with reflecting pool walls. r: height, g: velocity, ba: slope.
const SIM_N = 320, SIM_DX = 0.05, SIM_DROPS = 12, SIM_DT = 1 / 60, SIM_C = 0.85;
const SIM_FRAG = /* glsl */`
uniform sampler2D uPrev; uniform vec2 uOrg, uShift; uniform vec4 uDrop[${SIM_DROPS}]; uniform int uDrops;
${MAP_GLSL}
float poolEdge(vec2 p){ return poolMap(p).x; }
vec4 at(ivec2 q){ return texelFetch(uPrev, clamp(q, ivec2(0), ivec2(${SIM_N - 1})), 0); }
void main(){
  ivec2 i = ivec2(gl_FragCoord.xy), k = i + ivec2(uShift);
  vec2 p = uOrg + gl_FragCoord.xy * ${f(SIM_DX)}; const float d = ${f(SIM_DX)};
  float edge = poolEdge(p);
  if (edge > 0.0 || any(lessThan(k, ivec2(0))) || any(greaterThanEqual(k, ivec2(${SIM_N})))){ gl_FragColor = vec4(0.0); return; }
  vec4 c = at(k); float e = at(k + ivec2(1, 0)).x, w = at(k - ivec2(1, 0)).x, n = at(k + ivec2(0, 1)).x, s = at(k - ivec2(0, 1)).x;
  if (edge > -1.5 * d){                                   // a wall throws the wave back
    if (poolEdge(p + vec2(d, 0)) > 0.0) e = c.x; if (poolEdge(p - vec2(d, 0)) > 0.0) w = c.x;
    if (poolEdge(p + vec2(0, d)) > 0.0) n = c.x; if (poolEdge(p - vec2(0, d)) > 0.0) s = c.x;
  }
  float v = c.y + ${f(SIM_C * SIM_C / (SIM_DX * SIM_DX) * SIM_DT)} * (e + w + n + s - 4.0 * c.x);
  for (int j = 0; j < ${SIM_DROPS}; j++){ if (j >= uDrops) break; vec2 q = (p - uDrop[j].xy) / uDrop[j].z; float r = dot(q, q); if (r < 9.0) v += uDrop[j].w * (1.0 - r) * exp(-r); }
  v *= 0.988; float h = (c.x + v * ${f(SIM_DT)}) * 0.999;
  vec2 b = min(gl_FragCoord.xy, vec2(${SIM_N}.0) - gl_FragCoord.xy); h *= smoothstep(0.0, 14.0, min(b.x, b.y) + 5.0);   // absorb at the window border
  gl_FragColor = vec4(h, v, (e - w) / (2.0 * d), (n - s) / (2.0 * d));
}`;

export class Water {
  // tex: pictures of earlier versions; nothing of it is needed any more. opts.choppy: overall wave slope. opts.root: the finished world
  // (group from buildWorld); its lamp globes glitter on the water. Without it the lamps of the layout are used.
  constructor(lighting, layout, tex, reflection, opts = {}) {
    this.lighting = lighting; this.layout = layout; this.reflection = reflection; this.waves = reflection.waves; this.pools = outlines(layout);
    this.opts = { choppy: 1, interior: 'full', ...opts };
    this.sim = { a: simTarget(), b: simTarget(), org: new THREE.Vector2(NaN, NaN), next: new THREE.Vector2(), acc: 0, drops: [] };
    cutLamps(this.opts.root); const lamps = this.opts.lamps || lampList(layout, this.opts.root); this.grid = new LampGrid(layout, [...lamps, ...(this.opts.lenses || lensList(this.opts.root))]);
    for (const [k, P] of Object.entries(this.pools)) this.pools[k] = { ...P, lamps: fixtures(P, MEDIA[k].lights, k === 'swim') };
    const u = this.uniforms = {
      ...lighting.uniforms, ...reflection.uniforms, ...POOL_UNIFORMS,
      uTime: { value: 0 }, uFocal: { value: 600 },
      uBake: { value: bakePoolLight(layout, this.pools, lamps) }, uTable: { value: this.grid.texture },
      uSim: { value: this.sim.a.texture }, uSimWin: { value: new THREE.Vector4(0, 0, 1 / (SIM_N * SIM_DX), 0) },
      uDay: { value: new THREE.Vector3(1, 1, 1) }, uSkyIn: { value: new THREE.Vector3() }, uPoolOn: { value: new THREE.Vector3(1, 1, 1) },
      uMover: { value: Array.from({ length: MOVERS }, () => new THREE.Vector4()) }, uMoverTo: { value: Array.from({ length: MOVERS }, () => new THREE.Vector4()) }, uMovers: { value: 0 },
      uFanSeen: { value: 0.55 }, ...STEAM_SEEN,      // the falling water uses them, too
    };
    this.simMat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, vertexShader: FULL_VERT, fragmentShader: SIM_FRAG,
      uniforms: { ...POOL_UNIFORMS, uPrev: { value: null }, uOrg: { value: new THREE.Vector2() }, uShift: { value: new THREE.Vector2() }, uDrops: { value: 0 }, uDrop: { value: Array.from({ length: SIM_DROPS }, () => new THREE.Vector4()) } } });
    this.simScene = fullScreen(this.simMat); this.simCam = new THREE.Camera();
    // The map of the pools is normally drawn when the page starts (main.js); a plan without outlines gets it from here.
    let mapped = false, first = true;
    reflection.prePasses.unshift(r => { if (first) { first = false; r.domElement.addEventListener?.('webglcontextrestored', () => { mapped = false; }); }
      if (!mapped && (!POOL_UNIFORMS.uPoolMap.value || !layout.pools.swim.pts)) drawPoolMap(r, { ...layout, pools: this.pools }); mapped = true; });
    reflection.prePasses.push(r => this.simulate(r));

    this.object = new THREE.Group(); this.object.name = 'water';
    this.materials = [];
    const lens = (r, s, cam) => { const t = r.getRenderTarget(); u.uFocal.value = 0.5 * (t ? t.height : r.domElement.height) * cam.projectionMatrix.elements[5]; };
    for (const [name, P] of Object.entries(this.pools)) {
      const M = MEDIA[name], S = M.lights, swim = name === 'swim', V3 = a => ({ value: new THREE.Vector3(...a) }), n = P.step_n || 0;
      const mat = new THREE.ShaderMaterial({ name: 'water_' + name, vertexShader: WATER_VERT, fragmentShader: ROPE_GLSL + WATER_FRAG(layout),
        defines: { [swim ? 'POOL_RECT' : 'POOL_HALF']: 1, REFLECTION_TAPS: 5, SHADOW_BLUR: swim ? '1.4' : '2.6', ...(name === 'leisure' && layout.whirl ? { POOL_WHIRL: 1 } : {}) },
        uniforms: { ...u, uDepth: { value: P.depth }, uAbsorb: V3(M.absorb), uHaze: { value: M.haze }, uMilk: V3(M.milk), uSky: V3(M.sky), uDayIn: V3(M.day || [1, 1, 1]), uFineSlope: { value: M.fine * this.opts.choppy }, uMist: { value: M.mist || 0 }, uGlare: { value: new THREE.Vector2(2.6, 15) }, uFlood: { value: M.flood }, uWash: { value: M.wash || 0 }, uCausAmp: { value: M.caustics },
          uSlope: { value: new THREE.Vector4(M.slope[0] * this.opts.choppy, M.slope[1] * this.opts.choppy, M.slope[2], M.slope[3]) }, uGlowCol: V3(S.color.map(c => c * S.power)),
          uStep: { value: new THREE.Vector4(n, P.step_w || 0.38, P.depth / (n + 1), P.depth) }, uRound: { value: new THREE.Vector4(P.cx || 0, P.cz || 0, P.r || 1, P.side || 1) },
          uFix: { value: Array.from({ length: FIX_N }, (_, i) => new THREE.Vector4(...(P.lamps[i] ? [P.lamps[i][0], P.lamps[i][1], P.lamps[i][4], 1] : [0, 999, 0, 0]))) }, uFixN: { value: P.lamps.length } } });
      const mesh = new THREE.Mesh(poolGeometry(P), mat); mesh.onBeforeRender = lens;
      mesh.renderOrder = 5;                              // after everything opaque (before the sky): people and rims hide a good part of the water
      mesh.position.y = layout.water_y; mesh.name = 'water_' + name; mesh.layers.set(0); mesh.castShadow = false; mesh.updateMatrix(); mesh.matrixAutoUpdate = false;
      mat.userData.pool = P; this.object.add(mesh); this.materials.push(mat);
    }
    this.object.add(floatingLeaves(lighting, this.pools, u.uTime));
    this.fans = fans(layout); this.reach = fanReach(layout);
    this.setQuality({ interior: this.opts.interior });
  }

  // reflectionScale: mirror image size relative to the picture. interior 'simple': floor of the swim pool only, no walls or fixtures.
  // fine: shorter waves and a denser net of light (default: when the mirror image is large). taps: lookups per reflection.
  setQuality({ reflectionScale, interior, taps = reflectionScale && (reflectionScale > 0.45 ? 7 : 5), fine = reflectionScale && reflectionScale > 0.45 } = {}) {
    if (fine !== undefined) { this.waves.setQuality(!!fine); this.reflection.setDetail(!!fine); }
    if (reflectionScale) { this.reflection.scale = reflectionScale; if (this.reflection.full) this.reflection.setSize(...this.reflection.full); }
    for (const m of this.materials) {
      const had = JSON.stringify(m.defines);
      if (interior) { if (interior === 'full') m.defines.INTERIOR_FULL = 1; else delete m.defines.INTERIOR_FULL; }
      if (taps) m.defines.REFLECTION_TAPS = taps;
      if (fine !== undefined) { if (fine) m.defines.FINE = 1; else delete m.defines.FINE; }
      if (JSON.stringify(m.defines) !== had) m.needsUpdate = true;
    }
  }

  // A push on the surface at (x, z); strength 1 = a hand's splash, 0.2 = a drop. Rings spread from it.
  addRipple(x, z, strength = 1, radius = 0.09 + 0.07 * Math.min(Math.abs(strength), 2)) { if (this.sim.drops.length < 96) this.sim.drops.push([x, z, radius, 0.32 * strength]); }

  // Call it every picture before anything is drawn. camera: the simulated patch of water follows it. steam: Fog.texture as it was left by the
  // picture before (null while there is none); it shows in the mirror image. steamFar: Fog.auxTexture, for the falling water (fountains.js, steamAt).
  update({ time, dt = 1 / 60, camera, steam = null, steamFar = null }) {
    const u = this.uniforms; u.uTime.value = time % 1000; this.waves.time = time;
    this.sim.acc = Math.min(this.sim.acc + dt, 3 * SIM_DT);
    if (!camera) return;
    u.uSteam.value = steam; if (steamFar) u.uSteamFar.value = steamFar; u.uSteamOn.value = steam && this.seen ? (steamFar ? 2 : 1) : 0; u.uSteamMat.value.copy(this.seen || camera.projectionMatrix); (this.seen ||= new THREE.Matrix4()).multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const e = camera.matrixWorld.elements, half = SIM_N * SIM_DX / 2; camera.getWorldDirection(_dir); _eye.set(e[12], e[13], e[14]);
    this.sim.next.set(_eye.x + _dir.x * half * 0.6 - half, _eye.z + _dir.z * half * 0.6 - half).divideScalar(SIM_DX).round();
    this.grid.update(_eye, dt);
  }

  // f(x, z): how far the lamp at this place is on, null: all of them. Their glitter follows.
  setLamps(f) { this.grid.setLamps(f); }

  // Bathers whose submerged part shows through the water: [[x, z, unused, unused, heading in radians], ...].
  setBodies(list) {
    const D = this.grid.data, P = Object.values(this.pools); D.fill(0, 0, BODY_X * BODY_Z * 4); list = list.filter(b => P.some(p => insideOf(p.pts, b[0], b[1])));       // people on the deck do not count
    for (let k = 0; k < BODY_Z; k++) for (let i = 0; i < BODY_X; i++) {
      const x = BAKE.x0 + (i + 0.5) / 2, z = BAKE.z0 + (k + 0.5) / 2; let best = 1.9 * 1.9;
      for (const b of list) { const d = (b[0] - x) ** 2 + (b[1] - z) ** 2; if (d < best) { best = d; D.set([b[0], b[1], b[4] ?? 0, 1], (k * BODY_X + i) * 4); } }
    }
    this.grid.changed();
  }

  // Guests who move, every picture: at most 4 of { x, z, r, n, limbs, speed, yaw, kick }. x, z: middle, r: radius that holds everything; limbs: n <= 12 capsules of eight numbers
  // (one end, radius, other end, kind: 0 skin, 1 dark cloth, 2 white cloth) in metres; yaw: they move towards (sin yaw, cos yaw) with speed metres per second; kick 0..1: foam at the feet.
  setMovers(list) {
    const u = this.uniforms, n = Math.min(list.length, MOVERS); u.uMovers.value = n;
    for (let i = 0; i < n; i++) { const m = list[i], k = Math.min(m.n, LIMBS); u.uMover.value[i].set(m.x, m.z, m.r, k); u.uMoverTo.value[i].set(Math.sin(m.yaw), Math.cos(m.yaw), m.speed || 0, m.kick || 0); this.grid.limbs(i, m.limbs, k); }
  }

  // Runs by itself before each reflection pass; call it directly only when no reflection is rendered.
  simulate(renderer) {
    const s = this.sim, m = this.simMat.uniforms; let steps = Math.floor(s.acc / SIM_DT + 1e-3);
    if (steps <= 0) return;
    s.acc = Math.max(0, s.acc - steps * SIM_DT);
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear; renderer.autoClear = false;
    const size = SIM_N * SIM_DX, R = Math.random;
    while (steps-- > 0) {
      if (Number.isNaN(s.org.x)) s.org.copy(s.next);
      m.uShift.value.subVectors(s.next, s.org); s.org.copy(s.next);
      m.uOrg.value.copy(s.org).multiplyScalar(SIM_DX);
      const ox = m.uOrg.value.x, oz = m.uOrg.value.y, near = (x, z) => x > ox - 1 && z > oz - 1 && x < ox + size + 1 && z < oz + size + 1;
      for (const a of this.fans) if (near(a.x + a.side * 4, a.z)) for (let i = 0; i < 4; i++) {        // falling water drums on the surface
        const an = (R() * 1.8 - 0.9) * FAN.half, [r0, r1] = this.reach, r = r0 + (r1 - r0) * R(); s.drops.unshift([a.x + a.side * Math.cos(an) * r, a.z + Math.sin(an) * r, 0.07 + R() * 0.07, 0.22 * (0.4 + R())]); }
      for (const P of [this.pools.thermal, this.pools.leisure]) {                          // bubbles rising in the warm pools
        const x = ox + R() * size, z = oz + R() * size; if (insideOf(P.pts, x, z)) s.drops.push([x, z, 0.12 + R() * 0.14, 0.05 + R() * 0.09]); }
      const w = this.layout.whirl; if (w && near(w.cx, w.cz)) for (let i = 0; i < 2; i++) { const an = R() * 6.283, r = 1.3 + R() * 0.9; s.drops.unshift([w.cx + Math.cos(an) * r, w.cz + Math.sin(an) * r, 0.10 + R() * 0.10, 0.16 * (0.4 + R())]); }
      let n = 0; while (n < SIM_DROPS && s.drops.length) { const d = s.drops.shift(); if (near(d[0], d[1])) m.uDrop.value[n++].fromArray(d); }
      m.uDrops.value = n; m.uPrev.value = s.a.texture;
      renderer.setRenderTarget(s.b); renderer.render(this.simScene, this.simCam);
      [s.a, s.b] = [s.b, s.a];
    }
    renderer.setRenderTarget(rt0); renderer.autoClear = auto;
    this.uniforms.uSim.value = s.a.texture; this.uniforms.uSimWin.value.set(s.org.x * SIM_DX, s.org.y * SIM_DX, 1 / size, 1);
  }
  dispose() { this.object.children.forEach(o => { o.geometry.dispose(); o.material.dispose(); }); this.sim.a.dispose(); this.sim.b.dispose(); this.simMat.dispose(); for (const k of ['uBake', 'uTable']) this.uniforms[k].value.dispose(); }
}
const _dir = new THREE.Vector3(), _eye = new THREE.Vector3();
const simTarget = () => new THREE.WebGLRenderTarget(SIM_N, SIM_N, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });

// Flat pool surface, 3 cm larger than the pool so that no gap opens under the coping.
function poolGeometry(P) {
  const m = 0.03, q = P.pts.filter((a, i) => { const b = P.pts[(i + 1) % P.pts.length]; return Math.hypot(a[0] - b[0], a[1] - b[1]) > 1e-3; }), n = q.length, pt = [];
  const area = q.reduce((s, a, i) => s + a[0] * q[(i + 1) % n][1] - q[(i + 1) % n][0] * a[1], 0), o = area > 0 ? 1 : -1;
  for (let i = 0; i < n; i++) {
    const a = q[(i + n - 1) % n], b = q[i], c = q[(i + 1) % n], e = (p, r) => { const x = r[0] - p[0], z = r[1] - p[1], l = Math.hypot(x, z); return [z / l * o, -x / l * o]; }, u = e(a, b), v = e(b, c), k = m / Math.max(0.35, 1 + u[0] * v[0] + u[1] * v[1]);
    pt.push(new THREE.Vector2(b[0] + (u[0] + v[0]) * k, -(b[1] + (u[1] + v[1]) * k)));
  }
  const g = new THREE.ShapeGeometry(new THREE.Shape(pt)); g.rotateX(-Math.PI / 2); return g;
}

// Leaves of the plane trees that have blown into the pools: flat, soaked and dark, drifting very slowly.
function floatingLeaves(lighting, pools, time) {
  let q = 20251222; const R = () => (q = (q * 16807) % 2147483647) / 2147483647, M = new THREE.Matrix4(), T = new THREE.Vector3(), Q = new THREE.Quaternion(), S = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), pos = [0, 0, 0], ix = [];
  const rim = [[90, 1], [62, 0.42], [40, 0.86], [12, 0.40], [-15, 0.62], [-50, 0.28], [-90, 0.16], [-130, 0.28], [-165, 0.60], [-192, 0.40], [-220, 0.84], [-242, 0.42]];      // five pointed lobes
  rim.forEach(([a, r], i) => { const w = a * Math.PI / 180; pos.push(Math.cos(w) * r, 0.05 * r * r * (1 + 0.9 * Math.sin(i * 2.3)), -Math.sin(w) * r); ix.push(0, 1 + i, 1 + (i + 1) % rim.length); });
  const n = pos.length / 3; pos.push(-0.02, 0, 0, 0.02, 0, 0, 0.10, 0.015, 1.15); ix.push(n, n + 2, n + 1);                         // stalk
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(ix); g.computeVertexNormals();
  const mat = patchMaterial(new THREE.MeshStandardMaterial({ roughness: 0.38, side: THREE.DoubleSide }), lighting, { key: 'floatingLeaf', uniforms: { uTime: time }, vertexPars: 'uniform float uTime;\n',
    vertexMain: `{ float ph = instanceMatrix[3].x * 3.7 + instanceMatrix[3].z * 1.9, a = uTime * 0.05 + ph; vBathPos += vec3(0.20 * sin(a) + 0.07 * sin(a * 2.7), 0.002 * sin(uTime * 1.9 + ph), 0.20 * cos(a * 0.83));
      gl_Position = projectionMatrix * viewMatrix * vec4(vBathPos, 1.0); }` });
  const list = []; for (const [name, count] of [['swim', 26], ['leisure', 9], ['thermal', 6]]) { const P = pools[name].pts, x = P.map(p => p[0]), z = P.map(p => p[1]), x0 = Math.min(...x), z0 = Math.min(...z), w = Math.max(...x) - x0, d = Math.max(...z) - z0;
    for (let i = 0, t = 0; i < count && t < 4000; t++) { const X = x0 + R() * w, Z = z0 + R() * d, free = r => [[r, 0], [-r, 0], [0, r], [0, -r]].every(o => insideOf(P, X + o[0], Z + o[1])); if (!free(0.35) || (i % 2 && free(1.6)) || ROPE_Z.some(k => name === 'swim' && Math.abs(Z - k) < 0.4)) continue; list.push([X, Z]); i++; } }       // half of them near the walls
  const stand = VIEWS.filter(v => v.water).map(v => v.pos), keep = list.filter(([X, Z]) => stand.every(p => (X - p[0]) ** 2 + (Z - p[2]) ** 2 > 16));      // none right before the eyes of someone who stands in the water: from there a leaf is a black blot
  const o = new THREE.InstancedMesh(g, mat, keep.length), c = new THREE.Color(), tone = [[0.115, 0.066, 0.026], [0.075, 0.044, 0.022], [0.165, 0.105, 0.032], [0.045, 0.029, 0.018]];
  keep.forEach(([X, Z], i) => { const s = 0.045 + 0.035 * R(); o.setMatrixAt(i, M.compose(T.set(X, LAYOUT.water_y + 0.004, Z), Q.setFromAxisAngle(up, R() * 6.283), S.set(s, s, s))); o.setColorAt(i, c.setRGB(...tone[i % 4])); });
  o.name = 'floatingLeaves'; o.frustumCulled = false; o.renderOrder = 4; return o;
}

// ================================================================== wet ground

// Hooks for patchMaterial(). opts:
//   reflection  PlanarReflection (required)
//   mask        'b' = wetness from the blue channel of the roughness map (default), or a number 0..1
//   amount      overall wetness (default 1); a live value: result.uniforms.uWet.value.x
//   splash      extra wetness along the pool edges (default 1)
//   flow        a thin film of water runs over the surface (the overflow gutter; default: for masks of 0.75 and more)
// Metres to the nearest pool, good to about 20 cm: a formula, because ground materials have no texture unit left for the map of the pools.
const NEAR_POOL = L => { const s = L.pools.swim, t = L.pools.thermal, b = s.box, w = t.pts ? 29.6 : t.cx; return /* glsl */`
float poolEdge(vec2 p){
  vec2 a = abs(p); ${b ? `vec2 q = vec2(a.x - 24.9, abs(p.y - 0.1) - 9.1)` : `vec2 q = a - vec2(${f(s.x1)}, ${f(s.z1)})`}; float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
  vec2 h = a - vec2(${f(t.cx)}, 0.0); float r = h.x > 0.0 ? length(h) - ${f(t.r)} : max(a.y - ${f(t.r)}, ${f(w)} - a.x);
  ${L.platform ? `r = max(r, ${f(L.platform.r)} - length(a - vec2(${f(L.platform.cx)}, 0.0)));` : ''}
  return min(d, r);
}`; };
export function wetGround({ reflection, layout = LAYOUT, mask = 'b', amount = 1, splash = 1, flow = mask >= 0.75 } = {}) {
  return {
    uniforms: { ...reflection.uniforms, uWet: { value: new THREE.Vector4(amount, splash, 0, 0) } },
    extraPars: REFLECTION_GLSL + NOISE_GLSL + NEAR_POOL(layout) + 'uniform vec4 uWet;\nuniform highp sampler2DArray uWaves;\nuniform float uWaveTime;\nfloat bathFilm = 0.0, bathDamp = 0.0;\n',
    afterNormal: /* glsl */`
    {
      ${mask === 'b' ? `#ifdef USE_ROUGHNESSMAP
        float wm = texelRoughness.b;
      #else
        float wm = 0.55 * wNoise(vBathPos.xz * 0.8) + 0.45 * wNoise(vBathPos.xz * 3.7);
      #endif` : `float wm = ${f(mask)};`}
      float nz = 0.6 * wNoise(vBathPos.xz * 0.45 + 5.0) + 0.4 * wNoise(vBathPos.xz * 1.9), pe = poolEdge(vBathPos.xz);
      float sp = (1.0 - smoothstep(0.1, 3.4, pe + 1.8 * nz)) * uWet.y;     // bathers drip along the rims
      float w = clamp(wm * (0.70 + 0.5 * nz) + 0.40 * sp + 0.75 * (1.0 - smoothstep(0.10, 0.75, pe + 0.35 * nz)) * uWet.y, 0.0, 1.0) * uWet.x;   // and waves wash over the edge
      float up = smoothstep(0.55, 0.9, vBathN.y);
      bathDamp = smoothstep(0.12, 0.70, w);
      bathFilm = smoothstep(0.50, 0.86, w) * up;
      // water fills the pores: darker, more saturated stone
      vec3 dk = diffuseColor.rgb; float lu = dot(dk, vec3(0.3, 0.6, 0.1));
      diffuseColor.rgb = mix(dk, max(mix(vec3(lu), dk, 1.25), 0.0) * 0.50, bathDamp);
      roughnessFactor = mix(mix(roughnessFactor, max(roughnessFactor * 0.45, 0.16), bathDamp), 0.07, bathFilm);
      normal = normalize(mix(normal, nonPerturbedNormal, max(bathFilm * 0.95, bathDamp * 0.45)));
      ${flow ? `// the film in the gutter slides along with small ripples
      vec2 fs = texture(uWaves, vec3(vBathPos.xz * 0.55 + vec2(0.011, 0.017) * uWaveTime, 0.0)).xy * 0.050 + texture(uWaves, vec3(vBathPos.zx * 0.83 - vec2(0.021, 0.008) * uWaveTime, 0.0)).yx * 0.035;
      normal = normalize(mix(normal, normalize((viewMatrix * vec4(-fs.x, 1.0, -fs.y, 0.0)).xyz), up)); bathFilm = max(bathFilm, up); roughnessFactor = mix(roughnessFactor, 0.10, up);` : ''}
    }`,
    afterLights: /* glsl */`
#ifndef BATH_RT                                  // mirror rays do this better
    if (vBathN.y > 0.5 && roughnessFactor < 0.8){
      vec3 wn = inverseTransformDirection(normal, viewMatrix), wv = normalize(cameraPosition - vBathPos);
      float cv = clamp(dot(wn, wv), 0.0, 1.0), rf = roughnessFactor;
      float fr = 0.02 + (max(0.98 - 0.75 * rf, 0.02) - 0.02) * pow(1.0 - cv, 5.0);
      float k = fr * mix(0.35 + 0.6 * bathDamp, 1.0, bathFilm);
      outgoingLight = outgoingLight * (1.0 - k * bathFilm) + sampleReflection(vBathPos, wn, rf) * k;
    }
#endif`,
  };
}

// ================================================================== lane ropes

// Four ropes along the swim pool: twisted plastic floats, 1.2 m white, 1.2 m green, 1.2 m red, half in the water. The ridges are
// shaded into smooth tubes; only the pieces next to the visitor have real ridges.
// Places of the ropes: read from photographs of that evening (camera solved against the plan).
const ROPE_Z = [-3.40, 0.28, 3.96, 7.64], ROPE_X = 24.6, ROPE_BLOCK = 1.2, ROPE_R = 0.066, ROPE_PITCH = 0.08, ROPE_NEAR = 5;
// How far a rope strays sideways: the water shader draws its contact line with the same formula.
const ROPE_GLSL = `#define ROPE_Z0 ${f(ROPE_Z[0])}
#define ROPE_DZ ${f(ROPE_Z[1] - ROPE_Z[0])}
#define ROPE_END ${f(ROPE_X)}
float ropePin(float x){ float q = x / ${f(ROPE_X)}; q *= q * q; return 1.0 - q * q; }
#define ROPE_WANDER(x, z) (0.055 * sin((x) * 0.31 + uTime * 0.23 + (z) * 2.0) + 0.02 * sin((x) * 0.9 - uTime * 0.4)) * ropePin(x)\n`;
export class LaneRopes {
  constructor(lighting) {
    this.time = { value: 0 }; this.object = new THREE.Group(); this.object.name = 'laneRopes';
    const tube = (nl, nr, relief) => {
      const pos = [], nor = [], ix = [];
      for (let j = 0; j <= nl; j++) for (let i = 0; i <= nr; i++) {
        const a = i / nr * 2 * Math.PI, x = (j / nl - 0.5) * ROPE_BLOCK, r = ROPE_R * (relief ? 0.84 + 0.16 * Math.cos(x / ROPE_PITCH * 2 * Math.PI - a) : 0.90);
        pos.push(x, Math.cos(a) * r, Math.sin(a) * r); nor.push(0, Math.cos(a), Math.sin(a));
        if (j < nl && i < nr) { const k = j * (nr + 1) + i; ix.push(k, k + 1, k + nr + 1, k + 1, k + nr + 2, k + nr + 1); }
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setIndex(ix); return g;
    };
    const mat = patchMaterial(new THREE.MeshStandardMaterial({ roughness: 0.30 }), lighting, { key: 'laneRope', uniforms: { uTime: this.time },
      vertexPars: 'uniform float uTime;\n' + ROPE_GLSL,
      // riding on the ripples: the ropes wander a little sideways and bob
      vertexMain: `{ float q = vBathPos.x, s = instanceMatrix[3].z; vBathPos.z += ROPE_WANDER(q, s);
        vBathPos.y += (0.010 * sin(q * 1.9 + uTime * 1.7 + s * 3.0) + 0.006 * sin(q * 4.7 - uTime * 2.6 + s)) * ropePin(q);
        gl_Position = projectionMatrix * viewMatrix * vec4(vBathPos, 1.0); }`,
      // slanting ridges: tilt the normal over them, darken the wet gaps; where they are smaller than a pixel only their mean remains
      afterNormal: `{ float a = atan(vBathN.z, vBathN.y), ph = vBathPos.x * ${f(2 * Math.PI / ROPE_PITCH)} - a, fine = 1.0 - smoothstep(1.3, 3.0, fwidth(vBathPos.x) * ${f(2 * Math.PI / ROPE_PITCH)});
        diffuseColor.rgb *= mix(0.74, 0.40 + 0.62 * smoothstep(-0.75, 0.35, cos(ph)), fine);
        normal = normalize(normal + (viewMatrix * vec4(1.0, 0.0, 0.0, 0.0)).xyz * (0.75 * sin(ph) * fine)); roughnessFactor = mix(0.5, roughnessFactor, fine);
        // A tube as thin as a pixel shows all its sides in one sample: the highlight of a lamp would jump on and off with the part of a pixel by which each picture is shifted.
        // So the gloss is widened by the spread of the normals inside the pixel (Kaplanyan 2016), and a tube thinner than that is lit as its visible half is on average.
        vec3 nx = dFdx(vBathN), ny = dFdy(vBathN); float spread = 0.5 * (dot(nx, nx) + dot(ny, ny)), thin = smoothstep(0.35, 1.4, sqrt(spread));
        roughnessFactor = pow(min(pow(roughnessFactor, 4.0) + min(spread, 0.30), 1.0), 0.25);
        normal = normalize(mix(normal, normalize(normalize(vViewPosition) + (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz), 0.85 * thin)); }` });
    const n = Math.round(2 * ROPE_X / ROPE_BLOCK), col = [0xf1eee4, 0x0f6b43, 0xc21a26].map(c => new THREE.Color(c));
    this.blocks = ROPE_Z.flatMap((z, r) => Array.from({ length: n }, (_, i) => ({ x: -ROPE_X + (i + 0.5) * ROPE_BLOCK, z, c: col[(i + r) % 3] })));
    this.far = new THREE.InstancedMesh(tube(2, 7, false), mat, this.blocks.length); this.near = new THREE.InstancedMesh(tube(75, 9, true), mat, 32);
    for (const m of [this.far, this.near]) { m.setColorAt(0, col[0]); m.frustumCulled = false; m.layers.set(0); this.object.add(m); }
    this.eye = new THREE.Vector3(NaN, 0, 0);
    this.far.onBeforeRender = (r, s, cam) => this.sort(cam);
    this.place(new THREE.Vector3(0, 0, 100));
  }
  sort(cam) { const e = cam.matrixWorld.elements; _eye.set(e[12], 0, e[14]); if (!(this.eye.distanceToSquared(_eye) < 0.16)) this.next = _eye.clone(); }
  place(eye) {
    this.eye.copy(eye); let a = 0, b = 0; const M = new THREE.Matrix4();
    for (const k of this.blocks) {
      const near = Math.hypot(k.x - eye.x, k.z - eye.z) < ROPE_NEAR && b < 32, m = near ? this.near : this.far, i = near ? b++ : a++;
      m.setMatrixAt(i, M.makeTranslation(k.x, LAYOUT.water_y + 0.006, k.z)); m.setColorAt(i, k.c);
    }
    this.far.count = a; this.near.count = b; this.near.visible = b > 0;
    for (const m of [this.far, this.near]) { m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; }
  }
  update(time) { this.time.value = time % 1000; if (this.next) { this.place(this.next); this.next = null; } }
}
