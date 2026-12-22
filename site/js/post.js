// Camera and darkroom: fog composite, bloom, eased auto exposure, film tone curve, grade, grain, lens.
// Everything before the last pass is linear HDR; the last pass writes display-encoded sRGB to the canvas.
import * as THREE from 'three';

const VERT = /* glsl */`
varying vec2 vUv;
void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const DEPTH = /* glsl */`
uniform highp sampler2D tDepth;
uniform vec2 uNearFar;
float viewZ(vec2 uv){ float z = textureLod(tDepth, uv, 0.0).r * 2.0 - 1.0; return 2.0 * uNearFar.x * uNearFar.y / (uNearFar.y + uNearFar.x - z * (uNearFar.y - uNearFar.x)); }
`;

// Used when no fog GLSL is passed in. Fog texel: rgb = light scattered towards the eye, a = transmittance.
const FOG_FALLBACK = /* glsl */`
vec3 applyFog(vec3 color, sampler2D fogTex, highp sampler2D depthTex, vec2 uv){
  vec2 size = vec2(textureSize(fogTex, 0)), st = uv * size - 0.5, b = floor(st), f = st - b;
  float z = viewZ(uv), wsum = 0.0; vec4 sum = vec4(0.0);
  for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++){
    vec2 p = (b + vec2(i, j) + 0.5) / size;
    float dz = (viewZ(p) - z) / z;
    float w = (i == 0 ? 1.0 - f.x : f.x) * (j == 0 ? 1.0 - f.y : f.y) * (0.002 + 1.0 / (1.0 + dz * dz * 900.0)) + 1e-5;
    sum += textureLod(fogTex, p, 0.0) * w; wsum += w;
  }
  sum /= wsum;
  return color * sum.a + sum.rgb;
}
`;

const COMPOSITE = (fogGLSL, call) => /* glsl */`
precision highp float; precision highp sampler3D;
varying vec2 vUv;
uniform sampler2D tScene; uniform sampler2D tFog; uniform sampler2D tFogAux; uniform float uTime; uniform mat4 uProjInv;
${DEPTH}
${fogGLSL}
// A single NaN would bloom over the whole frame and stay in the exposure for good. Tested on the bits: compilers with fast maths
// (Metal, some mobile drivers) drop comparisons that only a NaN can fail, and min() may turn it into the brightest allowed value.
bool bad(vec3 c){ return any(greaterThan(floatBitsToUint(c) & uvec3(0x7fffffffu), uvec3(0x7f800000u))); }
void main(){
  vec3 c = textureLod(tScene, vUv, 0.0).rgb;
  if (bad(c)) c = vec3(0.0);
  c = min(c, vec3(400.0));
  ${call}
  if (bad(c)) c = vec3(0.0);
  gl_FragColor = vec4(clamp(c, 0.0, 2000.0), 1.0);
}`;

// Jimenez 13-tap downsample. The first level weights each 2x2 block by 1/(1+luma) so that sparks do not flicker.
const DOWN = /* glsl */`
varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uTexel;
vec3 S(float x, float y){ return textureLod(tSrc, vUv + uTexel * vec2(x, y), 0.0).rgb; }
float W(vec3 c){ return 1.0 / (1.0 + dot(c, vec3(0.2126, 0.7152, 0.0722)) * KARIS); }
void main(){
  vec3 a = S(-2., 2.), b = S(0., 2.), c = S(2., 2.), d = S(-2., 0.), e = S(0., 0.), f = S(2., 0.), g = S(-2.,-2.), h = S(0.,-2.), i = S(2.,-2.);
  vec3 j = S(-1., 1.), k = S(1., 1.), l = S(-1.,-1.), m = S(1.,-1.);
  vec3 q0 = (j + k + l + m) * 0.25, q1 = (a + b + d + e) * 0.25, q2 = (b + c + e + f) * 0.25, q3 = (d + e + g + h) * 0.25, q4 = (e + f + h + i) * 0.25;
  float w0 = 0.5 * W(q0), w1 = 0.125 * W(q1), w2 = 0.125 * W(q2), w3 = 0.125 * W(q3), w4 = 0.125 * W(q4);
  gl_FragColor = vec4((q0 * w0 + q1 * w1 + q2 * w2 + q3 * w3 + q4 * w4) / (w0 + w1 + w2 + w3 + w4), 1.0);
}`;

const UP = /* glsl */`
varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uTexel; uniform float uMix;
void main(){
  vec4 d = uTexel.xyxy * vec4(1.0, 1.0, -1.0, 0.0);
  vec3 s = textureLod(tSrc, vUv - d.xy, 0.0).rgb + textureLod(tSrc, vUv - d.wy, 0.0).rgb * 2.0 + textureLod(tSrc, vUv - d.zy, 0.0).rgb
    + (textureLod(tSrc, vUv + d.zw, 0.0).rgb + textureLod(tSrc, vUv + d.xw, 0.0).rgb) * 2.0 + textureLod(tSrc, vUv, 0.0).rgb * 4.0
    + textureLod(tSrc, vUv + d.zy, 0.0).rgb + textureLod(tSrc, vUv + d.wy, 0.0).rgb * 2.0 + textureLod(tSrc, vUv + d.xy, 0.0).rgb;
  gl_FragColor = vec4(s / 16.0, uMix);                      // blended: mix(finer mip, wider blur, uMix), so energy is kept
}`;

// 1x1 target: r = adapted log2 luminance, g = log2 focus distance.
const ADAPT = /* glsl */`
varying vec2 vUv; uniform sampler2D tSrc; uniform sampler2D tPrev; uniform vec2 uRate; ${DEPTH}
void main(){
  float s = 0.0, w = 0.0;
  for (int y = 0; y < 9; y++) for (int x = 0; x < 13; x++){
    vec2 p = (vec2(x, y) + 0.5) / vec2(13.0, 9.0), q = p - vec2(0.5, 0.46);
    float k = exp(-dot(q, q) * 3.2);
    s += k * clamp(log2(dot(textureLod(tSrc, p, 0.0).rgb, vec3(0.2126, 0.7152, 0.0722)) + 1e-4), -9.0, 3.0); w += k;
  }
  float z = 400.0;
  for (int i = 0; i < 5; i++){ float a = float(i) * 1.2566; z = min(z, viewZ(vec2(0.5) + (i == 0 ? vec2(0.0) : 0.025 * vec2(cos(a), sin(a))))); }
  vec2 now = vec2(s / w, log2(clamp(z, 0.6, 120.0)));
  gl_FragColor = vec4(mix(texelFetch(tPrev, ivec2(0), 0).rg, now, uRate), 0.0, 1.0);
}`;

// Optional shallow focus: golden-angle gather, focus follows whatever is in the middle of the frame.
const DOF = /* glsl */`
varying vec2 vUv; uniform sampler2D tSrc; uniform sampler2D tAdapt; uniform vec2 uTexel; uniform float uAperture; ${DEPTH}
float coc(float z, float f){ return clamp(abs(z - f) / z * uAperture / f, 0.0, 1.0); }
void main(){
  float f = exp2(texelFetch(tAdapt, ivec2(0), 0).g), z = viewZ(vUv), c0 = coc(z, f), R = 11.0;
  vec3 s = textureLod(tSrc, vUv, 0.0).rgb; float w = 1.0;
  for (int i = 1; i < 34; i++){
    float r = sqrt(float(i) / 34.0) * R, a = float(i) * 2.39996;
    vec2 p = vUv + vec2(cos(a), sin(a)) * r * uTexel;
    float zi = viewZ(p), ci = coc(zi, f) * R; if (zi > z) ci = min(ci, c0 * R * 2.0);
    float k = smoothstep(r - 0.75, r + 0.75, ci);
    s += mix(s / w, textureLod(tSrc, p, 0.0).rgb, k); w += 1.0;
  }
  gl_FragColor = vec4(s / w, 1.0);
}`;

const FINAL_VERT = /* glsl */`
varying vec2 vUv; varying float vExp;
uniform sampler2D tAdapt; uniform float uExposure, uAuto; uniform vec2 uKey;
void main(){
  vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0);
  // uKey: stops, share of adaptation. The eye adapts only part of the way, so dark corners stay darker than bright ones.
  float ev = -3.3 - texelFetch(tAdapt, ivec2(0), 0).r;
  vExp = uExposure * exp2(uKey.x + clamp(ev * uKey.y * (ev < 0.0 ? 1.25 : 1.0), -2.4, 1.8) * uAuto);
}`;

const FINAL = /* glsl */`
varying vec2 vUv; varying float vExp;
uniform sampler2D tHdr, tBloom, tNoise;
uniform vec2 uTexel, uRes, uNoiseSize; uniform vec4 uNoiseOff;
uniform float uBloom, uVignette, uGrain, uCA, uWet, uSharp, uTime, uGrainScale; uniform vec2 uTone;

