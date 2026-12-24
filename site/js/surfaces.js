// Surfaces of the courtyard: paving, stone, render, paint, window glass and the evening sky.
// One shader ("surface") serves every textured material. Textures only hold what is smaller than about 30 cm; stains, damp,
// drip marks, masonry joints, puddles and frost are added in world space, so no pattern repeats.
//   <set>_n.jpg: R,G = normal xy (OpenGL), B = height      <set>_o.jpg: R = occlusion, G = roughness, B = mask of the set
//   surf_layers.jpg: seven 512 px layers under each other (0, 1 noise; 2 sandstone, 3 render, 4 crystals, 5 paint: fine detail for close views; 6 drops)
//   wx_*.jpg (lightmap UV): R = recesses where dirt collects, G = below a ledge that drips, B = kind of piece (stone tint, moulding, wall, frame)
import * as THREE from 'three';
import { patchMaterial, SPOT_N } from './lighting.js';
import { localLights } from './local_lights.js';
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
// g: stone [share of the texture's own contrast, level beds, pale and dark runs below ledges, clouds and stains]   av: mean colour of the texture, needed for g
// k: walls [darkening of recesses, how much of the occlusion stored in a prop counts, rust at the foot], ground [least roughness of damp stone, its darkening]
const SETS = {
  cobble: { f: 'pave', t: 2, n: 1, r: 1, c: [1.16, 1.15, 1.13], h: 0.020, d: [2, 4.0, 0.42, 0.8], w: [1, 0, 0.10, 0], m: [0, 0, 0, 0], e: [0.40, 0.40, 0.07, 0] },
  granite: { f: 'gran', t: 1.5, n: 0.8, r: 1, c: [1.66, 1.59, 1.40], h: 0, d: [4, 5.0, 0.4, 0.5], w: [0.8, 0.5, 0.20, 0.8], m: [0, 0, 0, 0], e: [0.25, 0.16, 0.07, 1], g: [0.6, 0, 0, 0], av: [0.291, 0.264, 0.235], k: [0.52, 0.72] },
  tile_blue: { f: 'tile_blue', t: 1.2, n: 0.8, r: 0.7, c: [1.75, 1.42, 1.32], h: 0, d: [5, 5, 0.10, 0.2], w: [0.7, 0, 0.05, 0], m: [0, 0, 0, 0], e: [1.35, 0.30, 0.10, 0] },
  plaster_yellow: { f: 'plas', t: 2.4, n: 0.36, r: 1, c: [1.12, 1.31, 1.45], h: 0, d: [3, 3.3, 0.20, 0.20], w: [0.12, 0.12, 0.08, 0.15], m: [0, 0, 0, 1], e: [0.45, 0.4, 0, 0], g: [0.55, 0, 0, 0], av: [0.560, 0.370, 0.111], k: [-0.45] },
  stone_light: { f: 'lime', t: 2, n: 0.6, r: 1, c: [1.50, 1.67, 1.80], h: 0, d: [2, 4.0, 0.30, 0.35], w: [0.45, 0.30, 0.12, 0.9], m: [0.46, 1.05, 0.7, 0], e: [0.5, 0.8, 1, 1], g: [0.42, 1, 1, 1], av: [0.478, 0.392, 0.297] },
  stone_grey: { f: 'lime', t: 2, n: 0.6, r: 1, c: [0.80, 0.89, 0.86], h: 0, d: [2, 4.0, 0.35, 0.40], w: [0.45, 0.35, 0.16, 0.8], m: [0.74, 1.55, 0.5, 0], e: [0.7, 0.8, 0, 0], g: [0.45, 0, 0, 1], av: [0.478, 0.392, 0.297] },
  marble: { f: 'marble', o: 'orm', t: 2, n: 0.7, r: 0.9, c: [1, 1, 1], h: 0, d: [4, 5.0, 0.35, 0.6], w: [0.9, 0.5, 0.10, 0.5], m: [0, 0, 0, 0], e: [0.3, 0.3, 0, 0] },
  iron_green: { f: 'iron_green', o: 'orm', t: 1, n: 0.7, r: 0.8, c: [3.7, 2.35, 1.95], h: 0, d: [5, 5.0, 0.5, 0.35], w: [0.5, 0, 0.06, 0.4], m: [0, 0, 0, 0], e: [0, 0, 0, 0], b: 1, g: [0.45, 0, 0, 0], av: [0.0152, 0.0496, 0.0499], k: [0.35, 0.30, 1] },
  iron_black: { f: 'iron_black', o: 'orm', t: 1, n: 0.7, r: 0.9, c: [1.2, 1.2, 1.2], h: 0, d: [5, 5.0, 0.8, 1.0], w: [0.8, 0, 0.10, 0.6], m: [0, 0, 0, 0], e: [0.30, 0.2, 0.1, 0], b: 0.6 },
  copper_dark: { f: 'copper_dark', o: 'orm', t: 2, n: 1, r: 0.7, c: [2.0, 3.0, 4.7], h: 0, d: [5, 4.0, 0.4, 0.5], w: [0.6, 0.3, 0.10, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0] },
  tile_dark: { f: 'tile_dark', o: 'orm', t: 1.2, n: 0.8, r: 0.8, c: [3.0, 2.2, 2.6], h: 0, d: [5, 5, 0.10, 0.2], w: [0.5, 0, 0.05, 0], m: [0, 0, 0, 0], e: [0, 0, 0.3, 0] },
  roof_zinc: { f: 'roof_zinc', o: 'orm', t: 2, n: 0.8, r: 0.8, c: [1, 1, 1], h: 0, d: [5, 3.0, 0.3, 0.4], w: [0.6, 0.3, 0.12, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0] },
  wood_door: { f: 'wood_door', o: 'orm', t: 1, n: 0.8, r: 0.9, c: [1, 1, 1], h: 0, d: [5, 4.0, 0.5, 0.6], w: [0.8, 0.3, 0.10, 0.4], m: [0, 0, 0, 0], e: [0.4, 0, 0, 0] },
  brass: { f: 'brass', o: 'orm', t: 0.5, n: 0.5, r: 0.8, c: [1, 1, 1], h: 0, d: [5, 6.0, 0.15, 0.2], w: [0.5, 0, 0.05, 0], m: [0, 0, 0, 0], e: [0, 0, 0, 0], b: 1 },
};
SETS.tile_blue.o = 'orm';
SETS.plaster_cream = { ...SETS.plaster_yellow, c: [1.24, 1.60, 3.55], m: [0, 0, 0, 0.6] };
SETS.roof_green = { ...SETS.roof_zinc, c: [0.40, 0.44, 0.33] };                                      // sheet domes of the two glass kiosks
SETS.urn_stone = { ...SETS.stone_light, n: 0.9, c: [1.36, 1.35, 1.31], d: [2, 4.0, 0.50, 0.6], w: [0.85, 0.42, 0.15, 0.9], m: [0.46, 1.05, 0.8, 0], g: undefined };      // urns and fountains are cast from washed gravel: speckled
SETS.tile_cream = { ...SETS.tile_dark, f: 'pool_tile', c: [1.26, 0.90, 0.60] };                    // pale yellow tiles of the statue platforms
SETS.iron_green.e = [0, 0, 0, 0];
// Things without a texture: [colour, roughness, metalness, sheen]. The models carry tint and shading in their vertex colours.
const PLAIN = { bark: [[0.046, 0.037, 0.029], 0.9], wood_white: [[0.66, 0.66, 0.68], 0.42], paint: [[1, 1, 1], 0.42], iron_white: [[0.72, 0.72, 0.70], 0.38], glass_off: [[0.70, 0.68, 0.62], 0.22],
  steel: [[0.62, 0.63, 0.64], 0.32, 0.9], rubber: [[1.67, 2.0, 2.5], 0.6], cloth_terry: [[1, 1, 1], 0.92, 0, 0.5], sign: [[1, 1, 1], 0.5], terracotta: [[1, 1, 1], 0.85] };
// What a wet floor mirrors while no rays are traced. The mirror image of the pools (water.js) takes the place of the environment map, with the
// share of light that a mirror ray brings (rt/rays.glsl.js), so that the paving looks the same with rays and without; where there is no mirror
// image the environment map stays. The lamps are cut out of that image, so each lamp post lays its own streak on the wet stones: one smooth
// highlight on the flat ground, as wide as the stones' domes scatter it (the flat normal, not the normal map: nothing glitters when the eye moves),
// broken by the joints and the dry patches. No shadows: a lamp behind a bench still shows.
const PAVE_LAMPS = 20;
const FLOOR_PARS = /* glsl */`uniform vec4 uPaveLamp[${PAVE_LAMPS}];      // the lamp posts: place of the globes, their light\n`;
const FLOOR_MIRROR = /* glsl */`
#ifndef BATH_RT
    if (vBathN.y > 0.5 && roughnessFactor < 0.8){
      float keep = 1.0 - smoothstep(0.55, 0.8, roughnessFactor);
      if (uReflInfo.w >= 0.5){
        vec3 share = EnvironmentBRDF(geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.roughness);
        vec3 image = mirrorSmear(vBathPos, inverseTransformDirection(normal, viewMatrix), 0.7 * roughnessFactor * roughnessFactor, 11.0, 2.2);      // 2.2: fronts and sky; the lamps are cut out of the image there (MIRROR_TOP in water.js)
        outgoingLight = max(outgoingLight + (image * share - reflectedLight.indirectSpecular) * keep, 0.0);
      }
      vec3 wv = normalize(cameraPosition - vBathPos); float r2 = roughnessFactor * roughnessFactor, nv = max(wv.y, 0.03), streak = 0.0;
      float a2 = max(r2 * r2 + 0.015 * (1.0 - bathFilm) * (1.0 - sLost), 0.003);                     // the domes that the roughness does not hold yet (see sLost)
      for (int j = 0; j < ${PAVE_LAMPS}; j++){
        vec3 l = uPaveLamp[j].xyz - vBathPos; float d2 = dot(l, l);
        if (d2 < 2500.0 && uPaveLamp[j].w > 0.0 && l.y > 0.0){
          l *= inversesqrt(d2); vec3 h = normalize(l + wv); float nl = l.y, nh = max(h.y, 0.0), q = nh * nh * (a2 - 1.0) + 1.0, c = 1.0 - max(dot(wv, h), 0.0), c2 = c * c;
          streak += uPaveLamp[j].w / d2 * nl * a2 / (PI * q * q) * 0.5 / max(nl * sqrt(a2 + (1.0 - a2) * nv * nv) + nv * sqrt(a2 + (1.0 - a2) * nl * nl), 1e-4) * (0.02 + 0.98 * c2 * c2 * c);
        }
      }
      outgoingLight += vec3(1.0, 0.70, 0.40) * (0.4 * streak * uLampGain * keep * mix(smoothstep(0.30, 0.65, sHeight), 1.0, bathFilm));      // 0.4: set by the picture with rays, where benches and railings shade part of it
    }
#endif`;
const TWO_SIDED = new Set(['cloth_terry']), FLOOR = new Set(['cobble', 'granite', 'tile_blue']);      // FLOOR: lies flat; pedestals and pool walls that belong to the ground mesh are shaded like walls
const METAL = { brass: 1, copper_dark: 0.25, roof_zinc: 0.6 };
// Places where the render has fallen off the walls of the old bath: x, y, z, half size in metres. Those of the left wing are where they are in his photograph.
const CHIPS = [[-37.83, 4.19, -25.05, 0.09], [-37.5, 3.75, -25.1, 0.17], [-36.29, 3.53, -25.25, 0.30], [-38.94, 2.52, -25.2, 0.24], [-39.8, 2.85, -25.2, 0.15], [-31.41, 2.99, -26.3, 0.13], [-31.41, 2.9, -26.62, 0.14], [-28.1, 3.54, -29.33, 0.26], [-27.62, 3.6, -29.42, 0.19],
  [-27.2, 3.54, -29.42, 0.10], [-26.6, 3.52, -29.42, 0.09], [-24.94, 3.02, -29.33, 0.24], [-24.9, 3.5, -29.33, 0.12], [-28.06, 2.8, -29.33, 0.24], [-27.49, 2.5, -29.42, 0.13], [28.9, 3.1, -29.33, 0.23], [28.2, 2.6, -29.42, 0.17], [24.9, 3.4, -29.42, 0.12], [32.2, 2.75, -26.4, 0.18], [37.2, 2.62, -25.25, 0.22], [38.7, 3.3, -25.2, 0.12], [57.95, 3.0, -26.95, 0.17]];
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
const GRAIN = { terracotta: [2, 6.0, 0.30, 0.22], cloth_terry: [4, 9.0, 0.55, 0.45], rubber: [4, 6.0, 0.35, 0.25], paint: [5, 4.0, 0.10, 0.10], iron_white: [5, 4.0, 0.12, 0.15], bark: [2, 5.0, 0.35, 0.40], wood_white: [5, 3.0, 0.12, 0.12] };

