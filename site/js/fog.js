// Steam over the hot pools, lit by the shared light model (lighting.js).
// [round 12: Leda stays solid when you step out of her shadow: her droplets no longer shine in front of what is near]
// [round 11, pass 11: the glow about a floodlight has a hot core and a torn outline; the rags before the wing's wall hang lower and are wider]
// [round 8, pass 10b: no standing body before the wall under the lamp, lumps on the water, wider rags, slower on the left, drift with the wind]
// [round 8, pass 10: less steam above head height, single slower plumes and rags, bright steam low over the water]
// [round 6, compile candidate z2: build/fog/round6/COMPILE.md; made by compile_patch.py from fog_pass8g.js]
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
// Nothing here counts pictures where it should count time: the volume is renewed once in 0.14 s and the memory of the resolve lasts 0.2 s,
// at 30 pictures a second as at 180. The march sends at most RAYS rays, however large the screen is.
// The final composite calls fogUpsample() (FOG_APPLY_GLSL) at full resolution:  colour = colour * fog.a + fog.rgb
import * as THREE from 'three';
import { LIGHT_GLSL, SPOT_N } from './lighting.js';
import { LIVE } from './visitor.js';
import { FRAME } from './frame.js';
import { FogResolve, FOG_APPLY_GLSL, FOG_FAR as T_MAX } from './fog_resolve.js';

export { FOG_APPLY_GLSL };

const GLOBE_N = 10;                 // lamp globes that get a halo in closed form
const TOP = 9.0;                    // metres above the water where the last rags vanish; the volume ends there
const PLAN = { x: 80, z: 72, nx: 320, nz: 144 };   // map of the distance to the water's edge: |x| 0..80, z -36..36
const P_LOW_REACH = 0.0056;          // see uLowReach
const SIGMA = 0.55;                 // extinction per metre that the brightest value in the volume stands for
const LIFE = 3.5;                   // seconds that one generation of wisps lives
const STEPS_MAX = 96;                // most steps a quality may ask for (photo mode); the march loop's bound follows from it
const LOOP_MAX = Math.ceil(1.34 * 0.9 * STEPS_MAX) + 6;      // steps over the near half pool (a ray through its whole space needs 1.14 times the count for 46 m, and one cut at the nearest surface), a fifth as many over the far one, one for the sheet of mist
const PLACES = 7;                   // places on a ray where the light of the air is looked up
const RAYS = 400000;                // most rays the march sends: steam is soft, on a large screen its picture need not grow with the screen (but a cell never covers more than 4 x 4 pixels of the depth picture: the march looks at no more)
const START = 166;                  // seconds into the pattern at which the page begins: the thickest billows stand before the lamp while the visitor arrives in the water
const LAMP_COLOR = [1.0, 0.70, 0.40], LAMP_POWER = 5.2;   // same numbers as in lighting.js buildLampVolume
const STEAM = {                     // floodlights in the steam: strength, colour, colour of the round glow about them; seen from the far side: cosine at which its veil begins, share and narrowness of the glow's skirt, how much fuller than life a shadow reads that comes towards the viewer
  roof: [1140, [1.0, 0.69, 0.42], [1.0, 0.64, 0.20], [0.90, 0.20, 45, 0.6]], wing_r: [1800, [1.0, 0.65, 0.31], [1.0, 0.60, 0.045], [0.985, 0.04, 200, 0]], wing_l: [1800, [1.0, 0.65, 0.31], [1.0, 0.60, 0.36], [0.985, 0.04, 200, 0]],
  fence: [4760, [1.0, 0.66, 0.36], [1.0, 0.64, 0.20], [0.95, 0.08, 80, 0]], leda: [3000, [1.0, 0.67, 0.38], [1.0, 0.64, 0.20], [0.90, 0.26, 45, 0.9]],
};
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
uniform vec4 uForm;                    // calm, wisps, height, turbulence
uniform float uFine;                   // strength of the second, finer octave
uniform vec4 uDrum;                    // statue: x, z, radius and height of its drum
uniform vec3 uBox;
uniform sampler2D uPlan;               // metres to the water's edge, positive over the water: r right half pool, g swim pool, b left half pool (halves in |x|)
uniform vec4 uInlet; uniform vec2 uInlet2;   // three places where the hottest water flows in
uniform vec4 uRag;                     // between the statue and the wing's floodlight: xz of the place, direction towards the lamp
uniform vec2 uDrift;                   // metres that the wind has carried the pattern so far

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
  return u + vec3(wind.x, 0.2 + 0.22 * (1.0 - exp(-p.y / 1.2)), wind.y);
}
// One generation of wisps. It is born as plain noise and carried along by the flow until it dies, so blobs are drawn out
// into hooks and ribbons just as steam is. Two generations overlap; each fades in and out while the other is at its best.
vec4 wisps(vec3 p, float k){
  float gen = floor(k), age = (k - gen) * ${f(LIFE)};
  vec3 m = p - flow(p) * (0.5 * age);
  vec3 q = p - flow(m) * age + mod(gen, 61.0) * vec3(5.37, 3.11, 7.73);
  q = vec3(q.x * 0.060 + q.z * 0.017, q.z * 0.060 - q.x * 0.017, q.y * 0.042);
  vec4 n = (textureLod(uNoise, q, 0.0) - uMean) * uGain;
  if (uFine > 0.0) n += uFine * ((textureLod(uNoise, q.yxz * 2.83 + 0.37, 0.0) - uMean) * uGain);   // finer curls, only worth it in a fine volume
  return n;
}
float pick(vec3 q, vec4 c){ return dot((textureLod(uNoise, q, 0.0) - uMean) * uGain, c); }

