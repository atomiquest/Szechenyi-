// Water of the three outdoor pools, wet paving, and the falling water of the fountains.
//
//   PlanarReflection  mirrored view of the courtyard in the water plane, shared by water and wet ground
//   Water             pool surfaces: ripples, Fresnel mix of the mirror image and a raytraced pool interior
//   wetGround()       hooks for patchMaterial() that put the same mirror image into damp and puddled paving
//   Fountains         spray fans of the two end statues and the three cascades of the Venus parapet
//   LaneRopes         red, white and green floats of the swim pool
//
// All output is linear HDR. Units: metres, seconds.
import * as THREE from 'three';
import LAYOUT from './layout.js';
import { LIGHT_GLSL, SPOT_N, patchMaterial } from './lighting.js';

const G = 9.81;
const f = x => { const s = String(+(+x).toFixed(5)); return /[.e]/.test(s) ? s : s + '.0'; };   // number -> GLSL float

// ================================================================== planar reflection

export class PlanarReflection {
  // size: first target size in pixels (number = width at 16:9, or [w, h]); afterwards use setSize().
  // scale: target size relative to the drawing buffer given to setSize(). overscan: margin for distorted lookups.
  constructor({ size = 960, scale = 0.5, y = LAYOUT.water_y, overscan = 1.12, samples = 0, clipBias = 0.004 } = {}) {
    const [w, h] = Array.isArray(size) ? size : [size, Math.round(size * 9 / 16)];
    this.scale = scale; this.y = y; this.overscan = overscan; this.clipBias = clipBias;
    this.enabled = true;
    this.every = 1; this.valid = false; this._tick = 0;   // every: draw the mirror image every n-th frame. Set valid = false after a cut to another place.
    this.prePasses = [];                       // callbacks(renderer) that run before the mirror image (ripple simulation)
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
    };
    this.matrix = this.uniforms.uReflMat;
  }
  get texture() { return this.rt.texture; }

  // w, h: drawing buffer size of the main view
  setSize(w, h) {
    this.full = [w, h];
    const a = Math.max(64, Math.round(w * this.scale)), b = Math.max(64, Math.round(h * this.scale));
    if (a !== this.rt.width || b !== this.rt.height) { this.rt.setSize(a, b); this.valid = false; }
  }

  // Call once per frame before the main pass. hideList: objects to leave out (always include water.object).
  // needed: false when neither water nor paving is in view.
  render(renderer, scene, camera, hideList = [], needed = true) {
    for (const p of this.prePasses) p(renderer);
    const u = this.uniforms;
    if (!this.enabled) { u.uReflInfo.value.w = 0; u.uReflTex.value = this.black; this.valid = false; return; }
    if (!needed || (this.valid && ++this._tick % this.every)) return;   // the old image keeps its own matrix, so lookups still land in the right place
    this.valid = true;
    camera.updateMatrixWorld();
    const v = this.camera, y0 = this.y;

    // Mirrored camera. The x axis is negated so that the basis stays right-handed and culling still works.
    const e = camera.matrixWorld.elements, m = v.matrix.elements;
    for (const c of [0, 4, 8]) { const s = c === 0 ? -1 : 1; m[c] = s * e[c]; m[c + 1] = -s * e[c + 1]; m[c + 2] = s * e[c + 2]; m[c + 3] = 0; }
    m[12] = e[12]; m[13] = 2 * y0 - e[13]; m[14] = e[14]; m[15] = 1;
    v.updateMatrixWorld(true);
    v.near = camera.near; v.far = camera.far; v.layers.mask = camera.layers.mask;

    const P = v.projectionMatrix.copy(camera.projectionMatrix), p = P.elements;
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

    const shown = hideList.map(o => o.visible); hideList.forEach(o => { o.visible = false; });
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear;
    renderer.autoClear = true; renderer.setRenderTarget(this.rt); renderer.render(scene, v);
    renderer.setRenderTarget(rt0); renderer.autoClear = auto;
    hideList.forEach((o, i) => { o.visible = shown[i]; });
    u.uReflTex.value = this.rt.texture; u.uReflInfo.value.w = 1;
  }
  dispose() { this.rt.dispose(); this.black.dispose(); }
}
const _plane = new THREE.Plane(), _v4 = new THREE.Vector4(), _q4 = new THREE.Vector4();

// Lookup in the mirror image. A reflected ray P + R*dist is projected with the mirror camera: exact for a
// calm surface at any distance, right for ripples when dist is about the distance of the reflected object.
// A rough surface is integrated with a few taps along the plane of incidence, which draws lamps out into the
// long vertical streaks known from wet ground and night water; the mip level covers the sideways blur.
export const REFLECTION_GLSL = /* glsl */`
#ifndef BATH_REFLECTION
#define BATH_REFLECTION
#ifndef REFLECTION_TAPS
#define REFLECTION_TAPS 6
#endif
uniform sampler2D uReflTex;
uniform mat4 uReflMat;
uniform vec4 uReflInfo;
vec3 reflTap(vec3 q, float lod){
  vec4 c = uReflMat * vec4(q, 1.0);
  vec2 uv = c.xy / max(c.w, 1e-3), o = abs(uv - 0.5) * 2.0;
  lod += clamp((max(o.x, o.y) - 0.97) * 30.0, 0.0, 5.0);            // soft fallback beyond the edge of the image
  return min(textureLod(uReflTex, clamp(uv, 0.003, 0.997), lod).rgb, vec3(24.0));
}
// sigma: rms slope of the unresolved waviness
vec3 sampleReflectionSlope(vec3 p, vec3 n, float sigma, float dist){
  if (uReflInfo.w < 0.5) return vec3(0.0);
  vec3 I = p - cameraPosition; float D = length(I); I /= D;
  vec3 h = vec3(I.x, 0.0, I.z); h /= max(length(h), 1e-3);
  float cosI = max(-dot(I, n), 0.06), k = uReflInfo.z * dist / (D + dist); // texels per radian of the reflected ray
  float side = 2.0 * sigma * cosI * k, st = 3.4 / float(REFLECTION_TAPS);
  float lod = log2(max(max(side, sigma * st * k), 1.0)) + 0.25;
  float j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
  vec3 sum = vec3(0.0); float w = 0.0;
  for (int i = 0; i < REFLECTION_TAPS; i++){
    float x = (float(i) + 0.5 + j * 0.8) * st - 1.7, g = exp(-0.5 * x * x);
    vec3 m = normalize(n + h * (x * sigma)), r = reflect(I, m);
    g *= max(-dot(I, m), 0.0) + 0.002;
    r.y = abs(r.y) + 0.002;
    sum += g * reflTap(p + r * dist, lod); w += g;
    if (sigma < 0.004) break;
  }
  return sum / max(w, 1e-4);
}
vec3 sampleReflection(vec3 worldPos, vec3 n, float roughness){
  return sampleReflectionSlope(worldPos, n, 0.7 * roughness * roughness, 11.0);
}
#endif
`;

// ================================================================== pool geometry shared by GLSL and JS

const POOL_GLSL = L => { const { swim: s, thermal: t, leisure: l } = L.pools; return /* glsl */`
#ifndef BATH_POOLS
#define BATH_POOLS
// Distance to the nearest pool edge in plan, negative inside the water.
float poolEdge(vec2 p){
  vec2 q = abs(p - vec2(${f((s.x0 + s.x1) / 2)}, ${f((s.z0 + s.z1) / 2)})) - vec2(${f((s.x1 - s.x0) / 2)}, ${f((s.z1 - s.z0) / 2)});
  float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
  vec2 a = p - vec2(${f(t.cx)}, ${f(t.cz)}), b = p - vec2(${f(l.cx)}, ${f(l.cz)});
  d = min(d, max(length(a) - ${f(t.r)}, -a.x * ${f(t.side)}));
  return min(d, max(length(b) - ${f(l.r)}, -b.x * ${f(l.side)}));
}
float wHash(vec2 p){ p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
float wNoise(vec2 p){ vec2 i = floor(p), q = fract(p); q = q * q * (3.0 - 2.0 * q);
  return mix(mix(wHash(i), wHash(i + vec2(1, 0)), q.x), mix(wHash(i + vec2(0, 1)), wHash(i + vec2(1, 1)), q.x), q.y); }
#endif
`; };

const FAN_RIM = 1.5, FAN_ELEV = 0.07;       // the water leaves the drum pedestal under its lip, 1.5 m from the axis
// Spray fans of the end statues (origin, direction, fan half angle, speed range) and the parapet cascades.
function fountainPlan(L) {
  const fans = L.statues.filter(s => /thermal|leisure/.test(s.node)).map(s => ({ x: s.x, y: 1.2, z: s.z, side: Math.sign(s.x), half: 1.05, v0: 5.0, v1: 9.0, elev: FAN_ELEV }));   // x, z: axis of the drum
  const falls = [].map(x => ({ x, y: 0.62, z: -9.5, w: x === 0 ? 1.15 : 0.8, v: 1.75 }));
  const land = (y, v, el) => { const vy = v * Math.sin(el), t = (vy + Math.sqrt(vy * vy + 2 * G * (y - L.water_y))) / G; return v * Math.cos(el) * t; };
  for (const a of fans) { a.r0 = FAN_RIM + land(a.y, a.v0, a.elev); a.r1 = FAN_RIM + land(a.y, a.v1, a.elev); }
  for (const a of falls) a.zl = a.z + land(a.y, a.v, 0);
  return { fans, falls };
}
// How churned the surface is at p: 1 where falling water lands, fading around it.
const FOAM_GLSL = L => { const { fans, falls } = fountainPlan(L); return /* glsl */`
float fountainZone(vec2 p){
  float z = 0.0;
  ${fans.map(a => `{ vec2 q = p - vec2(${f(a.x)}, ${f(a.z)}); q.x *= ${f(a.side)}; float r = length(q), an = abs(atan(q.y, q.x));
    float c = 0.5 * (${f(a.r0)} + ${f(a.r1)}), w = 0.5 * (${f(a.r1)} - ${f(a.r0)});
    z = max(z, exp(-pow(max(abs(r - c) - w * 0.7, 0.0) / 0.9, 2.0)) * (1.0 - smoothstep(${f(a.half * 0.75)}, ${f(a.half * 1.2)}, an))); }`).join('\n  ')}
  ${falls.map(a => `{ vec2 q = vec2(max(abs(p.x - ${f(a.x)}) - ${f(a.w * 0.8)}, 0.0), p.y - ${f(a.zl)}); q.y *= q.y > 0.0 ? 0.55 : 1.3; z = max(z, exp(-dot(q, q) * 7.0)); }`).join('\n  ')}
  return z;
}`; };

