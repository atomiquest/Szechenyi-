// Steam over the hot pools, lit by the shared light model (lighting.js).
//
// How a picture is made:
//   1. bake     The shape of the steam lives in a small 3D texture that lies over one half pool (the other half pool shows it
//               mirrored). A few of its layers are renewed per picture: first the density, then how much light reaches each
//               spot through the steam from the big floodlight, from the low lamps and from the sky. Costly maths sits here,
//               where it runs a few ten thousand times and not once for every step of every ray.
//   2. march    One ray per pixel, at `scale` x picture size. It only walks where steam can be: through the volume, and once
//               through the thin sheet of mist on the water, whose thickness has a closed form. Inside a floodlight's beam
//               each step looks into that floodlight's shadow map, so statue, posts and bars cut dark shafts into the steam.
//   3. resolve  Takes the noise out and keeps outlines clean: fog_resolve.js. In photo mode (FRAME.photo) this step is left out.
// The final composite calls fogUpsample() (FOG_APPLY_GLSL) at full resolution:  colour = colour * fog.a + fog.rgb
import * as THREE from 'three';
import { LIGHT_GLSL, SPOT_N } from './lighting.js';
import { FRAME } from './frame.js';
import { FogResolve, FOG_APPLY_GLSL, FOG_FAR as T_MAX } from './fog_resolve.js';

export { FOG_APPLY_GLSL };

const GLOBE_N = 10;                 // lamp globes that get a halo in closed form
const TOP = 9.0;                    // metres above the water where the last rags vanish; the volume ends there
const PLAN = { x: 80, z: 72, nx: 320, nz: 144 };   // map of the distance to the water's edge: |x| 0..80, z -36..36
const SIGMA = 0.55;                 // extinction per metre that the brightest value in the volume stands for
const LIFE = 5.5;                   // seconds that one generation of wisps lives
const LAMP_COLOR = [1.0, 0.70, 0.40], LAMP_POWER = 5.2;   // same numbers as in lighting.js buildLampVolume
const STEAM = {                     // floodlights in the steam: strength, colour
  roof: [1140, [1.0, 0.76, 0.42]], wing: [1800, [1.0, 0.71, 0.30]], fence: [4760, [1.0, 0.72, 0.36]], leda: [2160, [1.0, 0.73, 0.38]],
};
const GLOW = [1.0, 0.60, 0.045];    // the round glow about a floodlight seen through steam
const f = v => { const s = String(v); return /[.e]/.test(s) ? s : s + '.0'; };

// ---------------------------------------------------------------- shaders
const PREC = /* glsl */`
precision highp float; precision highp int;
precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
`;
const VERT = /* glsl */`
in vec3 position; out vec2 vUv;
void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

// ---- 1a. Density of one layer of the volume. Everything that shapes the banks and rags is here.
const DENSITY = PREC + /* glsl */`
in vec2 vUv; out vec4 outColor;
uniform sampler3D uNoise;              // r billows, g b smaller puffs, a curled threads
uniform vec4 uMean, uGain;             // bring any noise set to mean 0, deviation 1
uniform float uH, uTime;               // height of this layer above the water, seconds
uniform vec2 uWind;                    // metres per second
uniform vec4 uForm;                    // -, wisps, height, turbulence
uniform float uFine;                   // strength of the second, finer octave
uniform vec4 uDrum;                    // statue: x, z, radius and height of its drum
uniform vec3 uBox;
uniform sampler2D uPlan;               // metres to the water's edge, positive over the water: r right half pool, g swim pool, b left half pool (halves in |x|)
uniform vec4 uInlet;                   // two places where the hottest water flows in

// A steady eddy field without sources (ABC flow): stirs the steam but never piles it up.
vec3 eddies(vec3 p, vec3 a, vec3 b){ return sin(p.zxy + a) + cos(p.yzx + b); }
vec3 flow(vec3 p){
  vec3 u = 0.17 * eddies(p * 1.10, uTime * vec3(0.31, 0.27, 0.23), uTime * vec3(-0.21, -0.29, -0.33));
  vec3 r = vec3(0.8 * p.x + 0.6 * p.z, p.y, 0.8 * p.z - 0.6 * p.x) * 2.6;
  vec3 w = 0.12 * eddies(r, 4.0 + uTime * vec3(-0.61, 0.47, 0.53), 1.3 + uTime * vec3(0.43, -0.57, 0.49));
  u += vec3(0.8 * w.x - 0.6 * w.z, w.y, 0.8 * w.z + 0.6 * w.x);
  float free = smoothstep(0.0, 1.4, p.y);
  u *= uForm.w * (0.35 + 0.65 * free);
  vec2 wind = uWind * (0.3 + 0.7 * smoothstep(0.0, 3.0, p.y));
  vec2 c = p.xz - uDrum.xy; float r2 = max(dot(c, c), 2.0);                 // the air divides before the drum of the statue
  if (p.y < uDrum.w + 0.6) wind -= (2.0 * dot(wind, c) * c / r2 - wind) * 2.0 / r2;
  return u + vec3(wind.x, 0.18 + 0.50 * (1.0 - exp(-p.y / 1.2)), wind.y);
}
// One generation of wisps. It is born as plain noise and carried along by the flow until it dies, so blobs are drawn out
// into hooks and ribbons just as steam is. Two generations overlap; each fades in and out while the other is at its best.
vec4 wisps(vec3 p, float k){
  float gen = floor(k), age = (k - gen) * ${f(LIFE)};
  vec3 m = p - flow(p) * (0.5 * age);
  vec3 q = p - flow(m) * age + mod(gen, 61.0) * vec3(5.37, 3.11, 7.73);
  q = vec3(q.x * 0.083 + q.z * 0.023, q.z * 0.083 - q.x * 0.023, q.y * 0.052);
  vec4 n = (textureLod(uNoise, q, 0.0) - uMean) * uGain;
  if (uFine > 0.0) n += uFine * ((textureLod(uNoise, q.yxz * 2.83 + 0.37, 0.0) - uMean) * uGain);   // finer curls, only worth it in a fine volume
  return n;
}
float pick(vec3 q, float c){ vec4 n = (textureLod(uNoise, q, 0.0) - uMean) * uGain; return c < 0.5 ? n.r : n.a; }