// Bark: plates between long furrows that branch and join.
const BARK_APPLY = /* glsl */`
  { vec3 X = dFdx(vBathPos), Y = dFdy(vBathPos); float dist = length(vViewPosition), near = 1.0 - smoothstep(7.0, 22.0, dist);
    vec2 w = vBathN.xz * vBathN.xz; w /= w.x + w.y + 1e-3; const vec2 k = vec2(4.2, 0.72);                      // no branch: Direct3D wants its derivatives outside of one
      vec3 m = textureGrad(uLayers, vec3(vBathPos.zy * k, 0.0), X.zy * k, Y.zy * k).rgb * w.x + textureGrad(uLayers, vec3(vBathPos.xy * k + 0.37, 0.0), X.xy * k, Y.xy * k).rgb * w.y;
      float furrow = smoothstep(0.70, 0.97, 1.0 - abs(m.g * 2.0 - 1.0)), h = (0.35 * m.r - furrow) * 0.011 * near;
      diffuseColor.rgb *= mix(vec3(1.0), mix(vec3(1.45, 1.42, 1.38) * (0.60 + 0.80 * m.r), vec3(0.30, 0.27, 0.25), furrow), near);
      vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition), r1 = cross(sy, normal), r2 = cross(normal, sx); float det = dot(sx, r1);
      normal = normalize(abs(det) * normal - sign(det) * (dFdx(h) * r1 + dFdy(h) * r2)); }`;

// Troughs of the oleanders: fired clay that has stood outdoors for years. The model gives one flat orange; here it gets clouds, water marks that run down,
// lime that comes out below the rim, a dark wet foot and soil. vTub: height above the foot (m), a number for each tub. vColor is kept as the shade at the foot and inside the rim.
const TERRA_APPLY = /* glsl */`
  { vec3 X = dFdx(vBathPos), Y = dFdy(vBathPos), an = abs(vBathN); bool top = an.y > 0.7, side = an.x > an.z;
    vec2 q = (top ? vBathPos.xz : side ? vBathPos.zy : vBathPos.xy) + vTub.y * 1.7, qx = top ? X.xz : side ? X.zy : X.xy, qy = top ? Y.xz : side ? Y.zy : Y.xy;
    vec3 a = textureGrad(uLayers, vec3(q * 0.9, 0.0), qx * 0.9, qy * 0.9).rgb, b = textureGrad(uLayers, vec3(q * vec2(4.3, 0.55), 1.0), qx * vec2(4.3, 0.55), qy * vec2(4.3, 0.55)).rgb;
    float h = vTub.x, shade = clamp(dot(vColor.rgb, vec3(0.3, 0.6, 0.1)) / 0.16, 0.25, 1.1), rim = smoothstep(0.275, 0.285, h);
    vec3 clay = mix(vec3(0.155, 0.078, 0.047), vec3(0.245, 0.115, 0.062), a.r) * (1.0 + 0.12 * rim);
    clay *= 1.0 - 0.30 * smoothstep(0.45, 0.80, b.g) * (1.0 - rim);                                               // water marks
    clay *= 1.0 - 0.35 * (1.0 - smoothstep(0.0, 0.02, abs(h - 0.270))) * (1.0 - rim);                             // dirt in the shade of the rim
    float bloom = smoothstep(0.35, 0.75, a.g * 0.6 + b.r * 0.4 + 0.55 * smoothstep(0.14, 0.27, h) - 0.25) * (1.0 - 0.6 * rim);      // lime
    clay = mix(clay, vec3(0.30, 0.27, 0.235) * (0.8 + 0.4 * a.b), 0.42 * bloom);
    float wet = (1.0 - smoothstep(0.03 + 0.06 * a.g, 0.07 + 0.10 * a.g, h)) * (top ? 0.0 : 1.0);                  // the foot stands in the wet
    clay = mix(clay, clay * vec3(0.50, 0.47, 0.46), wet); clay = mix(clay, vec3(0.045, 0.060, 0.030), 0.35 * wet * smoothstep(0.4, 0.8, b.b));
    float soil = top && h < 0.325 ? 1.0 : 0.0; clay = mix(clay, vec3(0.050, 0.038, 0.027) * (0.6 + 0.8 * a.r), soil);
    diffuseColor.rgb = clay * shade; roughnessFactor = mix(mix(mix(0.80, 0.92, bloom), 0.50, wet), 0.95, soil); }`;
// Leaves: the model's colours hold the shade inside the crown and go down to black there. Light still arrives inside a shrub, from the sky and through other leaves:
// the darkest are lifted. Green leaves differ from one to the next, some are yellowed. All of it is a matter of the place in the world, so nothing changes from picture to picture.
const LEAF_APPLY = /* glsl */`
  { float l = dot(vColor.rgb, vec3(0.3, 0.6, 0.1)), green = 1.0 - smoothstep(1.15, 1.40, vColor.r / max(vColor.g, 1e-3));
    vec3 hue = mix(vec3(1.05, 1.08, 0.30), vColor.rgb / max(l, 1e-3), smoothstep(0.004, 0.03, l));
    float n1 = bathNoise(vBathPos.xz * 9.0 + vBathPos.y * 5.3), n2 = bathNoise(vBathPos.zy * 6.1 + vBathPos.x * 3.7 + 7.7);
    hue = mix(hue * vec3(0.80, 1.03, 1.30), hue, smoothstep(0.35, 0.75, n1)); hue = mix(hue, hue * vec3(1.25, 1.02, 0.60), 0.8 * smoothstep(0.70, 0.85, n2));
    diffuseColor.rgb = mix(diffuseColor.rgb, hue * (l + 0.030 * exp(-l * 30.0)) * (0.85 + 0.30 * n1), green); }`;
