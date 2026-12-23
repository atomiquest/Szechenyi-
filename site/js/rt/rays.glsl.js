// GLSL of the real-time ray tracer: ray passes, temporal filter, spatial filter. The passes are put together in live.js.
//
// Buffers, all at the ray tracing resolution
//   guide   normal (octahedral, xy), distance from the eye (z), roughness (w; 2 = surface that takes no rays)
//   mat     geometric normal (xy), class (z): 0 none, 1 lightmapped, 2 other, 3 metal, 4 glass
//   D       light for the diffuse part, as radiance (irradiance / PI): rgb; a = share of the lightmap that stays (see live.js)
//   S       light for the mirrored part: rgb, divided by the environment BRDF; a = length of the mirror ray
//   X       x, y = lit share of the two near floodlights and of the four on the roofs; before filtering z = rays spent on this pixel
//
// Nothing in a loop uses implicit derivatives, so Direct3D compiles real loops with one copy of the ray traversal per shader.
// Functions that give a value have one return, at the end: its compiler warns of a value it cannot follow otherwise (X4000).
export const FOLK_N = 128;                // people that lightmapped ground looks out for
export const MOVING_N = 8;                // guests who walk or swim: around them and where they are mirrored the past counts less
export const LAMP_N = 96;                 // lamp globes that shadow rays can choose from

import { SPOT_N } from '../lighting.js';
const PREC = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
precision highp usampler2D; precision highp sampler2DArray;
#ifndef PI
#define PI 3.14159265359
#endif
`;
export const RT_VERT = /* glsl */`
in vec3 position;
void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

// Unit vector <-> square. The pole is Y, so level ground is stored without any error.
export const OCT_GLSL = /* glsl */`
#ifndef RT_OCT
#define RT_OCT
vec2 rlOctEnc(vec3 n){ n /= abs(n.x) + abs(n.y) + abs(n.z); return n.y >= 0.0 ? n.xz : (1.0 - abs(n.zx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.z >= 0.0 ? 1.0 : -1.0); }
vec3 rlOctDec(vec2 o){ vec3 n = vec3(o.x, 1.0 - abs(o.x) - abs(o.y), o.y); if (n.y < 0.0) n.xz = (1.0 - abs(n.zx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.z >= 0.0 ? 1.0 : -1.0); return normalize(n); }
#endif
`;

const COMMON = OCT_GLSL + /* glsl */`
uniform vec2 uSize;                       // of these buffers
uniform vec3 uEye;
uniform mat3 uCamR;                       // camera axes in the world
uniform vec4 uPrj;                        // 1/P0, 1/P5, P8, P9 of the projection matrix
uniform vec2 uDep;                        // P14, P10
uniform sampler2D tGuide, tMat, tDepth;
float rlLum(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
bool rlBad(vec4 v){ return any(greaterThan(floatBitsToUint(v) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu))); }     // infinite or not a number, tested on the bits: compilers with fast maths drop other tests
// Ray through a point of the picture (in pixels). It advances one metre of depth per unit.
vec3 rlRay(vec2 p){ vec2 n = p / uSize * 2.0 - 1.0; return uCamR * vec3((n.x + uPrj.z) * uPrj.x, (n.y + uPrj.w) * uPrj.y, -1.0); }
struct Px { vec3 p, v, n, g; float rough, dist; int cls; };
bool rlLoad(ivec2 q, out Px s){
  vec4 a = texelFetch(tGuide, q, 0), b = texelFetch(tMat, q, 0);
  s.cls = int(b.z * 255.0 + 0.5);
  vec3 r = rlRay(vec2(q) + 0.5); float d = uDep.x / (texelFetch(tDepth, q, 0).x * 2.0 - 1.0 + uDep.y);
  s.p = uEye + r * d; s.v = -normalize(r);
  s.n = rlOctDec(a.xy); s.g = rlOctDec((b.xy * 255.0 - 127.0) / 127.0); s.rough = a.w; s.dist = a.z;
  if (dot(s.g, s.v) < 0.0) s.g = normalize(s.g - s.v * (dot(s.g, s.v) - 0.01));
  float c = dot(s.n, s.v); if (c < 0.04) s.n = normalize(s.n + s.v * (0.04 - c));        // a normal map may turn away from the eye
  return s.cls > 0;
}
`;

