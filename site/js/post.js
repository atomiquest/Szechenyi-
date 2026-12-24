// Camera and darkroom. Takes the scene in linear HDR and makes the picture on the screen:
//   steam composite and temporal upscaling (taa.js)  ->  glow  ->  exposure  ->  local contrast  ->  film curve  ->  sharpening, grain
// The look follows telephone photographs taken at that hour: they all sit at the same middle brightness,
// with golden walls, a saturated blue sky and clean blacks. Everything before the last pass is linear HDR; the last pass writes sRGB.
import * as THREE from 'three';
import { FRAME } from './frame.js';
import { Temporal, screenPass, SCREEN_VERT } from './taa.js';
import { SPILL_N, SPILL_GLSL, SPILL_UNIFORMS } from './lighting.js';

const PREC = 'precision highp float; precision highp int; precision highp sampler2D;\n';
const LUMA = 'vec3(0.2126, 0.7152, 0.0722)';
const EXPOSURE_UNIFORMS = 'uniform highp sampler2D tAdapt; uniform vec4 uExpo;';
// uExpo: stops, how far the eye follows (0..1), brightness (log2) of an average view. tAdapt: adapted log2 brightness of what is in view.
const EXPOSURE = EXPOSURE_UNIFORMS + /* glsl */`
float exposureOf(){ return exp2(uExpo.x - uExpo.z - uExpo.y * clamp(texelFetch(tAdapt, ivec2(0), 0).r - uExpo.z, -3.0, 3.0)); }`;

