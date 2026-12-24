// Ray tracing in a fragment shader (WebGL2): the whole courtyard as one tree of boxes in one integer texture.
//
//   bool rtHit(vec3 ro, vec3 rd, float tmax, out RtHit h)   nearest surface. The normal faces the ray.
//   bool rtBlocked(vec3 ro, vec3 rd, float tmax)            is anything in between? Lamp globes, clear glass, flood lenses and water let light pass.
//   vec3 rtShade(RtHit h, vec3 p, vec3 rd)                  radiance that leaves the hit towards the ray's origin: h.emit + h.albedo / PI * (h.irr + floodlights)
//   vec3 rtSky(vec3 rd)                                     the sky of buildSky()
//   bool rtBaked(int mat)                                   true: h.irr comes from a lightmap. false: from the light volumes
//   vec3 rtFloods(vec3 p, vec3 n)                           irradiance of all floodlights at p (shadow atlas, one tap each)
//   vec3 rtOffset(vec3 p, vec3 n)                           start of a new ray that leaves the surface hit at p
//   float rtCone                                            set before rtHit: how fast the ray widens (m per m), picks the texture level.
//                                                           0.0015 for a sharp ray (default), about 0.3 for a diffuse one
//   vec3 rtGeoN                                             after rtHit: normal of the flat triangle, facing the ray
//
// Uniforms: { ...lighting.uniforms, ...rtScene.uniforms }. Four texture units of its own, eight with the shadow atlas and the light volumes
// (seven with #define RT_LEAN).
// Written for Direct3D's compiler: one loop per walk, no derivatives, no texture() inside loops, a stack of plain uints, one return per function.
import { LIGHT_GLSL, SPOT_N, BODY_N, STICK_N, SPILL_GLSL, SPILL_N } from '../lighting.js';
import LAYOUT from '../layout.js';
import { WINDOW_SCALE } from './skin.js';
import { GRID, WIDTH_LOG2, RT_MAT, FIRST_BAKED, MAT_N } from './unpack.js';
export { RT_MAT } from './unpack.js';

const f = x => { const s = String(+(+x).toFixed(6)); return /[.e]/.test(s) ? s : s + '.0'; };
export const RT_STACK = 24, RT_KIND = { surface: 0, window: 1, emitter: 2 };
export const SKY_SIZE = 256, POOL_ROWS = 64, POOL_MAP = { x0: -52, z0: -22, w: 104, d: 44 };   // layout of uRtSky: the sky, below it the pools seen from above

