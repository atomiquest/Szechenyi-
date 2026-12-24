// Temporal antialiasing and upscaling: the courtyard is drawn at W x H with a different subpixel shift in every picture,
// and the canvas-sized history (cw x ch) collects those samples where they belong. Standing still it converges to a
// supersampled picture even when only a quarter of the pixels is drawn.
//
// Two passes per picture:
//   1. composite (W x H)    adds the steam to the scene and writes a helper picture (AUX):
//        x  distance along the view axis of the nearest surface around this pixel, so edges move with what is in front
//        y  running mean of the encoded brightness here over about ten pictures, without the steam; at an outline (something much nearer beside
//           something farther) with the steam, and 2 is added to say so
//        z  its running variance; the minus sign says: hidden or outside in the picture before, do not trust its history
//        w  how fast the thing itself changes. 0..1: the water of the pools, less the farther away it lies; between 1 and 2: 1 + the share of
//           spray; 2 and more: somebody who walks or swims, see motionOf
//   2. resolve (cw x ch)    reprojects the history, takes the old steam out of it and puts the new steam in, limits it to
//        what the current samples (and the running statistics) allow, and adds the current samples weighted by their distance.
//        rgb = linear HDR, a = weight of everything collected so far.
import * as THREE from 'three';
import { FRAME, FRAME_UNIFORMS } from './frame.js';

