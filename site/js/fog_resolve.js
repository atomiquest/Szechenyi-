// From the raw march of the steam (fog.js) to the steam of every drawn pixel: smooth outlines, no noise, nothing that trails behind.
//
// The march looks along one ray per cell; a cell covers a few drawn pixels. Where a cell holds the edge of an object, the march keeps its sums
// twice: up to the nearest and up to the farthest surface in the cell. Everything here treats these two layers separately:
//   raw[0]  far layer:  rgb = light scattered towards the eye before the farthest surface, a = transmittance up to it
//   raw[1]  near layer: the same before the nearest surface (equal to the far layer where the cell holds no edge)
//   raw[2]  distance of the farthest and of the nearest surface; mean distance of the scattered light in the far and in the near layer
// 1. One pass blurs each layer a little and blends it with its own past, looked up where that steam was in the picture before. Blur and past only
//    use cells whose surface lies at the same distance: the steam behind a statue never gets onto the statue, however fast you turn.
// 2. fogUpsample() then works out, for each drawn pixel, the steam up to that pixel's own distance.
import * as THREE from 'three';

const f = v => { const s = String(v); return /[.e]/.test(s) ? s : s + '.0'; };
export const FOG_FAR = 130;         // metres; everything farther away counts as this far

// What the second texture holds besides the far distance: pairs of shares between 0 and 1, 12 bits each, exact in a 32-bit float.
// The near layer is stored relative to the far one, because it can never be brighter or denser.
const PACK = /* glsl */`
float fogPack(vec2 v){ v = floor(clamp(v, 0.0, 1.0) * 4095.0 + 0.5); return v.x * 4096.0 + v.y; }
vec2 fogUnpack(float v){ float a = floor(v / 4096.0); return vec2(a, v - a * 4096.0) / 4095.0; }
vec4 fogNear(vec4 F, vec4 aux){ vec2 a = fogUnpack(aux.z), b = fogUnpack(aux.w); return vec4(F.rgb * vec3(a, b.x), 1.0 - (1.0 - F.a) * b.y); }
vec3 fogSpan(vec4 aux){ vec2 s = fogUnpack(aux.y); float d = abs(aux.x); return vec3(d, d * s.x * s.x, s.y); }   // far and near distance; centre of the light between them, 0..1
`;