// The walk through the tree. Both walks share this text: any = stop at the first thing that blocks light.
const walk = any => /* glsl */`{
  vec3 d = mix(rd, vec3(1e-7), lessThan(abs(rd), vec3(1e-7))) * ${f(1 / GRID.unit)};                       // everything happens in grid units; t stays in metres
  vec3 o = (ro - vec3(${GRID.min.map(f)})) * ${f(1 / GRID.unit)}, k = 1.0 / d, b = -o * k;
  uint stack[${RT_STACK}] = uint[${RT_STACK}](${Array(RT_STACK).fill('0u').join(', ')}); uint cur = 0u; int sp = 0; ${any ? 'bool hit = false;' : 'uint hit = 0u; bc = vec2(0.0);'}
  for (int i = 0; i < 400; i++){
    bool pop = true;
    ivec2 at = rtAt(cur & 0x0fffffffu);
    uvec4 A = texelFetch(uRtScene, at, 0);
    if ((cur >> 31u) == 0u){                                               // inner node: A and B are the boxes of its two children (written with a shift: a number of 2^31 and more is a signed one to Direct3D's compiler)
      uvec4 B = texelFetch(uRtScene, at + ivec2(0, 1), 0);
      vec3 a0 = vec3(A.xyz & 65535u) * k + b, a1 = vec3(A.xyz >> 16u) * k + b, b0 = vec3(B.xyz & 65535u) * k + b, b1 = vec3(B.xyz >> 16u) * k + b;
      vec3 an = min(a0, a1), af = max(a0, a1), bn = min(b0, b1), bf = max(b0, b1);
      float ta = max(max(an.x, an.y), max(an.z, 0.0)), tb = max(max(bn.x, bn.y), max(bn.z, 0.0));
      bool ha = ta <= min(min(af.x, af.y), min(af.z, t)) * 1.0000005, hb = tb <= min(min(bf.x, bf.y), min(bf.z, t)) * 1.0000005;
      if (ha && hb){ ${any ? 'stack[sp] = B.w; cur = A.w;' : 'bool s = tb < ta; stack[sp] = s ? A.w : B.w; cur = s ? B.w : A.w;'} sp++; pop = false; }
      else if (ha || hb){ cur = ha ? A.w : B.w; pop = false; }
    } else {                                                               // one triangle: corner and two edges
      vec3 v = vec3(uvec3(A.x & 65535u, A.x >> 16u, A.y & 65535u));
      vec3 e = vec3(uvec3((A.y >> 16u) & 8191u, A.z & 8191u, (A.z >> 13u) & 8191u)) - 4096.0;
      vec3 g = vec3(uvec3((A.y >> 29u) | ((A.z >> 26u) << 3u) | (((A.w >> 26u) & 15u) << 9u), A.w & 8191u, (A.w >> 13u) & 8191u)) - 4096.0;
      vec3 s = o - v, p = cross(d, g), q = cross(s, e);
      float det = dot(e, p), inv = det == 0.0 ? 0.0 : 1.0 / det;
      vec3 h = vec3(dot(s, p), dot(d, q), dot(g, q)) * inv;                // barycentric u, v and the distance
      if (min(h.x, h.y) >= -2e-5 && h.x + h.y <= 1.00002 && h.z > 0.0 && h.z < t${any ? ' && (A.w & 0x40000000u) == 0u){ hit = true; break; }' : '){ t = h.z; bc = h.xy; hit = (cur & 0x0fffffffu) + 1u; }'}
      if ((cur & 0x30000000u) != 0u){ cur -= 0x0fffffffu; pop = false; }   // next triangle of the leaf
    }
    if (pop){ if (sp == 0) break; sp--; cur = stack[sp]; }
  }
  return hit;
}`;

// The core on its own: build/rt/bench.mjs times exactly this text on a real graphics card.
export const WALK_GLSL = /* glsl */`
ivec2 rtAt(uint i){ return ivec2(int((i >> 2u) & ${(1 << WIDTH_LOG2) - 1}u), int(((i >> ${WIDTH_LOG2 + 2}u) << 2u) | (i & 3u))); }

// Nearest triangle: its texel + 1, or 0. t: limit in, distance out. bc: weights of the second and third corner.
uint rtWalk(vec3 ro, vec3 rd, inout float t, out vec2 bc)${walk(false)}

bool rtBlocked(vec3 ro, vec3 rd, float t)${walk(true)}
`;

