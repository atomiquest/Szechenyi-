// Steam over the hot pools, lit by the shared light model (lighting.js).
//
// How a frame is made (all passes run at `scale` x screen size):
//   1. march    one ray per pixel through the steam. Each step reads the density and, inside a floodlight's
//               beam, that floodlight's shadow map. The statue, the lamp posts and the fence bars therefore
//               cut dark shafts into the glowing steam: the "hologram".
//   2. resolve  blends the noisy result into the reprojected history.
// The final composite then calls fogUpsample() (FOG_APPLY_GLSL below) at full resolution:
//   colour = colour * fog.a + fog.rgb
import * as THREE from 'three';
import { LIGHT_GLSL, SPOT_N } from './lighting.js';

const GLOBE_N = 12;                 // lamp globes that get an analytic halo each frame
const SEG_N = 12;                   // coarse ray segments used to place the steps
const Y0 = -0.2, Y1 = 12.2;         // the slab that is marched; dense steam ends near 7 m, above is only haze
const T_MAX = 75;
const MAP = { min: [-64, -32], size: [128, 64], dim: [256, 128] };   // plan map, 0.5 m per texel
const LAMP_COLOR = [1.0, 0.70, 0.40];
const LAMP_POWER = 5.2;             // same number as in lighting.js buildLampVolume

// ---------------------------------------------------------------- final composite
/*
  vec4 fogUpsample(sampler2D fogTex, sampler2D fogAux, float sceneDist, vec2 uv)
    fogTex     Fog.texture     rgb = in-scattered light (premultiplied), a = transmittance
    fogAux     Fog.auxTexture  x = distance where most of the light was scattered, y = distance of the surface used
    sceneDist  distance from the eye to the surface in this full-resolution pixel, in metres:
               fogSceneDist(texture(depthTex, uv).x, uv, projectionMatrixInverse)
    uv         0..1 over the screen
  The four nearest fog pixels are weighted by how well their surface distance matches this pixel, so steam does not
  bleed over edges. A thin bar that no fog pixel hit gets the share of steam that lies in front of it.
  Use: vec4 f = fogUpsample(...); col = col * f.a + f.rgb;   then bloom / tone mapping, then +-0.5/255 dither.
*/
export const FOG_APPLY_GLSL = /* glsl */`
#ifndef BATH_FOG_APPLY
#define BATH_FOG_APPLY
float fogSceneDist(float depth, vec2 uv, mat4 projInv){
  vec4 v = projInv * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
  return length(v.xyz / v.w);
}
vec4 fogUpsample(sampler2D fogTex, sampler2D fogAux, float sceneDist, vec2 uv){
  ivec2 size = textureSize(fogTex, 0);
  vec2 p = uv * vec2(size) - 0.5, f = fract(p);
  ivec2 b = ivec2(floor(p));
  vec4 sum = vec4(0.0);
  float wSum = 0.0;
  for (int k = 0; k < 4; k++){
    ivec2 o = ivec2(k & 1, k >> 1), q = clamp(b + o, ivec2(0), size - 1);
    vec4 c = texelFetch(fogTex, q, 0);
    vec2 a = texelFetch(fogAux, q, 0).xy;
    float w = (o.x == 1 ? f.x : 1.0 - f.x) * (o.y == 1 ? f.y : 1.0 - f.y) + 0.004;
    float back = min(a.y, ${T_MAX.toFixed(1)}), d = min(sceneDist, ${T_MAX.toFixed(1)});
    float rel = abs(back - d) / (d + 0.4);
    w /= 0.0006 + rel * rel;
    if (d < back * 0.96){                      // this pixel is in front: keep only the steam before it
      float m = clamp(a.x, 0.05, back * 0.98);
      float share = d < m ? 0.5 * d / m : 0.5 + 0.5 * (d - m) / (back - m);
      float t0 = clamp(c.a, 1e-4, 0.9999), t1 = pow(t0, share);
      c = vec4(c.rgb * (1.0 - t1) / (1.0 - t0), t1);
    }
    sum += c * w; wSum += w;
  }
  return sum / wSum;
}
#endif
`;

// ---------------------------------------------------------------- shaders
const PREC = /* glsl */`
precision highp float; precision highp int;
precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
`;
const VERT = /* glsl */`
in vec3 position; out vec2 vUv;
void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

// Steam density. Everything that shapes the steam is here.
const DENSITY_GLSL = /* glsl */`
uniform sampler2D uMap;        // plan: r = steam source strength, g = column height / 12 m, b = open air, a = fountain mist
uniform sampler3D uNoise;      // RGBA billows
uniform sampler3D uNoiseHi;    // fine shreds
uniform vec4 uNoiseMean, uNoiseGain;   // brings any noise set to mean 0, deviation 1
uniform vec2 uHiNorm;
uniform vec4 uSteam;           // density, height, turbulence, waterY
uniform vec4 uFlow;            // xz: lean (metres downwind per metre up), y: risen metres, w: evolution time
uniform vec2 uMix;             // amount of veil, amount of wisps
uniform vec2 uDrift;           // slow drift of the whole pattern

vec2 mapUv(vec2 xz){ return (xz - vec2(${MAP.min.map(v => v.toFixed(1))})) / vec2(${MAP.size.map(v => v.toFixed(1))}); }