// Some phones cannot draw into 32-bit float textures. There the second texture holds the same bits as whole numbers (FOG_INT).
const BITS = /* glsl */`
#ifdef FOG_INT
#define FOG_AUX highp usampler2D
#define FOG_READ(t, p) uintBitsToFloat(texelFetch(t, p, 0))
#else
#define FOG_AUX sampler2D
#define FOG_READ(t, p) texelFetch(t, p, 0)
#endif
`;
// ---------------------------------------------------------------- final composite
/*
  vec4 fogUpsample(sampler2D fogTex, sampler2D fogAux, float sceneDist, vec2 uv)
    fogTex     Fog.texture     far layer
    fogAux     Fog.auxTexture  x = distance of the farthest surface of the cell, with a minus sign where there is an edge nearby; the rest is packed (PACK)
    sceneDist  distance from the eye to the surface in this drawn pixel, in metres: fogSceneDist(texture(depthTex, uv).x, uv, projectionMatrixInverse)
    uv         0..1 over the picture
  Use: colour = colour * fog.a + fog.rgb
*/
export let FOG_APPLY_GLSL = /* glsl */`
#ifndef BATH_FOG_APPLY
#define BATH_FOG_APPLY
${BITS}${PACK}
float fogSceneDist(float depth, vec2 uv, mat4 projInv){
  vec4 v = projInv * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
  return length(v.xyz / v.w);
}
// The steam of one cell in front of distance d. trust: how well d matches one of the two distances that the cell knows.
vec4 fogCell(vec4 F, vec4 a, float d, out float trust){
  vec3 z = fogSpan(a); float dF = min(z.x, ${f(FOG_FAR)}), dN = min(z.y, dF), rel = min(abs(d - dF), abs(d - dN)) / (d + 0.3);
  trust = 1.0 / (1.0 + 900.0 * rel * rel) + 0.0004;
  vec4 c = F;                              // one way out, at the end (Direct3D's compiler asks for that)
  if (d < dF){
    vec4 N = fogNear(F, a);
    if (d <= dN){                          // evenly filled up to the nearest surface
      float o = 1.0 - N.a, t = pow(clamp(N.a, 1e-4, 1.0), d / max(dN, 0.01));
      c = vec4(N.rgb * (o > 1e-3 ? (1.0 - t) / o : d / max(dN, 0.01)), t);
    } else {
      float s = (d - dN) / max(dF - dN, 0.01); s = s < z.z ? 0.5 * s / z.z : 1.0 - 0.5 * (1.0 - s) / (1.0 - z.z);     // half of the light lies on either side of its centre
      float Tm = clamp(F.a / max(N.a, 1e-4), 1e-4, 1.0), o = 1.0 - Tm, t = pow(Tm, s);
      c = vec4(N.rgb + (F.rgb - N.rgb) * (o > 1e-3 ? (1.0 - t) / o : s), N.a * t);
    }
  }
  return c;
}
vec4 fogUpsample(sampler2D fogTex, FOG_AUX fogAux, float sceneDist, vec2 uv){
  ivec2 size = textureSize(fogTex, 0);
  float d = min(sceneDist, ${f(FOG_FAR)});
  vec4 mid = FOG_READ(fogAux, clamp(ivec2(uv * vec2(size)), ivec2(0), size - 1)), fog = vec4(0.0, 0.0, 0.0, 1.0);
  if (mid.x > 0.0 && abs(min(mid.x, ${f(FOG_FAR)}) - d) < 0.12 * d + 0.05) fog = textureLod(fogTex, uv, 0.0);   // no edge near: one filtered read
  else {
    vec2 p = uv * vec2(size) - 0.5, fr = fract(p);
    ivec2 b = ivec2(floor(p));
    vec4 sum = vec4(0.0);
    float wSum = 0.0;
    for (int k = 0; k < 4; k++){
      ivec2 o = ivec2(k & 1, k >> 1), q = clamp(b + o, ivec2(0), size - 1);
      float trust = 0.0;
      vec4 c = fogCell(texelFetch(fogTex, q, 0), FOG_READ(fogAux, q), d, trust);
      float w = ((o.x == 1 ? fr.x : 1.0 - fr.x) * (o.y == 1 ? fr.y : 1.0 - fr.y) + 0.01) * trust;
      sum += c * w; wSum += w;
    }
    fog = sum / wSum;
  }
  return fog;
}
#endif
`;

