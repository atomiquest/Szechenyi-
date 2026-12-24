// The two fountains at the feet of the pool statues: water under pressure leaves the slot below the round lip as one thick fan.
//
//   nets      up to three sheets of water, one over the other. They are milky at the slot, holes open in them on the way, the holes
//             grow, what is left between them is a net of strings, and the net falls into lumps. Each net is a few centimetres
//             thick: it is drawn as shells that lie close together, the outer ones with less water in them
//   body      what one sees from a few metres: the white, soft mass of water broken into spray, thick at the slot, wider and thinner on its way. Some hundred
//             long soft pieces that fly with the water, with fine streaks along the flight in them
//   strands   jets of 3 to 6 cm with a round body that ride in the sheets and tear into clumps
//   bits      groups of drops torn off the nets, drawn out by their own speed
//   splashes  where all of it comes down, and the field of foam that it beats into the pool
//
// Everything rides on one flight (FLIGHT_GLSL) and is lit by the shared light model, so the statue's shadow falls on the water, too.
// How the skin tears comes from one tile that is drawn once at the start (WEB): for every spot of water it holds the moment at which
// a hole reaches it. The sheet simply compares that with its age. The tile travels with the water, so every hole keeps growing
// while it flies, and nothing repeats in place.
//
// Local frame of a fountain: x straight out over the pool, y up, z sideways, origin in the middle of the slot's circle.
import * as THREE from 'three';
import LAYOUT from './layout.js';
import { LIGHT_GLSL, SPOT_N } from './lighting.js';
import { FOG_APPLY_GLSL } from './fog_resolve.js';

const G = 9.81;
const f = x => { const s = String(+(+x).toFixed(5)); return /[.e]/.test(s) ? s : s + '.0'; };   // number -> GLSL float

// Measured in photographs (camera solved against the scan of the bath). half: half the opening angle, reach: metres from the axis of the drum
// at which the lowest and the highest skin come down, e: their elevation at the slot, tilt: the slot is not quite level, one side flies a little higher.
// v0, v1: their speeds follow from that and from the place of the slot (metres per second).
export const FAN = { half: 1.36, reach: [4.05, 6.14], v0: 6.3, v1: 7.8, e0: -0.07, e1: 0.16, tilt: 0.07 };
// The lip is a round lobe before the drum. off: from the axis of the drum to the middle of the lobe, r: radius of the slot below it, y: its height.
const lip = L => { const p = L.platform, h = L.statues.find(s => /thermal/.test(s.node)).pedestal_h, [off, r, y] = p ? p.lip || [0.70, 0.37, h - 0.34] : [1.22, 0.64, h - 0.50]; return { off, r, y }; };
export const fans = L => { const q = lip(L); return L.statues.filter(s => /thermal|leisure/.test(s.node)).map(s => ({ x: s.x + Math.sign(s.x) * q.off, y: q.y, z: s.z, side: Math.sign(s.x), r: q.r })); };
// Distance from the middle of the lip at which water comes down that starts with speed v and elevation e, h above the pool.
const land = (v, e, h, r) => { const w = v * Math.sin(e); return r + v * Math.cos(e) * (w + Math.sqrt(w * w + 2 * G * h)) / G; };
{ const q = lip(LAYOUT), h = q.y - LAYOUT.water_y, speed = (d, e) => { const x = d - q.off - q.r, c = Math.cos(e); return Math.sqrt(G * x * x / (2 * c * c * (h + x * Math.tan(e)))); }; FAN.v0 = speed(FAN.reach[0], FAN.e0); FAN.v1 = speed(FAN.reach[1], FAN.e1); }
// [nearest, farthest] landing distance: for the ripples and the churned water of the pool.
export const fanReach = L => { const q = lip(L), h = q.y - L.water_y; return [land(FAN.v0, FAN.e0, h, q.r), land(FAN.v1, FAN.e1, h, q.r)]; };

// The steam of the picture before (water.js keeps it up to date): light, share that passes; world -> its place in that picture; 0 = there is none, 2 = with uSteamFar, how far it
// reaches (Fog.auxTexture, handed on by main.js), 1 = without.
export const STEAM_SEEN = { uSteam: { value: null }, uSteamFar: { value: null }, uSteamMat: { value: new THREE.Matrix4() }, uSteamOn: { value: 0 } };

const KU = 1, KV = 2;                        // tiles of WEB per radian and per second

// ================================================================== shared code