// ---------------------------------------------------------------- what all ray passes share
const RAYS = /* glsl */`
layout(location = 0) out vec4 oD;
layout(location = 1) out vec4 oS;
layout(location = 2) out vec4 oX;
uniform sampler2D uBlue;
uniform vec4 uSeq;                        // this picture's place in the random sequence, one number per dimension
uniform ivec2 uSalt;                      // every pass reads another corner of the blue noise
uniform float uFrameNo, uClamp;
uniform vec4 uLamp[${LAMP_N}];               // lamp globes (local_lights.js): centre, radius
uniform vec4 uLampI[${LAMP_N}];              // intensity; w: 1 = switched on
uniform int uLampN;

float rlWhite(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
// Blue noise in the picture, low discrepancy in time. The texture has 8 bits; a little white noise fills the gaps between its steps.
vec4 rlRandom(ivec2 q){ vec4 b = texelFetch(uBlue, (q + uSalt) & 127, 0) * (255.0 / 256.0); return fract(b + uSeq + rlWhite(vec2(q & 1023) + uFrameNo * 0.618) / 256.0); }
void rlFrame(vec3 n, out vec3 t, out vec3 b){ float s = n.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), c = n.x * n.y * a; t = vec3(1.0 + s * n.x * n.x * a, s * c, -s * n.x); b = vec3(c, s + n.y * n.y * a, -n.y); }
// Sparks are cut in real time (uClamp), never in photo mode. A value that is not a number is dropped, tested on the bits.
vec3 rlTame(vec3 c){
  bool bad = any(greaterThan(floatBitsToUint(c) & uvec3(0x7fffffffu), uvec3(0x7f7fffffu))); vec3 o = vec3(0.0);
  if (!bad){ float m = max(c.r, max(c.g, c.b)); o = m > uClamp ? c * (uClamp / m) : max(c, 0.0); }
  return o;
}
// Rays start a little off the surface: the traced scene is slightly coarser than the drawn one.
vec3 rlLift(Px s){ return s.p + s.g * (0.012 + 0.0012 * s.dist); }

// What the light volume of lighting.js expects from direction d: a lobe (von Mises-Fisher) with the stored mean direction, one for red
// and green, one for blue. at: volAt() of a point a little in front of the surface.
float rlLobe(vec3 m, vec3 d){ float l = max(length(m), 1e-4), r = min(l, 0.95), k = r * (3.0 - r * r) / (1.0 - r * r) + 1e-3; return k / (2.0 * PI * (1.0 - exp(-2.0 * k))) * exp(k * (dot(m, d) / l - 1.0)); }
vec3 rlFar(vec3 at, vec3 d){
  float a = rlLobe(volDir(textureLod(uLampDir, at, 0.0).xyz), d), b = rlLobe(volDir(textureLod(uLampDirB, at, 0.0).xyz), d);
  return textureLod(uLampVol, at, 0.0).rgb * uLampGain * vec3(a, mix(a, b, 0.25), b);
}

// GGX, height-correlated Smith, Schlick: the same functions as in three.js
float rlD(float a, float nh){ float a2 = a * a, d = nh * nh * (a2 - 1.0) + 1.0; return a2 / (PI * d * d); }
float rlV(float a, float nl, float nv){ float a2 = a * a; return 0.5 / max(nl * sqrt(a2 + (1.0 - a2) * nv * nv) + nv * sqrt(a2 + (1.0 - a2) * nl * nl), 1e-6); }
float rlG1(float a, float nx){ float a2 = a * a; return 2.0 * nx / (nx + sqrt(a2 + (1.0 - a2) * nx * nx)); }      // G1
float rlSchlick(float vh){ return exp2((-5.55473 * vh - 6.98316) * vh); }
// The forward pass multiplies S by the environment BRDF of the real material, so it is divided out here. Metals: grey 1.
float rlEnv(int cls, float rough, float nv){
  vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
  vec2 f = vec2(-1.04, 1.04) * (min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y) + r.zw;
  return max(cls == 3 ? f.x + f.y : 0.04 * f.x + f.y, 0.004);
}
float rlF(int cls, float vh){ return cls == 3 ? 1.0 : 0.04 + 0.96 * rlSchlick(vh); }

// What lamp j adds to this pixel when nothing stands in between, diffuse and mirrored part together. Shadow rays pick a lamp
// in proportion to it, so the only noise left is the shadow itself.
float rlGain(int j, Px s, float kd, float a, float nv){
  vec3 d = uLamp[j].xyz - s.p; float d2 = max(dot(d, d), 1e-8), D = sqrt(d2); vec3 L = d / D; float nl = dot(s.n, L), g = 0.0;
  if (nl > 0.0 && dot(s.g, L) > 0.0){
    float k = kd / PI;
    if (a < 0.9){ float w = min(a + uLamp[j].w / (2.0 * D), 1.0), q = a / w; vec3 h = normalize(L + s.v); k += rlD(w, max(dot(s.n, h), 0.0)) * q * q * rlV(w, nl, nv) * rlF(s.cls, max(dot(s.v, h), 0.0)); }
    g = rlLum(uLampI[j].rgb) / d2 * nl * k;
  }
  return g;
}
float rlCap(float r2){ r2 = min(r2, 1.0); return r2 / (1.0 + sqrt(1.0 - r2)); }                 // 1 - cosine of the angle a globe covers, r2 = (radius / distance)^2; exact also when it is tiny
float rlCone(int j, vec3 p){ vec3 d = uLamp[j].xyz - p; return 2.0 * PI * max(rlCap(uLamp[j].w * uLamp[j].w / max(dot(d, d), 1e-4)), 1e-9); }
`;