// Jimenez 13-tap downsample. uKaris > 0 (first level): each block of four counts by 1 / (1 + brightness), so sparks do not flicker.
const DOWN = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tSrc; uniform vec3 uStep;
vec3 S(float x, float y){ return textureLod(tSrc, vUv + uStep.xy * vec2(x, y), 0.0).rgb; }
float W(vec3 c){ return 1.0 / (1.0 + dot(c, ${LUMA}) * uStep.z); }
void main(){
  vec3 a = S(-2., 2.), b = S(0., 2.), c = S(2., 2.), d = S(-2., 0.), e = S(0., 0.), f = S(2., 0.), g = S(-2.,-2.), h = S(0.,-2.), i = S(2.,-2.);
  vec3 q0 = (S(-1., 1.) + S(1., 1.) + S(-1.,-1.) + S(1.,-1.)) * 0.25, q1 = (a + b + d + e) * 0.25, q2 = (b + c + e + f) * 0.25, q3 = (d + e + g + h) * 0.25, q4 = (e + f + h + i) * 0.25;
  float w0 = 0.5 * W(q0), w1 = 0.125 * W(q1), w2 = 0.125 * W(q2), w3 = 0.125 * W(q3), w4 = 0.125 * W(q4);
  o = vec4((q0 * w0 + q1 * w1 + q2 * w2 + q3 * w3 + q4 * w4) / (w0 + w1 + w2 + w3 + w4), 1.0);
}`;
const UP = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tSrc; uniform vec3 uStep;
vec3 S(float x, float y){ return textureLod(tSrc, vUv + uStep.xy * vec2(x, y), 0.0).rgb; }
void main(){                                                // blended: mix(finer level, wider blur, uStep.z), so light is only spread, never added
  o = vec4((S(-1., 1.) + S(1., 1.) + S(-1.,-1.) + S(1.,-1.) + (S(0., 1.) + S(0.,-1.) + S(-1., 0.) + S(1., 0.)) * 2.0 + S(0., 0.) * 4.0) / 16.0, uStep.z);
}`;
// 1/32 of the picture: mean and mean square of the log2 brightness, and the light meter (brightness times weight, weight). The mip chain averages it.
const MOMENTS = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tSrc; uniform vec3 uStep;
uniform highp sampler2D tDepth; uniform mat4 uUnproject; uniform float uSpillSeen;      // the meter leaves out the spill of the floodlights on their walls (lighting.js)
${SPILL_GLSL}
float L(float x, float y){ return clamp(log2(dot(textureLod(tSrc, vUv + uStep.xy * vec2(x, y), 0.0).rgb, ${LUMA}) + 2e-4), -12.0, 8.0); }
void main(){
  vec4 a = vec4(L(-1.5, -0.5), L(0.5, -1.5), L(1.5, 0.5), L(-0.5, 1.5)), b = vec4(L(-0.5, -0.5), L(0.5, -0.5), L(0.5, 0.5), L(-0.5, 0.5));
  float m = (dot(a, vec4(1.0)) + dot(b, vec4(1.0))) / 8.0; vec2 d = vUv - vec2(0.5, 0.46); float w = exp(-dot(d, d) * 3.2);
  vec4 p = uUnproject * vec4(vUv * 2.0 - 1.0, textureLod(tDepth, vUv, 0.0).r * 2.0 - 1.0, 1.0); p /= max(p.w, 1e-6); float e = 0.0;
  for (int k = 0; k < ${SPILL_N}; k++) e += spillAt(p.xyz, k) * dot(uSpillCol[k], ${LUMA}) * step(0.0, uSpillAt[k].w);      // the walls only: the fill from the mist lies over water, which takes none of it
  float less = log2(max(1.0 - uSpillSeen * e * exp2(-m), 0.25));      // what a wall sends back of it, as a share of what is seen there; uSpillSeen is set by eye so that sky and water keep their brightness when the walls light up
  o = vec4(m, (dot(a, a) + dot(b, b)) / 8.0, w * clamp(m + less, -9.0, 3.0), w);
}`;
// Edge-aware base brightness (guided filter, He 2015): base = x * brightness + y. Pass 0 turns the moments into x and y, pass 1 smooths them.
const BASE = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tSrc; uniform vec4 uDisc;   // radius in uv, pass, edge threshold (stops squared)
void main(){
  vec2 s = vec2(0.0); float w = 0.0, a = 0.0;
  for (int i = 0; i < 16; i++){
    float r = sqrt((float(i) + 0.5) / 16.0), k = exp(-2.0 * r * r); a += 2.39996;
    s += textureLod(tSrc, vUv + vec2(cos(a), sin(a)) * r * uDisc.xy, uDisc.z > 0.5 ? 0.0 : 1.0).xy * k; w += k;
  }
  s /= w;
  if (uDisc.z < 0.5){ float v = max(s.y - s.x * s.x, 0.0), x = v / (v + uDisc.w); s = vec2(x, s.x * (1.0 - x)); }
  o = vec4(s, 0.0, 1.0);
}`;
const ADAPT = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tSrc, tPrev; uniform vec3 uStep;
void main(){ vec4 m = textureLod(tSrc, vec2(0.5), 16.0); float now = m.z / max(m.w, 1e-4), old = texelFetch(tPrev, ivec2(0), 0).r; o = vec4(mix(old, now, uStep.x), 0.0, 0.0, 1.0); }`;

const FINAL_VERT = SCREEN_VERT.replace('void main(){', `flat out float vE;\n${EXPOSURE}\nvoid main(){ vE = exposureOf();`);
const FINAL = PREC + /* glsl */`
in vec2 vUv; flat in float vE; layout(location = 0) out vec4 o;
uniform sampler2D tHdr, tBloom, tBase, tNoise;
uniform vec4 uRes;                        // canvas width, height and their inverse
uniform vec4 uGlow;                       // bloom, vignette, grain, sharpness
uniform vec4 uLocal;                      // slope of the large-scale brightness, of the detail, lift of the lower tones, log2 of the middle brightness
uniform vec4 uTone;                       // saturation, share of the curve that keeps the hue in the highlights, film toe, warmth of the highlights
uniform vec3 uWhite;                      // white balance
uniform vec4 uDrops;                      // water on the lens, time, noise offset
float luma(vec3 c){ return dot(c, ${LUMA}); }
vec3 enc(vec3 c){ c *= vE; return c / (1.0 + max(c.r, max(c.g, c.b))); }
vec3 at(vec2 p){ return enc(textureLod(tHdr, p, 0.0).rgb); }
vec4 h24(vec2 p){ vec4 q = fract(p.xyxy * vec4(0.1031, 0.1030, 0.0973, 0.1099)); q += dot(q, q.wzxy + 33.33); return fract((q.xxyz + q.yzzw) * q.zywx); }

// Contrast-limited sharpening (AMD RCAS): restores what the temporal filter and a smaller render size soften, without rims. Weaker where a pixel is just noise.
vec3 picture(vec2 p){
  vec2 d = uRes.zw; vec3 e = at(p), b = at(p + vec2(0.0, d.y)), h = at(p - vec2(0.0, d.y)), l = at(p - vec2(d.x, 0.0)), r = at(p + vec2(d.x, 0.0));
  vec3 lo = min(min(b, h), min(l, r)), hi = max(max(b, h), max(l, r));
  vec3 a = max(-min(lo, e) / (4.0 * hi + 1e-4), (1.0 - max(hi, e)) / (4.0 * lo - 4.0));
  float k = max(-0.1875, min(max(a.r, max(a.g, a.b)), 0.0)) * uGlow.w, le = luma(e), span = max(luma(hi), le) - min(luma(lo), le);
  k *= 1.0 - 0.6 * clamp(abs(0.25 * luma(b + h + l + r) - le) / max(span, 1e-4), 0.0, 1.0) * (1.0 - smoothstep(0.004, 0.03, span));
  e = clamp((k * (b + h + l + r) + e) / (4.0 * k + 1.0), 0.0, 0.9995);
  return e / (1.0 - max(e.r, max(e.g, e.b)));              // exposed linear light again
}

// Water left on the lens, out of focus: xy = refraction, z = coverage. A few small drops, the big ones slide away first.
vec3 lensDrops(vec2 uv){
  vec3 s = vec3(0.0);
  for (int k = 0; k < 2; k++){
    vec2 p = vec2(uv.x * uRes.x * uRes.w, uv.y) * (k == 0 ? 6.0 : 13.0) + float(k) * 7.31;
    if (k == 0){ vec4 q = h24(vec2(floor(p.x), 3.0)); p.y += (1.0 - uDrops.x) * (0.8 + 3.2 * q.x) * step(0.35, q.y); }
    vec4 h = h24(floor(p) + float(k) * 31.7); if (h.x > (k == 0 ? 0.42 : 0.5)) continue;
    float life = smoothstep(h.w * 0.85, h.w * 0.85 + 0.3, uDrops.x), rad = (0.07 + 0.17 * h.z * h.z) * (0.45 + 0.55 * life); if (life < 0.01) continue;
    vec2 d = (fract(p) - 0.5 - (h.yw - 0.5) * (0.9 - 2.4 * rad)) / rad; d.y *= 0.88; d.x += 0.10 * sin(d.y * 2.0 + h.z * 6.0);
    float r = length(d); if (r > 1.0) continue;
    float m = (1.0 - smoothstep(0.45, 1.0, r)) * life; s.xy += d * r * 0.10 * m; s.z = max(s.z, m);
  }
  return s;
}

// Film curve (Narkowicz fit): firm blacks, a long shoulder. Most of it is applied to the strongest channel, which keeps the ratio between the channels, as a
// telephone does: a golden wall stays golden however bright it is. The share applied per channel lets only the cores of the lamps go to white.
vec3 film(vec3 x){ return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + uTone.z), 0.0, 1.0); }