const HEAD = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
vec3 h3(vec2 p){ vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float h1(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n2(vec2 p){ vec2 i = floor(p), q = p - i; q = q * q * (3.0 - 2.0 * q);
  return mix(mix(h1(i), h1(i + vec2(1, 0)), q.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), q.x), q.y); }
`;

const FLIGHT_GLSL = /* glsl */`
uniform mat4 modelMatrix, viewMatrix, projectionMatrix; uniform vec3 cameraPosition;
uniform float uTime, uViewH; uniform vec2 uLip;     // uLip: height of the slot above the water, its radius
// Launch of the water at u (-1..1 across the fan) in skin l (0 lowest, 1 highest). o: place, v: velocity, T: seconds until it meets the pool.
void launch(float u, float l, out vec3 o, out vec3 v, out float T){
  float a = u * ${f(FAN.half)}, k = u * 6.5 + l * 2.3, weak = smoothstep(0.90, 1.04, abs(u)), drib = smoothstep(1.03, 1.12, abs(u));       // a little water dribbles from the ends of the slot
  float sp = mix(${f(FAN.v0)}, ${f(FAN.v1)}, clamp(0.20 + 0.55 * l + 0.55 * (n2(vec2(k, 3.5)) - 0.5), 0.0, 1.0)) * (1.0 + 0.05 * (n2(vec2(k * 0.7, uTime * 1.3)) - 0.5)) * (1.0 - 0.45 * weak) * (1.0 - 0.45 * drib);
  float e = mix(${f(FAN.e0)}, ${f(FAN.e1)}, l) - ${f(FAN.tilt)} * sin(a) + 0.05 * (n2(vec2(k * 1.3 + 9.0, 7.5)) - 0.5) + 0.03 * (n2(vec2(k, uTime * 1.7 + 40.0)) - 0.5);
  o = vec3(cos(a), 0.0, sin(a)) * uLip.y + vec3(0.0, 0.04 * l - 0.02, 0.0);
  v = vec3(cos(a) * cos(e), sin(e), sin(a) * cos(e)) * sp;
  T = (v.y + sqrt(v.y * v.y + ${f(2 * G)} * (uLip.x + o.y))) / ${f(G)};
}
// Most of the water flies straight out; towards the ends of the slot the fan thins out to single strings, and the pool shows through it, most of all on the side of the
// deck (u > 0), where evening clips show clear dark water below the slot.
float full(float u){ return u > 0.0 ? 1.0 - 0.95 * smoothstep(0.14, 0.72, u) : 1.0 - 0.88 * smoothstep(0.26, 0.88, -u); }
vec3 fly(vec3 o, vec3 v, float t){ return o + v * t - vec3(0.0, ${f(G / 2)} * t * t, 0.0); }
// The skins flap: waves that grow on the way.
float flap(float a, float t, float l){ float s = t - uTime;
  return (0.010 + 0.17 * t * t) * (n2(vec2(a * 5.0, s * 7.0 + l * 0.8)) + 0.6 * n2(vec2(a * 11.0 + 5.0, s * 15.0 + l * 2.0)) - 0.8); }
`;

// The steam is laid over the finished picture by depth, and soft water has no depth of its own: it would get all the steam that stands before whatever lies behind it, and vanish.
// So the water takes that into account beforehand: with C its light, T and L the steam up to the thing behind, Tz and Lz the steam up to the water itself, C * k.a + k.rgb
// comes out as C * Tz + Lz once T and L are laid over it. The steam of the picture before says how much there is and how far it reaches.
// share: how much of the steam on the ray stands before the fan. Measured in the steam of release 24 at 16:19, once as it is and once with the fan drawn solid: the billows stand by the statue and
// behind the fan, not before it: a fifth to a third from the water, an eighth from the deck.
const STEAM_GLSL = /* glsl */`
${FOG_APPLY_GLSL}
uniform sampler2D uSteam; uniform FOG_AUX uSteamFar; uniform mat4 uSteamMat; uniform float uSteamOn;
vec4 steamAt(vec3 p, vec3 eye){
  vec4 r = vec4(0.0, 0.0, 0.0, 1.0), q = uSteamMat * vec4(p, 1.0);
  if (uSteamOn > 0.5 && q.w > 0.1){
    vec2 uv = clamp(q.xy / q.w * 0.5 + 0.5, 0.001, 0.999); ivec2 n = textureSize(uSteam, 0);
    vec4 F = textureLod(uSteam, uv, 0.0); vec3 E = p - eye; float D = max(length(E), 0.01), T = clamp(F.a, 0.06, 1.0), down = -E.y / D, h = eye.y - ${f(LAYOUT.water_y)};
    float far = h / max(down, 1e-3);
    if (uSteamOn > 1.5){                        // else: not told how far the steam reaches: down to the pool
      vec4 a = FOG_READ(uSteamFar, clamp(ivec2(uv * vec2(n)), ivec2(0), n - 1)); far = abs(a.x);
      if (a.x < 0.0){                           // a railing or an edge stands behind the fan: a cell knows two layers there. The nearer one counts: it leaves the gaps a little dull, the other one would make the thing itself shine through the fan. Blended over four cells, so that no cell shows
        vec2 g = uv * vec2(n) - 0.5, fr = fract(g); ivec2 b = ivec2(floor(g)); vec4 sum = vec4(0.0); float reach = 0.0;
        for (int i = 0; i < 4; i++){
          ivec2 e = ivec2(i & 1, i >> 1), m = clamp(b + e, ivec2(0), n - 1); vec4 A = FOG_READ(uSteamFar, m), G = texelFetch(uSteam, m, 0); vec3 z = fogSpan(A);
          float w = (e.x == 1 ? fr.x : 1.0 - fr.x) * (e.y == 1 ? fr.y : 1.0 - fr.y); if (z.y > D && z.y < z.x) G = mix(G, fogNear(G, A), 0.85); sum += G * w; reach += min(z.x, 28.0) * w;
        }
        F = sum; far = reach; T = clamp(F.a, 0.06, 1.0);
      }
    }
    float x = clamp(D / clamp(far, 0.1, 28.0), 0.0, 1.0), back = smoothstep(0.75, 0.98, x);
    float share = mix(mix(0.38, 0.19, smoothstep(0.8, 1.6, h)) * pow(x, 0.4), 1.0, back), Tz = pow(T, share), k = T < 0.999 ? (1.0 - Tz) / (1.0 - T) * mix(0.6, 1.0, back) : 1.0;
    vec4 c = vec4(F.rgb * k, Tz);
    if (F.r + F.a > 1e-5) r = vec4((c.rgb - F.rgb) / T, c.a / T);
  }
  return r;
}
`;
// Lays it on: P is the place of the water.
const THROUGH_GLSL = STEAM_GLSL + /* glsl */`
in vec3 vPlace; uniform vec3 cameraPosition;
vec3 through(vec3 c){ vec4 k = steamAt(vPlace, cameraPosition); return max(c * k.a + k.rgb, 0.0); }
`;

// Light on water at p that is seen from V (towards the eye). amb: soft light, already radiance. key, dir: floodlights and their mean direction.
// thru: floodlights that shine through the drops towards the eye (water drops send most of the light on within some 40 degrees).
const SHINE_GLSL = /* glsl */`
${LIGHT_GLSL}
out vec3 vPlace;
uniform float uDay;
uniform vec2 uFill;
uniform vec2 uBlaze, uGlare;                 // share of the single drops that blaze, how bright; the glare around them: reach in radii of the core, share of the light
uniform vec4 uSpark;                         // in a floodlight: strength of the flash of single drops, of the glint along strings, of the lit mist; seconds over which a flying drop is drawn out
// T: direction along a string of water (or vec3(0.0)). Besides the light of shine():
// flash: what ONE drop sends to the eye. It is a lens (most of the light goes on within 30 degrees of its way), its skin mirrors the lamp to all sides, and
//        some comes back near 42 degrees from the lamp, where the rainbow stands. Whiter than the lamp: a glint is too bright for its colour to show.
// line:  what a string mirrors along its whole length when it lies right, as a wet hair does.
// All of it is light of the floodlights: nothing before they come on, nothing in the shadow of the statue.
// haze:  what mist sends to the eye: droplets as fine as these send nearly all light on close to its way, so mist shows between the eye and a lamp and hardly anywhere else.
void shineAll(vec3 p, vec3 V, vec3 T, out vec3 amb, out vec3 key, out vec3 dir, out vec3 thru, out vec3 flash, out vec3 line, out vec3 haze){
  vec3 d = vec3(0.0); amb = lampLight(p, d); amb *= 0.0796 * (1.0 - 0.55 * dot(d, V));
  key = vec3(0.0); thru = vec3(0.0); flash = vec3(0.0); line = vec3(0.0); haze = vec3(0.0); dir = vec3(0.0, 1e-4, 0.0);
  for (int i = 0; i < ${SPOT_N}; i++){
    vec3 L = vec3(0.0); float ds = 0.0, at = spotAtten(i, p, L, ds);
    if (at < 1e-5) continue;
    float s = spotShadow(i, p, 0.00004);
    // light that bounces about between drops loses some of its colour
    vec3 U = uSpotCol[i] * at, E0 = U * s, E = mix(E0, vec3(dot(E0, vec3(0.3, 0.6, 0.1))), 0.3), W = mix(E0, vec3(dot(E0, vec3(0.3, 0.6, 0.1))), 0.55); float c = dot(L, V), q = 1.4225 + 1.3 * c, on = 0.0460 / (q * sqrt(q));
    // In the shadow of the statue, of the drum or of the bushes the water is not black: the steam beside and above the shadow stands in the beam and hands some of its light on, as a soft
    // light from the lamp's side (uFill: share of the beam that arrives so, for the light that goes on to the eye and for the light on the water's face).
    U = mix(U, vec3(dot(U, vec3(0.3, 0.6, 0.1))), 0.3) * (1.0 - s);
    key += E + U * uFill.y; dir += L * dot(E + U * uFill.y, vec3(0.3, 0.6, 0.1)); thru += E * on + U * (uFill.x * min(on, 0.45));
    if (s <= 0.0) continue;
    float m = 1.5625 + 1.5 * c; haze += mix(E0, E, 0.5) * min(0.0348 / (m * sqrt(m)), 1.0);
    float f = 1.7396 + 1.72 * c, bow = (c - 0.743) / 0.11; flash += W * (0.07 + min(0.0207 / (f * sqrt(f)), 2.0) + 0.16 * exp(-bow * bow));
    vec3 h = L + V; float th = dot(h, T) / max(length(h), 1e-3); th = 1.0 - th * th; th *= th; th *= th; th *= th; line += W * (th * th * th);      // ^24
  }
}
void shine(vec3 p, vec3 V, out vec3 amb, out vec3 key, out vec3 dir, out vec3 thru){ vec3 a = vec3(0.0), b = vec3(0.0), c = vec3(0.0); shineAll(p, V, vec3(0.0), amb, key, dir, thru, a, b, c); }
`;

const SURFACE_GLSL = /* glsl */`
uniform vec4 uLook;                          // white light sent back, light let through, glints, soft light
// Radiance of foaming water. n: normal, V: to the eye, white: 0 clear strings .. 1 dense foam
vec3 foamy(vec3 n, vec3 V, vec3 amb, vec3 key, vec3 dir, vec3 thru, float white){
  float len = length(dir); vec3 L = dir / max(len, 1e-5);
  float d = dot(n, L); d = d < 0.0 ? -0.8 * d : d;                              // water is thin and clear: lit from the far side it is nearly as bright as lit from this side
  float body = mix(0.08, 0.24, white) * (0.42 + 0.58 * d) + 0.06 * white;
  vec3 h = normalize(L + V); float c = max(dot(n, h), 0.0), g = c * c; g *= g; g *= g; g *= g;           // ^16
  return amb * uLook.w * (0.80 + 0.35 * n.y) + key * (body * uLook.x + 0.10 * g * uLook.z) + thru * (uLook.y * mix(1.15, 0.75, white));
}
`;

// Fine spray that hangs about the falling water, for the steam: 0..1 at the world position p (both fountains). Its own steam density should be
// about 0.10 per metre where this is 1. It follows the middle of the fan, is thickest where the water comes down and drifts on from there.
export const SPRAY_GLSL = L => { const q = lip(L), s = L.statues.find(s => /thermal/.test(s.node)), e = (FAN.e0 + FAN.e1) / 2, v = (FAN.v0 + FAN.v1) / 2 * Math.cos(e), [r0, r1] = fanReach(L); return /* glsl */`
float spray(vec3 p){
  vec2 q = vec2(abs(p.x) - ${f(Math.abs(s.x) + q.off)}, p.z - ${f(s.z)}); float r = length(q), h = p.y - ${f(L.water_y)}, d = max(r - ${f(q.r)}, 0.0);
  float open = smoothstep(${f(Math.cos(FAN.half) - 0.35)}, ${f(Math.cos(FAN.half) + 0.15)}, q.x / max(r, 0.05)) * smoothstep(-0.3, 0.1, q.x), y = ${f(q.y - L.water_y)} + d * ${f(Math.tan(e))} - d * d * ${f(G / 2 / v / v)};
  float w = 0.10 + 0.13 * d, k = (h - max(y, 0.0)) / w, fan = exp(-k * k) * smoothstep(0.1, 0.8, d) * (1.0 - smoothstep(${f(r1 - 0.6)}, ${f(r1 + 0.5)}, r));
  float m = (r - ${f((r0 + r1) / 2)}) / 1.7, land = exp(-m * m) * exp(-max(h, 0.0) / 0.40), far = exp(-m * m * 0.35) * exp(-max(h, 0.0) / 0.95);
  return min(open * (0.50 * fan + 0.75 * land) + 0.30 * far * smoothstep(-1.5, 1.5, q.x), 1.0);
}`; };

// ================================================================== tiles that are drawn once

const FULL = 'in vec3 position; void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }';

// WEB, first pass. Holes open at random spots and moments and grow until they meet (cells of a Johnson-Mehl tessellation). The water
// they push aside gathers in the rims: strings along the borders, which last longer, and knots where three cells meet, which last longest.
const WEB_A = HEAD + /* glsl */`
uniform vec2 uSize; out vec4 o;
float nw(vec2 p, vec2 N){ vec2 i = floor(p), q = p - i; q = q * q * (3.0 - 2.0 * q); vec2 a = mod(i, N), b = mod(i + 1.0, N);
  return mix(mix(h1(a), h1(vec2(b.x, a.y)), q.x), mix(h1(vec2(a.x, b.y)), h1(b), q.x), q.y); }
vec3 holes(vec2 p, vec2 N, float seed, float late){           // first, second and third arrival
  vec2 i = floor(p), q = p - i; vec3 e = vec3(9.0);
  for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++){
    vec2 g = vec2(x, y); vec3 r = h3(mod(i + g, N) + seed); float a = length(g + 0.1 + 0.8 * r.xy - q) + late * r.z;
    if (a < e.x) e = vec3(a, e.xy); else if (a < e.y) e = vec3(e.x, a, e.y); else if (a < e.z) e.z = a;
  }
  return e;
}
void main(){
  vec2 u = gl_FragCoord.xy / uSize;
  vec2 w = vec2(nw(u * vec2(9, 6), vec2(9, 6)) + 0.5 * nw(u * vec2(22, 14) + 3.0, vec2(22, 14)), nw(u * vec2(9, 6) + 4.0, vec2(9, 6)) + 0.5 * nw(u * vec2(22, 14) + 7.0, vec2(22, 14))) - 0.75;
  vec3 A = holes(u * vec2(19, 15) + w * 1.1, vec2(19, 15), 1.0, 0.75), B = holes(u * vec2(56, 42) + w * 2.2, vec2(56, 42), 57.0, 0.7);
  float ra = exp(-pow((A.y - A.x) / 0.20, 2.0)), ka = exp(-pow((A.z - A.x) / 0.30, 2.0)), rb = exp(-pow((B.y - B.x) / 0.26, 2.0)), kb = exp(-pow((B.z - B.x) / 0.34, 2.0));
  float grain = 0.36 * nw(u * vec2(110, 40), vec2(110, 40)) + 0.36 * nw(u * vec2(230, 60), vec2(230, 60)) + 0.28 * nw(u * vec2(430, 90), vec2(430, 90));
  float a = 0.42 * smoothstep(0.0, 1.25, A.x) + 0.36 * ra + 0.22 * ka, b = 0.38 * smoothstep(0.0, 1.2, B.x) + 0.34 * rb + 0.28 * kb;
  float p = 0.58 * a + 0.42 * b + 0.46 * (grain - 0.5) + 0.10 * (nw(u * vec2(5, 4), vec2(5, 4)) - 0.5);
  o = vec4(p, 0.0, 0.0, 1.0);
}`;
// Second pass: the shutter. Water runs along v, so moving blur is a blur along v.
const WEB_B = HEAD + /* glsl */`
uniform sampler2D tSrc; uniform vec2 uSize; uniform float uSmear; out vec4 o;
void main(){ vec2 u = gl_FragCoord.xy / uSize; vec4 s = vec4(0.0); float w = 0.0;
  for (int i = -10; i <= 10; i++){ float x = float(i) / 10.0, k = 1.0 - 0.75 * x * x; s += textureLod(tSrc, u + vec2(0.0, x * uSmear), 0.0) * k; w += k; }
  o = s / w; }`;
// Third pass: stretch to 0..1, slope, square (the mipmaps of the square tell how much a pixel has averaged away).
const WEB_C = HEAD + /* glsl */`
uniform sampler2D tSrc; uniform vec2 uSize; out vec4 o;
float P(ivec2 q){ ivec2 n = ivec2(uSize); return clamp((texelFetch(tSrc, (q + n) % n, 0).r - 0.06) / 0.80, 0.0, 1.0); }
void main(){ ivec2 q = ivec2(gl_FragCoord.xy); float p = P(q);
  o = vec4(p, p * p, (P(q + ivec2(1, 0)) - P(q - ivec2(1, 0))) * 0.5, (P(q + ivec2(0, 1)) - P(q - ivec2(0, 1))) * 0.5); }`;
// Marks that ride on the skins. x: the single jets and finer long marks of the slot, y: short bright dashes where small waves catch the light.
const MARKS = HEAD + /* glsl */`
uniform vec2 uSize; out vec4 o;
float nw(vec2 p, vec2 N){ vec2 i = floor(p), q = p - i; q = q * q * (3.0 - 2.0 * q); vec2 a = mod(i, N), b = mod(i + 1.0, N);
  return mix(mix(h1(a), h1(vec2(b.x, a.y)), q.x), mix(h1(vec2(a.x, b.y)), h1(b), q.x), q.y); }