// One triangle over the whole target. EXPOSURE_GLSL is supplied by post.js.
export function screenPass(fragmentShader, uniforms, { vertexShader = SCREEN_VERT, ...more } = {}) {
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader, fragmentShader, uniforms, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false, ...more });
}
export const SCREEN_VERT = /* glsl */`precision highp float; in vec3 position; out vec2 vUv;
void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const PREC = 'precision highp float; precision highp int; precision highp sampler2D;\n';

// Samples are averaged and compared in this range-compressed form: a lamp 100 times brighter than the wall then counts as
// "white", not as 100 walls, and its edge comes out smooth. vE: exposure of the picture before.
const ENCODE = /* glsl */`
flat in float vE;
vec3 enc(vec3 c){ c *= vE; return c / (1.0 + max(c.r, max(c.g, c.b))); }
vec3 dec(vec3 c){ return c / (vE * max(1.0 - max(c.r, max(c.g, c.b)), 2.5e-4)); }
`;
// A single NaN would spread through history and bloom and stay for good. Tested on the bits: compilers with fast maths
// (Metal, some mobile drivers) drop comparisons that only a NaN can fail.
// A quarter of the steam picture's size: what the steam does on the whole, without the thin things that cut into it.
const SOFT = PREC + /* glsl */`
in vec2 vUv; layout(location = 0) out vec4 o; uniform sampler2D tFog;
void main(){
  vec4 e = vec4(2.0, 2.0, -2.0, 0.0) / vec2(textureSize(tFog, 0)).xyxy;       // 3 x 3 filtered reads, 6 x 6 texels
  o = (textureLod(tFog, vUv - e.xy, 0.0) + textureLod(tFog, vUv + e.xy, 0.0) + textureLod(tFog, vUv + e.zy, 0.0) + textureLod(tFog, vUv - e.zy, 0.0)
    + textureLod(tFog, vUv + e.xw, 0.0) + textureLod(tFog, vUv - e.xw, 0.0) + textureLod(tFog, vUv + e.wy, 0.0) + textureLod(tFog, vUv - e.wy, 0.0) + textureLod(tFog, vUv, 0.0)) / 9.0;
}`;
// Guests who move (walkers.js) tell with the alpha of the scene target how far they have gone on their own since the picture before, in
// drawn pixels: the sixteen bits of a number from 2 up count 123 x 123 steps, fine ones for slow and coarse ones for fast movements.
const MOTION = /* glsl */`
vec2 motionOf(float a){ uint c = (packHalf2x16(vec2(a, 0.0)) & 0xffffu) - 16384u; vec2 q = vec2(float(c % 123u), float(c / 123u)) - 61.0; return sign(q) * q * q * (32.0 / 3721.0); }
`;
const SAFE = /* glsl */`
bool bad(vec3 c){ return any(greaterThan(floatBitsToUint(c) & uvec3(0x7fffffffu), uvec3(0x7f7fffffu))); }
`;

const COMPOSITE = (fogGLSL, call) => PREC + ENCODE + SAFE + MOTION + fogGLSL + /* glsl */`
in vec2 vUv;
layout(location = 0) out vec4 oColor;
layout(location = 1) out vec4 oAux;
#ifndef FOG_AUX
#define FOG_AUX sampler2D
#endif
uniform sampler2D tScene, tDepth, tFog, tPrevAux; uniform FOG_AUX tFogAux;      // FOG_AUX: see fog_resolve.js
uniform vec4 uSize;                       // W, H, 1/W, 1/H
uniform vec4 uPrev;                       // size of the helper picture before (xy), 1 = usable (z), 1 = camera has not moved (w)
uniform vec4 uWorldY;                     // height of a point: dot(uWorldY, vec4(ndc * z, z, 1))
uniform vec2 uJitter, uNearFar;
uniform mat4 uToPrev, uProjInv;
uniform float uWaterTop, uRate, uShifted, uMovers, uRim, uTurn; // uTurn: 1 = the clock moves; uMovers: 1 = somebody moves in this picture or the one before; uRim: 1 = outlines are followed with their steam
uniform vec4 uWater;                      // height of the eye, size of a ripple times the focal length in pixels, the least that water moves, metres over which uWaterTop fades
uniform vec4 uPace;                       // seconds per picture, seconds that near water remembers, seconds per metre of distance that far water remembers, share of spray that is new in each picture
float D(ivec2 p){ return texelFetch(tDepth, clamp(p, ivec2(0), ivec2(uSize.xy) - 1), 0).r; }
float lin(float d){ return uNearFar.x * uNearFar.y / (uNearFar.y - d * (uNearFar.y - uNearFar.x)); }
void main(){
  ivec2 p = ivec2(gl_FragCoord.xy);
  vec4 s = texelFetch(tScene, p, 0); vec3 c = s.rgb;
  if (bad(c)) c = vec3(0.0);
  c = min(c, vec3(4000.0));
  vec3 bare = enc(c); float d0 = D(p), T = 1.0;
  ${call}
  if (bad(c)) c = vec3(0.0);
  oColor = vec4(clamp(c, 0.0, 4000.0), clamp(T, 0.0, 1.0));
  if (uTurn > 0.5 && d0 >= 1.0) oColor.a = -max(oColor.a, 1e-3);             // the minus sign says: sky (see turn in RESOLVE)

  vec4 k = vec4(D(p + ivec2(-1, -1)), D(p + ivec2(1, -1)), D(p + ivec2(-1, 1)), D(p + ivec2(1, 1))); float d = min(d0, min(min(k.x, k.y), min(k.z, k.w)));
  float z0 = lin(d0), z = lin(d);
  vec2 ndc = (gl_FragCoord.xy - uJitter) * uSize.zw * 2.0 - 1.0;
  // What moves by itself: the surface of the water. uWaterTop lies just above it. (It used to lie 12 cm higher, at the paving: the lowest part of every
  // pool wall, the lane ropes and the waist of whoever stands in the water counted as water, got no help from the pictures before, and stone, tiles
  // and skin flickered with every subpixel shift.)
  float wy = dot(uWorldY, vec4(ndc * z0, z0, 1.0)), wet = 1.0 - smoothstep(uWaterTop - uWater.w, uWaterTop, wy);
  // How much of its past water may keep is a matter of time, not of pictures: half of each new picture, as it used to be, is a memory of 24 ms at 60
  // pictures a second and of 8 ms on a fast screen, too short to hide the subpixel shift, so glints, the water line and tile joints under water
  // alternated. Near water remembers uPace.y seconds. Far away its pattern crosses a pixel more slowly (uPace.z seconds per metre), and one pixel
  // holds many ripples there (uWater.y * height of the eye / distance squared = size of a ripple over the length of water in a pixel): what it shows
  // on the whole changes slowly, a single sample of it is noise.
  wet *= max(min(uWater.y * max(uWater.x - wy, 0.05) / (z0 * z0), 1.0) * min(2.0 - 2.0 * exp(-uPace.x / max(uPace.y, z0 * uPace.z)), 1.0), uWater.z);
  // Spray lowers the alpha of the scene target. It is written as 1 + its share: unlike water it has no edge to its neighbours (see RESOLVE).
  float spray = clamp(1.0 - s.a, 0.0, 1.0) * uPace.w, moving = spray > wet ? 1.0 + 0.999 * spray : wet;
  // Somebody who moves: what is nearest decides, so his outline goes with him.
  vec2 own = vec2(0.0); bool mover = false;
  if (uMovers > 0.5){
    float a = s.a; if (d < d0) a = texelFetch(tScene, clamp(p + (d == k.x ? ivec2(-1, -1) : d == k.y ? ivec2(1, -1) : d == k.z ? ivec2(-1, 1) : ivec2(1, 1)), ivec2(0), ivec2(uSize.xy) - 1), 0).a;
    if (a >= 2.0){ mover = true; moving = a; own = motionOf(a); }
  }
  // At an outline the samples of one texel fall now on the near thing, now on what lies behind it, and what lies behind stands in the steam:
  // a dark railing bar or a leaf before lit steam differs from it far more than the bare surfaces do. There the brightness with the steam is followed.
  float zf = lin(max(d0, max(max(k.x, k.y), max(k.z, k.w)))); bool rim = uRim > 0.5 && zf > z * 1.07 + 0.05;
  float y = dot(rim ? enc(c) : bare, vec3(0.25, 0.5, 0.25)), m = y, v = 0.0;
  if (uPrev.z > 0.5){
    vec2 q = gl_FragCoord.xy; float was = z, step_ = 0.0; bool seen = true;
    if (uPrev.w < 0.5){
      vec4 pc = uToPrev * vec4(ndc * z, z, 1.0); vec2 pv = pc.xy / pc.w * 0.5 + 0.5; was = pc.w;
      seen = pc.w > 0.0 && all(greaterThan(pv, vec2(0.0))) && all(lessThan(pv, vec2(1.0)));
      q = pv * uPrev.xy; step_ = length((pv - ndc * 0.5 - 0.5) * uSize.xy);
    }
    q -= own; vec4 a = texelFetch(tPrevAux, clamp(ivec2(q), ivec2(0), ivec2(uPrev.xy) - 1), 0);
    bool hid = uPrev.w < 0.5 && (!seen || a.x < was * 0.93 - 0.05);     // something nearer stood here, or it was outside the picture
    // Did the two really slide past each other? When you walk, a far wall hardly moves, yet a statue in front of it uncovers a strip of it.
    float slide = step_;
    if (hid && seen){ vec4 pn = uToPrev * vec4(ndc * a.x, a.x, 1.0), pc = uToPrev * vec4(ndc * z, z, 1.0); slide = max(length((pn.xy / pn.w - pc.xy / pc.w) * 0.5 * uSize.xy) * 8.0, step_); }
    if (uMovers > 0.5){                                              // he has come out from behind something, or somebody who was in front has gone on
      bool him = a.w >= 2.0; vec2 went = him && !mover ? motionOf(a.w) : own;
      if (dot(went, went) > 0.5 && (mover ? !him || a.x < z - 0.10 - 0.01 * z : him)){ hid = true; slide = 9.0; }
    }
    if (hid && slide > 2.0) v = -1e-5;                               // certain: start again
    else { float m0 = a.y >= 1.5 ? a.y - 2.0 : a.y, dy = y - m0; m = m0 + uRate * dy; v = (1.0 - uRate) * (abs(a.z) + uRate * dy * dy); if (hid) v = -v - 1e-4; }
  }
  oAux = vec4(z, rim ? m + 2.0 : m, v, moving);
}`;

// Which of the 3 x 3 low-resolution neighbours are read: the four around the output pixel's centre plus the other two of the
// cross (6), or all of them (9). s points from the nearest sample towards the output pixel.
const TAPS = { 6: ['0,0', 's.x,0', '0,s.y', 's.x,s.y', '-s.x,0', '0,-s.y'], 9: ['0,0', '1,0', '-1,0', '0,1', '0,-1', '1,1', '-1,1', '1,-1', '-1,-1'] };
// The texels around the one that holds an output pixel: their statistics count for it, too (see `seen` and `calm`).
const AROUND = { 6: ['1,0', '-1,0', '0,1', '0,-1'], 9: ['1,0', '-1,0', '0,1', '0,-1', '1,1', '-1,1', '1,-1', '-1,-1'] };
const RESOLVE = taps => PREC + ENCODE + MOTION + /* glsl */`
in vec2 vUv;
layout(location = 0) out vec4 oHist;
uniform sampler2D tCur, tAux, tHist, tFog, tFogPrev;
uniform float uTurn, uBrief;              // 1 = the clock of the courtyard moves; pictures that count beside the sky meanwhile
uniform vec4 uSize, uOut;                 // W, H, 1/W, 1/H and cw, ch, 1/cw, 1/ch
uniform vec2 uJitter;
uniform vec4 uMode;                       // history usable, camera has not moved, refresh (a light was switched), pictures per sixtieth of a second (1 to 3): so many times more are kept while the camera stands
uniform vec4 uTune;                       // collected weight standing still / moving, clip width standing still / moving
uniform vec4 uKern;                       // sharpness of the sample kernel in output pixels, share of the running deviation standing still / moving, sharpness of the history filter
uniform vec2 uAround;                     // 1 = the texels around count, too; sharpness of the history filter while the view moves slowly
uniform mat4 uToPrev;
vec3 toY(vec3 c){ float a = 0.5 * (c.r + c.b); return vec3(0.5 * (a + c.g), 0.5 * (c.r - c.b), 0.5 * (c.g - a)); }
vec3 toRGB(vec3 c){ float a = c.x - c.z; return vec3(a + c.y, c.x + c.z, a - c.y); }
vec4 H(vec2 p){ return textureLod(tHist, p, 0.0); }
void main(){
  vec2 px = gl_FragCoord.xy, uv = px * uOut.zw, pr = uv * uSize.xy + uJitter, ratio = uOut.xy * uSize.zw;
  ivec2 lim = ivec2(uSize.xy) - 1, b = clamp(ivec2(floor(pr)), ivec2(0), lim);
  vec2 f = pr - vec2(b) - 0.5; ivec2 s = ivec2(f.x < 0.0 ? -1 : 1, f.y < 0.0 ? -1 : 1);
  // Over the pictures the samples of one texel are spread over that texel's area, so its statistics belong to the area, not to the shifted sample.
  ivec2 at = ivec2(uv * uSize.xy); vec4 aux = texelFetch(tAux, at, 0), now = texelFetch(tCur, b, 0); now.a = abs(now.a);
  // seen: what this place has shown lately (running variance). An output pixel collects the samples of every texel around it, not only of its own:
  // beside a thin bar its own texel may never meet the bar while the neighbour's samples keep bringing it in. Then the history held the bar, the
  // statistics said that nothing ever changes here, the history was cut back in every picture without the bar and rose again in the next one with
  // it: railings, window bars and tile joints flickered in a picture that stood still. So the largest variance of the texels around counts.
  // calm: in the same way water counts as moving only where all the texels around are water. At its edge (a wall, a body, a rope) the flag came
  // and went with the subpixel shift, and the outline with it. Spray and people who move keep their own flag.
  // Variances that were taken with the steam (outlines, y from 2 on) count as they are, the others in the measure that the steam lets through.
  float rim = aux.y >= 1.5 ? abs(aux.z) : 0.0, seen = aux.y >= 1.5 ? 0.0 : abs(aux.z), calm = min(aux.w, 1.0);
  if (uAround.x > 0.5){ vec4 q = vec4(0.0);
    ${AROUND[taps].map(o => `q = texelFetch(tAux, clamp(at + ivec2(${o}), ivec2(0), lim), 0); if (q.y >= 1.5) rim = max(rim, abs(q.z)); else seen = max(seen, abs(q.z)); calm = min(calm, q.w);`).join('\n    ')}
  }
  if (aux.w > 1.0) calm = aux.w - 1.0;

  // ---- where this place was in the picture before
  bool mover = aux.w >= 2.0; vec2 own = mover ? motionOf(aux.w) * ratio : vec2(0.0);       // somebody who moves on his own
  vec2 pv = uv; float n = 0.0, speed = 0.0; vec3 h = vec3(0.0);
  if (uMode.x > 0.5){
    vec4 q;
    if (uMode.y > 0.5 && dot(own, own) < 0.01) q = texelFetch(tHist, ivec2(px), 0);          // standing still: the same pixel, no blur
    else {
      vec2 ndc = uv * 2.0 - 1.0; vec4 pc = uToPrev * vec4(ndc * aux.x, aux.x, 1.0);
      pv = pc.xy / pc.w * 0.5 + 0.5 - own * uOut.zw; speed = length((pv - uv) * uOut.xy);
      // Catmull-Rom in five bilinear reads (Jimenez 2016): keeps the picture sharp while it is moved around. Only with a = 0.5 does this curve put a
      // slope back exactly where it was; the sharper one (uKern.w) lands up to 0.04 pixels beside it. That is nothing for the few pictures that are
      // kept while the view moves fast, but a view that drifts slowly (somebody who floats in a pool) keeps twenty and more of them: their detail
      // slid ahead of the walls by a pixel and swam there. So the sharper curve is only used from a third of a pixel per picture on.
      vec2 P = pv * uOut.xy, c = floor(P - 0.5) + 0.5, g = P - c, g2 = g * g, g3 = g2 * g;
      float a = mix(uAround.y, uKern.w, smoothstep(0.2, 0.4, speed)); vec2 w0 = a * (2.0 * g2 - g3 - g), w1 = (2.0 - a) * g3 - (3.0 - a) * g2 + 1.0, w2 = (a - 2.0) * g3 + (3.0 - 2.0 * a) * g2 + a * g, w3 = a * (g3 - g2), w12 = w1 + w2;
      vec2 t12 = (c + w2 / w12) * uOut.zw, t0 = (c - 1.0) * uOut.zw, t3 = (c + 2.0) * uOut.zw;
      vec4 mid = H(t12); float k0 = w12.x * w0.y, k1 = w0.x * w12.y, k2 = w12.x * w12.y, k3 = w3.x * w12.y, k4 = w12.x * w3.y;
      vec3 e = enc(H(vec2(t12.x, t0.y)).rgb) * k0 + enc(H(vec2(t0.x, t12.y)).rgb) * k1 + enc(mid.rgb) * k2 + enc(H(vec2(t3.x, t12.y)).rgb) * k3 + enc(H(vec2(t12.x, t3.y)).rgb) * k4;
      q = vec4(dec(clamp(e / (k0 + k1 + k2 + k3 + k4), 0.0, 0.9995)), mid.a);
      if (pc.w <= 0.0 || any(lessThan(pv, vec2(0.0))) || any(greaterThan(pv, vec2(1.0)))) q.a = 0.0;
    }
    n = q.a;
    // The steam moves, the wall behind it does not: take the change of the steam since the last picture into the history.
    // f1, f0: small blurred steam pictures of now and then; here lies g times as much steam as on average around here.
    vec4 f1 = textureLod(tFog, uv, 0.0), f0 = textureLod(tFogPrev, pv, 0.0);
    float g = clamp((1.0 - now.a) / max(1.0 - f1.a, 0.004), 0.0, 1.5), gone = clamp(f1.a / max(f0.a, 0.02), 0.5, 2.0);
    h = enc(q.rgb); h += clamp(enc(max(q.rgb * (1.0 + g * (gone - 1.0)) + g * (f1.rgb - f0.rgb * gone), 0.0)) - h, -0.05, 0.05);
  }
  float move = min(speed * 3.0, 1.0), wild = mover ? 0.15 : calm;
  if (aux.z < 0.0) n *= aux.z > -5e-5 ? 0.0 : 1.0 - smoothstep(0.2, 1.2, speed);        // newly uncovered
  n = min(n, mix(uTune.x * (uMode.y > 0.5 ? uMode.w : 1.0), uTune.y / (1.0 + 0.03 * speed), move)) * (1.0 - 0.85 * uMode.z);

  // ---- current samples, weighted by their distance from the output pixel. Little history: a wide kernel that interpolates.
  float full = clamp(n * 1.5, 0.0, 1.0) * (1.0 - 0.4 * wild);
  vec2 K = mix(vec2(2.0), uKern.x * ratio * ratio, full);
  vec3 sum = vec3(0.0), m1 = vec3(0.0), m2 = vec3(0.0); float ws = 0.0, wm = 0.0;
  { ivec2 o; vec2 d; vec3 c; float w;
    ${TAPS[taps].map((t, i) => `o = ivec2(${t}); d = vec2(o) - f; c = toY(enc(${i ? 'texelFetch(tCur, clamp(b + o, ivec2(0), lim), 0)' : 'now'}.rgb)); w = exp(-dot(d * d, K)); sum += c * w; ws += w; wm = max(wm, w); m1 += c; m2 += c * c;`).join('\n    ')}
  }
  vec3 cur = sum / max(ws, 1e-6); m1 /= ${taps}.0;
  // turn: when night falls the sky loses its light within seconds. Beside a roof the limits below are wide (sky and roof both lie within them), so there the
  // past of forty pictures stayed: a blue line along every outline. While the clock moves, whatever has sky beside it remembers 0.12 seconds only.
  if (uTurn > 0.5){
    float open = 0.0; for (int i = 0; i < 9; i++) if (texelFetch(tCur, clamp(b + ivec2(i % 3, i / 3) - 1, ivec2(0), lim), 0).a < 0.0) open = 1.0;
    if (open > 0.5) n = min(n, uBrief);
  }
  vec3 sd = sqrt(max(m2 / ${taps}.0 - m1 * m1, 0.0));
  // ---- the history may differ from the current neighbourhood by its spread, plus what this place has shown lately: a bar thinner
  // than a sample is missing from most pictures, yet it is there
  float late = max(sqrt(seen) * now.a, sqrt(rim)) * (1.0 - wild) * mix(uKern.y, uKern.z, smoothstep(0.0, 1.5, speed)) * (1.0 - smoothstep(4.0, 24.0, speed));
  vec3 r = sd * mix(uTune.z, uTune.w, max(move, wild)) + vec3(1.0, 0.7, 0.7) * late + 0.003;
  vec3 hy = toY(h), off = hy - m1, a = abs(off) / r; float t = max(a.x, max(a.y, a.z));
  if (t > 1.0){ hy = m1 + off / t; n *= mix(1.0, 0.35, clamp((t - 1.0) * 0.5, 0.0, 1.0)); }
  float w = max(wm, 0.02), k = w / (n + w);
  k = max(k, wild * 0.5);                                  // water shows its own small ripples: too much of the past would smear them
  vec3 col = toRGB(mix(hy, cur, k));
  oHist = vec4(dec(clamp(col, 0.0, 0.9995)), min(n + w, 160.0));
}`;

// Jitter: Halton (2, 3). Any stretch of it is evenly spread, and because it does not repeat for a long time, a standing picture
// keeps getting finer.
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
export function jitterOf(index, out = new THREE.Vector2(), period = 1024) {
  const i = index % period + 1;
  return out.set(halton(i, 2) - 0.5, halton(i, 3) - 0.5);
}

export class Temporal {
  // exposureVert: GLSL for `float exposureOf()` with its uniforms (post.js), shared so that both agree on what is bright
  constructor({ exposureVert = 'float exposureOf(){ return 1.0; }', exposureUniforms = {}, taps = 9 } = {}) {
    this.vert = SCREEN_VERT.replace('void main(){', `flat out float vE;\n${exposureVert}\nvoid main(){ vE = exposureOf();`);
    this.exposureUniforms = exposureUniforms; this.taps = taps;
    this.w = this.h = this.cw = this.ch = 0;
    // weight of the history standing still; how many deviations it may stray from the current neighbourhood, standing still and moving
    this.still = 40; this.frames = 4; this.clip = [2, 1.25]; this.kern = new THREE.Vector4(4, 4, 1.5, 0.7); this.tune = new THREE.Vector4();   // frames: pictures that are averaged while the camera moves
    this.period = 1024; this.waterTop = -0.134; this.waterFade = 0.01;                // metres: what lies lower is water and moves. The water lies at -0.15 (layout.water_y); main.js may set waterTop = layout.water_y + 0.016
    // Water. keep: seconds that near water remembers (0: half of every new picture whatever the frame rate, as it was). speed: metres a second at which
    // its pattern travels, blur: pixels it may travel within the time that a pixel remembers; together they say how much longer far water remembers.
    // ripple: metres; a pixel that covers more water than this along the view keeps more of its past (0: all water alike). least: the least that is
    // left of "moving". spray: seconds that spray is remembered.
    this.water = { keep: 0.05, speed: 0.4, blur: 1.5, ripple: 0.06, least: 0.12, spray: 0.024 };
    this.around = true;                                                               // the texels around an output pixel count for it, too (RESOLVE: seen, calm)
    this.rim = true;                                                                  // at outlines the brightness with the steam is followed (COMPOSITE: rim)
    this.slowCurve = 0.5;                                                             // sharpness of the history filter while the view moves slowly: 0.5 is exact
    this.turning = false;                                                             // the clock moves: less of the past beside the sky (RESOLVE: turn)
    this.byTime = true; this.dt = 1 / 60;                                             // on a fast screen as many more pictures are kept: the same span of time
    const half = (n = 1, filter = THREE.LinearFilter) => new THREE.WebGLRenderTarget(4, 4, { count: n, type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, generateMipmaps: false, minFilter: filter, magFilter: filter });
    this.low = [half(2, THREE.NearestFilter), half(2, THREE.NearestFilter)]; this.hist = [half(), half()]; this.soft = [half(), half()]; this.softValid = false;
    this.mSoft = screenPass(SOFT, { tFog: { value: null } });
    this.noFog = new THREE.DataTexture(new Uint16Array([0, 0, 0, 0x3c00]), 1, 1, THREE.RGBAFormat, THREE.HalfFloatType); this.noFog.needsUpdate = true;
    this.toPrev = new THREE.Matrix4(); this.worldY = new THREE.Vector4(); this.waterInfo = new THREE.Vector4(); this.pace = new THREE.Vector4(); this.aroundInfo = new THREE.Vector2(); this.P = new THREE.Matrix4(); this.Pi = new THREE.Matrix4();
    this.size = new THREE.Vector4(); this.out = new THREE.Vector4();
    this.valid = this.auxValid = this.steady = false; this.flip = 0; this.refresh = 0; this.prevAuxSize = new THREE.Vector2(1, 1);
    this.fogPrev = null; this.mComp = this.mRes = null; this.key = null;
  }

  setSize(w, h, cw, ch) {
    if (w !== this.w || h !== this.h) { this.w = w; this.h = h; for (const t of this.low) t.setSize(w, h); this.auxValid = false; }   // the canvas-sized history survives a change of render size
    if (cw !== this.cw || ch !== this.ch) { this.cw = cw; this.ch = ch; for (const t of this.hist) t.setSize(cw, ch); this.valid = false; }
    this.size.set(w, h, 1 / w, 1 / h); this.out.set(cw, ch, 1 / cw, 1 / ch);
  }
  // Forget the past: after a cut to another place.
  reset() { this.valid = this.auxValid = false; }
  // Something about the light changed everywhere at once: trust the history much less for this picture.
  touch() { this.refresh = 1; FRAME.still = 0; }

  // Before anything is drawn: shifts the camera by a fraction of a pixel and publishes the matrices of this picture.
  begin(camera, index, dt = 1 / 60, on = true) {
    camera.updateMatrixWorld(); const F = FRAME, V = F.viewProj, L = F.prevViewProj;
    L.copy(V); V.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    if (!this.valid) L.copy(V);
    this.steady = this.valid && V.elements.every((v, i) => Math.abs(v - L.elements[i]) < 1e-7 * (1 + Math.abs(v)));
    if (this.steady) L.copy(V);
    F.still = this.steady && !this.refresh ? F.still + dt : 0;
    // point given by ndc * z, z, 1 -> clip space of the picture before; and its height in the world
    const e = camera.projectionMatrix.elements, D = this.toPrev.set(1 / e[0], 0, e[8] / e[0], 0, 0, 1 / e[5], e[9] / e[5], 0, 0, 0, -1, 0, 0, 0, 0, 1).premultiply(camera.matrixWorld), k = D.elements;
    this.worldY.set(k[1], k[5], k[9], k[13]); D.premultiply(L);
    if (dt > 0) this.dt += (Math.min(Math.max(dt, 0.5 * this.dt), 2 * this.dt) - this.dt) * 0.1;      // the pace of the pictures: one that hangs counts little; time stands still (photo mode, tests): the pace before

    F.index = index; F.size.set(this.w, this.h);
    if (on) jitterOf(index, F.jitter, this.period); else F.jitter.set(0, 0);
    this.P.copy(camera.projectionMatrix); this.Pi.copy(camera.projectionMatrixInverse); this.jittered = true;
    e[8] -= 2 * F.jitter.x / this.w; e[9] -= 2 * F.jitter.y / this.h; camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    F.mipBias = Math.log2(this.w / this.cw) - (on ? 0.5 : 0);
    FRAME_UNIFORMS.uFrame.value = index; FRAME_UNIFORMS.uMipBias.value = F.mipBias;
  }
  // After the last pass that needs the shifted camera.
  end(camera) { if (this.jittered) { camera.projectionMatrix.copy(this.P); camera.projectionMatrixInverse.copy(this.Pi); this.jittered = false; } }

  // fogGLSL: functions, call: statement that changes vec3 c and sets float T, the transmittance (it may use d0, vUv, uProjInv, tFog, tFogAux and lin()).
  compositeMaterial(fogGLSL, call, extra = {}) {
    const key = call + '\u0001' + fogGLSL; if (key === this.key) return this.mComp;
    this.key = key; this.mComp?.dispose(); const u = v => ({ value: v });
    return this.mComp = screenPass(COMPOSITE(fogGLSL, call), { ...this.exposureUniforms, tScene: u(null), tDepth: u(null), tFog: u(null), tFogAux: u(null), tPrevAux: u(null), uSize: u(this.size), uPrev: u(new THREE.Vector4()), uWorldY: u(this.worldY), uWater: u(this.waterInfo), uPace: u(this.pace),
      uJitter: u(FRAME.jitter), uNearFar: u(new THREE.Vector2()), uToPrev: u(this.toPrev), uProjInv: u(new THREE.Matrix4()), uWaterTop: u(this.waterTop), uRate: u(0.1), uShifted: u(1), uMovers: u(0), uRim: u(1), uTurn: u(0), ...extra }, { vertexShader: this.vert });
  }
  resolveMaterial() {
    if (this.mRes && this.mRes.userData.taps === this.taps) return this.mRes;
    this.mRes?.dispose(); const u = v => ({ value: v });
    this.mRes = screenPass(RESOLVE(this.taps), { ...this.exposureUniforms, tCur: u(null), tAux: u(null), tHist: u(null), tFog: u(null), tFogPrev: u(null), uTurn: u(0), uBrief: u(40), uSize: u(this.size), uOut: u(this.out), uJitter: u(FRAME.jitter), uMode: u(new THREE.Vector4()), uTune: u(this.tune), uKern: u(this.kern), uAround: u(this.aroundInfo), uToPrev: u(this.toPrev) }, { vertexShader: this.vert });
    this.mRes.userData.taps = this.taps; return this.mRes;
  }

  // Steam over the scene at render size. draw(material, target) renders one full-screen pass. Returns the target: [0] picture, [1] helper.
  composite(draw, { scene, depth, camera, fog, fogAux, material }) {
    const from = this.low[this.flip], to = this.low[this.flip ^= 1], c = material.uniforms, none = this.noFog;
    c.tScene.value = scene; c.tDepth.value = depth; c.tFog.value = fog || none; c.tFogAux.value = fogAux || none; c.tPrevAux.value = from.textures[1];
    c.uPrev.value.set(from.width, from.height, this.valid && this.auxValid ? 1 : 0, this.steady ? 1 : 0); c.uNearFar.value.set(camera.near, camera.far); c.uProjInv.value.copy(camera.projectionMatrixInverse); c.uWaterTop.value = this.waterTop; c.uMovers.value = FRAME.movers; c.uRim.value = this.rim ? 1 : 0; c.uTurn.value = this.turning ? 1 : 0;
    const W = this.water, focal = 0.5 * this.h * camera.projectionMatrix.elements[5], timed = W.keep > 0;       // focal length in pixels of the drawn picture
    this.waterInfo.set(camera.matrixWorld.elements[13], timed && W.ripple > 0 ? W.ripple * focal : 1e9, timed ? W.least : 1, Math.max(this.waterFade, 1e-3));
    this.pace.set(timed ? this.dt : 1, timed ? W.keep : 1e-3, timed && W.speed > 0 ? W.blur / (W.speed * focal) : 0, timed ? Math.min(2 - 2 * Math.exp(-this.dt / W.spray), 1) : 1);
    draw(material, to); return to;
  }
  // Composite, then the upscaled picture (linear HDR, canvas size).
  run(draw, o) {
    const to = this.composite(draw, o), { fog } = o, r = this.resolveMaterial().uniforms, none = this.noFog, a = this.hist[0], b = this.hist[1]; this.hist = [b, a];   // hist[0] is always the newest
    r.tCur.value = to.textures[0]; r.tAux.value = to.textures[1]; r.uBrief.value = Math.min(Math.max(0.12 / this.dt, 1.5), 40); r.uTurn.value = this.turning ? 1 : 0; r.tHist.value = a.texture; r.tFog.value = r.tFogPrev.value = none;
    if (fog) {
      const sw = Math.max(2, Math.ceil(fog.image.width / 4)), sh = Math.max(2, Math.ceil(fog.image.height / 4)), [s0, s1] = this.soft; this.soft = [s1, s0];
      if (s1.width !== sw || s1.height !== sh) s1.setSize(sw, sh);
      this.mSoft.uniforms.tFog.value = fog; draw(this.mSoft, s1); r.tFog.value = s1.texture; r.tFogPrev.value = this.valid && this.softValid ? s0.texture : s1.texture;
    }
    this.softValid = !!fog;
    // What one picture contributes to a canvas pixel on average: the kernel's mean over the area of one drawn sample.
    const k = this.kern.x, mean = q => { let s = 0; for (let i = 0; i < 16; i++) s += Math.exp(-k * ((i + 0.5) / 16 * q / 2) ** 2); return s / 16; };
    // A screen that shows up to three times as many pictures a second keeps as many more of them, standing and in fast motion: the same span of
    // time, less of each picture's noise. (Not while the view drifts slowly: there a longer memory would wash the detail out.)
    const fast = this.byTime ? THREE.MathUtils.clamp(1 / (60 * this.dt), 1, 3) : 1;
    this.tune.set(this.still, this.frames * fast * mean(this.cw / this.w) * mean(this.ch / this.h), ...this.clip);
    r.uMode.value.set(this.valid ? 1 : 0, this.steady ? 1 : 0, this.refresh, fast); this.aroundInfo.set(this.around ? 1 : 0, this.slowCurve);
    draw(this.mRes, b); this.valid = this.auxValid = true; this.refresh = 0;
    return b.texture;
  }
  get texture() { return this.hist[0].texture; }
  get aux() { return this.low[this.flip].textures[1]; }
  dispose() { for (const t of [...this.low, ...this.hist, ...this.soft]) t.dispose(); this.mSoft.dispose(); this.mComp?.dispose(); this.mRes?.dispose(); this.noFog.dispose(); }
}