void main(){
  vec2 q = (vUv - 0.5) * vec2(uRes.x * uRes.w, 1.0); float edge = dot(q, q) / dot(vec2(uRes.x * uRes.w, 1.0), vec2(uRes.x * uRes.w, 1.0)) * 4.0;   // 1 in the corners
  vec2 uv = vUv; float cover = 0.0;
  if (uDrops.x > 0.002){ vec3 d = lensDrops(vUv); uv -= d.xy; cover = d.z; }
  vec3 c = mix(picture(uv), textureLod(tBloom, uv, 0.0).rgb * vE, clamp(uGlow.x + cover * 0.6 + uDrops.x * 0.04, 0.0, 0.95)) * uWhite;

  // Large-scale brightness is squeezed a little and detail raised a little: shadows open up, yet no halos appear, because the base follows edges.
  float L = log2(luma(c) + 2e-4), s = log2(vE); vec2 k = textureLod(tBase, uv, 0.0).xy;
  float B = k.x * (L - s) + k.y + s, x = B - uLocal.w, y = x * uLocal.x;
  y += uLocal.z * smoothstep(-6.5, -3.0, x) * (1.0 - smoothstep(-3.0, -0.5, x));
  y = mix(x, y, smoothstep(-8.0, -4.0, x));                // the deepest shadows stay as they are: black is black
  c *= exp2(clamp(y - x + (L - B) * (uLocal.y - 1.0), -2.5, 2.5));
  c *= 1.0 - uGlow.y * smoothstep(0.1, 1.15, edge);

  float top = max(c.r, max(c.g, c.b)) + 1e-5; vec3 f = mix(film(c), c / top * film(vec3(top)), mix(1.0, uTone.y, smoothstep(0.1, 1.0, top)));
  float l = luma(f), rich = 1.0 - min(f.r, min(f.g, f.b)) / max(max(f.r, max(f.g, f.b)), 1e-5); f = max(l + (f - l) * mix(uTone.x, 1.0, smoothstep(0.35, 0.8, rich)), 0.0);   // colours that are rich already get no more: the weakest channel would vanish f *= mix(vec3(1.0), vec3(1.0, 0.985, 0.94), uTone.w * l * l);
  f = mix(12.92 * f, 1.055 * pow(max(f, 1e-5), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, f));
  // One read of blue noise: film grain (barely there) and a triangular dither that hides banding in the dark sky and steam.
  vec4 n = texelFetch(tNoise, (ivec2(gl_FragCoord.xy) + ivec2(uDrops.zw)) & (textureSize(tNoise, 0) - 1), 0);
  f += (n.b + n.a - 1.0) * uGlow.z * (0.4 + 1.2 * sqrt(l) * (1.0 - l)) + (n.r + n.g - 1.0) / 255.0;
  o = vec4(clamp(f, 0.0, 1.0), 1.0);
}`;

export class Post {
  constructor(renderer, { blueNoise } = {}) {
    this.renderer = renderer;
    const depth = new THREE.DepthTexture(4, 4, THREE.UnsignedIntType); depth.format = THREE.DepthFormat;
    this.sceneTarget = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthTexture: depth, depthBuffer: true, samples: 0, generateMipmaps: false });
    const rt = (w = 4, h = 4, more = {}) => new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...more });
    this.mips = Array.from({ length: 6 }, () => rt());                 // 1/4 .. 1/128 of the canvas
    this.moments = rt(4, 4, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); this.base = [rt(), rt()];
    this.adapt = [0, 1].map(() => rt(1, 1, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }));
    this.noise = blueNoise || makeBlueNoise(64); this.noise.wrapS = this.noise.wrapT = THREE.RepeatWrapping;
    // Taste. All of it may be changed at run time.
    this.look = {
      ev: -0.18, adapt: 0.85, average: -1.5, middle: -2.55, tau: 0.7,      // overall stops; how far the eye follows; log2 brightness of an average view; where it lands; seconds
      bloom: 0.055, spread: [0.58, 0.59, 0.56, 0.52, 0.48],            // share of the light that glows; from tight to wide
      large: 0.95, detail: 1.16, lift: 0.5, radius: 0.10, edges: 0.6, // local contrast
      white: [0.945, 1.015, 1.01], saturation: 1.08, hue: 0.7, toe: 0.14, warmth: 0.5, vignette: 0.16, grain: 0.006, sharp: 0.55,
    };
    this.q = { taps: 9 };
    this.wet = 0; this.turn = 0; this.snap = 2; this.flip = 0; this.w = this.h = this.cw = this.ch = 0;

    const u = v => ({ value: v }), v3 = () => ({ value: new THREE.Vector3() }), v4 = () => ({ value: new THREE.Vector4() });
    this.exposureUniforms = { tAdapt: u(this.adapt[0].texture), uExpo: v4() };
    this.temporal = new Temporal({ exposureVert: EXPOSURE, exposureUniforms: this.exposureUniforms });
    this.mDown = screenPass(DOWN, { tSrc: u(null), uStep: v3() });
    this.mUp = screenPass(UP, { tSrc: u(null), uStep: v3() }, { blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, transparent: true });
    this.mMoments = screenPass(MOMENTS, { tSrc: u(null), uStep: v3(), tDepth: u(depth), uUnproject: u(new THREE.Matrix4()), uSpillSeen: u(0.07), ...SPILL_UNIFORMS });
    this.mBase = screenPass(BASE, { tSrc: u(null), uDisc: v4() });
    this.mAdapt = screenPass(ADAPT, { tSrc: u(null), tPrev: u(null), uStep: v3() });
    this.mFinal = screenPass(FINAL, { ...this.exposureUniforms, tHdr: u(null), tBloom: u(null), tBase: u(null), tNoise: u(this.noise), uWhite: v3(), uRes: v4(), uGlow: v4(), uLocal: v4(), uTone: v4(), uDrops: v4() }, { vertexShader: FINAL_VERT });

    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this._tri = new THREE.Mesh(geo, this.mFinal); this._tri.frustumCulled = false;
    this._scene = new THREE.Scene(); this._scene.add(this._tri); this._cam = new THREE.Camera();
    this._draw = (m, target) => { this._tri.material = m; this.renderer.setRenderTarget(target); this.renderer.render(this._scene, this._cam); };
  }

  // w, h: size of the drawn picture. cw, ch: size of the canvas it is brought up to.
  setSize(w, h, cw = w, ch = h) {
    [w, h, cw, ch] = [w, h, cw, ch].map(v => Math.max(2, Math.floor(v)));
    if (w !== this.w || h !== this.h) { this.w = w; this.h = h; this.sceneTarget.setSize(w, h); }
    this.temporal.setSize(w, h, cw, ch);
    if (cw === this.cw && ch === this.ch) return;
    this.cw = cw; this.ch = ch; const s = k => [Math.max(2, Math.ceil(cw / k)), Math.max(2, Math.ceil(ch / k))];
    this.mips.forEach((m, i) => m.setSize(...s(4 << i))); this.moments.setSize(...s(32)); for (const b of this.base) b.setSize(...s(32));
    this.snap = Math.max(this.snap, 1);
  }
  // taps: how many low-resolution samples the upscaler reads per canvas pixel: 6 for weak chips, 9 otherwise.
  setQuality({ taps = this.q.taps } = {}) { this.q = { taps }; this.temporal.taps = taps; }

  wetLens(amount = 1) { this.wet = Math.max(this.wet, Math.min(1, amount)); }
  resetExposure() { this.snap = 1; }               // take the exposure of the next picture at once: after a cut to another place
  resetHistory() { this.temporal.reset(); this.snap = Math.max(this.snap, 1); }
  touch() { this.temporal.touch(); }               // a light was switched or a setting changed: let go of the old picture quickly

  // Before anything of a picture is drawn, with the camera in its final place: adds the subpixel shift and fills FRAME.
  begin(camera, index = FRAME.index + 1, dt = 1 / 60) { this.temporal.begin(camera, index, dt); }
  end(camera) { this.temporal.end(camera); }        // render() does this, too

  _composite(glsl, on, aux) {
    if (!on) return this.temporal.compositeMaterial('', '');
    const up = glsl && aux && /\bfogUpsample\s*\(/.test(glsl);        // the steam lives on an unshifted grid, this sample does not; a photograph's steam shares its shift
    return this.temporal.compositeMaterial(up ? glsl : '', up
      ? 'vec4 fg = fogUpsample(tFog, tFogAux, fogSceneDist(d0, vUv, uProjInv), vUv - uJitter * uSize.zw * uShifted); c = c * fg.a + fg.rgb; T = fg.a;'
      : 'vec4 fg = textureLod(tFog, vUv - uJitter * uSize.zw * uShifted, 0.0); c = c * fg.a + fg.rgb; T = fg.a;');
  }

  // Starts compiling the shaders of all passes; returns promises.
  precompile(renderer, fogApplyGLSL) {
    const T = this.temporal, m = this.mips[0];
    return [[this._composite(fogApplyGLSL, true, true), T.low[0]], [T.mSoft, m], [T.resolveMaterial(), T.hist[0]], [this.mDown, m], [this.mUp, m], [this.mMoments, this.moments], [this.mBase, m], [this.mAdapt, m], [this.mFinal, null]]
      .map(([mat, target]) => { this._tri.material = mat; renderer.setRenderTarget(target); return renderer.compileAsync(this._scene, this._cam); });
  }

  // The whole way from the scene target to the screen.
  // clock: the time of the courtyard in minutes (evening.js). While it moves, the temporal filter remembers less beside the sky.
  // resolve (photo mode): (renderer, hdrTexture, w, h) -> an averaged picture of canvas size that takes the place of the temporal one, or null: draw nothing this time.
  render(renderer, { fogTexture = null, fogAux = null, fogApplyGLSL = null, camera, time = 0, dt = 1 / 60, exposure = 1, resolve = null, clock = this.clock } = {}) {
    this.renderer = renderer; const keep = this._enter(renderer), T = this.temporal;
    this.turn = clock !== this.clock && this.clock !== undefined ? 0.25 : Math.max(this.turn - Math.max(dt, 1 / 60), 0); this.clock = clock; T.turning = !resolve && this.turn > 0;      // and a quarter of a second after: the slider moves it by jerks
    if (!T.jittered && !resolve && !FRAME.photo) T.begin(camera, FRAME.index + 1, dt, false);      // the caller did not use begin(): works, without the subpixel shift
    this._exposure(exposure); this.mMoments.uniforms.uUnproject.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);
    const m = this._composite(fogApplyGLSL, !!fogTexture, fogAux); m.uniforms.uShifted.value = FRAME.photo ? 0 : 1;
    let picture;
    if (resolve) {
      const low = T.composite(this._draw, { scene: this.sceneTarget.texture, depth: this.sceneTarget.depthTexture, camera, fog: fogTexture, fogAux, material: m });
      picture = resolve(renderer, low.textures[0], this.w, this.h);
    } else picture = T.run(this._draw, { scene: this.sceneTarget.texture, depth: this.sceneTarget.depthTexture, camera, fog: fogTexture, fogAux, material: m });
    T.end(camera);
    if (picture) this._develop(picture, time, dt);
    this._leave(renderer, keep);
  }
  // Only the darkroom, for any linear HDR picture of canvas size.
  renderFrom(texture, { renderer = this.renderer, time = 0, dt = 0, exposure = 1 } = {}) { this.renderer = renderer; const keep = this._enter(renderer); this._exposure(exposure); this._develop(texture, time, dt); this._leave(renderer, keep); }

  _enter(r) { const k = [r.autoClear, r.toneMapping]; r.autoClear = false; r.toneMapping = THREE.NoToneMapping; return k; }
  _leave(r, k) { r.autoClear = k[0]; r.toneMapping = k[1]; r.setRenderTarget(null); }
  _exposure(user) { const L = this.look; this.exposureUniforms.uExpo.value.set(L.ev + L.middle + Math.log2(Math.max(user, 1e-3)), L.adapt, L.average, 0); }

  _develop(picture, time, dt) {
    const L = this.look, draw = this._draw, M = this.mips, n = M.length, cw = this.cw, ch = this.ch;
    const d = this.mDown.uniforms;
    d.tSrc.value = picture; d.uStep.value.set(2 / cw, 2 / ch, 1); draw(this.mDown, M[0]);
    for (let i = 1; i < n; i++) { const s = M[i - 1]; d.tSrc.value = s.texture; d.uStep.value.set(1 / s.width, 1 / s.height, 0); draw(this.mDown, M[i]); }

    const m = this.mMoments.uniforms, b = this.mBase.uniforms, r = L.radius; m.tSrc.value = M[1].texture; m.uStep.value.set(1 / M[1].width, 1 / M[1].height, 0); draw(this.mMoments, this.moments);
    b.tSrc.value = this.moments.texture; b.uDisc.value.set(r, r * cw / ch, 0, L.edges); draw(this.mBase, this.base[0]);
    b.tSrc.value = this.base[0].texture; b.uDisc.value.set(0.6 * r, 0.6 * r * cw / ch, 1, 0); draw(this.mBase, this.base[1]);

    if (dt > 0 || this.snap > 1) {                    // dt = 0 holds the exposure
      const a = this.mAdapt.uniforms, old = this.adapt[this.flip], now = this.adapt[this.flip ^= 1];
      a.tSrc.value = this.moments.texture; a.tPrev.value = old.texture; a.uStep.value.set(this.snap > 0 ? 1 : 1 - Math.exp(-dt / L.tau), 0, 0); draw(this.mAdapt, now);
      this.exposureUniforms.tAdapt.value = now.texture; if (this.snap > 0) this.snap--;
    }
    const p = this.mUp.uniforms;
    for (let i = n - 1; i > 0; i--) { const s = M[i]; p.tSrc.value = s.texture; p.uStep.value.set(1 / s.width, 1 / s.height, L.spread[i - 1]); draw(this.mUp, M[i - 1]); }

    this.wet = Math.max(0, this.wet - dt / 7);
    const f = this.mFinal.uniforms, k = Math.floor(time * 24);
    f.tHdr.value = picture; f.tBloom.value = M[0].texture; f.tBase.value = this.base[1].texture; f.uRes.value.set(cw, ch, 1 / cw, 1 / ch);
    f.uGlow.value.set(L.bloom, L.vignette, L.grain, Math.min(L.sharp + 0.15 * (cw / this.w - 1), 0.9));      // 0.55 brings back the sharpness of a supersampled picture; fewer drawn pixels need a little more
    f.uLocal.value.set(L.large, L.detail, L.lift, L.middle); f.uTone.value.set(L.saturation, L.hue, L.toe, L.warmth); f.uWhite.value.fromArray(L.white);
    f.uDrops.value.set(this.wet, time, Math.floor((k * 0.7548776662 % 1) * 128), Math.floor((k * 0.5698402910 % 1) * 128));
    draw(this.mFinal, null);
  }

  dispose() { this.temporal.dispose(); for (const t of [this.sceneTarget, this.moments, ...this.base, ...this.mips, ...this.adapt]) t.dispose(); }
}

// Stand-in blue noise: high-pass white noise, re-ranked to a flat histogram a few times. Four unrelated channels.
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
  const d = new Uint8Array(N * 4); for (let i = 0; i < N; i++) for (let k = 0; k < 4; k++) d[i * 4 + k] = a[(i + [0, 1031, 2503, 3301][k]) % N] * 255.99;
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true; return t;
}