void main(){
  vec3 p = vec3(uBox.x + uBox.y * vUv.x, uH, uBox.z * (2.0 * vUv.y - 1.0));
  float h = uH / uForm.z;                                                    // height in units of the look
  // Where on the water the steam at this height was born: the wind leans it over, and every plume sways a little on its way up.
  vec2 sway = eddies(vec3(p.x * 0.31, uH * 0.42 - uTime * 0.21, p.z * 0.31), vec3(0.7, uTime * 0.09, 2.1), vec3(uTime * 0.07, 1.9, 4.0)).xz;
  vec2 foot = p.xz - uWind * (uH / 0.55) + sway * (0.16 * uH);
  float in_ = textureLod(uPlan, vec2(foot.x / ${f(PLAN.x)}, 0.5 + foot.y / ${f(PLAN.z)}), 0.0).r;
  float src = smoothstep(-0.2 - 0.35 * h, 0.5 + 0.25 * h, in_);
  float mist = 0.0;
  if (src > 0.003){
    float k = uTime / ${f(LIFE)} + 0.8 * sin(p.x * 0.21 + 1.0) * sin(p.z * 0.17 + 0.4), a = fract(k);
    float w1 = 1.0 - abs(2.0 * a - 1.0), w2 = 1.0 - w1;
    vec4 n = (wisps(p, k) * w1 + wisps(p, k + 0.5) * w2) / sqrt(w1 * w1 + w2 * w2);
    vec2 fa = foot - uDrift;                                                                        // 10b: the large pattern travels with the wind (the sources stay where they are)
    vec2 rz = foot - uRag.xy; rz = vec2(dot(rz, uRag.zw), dot(rz, vec2(-uRag.w, uRag.z)));
    float born = uTime - uH / mix(0.24, 0.5, exp(-(rz.y + 3.0) * (rz.y + 3.0) / 70.0));                                                                  // what stands at this height left the water that long ago: plumes lift off and rise, they do not stand
    float bank = pick(vec3(fa / 46.0 + 0.3, born * 0.016), vec4(1.0, 0.0, 0.0, 0.0));             // some parts of the pool steam hard, others hardly
    float cell = pick(vec3(fa / 10.5, born * 0.024), vec4(0.0, 0.0, 0.0, 1.0));                   // lines along which warm air gathers
    float knot = pick(vec3(fa / 38.0, born * 0.04), vec4(0.0, 1.0, 0.0, 0.0));                   // and knots where it lifts off: one plume every five or six metres, a new one every few seconds
    // Where the hottest water comes in there is always steam to catch the shadows: a curtain where the fountain falls in front of the statue, and two places in the beams.
    vec2 i1 = (foot - uInlet.xy) * vec2(0.42, 0.22), i2 = foot - uInlet.zw, i3 = foot - uInlet2;
    vec3 spot = vec3(exp(-dot(i1, i1)), 0.95 * exp(-dot(i2, i2) / 40.0), 0.95 * exp(-dot(i3, i3) / 24.0)); float hot = max(spot.x, max(spot.y, spot.z));
    // A broken bank that lies on the water; billows that roll up out of it, two to four metres high; and thin rags that drift higher still,
    // too thin to hide the sky, but enough to catch the beams.
    float v = 0.35 * hot + (1.0 - 0.3 * hot) * (0.80 * n.r + 0.40 * n.a + 0.20 * n.g + 0.75 * cell + 0.95 * bank), th = 0.3 + 1.3 * uForm.x + 0.95 * h;      // 10b: knots with open water between them, not a sheet
    float low = smoothstep(th, th + 0.9, v) * 0.32 * exp(-h / 0.7);
    float torn = mix(0.45, 1.0, smoothstep(0.5, 5.0, h)), lift = 0.8 * knot + 0.4 * bank, grown = smoothstep(0.3, 4.0, in_), tall = min(2.5 + 0.6 * clamp(lift, -1.0, 1.4) + 0.35 * clamp(n.r, -1.5, 1.5) + dot(spot, vec3(0.3, 0.7, 0.9)), 3.4) * mix(0.6, 1.0, grown);      // no billow stands higher than 4 m, and by the rim, where the steam has only just left the water, they are half as high: from the deck the sky over the roofs stays clear
    v = 0.6 * hot + (1.0 - 0.5 * hot) * (0.95 * knot + 0.8 * bank + 0.2 * cell + torn * (1.0 * n.r + 0.6 * n.a)); th = 1.05 + 0.9 * uForm.x + 0.10 * h;
    tall = h / tall; tall *= tall;
    float mid = smoothstep(th, th + 0.7, v) * 0.34 * exp(-tall * tall) * smoothstep(0.0, 0.8, h);
    // Pass 10 (measured on evening clips of the place): the billows are a body that lies on the water, no higher than a head. Above it the air is clear
    // most of the time, and what stands there are single plumes and rags: the lit walls behind are seen sharply and dip only while one passes.
    // Only close by the inlet at the deck does the body stand as high as it did. (10b: no longer before the statue: that body stood in every look at the
    // wall under the floodlight and never cleared, and Leda's shadow does not need it.)
    float keep = smoothstep(0.35, 0.75, spot.z);
    mid *= mix(1.0 - smoothstep(1.0, 1.8, uH), 1.0, keep);
    // Above the billows the air is clear, as in his photographs: the sky over the roofs stays blue. But every few seconds a plume breaks out of a knot and
    // climbs through it, 3 to 4 m tall, ragged, gone again when it has passed 8 m: it crosses the floodlight's glow and the sky and makes them breathe.
    float plume = smoothstep(1.15, 1.75, knot + 0.35 * bank + 0.3 * n.r - uForm.x);
    float high = plume * 0.4 * exp(-h / 5.0) * smoothstep(1.2, 2.6, h) * (1.0 - smoothstep(3.6, 5.6, h)) * grown * (0.35 + 0.85 * smoothstep(-0.6, 1.0, n.r + 0.6 * n.a))
      + (0.035 * spot.x * (1.0 - smoothstep(3.6, 5.2, h)) + 0.10 * spot.z * (1.0 - smoothstep(5.5, 8.0, h))) * exp(-h / 3.6) * smoothstep(1.0, 3.0, h) * (0.25 + 0.95 * smoothstep(-0.6, 1.2, n.r + 0.6 * n.a));
    // Second review, B2: rags that cross the floodlight and the lit wall. Along the far rim of the pool, where every look from the deck at the wing and
    // its floodlight passes, stands one curtain of rags, 3 to 4 m deep: strings and hooks 2 to 4 m across with clear air between them, breaking loose
    // at 4 m, climbing at 2 m a second, thinning from 4.5 m up and gone by 7 m (8 m right before the lamp). One layer only: seen through
    // several, rags add up to an even veil. Drawn from the curled threads of the noise and from the wisps, not from its puffs: steam, not cotton.
    float curtain = smoothstep(0.6, 1.8, in_) * (1.0 - smoothstep(3.6, 5.6, in_)) * exp(-(rz.y + 3.0) * (rz.y + 3.0) / 25.0) * smoothstep(-7.0, -3.0, rz.x);
    float ragTop = 6.2 + 1.2 * exp(-rz.y * rz.y / 8.0), bornR = uTime - uH / 0.33;
    float rag = 1.1 * pick(vec3(fa / 9.0 + 0.37, bornR * 0.03), vec4(0.0, 0.0, 0.0, 1.0)) + 0.15 * n.a + 0.1 * n.r;      // 10b: real rags there are two degrees across: more of the large pattern, less of the wisps
    high += curtain * 0.42 * smoothstep(0.9, 1.25, rag) * smoothstep(1.9, 3.0, uH) * (1.0 - smoothstep(ragTop - 1.8, ragTop + 1.0, uH));
    // finding 7 of the critic: over the hot inlet before the statue the water lies hidden under a fog that glows in the floodlight
    vec2 fb = foot - uInlet.xy + vec2(2.3, 0.3); fb = vec2(0.8 * fb.x - 0.6 * fb.y, 0.6 * fb.x + 0.8 * fb.y);      // 9 m long towards the deck by the statue, 6 m across                                                    // beside the statue's drum, towards the fountain, 6 m across
    float fogbank = 0.15 * min(0.90 * exp(-fb.x * fb.x / 14.0 - fb.y * fb.y / 9.0), 0.55) * exp(-uH / 0.7) * (0.6 + 0.4 * smoothstep(-0.8, 1.0, n.r + 0.5 * n.a));
    mist = ((low + mid) * mix(0.05, 1.50, smoothstep(-0.7, 1.3, 0.7 * n.r + 0.7 * n.a)) + high + fogbank) * uForm.y * src;       // torn inside as well
  }
  // the fountain in front of the statue throws up fine spray
  vec2 s = p.xz - vec2(uDrum.x + 4.0, uDrum.y);
  mist += 0.10 * exp(-dot(s, s) / 9.0) * exp(-uH / 0.7);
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
// Direct3D compiles a program first for its output at the lowest location alone, when it is linked, and again for all of them at the first draw.
// For this program each of the two takes many seconds. The first output therefore holds nothing: that first compile finds nothing to do.
layout(location = 0) out vec4 outNone;
layout(location = 1) out vec4 outFog;
layout(location = 2) out vec4 outNear;     // the same sums up to the nearest surface of the cell, outFog: up to the farthest (see fog_resolve.js)
layout(location = 3) out vec4 outDist;     // distance of the farthest and the nearest surface; mean distance of the scattered light in both
uniform sampler2D tDepth, uBlue;
uniform sampler3D uVol, uDetail;
uniform mat4 uProjInv, uCamWorld;
uniform vec3 uEye;
uniform vec2 uSize, uSubpixel;
uniform vec4 uSeed;                    // random offsets of this picture
uniform int uSteps;
// Always 0, but only the graphics card knows: a loop that starts here stays a loop. Where Direct3D's compiler can count the rounds of a loop
// it writes the body out once per round (or tries to), which is what makes this program slow to compile.
#define ZERO min(uSteps, 0)
uniform vec4 uLook;                    // density, sheet, erosion, seconds
uniform vec2 uWind;
uniform vec4 uPhase;                   // forward peak: height, width; back lobe, floor
uniform vec4 uGain;                    // beam, lamps, shadow depth, aureole
uniform sampler2D uPlan;
uniform vec2 uRing;                    // circle around the steam of a half pool: x of its centre, radius squared
uniform vec3 uGlow[${SPOT_N}], uAureole;   // colour of the round glow about each floodlight; x: how narrow its ball is, y: 0 or 1 in turn from picture to picture, z: how dense the sheet of droplets before the railing's lamp is
uniform vec4 uFar[${SPOT_N}];              // each floodlight seen from the far side: cosine at which its veil begins, share and narrowness of the skirt of its glow, w: see STEAM
uniform float uInk, uReachFine;        // uReachFine: how far from the eye edges are torn into shreds
uniform float uNight;                  // thin vapour between the billows, per metre: 0 until the sky is dark
uniform vec4 uDeep;                    // how much of its opacity steam shows to the glow of the steam behind it; share of a beam that the steam around passes on; most that a shadow may hold back; share of the forward glow that reaches into a shadow
uniform vec3 uSkyAmb;
uniform vec3 uBeam[${SPOT_N}];             // colour x strength of each floodlight in the steam
uniform vec4 uToLamp[${SPOT_N}];           // direction from the eye to each floodlight, w = 1 when it is on
uniform float uReach[${SPOT_N}];           // the low lamps are drawn with a flatter falloff, so their shafts reach across the pool
uniform float uLowReach[${SPOT_N}];        // the same for the fog that lies on the water far from a floodlight on the wing: where its beam comes down flat it lights the bank white-gold
uniform float uHaze;                   // droplets between the wisps, per metre
uniform vec3 uLens[${SPOT_N}];             // xy radius of the lamp's glass in shadow map units, z 1 / distance of what stands before it
uniform float uWiden[${SPOT_N}];
uniform float uEnd[${SPOT_N}];              // how far each floodlight's shadow map reaches, metres
uniform vec4 uScreen;                  // the railing's lamp; w: how far beside its beam the viewer stands (0 = in line with it or far away)
uniform float uNear[${SPOT_N}];             // 1 = the viewer stands beside this lamp near the ground, 0 = more than 9 m from it
uniform vec4 uBehind;                  // direction in which the visitor's own shadow falls, w how much it matters here
uniform vec4 uFan;                     // direction in which the railing's lamp shines, w how well the visitor stands in line with it
uniform vec4 uHers;                    // direction to the lamp behind Leda, w how well the visitor stands in line with the two
uniform ivec2 uVisLights;              // the two floodlights in which the visitor's own shadow shows
uniform ivec2 uLoops;                  // number of floodlights, number of places where the light of the air is looked up. Uniforms, so that the loops over them stay loops:
                                       // with constant bounds Direct3D's compiler writes their bodies out once per round, and this shader was too long for it
uniform vec4 uGlobe[${GLOBE_N}];           // lamp globes: xyz, weight
const vec3 LAMP = vec3(${LAMP_COLOR.map(c => (c * LAMP_POWER).toFixed(3))});
const vec3 LUMA = vec3(0.3, 0.6, 0.1), CITY = vec3(0.0040, 0.0045, 0.0060);      // CITY: the sky over a town is never quite dark
const vec2 NONE = vec2(1e6, -1e6);
const float SHEET = 0.24;                  // metres: at this height the mist that lies on the water has thinned to a third
const vec2 SHEET_AT = vec2(7.3, 8.5);      // metres from the railing's lamp: between these the droplets hang as a sheet for a viewer beside the beam

// Start and end of the ray inside the steam over one half pool. side = +1: right, -1: left.
vec2 bankRange(vec3 v, float side, float tMax){
  vec3 o = vec3(uEye.x * side, uEye.y, uEye.z), d = vec3(v.x * side, v.yz);
  d = mix(d, vec3(1e-5), lessThan(abs(d), vec3(1e-5)));
  float a = (uWaterY - o.y) / d.y, b = (uWaterY + ${f(TOP)} - o.y) / d.y;
  vec2 r = vec2(max(min(a, b), 0.0), min(max(a, b), tMax));
  vec2 x = vec2(uBox.x - o.x, uBox.x + uBox.y - o.x) / d.x, z = vec2(-uBox.z - o.z, uBox.z - o.z) / d.z;
  r = vec2(max(r.x, max(min(x.x, x.y), min(z.x, z.y))), min(r.y, min(max(x.x, x.y), max(z.x, z.y))));
  vec2 c = o.xz - vec2(uRing.x, 0.0), range = NONE;
  float A = dot(d.xz, d.xz), B = dot(c, d.xz), q = B * B - A * (dot(c, c) - uRing.y);
  if (q > 0.0){ q = sqrt(q); range = vec2(max(r.x, (-B - q) / A), min(r.y, (-B + q) / A)); }
  return range;
}

// Start and end of the ray inside floodlight i's cone.
vec2 coneRange(int i, vec3 v, float tMax){
  vec2 range = NONE;
  if (uBeam[i].g > 0.0){
    vec3 D = uSpotDir[i], co = uEye - uSpotPos[i];
    float c2 = uSpotCone[i].x * uSpotCone[i].x, vd = dot(v, D), cd = dot(co, D), vc = dot(v, co);
    float a = vd * vd - c2, b = vd * cd - vc * c2, c = cd * cd - dot(co, co) * c2, q = b * b - a * c;
    if (abs(a) < 1e-5) range = vec2(0.0, tMax);
    else if (q <= 0.0){ if (a > 0.0) range = vec2(0.0, tMax); }
    else {
      q = sqrt(q);
      float t0 = (-b - q) / a, t1 = (-b + q) / a;
      if (a < 0.0){ if (cd + 0.5 * (t0 + t1) * vd > 0.0) range = vec2(t1, t0); }     // crosses the cone; the test drops its mirror image
      else range = vd > 0.0 ? vec2(t1, tMax) : vec2(0.0, t0);
    }
  }
  return range;
}

// Shadow map at q (not yet divided by q.w), 1 = lit. w: thin bars throw a slightly fuller shadow.
float lit(vec4 q, vec2 shift, float w){
  float a = 0.0;
  if (q.w >= 0.02){
    vec3 s = vec3(q.xy / q.w + shift, q.z / q.w - 0.00003); a = textureGrad(uShadowAtlas, vec3(s.x + w, s.yz), vec2(0.0), vec2(0.0));      // textureGrad without a slope: Direct3D's
    if (w > 0.0 && a > 0.0) a = min(a, textureGrad(uShadowAtlas, vec3(s.x - w, s.yz), vec2(0.0), vec2(0.0)));                                        // textureLod on a shadow map asks for derivatives, and this runs in a loop
  }
  return a;
}
// Light that floodlight i scatters towards the eye at p. self: what the steam lets through on the way to p.
// cut: where inside the step to look for shadows, metres from p along the ray. glass: three points on the lamp's glass.
float gTear = 1.0;                       // round 11: the outline of the glow about a floodlight, torn by the steam it hangs in: > 1 pulls it in, < 1 lets it reach further
void beam(int i, bool low, vec3 p, vec3 v, vec3 cut, float self, float broad, float glow, float rim, vec2 body, vec4 live, mat3x2 glass, inout vec3 L, inout vec3 seen){
  vec3 d = uSpotPos[i] - p;
  float d2 = dot(d, d), ds = sqrt(d2);
  vec3 l = d / ds;
  float cone = smoothstep(uSpotCone[i].x, uSpotCone[i].y, -dot(l, uSpotDir[i])) * (1.0 - smoothstep(0.8 * uEnd[i], uEnd[i], ds));      // where its shadow map ends, the beam ends
  vec4 q = uSpotMat[i] * vec4(p, 1.0);
  if (cone > 0.0 && q.w > 0.0){
    // Close to the lens the inverse square would burn out into a ball and hide the shafts, so the steam sees a softer
    // source and gets that energy back at 6-25 m, where the shadows hang.
    float c = dot(l, v), off = max(1.0 - c, 0.0);
    float lowReach = uLowReach[i] * (1.0 - smoothstep(0.5, 1.7, p.y - uWaterY)) * smoothstep(27.0, 37.0, ds) * smoothstep(0.3, 0.75, c);      // the lowest 1.5 m over the water, more than 30 m from the lamp, seen towards it: from beside or behind the fog stays as it was
    float base = 1.0 + 0.07 * min(ds, 22.0) + uReach[i] * d2, more = lowReach * d2;
    vec3 E = uBeam[i] * (cone * uGain.x * (base + more) / (d2 + 18.0));
    float fwd = 1.0 / (1.0 + uPhase.y * off), back = 1.0 / (1.0 + 2.0 * (1.0 + c));
    float phase = uPhase.x * fwd * fwd + uPhase.z * back * back + uPhase.w;
    vec3 X = mix(E, vec3(1.14, 0.97, 0.70) * dot(E, LUMA), 0.10 + 0.50 * more / (base + more)) * phase;     // light that bounces about in the steam loses colour, most in the bank on the water
    float top = max(X.r, max(X.g, X.b));
    X *= broad / (1.0 + 0.8 * top);               // never white: detail and shadows survive next to a floodlight
    float ahead = dot(X, LUMA) * uPhase.x * fwd * fwd / phase;                    // the part that droplets pass on in nearly the direction of the beam
    // Big droplets scatter only a few degrees off the beam: the round yellow glow about a lamp seen through steam.
    // Being part of the march it takes the shape of the rags, and whatever stands before the lamp cuts into it.
    float g0 = off * 3000.0, g1 = off * uAureole.x, g2 = off * uFar[i].z, em = max(E.r, max(E.g, E.b)); vec3 X0 = X;
    X += (em / (em + 0.3) * uGain.w * glow) * (uGlow[i] * (0.6 * exp(-pow(g1 * gTear, 2.5)) + uFar[i].y / (1.0 + g2 * g2)) + mix(uGlow[i], vec3(1.0, 0.80, 0.36), 0.35) * (1.1 * exp(-off * 2200.0)) + vec3(0.80, 0.82, 0.36) / (1.0 + g0 * g0));      // a hot core that falls fast, on a wide soft skirt
    // The steam itself, close to a wing's floodlight and seen within a few degrees of it: a rag that crosses before the lamp lights up as it passes,
    // brightest at the lamp, and fades as it climbs away. So the glow has the outline of the rags, not of a disc. rim: the share of real steam here.
    float lobe = i == 0 || i == 5 ? rim * exp(-off * 400.0) * (1.0 - smoothstep(20.0, 30.0, ds)) * smoothstep(3.3, 4.8, p.y - uWaterY) : 0.0;      // above 4 m only: the steam before the wall under the lamp stays as it is
    lobe *= 1.0 - 0.4 * smoothstep(6.0, 8.0, p.y - uWaterY);                    // thinning upward: steam in lamplight, not a flame
    X += (em / (em + 0.3) * uGain.w * 0.5 * lobe) * mix(uGlow[i], vec3(0.75, 0.65, 0.47), 0.6);      // pale gold of the same brightness as the lamp's own deep yellow: what many droplets hand on loses colour
    float e = dot(X, LUMA), sh = 1.0;
    if (e > 0.02 * dot(L, LUMA) + 0.0005){        // a beam that adds less than a fiftieth to the light of this place shows no shadow: no need to look for one
      // Each step looks from another point of the lamp's glass: edges get a penumbra that grows with the distance from whatever throws the shadow.
      vec4 along = uSpotMat[i] * vec4(v, 0.0); vec2 lens = uLens[i].xy * max(uLens[i].z - 1.0 / ds, 0.0); float w = uWiden[i] * (low ? 1.0 : smoothstep(0.95, 0.985, c));      // a floodlight on a roof: only when you look towards it, where the shadow of a lamp post comes at you
      // low: a lamp near the ground, whose shadows (bars of a railing) are narrower than a step is long. There the step looks in three places, each
      // from another point of the glass. (Fewer places where the ray runs along the shadows was tried: it saves a fifth and shows as grain in them.)
      bool three = low && (i == 4 || ds < 14.0 || p.y < 4.0);                 // far from the railing's lamp and high above it (the rags along the far rim) its shadows are wide and soft: one place is enough
      vec4 q0 = q; if (three) q0 = q + along * cut.x;
      sh = lit(q0, lens * glass[0], w);
      if (three) sh = (sh + lit(q + along * cut.y, lens * glass[1], w) + lit(q + along * cut.z, lens * glass[2], w)) / 3.0;
      sh *= i == uVisLights.x ? body.x : i == uVisLights.y ? body.y : 1.0;
      if (uLiveN > 0) sh *= liveOf(i, live);                                     // guests that walk through the beam, see visitor.js and walkers.js
    }
    // Light that is passed on forwards finds its way round whatever stands in the beam, the more the farther behind it. At dusk the sky
    // fills a shadow and nobody misses that light; at night it is all there is (uDeep.w grows as the sky goes dark). Then a shadow seen
    // towards the lamp is dark where it begins, right behind the statue or the post, and dissolves into the glow as it comes at you: it is
    // never a black hole in that glow. Seen from beside or behind the lamp it stays as deep as it is.
    float spill = uDeep.w * smoothstep(1.2, 3.0, ds * uLens[i].z) * (1.0 - smoothstep(0.97, 0.995, c)) * (ahead + e - dot(X0, LUMA)) / max(e, 1e-6);
    L += X * ((sh + (1.0 - sh) * spill) * self);
    // z: the share of the blocked light that is drawn deeper than life (see shade in main): that of a lamp near the ground beside which the viewer stands,
    // seen from beside or behind it (his own shadow, the stripes of the railing), and a good part of that of the floodlights on the roof of the arcade, seen towards
    // them (thin lamp posts stand before them). Every other shadow is what it is: missing light of one lamp. Deepened, the shadow of the statue seen from the
    // far end of the pool at night stood in the lit steam like a column of black smoke.
    seen += e * vec3(sh, 1.0 - sh, (1.0 - sh) * max((1.0 - smoothstep(0.3, 0.8, c)) * uNear[i], uFar[i].w * smoothstep(0.8, 0.95, c)));
  }
}

float pool(vec2 q){                              // how much mist lies on the water here: 0 on dry ground
  vec3 d = textureLod(uPlan, vec2(abs(q.x) / ${f(PLAN.x)}, 0.5 + q.y / ${f(PLAN.z)}), 0.0).rgb;
  return max((q.x > 0.0 ? smoothstep(0.0, 0.7, d.r) : smoothstep(0.0, 0.7, d.b)), 0.90 * smoothstep(0.0, 1.0, d.g));
}
// thin: the light of the thin vapour between the billows at the same place (see uNight)
vec3 ambient(vec3 p, out vec3 thin){             // sky, lamps, windows, glowing water
  vec3 li = lampLight(p), b = vec3(0.0);
  li *= uGain.y; li = li / (1.0 + 0.30 * li.g) + uSkyAmb + CITY;           // a droplet sends 1 / (4 pi) of all the light around it towards the eye; only close to a lamp a little less, or its surroundings would burn out
  // And what the lit steam around passes on: every floodlight once more, weak, without shadows, wider than its beam and to all sides alike.
  // So steam that no beam reaches, and steam in a shadow, is dim but never black beside steam that glows.
  for (int i = ZERO; i < ${SPOT_N}; i++){
    vec3 d = uSpotPos[i] - p; float d2 = dot(d, d), ds = sqrt(d2);
    float cone = smoothstep(uSpotCone[i].x - 0.3, uSpotCone[i].y, -dot(d, uSpotDir[i]) / ds) * (1.0 - smoothstep(0.8 * uEnd[i], uEnd[i], ds));
    b += uBeam[i] * (cone * (1.0 + 0.07 * min(ds, 22.0) + uReach[i] * d2) / (d2 + 18.0));
  }
  b *= uGain.x;
  thin = 0.2 * b; thin = li + thin / (1.0 + 0.8 * max(thin.r, thin.g));       // lit from the side by every floodlight, without shadows
  b *= uDeep.y;
  return li + b / (1.0 + 3.0 * b.g);
}
// How much thin vapour hangs at p: most low over the pool, none at the rim of the space that the steam fills (so it ends nowhere with an edge).
float thinAir(vec3 p){
  float x = abs(p.x), h = max(p.y - uWaterY, 0.0); vec2 c = vec2(x - uRing.x, p.z);
  return exp(-h / 4.0) * (1.0 - smoothstep(${f(TOP - 3)}, ${f(TOP)}, h)) * smoothstep(uBox.x, uBox.x + 6.0, x) * (1.0 - smoothstep(uBox.x + uBox.y - 4.0, uBox.x + uBox.y, x))
    * (1.0 - smoothstep(uBox.z - 4.0, uBox.z, abs(p.z))) * (1.0 - smoothstep(0.5, 1.0, dot(c, c) / uRing.y));
}

void main(){
  // Nearest and farthest surface among the screen pixels that this cell covers.
  ivec2 px = ivec2(gl_FragCoord.xy), full = textureSize(tDepth, 0);
  vec2 cell = vec2(full) / uSize;
  ivec2 c0 = ivec2(floor(vec2(px) * cell + 0.002)), c1 = min(ivec2(ceil(vec2(px + 1) * cell - 0.002)) - 1, full - 1);
  float zN = 1.0, zF = 0.0;
  for (int k = ZERO; k < 16; k++){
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
  outNone = vec4(0.0); outFog = outNear = vec4(0.0, 0.0, 0.0, 1.0); outDist = vec4(dF, dN, min(dF, 25.0), min(dN, 25.0));

  float side = uEye.x < 0.0 ? -1.0 : 1.0;
  vec2 A = bankRange(v, side, tS), B = bankRange(v, -side, tS);
  float lenA = A.y - A.x, lenB = B.y - B.x;
  bool inA = lenA > 0.02; int nB = lenB > 0.02 ? max(uSteps / 5, 3) : 0;
  float solid = 0.45 * (1.0 - smoothstep(90.0, 140.0, dF));                    // before a wall the visitor's own shadow keeps this share of the beam: against the dark facade it would be a hole cut into the picture; before the sky it is as deep as it is
  vec4 rnd = fract(texelFetch(uBlue, px & 127, 0) + uSeed); int odd = (px.x + px.y + int(uAureole.y)) & 1;      // odd: a chessboard that changes sides with every picture

  // The sheet of mist on the water: exponential in height, so its thickness along the ray is known. One sample stands for it.
  float h0 = uEye.y - uWaterY, h1 = h0 + v.y * tS, low = min(h0, h1), K = max(abs(v.y), 2e-3) / SHEET;
  float tM = -1.0, odM = 0.0, odN = 0.0;                                      // odN: the part of the sheet that lies before the nearest surface
  if (low < 4.0 * SHEET){
    float len = min(tS, 24.0), full = 1.0 - exp(-K * len), s = -log(1.0 - rnd.g * full) / K;
    tM = h1 < h0 ? tS - s : s;
    vec3 p = uEye + v * tM;
    float wet = pool(p.xz);
    if (wet > 0.0 && tM > 0.0){
      vec2 q = p.xz - uWind * uLook.w * 0.6;
      float a = textureLod(uDetail, vec3(q * 0.09, uLook.w * 0.02), 0.0).r, b = textureLod(uDetail, vec3(q * 0.29 + 0.13 * a, uLook.w * 0.05), 0.0).r;
      float c = textureLod(uDetail, vec3(q * 0.86 + 0.10 * b, uLook.w * 0.09), clamp(log2(tM * 0.12), 0.0, 4.0)).r;
      odM = uLook.x * uLook.y * wet * 0.09 * full / K * smoothstep(0.46, 0.72, 0.5 * a + 0.32 * b + 0.18 * c);
      odN = odM * exp(-max(min(h0, h0 + v.y * tN), 0.0) / SHEET) * (1.0 - exp(-K * min(tN, 24.0))) / full; odM *= exp(-max(low, 0.0) / SHEET);
    }
  }
  // (A ray that meets no steam at all runs through what follows without a single lookup and leaves the values above as they are: main has one way out.)
  // The air between the wisps is clear, except when you look towards a floodlight: then even a few droplets glow, and the
  // shadows of whatever stands before the lamp hang in that glow.
  float haze = 0.0, ball = 0.0, nearLamp = 0.0;                              // ball: how deep inside the round glow of a floodlight this ray runs
  for (int i = ZERO; i < ${SPOT_N}; i++) nearLamp = max(nearLamp, uToLamp[i].w * smoothstep(0.985, 0.992, dot(v, uToLamp[i].xyz)));
  if (nearLamp > 0.0){                                                       // steam some 18 m away drifts and rises through the glow: two looks for the whole ray
    vec3 q = uEye + v * 18.0; q = vec3(q.x - uWind.x * uLook.w, q.y * 0.62 - 0.36 * uLook.w, q.z - uWind.y * uLook.w);
    float a = textureLod(uDetail, q * 0.085, 0.0).r, b = textureLod(uDetail, q.zyx * 0.21 + 0.21, 0.0).r;
    gTear = mix(1.0, mix(0.72, 1.45, smoothstep(0.22, 0.78, 0.65 * a + 0.35 * b)), nearLamp);
  }
  for (int i = ZERO; i < ${SPOT_N}; i++){
    float c = dot(v, uToLamp[i].xyz), g = max(1.0 - c, 0.0) * uAureole.x;
    haze = max(haze, uToLamp[i].w * smoothstep(uFar[i].x, 0.9988, c)); ball = max(ball, uToLamp[i].w * exp(-pow(g * gTear, 2.5)));
  }
  // The same behind you when you stand before a low lamp: your own shadow needs something to fall on, as high as it reaches.
  // And before you when you stand in line with Leda and her lamp: her shadow comes towards you through the air.
  float behind = uBehind.w * smoothstep(0.70, 0.93, dot(v, uBehind.xyz)), fan = uFan.w * smoothstep(0.74, 0.95, dot(v, uFan.xyz)), hers = uHers.w * smoothstep(0.86, 0.975, dot(v, uHers.xyz));
  float own = max(max(behind, fan), hers), dropsOwn = max(1.5 * behind, 2.6 * fan) * 0.030 * uLook.x, drops = max(dropsOwn, 1.40 * hers * 0.030 * uLook.x);      // the railing's stripes are thin planes: they need more to show
  float forward = haze * uHaze * (0.3 + 0.7 * uLook.x); bool fine = own > 0.01;
  haze = forward + drops;
  // The droplets in which Leda's shadow hangs answer to her own lamp only (hazeHers): lit by the floodlights on the roofs as well they would fill the
  // shadow with light, and the wedge above her would fade.
  float hazeBroad = 1.8 * dropsOwn / (haze + 1e-6), hazeHers = 1.8 * drops / (haze + 1e-6), hazeGlow = 8.5 * forward / (haze + 1e-6);

  // Where the ray leaves the sheet of droplets before the railing's lamp (see below): between two spheres about the lamp, in closed form.
  vec2 sheet = NONE;
  if (uScreen.w * fan > 0.01){
    vec3 co = uEye - uScreen.xyz; float B = dot(co, v), C = dot(co, co), q1 = B * B - C + SHEET_AT.x * SHEET_AT.x, q2 = B * B - C + SHEET_AT.y * SHEET_AT.y;
    if (q1 > 0.0 && q2 > 0.0) sheet = vec2(sqrt(q1), sqrt(q2)) - B;                // the viewer stands inside both (see pickVisitorLights): the ray leaves each of them once
  }
  vec2 reach[${SPOT_N}] = vec2[${SPOT_N}](${Array(SPOT_N).fill('NONE').join(', ')});              // where the ray runs inside each floodlight's cone
  for (int j = ZERO; j < ${SPOT_N}; j++){ if (j >= uLoops.x) break; reach[j] = coneRange(j, v, tS); }
  // The light of the air, looked up at fixed distances and blended in between: five places over the near half pool (0 to 4), one over the far one (5),
  // one in the sheet of mist (6). thinL: the thin vapour's light at the same places, thinD: how much of it hangs there (only at night).
  vec3 air[${PLACES}] = vec3[${PLACES}](${Array(PLACES).fill('vec3(0.0)').join(', ')}), thinL[${PLACES}] = vec3[${PLACES}](${Array(PLACES).fill('vec3(0.0)').join(', ')});
  float thinD[${PLACES}] = float[${PLACES}](${Array(PLACES).fill('0.0').join(', ')});
  for (int j = ZERO; j < ${PLACES}; j++){
    if (j >= uLoops.y) break;
    if (j < 5 ? inA : j == 5 ? nB > 0 : odM > 1e-4){
      float at = j == 0 ? A.x : j == 1 ? A.x + 2.5 : j == 2 ? A.x + 8.0 : j == 3 ? A.x + 20.0 : j == 4 ? A.x + 45.0 : j == 5 ? B.x + 0.5 * lenB : tM;
      vec3 q = uEye + v * at, th = vec3(0.0);
      if (uNight > 0.0 && j < 6) thinD[j] = thinAir(q);
      if (j == 6) q = q + vec3(0.0, 0.3, 0.0);
      air[j] = ambient(q, th); thinL[j] = th;
    }
  }

  // The slices end at distances that do not depend on what the ray hits: on both sides of an outline the steam is sampled at the same places.
  // One extra cut lies at the nearest surface of the cell. The sums at that moment are the near layer.
  float T = 1.0, Tl = 1.0, repSum = 0.0, repW = 1e-6, Tn = 1.0, Tln = 1.0, repN = min(tN, 25.0), tPrev = A.x, inked = 0.0;
  vec3 S = vec3(0.0), Sn = vec3(0.0), Sd = vec3(0.0), Sdn = vec3(0.0);      // Sd: the part of S that comes from droplets between the wisps, not from steam
  // Which of the visitor's two silhouettes (0 or 1; -1: none) lies in the first and in the second of his floodlights: as ownShadow() picks them, once per ray.
  ivec2 tile = ivec2(uVisLights.x < 0 ? -1 : uVisLights.x == uVisSpot.x ? 0 : uVisLights.x == uVisSpot.y ? 1 : -1, uVisLights.y < 0 ? -1 : uVisLights.y == uVisSpot.x ? 0 : uVisLights.y == uVisSpot.y ? 1 : -1);
  bool open = edge, film = false; int k = 0, m = 0;                          // open: the nearest surface is still ahead
  for (int i = ZERO; i < ${LOOP_MAX}; i++){
    inA = inA && tPrev < A.y - 1e-3;
    if (!inA && m == 0 && nB > 0) tPrev = B.x;                               // on to the steam over the other half pool
    bool more = inA || m < nB; film = !more;
    if (open && (film || tPrev > tN - 1e-3)){ Sn = S; Sdn = Sd; Tn = T; Tln = Tl; if (repW > 2e-6) repN = repSum / repW; open = false; }
    float t = 0.0, dt = 0.0, lap = 0.0; vec3 amb = vec3(0.0);                // lap: how much of this step lies in the sheet of droplets
    if (inA){
      float s = float(k + 1) / float(uSteps), end = min(A.x + 46.0 * s * (0.3 + 0.7 * s), A.y);
      if (open && end > tN) end = tN; else k++;
      dt = end - tPrev; t = tPrev + dt * rnd.r;
      lap = max(min(end, sheet.y) - max(tPrev, sheet.x), 0.0); if (lap > 0.0) t = max(tPrev, sheet.x) + lap * rnd.r;      // a step that crosses the sheet looks for its shadows inside it
      tPrev = end; s = t - A.x;
      amb = s < 2.5 ? mix(air[0], air[1], s / 2.5) : s < 8.0 ? mix(air[1], air[2], (s - 2.5) / 5.5) : s < 20.0 ? mix(air[2], air[3], (s - 8.0) / 12.0) : mix(air[3], air[4], min((s - 20.0) / 25.0, 1.0));
    } else if (more){
      m++; float end = B.x + lenB * float(m) / float(nB); dt = end - tPrev; t = tPrev + dt * rnd.r; tPrev = end; amb = air[5];
    } else { if (odM <= 1e-4) break; t = tM; amb = air[6]; }                     // last comes the sheet of mist, in one sample
    vec3 p = uEye + v * t;
    vec4 V = textureLod(uVol, volumeUv(p), 0.0);
    float od = odM, broad = 1.0, broadH = 1.0, glow = 1.0, real = 1.0, dense = 0.0;                   // real: share of the steam itself; the rest are the few droplets between the wisps
    if (!film){
      float b = V.r; bool thin = b < 0.02;
      if (thin && (haze < 1e-5 || (!fine && ((i + odd) & 1) == 1))) continue;        // nothing here but the few droplets towards a lamp: they change slowly along the ray, so every second step stands for two: the even ones in one picture, the odd ones in the next, and the other way round in the cell beside it, so the memory of the resolve holds both alike. Not where a shadow hangs in droplets of its own (visitor, railing, Leda)
      float e = uLook.z * (0.3 + 0.7 * exp(-t / 12.0)) * (1.0 - smoothstep(uReachFine * 0.5, uReachFine, t)) * (1.0 - (1.0 - smoothstep(0.5, 1.6, p.y - uWaterY)) * smoothstep(0.75, 0.95, b));      // not the dense fog that lies on the water: it is a bank, not threads   // fine threads, strongest near the eye
      if (e > 0.01 && b > 0.01){
        vec3 q = vec3(p.x - uWind.x * uLook.w, p.y * 0.62 - 0.36 * uLook.w, p.z - uWind.y * uLook.w);
        float w = textureLod(uDetail, vec3(q.x * 0.24 + q.z * 0.073, q.z * 0.24 - q.x * 0.073, q.y * 0.40), clamp(log2(dt * 5.0), 0.0, 3.0)).r;
        b *= 1.0 - e * (1.0 - w);
      }
      float s1 = ${f(SIGMA)} * uLook.x * b * b, s2 = haze * exp(-max(p.y, 0.0) * mix(0.15, 0.08, fan)) * (thin && !fine ? 2.0 : 1.0);
      if (own > 0.01){                                                       // torn, so that it stays steam
        vec3 q = vec3(p.x - uWind.x * uLook.w, p.y * 0.6 - 0.3 * uLook.w, p.z - uWind.y * uLook.w) * 0.115;
        float torn = 0.45 + 2.3 * smoothstep(0.34, 0.76, textureLod(uDetail, q, 0.5).r);                    // never quite gone, or it would swallow the outline
        s2 *= mix(1.0, mix(torn, 1.25, 0.7 * uScreen.w) * smoothstep(1.5, 4.5, t), own);                         // and not right before your eyes
      }
      // In line with the railing's lamp a shadow is seen along its length and stands in the droplets as a figure, however deep they hang. From beside the
      // lamp the same shadow is a slab seen from its side: a dark gap, no figure. For a viewer there the droplets gather in one thin sheet, 8 m before the
      // lamp: on it whoever walks through the beam stands as a giant, as on a screen. The sheet belongs to the place, not to the passers-by: it does not
      // come and go with them. Its share of each step is known exactly (lap), so it adds no grain.
      if (uScreen.w > 0.0) s2 *= mix(1.0, 6.8 * uAureole.z * lap / max(dt, 1e-3), uScreen.w * fan);
      od = (s1 + s2) * dt * smoothstep(0.12, 1.3, t); real = s1 / (s1 + s2 + 1e-6); dense = s1;
      broad = (s1 + hazeBroad * s2) / (s1 + s2 + 1e-6); broadH = (s1 + hazeHers * s2) / (s1 + s2 + 1e-6); glow = (2.0 * s1 + hazeGlow * s2) / (s1 + s2 + 1e-6);      // the big droplets that glow about a lamp ride in the steam itself more than in the clear air between: the glow takes the shape of the rags
    }
    if (od < 1.5e-4){ if (film) break; continue; }

    // Second review, B1: low over the water the steam is a dim grey blanket with the light above it, not a lit bank: what stands above takes a good
    // part of the sky's, the pools' and the floodlights' light before it gets down there. blanket: 1 in the lowest 1.5 m, 0 above 2.8 m.
    float hw = p.y - uWaterY, blanket = 1.0 - smoothstep(1.5, 2.8, hw), lowFog = (1.0 - smoothstep(0.5, 1.4, hw)) * smoothstep(0.08, 0.30, dense);      // lowFog: the dense fog that lies on the water (the bank before the statue): it keeps its glow
    vec3 L = amb * ((0.4 + 0.6 * V.a) * real), L0 = L;     // light from all sides, a good part of it from below: only the sky's share is shaded by the steam above.
                                                                             // The droplets between the wisps show only what a floodlight sends them: unlit they add nothing and hide nothing.
    float turn = 6.2832 * fract(rnd.b + float(i) * 0.61803), u = fract(rnd.a + float(i) * 0.75488);
    vec3 cut = film ? vec3(0.0) : max(lap > 0.0 ? lap : dt, 0.0) * ((vec3(0.0, 1.0, 2.0) + fract(rnd.g + float(i) * 0.56984)) / 3.0 - rnd.r);
    vec2 d0 = vec2(cos(turn), sin(turn)), d1 = 0.866 * vec2(-d0.y, d0.x) - 0.5 * d0, d2 = -d0 - d1;       // a third of a turn apart
    mat3x2 glass = mat3x2(sqrt(u) * d0, sqrt(fract(u + 0.3333)) * d1, sqrt(fract(u + 0.6667)) * d2);
    // The silhouettes of the visitor (two) and of the guests (uLiveN) in one loop: passing() stands in this program once, not eight times
    // (ownShadow() twice with two each, liveAll() with four). Same lookups, same numbers.
    vec2 own = vec2(1.0); vec4 live = vec4(1.0), P1 = vec4(p, 1.0);                // live: the guests, looked up once per point, picked per floodlight
    for (int s = ZERO; s < ${2 + LIVE}; s++){
      if (s >= 2 + uLiveN) break;
      int n = s == 0 ? tile.x : s == 1 ? tile.y : s - 2;
      if (n >= 0){
        float id = float(n); vec4 info = vec4(0.0), q = vec4(0.0);
        if (s < 2){ info = uVisInfo[min(n, 1)]; q = uVisMat[min(n, 1)] * P1; } else { id += 2.0; info = uLiveInfo[n]; q = uLiveMat[n] * P1; }
        float o = passing(id, info, q);
        if (s == 0) own.x = o; else if (s == 1) own.y = o; else { vec4 pick = vec4(equal(ivec4(n), ivec4(0, 1, 2, 3))); live = live * (1.0 - pick) + o * pick; }
      }
    }
    vec2 body = max(own, vec2(solid));
    float deep = mix(V.g, 0.4 * V.g + 0.6 * sqrt(sqrt(V.g)), lowFog) * (1.0 + 2.4 * lowFog) * (1.0 - 0.45 * blanket * (1.0 - lowFog));                          // what the big floodlight sends into the steam: straight (V.g), and scattered many times on its way, which reaches four times as deep: dense fog on the water glows, it is not grey inside
    vec3 seen = vec3(0.0);                                                   // floodlight that arrives, floodlight that is blocked, and the blocked share of lamps behind or beside the viewer
    // The floodlights in their order: 0 and 5 on the wings (what reaches the steam: deep), 1 and 2 on the roofs of the arcade (half shaded by the steam above),
    // 3 and 4 near the ground (V.b; 4 is the lamp behind Leda, see pickVisitorLights). One loop, so that beam() stands in the shader once and not six times.
    for (int j = ZERO; j < ${SPOT_N}; j++){
      if (j >= uLoops.x) break;
      if (t > reach[j].x && t < reach[j].y){
        bool lowLamp = j == 3 || j == 4;
        beam(j, lowLamp, p, v, cut, j == 4 ? V.b * (1.0 - 0.45 * blanket) : j == 3 ? V.b : j == 0 || j == 5 ? deep : 0.5 + 0.5 * V.a, j == 4 ? broadH : broad, glow, real, body, live, glass, L, seen);
      }
    }

    L -= L0 * (0.45 * blanket * (1.0 - 0.5 * lowFog));                       // taken off here, after the floodlights: they decide by the full light of the air whether a shadow is worth a lookup
    // Moderate exaggeration, for the shadows that the visitor stands at (seen.z): such a shadow also dims the fill of the other lamps and the sky, so it
    // reads as a dark body. Not when you look towards the lamp, and not from far away: there a shadow is nothing but missing light, or it would stand
    // in the glow like smoke.
    float shade = seen.z / (seen.x + seen.y + 0.12);
    L *= 1.0 - uGain.z * shade;
    float tr = exp(-od), a = Tl * (1.0 - tr);                                // what this slice adds, by its own opacity (Hillaire 2015), albedo 1
    S += L * a; Sd += L * (a * (1.0 - real));
    if (film && edge){ float tn = exp(-odN); Sn += L * (Tln * (1.0 - tn)); Tn *= tn; }
    float rw = a * (0.02 + dot(L, LUMA));
    repSum += rw * t; repW += rw;
    tr = exp(-od * real);
    T *= tr;
    // The glow of the steam behind passes through steam far better than the sight of a wall does: droplets hand light on, mostly forwards.
    // So unlit steam before lit steam is a grey veil, not a black body. Shadowed steam holds back more of that glow than its density
    // alone would: this lets a shaft read as a dark body from the side; but never more than uDeep.z in all, or a large shadow would stand
    // in the glow like smoke. All of this acts on the glow only, never on the surfaces behind (T).
    float ink = min(od * uInk * shade, max(uDeep.z - inked, 0.0)); inked += ink;
    Tl *= exp(-od * real * uDeep.x - ink);
    if (film) break;
    if (T < 0.012){ T = 0.0; if (Tl < 0.05) break; }
  }

  if (open){ Sn = S; Sdn = Sd; Tn = T; if (repW > 2e-6) repN = repSum / repW; }
  // The droplets that carry Leda's shadow are there for the air above and behind her. Before something solid and near (herself, her drum, the water) most
  // of their light is left out: added on top of her it wiped her out as soon as you stepped out of her shadow. By the distance of the surface alone, so
  // both layers of a cell agree.
  if (hers > 0.0){
    float cut = smoothstep(0.0, 0.45, hers) * 0.92;
    S = max(S - Sd * (cut * (1.0 - smoothstep(26.0, 50.0, dF))), vec3(0.0)); Sn = max(Sn - Sdn * (cut * (1.0 - smoothstep(26.0, 50.0, dN))), vec3(0.0));
  }

  // Between the billows hangs thin vapour, too thin to show before the sky at dusk. At night it glows in the floodlights before a black sky: without it
  // a gap between two lit plumes stands in the picture like a plume of black smoke. Summed up from the five places where the light of the air was
  // looked up anyway: no step and no lookup more. It adds light and hides nothing.
  if (uNight > 0.0){
    vec3 H = vec3(0.0); float part = 1.0;
    if (lenA > 0.02){
      vec4 seg = clamp(vec4(min(lenA, 45.0)) - vec4(0.0, 2.5, 8.0, 20.0), vec4(0.0), vec4(2.5, 5.5, 12.0, 25.0));
      vec3 f0 = thinL[0] * thinD[0], f1 = thinL[1] * thinD[1], f2 = thinL[2] * thinD[2], f3 = thinL[3] * thinD[3], f4 = thinL[4] * thinD[4];
      H = 0.5 * (seg.x * (f0 + f1) + seg.y * (f1 + f2) + seg.z * (f2 + f3) + seg.w * (f3 + f4));
      part = clamp((tN - A.x) / lenA, 0.0, 1.0);
    }
    if (nB > 0) H += lenB * thinL[5] * thinD[5];
    H *= uNight;
    S += H * (0.4 + 0.6 * T); Sn += H * part * (0.4 + 0.6 * Tn);                 // what lies behind dense steam is hidden by it
  }

  // Halo of each near lamp globe: closed form of the inverse-square light along the ray, times the steam next to the globe.
  if (lenA > 0.02) for (int g = ZERO; g < ${GLOBE_N}; g++){
    vec3 o = uGlobe[g].xyz - uEye;
    float tc = dot(o, v), h2 = max(dot(o, o) - tc * tc, 0.0);
    if (uGlobe[g].w <= 0.0 || h2 > 9.0 || tc < -2.0) continue;
    float r = sqrt(h2 + 0.035), at = (atan((tS - tc) / r) + atan(tc / r)) / r;
    float V = textureLod(uVol, volumeUv(uEye + v * clamp(tc, 0.0, tS)), 0.0).r;
    float sig = ${f(SIGMA)} * uLook.x * V * V + 0.0035, fade = 1.0 - smoothstep(2.5, 9.0, h2);
    vec3 add = LAMP * (uGlobe[g].w * uGain.y * pow(max(T, 0.02), clamp(tc / max(tS, 0.1), 0.0, 1.0)) * at * fade * sig);
    S += add; if (edge) Sn += add * max((atan((tN - tc) / r) + atan(tc / r)) / max(atan((tS - tc) / r) + atan(tc / r), 1e-4), 0.0);
  }
  // Inside the round glow about a floodlight the droplets that glow also hide what lies behind them: there the sky is gold, not blue.
  if (ball > 0.003){ T *= 1.0 - 0.5 * ball * (1.0 - exp(-3.0 * dot(S, LUMA))); Tn *= 1.0 - 0.5 * ball * (1.0 - exp(-3.0 * dot(Sn, LUMA))); }
  if (!edge){ Sn = S; Tn = T; }
  outFog = vec4(S, T);
  // Anything not finite would live on in the history. Tested on the bits, because fast maths may drop an ordinary NaN test.
  if (any(greaterThan(floatBitsToUint(outFog + vec4(Sn, Tn)) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))) outFog = vec4(0.0, 0.0, 0.0, 1.0);
  else {
    outNear = vec4(Sn, Tn);
    if (repW > 2e-6) outDist.z = repSum / repW;
    outDist.w = edge ? repN : outDist.z;
  }
}
`;

// Every sampler of the march with its kind (2D, 3D, 2DShadow), read from the shader itself.
const SAMPLERS = [...MARCH.matchAll(/uniform\s+(?:(?:highp|mediump|lowp)\s+)?sampler(2DShadow|2D|3D)\s+([^;]+);/g)].flatMap(m => m[2].split(',').map(n => [n.trim(), m[1]]));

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
      screen: 1,         // the sheet of droplets 8 m before the railing's lamp, on which passers-by stand as giants for a viewer beside the beam
      height: 1,         // stretches the plumes, 1 = the last rags vanish near 6 m
      calm: 0,           // 0 = the pools steam almost everywhere, 1 = only where the hottest water flows in: mild air by day
      turbulence: 1,     // how strongly eddies curl the wisps
      erosion: 0.8,      // how strongly fine threads are combed into it, most of all close to the eye
      anisotropy: 0.85,  // how strongly steam glows when you look towards a floodlight
      contrast: 1,       // depth of the shadows
      bars: 1,           // how much fuller than life the railing's bars throw their shadows into the steam
      beamGain: 1,       // floodlights in steam
      aureole: 1,        // round glow about a floodlight that shines through steam
      sky: [0, 0, 0],    // extra light from the sky; the shared light volume already holds the real one
      lampGain: 1,       // lamps, windows and glowing water in steam
      nightHaze: 1,      // thin vapour between the billows that glows in the floodlights once the sky is dark
      night: null,       // 0..1: how much of the forward glow reaches into a shadow that comes at you (0 = none, as at dusk); null = follows the sky's light as the clock gives it
    };
    this.photo = false; this.photoQuality = { scale: 1, steps: 96 };
    // Strength and colour of each floodlight in the steam. They are matched to photographs of the steam and do not follow the layout's power and colour.
    const role = s => STEAM[s.id] || STEAM[s.id.split('_')[0]] || STEAM.leda;
    this.spotGain = layout.spots.map(s => role(s)[0] / (s.color[0] * s.power)); this.spotTint = layout.spots.map(s => new THREE.Vector3(...role(s)[1])); this.glowTint = layout.spots.map(s => new THREE.Vector3(...role(s)[2])); this.far = layout.spots.map(s => new THREE.Vector4(...role(s)[3])); this.far0 = this.far.map(v => v.w);
    const lo = noise3d || fallbackNoise(), blue = blueNoise || fallbackBlue(), s4 = channelStats(lo, 4);
    const L = lighting.uniforms, v2 = () => new THREE.Vector2(), v3 = () => new THREE.Vector3(), v4 = (...a) => new THREE.Vector4(...a), m4 = () => new THREE.Matrix4();
    const spot = id => layout.spots.find(s => s.id === id)?.pos, low = spot('leda') && spot('fence') ? spot('leda').map((v, i) => 0.5 * (v + spot('fence')[i])) : [26, 1.5, -1];
    const water = { value: layout.water_y }, wind = { value: v2() }, plan = buildPlan(layout), box = { value: v3().set(plan.x0, plan.xs, plan.z) };
    const statue = layout.statues.find(s => s.node === 'statue_thermal') || { x: 28.4, z: 0, pedestal_h: 1.55 }, fence = layout.spots.find(s => s.id === 'fence');
    const wing = layout.spots.find(s => s.id === 'wing_r')?.pos || [60.3, 10.05, -26.6], toLamp = v2().set(wing[0] - statue.x, wing[2] - statue.z), tl = toLamp.length(), rag = v4(statue.x + 0.40 * toLamp.x - 1.6 * toLamp.y / tl, statue.z + 0.40 * toLamp.y + 1.6 * toLamp.x / tl, toLamp.x / tl, toLamp.y / tl);      // 1.6 m to the right of the line from the statue: the deck's line to the lamp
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
      uDrum: { value: v4(statue.x, statue.z, layout.platform ? layout.platform.lip_r : 1.42, statue.pedestal_h) }, uPlan: { value: plan.map }, uBox: box, uInlet: { value: v4(Math.max(statue.x + 4.6, plan.edge + 3), statue.z + 0.9, ...(fence ? along(fence, 13) : [38.5, -8.5])) }, uInlet2: { value: v2().set(34, 7.5) }, uRag: { value: rag }, uDrift: { value: v2() } });
    this.shade = pass(SHADE, { tDensity: { value: null }, uWaterY: water, uBox: box, uH: { value: 0 }, uThick: { value: 1 }, uBig: { value: v3().fromArray(spot('wing_r') || [35, 10, -27]) }, uLow: { value: v3().fromArray(low) } });
    const shared = { uProjInv: { value: m4() }, uCamWorld: { value: m4() }, uEye: { value: v3() }, uSize: { value: v2() } };
    this.march = pass(MARCH, {
      ...L, ...shared, tDepth: { value: null }, uBlue: { value: blue }, uVol: { value: null }, uDetail: { value: detailNoise(lo) }, uWaterY: water, uWind: wind, uPlan: { value: plan.map }, uBox: box, uRing: { value: v2().set(plan.cx, plan.R ** 2) }, uGlow: { value: Array.from({ length: SPOT_N }, v3) }, uAureole: { value: v3().set(552, 0, 0) }, uFar: { value: this.far }, uScreen: { value: v4() },
      uSubpixel: { value: v2() }, uSeed: { value: v4() }, uSteps: { value: 32 }, uLook: { value: v4(1, 1, 0.4, 0) }, uPhase: { value: v4() }, uGain: { value: v4() }, uInk: { value: 0 }, uDeep: { value: v4(0.75, 0.03, 0.7, 0) }, uNight: { value: 0 }, uReachFine: { value: 26 }, uSkyAmb: { value: v3() },
      uBeam: { value: Array.from({ length: SPOT_N }, v3) }, uToLamp: { value: Array.from({ length: SPOT_N }, () => v4()) }, uHaze: { value: 0 }, uReach: { value: layout.spots.map(s => s.pos[1] < 5 ? 0.012 : 0) }, uLowReach: { value: layout.spots.map(s => s.id === 'wing_r' ? P_LOW_REACH : 0) }, uVisLights: { value: v2() }, uLoops: { value: v2().set(SPOT_N, PLACES) }, uLens: { value: Array.from({ length: SPOT_N }, v3) }, uWiden: { value: layout.spots.map(() => 0) }, uEnd: { value: layout.spots.map(s => s.far ?? 80) }, uNear: { value: layout.spots.map(() => 0) }, uBehind: { value: v4() }, uFan: { value: v4() }, uHers: { value: v4() }, uGlobe: { value: Array.from({ length: GLOBE_N }, () => v4()) },
    });
    this.filter = new FogResolve(renderer); this.resolve = this.filter.material;
    // The march draws into four textures. The first holds nothing (one byte per ray, see outNone in the march); the resolve gets the other three, as before.
    { const old = this.filter.raw, raw = new THREE.WebGLRenderTarget(4, 4, { count: 4, type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
      raw.textures.forEach((t, i) => { const o = old.textures[Math.max(i - 1, 0)]; t.minFilter = o.minFilter; t.magFilter = o.magFilter; t.type = i ? o.type : THREE.UnsignedByteType; t.format = i ? o.format : THREE.RedFormat; });
      old.dispose(); this.raw = raw;
      this.filter.raw = { textures: raw.textures.slice(1), setSize: (x, y) => raw.setSize(x, y), dispose: () => raw.dispose(), get width() { return raw.width; }, get height() { return raw.height; } }; }
    this.scene = new THREE.Scene(); this.cam = new THREE.Camera();
    const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.mesh = new THREE.Mesh(tri, this.march); this.mesh.frustumCulled = false; this.scene.add(this.mesh);

    this.globes = [];
    // Three of the twin lamps have a dead bulb (world.js stands lamp_half there, dark globe at -x of the lamp as it is turned): no halo around that one.
    const dx = layout.lamp_globe_dx, dark = layout.walk ? [[12, -9, 0], [-12, -9, 0], [-28.75, -15.3, -Math.PI / 2]] : [];
    const out = (x, z, gx, gz) => { const d = dark.find(d => Math.hypot(d[0] - x, d[1] - z) < 1); return !!d && Math.hypot(x - Math.cos(d[2]) * dx - gx, z + Math.sin(d[2]) * dx - gz) < 0.1; };
    for (const [x, z, r] of layout.lamps) for (const s of [-1, 1]) { const gx = x + Math.cos(r) * s * dx, gz = z - Math.sin(r) * s * dx; if (!out(x, z, gx, gz)) this.globes.push(new THREE.Vector3(gx, layout.lamp_globe_y, gz)); }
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
      this.density.uniforms.uFine.value = [0, 0, 0.8][volume]; this.march.uniforms.uReachFine.value = [18, 26, 48][volume];
      this.volD?.dispose(); this.volL?.dispose();
      const vol = format => new THREE.WebGL3DRenderTarget(x, z, y, { format, type: THREE.UnsignedByteType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
      this.volD = vol(THREE.RedFormat); this.volL = vol(THREE.RGBAFormat); this.layers = y; this.layer = 0; this.stale = true;
      this.shade.uniforms.tDensity.value = this.volD.texture; this.march.uniforms.uVol.value = this.volL.texture;
    }
    this.setSize(this.w, this.h);
  }
  setSize(w, h) {
    this.w = w; this.h = h;
    const k = this.photo ? this.photoQuality.scale : Math.max(Math.min(this.scale, Math.sqrt(RAYS / Math.max(w * h, 1))), Math.min(this.scale, 0.26)), x = Math.max(2, Math.ceil(w * k)), y = Math.max(2, Math.ceil(h * k));
    this.march.uniforms.uSteps.value = Math.round(0.9 * Math.min(this.photo ? this.photoQuality.steps : this.steps, STEPS_MAX));     // the shader counts them for 46 m
    if (x === this.raw.width && y === this.raw.height && (this.photo || x === this.filter.hist[0].width && y === this.filter.hist[0].height)) return;
    this.photo ? this.raw.setSize(x, y) : this.filter.setSize(x, y);
    this.march.uniforms.uSize.value.set(x, y); this.fresh = true;
  }
  // Photo mode: full resolution, many steps, no history. Every call draws one independent picture; the caller averages them.
  setPhoto(on, quality) { if (quality) Object.assign(this.photoQuality, quality); if (on === this.photo && !quality) return; this.photo = on; this.setSize(this.w, this.h); this.fresh = true; }

  get texture() { return this.photo ? this.raw.textures[1] : this.filter.texture; }          // for fogUpsample()
  get auxTexture() { return this.photo ? this.raw.textures[3] : this.filter.auxTexture; }
  reset() { this.fresh = true; }                                     // drop the history after a jump
  restore() { this.fresh = this.stale = true; }                      // after a lost graphics context: draw the volume anew

  draw(renderer, material, target, layer) { this.mesh.material = material; renderer.setRenderTarget(target, layer); renderer.render(this.scene, this.cam); }
  // Starts compiling all shaders; returns promises.
  precompile(renderer) {
    return [[this.density, this.volD], [this.shade, this.volL], [this.march, this.raw], [this.resolve, this.filter.hist[0]]].map(([m, t]) => { this.mesh.material = m; renderer.setRenderTarget(t); const job = renderer.compileAsync(this.scene, this.cam);
      // Direct3D compiles a program that writes several textures once more at its first draw, and the whole page waits for that. So the march is drawn
      // once, on one pixel, as soon as it is linked: that compile then runs while the other programs of the page are still being compiled.
      return m !== this.march ? job : job.then(r => { this.firstDraw(renderer); return r; }); });
  }

  // One pixel of the march, to make the graphics driver finish the program (see precompile). The browser refuses a draw in which a sampler meets a
  // texture of another kind (a shadow sampler without a depth texture in compare mode, a plain sampler with one), and at this moment some of the
  // page's textures do not exist yet. So for this one draw every sampler of the march gets a small texture of its own kind, made and uploaded here;
  // three.js gives each its own unit as in any draw. Afterwards every uniform holds what it held before.
  firstDraw(renderer) {
    const u = this.march.uniforms, t = this.raw, prev = renderer.getRenderTarget(), auto = renderer.autoClear, kept = [];
    const flat = new THREE.DataTexture(new Uint8Array(4), 1, 1), solid = new THREE.Data3DTexture(new Uint8Array(4), 1, 1, 1), depth = new THREE.DepthTexture(2, 2, THREE.UnsignedIntType);
    flat.needsUpdate = solid.needsUpdate = true; depth.compareFunction = THREE.LessEqualCompare; depth.minFilter = depth.magFilter = THREE.LinearFilter;
    const shadow = new THREE.WebGLRenderTarget(2, 2, { depthTexture: depth, depthBuffer: true, generateMipmaps: false, format: THREE.RedFormat });
    renderer.initTexture(flat); renderer.initTexture(solid); renderer.initRenderTarget(shadow);
    for (const [name, kind] of SAMPLERS) if (u[name]) { kept.push([u[name], u[name].value]); u[name].value = kind === '2DShadow' ? depth : kind === '3D' ? solid : flat; }
    renderer.autoClear = false; t.scissorTest = true; t.scissor.set(0, 0, 1, 1); this.draw(renderer, this.march, t); t.scissorTest = false; t.scissor.set(0, 0, t.width, t.height);
    for (const [o, v] of kept) o.value = v;
    renderer.setRenderTarget(prev); renderer.autoClear = auto; flat.dispose(); solid.dispose(); shadow.dispose(); this.fresh = true;
  }

  // Renews some layers of the steam volume. The set is spread over the height, so neighbours are never far apart in age.
  bake(renderer, dt) {
    const N = this.layers, cycle = Math.max(2, Math.min(N, Math.round(0.14 / Math.max(dt, 0.004)))), todo = [];      // the whole volume once in 0.14 s, at 30 pictures a second as at 180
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
    this.density.uniforms.uWind.value.copy(this.wind); this.density.uniforms.uDrift.value.addScaledVector(this.wind, 1.0 * dt);

    const prev = renderer.getRenderTarget(), auto = renderer.autoClear; renderer.autoClear = false;
    const d = this.density.uniforms, amount = density * P.density, thick = Math.max(amount, 1);   // thick steam needs no help to show a shadow, it would look like smoke
    d.uTime.value = this.time + START; d.uForm.value.set(P.calm, P.wisps, P.height, P.turbulence); this.shade.uniforms.uThick.value = amount * 1.0;
    if (dt > 0 || this.stale) this.bake(renderer, dt);

    m.uLook.value.set(amount, P.sheet, P.erosion, this.time % 4096); m.uSkyAmb.value.fromArray(P.sky);
    const g = Math.min(P.anisotropy, 0.97); m.uPhase.value.set(0.75 * (1 + g) / (1 - g), g / (1 - g), 0.55, 0.12);
    m.uGain.value.set(P.beamGain * 0.19, P.lampGain / (4 * Math.PI), Math.min(0.6 * P.contrast / (0.5 + 0.5 * thick), 0.95), 20 * P.aureole); m.uInk.value = 2 * P.contrast / thick;
    for (let i = 0; i < SPOT_N; i++) { const b = m.uBeam.value[i].copy(this.spotTint[i]).multiplyScalar(this.spotGain[i] * u.uSpotCol.value[i].x), t = this.lighting.spots[i].tint, g = m.uGlow.value[i].copy(this.glowTint[i]); if (t) { b.multiply(t); g.multiply(t); } }   // x follows a lamp that is dimmed or switched off, tint its colour while it warms up
    m.tDepth.value = depthTexture;
    camera.updateMatrixWorld();
    // The picture's own subpixel shift is taken out: the history lives on an unshifted grid. Photo mode keeps it.
    this.proj.copy(camera.projectionMatrix); if (!this.photo) this.proj.elements[8] = this.proj.elements[9] = 0;
    m.uProjInv.value.copy(this.proj).invert(); m.uCamWorld.value.copy(camera.matrixWorld);
    const eye = m.uEye.value.setFromMatrixPosition(camera.matrixWorld);
    m.uHaze.value = 0.0035 * P.veil;
    // How dark is the sky? 0 at 16:19 and before, 1 at night. The clock (evening.js) tells how much light the sky still sends, compared with 16:19; params.night overrides it.
    const sky = this.lighting.evening?.light?.sky, dark = P.night ?? (sky ? 1 - THREE.MathUtils.smoothstep(0.3 * sky[0] + 0.6 * sky[1] + 0.1 * sky[2], 0.3, 0.8) : 0);
    m.uDeep.value.w = 0.5 * dark; m.uNight.value = 0.008 * P.nightHaze * dark * amount;
    for (let i = 0; i < SPOT_N; i++) m.uFar.value[i].w = this.far0[i] * (1 - 0.6 * dark);      // at night a shadow that comes at you is deepened less: before a black sky it would turn into a column of smoke
    for (let i = 0; i < SPOT_N; i++) { const o = m.uToLamp.value[i], q = u.uSpotPos.value[i], x = q.x - eye.x, y = q.y - eye.y, z = q.z - eye.z, l = Math.hypot(x, y, z) || 1; o.set(x / l, y / l, z / l, m.uBeam.value[i].y > 0 ? 1 : 0); m.uNear.value[i] = q.y < 5 ? THREE.MathUtils.clamp(2.2 - l / 4, 0, 1) : 0; }
    this.pickVisitorLights(eye, m.uVisLights.value, m.uBeam.value); this.pickGlobes(camera, eye, m.uGlobe.value);
    this.frame = (this.frame + 1) % 4096; const n = this.frame, q = a => (n * a) % 1; m.uAureole.value.y = n & 1; m.uAureole.value.z = P.screen;
    const spots = this.lighting.spots;
    for (let i = 0; i < SPOT_N; i++) {
      const [R, d] = this.glass[i], e = spots[i].cam.projectionMatrix.elements;
      m.uLens.value[i].set(R * e[0] / 6, R * e[5] / 4, 1 / d);                 // the atlas is 3 x 2 tiles
      m.uWiden.value[i] = P.bars * (spots[i].id === 'fence' ? 0.0085 : spots[i].pos[1] > 5 ? 0.06 : 0) / d * e[0] / 6;      // thin things throw a fuller shadow than life: bars of the railing, posts of the lamps
    }
    if (this.photo) { m.uSeed.value.set(Math.random(), Math.random(), Math.random(), Math.random()); m.uSubpixel.value.set(0, 0); }
    else { m.uSeed.value.set(q(0.61803398875), q(0.75487766625), q(0.56984029099), q(0.8566748839)); m.uSubpixel.value.set(q(0.8191725134) - 0.5, q(0.6710436067) - 0.5).multiplyScalar(0.8); }
    this.draw(renderer, this.march, this.raw);

    if (!this.photo) {
      if (this.fresh) this.filter.reset(); this.fresh = false;
      let quick = false; for (let i = u.uLiveN ? u.uLiveN.value : 0; i-- > 0;) if (u.uLiveInfo.value[i].x < 5) quick = true;
      this.filter.keep.x = (quick ? 7 : 12) * Math.min(Math.max(1 / (60 * Math.max(dt, 0.001)), 1), 3.2);         // the memory lasts 0.2 s: on a fast screen that is more pictures than on a slow one (and never fewer than 12, or the grain would show)                            // a guest who passes close to a lamp throws a shadow that flies through the steam: with a long memory it would trail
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
    const m = this.march.uniforms, w = m.uBehind.value.set(0, 0, 0, 0), f = m.uFan.value.set(0, 0, 0, 0), h = m.uHers.value.set(0, 0, 0, 0), C = THREE.MathUtils.clamp; m.uScreen.value.set(0, 0, 0, 0);
    const at = id => this.layout.spots.findIndex(s => s.id === id), rail = at('fence'), hers = at('leda'), on = i => C(3 * this.lighting.spots[i].on * this.lighting.spots[i].gain, 0, 1);      // they come and go with their lamp
    if (rail >= 0 && beams[rail].y > 0) {                                                     // only where the planes of shadow are seen edge-on: close to the lamp and in line with it
      const l = u.uSpotPos.value[rail], d = u.uSpotDir.value[rail], n = Math.hypot(d.x, d.z) || 1, x = eye.x - l.x, z = eye.z - l.z, off = Math.abs(x * d.z - z * d.x) / n, away = Math.hypot(x, z);
      const line = C(1.7 - off / 0.4, 0, 1) * C(2 - away / 3, 0, 1), wide = C(2.4 - off / 3, 0, 1) * C((7.0 - away) / 1.5, 0, 1);      // in line with the lamp and close to it; anywhere on the deck within 7 m of it (inside the sheet, which hangs 7.3 m from the lamp)
      f.set(d.x, d.y, d.z, Math.max(line, wide) * on(rail)); m.uScreen.value.set(l.x, l.y, l.z, wide > line ? 1 - line / wide : 0);      // beside the beam the droplets hang as a sheet (see the march); it depends on where the visitor stands, never on who walks by
    }
    if (hers === 4 && beams[hers].y > 0) {                                                    // the march takes floodlight 4 for hers
      const l = u.uSpotPos.value[hers], d = u.uSpotDir.value[hers], x = eye.x - l.x, y = eye.y - l.y, z = eye.z - l.z, r = Math.hypot(x, z) || 1, n = Math.hypot(x, y, z) || 1;
      const st = this.layout.statues?.find(q => q.node === 'statue_thermal'), sx = st ? st.x - l.x : d.x, sz = st ? st.z - l.z : d.z, sl = Math.hypot(sx, sz) || 1, aside = Math.abs(x * sz - z * sx) / sl;      // metres from the line lamp to Leda: out of her shadow there is less to show
      h.set(-x / n, -y / n, -z / n, C(((x * d.x + z * d.z) / r / (Math.hypot(d.x, d.z) || 1) - 0.990) / 0.006, 0, 1) * C((r - 9) / 3, 0, 1) * (1 - 0.0 * THREE.MathUtils.smoothstep(aside, 0.5, 1.2)) * on(hers));
    }
    if (a >= 0 && u.uSpotPos.value[a].y < 5) { const l = u.uSpotPos.value[a], x = eye.x - l.x, y = eye.y - l.y, z = eye.z - l.z, d = Math.hypot(x, y, z) || 1; w.set(x / d, y / d, z / d, C(2.2 - d / 4, 0, 1) * on(a)); }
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
    for (let i = 0; i < GLOBE_N; i++) { const o = this.globeOrder[i]; out[i].set(o.g.x, o.g.y, o.g.z, THREE.MathUtils.clamp((last - o.s) / (last * 0.2), 0, 1) * (this.lampOn ? this.lampOn(o.g.x, o.g.z) : 1)); }
  }
  dispose() { for (const t of [this.volD, this.volL]) t.dispose(); for (const m of [this.density, this.shade, this.march, this.filter]) m.dispose(); this.mesh.geometry.dispose(); }
}

function pass(fragmentShader, uniforms) {
  return new THREE.RawShaderMaterial({ name: fragmentShader === MARCH ? 'steam march' : fragmentShader === DENSITY ? 'steam density' : 'steam light', glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false });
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