// ---------------------------------------------------------------- blur and past
const RESOLVE = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D;
${BITS}
in vec2 vUv;
layout(location = 0) out vec4 outFog;      // far layer
#ifdef FOG_INT
layout(location = 1) out highp uvec4 outBits;
vec4 outAux;
#else
layout(location = 1) out vec4 outAux;      // see fogUpsample()
#endif
layout(location = 2) out vec4 outCount;    // how many pictures went into the far and into the near layer
uniform sampler2D tFar, tNear, tDist, tHist, tHistCount; uniform FOG_AUX tHistAux;
uniform mat4 uProjInv, uCamWorld, uPrevViewProj;
uniform vec3 uEye, uPrevEye, uMove;        // uMove: how far the steam travelled since the last picture
uniform vec2 uSize;
uniform vec4 uKeep;                        // longest memory in pictures; how many cells near and far steam may slide past each other within it; how far the past may differ (deviations), standing and moving
uniform int uMode;                         // 0 = no past (after a cut), 1 = blend
const float FAR = ${f(FOG_FAR)};
${PACK}
// Highlights are compressed while averaging, so that single bright samples do not flicker.
vec4 enc(vec4 c){ return vec4(c.rgb / (1.0 + max(c.r, max(c.g, c.b))), c.a); }
vec4 dec(vec4 c){ return vec4(c.rgb / max(1.0 - max(c.r, max(c.g, c.b)), 0.004), c.a); }
// Which layer of a cell ends at distance d? z: distances of its far and near surface. fit: 1 = that one lies at d, towards 0 = neither does.
bool nearer(vec2 z, float d, out float fit){
  vec2 r = abs(min(z, FAR) - d) / (d + 0.5); bool near = r.y < 0.7 * r.x; float e = near ? r.y : r.x;
  fit = 1.0 / (1.0 + 400.0 * e * e); return near;
}
// Where the steam at distance t on this ray was in the picture before, in cells.
vec2 before(vec3 v, float t, out bool ok){
  vec4 c = uPrevViewProj * vec4(uEye + v * t - uMove, 1.0); vec2 uv = c.xy / max(c.w, 1e-4) * 0.5 + 0.5;
  ok = c.w > 0.0 && uv.x >= 0.0 && uv.y >= 0.0 && uv.x <= 1.0 && uv.y <= 1.0;
  return uv * uSize - 0.5;
}
void recall(ivec2 q, float d, float w, inout vec4 sum, inout float n, inout float all){
  q = clamp(q, ivec2(0), ivec2(uSize) - 1);
  vec4 F = texelFetch(tHist, q, 0), a = FOG_READ(tHistAux, q); vec2 c = texelFetch(tHistCount, q, 0).xy; float fit = 0.0;
  bool near = nearer(fogSpan(a).xy, d, fit); w *= fit;
  sum += enc(near ? fogNear(F, a) : F) * w; n += (near ? c.y : c.x) * w; all += w;
}
// The past of a layer that ends at distance d, g: where. all: how much of it there is (1 = everything), n: how many pictures it holds.
vec4 past(vec2 g, float d, out float n, out float all){
  ivec2 b = ivec2(floor(g)); vec2 r = fract(g); vec4 sum = vec4(0.0); n = 0.0; all = 0.0;
  for (int k = 0; k < 4; k++){ ivec2 o = ivec2(k & 1, k >> 1); recall(b + o, d, (o.x == 1 ? r.x : 1.0 - r.x) * (o.y == 1 ? r.y : 1.0 - r.y), sum, n, all); }
  if (all < 0.15){                         // just uncovered: the steam next to it is a good guess
    sum = vec4(0.0); n = 0.0; all = 0.0;
    for (int k = 0; k < 16; k++){ ivec2 o = ivec2(k & 3, k >> 2) - 1; vec2 e = vec2(o) - r; recall(b + o, d, exp(-0.5 * dot(e, e)), sum, n, all); }
    n *= 0.3;
  }
  float w = max(all, 1e-5); if (all < 0.03) all = 0.0;
  n /= w; return sum / w;
}
// Adds one cell to mean and spread of both layers. a: its distances, shine: weight of its light.
void look(ivec2 q, vec2 z, bool edge, float w, inout vec4 m1, inout vec4 m2, inout float wm, inout vec4 k1, inout vec4 k2, inout float wk, out vec4 a, out float shine){
  q = clamp(q, ivec2(0), ivec2(uSize) - 1); float fit = 0.0;
  a = texelFetch(tDist, q, 0); vec4 f = texelFetch(tFar, q, 0), n = f; if (a.y < 0.98 * a.x) n = texelFetch(tNear, q, 0);
  shine = 1.02 - f.a; f = enc(f); n = enc(n);
  vec4 c = nearer(a.xy, z.x, fit) ? n : f; fit = (fit * fit + 0.003) * w; m1 += c * fit; m2 += c * c * fit; wm += fit;
  if (edge){ c = nearer(a.xy, z.y, fit) ? n : f; fit = (fit * fit + 0.003) * w; k1 += c * fit; k2 += c * c * fit; wk += fit; }
}
// New picture c, its blurred copy m with spread sd, past h of n pictures of which at most keep count.
vec4 blend(vec4 c, vec4 m, vec4 sd, vec4 h, float loose, float keep, inout float n){
  vec4 x = abs(h - m) / (sd * loose + 0.0015); float t = max(max(x.r, x.g), max(x.b, x.a)), k = min(n, keep);
  if (k > 0.0 && t > 1.0){ h = m + (h - m) / t; n *= mix(1.0, 0.5, clamp(t - 1.0, 0.0, 1.0)); k = min(n, keep); }
  c = mix(m, c, 0.6 * smoothstep(3.0, 9.0, k)); n = min(n + 1.0, 64.0);              // little past: the blurred picture; much past: the finer one
  return clamp(k > 0.0 ? mix(c, h, k / (k + 1.0)) : c, 0.0, 1.0);                       // the sharp filter can overshoot: light is never negative, transmittance never above 1
}
void main(){
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec4 F = enc(texelFetch(tFar, px, 0)), N = enc(texelFetch(tNear, px, 0)), D = texelFetch(tDist, px, 0), a = vec4(0.0);
  vec2 z = min(D.xy, FAR); bool edge = z.y < 0.98 * z.x;
  // Mean and spread of the new picture around this cell, for each layer on its own. The march spreads its noise so evenly over neighbouring
  // cells (blue noise) that this small blur already removes most of it.
  vec4 m1 = vec4(0.0), m2 = vec4(0.0), k1 = vec4(0.0), k2 = vec4(0.0); float wm = 0.0, wk = 0.0, lo = z.y, hi = z.x, s = 0.0; vec3 rep = vec3(0.0);
  for (int k = 0; k < 9; k++){
    look(px + ivec2(k % 3 - 1, k / 3 - 1), z, edge, 1.0, m1, m2, wm, k1, k2, wk, a, s);
    lo = min(lo, min(a.y, FAR)); hi = max(hi, min(a.x, FAR)); rep += vec3(a.zw * s, s);
  }
  rep.xy /= rep.z;
  bool calm = hi - lo < 0.25 * z.x + 0.05;

  // Where was this steam in the picture before? When you walk, near steam passes in front of far steam: such a cell has no single past, and
  // its memory gets as short as that asks for.
  float n = 0.0, nN = 0.0, all = 0.0, keep = 0.0, loose = uKeep.w; bool ok = false; vec4 h = vec4(0.0), hN = vec4(0.0); ivec2 was = px; bool still = false;
  if (uMode == 1){
    vec4 vp = uProjInv * vec4(vUv * 2.0 - 1.0, 1.0, 1.0); vec3 v = normalize(mat3(uCamWorld) * (vp.xyz / vp.w));
    bool o1 = false, o2 = false; float t = min(rep.x, z.x); vec2 g = before(v, t, ok);
    vec4 cs = uPrevViewProj * vec4(uEye + v * z.x, 1.0); vec2 gs = (cs.xy / max(cs.w, 1e-4) * 0.5 + 0.5) * uSize - 0.5;       // where this cell's surface was in the picture before
    still = cs.w > 0.0 && length(gs - vec2(px)) < 0.25; was = clamp(ivec2(floor(gs + 0.5)), ivec2(0), ivec2(uSize) - 1);
    keep = min(uKeep.x, uKeep.y / max(length(before(v, 0.6 * t, o1) - before(v, 1.5 * t, o2)), 1e-3));
    loose = mix(uKeep.z, uKeep.w, clamp(length(g - vec2(px)) * 0.4, 0.0, 1.0));
    if (ok) h = past(g, min(length(uEye + v * z.x - uPrevEye), FAR), n, all);
    if (all <= 0.0) n = 0.0;
    if (calm && all > 0.8){                // open ground: a sharper filter (Catmull-Rom), so that turning the head does not smear
      vec2 c = floor(g) + 0.5, t = g + 0.5 - c, t2 = t * t, t3 = t2 * t;
      vec2 w0 = -0.5 * t3 + t2 - 0.5 * t, w3 = 0.5 * (t3 - t2), w2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t, w1 = 1.0 - w0 - w2 - w3, w12 = w1 + w2;
      vec2 e = 1.0 / uSize, p12 = (c + w2 / w12) * e, p0 = (c - 1.0) * e, p3 = (c + 2.0) * e;
      h = enc(textureLod(tHist, p12, 0.0)) * (w12.x * w12.y) + enc(textureLod(tHist, vec2(p12.x, p0.y), 0.0)) * (w12.x * w0.y)
        + enc(textureLod(tHist, vec2(p0.x, p12.y), 0.0)) * (w0.x * w12.y) + enc(textureLod(tHist, vec2(p3.x, p12.y), 0.0)) * (w3.x * w12.y)
        + enc(textureLod(tHist, vec2(p12.x, p3.y), 0.0)) * (w12.x * w3.y);
      h /= w12.x * w12.y + w12.x * (w0.y + w3.y) + w12.y * (w0.x + w3.x);
    }
    if (edge){
      g = before(v, min(rep.y, z.y), ok); all = 0.0;
      if (ok) hN = past(g, min(length(uEye + v * z.y - uPrevEye), FAR), nN, all);
      if (all <= 0.0) nN = 0.0;
    }
  }
  if (min(edge ? min(n, nN) : n, keep) < 3.0) for (int k = 0; k < 12; k++){            // little past: blur wider instead, over a ring two cells away
    ivec2 o = k < 4 ? ivec2(2 * (k & 1), 2 - 2 * (k & 1)) * (k < 2 ? 1 : -1) : ivec2((k & 1) == 0 ? 2 : 1, (k & 1) == 0 ? 1 : 2) * ivec2((k & 2) == 0 ? 1 : -1, k < 8 ? 1 : -1);
    look(px + o, z, edge, 0.6, m1, m2, wm, k1, k2, wk, a, s);
  }
  m1 /= wm; F = dec(blend(F, m1, sqrt(max(m2 / wm - m1 * m1, 0.0)), h, loose, keep, n));
  vec4 part = vec4(1.0); float centre = 0.5;
  if (edge){
    k1 /= wk; N = dec(blend(N, k1, sqrt(max(k2 / wk - k1 * k1, 0.0)), hN, loose, keep, nN));
    part = vec4(N.rgb / max(F.rgb, vec3(1e-6)), (1.0 - N.a) / max(1.0 - F.a, 1e-6));
    const vec3 L = vec3(0.3, 0.6, 0.1); float x = dot(F.rgb, L), y = min(dot(N.rgb, L), 0.98 * x);
    if (x > 1e-4) centre = clamp(((x * rep.x - y * rep.y) / (x - y) - z.y) / max(z.x - z.y, 0.01), 0.03, 0.97);
  } else nN = n;
  // The eye stands still and the far surface of this cell is gone? Then the picture's sub-pixel shift has put a leaf, a bar or an arm over the whole
  // cell for this one picture; the wall behind it is still there, and so is the steam before it. That steam stays as it was (the march did not look
  // at it this time) and what was marched becomes the near layer. Without this the far layer jumps between thick and thin steam from picture to
  // picture along every thin thing, and whatever reads it shimmers (the picture's temporal filter takes the steam's change from it). The count of
  // the kept layer falls slowly: seen again within about a second it lives on, otherwise it is let go.
  if (still){
    vec4 ha = FOG_READ(tHistAux, was); float hz = abs(ha.x), hc = texelFetch(tHistCount, was, 0).x * (1.0 - 0.36 / max(uKeep.x, 4.0));
    if (min(hz, FAR) > 1.05 * z.x + 0.1 && hc >= 1.0){
      vec4 hF = texelFetch(tHist, was, 0), nw = edge ? N : F;
      // What is kept may have been in shadow while the steam before the nearer surface is lit by now. The near layer is stored as a share of the far one and
      // cannot be brighter, so the kept one is raised to it: otherwise the outline of a statue you walk past carries dark scraps for seconds.
      hF = vec4(max(hF.rgb, nw.rgb), min(hF.a, nw.a));
      part = vec4(nw.rgb / max(hF.rgb, vec3(1e-6)), (1.0 - nw.a) / max(1.0 - hF.a, 1e-6)); centre = fogUnpack(ha.y).y;
      D.y = edge ? D.y : D.x; D.x = hz; F = hF; nN = edge ? nN : n; n = hc; calm = false;
    }
  }
  outFog = F; outAux = vec4(calm ? D.x : -D.x, fogPack(vec2(sqrt(D.y / max(D.x, 1e-3)), centre)), fogPack(part.rg), fogPack(part.ba)); outCount = vec4(n, nN, 0.0, 0.0);
#ifdef FOG_INT
  outBits = floatBitsToUint(outAux);
#endif
}
`;
const VERT = /* glsl */`
in vec3 position; out vec2 vUv;
void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