// ---------------------------------------------------------------- mirrored light: one ray per pixel along the GGX lobe
const SPEC = RAYS + /* glsl */`
uniform float uRough;                     // rougher surfaces do without
uniform float uShared, uAll;              // uShared 1: the shadow rays of LAMPS sample the globes as well. uAll: as there
void main(){
  oD = oS = oX = vec4(0.0);
  ivec2 q = ivec2(gl_FragCoord.xy); Px s;
  if (!rlLoad(q, s)) return;
  float blur = smoothstep(uRough - 0.12, uRough, s.rough);         // too rough for a mirror image: the light volume will do
  vec3 soft = blur > 0.0 ? rlFar(volAt(s.p + s.g * 0.3), normalize(mix(reflect(-s.v, s.n), s.n, s.rough * s.rough))) : vec3(0.0);
  if (blur >= 1.0){ oS = vec4(soft, 5.0); return; }
  vec4 u = rlRandom(q);
  float a = max(s.rough * s.rough, 0.002); vec3 T = vec3(0.0), B = vec3(0.0); rlFrame(s.n, T, B);
  vec3 V = vec3(dot(s.v, T), dot(s.v, B), max(dot(s.v, s.n), 0.02));
  // visible normals of the microfacets (Dupuy and Benyoub 2023)
  vec3 w = normalize(vec3(a * V.xy, V.z)); float ph = 2.0 * PI * u.x, z = (1.0 - u.y) * (1.0 + w.z) - w.z, r = sqrt(clamp(1.0 - z * z, 0.0, 1.0));
  vec3 H = vec3(r * cos(ph), r * sin(ph), z) + w; H = normalize(vec3(a * H.xy, max(H.z, 1e-4)));
  float vh = max(dot(V, H), 1e-3); vec3 L = 2.0 * vh * H - V; float nl = max(L.z, 1e-3), nv = V.z;
  vec3 d = T * L.x + B * L.y + s.n * L.z; float up = dot(d, s.g); if (up < 0.004) d = normalize(d + s.g * (0.008 - 2.0 * min(up, 0.0)));
  float weight = rlV(a, nl, nv) * 4.0 * nl * nv / max(rlG1(a, nv), 1e-4) * rlF(s.cls, vh) / rlEnv(s.cls, s.rough, nv);

  oX.z = 1.0; RtHit h; vec3 c = vec3(0.0); float t = 250.0; rtCone = 0.0015 + 0.5 * a;
  if (rtHit(rlLift(s), d, 250.0, h)){
    t = h.t;
    if (h.mat == RT_LAMP){
      float kd = s.cls == 2 ? uAll : 0.0, sum = 0.0, mine = 0.0, best = 1.0, cone = 1.0, on = 1.0; vec3 e = s.p + d * h.t;
      for (int j = 0; j < ${LAMP_N}; j++){ if (j >= uLampN) break; float g = rlGain(j, s, kd, a, nv); sum += g; float o = distance(uLamp[j].xyz, e); if (o < best){ best = o; mine = g; cone = rlCone(j, s.p); on = uLampI[j].w; } }
      c = h.emit * on;
      if (uShared > 0.5 && s.cls != 4){            // both kinds of rays find the lamp: share it out (balance heuristic)
        float pl = sum > 0.0 ? mine / sum / cone : 0.0, pb = rlD(a, H.z) * rlG1(a, nv) / (4.0 * nv); c *= pb / (pb + pl);
      }
    } else c = h.t < 0.03 ? rlFar(volAt(s.p + s.g * 0.3), d) : rtShade(h, rlLift(s) + d * h.t, d);
  } else c = rtSky(d);
  oS = vec4(mix(rlTame(c * weight), soft, blur), t);
}
`;

// ---------------------------------------------------------------- diffuse light: one ray per pixel, cosine distribution
const DIFF = RAYS + /* glsl */`
uniform vec4 uReach;                      // of the rays from lightmapped surfaces, of all others; depth and reach of the contact shadow between two baked surfaces
uniform vec4 uFolk[${FOLK_N}];              // people: centre, radius
uniform int uFolkN, uTurn;                 // uTurn: whose turn it is, 0..3
uniform float uSparse;
void main(){
  oD = oS = oX = vec4(0.0);
  ivec2 q = ivec2(gl_FragCoord.xy); Px s;
  if (!rlLoad(q, s)) return;
  oD.a = 1.0; if (s.cls > 2) return;
  bool baked = s.cls == 1; vec3 n = baked ? s.g : s.n;
  vec4 u = rlRandom(q); float z = 1.0 - 2.0 * u.x, r = sqrt(max(1.0 - z * z, 0.0)), a = 2.0 * PI * u.y;
  vec3 d = normalize(n + 0.999 * vec3(r * cos(a), r * sin(a), z)); float up = dot(d, s.g); if (up < 0.01) d = normalize(d + s.g * (0.02 - 2.0 * min(up, 0.0)));
  float far = uReach.y, near = uReach.z * (1.0 - smoothstep(12.0, 18.0, s.dist));
  if (baked){                                                      // only people are missing in the lightmaps: far from them there is nothing to look for
    far = near > 0.0 ? uReach.w : 0.0; for (int i = 0; i < ${FOLK_N}; i++){ if (i >= uFolkN) break; if (distance(uFolk[i].xyz, s.p) < uFolk[i].w + uReach.x * 0.6) far = uReach.x; }
    if (far <= 0.0) return;
    if (far < uReach.x && uSparse > 0.5 && ((q.x & 1) + (q.y & 1) * 2) != uTurn){ oD.a = 2.0; return; }       // these contacts are faint and stand still: a quarter of the pixels per picture will do. 2 = no news, keep the history
  }
  oX.z = 1.0; RtHit h; rtCone = 0.3; bool hit = rtHit(rlLift(s), d, far, h);
  bool lamp = hit && RT_LIGHT(h.mat), all = far > 200.0;            // lamps are sampled by the shadow rays, floodlights by the forward pass
  float k = 0.0;                                                   // how far this ray replaces what the light volume or the lightmap says
  if (all) k = 1.0;
  else if (hit && !lamp){ k = 1.0 - smoothstep(0.5, 1.0, h.t / far); if (baked && !RT_PERSON(h.mat)){ k = max(1.0 - h.t / uReach.w, 0.0); k *= k * near; } }
  if (hit && !all) k *= smoothstep(0.01, 0.05, h.t);                // nearer than that it is mostly the surface itself: drawn and traced shapes differ by a centimetre or two
  if (k <= 0.0) return;
  vec3 c = lamp ? vec3(0.0) : rlTame(hit ? rtShade(h, rlLift(s) + d * h.t, d) : rtSky(d));
  if (all) oD = vec4(c, 0.0);
  else {
    vec3 at = s.p + s.g * 0.3, f = rlFar(volAt(at), d);           // the light that would have come from there
    if (baked) oD = vec4(c * k, 1.0 - k * min(PI * rlLum(f) / max(rlLum(ambientSH(at, n)), 1e-4), 4.0));
    else oD.rgb = (c - f) * k;
  }
}
`;