const SURF_PARS = /* glsl */`
  varying vec3 vSurfUv;     // metres on the surface (along the wall, down), a shift for every placed prop
  uniform vec4 uSurfA;      // tiles per metre, normal strength, roughness scale, relief depth in metres
  uniform vec4 uSurfB;      // fine layer: index, tiles per metre, normal strength, colour strength
  uniform vec4 uSurfC;      // dirt in recesses, drip marks, tone variation, worn edges
  uniform vec4 uSurfD;      // course height, stone length, joint darkness, paint flakes
  uniform vec4 uSurfE;      // see SETS.e
  uniform vec4 uSurfF;      // beads of condensation, how much deep joints are shaded from low light; SETS.k
  uniform vec4 uSurfG;      // SETS.g
  uniform vec4 uSurfM;      // SETS.av, rust
  uniform vec4 uChips[${CHIPS.length}];      // where the render has come off the walls: place, size
  uniform vec4 uSurfQ;      // SURFACE_QUALITY
  uniform vec3 uFramePaint, uDisc, uGild;
  uniform vec4 uPlan;       // middle of the half circles that the courses follow; statue drum: distance from the middle, half width, height
  uniform float uMipBias;
  uniform highp sampler2DArray uLayers;
  #ifdef BATH_WX
    uniform sampler2D uWx;
  #endif
  vec3 sNormal = vec3(0.0, 1.0, 0.0); float sRough = 0.8, sAo = 1.0, sHeight = 1.0, sLost = 0.0;
  float sMicro(vec3 L){ return 1.0 - uSurfF.y * (1.0 - smoothstep(0.0, 0.5, L.y * 1.5 + (sHeight - 0.45) * 2.2)); }     // floodlights near the ground do not reach into the joints
  float sHash(float n){ return fract(sin(n * 12.9898 + 4.1414) * 43758.5453); }
  float sHash2(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
  float sLine(float x){ float i = floor(x), f = x - i; return mix(sHash(i), sHash(i + 1.0), f * f * (3.0 - 2.0 * f)); }      // noise along a line
  float sSeen(float fw, float n){ return 1.0 - smoothstep(0.45, 1.1, fw * n); }                    // fades lines, n of them per metre, before they are thinner than a pixel and flicker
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
  float dist = length(vViewPosition), mb = exp2(mix(0.5, uMipBias, smoothstep(-0.07, -0.01, P.y))), ub = max(1.0 / mb, 1.0), fw = max(length(Px), length(Py));      // mb: colour is read from a finer level than the drawn pixel asks for (lighting.js, sharpTextures); ub takes that back for relief, gloss and height, whose highlights would sparkle. Just above the water nothing is read finer: the temporal filter keeps little history there
  #ifdef BATH_WX
    vec3 wx = texture2D(uWx, vLightMapUv).rgb;
  #else
    vec3 wx = vec3(0.12, 0.25, 0.275);
    #ifdef USE_COLOR
      { float o = max(vColor.r, 0.03), k = mix(1.0, o, uSurfF.w); diffuseColor.rgb *= k / o; wx.r = clamp(1.3 - 1.4 * k, 0.0, 1.0); }      // thin bars were stored far too dark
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
        float dz = uSurfA.w / uSurfQ.x, z = 0.0, over = 0.0, tpm = float(textureSize(normalMap, 0).x) * uSurfA.x, la = length(Px.xz) * ub, lb = length(Py.xz) * ub;      // over: height of the ray above the stone; tpm: texels per metre of the picture that is there now (the small one first)
        float lod = max(max(0.5 * log2(max(la * lb, 1e-12)), log2(max(max(la, lb), 1e-6)) - 1.5) + log2(tpm), log2(max(length(sh) * dz * tpm, 1.0)) - 0.5);      // no finer than the pixel, nor than the steps of the ray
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
  vec3 alb = textureGrad(map, tuv, gx, gy).rgb, nh = textureGrad(normalMap, tuv, gx * ub, gy * ub).rgb, orm = textureGrad(roughnessMap, tuv, gx * ub, gy * ub).rgb;
  vec2 nm = (nh.xy * 2.0 - 1.0) * uSurfA.y; float rough = orm.g * uSurfA.z, ao = orm.r; if (uSurfG.x < 1.0) alb = mix(uSurfM.rgb, alb, uSurfG.x);
  float fine = 1.0 - smoothstep(uSurfQ.z * 0.3, uSurfQ.z, dist);
  if (fine > 0.0){
    vec3 de = sLayer(uv, Ux * ub, Uy * ub, uSurfB.y, uSurfB.x);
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
    float film = smoothstep(0.0, uSurfE.z, level - nh.b) * up, damp = clamp(0.46 + 1.5 * low + (uSurfE.w > 0.5 ? 0.22 : 0.5) * splash + 0.9 * film, 0.0, 1.0);
    float cold = smoothstep(2.2, 6.0, pe) * uSurfQ.w, ice = smoothstep(0.56, 0.72, g0.g * 0.55 + g1.r * 0.45) * cold;
    float frost = cold * smoothstep(0.52, 0.86, g1.g + 0.25 * low) * smoothstep(0.42, 0.85, nh.b) * (1.0 - film) * up;
    // water fills the pores: darker and more saturated; standing water covers the grain
    float lu = dot(alb, vec3(0.3, 0.6, 0.1)); alb = mix(alb, max(mix(vec3(lu), alb, 1.25), 0.0) * mix(uSurfF.w, 0.42, film), damp);
    alb = mix(alb, vec3(0.46, 0.52, 0.58), ice * film * (0.12 + 0.34 * g1.g)); alb = mix(alb, vec3(0.60, 0.65, 0.70), frost * 0.34);
    // a skin of water lies on the wettest stones: their tops carry the lamps as long broken streaks and the lit fronts as a dull sheen; damp stone without it stays dull, dry patches matte
    float skin = smoothstep(0.50, 0.92, damp) * (1.0 - film) * up;
    rough = mix(rough, max(rough * 0.50, uSurfF.z), damp); rough = mix(rough, uSurfF.z * (0.62 + 0.5 * g1.r), skin); rough = mix(rough, 0.045, film); rough = mix(rough, 0.16 + 0.22 * g1.g, ice * film); rough = mix(rough, 0.85, frost * 0.7);
    // far from the eye the domes of the stones fall between the pixels and the normal map goes flat: what they did to the image of a lamp goes into the roughness, so its streak stays long instead of shrinking to a spot.
    // By the angle a stone fills (as seen at 1080 lines: from about 6 m on, all of it at 13 m for a standing visitor), not by the pixel: the ray buffers are smaller than the picture and must get the same roughness.
    sLost = (1.0 - smoothstep(0.0010, 0.0047, 0.1 * max(cameraPosition.y - P.y, 0.05) / (dist * dist))) * (1.0 - film);
    rough = sqrt(sqrt(rough * rough * rough * rough + 0.015 * sLost * (1.0 - smoothstep(0.5, 0.8, rough))));      // 0.015: the tops tilt by about 5 degrees
    nm *= (1.0 - film * (1.0 - 0.35 * ice) * 0.97) * (1.0 - 0.3 * skin); ao = mix(ao, 1.0, film * 0.85);      // the skin evens out the grain, not the shape of the stone
    bathFilm = film; bathDamp = damp; sHeight = max(nh.b, level);
  #else
    // ---------------- walls, trim and props
    vec2 q = vec2(0.0), qx = vec2(0.0), qy = vec2(0.0);
    if (abs(Ng.y) > 0.8){ q = P.xz; qx = Px.xz; qy = Py.xz; }
    else { q = vec2(uv.x + vSurfUv.z, -P.y); qx = vec2(Ux.x, Px.y); qy = vec2(Uy.x, Py.y); }
    vec3 w0 = sLayer(q, qx, qy, 0.13, 0.0), w1 = vec3(0.5, 0.5, 0.3);
    if (dist < 80.0){ vec2 k = vec2(1.0, 0.36); w1 = sLayer(q * k + 3.1, qx * k, qy * k, 0.62, 0.0); }
    float steep = 1.0 - smoothstep(0.55, 0.85, abs(Ng.y)), joint = 0.0, tint = 0.0, seal = 0.0, stone = 0.0;
    #ifdef BATH_WX
      if (wx.b < 0.6) tint = wx.b - 0.275;
      else if (wx.b < 0.93 && uSurfD.x > 0.0 && steep > 0.5){                                        // ashlar: courses with staggered upright joints
        bool wall = wx.b > 0.775; float row = wall ? floor(-q.y / uSurfD.x) : 7.0, fy = wall ? abs(fract(-q.y / uSurfD.x + 0.5) - 0.5) * uSurfD.x : 1.0;
        float x = q.x / uSurfD.y + sHash(row) * 5.0, cell = floor(x), e = min(abs(fract(x + 0.5) - 0.5) * uSurfD.y, fy), w = max(0.0035, 0.55 * fw);
        joint = (1.0 - smoothstep(w * 0.7, w * 1.7, e)) * min(1.0, 0.0065 / w) * uSurfD.z; stone = sHash2(vec2(cell, row)); tint = (stone - 0.5) * 0.30; stone *= 40.0;
      }
    #endif
    alb *= 1.0 + uSurfC.z * ((w0.r - 0.5) * 1.7 + (w1.g - 0.5) * 0.9) + tint * 0.85; alb *= mix(vec3(1.0), vec3(1.05, 0.99, 0.90), (w0.g - 0.5) * 2.0 * uSurfC.z * 3.0);
    bool drum = uSurfE.w > 0.5 && max(abs(abs(P.x) - uPlan.y), abs(P.z)) < uPlan.z && P.y < uPlan.w + 0.02;
    if (uSurfG.y > 0.0){                                                                             // limestone: it lies in level beds, every stone comes from another place in the quarry
      float y = q.y + 0.055 * (w0.g - 0.5) + 0.018 * (w1.r - 0.5) + stone * 1.7, low = 1.0 - smoothstep(0.15, 1.5, P.y), high = smoothstep(4.0, 8.0, P.y);
      float beds = uSurfG.y * steep * (drum ? 0.12 : wx.b < 0.6 ? 0.35 : 1.0 - 0.45 * high), seam = (0.60 * sSeen(fw, 39.0) * smoothstep(0.60, 0.90, sLine(y * 39.0)) + 0.45 * sSeen(fw, 101.0) * smoothstep(0.66, 0.92, sLine(y * 101.0 + 3.7))) * smoothstep(0.15, 0.60, w1.g * 0.65 + orm.b * 0.35) + 0.9 * sSeen(fw, 26.0) * smoothstep(0.86, 0.97, sLine(y * 13.0 + 2.2)) * smoothstep(0.35, 0.60, w1.r);
      alb *= mix(vec3(1.0), (1.0 + 0.20 * (sLine(y * 6.3 + 9.1) - 0.5)) * mix(vec3(1.03, 1.0, 0.95), vec3(0.97, 1.0, 1.05), sLine(y * 3.1)) * (1.0 - 0.34 * min(seam, 1.0)), beds);
      // rain has washed lime and soot from the ledges: pale and dark runs side by side
      float x = q.x + 0.06 * (w1.r - 0.5), a = 0.45 * sLine(x * 1.7 + 3.1) + 0.33 * sLine(x * 6.1) + 0.22 * mix(0.5, sLine(x * 19.0 + 1.3), sSeen(fw, 19.0)), reach = (0.22 + 0.78 * smoothstep(0.05, 0.65, wx.g)) * uSurfG.z * steep * (drum ? 0.45 : 1.0);
      float pale = smoothstep(0.55, 0.74, a) * reach * (1.0 - 0.7 * high), grey = smoothstep(0.53, 0.72, 1.0 - a) * reach * (0.45 + 0.75 * w1.b);
      alb = mix(alb, mix(vec3(dot(alb, vec3(0.3, 0.6, 0.1))), alb, 0.55) * 1.22, 0.75 * pale); alb *= mix(vec3(1.0), vec3(0.58, 0.57, 0.61), min(grey * (1.0 + 0.5 * high), 1.0));
      // iron: brown clouds, most of them in the lower courses
      alb *= mix(vec3(1.0), vec3(0.80, 0.66, 0.52), smoothstep(0.48, 0.76, 0.40 * w0.g + 0.42 * w1.r + 0.18 * orm.b + 0.10 * low) * uSurfG.w * (drum ? 0.45 : 0.30 + 0.50 * low));
      if (abs(P.x) < 11.6 && P.z < -8.5 && P.z > -11.0 && P.y < 1.3 && Ng.z > 0.0){ vec2 e = min(abs(P.yy - vec2(0.215, 0.425)), abs(P.yy - vec2(0.605, 0.945))); float l = min(min(e.x, e.y), abs(P.y - 1.045)); joint = max(joint, (0.35 + 0.45 * w1.g) * (1.0 - smoothstep(0.0015 + 0.3 * fw, 0.0045 + 0.9 * fw, l)) * min(1.0, 0.007 / max(fw, 0.004))); }      // straight edges of the mouldings of the cascade
      joint = max(joint, 0.75 * smoothstep(0.30, 0.75, sLayer(q + 2.3, qx, qy, 0.31, 1.0).g) * smoothstep(0.50, 0.60, w0.r) * uSurfG.y);      // here and there a crack
    } else if (uSurfG.w > 0.0){                                                                      // smooth base of the building: grey clouds of damp, on the wings more than on the round hall
      float wing = smoothstep(12.0, 15.0, abs(P.x - 0.4)); alb *= mix(vec3(1.0), vec3(0.62, 0.585, 0.56), smoothstep(0.30, 0.74, 0.56 * w0.r + 0.24 * w0.g + 0.20 * w1.g) * uSurfG.w * mix(0.70, 1.0, wing) * steep);
      alb *= 1.0 + 0.30 * smoothstep(0.55, 0.64, 0.46 * w1.r + 0.30 * w0.g + 0.24 * orm.b) * wing * steep * uSurfG.w; }                      // and pale places where the skin of the stone has come off
    if (uSurfD.w > 0.0){                                                                             // old paint lets go in a few places and shows the pale render
      float f = orm.b + (w1.g - 0.5) * 0.10, th = 1.16 - 0.24 * smoothstep(0.70, 0.96, w0.r) - 0.10 * smoothstep(1.6, 0.2, P.y) - 0.05 * wx.g, a = smoothstep(th, th + 0.012 + fw * 3.0, f);
      alb *= 1.0 - 0.30 * smoothstep(th - 0.05, th, f) * (1.0 - a); alb = mix(alb, vec3(0.52, 0.475, 0.385) * (0.85 + 0.3 * w1.r), a); rough = mix(rough, 0.92, a);
      if (P.y < 5.0 && P.z < -20.0){                                                                 // and here the render itself has fallen off: grey mortar behind a broken edge
        float r = 9.0, z = 1.0; for (int i = 0; i < ${CHIPS.length}; i++){ vec3 e = (P - uChips[i].xyz) * vec3(0.82, 1.15, 0.82); float k = length(e) / uChips[i].w; if (k < r){ r = k; z = uChips[i].w; } }
        if (r < 2.2){ float e = 1.0 - r + 0.95 * (w1.r - 0.5) + 0.75 * (orm.b - 0.5) + 0.30 * (w1.g - 0.5), s = 0.03 + fw * 1.2 / z, hole = smoothstep(0.0, s, e);
          alb = mix(alb, vec3(0.200, 0.188, 0.172) * (0.75 + 0.45 * w1.g) * (1.0 - 0.60 * (1.0 - smoothstep(s, s + 0.030 / z, e))), hole); nm *= 1.0 + 1.5 * hole; rough = mix(rough, 0.95, hole); } } }
    #ifdef BATH_WX
      if (drum){   // round pedestals of the two bathers' statues: sealed joints, a stained lip, always damp from the spray
        float h = uPlan.w - P.y; seal = steep * smoothstep(0.35, 0.80, wx.r) * smoothstep(0.42, 0.50, h); joint = max(joint, seal * smoothstep(0.50, 0.74, w1.g) * 0.5);      // pale mortar, here and there a crack
        alb = mix(alb, vec3(0.43, 0.40, 0.34), seal * 0.55); alb *= mix(vec3(1.0), vec3(0.90, 0.95, 0.68), steep * smoothstep(0.50, 0.80, w0.g * 0.55 + w1.g * 0.45) * 0.50);      // a breath of moss
        alb *= mix(vec3(1.0), vec3(0.52, 0.43, 0.335), steep * (1.0 - smoothstep(0.28, 0.36, h)) * (0.50 + 0.50 * smoothstep(0.25, 0.75, w0.g * 0.35 + w1.g * 0.65)) * (0.3 + 0.7 * smoothstep(0.02, 0.13, h)));
        alb *= vec3(0.80, 0.765, 0.70); rough *= 0.86;
        float run = sSeen(fw, 71.0) * smoothstep(0.56, 0.74, sLine(q.x * 71.0)) * smoothstep(0.40, 0.70, sLine(q.x * 3.3 + 0.8)) * (1.0 - smoothstep(0.4, 1.0, h / (0.04 + 0.20 * sLine(q.x * 31.0 + 5.0) * (0.5 + w1.b)))) * steep; alb *= mix(vec3(1.0), vec3(0.27, 0.24, 0.20), run * 0.7);      // black runs over the edge of the lid
      }
    #endif
    // rain carries dirt over the edges of ledges and down the wall
    float often = smoothstep(0.34, 0.80, w0.r * 0.55 + w0.g * 0.25 + w1.g * 0.20), drip = smoothstep(0.16, 0.80, wx.g * uSurfC.y * (w1.b * 1.40 + 0.06 + 0.25 * w0.g) * (0.35 + 0.95 * often)) * steep;
    alb *= mix(vec3(1.0), vec3(0.46, 0.405, 0.34), drip * 0.80); rough -= 0.10 * drip;
    alb *= mix(vec3(1.0), vec3(0.80, 0.70, 0.575), smoothstep(0.45, 0.95, (1.0 - w0.g) * 0.55 + w1.g * 0.30 + wx.g * 0.35) * uSurfC.y * 0.75 * steep * step(0.001, uSurfD.x));   // iron-brown clouds in the limestone
    float dark = wx.r * (1.0 - 0.8 * seal), soot = clamp(dark * (0.40 + 1.05 * w1.g) * uSurfC.x * (1.0 + uSurfG.y * smoothstep(4.0, 8.0, P.y)), 0.0, 0.90); alb *= mix(vec3(1.0), vec3(0.30, 0.255, 0.21), soot); ao *= 1.0 - uSurfF.z * dark; if (uSurfF.z < 0.0) alb *= mix(vec3(1.0), vec3(0.50, 0.455, 0.40), max(smoothstep(0.58, 0.90, dark), 0.75 * (1.0 - steep)));      // render: thin dark lines in the grooves, dust on the ledges
    alb *= mix(vec3(1.0), vec3(0.60, 0.585, 0.54), up * uSurfE.y * smoothstep(0.25, 0.8, w1.g * 0.6 + w0.g * 0.4));
    if (P.y > 8.8 && P.y < 14.0){ vec3 e = vec3(P.x < 0.0 ? -37.62 : 37.92, P.x < 0.0 ? 11.74 : 11.54, -25.5) - P; float d = dot(e, e); if (d < 16.0) totalEmissiveRadiance += diffuseColor.rgb * alb * uGild * (max(dot(Ng, e) * inversesqrt(d), 0.0) * 0.7 + 0.3) * smoothstep(16.0, 4.0, d) / (d + 0.08); }      // the twin floodlights on the dome pavilions gild the stone beside them
    float foot = (1.0 - smoothstep(0.05, 0.7 + 1.1 * w0.r, P.y - 0.25 * w1.b)) * steep * uSurfE.x; alb *= mix(vec3(1.0), vec3(0.58, 0.555, 0.52), foot); rough *= 1.0 - 0.22 * foot;
    alb *= mix(vec3(1.0), vec3(0.26, 0.225, 0.19), joint); ao *= 1.0 - 0.5 * joint;
    if (uSurfE.z > 0.2 && P.y < 0.62 && steep > 0.5 && sPool(P.xz) < 0.55){                          // walls that stand in the pool: green growth above the tiles, lime where the water moves
      float y = P.y + 0.15, n = w1.g * 0.6 + w0.g * 0.4; alb *= mix(vec3(1.0), vec3(0.50, 0.50, 0.40), (1.0 - smoothstep(0.30, 0.50 + 0.25 * n, y)) * smoothstep(0.24, 0.31, y) * (0.35 + 0.65 * n));
      float lw = (0.030 + 0.045 * n) * uSurfE.z; alb = mix(alb, vec3(0.42, 0.44, 0.42), (1.0 - smoothstep(0.004, lw, y)) * smoothstep(-0.01, 0.01, y) * (0.15 + 0.40 * n) * (1.0 - smoothstep(0.5, 1.5, fw / lw))); rough *= mix(0.55, 1.0, smoothstep(0.1, 0.6, y)); }
    // arrises: rubbed pale where the surface bends outwards
    float bend = dot(Nx, Px) / max(dot(Px, Px), 1e-9) + dot(Ny, Py) / max(dot(Py, Py), 1e-9), worn = smoothstep(12.0, 60.0, bend * mb) * (1.0 - smoothstep(5.0, 16.0, dist)) * uSurfC.w * smoothstep(0.2, 0.7, w1.g);
    alb = mix(alb, alb * 1.28 + 0.02, worn);
    if (uSurfF.x > 0.0 && dist < 2.6){ vec3 be = sLayer(uv, Ux * ub, Uy * ub, 6.0, 6.0); float k = be.z * uSurfF.x * (1.0 - smoothstep(1.2, 2.6, dist)) * smoothstep(0.35, 0.6, w1.g + 0.25);
      nm = mix(nm, (be.xy * 2.0 - 1.0) * 1.2, k); rough = mix(rough, 0.05, k); alb *= 1.0 - 0.25 * k; }
    if (uSurfM.w > 0.0){                                                                             // painted iron in the open: wet and shiny where it looks up, rust creeps up from the foot
      rough *= 1.0 - 0.5 * up;
      if (P.y < 0.62){ vec3 fl = sLayer(uv, Ux * ub, Uy * ub, 2.1, 1.0); float y = P.y + 0.30 * (fract(vSurfUv.z * 3.17) - 0.22) + 0.22 * (w1.g - 0.5), a = smoothstep(0.0, 0.10, fl.r - smoothstep(-0.05, 0.22, y) * 0.95), b = smoothstep(0.0, 0.10, fl.r - 0.35 - smoothstep(0.02, 0.36, y) * 0.95) * (1.0 - a);
        alb = mix(alb, vec3(0.24, 0.23, 0.20) * (0.7 + 0.6 * w1.g), 0.6 * b * uSurfM.w); alb = mix(alb, mix(vec3(0.060, 0.030, 0.017), vec3(0.160, 0.092, 0.045), fl.b), a * uSurfM.w); rough = mix(rough, 0.85, max(a, 0.6 * b)); } }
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
  { float a = mix(1.0, min(sAo, 1.0), 0.65); reflectedLight.directDiffuse *= a; reflectedLight.directSpecular *= a; reflectedLight.indirectDiffuse *= sAo; }      // more than 1: a recess that the baked light has made too dark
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
// Windows that he photographed: x, y, z, reach in metres, state (the first entry that fits counts). All others are lit or dark by chance.
const WINDOWS = [[-35.46, 13.7, -34.7, 2.3, 3], [-40.16, 13.7, -30.06, 2.3, 1],                                             // left dome: towards the round hall bluish white, towards the pool dark
  [-39.95, 6.43, -25.58, 1.6, 2], [40.75, 6.43, -25.58, 1.6, 2], [-33.6, 4.14, -26.18, 1, 1], [-31.75, 4.3, -27.78, 1.1, 2],      // tall windows of both dome pavilions; the left pavilion
  [-29.35, 6.9, -29.7, 0.75, 2], [-26.09, 6.9, -29.6, 0.6, 2], [-22.82, 6.9, -29.6, 0.5, 2], [-21.8, 6.9, -29.7, 9.5, 1],  // wing between dome and round hall
  [-29.92, 1.08, -29.58, 0.9, 1], [-33.6, 1.08, -26.1, 1, 1], [-31.66, 1.08, -27.78, 1, 1], [-39.95, 1.16, -25.36, 1, 1],
  [5.47, 1.11, -14.87, 1, 4], [0.4, 1.11, -13.77, 1, 1], [-4.67, 1.11, -14.87, 1, 1],                                     // cellar of the round hall: one is lit
  [-46.4, 4.92, -26.23, 0.8, 2], [-50.8, 4.7, -27.1, 1.3, 2], [-55.56, 6.69, -26.95, 1.2, 2], [-59.53, 6.69, -26.95, 1.2, 2], [-63.5, 6.69, -26.95, 1.2, 2], [-59.5, 4.9, -27, 5.8, 1],      // block with the big arched windows, leisure side
  [-66.72, 4.85, -25.77, 0.9, 6], [-67.75, 4.85, -24.42, 0.9, 6], [-69.14, 4.85, -23.44, 0.9, 1], [-70.43, 5.08, -22.13, 1.2, 6],                                                          // its corner: curtains, light behind them
  [47.2, 3.13, -26.5, 0.2, 4], [47.2, 4.95, -26.23, 0.8, 2], [51.09, 4.8, -26.99, 0.6, 2], [52.2, 4.7, -27.1, 0.7, 1],                                                                  // terrace: open door, small window above it, double window
  [56.36, 6.69, -26.95, 1.2, 2], [56.4, 4.9, -27, 1.3, 1], [60.33, 6.69, -26.95, 1.2, 2], [59.67, 4.9, -27, 0.6, 1], [61, 4.9, -27, 0.7, 2], [64.3, 4.9, -27, 1.4, 5], [64.3, 6.69, -26.95, 1.2, 6],      // block with the big arched windows, thermal side
  [67.52, 4.85, -25.77, 0.9, 2], [68.56, 4.85, -24.43, 0.9, 1], [69.94, 4.85, -23.44, 0.9, 1]];
// State: colour of the light, room (see ROOMS) + half the share of the room's own colours. 0 by chance, 1 dark, 2 pale grey, 3 bluish white, 4 white, 5 orange, 6 pale yellow
const WINDOW_TONE = [[1, 1, 1, 0], [0.09, 0.10, 0.11, 6], [0.42, 0.42, 0.40, 5], [1.15, 1.42, 2.5, 6.05], [1.7, 1.65, 1.5, 6.1], [1.45, 1.10, 0.72, 1.49], [1.4, 1.3, 1.1, 5.49]];
// Openings without glass that show a room: x, y, z of the middle, width, height, facing the pools. The door of the terrace stands open.
export const DOORWAYS = [[47.2, 3.13, -26.5, 1.04, 2.26]];
const GLASS_PARS = MACRO + /* glsl */`
  varying vec4 vWin, vPane; varying vec2 vHalf; uniform vec4 uWinTone[${WINDOW_TONE.length}]; uniform vec4 uApse; uniform sampler2D uAtlas; uniform vec4 uRoom[8]; uniform vec4 uGlow, uPane; uniform vec3 uRoomDay; uniform float uMipBias; uniform highp sampler2DArray uLayers;     // uGlow.z: 1 when the glazing bars are part of the model, w: how far back the windows of the hall reach. uRoomDay: daylight in the rooms, uPane: how the glass mirrors a bright sky (both 0 from 16:19 on)
  float gLine(float d, float w, float fw){ return 1.0 - smoothstep(w - 0.5 * fw, w + 0.5 * fw, abs(d)); }
  // o: point on the pane relative to the middle of the window (right, up), d: ray (right, up, inwards), box: half width, depth, floor, ceiling,
  // r: corner and size in the atlas, v: middle and range of the vertical slope, fw: size of a pixel on the pane, dist: distance of the pane
  vec3 roomLight(vec2 o, vec3 d, vec4 box, vec4 r, vec2 v, float fw, float dist, float blurry){
    d.z = max(d.z, 0.03); vec3 a = vec3(((d.x < 0.0 ? -box.x : box.x) - o.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), ((d.y < 0.0 ? box.z : box.w) - o.y) / (abs(d.y) < 1e-4 ? 1e-4 : d.y), box.y / d.z);
    float t = max(min(a.x, min(a.y, a.z)), 0.0); vec3 X = vec3(o, 0.0) + d * t; X.z = max(X.z, 0.04);
    float lod = clamp(log2(max(fw * (1.0 + t / dist) / X.z * r.z * 602.35, 1.0)) + blurry, 0.0, 6.0); vec2 e = exp2(lod) / vec2(2048.0, 1792.0);
    return textureLod(uAtlas, r.xy + clamp(vec2(0.5 + X.x / (X.z * 3.4), 0.5 - (X.y / X.z - v.x) / v.y) * r.zw, e, r.zw - e), max(lod - log2(2048.0 / float(textureSize(uAtlas, 0).x)), 0.0)).rgb;      // lod counts in pixels of the full picture
  }