void main(){
  vec3 p = vec3(uBox.x + uBox.y * vUv.x, uH, uBox.z * (2.0 * vUv.y - 1.0));
  float h = uH / uForm.z;                                                    // height in units of the look
  vec2 foot = p.xz - uWind * (uH / 0.55);                                    // where on the water this steam was born
  float in_ = textureLod(uPlan, vec2(foot.x / ${f(PLAN.x)}, 0.5 + foot.y / ${f(PLAN.z)}), 0.0).r;
  float src = smoothstep(-0.2 - 0.35 * h, 0.5 + 0.25 * h, in_);
  float mist = 0.0;
  if (src > 0.003){
    float k = uTime / ${f(LIFE)} + 0.8 * sin(p.x * 0.21 + 1.0) * sin(p.z * 0.17 + 0.4), a = fract(k);
    float w1 = 1.0 - abs(2.0 * a - 1.0), w2 = 1.0 - w1;
    vec4 n = (wisps(p, k) * w1 + wisps(p, k + 0.5) * w2) / sqrt(w1 * w1 + w2 * w2);
    float cell = pick(vec3(foot / 10.5, uTime * 0.012), 1.0);                // lines along which warm air gathers and lifts off
    float bank = pick(vec3(foot / 46.0 + 0.3, uTime * 0.006), 0.0);          // some parts of the pool steam hard, others hardly
    float high = smoothstep(0.8, 3.0, h);                                    // blobs below, threads above
    vec2 i1 = (p.xz - uInlet.xy) * vec2(1.0, 0.6), i2 = p.xz - uInlet.zw;
    float hot = 1.05 * exp(-dot(i1, i1) / 45.0) + 0.95 * exp(-dot(i2, i2) / 45.0);         // where the hottest water flows in: always some steam to catch the shadows
    float v = hot + mix(0.80, 0.55, high) * n.r + mix(0.40, 0.80, high) * n.a + 0.20 * n.g + 0.75 * cell + 0.95 * bank;
    // The threshold rises with height: a broken bank at the bottom, single plumes above it, then rags that shrink and vanish.
    float th = -0.62 + 0.60 * pow(h, 0.75);
    float body = smoothstep(th, th + mix(0.9, 1.1, high), v);
    body *= mix(0.50, 1.25, smoothstep(-0.9, 1.5, n.a + 0.4 * n.b));         // torn inside as well
    mist = body * (0.16 * exp(-h / 1.4) + 0.14 * exp(-h / 5.8)) * uForm.y * src;
  }
  // the fountain in front of the statue throws up fine spray
  vec2 s = p.xz - vec2(uDrum.x + 4.0, uDrum.y);
  mist += 0.07 * exp(-dot(s, s) / 5.0) * exp(-uH / 0.7);
  mist *= 1.0 - smoothstep(${f(TOP - 2.5)}, ${f(TOP)}, uH);
  mist *= smoothstep(0.0, 0.35, length(p.xz - uDrum.xy) - (uH < uDrum.w + 0.2 ? uDrum.z : 0.18));   // none inside the drum and the figure on it, little close to them
  outColor = vec4(sqrt(clamp(mist / ${f(SIGMA)}, 0.0, 1.0)), 0.0, 0.0, 1.0);
}
`;

const VOLUME_GLSL = /* glsl */`
uniform float uWaterY;
uniform vec3 uBox;                     // the volume lies over |x| = uBox.x .. uBox.x + uBox.y, z = -uBox.z .. uBox.z
// World position to volume coordinate. The square root puts many layers near the water, where the steam is densest.
vec3 volumeUv(vec3 p){
  return vec3((abs(p.x) - uBox.x) / uBox.y, 0.5 + 0.5 * p.z / uBox.z, sqrt(max(p.y - uWaterY, 0.0) / ${f(TOP)}));
}
`;

// ---- 1b. Light that reaches each spot of a layer through the steam around it.
const SHADE = PREC + VOLUME_GLSL + /* glsl */`
in vec2 vUv; out vec4 outColor;            // density, light from the big floodlight, light from the low lamps, light from the sky
uniform sampler3D tDensity;
uniform float uH, uThick;
uniform vec3 uBig, uLow;
float at(vec3 p){ float d = textureLod(tDensity, volumeUv(p), 0.0).r; return d * d; }
void main(){
  vec3 p = vec3(uBox.x + uBox.y * vUv.x, uH + uWaterY, uBox.z * (2.0 * vUv.y - 1.0));
  float d = textureLod(tDensity, vec3(vUv, sqrt(uH / ${f(TOP)})), 0.0).r;
  vec3 l = normalize(uBig - p);
  float a = at(p + l * 0.35) * 0.55 + at(p + l * 0.9) * 0.6 + at(p + l * 1.6) * 0.8 + at(p + l * 2.6) * 1.15 + at(p + l * 4.0) * 1.7 + at(p + l * 6.2) * 2.6;
  l = uLow - p; float far = length(l); l /= far;
  float b = at(p + l * min(0.35, far)) * 0.55 + at(p + l * min(0.95, far)) * 0.7 + at(p + l * min(1.8, far)) * 1.05 + at(p + l * min(3.1, far)) * 1.6 + at(p + l * min(5.2, far)) * 2.5;
  float c = at(p + vec3(0.0, 0.35, 0.0)) * 0.6 + at(p + vec3(0.0, 1.0, 0.0)) * 0.8 + at(p + vec3(0.0, 2.1, 0.0)) * 1.6;
  outColor = vec4(d, exp(-vec3(a, b, c) * ${f(SIGMA)} * uThick * vec3(1.0, 0.45, 1.0)));
}
`;

// ---- 2. The march.
const MARCH = PREC + LIGHT_GLSL + VOLUME_GLSL + /* glsl */`
in vec2 vUv;
layout(location = 0) out vec4 outFog;
layout(location = 1) out vec4 outNear;     // the same sums up to the nearest surface of the cell, outFog: up to the farthest (see fog_resolve.js)
layout(location = 2) out vec4 outDist;     // distance of the farthest and the nearest surface; mean distance of the scattered light in both
uniform sampler2D tDepth, uBlue;
uniform sampler3D uVol, uDetail;
uniform mat4 uProjInv, uCamWorld;
uniform vec3 uEye;
uniform vec2 uSize, uSubpixel;
uniform vec4 uSeed;                    // random offsets of this picture
uniform int uSteps;
uniform vec4 uLook;                    // density, sheet, erosion, seconds
uniform vec2 uWind;
uniform vec4 uPhase;                   // forward peak: height, width; back lobe, floor
uniform vec4 uGain;                    // beam, lamps, shadow depth, aureole
uniform sampler2D uPlan;
uniform vec2 uRing;                    // circle around the steam of a half pool: x of its centre, radius squared
uniform vec3 uGlow;                    // colour of the aureole
uniform float uInk, uReachFine;        // uReachFine: how far from the eye edges are torn into shreds
uniform vec3 uSkyAmb;
uniform vec3 uBeam[${SPOT_N}];             // colour x strength of each floodlight in the steam
uniform vec4 uToLamp[${SPOT_N}];           // direction from the eye to each floodlight, w = 1 when it is on
uniform float uReach[${SPOT_N}];           // the low lamps are drawn with a flatter falloff, so their shafts reach across the pool
uniform float uHaze;                   // droplets between the wisps, per metre
uniform vec3 uLens[${SPOT_N}];             // xy radius of the lamp's glass in shadow map units, z 1 / distance of what stands before it
uniform float uWiden[${SPOT_N}];
uniform vec4 uBehind;                  // direction in which the visitor's own shadow falls, w how much it matters here
uniform vec4 uFan;                     // direction in which the railing's lamp shines, w how well the visitor stands in line with it
uniform ivec2 uVisLights;              // the two floodlights in which the visitor's own shadow shows
uniform vec4 uGlobe[${GLOBE_N}];           // lamp globes: xyz, weight
const vec3 LAMP = vec3(${LAMP_COLOR.map(c => (c * LAMP_POWER).toFixed(3))});
const vec3 LUMA = vec3(0.3, 0.6, 0.1);
const vec2 NONE = vec2(1e6, -1e6);

// Start and end of the ray inside the steam over one half pool. side = +1: right, -1: left.
vec2 bankRange(vec3 v, float side, float tMax){
  vec3 o = vec3(uEye.x * side, uEye.y, uEye.z), d = vec3(v.x * side, v.yz);
  d = mix(d, vec3(1e-5), lessThan(abs(d), vec3(1e-5)));
  float a = (uWaterY - o.y) / d.y, b = (uWaterY + ${f(TOP)} - o.y) / d.y;
  vec2 r = vec2(max(min(a, b), 0.0), min(max(a, b), tMax));
  vec2 x = vec2(uBox.x - o.x, uBox.x + uBox.y - o.x) / d.x, z = vec2(-uBox.z - o.z, uBox.z - o.z) / d.z;
  r = vec2(max(r.x, max(min(x.x, x.y), min(z.x, z.y))), min(r.y, min(max(x.x, x.y), max(z.x, z.y))));
  vec2 c = o.xz - vec2(uRing.x, 0.0);
  float A = dot(d.xz, d.xz), B = dot(c, d.xz), q = B * B - A * (dot(c, c) - uRing.y);
  if (q <= 0.0) return NONE;
  q = sqrt(q);
  return vec2(max(r.x, (-B - q) / A), min(r.y, (-B + q) / A));
}