// ---------------------------------------------------------------- shadow rays: floodlights and lamp globes
// The six floodlights form two groups, the two near ones and the four on the roofs. For each group one light is picked in proportion to
// what it brings, and one ray goes to a point of its luminous face. The mean of the answers is the lit share of the group's light, which is
// all the forward pass needs: one number per group, whatever the number of lights.
const LAMPS = RAYS + /* glsl */`
uniform float uFloodR[${SPOT_N}], uFloodStop[${SPOT_N}];   // radius of the luminous face; the ray stops this far before it, clear of the housing
uniform ivec2 uNear;                      // the two near ones
uniform float uReachF, uDim;              // floodlight shadows are traced up to this distance and from this irradiance on; elsewhere the shadow atlas serves
uniform float uRough, uAll, uFaint;       // uAll: 1 = this light is missing in D and has to be added here. uFaint: radiance below which no shadow ray is spent
uniform float uSparse;
uniform int uRayN;                        // 3. A uniform on purpose, the one loop here without a fixed count: with a fixed 3 Direct3D's compiler may write the walk through the tree three times over
// Asks the shadow atlas in a wide ring: 1 all lit, 0 all dark, -1 there is an edge nearby and only a ray can tell.
// It is called inside a loop: textureGrad with no slope, because Direct3D's translation of textureLod on a shadow map asks for derivatives (X3595).
float rlAtlas(vec3 c){ return textureGrad(uShadowAtlas, c, vec2(0.0), vec2(0.0)); }
float rlProbe(int i, vec3 p){
  vec4 q = uSpotMat[i] * vec4(p, 1.0); float known = 0.0;
  if (q.w > 0.0){
    vec3 c = q.xyz / q.w; vec4 t = uSpotTile[i]; vec2 e = 5.0 / vec2(textureSize(uShadowAtlas, 0)); known = -1.0;
    if (c.x >= t.x + e.x && c.y >= t.y + e.y && c.x <= t.z - e.x && c.y <= t.w - e.y){
      float z = c.z - 0.00003, l = rlAtlas(vec3(c.xy, z));
      l += rlAtlas(vec3(c.xy + e * vec2(0.92, 0.38), z)); l += rlAtlas(vec3(c.xy + e * vec2(-0.38, 0.92), z));
      l += rlAtlas(vec3(c.xy + e * vec2(-0.92, -0.38), z)); l += rlAtlas(vec3(c.xy + e * vec2(0.38, -0.92), z));
      known = l < 0.001 ? 0.0 : l > 4.999 ? 1.0 : -1.0;
    }
  }
  return known;
}
void main(){
  oD = oS = vec4(0.0); oX = vec4(0.0);
  ivec2 q = ivec2(gl_FragCoord.xy); Px s;
  if (!rlLoad(q, s)) return;
  oX.xy = vec2(1.0);
  vec4 u = rlRandom(q); vec3 o = rlLift(s);
  float a = s.rough < uRough ? max(s.rough * s.rough, 0.002) : 1.0, fade = 1.0 - smoothstep(uRough - 0.12, uRough, s.rough), nv = max(dot(s.n, s.v), 0.02), kd = s.cls == 2 ? uAll : 0.0;
  for (int k = 0; k < uRayN; k++){
    vec3 to = o, toD = vec3(0.0), toS = vec3(0.0); float stop = 0.0; bool go = false;
    if (k < 2){
      if (s.dist < uReachF){
        float sum = 0.0, v = k == 0 ? u.x : u.z; int j = -1; vec3 L = vec3(0.0, 1.0, 0.0);
        for (int i = 0; i < ${SPOT_N}; i++){
          if ((i == uNear.x || i == uNear.y) != (k == 0)) continue;
          vec3 l = vec3(0.0); float ds = 0.0, at = spotAtten(i, s.p, l, ds), E = at * max(dot(s.g, l), 0.0) * max(uSpotCol[i].r, uSpotCol[i].g); if (E <= uDim) continue;
          sum += E; float p = E / sum; if (v < p){ j = i; L = l; v /= p; } else v = (v - p) / max(1.0 - p, 1e-6);
        }
        if (j >= 0){
          float known = k == 1 && uSparse > 0.5 && s.cls == 1 ? rlProbe(j, s.p + s.g * (0.012 + 0.0016 * distance(uSpotPos[j], s.p))) : -1.0;
          if (known >= 0.0) oX.y = known;                          // walls and ground far from any shadow's edge
          else {
            vec3 T = vec3(0.0), B = vec3(0.0); rlFrame(L, T, B); float r = uFloodR[j] * sqrt(clamp(v, 0.0, 1.0)), p = 2.0 * PI * (k == 0 ? u.y : u.w);
            to = uSpotPos[j] + T * (r * cos(p)) + B * (r * sin(p)); stop = uFloodStop[j]; go = true;
          }
        }
      }
    } else if ((kd > 0.0 || a < 1.0) && s.cls != 4){          // the glints of lamps in window panes are left to chance
      // pick one light, then a point on it
      float sum = 0.0, best = 0.0, v = fract(u.x + 0.5); int j = -1;
      for (int i = 0; i < ${LAMP_N}; i++){ if (i >= uLampN) break; float g = rlGain(i, s, kd, a, nv); if (g <= 0.0) continue; sum += g; float p = g / sum; if (v < p){ j = i; best = g; v /= p; } else v = (v - p) / (1.0 - p); }
      if (j >= 0 && sum > uFaint){
        vec4 g = uLamp[j]; vec3 I = uLampI[j].rgb, d = g.xyz - s.p; float D = length(d); d /= D;
        float cap = max(rlCap(g.w * g.w / (D * D)), 1e-9), c = 1.0 - u.z * cap, r = sqrt(max(1.0 - c * c, 0.0)), p = 2.0 * PI * u.w; vec3 T = vec3(0.0), B = vec3(0.0); rlFrame(d, T, B);
        vec3 L = normalize(T * (r * cos(p)) + B * (r * sin(p)) + d * c); float nl = dot(s.n, L), pick = best / sum;
        if (nl > 0.0 && dot(s.g, L) > 0.0){
          toD = I * (kd * nl / (PI * D * D * pick));
          if (a < 1.0){
            vec3 h = normalize(L + s.v); float nh = max(dot(s.n, h), 0.0), vh = max(dot(s.v, h), 1e-3), f = rlD(a, nh), cone = 2.0 * PI * cap, pl = pick / cone, pb = f * rlG1(a, nv) / (4.0 * nv);
            toS = I / (PI * g.w * g.w) * (f * rlV(a, nl, nv) * rlF(s.cls, vh) * nl / rlEnv(s.cls, s.rough, nv) / (pl + pb));   // = value / pl * pl / (pl + pb)
          }
          to = s.p + L * D; stop = g.w * 1.3; go = true;
        }
      }
    }
    if (!go) continue;
    oX.z += 1.0; vec3 d = to - o; float l = length(d); bool dark = rtBlocked(o, d / l, max(l - stop, 0.01));
    if (k == 0) oX.x = dark ? 0.0 : 1.0;
    else if (k == 1) oX.y = dark ? 0.0 : 1.0;
    else if (!dark){ oD.rgb = rlTame(toD); oS.rgb = rlTame(toS) * fade; }
  }
}
`;