`;
const GLASS_MAIN = /* glsl */`
{
  vec3 N = normalize(vec3(vBathN.x, 0.0, vBathN.z)), T = vec3(N.z, 0.0, -N.x), V = normalize(vBathPos - cameraPosition), D = vBathPos - vWin.xyz;
  vec2 o = vec2(dot(D, T), D.y), pc = o - vPane.xy; vec3 d = vec3(dot(V, T), V.y, -dot(V, N)); float fw = max(length(dFdx(vBathPos)), length(dFdy(vBathPos))), dist = length(vViewPosition);
  float wst = floor(vWin.w * 0.5 + 0.25), wsd = vWin.w - 2.0 * wst;                          // state of the window (WINDOWS), its random number
  // old glass: every pane sits a little askew and is never quite flat
  float pidSeed = bathHash(floor(vPane.xy * 40.0 + 0.5) * 0.0925 + floor(wsd * 512.0 + 0.5) * 0.1777);
  vec2 gq = o + wsd * 17.0, gx = dFdx(o) * 0.35, gy = dFdy(o) * 0.35; vec3 wob = textureGrad(uLayers, vec3(gq * 0.35, 0.0), gx, gy).rgb; vec2 wave = sin(gq.yx * vec2(5.3, 3.1) + vec2(2.0, 3.0) * sin(gq * vec2(2.3, 4.1) + pidSeed) + pidSeed * 9.0); float pid = pidSeed;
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
      light *= (uGlow.x + 3.0 * uRoomDay) * mix(0.72, 1.0, smoothstep(1.02 * H, 0.75 * H, abs(x) + 0.12 * wob.r)); paint = vec3(0.60, 0.60, 0.63);
      if (uGlow.z > 0.5){ cover = 0.0; came = 0.0; }
    } else {                                                  // the drum above it is a lantern full of light
      light = vec3(1.0, 0.915, 0.755) * (0.80 + 0.26 * wob.r + 0.10 * smoothstep(-1.0, 1.0, o.y)) * (uGlow.x + 3.0 * uRoomDay) * 0.92; float x = o.x;
      cover = H > 0.6 ? max(gLine(abs(x) - 0.60 * H, 0.045, fw), gLine(o.y + 0.36 * vHalf.y, 0.040, fw)) : 0.0; float lw = max(0.0055, 0.5 * fw);
      came = (1.0 - smoothstep(lw * 0.6, lw * 1.6, min(abs(abs(x) - 0.40 * H), abs(abs(x) - 0.80 * H)))) * min(1.0, 0.0065 / lw); paint = vec3(0.60, 0.60, 0.63);
      if (uGlow.z > 0.5){ cover = 0.0; came = 0.0; }
    }
  } else {
    float h = fract(wsd * 7.13), g = fract(wsd * 23.7); int i = int(floor(g * 7.999)); vec4 tone = vec4(1.0, 1.0, 1.0, 0.5); if (wst > 0.5){ tone = uWinTone[int(wst + 0.5)]; i = int(floor(tone.w)); tone.w -= floor(tone.w); } vec4 R = uRoom[i]; float n = float(i), flip = fract(wsd * 41.3) > 0.5 ? 1.0 : -1.0;
    vec4 cell = vec4(mod(n, 4.0) * 0.25, 0.4285714 + floor(n * 0.25) * 0.2857143, 0.25, 0.2857143);
    float ground = 1.0 - smoothstep(2.9, 3.1, vWin.y), on = wst > 0.5 ? 1.0 : h < mix(0.62, 0.45, ground) ? mix(0.30, 1.0, fract(h * 9.7)) : 0.045;
    light = roomLight(vec2(o.x * flip, o.y), vec3(dd.x * flip, dd.y, dd.z), vec4(R.x * 0.5, R.y, -R.w, R.z - R.w), cell, vec2(0.34, 3.4), fw, dist, wst > 3.5 ? 0.0 : ground * 3.0); if (wst > 0.5) light = mix(vec3(dot(light, vec3(0.3, 0.6, 0.1))), light, 2.0 * tone.w); light *= on * uGlow.y * tone.rgb + uRoomDay;
    light *= 0.55 + 0.45 * smoothstep(0.0, 0.10, edge); came = (1.0 - smoothstep(0.004, 0.010 + fw, edge)) * 0.8;
  }
  light *= 1.0 - 0.10 * wob.g;                                // dust and breath on the panes
  totalEmissiveRadiance = mix(light, vec3(0.0), max(cover, came * 0.72)); diffuseColor.rgb = mix(diffuseColor.rgb, paint, cover); roughnessFactor = mix(roughnessFactor, 0.45, cover);
  if (uPane.w > 0.0){ metalnessFactor = uPane.w * (1.0 - max(cover, came * 0.72)); diffuseColor.rgb = mix(diffuseColor.rgb, uPane.rgb, metalnessFactor); }      // by day the dark panes mirror the sky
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
    const c = lo.map((a, k) => (a + hi[k]) / 2), s = Math.sin(c[0] * 12.9898 + c[1] * 78.233 + c[2] * 37.719) * 43758.5453, seed = s - Math.floor(s) + 2 * (WINDOWS.find(q => Math.hypot(c[0] - q[0], c[1] - q[1], c[2] - q[2]) < q[3])?.[4] || 0); let wide = 0;      // 0..1 by chance + 2 x state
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