// Start and end of the ray inside floodlight i's cone.
vec2 coneRange(int i, vec3 v, float tMax){
  if (uBeam[i].g <= 0.0) return NONE;
  vec3 D = uSpotDir[i], co = uEye - uSpotPos[i];
  float c2 = uSpotCone[i].x * uSpotCone[i].x, vd = dot(v, D), cd = dot(co, D), vc = dot(v, co);
  float a = vd * vd - c2, b = vd * cd - vc * c2, c = cd * cd - dot(co, co) * c2, q = b * b - a * c;
  if (abs(a) < 1e-5) return vec2(0.0, tMax);
  if (q <= 0.0) return a > 0.0 ? vec2(0.0, tMax) : NONE;
  q = sqrt(q);
  float t0 = (-b - q) / a, t1 = (-b + q) / a;
  if (a < 0.0) return cd + 0.5 * (t0 + t1) * vd <= 0.0 ? NONE : vec2(t1, t0);     // crosses the cone; the test drops its mirror image
  return vd > 0.0 ? vec2(t1, tMax) : vec2(0.0, t0);
}

// Shadow map at q (not yet divided by q.w), 1 = lit. w: thin bars throw a slightly fuller shadow.
float lit(vec4 q, vec2 shift, float w){
  if (q.w < 0.02) return 0.0;
  vec3 s = vec3(q.xy / q.w + shift, q.z / q.w - 0.00003); float a = textureLod(uShadowAtlas, vec3(s.x + w, s.yz), 0.0);
  return w > 0.0 ? min(a, textureLod(uShadowAtlas, vec3(s.x - w, s.yz), 0.0)) : a;
}
// Light that floodlight i scatters towards the eye at p. self: what the steam lets through on the way to p.
// cut: where inside the step to look for shadows, metres from p along the ray. glass: three points on the lamp's glass.
void beam(int i, bool low, vec3 p, vec3 v, vec3 cut, float self, float broad, vec2 body, mat3x2 glass, inout vec3 L, inout vec2 seen){
  vec3 d = uSpotPos[i] - p;
  float d2 = dot(d, d), ds = sqrt(d2);
  vec3 l = d / ds;
  float cone = smoothstep(uSpotCone[i].x, uSpotCone[i].y, -dot(l, uSpotDir[i]));
  vec4 q = uSpotMat[i] * vec4(p, 1.0);
  if (cone <= 0.0 || q.w <= 0.0) return;
  // Each step looks from another point of the lamp's glass: edges get a penumbra that grows with the distance from whatever throws the shadow.
  // low: a lamp near the ground, whose shadows are narrower than a step is long. There it looks in three places.
  vec4 along = uSpotMat[i] * vec4(v, 0.0); vec2 lens = uLens[i].xy * max(uLens[i].z - 1.0 / ds, 0.0); float w = uWiden[i];
  float sh = low ? (lit(q + along * cut.x, lens * glass[0], w) + lit(q + along * cut.y, lens * glass[1], w) + lit(q + along * cut.z, lens * glass[2], w)) / 3.0 : lit(q, lens * glass[0], w);
  sh *= i == uVisLights.x ? body.x : i == uVisLights.y ? body.y : 1.0;
  // Close to the lens the inverse square would burn out into a ball and hide the shafts, so the steam sees a softer
  // source and gets that energy back at 6-25 m, where the shadows hang.
  vec3 E = uBeam[i] * (cone * uGain.x * (1.0 + 0.07 * min(ds, 22.0) + uReach[i] * d2) / (d2 + 18.0));
  float c = dot(l, v), off = 1.0 - c;
  float fwd = 1.0 / (1.0 + uPhase.y * off), back = 1.0 / (1.0 + 2.0 * (1.0 + c));
  float phase = uPhase.x * fwd * fwd + uPhase.z * back * back + uPhase.w;
  vec3 X = mix(E, vec3(1.14, 0.97, 0.70) * dot(E, LUMA), 0.10) * phase;     // light that bounces about in the steam loses colour
  float top = max(X.r, max(X.g, X.b));
  X *= broad / (1.0 + 1.1 * top);               // never white: detail and shadows survive next to a floodlight
  // Big droplets scatter only a few degrees off the beam: the round yellow glow about a lamp seen through steam.
  // Being part of the march it takes the shape of the rags, and whatever stands before the lamp cuts into it.
  float g0 = off * 3000.0, g1 = off * 230.0, g2 = off * 70.0, em = max(E.r, max(E.g, E.b));
  X += (em / (em + 0.6) * uGain.w) * (uGlow * (0.80 * exp(-g1 * sqrt(g1)) + 0.20 / (1.0 + g2 * g2)) + vec3(0.75, 1.10, 0.50) / (1.0 + g0 * g0));
  L += X * (sh * self);
  float e = dot(X, LUMA);
  seen += e * vec2(sh, 1.0 - sh);
}

float pool(vec2 q){                              // how much mist lies on the water here: 0 on dry ground
  vec3 d = textureLod(uPlan, vec2(abs(q.x) / ${f(PLAN.x)}, 0.5 + q.y / ${f(PLAN.z)}), 0.0).rgb;
  return max((q.x > 0.0 ? smoothstep(0.0, 0.7, d.r) : 0.6 * smoothstep(0.0, 0.7, d.b)), 0.10 * smoothstep(0.0, 1.0, d.g));
}
vec3 ambient(vec3 p){                            // sky, lamps, windows, glowing water
  vec3 li = lampLight(p);
  return li * uGain.y / (1.0 + 0.55 * li.r) + uSkyAmb;
}