// ---------------------------------------------------------------- temporal filter
// Everything the rays see stands still, so the light of a surface point is the same in every picture: as long as the point is found
// again (same plane, same normal) its history can grow without ghosts. Only mirrored light depends on the eye. It is looked up where
// the mirror image was, and held close to its present neighbourhood while the camera moves.
const TEMPORAL = COMMON + /* glsl */`
layout(location = 0) out vec4 oD;
layout(location = 1) out vec4 oS;
layout(location = 2) out vec4 oX;         // lit share of both groups of floodlights, history length of D and X, history length of S
layout(location = 3) out vec4 oM;         // mean squares: D, S
uniform sampler2D tD, tS, tX, hD, hS, hX, hM, hGuide;
uniform mat4 uPrevVP;
uniform vec3 uPrevEye; uniform mat3 uPrevR; uniform vec4 uPrevPrj;
uniform float uSparse;
uniform vec4 uHist;                       // longest history: D, S; 1 = camera stands still; 0 = forget everything
uniform vec4 uMoving[${MOVING_N}]; uniform int uMovingN;      // guests who move: centre, radius (walkers.js)
vec3 sq(vec3 c){ return c / (1.0 + rlLum(c)); }
vec3 un(vec3 c){ return c / max(1.0 - rlLum(c), 0.002); }
// How well does an old pixel belong to the surface through p?
float same(ivec2 t, vec3 p, vec3 n, vec3 g, float tol, float dn){
  vec4 a = texelFetch(hGuide, t, 0); float ok = 0.0;
  if (a.z > 0.0 && a.w <= 1.5 && dot(rlOctDec(a.xy), n) >= dn){
    vec2 c = (vec2(t) + 0.5) / uSize * 2.0 - 1.0; vec3 r = uPrevR * vec3((c.x + uPrevPrj.z) * uPrevPrj.x, (c.y + uPrevPrj.w) * uPrevPrj.y, -1.0);
    ok = abs(dot(uPrevEye + normalize(r) * a.z - p, g)) < tol ? 1.0 : 0.0;
  }
  return ok;
}
void main(){
  oD = oS = oX = oM = vec4(0.0);
  ivec2 q = ivec2(gl_FragCoord.xy), lim = ivec2(uSize) - 1; Px s;
  if (!rlLoad(q, s)) return;
  vec4 d = texelFetch(tD, q, 0), m = texelFetch(tS, q, 0), x = texelFetch(tX, q, 0);
  bool news = d.a < 1.5; if (!news) d = vec4(0.0, 0.0, 0.0, 1.0);
  float ld = rlLum(d.rgb) + 0.3 * d.a, ls = rlLum(m.rgb), nD = 1.0, nS = 1.0;
  oD = d; oS = m; oX = vec4(x.xy, 1.0, 1.0); oM = vec4(ld * ld, ls * ls, 0.0, 0.0);
  if (uHist.w < 0.5) return;
  vec2 here = vec2(q) + 0.5; float tol = 0.008 + 0.006 * s.dist;
  float near = 0.0, seen = 0.0; vec3 mirror = reflect(-s.v, s.n);
  for (int i = 0; i < ${MOVING_N}; i++){
    if (i >= uMovingN) break; vec3 e = uMoving[i].xyz - s.p; float r = uMoving[i].w, a = dot(e, mirror);
    near = max(near, 1.0 - smoothstep(r + 0.3, r + 1.6, length(e))); if (a > 0.0) seen = max(seen, 1.0 - smoothstep(r, r + 0.25 + 0.15 * a, length(e - mirror * a)));
  }
  float most = mix(uHist.x, min(uHist.x, 12.0), near), mostS = mix(uHist.y, min(uHist.y, 8.0), seen);

  // ---- diffuse light and shadows: follow the surface
  vec4 c = uPrevVP * vec4(s.p, 1.0); vec2 at = c.w > 0.0 ? (c.xy / c.w * 0.5 + 0.5) * uSize : vec2(-9.0), mv = at - here;
  if (dot(mv, mv) < 4e-4) at = here;                 // standing still: exactly the same pixel, no blur
  vec2 b = floor(at - 0.5), f = at - 0.5 - b; vec4 a0 = vec4(0.0), a1 = vec4(0.0); float a2 = 0.0, w = 0.0;
  for (int k = 0; k < 4; k++){
    ivec2 o = ivec2(k & 1, k >> 1), t = ivec2(b) + o; float e = (o.x == 1 ? f.x : 1.0 - f.x) * (o.y == 1 ? f.y : 1.0 - f.y);
    if (e < 0.001 || any(lessThan(t, ivec2(0))) || any(greaterThan(t, lim))) continue;
    e *= same(t, s.p, s.n, s.g, tol, 0.8); if (e <= 0.0) continue;
    a0 += texelFetch(hD, t, 0) * e; a1 += texelFetch(hX, t, 0) * e; a2 += texelFetch(hM, t, 0).x * e; w += e;
  }
  if (w > 0.02 && !rlBad(a0) && !rlBad(a1)){
    a0 /= w; a1 /= w; a2 /= w; nD = min(a1.z + 1.0, most); float k = 1.0 / nD, kd = news ? (a1.z < 7.5 && uSparse > 0.5 ? max(k, 0.3) : k) : 0.0;
    oD = mix(a0, d, kd); oX.xy = mix(a1.xy, x.xy, k); oM.x = mix(a2, ld * ld, kd);
  }

  // ---- mirrored light: a sharp image moves like a thing behind the mirror, a broad highlight like the surface
  float sharp = (1.0 - s.rough) * (sqrt(max(1.0 - s.rough, 0.0)) + s.rough); vec3 im = s.p - s.v * (min(m.a, 80.0) * sharp);
  c = uPrevVP * vec4(im, 1.0); at = c.w > 0.0 ? (c.xy / c.w * 0.5 + 0.5) * uSize : vec2(-9.0); mv = at - here; if (dot(mv, mv) < 4e-4 || uHist.z > 0.5) at = here;
  b = floor(at - 0.5); f = at - 0.5 - b; a0 = vec4(0.0); a2 = 0.0; w = 0.0; float n = 0.0;
  for (int k = 0; k < 4; k++){
    ivec2 o = ivec2(k & 1, k >> 1), t = ivec2(b) + o; float e = (o.x == 1 ? f.x : 1.0 - f.x) * (o.y == 1 ? f.y : 1.0 - f.y);
    if (e < 0.001 || any(lessThan(t, ivec2(0))) || any(greaterThan(t, lim))) continue;
    e *= same(t, s.p, s.n, s.g, tol * 2.0, 0.9); if (e <= 0.0) continue;
    a0 += texelFetch(hS, t, 0) * e; n += texelFetch(hX, t, 0).w * e; a2 += texelFetch(hM, t, 0).y * e; w += e;
  }
  if (w > 0.02 && !rlBad(a0) && !rlBad(vec4(n, a2, 0.0, 0.0))){
    a0 /= w; n /= w; a2 /= w; vec3 h = a0.rgb;
    if (uHist.z < 0.5 || seen > 0.0){
      vec3 m1 = vec3(0.0), m2 = vec3(0.0); float mw = 0.0;
      for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++){
        ivec2 t = clamp(q + ivec2(i, j), ivec2(0), lim); vec4 g = texelFetch(tGuide, t, 0);
        float e = g.w < 1.5 && abs(g.z - s.dist) < 0.1 * s.dist && dot(rlOctDec(g.xy), s.n) > 0.8 ? 1.0 : 0.0; if (i == 0 && j == 0) e = 1.0;
        vec3 v = sq(texelFetch(tS, t, 0).rgb); m1 += v * e; m2 += v * v * e; mw += e;
      }
      m1 /= mw; vec3 sd = sqrt(max(m2 / mw - m1 * m1, 0.0)) * mix(1.5, 3.0, smoothstep(0.1, 0.4, s.rough)) + 0.004; vec3 v = sq(h), k = clamp(v, m1 - sd, m1 + sd);
      n *= 1.0 - 0.6 * smoothstep(0.02, 0.15, length(k - v)); h = un(k);
    }
    nS = min(n + 1.0, mostS); float k = 1.0 / nS; oS = vec4(mix(h, m.rgb, k), mix(a0.a, m.a, max(k, 0.1))); oM.y = mix(a2, ls * ls, k);
  }
  oX.zw = vec2(nD, nS);
}
`;