// Underwater lights: every 10 m along the walls, 0.7 m below the surface.
const FIX_STEP = 10, FIX_DEPTH = 0.7;
const BENCH = { w: 0.45, depth: 0.5 };      // seat along the curved walls; the fixtures sit in its riser
function fixtures(P) {
  const out = [];
  if (P.type === 'rect') {
    const n = Math.round((P.x1 - P.x0) / FIX_STEP), m = Math.floor((P.z1 - P.z0) / 2 / FIX_STEP);
    for (let i = 0; i < n; i++) for (const s of [-1, 1]) out.push([P.x0 + (i + 0.5) * FIX_STEP, s < 0 ? P.z0 : P.z1, 0, -s]);
    for (let k = -m; k <= m; k++) for (const s of [-1, 1]) out.push([s < 0 ? P.x0 : P.x1, k * FIX_STEP, -s, 0]);
  } else {
    const n = Math.round(Math.PI * P.r / FIX_STEP), m = Math.floor((P.r - 3) / FIX_STEP), r = P.r - BENCH.w;
    for (let i = 0; i < n; i++) { const a = -Math.PI / 2 + Math.PI * (i + 0.5) / n, c = Math.cos(a) * P.side, s = Math.sin(a); out.push([P.cx + c * r, P.cz + s * r, -c, -s]); }
    for (let k = -m; k <= m; k++) out.push([P.cx, P.cz + k * FIX_STEP, P.side, 0]);
  }
  return out;
}
const inside = (P, x, z) => P.type === 'rect' ? x > P.x0 && x < P.x1 && z > P.z0 && z < P.z1 : (x - P.cx) * P.side > 0 && Math.hypot(x - P.cx, z - P.cz) < P.r;

// Optical properties per metre. fill: daylight, floodlit walls and countless reflections add up to an even glow in the
// water at the blue hour; milk: colour of the haze; light: strength of the few small bluish underwater lights.
const MEDIA = {
  swim: { absorb: [0.30, 0.055, 0.012], scatter: 0.22, milk: [0.36, 0.64, 0.88], fill: [0.27, 0.49, 0.88], light: 0.95, caustics: 0.26, boil: 0 },
  thermal: { absorb: [0.16, 0.06, 0.09], scatter: 2.9, milk: [0.50, 0.63, 0.58], fill: [0.32, 0.42, 0.42], light: 0.18, caustics: 0.2, boil: 1 },
  leisure: { absorb: [0.20, 0.06, 0.06], scatter: 1.5, milk: [0.46, 0.63, 0.66], fill: [0.32, 0.45, 0.52], light: 0.25, caustics: 0.2, boil: 0.6 },
};
const BODY_N = 24;
const LAMP_POWER = 3.6, LAMP_WHITE = [0.10, 0.42, 1.0];

// Light of the underwater fixtures, baked once: lower half = irradiance on the floor (a: share that came by way of
// total reflection at the rippled surface, which carries the caustics), upper half = mean fluence in the water column.
const BAKE = { x0: -52, z0: -22, w: 104, d: 44, step: 0.25 };
function bakePoolLight(L) {
  const nx = BAKE.w / BAKE.step, nz = BAKE.d / BAKE.step, data = new Uint16Array(nx * nz * 2 * 4), H = THREE.DataUtils.toHalfFloat;
  const pools = Object.entries(L.pools).map(([k, P]) => ({ P, med: MEDIA[k], fix: fixtures(P) }));
  const acc = new Float32Array(3), dir = new Float32Array(3);
  const add = (out, F, x, y, z, yl, med, floor, gain) => {     // y, yl: heights below the surface, positive down; yl < 0 = mirrored lamp
    const dx = x - F[0], dz = z - F[1], dy = y - yl, d2 = dx * dx + dy * dy + dz * dz, d = Math.sqrt(d2) + 1e-3;
    const c = (dx * F[2] + dz * F[3]) / d; if (c <= 0) return;
    const e = gain * LAMP_POWER * med.light * Math.pow(c, 1.3) / (d2 + 0.12) * (floor ? Math.abs(dy) / d : 1), s = med.scatter * 0.45;
    for (let i = 0; i < 3; i++) out[i] += e * LAMP_WHITE[i] * Math.exp(-(med.absorb[i] + s) * d);
  };
  for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) {
    const x = BAKE.x0 + (i + 0.5) * BAKE.step, z = BAKE.z0 + (k + 0.5) * BAKE.step;
    const q = pools.find(p => inside(p.P, x, z) || inside(p.P, x + 0.5, z) || inside(p.P, x - 0.5, z) || inside(p.P, x, z + 0.5) || inside(p.P, x, z - 0.5));
    if (!q) continue;
    const D = q.P.depth;
    acc.fill(0); dir.fill(0);
    for (const F of q.fix) if ((F[0] - x) ** 2 + (F[1] - z) ** 2 < 500) { add(dir, F, x, D, z, FIX_DEPTH, q.med, true, 1); add(acc, F, x, D, z, -FIX_DEPTH, q.med, true, 0.9); }
    let o = (k * nx + i) * 4; const s0 = dir[1], s1 = acc[1];
    for (let j = 0; j < 3; j++) data[o + j] = H(dir[j] + acc[j]);
    data[o + 3] = H(s1 / (s0 + s1 + 1e-5));
    acc.fill(0);
    for (const F of q.fix) if ((F[0] - x) ** 2 + (F[1] - z) ** 2 < 500) for (const y of [0.3, 0.9]) { add(acc, F, x, y, z, FIX_DEPTH, q.med, false, 0.5); add(acc, F, x, y, z, -FIX_DEPTH, q.med, false, 0.4); }
    o += nx * nz * 4; for (let j = 0; j < 3; j++) data[o + j] = H(acc[j]); data[o + 3] = H(1);
  }
  const t = new THREE.DataTexture(data, nx, nz * 2, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; return t;
}

// ------------------------------------------------------------------ texture statistics
// Ripple maps from any source are brought to a known slope, caustics to a known mean.
function pixels(tex, n = 128) {
  const im = tex.image;
  if (im.data && im.width) return { d: im.data, w: im.width, h: im.height, c: im.data.length / (im.width * im.height), s: im.data instanceof Uint8Array || im.data instanceof Uint8ClampedArray ? 255 : 1 };
  const cv = document.createElement('canvas'); cv.width = cv.height = n;
  const g = cv.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0, n, n);
  return { d: g.getImageData(0, 0, n, n).data, w: n, h: n, c: 4, s: 255 };
}
// rms slope, and the footprint (in tiles) at which averaging has removed half of the slope variance.
function rippleStats(tex) {
  const { d, w, h, c, s } = pixels(tex); let n = Math.min(w, h), a = new Float32Array(n * n * 2), half = 0.1, prev = 1, v0 = 0, mx = 0, my = 0;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = (y * w + x) * c, o = (y * n + x) * 2, z = Math.max(d[i + 2] / s * 2 - 1, 0.2); mx += a[o] = (d[i] / s * 2 - 1) / z; my += a[o + 1] = (d[i + 1] / s * 2 - 1) / z; }
  mx /= n * n; my /= n * n;
  for (let foot = 1 / n; n >= 4; foot *= 2) {
    let v = 0; for (let o = 0; o < a.length; o += 2) v += (a[o] - mx) ** 2 + (a[o + 1] - my) ** 2; v /= n * n;
    if (!v0) v0 = v; const q = v / v0;
    if (q < 0.5) { half = foot * Math.pow(2, -(0.5 - q) / (prev - q)); break; }
    prev = q; const m = n / 2, b = new Float32Array(m * m * 2);
    for (let y = 0; y < m; y++) for (let x = 0; x < m; x++) for (const k of [0, 1]) b[(y * m + x) * 2 + k] = (a[(2 * y * n + 2 * x) * 2 + k] + a[(2 * y * n + 2 * x + 1) * 2 + k] + a[((2 * y + 1) * n + 2 * x) * 2 + k] + a[((2 * y + 1) * n + 2 * x + 1) * 2 + k]) / 4;
    a = b; n = m;
  }
  return { rms: Math.sqrt(v0) + 1e-4, half, size: tex.image.width };
}
// Mean of min(a, b) for two independent samples of the caustic map.
function meanOfMin(tex) {
  const { d, w, h, c, s } = pixels(tex, 512), H = new Float64Array(256), N = w * h; let above = N, m = 0;
  for (let i = 0; i < N; i++) H[Math.min(255, Math.round(d[i * c] / s * 255))]++;
  for (let v = 0; v < 256; v++) { above -= H[v]; m += (above / N) ** 2 / 255; }
  return Math.max(m, 0.02);
}

