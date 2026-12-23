// Surfaces of the courtyard: paving, stone, render, paint, window glass and the evening sky.
// One shader ("surface") serves every textured material. Textures only hold what is smaller than about 30 cm; stains, damp,
// drip marks, masonry joints, puddles and frost are added in world space, so no pattern repeats.
//   <set>_n.jpg: R,G = normal xy (OpenGL), B = height      <set>_o.jpg: R = occlusion, G = roughness, B = mask of the set
//   surf_layers.jpg: seven 512 px layers under each other (0, 1 noise; 2 sandstone, 3 render, 4 crystals, 5 paint: fine detail for close views; 6 drops)
//   wx_*.jpg (lightmap UV): R = recesses where dirt collects, G = below a ledge that drips, B = kind of piece (stone tint, moulding, wall, frame)
import * as THREE from 'three';
import { patchMaterial } from './lighting.js';
import { FRAME_UNIFORMS } from './frame.js';
import { POOL_GLSL, POOL_UNIFORMS } from './poolmap.js';

// Close-up quality, shared by all materials: x relief steps on the paving (0 = off), y how far relief reaches (m),
// z how far the fine detail layer reaches (m), w frost and ice (0..1).
export const SURFACE_QUALITY = { value: new THREE.Vector4(10, 7, 5, 1) };
export function setSurfaceQuality({ relief = 10, reliefRange = 7, detailRange = 5, frost = SURFACE_QUALITY.value.w } = {}) { SURFACE_QUALITY.value.set(relief, reliefRange, detailRange, frost); }

// ------------------------------------------------------------------ the sets
// f: files, t: metres per tile, n: normal strength, r: roughness scale, c: colour, h: depth of the relief (m), b: beads of condensation
// d: fine layer [layer, tiles per metre, normal, colour]   w: weather [dirt in recesses, drip marks, tone, worn edges]
// m: masonry [course height, stone length, joint, paint flakes]   e: walls [damp foot, grime on ledges, water line, painted frames]
//    ground [water level in units of the height map, its variation, softness of the shore, coping strips]
const SETS = {
  cobble: { f: 'pave', t: 2, n: 1, r: 1, c: [1.16, 1.15, 1.13], h: 0.020, d: [2, 4.0, 0.42, 0.8], w: [1, 0, 0.10, 0], m: [0, 0, 0, 0], e: [0.40, 0.40, 0.07, 0] },
  granite: { f: 'gran', t: 1.5, n: 1, r: 1, c: [1.20, 1.21, 1.22], h: 0, d: [4, 5.0, 0.5, 0.8], w: [1, 0.5, 0.12, 0.8], m: [0, 0, 0, 0], e: [0.47, 0.20, 0.09, 1] },
  tile_blue: { f: 'tile_blue', t: 1.2, n: 0.8, r: 0.7, c: [1.75, 1.42, 1.32], h: 0, d: [5, 5, 0.10, 0.2], w: [0.7, 0, 0.05, 0], m: [0, 0, 0, 0], e: [1.35, 0.30, 0.10, 0] },
  plaster_yellow: { f: 'plas', t: 2.4, n: 0.36, r: 1, c: [1.12, 1.22, 1.02], h: 0, d: [3, 3.3, 0.30, 0.8], w: [0.75, 0.70, 0.10, 0.25], m: [0, 0, 0, 1], e: [0.7, 0.5, 0, 0] },
  stone_light: { f: 'lime', t: 2, n: 0.9, r: 1, c: [1.36, 1.35, 1.31], h: 0, d: [2, 4.0, 0.50, 0.6], w: [0.85, 0.42, 0.15, 0.9], m: [0.46, 1.05, 0.8, 0], e: [0.5, 0.8, 1, 1] },
  stone_grey: { f: 'lime', t: 2, n: 1.0, r: 1, c: [0.60, 0.565, 0.49], h: 0, d: [2, 4.0, 0.70, 1.0], w: [1.0, 0.75, 0.18, 0.8], m: [0.74, 1.55, 0.8, 0], e: [0.9, 0.8, 0, 0] },
  marble: { f: 'marble', o: 'orm', t: 2, n: 0.7, r: 0.9, c: [1, 1, 1], h: 0, d: [4, 5.0, 0.35, 0.6], w: [0.9, 0.5, 0.10, 0.5], m: [0, 0, 0, 0], e: [0.3, 0.3, 0, 0] },
  iron_green: { f: 'iron_green', o: 'orm', t: 1, n: 0.7, r: 0.85, c: [1.9, 1.42, 1.22], h: 0, d: [5, 5.0, 0.8, 1.0], w: [0.8, 0, 0.10, 0.6], m: [0, 0, 0, 0], e: [0, 0, 0, 0], b: 1 },
  iron_black: { f: 'iron_black', o: 'orm', t: 1, n: 0.7, r: 0.9, c: [1.2, 1.2, 1.2], h: 0, d: [5, 5.0, 0.8, 1.0], w: [0.8, 0, 0.10, 0.6], m: [0, 0, 0, 0], e: [0.30, 0.2, 0.1, 0], b: 0.6 },
  copper_dark: { f: 'copper_dark', o: 'orm', t: 2, n: 1, r: 0.8, c: [1, 1, 1], h: 0, d: [5, 4.0, 0.4, 0.5], w: [0.6, 0.3, 0.10, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0] },
  tile_dark: { f: 'tile_dark', o: 'orm', t: 1.2, n: 0.8, r: 0.8, c: [1.15, 0.80, 0.92], h: 0, d: [5, 5, 0.10, 0.2], w: [0.5, 0, 0.05, 0], m: [0, 0, 0, 0], e: [0, 0, 1, 0] },
  roof_zinc: { f: 'roof_zinc', o: 'orm', t: 2, n: 0.8, r: 0.8, c: [1, 1, 1], h: 0, d: [5, 3.0, 0.3, 0.4], w: [0.6, 0.3, 0.12, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0] },
  wood_door: { f: 'wood_door', o: 'orm', t: 1, n: 0.8, r: 0.9, c: [1, 1, 1], h: 0, d: [5, 4.0, 0.5, 0.6], w: [0.8, 0.3, 0.10, 0.4], m: [0, 0, 0, 0], e: [0.4, 0, 0, 0] },
  brass: { f: 'brass', o: 'orm', t: 0.5, n: 0.5, r: 0.8, c: [1, 1, 1], h: 0, d: [5, 6.0, 0.15, 0.2], w: [0.5, 0, 0.05, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0], b: 1 },
};
SETS.tile_blue.o = 'orm';
SETS.plaster_cream = { ...SETS.plaster_yellow, c: [1.24, 1.60, 3.55], m: [0, 0, 0, 0.6] };
SETS.tile_cream = { ...SETS.tile_dark, f: 'pool_tile', c: [1.26, 0.90, 0.60] };                    // pale yellow tiles of the statue platforms
SETS.iron_green.e = [0, 0, 0, 0];
// Things without a texture: [colour, roughness, metalness, sheen]. The models carry tint and shading in their vertex colours.
const PLAIN = { bark: [[0.046, 0.037, 0.029], 0.9], wood_white: [[0.66, 0.66, 0.68], 0.42], paint: [[1, 1, 1], 0.42], iron_white: [[0.72, 0.72, 0.70], 0.38], glass_off: [[0.70, 0.68, 0.62], 0.22],
  steel: [[0.62, 0.63, 0.64], 0.32, 0.9], rubber: [[1, 1, 1], 0.75], cloth_terry: [[1, 1, 1], 0.92, 0, 0.5], sign: [[1, 1, 1], 0.5] };
const TWO_SIDED = new Set(['cloth_terry']), FLOOR = new Set(['cobble', 'granite', 'tile_blue']);      // FLOOR: lies flat; pedestals and pool walls that belong to the ground mesh are shaded like walls
const METAL = { brass: 1, copper_dark: 0.6, roof_zinc: 0.6 };
const FRAME_PAINT = new THREE.Color(0.050, 0.036, 0.028);       // window frames of the wings: dark brown oil paint