float dash(vec2 p, vec2 N, float seed){ vec2 i = floor(p), q = p - i; float s = 0.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++){ vec2 g = vec2(x, y), c = mod(i + g, N); vec3 r = h3(c + seed), k = h3(c + seed + 133.7); vec2 d = q - g - vec2(r.x, r.y); d.x += d.y * (k.y - 0.5) * 0.7;
    float w = mix(0.14, 0.42, k.x), l = mix(0.20, 0.62, r.z); s = max(s, k.z * k.z * exp(-d.x * d.x / (w * w)) * (1.0 - smoothstep(0.1, 1.0, abs(d.y) / l))); }
  return s; }
void main(){
  vec2 u = gl_FragCoord.xy / uSize; float bend = nw(u * vec2(9, 12), vec2(9, 12)) - 0.5;
  float m = 0.44 * nw(u * vec2(15, 2) + vec2(bend * 0.5, 0.0), vec2(15, 2)) + 0.24 * nw(u * vec2(56, 4), vec2(56, 4)) + 0.20 * nw(u * vec2(130, 9), vec2(130, 9)) + 0.12 * nw(u * vec2(240, 18), vec2(240, 18));
  vec2 v = u + vec2(bend * 0.012, 0.0); float d = max(dash(v * vec2(60, 46), vec2(60, 46), 5.0), 0.75 * dash(v * vec2(116, 84), vec2(116, 84), 71.0));
  o = vec4(clamp((m - 0.5) * 1.5 + 0.5, 0.0, 1.0), d, 0.0, 1.0); }`;

// A splash, seen from a little above: 8 moments (across) of 4 different ones (up). Lumps and drops on their own ballistic paths: the big
// ones are slow and stay together as a ragged heap, the small ones fly. The water line lies a sixth up. x: covered, y: brightness.
const CROWN = HEAD + /* glsl */`
uniform vec2 uSize; out vec4 o;
void main(){
  vec2 g = gl_FragCoord.xy / uSize * vec2(8.0, 4.0), c = floor(g), p = fract(g); p = vec2(p.x * 2.0 - 1.0, p.y - 0.1667) * vec2(0.26, 0.30); float t = (c.x + 0.5) / 8.0 * 0.44, open = 1.0, li = 0.5, best = 0.0; vec2 e = p + c.yx * vec2(3.1, 1.7);
  vec2 q0 = p; p += 0.020 * (vec2(n2(e * 38.0), n2(e * 38.0 + 50.0)) - 0.5) + 0.011 * (vec2(n2(e * 95.0), n2(e * 95.0 + 50.0)) - 0.5);
  for (int i = 0; i < 100; i++){
    vec3 r = h3(vec2(float(i) + 0.5, c.y * 13.0 + 3.5)), q = h3(vec2(float(i) + 157.5, c.y * 17.0 + 9.5)); float s = float(i) / 99.0, big = 1.0 - s, a = 6.2832 * r.x, late = 0.10 * r.z * r.z;      // not all of it goes up at once
    float vh = (0.10 + 0.75 * r.y) * mix(0.55, 1.0, s), vy = mix(0.55, 1.15, s) + (0.4 + 0.9 * s * s) * q.y * q.y * (1.1 - 0.7 * r.y), k = t - late; if (k < 0.0) continue;
    float out_ = 0.05 * sqrt(q.z) + vh * k, up = vy * k - 4.905 * k * k; if (up < -0.01) continue; vec2 at = vec2(cos(a) * out_, up - 0.40 * sin(a) * out_), v = vec2(cos(a) * vh, vy - 9.81 * k - 0.40 * sin(a) * vh);
    float R = mix(0.0020 + 0.0034 * q.x * q.x, 0.010 + 0.013 * q.x, big * big * big * big) * (1.0 - 0.9 * k), sp = length(v); v /= max(sp, 1e-3);
    vec2 d = p - at; float al = dot(d, v), ac = dot(d, vec2(-v.y, v.x)), L = R * 1.1 + sp * 0.007, e = al * al / (L * L) + ac * ac / (R * R); if (e > 1.0) continue;
    float w = 1.0 - e; open *= 1.0 - w * mix(0.95, 0.60, big); float lift = w * R; if (lift > best){ best = lift; li = 0.62 + 0.24 * d.y / R + 0.25 * w; }
  }
  p = q0; li += 0.35 * (n2(e * 130.0) - 0.5); float x = p.x / (0.06 + 0.22 * sqrt(t)), n = n2(vec2(p.x * 45.0 + c.y * 9.0, p.y * 60.0 - t * 16.0)), y = p.y / (p.y > 0.0 ? 0.018 + 0.022 * n : 0.40 * (0.06 + 0.22 * sqrt(t))), froth = smoothstep(0.25, 0.95, exp(-1.3 * (x * x + y * y)) * (0.75 + 0.5 * n)) * smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.12, 0.42, t));
  open *= 1.0 - 0.55 * froth; vec2 b = min(fract(g), 1.0 - fract(g));
  o = vec4((1.0 - open) * smoothstep(0.0, 0.03, b.x) * smoothstep(0.0, 0.02, 1.0 - fract(g).y) * smoothstep(0.0, 0.03, fract(g).y), clamp(li, 0.0, 1.0), 0.0, 1.0);
}`;

// Drops torn off the water in groups: 4 x 4 different ones, drawn out along their flight (up). A few lumps, many small ones, some still
// hanging together by a thread. x: covered, y: how thick.
const DROPS = HEAD + /* glsl */`
uniform vec2 uSize; out vec4 o;
void main(){
  vec2 g = gl_FragCoord.xy / uSize * 4.0, c = floor(g), p = fract(g) * 2.0 - 1.0; float id = c.x + 4.0 * c.y, open = 1.0, thick = 0.0;
  p += 0.050 * (vec2(n2(p * vec2(9.0, 5.0) + id * 7.3), n2(p * vec2(9.0, 5.0) + id * 3.1 + 40.0)) - 0.5) + 0.022 * (vec2(n2(p * vec2(26.0, 13.0) + id * 7.3), n2(p * vec2(26.0, 13.0) + id * 3.1 + 40.0)) - 0.5);
  for (int i = 0; i < 40; i++){
    vec3 r = h3(vec2(float(i) + 0.5, id * 7.0 + 1.5)), q = h3(vec2(float(i) + 71.5, id * 11.0 + 5.5)); float big = pow(1.0 - float(i) / 40.0, 7.0), R = mix(0.006 + 0.013 * q.z * q.z, 0.048, big), L = 0.105 + 0.085 * q.y + 0.9 * R;
    vec2 at = (vec2(r.x, r.y) * 2.0 - 1.0) * (0.35 + 0.50 * sqrt(q.x)), d = p - at; d.x += d.y * (q.z - 0.5) * 0.30;
    float x = d.x / R, y = abs(d.y) / L, w = max(1.0 - x * x, 0.0) * (1.0 - smoothstep(0.30, 1.0, y)); open *= 1.0 - (0.45 + 0.50 * smoothstep(0.009, 0.028, R)) * smoothstep(0.0, 0.55, w); thick = max(thick, w * (0.55 + 0.45 * big));
    if (i < 7){ float s = clamp((p.y - at.y) / (0.45 + 0.3 * r.x), 0.0, 1.0), m = (p.x - at.x - s * (r.z - 0.5) * 0.30 - 0.04 * sin(s * 9.0 + q.x * 6.0)) / 0.010; open *= 1.0 - 0.5 * exp(-m * m) * step(at.y, p.y) * (1.0 - s) * (1.0 - s); }
  }
  float edge = 1.0 - smoothstep(0.80, 0.97, max(abs(p.x), abs(p.y))); o = vec4((1.0 - open) * edge, thick, 0.0, 1.0);
}`;

// Foam: x how soon this spot shows (strings first, then the cells between them fill), y bubbles, zw slope of the bubbles.
const FOAM = HEAD + /* glsl */`
uniform vec2 uSize; out vec4 o;
float nw(vec2 p, vec2 N){ vec2 i = floor(p), q = p - i; q = q * q * (3.0 - 2.0 * q); vec2 a = mod(i, N), b = mod(i + 1.0, N);
  return mix(mix(h1(a), h1(vec2(b.x, a.y)), q.x), mix(h1(vec2(a.x, b.y)), h1(b), q.x), q.y); }