// ------------------------------------------------------------------ what shines
// js/evening.js sets these. From 16:19 on everything is switched on, daylight is over and all of it is without effect.
export const LAMP_MAX = 32;
export const GLOW = {
  uLampAt: { value: Array.from({ length: LAMP_MAX }, () => new THREE.Vector3(1e4, 1e4, 1)) },     // x, z of every lamp, how far it is on
  uGlobe: { value: new THREE.Vector2(1, 0) },              // brightness of the bulbs for the camera; how much daylight shows on the glass (0: lamps need not be told apart)
  uLensOn: { value: Array.from({ length: SPOT_N + 2 }, () => new THREE.Vector3(1, 1, 1)) },       // lenses of the six floodlights; over the gates; on the pavilions
  uFairy: { value: new THREE.Vector2(1, 1) },              // how many firs are lit (0..1), brightness
  uSkyShine: { value: new THREE.Vector3() },               // radiance of white glass under the open sky
  uRoomDay: { value: new THREE.Vector3() }, uPane: { value: new THREE.Vector4() },                // windows: daylight inside; mirror colour of the panes and its share
};
const GILD = new THREE.Vector3(), GOLD = new THREE.Vector3(1.0, 0.70, 0.24).multiplyScalar(2.4);      // spill of the twin floodlights on the dome pavilions
const WORLD_VERT = `mat4 gm = modelMatrix;
      #ifdef USE_INSTANCING
        gm = modelMatrix * instanceMatrix;
      #endif
      vec3 gw = (gm * vec4(position, 1.0)).xyz;`;