// ------------------------------------------------------------------ GLSL
export const MACRO = /* glsl */`
  float bathHash(vec2 p){ p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
  float bathNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(bathHash(i), bathHash(i + vec2(1,0)), f.x), mix(bathHash(i + vec2(0,1)), bathHash(i + vec2(1,1)), f.x), f.y); }
  float bathMacro(vec3 p, vec3 n){ vec2 q = abs(n.y) > 0.6 ? p.xz : (abs(n.x) > abs(n.z) ? p.zy : p.xy);
    return 0.5 * bathNoise(q * 0.21 + 3.1) + 0.3 * bathNoise(q * 0.67) + 0.2 * bathNoise(q * 2.3); }
`;
const MACRO_APPLY = /* glsl */`{ float mm = bathMacro(vBathPos, vBathN); diffuseColor.rgb *= mix(0.86, 1.10, mm); }`;
// Loops of the towels, grain of rubber and paint: the noise and crystal layers projected from the side that faces the surface. uGrain: layer, repeats per metre, relief, contrast
const GRAIN_PARS = 'uniform vec4 uGrain, uSurfQ; uniform float uMipBias; uniform highp sampler2DArray uLayers;\n';
const GRAIN_APPLY = /* glsl */`
  { vec3 X = dFdx(vBathPos), Y = dFdy(vBathPos), n = abs(vBathN); float dist = length(vViewPosition), fine = 1.0 - smoothstep(uSurfQ.z * 0.35, uSurfQ.z * 1.2, dist);
    if (fine > 0.0 && uGrain.y > 0.0){ bool top = n.y > max(n.x, n.z), side = n.x > n.z; vec2 q = top ? vBathPos.xz : side ? vBathPos.zy : vBathPos.xy, qx = top ? X.xz : side ? X.zy : X.xy, qy = top ? Y.xz : side ? Y.zy : Y.xy;
      vec3 d = textureGrad(uLayers, vec3(q * uGrain.y, uGrain.x), qx * uGrain.y, qy * uGrain.y).rgb, T = top || !side ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 0.0, 1.0), B = top ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
      diffuseColor.rgb *= 1.0 + (d.z - 0.5) * 2.0 * uGrain.w * fine; normal = normalize(normal + mat3(viewMatrix) * (T * (d.x * 2.0 - 1.0) + B * (d.y * 2.0 - 1.0)) * uGrain.z * fine); } }`;
const GRAIN = { cloth_terry: [4, 9.0, 0.55, 0.45], rubber: [4, 6.0, 0.35, 0.25], paint: [5, 4.0, 0.10, 0.10], iron_white: [5, 4.0, 0.12, 0.15], bark: [2, 5.0, 0.35, 0.40], wood_white: [5, 3.0, 0.12, 0.12] };

// Bark: plates between long furrows that branch and join.
const BARK_APPLY = /* glsl */`
  { vec3 X = dFdx(vBathPos), Y = dFdy(vBathPos); float dist = length(vViewPosition), near = 1.0 - smoothstep(7.0, 22.0, dist);
    vec2 w = vBathN.xz * vBathN.xz; w /= w.x + w.y + 1e-3; const vec2 k = vec2(4.2, 0.72);                      // no branch: Direct3D wants its derivatives outside of one
      vec3 m = textureGrad(uLayers, vec3(vBathPos.zy * k, 0.0), X.zy * k, Y.zy * k).rgb * w.x + textureGrad(uLayers, vec3(vBathPos.xy * k + 0.37, 0.0), X.xy * k, Y.xy * k).rgb * w.y;
      float furrow = smoothstep(0.70, 0.97, 1.0 - abs(m.g * 2.0 - 1.0)), h = (0.35 * m.r - furrow) * 0.011 * near;
      diffuseColor.rgb *= mix(vec3(1.0), mix(vec3(1.45, 1.42, 1.38) * (0.60 + 0.80 * m.r), vec3(0.30, 0.27, 0.25), furrow), near);
      vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition), r1 = cross(sy, normal), r2 = cross(normal, sx); float det = dot(sx, r1);
      normal = normalize(abs(det) * normal - sign(det) * (dFdx(h) * r1 + dFdy(h) * r2)); }`;

const SURF_PARS = /* glsl */`
  varying vec3 vSurfUv;     // metres on the surface (along the wall, down), a shift for every placed prop
  uniform vec4 uSurfA;      // tiles per metre, normal strength, roughness scale, relief depth in metres
  uniform vec4 uSurfB;      // fine layer: index, tiles per metre, normal strength, colour strength
  uniform vec4 uSurfC;      // dirt in recesses, drip marks, tone variation, worn edges
  uniform vec4 uSurfD;      // course height, stone length, joint darkness, paint flakes
  uniform vec4 uSurfE;      // see SETS.e
  uniform vec4 uSurfF;      // beads of condensation, how much deep joints are shaded from low light
  uniform vec4 uSurfQ;      // SURFACE_QUALITY
  uniform vec3 uFramePaint, uDisc;
  uniform vec4 uPlan;       // middle of the half circles that the courses follow; statue drum: distance from the middle, half width, height
  uniform float uMipBias;
  uniform highp sampler2DArray uLayers;
  #ifdef BATH_WX
    uniform sampler2D uWx;
  #endif
  vec3 sNormal = vec3(0.0, 1.0, 0.0); float sRough = 0.8, sAo = 1.0, sHeight = 1.0;
  float sMicro(vec3 L){ return 1.0 - uSurfF.y * (1.0 - smoothstep(0.0, 0.5, L.y * 1.5 + (sHeight - 0.45) * 2.2)); }     // floodlights near the ground do not reach into the joints
  float sHash(float n){ return fract(sin(n * 12.9898 + 4.1414) * 43758.5453); }
  float sHash2(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
  vec3 sLayer(vec2 p, vec2 dx, vec2 dy, float k, float layer){ return textureGrad(uLayers, vec3(p * k, layer), dx * k, dy * k).rgb; }
  #ifdef BATH_GROUND
    // The setts lie in courses of 12.5 cm that follow the rims of the pools (and the round bases of the low lamps: uDisc). Every course takes another course of the texture,
    // shifted and perhaps mirrored; the borders lie in the sand of a joint, so nothing is cut and nothing repeats.
    // d: distance from the long axis, th, k: angle and straight run. Returns texture coordinates and the mirror sign.
    vec3 sCourse(float d, float th, float k){
      float v = d * 8.0, row = floor(v), rr = floor((row + 0.5) * 0.3926991 + 0.5) * 0.3183099;    // circumference = whole tiles
      float h = sHash(row), g = sHash(row + 37.7), sg = g > 0.5 ? 1.0 : -1.0;
      return vec3(sg * (th * rr + k) * 0.5 + g * 7.3, (floor(h * 16.0) + v - row) * 0.0625, sg);
    }
  #endif
`;