// Where in the noise a point of steam came from: sheared by the wind, risen from the water, curled by a
// divergence-free flow (ABC flow), which turns round blobs into hooks and ribbons.
vec3 steamCoord(vec3 p, float h){
  vec3 q = vec3(p.x - uFlow.x * h - uDrift.x, h - uFlow.y, p.z - uFlow.z * h - uDrift.y);
  float amp = uSteam.z * (0.35 + 0.30 * min(h, 5.0));
  vec3 a = q.yzx * vec3(0.62, 0.83, 0.83) + vec3(0.0, 1.7, 3.1) + uFlow.w * 0.21;
  vec3 b = q.zxy * vec3(0.83, 0.83, 0.62) + vec3(2.3, 0.4, 5.0) - uFlow.w * 0.17;
  q += amp * 0.62 * (sin(a) + cos(b));
  a = q.zxy * vec3(2.1, 2.1, 1.5) + uFlow.w * 0.43; b = q.yzx * vec3(1.5, 2.1, 2.1) - uFlow.w * 0.37;
  q += amp * 0.17 * (sin(a) + cos(b));
  // columns are taller than wide; the rotation hides the tiling
  return vec3(q.x * 0.0831 + q.z * 0.0402, q.y * 0.040, q.z * 0.0831 - q.x * 0.0402);
}

// sigma_t in 1/m. fine: 0..1, how much of the high-frequency erosion to apply (0 skips the fetch).
// nq: returns the noise coordinate for the self-shadow tap. body: density of the billows alone.
float steamDensity(vec3 p, float fine, out vec3 nq, out float body){
  nq = vec3(0.0); body = 0.0;
  float h = p.y - uSteam.w;
  vec2 src = p.xz - uFlow.xz * clamp(h, 0.0, 7.0);                   // the foot point: this steam left the water there
  vec4 m = textureLod(uMap, mapUv(src), clamp(h * 0.55, 0.0, 3.2));  // blurrier with height: plumes spread
  float open = m.b;
  if (open < 0.01) return 0.0;
  float haze = 0.0020 * exp(-max(p.y, 0.0) / 7.0) * (1.0 - smoothstep(9.0, 12.0, p.y));
  float mist = 0.0;
  if (h > -0.05 && m.r + m.a > 0.004){
    float H = m.g * 12.0 * uSteam.y, u = h / max(H, 0.5);
    if (u < 1.0){
      nq = steamCoord(p, h);
      vec4 n = (textureLod(uNoise, nq, 0.0) - uNoiseMean) * uNoiseGain;   // r billows, g b smaller puffs, a torn threads
      float hf = 0.0;
      if (fine > 0.01) hf = (textureLod(uNoiseHi, nq * vec3(5.3, 9.1, 5.3) + vec3(0.0, -uFlow.w * 0.035, 0.0), 0.0).r - uHiNorm.x) * uHiNorm.y * fine;
      // Plumes stand where the water steams most. The pattern depends on the foot point only, so a plume keeps
      // its place, leans with the wind and leaves a clear gap beside it.
      vec2 f = src + 1.3 * vec2(sin(src.y * 0.47 + uFlow.w * 0.09), sin(src.x * 0.41 - uFlow.w * 0.07));
      float plume = 0.75 * sin(f.x * 0.35 + 1.0) * sin(f.y * 0.31 + 0.7) + 0.80 * sin(f.x * 0.97 + 0.4) * sin(f.y * 0.88 - 0.9);
      float v = 0.72 * n.r + 0.28 * n.g + 0.95 * plume + (0.20 * n.b + 0.30 * hf) * uSteam.z * (0.5 + u);
      // The threshold rises with height: wide plumes low down, thin ones above, rags at the top.
      float th = mix(-0.50, 1.60, pow(max(u, 0.0), 0.62));
      float wisp = smoothstep(th, th + 1.35, v);
      float thread = smoothstep(-0.8, 1.6, n.a + 0.45 * hf);             // torn, sheet-like inside
      wisp *= mix(0.42, 1.25, thread * thread) * mix(1.0, 0.75, u);
      body = 0.40 * wisp * exp(-h / (4.6 * uSteam.y)) * (1.0 - u) * smoothstep(-0.05, 0.3, h);
      float skin = 0.17 * exp(-h / 0.38) * smoothstep(-0.9, 1.5, v - 0.3 * n.a);   // low creeping layer, also torn
      // a thin continuous veil between the wisps: shafts and shadows draw their lines in it
      float veil = 0.021 * exp(-h / (8.0 * uSteam.y)) * (1.0 - u * u * u) * (0.4 + 0.6 * smoothstep(-1.6, 1.6, v));
      mist = ((body + skin) * uMix.y + veil * uMix.x) * m.r;
      body *= m.r * uMix.y;
      mist += m.a * 0.50 * exp(-h / 0.95) * smoothstep(-1.2, 1.4, 0.6 * n.r + 0.8 * hf);
    }
  }
  return (mist + haze) * open * uSteam.x;
}
`;

const MARCH = PREC + LIGHT_GLSL + DENSITY_GLSL + /* glsl */`
in vec2 vUv;
layout(location = 0) out vec4 outFog;
layout(location = 1) out vec4 outAux;
uniform sampler2D tDepth, uBlue;
uniform mat4 uProjInv, uCamWorld;
uniform vec3 uEye;
uniform vec2 uSize, uSubpixel;
uniform float uJitter, uInk, uDeep, uAureole;
uniform vec3 uSkyAmb;
uniform int uSteps;
uniform vec3 uPhase;           // g, forward weight, floor
uniform vec4 uGain;            // beam, lamp, shadow lift, self-shadow
uniform float uFogGain[${SPOT_N}];     // floodlight brightness in the steam only
uniform vec4 uGlobe[${GLOBE_N}];   // nearest lamp globes: xyz, weight
const vec3 LAMP = vec3(${LAMP_COLOR.map(c => (c * LAMP_POWER).toFixed(3))});