vec2 cell(vec2 p, vec2 N, float seed){ vec2 i = floor(p), q = p - i; vec2 e = vec2(9.0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++){ vec2 g = vec2(x, y); vec3 r = h3(mod(i + g, N) + seed); float a = length(g + 0.1 + 0.8 * r.xy - q) * (0.75 + 0.5 * r.z); if (a < e.x) e = vec2(a, e.x); else if (a < e.y) e.y = a; }
  return e; }
vec4 bub(vec2 u){ vec2 a = cell(u * 46.0, vec2(46.0), 3.0), b = cell(u * 97.0, vec2(97.0), 31.0), c = cell(u * 21.0, vec2(21.0), 77.0);
  float d = max(max(1.0 - 1.5 * a.x, 0.0), 0.8 * max(1.0 - 1.5 * b.x, 0.0)), big = max(1.0 - 1.7 * c.x, 0.0); return vec4(sqrt(max(d, 0.6 * big)), a.y - a.x, b.y - b.x, c.y - c.x); }
void main(){
  vec2 u = gl_FragCoord.xy / uSize, w = vec2(nw(u * 5.0, vec2(5.0)) + 0.5 * nw(u * 11.0 + 2.0, vec2(11.0)), nw(u * 5.0 + 3.0, vec2(5.0)) + 0.5 * nw(u * 11.0 + 6.0, vec2(11.0))) - 0.75;
  vec2 A = cell(u * 6.0 + w * 1.3, vec2(6.0), 5.0), B = cell(u * 15.0 + w * 2.2, vec2(15.0), 19.0);
  float net = max(exp(-pow((A.y - A.x) / 0.26, 2.0)), 0.8 * exp(-pow((B.y - B.x) / 0.34, 2.0))), pat = nw(u * 9.0 + w, vec2(9.0)) * 0.40 + nw(u * 21.0 + w * 2.0, vec2(21.0)) * 0.36 + nw(u * 44.0 + w * 3.0, vec2(44.0)) * 0.24;
  vec4 b = bub(u); vec2 e = vec2(1.0 / uSize.x, 0.0); float gx = bub(u + e.xy).x - bub(u - e.xy).x, gy = bub(u + e.yx).x - bub(u - e.yx).x;
  o = vec4(clamp(0.27 * net + 1.05 * (pat - 0.5) + 0.36 + 0.26 * (b.x - 0.6), 0.0, 1.0), b.x, clamp(vec2(gx, gy) * 1.2 * 0.5 + 0.5, 0.0, 1.0));
}`;

// ================================================================== sheets

const SHEET_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + /* glsl */`
in vec4 aSheet;                              // -1..1 across, 0..1 along the flight, net, shell (-1..1)
out vec4 vM, vT; out vec3 vP, vN, vF, vAmb, vKey, vDir, vThru, vFlash, vLine;
void main(){
  float u = aSheet.x, l = aSheet.z, T; vec3 o, v; launch(u, l, o, v, T);
  float a = u * ${f(FAN.half)}, t = aSheet.y * T * 1.02; vec3 p = fly(o, v, t), w = v - vec3(0.0, ${f(G)} * t, 0.0), side = vec3(-sin(a), 0.0, cos(a)), n = normalize(cross(side, w)); if (n.y < 0.0) n = -n;
  p += n * (flap(a, t, l) + aSheet.w * (0.005 + 0.050 * t));
  vec4 q = modelMatrix * vec4(p, 1.0); vP = q.xyz; vN = mat3(modelMatrix) * n; vF = mat3(modelMatrix) * normalize(w);
  float off = l * 3.0; vec2 m = vec2(a * ${f(KU)}, (t - uTime) * ${f(KV)});
  vM = vec4(m * vec2(1.0, 1.0) + vec2(off * 0.37, off * 0.61), m * vec2(1.0, 0.5) + vec2(off * 0.23, off * 0.17)); vT = vec4(t, u, l, aSheet.w);
  vec3 hz = vec3(0.0); shineAll(vP, normalize(cameraPosition - vP), normalize(vF), vAmb, vKey, vDir, vThru, vFlash, vLine, hz); vPlace = vP;
  float under = mix(0.70, 1.0, l) * (0.80 + 0.20 * aSheet.w); vKey *= under; vThru *= mix(0.8, 1.0, l); vFlash *= under; vLine *= under;      // what lies above takes light away
  gl_Position = projectionMatrix * viewMatrix * q;
}`;
const SHEET_TEAR = /* glsl */`
uniform sampler2D uWeb, uMarks; uniform float uWater, uMore;      // uMore: fewer nets hold more water each
// How much of the pixel holds water, and how thick it is there (0..1).
// The net keeps 90 % of its area for 0.1 s, half of it at 0.2 s and a quarter in the end; towards the sides it comes apart sooner.
vec2 tear(vec4 w, float mark, float t, float u, float shell, float graze){
  float dev = sqrt(max(w.y - w.x * w.x, 0.0)), on = smoothstep(0.02, 0.22, t), a = 0.70 - 0.80 * exp(-t * 5.9) + on * (0.24 * (0.5 - mark) + 0.13 * shell * shell + 0.14 * graze + 0.42 * smoothstep(0.70, 1.02, abs(u)) - uMore), s = 0.06 + 1.3 * dev;
  return vec2(smoothstep(a - s, a + s, w.x), clamp((w.x - a) * 2.6, 0.0, 1.0));
}`;
const SHEET_FRAG = HEAD + THROUGH_GLSL + /* glsl */`
in vec4 vM, vT; in vec3 vP, vN, vF, vAmb, vKey, vDir, vThru, vFlash, vLine; out vec4 o; uniform float uSkin, uVeil, uLow; uniform vec4 uSpark;
` + SHEET_TEAR + SURFACE_GLSL + /* glsl */`
void main(){
  vec4 w = texture(uWeb, vM.xy); vec2 mk = texture(uMarks, vM.zw).xy; float t = vT.x, mark = mix(mk.x, 0.5, 0.65 * smoothstep(0.10, 0.38, t)), dash = mk.y * smoothstep(0.02, 0.28, t);
  vec3 V = cameraPosition - vP; float D = length(V); V /= D; vec3 n = normalize(vN); if (dot(n, V) < 0.0) n = -n;
  float graze = 1.0 - abs(dot(n, V)), slant = 1.0 / max(1.0 - graze, 0.28); graze *= graze * graze; vec2 c = tear(w, mark, t, vT.y, vT.w, graze);                                                      // seen at a slant there is more water in the way
  float deep = uSkin * mix(0.75, 1.5, smoothstep(0.02, 0.35, t)) * (0.35 + 1.3 * mark) * (0.30 + 1.6 * c.y);
  deep += 0.45 * dash; float a = max(c.x, 0.65 * dash) * (1.0 - exp(-deep * slant));
  a *= smoothstep(0.0, 0.012, t) * smoothstep(-0.01, 0.07, vP.y - uWater) * smoothstep(0.25, 1.1, D) * (1.0 - smoothstep(0.90, 1.0, abs(vT.y) + 0.22 * (0.6 - w.x)));
  a *= vT.y > 0.0 ? 1.0 - 0.95 * smoothstep(0.14, 0.72, vT.y) : 1.0 - 0.88 * smoothstep(0.26, 0.88, -vT.y); a *= mix(uLow, 1.0, vT.z);      // the lowest skin is the thinnest: the pool shows below the fan
  if (a < 0.003) discard;
  vec2 g = vec2(w.z, w.w) * 22.0; g /= max(1.0, length(g)); vec3 m = normalize(n - cross(vN, vF) * g.x - vF * g.y);
  float white = clamp(0.75 - 0.5 * t + 0.4 * c.y, 0.0, 1.0);
  vec3 col = foamy(m, V, vAmb, vKey, vDir, vThru, white) * (0.58 + 0.36 * mark + 0.36 * c.y + 0.80 * dash);
  // in a floodlight: the small waves on the skins (the dashes, which ride with the water) flash like drops, and the strings into which a skin tears glint along their length
  float knot = smoothstep(0.35, 0.90, c.y) * smoothstep(0.10, 0.40, t);
  float tw = 0.5 + 0.5 * cos(6.2832 * (3.0 * n2(vM.zw * vec2(26.0, 20.0)) + 1.7 * t)); tw *= tw; tw *= tw; tw *= tw;      // each of them flashes for a moment on its way; the pattern rides with the water
  col += vFlash * (uSpark.x * ((1.2 + 9.0 * tw) * dash * dash + 0.4 * knot * mark)) + vLine * (uSpark.y * 0.55 * knot);
  o = vec4(through(col) * a, a * uVeil);                // water does not swallow light: some of what lies behind comes through
}`;

// ================================================================== body

// Each piece leaves the slot, flies down to the pool and starts again somewhere else in the fan: it is born behind the lip and dies in the water, so nothing pops.
const BODY_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + /* glsl */`
in vec3 position; in float aId; uniform vec4 uBody; uniform float uKey, uThru;
out vec4 vQ, vR; out vec3 vC;                // vQ: place in the piece -1..1, height above the water, how torn; vR: place in the tile of marks (own, coarse)
void main(){
  vec3 r0 = h3(vec2(aId, 23.0)); float life = ${f(512 / 640)}, ph = uTime / life + r0.x, cyc = mod(floor(ph), 919.0), t = fract(ph) * life; vec3 r = h3(vec2(aId + 0.25, cyc)), q = h3(vec2(aId + 0.75, cyc + 3.0));
  float u = (r.x * 2.0 - 1.0) * 0.98, l = mix(r.y, 0.5 * (r.y + q.y), 0.6), T = 0.0; vec3 o = vec3(0.0), v = vec3(0.0); launch(u, mix(uBody.w, 1.08, l), o, v, T);
  vec3 p = fly(o, v, t), w = v - vec3(0.0, ${f(G)} * t, 0.0); p.y += 0.7 * flap(u * ${f(FAN.half)}, t, l);
  vec4 c = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - c.xyz; float D = length(V); V /= D;
  vec3 F = normalize(mat3(modelMatrix) * w), A = F - V * dot(F, V); float sl = length(A); A = sl > 1e-3 ? A / sl : vec3(0.0, 1.0, 0.0); vec3 S = cross(A, V);
  float Rw = (0.030 + 0.30 * t) * (0.65 + 0.7 * q.x) * uBody.z, Rl = max((0.16 + 0.55 * t) * (0.75 + 0.5 * q.z) * sl, Rw);
  vec3 e = S * (position.x * Rw) + A * (position.y * Rl), amb = vec3(0.0), key = vec3(0.0), dir = vec3(0.0), thru = vec3(0.0);
  shine(c.xyz, V, amb, key, dir, thru); vPlace = c.xyz + e * 0.6;
  vec3 C = amb * 1.6 + (key * uKey + thru * uThru) * (uBody.x * mix(0.30, 1.0, 0.5 + 0.5 * dot(dir / max(length(dir), 1e-5), V))); vC = mix(C, vec3(dot(C, vec3(0.3, 0.6, 0.1))), 0.5) * mix(1.15, 0.80, smoothstep(0.05, 0.65, t));        // light that has gone through many drops is whiter than the lamp
  float a = uBody.y * mix(0.62, 0.26, smoothstep(0.02, 0.45, t)) * (1.0 - 0.75 * smoothstep(0.45, 0.80, t)) * full(u) * full(u) * smoothstep(0.0, 0.02, t) * mix(0.45, 1.0, smoothstep(1.0, 5.0, D)) * smoothstep(0.35, 1.5, D);
  c.xyz += e; vQ = vec4(position.xy, c.y - (modelMatrix[3].y - uLip.x), smoothstep(0.02, 0.40, t)); vR = vec4(r.z * 7.0 + position.x * Rw * 0.55, r.y * 5.0 + position.y * Rl * 0.16, a, r0.y);
  gl_Position = a > 0.002 ? projectionMatrix * viewMatrix * c : vec4(2.0, 2.0, 2.0, 1.0);
}`;
const BODY_FRAG = HEAD + THROUGH_GLSL + /* glsl */`
in vec4 vQ, vR; in vec3 vC; out vec4 o; uniform sampler2D uMarks;
void main(){
  float m = texture(uMarks, vR.xy).x, y = abs(vQ.y), g = max(exp(-2.6 * vQ.x * vQ.x) - 0.0743, 0.0) * 1.08 * (1.0 - smoothstep(0.25, 1.0, y));
  float s = mix(1.0, smoothstep(0.22, 0.80, m) * 1.7, 0.35 + 0.55 * vQ.w), a = min(vR.z * g * s, 0.95) * smoothstep(-0.02, 0.16, vQ.z);
  if (a < 0.002) discard;
  o = vec4(through(vC * (0.72 + 0.56 * m)) * a, a * 0.95);
}`;

// ================================================================== strands

const STRAND_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + /* glsl */`
in vec3 position; in vec4 aSeed;            // -1..1 across, 0..1 along; place in the fan, skin, thickness, number
out vec4 vR; out vec3 vP, vS, vF, vAmb, vKey, vDir, vThru, vFlash, vLine; out float vL;
void main(){
  float id = aSeed.w, T; vec3 o, v, r = h3(vec2(id, 3.0)); float u = aSeed.x + 0.012 * (n2(vec2(uTime * 1.1, id * 3.7)) - 0.5); launch(u, aSeed.y, o, v, T); v *= 0.96 + 0.08 * r.x;
  float t = position.y * T * 1.03; vec3 p = fly(o, v, t), w = v - vec3(0.0, ${f(G)} * t, 0.0); float a = u * ${f(FAN.half)}, s = t - uTime;
  p += vec3(-sin(a), 0.0, cos(a)) * (0.03 + 0.10 * t) * t * 2.0 * (n2(vec2(s * 9.0, id * 5.1)) + 0.5 * n2(vec2(s * 21.0, id * 7.7)) - 0.75) + vec3(0.0, flap(a, t, aSeed.y), 0.0);
  vec4 q = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - q.xyz; float D = length(V); V /= D; vF = normalize(mat3(modelMatrix) * w); vS = cross(vF, V); float sl = length(vS); vS = sl > 1e-3 ? vS / sl : vec3(0.0, 1.0, 0.0);
  float R = aSeed.z * (0.75 + 0.5 * n2(vec2(s * 11.0, id * 2.3))) * (1.0 + 1.1 * t); float R1 = max(R, 1.2 * D / (projectionMatrix[1][1] * uViewH)); vL = R / R1; R = R1;
  vec3 hz = vec3(0.0); shineAll(q.xyz, V, vF, vAmb, vKey, vDir, vThru, vFlash, vLine, hz);
  vR = vec4(position.x, t, s * ${f(KV)} + r.y, r.z + id * 0.0713); vL *= smoothstep(0.2, 0.9, D) * full(u); vPlace = q.xyz;
  q.xyz += vS * (position.x * R); vP = q.xyz; gl_Position = projectionMatrix * viewMatrix * q;
}`;
const STRAND_FRAG = HEAD + THROUGH_GLSL + /* glsl */`
in vec4 vR; in vec3 vP, vS, vF, vAmb, vKey, vDir, vThru, vFlash, vLine; in float vL; out vec4 o; uniform sampler2D uWeb; uniform float uWater, uVeil; uniform vec4 uSpark;
` + SURFACE_GLSL + /* glsl */`
void main(){
  // h: thickness of the water across the strand. Round at first; the tearing tile eats into it, so its edge is ragged and in the end only clumps are left.
  float x = vR.x, t = vR.y; vec4 w = texture(uWeb, vec2(vR.w + x * 0.020, vR.z)), q = texture(uWeb, vec2(vR.w * 1.7 + x * 0.050, vR.z * 1.5 + 0.3));
  float dev = sqrt(max(w.y - w.x * w.x, 0.0) + max(q.y - q.x * q.x, 0.0)), age = smoothstep(0.03, 0.60, t);
  float h = 0.66 * (1.0 - x * x) + 1.00 * (w.x - 0.45) + 0.70 * (q.x - 0.50) - mix(0.06, 0.64, age), a = smoothstep(0.0, 0.26 + dev, h);
  a *= mix(0.86, 0.78, age) * vL * smoothstep(0.02, 0.16, t) * smoothstep(-0.01, 0.07, vP.y - uWater);
  if (a < 0.004) discard;
  vec3 V = normalize(cameraPosition - vP); vec2 g = -vec2(-1.32 * x + 16.0 * w.z + 22.0 * q.z, 7.0 * w.w + 9.0 * q.w); g *= 0.75 / max(1.0, length(g) * 0.8);
  vec3 n = normalize(vS * g.x + vF * g.y + V * sqrt(max(1.0 - dot(g, g), 0.05)));
  float white = clamp(0.35 + 0.9 * h, 0.0, 1.0);
  vec3 col = foamy(normalize(n + vec3(0.0, 0.7, 0.0) + V * 0.4), V, vAmb, vKey, vDir, vThru, white) * (0.74 + 0.56 * clamp(h, 0.0, 0.9));
  // in a floodlight a string is a mirror all along: a thin line of light where its round side faces half way between lamp and eye; it breaks up where the string does.
  // Its knots and clumps flash like drops.
  vec3 Hm = normalize(normalize(vDir) + V), Hp = Hm - vF * (dot(Hm, vF) / max(dot(vF, vF), 1e-4)); float xh = dot(Hp, vS) / max(length(Hp) * length(vS), 1e-3), dx = (x - 0.8 * xh) / 0.26;
  float lit = exp(-dx * dx) * smoothstep(0.10, 0.55, h), clump = smoothstep(0.62, 1.05, h + 0.5 * (w.x - 0.5));
  float tw = 0.5 + 0.5 * cos(6.2832 * (2.0 * n2(vec2(vR.w * 37.0, vR.z * 3.0)) + 1.5 * t)); tw *= tw; tw *= tw; tw *= tw;
  col += vLine * (uSpark.y * 1.5 * lit * (0.35 + 1.3 * w.x)) + vFlash * (uSpark.x * (0.6 + 6.0 * tw) * clump);
  o = vec4(through(col) * a, a * uVeil * 0.85);
}`;

// ================================================================== bits and splashes

const BIT_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + SURFACE_GLSL + /* glsl */`
in vec3 position; in float aId;
out vec2 vQ; out vec3 vC, vG; out float vA;
void main(){
  vec3 r0 = h3(vec2(aId, 17.0)); float life = ${f(512 / 692)}, ph = uTime / life + r0.x, cyc = mod(floor(ph), 911.0), k = fract(ph); vec3 r = h3(vec2(aId, cyc)), q = h3(vec2(aId + 0.5, cyc + 3.0)) - 0.5, z = h3(vec2(aId + 0.25, cyc + 9.0));
  float u = r.x * 2.0 - 1.0, l = r.y * 1.2 - 0.05, T; u *= 0.99; vec3 o, v; launch(u, l, o, v, T); v += q * vec3(0.42, 0.55, 0.42);
  float t = k * life; vec3 p = fly(o, v, t), w = v - vec3(0.0, ${f(G)} * t, 0.0); p.y += flap(u * ${f(FAN.half)}, t, l);
  vec4 c = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - c.xyz; float D = length(V); V /= D; vec3 F = normalize(mat3(modelMatrix) * w), S = cross(F, V); float sl = length(S); S = sl > 1e-3 ? S / sl : vec3(1.0, 0.0, 0.0); vec3 U = cross(V, S);
  float size = mix(0.075, 0.190, z.x * z.x) * (0.55 + 1.1 * t), len = size * mix(0.85, 1.7, smoothstep(0.1, 0.9, sl));
  vA = smoothstep(0.08, 0.28, t) * smoothstep(0.0, 0.03, p.y + uLip.x) * smoothstep(0.35, 1.3, D) * mix(1.0, 0.65, r0.y) * full(u); vPlace = c.xyz;
  vec3 amb = vec3(0.0), key = vec3(0.0), dir = vec3(0.0), thru = vec3(0.0), flash = vec3(0.0), line = vec3(0.0), hz = vec3(0.0); shineAll(c.xyz, V, vec3(0.0), amb, key, dir, thru, flash, line, hz);
  vC = foamy(normalize(vec3(0.0, 0.8, 0.0) + V * 0.9), V, amb, key, dir, thru, 0.75) * (0.85 + 0.65 * z.y * z.y);
  float turn = 0.5 + 0.5 * cos(6.2832 * (t * (1.1 + 1.5 * z.y) + r.z)); turn *= turn; turn *= turn; turn *= turn; turn *= turn;      // a lump of water wobbles as it flies: its glint comes and goes with it, less than a tenth of a second at a time
  vG = flash * (uSpark.x * (0.25 + 5.0 * turn));
  vec2 e = position.xy; if (z.z > 0.5) e.x = -e.x; vQ = (floor(vec2(fract(r.z * 7.0), r.z) * 3.999) + 0.5 + 0.5 * e) * 0.25;
  c.xyz += S * (position.x * size) + U * (position.y * len); gl_Position = vA > 0.002 ? projectionMatrix * viewMatrix * c : vec4(2.0, 2.0, 2.0, 1.0);
}`;
const BIT_FRAG = HEAD + THROUGH_GLSL + /* glsl */`
in vec2 vQ; in vec3 vC, vG; in float vA; out vec4 o; uniform sampler2D uDrops;
void main(){ vec2 d = texture(uDrops, vQ).xy; float a = d.x * vA; if (a < 0.004) discard; o = vec4(through((vC * (0.74 + 0.80 * d.y) + vG * smoothstep(0.40, 0.90, d.y))) * a, a * 0.75); }`;

const SPLASH_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + /* glsl */`
in vec3 position; in float aId;
out vec4 vQ; out vec3 vC; out float vA, vB;
void main(){
  vec3 r0 = h3(vec2(aId, 61.0)); float life = 512.0 / floor(512.0 / (0.34 + 0.22 * r0.y)), ph = uTime / life + r0.x, cyc = mod(floor(ph), 883.0), k = fract(ph); vec3 r = h3(vec2(aId + 0.25, cyc)), q = h3(vec2(aId + 0.75, cyc + 5.0));
  float u = r.x * 2.0 - 1.0, T; vec3 o, v; launch(u, r.y, o, v, T); vec3 p = fly(o, v, T); p.y = -uLip.x;
  vec4 c = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - c.xyz; float D = length(V); V /= D; vec3 S = normalize(vec3(V.z, 0.0, -V.x)), U = normalize(mix(vec3(0.0, 1.0, 0.0), cross(V, S), 0.35));
  float w = mix(0.15, 0.36, q.x * q.x), h = w * mix(0.9, 1.4, q.y); vec3 amb, key, dir, thru; shine(c.xyz + vec3(0.0, 0.08, 0.0), V, amb, key, dir, thru);
  vC = amb * 1.3 + key * 0.20 + thru * 0.9; vPlace = c.xyz + vec3(0.0, 0.08, 0.0); vA = 0.85 * full(u) * smoothstep(0.4, 1.4, D); float fr = k * 8.0 - 0.5; float row = floor(q.z * 3.999); vec2 e = vec2(position.x * 0.5 + 0.5, position.y); if (r0.z > 0.5) e.x = 1.0 - e.x; e = clamp(e, 0.01, 0.99);
  vQ = vec4((clamp(floor(fr), 0.0, 7.0) + e.x) / 8.0, (row + e.y) / 4.0, (clamp(floor(fr) + 1.0, 0.0, 7.0) + e.x) / 8.0, clamp(fr - floor(fr), 0.0, 1.0)); vB = 1.0 - smoothstep(0.8, 1.0, k);
  vec3 H = vec3(V.x, 0.0, V.z) / max(length(V.xz), 0.05); c.xyz += S * (position.x * w) + V * 0.03 + (position.y > 0.5 ? U * (h * 0.8333) : H * min(h * 0.1667 / max(V.y, 0.10), 0.30) + vec3(0.0, 0.004, 0.0)); gl_Position = projectionMatrix * viewMatrix * c;
}`;
const SPLASH_FRAG = HEAD + THROUGH_GLSL + /* glsl */`
in vec4 vQ; in vec3 vC; in float vA, vB; out vec4 o; uniform sampler2D uCrown;
void main(){ vec2 a = texture(uCrown, vQ.xy).xy, b = texture(uCrown, vec2(vQ.z, vQ.y)).xy, c = mix(a, b, vQ.w); float k = c.x * vA * vB; if (k < 0.004) discard; o = vec4(through(vC * (0.55 + 0.6 * c.y)) * k, k); }`;

// ================================================================== sparkle: single drops in the floodlights, and the mist around the fall

// Drops too small to be seen for themselves: each is a point of light while it crosses a beam, drawn out along its flight as the eye and a camera see it (uSpark.w seconds),
// never thinner than a good pixel (then weaker instead). The light belongs to the drop and travels with it; in the statue's shadow it is out.
const GLINT_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + STEAM_GLSL + /* glsl */`
in vec3 position; in float aId;
out vec4 vQ; out vec3 vC; out float vA;      // vQ: place in the piece in radii of its core, half length of the core, strength of the glare
// Two kinds in one layer. Most pieces are the fine spray: a drop on its whole way, a faint thread of light that wobbles. The others blaze: the small image of the lamp on a drop
// stands right for the eye for a tenth of a second only, and for that moment the drop is far the brightest thing around it: brighter than white, so it shows with the glare that
// such a light has in the eye and in a lens (uGlare: its reach in radii of the core, its share). Then the piece becomes another drop somewhere else in the fan. Such a flash belongs to its drop and travels with it: two to three pictures of a film, a dozen at 120 pictures a second. It rises and fades evenly, nothing pops.
void main(){
  vec3 r0 = h3(vec2(aId, 29.0)); bool blaze = r0.z < uBlaze.x;
  float life = 512.0 / floor(512.0 / (blaze ? 0.26 + 0.16 * r0.y : 0.62 + 0.30 * r0.y)), ph = uTime / life + r0.x, cyc = mod(floor(ph), 947.0), k = fract(ph);      // divides the 512 s of uTime
  vec3 r = h3(vec2(aId, cyc + 0.5)), q = h3(vec2(aId + 0.5, cyc + 7.0)) - 0.5, z = h3(vec2(aId + 0.25, cyc + 13.0));
  float len = 0.07 + 0.07 * z.y, e = clamp(1.0 - abs(k - 0.5) * life / (0.5 * len), 0.0, 1.0); e = e * e * (3.0 - 2.0 * e);      // the flash: seconds it lasts; 1 in its middle, 0 before and after
  vec4 pos = vec4(2.0, 2.0, 2.0, 1.0); vC = vec3(0.0); vA = 0.0; vPlace = vec3(0.0); vQ = vec4(position.xy, 1.0, 0.0);
  if (!blaze || e > 0.0){                                   // between its flashes a blazing piece is nowhere: nothing to work out, nothing to draw
    float u = (r.x * 2.0 - 1.0) * 1.03, l = r.y * 1.10 - 0.05, T = 0.0; vec3 o = vec3(0.0), v = vec3(0.0); launch(u, l, o, v, T); v += q * vec3(0.45, 0.60, 0.45);
    float t = blaze ? T * (0.14 + 0.82 * z.z) + (k - 0.5) * life : k * life; vec3 p = fly(o, v, t), w = v - vec3(0.0, ${f(G)} * t, 0.0); p.y += 0.6 * flap(u * ${f(FAN.half)}, t, l);
    vec4 c = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - c.xyz; float D = length(V); V /= D;
    vec3 F = mat3(modelMatrix) * w; float sp = length(F); F /= max(sp, 1e-3);
    vec3 A = F - V * dot(F, V); float sl = length(A); A = sl > 1e-3 ? A / sl : vec3(0.0, 1.0, 0.0); vec3 S = cross(A, V);
    float hp = D / (projectionMatrix[1][1] * uViewH), R = mix(0.0016, 0.0042, z.x * z.x), R1 = max(R, 1.5 * hp), Lh = max(0.5 * sp * sl * uSpark.w, R1);
    vec3 amb = vec3(0.0), key = vec3(0.0), dir = vec3(0.0), thru = vec3(0.0), flash = vec3(0.0), line = vec3(0.0), hz = vec3(0.0); shineAll(c.xyz, V, vec3(0.0), amb, key, dir, thru, flash, line, hz);
    float turn = 0.5 + 0.5 * cos(6.2832 * (t * (1.2 + 1.6 * z.y) + r.z)); turn *= turn; turn *= turn; turn *= turn;      // the fine spray wobbles: its thread of light comes and goes
    vC = flash * (uSpark.x * (blaze ? uBlaze.y * e * (0.45 + 1.55 * z.x) : 420.0 * (0.20 + 1.0 * turn) * (0.5 + 1.5 * z.z)) * R * R / (R1 * Lh));
    vA = smoothstep(0.03, 0.12, t) * smoothstep(0.0, 0.04, p.y + uLip.x) * smoothstep(0.3, 1.0, D) * full(u); vPlace = c.xyz; vC *= steamAt(vPlace, cameraPosition).a;
    float wide = blaze ? uGlare.x : 1.0; vQ = vec4(position.x * wide, position.y * (Lh / R1 + wide), Lh / R1, blaze ? uGlare.y : 0.0);
    c.xyz += S * (position.x * R1 * wide) + A * (position.y * (Lh + wide * R1)); if (vA * max(vC.r, vC.g) > 0.004) pos = projectionMatrix * viewMatrix * c;      // without a floodlight on it there is nothing to draw
  }
  gl_Position = pos;
}`;
const GLINT_FRAG = HEAD + /* glsl */`
in vec4 vQ; in vec3 vC; in float vA; out vec4 o;
void main(){
  float ay = abs(vQ.y), cx = max(1.0 - vQ.x * vQ.x, 0.0), core = cx * cx * (1.0 - smoothstep(0.5 * vQ.z, vQ.z, ay));
  float dy = max(ay - 0.6 * vQ.z, 0.0), glare = vQ.w * max(exp(-0.18 * (vQ.x * vQ.x + dy * dy)) - 0.06, 0.0);
  float a = (core + glare) * vA; if (a < 0.003) discard;
  vec3 c = min(vC, vec3(28.0)) * a; o = vec4(c, min(2.0 * max(c.r, c.g), 0.9));      // alpha: as far as it shows, flying water is here (taa.js)
}`;

// Mist: where the water comes down the finest droplets hang over the pool as a low, uneven veil along the ring of the landing, thinning out within a metre above the water and
// drifting on outwards. Too fine to be seen except where a floodlight shines through it towards the eye. Many flat, wide, weak pieces that overlap several times: none of them shows
// for itself. Each is lit at its corners, so the edge of a shadow goes through the veil.
const MIST_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + STEAM_GLSL + /* glsl */`
in vec3 position; in float aId; uniform float uWater;
out vec3 vQ, vC;
void main(){
  vec3 r0 = h3(vec2(aId, 43.0)); float life = 512.0 / floor(512.0 / (3.0 + 2.2 * r0.y)), ph = uTime / life + r0.x, cyc = mod(floor(ph), 877.0), k = fract(ph), age = k * life;
  vec3 r = h3(vec2(aId + 0.25, cyc)), q = h3(vec2(aId + 0.75, cyc + 5.0));
  float u = (r.x * 2.0 - 1.0) * 1.0, T = 0.0; vec3 o = vec3(0.0), v = vec3(0.0); launch(u, r.y, o, v, T);
  vec3 p = fly(o, v, T), out_ = normalize(vec3(v.x, 0.0, v.z) + 1e-4);                                     // where this bit of the fan meets the pool
  p += out_ * ((q.x - 0.35) * 0.9 + (0.25 + 0.45 * q.y) * age * 0.35);                                     // the air that the water drags along carries it on a little
  p.xz += 0.30 * (vec2(n2(vec2(age * 0.4 + aId, 1.5)), n2(vec2(age * 0.4 + aId, 8.5))) - 0.5);
  float Rw = (0.60 + 0.45 * r0.z) * (0.75 + 0.5 * k), Rh = (0.34 + 0.22 * q.z) * (0.8 + 0.5 * k); p.y = 0.55 * Rh + 0.06 * age - uLip.x;      // half width and half height; it lies on the water and lifts slowly
  vec4 c = modelMatrix * vec4(p, 1.0); vec3 V = cameraPosition - c.xyz; float D = length(V); V /= D; vec3 S = normalize(vec3(V.z, 0.0, -V.x) + 1e-5), e = S * (position.x * Rw) + vec3(0.0, position.y * Rh, 0.0);
  vec3 amb = vec3(0.0), key = vec3(0.0), dir = vec3(0.0), thru = vec3(0.0), flash = vec3(0.0), line = vec3(0.0), haze = vec3(0.0); shineAll(c.xyz + e * 0.6, V, vec3(0.0), amb, key, dir, thru, flash, line, haze);
  float env = smoothstep(0.0, 0.15, k) * (1.0 - smoothstep(0.45, 1.0, k)) * smoothstep(1.2, 3.5, D);
  vPlace = c.xyz + e * 0.6; vC = haze * (steamAt(vPlace, cameraPosition).a * uSpark.z * 0.55 * env * full(u) * (0.35 + 1.3 * q.z * r0.z + 0.5 * n2(vec2(aId * 0.37, uTime * 0.25))));      // uneven: thick in one place, thin in the next, and never the same for long
  c.xyz += e; vQ = vec3(position.xy, c.y - uWater);
  gl_Position = max(vC.r, vC.g) > 0.002 ? projectionMatrix * viewMatrix * c : vec4(2.0, 2.0, 2.0, 1.0);      // unlit mist is not seen: nothing is drawn
}`;
const MIST_FRAG = HEAD + /* glsl */`
in vec3 vQ, vC; out vec4 o;
void main(){ float y = vQ.y < 0.0 ? vQ.y * 0.8 : vQ.y, a = max(exp(-3.0 * (vQ.x * vQ.x + y * y)) - 0.0498, 0.0) * 1.052 * smoothstep(0.0, 0.22, vQ.z); if (a < 0.002) discard; o = vec4(vC * a, 0.0); }`;      // light only: it hides nothing and marks nothing as moving

// ================================================================== foam on the pool

const FOAM_VERT = HEAD + FLIGHT_GLSL + SHINE_GLSL + /* glsl */`
in vec3 position; out vec3 vP, vL, vSoft, vHard;     // angle, distance
void main(){
  vec4 q = modelMatrix * vec4(cos(position.x) * position.y, -uLip.x + 0.006, sin(position.x) * position.y, 1.0); vL = position; vP = q.xyz;
  vec3 amb, key, dir, thru, p = vP + vec3(0.0, 0.05, 0.0); shine(p, normalize(cameraPosition - vP), amb, key, dir, thru); vPlace = vP; float len = length(dir);
  vSoft = 0.5 * (ambientSH(vP + vec3(0.0, 0.25, 0.0), vec3(0.0, 1.0, 0.0)) * 0.3183 + lampLight(p) * 0.0796); vHard = key * (0.3183 * (0.25 + 0.75 * max(dir.y / max(len, 1e-5), 0.0)));      // froth is rough: slanting light finds many faces
  gl_Position = projectionMatrix * viewMatrix * q;
}`;
const FOAM_FRAG = HEAD + /* glsl */`
in vec3 vP, vL, vSoft, vHard; out vec4 o; uniform sampler2D uFoam; uniform float uTime;
uniform vec2 uReach;
// Every piece of falling water throws up a disc of froth that opens, thins out and dies.
float hits(vec2 p, float cell, float life, float seed){
  vec2 q = p / cell, i = floor(q); float r = 0.0;
  for (int k = 0; k < 9; k++){
    vec2 c = i + vec2(k % 3 - 1, k / 3 - 1); float ph = uTime / life + h1(c + seed), n = mod(floor(ph), 307.0), a = fract(ph); vec3 h = h3(c + seed + n * 1.37);
    float R = (0.12 + 0.36 * sqrt(a)) * (0.7 + 0.6 * h.z), d = length(q - c - 0.15 - 0.7 * h.xy) / R, w = (1.0 - smoothstep(0.10, 1.0, d)) * (1.0 - a) * (1.0 - 0.5 * a);
    r = max(r, w);
  }
  return r;
}
void main(){
  float r = vL.y, u = abs(vL.x) / ${f(FAN.half)}, wob = 0.9 * (n2(vec2(vL.x * 6.0, r * 1.4 - uTime * 0.6)) - 0.5) + 0.4 * (n2(vec2(vL.x * 15.0, r * 3.1 - uTime * 0.9)) - 0.5), side = (1.0 - smoothstep(0.86, 1.22, u + wob * 0.3)) * (vL.x > 0.0 ? 1.0 - 0.9 * smoothstep(0.14, 0.72, u) : 1.0 - 0.8 * smoothstep(0.26, 0.88, u));
  float hit = side * smoothstep(uReach.x - 1.2, uReach.x + 0.3, r + wob) * (1.0 - smoothstep(uReach.y - 1.1, uReach.y + 0.5, r + wob)), drift = side * smoothstep(uReach.x - 2.2, uReach.x - 0.2, r) * (1.0 - smoothstep(uReach.y - 0.5, uReach.y + 2.6, r + wob));
  if (drift < 0.004) discard;
  vec2 p = vP.xz, out_ = normalize(vec2(cos(vL.x), sin(vL.x)) + 1e-4);
  // the lace drifts outwards; two copies take turns so that it never tears. A coarse and a fine one together hide the repeat of the tile
  float c = uTime * 0.40625, k0 = fract(c), k1 = fract(c + 0.5), w = abs(2.0 * k0 - 1.0), n = n2(p * 0.9 - uTime * vec2(0.20, 0.13)), n4 = n2(p * 2.6 + uTime * vec2(-0.3, 0.4)); vec2 q = p * 1.35 + 0.10 * vec2(n4, n), z = p * mat2(0.46, 0.37, -0.37, 0.46);
  vec2 a0 = -out_ * (k0 - 0.5), a1 = -out_ * (k1 - 0.5), s0 = mod(floor(c), 8.0) * vec2(0.37, 0.61), s1 = mod(floor(c + 0.5), 8.0) * vec2(0.37, 0.61) + 0.5;
  vec4 m = mix(texture(uFoam, q + a0 * 0.9 + s0), texture(uFoam, q + a1 * 0.9 + s1), w); float big = mix(texture(uFoam, z + a0 * 0.4 + s1).x, texture(uFoam, z + a1 * 0.4 + s0).x, w);
  vec2 e = p + 0.10 * (vec2(n2(p * 6.0 + uTime * 0.7), n2(p * 6.0 + 40.0 - uTime * 0.6)) - 0.5);
  float A = hits(e, 0.44, 0.80, 3.0), B = hits(e * mat2(0.8, 0.6, -0.6, 0.8) + 11.0, 0.26, 0.549946, 71.0), beat = max(A, 0.8 * B);
  float lace = 0.62 * m.x + 0.38 * big + 0.10 * (m.y - 0.7), level = hit * (0.06 + 0.26 * n + 0.38 * beat) + drift * (0.08 + 0.34 * n * n4), need = 0.99 - 0.74 * level;        // how much froth there is, and which part of the lace shows for it
  float top = smoothstep(need - 0.10, need + 0.24, lace) * smoothstep(0.05, 0.40, level), cloud = 0.70 * (1.0 - exp(-hit * (0.45 + 1.1 * beat) * (0.55 + 0.9 * n4) - 0.55 * drift * n));      // froth on top; bubbles beaten under
  float lid = 0.80 * top, al = 1.0 - (1.0 - cloud) * (1.0 - lid); if (al < 0.004) discard;
  float bump = 0.84 + 0.50 * (m.y - 0.5) + 0.6 * (m.z + m.w - 1.0) + 0.45 * (lace - need);
  vec3 light = vSoft * 1.25 + vHard; light = mix(light, vec3(dot(light, vec3(0.3, 0.6, 0.1))), 0.35);                    // what lies below the surface takes the colour of the water
  o = vec4(light * (vec3(0.52, 0.84, 0.82) * (al - lid) + vec3(0.86, 0.99, 1.04) * bump * lid), 0.45 * (al - lid) + 0.58 * lid);      // froth is thin: the glow of the pool comes through
}`;

// ================================================================== the object

const KINDS = ['foam', 'sheet', 'body', 'strand', 'bit', 'splash', 'mist', 'glint'];
const ORDER = { foam: 6.0, sheet: 6.1, body: 6.15, strand: 6.2, bit: 6.3, splash: 6.4, mist: 6.43, glint: 6.46 };      // the order in which they are drawn
const N = {                                  // what each quality level draws per fountain
  low: { nets: [0.5], shells: [-0.6, 0.6], across: 48, along: 14, strands: 26, bits: 80, splashes: 40, web: 512, glints: 110, mist: 24, body: 200 },
  medium: { nets: [0.15, 0.9], shells: [-0.6, 0.6], across: 64, along: 18, strands: 40, bits: 180, splashes: 90, web: 1024, glints: 320, mist: 56, body: 420 },
  high: { nets: [0.05, 0.5, 0.95], shells: [-1, 0, 1], across: 112, along: 30, strands: 60, bits: 560, splashes: 320, web: 1024, glints: 800, mist: 110, body: 720 },
};
N.max = N.high;

export class Fountains {
  constructor(lighting, layout, { quality = 'high' } = {}) {
    this.layout = layout; this.object = new THREE.Group(); this.object.name = 'fountains'; this.fans = fans(layout);
    const t = () => ({ value: null });
    this.uniforms = { ...lighting.uniforms, uTime: { value: 0 }, uLip: { value: new THREE.Vector2(this.fans[0].y - layout.water_y, this.fans[0].r) }, uReach: { value: new THREE.Vector2(...fanReach(layout)) }, uViewH: { value: 1000 }, uWater: { value: layout.water_y }, uMore: { value: 0 }, uVeil: { value: 0.85 }, uDay: { value: 1 }, uSkin: { value: 0.3 }, uLow: { value: 0.1 }, uLook: { value: new THREE.Vector4(0.73, 2.0, 1.3, 1.2) }, uSpark: { value: new THREE.Vector4(1, 1, 0.5, 0.011) }, uBlaze: { value: new THREE.Vector2(0.18, 1200) }, uGlare: { value: new THREE.Vector2(4, 0.06) }, uFill: { value: new THREE.Vector2(0.5, 0.12) },
      uBody: { value: new THREE.Vector4(5.5, 1.25, 0.82, 0.5) },      // the white body: how bright in the floodlights, how dense, how thick its pieces are, the lowest skin it rides on
      uKey: { value: 0.36 }, uThru: { value: 0.4 },      // light on it, light through it: so many drops send it to all sides
      ...STEAM_SEEN, uWeb: t(), uMarks: t(), uDrops: t(), uCrown: t(), uFoam: t() };
    const mat = (name, vertexShader, fragmentShader, more = {}) => new THREE.RawShaderMaterial({ name, glslVersion: THREE.GLSL3, vertexShader, fragmentShader, uniforms: this.uniforms, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
      // premultiplied. The alpha of the picture tells the temporal upscaler where something flies (1 still, 0 moving), so every layer takes its share away from it
      blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquationAlpha: THREE.ReverseSubtractEquation, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor, ...more });
    this.mats = { foam: mat('foam', FOAM_VERT, FOAM_FRAG), sheet: mat('sheet', SHEET_VERT, SHEET_FRAG), body: mat('body', BODY_VERT, BODY_FRAG), strand: mat('strand', STRAND_VERT, STRAND_FRAG), bit: mat('bit', BIT_VERT, BIT_FRAG), splash: mat('splash', SPLASH_VERT, SPLASH_FRAG),
      mist: mat('mist', MIST_VERT, MIST_FRAG, { blendDst: THREE.OneFactor }), glint: mat('glint', GLINT_VERT, GLINT_FRAG, { blendDst: THREE.OneFactor }) };      // glints only add light; their alpha still says: something flies here. Nothing here writes a depth: see steamAt()
    this.quality = null; this.ready = false; this.setQuality(quality);
  }

  setQuality(quality = 'high') {
    if (quality === this.quality) return; const q = N[quality] || N.high; if (this.q && this.q.web !== q.web) this.ready = false; this.quality = quality; this.q = q; const lip = { drop: this.uniforms.uLip.value.x, r: this.uniforms.uLip.value.y };
    const geo = { foam: foamGrid(), sheet: sheetGrid(q, lip), strand: strandGrid(q), body: cards(q.body), bit: cards(q.bits), splash: cards(q.splashes, true), mist: cards(q.mist), glint: cards(q.glints) }, ball = new THREE.Sphere(new THREE.Vector3(2.9, -0.35, 0), 6.3); this.uniforms.uMore.value = [0.13, 0.05, 0][q.nets.length - 1]; this.uniforms.uSkin.value = 1.5 / (q.shells.length * Math.sqrt(q.nets.length));
    for (const k in geo) geo[k].boundingSphere = k === 'foam' ? new THREE.Sphere(new THREE.Vector3(3.5, -1.2, 0), 8.6) : ball;
    const old = new Set(this.object.children.map(o => o.geometry));
    if (!this.object.children.length) for (const a of this.fans) KINDS.forEach((k, i) => {
      const o = new THREE.Mesh(geo[k], this.mats[k]); o.name = 'fountain_' + k; o.userData.kind = k; o.position.set(a.x, a.y, a.z); o.rotation.y = a.side > 0 ? 0 : Math.PI; o.layers.set(0); o.renderOrder = ORDER[k]; o.updateMatrix(); o.matrixAutoUpdate = false;
      o.userData.mirrorFar = 0;                                                  // left out of the mirror image: the water works the fan's reflection out itself (water.js, fanSeen), in the traced pools too
      o.onBeforeRender = r => { if (!this.ready) this.prepare(r); const t = r.getRenderTarget(); this.uniforms.uViewH.value = t ? t.height : r.domElement.height; };
      this.object.add(o);
    }); else { for (const o of this.object.children) o.geometry = geo[o.userData.kind]; old.forEach(g => g.dispose()); }
  }

  // Draws the tiles. Call it once with the renderer while the page loads; otherwise it happens with the first picture.
  prepare(renderer) {
    if (!this.watched) { this.watched = true; renderer.domElement.addEventListener?.('webglcontextrestored', () => { this.ready = false; }); }      // they are lost with the graphics context
    if (!renderer.extensions.has('EXT_color_buffer_float')) { STEAM_SEEN.uSteamFar.value ||= Object.assign(new THREE.DataTexture(new Uint32Array(4), 1, 1, THREE.RGBAIntegerFormat, THREE.UnsignedIntType), { needsUpdate: true }); for (const m of Object.values(this.mats)) if (!m.defines?.FOG_INT) { m.defines = { ...m.defines, FOG_INT: 1 }; m.needsUpdate = true; } }      // some phones: fog_resolve.js, BITS
    this.ready = true; const n = this.q.web, target = (w, h, type, opt = {}) => new THREE.WebGLRenderTarget(w, h, { type, format: THREE.RGBAFormat, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, ...opt });
    const H = THREE.HalfFloatType, B = THREE.UnsignedByteType, plain = { generateMipmaps: false, minFilter: THREE.LinearFilter }, edge = { wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping };
    this.rt?.forEach(t => t.dispose()); const a = target(n, n, H, plain), b = target(n, n, H, plain), web = target(n, n, H), marks = target(n, n, B), crown = target(n, n / 2, B, edge), foam = target(n, n, B), drops = target(n, n, B, edge);
    web.texture.anisotropy = marks.texture.anisotropy = n > 512 ? 8 : 2; foam.texture.anisotropy = 8; this.rt = [web, marks, crown, foam, drops];
    const quad = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)), null), scene = new THREE.Scene(), cam = new THREE.Camera(); quad.frustumCulled = false; scene.add(quad);
    const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear; renderer.autoClear = false;
    const draw = (to, fragmentShader, src, more = {}) => { quad.material = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: FULL, fragmentShader, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false, uniforms: { uSize: { value: new THREE.Vector2(to.width, to.height) }, tSrc: { value: src?.texture ?? null }, ...more } });
      renderer.setRenderTarget(to); renderer.render(scene, cam); quad.material.dispose(); };
    draw(a, WEB_A); draw(b, WEB_B, a, { uSmear: { value: 0.0095 } }); draw(web, WEB_C, b); draw(marks, MARKS); draw(crown, CROWN); draw(foam, FOAM); draw(drops, DROPS);
    renderer.setRenderTarget(rt0); renderer.autoClear = auto; a.dispose(); b.dispose(); quad.geometry.dispose();
    const u = this.uniforms; u.uWeb.value = web.texture; u.uMarks.value = marks.texture; u.uCrown.value = crown.texture; u.uFoam.value = foam.texture; u.uDrops.value = drops.texture;
  }

  update(time) { this.uniforms.uTime.value = time % 512; }
  dispose() { new Set(this.object.children.map(o => o.geometry)).forEach(g => g.dispose()); Object.values(this.mats).forEach(m => m.dispose()); this.rt?.forEach(t => t.dispose()); }
}

// ------------------------------------------------------------------ geometry

// `position` holds the place of each point in the fan at rest: the mirror pass makes a coarser mesh out of it (water.js, simplify). The shader works with aSheet.
function sheetGrid({ nets, shells, across, along }, { drop, r }) {
  const p = [], q = [], ix = [];
  for (const l of nets) for (const s of shells) { const b = p.length / 3, v = FAN.v0 + (FAN.v1 - FAN.v0) * (0.2 + 0.55 * l), e = FAN.e0 + (FAN.e1 - FAN.e0) * l, vy = v * Math.sin(e), T = (vy + Math.sqrt(vy * vy + 2 * G * drop)) / G;
    for (let j = 0; j <= along; j++) for (let i = 0; i <= across; i++) { const u = (i / across * 2 - 1) * 1.04, a = u * FAN.half, t = j / along * T, d = r + v * Math.cos(e) * t; q.push(u, j / along, l, s); p.push(Math.cos(a) * d, vy * t - G / 2 * t * t + s * (0.005 + 0.05 * t), Math.sin(a) * d); }
    for (let i = 0; i < across; i++) for (let j = 0; j < along; j++) { const k = b + j * (across + 1) + i; ix.push(k, k + 1, k + across + 1, k + 1, k + across + 2, k + across + 1); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('aSheet', new THREE.Float32BufferAttribute(q, 4)); g.setIndex(ix); return g;
}
function strandGrid({ strands: n, along }) {
  const p = [], s = [], ix = [], m = along + 4; let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let k = 0; k < n; k++) { const b = p.length / 3, x = (k + 0.15 + 0.7 * rnd()) / n * 2 - 1, u = Math.sign(x) * Math.abs(x) ** 0.85, l = rnd(), w = (0.013 + 0.032 * rnd() ** 2);     // closer together at the sides
    for (let j = 0; j <= m; j++) for (const x of [-1, 1]) { p.push(x, j / m, 0); s.push(u, l, w, k + 1); }
    for (let j = 0; j < m; j++) { const q = b + j * 2; ix.push(q, q + 1, q + 2, q + 1, q + 3, q + 2); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('aSeed', new THREE.Float32BufferAttribute(s, 4)); g.setIndex(ix); return g;
}
// Instanced cards: corners -1..1, or standing on their lower edge (0..1).
function cards(n, stand) {
  const g = new THREE.InstancedBufferGeometry(); g.instanceCount = n; g.setAttribute('position', new THREE.Float32BufferAttribute(stand ? [-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0] : [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
  g.setAttribute('aId', new THREE.InstancedBufferAttribute(Float32Array.from({ length: n }, (_, i) => i + 1), 1)); return g;
}
function foamGrid(na = 40, nr = 40) {
  const p = [], ix = [], A = 1.75;
  for (let j = 0; j <= nr; j++) for (let i = 0; i <= na; i++) p.push((i / na * 2 - 1) * A, 0.5 + 8.6 * j / nr, 0);
  for (let j = 0; j < nr; j++) for (let i = 0; i < na; i++) { const q = j * (na + 1) + i; ix.push(q, q + 1, q + na + 1, q + 1, q + na + 2, q + na + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setIndex(ix); return g;
}