// Everything happens here; the later chunks only hand the results to three.js.
const SURF_MAIN = /* glsl */`
{
  vec3 P = vBathPos, Ng = normalize(vBathN) * (gl_FrontFacing ? 1.0 : -1.0);
  vec3 Px = dFdx(P), Py = dFdy(P), Nx = dFdx(Ng), Ny = dFdy(Ng);
  vec2 uv = vSurfUv.xy, Ux = dFdx(uv), Uy = dFdy(uv);
  float dist = length(vViewPosition), mb = exp2(uMipBias), fw = max(length(Px), length(Py));
  #ifdef BATH_WX
    vec3 wx = texture2D(uWx, vLightMapUv).rgb;
  #else
    vec3 wx = vec3(0.12, 0.25, 0.275);
    #ifdef USE_COLOR
      wx.r = clamp(1.3 - 1.4 * vColor.r, 0.0, 1.0);
    #endif
  #endif
  float turn = Ux.x * Uy.y - Ux.y * Uy.x < 0.0 ? -1.0 : 1.0;
  vec3 T = (Px * Uy.y - Py * Ux.y) * turn, B = (Py * Ux.x - Px * Uy.x) * turn;
  T -= Ng * dot(Ng, T); B -= Ng * dot(Ng, B);
  { float l = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-20)); T *= l; B *= l; }
  Px *= mb; Py *= mb; Ux *= mb; Uy *= mb;
  float up = smoothstep(0.55, 0.92, Ng.y);

  #ifdef BATH_GROUND
    vec3 g0 = sLayer(P.xz, Px.xz, Py.xz, 0.105, 0.0), g1 = sLayer(P.xz + 5.7, Px.xz, Py.xz, 0.61, 0.0);
    float pe = sPool(P.xz), splash = 1.0 - smoothstep(0.15, 3.2, pe + 1.6 * g0.g), low = g0.r * 0.6 + g0.g * 0.4 - 0.5;
    float level = uSurfE.x + uSurfE.y * low * 1.7 + 0.16 * splash - 0.30 * wx.r;                    // height of the water in the joints
    float zone = -1.0;                                                                                // paving: 1 near the pools and under the lamps, 0 further out
    if (uSurfA.w > 0.0){
      vec2 r = vec2(abs(P.x) > uPlan.x ? P.x - sign(P.x) * uPlan.x : 0.0, P.z), base = P.xz - sign(P.xz) * uDisc.xy; bool onDisc = dot(base, base) < uDisc.z * uDisc.z; if (onDisc) r = base;
      float d = max(length(r), 1e-3), side = P.z < 0.0 ? -1.0 : 1.0, th = r.x != 0.0 ? atan(r.y, r.x) : side * 1.5707963, k = onDisc || P.x > uPlan.x ? 0.0 : side * (uPlan.x - max(P.x, -uPlan.x));
      vec2 b = r / d, t = vec2(-b.y, b.x); zone = onDisc ? 1.0 : 1.0 - smoothstep(6.05, 6.15, pe);
      d += 0.011 * sin(P.x * 0.83 + 1.3 * sin(P.z * 0.61)) + 0.006 * sin(P.z * 1.7 + P.x * 1.1);              // laid by hand
      float near = 1.0 - smoothstep(uSurfQ.y * 0.55, uSurfQ.y, dist);
      vec2 sh = vec2(0.0); float zh = 0.0;
      if (near > 0.0 && uSurfQ.x > 0.5){
        vec3 V = normalize(cameraPosition - P); sh = -vec2(dot(V.xz, t), dot(V.xz, b)) / max(V.y, 0.12) * near;
        float lod = 0.5 * log2(max(length(Px.xz) * length(Py.xz), 1e-12)) + 10.0;                    // 1024 texels per metre
        float dz = uSurfA.w / uSurfQ.x, z = 0.0, over = 0.0;                                         // over: height of the ray above the stone
        zh = uSurfA.w;
        for (int i = 0; i < 24; i++){
          float h = (1.0 - max(textureLod(normalMap, sCourse(d + sh.y * z, th + sh.x * z / d, k).xy, lod).b, level)) * uSurfA.w - z;
          if (h <= 0.0){ zh = z + (over - h > 1e-5 ? h / (over - h) * dz : 0.0); break; }
          over = h; z += dz;
          if (z > uSurfA.w) break;
        }
      }
      vec3 c = sCourse(d + sh.y * zh, th + sh.x * zh / d, k);
      uv = c.xy * 2.0; Ux = vec2(c.z * dot(Px.xz, t), dot(Px.xz, b)); Uy = vec2(c.z * dot(Py.xz, t), dot(Py.xz, b));
      T = vec3(t.x, 0.0, t.y) * c.z; B = vec3(b.x, 0.0, b.y);
    }
  #endif

  vec2 tuv = uv * uSurfA.x, gx = Ux * uSurfA.x, gy = Uy * uSurfA.x;
  vec3 alb = textureGrad(map, tuv, gx, gy).rgb, nh = textureGrad(normalMap, tuv, gx, gy).rgb, orm = textureGrad(roughnessMap, tuv, gx, gy).rgb;
  vec2 nm = (nh.xy * 2.0 - 1.0) * uSurfA.y; float rough = orm.g * uSurfA.z, ao = orm.r;
  float fine = 1.0 - smoothstep(uSurfQ.z * 0.3, uSurfQ.z, dist);
  if (fine > 0.0){
    vec3 de = sLayer(uv, Ux, Uy, uSurfB.y, uSurfB.x);
    nm += (de.xy * 2.0 - 1.0) * uSurfB.z * fine; alb *= 1.0 + (de.z - 0.5) * 2.0 * uSurfB.w * fine; rough += (0.5 - de.z) * 0.25 * fine;
  }

  #ifdef BATH_GROUND
    // ---------------- paving and rims
    float kind = wx.b < 0.6 ? (wx.b - 0.275) * 0.9 : (sHash(floor(vSurfUv.x / 1.6)) - 0.5) * 0.22;
    if (zone >= 0.0) alb *= mix(vec3(0.98, 0.875, 0.755), vec3(1.05, 1.06, 1.08), zone);              // pale grey around the water, sandy brown behind the benches
    alb *= 1.0 + uSurfC.z * (low * 2.2 + (g1.g - 0.5) * 0.9) + kind;
    if (uSurfE.w > 0.5 && up > 0.5 && abs(P.x) > uPlan.x + 0.5 && pe < 0.75){                                  // two worn anti-slip strips on the seats of the rim
      float s = min(abs(pe - 0.26), abs(pe - 0.46)), a = 1.0 - smoothstep(0.013, 0.016 + fw, s); alb = mix(alb, vec3(0.42, 0.405, 0.375), a * 0.55); rough += 0.1 * a; }
    float dirt = clamp(wx.r * (0.45 + 1.1 * g1.g) * uSurfC.x, 0.0, 0.92);
    alb = mix(alb, vec3(0.075, 0.060, 0.043) * (0.6 + 0.8 * g1.r), dirt); ao *= 1.0 - 0.45 * wx.r;
    float film = smoothstep(0.0, uSurfE.z, level - nh.b) * up, damp = clamp(0.46 + 1.5 * low + 0.5 * splash + 0.9 * film, 0.0, 1.0);
    float cold = smoothstep(2.2, 6.0, pe) * uSurfQ.w, ice = smoothstep(0.56, 0.72, g0.g * 0.55 + g1.r * 0.45) * cold;
    float frost = cold * smoothstep(0.52, 0.86, g1.g + 0.25 * low) * smoothstep(0.42, 0.85, nh.b) * (1.0 - film) * up;
    // water fills the pores: darker and more saturated; standing water covers the grain
    float lu = dot(alb, vec3(0.3, 0.6, 0.1)); alb = mix(alb, max(mix(vec3(lu), alb, 1.25), 0.0) * mix(0.56, 0.42, film), damp);
    alb = mix(alb, vec3(0.46, 0.52, 0.58), ice * film * (0.12 + 0.34 * g1.g)); alb = mix(alb, vec3(0.60, 0.65, 0.70), frost * 0.34);
    rough = mix(rough, max(rough * 0.50, 0.24), damp); rough = mix(rough, 0.045, film); rough = mix(rough, 0.16 + 0.22 * g1.g, ice * film); rough = mix(rough, 0.85, frost * 0.7);
    nm *= 1.0 - film * (1.0 - 0.35 * ice) * 0.97; ao = mix(ao, 1.0, film * 0.85);
    bathFilm = film; bathDamp = damp; sHeight = max(nh.b, level);
  #else
    // ---------------- walls, trim and props
    vec2 q, qx, qy;
    if (abs(Ng.y) > 0.8){ q = P.xz; qx = Px.xz; qy = Py.xz; }
    else { q = vec2(uv.x + vSurfUv.z, -P.y); qx = vec2(Ux.x, Px.y); qy = vec2(Uy.x, Py.y); }
    vec3 w0 = sLayer(q, qx, qy, 0.13, 0.0), w1 = vec3(0.5, 0.5, 0.3);
    if (dist < 80.0){ vec2 k = vec2(1.0, 0.36); w1 = sLayer(q * k + 3.1, qx * k, qy * k, 0.62, 0.0); }
    float steep = 1.0 - smoothstep(0.55, 0.85, abs(Ng.y)), joint = 0.0, tint = 0.0, seal = 0.0;
    #ifdef BATH_WX
      if (wx.b < 0.6) tint = wx.b - 0.275;
      else if (wx.b < 0.93 && uSurfD.x > 0.0 && steep > 0.5){                                        // ashlar: courses with staggered upright joints
        bool wall = wx.b > 0.775; float row = wall ? floor(-q.y / uSurfD.x) : 7.0, fy = wall ? abs(fract(-q.y / uSurfD.x + 0.5) - 0.5) * uSurfD.x : 1.0;
        float x = q.x / uSurfD.y + sHash(row) * 5.0, cell = floor(x), e = min(abs(fract(x + 0.5) - 0.5) * uSurfD.y, fy), w = max(0.0035, 0.55 * fw);
        joint = (1.0 - smoothstep(w * 0.7, w * 1.7, e)) * min(1.0, 0.0065 / w) * uSurfD.z; tint = (sHash2(vec2(cell, row)) - 0.5) * 0.36;
      }
    #endif
    alb *= 1.0 + uSurfC.z * ((w0.r - 0.5) * 1.7 + (w1.g - 0.5) * 0.9) + tint * 0.85; alb *= mix(vec3(1.0), vec3(1.05, 0.99, 0.90), (w0.g - 0.5) * 2.0 * uSurfC.z * 3.0);
    if (uSurfD.w > 0.0){                                                                             // old paint lets go in a few places and shows the pale render
      float f = orm.b + (w1.g - 0.5) * 0.10, th = 1.10 - 0.30 * smoothstep(0.62, 0.92, w0.r) - 0.10 * smoothstep(1.6, 0.2, P.y) - 0.05 * wx.g, a = smoothstep(th, th + 0.012 + fw * 3.0, f);
      alb *= 1.0 - 0.30 * smoothstep(th - 0.05, th, f) * (1.0 - a); alb = mix(alb, vec3(0.52, 0.475, 0.385) * (0.85 + 0.3 * w1.r), a); rough = mix(rough, 0.92, a); }
    #ifdef BATH_WX
      if (uSurfE.w > 0.5 && max(abs(abs(P.x) - uPlan.y), abs(P.z)) < uPlan.z && P.y < uPlan.w + 0.02){   // round pedestals of the two bathers' statues: sealed joints, a stained lip, always damp from the spray
        float h = uPlan.w - P.y; seal = steep * smoothstep(0.35, 0.80, wx.r) * smoothstep(0.42, 0.50, h); joint = max(joint, seal * smoothstep(0.50, 0.74, w1.g) * 0.5);      // pale mortar, here and there a crack
        alb = mix(alb, vec3(0.43, 0.40, 0.34), seal * 0.55); alb *= mix(vec3(1.0), vec3(0.90, 0.97, 0.60), steep * smoothstep(0.50, 0.80, w0.g * 0.55 + w1.g * 0.45) * 0.75);      // a breath of moss
        alb *= mix(vec3(1.0), vec3(0.52, 0.43, 0.335), steep * (1.0 - smoothstep(0.28, 0.36, h)) * (0.50 + 0.50 * smoothstep(0.25, 0.75, w0.g * 0.35 + w1.g * 0.65)) * (0.3 + 0.7 * smoothstep(0.02, 0.13, h)));
        alb *= vec3(0.80, 0.765, 0.70); rough *= 0.86;
      }
    #endif
    // rain carries dirt over the edges of ledges and down the wall
    float often = smoothstep(0.34, 0.80, w0.r * 0.55 + w0.g * 0.25 + w1.g * 0.20), drip = smoothstep(0.16, 0.80, wx.g * uSurfC.y * (w1.b * 1.40 + 0.06 + 0.25 * w0.g) * (0.35 + 0.95 * often)) * steep;
    alb *= mix(vec3(1.0), vec3(0.46, 0.405, 0.34), drip * 0.80); rough -= 0.10 * drip;
    alb *= mix(vec3(1.0), vec3(0.80, 0.70, 0.575), smoothstep(0.45, 0.95, (1.0 - w0.g) * 0.55 + w1.g * 0.30 + wx.g * 0.35) * uSurfC.y * 0.75 * steep * step(0.001, uSurfD.x));   // iron-brown clouds in the limestone
    float dark = wx.r * (1.0 - 0.8 * seal), soot = clamp(dark * (0.40 + 1.05 * w1.g) * uSurfC.x, 0.0, 0.90); alb *= mix(vec3(1.0), vec3(0.30, 0.255, 0.21), soot); ao *= 1.0 - 0.35 * dark;
    alb *= mix(vec3(1.0), vec3(0.60, 0.585, 0.54), up * uSurfE.y * smoothstep(0.25, 0.8, w1.g * 0.6 + w0.g * 0.4));
    float foot = (1.0 - smoothstep(0.05, 0.7 + 1.1 * w0.r, P.y - 0.25 * w1.b)) * steep * uSurfE.x; alb *= mix(vec3(1.0), vec3(0.58, 0.555, 0.52), foot); rough *= 1.0 - 0.22 * foot;
    alb *= mix(vec3(1.0), vec3(0.26, 0.225, 0.19), joint); ao *= 1.0 - 0.5 * joint;
    if (uSurfE.z > 0.5 && P.y < 0.62 && steep > 0.5 && sPool(P.xz) < 0.55){                          // walls that stand in the pool: green growth above the tiles, lime where the water moves
      float y = P.y + 0.15, n = w1.g * 0.6 + w0.g * 0.4; alb *= mix(vec3(1.0), vec3(0.50, 0.50, 0.40), (1.0 - smoothstep(0.30, 0.50 + 0.25 * n, y)) * smoothstep(0.24, 0.31, y) * (0.35 + 0.65 * n));
      alb = mix(alb, vec3(0.42, 0.44, 0.42), (1.0 - smoothstep(0.004, 0.030 + 0.045 * n, y)) * smoothstep(-0.01, 0.01, y) * (0.15 + 0.40 * n)); rough *= mix(0.55, 1.0, smoothstep(0.1, 0.6, y)); }
    // arrises: rubbed pale where the surface bends outwards
    float bend = dot(Nx, Px) / max(dot(Px, Px), 1e-9) + dot(Ny, Py) / max(dot(Py, Py), 1e-9), worn = smoothstep(12.0, 60.0, bend * mb) * (1.0 - smoothstep(5.0, 16.0, dist)) * uSurfC.w * smoothstep(0.2, 0.7, w1.g);
    alb = mix(alb, alb * 1.28 + 0.02, worn);
    if (uSurfF.x > 0.0 && dist < 2.6){ vec3 be = sLayer(uv, Ux, Uy, 6.0, 6.0); float k = be.z * uSurfF.x * (1.0 - smoothstep(1.2, 2.6, dist)) * smoothstep(0.35, 0.6, w1.g + 0.25);
      nm = mix(nm, (be.xy * 2.0 - 1.0) * 1.2, k); rough = mix(rough, 0.05, k); alb *= 1.0 - 0.25 * k; }
    #ifdef BATH_WX
      if (uSurfE.w > 0.5 && wx.b > 0.93){ alb = uFramePaint * (0.8 + 0.4 * w1.g); rough = 0.40; nm *= 0.25; ao = max(ao, 0.75); }
    #endif
  #endif

  sNormal = normalize(T * nm.x - B * nm.y + Ng * sqrt(max(1.0 - dot(nm, nm), 0.06)));
  sRough = clamp(rough, 0.035, 1.0); sAo = ao;
  diffuseColor.rgb *= max(alb, 0.0);
}
`;
const SURF_AO = /* glsl */`
  reflectedLight.directDiffuse *= mix(1.0, sAo, 0.65); reflectedLight.directSpecular *= mix(1.0, sAo, 0.65); reflectedLight.indirectDiffuse *= sAo;
  #if defined( USE_ENVMAP ) && defined( STANDARD )
    reflectedLight.indirectSpecular *= computeSpecularOcclusion(saturate(dot(geometryNormal, geometryViewDir)), sAo, material.roughness);
  #endif
`;
const CHUNKS = [
  ['#include <map_fragment>', SURF_MAIN],
  ['#include <roughnessmap_fragment>', 'float roughnessFactor = sRough;'],
  ['#include <normal_fragment_maps>', 'normal = normalize(mat3(viewMatrix) * sNormal);'],
  ['#include <aomap_fragment>', SURF_AO],
];
// Swaps three's texture chunks for the surface shader, before patchMaterial() adds the lights.
function surfaceMaterial(m, lighting, opts) {
  patchMaterial(m, lighting, { ...opts, extraPars: (opts.extraPars || '') + SURF_PARS, vertexPars: 'varying vec3 vSurfUv;\n', vertexMain: `vSurfUv = vec3(uv, 0.0);
        #ifdef USE_INSTANCING
          vSurfUv.z = fract(dot(instanceMatrix[3].xz, vec2(0.371, 0.737))) * 9.0;
        #endif` });
  const base = m.onBeforeCompile;
  m.onBeforeCompile = (sh, r) => { for (const [a, b] of CHUNKS) sh.fragmentShader = sh.fragmentShader.replace(a, () => b); base(sh, r); sh.fragmentShader = sh.fragmentShader.replace('directLight.color = uSpotCol[i] * at * s;', 'directLight.color = uSpotCol[i] * at * s * sMicro(L);'); };
  return m;
}