// A small unlit material whose colour is worked out by `look` from what `vert` hands over.
function shining(color, key, uniforms, pars, vert, look) {
  const m = new THREE.MeshBasicMaterial({ color });
  m.onBeforeCompile = s => { Object.assign(s.uniforms, uniforms);
    s.vertexShader = s.vertexShader.replace('void main() {', pars[0] + '\nvoid main() {').replace('#include <project_vertex>', `#include <project_vertex>\n      { ${WORLD_VERT}\n      ${vert} }`);
    s.fragmentShader = s.fragmentShader.replace('void main() {', pars[1] + '\nvoid main() {').replace('#include <color_fragment>', `#include <color_fragment>\n      { ${look} }`); };
  m.customProgramCacheKey = () => key; return m;
}
// Frosted globe with the bulb inside: white-hot in the middle, golden towards the edge, as in photographs. Switched off it is
// white opal glass, lit by whatever is around it.
const BULB_MEAN = 0.2383;      // mean of the white-hot middle (bulb * bulb) over the disc of the globe
const lampGlass = lighting => { const { uLampVol, uVolMin, uVolSize, uVolWarp, uLampGain } = lighting.uniforms, V = 'varying vec3 vGlobeN, vGlobeV, vGlobeP; varying float vGlobeOn; uniform vec2 uGlobe;\n';
  return shining(0xffffff, 'lampGlass', { uLampAt: GLOW.uLampAt, uGlobe: GLOW.uGlobe, uSkyShine: GLOW.uSkyShine, uLampVol, uVolMin, uVolSize, uVolWarp, uLampGain }, [V + `uniform vec3 uLampAt[${LAMP_MAX}];`, V + 'uniform highp sampler3D uLampVol; uniform vec3 uVolMin, uVolSize, uSkyShine; uniform vec2 uVolWarp; uniform float uLampGain;'], `
      vGlobeN = mat3(gm) * normal; vGlobeV = cameraPosition - gw; vGlobeP = gw; vGlobeOn = 1.0;
      if (uGlobe.y > 0.0){ float near = 4.0; for (int i = 0; i < ${LAMP_MAX}; i++){ vec2 e = gw.xz - uLampAt[i].xy; float d = dot(e, e); if (d < near){ near = d; vGlobeOn = uLampAt[i].z; } } }`, `
        vec3 n = normalize(vGlobeN); float c = clamp(dot(n, normalize(vGlobeV)), 0.0, 1.0), bulb = smoothstep(0.66, 0.995, c);
        float far = smoothstep(0.3, 0.7, max(length(dFdx(n)), length(dFdy(n))) * c);                // a pixel as a share of the globe's radius: the middle is as wide as the radius
        diffuseColor.rgb = vec3(1.0, 0.60, 0.125) * mix(mix(1.7, 4.2, c * c), 2.95, far) + vec3(1.0, 0.84, 0.58) * 24.0 * mix(bulb * bulb, ${BULB_MEAN}, far);
        if (uGlobe.y > 0.0){
          vec3 q = vGlobeP + n * 0.3 - uVolMin, li = textureLod(uLampVol, vec3(q.x / uVolSize.x, q.z / uVolSize.z, log2(1.0 + max(q.y, 0.0) * uVolWarp.x) * uVolWarp.y), 0.0).rgb * uLampGain;
          diffuseColor.rgb = diffuseColor.rgb * (vGlobeOn * uGlobe.x) + uGlobe.y * (vec3(0.72, 0.71, 0.68) * li * (0.0796 * (0.95 + 0.55 * n.y)) + uSkyShine * ((0.03 + 0.5 * pow(1.0 - c, 5.0)) * smoothstep(-0.5, 0.6, n.y)));
        }`); };
// Glass of the floodlights. Each lens belongs to the floodlight next to it.
const lensGlass = lighting => shining(new THREE.Color(1.0, 0.80, 0.42).multiplyScalar(60), 'lensGlass', { uLensOn: GLOW.uLensOn, uSkyShine: GLOW.uSkyShine, uSpotPos: lighting.uniforms.uSpotPos },
  [`varying vec3 vLens; uniform vec3 uLensOn[${SPOT_N + 2}], uSpotPos[${SPOT_N}];`, 'varying vec3 vLens; uniform vec3 uSkyShine;'],
  `vLens = abs(gw.x) > 65.0 ? uLensOn[${SPOT_N}] : uLensOn[${SPOT_N + 1}]; float near = 6.0; for (int i = 0; i < ${SPOT_N}; i++){ vec3 e = gw - uSpotPos[i]; float d = dot(e, e); if (d < near){ near = d; vLens = uLensOn[i]; } }`,
  'diffuseColor.rgb = mix(diffuseColor.rgb, vec3(diffuseColor.r) * vec3(1.0, 0.95, 0.84), 0.8) * vLens * (cameraPosition.y < -0.15 ? 4.0 : 0.08) + uSkyShine * 0.5;');      // the glass glows; what burns out in a camera is drawn round by the glare below. In the mirror image of water and wet paving (camera below the water) the glass keeps its full light: water.js cutLamps() takes it from there. (The traced picture takes the colour without this factor)