// ================================================================== water

const WATER_VERT = /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;

const WATER_FRAG = L => /* glsl */`
varying vec3 vW;
uniform float uTime, uDepth, uScatter, uGlow, uCausMean, uFixStep, uFixN, uCausAmp, uBoil, uDay;
uniform vec3 uAbsorb, uMilk, uFill;
uniform vec4 uShape;                 // rect: x0,x1,z0,z1   half disc: cx,cz,r,side
uniform sampler2D uWaterN, uWaterN2, uCaustics, uTileA, uTileN, uTileBlue, uBake, uSim;
uniform vec4 uLayer[4];              // per ripple layer: cos, sin (both / tile size in m), scroll offset
uniform vec4 uLayerS[4];             // slope gain, footprint in m at which half the variance is lost, rms slope, size in m of the finest detail kept
uniform vec4 uSimWin;                // origin x,z, 1/size, on
uniform vec4 uCausS;                 // scroll of the two caustic layers
uniform vec4 uBody[${BODY_N}];         // bathers under water: x, z, radius, depth of the body
uniform int uBodyN;
uniform vec2 uTileScale;             // repeats per metre: pool tile, blue tile
${LIGHT_GLSL}
${REFLECTION_GLSL}
${POOL_GLSL(L)}
${FOAM_GLSL(L)}
const float PI = 3.14159265;
const float WY = ${f(L.water_y)};

float fresnel(float c){              // unpolarised, air to water (n = 1.33)
  float g = sqrt(0.7769 + c * c), a = (g - c) / (g + c), b = (c * (g + c) - 1.0) / (c * (g - c) + 1.0);
  return min(0.5 * a * a * (1.0 + b * b), 1.0);
}

// One ripple layer. Mipmaps average away what is smaller than the pixel; that part goes into the variance.
// Very close up the bias keeps the finest scratches out, so the surface stays glassy.
void ripple(sampler2D map, vec4 l, vec4 s, vec2 p, float foot, float amp, inout vec2 slope, inout float var){
  vec2 uv = vec2(l.x * p.x + l.y * p.y, -l.y * p.x + l.x * p.y) + l.zw;
  vec3 n = texture2D(map, uv, clamp(log2(s.w / foot), 0.0, 3.0)).xyz * 2.0 - 1.0;
  vec2 q = n.xy / max(n.z, 0.2) * s.x * amp;
  slope += vec2(l.x * q.x - l.y * q.y, l.y * q.x + l.x * q.y) / length(l.xy);
  float r = s.z * amp, k = foot / s.y; var += r * r * k * k / (1.0 + k * k);
}

// Slope of a layer averaged over 'width' metres: only the broad waves, for the look through the surface.
vec2 broadSlope(sampler2D map, vec4 l, vec4 s, vec2 p, float width, float amp){
  vec2 uv = vec2(l.x * p.x + l.y * p.y, -l.y * p.x + l.x * p.y) + l.zw;
  vec3 n = textureLod(map, uv, log2(max(width * 8.0 / s.w, 1.0))).xyz * 2.0 - 1.0; vec2 q = n.xy / max(n.z, 0.2) * s.x * amp;
  return vec2(l.x * q.x - l.y * q.y, l.y * q.x + l.x * q.y) / length(l.xy);
}

float caustic(vec2 p, vec2 gx, vec2 gy){
  float a = textureGrad(uCaustics, p * 0.196 + uCausS.xy, gx * 0.196, gy * 0.196).r;
  float b = textureGrad(uCaustics, vec2(0.78 * p.x + 0.62 * p.y, -0.62 * p.x + 0.78 * p.y) * 0.263 + uCausS.zw, gx * 0.263, gy * 0.263).r;
  return min(a, b) / uCausMean;
}

vec3 bake(vec2 p, float layer){      // 0 = floor irradiance, 1 = fluence in the water
  vec2 uv = (p - vec2(${f(BAKE.x0)}, ${f(BAKE.z0)})) / vec2(${f(BAKE.w)}, ${f(BAKE.d)});
  return textureLod(uBake, vec2(uv.x, uv.y * 0.5 + 0.5 * layer), 0.0).rgb;
}

// Pool interior seen along d from the surface point p. foot: pixel footprint, surf: light that enters from above.
vec3 poolInterior(vec3 p, vec3 d, float foot, vec2 gx, vec2 gy, vec3 surf, vec3 amb){
  float t = uDepth / -d.y, floorT = t, along = 0.0, du = 99.0;
  vec3 n = vec3(0.0, 1.0, 0.0), c = p; vec2 uv;
  float wall = 0.0;
#ifdef INTERIOR_FULL
  #ifdef POOL_RECT
    c.xz = clamp(c.xz, uShape.xz + 0.002, uShape.yw - 0.002);
    float tx = (d.x > 0.0 ? uShape.y - c.x : c.x - uShape.x) / max(abs(d.x), 1e-4);
    float tz = (d.z > 0.0 ? uShape.w - c.z : c.z - uShape.z) / max(abs(d.z), 1e-4);
    if (tx < t){ t = tx; n = vec3(-sign(d.x), 0.0, 0.0); wall = 1.0; }
    if (tz < t){ t = tz; n = vec3(0.0, 0.0, -sign(d.z)); wall = 1.0; }
    vec3 h = c + d * t;
    if (wall > 0.5){
      if (abs(n.x) > 0.5){ along = h.z; du = along - clamp(floor(along / uFixStep + 0.5), -floor(uShape.w / uFixStep), floor(uShape.w / uFixStep)) * uFixStep; }
      else { along = h.x; du = along - (clamp(floor((along - uShape.x) / uFixStep), 0.0, uFixN - 1.0) + 0.5) * uFixStep - uShape.x; }
    }
  #else
    vec2 q = c.xz - uShape.xy; q.x = uShape.w * max(q.x * uShape.w, 0.002);
    float ql = length(q); if (ql > uShape.z - 0.002) q *= (uShape.z - 0.002) / ql;
    c.xz = uShape.xy + q;
    // Above the seat the wall is the outer cylinder, below it the riser of the seat.
    float tb = ${f(BENCH.depth)} / -d.y, rr = uShape.z, r1 = uShape.z - ${f(BENCH.w)};
    bool seat = length(q + d.xz * tb) > r1;
    if (seat) { t = tb; floorT = tb; } else rr = r1;
    float a = max(dot(d.xz, d.xz), 1e-6), b = dot(q, d.xz), tc = (-b + sqrt(max(b * b - a * (dot(q, q) - rr * rr), 0.0))) / a;
    float tp = d.x * uShape.w < 0.0 ? -q.x / d.x : 1e3;
    if (tc < t){ t = tc; wall = 1.0; }
    if (tp < t){ t = tp; wall = 2.0; }
    vec3 h = c + d * t; vec2 e = h.xz - uShape.xy;
    if (wall > 1.5){ n = vec3(uShape.w, 0.0, 0.0); along = h.z; du = e.y - clamp(floor(e.y / uFixStep + 0.5), -floor((uShape.z - 3.0) / uFixStep), floor((uShape.z - 3.0) / uFixStep)) * uFixStep; }
    else if (wall > 0.5){ n = vec3(-e.x, 0.0, -e.y) / rr; float an = atan(e.y, e.x * uShape.w), st = PI / uFixN; along = an * uShape.z;
      if (!seat) du = (an + 0.5 * PI - (clamp(floor((an + 0.5 * PI) / st), 0.0, uFixN - 1.0) + 0.5) * st) * rr; }
  #endif
#else
  vec3 h = c + d * t;
#endif
  float down = WY - h.y;                                  // depth of the hit point
  vec3 alb; vec3 E; float ca = 1.0;
  vec3 flu = bake(h.xz + n.xz * 0.45, 1.0), fill = uFill * uDay * (0.86 + 0.28 * wNoise(c.xz * 0.11 + 3.0));
  if (wall < 0.5){
    uv = h.xz;
    alb = textureGrad(uTileA, uv * uTileScale.x, gx * uTileScale.x, gy * uTileScale.x).rgb;
    vec4 fl = textureLod(uBake, (uv - vec2(${f(BAKE.x0)}, ${f(BAKE.z0)})) / vec2(${f(BAKE.w)}, ${f(2 * BAKE.d)}), 0.0);
    ca = caustic(uv, gx, gy);
    ca = mix(1.0, ca, uCausAmp);
    E = fl.rgb * mix(1.0, ca, 0.35 + 0.5 * fl.a) + (surf + fill) * ca + amb;
  #ifdef POOL_RECT
    // dark lane lines with a cross bar 2 m before the end walls
    float lz = abs(mod(uv.y + 1.8, 3.6) - 1.8), ex = uShape.y - abs(uv.x), aa = foot * 0.6 + 0.004;
    float line = (1.0 - smoothstep(0.125 - aa, 0.125 + aa, lz)) * smoothstep(2.0 - aa, 2.0 + aa, ex);
    line = max(line, (1.0 - smoothstep(0.125 - aa, 0.125 + aa, abs(ex - 2.0))) * (1.0 - smoothstep(0.5 - aa, 0.5 + aa, lz)));
    alb = mix(alb, vec3(0.012, 0.095, 0.33) * (0.5 + alb), line * 0.92 * (1.0 - 0.85 * smoothstep(5.0, 17.0, length(cameraPosition - p))));   // the haze swallows it farther off
  #endif
  #ifdef INTERIOR_FULL
    vec3 tn = textureGrad(uTileN, uv * uTileScale.x, gx * uTileScale.x, gy * uTileScale.x).xyz * 2.0 - 1.0;
    E *= 1.0 + 0.8 * dot(tn.xy, normalize(vec2(0.6, 0.8)));
    float cor = max(-poolEdge(uv), 0.0);                    // the corner between floor and wall
    #ifndef POOL_RECT
      vec2 rv = uv - uShape.xy; float rl = length(rv), rs = uShape.z - ${f(BENCH.w)} - rl;
      if (down > ${f(BENCH.depth + 0.05)}) cor = min(cor, abs(rs));
      else {                                                // top of the seat, lit by what the water scatters back; dark nosing strip
        E = bake(uv - rv / max(rl, 1.0) * 0.8, 1.0) * (0.35 + 0.45 * ca) + (surf + fill) * ca + amb;
        alb *= 1.0 - 0.5 * (1.0 - smoothstep(0.015, 0.02 + foot, abs(rs + 0.045)));
      }
    #endif
    E *= 1.0 - 0.4 * exp(-cor * 5.0);
  #endif
  } else {
    uv = vec2(along, down); vec2 g1 = vec2(foot * 0.7, 0.0), g2 = g1.yx;
    alb = textureGrad(uTileA, uv * uTileScale.x, g1 * uTileScale.x, g2 * uTileScale.x).rgb;
    vec3 blue = textureGrad(uTileBlue, uv * uTileScale.y, g1 * uTileScale.y, g2 * uTileScale.y).rgb;
    alb = mix(blue, alb, smoothstep(0.30 - foot, 0.30 + foot, down));     // blue band along the waterline
    ca = mix(1.0, caustic(vec2(along, down * 1.4), g1, g2), uCausAmp);
    float v = down - ${f(FIX_DEPTH)}, r2 = du * du + v * v, r = sqrt(r2);
    vec3 far = exp(-uAbsorb * (0.6 + 1.2 * r));
    // wall wash of its own fixture, light from the rest of the pool, ripples of light thrown up from the surface
    E = vec3(${LAMP_WHITE.map(f)}) * far * uGlow * (0.9 / (r2 + 0.10) * exp(-r * 0.9) + 0.25 / (0.5 + r2)) + flu * (0.35 + 0.5 * ca) + amb + (surf * 0.3 + fill * 0.8) * ca;
    E *= 1.0 - 0.35 * exp(-(uDepth - down) * 5.0);
    // the fixture itself: steel ring, bright lens
    float aa = foot * 0.7 + 0.004, lens = 1.0 - smoothstep(0.085 - aa, 0.085 + aa, r), ring = 1.0 - smoothstep(0.125 - aa, 0.125 + aa, r);
    alb = mix(alb, vec3(0.35), ring);
    E += lens * vec3(${LAMP_WHITE.map(f)}) * uGlow * 90.0 * min(1.0, 0.012 / (aa * aa + 0.012));
  }
  // Bathers continue below the surface: a soft-shaded ellipsoid each, and its shade on the floor.
  for (int i = 0; i < uBodyN; i++){
    vec4 B = uBody[i]; vec3 k = 1.0 / vec3(B.z, B.w, B.z), o = (c - vec3(B.x, WY - B.w * 0.55, B.y)) * k, e = d * k;
    if (dot(o.xz, o.xz) > 170.0) continue;
    float a = dot(e, e), b = dot(o, e), q = b * b - a * (dot(o, o) - 1.0);
    if (q > 0.0){
      float th = max((-b - sqrt(q)) / a, 0.0);
      if (th < t && (-b + sqrt(q)) > 0.0){ t = th; vec3 m = normalize((o + e * th) * k); h = c + d * t;
        vec3 fb = bake(h.xz + m.xz * 0.3, 1.0);
        alb = vec3(0.50, 0.33, 0.25); E = fb * (0.55 + 0.35 * dot(m, vec3(0.0, -0.4, 0.0)) + 0.25 * ca) + (amb + surf + fill * 0.8) * (0.5 + 0.5 * max(m.y, 0.0)); wall = 0.0; }
    }
    vec2 u = h.xz - B.xy; if (wall < 0.5) E *= 1.0 - 0.45 * exp(-dot(u, u) / (B.z * B.z * 2.2)) * step(B.w, WY - h.y + 0.35);
  }
  vec3 ext = uAbsorb + uScatter;
  vec3 col = alb * E / PI * exp(-ext * t);
  // haze of the water body: pale in the swim pool, opaque within half a metre in the thermal water
  vec2 mid = c.xz + d.xz * min(t * 0.5, 0.5 / uScatter);
  col += uMilk * (fill + surf * 0.8 + amb * 1.2 + bake(mid, 1.0) * 0.6) / PI * (1.0 - exp(-ext * t));
  return col;
}

void main(){
  vec3 P = vec3(vW.x, WY, vW.z), V = cameraPosition - P; float D = length(V); V /= D;
  vec2 p = P.xz, gx = dFdx(p), gy = dFdy(p);
  float foot = sqrt(max(length(gx), length(gy)) * min(length(gx), length(gy)) + 1e-8), footL = max(length(gx), length(gy));

  // ---- surface shape
  float zone = fountainZone(p);
  float calm = 0.62 + 0.76 * wNoise(p * 0.17 + uTime * 0.03) + 1.6 * zone;
  { float b = wNoise(p * 0.8 + vec2(uTime * 0.22, -uTime * 0.17)) * wNoise(p.yx * 1.7 - uTime * 0.31); calm += uBoil * (0.15 + 3.2 * b * b); }   // warm water welling up   // drifting ruffled and smooth patches
  vec2 s = vec2(0.0); float var = 0.0;
  float fm = mix(foot, footL, 0.35);
  ripple(uWaterN, uLayer[0], uLayerS[0], p, fm, calm, s, var);
  ripple(uWaterN, uLayer[1], uLayerS[1], p, fm, calm, s, var);
  ripple(uWaterN2, uLayer[2], uLayerS[2], p, fm, calm, s, var);
  ripple(uWaterN, uLayer[3], uLayerS[3], p, fm, 1.0, s, var);
  // What lies below is seen through the broad waves only; small ripples would shred every edge down there.
  vec2 sr = broadSlope(uWaterN, uLayer[0], uLayerS[0], p, max(0.16, 3.0 * footL), calm) + broadSlope(uWaterN, uLayer[3], uLayerS[3], p, max(0.25, 3.0 * footL), 1.0);
  if (uSimWin.w > 0.5){
    vec2 q = (p - uSimWin.xy) * uSimWin.z, b = smoothstep(vec2(0.0), vec2(0.12), q) * (1.0 - smoothstep(vec2(0.88), vec2(1.0), q));
    vec2 w = clamp(textureLod(uSim, q, 0.0).zw, -0.6, 0.6) * b.x * b.y;
    float a = exp(-12.0 * fm * fm / 0.09);
    s += w * a; sr += w * a * 0.6 * exp(-60.0 * fm * fm / 0.09); var += dot(w, w) * (1.0 - a * a) * 0.5;
  }
  float edge = max(-poolEdge(p), 0.0);
  vec3 N = normalize(vec3(-s.x, 1.0, -s.y));
  float sigma = sqrt(0.5 * var + 1e-6);

  // ---- mirror image
  float c0 = dot(N, V), c = sqrt(max(c0, 0.0) * max(c0, 0.0) + 0.7 * sigma * sigma + 1e-5);
  float F = fresnel(min(c, 1.0));
  vec3 R = reflect(-V, N); R.y = abs(R.y);
  // distance to what is mirrored: the coping when the ray leaves the pool low, else something farther away
  vec2 rh = R.xz / max(length(R.xz), 1e-3); float te;
#ifdef POOL_RECT
  vec2 wq = (mix(uShape.xz, uShape.yw, step(0.0, rh)) - p) / (rh + vec2(equal(rh, vec2(0.0))) * 1e-4); te = max(min(wq.x, wq.y), 0.0);
#else
  { vec2 q = p - uShape.xy; float b = dot(q, rh); te = -b + sqrt(max(b * b - dot(q, q) + uShape.z * uShape.z, 0.0));
    if (rh.x * uShape.w < 0.0) te = min(te, -q.x / rh.x); te = max(te, 0.0); }
#endif
  float lift = te * R.y / max(length(R.xz), 1e-3);
  float dist = min(te, 14.0) + 0.1 + 9.0 * smoothstep(0.12, 0.7, lift);
  vec3 refl = sampleReflectionSlope(P, N, sigma, dist);

  // ---- floodlights: glints on the surface, and the light that goes in
  vec3 spec = vec3(0.0), surf = vec3(0.0), onTop = vec3(0.0);
  float al = 2.0 * sigma * sigma + 0.0009, a2 = al;                       // alpha squared of the unresolved waves
  for (int i = 0; i < ${SPOT_N}; i++){
    vec3 Ld; float ds, at = spotAtten(i, P, Ld, ds);
    if (at < 1e-5 || Ld.y < 0.0) continue;
    float sh = spotShadowSoft(i, P + vec3(0.0, 0.015, 0.0), 0.00002, 1.4);
    if (sh <= 0.0) continue;
    vec3 E = uSpotCol[i] * at * sh, Hh = normalize(Ld + V);
    float nh = max(dot(N, Hh), 0.0), nl = max(dot(N, Ld), 0.0), nv = max(c0, 0.03), dd = nh * nh * (a2 - 1.0) + 1.0;
    float gv = 0.5 / (nl * sqrt(nv * nv * (1.0 - a2) + a2) + nv * sqrt(nl * nl * (1.0 - a2) + a2) + 1e-4);
    spec += min(E * nl * a2 / (PI * dd * dd) * gv * fresnel(max(dot(V, Hh), 0.0)), vec3(16.0));
    onTop += E * nl; surf += E * Ld.y * (1.0 - fresnel(Ld.y));
  }

  // ---- interior
  vec3 lamp = lampLight(P + vec3(0.0, 0.3, 0.0));
  vec3 T = refract(-V, normalize(vec3(-sr.x, 1.0, -sr.y)), 0.7519); T.y = min(T.y, -0.3); T = normalize(T);
  vec3 body = poolInterior(P, T, foot + sigma * uDepth * 0.35, gx * (1.0 + sigma * 3.0), gy * (1.0 + sigma * 3.0), surf, lamp * 0.55);

  // air bubbles beaten under by the falling water: a pale, glowing patch
  body = mix(body, vec3(0.78, 0.88, 0.88) * (bake(p, 1.0) * 0.16 + (surf * 0.7 + lamp + uFill * uDay * 0.95) / PI), 0.60 * smoothstep(0.1, 0.95, zone) * (0.55 + 0.6 * wNoise(p * 1.7 - uTime * vec2(0.5, 0.2))));

  // meniscus: a dark wet line where the water climbs the stone
  body *= 1.0 - 0.55 * exp(-edge / (0.012 + foot));
  vec3 col = mix(body, refl, F) + spec;

  // ---- foam and bubbles under the falling water
  if (zone > 0.02){
    float fl = log2(max(foot * 1200.0, 1.0));
    float web = 0.6 * textureLod(uCaustics, p * 1.1 + uCausS.xy * 4.0, fl).r + 0.4 * textureLod(uCaustics, p.yx * 2.7 - uCausS.zw * 5.0, fl + 1.3).r;
    float cl = wNoise(p * 2.3 - uTime * vec2(0.9, 0.4)) * 0.5 + wNoise(p * 7.0 + uTime * vec2(0.7, -1.3)) * 0.3 + wNoise(p * 23.0 + uTime * vec2(-1.1, 0.8)) * 0.2;
    vec2 fq = vec2(abs(p.x) - ${f(L.statues[0].x)}, p.y); float fr = length(fq), fa = atan(fq.y, fq.x);
    if (fq.x > 0.0) cl = 0.35 * cl + 0.65 * (0.6 * wNoise(vec2(fa * 34.0, fr * 1.3 - uTime * 1.7)) + 0.4 * wNoise(vec2(fa * 90.0, fr * 2.6 - uTime * 2.3)));
    float fo = smoothstep(0.62, 1.45, zone * (0.30 * web / uCausMean + 1.05 * cl)) * 0.75;
    vec3 fcol = 0.75 / PI * (onTop + lamp * 1.1 + bake(p, 1.0) * 0.30 + uFill * uDay * 1.1);
    col = mix(col, fcol, fo);
  }
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Height field around the visitor: wave equation with reflecting pool walls. r: height, g: velocity, ba: slope.
const SIM_N = 320, SIM_DX = 0.05, SIM_DROPS = 16, SIM_DT = 1 / 60, SIM_C = 0.85;
const SIM_FRAG = L => /* glsl */`
uniform sampler2D uPrev; uniform vec2 uOrg, uShift; uniform vec4 uDrop[${SIM_DROPS}]; uniform int uDrops;
${POOL_GLSL(L)}
vec4 at(ivec2 q){ return all(greaterThanEqual(q, ivec2(0))) && all(lessThan(q, ivec2(${SIM_N}))) ? texelFetch(uPrev, q, 0) : vec4(0.0); }
void main(){
  ivec2 i = ivec2(gl_FragCoord.xy), k = i + ivec2(uShift);
  vec2 p = uOrg + gl_FragCoord.xy * ${f(SIM_DX)};
  if (poolEdge(p) > 0.0){ gl_FragColor = vec4(0.0); return; }
  vec4 c = at(k); const float d = ${f(SIM_DX)};
  float e = poolEdge(p + vec2(d, 0)) > 0.0 ? c.x : at(k + ivec2(1, 0)).x, w = poolEdge(p - vec2(d, 0)) > 0.0 ? c.x : at(k - ivec2(1, 0)).x;
  float n = poolEdge(p + vec2(0, d)) > 0.0 ? c.x : at(k + ivec2(0, 1)).x, s = poolEdge(p - vec2(0, d)) > 0.0 ? c.x : at(k - ivec2(0, 1)).x;
  float v = c.y + ${f(SIM_C * SIM_C / (SIM_DX * SIM_DX) * SIM_DT)} * (e + w + n + s - 4.0 * c.x);
  for (int j = 0; j < uDrops; j++){ vec2 q = (p - uDrop[j].xy) / uDrop[j].z; float r = dot(q, q); if (r < 9.0) v += uDrop[j].w * (1.0 - r) * exp(-r); }
  v *= 0.988; float h = (c.x + v * ${f(SIM_DT)}) * 0.999;
  vec2 b = min(gl_FragCoord.xy, vec2(${SIM_N}.0) - gl_FragCoord.xy); h *= smoothstep(0.0, 14.0, min(b.x, b.y) + 5.0);   // absorb at the window border
  gl_FragColor = vec4(h, v, (e - w) / (2.0 * d), (n - s) / (2.0 * d));
}`;

export class Water {
  // tex: { waterN, waterN2, poolTile: {a, n, orm}, tileBlue: texture or {a}, caustics }
  // opts.tileSize / opts.blueSize: metres covered by one repeat of the tile textures. opts.choppy: overall wave slope.
  constructor(lighting, layout, tex, reflection, opts = {}) {
    this.lighting = lighting; this.layout = layout; this.reflection = reflection;
    this.opts = { tileSize: 1.2, blueSize: 1.2, choppy: 1, interior: 'full', ...opts };
    for (const t of [tex.waterN, tex.waterN2, tex.caustics, tex.poolTile.a, tex.poolTile.n]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = Math.max(t.anisotropy, 4); }
    const blue = tex.tileBlue.a ?? tex.tileBlue;
    const st = [rippleStats(tex.waterN), rippleStats(tex.waterN2)];
    // [map, tile size m, rms slope, heading rad, drift m/s]; the sizes share no common period, so nothing repeats visibly
    this.layers = [[0, 4.0, 0.036, 0.45, 0.105], [0, 2.83, 0.030, 2.62, 0.080], [1, 1.91, 0.022, 4.35, 0.060], [0, 11.3, 0.026, 5.45, 0.170]]
      .map(([m, size, rms, dir, speed]) => ({ m, size, rms: rms * this.opts.choppy, dir, speed, gain: rms * this.opts.choppy / st[m].rms, half: size * st[m].half, fine: size * 8 / st[m].size }));
    this.sim = { a: simTarget(), b: simTarget(), org: new THREE.Vector2(NaN, NaN), next: new THREE.Vector2(), acc: 0, drops: [] };
    const u = this.uniforms = {
      ...lighting.uniforms, ...reflection.uniforms,
      uTime: { value: 0 }, uWaterN: { value: tex.waterN }, uWaterN2: { value: tex.waterN2 }, uCaustics: { value: tex.caustics },
      uTileA: { value: tex.poolTile.a }, uTileN: { value: tex.poolTile.n }, uTileBlue: { value: blue },
      uBake: { value: bakePoolLight(layout) }, uSim: { value: this.sim.a.texture }, uSimWin: { value: new THREE.Vector4(0, 0, 1 / (SIM_N * SIM_DX), 0) },
      uCausMean: { value: meanOfMin(tex.caustics) }, uCausS: { value: new THREE.Vector4() },
      uLayer: { value: this.layers.map(() => new THREE.Vector4()) },
      uLayerS: { value: this.layers.map(l => new THREE.Vector4(l.gain, l.half, l.rms, l.fine)) },
      uTileScale: { value: new THREE.Vector2(1 / this.opts.tileSize, 1 / this.opts.blueSize) }, uFixStep: { value: FIX_STEP }, uDay: { value: 1 },
    };
    this.simMat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, vertexShader: 'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }', fragmentShader: SIM_FRAG(layout),
      uniforms: { uPrev: { value: null }, uOrg: { value: new THREE.Vector2() }, uShift: { value: new THREE.Vector2() }, uDrops: { value: 0 }, uDrop: { value: Array.from({ length: SIM_DROPS }, () => new THREE.Vector4()) } } });
    this.simScene = new THREE.Scene(); const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    const full = new THREE.Mesh(tri, this.simMat); full.frustumCulled = false; this.simScene.add(full); this.simCam = new THREE.Camera();
    reflection.prePasses.push(r => this.simulate(r));

    this.object = new THREE.Group(); this.object.name = 'water';
    this.materials = [];
    for (const [name, P] of Object.entries(layout.pools)) {
      const med = MEDIA[name], rect = P.type === 'rect';
      const mat = new THREE.ShaderMaterial({ name: 'water_' + name, vertexShader: WATER_VERT, fragmentShader: WATER_FRAG(layout),
        defines: { [rect ? 'POOL_RECT' : 'POOL_HALF']: 1, REFLECTION_TAPS: 7 },
        uniforms: { ...u, uDepth: { value: P.depth }, uAbsorb: { value: new THREE.Vector3(...med.absorb) }, uScatter: { value: med.scatter }, uGlow: { value: med.light }, uMilk: { value: new THREE.Vector3(...med.milk) }, uFill: { value: new THREE.Vector3(...med.fill) }, uCausAmp: { value: med.caustics }, uBoil: { value: med.boil },
          uShape: { value: rect ? new THREE.Vector4(P.x0, P.x1, P.z0, P.z1) : new THREE.Vector4(P.cx, P.cz, P.r, P.side) },
          uBody: { value: Array.from({ length: BODY_N }, () => new THREE.Vector4(0, 0, 0.2, 0.6)) }, uBodyN: { value: 0 },
          uFixN: { value: rect ? Math.round((P.x1 - P.x0) / FIX_STEP) : Math.round(Math.PI * P.r / FIX_STEP) } } });
      const mesh = new THREE.Mesh(poolGeometry(P), mat);
      mesh.position.y = layout.water_y; mesh.name = 'water_' + name; mesh.layers.set(0); mesh.castShadow = false; mesh.updateMatrix(); mesh.matrixAutoUpdate = false;
      mat.userData.pool = P; this.object.add(mesh); this.materials.push(mat);
    }
    this.plan = fountainPlan(layout);
    this.setQuality({ interior: this.opts.interior });
  }

  // reflectionScale: mirror image size relative to the screen. interior 'simple': floor only, no walls or fixtures.
  setQuality({ reflectionScale, interior, taps } = {}) {
    if (reflectionScale) { this.reflection.scale = reflectionScale; if (this.reflection.full) this.reflection.setSize(...this.reflection.full); }
    for (const m of this.materials) {
      if (interior) { if (interior === 'full') m.defines.INTERIOR_FULL = 1; else delete m.defines.INTERIOR_FULL; }
      if (taps) m.defines.REFLECTION_TAPS = taps;
      if (interior || taps) m.needsUpdate = true;
    }
  }

  // A push on the surface at (x, z); strength 1 = a hand's splash, 0.2 = a drop. Rings spread from it.
  addRipple(x, z, strength = 1, radius = 0.09 + 0.07 * Math.min(Math.abs(strength), 2)) { if (this.sim.drops.length < 128) this.sim.drops.push([x, z, radius, 0.32 * strength]); }

  // camera: the simulated patch of water follows it.
  update({ time, dt = 1 / 60, camera }) {
    const u = this.uniforms; u.uTime.value = time % 1000;
    this.layers.forEach((l, i) => {
      const c = Math.cos(l.dir) / l.size, s = Math.sin(l.dir) / l.size, d = l.speed * time / l.size;
      u.uLayer.value[i].set(c, s, ((i & 1 ? -d : d) + i * 0.37) % 1, (d * 0.31 + i * 0.61) % 1);
    });
    u.uCausS.value.set((time * 0.021) % 1, (time * 0.013) % 1, (-time * 0.017 + 0.3) % 1, (time * 0.019 + 0.7) % 1);
    this.sim.acc = Math.min(this.sim.acc + dt, 4 * SIM_DT);
    if (camera) {
      camera.getWorldDirection(_dir); const half = SIM_N * SIM_DX / 2;
      this.sim.next.set(camera.matrixWorld.elements[12] + _dir.x * half * 0.6 - half, camera.matrixWorld.elements[14] + _dir.z * half * 0.6 - half).divideScalar(SIM_DX).round();
    }
  }

  // Bathers whose submerged part shows through the water: [[x, z, radius = 0.2, height below surface = 0.62], ...], at most 24 per pool.
  setBodies(list) {
    for (const m of this.materials) { const P = m.userData.pool, near = list.filter(b => inside(P, b[0], b[1])).slice(0, BODY_N);
      near.forEach((b, i) => m.uniforms.uBody.value[i].set(b[0], b[1], b[2] ?? 0.2, b[3] ?? 0.62)); m.uniforms.uBodyN.value = near.length; }
  }

  // Runs by itself before each reflection pass; call it directly only when no reflection is rendered.
  simulate(renderer) {
    const s = this.sim, m = this.simMat.uniforms; let steps = Math.floor(s.acc / SIM_DT + 1e-3);
    if (steps <= 0) return;
    s.acc = Math.max(0, s.acc - steps * SIM_DT);
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear; renderer.autoClear = false;
    const size = SIM_N * SIM_DX;
    while (steps-- > 0) {
      if (Number.isNaN(s.org.x)) s.org.copy(s.next);
      m.uShift.value.subVectors(s.next, s.org); s.org.copy(s.next);
      m.uOrg.value.copy(s.org).multiplyScalar(SIM_DX);
      const ox = m.uOrg.value.x, oz = m.uOrg.value.y, near = (x, z) => x > ox - 1 && z > oz - 1 && x < ox + size + 1 && z < oz + size + 1;
      // falling water drums on the surface
      for (const a of this.plan.fans) if (near(a.x + a.side * a.r1 * 0.7, a.z)) for (let i = 0; i < 3; i++) {
        const an = (Math.random() * 2 - 1) * a.half, r = a.r0 + (a.r1 - a.r0) * Math.random(); s.drops.unshift([a.x + a.side * Math.cos(an) * r, a.z + Math.sin(an) * r, 0.07 + Math.random() * 0.06, 0.20 * (0.4 + Math.random())]); }
      for (const P of [this.layout.pools.thermal, this.layout.pools.leisure]) for (let i = 0; i < 2; i++) {      // bubbles rising in the warm pools
        const x = ox + Math.random() * size, z = oz + Math.random() * size; if (inside(P, x, z)) s.drops.push([x, z, 0.12 + Math.random() * 0.14, 0.05 + Math.random() * 0.09]); }
      for (const a of this.plan.falls) if (near(a.x, a.zl)) for (let i = 0; i < 2; i++)
        s.drops.unshift([a.x + (Math.random() * 2 - 1) * a.w, a.zl + (Math.random() - 0.5) * 0.15, 0.08 + Math.random() * 0.06, 0.24 * (0.4 + Math.random())]);
      let n = 0; while (n < SIM_DROPS && s.drops.length) { const d = s.drops.shift(); if (near(d[0], d[1])) m.uDrop.value[n++].fromArray(d); }
      m.uDrops.value = n; m.uPrev.value = s.a.texture;
      renderer.setRenderTarget(s.b); renderer.render(this.simScene, this.simCam);
      [s.a, s.b] = [s.b, s.a];
    }
    renderer.setRenderTarget(rt0); renderer.autoClear = auto;
    this.uniforms.uSim.value = s.a.texture; this.uniforms.uSimWin.value.set(s.org.x * SIM_DX, s.org.y * SIM_DX, 1 / size, 1);
  }
  dispose() { this.object.children.forEach(o => { o.geometry.dispose(); o.material.dispose(); }); this.sim.a.dispose(); this.sim.b.dispose(); this.simMat.dispose(); this.uniforms.uBake.value.dispose(); }
}
const _dir = new THREE.Vector3();
const simTarget = () => new THREE.WebGLRenderTarget(SIM_N, SIM_N, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });

// Flat pool surface, 3 cm larger than the pool so that no gap opens under the coping.
function poolGeometry(P) {
  const m = 0.03, s = new THREE.Shape();
  if (P.type === 'rect') { s.moveTo(P.x0 - m, -P.z0 + m); s.lineTo(P.x1 + m, -P.z0 + m); s.lineTo(P.x1 + m, -P.z1 - m); s.lineTo(P.x0 - m, -P.z1 - m); s.closePath(); }
  else {
    const r = P.r + m, a0 = P.side > 0 ? -Math.PI / 2 : Math.PI / 2; const x = P.cx - P.side * m;
    s.moveTo(x, -P.cz - P.side * r); s.lineTo(P.cx, -P.cz - P.side * r); s.absarc(P.cx, -P.cz, r, a0, a0 + Math.PI, false); s.lineTo(x, -P.cz + P.side * r); s.closePath();
  }
  const g = new THREE.ShapeGeometry(s, 96); g.rotateX(-Math.PI / 2); return g;
}

// ================================================================== wet ground

// Hooks for patchMaterial(). opts:
//   reflection  PlanarReflection (required)
//   mask        'b' = wetness from the blue channel of the roughness map (default), or a number 0..1
//   amount      overall wetness (default 1); a live value: result.uniforms.uWet.value.x
//   splash      extra wetness along the pool edges (default 1)
export function wetGround({ reflection, layout = LAYOUT, mask = 'b', amount = 1, splash = 1 } = {}) {
  return {
    uniforms: { ...reflection.uniforms, uWet: { value: new THREE.Vector4(amount, splash, 0, 0) } },
    extraPars: REFLECTION_GLSL + POOL_GLSL(layout) + 'uniform vec4 uWet;\nfloat bathFilm = 0.0, bathDamp = 0.0;\n',
    afterNormal: /* glsl */`
    {
      ${mask === 'b' ? `#ifdef USE_ROUGHNESSMAP
        float wm = texelRoughness.b;
      #else
        float wm = 0.55 * wNoise(vBathPos.xz * 0.8) + 0.45 * wNoise(vBathPos.xz * 3.7);
      #endif` : `float wm = ${f(mask)};`}
      float nz = 0.6 * wNoise(vBathPos.xz * 0.45 + 5.0) + 0.4 * wNoise(vBathPos.xz * 1.9);
      float sp = (1.0 - smoothstep(0.1, 3.4, poolEdge(vBathPos.xz) + 1.8 * nz)) * uWet.y;     // bathers drip along the rims
      float w = clamp(wm * (0.70 + 0.5 * nz) + 0.40 * sp, 0.0, 1.0) * uWet.x;
      float up = smoothstep(0.55, 0.9, vBathN.y);
      bathDamp = smoothstep(0.12, 0.70, w);
      bathFilm = smoothstep(0.50, 0.86, w) * up;
      // water fills the pores: darker, more saturated stone
      vec3 dk = diffuseColor.rgb; float lu = dot(dk, vec3(0.3, 0.6, 0.1));
      diffuseColor.rgb = mix(dk, max(mix(vec3(lu), dk, 1.25), 0.0) * 0.50, bathDamp);
      roughnessFactor = mix(mix(roughnessFactor, max(roughnessFactor * 0.45, 0.16), bathDamp), 0.07, bathFilm);
      normal = normalize(mix(normal, nonPerturbedNormal, max(bathFilm * 0.95, bathDamp * 0.45)));
    }`,
    afterLights: /* glsl */`
    if (vBathN.y > 0.5 && roughnessFactor < 0.8){
      vec3 wn = inverseTransformDirection(normal, viewMatrix), wv = normalize(cameraPosition - vBathPos);
      float cv = clamp(dot(wn, wv), 0.0, 1.0), rf = roughnessFactor;
      float fr = 0.02 + (max(0.98 - 0.75 * rf, 0.02) - 0.02) * pow(1.0 - cv, 5.0);
      float k = fr * mix(0.35 + 0.6 * bathDamp, 1.0, bathFilm);
      outgoingLight = outgoingLight * (1.0 - k * bathFilm) + sampleReflection(vBathPos, wn, rf) * k;
    }`,
  };
}

// ================================================================== fountains

const FALL_GLSL = /* glsl */`
uniform float uTime, uViewH, uDay;
${LIGHT_GLSL}
// Light scattered by spray at p towards the eye, mildly forward peaked, compressed so that it never exceeds 1.5.
vec3 dropLight(vec3 p, vec3 toEye){
  vec3 dir, l = lampLight(p, dir) * 0.55;
  l *= 0.8 + 0.6 * pow(clamp(0.5 - 0.5 * dot(normalize(dir + 1e-4), toEye), 0.0, 1.0), 3.0);
  for (int i = 0; i < ${SPOT_N}; i++){
    vec3 L; float ds, at = spotAtten(i, p, L, ds);
    if (at < 1e-5) continue;
    float s = spotShadow(i, p, 0.00004); if (s <= 0.0) continue;
    float c = clamp(0.5 - 0.5 * dot(L, toEye), 0.0, 1.0);
    l += uSpotCol[i] * at * s * (0.22 + 0.5 * c * c * c);
  }
  l = l * 0.44 + vec3(0.085, 0.105, 0.135) * uDay;             // and the evening sky
  return l * 1.5 / (1.5 + max(l.r, max(l.g, l.b)));
}`;

// Veil: ribbon surface that follows the ballistic flight of the water, several shells deep.
const SHEET_VERT = /* glsl */`
attribute vec4 aOrg;    // origin, kind: 0 fan, 1 cascade
attribute vec4 aDir;    // fan: side, half angle, v0, v1   cascade: half width, speed, landing z     position: u -1..1 across, 0..1 along the flight, shell 0..1
varying vec2 vU; varying vec3 vC, vP; varying float vK, vG, vE;
${FALL_GLSL}
void main(){
  float u = position.x, s = position.y, l = position.z, g = ${f(G)}; vec3 p = aOrg.xyz, v; float T;
  if (aOrg.w < 0.5){
    float an = u * aDir.y, sp = mix(aDir.z, aDir.w, l) * (1.0 + 0.03 * sin(u * 9.0 + l * 20.0) + 0.02 * sin(uTime * 3.1 + u * 5.0)), el = ${f(FAN_ELEV)} + 0.05 * (l - 0.5);
    v = vec3(aDir.x * cos(an) * cos(el), sin(el), sin(an) * cos(el)) * sp; p.xz += vec2(aDir.x * cos(an), sin(an)) * ${f(FAN_RIM)}; vU = vec2(u * 7.0 + l * 17.0, 0.0);
  } else { v = vec3(0.02 * u, 0.0, aDir.y * (0.97 + 0.06 * l)); p.x += u * aDir.x; vU = vec2(u * aDir.x * 5.0 + aOrg.x + l * 17.0, 0.0); }
  T = (v.y + sqrt(v.y * v.y + 2.0 * g * (p.y - ${f(LAYOUT.water_y)}))) / g; float t = s * T;
  p += v * t; p.y -= 0.5 * g * t * t; vU.y = t; vK = s; vG = aOrg.w; vE = abs(u); vP = p;
  vC = dropLight(p, normalize(cameraPosition - p));
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
}`;
const SHEET_FRAG = L => /* glsl */`
varying vec2 vU; varying vec3 vC, vP; varying float vK, vG, vE; uniform float uTime;
${POOL_GLSL(L)}
void main(){
  float y = vU.y - uTime, fan = 1.0 - vG, k = clamp(vK, 0.0, 1.0);            // the pattern travels with the water
  vec3 n = cross(dFdx(vP), dFdy(vP)), V = normalize(cameraPosition - vP);
  float thick = min(1.0 / max(abs(dot(n, V)) / max(length(n), 1e-12), 0.2), 2.4);          // seen edge-on the sheet is thicker: bright crest
  float soft = wNoise(vec2(vU.x * 1.7, y * 3.0)), str = wNoise(vec2(vU.x * 9.0, y * 2.2 + 3.0)), fine = wNoise(vec2(vU.x * 31.0, y * 3.4));
  float px = length(fwidth(vP)), grain = wNoise(vP.xz * 70.0 + vec2(0.0, y * 90.0)) - 0.5;
  float d = 0.22 + 0.62 * soft + mix(0.95, 0.55, fan) * (str - 0.5) + 0.40 * (fine - 0.5) + grain * (0.3 + 0.9 * k) * (1.0 - smoothstep(0.012, 0.05, px));
  // the fan thins into spray while it opens; the cascade tears into strings
  float a = mix(0.40 * smoothstep(0.02 + 0.2 * k, 0.85, d), mix(0.30, 0.135, sqrt(k)) * smoothstep(0.05 + 0.25 * k, 0.85, d), fan);
  a = 1.0 - pow(max(1.0 - a, 0.0), thick);
  a *= smoothstep(0.0, 0.05, k) * mix(1.0 - smoothstep(0.96, 1.0, vE), 1.0 - smoothstep(0.72, 1.0, vE + 0.12 * (str - 0.5)), fan) * mix(1.0, 1.0 - smoothstep(0.90, 1.0, k), 0.7);
  a *= smoothstep(0.5, 2.6, length(cameraPosition - vP));
  gl_FragColor = vec4(max(vC, 0.0) * a, a * 0.85);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Loose round drops, small splashes and the mist over the landing zone. Each instance repeats a ballistic flight
// with new random numbers every round.
const DROP_VERT = /* glsl */`
attribute vec4 aOrg;    // origin, kind: 0 drop of a fan, 1 of a cascade, 2 splash of a fan, 3 of a cascade, 4 mist of a fan, 5 of a cascade
attribute vec4 aDir;    // as above
attribute float aId;
varying vec2 vQ; varying vec3 vC; varying float vA, vY, vM;
${FALL_GLSL}
vec3 rnd(vec2 p){ vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
void main(){
  vec3 r0 = rnd(vec2(aId, 17.0));
  float kind = aOrg.w, mist = step(3.5, kind), T = kind < 1.5 ? 0.80 : mist > 0.5 ? 1.3 + r0.y : 0.28, ph = uTime / T + r0.x, cyc = floor(ph), k = fract(ph), t = k * T;
  vec3 r = rnd(vec2(aId, mod(cyc, 997.0))), q = rnd(vec2(aId + 0.5, mod(cyc, 997.0) + 3.0));
  bool fan = mod(kind, 2.0) < 0.5;
  vec3 o = aOrg.xyz, v; float g = ${f(G)}, wy = ${f(LAYOUT.water_y)}, size = 0.0022 + 0.0022 * r0.y, a = 0.55;
  if (fan){
    float an = (r.x * 2.0 - 1.0) * aDir.y, sp = mix(aDir.z, aDir.w, 1.0 - r.z * r.z), el = ${f(FAN_ELEV)} + (q.x - 0.4) * 0.12;
    v = vec3(aDir.x * cos(an) * cos(el), sin(el), sin(an) * cos(el)) * sp; o.xz += vec2(aDir.x * cos(an), sin(an)) * ${f(FAN_RIM)};
    if (kind > 1.5){ float tl = (v.y + sqrt(v.y * v.y + 2.0 * g * (o.y - wy))) / g; o += vec3(v.x, 0.0, v.z) * tl; o.y = wy; }
  } else {
    o.x += (r.x * 2.0 - 1.0) * aDir.x; v = vec3((q.x - 0.5) * 0.12, 0.0, aDir.y * mix(0.93, 1.05, r.y));
    if (kind > 1.5){ o.z = aDir.z; o.y = wy; }
  }
  vec3 p, vel;
  if (mist > 0.5){
    size = mix(0.14, 0.34, r0.z) * (0.6 + 0.8 * k) * (fan ? 1.0 : 0.6); a = 0.055 * sin(3.1416 * k);
    p = o + vec3((q.x - 0.5) * 0.5 + v.x * 0.03 * t, 0.04 + 0.12 * t, (q.z - 0.5) * 0.5 + v.z * 0.03 * t); vel = vec3(0.0, 1e-3, 0.0);
  } else {
    if (kind > 1.5){ v = vec3((q.x - 0.5) * 0.9 + v.x * 0.08, 0.35 + 0.75 * q.y * q.y, (q.z - 0.5) * 0.9 + v.z * 0.08); size *= 0.7; }
    p = o + v * t - vec3(0.0, 0.5 * g * t * t, 0.0); vel = v - vec3(0.0, g * t, 0.0);
    a *= step(wy - 0.005, p.y) * smoothstep(0.0, 0.05, t) * (kind < 1.5 ? smoothstep(0.12, 0.45, t) : 1.0);   // drops leave the sheet late
  }
  vec3 toEye = cameraPosition - p; float D = length(toEye); toEye /= D;
  float px = 2.0 * D / (projectionMatrix[1][1] * uViewH), w = max(size, px * 0.9); a *= size * size / (w * w) * smoothstep(0.2, 1.4, D);
  vec3 ax = normalize(vel), sd = cross(ax, toEye); float sl = length(sd); sd = sl > 1e-3 ? sd / sl : vec3(1.0, 0.0, 0.0);
  vec3 up = mist > 0.5 ? cross(toEye, sd) : ax;
  float len = mist > 0.5 ? w : w * 1.9;              // nearly round
  vQ = position.xy; vM = mist; vA = clamp(a, 0.0, 1.0); vC = vA > 0.001 ? dropLight(p, toEye) : vec3(0.0);
  vec3 wp = p + up * (position.y * len) + sd * (position.x * w); vY = wp.y - wy;
  gl_Position = vA > 0.001 ? projectionMatrix * viewMatrix * vec4(wp, 1.0) : vec4(2.0, 2.0, 2.0, 1.0);
}`;
const DROP_FRAG = /* glsl */`
varying vec2 vQ; varying vec3 vC; varying float vA, vY, vM;
void main(){
  float r2 = dot(vQ, vQ), a = vA * max(1.0 - r2, 0.0);
  if (vM > 0.5) a *= max(1.0 - r2, 0.0) * smoothstep(0.0, 0.18, vY);
  gl_FragColor = vec4(vC * a, a * 0.8);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export class Fountains {
  // density: amount of loose drops and mist; the veils stay
  constructor(lighting, layout, { density = 1 } = {}) {
    const { fans, falls } = fountainPlan(layout);
    this.object = new THREE.Group(); this.object.name = 'fountains';
    this.uniforms = { ...lighting.uniforms, uTime: { value: 0 }, uViewH: { value: 1080 }, uDay: { value: 1 } };
    const mat = (v, fr) => new THREE.ShaderMaterial({ vertexShader: v, fragmentShader: fr, uniforms: this.uniforms, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
    const drops = mat(DROP_VERT, DROP_FRAG), sheet = mat(SHEET_VERT, SHEET_FRAG(layout));
    const size = (r) => { const t = r.getRenderTarget(); this.uniforms.uViewH.value = t ? t.height : r.getDrawingBufferSize(_v2).y; drops.uniformsNeedUpdate = true; };
    const add = (geo, m, x, y, z, rad) => { geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(x, y, z), rad); const o = new THREE.Mesh(geo, m); o.layers.set(0); o.renderOrder = 5; if (m === drops) { o.onBeforeRender = size; o.userData.mirrorFar = 10; } this.object.add(o); };
    let id = 1;
    const drift = (o, d, kind, n, sphere) => {
      const g = new THREE.InstancedBufferGeometry(); g.instanceCount = n = Math.round(n * density);
      g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
      const O = new Float32Array(n * 4), D = new Float32Array(n * 4), I = new Float32Array(n);
      for (let i = 0; i < n; i++) { O.set([...o, kind], i * 4); D.set(d, i * 4); I[i] = id++; }
      g.setAttribute('aOrg', new THREE.InstancedBufferAttribute(O, 4)); g.setAttribute('aDir', new THREE.InstancedBufferAttribute(D, 4)); g.setAttribute('aId', new THREE.InstancedBufferAttribute(I, 1));
      add(g, drops, ...sphere);
    };
    const curtain = (o, d, kind, nu, nv, layers, sphere) => {
      const p = [], ix = [], O = [], D = [];
      for (const l of layers) { const b = p.length / 3;
        for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { p.push(i / nu * 2 - 1, j / nv, l); O.push(...o, kind); D.push(...d); }
        for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = b + j * (nu + 1) + i; ix.push(a, a + 1, a + nu + 1, a + 1, a + nu + 2, a + nu + 1); } }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('aOrg', new THREE.Float32BufferAttribute(O, 4)); g.setAttribute('aDir', new THREE.Float32BufferAttribute(D, 4)); g.setIndex(ix);
      add(g, sheet, ...sphere);
    };
    for (const a of fans) { const o = [a.x, a.y, a.z], d = [a.side, a.half, a.v0, a.v1], s = [a.x + a.side * 4, 0.5, a.z, 7];
      curtain(o, d, 0, 36, 16, [0.15, 0.5, 0.78, 0.92, 1], s); drift(o, d, 0, 2600, s); drift(o, d, 2, 900, s); drift(o, d, 4, 170, s); }
    for (const a of falls) { const o = [a.x, a.y, a.z], d = [a.w, a.v, a.zl, 0], s = [a.x, 0.3, a.z + 0.4, a.w + 1];
      curtain(o, d, 1, 20, 8, [0, 0.5, 1], s); drift(o, d, 1, 120, s); drift(o, d, 3, 220, s); drift(o, d, 5, 24, s); }
  }
  update(time) { this.uniforms.uTime.value = time % 1000; }
  dispose() { this.object.children.forEach(o => o.geometry.dispose()); new Set(this.object.children.map(o => o.material)).forEach(m => m.dispose()); }
}
const _v2 = new THREE.Vector2();

// ================================================================== lane ropes

// Four ropes along the swim pool: twisted plastic floats, 1.2 m white, 1.2 m green, 1.2 m red, half in the water.
const ROPE_Z = [-5.4, -1.8, 1.8, 5.4], ROPE_X = 24.6, ROPE_SEG = 0.2, ROPE_R = 0.07;
export class LaneRopes {
  constructor(lighting) {
    const nr = 12, nl = 6, pos = [], ix = [], H = ROPE_SEG / 2;
    for (let j = 0; j <= nl; j++) for (let i = 0; i <= nr; i++) {        // three-lobed screw, a third of a turn every 10 cm, so the pieces join up
      const a = i / nr * 2 * Math.PI, x = (j / nl - 0.5) * ROPE_SEG, tw = x / 0.1 * 2 * Math.PI / 3, r = ROPE_R * (0.80 + 0.20 * Math.cos(3 * (a - tw)));
      pos.push(x, Math.cos(a) * r, Math.sin(a) * r);
      if (j < nl && i < nr) { const k = j * (nr + 1) + i; ix.push(k, k + 1, k + nr + 1, k + 1, k + nr + 2, k + nr + 1); }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(ix); g.computeVertexNormals();
    this.time = { value: 0 };
    const mat = patchMaterial(new THREE.MeshStandardMaterial({ roughness: 0.32 }), lighting, { key: 'laneRope', uniforms: { uRopeTime: this.time },
      vertexPars: 'uniform float uRopeTime;\n',
      // riding on the ripples: the ropes wander a little sideways and bob
      vertexMain: `{ float q = vBathPos.x, s = vBathPos.z; float pin = 1.0 - pow(abs(q) / ${f(ROPE_X)}, 6.0);
        vBathPos.y += (0.012 * sin(q * 1.9 + uRopeTime * 1.7 + s * 3.0) + 0.008 * sin(q * 4.7 - uRopeTime * 2.6 + s)) * pin;
        vBathPos.z += (0.055 * sin(q * 0.31 + uRopeTime * 0.23 + s * 2.0) + 0.02 * sin(q * 0.9 - uRopeTime * 0.4)) * pin;
        gl_Position = projectionMatrix * viewMatrix * vec4(vBathPos, 1.0); }`,
      // grooves between the discs are dark and wet
      afterNormal: 'diffuseColor.rgb *= 0.72 + 0.28 * smoothstep(-0.3, 0.6, sin((vBathPos.x * 62.8 / 3.0) * 3.0 + vBathN.z * 2.5));' });
    const n = Math.floor(2 * ROPE_X / ROPE_SEG), m = new THREE.Matrix4(), col = [0xe9e6dc, 0x0d5c3a, 0xb01822].map(c => new THREE.Color(c));
    this.object = new THREE.Group(); this.object.name = 'laneRopes';
    const step = Math.ceil(n / 5);                // five stretches of 10 m, culled one by one
    for (let a = 0; a < n; a += step) {
      const b = Math.min(n, a + step), im = new THREE.InstancedMesh(g, mat, (b - a) * ROPE_Z.length); let k = 0;
      ROPE_Z.forEach((z, r) => { for (let i = a; i < b; i++, k++) {
        im.setMatrixAt(k, m.makeTranslation(-ROPE_X + (i + 0.5) * ROPE_SEG, LAYOUT.water_y + 0.008, z));
        im.setColorAt(k, col[Math.floor((i * ROPE_SEG + r * 0.83 + 1e-3) / 1.2) % 3]); } });
      im.computeBoundingSphere(); im.boundingSphere.radius += 0.15; im.userData.mirrorFar = 20; this.object.add(im);
    }
  }
  update(time) { this.time.value = time % 1000; }
}