// ------------------------------------------------------------------ windows
// Behind every window lies a room: a box with a picture of its inside, taken from the middle of the window. The view ray is
// followed to the wall of the box and looked up from there, so the room shifts correctly when one walks past.
// window_atlas2.jpg: hall of the apse 2048 x 768, below it eight rooms of 512 x 512.
// aWin: middle of the window, random number   aPane: middle of the pane relative to it (along the wall, up), half size   aHalf: half size of the window
const ROOMS = [[5, 5, 4, 1.55], [4, 4, 4, 1.55], [5, 6, 4, 1.5], [7, 11, 5, 1.7], [3.2, 16, 3.8, 1.6], [4, 4, 4, 1.55], [5, 7, 3.6, 1.6], [4.5, 4.5, 3.8, 1.4]];   // width, depth, height, height of the window's middle
const GLASS_PARS = MACRO + /* glsl */`
  varying vec4 vWin, vPane; varying vec2 vHalf; uniform vec4 uApse; uniform sampler2D uAtlas; uniform vec4 uRoom[8]; uniform vec4 uGlow; uniform float uMipBias; uniform highp sampler2DArray uLayers;     // uGlow.z: 1 when the glazing bars are part of the model, w: how far back the windows of the hall reach
  float gLine(float d, float w, float fw){ return 1.0 - smoothstep(w - 0.5 * fw, w + 0.5 * fw, abs(d)); }
  // o: point on the pane relative to the middle of the window (right, up), d: ray (right, up, inwards), box: half width, depth, floor, ceiling,
  // r: corner and size in the atlas, v: middle and range of the vertical slope, fw: size of a pixel on the pane, dist: distance of the pane
  vec3 roomLight(vec2 o, vec3 d, vec4 box, vec4 r, vec2 v, float fw, float dist, float blurry){
    d.z = max(d.z, 0.03); vec3 a = vec3(((d.x < 0.0 ? -box.x : box.x) - o.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), ((d.y < 0.0 ? box.z : box.w) - o.y) / (abs(d.y) < 1e-4 ? 1e-4 : d.y), box.y / d.z);
    float t = max(min(a.x, min(a.y, a.z)), 0.0); vec3 X = vec3(o, 0.0) + d * t; X.z = max(X.z, 0.04);
    float lod = clamp(log2(max(fw * (1.0 + t / dist) / X.z * r.z * 602.35, 1.0)) + blurry, 0.0, 6.0); vec2 e = exp2(lod) / vec2(2048.0, 1792.0);
    return textureLod(uAtlas, r.xy + clamp(vec2(0.5 + X.x / (X.z * 3.4), 0.5 - (X.y / X.z - v.x) / v.y) * r.zw, e, r.zw - e), lod).rgb;
  }
`;
const GLASS_MAIN = /* glsl */`
{
  vec3 N = normalize(vec3(vBathN.x, 0.0, vBathN.z)), T = vec3(N.z, 0.0, -N.x), V = normalize(vBathPos - cameraPosition), D = vBathPos - vWin.xyz;
  vec2 o = vec2(dot(D, T), D.y), pc = o - vPane.xy; vec3 d = vec3(dot(V, T), V.y, -dot(V, N)); float fw = max(length(dFdx(vBathPos)), length(dFdy(vBathPos))), dist = length(vViewPosition);
  // old glass: every pane sits a little askew and is never quite flat
  float pidSeed = bathHash(floor(vPane.xy * 40.0 + 0.5) * 0.0925 + floor(vWin.w * 512.0 + 0.5) * 0.1777);
  vec2 gq = o + vWin.w * 17.0, gx = dFdx(o) * 0.35, gy = dFdy(o) * 0.35; vec3 wob = textureGrad(uLayers, vec3(gq * 0.35, 0.0), gx, gy).rgb; vec2 wave = sin(gq.yx * vec2(5.3, 3.1) + vec2(2.0, 3.0) * sin(gq * vec2(2.3, 4.1) + pidSeed) + pidSeed * 9.0); float pid = pidSeed;
  vec2 bow = wave * 0.012, tilt = (vec2(pid, fract(pid * 57.3)) - 0.5) * 0.030;
  vec3 dd = vec3(d.xy + bow * 0.45, d.z); vec3 light = vec3(0.0), paint = vec3(0.0); float cover = 0.0, came = 0.0, shine = 1.0;
  vec2 ax = vBathPos.xz - uApse.xy; float ra = length(ax), H = vHalf.x;                      // H: half width of the window; an arched one springs from o.y = vHalf.y - H
  float edge = min(vPane.z - abs(pc.x), vPane.w - abs(pc.y));
  if (ra < uApse.z && ax.y > uGlow.w && vWin.y > 3.4){
    if (vWin.y < uApse.w){                                    // the tall windows of the apse hall
      float x = o.x, y = o.y - (vHalf.y - H), r = length(vec2(x, y)), R = H - 0.03;
      light = roomLight(vec2(x, o.y + 0.1), dd, vec4(4.3, 5.5, -4.6, 2.9), vec4(0.0, 0.0, 1.0, 0.4285714), vec2(0.3375, 1.275), fw, dist, 0.0);
      // broad white members, thin leads
      float f = max(gLine(y, 0.075, fw), gLine(r - R, 0.055, fw) * step(0.0, y)); f = max(f, gLine(abs(x) - R + 0.015, 0.055, fw) * step(y, 0.0)); f = max(f, gLine(o.y + vHalf.y - 0.025, 0.05, fw));
      if (y < 0.0) f = max(f, gLine(abs(x) - 0.5 * R, 0.050, fw));
      else { f = max(f, gLine(r - 0.36 * H, 0.060, fw)); float a = atan(y, x) * 2.8647890; if (r > 0.36 * H) f = max(f, gLine((a - floor(a + 0.5)) * r * 0.3490659, 0.034, fw)); }
      cover = f; float lw = max(0.0055, 0.5 * fw);
      float g = abs(x) / R * 6.0, l = y < 0.0 ? (abs(g - 3.0) < 0.5 ? 1.0 : abs(g - floor(g + 0.5)) * R / 6.0) : (r > 0.36 * H ? min(abs(r - 0.57 * H), abs(r - 0.77 * H)) : abs(abs(x) - 0.12 * H));
      came = (1.0 - smoothstep(lw * 0.6, lw * 1.6, l)) * min(1.0, 0.0065 / lw);
      light *= uGlow.x * mix(0.72, 1.0, smoothstep(1.02 * H, 0.75 * H, abs(x) + 0.12 * wob.r)); paint = vec3(0.60, 0.60, 0.63);
      if (uGlow.z > 0.5){ cover = 0.0; came = 0.0; }
    } else {                                                  // the drum above it is a lantern full of light
      light = vec3(1.0, 0.915, 0.755) * (0.80 + 0.26 * wob.r + 0.10 * smoothstep(-1.0, 1.0, o.y)) * uGlow.x * 0.92; float x = o.x;
      cover = H > 0.6 ? max(gLine(abs(x) - 0.60 * H, 0.045, fw), gLine(o.y + 0.36 * vHalf.y, 0.040, fw)) : 0.0; float lw = max(0.0055, 0.5 * fw);
      came = (1.0 - smoothstep(lw * 0.6, lw * 1.6, min(abs(abs(x) - 0.40 * H), abs(abs(x) - 0.80 * H)))) * min(1.0, 0.0065 / lw); paint = vec3(0.60, 0.60, 0.63);
      if (uGlow.z > 0.5){ cover = 0.0; came = 0.0; }
    }
  } else {
    float h = fract(vWin.w * 7.13), g = fract(vWin.w * 23.7); int i = int(floor(g * 7.999)); vec4 R = uRoom[i]; float n = float(i), flip = fract(vWin.w * 41.3) > 0.5 ? 1.0 : -1.0;
    vec4 cell = vec4(mod(n, 4.0) * 0.25, 0.4285714 + floor(n * 0.25) * 0.2857143, 0.25, 0.2857143);
    float ground = 1.0 - smoothstep(2.9, 3.1, vWin.y), on = h < mix(0.62, 0.45, ground) ? mix(0.30, 1.0, fract(h * 9.7)) : 0.045;
    light = roomLight(vec2(o.x * flip, o.y), vec3(dd.x * flip, dd.y, dd.z), vec4(R.x * 0.5, R.y, -R.w, R.z - R.w), cell, vec2(0.34, 3.4), fw, dist, ground * 3.0) * on * uGlow.y;
    light *= 0.55 + 0.45 * smoothstep(0.0, 0.10, edge); came = (1.0 - smoothstep(0.004, 0.010 + fw, edge)) * 0.8;
  }
  light *= 1.0 - 0.10 * wob.g;                                // dust and breath on the panes
  totalEmissiveRadiance = mix(light, vec3(0.0), max(cover, came * 0.72)); diffuseColor.rgb = mix(diffuseColor.rgb, paint, cover); roughnessFactor = mix(roughnessFactor, 0.45, cover);
  normal = normalize(mat3(viewMatrix) * normalize(N + (T * (tilt.x + bow.x * 0.6) + vec3(0.0, tilt.y + bow.y * 0.6, 0.0)) * (1.0 - cover)));
}
`;
// Finds the panes of a window mesh, groups touching ones into windows and stores what the shader needs at every vertex.
// gap: windows whose frames stand closer than this (metres) share one room behind them; for models with separate lights in one opening.
export function describeWindows(mesh, gap = 0) {
  const g = mesh.geometry, ix = g.index.array, A = g.attributes.position, nA = g.attributes.normal, n = A.count, v = new THREE.Vector3(), P = new Float32Array(n * 3), N = new Float32Array(n * 3), nm = new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld);
  for (let i = 0; i < n; i++) { v.fromBufferAttribute(A, i).applyMatrix4(mesh.matrixWorld).toArray(P, i * 3); v.fromBufferAttribute(nA, i).applyMatrix3(nm).setY(0).normalize().toArray(N, i * 3); }
  // panes: triangles that share vertices
  const root = Int32Array.from({ length: n }, (_, i) => i), find = i => { while (root[i] !== i) i = root[i] = root[root[i]]; return i; };
  for (let t = 0; t < ix.length; t += 3) { const a = find(ix[t]); root[find(ix[t + 1])] = a; root[find(ix[t + 2])] = a; }
  const panes = new Map(); for (let t = 0; t < ix.length; t++) { const i = ix[t], r = find(i); if (!panes.has(r)) panes.set(r, new Set()); panes.get(r).add(i); }
  const list = [...panes.values()].map(s => { const c = [0, 0, 0], a = [...s]; for (const i of a) for (let k = 0; k < 3; k++) c[k] += P[i * 3 + k] / a.length; return { a, c, w: null, n: a[0] }; });
  // windows: panes whose corners nearly touch
  const cells = new Map(), key = (x, y, z) => Math.round(x * 5) + ',' + Math.round(y * 5) + ',' + Math.round(z * 5), up = Int32Array.from({ length: list.length }, (_, i) => i), top = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  list.forEach((p, j) => { for (const i of p.a) for (let dx = -1; dx < 2; dx++) for (let dy = -1; dy < 2; dy++) for (let dz = -1; dz < 2; dz++) { const k = key(P[i * 3] + dx * 0.05, P[i * 3 + 1] + dy * 0.05, P[i * 3 + 2] + dz * 0.05), o = cells.get(k); if (o === undefined) cells.set(k, j); else up[top(j)] = top(o); } });
  let wins = new Map(); list.forEach((p, j) => { const r = top(j); if (!wins.has(r)) wins.set(r, []); wins.get(r).push(p); });
  if (gap > 0) {
    const B = [...wins.values()].map(w => { const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], m = [0, 0]; for (const p of w) for (const i of p.a) { m[0] += N[i * 3]; m[1] += N[i * 3 + 2]; for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], P[i * 3 + k]); hi[k] = Math.max(hi[k], P[i * 3 + k]); } } const l = Math.hypot(...m) || 1; return { w, lo, hi, n: [m[0] / l, m[1] / l], up: 0 }; });
    B.forEach((b, i) => b.up = i); const root2 = i => { while (B[i].up !== i) i = B[i].up; return i; };
    for (let i = 0; i < B.length; i++) for (let j = 0; j < i; j++) { const a = B[i], b = B[j]; if (a.n[0] * b.n[0] + a.n[1] * b.n[1] < 0.93) continue; let d = 0; for (let k = 0; k < 3; k++) d = Math.max(d, a.lo[k] - b.hi[k], b.lo[k] - a.hi[k]); if (d < gap) B[root2(i)].up = root2(j); }
    wins = new Map(); B.forEach((b, i) => { const r = root2(i); wins.set(r, (wins.get(r) || []).concat(b.w)); });
  }
  const aw = new Float32Array(n * 4), ap = new Float32Array(n * 4), ah = new Float32Array(n * 2);
  for (const w of wins.values()) {
    const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (const p of w) for (const i of p.a) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], P[i * 3 + k]); hi[k] = Math.max(hi[k], P[i * 3 + k]); }
    const c = lo.map((a, k) => (a + hi[k]) / 2), s = Math.sin(c[0] * 12.9898 + c[1] * 78.233 + c[2] * 37.719) * 43758.5453, seed = s - Math.floor(s); let wide = 0;
    for (const p of w) { const tx = N[p.n * 3 + 2], tz = -N[p.n * 3]; let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9;
      for (const i of p.a) { const a = (P[i * 3] - c[0]) * tx + (P[i * 3 + 2] - c[2]) * tz, b = P[i * 3 + 1] - c[1]; a0 = Math.min(a0, a); a1 = Math.max(a1, a); b0 = Math.min(b0, b); b1 = Math.max(b1, b); }
      wide = Math.max(wide, Math.abs(a0), Math.abs(a1)); for (const i of p.a) { aw.set([c[0], c[1], c[2], seed], i * 4); ap.set([(a0 + a1) / 2, (b0 + b1) / 2, (a1 - a0) / 2, (b1 - b0) / 2], i * 4); } }
    for (const p of w) for (const i of p.a) ah.set([wide, (hi[1] - lo[1]) / 2], i * 2);
  }
  g.setAttribute('aWin', new THREE.BufferAttribute(aw, 4)); g.setAttribute('aPane', new THREE.BufferAttribute(ap, 4)); g.setAttribute('aHalf', new THREE.BufferAttribute(ah, 2)); return wins.size;
}