export const TRACE_GLSL = LIGHT_GLSL + /* glsl */`
#ifndef BATH_TRACE
#define BATH_TRACE
struct RtHit { float t; vec3 n; vec3 albedo; float rough; vec3 emit; vec3 irr; int mat; };
uniform highp usampler2D uRtScene;      // boxes, triangles, vertices: see unpack.js
uniform highp sampler2DArray uRtTex;    // colour of the building, painted by its own materials (skin.js): 0 ground, 1 walls, laid out like the lightmaps
uniform highp sampler2DArray uRtLight;  // lightmaps: 0 ground, 1 walls
uniform highp sampler2D uRtSky;         // the sky as an octahedral map, below it the pools from above
uniform highp ivec3 uRtAt;              // first texel of the triangles, of their corners, of the vertices
uniform vec4 uRtMat[${MAT_N * 2}];            // per material: light it gives off (building: factor of its picture), sheen | roughness, metalness, kind, layer of the building (-1: colour stands in the vertices)
uniform vec3 uRtEnv[6];                 // light from everywhere as the raster materials see it: irradiance on faces +x -x +y -y +z -z
uniform vec4 uRtTexel;                  // texels per metre: colour of ground, walls; lightmap of ground, walls
uniform float uRtLmScale, uEnvRef;
float rtCone = 0.0015;
vec3 rtGeoN = vec3(0.0, 1.0, 0.0);
const float RT_PI = 3.14159265;

${WALK_GLSL}
bool rtBaked(int mat){ return mat >= ${FIRST_BAKED}; }
vec3 rtOffset(vec3 p, vec3 n){ return p + n * (0.004 + 2e-5 * max(max(abs(p.x), abs(p.y)), abs(p.z))); }

vec3 rtSky(vec3 rd){
  vec3 v = vec3(rd.x, max(rd.y, 0.0), rd.z); vec2 p = v.xz / (abs(v.x) + v.y + abs(v.z) + 1e-6);
  vec2 uv = vec2(p.x + p.y, p.x - p.y) * ${f(0.5 - 0.5 / SKY_SIZE)} + 0.5;
  return textureLod(uRtSky, vec2(uv.x, uv.y * ${f(SKY_SIZE / (SKY_SIZE + POOL_ROWS))}), 0.0).rgb;
}
vec3 rtPoolColour(vec2 p){
  vec2 uv = clamp((p - vec2(${f(POOL_MAP.x0)}, ${f(POOL_MAP.z0)})) / vec2(${f(POOL_MAP.w)}, ${f(POOL_MAP.d)}), 0.01, 0.99);
  return textureLod(uRtSky, vec2(uv.x, (${f(SKY_SIZE)} + uv.y * ${f(POOL_ROWS)}) / ${f(SKY_SIZE + POOL_ROWS)}), 0.0).rgb;
}
vec3 rtEnv(vec3 n){ vec3 q = n * n; return q.x * (n.x > 0.0 ? uRtEnv[0] : uRtEnv[1]) + q.y * (n.y > 0.0 ? uRtEnv[2] : uRtEnv[3]) + q.z * (n.z > 0.0 ? uRtEnv[4] : uRtEnv[5]); }

vec3 rtOct(uint v){ vec2 e = vec2(float(v & 255u), float((v >> 8u) & 255u)) / 127.0 - 1.0; vec3 n = vec3(e, 1.0 - abs(e.x) - abs(e.y)); float t = max(-n.z, 0.0);
  n.x += n.x >= 0.0 ? -t : t; n.y += n.y >= 0.0 ? -t : t; return n; }
vec2 rtHalves(uint v){ return vec2(float(v & 65535u), float(v >> 16u)); }
vec4 rtBytes(uint v){ vec4 c = vec4(uvec4(v & 255u, (v >> 8u) & 255u, (v >> 16u) & 255u, v >> 24u)) / 255.0; return vec4(c.rgb * c.rgb, c.a); }

// Irradiance without the floodlights' direct beams, for what has no lightmap. RT_LEAN: one texture unit less (the water needs it).
vec3 rtAmbient(vec3 p, vec3 n){
#ifdef RT_LEAN
  vec3 d = vec3(0.0), l = lampLight(p, d); return l * (0.25 * volLobe(d, n));
#else
  return ambientSH(p, n);
#endif
}
uvec2 rtVertex(uint i){ uvec4 v = texelFetch(uRtScene, rtAt(uint(uRtAt.z) + (i >> 1u)), 0); return (i & 1u) == 0u ? v.xy : v.zw; }

// Guests who walk and swim are not in the tree: each is a ball (centre, radius), a colour of cloth (w: number of sticks + 32 x who he is) and rounded
// sticks (from, radius, to, tone 0 skin, 1 cloth, 2 hair and dark things), new in every picture (walkers.js).
uniform vec4 uRtBody[${BODY_N * (2 + 2 * STICK_N)}]; uniform int uRtBodyN;
bool rtWalkers(vec3 ro, vec3 rd, inout float t, out vec3 n, out vec3 tone){
  bool hit = false; n = -rd; tone = vec3(0.0);
  for (int g = 0; g < ${BODY_N}; g++){
    if (g >= uRtBodyN) break;
    int at = g * ${2 + 2 * STICK_N}; vec4 ball = uRtBody[at], col = uRtBody[at + 1]; vec3 o = ro - ball.xyz; float ob = dot(o, rd), oc = dot(o, o) - ball.w * ball.w;
    if (ob * ob - oc <= 0.0 || (oc > 0.0 && (ob > 0.0 || -ob - ball.w > t))) continue;
    int who = int(col.w + 0.5), m = who & 31;
    for (int k = 0; k < ${STICK_N}; k++){
      if (k >= m) break;
      vec4 A = uRtBody[at + 2 + k * 2], E = uRtBody[at + 3 + k * 2]; vec3 ba = E.xyz - A.xyz, oa = ro - A.xyz;
      float bb = max(dot(ba, ba), 1e-6), bd = dot(ba, rd), bo = dot(ba, oa), a = max(bb - bd * bd, 1e-6), q = bb * dot(rd, oa) - bo * bd, h = q * q - a * (bb * dot(oa, oa) - bo * bo - A.w * A.w * bb);
      if (h <= 0.0) continue;
      float s = (-q - sqrt(h)) / a, y = bo + s * bd;
      if (y <= 0.0 || y >= bb){ vec3 e = y <= 0.0 ? oa : ro - E.xyz; float u = dot(rd, e), v = u * u - dot(e, e) + A.w * A.w; if (v <= 0.0) continue; s = -u - sqrt(v); }      // the round ends
      if (s <= 0.0 || s >= t) continue;                                      // a ray that starts inside belongs to his own skin
      vec3 p = ro + rd * s - A.xyz; t = s; hit = true; n = normalize(p - ba * clamp(dot(p, ba) / bb, 0.0, 1.0)); liveSelf = who >> 5; tone = E.w < 0.5 ? vec3(0.42, 0.27, 0.20) : E.w < 1.5 ? col.rgb : vec3(0.03, 0.025, 0.02);
    }
  }
  return hit;
}

// One way out, at the end: Direct3D's compiler loses track of the result of a function that returns from inside its branches.
bool rtHit(vec3 ro, vec3 rd, float tmax, out RtHit h){
  h.t = tmax; h.n = -rd; h.albedo = vec3(0.0); h.rough = 1.0; h.emit = vec3(0.0); h.irr = vec3(0.0); h.mat = -1;
  // The water is a flat plate. It needs no outline: everywhere else the ground lies above it.
  float t = tmax, tw = rd.y < -1e-5 ? (${f(LAYOUT.water_y)} - ro.y) / rd.y : -1.0;
  bool wet = tw > 0.0 && tw < tmax && abs(ro.x + rd.x * tw) < ${f(-POOL_MAP.x0)} && abs(ro.z + rd.z * tw) < ${f(-POOL_MAP.z0)}, found = false, body = false;
  if (wet) t = tw;
  vec2 bc = vec2(0.0); uint id = rtWalk(ro, rd, t, bc); liveSelf = -1;
  vec3 bn = -rd, tone = vec3(0.0); if (uRtBodyN > 0) body = rtWalkers(ro, rd, t, bn, tone);
  vec3 p = ro + rd * t;
  if (body){                                                                 // somebody who walks or swims
    if (dot(bn, rd) > 0.0) bn = -bn;
    h.t = t; h.n = bn; rtGeoN = bn; h.rough = 0.6; h.mat = ${RT_MAT.skin}; h.albedo = tone; h.irr = rtAmbient(p + bn * 0.25, bn); found = true;
  } else if (id == 0u){
    if (wet){ h.t = t; h.n = vec3(0.0, 1.0, 0.0); rtGeoN = vec3(0.0, 1.0, 0.0); h.rough = 0.05; h.mat = ${RT_MAT.water};
      float c = 1.0 + rd.y, F = 0.02 + 0.98 * c * c * c * c * c; h.emit = mix(rtPoolColour(p.xz), rtSky(vec3(rd.x, -rd.y, rd.z)), F); found = true; }
  } else {
    uint at = id - 1u, tri = at - uint(uRtAt.x);
    uvec4 T = texelFetch(uRtScene, rtAt(at), 0), C = texelFetch(uRtScene, rtAt(uint(uRtAt.y) + (tri >> 1u)), 0);
    uvec2 c = (tri & 1u) == 0u ? C.xy : C.zw;
    uvec2 v0 = rtVertex(c.x & 2097151u), v1 = rtVertex((c.x >> 21u) | ((c.y & 1023u) << 11u)), v2 = rtVertex(c.y >> 10u);
    vec3 e = vec3(uvec3((T.y >> 16u) & 8191u, T.z & 8191u, (T.z >> 13u) & 8191u)) - 4096.0;
    vec3 g = vec3(uvec3((T.y >> 29u) | ((T.z >> 26u) << 3u) | (((T.w >> 26u) & 15u) << 9u), T.w & 8191u, (T.w >> 13u) & 8191u)) - 4096.0;
    vec3 gn = normalize(cross(e, g)); bool back = dot(gn, rd) > 0.0; rtGeoN = back ? -gn : gn;
    vec3 w = clamp(vec3(1.0 - bc.x - bc.y, bc), 0.0, 1.0);
    vec3 n = normalize(rtOct(v0.y) * w.x + rtOct(v1.y) * w.y + rtOct(v2.y) * w.z); n = back ? -n : n;   // turned like gl_FrontFacing turns it
    float lean = dot(n, rd);

    int m = int(v0.y >> 16u); vec4 M0 = uRtMat[m * 2], M1 = uRtMat[m * 2 + 1];
    h.t = t; h.mat = m; h.n = lean > -0.02 ? normalize(n - rd * (lean + 0.02)) : n;            // a smooth normal may lean away from the eye: bend it back
    found = true;
    if (M1.z > ${f(RT_KIND.emitter - 0.5)}) h.emit = M0.rgb;
    else {
      vec3 col = vec3(0.0), pv = p + n * 0.25; float metal = M1.y; h.rough = M1.x;         // pv: the light volume is asked a little in front of the surface
      if (M1.w >= 0.0){
        vec2 lm = (rtHalves(v0.x) * w.x + rtHalves(v1.x) * w.y + rtHalves(v2.x) * w.z) / 65535.0; bool wall = M1.w > 0.5;
        vec2 lod = log2(max(t * rtCone * (wall ? uRtTexel.yw : uRtTexel.xz), vec2(1.0)));
        col = textureLod(uRtTex, vec3(lm, M1.w), lod.x).rgb * M0.rgb;
        h.irr = textureLod(uRtLight, vec3(lm, M1.w), lod.y).rgb * uRtLmScale;
      } else { vec4 k = rtBytes(v0.x) * w.x + rtBytes(v1.x) * w.y + rtBytes(v2.x) * w.z; col = k.rgb; h.irr = rtAmbient(pv, n) * k.a; }
      if (M1.z > ${f(RT_KIND.window - 0.5)}){ h.emit = col * ${f(WINDOW_SCALE)}; col = vec3(0.0); }
      // The glossy part: the blurred surroundings, as bright as they are at this place. Dark paint shows little else, so the glints of
      // lamps and floodlights are added there as an even sheen (M0.w).
      h.emit += rtEnv(reflect(rd, n)) / RT_PI * mix(vec3(0.045), col, metal) * clamp(dot(lampLight(pv), vec3(0.3, 0.6, 0.1)) / uEnvRef, 0.15, 1.6);
      h.albedo = col * (1.0 - metal) + M0.w;
    }
  }
  return found;
}

// The 'continue' matters: in a loop that can be left early, Direct3D's translator reads the shadow map without derivatives. For the
// same reason no branch stands around the call.
vec3 rtFloods(vec3 p, vec3 n){
  vec3 E = vec3(0.0);
  for (int i = 0; i < ${SPOT_N}; i++){
    vec3 L = vec3(0.0); float ds = 0.0, at = spotAtten(i, p, L, ds), c = dot(n, L);
    if (at < 1e-5 || c <= 0.0) continue;
    E += uSpotCol[i] * (at * c * spotShadow(i, p + n * (0.02 + 0.0016 * ds), 0.00002));
  }
  return E;
}
// The wash of the floodlights on their own fronts and the fill from the lit mist (lighting.js), so that a mirror image and bounced light show a wall as the eye sees it.
${SPILL_GLSL}
vec3 rtSpill(vec3 p, vec3 n){
  vec3 E = vec3(0.0);
  for (int k = 0; k < ${SPILL_N}; k++){
    vec3 d = uSpillAt[k].xyz - p; float c = dot(n, d) * inversesqrt(max(dot(d, d), 1e-4));
    E += uSpillCol[k] * (spillAt(p, k) * max(c, 0.0));
  }
  return E;
}
vec3 rtShade(RtHit h, vec3 p, vec3 rd){ liveNow = uLiveN > 0 ? liveAll(p) : vec4(1.0); return h.emit + h.albedo / RT_PI * (h.irr + rtFloods(p, h.n) + rtSpill(p, h.n)); }     // water, lamps and windows have no albedo
#endif
`;