// Henyey-Greenstein, scaled so that isotropic = 1
float hg(float c, float g){ float g2 = g * g; return (1.0 - g2) / pow(max(1.0 + g2 - 2.0 * g * c, 1e-3), 1.5); }

// Part [r.x, r.y] of the ray inside floodlight i's cone. Empty when r.x >= r.y.
vec2 coneRange(int i, vec3 v, float tA, float tB){
  vec3 D = uSpotDir[i], co = uEye - uSpotPos[i];
  float R = uSpotCone[i].z, vc = dot(v, co), cc = dot(co, co), disc = vc * vc - cc + R * R;
  if (disc <= 0.0) return vec2(1.0, 0.0);
  disc = sqrt(disc);
  tA = max(tA, -vc - disc); tB = min(tB, -vc + disc);
  float c2 = uSpotCone[i].x * uSpotCone[i].x, vd = dot(v, D), cd = dot(co, D);
  float a = vd * vd - c2, b = vd * cd - vc * c2, c = cd * cd - cc * c2, q = b * b - a * c;
  if (abs(a) < 1e-5) return vec2(tA, tB);
  if (q <= 0.0) return a > 0.0 ? vec2(tA, tB) : vec2(1.0, 0.0);
  q = sqrt(q);
  float t0 = (-b - q) / a, t1 = (-b + q) / a;
  if (a < 0.0){                                   // crosses the cone: inside between the roots (t1 < t0 here)
    if (cd + 0.5 * (t0 + t1) * vd <= 0.0) return vec2(1.0, 0.0);   // behind the lamp
    return vec2(max(tA, t1), min(tB, t0));
  }
  return vd > 0.0 ? vec2(max(tA, t1), tB) : vec2(tA, min(tB, t0));
}

