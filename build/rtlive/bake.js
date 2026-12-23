// Bakes the lightmaps on the graphics card: what every spot of the walls and the ground receives from lamps, sky, windows, pools and
// from all that is lit itself, traced through the same scene as photo mode. A tool for the makers of the page; visitors never load it.
//
//   const r = await bakeLightmaps(APP, { size: 4096, samples: 384, onProgress: (share, text) => {} });
//   r.ground, r.walls   { size, type, bytes, parts }: a WebP file as base64, cut into pieces of 200000 characters (join them, then decode)
//   r.info              seconds, rays, brightness of the maps in percentiles as light.py prints them
//
// What the maps hold is what build/bake/light.py puts there, so the page needs no change: irradiance / 8, sRGB curve, 8 bit. Left out are
// the direct beams of the six floodlights (the page adds them live, their bounced light is in) and people (they move). The hidden wall
// washers and all lamps come from light.py too: bake_lights_v4.js, written by build/rtlive/lights.py.
//
// Bounces: a ray that meets a wall reads the lightmap of the traced scene there. So the bake runs a few times: quickly at 1024 texels with
// each result handed to the traced scene, and then once more in full.
//
// A map is worked off in tiles, a tile in passes of eight samples per texel, a pass in strips if the card is slow: no draw call should take
// longer than about a tenth of a second. Sample positions move about inside the texels from pass to pass, which smooths the edges of shadows.
import * as THREE from 'three';
import { PLAN } from '../../site/js/layout.js';
import { TRACE_GLSL, RT_MAT } from '../../site/js/rt/trace.glsl.js';
import { texelIndex } from '../../site/js/rt/unpack.js';
import { OCT_GLSL, RT_VERT } from '../../site/js/rt/rays.glsl.js';

const LANES = 8, TILE = 1024, RIM = 20, LM = 1024, PIECE = 200000;      // RIM: texels around a tile that are computed as well, because the filter looks at them. LM: size of the traced scene's own lightmaps
const THIN = ['foliage', 'bark', 'cloth', 'hair', 'skin'].map(k => RT_MAT[k]).filter(v => v !== undefined);      // seen from behind as well