// ---------------------------------------------------------------- spatial filter (edge-avoiding a-trous)
// The wider the uncertainty of the averaged value, the more neighbours may join in. After many pictures it does almost nothing.
const ATROUS = COMMON + /* glsl */`
layout(location = 0) out vec4 oD;
layout(location = 1) out vec4 oS;
layout(location = 2) out vec4 oX;
layout(location = 3) out vec4 oV;         // deviation of D and S, radius of the mirror blur in pixels, history length
uniform sampler2D tD, tS, tX, tV;         // first step: tV = mean squares
uniform float uStep, uPixel;              // spacing of the taps, angle of a pixel
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy), lim = ivec2(uSize) - 1; vec4 g = texelFetch(tGuide, q, 0), d = texelFetch(tD, q, 0), m = texelFetch(tS, q, 0), x = texelFetch(tX, q, 0), v = texelFetch(tV, q, 0);
  oD = d; oS = m; oX = x; oV = v;
#ifdef LAST
  oD = vec4(d.rgb, x.x); oS = vec4(m.rgb, x.y); oX = vec4(g.xyz, d.a); oV = vec4(0.0);
  if (g.z <= 0.0 || g.w > 1.5){ oD = vec4(0.05, 0.06, 0.09, 1.0); oS = vec4(0.05, 0.06, 0.09, 1.0); oX.a = 1.0; }   // for bars thinner than a pixel of these buffers, in front of water or sky
#endif
  if (g.z <= 0.0 || g.w > 1.5) return;
  vec3 N = rlOctDec(g.xy), P = normalize(rlRay(vec2(q) + 0.5)) * g.z; float l0 = rlLum(d.rgb) + 0.3 * d.a, l1 = rlLum(m.rgb);
#ifdef FIRST
  // deviation of the averages: from the history once it is long enough, from the neighbourhood before that
  float nD = x.z, nS = x.w, wt = 0.0; vec2 vt = vec2(0.0), e1 = vec2(0.0), e2 = vec2(0.0), sh = vec2(0.0);
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++){
    ivec2 t = clamp(q + ivec2(i, j), ivec2(0), lim); vec4 h = texelFetch(tGuide, t, 0); if (h.w > 1.5 || h.z <= 0.0) continue;
    float w = exp(-abs(dot(normalize(rlRay(vec2(t) + 0.5)) * h.z - P, N)) / (0.006 * g.z + 0.004)) * max(dot(rlOctDec(h.xy), N), 0.0);
    vec4 a = texelFetch(tD, t, 0); vec2 l = vec2(rlLum(a.rgb) + 0.3 * a.a, rlLum(texelFetch(tS, t, 0).rgb));
    vt += max(texelFetch(tV, t, 0).xy - l * l, 0.0) * w; e1 += l * w; e2 += l * l * w; sh += texelFetch(tX, t, 0).xy * w; wt += w;
  }
  wt = max(wt, 1e-4); vt /= wt; e1 /= wt; e2 = max(e2 / wt - e1 * e1, 0.0); sh = clamp(sh / wt, 0.0, 1.0);                  // on NVIDIA cards x / x can be a little more than 1: the root below would be NaN
  v.x = sqrt(max(vt.x / nD, nD < 5.0 ? e2.x : 0.0)); v.y = sqrt(max(vt.y / nS, nS < 5.0 ? e2.y : 0.0));
  float al = g.w * g.w; v.z = al * m.a / (g.z + m.a) / uPixel; v.w = nD;
  vec2 dx = nD < 5.0 ? vec2(1.0) : sqrt(max(sh * (1.0 - sh), 0.0) / nD);
  // the first pictures of newly uncovered ground: single bright rays are held to the level of their neighbourhood
  vec2 cap = vec2(nD < 5.0 ? e1.x + 1.2 * sqrt(e2.x) : 1e4, nS < 5.0 ? e1.y + 1.2 * sqrt(e2.y) : 1e4); if (l0 > cap.x) d.rgb *= max(cap.x, 0.0) / l0; if (l1 > cap.y) m.rgb *= max(cap.y, 0.0) / l1; l0 = min(l0, cap.x); l1 = min(l1, cap.y);
  #define HOLD_D(c) { float q = rlLum(c.rgb) + 0.3 * c.a; if (q > cap.x) c.rgb *= max(cap.x, 0.0) / q; }
  #define HOLD_S(c) { float q = rlLum(c.rgb); if (q > cap.y) c.rgb *= max(cap.y, 0.0) / q; }
#else
  #define HOLD_D(c)
  #define HOLD_S(c)
  vec2 dx = sqrt(max(x.xy * (1.0 - x.xy), 0.0) / v.w) * (uStep > 2.5 ? 0.5 : 0.8); if (v.w < 5.0) dx = max(dx, vec2(0.12));
#endif
  float zt = (0.0025 * g.z * uStep + 0.004), sD = 1.0 / (3.0 * v.x + 1e-4 + 0.004 * l0), sS = 1.0 / (3.0 * v.y + 1e-4 + 0.004 * l1), rS = 1.0 / (0.5 * v.z * v.z + 0.15);
  vec2 sX = 1.0 / (2.5 * dx + 0.01);
  vec4 aD = d, aS = m; vec2 aX = x.xy, wX = vec2(1.0); float wD = 1.0, wS = 1.0;
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++){
    if (i == 0 && j == 0) continue;
    ivec2 t = q + ivec2(i, j) * int(uStep); if (any(lessThan(t, ivec2(0))) || any(greaterThan(t, lim))) continue;
    vec4 h = texelFetch(tGuide, t, 0); if (h.z <= 0.0 || h.w > 1.5) continue;
    float w = (i == 0 || j == 0 ? 0.5 : 0.25) * exp(-abs(dot(normalize(rlRay(vec2(t) + 0.5)) * h.z - P, N)) / zt), c = max(dot(rlOctDec(h.xy), N), 0.0); if (w < 1e-3) continue;
    float c2 = c * c, c8 = c2 * c2; c8 *= c8;
    vec4 a = texelFetch(tD, t, 0), b = texelFetch(tS, t, 0); vec2 e = texelFetch(tX, t, 0).xy; HOLD_D(a) HOLD_S(b)
    float kD = w * c8 * c8 * exp(-abs(rlLum(a.rgb) + 0.3 * a.a - l0) * sD); aD += a * kD; wD += kD;
    float r = uStep * uStep * float(i * i + j * j), kS = w * c8 * c8 * c8 * c8 * exp(-abs(rlLum(b.rgb) - l1) * sS - r * rS - abs(h.w - g.w) * 12.0); aS += b * kS; wS += kS;
    vec2 kX = w * c8 * exp(-abs(e - x.xy) * sX); aX += e * kX; wX += kX;
  }
  aD /= wD; aS /= wS; aX = clamp(aX / wX, 0.0, 1.0);
#ifdef LAST
  oD = vec4(aD.rgb, aX.x); oS = vec4(aS.rgb, aX.y); oX = vec4(g.xyz, aD.a); oV = vec4(0.0);
#else
  oD = aD; oS = aS; oX = vec4(aX, x.zw); oV = vec4(v.x / sqrt(wD), v.y / sqrt(wS), v.zw);
#endif
}
`;

// Photo mode: no filter at all, only the order of the channels changes.
const PLAIN = COMMON + /* glsl */`
layout(location = 0) out vec4 oD;
layout(location = 1) out vec4 oS;
layout(location = 2) out vec4 oX;
uniform sampler2D tD, tS, tX;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); vec4 g = texelFetch(tGuide, q, 0), d = texelFetch(tD, q, 0), m = texelFetch(tS, q, 0), x = texelFetch(tX, q, 0);
  oD = vec4(d.rgb, x.x); oS = vec4(m.rgb, x.y); oX = vec4(g.xyz, d.a);
}
`;

// trace: LIGHT_GLSL + TRACE_GLSL
export const passes = trace => ({
  spec: PREC + trace + COMMON + SPEC, diff: PREC + trace + COMMON + DIFF, lamps: PREC + trace + COMMON + LAMPS,
  temporal: PREC + TEMPORAL, atrous: PREC + ATROUS, plain: PREC + PLAIN,
});