vec3 hdr(vec2 p){ return textureLod(tHdr, p, 0.0).rgb; }
float luma(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float pluma(vec3 c){ float l = luma(c) * vExp; return sqrt(l / (1.0 + l)); }
vec3 soft(vec2 p){ vec3 c = hdr(p); return c / (1.0 + luma(c) * vExp); }       // averages well across lamp edges
float h11(float n){ return fract(sin(n) * 43758.5453); }
vec4 h24(vec2 p){ vec4 q = fract(p.xyxy * vec4(0.1031, 0.1030, 0.0973, 0.1099)); q += dot(q, q.wzxy + 33.33); return fract((q.xxyz + q.yzzw) * q.zywx); }

// Edge smoothing for the low setting (no MSAA) and a light unsharp for frames rendered below canvas size.
vec3 picture(vec2 p){
  vec3 m = hdr(p);
#ifdef FXAA
  float lm = pluma(m), nw = pluma(hdr(p + uTexel * vec2(-1., 1.))), ne = pluma(hdr(p + uTexel * vec2(1., 1.))), sw = pluma(hdr(p + uTexel * vec2(-1.,-1.))), se = pluma(hdr(p + uTexel * vec2(1.,-1.)));
  float lo = min(lm, min(min(nw, ne), min(sw, se))), hi = max(lm, max(max(nw, ne), max(sw, se)));
  if (hi - lo > max(0.035, hi * 0.11) && luma(m) * vExp < 3.0){
    vec2 d = vec2((sw + se) - (nw + ne), (nw + sw) - (ne + se));
    float k = 1.0 / (min(abs(d.x), abs(d.y)) + max((nw + ne + sw + se) * 0.03125, 0.0078));
    d = clamp(d * k, -8.0, 8.0) * uTexel;
    vec3 a = 0.5 * (soft(p + d * (1.0 / 3.0 - 0.5)) + soft(p + d * (2.0 / 3.0 - 0.5)));
    vec3 b = a * 0.5 + 0.25 * (soft(p - d * 0.5) + soft(p + d * 0.5));
    float lb = sqrt(luma(b) * vExp); b = lb < lo || lb > hi ? a : b;
    return b / max(1.0 - luma(b) * vExp, 0.002);
  }
#endif
  if (uSharp > 0.0){
    vec3 a = hdr(p + vec2(uTexel.x, 0.)), b = hdr(p - vec2(uTexel.x, 0.)), c = hdr(p + vec2(0., uTexel.y)), d = hdr(p - vec2(0., uTexel.y));
    vec3 s = m + (m - (a + b + c + d) * 0.25) * uSharp;
    m = clamp(s, min(m, min(min(a, b), min(c, d))), max(m, max(max(a, b), max(c, d))));
  }
  return m;
}

// AgX: bright saturated light bleaches gently instead of clipping to a flat hue.
vec3 agx(vec3 c){
  const mat3 inset = mat3(0.842479062253094, 0.0423282422610123, 0.0423756549057051, 0.0784335999999992, 0.878468636469772, 0.0784336, 0.0792237451477643, 0.0791661274605434, 0.879142973793104);
  const mat3 outset = mat3(1.19687900512017, -0.0528968517574562, -0.0529716355144438, -0.0980208811401368, 1.15190312990417, -0.0980434501171241, -0.0990297440797205, -0.0989611768448433, 1.15107367264116);
  c = clamp((log2(max(inset * c, 1e-10)) + 12.47393) / 16.5, 0.0, 1.0);
  vec3 x2 = c * c, x4 = x2 * x2;
  c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232;
  // look: firmer blacks, a little more colour
  c = pow(max(c, 0.0), uTone.x * vec3(1.01, 1.0, 0.975));
  float l = luma(c); c = max(l + (c - l) * uTone.y, 0.0);
  return clamp(outset * c, 0.0, 1.0);
}

// Water left on the lens, out of focus: xy = refraction, z = coverage. A few small drops, the big ones slide away first.
vec3 lensDrops(vec2 uv){
  float asp = uRes.x / uRes.y; vec3 o = vec3(0.0);
  for (int k = 0; k < 2; k++){
    vec2 p = vec2(uv.x * asp, uv.y) * (k == 0 ? 6.0 : 13.0) + float(k) * 7.31;
    if (k == 0) p.y += (1.0 - uWet) * (0.8 + 3.2 * h11(floor(p.x) + 3.0)) * step(0.35, h11(floor(p.x) * 1.7));
    vec4 h = h24(floor(p) + float(k) * 31.7); if (h.x > (k == 0 ? 0.42 : 0.5)) continue;
    float life = smoothstep(h.w * 0.85, h.w * 0.85 + 0.3, uWet), rad = (0.07 + 0.17 * h.z * h.z) * (0.45 + 0.55 * life); if (life < 0.01) continue;
    vec2 d = (fract(p) - 0.5 - (h.yw - 0.5) * (0.9 - 2.4 * rad)) / rad; d.y *= 0.88; d.x += 0.10 * sin(d.y * 2.0 + h.z * 6.0);
    float r = length(d); if (r > 1.0) continue;
    float m = (1.0 - smoothstep(0.45, 1.0, r)) * life; o.xy += d * r * 0.10 * m; o.z = max(o.z, m);
  }
  return o;
}

void main(){
  vec2 q = (vUv - 0.5) * vec2(uRes.x / uRes.y, 1.0); float r2 = dot(q, q) / (0.25 * (1.0 + pow(uRes.x / uRes.y, 2.0)));   // 1 in the corners
  vec2 uv = vUv; float cover = 0.0;
  if (uWet > 0.002){ vec3 d = lensDrops(vUv); uv -= d.xy; cover = d.z; }
  vec3 c = picture(uv);
  if (r2 > 0.12 && uCA > 0.0){                                           // lateral colour, about a pixel in the corners
    vec2 s = (vUv - 0.5) * (r2 - 0.12) * uCA;
    vec3 m = hdr(uv); c.r = max(c.r + (hdr(uv + s).r - m.r) * 0.8, 0.0); c.b = max(c.b + (hdr(uv - s).b - m.b) * 0.8, 0.0);
  }
  vec3 b = textureLod(tBloom, uv, 0.0).rgb;
  c = mix(c, b, clamp(uBloom + cover * 0.6 + uWet * 0.04, 0.0, 0.95));
  c *= vExp * (1.0 - uVignette * smoothstep(0.08, 1.15, r2));

  float l = luma(c), rod = 1.0 - smoothstep(0.0, 0.07, l);  // night vision: colour fades and cools in the dark
  c = mix(c, l * vec3(0.72, 0.97, 1.32), rod * 0.34);
  c = agx(c);
  l = luma(c);
  float sh = (1.0 - l) * (1.0 - l), hi = l * l;
  c += vec3(-0.010, 0.000, 0.016) * sh * smoothstep(0.0, 0.10, l);    // cool shadows, black stays black
  c *= mix(vec3(1.0), vec3(1.035, 1.0, 0.925), hi);                 // warm lights

  vec2 np = gl_FragCoord.xy / uNoiseSize;
  float n1 = textureLod(tNoise, np + uNoiseOff.zw, 0.0).r, n2 = textureLod(tNoise, np + uNoiseOff.wx + 0.37, 0.0).r;
  vec4 w = h24(floor(gl_FragCoord.xy / uGrainScale) + floor(uNoiseOff.xy * 911.0)); float g = dot(w, vec4(0.5)) - 1.0;   // nearly gaussian
  c += g * uGrain * (0.35 + 1.3 * sqrt(max(l, 0.0)) * (1.0 - l)) * vec3(1.0, 0.97, 1.05);
  c += (n1 + n2 - 1.0) / 255.0;                             // triangular dither, hides banding in dark steam
  gl_FragColor = vec4(c, 1.0);
}`;

export class Post {
  constructor(renderer, { blueNoise } = {}) {
    this.renderer = renderer;
    const depth = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); depth.format = THREE.DepthFormat;
    this.sceneTarget = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthTexture: depth, depthBuffer: true, samples: 2, generateMipmaps: false });
    const rt = (w = 4, h = 4, f = THREE.LinearFilter) => new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false, minFilter: f, magFilter: f });
    this.hdr = rt(); this.hdr2 = null; this._rt = rt;
    this.mips = Array.from({ length: 6 }, () => rt());
    this.adapt = [rt(1, 1, THREE.NearestFilter), rt(1, 1, THREE.NearestFilter)];
    this.noise = blueNoise || makeBlueNoise(64);
    this.noise.wrapS = this.noise.wrapT = THREE.RepeatWrapping;
    this.q = { bloom: true, msaa: 2, dof: false };
    // Taste. All may be changed at run time.
    this.look = { ev: 0, adapt: 0.52, contrast: 1.36, saturation: 1.22, bloom: 0.11, vignette: 0.34, grain: 0.036, ca: 0.0024, auto: 1, tau: 1.0, aperture: 1.6 };   // ev: overall stops; adapt: how far the eye follows (0..1)
    this.fogUniforms = {};                                  // extra uniforms that a custom fog function may need
    this.wet = 0; this.snap = 2; this.flip = 0; this.w = this.h = 4;

    const nf = new THREE.Vector2(0.1, 100);
    const mat = (fs, uniforms, extra = {}) => new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false, ...extra });
    const u = v => ({ value: v }), v2 = () => ({ value: new THREE.Vector2() });
    this._nf = nf; this._mat = mat;
    this.mComp = null; this._fogKey = undefined;
    this.mDown0 = mat(DOWN, { tSrc: u(null), uTexel: v2() }, { defines: { KARIS: '1.0' } });
    this.mDown = mat(DOWN, { tSrc: u(null), uTexel: v2() }, { defines: { KARIS: '0.0' } });
    this.mUp = mat(UP, { tSrc: u(null), uTexel: v2(), uMix: u(0.6) }, { blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, transparent: true });
    this.mAdapt = mat(ADAPT, { tSrc: u(null), tPrev: u(null), uRate: v2(), tDepth: u(depth), uNearFar: u(nf) });
    this.mDof = mat(DOF, { tSrc: u(null), tAdapt: u(null), uTexel: v2(), uAperture: u(1), tDepth: u(depth), uNearFar: u(nf) });
    this.mFinal = mat(FINAL, {
      tHdr: u(null), tBloom: u(null), tNoise: u(this.noise), tAdapt: u(null), uTexel: v2(), uRes: v2(), uNoiseSize: v2(), uNoiseOff: u(new THREE.Vector4()),
      uBloom: u(0), uKey: v2(), uTone: v2(), uVignette: u(0), uGrain: u(0), uCA: u(0), uWet: u(0), uSharp: u(0), uTime: u(0), uExposure: u(1), uAuto: u(1), uGrainScale: u(1),
    }, { vertexShader: FINAL_VERT });

    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this._tri = new THREE.Mesh(geo, this.mFinal); this._tri.frustumCulled = false;
    this._scene = new THREE.Scene(); this._scene.add(this._tri); this._cam = new THREE.Camera();
  }

  // Size of the rendered frame in pixels. outW/outH: canvas size in pixels if the frame is rendered smaller than the canvas.
  setSize(w, h, outW = w, outH = h) {
    w = Math.max(2, Math.floor(w)); h = Math.max(2, Math.floor(h));
    this.outW = outW; this.outH = outH;
    if (w === this.w && h === this.h) return;
    this.w = w; this.h = h;
    this.sceneTarget.setSize(w, h); this.hdr.setSize(w, h); this.hdr2?.setSize(w, h);
    let a = w, b = h; for (const m of this.mips) { a = Math.max(2, a >> 1); b = Math.max(2, b >> 1); m.setSize(a, b); }
    this.snap = Math.max(this.snap, 1);
  }

  setQuality({ bloom = this.q.bloom, msaa = this.q.msaa, dof = this.q.dof } = {}) {
    msaa = Math.min(msaa, this.renderer.capabilities.maxSamples || 4);
    this.q = { bloom, msaa, dof };
    if (this.sceneTarget.samples !== msaa) { this.sceneTarget.samples = msaa; this.sceneTarget.dispose(); }
    if (dof && !this.hdr2) this.hdr2 = this._rt(this.w, this.h);
    if (!dof && this.hdr2) { this.hdr2.dispose(); this.hdr2 = null; }
    const fx = msaa === 0; if (!!this.mFinal.defines.FXAA !== fx) { if (fx) this.mFinal.defines.FXAA = 1; else delete this.mFinal.defines.FXAA; this.mFinal.needsUpdate = true; }
  }

  wetLens(amount = 1) { this.wet = Math.max(this.wet, Math.min(1, amount)); }
  // Take the exposure of the next frame at once: call after a cut to another place.
  resetExposure() { this.snap = 1; }

  // Accepts any GLSL that defines a fog function; the call is matched to its signature.
  _composite(glsl, on, aux) {
    if (glsl && !aux && /\bfogUpsample\s*\(/.test(glsl)) glsl = null;   // that one needs the auxiliary texture
    const key = on ? (glsl || 'own') : 'none';
    if (key === this._fogKey) return this.mComp;
    this._fogKey = key; this.mComp?.dispose();
    let src = '', call = '';
    if (on) { src = glsl || FOG_FALLBACK; call = fogCall(src); }
    this.mComp = this._mat(COMPOSITE(src, call), { tScene: { value: this.sceneTarget.texture }, tFog: { value: null }, tFogAux: { value: null }, uProjInv: { value: new THREE.Matrix4() }, uTime: { value: 0 }, tDepth: { value: this.sceneTarget.depthTexture }, uNearFar: { value: this._nf }, ...this.fogUniforms });
    return this.mComp;
  }

  // Starts compiling the shaders of all passes; returns promises.
  precompile(renderer, fogApplyGLSL) {
    return [[this._composite(fogApplyGLSL, true, true), this.hdr], [this.mDown0, this.hdr], [this.mDown, this.hdr], [this.mUp, this.hdr], [this.mAdapt, this.hdr], [this.mFinal, null]]
      .map(([m, target]) => { this._tri.material = m; renderer.setRenderTarget(target); return renderer.compileAsync(this._scene, this._cam); });
  }

  _pass(m, target) { this._tri.material = m; this.renderer.setRenderTarget(target); this.renderer.render(this._scene, this._cam); }

  render(renderer, { fogTexture = null, fogAux = null, fogApplyGLSL = null, camera, time = 0, dt = 1 / 60, exposure = 1 } = {}) {
    this.renderer = renderer;
    const auto = renderer.autoClear, tone = renderer.toneMapping, L = this.look; renderer.autoClear = false; renderer.toneMapping = THREE.NoToneMapping;
    if (camera) this._nf.set(camera.near, camera.far);

    const mc = this._composite(fogApplyGLSL, !!fogTexture, fogAux);
    mc.uniforms.tFog.value = fogTexture; mc.uniforms.tFogAux.value = fogAux; if (camera) mc.uniforms.uProjInv.value.copy(camera.projectionMatrixInverse); mc.uniforms.uTime.value = time;
    for (const k in this.fogUniforms) mc.uniforms[k] = this.fogUniforms[k];
    this._pass(mc, this.hdr);

    let src = this.hdr;
    const n = this.mips.length;
    for (let i = 0; i < n; i++) {
      const m = i ? this.mDown : this.mDown0, s = i ? this.mips[i - 1] : src;
      m.uniforms.tSrc.value = s.texture; m.uniforms.uTexel.value.set(1 / s.width, 1 / s.height); this._pass(m, this.mips[i]);
    }
    const prev = this.adapt[this.flip], next = this.adapt[this.flip ^= 1], r = this.snap > 0 ? 1 : 1 - Math.exp(-dt / L.tau), ma = this.mAdapt.uniforms;
    ma.tSrc.value = this.mips[3].texture; ma.tPrev.value = prev.texture; ma.uRate.value.set(r, this.snap > 0 ? 1 : 1 - Math.exp(-dt / 0.25)); this._pass(this.mAdapt, next);
    if (this.snap > 0) this.snap--;

    if (this.q.bloom || this.wet > 0) for (let i = n - 1; i > 0; i--) {
      const m = this.mUp.uniforms, s = this.mips[i]; m.tSrc.value = s.texture; m.uTexel.value.set(1 / s.width, 1 / s.height); m.uMix.value = [0, 0.66, 0.68, 0.68, 0.64, 0.6][i];
      this._pass(this.mUp, this.mips[i - 1]);
    }
    if (this.q.dof) {
      const m = this.mDof.uniforms; m.tSrc.value = src.texture; m.tAdapt.value = next.texture; m.uTexel.value.set(1 / this.w * this.h / 720, 1 / 720); m.uAperture.value = L.aperture;
      this._pass(this.mDof, this.hdr2); src = this.hdr2;
    }

    this.wet = Math.max(0, this.wet - dt / 7);
    const f = this.mFinal.uniforms, frame = Math.floor(time * 24), k = this.h / 900, scale = this.outW / this.w;
    const seq = j => (frame * [0.7548776662, 0.5698402910, 0.8191725134, 0.6710436067][j]) % 1;
    f.tHdr.value = src.texture; f.tBloom.value = this.mips[0].texture; f.tAdapt.value = next.texture;
    f.uTexel.value.set(1 / this.w, 1 / this.h); f.uRes.value.set(this.outW, this.outH);
    const im = this.noise.image; f.uNoiseSize.value.set(im?.width || 64, im?.height || 64); f.uNoiseOff.value.set(seq(0), seq(1), seq(2), seq(3));
    f.uBloom.value = this.q.bloom ? L.bloom : 0; f.uVignette.value = L.vignette; f.uGrain.value = L.grain; f.uCA.value = this.q.msaa ? L.ca : 0;   // it would leave green rims where edges are smoothed in the green channel only
    f.uWet.value = this.wet;
    f.uSharp.value = scale > 1.05 ? 0.5 : 0; f.uTime.value = time; f.uExposure.value = exposure; f.uAuto.value = L.auto; f.uKey.value.set(L.ev, L.adapt); f.uTone.value.set(L.contrast, L.saturation); f.uGrainScale.value = Math.max(1, Math.round(this.outH / 1000));
    this._pass(this.mFinal, null);
    renderer.autoClear = auto; renderer.toneMapping = tone;
  }

  dispose() { for (const t of [this.sceneTarget, this.hdr, this.hdr2, ...this.mips, ...this.adapt]) t?.dispose(); }
}

// Finds the last function in the given GLSL that looks like a fog composite and writes a call for it.
function fogCall(src) {
  if (/\bfogUpsample\s*\(/.test(src)) return 'vec4 fg = fogUpsample(tFog, tFogAux, fogSceneDist(textureLod(tDepth, vUv, 0.0).r, vUv, uProjInv), vUv); c = c * fg.a + fg.rgb;';
  const re = /\b(vec3|vec4)\s+(\w*[Ff]og\w*)\s*\(([^)]*)\)\s*\{/g; let m, best = null;
  while ((m = re.exec(src))) best = m;
  if (!best) return 'vec4 fg = textureLod(tFog, vUv, 0.0); c = c * fg.a + fg.rgb;';
  let samplers = 0;
  const args = best[3].split(',').map(s => s.trim()).filter(Boolean).map(p => {
    const t = p.replace(/\b(in|const|highp|mediump|lowp)\b/g, '').trim().split(/\s+/), type = t[0], name = (t[1] || '').toLowerCase();
    if (type === 'sampler2D') { samplers++; return name.includes('depth') ? 'tDepth' : name.includes('scene') || name.includes('color') ? 'tScene' : 'tFog'; }
    if (type === 'vec2') return name.includes('size') || name.includes('res') ? 'vec2(textureSize(tFog, 0))' : name.includes('near') ? 'uNearFar' : 'vUv';
    if (type === 'float') return name.includes('near') ? 'uNearFar.x' : name.includes('far') ? 'uNearFar.y' : name.includes('time') ? 'uTime' : name.includes('lin') || name.includes('view') || name === 'z' ? 'viewZ(vUv)' : 'textureLod(tDepth, vUv, 0.0).r';
    if (type === 'vec4') return 'vec4(c, 1.0)';
    return 'c';
  });
  return `c = ${best[2]}(${args.join(', ')})${best[1] === 'vec4' ? '.rgb' : ''};`;
}

// Stand-in blue noise: high-pass white noise, re-ranked to a flat histogram a few times.
export function makeBlueNoise(n = 64) {
  const N = n * n, a = new Float32Array(N), b = new Float32Array(N), idx = Uint32Array.from({ length: N }, (_, i) => i); let s = 1234567;
  for (let i = 0; i < N; i++) { s = (s * 1664525 + 1013904223) >>> 0; a[i] = s / 4294967296; }
  const K = [-3, -2, -1, 0, 1, 2, 3].map(x => Math.exp(-x * x / 2.6)), sum = K.reduce((p, c) => p + c, 0);
  for (let it = 0; it < 3; it++) {
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0; for (let k = 0; k < 7; k++) v += a[y * n + (x + k - 3 + n) % n] * K[k]; b[y * n + x] = v / sum; }
    const c = new Float32Array(N);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0; for (let k = 0; k < 7; k++) v += b[((y + k - 3 + n) % n) * n + x] * K[k]; c[y * n + x] = a[y * n + x] - v / sum; }
    idx.sort((p, q) => c[p] - c[q]); for (let i = 0; i < N; i++) a[idx[i]] = (i + 0.5) / N;
  }
  const d = new Uint8Array(N * 4); for (let i = 0; i < N; i++) { d[i * 4] = a[i] * 255.99; d[i * 4 + 1] = a[(i + 1031) % N] * 255.99; d[i * 4 + 2] = a[(i + 2503) % N] * 255.99; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true; return t;
}