// The glare round a floodlight: how a camera and an eye see it. Brightness falls with the square of the distance from the lens, as measured in his photographs.
// group: things with lenses in them, already in place. Returns one mesh, or null.
let glare = null;
export function lensGlare(group, lighting) {
  const P = [], N = [], C = [], I = [], v = new THREE.Vector3(), M = new THREE.Matrix4(), n3 = new THREE.Matrix3(); group.updateMatrixWorld(true);
  group.traverse(o => { if (!o.isMesh || !/flood_lens/.test(o.material.name)) return;
    const p = o.geometry.attributes.position, nm = o.geometry.attributes.normal, ix = o.geometry.index?.array, up = Int32Array.from({ length: p.count }, (_, i) => i), top = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; }, sets = new Map();
    for (let t = 0; t < (ix ? ix.length : p.count); t += 3) { const [a, b, c] = [0, 1, 2].map(k => ix ? ix[t + k] : t + k); up[top(b)] = top(a); up[top(c)] = top(a); }
    for (let t = 0; t < (ix ? ix.length : p.count); t++) { const i = ix ? ix[t] : t, r = top(i); if (!sets.has(r)) sets.set(r, new Set()); sets.get(r).add(i); }
    for (let k = 0; k < (o.isInstancedMesh ? o.count : 1); k++) { M.copy(o.matrixWorld); if (o.isInstancedMesh) { const q = new THREE.Matrix4(); o.getMatrixAt(k, q); M.multiply(q); } n3.getNormalMatrix(M);
      for (const s of sets.values()) { const c = new THREE.Vector3(), n = new THREE.Vector3(); let R = 0; for (const i of s) { c.addScaledVector(v.fromBufferAttribute(p, i).applyMatrix4(M), 1 / s.size); n.add(v.fromBufferAttribute(nm, i)); } n.applyMatrix3(n3).normalize(); for (const i of s) R = Math.max(R, v.fromBufferAttribute(p, i).applyMatrix4(M).distanceTo(c));      // R: from the middle of the lens to its corner
        const b = P.length / 3; for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { P.push(c.x, c.y, c.z); N.push(n.x, n.y, n.z); C.push(x, y, R); } I.push(b, b + 1, b + 2, b, b + 2, b + 3); } } });
  if (!I.length) return null; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('aCorner', new THREE.Float32BufferAttribute(C, 3)); g.setIndex(I);
  g.computeBoundingSphere(); g.boundingSphere.radius += 3;
  glare ||= new THREE.ShaderMaterial({ name: 'glare', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, premultipliedAlpha: true, side: THREE.DoubleSide, uniforms: { uLensOn: GLOW.uLensOn, uSpotPos: lighting.uniforms.uSpotPos },
    vertexShader: `attribute vec3 aCorner; varying vec3 q; varying vec3 vLens; uniform vec3 uLensOn[${SPOT_N + 2}], uSpotPos[${SPOT_N}];
      void main(){ vec3 to = cameraPosition - position; float d = length(to), near = 6.0, wing = 1.0;
        vLens = abs(position.x) > 65.0 ? uLensOn[${SPOT_N}] : uLensOn[${SPOT_N + 1}]; for (int i = 0; i < ${SPOT_N}; i++){ vec3 e = position - uSpotPos[i]; float r = dot(e, e); if (r < near){ near = r; vLens = uLensOn[i]; } }
        vLens *= smoothstep(-0.02, 0.40, dot(normal, to) / d) * (position.z < -26.2 && abs(position.x) > 55.0 ? 0.4 : 1.0);      // from behind there is nothing to see; the steam round the two on the wings glows by itself
        q = vec3(aCorner.xy, max(0.55 * aCorner.z, 0.0029 * d));      // z: radius of the burned point in metres: as wide as the lens, at least a third of a degree across (his photographs)
        vec4 p = viewMatrix * vec4(position, 1.0); p.xyz *= 1.0 - min(0.6, 0.25 * d) / d; p.xy += aCorner.xy * 2.2; gl_Position = projectionMatrix * p; }`,
    fragmentShader: `varying vec3 q; varying vec3 vLens; void main(){ float r = length(q.xy) * 2.2, k = max(1.0 - r / 2.2, 0.0), px = 2.2 * max(length(dFdx(q.xy)), length(dFdy(q.xy))), rho = max(q.z, 1.5 * px), dim = q.z * q.z / (rho * rho);      // never smaller than three pixels, with the same light in all
      vec3 burn = vec3(1.0, 0.92, 0.756) * 240.0 * dim * (1.0 - smoothstep(0.7 * rho, 1.3 * rho, r)) + vec3(1.0, 0.80, 0.45) * 12.0 * dim * exp(-r * r / (2.0 * rho * rho));      // white-hot and round, a golden rim
      if (cameraPosition.y < -0.15) burn = vec3(1.0, 0.94, 0.80) * 9.0 * exp(-r * r * 48.0);      // mirror image of water and wet paving: there the glass itself carries the light, as before
      gl_FragColor = vec4(vLens * (vec3(1.0, 0.60, 0.17) * (0.042 / (r * r + 0.012)) * k * k * (3.0 - 2.0 * k) + burn), 0.0); }` });
  const m = new THREE.Mesh(g, glare); m.name = 'glare'; m.renderOrder = 11; m.matrixAutoUpdate = false; return m;
}
// Fairy lights: the firs light up one after another.
const fairyGlass = () => shining(new THREE.Color(1.0, 0.56, 0.22).multiplyScalar(5), 'fairyGlass', { uFairy: GLOW.uFairy, uSkyShine: GLOW.uSkyShine }, ['varying float vFairy; uniform vec2 uFairy;', 'varying float vFairy; uniform vec3 uSkyShine;'],
  'float h = 0.7 * fract(sin(dot(gm[3].xz, vec2(12.9898, 78.233))) * 43758.5453); vFairy = smoothstep(h, h + 0.3, uFairy.x) * uFairy.y;', 'diffuseColor.rgb = diffuseColor.rgb * vFairy + uSkyShine * vec3(0.42, 0.38, 0.32);');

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
  // the lamp posts for the streaks on wet paving (FLOOR_MIRROR): the two globes of a post count as one light
  const paveLamps = { value: Array.from({ length: PAVE_LAMPS }, () => new THREE.Vector4(0, -100, 0, 0)) };
  { const posts = []; for (const q of localLights(layout)) { if (q.kind !== 'lamp' || q.pos[1] < 3.5) continue; const o = posts.find(p => Math.hypot(p.x - q.pos[0], p.z - q.pos[2]) < 1.6), w = q.color[0];
      if (o) { o.x = (o.x * o.w + q.pos[0] * w) / (o.w + w); o.z = (o.z * o.w + q.pos[2] * w) / (o.w + w); o.w += w; } else posts.push({ x: q.pos[0], y: q.pos[1], z: q.pos[2], w }); }
    posts.sort((a, b) => b.w - a.w).slice(0, PAVE_LAMPS).forEach((o, i) => paveLamps.value[i].set(o.x, o.y, o.z, o.w)); }
  const pool = { ground: poly ? POOL_GLSL + 'float sPool(vec2 p){ return poolMap(p).x; }\n' : 'float sPool(vec2 p){ return poolEdge(p); }\n',
    walls: poly ? POOL_GLSL + 'float sPool(vec2 p){ return poolMap(p).x; }\n' : 'float sPool(vec2 p){ return abs(p.x) < 14.4 && p.y > -9.9 && p.y < -8.3 ? 0.0 : 9.0; }\n' };
  const plan = { uPlan: { value: new THREE.Vector4(layout.pools.thermal.cx, Math.abs(st.x), layout.platform ? layout.platform.lip_r + 0.3 : 2.1, st.pedestal_h) }, uDisc: { value: new THREE.Vector3(...(low ? [Math.abs(low[0]), Math.abs(low[1]), 1.9] : [0, 0, 0])) }, ...(poly ? POOL_UNIFORMS : {}) };
  const chips = { value: CHIPS.map(c => new THREE.Vector4(...c)) }, gild = { get value() { return GILD.copy(GLOW.uLensOn.value[SPOT_N + 1]).multiply(GOLD); } }, shared = { uLayers: { value: layers }, uSurfQ: SURFACE_QUALITY, uMipBias: FRAME_UNIFORMS.uMipBias, uFramePaint: { value: FRAME_PAINT } };
  const made = new Map(), light = { ground: lmGround, walls: lmWalls }, v4 = (a, b, c, d) => ({ value: new THREE.Vector4(a, b, c, d) });
  // Where each statue stands: x, z, height of its foot (groups of the cascade: of the rocks they sit on), how far up the stains of the marble reach. world.js sets the last number to half the height of a single figure.
  const feet = { value: Array.from({ length: FEET }, (_, i) => { const s = layout.statues[i]; return s ? new THREE.Vector4(s.x, s.z, s.pedestal_h + (/group/.test(s.node) ? 0.2 : 0), 1.15) : new THREE.Vector4(1e4, 1e4, 1.5, 1.15); }) };

  // kind: 'ground' | 'walls' | 'prop'
  function material(name, kind, src) {
    if (kind === 'prop' && name === 'stone_light') name = 'urn_stone';
    const key = kind + ':' + (name === 'urn_stone' ? 'stone_light' : name);
    if (made.has(key)) return made.get(key);
    let m; const lm = light[kind] || null, set = SETS[name] || PLAIN[name] ? name : /^wood_/.test(name) ? 'wood_door' : name, s = SETS[set];
    if (s) {
      m = new THREE.MeshStandardMaterial({ map: lib[set].a, normalMap: lib[set].n, roughnessMap: lib[set].o, metalness: METAL[set] || 0, vertexColors: kind === 'prop' && !!src?.color });
      m.color.setRGB(...s.c);
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; m.defines = { ...m.defines, BATH_WX: '' }; }
      const floor = kind === 'ground' && FLOOR.has(name), g = floor ? ground(name) : {}; if (floor) m.defines = { ...m.defines, BATH_GROUND: '' };
      surfaceMaterial(m, lighting, { key, lampDiffuse: lm ? 0 : 1, extraPars: (g.extraPars || '') + pool[floor ? 'ground' : 'walls'] + (floor && g.afterLights ? FLOOR_PARS : ''), afterLights: floor && g.afterLights ? FLOOR_MIRROR : g.afterLights,
        uniforms: { ...g.uniforms, ...shared, ...plan, ...(floor ? { uPaveLamp: paveLamps } : {}), uWx: { value: kind === 'ground' ? wxGround : wxWalls }, uSurfA: v4(1 / s.t, s.n, s.r, floor ? s.h : 0), uSurfB: v4(...s.d), uSurfC: v4(...s.w), uSurfD: v4(...s.m), uSurfE: v4(...s.e), uSurfF: v4(s.b || 0, floor && s.h ? 0.85 : 0, s.k?.[0] ?? (floor ? 0.24 : 0.35), s.k?.[1] ?? (floor ? 0.56 : 1)), uSurfG: v4(...(s.g || [1, 0, 0, 0])), uSurfM: v4(...(s.av || [0, 0, 0]), s.k?.[2] || 0), uChips: chips, uGild: gild } });
    } else if (name === 'glass_window') {
      m = new THREE.MeshStandardMaterial({ color: 0x07090b, roughness: 0.05, metalness: 0, emissive: 0xffffff, envMapIntensity: 1.1 });
      patchMaterial(m, lighting, { key, uniforms: { ...shared, uAtlas: { value: atlas }, uRoom: { value: ROOMS.map(r => new THREE.Vector4(...r)) }, uWinTone: { value: WINDOW_TONE.map(t => new THREE.Vector4(...t)) }, uGlow: WINDOW_GLOW, uRoomDay: GLOW.uRoomDay, uPane: GLOW.uPane, uApse: v4(ax, az, ar + 2.0, layout.court.apse_top ?? 9.5) },
        vertexPars: 'attribute vec4 aWin, aPane; attribute vec2 aHalf; varying vec4 vWin, vPane; varying vec2 vHalf;\n', vertexMain: 'vWin = aWin; vPane = aPane; vHalf = aHalf;', extraPars: GLASS_PARS, afterNormal: GLASS_MAIN });
    } else if (name === 'glass_lamp') m = lampGlass(lighting);
    else if (name === 'flood_lens') m = lensGlass(lighting);
    else if (name === 'flood_body') m = patchMaterial(new THREE.MeshStandardMaterial({ color: 0x17181a, roughness: 0.45, metalness: 0.4 }), lighting, { key });
    else if (name === 'glass_clear') {
      m = new THREE.MeshStandardMaterial({ color: 0x1c2624, roughness: 0.05, transparent: true, opacity: 0.07, depthWrite: false, premultipliedAlpha: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor });      // the alpha of the picture is left alone: it carries the motion of the walkers (taa.js)
      m.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'float fr = pow(1.0 - clamp(abs(dot(normal, normalize(vViewPosition))), 0.0, 1.0), 4.0); outgoingLight *= 1.7; diffuseColor.a = opacity + 0.55 * fr;\n#include <opaque_fragment>').replace('#include <premultiplied_alpha_fragment>', ''); }; m.customProgramCacheKey = () => 'kiosk'; }
    else if (name === 'skin' || name === 'hair' || name === 'cloth' || name === 'foliage') {
      m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, vertexColors: true, roughness: name === 'skin' ? 0.42 : name === 'hair' ? 0.5 : 0.8, side: name === 'foliage' ? THREE.DoubleSide : THREE.FrontSide, sheen: name === 'cloth' ? 0.4 : 0 });
      patchMaterial(m, lighting, { key, extraPars: name === 'foliage' ? MACRO : '', afterNormal: name === 'skin' ? 'diffuseColor.rgb *= vec3(0.94, 1.0, 1.02);' : name === 'foliage' ? LEAF_APPLY : '',
        afterLights: name === 'skin' ? 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.35, 0.2) * 0.05 * lampLight(vBathPos);' : name === 'foliage' ? 'outgoingLight += diffuseColor.rgb * vec3(0.80, 1.0, 0.40) * 0.03 * lampLight(vBathPos);' : '' });      // leaves: a little light comes through from the other side
    } else if (name === 'fairy') m = fairyGlass();
    else if (PLAIN[name]) {
      const [c, rough, metal = 0, sheen = 0] = PLAIN[name]; m = new (sheen ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial)({ roughness: rough, metalness: metal, vertexColors: kind === 'prop' && !!src?.color, side: TWO_SIDED.has(name) ? THREE.DoubleSide : THREE.FrontSide });
      m.color.setRGB(...c); if (sheen) { m.sheen = sheen; m.sheenRoughness = 0.8; m.sheenColor.setScalar(0.35); }
      if (name === 'sign') m.map = signs;
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; }
      const tub = name === 'terracotta';
      patchMaterial(m, lighting, { key, lampDiffuse: lm ? 0 : 1, uniforms: { ...shared, uGrain: v4(...(GRAIN[name] || [0, 0, 0, 0])) }, extraPars: MACRO + GRAIN_PARS + (tub ? 'varying vec2 vTub;\n' : ''), afterNormal: (name === 'sign' || tub ? '' : MACRO_APPLY) + (name === 'bark' ? BARK_APPLY : '') + (tub ? TERRA_APPLY : '') + GRAIN_APPLY,
        ...(tub ? { vertexPars: 'varying vec2 vTub;\n', vertexMain: `vTub = vec2(position.y, 0.0);
        #ifdef USE_INSTANCING
          vTub = vec2(position.y * length(instanceMatrix[1].xyz), fract(dot(instanceMatrix[3].xz, vec2(0.371, 0.737))) * 9.0);
        #endif` } : {}) });
    } else m = patchMaterial((src?.clone?.() ?? new THREE.MeshStandardMaterial({ color: 0x807868, roughness: 0.7 })), lighting, { key });
    m.name = key; made.set(key, m); return m;
  }
  WINDOW_GLOW.value.z = layout.walk ? 1 : 0; WINDOW_GLOW.value.w = layout.walk ? -2 : -8; material.shared = shared; material.light = light; material.made = made; material.feet = feet; return material;      // light, made: light_layers.js puts other lightmaps in place
}
const FEET = 6;                                    // statues that marbleScan() can tell apart
// Brightness of the lit windows: x apse and drum, y other rooms.
export const WINDOW_GLOW = { value: new THREE.Vector4(1.35, 1.0, 0, -8) };