void main(){
  // Surface distance. Neighbouring pixels alternate between the nearest and the farthest surface of their
  // footprint, so the upsampler finds a match on both sides of every edge.
  vec2 e = 0.25 / uSize;
  vec4 dz = vec4(textureLod(tDepth, vUv + vec2(-e.x, -e.y), 0.0).x, textureLod(tDepth, vUv + vec2(e.x, -e.y), 0.0).x,
                 textureLod(tDepth, vUv + vec2(-e.x, e.y), 0.0).x, textureLod(tDepth, vUv + e, 0.0).x);
  ivec2 px = ivec2(gl_FragCoord.xy);
  vec2 mm = vec2(min(min(dz.x, dz.y), min(dz.z, dz.w)), max(max(dz.x, dz.y), max(dz.z, dz.w)));
  float depth = ((px.x + px.y) & 1) == 0 ? mm.x : mm.y;
  vec2 ndc = vUv * 2.0 - 1.0;
  vec4 vs = uProjInv * vec4(ndc, depth * 2.0 - 1.0, 1.0);
  float sceneDist = length(vs.xyz / vs.w);
  vec4 vj = uProjInv * vec4(ndc + uSubpixel * 2.0 / uSize, 1.0, 1.0);   // sub-pixel ray jitter: antialiased shafts
  vec3 v = normalize(mat3(uCamWorld) * (vj.xyz / vj.w));

  float tA = 0.0, tB = min(sceneDist, ${T_MAX.toFixed(1)});
  float iy = 1.0 / (abs(v.y) < 1e-5 ? 1e-5 : v.y), sa = (${Y0.toFixed(2)} - uEye.y) * iy, sb = (${Y1.toFixed(2)} - uEye.y) * iy;
  tA = max(tA, min(sa, sb)); tB = min(tB, max(sa, sb));
  outFog = vec4(0.0, 0.0, 0.0, 1.0); outAux = vec4(min(sceneDist, 25.0), sceneDist, 0.0, 0.0);
  if (tB <= tA + 0.02) return;

  // Which beams does this ray cross, and where?
  int id[${SPOT_N}]; vec2 rg[${SPOT_N}]; float ph[${SPOT_N}];
  int nB = 0;
  for (int i = 0; i < ${SPOT_N}; i++){
    if (uSpotCol[i].g <= 0.0) continue;
    vec2 r = coneRange(i, v, tA, tB);
    if (r.y > r.x + 0.01){ id[nB] = i; rg[nB] = r; nB++; }
  }

  // Place the steps: short near the eye, and more of them where there is steam or a beam.
  float edge[${SEG_N + 1}], cdf[${SEG_N + 1}], tSeg[${SEG_N + 1}];
  edge[0] = tA; cdf[0] = 0.0;
  float span = tB - tA;
  for (int j = 0; j < ${SEG_N}; j++){
    float s1 = float(j + 1) / ${SEG_N}.0;
    float b = tA + span * (0.30 * s1 + 0.70 * s1 * s1), a = edge[j], mid = 0.5 * (a + b);
    vec3 p = uEye + v * mid;
    float h = p.y - uSteam.w;
    vec2 m = textureLod(uMap, mapUv(p.xz - uFlow.xz * max(h, 0.0)), 2.0).rg;
    float w = 0.22 + 1.7 * m.r * (1.0 - smoothstep(0.35, 1.0, h / max(m.g * 12.0 * uSteam.y, 0.5)));
    for (int k = 0; k < nB; k++) if (rg[k].x < b && rg[k].y > a) w += 0.45;
    edge[j + 1] = b; cdf[j + 1] = cdf[j] + w * sqrt(b - a);
    tSeg[j + 1] = 1.0;
  }
  tSeg[0] = 1.0;

  int n = min(uSteps, int(span / 0.10) + 5);
  float total = cdf[${SEG_N}], jit = fract(texelFetch(uBlue, px & 127, 0).r + uJitter);
  float T = 1.0, Tl = 1.0, tPrev = tA, repSum = 0.0, repW = 1e-6;
  vec3 S = vec3(0.0);
  int seg = 0;
  for (int i = 0; i < n; i++){
    float c = total * float(i + 1) / float(n);
    for (int k = 0; k < ${SEG_N}; k++){ if (seg < ${SEG_N - 1} && c > cdf[seg + 1]){ seg++; tSeg[seg] = Tl; } else break; }
    float tNext = i == n - 1 ? tB : mix(edge[seg], edge[seg + 1], (c - cdf[seg]) / (cdf[seg + 1] - cdf[seg]));
    float dt = tNext - tPrev, t = tPrev + dt * jit;
    tPrev = tNext;
    vec3 p = uEye + v * t, nq;
    float body, sig = steamDensity(p, 1.0 - smoothstep(22.0, 40.0, t), nq, body) * smoothstep(0.15, 1.6, t);
    if (sig < 1e-5) continue;

    // lamps, windows and glowing water: soft, from everywhere. The knee leaves the bright cores to the halos below.
    vec3 li = lampLight(p);
    li *= uGain.y / (1.0 + 0.55 * li.r) * sig / (sig + 0.004);   // clear air shows beams, not lamp glow: the night stays black
    vec3 L = li + uSkyAmb;                           // unlit steam takes the blue of the sky
    float glint = 1.0 + 1.6 * 0.004 / (sig + 0.004);    // frozen droplets in the clear air pick out the beams between the pools

    float form = -1.0, lit = 0.0, dark = 0.0;
    for (int k = 0; k < nB; k++){
      if (t < rg[k].x || t > rg[k].y) continue;
      int q = id[k];
      vec3 l; float ds, at = spotAtten(q, p, l, ds);
      if (at < 2e-5) continue;
      float sh = spotShadow(q, p, 0.00003);
      if (form < 0.0){                            // self-shadow: how much steam lies towards the light?
        form = 1.0;
        if (body > 0.012 && t < 45.0){
          vec3 lq = vec3(l.x * 0.0831 + l.z * 0.0402, l.y * 0.040, l.z * 0.0831 - l.x * 0.0402);
          float d1 = (textureLod(uNoise, nq + lq * 0.8, 0.0).r - uNoiseMean.r) * uNoiseGain.r;
          form = exp(-uGain.w * (2.2 * sig + 0.55 * smoothstep(-0.6, 1.8, d1)));
          form = 0.18 + 1.15 * form;
        }
      }
      float c0 = dot(l, v);
      float phase = uPhase.y * hg(c0, uPhase.x) + (1.0 - uPhase.y - uPhase.z) * hg(c0, -0.35) + uPhase.z;
      // Close to the lens the inverse square would burn out into a ball and hide the shafts, so the steam sees a
      // softer source and gets that energy back at 6-25 m, where the shadows hang.
      float d2 = ds * ds;
      vec3 E = uSpotCol[q] * (at * uFogGain[q] * uGain.x * glint * (d2 + 2.5) / (d2 + 18.0) * (1.0 + 0.07 * min(ds, 22.0)));
      // light bounced around inside the steam fills the shadows a little, cold and without direction
      float lum = dot(E, vec3(0.3, 0.6, 0.1));
      vec3 X = mix(E, vec3(dot(E, vec3(0.3, 0.6, 0.1))) * vec3(1.10, 1.0, 0.78), 0.22) * phase;   // repeated bounces wash the colour out
      X /= 1.0 + 0.42 * max(X.r, max(X.g, X.b));       // never white: detail and shadows survive next to a floodlight
      // Big droplets scatter only a few degrees off the beam: the round yellow glow about a lamp seen through steam.
      // Being part of the march it takes the shape of the billows, and whatever stands before the lamp cuts into it.
      float off = 1.0 - c0, em = max(E.r, max(E.g, E.b));
      if (off < 0.12) X += E * E / (em * (em + 0.6)) * uAureole * (exp(-off * 260.0) + 0.16 * exp(-off * 55.0));
      L += X * (sh * form) + lum * uGain.z * vec3(0.55, 0.75, 1.0);
      float px_ = dot(X, vec3(0.3, 0.6, 0.1)); lit += px_ * sh; dark += px_ * (1.0 - sh);
    }

    // Moderate exaggeration: a shadow also dims the fill of the other lamps and the sky, so it reads as a dark body.
    float shade = dark / (lit + dark + 0.12);
    L *= 1.0 - uDeep * shade;
    float tr = exp(-sig * dt), a = Tl * (1.0 - tr);   // energy-conserving slice (Hillaire 2015), albedo 1
    S += L * a;
    float rw = a * (0.02 + dot(L, vec3(0.3, 0.6, 0.1)));
    repSum += rw * t; repW += rw;
    T *= tr;
    // Shadowed steam also holds back the glow behind it, more than its density alone would: this is what lets a
    // shaft read as a dark body from the side. It acts on the glow only, never on the surfaces behind (T).
    Tl *= tr * exp(-sig * dt * uInk * shade);
    if (T < 0.012){ T = 0.0; break; }
  }
  for (int j = seg + 1; j <= ${SEG_N}; j++) tSeg[j] = Tl;

  // Halo of each near lamp globe: closed form of the inverse-square light along the ray.
  for (int g = 0; g < ${GLOBE_N}; g++){
    if (uGlobe[g].w <= 0.0) continue;
    vec3 o = uGlobe[g].xyz - uEye;
    float tc = dot(o, v), h2 = max(dot(o, o) - tc * tc, 0.0);
    if (h2 > 12.0 || tc < -2.0) continue;
    float r = sqrt(h2 + 0.035), at = (atan((tB - tc) / r) - atan((tA - tc) / r)) / r;
    float tq = clamp(tc, tA, tB);
    vec3 nq; float body, sig = steamDensity(uEye + v * tq, 0.0, nq, body);
    float tr = Tl;
    for (int j = 0; j < ${SEG_N}; j++) if (tq >= edge[j] && tq < edge[j + 1]) tr = mix(tSeg[j], tSeg[j + 1], (tq - edge[j]) / (edge[j + 1] - edge[j]));
    float fade = 1.0 - smoothstep(4.0, 12.0, h2);
    S += LAMP * (uGlobe[g].w * uGain.y * tr * at * fade * (1.0 - exp(-(sig + 0.004) * 1.6)) / 1.6);
  }
  outFog = vec4(S, T);
  // Anything not finite would live on in the history. Tested on the bits, because fast maths may drop an ordinary NaN test.
  if (any(greaterThan(floatBitsToUint(outFog) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))){ outFog = vec4(0.0, 0.0, 0.0, 1.0); return; }
  outAux = vec4(repW > 2e-6 ? repSum / repW : min(sceneDist, 25.0), sceneDist, 0.0, 0.0);
}
`;

const RESOLVE = PREC + /* glsl */`
in vec2 vUv;
layout(location = 0) out vec4 outFog;
layout(location = 1) out vec4 outAux;     // x scatter distance, y surface distance, z frames accumulated
uniform sampler2D tCur, tCurAux, tHist, tHistAux;
uniform mat4 uProjInv, uCamWorld, uPrevViewProj;
uniform vec3 uEye, uPrevEye;
uniform vec2 uSize;
uniform float uHistory;                    // 0 = no history this frame
// compress highlights while averaging, so single bright samples do not flicker
vec4 enc(vec4 c){ return vec4(c.rgb / (1.0 + max(c.r, max(c.g, c.b))), c.a); }
vec4 dec(vec4 c){ return vec4(c.rgb / max(1.0 - max(c.r, max(c.g, c.b)), 0.004), c.a); }
void main(){
  ivec2 px = ivec2(gl_FragCoord.xy), lim = ivec2(uSize) - 1;
  vec4 cur = enc(texelFetch(tCur, px, 0));
  vec4 aux = texelFetch(tCurAux, px, 0);
  vec4 m1 = vec4(0.0), m2 = vec4(0.0); float w = 0.0, rs = 0.0, rw = 0.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++){
    ivec2 q = clamp(px + ivec2(x, y), ivec2(0), lim);
    vec4 c = enc(texelFetch(tCur, q, 0)); vec2 a = texelFetch(tCurAux, q, 0).xy;
    float same = abs(min(a.y, 75.0) - min(aux.y, 75.0)) < 0.12 * aux.y + 0.3 ? 1.0 : 0.12;
    m1 += c * same; m2 += c * c * same; w += same;
    float k = same * (1.02 - c.a); rs += a.x * k; rw += k;
  }
  m1 /= w; vec4 sd = sqrt(max(m2 / w - m1 * m1, 0.0));
  float rep = rs / rw;
  outAux = vec4(rep, aux.y, 1.0, 0.0);
  outFog = dec(mix(cur, m1, 0.8));          // no history: a small blur hides the noise of a single frame
  if (uHistory <= 0.0) return;

  vec4 vp = uProjInv * vec4(vUv * 2.0 - 1.0, 1.0, 1.0);
  vec3 v = normalize(mat3(uCamWorld) * (vp.xyz / vp.w));
  vec4 pc = uPrevViewProj * vec4(uEye + v * rep, 1.0);
  if (pc.w <= 0.0) return;
  vec2 uv = pc.xy / pc.w * 0.5 + 0.5;
  if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return;
  float pastDist = min(length(uEye + v * min(aux.y, 75.0) - uPrevEye), 75.0);
  vec2 g = uv * uSize - 0.5, f = fract(g); ivec2 b = ivec2(floor(g));
  if (all(lessThan(abs(g - vec2(px)), vec2(0.02)))){ b = px; f = vec2(0.0); }   // standing still: exact texel, no blur
  vec4 h = vec4(0.0); float hw = 0.0, hn = 0.0;
  for (int k = 0; k < 4; k++){
    ivec2 o = ivec2(k & 1, k >> 1), q = clamp(b + o, ivec2(0), lim);
    float bw = (o.x == 1 ? f.x : 1.0 - f.x) * (o.y == 1 ? f.y : 1.0 - f.y);
    if (bw < 0.001) continue;
    vec4 a = texelFetch(tHistAux, q, 0);
    float rel = abs(min(a.y, 75.0) - pastDist) / (pastDist + 0.5);
    bw *= 1.0 / (1.0 + 400.0 * rel * rel);
    h += enc(texelFetch(tHist, q, 0)) * bw; hn += a.z * bw; hw += bw;
  }
  if (hw < 0.02) return;                    // newly uncovered: start again
  h /= hw; hn /= hw;
  float motion = clamp(length(g - vec2(px)) * 0.6, 0.0, 1.0);
  vec4 r = sd * mix(3.2, 1.35, motion) + 0.0015;
  h = clamp(h, m1 - r, m1 + r);
  float keep = min(hn / (hn + 1.0), uHistory);
  cur = mix(cur, m1, 0.8 * (1.0 - smoothstep(1.0, 8.0, hn)));
  outFog = dec(mix(cur, h, keep));
  outAux.z = min(hn + 1.0, 64.0);
}
`;

// ---------------------------------------------------------------- the pass
export class Fog {
  constructor(renderer, lighting, layout, { noise3d, noiseHi, blueNoise } = {}) {
    this.lighting = lighting; this.layout = layout;
    this.params = {
      density: 1,        // overall steam amount
      veil: 1,           // smooth thin steam between the wisps; it is what makes shafts and shadows readable
      wisps: 1,          // billows and columns
      height: 1,         // stretches the columns, 1 = rags reach about 6.5 m over the thermal pool
      turbulence: 1,     // curl of the wisps and roughness of their edges
      anisotropy: 0.62,  // how strongly beams glow when you look towards the floodlight
      contrast: 1,       // lit / shadowed steam; higher = blacker shafts and more form in the billows
      beamGain: 1,       // floodlights in steam
      aureole: 1,        // round glow about a floodlight that shines through steam
      sky: [0.020, 0.045, 0.13],   // light of the evening sky on the steam
      lampGain: 1,       // lamps, windows and glowing water in steam
    };
    this.rise = 0.62;    // m/s
    this.spotGain = layout.spots.map(s => (s.fog ?? 1) * (s.id.startsWith('roof') ? 0.22 : s.id.startsWith('wing') ? 0.4 : 2.4));   // per floodlight, steam only
    const hi = noiseHi || fallbackHi(), lo = noise3d || fallbackNoise();
    const blue = blueNoise || fallbackBlue();
    const s4 = channelStats(lo, 4), s1 = channelStats(hi, 1);
    const L = lighting.uniforms, v2 = () => new THREE.Vector2(), v3 = () => new THREE.Vector3(), v4 = (...a) => new THREE.Vector4(...a), m4 = () => new THREE.Matrix4();
    const shared = { uProjInv: { value: m4() }, uCamWorld: { value: m4() }, uEye: { value: v3() }, uSize: { value: v2() } };
    this.march = pass(MARCH, {
      ...L, ...shared,
      tDepth: { value: null }, uBlue: { value: blue }, uMap: { value: buildPlanMap(layout) }, uNoise: { value: lo }, uNoiseHi: { value: hi },
      uNoiseMean: { value: v4(...s4.mean) }, uNoiseGain: { value: v4(...s4.gain) }, uHiNorm: { value: new THREE.Vector2(s1.mean[0], s1.gain[0]) },
      uSteam: { value: v4(1, 1, 1, layout.water_y) }, uFlow: { value: v4() }, uDrift: { value: v2() }, uMix: { value: v2() },
      uSubpixel: { value: v2() }, uJitter: { value: 0 }, uInk: { value: 0 }, uAureole: { value: 0 }, uDeep: { value: 0 }, uSkyAmb: { value: v3() }, uSteps: { value: 40 }, uPhase: { value: v3() }, uGain: { value: v4() },
      uFogGain: { value: this.spotGain },
      uGlobe: { value: Array.from({ length: GLOBE_N }, () => v4()) },
    });
    this.resolve = pass(RESOLVE, {
      ...shared, tCur: { value: null }, tCurAux: { value: null }, tHist: { value: null }, tHistAux: { value: null },
      uPrevViewProj: { value: m4() }, uPrevEye: { value: v3() }, uHistory: { value: 0 },
    });
    this.scene = new THREE.Scene(); this.cam = new THREE.Camera();
    const tri = new THREE.BufferGeometry();
    tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.mesh = new THREE.Mesh(tri, this.march); this.mesh.frustumCulled = false; this.scene.add(this.mesh);

    const target = () => {
      const t = new THREE.WebGLRenderTarget(4, 4, { count: 2, type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
      t.textures[1].minFilter = t.textures[1].magFilter = THREE.NearestFilter; return t;
    };
    this.raw = target(); this.hist = [target(), target()]; this.cur = 0;
    this.globes = [];
    for (const [x, z, r] of layout.lamps) for (const s of [-1, 1])
      this.globes.push(new THREE.Vector3(x + Math.cos(r) * s * layout.lamp_globe_dx, layout.lamp_globe_y, z - Math.sin(r) * s * layout.lamp_globe_dx));
    this.globeOrder = this.globes.map((g, i) => ({ g, s: 0 }));
    this.lean = v2(); this.drift = v2(); this.risen = 0; this.evolve = 0; this.frame = 0; this.fresh = true;
    this.viewProj = m4(); this.w = 4; this.h = 4;
    this.setQuality({ scale: 0.5, steps: 40, history: 0.92 });
  }

  // scale: fraction of the screen size, steps: 20..72 per ray, history: 0 = off .. 0.95
  setQuality({ scale = this.scale, steps = this.march.uniforms.uSteps.value, history = this.history } = {}) {
    this.scale = scale; this.history = history; this.march.uniforms.uSteps.value = Math.round(steps);
    this.setSize(this.w, this.h);
  }

  setSize(w, h) {
    this.w = w; this.h = h;
    const x = Math.max(2, Math.ceil(w * this.scale)), y = Math.max(2, Math.ceil(h * this.scale));
    if (x === this.raw.width && y === this.raw.height) return;
    for (const t of [this.raw, ...this.hist]) t.setSize(x, y);
    this.march.uniforms.uSize.value.set(x, y);
    this.fresh = true;
  }

  get texture() { return this.hist[this.cur].textures[0]; }      // rgb in-scattered light, a transmittance
  get auxTexture() { return this.hist[this.cur].textures[1]; }   // for fogUpsample()

  reset() { this.fresh = true; }

  render(renderer, { depthTexture, camera, time = 0, dt = 1 / 60, density = 1, wind } = {}) {
    const m = this.march.uniforms, r = this.resolve.uniforms, P = this.params;
    dt = Math.min(Math.max(dt, 0), 0.1);
    // The flow is integrated here, so gusts change the lean and speed without making the pattern jump.
    const wx = wind ? (wind.x ?? wind[0] ?? 0) : 0.28, wz = wind ? (wind.z ?? (wind.isVector2 ? wind.y : wind[wind.length - 1]) ?? 0) : 0.12;
    if (!this.started) { this.started = true; this.lean.set(wx / this.rise, wz / this.rise); this.risen = time * this.rise; this.evolve = time; }
    const k = 1 - Math.exp(-dt / 2.5);
    this.lean.x += (wx / this.rise - this.lean.x) * k; this.lean.y += (wz / this.rise - this.lean.y) * k;
    this.risen += this.rise * dt; this.evolve += dt;
    this.drift.x += wx * 0.35 * dt; this.drift.y += wz * 0.35 * dt;

    m.uSteam.value.set(density * P.density, P.height, P.turbulence, this.layout.water_y);
    m.uFlow.value.set(this.lean.x, this.risen, this.lean.y, this.evolve); m.uDrift.value.copy(this.drift);
    m.uAureole.value = 24 * P.aureole; m.uSkyAmb.value.fromArray(P.sky);
    m.uInk.value = 4 * P.contrast; m.uDeep.value = Math.min(0.7 * P.contrast, 0.95);
    m.uMix.value.set(P.veil, P.wisps);
    m.uPhase.value.set(Math.min(P.anisotropy, 0.9), 0.50, 0.32);
    m.uGain.value.set(P.beamGain * 1.3, P.lampGain * 0.12, 0.018 / Math.max(P.contrast, 0.1), 1.3 * P.contrast);
    m.tDepth.value = depthTexture;
    camera.updateMatrixWorld();
    m.uProjInv.value.copy(camera.projectionMatrixInverse); m.uCamWorld.value.copy(camera.matrixWorld);
    m.uEye.value.setFromMatrixPosition(camera.matrixWorld);
    this.frame = (this.frame + 1) % 4096;
    m.uJitter.value = (this.frame * 0.61803398875) % 1;
    m.uSubpixel.value.set((this.frame * 0.75487766625) % 1 - 0.5, (this.frame * 0.56984029099) % 1 - 0.5).multiplyScalar(this.history > 0 ? 0.8 : 0);
    this.pickGlobes(camera, m.uEye.value, m.uGlobe.value);

    const prev = renderer.getRenderTarget(), auto = renderer.autoClear;
    renderer.autoClear = false;
    this.mesh.material = this.march;
    renderer.setRenderTarget(this.raw); renderer.render(this.scene, this.cam);

    const from = this.hist[this.cur], to = this.hist[this.cur ^ 1];
    r.tCur.value = this.raw.textures[0]; r.tCurAux.value = this.raw.textures[1];
    r.tHist.value = from.textures[0]; r.tHistAux.value = from.textures[1];
    r.uPrevViewProj.value.copy(this.viewProj); r.uHistory.value = this.fresh ? 0 : this.history;
    this.mesh.material = this.resolve;
    renderer.setRenderTarget(to); renderer.render(this.scene, this.cam);
    this.cur ^= 1; this.fresh = false;
    this.viewProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    r.uPrevEye.value.copy(m.uEye.value);
    renderer.setRenderTarget(prev); renderer.autoClear = auto;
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

  dispose() { for (const t of [this.raw, ...this.hist]) t.dispose(); this.march.dispose(); this.resolve.dispose(); this.mesh.geometry.dispose(); }
}

function pass(fragmentShader, uniforms) {
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false });
}

// ---------------------------------------------------------------- plan map: where steam is born
function buildPlanMap(L) {
  const [W, H] = MAP.dim, d = new Uint8Array(W * H * 4), ss = THREE.MathUtils.smoothstep;
  // strength and column height by water temperature: 37 C steams hardest
  const pools = Object.values(L.pools).map(p => {
    const k = THREE.MathUtils.clamp((p.temp - 22) / 15, 0, 1);
    return { p, str: Math.pow(k, 0.95), top: THREE.MathUtils.lerp(2.4, 10, Math.pow(k, 0.8)) };
  });
  const sdf = (p, x, z) => {
    if (p.type === 'half') return Math.max(Math.hypot(x - p.cx, z - p.cz) - p.r, -(x - p.cx) * p.side);
    const dx = Math.max(p.x0 - x, x - p.x1), dz = Math.max(p.z0 - z, z - p.z1);
    return Math.hypot(Math.max(dx, 0), Math.max(dz, 0)) + Math.min(Math.max(dx, dz), 0);
  };
  // fountains: the pool statues pour into their half pools, the Venus group into the swim pool
  const spray = [];
  for (const s of L.statues) spray.push(s.node.startsWith('statue') ? [s.x + Math.sign(s.x) * 2.6, s.z, 1.7, 1] : [s.x, s.z + 2.3, 1.4, 0.75]);
  const C = L.court;
  for (let j = 0, o = 0; j < H; j++) for (let i = 0; i < W; i++, o += 4) {
    const x = MAP.min[0] + (i + 0.5) / W * MAP.size[0], z = MAP.min[1] + (j + 0.5) / H * MAP.size[1];
    let src = 0, ws = 1e-6, hs = 0;
    for (const q of pools) {
      const s = sdf(q.p, x, z), w = Math.exp(-Math.max(s, 0) / 1.5) + 1e-5;
      // some of it always drifts over the rim
      src = Math.max(src, q.str * (0.72 * (1 - ss(s, -1.0, 1.1)) + 0.28 * (1 - ss(s, -1.0, 5))));
      ws += w; hs += w * q.top;
    }
    let mist = 0;
    for (const [sx, sz, r, k] of spray) mist += k * Math.exp(-((x - sx) ** 2 + (z - sz) ** 2) / (r * r));
    const ax = Math.abs(x) - C.cx;
    let out = ax > 0 ? Math.hypot(ax, z - C.cz) - C.R : Math.max(z - C.z_francsek, C.z_czigler - z);
    out = Math.max(out, 15.5 - Math.hypot(x, z + 30));             // the apse is a building, not air
    d[o] = 255 * src; d[o + 1] = 255 * Math.min(hs / ws / 12, 1); d[o + 2] = 255 * (1 - ss(out, -0.6, 0.4)); d[o + 3] = 255 * Math.min(mist, 1);
  }
  const t = new THREE.DataTexture(d, W, H, THREE.RGBAFormat);
  t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.needsUpdate = true;
  return t;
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

function hash(x, y, z, s) {
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647) ^ Math.imul(s, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245); h ^= h >>> 16; h = Math.imul(h, 2654435761); return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
}
// Tileable value noise with quintic interpolation, period = cells.
function valueNoise(N, cells, seed) {
  const g = new Float32Array(cells ** 3), out = new Float32Array(N ** 3), ix = new Int32Array(N), f = new Float32Array(N);
  for (let z = 0, o = 0; z < cells; z++) for (let y = 0; y < cells; y++) for (let x = 0; x < cells; x++) g[o++] = hash(x, y, z, seed);
  for (let i = 0; i < N; i++) { const p = i / N * cells, t = p - Math.floor(p); ix[i] = Math.floor(p) % cells; f[i] = t * t * t * (t * (t * 6 - 15) + 10); }
  const at = (x, y, z) => g[(z % cells) * cells * cells + (y % cells) * cells + (x % cells)];
  for (let z = 0, o = 0; z < N; z++) for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const X = ix[x], Y = ix[y], Z = ix[z], a = f[x], b = f[y], c = f[z], l = (p, q, t) => p + (q - p) * t;
    out[o++] = l(l(l(at(X, Y, Z), at(X + 1, Y, Z), a), l(at(X, Y + 1, Z), at(X + 1, Y + 1, Z), a), b),
      l(l(at(X, Y, Z + 1), at(X + 1, Y, Z + 1), a), l(at(X, Y + 1, Z + 1), at(X + 1, Y + 1, Z + 1), a), b), c);
  }
  return out;
}
// Tileable inverted cellular noise: round puffs.
function puffNoise(N, cells, seed) {
  const pts = [], out = new Float32Array(N ** 3);
  for (let z = 0; z < cells; z++) for (let y = 0; y < cells; y++) for (let x = 0; x < cells; x++) pts.push(x + hash(x, y, z, seed), y + hash(x, y, z, seed + 1), z + hash(x, y, z, seed + 2));
  for (let z = 0, o = 0; z < N; z++) for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const px = x / N * cells, py = y / N * cells, pz = z / N * cells, cx = Math.floor(px), cy = Math.floor(py), cz = Math.floor(pz);
    let best = 9;
    for (let k = -1; k <= 1; k++) for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
      const X = (cx + i + cells) % cells, Y = (cy + j + cells) % cells, Z = (cz + k + cells) % cells, q = (Z * cells * cells + Y * cells + X) * 3;
      const dx = pts[q] - X + cx + i - px, dy = pts[q + 1] - Y + cy + j - py, dz = pts[q + 2] - Z + cz + k - pz, d = dx * dx + dy * dy + dz * dz;
      if (d < best) best = d;
    }
    out[o++] = Math.max(0, 1 - Math.sqrt(best));
  }
  return out;
}
function volume(data, N, format) {
  const t = new THREE.Data3DTexture(data, N, N, N);
  t.format = format; t.type = THREE.UnsignedByteType; t.minFilter = t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
}
function fallbackNoise() {
  const N = 64, a = valueNoise(N, 4, 1), a2 = valueNoise(N, 8, 2), a3 = valueNoise(N, 16, 3), w = puffNoise(N, 5, 4), w2 = puffNoise(N, 10, 9), v = valueNoise(N, 6, 15), v2 = valueNoise(N, 13, 16);
  const d = new Uint8Array(N ** 3 * 4);
  for (let i = 0; i < N ** 3; i++) {
    d[i * 4] = 255 * Math.min(1, 0.45 * a[i] + 0.2 * a2[i] + 0.45 * w[i]);
    d[i * 4 + 1] = 255 * Math.min(1, 0.5 * a2[i] + 0.5 * w2[i]);
    d[i * 4 + 2] = 255 * a3[i];
    d[i * 4 + 3] = 255 * (0.65 * v[i] + 0.35 * v2[i]);
  }
  return volume(d, N, THREE.RGBAFormat);
}
function fallbackHi() {
  const N = 32, a = puffNoise(N, 5, 21), b = valueNoise(N, 8, 22), c = valueNoise(N, 16, 23), d = new Uint8Array(N ** 3);
  for (let i = 0; i < d.length; i++) d[i] = 255 * Math.min(1, 0.5 * a[i] + 0.3 * b[i] + 0.2 * c[i]);
  return volume(d, N, THREE.RedFormat);
}
// Interleaved gradient noise is a fair stand-in for blue noise when it is offset by the golden ratio every frame.
function fallbackBlue() {
  const N = 128, d = new Uint8Array(N * N * 4);
  for (let y = 0, o = 0; y < N; y++) for (let x = 0; x < N; x++, o += 4) { const f = 52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1); d[o] = d[o + 1] = d[o + 2] = 255 * (f % 1); d[o + 3] = 255; }
  const t = new THREE.DataTexture(d, N, N, THREE.RGBAFormat); t.needsUpdate = true; return t;
}