// ------------------------------------------------------------------ shaders
const PREC = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
precision highp usampler2D; precision highp sampler2DArray;
#ifndef PI
#define PI 3.14159265359
#endif
float lum(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float white(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
`;
// The tracer with two small changes: rays pass through everything that is marked (lamps, people), and rtBack tells whether a ray came from inside.
function tracer() {
  const swap = (s, a, b) => { if (s.split(a).length !== 2) throw new Error('bake: trace.glsl.js has changed, "' + a.slice(0, 48) + '" is not there once'); return s.replace(a, () => b); };
  let s = swap(TRACE_GLSL, 'vec3 rtGeoN = vec3(0.0, 1.0, 0.0);', 'vec3 rtGeoN = vec3(0.0, 1.0, 0.0); bool rtBack = false;');
  s = swap(s, 'rtGeoN = back ? -gn : gn;', 'rtGeoN = back ? -gn : gn; rtBack = back;'); s = swap(s, 'h.z < t){ t = h.z;', 'h.z < t && (A.w & 0x40000000u) == 0u){ t = h.z;');
  // Explicit levels: a lookup with implicit derivatives inside a loop makes Direct3D's compiler unroll that loop, with the whole tracer in it.
  return s.replace(/texture\(uShadowAtlas, (vec3\((?:[^()]|\([^()]*\))*\))\)/g, 'textureLod(uShadowAtlas, $1, 0.0)');
}

// Unrolls the building: every texel gets the place in the world it belongs to, with the smooth and the true normal of the surface.
const MAP_VERT = /* glsl */`
in vec3 position; in vec3 normal; in vec2 uv1; uniform mat4 modelMatrix; uniform mat3 uUv; uniform vec3 uTile; out vec3 vP, vN;
void main(){ vP = (modelMatrix * vec4(position, 1.0)).xyz; vN = mat3(modelMatrix) * normal; gl_Position = vec4((uUv * vec3(uv1, 1.0)).xy * uTile.x + uTile.yz, 0.0, 1.0); }`;
const MAP_FRAG = PREC + OCT_GLSL + /* glsl */`
in vec3 vP, vN; layout(location = 0) out vec4 oP; layout(location = 1) out vec4 oN;      // place, size of a texel in metres | smooth normal, true normal
void main(){
  vec3 a = dFdx(vP), b = dFdy(vP), n = normalize(vN), g = cross(a, b); float l = length(g); g = l > 1e-12 ? g / l : n; if (dot(g, n) < 0.0) g = -g; if (dot(g, n) < 0.2) n = g;
  oP = vec4(vP, max(max(length(a), length(b)), 1e-4)); oN = vec4(rlOctEnc(n), rlOctEnc(g)); }`;

const GUIDE = OCT_GLSL + /* glsl */`
uniform sampler2D tPos, tDir;
void frame(vec3 n, out vec3 t, out vec3 b){ float s = n.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), c = n.x * n.y * a; t = vec3(1.0 + s * n.x * n.x * a, s * c, -s * n.x); b = vec3(c, s + n.y * n.y * a, -n.y); }
`;
// The traced building is a little coarser than the drawn one. A short ray straight down finds its surface, so that rays start exactly there.
const SETTLE = /* glsl */`
layout(location = 0) out vec4 oP; layout(location = 1) out vec4 oN; uniform sampler2D tPos0, tDir0;      // 0: the texel's middle, for the rim of a chart where the moved position lies beside it
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); oP = texelFetch(tPos, q, 0); oN = texelFetch(tDir, q, 0); if (oP.w <= 0.0){ oP = texelFetch(tPos0, q, 0); oN = texelFetch(tDir0, q, 0); } if (oP.w <= 0.0) return;
  vec3 g = rlOctDec(oN.zw); float up = 0.045, lift = 0.012; RtHit h; rtBack = false; rtCone = 0.0015;
  if (rtHit(oP.xyz + g * up, -g, 2.0 * up, h) && !rtBack && dot(rtGeoN, g) > 0.5) lift = up - h.t + 0.004;
  oP.xyz += g * lift;
}`;

const bakeFrag = n => /* glsl */`
layout(location = 0) out vec4 oA;         // what the hemisphere sends, as radiance; share of rays that did not start inside something
layout(location = 1) out vec4 oB;         // lamps, direct; square of that brightness
layout(location = 2) out vec4 oC;         // wall washers, direct; square of the brightness of oA and oC together
layout(location = 3) out vec4 oD;         // how closely this place is hemmed in, 0 open .. 1
layout(std140) uniform Lamps { vec4 uL[${n * 4}]; };      // position, type | direction, radius | intensity, its brightness | cosines (none, full), housing, group
uniform sampler2D uBlue; uniform ivec2 uAt, uGroups; uniform int uLanes; uniform float uFirst, uReach; uniform vec3 uSky;    // uAt: corner of the tile. uGroups: first washer, end. uFirst: number of samples so far. uLanes: 8, a uniform so that no compiler unrolls the loops
// Relative intensity of lamp j by distance squared, as shape() in build/bake/lb.cpp. w: direction from here to the lamp.
float shape(int j, vec3 w, float d2){
  float r = uL[j * 4 + 1].w; if (uL[j * 4].w < 0.5) return 1.0 / max(d2, r * r);
  vec4 e = uL[j * 4 + 3]; return smoothstep(e.x, e.y, -dot(w, uL[j * 4 + 1].xyz)) / max(d2, max(0.04, r * r));
}
// What lamp j brings here when nothing stands in between, roughly. Lamps are chosen in proportion to it.
float gain(int j, vec3 p, vec3 n, vec3 g){
  vec3 d = uL[j * 4].xyz - p; float d2 = dot(d, d), D = sqrt(d2), r = uL[j * 4 + 1].w / D + 0.02; vec3 w = d / D; float a = dot(w, n); if (a < -r || dot(w, g) < -r) return 0.0;
  return shape(j, w, d2) * max(a, 0.15) * uL[j * 4 + 2].w;
}
// Eight of the lamps a .. b - 1: evenly spaced places on the running sum of their gains. -> their numbers (-1 none) and gains, the sum
void choose(int a, int b, vec3 p, vec3 n, vec3 g, float v, out vec4 j0, out vec4 j1, out vec4 w0, out vec4 w1, out float sum){
  sum = 0.0; for (int j = a; j < b; j++) sum += gain(j, p, n, g);
  vec4 t0 = (vec4(0.0, 1.0, 2.0, 3.0) + v) * (sum * 0.125), t1 = (vec4(4.0, 5.0, 6.0, 7.0) + v) * (sum * 0.125); j0 = j1 = vec4(-1.0); w0 = w1 = vec4(0.0); float run = 0.0;
  for (int j = a; j < b; j++){
    float w = gain(j, p, n, g); vec4 lo = vec4(run); run += w; vec4 hi = vec4(run), s = step(lo, t0) * (1.0 - step(hi, t0)); j0 = mix(j0, vec4(float(j)), s); w0 = mix(w0, vec4(w), s);
    s = step(lo, t1) * (1.0 - step(hi, t1)); j1 = mix(j1, vec4(float(j)), s); w1 = mix(w1, vec4(w), s);
  }
}
vec3 clean(vec3 c){ return any(greaterThan(floatBitsToUint(c) & uvec3(0x7fffffffu), uvec3(0x7f7fffffu))) ? vec3(0.0) : max(c, 0.0); }
void main(){
  oA = oB = oC = oD = vec4(0.0); ivec2 q = ivec2(gl_FragCoord.xy); vec4 P = texelFetch(tPos, q, 0); if (P.w <= 0.0) return;
  vec4 N = texelFetch(tDir, q, 0); vec3 p = P.xyz, n = rlOctDec(N.xy), g = rlOctDec(N.zw), T, B; frame(n, T, B); ivec2 at = q + uAt;
  vec4 r0 = texelFetch(uBlue, at & 127, 0) + white(vec2(at)) / 256.0, r1 = texelFetch(uBlue, (at + ivec2(67, 29)) & 127, 0) + white(vec2(at) + 0.37) / 256.0;
  vec3 E = vec3(0.0), K = vec3(0.0), S = vec3(0.0); float good = 0.0, near = 0.0; const vec2 R2 = vec2(0.7548776662, 0.5698402910);
  for (int k = 0; k < uLanes; k++){                                        // around: one ray, evenly spread by the cosine
    vec2 u = fract(r0.xy + (uFirst + float(k)) * R2); float a = 2.0 * PI * u.y, r = sqrt(u.x); vec3 d = T * (r * cos(a)) + B * (r * sin(a)) + n * sqrt(1.0 - u.x); float c = dot(d, g); if (c <= 0.0) d = normalize(d - g * (2.0 * c - 0.02));
    RtHit h; rtBack = false; rtCone = 0.15; bool hit = rtHit(p, d, 260.0, h);
    if (hit && rtBack && !(${THIN.map(m => 'h.mat == ' + m).join(' || ')})) continue;      // started inside something: no news
    good += 1.0; E += clean(hit ? rtShade(h, p + d * h.t, d) : rtSky(d) * uSky); if (hit) near += max(1.0 - h.t / uReach, 0.0);
  }
  vec4 a0, a1, b0, b1, v0, v1, w0, w1; float sa, sb;
  choose(0, uGroups.x, p, n, g, fract(r0.z + uFirst * ${(0.6180339887 / LANES).toFixed(12)}), a0, a1, v0, v1, sa); choose(uGroups.x, uGroups.y, p, n, g, fract(r0.w + uFirst * ${(0.6180339887 / LANES).toFixed(12)}), b0, b1, w0, w1, sb);
  for (int k = 0; k < uLanes * 2; k++){                                    // shadow rays to points on the lamps
    int i = k & 7, c = k & 3; bool soft = k > 7; float jf = soft ? (i < 4 ? b0[c] : b1[c]) : (i < 4 ? a0[c] : a1[c]), w = soft ? (i < 4 ? w0[c] : w1[c]) : (i < 4 ? v0[c] : v1[c]); if (jf < 0.0 || w <= 0.0) continue;
    int j = int(jf + 0.5); vec3 d = uL[j * 4].xyz - p, x, y; frame(normalize(d), x, y); vec2 u = fract((soft ? r1.zw : r1.xy) + (uFirst + float(i)) * R2); float r = sqrt(u.x) * uL[j * 4 + 1].w, a = 2.0 * PI * u.y;
    vec3 h = d + x * (r * cos(a)) + y * (r * sin(a)); float e2 = dot(h, h), e = sqrt(e2); h /= e; float cs = dot(h, n); if (cs <= 0.0 || dot(h, g) <= 0.0) continue;
    float f = shape(j, h, e2) * cs, free = e - uL[j * 4 + 3].z; if (f <= 0.0 || (free > 0.01 && rtBlocked(p, h, free))) continue;
    vec3 v = uL[j * 4 + 2].rgb * (f * (soft ? sb : sa) / w); if (soft) S += v; else K += v;
  }
  const float m = ${(1 / LANES).toFixed(6)}; E *= m; K = clean(K * m); S = clean(S * m); float s = lum(E * PI + S), l = lum(K);
  oA = vec4(E, good * m); oB = vec4(K, l * l); oC = vec4(S, s * s); oD = vec4(near * m, 0.0, 0.0, 0.0);
}`;

// The sums become irradiance; next to it how far off its brightness may still be. a = -1: nothing here, or a place inside of something.
const SUM = /* glsl */`
layout(location = 0) out vec4 oA; layout(location = 1) out vec4 oB; uniform sampler2D tA, tB, tC, tD; uniform float uPasses, uContact;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); float k = 1.0 / uPasses; vec4 a = texelFetch(tA, q, 0) * k, b = texelFetch(tB, q, 0) * k, c = texelFetch(tC, q, 0) * k; float n = texelFetch(tD, q, 0).x * k, P = texelFetch(tPos, q, 0).w;
  if (P <= 0.0 || a.a < 0.35){ oA = oB = vec4(0.0, 0.0, 0.0, -1.0); return; }
  float s = lum(a.rgb * PI + c.rgb), l = lum(b.rgb), few = uPasses < 3.5 ? 1.0 : 0.0; vec2 dev = sqrt(max(vec2(c.a - s * s, b.a - l * l), 0.0) / max(uPasses - 1.0, 1.0)); dev = max(dev, 0.25 * few * vec2(s, l));
  float dim = 1.0 - uContact * clamp(n / a.a, 0.0, 1.0); oA = vec4((a.rgb * PI / a.a + c.rgb) * dim, dev.x * dim); oB = vec4(b.rgb, dev.y);
}`;
// Weak filter: only texels on the same plane with the same normal, and only as far as they differ by less than their uncertainty.
const SMOOTH = /* glsl */`
layout(location = 0) out vec4 oA; layout(location = 1) out vec4 oB; uniform sampler2D tA, tB; uniform int uStep; uniform float uKeep;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy), lim = textureSize(tA, 0) - 1; vec4 a = texelFetch(tA, q, 0), b = texelFetch(tB, q, 0), P = texelFetch(tPos, q, 0); oA = a; oB = b; if (a.a < 0.0) return;
  vec3 n = rlOctDec(texelFetch(tDir, q, 0).xy); float la = lum(a.rgb), lb = lum(b.rgb), wa = 1.0, wb = 1.0, ea = a.a * a.a, eb = b.a * b.a, st = float(uStep);
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++){
    if (i == 0 && j == 0) continue; ivec2 t = q + ivec2(i, j) * uStep; if (any(lessThan(t, ivec2(0))) || any(greaterThan(t, lim))) continue;
    vec4 c = texelFetch(tA, t, 0); if (c.a < 0.0) continue; vec4 d = texelFetch(tB, t, 0); vec3 v = texelFetch(tPos, t, 0).xyz - P.xyz; float far = P.w * st;
    float w = (i == 0 || j == 0 ? 0.5 : 0.25) * exp(-abs(dot(v, n)) / (0.25 * far + 0.002)) * (dot(v, v) < 6.0 * far * far + 1e-6 ? 1.0 : 0.0) * pow(max(dot(rlOctDec(texelFetch(tDir, t, 0).xy), n), 0.0), 24.0); if (w < 1e-3) continue;
    float x = w * exp(-abs(lum(c.rgb) - la) / (uKeep * (a.a + c.a) + 1e-4)), y = w * exp(-abs(lum(d.rgb) - lb) / (uKeep * (b.a + d.a) + 1e-4));
    oA.rgb += c.rgb * x; wa += x; ea += c.a * c.a * x * x; oB.rgb += d.rgb * y; wb += y; eb += d.a * d.a * y * y;
  }
  oA = vec4(oA.rgb / wa, sqrt(ea) / wa); oB = vec4(oB.rgb / wb, sqrt(eb) / wb);
}`;
const PLACE = 'layout(location = 0) out vec4 o; uniform sampler2D tA, tB; uniform ivec2 uAt; void main(){ ivec2 q = ivec2(gl_FragCoord.xy) - uAt; vec4 a = texelFetch(tA, q, 0); o = a.a < 0.0 ? vec4(0.0) : vec4(a.rgb + texelFetch(tB, q, 0).rgb, 1.0); }';
// Empty texels take the mean of the nearest full ones, up to four texels away; farther out what the smaller versions of the map hold there.
const WHOLE = /* glsl */`
uniform sampler2D tMap;
vec3 whole(vec2 uv, float lod){
  vec4 x = textureLod(tMap, uv, lod); if (x.a > 0.999) return x.rgb;
  if (lod < 0.5){ ivec2 q = ivec2(uv * vec2(textureSize(tMap, 0))), lim = textureSize(tMap, 0) - 1; for (int r = 1; r <= 4; r++){ vec4 s = vec4(0.0);
    for (int j = -r; j <= r; j++) for (int i = -r; i <= r; i++){ if (max(abs(i), abs(j)) != r) continue; s += texelFetch(tMap, clamp(q + ivec2(i, j), ivec2(0), lim), 0); } if (s.a > 0.5) return s.rgb / s.a; } }
  for (int i = 0; i < 13; i++){ x = textureLod(tMap, uv, lod + float(i)); if (x.a > 0.02) return x.rgb / x.a; }
  return vec3(0.3, 0.28, 0.25);
}
`;
const COPY = WHOLE + 'layout(location = 0) out vec4 o; uniform float uLod; uniform vec2 uSize; void main(){ o = vec4(whole(gl_FragCoord.xy / uSize, uLod), 1.0); }';
const CODE = WHOLE + /* glsl */`
layout(location = 0) out vec4 o; uniform float uScale; uniform vec2 uSize;
void main(){ vec3 c = clamp(whole(gl_FragCoord.xy / uSize, 0.0) / uScale, 0.0, 1.0); c = mix(12.92 * c, 1.055 * pow(max(c, 1e-6), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); o = vec4(floor(c * 255.0 + white(gl_FragCoord.xy)) / 255.0 + 0.0002, 1.0); }`;

// ------------------------------------------------------------------ the bake
const tick = () => new Promise(f => { const c = new MessageChannel(); c.port1.onmessage = () => { c.port1.close(); f(); }; c.port2.postMessage(0); });      // not slowed down in a background tab
const pause = ms => new Promise(f => setTimeout(f, ms));

// size: texels along one side. samples: rays per texel to everything around, as many again to lamps and to wall washers. quick: runs before
// the full one, one bounce of light each. fresh: start without the old maps, which may belong to another version of the model. contact: how much contact shadows are stressed ({ ground, walls }, 0 = what is physically there; default as light.py).
// keep: strength of the filter. show: put the new maps into the running page. quality: of the WebP files, 1 = lossless. tile, pick(name, x, y): for
// tests, size of the tiles and which of them the full run shall do; moves: positions inside a texel; look(targets, name, x, y, passes): sees the sums.
export async function bakeLightmaps(APP, { size = 4096, samples = 384, quick = 4, fresh = true, contact = null, keep = 1.5, show = true, quality = 0.92, only = ['ground', 'walls'], tile = TILE, pick = null, moves = 16, look = null, onProgress = null } = {}) {
  const { world, layout } = APP, say = (s, t) => onProgress?.(s, t), start = performance.now();
  if (!APP.rt) { say(0, 'loading the traced courtyard'); await APP.setRays?.('full'); if (!APP.rt) throw new Error('bake: ray tracing is not available'); }
  if (layout.files?.fine) for (let i = 0; !globalThis.SHARP; i++) { if (i > 900) throw new Error('bake: the fine ornaments have not arrived'); say(0, 'waiting for the fine ornaments'); await pause(100); }
  while (APP.loader?.sharpen?.(APP.renderer)) await tick();      // pictures that still wait for their place, the old lightmaps may be among them
  const L = (await import(`./bake_lights_v${PLAN}.js`)).default, b = new LightBake(APP, L), out = {}; b.contact = contact || L.contact; b.keep = keep; if (fresh) APP.rt.rtScene.uniforms.uRtLmScale.value = 0; b.side = tile; b.moves = moves;
  try {
    await b.prepare(); const small = Math.min(size, LM), few = Math.max(LANES, Math.min(samples, 64)), work = [...Array(quick).fill([small, few]), [size, samples]], cost = ([s, n]) => s * s * n, all = work.reduce((a, w) => a + cost(w), 0) * 2; let done = 0;
    for (const [i, w] of work.entries()) {
      const last = i === work.length - 1, next = b.lightArray(); b.pick = last ? pick : null; b.look = last ? look : null;
      for (const [layer, name] of ['ground', 'walls'].entries()) {
        const half = cost(w), map = await b.map(name, w[0], w[1], share => { const s = (done + half * share) / all, t = (performance.now() - start) / 1000; say(s, `${last ? 'full' : 'quick'} run, ${name}, ${Math.round(share * 100)} %, ${Math.round(t)} s so far` + (s > 0.05 ? `, about ${Math.round(t / s - t)} s to go` : '')); }); done += half;
        await b.copy(map, next, layer, w[0]); if (last && only.includes(name)) out[name] = await b.encode(map, w[0], name, quality, show); map.dispose();
      }
      b.hand(next);
    }
    b.done = true; out.info = { plan: PLAN, size, samples, seconds: Math.round((performance.now() - start) / 1000), rays: b.rays, lamps: L.lights.length, contact: b.contact, ...b.info }; return out;
  } finally { b.dispose(show); }
}

class LightBake {
  constructor(APP, L) {
    const { renderer: r, lighting, world, rt } = APP; Object.assign(this, { APP, r, gl: r.getContext(), L, rts: rt.rtScene, lighting, world, rays: 0, info: {}, rate: {}, queue: [], own: [], last: 0 });
    if (!r.extensions.has('EXT_color_buffer_float')) throw new Error('bake: this card cannot draw into float textures'); this.sum = r.extensions.has('EXT_float_blend') ? THREE.FloatType : THREE.HalfFloatType;
    this.before = [rt.rtScene.uniforms.uRtLight.value, rt.rtScene.uniforms.uRtLmScale.value]; const n = L.lights.length, V4 = (...a) => new THREE.Vector4(...a), order = L.lights.map((q, i) => i).sort((a, b) => (L.lights[a][15] > 0) - (L.lights[b][15] > 0)), rows = [];      // lamps first, then washers
    for (const i of order) { const [type, x, y, z, dx, dy, dz, c0, c1, R, G, B, rad, near, , group] = L.lights[i], m = L.mix[group], c = [R * m[0], G * m[1], B * m[2]]; rows.push(V4(x, y, z, type), V4(dx, dy, dz, rad), V4(...c, 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]), V4(c0, c1, near, group)); }
    const lamps = new THREE.UniformsGroup(); lamps.setName('Lamps'); lamps.add(rows.map(v => new THREE.Uniform(v))); this.lamps = lamps;
    const own = { ...rt.rtScene.uniforms, uRtScene: { value: this.scene = marked(rt.rtScene) } }, u = v => ({ value: v }), trace = tracer(), I2 = () => new THREE.Vector2(), guide = { tPos: u(null), tDir: u(null) }, all = { ...lighting.uniforms, ...own, ...guide };
    const pass = (fs, uniforms, add) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: RT_VERT, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false, toneMapped: false, ...(add ? { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor } : { blending: THREE.NoBlending }) });
    const sky = L.mix[L.groups.indexOf('sky')] || [1, 1, 1], ab = { tA: u(null), tB: u(null) };
    this.m = {
      map: new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: MAP_VERT, fragmentShader: MAP_FRAG, uniforms: { uTile: u(new THREE.Vector3()), uUv: u(new THREE.Matrix3()) }, side: THREE.DoubleSide, depthTest: false, depthWrite: false, toneMapped: false, blending: THREE.NoBlending }),
      settle: pass(PREC + trace + GUIDE + SETTLE, { ...all, tPos0: u(null), tDir0: u(null) }),
      bake: pass(PREC + trace + GUIDE + bakeFrag(n), { ...all, uBlue: u(rt.rays.uBlue.value), uAt: u(I2()), uGroups: u(new THREE.Vector2(order.filter(i => !L.lights[i][15]).length, n)), uLanes: u(LANES), uFirst: u(0), uReach: u(L.reach), uSky: u(new THREE.Vector3(...sky)) }, true),
      sum: pass(PREC + GUIDE + SUM, { ...guide, ...ab, tC: u(null), tD: u(null), uPasses: u(1), uContact: u(0) }), smooth: pass(PREC + GUIDE + SMOOTH, { ...guide, ...ab, uStep: u(1), uKeep: u(1) }),
      place: pass(PREC + PLACE, { ...ab, uAt: u(I2()) }), copy: pass(PREC + COPY, { tMap: u(null), uLod: u(0), uSize: u(I2()) }), code: pass(PREC + CODE, { tMap: u(null), uScale: u(L.scale), uSize: u(I2()) }),
    };
    this.m.bake.uniformsGroups = [lamps];
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)); this.tri = new THREE.Mesh(g, this.m.sum); this.tri.frustumCulled = false; this.fs = new THREE.Scene(); this.fs.add(this.tri); this.cam = new THREE.Camera();
    // which meshes belong to which map: the one their material reads
    this.maps = { ground: world.material('cobble', 'ground').lightMap, walls: world.material('plaster_yellow', 'walls').lightMap }; this.sheets = {};
    for (const [k, t] of Object.entries(this.maps)) {
      const sc = this.sheets[k] = new THREE.Scene(); sc.matrixWorldAutoUpdate = false; if (!t) throw new Error('bake: no lightmap on ' + k); if (t.matrixAutoUpdate) t.updateMatrix();
      world.root.traverse(o => { if (!o.isMesh || !o.userData.arch || o.material.lightMap !== t || !o.geometry.attributes.uv1) return; const q = new THREE.Mesh(o.geometry, this.m.map); q.matrixAutoUpdate = false; q.matrixWorld.copy(o.matrixWorld); q.frustumCulled = false; q.userData.box = extent(o.geometry); sc.add(q); });
      this.info[k + 'Meshes'] = sc.children.length;
    }
  }

  // Compiles in the background; the drivers of Windows take several seconds for the tracer.
  async prepare() {
    const r = this.r, wait = [], back = r.getRenderTarget(), t = this.targets(8); try { for (const [k, m] of Object.entries(this.m)) { if (k === 'map') { r.setRenderTarget(t.mid); r.compile(this.sheets.ground, this.cam); } else { this.tri.material = m; r.setRenderTarget(k === 'bake' ? t.sums : k === 'settle' ? t.at : t.x); r.compile(this.fs, this.cam); } wait.push(...(r.properties.get(m).programs?.values() || [])); } } finally { r.setRenderTarget(back); }
    while (wait.some(p => !p.isReady())) await pause(40);
    const gl = this.gl; for (const p of wait) if (!gl.getProgramParameter(p.program, gl.LINK_STATUS)) throw new Error('bake: ' + String(gl.getProgramInfoLog(p.program)).slice(0, 600)); this.free(t);
  }
  targets(w) {
    const t = (types, filter = THREE.NearestFilter) => { const q = new THREE.WebGLRenderTarget(w, w, { count: types.length, type: types[0], format: THREE.RGBAFormat, minFilter: filter, magFilter: filter, depthBuffer: false, generateMipmaps: false }); types.forEach((k, i) => { q.textures[i].type = k; }); return q; }, F = THREE.FloatType, H = THREE.HalfFloatType;
    return { w, mid: t([F, H]), moved: t([F, H]), at: t([F, H]), sums: t([this.sum, this.sum, this.sum, this.sum]), x: t([F, F]), y: t([F, F]) };
  }
  free(t) { for (const q of Object.values(t)) q.dispose?.(); }

  // ---- drawing. Whatever the page itself does between two pieces of work finds its settings unchanged.
  draw(m, target, { clear = false, layer = 0, box = null } = {}) {
    const r = this.r, back = r.getRenderTarget(), auto = r.autoClear; r.autoClear = false; target.scissorTest = !!box; if (box) target.scissor.set(...box); r.setRenderTarget(target, layer);
    if (clear) { const c = r.getClearColor(new THREE.Color()), a = r.getClearAlpha(); r.setClearColor(0, 0); r.clear(true, false, false); r.setClearColor(c, a); }
    if (m) { this.tri.material = m; r.render(this.fs, this.cam); } target.scissorTest = false; r.setRenderTarget(back); r.autoClear = auto;
  }
  // Works a pass off in strips of about 80 ms each. rate: texels per millisecond, measured on this card, separately for every kind of pass.
  async strips(m, target, w, h = w, x = 0, y = 0) {
    const k = Object.keys(this.m).find(q => this.m[q] === m); this.rate[k] ??= 250;
    for (let a = 0; a < h;) { const n = Math.min(h - a, Math.max(2, Math.floor(80 * this.rate[k] / w))); this.draw(m, target, { box: [x, y + a, w, n] }); a += n; this.mark(k, n * w); await this.settle(1); }
  }
  mark(k, px) { const gl = this.gl; this.queue.push({ k, px, s: gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0), t: performance.now() }); gl.flush(); }
  async settle(left) {
    const gl = this.gl; while (this.queue.length > left) { const q = this.queue.shift(); while (gl.getSyncParameter(q.s, gl.SYNC_STATUS) !== gl.SIGNALED) await tick(); gl.deleteSync(q.s); const t = performance.now(), v = q.px / Math.max(t - Math.max(q.t, this.last), 0.3); this.last = t; this.rate[q.k] = Math.min(this.rate[q.k] * 4, 0.5 * this.rate[q.k] + 0.5 * Math.min(v, this.rate[q.k] * 16)); }
  }

  // ---- one map
  async map(name, size, samples, progress) {
    const side = this.side, tiles = Math.ceil(size / side), rim = tiles > 1 ? RIM : 0, w = Math.min(side, size) + 2 * rim, passes = Math.max(1, Math.round(samples / LANES)), T = this.targets(w), m = this.m;
    const map = new THREE.WebGLRenderTarget(size, size, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearMipmapNearestFilter, magFilter: THREE.LinearFilter, depthBuffer: false, generateMipmaps: true }); this.draw(null, map, { clear: true });
    this.lighting.setVisitor?.(this.APP.camera.position, 0, { visible: false }); m.map.uniforms.uUv.value.copy(this.maps[name].matrix); m.sum.uniforms.uContact.value = this.contact[name] ?? 0; m.sum.uniforms.uPasses.value = passes; m.smooth.uniforms.uKeep.value = this.keep;
    try { for (let k = 0; k < tiles * tiles; k++) { const x = (k % tiles) * side, y = Math.floor(k / tiles) * side; if (!this.pick || this.pick(name, x, y)) await this.tile(T, name, map, size, x, y, rim, passes, s => progress((k + s) / (tiles * tiles))); progress((k + 1) / (tiles * tiles)); } await this.settle(0); } catch (e) { map.dispose(); throw e; } finally { this.free(T); }
    return map;
  }
  async tile(T, name, map, size, x, y, rim, passes, progress) {
    const sheet = this.sheets[name];
    const w = T.w, m = this.m, x0 = x - rim, y0 = y - rim; let some = 0; for (const o of sheet.children) { const b = o.userData.box; o.visible = b[0] * size < x0 + w + 2 && b[2] * size > x0 - 2 && b[1] * size < y0 + w + 2 && b[3] * size > y0 - 2; if (o.visible) some++; } if (!some) return;
    // Middle of every texel. Texels at the rim of a chart whose middle lies outside take the nearest place inside: drawn shifted, near shifts last.
    this.draw(null, T.mid, { clear: true }); for (const far of [1, 0.5]) for (let i = 0; i < 8; i++) this.unroll(sheet, T.mid, size, x0, y0, far * Math.cos(i * Math.PI / 4), far * Math.sin(i * Math.PI / 4)); this.unroll(sheet, T.mid, size, x0, y0, 0, 0);
    const bind = (q, t, ...n) => n.forEach((k, i) => { q.uniforms[k].value = t.textures[i]; }), moves = Math.min(this.moves, passes), b = m.bake.uniforms; this.draw(null, T.sums, { clear: true }); b.uAt.value.set(x0, y0);
    for (let v = 0, n = 0; v < moves; v++) {
      this.draw(null, T.moved, { clear: true }); this.unroll(sheet, T.moved, size, x0, y0, (0.5 + v * 0.7548776662) % 1 - 0.5, (0.5 + v * 0.5698402910) % 1 - 0.5);
      bind(m.settle, T.moved, 'tPos', 'tDir'); bind(m.settle, T.mid, 'tPos0', 'tDir0'); await this.strips(m.settle, T.at, w); bind(m.bake, T.at, 'tPos', 'tDir');
      for (const end = Math.round((v + 1) * passes / moves); n < end; n++) { b.uFirst.value = n * LANES; await this.strips(m.bake, T.sums, w); this.rays += w * w * LANES * 3; progress((n + 1) / passes); }
    }
    for (const q of [m.sum, m.smooth]) bind(q, T.mid, 'tPos', 'tDir'); bind(m.sum, T.sums, 'tA', 'tB', 'tC', 'tD'); await this.strips(m.sum, T.x, w); let a = T.x, c = T.y; if (this.look) { await this.settle(0); this.look(T, name, x, y, passes); }
    if (this.keep > 0) for (const s of [1, 2, 4]) { bind(m.smooth, a, 'tA', 'tB'); m.smooth.uniforms.uStep.value = s; await this.strips(m.smooth, c, w); [a, c] = [c, a]; }
    bind(m.place, a, 'tA', 'tB'); m.place.uniforms.uAt.value.set(x0, y0); this.draw(m.place, map, { box: [x, y, Math.min(this.side, size), Math.min(this.side, size)] });
  }
  unroll(sheet, target, size, x0, y0, dx, dy) {
    const r = this.r, w = target.width, back = r.getRenderTarget(), auto = r.autoClear; this.m.map.uniforms.uTile.value.set(2 * size / w, 2 * (dx - x0) / w - 1, 2 * (dy - y0) / w - 1); r.autoClear = false; r.setRenderTarget(target); r.render(sheet, this.cam); r.setRenderTarget(back); r.autoClear = auto;
  }

  // ---- results
  lightArray() { const t = new THREE.WebGLArrayRenderTarget(LM, LM, 2, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }); this.own.push(t); return t; }
  async copy(map, target, layer, size) { const u = this.m.copy.uniforms; u.tMap.value = map.texture; u.uLod.value = Math.max(0, Math.log2(size / LM)); u.uSize.value.set(LM, LM); this.draw(this.m.copy, target, { layer }); this.mark('copy', LM * LM); this.rate.copy ??= 250; await this.settle(0); }
  // From now on rays see this light on walls and ground, in real time and photo mode as well.
  hand(t) { const u = this.rts.uniforms; u.uRtLight.value = t.texture; u.uRtLmScale.value = 1; for (const q of this.own) if (q !== t) q.dispose(); this.own = [t]; }
  async encode(map, size, name, quality, show) {
    const r = this.r, u = this.m.code.uniforms, t = new THREE.WebGLRenderTarget(size, size, { type: THREE.UnsignedByteType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), data = new Uint8ClampedArray(size * size * 4);
    u.tMap.value = map.texture; u.uSize.value.set(size, size); await this.strips(this.m.code, t, size); await this.settle(0); for (let y = 0; y < size; y += 512) { const h = Math.min(512, size - y); r.readRenderTargetPixels(t, 0, y, size, h, new Uint8Array(data.buffer, y * size * 4, h * size * 4)); await tick(); } t.dispose();
    this.info[name] = levels(data, this.L.scale); if (show) { const q = this.maps[name]; q.dispose(); q.image = { data: new Uint8Array(data.buffer), width: size, height: size }; q.isDataTexture = true; q.needsUpdate = true; }
    const c = globalThis.OffscreenCanvas ? new OffscreenCanvas(size, size) : Object.assign(document.createElement('canvas'), { width: size, height: size }); c.getContext('2d').putImageData(new ImageData(data, size, size), 0, 0); const type = 'image/webp', blob = c.convertToBlob ? await c.convertToBlob({ type, quality }) : await new Promise(f => c.toBlob(f, type, quality)); c.width = c.height = 1;
    return { size, type: blob.type, bytes: blob.size, parts: await pieces(blob) };
  }
  dispose(show) {
    if (!show || !this.done) { const u = this.rts.uniforms; [u.uRtLight.value, u.uRtLmScale.value] = this.before; for (const q of this.own) q.dispose(); } else for (const q of this.own) this.rts._own?.push(q);      // it goes with the traced scene
    for (const m of Object.values(this.m)) m.dispose(); this.lamps.dispose(); this.scene.dispose(); this.tri.geometry.dispose(); this.APP.post?.touch?.();
  }
}

// The traced scene once more, with people and lamps marked so that rays pass through them.
function marked(rts) {
  const t = rts.uniforms.uRtScene.value, { data, width, height } = t.image, d = data.slice(), a = rts.uniforms.uRtAt.value, at = i => texelIndex(i) * 4, gone = new Set(['lampGlobe', 'floodLens', 'fairy', 'skin', 'hair'].map(k => RT_MAT[k]));
  for (let i = 0, n = rts.info.triangles; i < n; i++) { const v = d[at(a.y + (i >> 1)) + (i & 1) * 2] & 2097151, m = d[at(a.z + (v >> 1)) + (v & 1) * 2 + 1] >>> 16; if (gone.has(m)) d[at(a.x + i) + 3] |= 1 << 30; }
  const q = new THREE.DataTexture(d, width, height, t.format, t.type); q.internalFormat = t.internalFormat; q.minFilter = q.magFilter = THREE.NearestFilter; q.generateMipmaps = false; q.unpackAlignment = 4; q.needsUpdate = true; return q;
}
function extent(g) {      // of the lightmap coordinates that a mesh really uses
  const u = g.attributes.uv1, ix = g.index?.array, n = ix ? ix.length : u.count, b = [1, 1, 0, 0];
  for (let i = 0; i < n; i++) { const k = ix ? ix[i] : i, x = u.getX(k), y = u.getY(k); if (x < b[0]) b[0] = x; if (y < b[1]) b[1] = y; if (x > b[2]) b[2] = x; if (y > b[3]) b[3] = y; } return b;
}
function levels(d, scale) {      // irradiance (strongest channel) that 50, 90, 99 and 99.9 % of the texels stay below
  const h = new Uint32Array(256), n = d.length / 4; for (let i = 0; i < d.length; i += 4) h[Math.max(d[i], d[i + 1], d[i + 2])]++;
  return [50, 90, 99, 99.9].map(p => { let s = 0, i = 0; while (i < 255 && (s += h[i]) < n * p / 100) i++; const c = i / 255; return +(scale * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)).toFixed(2); });
}
async function pieces(blob) {
  const b = new Uint8Array(await blob.arrayBuffer()); let s = ''; if (b.toBase64) s = b.toBase64(); else for (let i = 0; i < b.length; i += 24576) s += btoa(String.fromCharCode(...b.subarray(i, i + 24576)));
  return Array.from({ length: Math.ceil(s.length / PIECE) }, (_, i) => s.slice(i * PIECE, (i + 1) * PIECE));
}