// ------------------------------------------------------------------ materials
async function layerArray(ld) {                       // the layers of surf_layers.jpg as one array texture
  const t = await ld.tex('tex/surf_layers.jpg'), a = new THREE.DataArrayTexture(null, 1, 1, 1);
  const fill = im => {
    const S = im.width, n = Math.round(im.height / S), cv = document.createElement('canvas'); cv.width = S; cv.height = im.height; const g = cv.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0);
    a.dispose(); a.image = { data: new Uint8Array(g.getImageData(0, 0, S, im.height).data.buffer), width: S, height: S, depth: n }; a.needsUpdate = true;
  };
  a.format = THREE.RGBAFormat; a.wrapS = a.wrapT = THREE.RepeatWrapping; a.minFilter = THREE.LinearMipmapLinearFilter; a.magFilter = THREE.LinearFilter; a.generateMipmaps = true; a.anisotropy = 4;
  fill(t.image); t.userData.full = fill; t.dispose(); return a;      // full: called again when the picture has arrived in full size
}

// Frosted globe with the bulb inside: white-hot in the middle, golden towards the edge, as in photographs.
function lampGlass() {
  const m = new THREE.MeshBasicMaterial({ color: 0xffffff });
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vGlobeN, vGlobeV;\nvoid main() {').replace('#include <project_vertex>', `#include <project_vertex>
      { mat4 gm = modelMatrix;
      #ifdef USE_INSTANCING
        gm = modelMatrix * instanceMatrix;
      #endif
      vGlobeN = mat3(gm) * normal; vGlobeV = cameraPosition - (gm * vec4(position, 1.0)).xyz; }`);
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec3 vGlobeN, vGlobeV;\nvoid main() {').replace('#include <color_fragment>', `#include <color_fragment>
      { float c = clamp(dot(normalize(vGlobeN), normalize(vGlobeV)), 0.0, 1.0), bulb = smoothstep(0.66, 0.995, c);
        diffuseColor.rgb = vec3(1.0, 0.60, 0.125) * mix(1.7, 4.2, c * c) + vec3(1.0, 0.84, 0.58) * 24.0 * bulb * bulb; }`);
  };
  m.customProgramCacheKey = () => 'lampGlass'; return m;
}

export async function buildMaterials(ld, lighting, { ground, lightmaps, layout }) {
  const T = (p, o) => ld.tex('tex/' + p, o), lib = {}, v = layout.version > 1 ? '_v' + layout.version : '';        // v: files that belong to the model of this plan
  await Promise.all(Object.entries(SETS).map(async ([name, s]) => {
    const [a, n, o] = await Promise.all([T(`${s.f}_a.jpg`, { srgb: true }), T(`${s.f}_n.jpg`), T(`${s.f}_${s.o || 'o'}.jpg`)]);
    for (const t of [a, n, o]) t.repeat.setScalar(1 / s.t);
    lib[name] = { a, n, o };
  }));
  const [atlas, layers, wxWalls, wxGround, lmGround, lmWalls, clouds, signs] = await Promise.all([
    T('window_atlas2.jpg', { srgb: true, repeat: false, aniso: 1 }), layerArray(ld), T(`wx_walls${v}.jpg`, { repeat: false, aniso: 2 }), T(`wx_ground${v}.jpg`, { repeat: false, aniso: 2 }),
    lightmaps.ground ? ld.tex(lightmaps.ground, { srgb: true, repeat: false, aniso: 1 }) : null,
    lightmaps.walls ? ld.tex(lightmaps.walls, { srgb: true, repeat: false, aniso: 1 }) : null, T('clouds.jpg', { aniso: 4 }), layout.walk ? T('signs.webp', { srgb: true, repeat: false }) : null]);
  for (const t of [lmGround, lmWalls]) if (t) t.channel = 1;
  SKY_UNIFORMS.uClouds.value = clouds;
  // what the shaders need to know about the plan of the courtyard
  const st = layout.statues.find(s => s.node === 'statue_thermal'), low = layout.lamps_low?.[0], [ax, az, ar] = layout.court.apse || [0, -30, 15.5], poly = !!layout.pools.swim.pts;
  const pool = { ground: poly ? POOL_GLSL + 'float sPool(vec2 p){ return poolMap(p).x; }\n' : 'float sPool(vec2 p){ return poolEdge(p); }\n',
    walls: poly ? POOL_GLSL + 'float sPool(vec2 p){ return poolMap(p).x; }\n' : 'float sPool(vec2 p){ return abs(p.x) < 14.4 && p.y > -9.9 && p.y < -8.3 ? 0.0 : 9.0; }\n' };
  const plan = { uPlan: { value: new THREE.Vector4(layout.pools.thermal.cx, Math.abs(st.x), layout.platform ? layout.platform.lip_r + 0.3 : 2.1, st.pedestal_h) }, uDisc: { value: new THREE.Vector3(...(low ? [Math.abs(low[0]), Math.abs(low[1]), 1.9] : [0, 0, 0])) }, ...(poly ? POOL_UNIFORMS : {}) };
  const shared = { uLayers: { value: layers }, uSurfQ: SURFACE_QUALITY, uMipBias: FRAME_UNIFORMS.uMipBias, uFramePaint: { value: FRAME_PAINT } };
  const made = new Map(), v4 = (a, b, c, d) => ({ value: new THREE.Vector4(a, b, c, d) });

  // kind: 'ground' | 'walls' | 'prop'
  function material(name, kind, src) {
    const key = kind + ':' + name;
    if (made.has(key)) return made.get(key);
    let m; const lm = kind === 'ground' ? lmGround : kind === 'walls' ? lmWalls : null, set = SETS[name] || PLAIN[name] ? name : /^wood_/.test(name) ? 'wood_door' : name, s = SETS[set];
    if (s) {
      m = new THREE.MeshStandardMaterial({ map: lib[set].a, normalMap: lib[set].n, roughnessMap: lib[set].o, metalness: METAL[set] || 0, vertexColors: kind === 'prop' && !!src?.color });
      m.color.setRGB(...s.c);
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; m.defines = { ...m.defines, BATH_WX: '' }; }
      const floor = kind === 'ground' && FLOOR.has(name), g = floor ? ground(name) : {}; if (floor) m.defines = { ...m.defines, BATH_GROUND: '' };
      surfaceMaterial(m, lighting, { key, lampDiffuse: lm ? 0 : 1, extraPars: (g.extraPars || '') + pool[floor ? 'ground' : 'walls'], afterLights: g.afterLights,
        uniforms: { ...g.uniforms, ...shared, ...plan, uWx: { value: kind === 'ground' ? wxGround : wxWalls }, uSurfA: v4(1 / s.t, s.n, s.r, floor ? s.h : 0), uSurfB: v4(...s.d), uSurfC: v4(...s.w), uSurfD: v4(...s.m), uSurfE: v4(...s.e), uSurfF: v4(s.b || 0, floor && s.h ? 0.85 : 0, 0, 0) } });
    } else if (name === 'glass_window') {
      m = new THREE.MeshStandardMaterial({ color: 0x07090b, roughness: 0.05, metalness: 0, emissive: 0xffffff, envMapIntensity: 1.1 });
      patchMaterial(m, lighting, { key, uniforms: { ...shared, uAtlas: { value: atlas }, uRoom: { value: ROOMS.map(r => new THREE.Vector4(...r)) }, uGlow: WINDOW_GLOW, uApse: v4(ax, az, ar + 2.0, layout.court.apse_top ?? 9.5) },
        vertexPars: 'attribute vec4 aWin, aPane; attribute vec2 aHalf; varying vec4 vWin, vPane; varying vec2 vHalf;\n', vertexMain: 'vWin = aWin; vPane = aPane; vHalf = aHalf;', extraPars: GLASS_PARS, afterNormal: GLASS_MAIN });
    } else if (name === 'glass_lamp') m = lampGlass();
    else if (name === 'flood_lens') m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, 0.80, 0.42).multiplyScalar(60) });
    else if (name === 'flood_body') m = patchMaterial(new THREE.MeshStandardMaterial({ color: 0x17181a, roughness: 0.45, metalness: 0.4 }), lighting, { key });
    else if (name === 'glass_clear') m = new THREE.MeshStandardMaterial({ color: 0xaac4c4, roughness: 0.06, transparent: true, opacity: 0.16, depthWrite: false });
    else if (name === 'skin' || name === 'hair' || name === 'cloth' || name === 'foliage') {
      m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, vertexColors: true, roughness: name === 'skin' ? 0.42 : name === 'hair' ? 0.5 : 0.8, side: name === 'foliage' ? THREE.DoubleSide : THREE.FrontSide, sheen: name === 'cloth' ? 0.4 : 0 });
      patchMaterial(m, lighting, { key, afterNormal: name === 'skin' ? 'diffuseColor.rgb *= vec3(0.94, 1.0, 1.02);' : '', afterLights: name === 'skin' ? 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.35, 0.2) * 0.05 * lampLight(vBathPos);' : '' });
    } else if (name === 'fairy') m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, 0.56, 0.22).multiplyScalar(5) });
    else if (PLAIN[name]) {
      const [c, rough, metal = 0, sheen = 0] = PLAIN[name]; m = new (sheen ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial)({ roughness: rough, metalness: metal, vertexColors: kind === 'prop' && !!src?.color, side: TWO_SIDED.has(name) ? THREE.DoubleSide : THREE.FrontSide });
      m.color.setRGB(...c); if (sheen) { m.sheen = sheen; m.sheenRoughness = 0.8; m.sheenColor.setScalar(0.35); }
      if (name === 'sign') m.map = signs;
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; }
      patchMaterial(m, lighting, { key, lampDiffuse: lm ? 0 : 1, uniforms: { ...shared, uGrain: v4(...(GRAIN[name] || [0, 0, 0, 0])) }, extraPars: MACRO + GRAIN_PARS, afterNormal: (name === 'sign' ? '' : MACRO_APPLY) + (name === 'bark' ? BARK_APPLY : '') + GRAIN_APPLY });
    } else m = patchMaterial((src?.clone?.() ?? new THREE.MeshStandardMaterial({ color: 0x807868, roughness: 0.7 })), lighting, { key });
    m.name = key; made.set(key, m); return m;
  }
  WINDOW_GLOW.value.z = layout.walk ? 1 : 0; WINDOW_GLOW.value.w = layout.walk ? -2 : -8; material.shared = shared; return material;
}
// Brightness of the lit windows: x apse and drum, y other rooms.
export const WINDOW_GLOW = { value: new THREE.Vector4(1.35, 1.0, 0, -8) };

// ------------------------------------------------------------------ blue-hour sky
// The clouds are a computed picture (build/tex/m_sky.py) laid out as a flat layer overhead: two texture lookups per pixel.
export const SKY_UNIFORMS = { uClouds: { value: null }, uSkyTime: { value: 0 }, uSkyNight: { value: 0 }, uSkyGain: { value: 1 } };
export const SKY_GLSL = /* glsl */`
#ifndef BATH_SKY
#define BATH_SKY
uniform sampler2D uClouds; uniform float uSkyTime, uSkyNight, uSkyGain;
// v: unit direction, px: angle of a pixel in radians (0.02 for blurred reflections). Safe inside loops and branches.
vec3 skyLight(vec3 v, float px){
  float up = max(v.y, 0.0), h = up + 0.10; vec2 q = v.xz / h, w = vec2(uSkyTime * 0.0016, -uSkyTime * 0.0007);
  float g = px / (h * sqrt(h)), a = 0.128, b = 0.055;
  vec3 c1 = textureLod(uClouds, q * a + vec2(0.13, 0.41) + w, max(log2(g * a * 2048.0), 0.0)).rgb, c2 = textureLod(uClouds, q.yx * b + 0.3 + w.yx * 0.6, max(log2(g * b * 2048.0), 0.0)).rgb;
  float west = 0.5 + 0.5 * dot(normalize(v.xz + 1e-4), vec2(0.65, -0.76)), f = (c1.r - 0.5) * 1.05 + (c2.g - 0.5) * 1.25 + (c2.b - 0.5) * 0.9;
  f *= smoothstep(0.0, 0.16, up);
  vec3 c = mix(vec3(0.0139, 0.0582, 0.205), vec3(0.0058, 0.0301, 0.140), smoothstep(0.0, 0.9, up)) * (0.75 + 0.60 * west * pow(1.0 - up, 1.5) + 0.50 * exp(-up * 5.0));
  c *= exp(f * vec3(1.25, 1.08, 0.94)); c += vec3(0.020, 0.0165, 0.009) * exp(-up * 11.0);       // the glow of the city low down
  return c * mix(1.0, 0.10, uSkyNight) * uSkyGain;
}
#endif
`;
export function buildSky() {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: true, uniforms: { ...SKY_UNIFORMS, uTime: SKY_UNIFORMS.uSkyTime, uNight: SKY_UNIFORMS.uSkyNight },
    vertexShader: 'varying vec3 d; void main(){ d = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }',
    fragmentShader: `varying vec3 d;\n${SKY_GLSL}\nvoid main(){ vec3 v = normalize(d); gl_FragColor = vec4(skyLight(v, max(length(dFdx(v)), length(dFdy(v)))), 1.0); }` });
  const s = new THREE.Mesh(new THREE.SphereGeometry(200, 32, 20), m); s.frustumCulled = false; s.name = 'sky'; s.matrixAutoUpdate = false;
  s.renderOrder = 10; return s;                   // after everything opaque: most of the sky is covered
}

// ------------------------------------------------------------------ scanned statues
// Cream marble with honey-brown stains towards the feet, soot in the folds, thin dark veins and fine crystals close up.
export function marbleScan(m, lighting, material) {
  const base = material('marble', 'prop');
  return patchMaterial(m, lighting, { key: 'scan', uniforms: { ...material.shared, uMarble: { value: base.map } },
    extraPars: MACRO + 'uniform sampler2D uMarble; uniform vec4 uSurfQ; uniform float uMipBias; uniform highp sampler2DArray uLayers;', afterNormal: /* glsl */`
    { vec3 n = normalize(vBathN), w = pow(abs(n), vec3(4.0)); w /= w.x + w.y + w.z; vec3 p = vBathPos * 0.8, X = dFdx(vBathPos), Y = dFdy(vBathPos); float dist = length(vViewPosition);
      vec3 mc = texture2D(uMarble, p.zy).rgb * w.x + texture2D(uMarble, p.xz).rgb * w.y + texture2D(uMarble, p.xy).rgb * w.z;
      bool side = w.x > w.z; vec2 q = side ? vBathPos.zy : vBathPos.xy, qx = side ? X.zy : X.xy, qy = side ? Y.zy : Y.xy;
      vec3 l0 = textureGrad(uLayers, vec3(q * vec2(0.9, -0.42), 0.0), qx * vec2(0.9, 0.42), qy * vec2(0.9, 0.42)).rgb, l1 = textureGrad(uLayers, vec3(q * vec2(0.34, -1.15) + 0.37, 1.0), qx * vec2(0.34, 1.15), qy * vec2(0.34, 1.15)).rgb;
      float ao = texture2D(aoMap, vAoMapUv).r, y = vBathPos.y - 1.5, feet = 1.0 - smoothstep(0.10, 1.15, y + 0.5 * (l0.g - 0.5)), honey = smoothstep(0.42, 0.95, l0.r * 0.62 + 0.42 * feet + 0.10 * l0.b);
      vec3 c = min(mc * vec3(1.36, 1.33, 1.25), vec3(0.90)) * (0.90 + 0.20 * l0.g);
      c *= mix(vec3(1.0), vec3(0.86, 0.70, 0.49), honey * 0.85);                                      // iron in the stone, washed down over the years
      c *= mix(vec3(0.42, 0.34, 0.25), vec3(1.0), smoothstep(0.10, 0.80, ao + 0.12 * (l0.g - 0.5)));  // dust in the folds
      c *= mix(vec3(1.0), vec3(0.62, 0.60, 0.55), smoothstep(0.55, 0.95, n.y) * smoothstep(0.35, 0.8, l0.g) * 0.55);
      c *= mix(vec3(1.0), vec3(0.34, 0.27, 0.20), l1.g * 0.62 * (1.0 - w.y) * smoothstep(0.30, 0.65, l0.r + 0.2));
      float fine = 1.0 - smoothstep(uSurfQ.z * 0.3, uSurfQ.z, dist);
      if (fine > 0.0){ vec3 d = textureGrad(uLayers, vec3(q * 5.0, 4.0), qx * 5.0, qy * 5.0).rgb; c *= 1.0 + (d.z - 0.5) * 0.9 * fine; roughnessFactor += (0.5 - d.z) * 0.22 * fine;
        vec3 T = side ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0); normal = normalize(normal + mat3(viewMatrix) * (T * (d.x * 2.0 - 1.0) + vec3(0.0, d.y * 2.0 - 1.0, 0.0)) * 0.22 * fine * (1.0 - w.y)); }
      diffuseColor.rgb = c * mix(vec3(0.30, 0.26, 0.22), vec3(1.0), smoothstep(0.05, 0.95, vColor.r));      // vertex colours: where little of the sky is seen
      roughnessFactor = mix(roughnessFactor, 0.62, honey * 0.6); }`,
    // light bleeding through thin marble edges
    afterLights: 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.8, 0.6) * 0.03 * lampLight(vBathPos);' });
}