export class FogResolve {
  constructor(renderer) {
    const u = v => ({ value: v }), ints = !!renderer && !renderer.extensions.has('EXT_color_buffer_float'); if (ints && !FOG_APPLY_GLSL.startsWith('#define')) FOG_APPLY_GLSL = '#define FOG_INT\n' + FOG_APPLY_GLSL;
    this.keep = new THREE.Vector4(12, 0.5, 2.6, 1.5);
    this.material = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, name: 'steam resolve', fragmentShader: RESOLVE, defines: ints ? { FOG_INT: 1 } : {}, depthTest: false, depthWrite: false, toneMapped: false, uniforms: {
      tFar: u(null), tNear: u(null), tDist: u(null), tHist: u(null), tHistAux: u(null), tHistCount: u(null), uProjInv: u(new THREE.Matrix4()), uCamWorld: u(new THREE.Matrix4()), uPrevViewProj: u(new THREE.Matrix4()),
      uEye: u(new THREE.Vector3()), uPrevEye: u(new THREE.Vector3()), uMove: u(new THREE.Vector3()), uSize: u(new THREE.Vector2()), uKeep: u(this.keep), uMode: u(0) } });
    const target = tune => { const t = new THREE.WebGLRenderTarget(4, 4, { count: 3, type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }); tune(t.textures); return t; };
    const sharp = t => { t.minFilter = t.magFilter = THREE.NearestFilter; };
    this.raw = target(t => t.forEach(sharp));                                             // the march draws here
    this.hist = [0, 1].map(() => target(t => { sharp(t[1]); sharp(t[2]); t[1].type = ints ? THREE.UnsignedIntType : THREE.FloatType; if (ints) t[1].format = THREE.RGBAIntegerFormat; t[2].format = THREE.RGFormat; }));
    this.cur = 0; this.fresh = true; this.view = new THREE.Matrix4();
  }
  setSize(x, y) { for (const t of [this.raw, ...this.hist]) t.setSize(x, y); this.material.uniforms.uSize.value.set(x, y); this.fresh = true; }
  reset() { this.fresh = true; }                                                           // forget the past after a jump
  get texture() { return this.hist[this.cur].textures[0]; }
  get auxTexture() { return this.hist[this.cur].textures[1]; }
  // draw(material, target) renders one full-screen pass. proj, projInv: projection of the march, without the picture's own subpixel shift.
  render(draw, { proj, projInv, camera, eye, move }) {
    const u = this.material.uniforms, from = this.hist[this.cur], to = this.hist[this.cur ^= 1];
    [u.tFar.value, u.tNear.value, u.tDist.value] = this.raw.textures; [u.tHist.value, u.tHistAux.value, u.tHistCount.value] = from.textures;
    u.uProjInv.value.copy(projInv); u.uCamWorld.value.copy(camera.matrixWorld); u.uEye.value.copy(eye); u.uMove.value.copy(move); u.uPrevViewProj.value.copy(this.view);
    u.uMode.value = this.fresh ? 0 : 1; draw(this.material, to);
    this.view.multiplyMatrices(proj, camera.matrixWorldInverse); u.uPrevEye.value.copy(eye); this.fresh = false;
  }
  dispose() { for (const t of [this.raw, ...this.hist]) t.dispose(); this.material.dispose(); }
}