void main(){
  // Nearest and farthest surface among the screen pixels that this cell covers.
  ivec2 px = ivec2(gl_FragCoord.xy), full = textureSize(tDepth, 0);
  vec2 cell = vec2(full) / uSize;
  ivec2 c0 = ivec2(floor(vec2(px) * cell + 0.002)), c1 = min(ivec2(ceil(vec2(px + 1) * cell - 0.002)) - 1, full - 1);
  float zN = 1.0, zF = 0.0;
  for (int k = 0; k < 16; k++){
    ivec2 q = c0 + ivec2(k & 3, k >> 2);
    if (q.x > c1.x || q.y > c1.y) continue;
    float z = texelFetch(tDepth, q, 0).x; zN = min(zN, z); zF = max(zF, z);
  }
  vec2 ndc = vUv * 2.0 - 1.0;
  vec4 e = uProjInv * vec4(ndc, zF * 2.0 - 1.0, 1.0), g = uProjInv * vec4(ndc, zN * 2.0 - 1.0, 1.0);
  float dF = length(e.xyz / e.w), dN = min(length(g.xyz / g.w), dF), tS = min(dF, ${f(T_MAX)}), tN = min(dN, tS);
  bool edge = tN < tS * 0.98;
  vec4 vj = uProjInv * vec4(ndc + uSubpixel * 2.0 / uSize, 1.0, 1.0);        // sub-pixel shift: smooth edges of shafts
  vec3 v = normalize(mat3(uCamWorld) * (vj.xyz / vj.w));
  outFog = outNear = vec4(0.0, 0.0, 0.0, 1.0); outDist = vec4(dF, dN, min(dF, 25.0), min(dN, 25.0));

  float side = uEye.x < 0.0 ? -1.0 : 1.0;
  vec2 A = bankRange(v, side, tS), B = bankRange(v, -side, tS);
  float lenA = A.y - A.x, lenB = B.y - B.x;
  bool inA = lenA > 0.02; int nB = lenB > 0.02 ? max(uSteps / 5, 3) : 0;
  vec4 rnd = fract(texelFetch(uBlue, px & 127, 0) + uSeed);

  // The sheet of mist on the water: exponential in height, so its thickness along the ray is known. One sample stands for it.
  float h0 = uEye.y - uWaterY, h1 = h0 + v.y * tS, low = min(h0, h1), K = max(abs(v.y), 2e-3) / 0.15;
  float tM = -1.0, odM = 0.0, odN = 0.0;                                      // odN: the part of the sheet that lies before the nearest surface
  if (low < 0.6){
    float len = min(tS, 16.0), full = 1.0 - exp(-K * len), s = -log(1.0 - rnd.g * full) / K;
    tM = h1 < h0 ? tS - s : s;
    vec3 p = uEye + v * tM;
    float wet = pool(p.xz);
    if (wet > 0.0 && tM > 0.0){
      vec2 q = p.xz - uWind * uLook.w * 0.6;
      float a = textureLod(uDetail, vec3(q * 0.09, uLook.w * 0.02), 0.0).r, b = textureLod(uDetail, vec3(q * 0.29 + 0.13 * a, uLook.w * 0.05), 0.0).r;
      float c = textureLod(uDetail, vec3(q * 0.86 + 0.10 * b, uLook.w * 0.09), clamp(log2(tM * 0.12), 0.0, 4.0)).r;
      odM = uLook.x * uLook.y * wet * 0.26 * full / K * smoothstep(0.45, 0.70, 0.5 * a + 0.32 * b + 0.18 * c);
      odN = odM * exp(-max(min(h0, h0 + v.y * tN), 0.0) / 0.15) * (1.0 - exp(-K * min(tN, 16.0))) / full; odM *= exp(-max(low, 0.0) / 0.15);
    }
  }
  if (!inA && nB == 0 && odM <= 1e-4) return;
  // The air between the wisps is clear, except when you look towards a floodlight: then even a few droplets glow, and the
  // shadows of whatever stands before the lamp hang in that glow.
  float haze = 0.0;
  for (int i = 0; i < ${SPOT_N}; i++) haze = max(haze, uToLamp[i].w * smoothstep(0.78, 0.985, dot(v, uToLamp[i].xyz)));
  // The same behind you when you stand before a low lamp: your own shadow needs something to fall on, as high as it reaches.
  float own = max(uBehind.w * smoothstep(0.70, 0.93, dot(v, uBehind.xyz)), uFan.w * smoothstep(0.74, 0.95, dot(v, uFan.xyz)));
  float forward = haze * uHaze * uLook.x;
  haze = forward + own * 0.022 * uLook.x;
  float hazeBroad = (0.12 * forward + own * 0.022 * uLook.x) / (haze + 1e-6);

  vec2 r0 = coneRange(0, v, tS), r1 = coneRange(1, v, tS), r2 = coneRange(2, v, tS), r3 = coneRange(3, v, tS), r4 = coneRange(4, v, tS), r5 = coneRange(5, v, tS);
  vec3 a0 = vec3(0.0), a1 = a0, a2 = a0, a3 = a0, a4 = a0, aB = a0, aM = a0;    // looked up at fixed distances and blended in between
  if (inA){ a0 = ambient(uEye + v * A.x); a1 = ambient(uEye + v * (A.x + 2.5)); a2 = ambient(uEye + v * (A.x + 8.0)); a3 = ambient(uEye + v * (A.x + 20.0)); a4 = ambient(uEye + v * (A.x + 45.0)); }
  if (nB > 0) aB = ambient(uEye + v * (B.x + 0.5 * lenB));
  if (odM > 1e-4) aM = ambient(uEye + v * tM + vec3(0.0, 0.3, 0.0));

  // The slices end at distances that do not depend on what the ray hits: on both sides of an outline the steam is sampled at the same places.
  // One extra cut lies at the nearest surface of the cell. The sums at that moment are the near layer.
  float T = 1.0, Tl = 1.0, repSum = 0.0, repW = 1e-6, Tn = 1.0, Tln = 1.0, repN = min(tN, 25.0), tPrev = A.x;
  vec3 S = vec3(0.0), Sn = vec3(0.0);
  bool open = edge, film = false; int k = 0, m = 0;                          // open: the nearest surface is still ahead
  for (int i = 0; i < 220; i++){
    inA = inA && tPrev < A.y - 1e-3;
    if (!inA && m == 0 && nB > 0) tPrev = B.x;                               // on to the steam over the other half pool
    bool more = inA || m < nB; film = !more;
    if (open && (film || tPrev > tN - 1e-3)){ Sn = S; Tn = T; Tln = Tl; if (repW > 2e-6) repN = repSum / repW; open = false; }
    float t, dt = 0.0; vec3 amb;
    if (inA){
      float s = float(k + 1) / float(uSteps), end = min(A.x + 46.0 * s * (0.3 + 0.7 * s), A.y);
      if (open && end > tN) end = tN; else k++;
      dt = end - tPrev; t = tPrev + dt * rnd.r; tPrev = end; s = t - A.x;
      amb = s < 2.5 ? mix(a0, a1, s / 2.5) : s < 8.0 ? mix(a1, a2, (s - 2.5) / 5.5) : s < 20.0 ? mix(a2, a3, (s - 8.0) / 12.0) : mix(a3, a4, min((s - 20.0) / 25.0, 1.0));
    } else if (more){
      m++; float end = B.x + lenB * float(m) / float(nB); dt = end - tPrev; t = tPrev + dt * rnd.r; tPrev = end; amb = aB;
    } else { if (odM <= 1e-4) break; t = tM; amb = aM; }                     // last comes the sheet of mist, in one sample
    vec3 p = uEye + v * t;
    vec4 V = textureLod(uVol, volumeUv(p), 0.0);
    float od = odM, broad = 1.0;
    if (!film){
      float b = V.r;
      if (b < 0.01 && haze < 1e-5) continue;
      float e = uLook.z * (1.0 - smoothstep(uReachFine * 0.35, uReachFine, t));                  // near the eye the edges are torn into shreds
      if (e > 0.01 && b > 0.01){
        vec3 q = vec3(p.x - uWind.x * uLook.w, p.y * 0.62 - 0.36 * uLook.w, p.z - uWind.y * uLook.w);
        float w = textureLod(uDetail, vec3(q.x * 0.36 + q.z * 0.11, q.z * 0.36 - q.x * 0.11, q.y * 0.40), clamp(log2(dt * 5.0), 0.0, 3.0)).r;
        b = max(b - e * (1.0 - w), 0.0) / (1.0 - 0.5 * e);
      }
      float s1 = ${f(SIGMA)} * uLook.x * b * b * (p.x > 0.0 ? 1.0 : 0.6), s2 = haze * exp(-max(p.y, 0.0) * 0.15);
      if (own > 0.01){                                                       // torn, so that it stays steam
        vec3 q = vec3(p.x - uWind.x * uLook.w, p.y * 0.6 - 0.3 * uLook.w, p.z - uWind.y * uLook.w) * 0.115;
        s2 *= mix(1.0, (0.45 + 2.3 * smoothstep(0.34, 0.76, textureLod(uDetail, q, 0.5).r)) * smoothstep(1.5, 4.5, t), own);   // never quite gone, or it would swallow the outline; and not right before your eyes
      }
      od = (s1 + s2) * dt * smoothstep(0.12, 1.3, t);
      broad = (s1 + hazeBroad * s2) / (s1 + s2 + 1e-6);
    }
    if (od < 1.5e-4){ if (film) break; continue; }

    vec3 L = amb * V.a;
    float turn = 6.2832 * fract(rnd.b + float(i) * 0.61803), u = fract(rnd.a + float(i) * 0.75488);
    vec3 cut = film ? vec3(0.0) : dt * ((vec3(0.0, 1.0, 2.0) + fract(rnd.g + float(i) * 0.56984)) / 3.0 - rnd.r);
    vec2 d0 = vec2(cos(turn), sin(turn)), d1 = 0.866 * vec2(-d0.y, d0.x) - 0.5 * d0, d2 = -d0 - d1;       // a third of a turn apart
    mat3x2 glass = mat3x2(sqrt(u) * d0, sqrt(fract(u + 0.3333)) * d1, sqrt(fract(u + 0.6667)) * d2);
    vec2 body = vec2(uVisLights.x < 0 ? 1.0 : visitorShadow(uVisLights.x, p), uVisLights.y < 0 ? 1.0 : visitorShadow(uVisLights.y, p));
    vec2 seen = vec2(0.0);                                                   // floodlight that arrives, floodlight that is blocked
    if (t > r0.x && t < r0.y) beam(0, false, p, v, cut, V.g, broad, body, glass, L, seen);
    if (t > r1.x && t < r1.y) beam(1, false, p, v, cut, 0.5 + 0.5 * V.a, broad, body, glass, L, seen);
    if (t > r2.x && t < r2.y) beam(2, false, p, v, cut, 0.5 + 0.5 * V.a, broad, body, glass, L, seen);
    if (t > r3.x && t < r3.y) beam(3, true, p, v, cut, V.b, broad, body, glass, L, seen);
    if (t > r4.x && t < r4.y) beam(4, true, p, v, cut, V.b, broad, body, glass, L, seen);
    if (t > r5.x && t < r5.y) beam(5, false, p, v, cut, V.g, broad, body, glass, L, seen);

    // Moderate exaggeration: a shadow also dims the fill of the other lamps and the sky, so it reads as a dark body.
    float shade = seen.y / (seen.x + seen.y + 0.12);
    L *= 1.0 - uGain.z * shade;
    float tr = exp(-od), a = Tl * (1.0 - tr);                                // energy-conserving slice (Hillaire 2015), albedo 1
    S += L * a;
    if (film && edge){ float tn = exp(-odN); Sn += L * (Tln * (1.0 - tn)); Tn *= tn; }
    float rw = a * (0.02 + dot(L, LUMA));
    repSum += rw * t; repW += rw;
    T *= tr;
    // Shadowed steam also holds back the glow behind it, more than its density alone would: this lets a shaft read as a
    // dark body from the side. It acts on the glow only, never on the surfaces behind (T).
    Tl *= tr * exp(-od * uInk * shade);
    if (film) break;
    if (T < 0.012){ T = 0.0; break; }
  }

  if (open){ Sn = S; Tn = T; if (repW > 2e-6) repN = repSum / repW; }

  // Halo of each near lamp globe: closed form of the inverse-square light along the ray, times the steam next to the globe.
  if (lenA > 0.02) for (int g = 0; g < ${GLOBE_N}; g++){
    vec3 o = uGlobe[g].xyz - uEye;
    float tc = dot(o, v), h2 = max(dot(o, o) - tc * tc, 0.0);
    if (uGlobe[g].w <= 0.0 || h2 > 9.0 || tc < -2.0) continue;
    float r = sqrt(h2 + 0.035), at = (atan((tS - tc) / r) + atan(tc / r)) / r;
    float V = textureLod(uVol, volumeUv(uEye + v * clamp(tc, 0.0, tS)), 0.0).r;
    float sig = ${f(SIGMA)} * uLook.x * V * V + 0.0035, fade = 1.0 - smoothstep(2.5, 9.0, h2);
    vec3 add = LAMP * (uGlobe[g].w * uGain.y * pow(max(T, 0.02), clamp(tc / max(tS, 0.1), 0.0, 1.0)) * at * fade * sig);
    S += add; if (edge) Sn += add * max((atan((tN - tc) / r) + atan(tc / r)) / max(atan((tS - tc) / r) + atan(tc / r), 1e-4), 0.0);
  }
  if (!edge){ Sn = S; Tn = T; }
  outFog = vec4(S, T);
  // Anything not finite would live on in the history. Tested on the bits, because fast maths may drop an ordinary NaN test.
  if (any(greaterThan(floatBitsToUint(outFog + vec4(Sn, Tn)) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))){ outFog = vec4(0.0, 0.0, 0.0, 1.0); return; }
  outNear = vec4(Sn, Tn);
  if (repW > 2e-6) outDist.z = repSum / repW;
  outDist.w = edge ? repN : outDist.z;
}
`;

// ---------------------------------------------------------------- the pass
const _move = new THREE.Vector3();
export class Fog {
  constructor(renderer, lighting, layout, { noise3d, noiseHi, blueNoise } = {}) {
    this.lighting = lighting; this.layout = layout;
    this.params = {
      density: 1,        // overall amount of steam
      sheet: 1,          // thin mist that lies on the water
      wisps: 1,          // banks, plumes and rags
      veil: 1,           // droplets between them: only seen in the glow around a floodlight
      height: 1,         // stretches the plumes, 1 = the last rags vanish near 6 m
      turbulence: 1,     // how strongly eddies curl the wisps
      erosion: 0.42,     // how finely their edges are torn close to the eye
      anisotropy: 0.85,  // how strongly steam glows when you look towards a floodlight
      contrast: 1,       // depth of the shadows
      bars: 1,           // how much fuller than life the railing's bars throw their shadows into the steam
      beamGain: 1,       // floodlights in steam
      aureole: 1,        // round glow about a floodlight that shines through steam
      sky: [0, 0, 0],    // extra light from the sky; the shared light volume already holds the real one
      lampGain: 1,       // lamps, windows and glowing water in steam
    };
    this.photo = false; this.photoQuality = { scale: 1, steps: 96 };
    // Strength and colour of each floodlight in the steam. They are matched to photographs of the steam and do not follow the layout's power and colour.
    const role = s => STEAM[s.id] || STEAM[s.id.split('_')[0]] || STEAM.leda;
    this.spotGain = layout.spots.map(s => role(s)[0] / (s.color[0] * s.power)); this.spotTint = layout.spots.map(s => new THREE.Vector3(...role(s)[1]));
    const lo = noise3d || fallbackNoise(), blue = blueNoise || fallbackBlue(), s4 = channelStats(lo, 4);
    const L = lighting.uniforms, v2 = () => new THREE.Vector2(), v3 = () => new THREE.Vector3(), v4 = (...a) => new THREE.Vector4(...a), m4 = () => new THREE.Matrix4();
    const spot = id => layout.spots.find(s => s.id === id)?.pos, low = spot('leda') && spot('fence') ? spot('leda').map((v, i) => 0.5 * (v + spot('fence')[i])) : [26, 1.5, -1];
    const water = { value: layout.water_y }, wind = { value: v2() }, plan = buildPlan(layout), box = { value: v3().set(plan.x0, plan.xs, plan.z) };
    const statue = layout.statues.find(s => s.node === 'statue_thermal') || { x: 28.4, z: 0, pedestal_h: 1.55 }, fence = layout.spots.find(s => s.id === 'fence');
    const along = (s, d) => { const x = s.tgt[0] - s.pos[0], z = s.tgt[2] - s.pos[2], l = Math.hypot(x, z); return [s.pos[0] + x / l * d, s.pos[2] + z / l * d]; };
    // Radius of each floodlight's glass, and how far from it the things stand that throw the shadows worth looking at.
    this.glass = layout.spots.map(s => {
      if (s.pos[1] > 5) return [0.16, 24];
      let d = Math.hypot(statue.x - s.pos[0], statue.z - s.pos[2]); if (s.id !== 'fence') return [0.0065 * d, d];
      const [ax, az] = [s.pos[0], s.pos[2]], [bx, bz] = along(s, 9); d = 9;                                        // where the lamp's axis meets the railing
      for (const [x0, z0, x1, z1] of layout.fence) { const ex = x1 - x0, ez = z1 - z0, q = (bx - ax) * ez - (bz - az) * ex; if (!q) continue; const t = ((x0 - ax) * ez - (z0 - az) * ex) / q, u = ((x0 - ax) * (bz - az) - (z0 - az) * (bx - ax)) / q; if (t > 0 && u >= 0 && u <= 1) d = Math.min(d, t * 9); }
      return [0.0055 * d, d];
    });
    this.density = pass(DENSITY, { uNoise: { value: lo }, uMean: { value: v4(...s4.mean) }, uGain: { value: v4(...s4.gain) }, uH: { value: 0 }, uTime: { value: 0 }, uWind: wind, uForm: { value: v4(1, 1, 1, 1) }, uFine: { value: 0 },
      uDrum: { value: v4(statue.x, statue.z, 1.42, statue.pedestal_h) }, uPlan: { value: plan.map }, uBox: box, uInlet: { value: v4(Math.max(statue.x + 4, plan.edge + 3), statue.z - 1.5, ...(fence ? along(fence, 13) : [38.5, -8.5])) } });
    this.shade = pass(SHADE, { tDensity: { value: null }, uWaterY: water, uBox: box, uH: { value: 0 }, uThick: { value: 1 }, uBig: { value: v3().fromArray(spot('wing_r') || [35, 10, -27]) }, uLow: { value: v3().fromArray(low) } });
    const shared = { uProjInv: { value: m4() }, uCamWorld: { value: m4() }, uEye: { value: v3() }, uSize: { value: v2() } };
    this.march = pass(MARCH, {
      ...L, ...shared, tDepth: { value: null }, uBlue: { value: blue }, uVol: { value: null }, uDetail: { value: detailNoise(lo) }, uWaterY: water, uWind: wind, uPlan: { value: plan.map }, uBox: box, uRing: { value: v2().set(plan.cx, plan.R ** 2) }, uGlow: { value: v3().fromArray(GLOW) },
      uSubpixel: { value: v2() }, uSeed: { value: v4() }, uSteps: { value: 32 }, uLook: { value: v4(1, 1, 0.4, 0) }, uPhase: { value: v4() }, uGain: { value: v4() }, uInk: { value: 0 }, uReachFine: { value: 26 }, uSkyAmb: { value: v3() },
      uBeam: { value: Array.from({ length: SPOT_N }, v3) }, uToLamp: { value: Array.from({ length: SPOT_N }, () => v4()) }, uHaze: { value: 0 }, uReach: { value: layout.spots.map(s => s.pos[1] < 5 ? 0.012 : 0) }, uVisLights: { value: v2() }, uLens: { value: Array.from({ length: SPOT_N }, v3) }, uWiden: { value: layout.spots.map(() => 0) }, uBehind: { value: v4() }, uFan: { value: v4() }, uGlobe: { value: Array.from({ length: GLOBE_N }, () => v4()) },
    });
    this.filter = new FogResolve(); this.resolve = this.filter.material; this.raw = this.filter.raw;
    this.scene = new THREE.Scene(); this.cam = new THREE.Camera();
    const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.mesh = new THREE.Mesh(tri, this.march); this.mesh.frustumCulled = false; this.scene.add(this.mesh);

    this.globes = [];
    for (const [x, z, r] of layout.lamps) for (const s of [-1, 1])
      this.globes.push(new THREE.Vector3(x + Math.cos(r) * s * layout.lamp_globe_dx, layout.lamp_globe_y, z - Math.sin(r) * s * layout.lamp_globe_dx));
    this.globeOrder = this.globes.map(g => ({ g, s: 0 }));
    this.wind = v2(); this.time = 0; this.frame = 0; this.fresh = true; this.stale = true; this.layer = 0;
    this.proj = m4(); this.view = m4(); this.w = 4; this.h = 4; this.scale = 0.4; this.steps = 32;
    this.setQuality({ volume: 1 });
  }

  // scale: fraction of the picture size, steps: for a ray through 55 m of steam, volume: 0 small, 1 medium, 2 large (goes with
  // the scale if left out; the steps may follow the frame rate, the volume does not)
  setQuality({ scale, steps = this.steps, volume } = {}) {
    if (scale !== undefined) volume ??= scale < 0.36 ? 0 : scale < 0.48 ? 1 : 2;
    Object.assign(this, { scale: scale ?? this.scale, steps });
    if (volume !== undefined && volume !== this.volume) {
      this.volume = volume; const [x, z, y] = [[96, 140, 24], [128, 184, 28], [208, 304, 40]][volume];
      this.density.uniforms.uFine.value = [0, 0, 0.5][volume]; this.march.uniforms.uReachFine.value = [18, 26, 48][volume];
      this.volD?.dispose(); this.volL?.dispose();
      const vol = format => new THREE.WebGL3DRenderTarget(x, z, y, { format, type: THREE.UnsignedByteType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
      this.volD = vol(THREE.RedFormat); this.volL = vol(THREE.RGBAFormat); this.layers = y; this.layer = 0; this.stale = true;
      this.shade.uniforms.tDensity.value = this.volD.texture; this.march.uniforms.uVol.value = this.volL.texture;
    }
    this.setSize(this.w, this.h);
  }
  setSize(w, h) {
    this.w = w; this.h = h;
    const k = this.photo ? this.photoQuality.scale : this.scale, x = Math.max(2, Math.ceil(w * k)), y = Math.max(2, Math.ceil(h * k));
    this.march.uniforms.uSteps.value = Math.round(0.9 * (this.photo ? this.photoQuality.steps : this.steps));     // the shader counts them for 46 m
    if (x === this.raw.width && y === this.raw.height && (this.photo || x === this.filter.hist[0].width && y === this.filter.hist[0].height)) return;
    this.photo ? this.raw.setSize(x, y) : this.filter.setSize(x, y);
    this.march.uniforms.uSize.value.set(x, y); this.fresh = true;
  }
  // Photo mode: full resolution, many steps, no history. Every call draws one independent picture; the caller averages them.
  setPhoto(on, quality) { if (quality) Object.assign(this.photoQuality, quality); if (on === this.photo && !quality) return; this.photo = on; this.setSize(this.w, this.h); this.fresh = true; }

  get texture() { return this.photo ? this.raw.textures[0] : this.filter.texture; }          // for fogUpsample()
  get auxTexture() { return this.photo ? this.raw.textures[2] : this.filter.auxTexture; }
  reset() { this.fresh = true; }                                     // drop the history after a jump
  restore() { this.fresh = this.stale = true; }                      // after a lost graphics context: draw the volume anew

  draw(renderer, material, target, layer) { this.mesh.material = material; renderer.setRenderTarget(target, layer); renderer.render(this.scene, this.cam); }
  // Starts compiling all shaders; returns promises.
  precompile(renderer) {
    return [[this.density, this.volD], [this.shade, this.volL], [this.march, this.raw], [this.resolve, this.filter.hist[0]]].map(([m, t]) => { this.mesh.material = m; renderer.setRenderTarget(t); return renderer.compileAsync(this.scene, this.cam); });
  }

  // Renews some layers of the steam volume. The set is spread over the height, so neighbours are never far apart in age.
  bake(renderer, dt) {
    const N = this.layers, cycle = Math.max(2, Math.min(8, Math.round(0.14 / Math.max(dt, 0.008)))), todo = [];
    if (this.stale) { for (let i = 0; i < N; i++) todo.push(i); this.stale = false; }
    else { for (let i = this.layer % cycle; i < N; i += cycle) todo.push(i); this.layer++; }
    const d = this.density.uniforms, s = this.shade.uniforms;
    for (const m of [this.density, this.shade]) for (const i of todo) {
      d.uH.value = s.uH.value = TOP * ((i + 0.5) / N) ** 2; this.draw(renderer, m, m === this.density ? this.volD : this.volL, i);
    }
  }

  render(renderer, { depthTexture, camera, time = 0, dt = 1 / 60, density = 1, wind } = {}) {
    const m = this.march.uniforms, r = this.resolve.uniforms, P = this.params, u = this.lighting.uniforms;
    if (FRAME.photo !== this.photo && (FRAME.photo || this.photoByFrame)) { this.photoByFrame = FRAME.photo; this.setPhoto(FRAME.photo); }
    dt = Math.min(Math.max(dt, 0), 0.1);
    const wx = wind ? (wind.x ?? wind[0] ?? 0) : -0.2, wz = wind ? (wind.z ?? (wind.isVector2 ? wind.y : wind[wind.length - 1]) ?? 0) : 0.1;
    if (!this.started) { this.started = true; this.wind.set(wx, wz); this.time = 40 + time; }
    const k = 1 - Math.exp(-dt / 2.5); this.wind.x += (wx - this.wind.x) * k; this.wind.y += (wz - this.wind.y) * k;
    this.time += dt;                                                  // own clock: gusts change the flow, never the pattern
    this.density.uniforms.uWind.value.copy(this.wind);

    const prev = renderer.getRenderTarget(), auto = renderer.autoClear; renderer.autoClear = false;
    const d = this.density.uniforms, amount = density * P.density, thick = Math.max(amount, 1);   // thick steam needs no help to show a shadow, it would look like smoke
    d.uTime.value = this.time; d.uForm.value.set(0, P.wisps, P.height, P.turbulence); this.shade.uniforms.uThick.value = amount * 1.6;
    if (dt > 0 || this.stale) this.bake(renderer, dt);

    m.uLook.value.set(amount, P.sheet, P.erosion, this.time % 4096); m.uSkyAmb.value.fromArray(P.sky);
    const g = Math.min(P.anisotropy, 0.97); m.uPhase.value.set(0.75 * (1 + g) / (1 - g), g / (1 - g), 0.55, 0.12);
    m.uGain.value.set(P.beamGain * 0.95, P.lampGain * 0.06, Math.min(0.75 * P.contrast / (0.5 + 0.5 * thick), 0.95), 20 * P.aureole); m.uInk.value = 3 * P.contrast / thick;
    for (let i = 0; i < SPOT_N; i++) m.uBeam.value[i].copy(this.spotTint[i]).multiplyScalar(this.spotGain[i] * u.uSpotCol.value[i].x);   // x follows a lamp that is dimmed or switched off
    m.tDepth.value = depthTexture;
    camera.updateMatrixWorld();
    // The picture's own subpixel shift is taken out: the history lives on an unshifted grid. Photo mode keeps it.
    this.proj.copy(camera.projectionMatrix); if (!this.photo) this.proj.elements[8] = this.proj.elements[9] = 0;
    m.uProjInv.value.copy(this.proj).invert(); m.uCamWorld.value.copy(camera.matrixWorld);
    const eye = m.uEye.value.setFromMatrixPosition(camera.matrixWorld);
    m.uHaze.value = 0.010 * P.veil;
    for (let i = 0; i < SPOT_N; i++) { const o = m.uToLamp.value[i], q = u.uSpotPos.value[i], x = q.x - eye.x, y = q.y - eye.y, z = q.z - eye.z, l = Math.hypot(x, y, z) || 1; o.set(x / l, y / l, z / l, m.uBeam.value[i].y > 0 ? 1 : 0); }
    this.pickVisitorLights(eye, m.uVisLights.value, m.uBeam.value); this.pickGlobes(camera, eye, m.uGlobe.value);
    this.frame = (this.frame + 1) % 4096; const n = this.frame, q = a => (n * a) % 1;
    const spots = this.lighting.spots;
    for (let i = 0; i < SPOT_N; i++) {
      const [R, d] = this.glass[i], e = spots[i].cam.projectionMatrix.elements;
      m.uLens.value[i].set(R * e[0] / 6, R * e[5] / 4, 1 / d);                 // the atlas is 3 x 2 tiles
      m.uWiden.value[i] = spots[i].id === 'fence' ? P.bars * 0.0085 / d * e[0] / 6 : 0;
    }
    if (this.photo) { m.uSeed.value.set(Math.random(), Math.random(), Math.random(), Math.random()); m.uSubpixel.value.set(0, 0); }
    else { m.uSeed.value.set(q(0.61803398875), q(0.75487766625), q(0.56984029099), q(0.8566748839)); m.uSubpixel.value.set(q(0.8191725134) - 0.5, q(0.6710436067) - 0.5).multiplyScalar(0.8); }
    this.draw(renderer, this.march, this.raw);

    if (!this.photo) {
      if (this.fresh) this.filter.reset(); this.fresh = false;
      this.filter.render((m, t) => this.draw(renderer, m, t), { proj: this.proj, projInv: m.uProjInv.value, camera, eye, move: _move.set(this.wind.x, 0.45, this.wind.y).multiplyScalar(dt * 0.95) });
    }
    renderer.setRenderTarget(prev); renderer.autoClear = auto;
  }

  // The visitor's own shadow is only followed in the two floodlights that light him best.
  pickVisitorLights(eye, out, beams) {
    const u = this.lighting.uniforms; let a = -1, b = -1, ea = 0, eb = 0;
    for (let i = 0; i < SPOT_N; i++) {
      if (u.uSpotCone.value[i].w < 0.5) continue;
      const e = beams[i].y / (18 + u.uSpotPos.value[i].distanceToSquared(eye));
      if (e > ea) { b = a; eb = ea; a = i; ea = e; } else if (e > eb) { b = i; eb = e; }
    }
    out.set(a, b);
    const w = this.march.uniforms.uBehind.value, f = this.march.uniforms.uFan.value; w.set(0, 0, 0, 0); f.set(0, 0, 0, 0);
    const rail = this.layout.spots.findIndex(s => s.id === 'fence');
    if (rail >= 0 && beams[rail].y > 0) {                                                     // only where the planes of shadow are seen edge-on: close to the lamp and in line with it
      const l = u.uSpotPos.value[rail], d = u.uSpotDir.value[rail], h = Math.hypot(d.x, d.z) || 1, x = eye.x - l.x, z = eye.z - l.z, C = THREE.MathUtils.clamp;
      f.set(d.x, d.y, d.z, C(1.7 - Math.abs(x * d.z - z * d.x) / h / 0.4, 0, 1) * C(2 - Math.hypot(x, z) / 3, 0, 1));
    }
    if (a >= 0 && u.uSpotPos.value[a].y < 5) { const l = u.uSpotPos.value[a], x = eye.x - l.x, y = eye.y - l.y, z = eye.z - l.z, d = Math.hypot(x, y, z) || 1; w.set(x / d, y / d, z / d, THREE.MathUtils.clamp(2.2 - d / 4, 0, 1)); }
  }
  // Nearest globes, those in view first. The last few fade, so a lamp never pops.
  pickGlobes(camera, eye, out) {
    const e = camera.matrixWorld.elements, fx = -e[8], fy = -e[9], fz = -e[10];
    for (const o of this.globeOrder) {
      const x = o.g.x - eye.x, y = o.g.y - eye.y, z = o.g.z - eye.z, d = Math.hypot(x, y, z), c = (x * fx + y * fy + z * fz) / (d + 0.01);
      o.s = d * (1 + 3 * THREE.MathUtils.smoothstep(-c, -0.45, 0.2));
    }
    this.globeOrder.sort((a, b) => a.s - b.s);
    const last = this.globeOrder[GLOBE_N].s;
    for (let i = 0; i < GLOBE_N; i++) { const o = this.globeOrder[i]; out[i].set(o.g.x, o.g.y, o.g.z, THREE.MathUtils.clamp((last - o.s) / (last * 0.2), 0, 1)); }
  }
  dispose() { for (const t of [this.volD, this.volL]) t.dispose(); for (const m of [this.density, this.shade, this.march, this.filter]) m.dispose(); this.mesh.geometry.dispose(); }
}

function pass(fragmentShader, uniforms) {
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false });
}

// ---------------------------------------------------------------- plan
// Outline of a pool in world metres: layout.pools[k].pts, or made from the older descriptions by circle and rectangle.
function outline(p) {
  if (p.pts) return p.pts;
  if (p.type !== 'half') return [[p.x0, p.z0], [p.x1, p.z0], [p.x1, p.z1], [p.x0, p.z1]];
  return Array.from({ length: 65 }, (_, i) => { const a = Math.PI * (i / 64 - 0.5); return [p.cx + p.side * p.r * Math.cos(a), p.cz + p.r * Math.sin(a)]; });
}
// Distance to the water's edge for every spot of the courtyard (positive over the water), and the space that the steam needs.
function buildPlan(L) {
  const P = L.pools, B = L.bastion, half = q => outline(q).map(([x, z]) => [Math.abs(x), z]), shapes = [half(P.thermal), outline(P.swim), half(P.leisure)];
  const { nx, nz } = PLAN, d = new Uint16Array(nx * nz * 4), H = THREE.DataUtils.toHalfFloat;
  const dist = (pts, x, z) => {
    let best = 1e9, inside = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [ax, az] = pts[j], [bx, bz] = pts[i], ex = bx - ax, ez = bz - az, t = Math.min(1, Math.max(0, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1)));
      best = Math.min(best, (ax + ex * t - x) ** 2 + (az + ez * t - z) ** 2);
      if ((az > z) !== (bz > z) && x < ax + ex * (z - az) / ez) inside = !inside;
    }
    return (inside ? 1 : -1) * Math.sqrt(best);
  };
  for (let k = 0, o = 0; k < nz; k++) for (let i = 0; i < nx; i++, o += 4) {
    const x = (i + 0.5) / nx * PLAN.x, z = ((k + 0.5) / nz - 0.5) * PLAN.z;
    shapes.forEach((s, c) => { let v = dist(s, x, z); if (B && c !== 1 && !P.thermal.pts) v = Math.min(v, Math.hypot(x - B.cx, z) - B.R); d[o + c] = H(v); });   // the statue's platform
    d[o + 3] = H(1);
  }
  const map = new THREE.DataTexture(d, nx, nz, THREE.RGBAFormat, THREE.HalfFloatType); map.minFilter = map.magFilter = THREE.LinearFilter; map.needsUpdate = true;
  const xs = shapes[0].map(p => p[0]), zs = shapes[0].map(p => Math.abs(p[1])), edge = Math.min(...xs), x0 = Math.max(0, edge - 9), cx = edge + 4;   // the wind carries steam over the walkway
  return { map, edge, x0, xs: Math.max(...xs) + 2.8 - x0, z: Math.max(...zs) + 2.8, cx, R: Math.max(...shapes[0].map(p => Math.hypot(p[0] - cx, p[1]))) + 2.8 };
}

// ---------------------------------------------------------------- noise
// Mean and 1/deviation per channel, so the look does not depend on how a noise texture was normalised.
function channelStats(tex, n) {
  const a = tex.image.data, mean = [0, 0, 0, 0], sq = [0, 0, 0, 0], step = n * Math.max(1, Math.floor(a.length / n / 40000) | 1);
  let c = 0;
  for (let i = 0; i + n <= a.length; i += step, c++) for (let k = 0; k < n; k++) { const v = a[i + k] / 255; mean[k] += v; sq[k] += v * v; }
  const gain = [0, 0, 0, 0];
  for (let k = 0; k < n; k++) { mean[k] /= c; const s = Math.sqrt(Math.max(sq[k] / c - mean[k] * mean[k], 0)); gain[k] = s > 0.004 ? 1 / s : 0; }
  return { mean, gain };
}
// One byte per texel for the march: curled threads with some puffs, mean 0.5. With smaller copies, so far and coarse steps read blurred values.
function detailNoise(tex) {
  const a = tex.image.data, N = tex.image.width, d = new Uint8Array(N ** 3), s = channelStats(tex, 4);
  for (let i = 0; i < d.length; i++) {
    const n = k => (a[i * 4 + k] / 255 - s.mean[k]) * s.gain[k];
    d[i] = Math.max(0, Math.min(255, 255 * (0.5 + 0.19 * (0.78 * n(3) + 0.45 * n(1) + 0.3 * n(2)))));
  }
  const t = volume(d, N, THREE.RedFormat); t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t;
}

function hash(x, y, z, s) {
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647) ^ Math.imul(s, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245); h ^= h >>> 16; h = Math.imul(h, 2654435761); return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
}
// Tileable value noise with quintic interpolation, period = cells.
function valueNoise(N, cells, seed) {
  const g = new Float32Array(cells ** 3), out = new Float32Array(N ** 3), ix = new Int32Array(N), fr = new Float32Array(N);
  for (let z = 0, o = 0; z < cells; z++) for (let y = 0; y < cells; y++) for (let x = 0; x < cells; x++) g[o++] = hash(x, y, z, seed);
  for (let i = 0; i < N; i++) { const p = i / N * cells, t = p - Math.floor(p); ix[i] = Math.floor(p) % cells; fr[i] = t * t * t * (t * (t * 6 - 15) + 10); }
  const at = (x, y, z) => g[(z % cells) * cells * cells + (y % cells) * cells + (x % cells)], l = (p, q, t) => p + (q - p) * t;
  for (let z = 0, o = 0; z < N; z++) for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const X = ix[x], Y = ix[y], Z = ix[z], a = fr[x], b = fr[y], c = fr[z];
    out[o++] = l(l(l(at(X, Y, Z), at(X + 1, Y, Z), a), l(at(X, Y + 1, Z), at(X + 1, Y + 1, Z), a), b),
      l(l(at(X, Y, Z + 1), at(X + 1, Y, Z + 1), a), l(at(X, Y + 1, Z + 1), at(X + 1, Y + 1, Z + 1), a), b), c);
  }
  return out;
}
function volume(data, N, format) {
  const t = new THREE.Data3DTexture(data, N, N, N);
  t.format = format; t.type = THREE.UnsignedByteType; t.minFilter = t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
}
// Stand-in for tex/noise3d.json: same roles of the channels, rougher.
function fallbackNoise() {
  const N = 48, a = valueNoise(N, 4, 1), b = valueNoise(N, 8, 2), c = valueNoise(N, 16, 3), v = valueNoise(N, 5, 15), d = new Uint8Array(N ** 3 * 4);
  for (let i = 0; i < N ** 3; i++) {
    d[i * 4] = 255 * (0.6 * a[i] + 0.28 * b[i] + 0.12 * c[i]); d[i * 4 + 1] = 255 * b[i]; d[i * 4 + 2] = 255 * c[i];
    d[i * 4 + 3] = 255 * Math.exp(-7 * Math.abs(0.7 * v[i] + 0.3 * b[i] - 0.5));
  }
  return volume(d, N, THREE.RGBAFormat);
}
// Interleaved gradient noise is a fair stand-in for blue noise when it is offset by the golden ratio every frame.
function fallbackBlue() {
  const N = 128, d = new Uint8Array(N * N * 4);
  for (let y = 0, o = 0; y < N; y++) for (let x = 0; x < N; x++, o += 4) { const g = 52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1); d[o] = 255 * (g % 1); d[o + 1] = 255 * ((g * 1.618) % 1); d[o + 2] = d[o]; d[o + 3] = 255; }
  const t = new THREE.DataTexture(d, N, N, THREE.RGBAFormat); t.needsUpdate = true; return t;
}