// ------------------------------------------------------------------ the sky, from daylight to night
// The clouds are a computed picture (build/tex/m_sky.py) laid out as a flat layer overhead: two texture lookups per pixel. The colours come
// from the table of js/evening.js; the numbers here are the blue hour at 16:19.
export const SKY = {
  // Brightness measured in his photographs against the lit walls: towards the afterglow (behind Leda) five times as bright as over the swimming pool.
  low: [0.0068, 0.0218, 0.0880], top: [0.0035, 0.0157, 0.0850],      // colour at the horizon and overhead
  side: 17.0, rim: 0.31,                                          // the afterglow in the south, brighter close to the horizon
  puff: [0.90, 0.85, 0.85, 1.25], vary: [1.75, 1.55, 1.30],       // share of the four layers of cloud (torn, torn and larger, broad, middle); how strongly they change the brightness of each colour
  blur: 1.8, calm: 0.16,                                          // finest detail of the clouds (level of the texture); how much of them is left away from the afterglow
  city: [0.022, 0.019, 0.018], spread: 5.5,                       // glow low over the roofs, how fast it fades upwards
  // while the sun is near the horizon: the deck of clouds ends low down, and the crests of the clouds catch its light
  amount: 0, gap: 0, torn: 1, soft: 0.1, reach: 3, steep: 4,         // strength, sine of the height of the clear strip, how torn and how soft its edge is, how fast the light on the clouds and the glow fade upwards
  glow: [0, 0, 0], haze: [0, 0, 0], lit: [0, 0, 0], rose: [0, 0, 0],   // clear strip near the sun and elsewhere; crests near the sun and farther away
};
const v3 = a => ({ value: new THREE.Vector3(...a) }), v3w = (a, w) => ({ value: new THREE.Vector4(...a, w) });
export const SKY_UNIFORMS = { uClouds: { value: null }, uSkyTime: { value: 0 }, uSkyLow: v3w(SKY.low, SKY.side), uSkyTop: v3w(SKY.top, SKY.rim), uSkyPuff: { value: new THREE.Vector4(...SKY.puff) }, uSkyVary: v3(SKY.vary), uSkyForm: { value: new THREE.Vector2(SKY.blur, SKY.calm) }, uSkyCity: v3w(SKY.city, SKY.spread),
  uSkySun: { value: new THREE.Vector4(1, 0, 0, 0) }, uSkyEdge: { value: new THREE.Vector4(1, 0.1, 3, 4) }, uSkyGlow: v3(SKY.glow), uSkyHaze: v3(SKY.haze), uSkyLit: v3(SKY.lit), uSkyRose: v3(SKY.rose) };
export const SKY_GLSL = /* glsl */`
#ifndef BATH_SKY
#define BATH_SKY
uniform sampler2D uClouds; uniform float uSkyTime;
uniform vec4 uSkyLow, uSkyTop, uSkyPuff, uSkyCity, uSkySun, uSkyEdge; uniform vec2 uSkyForm; uniform vec3 uSkyVary, uSkyGlow, uSkyHaze, uSkyLit, uSkyRose;      // see SKY; uSkySun: direction x z, strength, height of the clear strip; uSkyEdge: torn, soft, reach, steep
// v: unit direction, px: angle of a pixel in radians (0.02 for blurred reflections). Safe inside loops and branches.
vec3 skyLight(vec3 v, float px){
  float up = clamp(v.y, 0.0, 1.0), h = up + 0.10, fade = smoothstep(0.0, 0.16, up); vec2 q = v.xz / h, w = vec2(uSkyTime * 0.0016, -uSkyTime * 0.0007), to = normalize(v.xz + 1e-4);
  float g = px / (h * sqrt(h)), a = 0.128, b = 0.055, size = log2(float(textureSize(uClouds, 0).x)), soft = max(uSkyForm.x + size - 11.0, 0.0);
  vec3 c1 = textureLod(uClouds, q * a + vec2(0.7057, 0.0768) + w, max(log2(g * a) + size, soft)).rgb, c2 = textureLod(uClouds, q.yx * b + vec2(0.7167, 0.6755) + w.yx * 0.6, max(log2(g * b) + size, soft)).rgb;      // starts with the clouds that stood above Leda in his photograph
  float side = 0.5 + 0.5 * dot(to, vec2(0.94, -0.342)), f = 0.0; fade *= mix(uSkyForm.y, 1.0, smoothstep(0.55, 1.0, side)); f = dot(vec4(c1.r, c2.gb, c1.b) - 0.5, uSkyPuff) * fade;
  vec3 c = mix(uSkyLow.rgb, uSkyTop.rgb, smoothstep(0.0, 0.9, up)) * (0.75 + vec3(1.5, 1.25, 1.0) * (uSkyLow.w * side * side * pow(1.0 - up, 1.5)) + uSkyTop.w * exp(-up * 5.0));      // the afterglow is less violet than the rest
  c *= exp(f * uSkyVary);
  if (uSkySun.z > 0.0){
    float k = 0.5 + 0.5 * dot(to, uSkySun.xy), k2 = k * k, k8 = k2 * k2; k8 *= k8;
    float torn = min(0.55 * (c2.r - 0.5) + 0.40 * (c1.r - 0.5), 0.13) * uSkyEdge.x * fade, edge = smoothstep(-uSkyEdge.y, uSkyEdge.y, up - uSkySun.w * (0.25 + 0.75 * k2) - torn), crest = smoothstep(-0.12, 0.50, f + 0.9 * (c1.b - 0.5));
    vec3 lit = mix(uSkyRose, uSkyLit, k8 * exp(-up * 3.0)) * (k2 * exp(-up * uSkyEdge.z) * (0.18 + 0.82 * crest)), clear = mix(uSkyHaze, uSkyGlow, exp(-up * uSkyEdge.w) * mix(k2, k8, 0.6));
    c = mix(clear, c + lit, mix(1.0, edge, uSkySun.z));
  }
  return c + uSkyCity.rgb * exp(-up * uSkyCity.w);
}
#endif
`;
export function buildSky() {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: true, uniforms: { ...SKY_UNIFORMS, uTime: SKY_UNIFORMS.uSkyTime },
    vertexShader: 'varying vec3 d; void main(){ d = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }',
    fragmentShader: `varying vec3 d;\n${SKY_GLSL}\nvoid main(){ vec3 v = normalize(d); gl_FragColor = vec4(skyLight(v, max(length(dFdx(v)), length(dFdy(v)))), 1.0); }` });
  const s = new THREE.Mesh(new THREE.SphereGeometry(200, 32, 20), m); s.frustumCulled = false; s.name = 'sky'; s.matrixAutoUpdate = false;
  s.renderOrder = 10; return s;                   // after everything opaque: most of the sky is covered
}

// ------------------------------------------------------------------ scanned statues
// Cream marble with honey-brown stains towards the feet, soot in the folds, thin dark veins and fine crystals close up.
export function marbleScan(m, lighting, material) {
  const base = material('marble', 'prop');
  return patchMaterial(m, lighting, { key: 'scan', uniforms: { ...material.shared, uMarble: { value: base.map }, uFeet: material.feet },
    extraPars: MACRO + `uniform sampler2D uMarble; uniform vec4 uSurfQ, uFeet[${FEET}]; uniform float uMipBias; uniform highp sampler2DArray uLayers;`, afterNormal: /* glsl */`
    { vec3 n = normalize(vBathN), w = pow(abs(n), vec3(4.0)); w /= w.x + w.y + w.z; vec3 p = vBathPos * 0.8, X = dFdx(vBathPos), Y = dFdy(vBathPos); float dist = length(vViewPosition);
      vec3 mc = texture2D(uMarble, p.zy).rgb * w.x + texture2D(uMarble, p.xz).rgb * w.y + texture2D(uMarble, p.xy).rgb * w.z;
      bool side = w.x > w.z; vec2 q = side ? vBathPos.zy : vBathPos.xy, qx = side ? X.zy : X.xy, qy = side ? Y.zy : Y.xy;
      vec3 l0 = textureGrad(uLayers, vec3(q * vec2(0.9, -0.42), 0.0), qx * vec2(0.9, 0.42), qy * vec2(0.9, 0.42)).rgb, l1 = textureGrad(uLayers, vec3(q * vec2(0.34, -1.15) + 0.37, 1.0), qx * vec2(0.34, 1.15), qy * vec2(0.34, 1.15)).rgb;
      vec2 ft = vec2(1.5, 1.15); float nearest = 1e9; for (int i = 0; i < ${FEET}; i++){ vec2 e = vBathPos.xz - uFeet[i].xy; float d = dot(e, e); if (d < nearest){ nearest = d; ft = uFeet[i].zw; } }      // the statue this stone belongs to
      float ao = texture2D(aoMap, vAoMapUv).r, y = vBathPos.y - ft.x, feet = 1.0 - smoothstep(0.10, ft.y, y + 0.5 * (l0.g - 0.5)), honey = smoothstep(0.42, 0.95, l0.r * 0.62 + 0.42 * feet + 0.10 * l0.b);
      float calm = abs(vBathPos.x) < 20.0 ? 0.0 : 1.0;                                                // the two bathers on their drums are cleaner than the groups of the cascade: in his photographs Leda is evenly cream
      vec3 c = min(mc * vec3(1.36, 1.33, 1.25), vec3(0.90)) * (calm < 0.5 ? vec3(1.02, 1.11, 1.22) : vec3(1.0)) * diffuse * (0.90 + 0.20 * l0.g);      // the groups of the cascade are lit by a redder lamp than in his photographs
      c *= mix(vec3(1.0), vec3(0.86, 0.70, 0.49), honey * mix(0.85, 0.40, calm));                     // iron in the stone, washed down over the years
      c *= mix(mix(vec3(0.42, 0.34, 0.25), vec3(0.70, 0.62, 0.50), calm), vec3(1.0), smoothstep(0.10, 0.80, ao + 0.12 * (l0.g - 0.5)));  // dust in the folds
      c *= mix(vec3(1.0), vec3(0.62, 0.60, 0.55), smoothstep(0.55, 0.95, n.y) * smoothstep(0.35, 0.8, l0.g) * 0.55);
      c *= mix(vec3(1.0), vec3(0.34, 0.27, 0.20), l1.g * mix(0.62, 0.25, calm) * (1.0 - w.y) * smoothstep(0.30, 0.65, l0.r + 0.2));
      float fine = 1.0 - smoothstep(uSurfQ.z * 0.3, uSurfQ.z, dist);
      if (fine > 0.0){ vec3 d = textureGrad(uLayers, vec3(q * 5.0, 4.0), qx * 5.0, qy * 5.0).rgb; c *= 1.0 + (d.z - 0.5) * 0.9 * fine; roughnessFactor += (0.5 - d.z) * 0.22 * fine;
        vec3 T = side ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0); normal = normalize(normal + mat3(viewMatrix) * (T * (d.x * 2.0 - 1.0) + vec3(0.0, d.y * 2.0 - 1.0, 0.0)) * 0.22 * fine * (1.0 - w.y)); }
      diffuseColor.rgb = c * mix(vec3(0.30, 0.26, 0.22), vec3(1.0), smoothstep(0.05, 0.95, vColor.r));      // vertex colours: where little of the sky is seen
      roughnessFactor = mix(roughnessFactor, 0.62, honey * 0.6); }`,
    // light bleeding through thin marble edges
    afterLights: 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.8, 0.6) * 0.03 * lampLight(vBathPos);' });
}
