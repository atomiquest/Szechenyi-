// Shared light model of the courtyard. Surfaces, water and steam all call the same GLSL,
// so a statue's shadow on the ground and its shadow hanging in the steam always agree.
import * as THREE from 'three';
import { FRAME_UNIFORMS } from './frame.js';
import { localLights } from './local_lights.js';
import { VisitorShadow, VISITOR_GLSL } from './visitor.js';

export const SPOT_N = 6;      // floodlights with shadow maps
export const SHADOW_LAYER = 1; // objects on this layer cast floodlight shadows
export const BODY_N = 5, STICK_N = 12;                     // guests on the move whom the traced rays see, rounded sticks each of them consists of (walkers.js, rt/trace.glsl.js)
export const TREAD_N = 24;     // places where walking guests darken the ground under them: two for each foot, one for the body (walkers.js)

// Light volume: x and z evenly spaced, y denser near the ground. The baked file brings its own box; this one is for the stand-in.
const VOL = { min: [-72, -0.25, -32], size: [144, 14.25, 64], warp: 1.2 };

// ---------------------------------------------------------------- GLSL
export const LIGHT_GLSL = /* glsl */`
#ifndef BATH_LIGHT
#define BATH_LIGHT
uniform vec3 uSpotPos[${SPOT_N}];
uniform vec3 uSpotDir[${SPOT_N}];
uniform vec3 uSpotCol[${SPOT_N}];
uniform vec4 uSpotCone[${SPOT_N}];   // cosOuter, cosInner, far, visitor-in-beam flag
uniform mat4 uSpotMat[${SPOT_N}];    // world -> atlas uv (xy) and depth (z), before the w divide
uniform vec4 uSpotTile[${SPOT_N}];   // atlas tile rectangle: x0,y0,x1,y1
uniform vec2 uSpotCut[${SPOT_N}];    // upper cut-off (barn door): sine of the elevation where the beam starts to fade, 1 / width of that edge; 0,0 = none
uniform highp sampler2DShadow uShadowAtlas;
uniform highp sampler3D uLampVol;    // rgb: all light but the direct beams of the floodlights: lamps, sky, windows, glowing pools, lit walls (fluence)
uniform highp sampler3D uLampDir;    // xyz: mean direction towards that light, length = how directional (packed 0..1)
uniform highp sampler3D uLampDirB;   // the same for its blue part, which comes from the sky and the pools
uniform vec3 uVolMin, uVolSize;
uniform vec2 uVolWarp;               // the levels of the volume lie closer together near the ground; they are the depth of these textures
uniform float uLampGain;

// Falloff of floodlight i at p without shadow. L points from p to the light.
float spotAtten(int i, vec3 p, out vec3 L, out float dist){
  vec3 d = uSpotPos[i] - p;
  float d2 = dot(d, d);
  dist = sqrt(d2);
  L = d / dist;
  float c = dot(-L, uSpotDir[i]), a = 0.0;                 // one return per function: Direct3D's compiler warns about more (X4000)
  if (c >= uSpotCone[i].x && dist <= uSpotCone[i].z){
    float cone = smoothstep(uSpotCone[i].x, uSpotCone[i].y, c);
    float w = d2 / (uSpotCone[i].z * uSpotCone[i].z); w = 1.0 - w * w;
    cone *= 1.0 - clamp((-L.y - uSpotCut[i].x) * uSpotCut[i].y, 0.0, 1.0);
    a = cone * w * w / (d2 + 2.5);
  }
  return a;
}

// The visitor's own shadow: float visitorShadow(int i, vec3 p), 1 = lit. See visitor.js.
${VISITOR_GLSL}
// Shadow of static objects + visitor for floodlight i. 1 = lit.
// Lookups in the shadow atlas: textureGrad without a slope. They are reached from loops over the floodlights, and Direct3D's translation of both texture() and
// textureLod() on a shadow map asks for derivatives there (warning X3595 on the visitor's card).
float spotShadow(int i, vec3 p, float bias){
  vec4 q = uSpotMat[i] * vec4(p, 1.0), t = uSpotTile[i];
  vec3 s = q.xyz / max(q.w, 1e-6);
  float lit = 0.0;
  if (q.w > 0.0 && s.x >= t.x && s.y >= t.y && s.x <= t.z && s.y <= t.w){
    lit = textureGrad(uShadowAtlas, vec3(s.xy, s.z - bias), vec2(0.0), vec2(0.0));
    if (lit > 0.0) lit *= visitorShadow(i, p);
  }
  return lit;
}

// Slightly wider penumbra for surfaces (5 taps). radius 0: one tap, for pixels larger than the penumbra.
float spotShadowSoft(int i, vec3 p, float bias, float radius){
  vec4 q = uSpotMat[i] * vec4(p, 1.0), t = uSpotTile[i];
  vec3 s = q.xyz / max(q.w, 1e-6);
  float lit = 0.0;
  if (q.w > 0.0 && s.x >= t.x && s.y >= t.y && s.x <= t.z && s.y <= t.w){
    float z = s.z - bias; lit = textureGrad(uShadowAtlas, vec3(s.xy, z), vec2(0.0), vec2(0.0)) * 2.0;
    if (radius > 0.0){
      vec2 e = radius / vec2(textureSize(uShadowAtlas, 0));
      lit += textureGrad(uShadowAtlas, vec3(s.xy + e * vec2( 0.9, 0.4), z), vec2(0.0), vec2(0.0));
      lit += textureGrad(uShadowAtlas, vec3(s.xy + e * vec2(-0.4, 0.9), z), vec2(0.0), vec2(0.0));
      lit += textureGrad(uShadowAtlas, vec3(s.xy + e * vec2(-0.9,-0.4), z), vec2(0.0), vec2(0.0));
      lit += textureGrad(uShadowAtlas, vec3(s.xy + e * vec2( 0.4,-0.9), z), vec2(0.0), vec2(0.0));
    } else lit *= 3.0;
    if (lit > 0.0) lit = lit / 6.0 * visitorShadow(i, p);
  }
  return lit;
}

// Light volume (baked with shadows and bounces, see build/bake/light.py). Explicit levels: this runs inside loops and branches.
vec3 volAt(vec3 p){ vec3 c = p - uVolMin; return vec3(c.x / uVolSize.x, c.z / uVolSize.z, log2(1.0 + max(c.y, 0.0) * uVolWarp.x) * uVolWarp.y); }
vec3 volDir(vec3 packedDir){ return packedDir * 2.007874 - 1.007874; }
// All light except the floodlights' direct beams at p, from every side together. dir: towards it, length 0..1.
vec3 lampLight(vec3 p, out vec3 dir){
  vec3 c = volAt(p);
  dir = volDir(textureLod(uLampDir, c, 0.0).xyz);
  return textureLod(uLampVol, c, 0.0).rgb * uLampGain;
}
vec3 lampLight(vec3 p){ return textureLod(uLampVol, volAt(p), 0.0).rgb * uLampGain; }
// How much more (or less) than the mean a surface with normal n receives when the light has mean direction d. Never negative,
// and for a single lamp it is the exact cosine peak (non-linear L1 reconstruction, G. Hazel 2017).
float volLobe(vec3 d, vec3 n){
  float len = max(length(d), 1e-4), l = min(len, 0.97), q = clamp(0.5 + 0.5 * dot(d, n) / len, 0.0, 1.0), a = (1.0 - l) / (1.0 + l), e = 1.0 + 2.0 * l;
  return a + (1.0 - a) * (e + 1.0) * pow(q, e);
}
// Irradiance of a surface at p with normal n from everything except the floodlights' direct beams (three lookups).
// Take p a little in front of the surface (0.2 to 0.3 m along n), so that the light behind it stays out.
vec3 ambientSH(vec3 p, vec3 n){
  vec3 c = volAt(p);
  float w = volLobe(volDir(textureLod(uLampDir, c, 0.0).xyz), n), b = volLobe(volDir(textureLod(uLampDirB, c, 0.0).xyz), n);
  return textureLod(uLampVol, c, 0.0).rgb * (0.25 * uLampGain) * vec3(w, mix(w, b, 0.25), b);
}
#endif
`;

// ---------------------------------------------------------------- ray tracing (js/rt/live.js)
// Only materials with the define BATH_RT contain this code: 1 = mirrored light only, 2 = everything. They are copies that live.js makes
// of the patched materials and puts into the scene for the forward pass, so without ray tracing nothing here is compiled or run.
export const PATCHED = new WeakMap();          // material -> true
export const RT_UNIFORMS = { uRtD: { value: null }, uRtS: { value: null }, uRtG: { value: null }, uRtGrid: { value: new THREE.Vector4() }, uRtShift: { value: new THREE.Vector4() } };
// The spill of the floodlights on their own facades, and the fill from the lit mist. A floodlight that points across the courtyard also washes the
// wall it hangs on (his photograph from Leda): a wash hangs from the lamp, even for the first 5 m down and gone at its reach, widest toward the beam.
// The pairs of lenses that only glow have a soft lamp before their wall; each statue has one low over the water, where the lit mist lies. Diffuse
// only, no shadow, as strong as the gain of its floodlight, so it comes with the strike. Surfaces only: not the steam. The light meter (post.js)
// takes the same light out of what it measures, so the rest of the picture does not darken when a wall lights up.
export const SPILL_N = 8;
const RING = { wing_l: 0.25, wing_r: 0.25, roof_l: 0.2, roof_r: 0.2, fence: 0.05, leda: 0.05 };      // lenses without a beam glow with the mean of all (evening.js, SHARE.ring)
export const SPILL_UNIFORMS = {
  uSpill: { value: Array.from({ length: SPILL_N }, () => new THREE.Vector4(0, -100, 0, 1)) },      // where it hangs (a wash: the lamp), reach in metres
  uSpillAt: { value: Array.from({ length: SPILL_N }, () => new THREE.Vector4(0, -100, 0, 0)) },    // where its light comes from; > 0: a wash, so many metres to each side; 0: a soft lamp, nothing above it; < 0: a soft lamp, nothing below it
  uSpillCol: { value: Array.from({ length: SPILL_N }, () => new THREE.Vector3()) },                // colour x strength x gain
};
export const SPILL_GLSL = /* glsl */`
uniform vec4 uSpill[${SPILL_N}], uSpillAt[${SPILL_N}];
uniform vec3 uSpillCol[${SPILL_N}];
float spillAt(vec3 p, int k){              // how much of source k arrives at p, before the facing of the surface
  vec4 q = uSpill[k], t = uSpillAt[k]; vec3 a = q.xyz - p, d = t.xyz - p; float f = 0.0, s2 = dot(d, d), r = 0.0;
  if (uSpillCol[k].r > 0.0){
    if (t.w > 0.0){
      r = dot(a.xz, a.xz) / max(t.w * t.w, 1e-4);
      if (r < 1.0 && a.y > -0.3 && a.y < q.w) f = smoothstep(-0.3, 1.0, a.y) * (1.0 - smoothstep(0.5 * q.w, q.w, a.y)) * (1.0 - r) * (1.0 - r);
    } else {
      r = s2 / max(q.w * q.w, 1e-4); float up = d.y * inversesqrt(max(s2, 1e-4)), c = t.w < 0.0 ? 30.0 : 8.0;
      if (r < 1.0) f = (1.0 - r) * (1.0 - r) * c / (s2 + c) * (t.w < 0.0 ? 1.0 - smoothstep(0.0, 0.5, up) : smoothstep(-0.15, 0.45, up));
    }
  }
  return f;
}
`;
const RT_GLSL = /* glsl */`
#ifdef BATH_RT
uniform highp sampler2D uRtD, uRtS, uRtG;    // diffuse radiance + lit share of the two near floodlights; mirrored radiance + lit share of the others; normal xy, distance, share of the lightmap
uniform vec4 uRtGrid, uRtShift;              // size of these buffers, buffer pixels per picture pixel; shift of this picture in pixels, 1 = same size: take the pixel itself, reach of traced floodlight shadows
vec3 rtDiffuse = vec3(0.0), rtMirror = vec3(0.0); vec2 rtLit = vec2(1.0); float rtOpen = 1.0, rtShare = 0.0;   // rtShare: how much of the mirrored light comes from rays, the rest is too rough for it
// The four nearest buffer pixels, weighted by how well they fit the plane and the normal of this one.
void rtFetch(vec3 n, float dist, vec2 slope){
  vec2 at = (gl_FragCoord.xy - uRtShift.xy) * uRtGrid.zw - 0.5, b = floor(at), f = at - b; ivec2 lim = ivec2(uRtGrid.xy) - 1;
  vec4 d = vec4(0.0), s = vec4(0.0); float o = 0.0, sum = 0.0;
  if (uRtShift.z > 0.5){ ivec2 q = min(ivec2(gl_FragCoord.xy), lim); d = texelFetch(uRtD, q, 0); s = texelFetch(uRtS, q, 0); o = texelFetch(uRtG, q, 0).a; sum = 1.0; }
  else for (int k = 0; k < 4; k++){
    ivec2 i = ivec2(k & 1, k >> 1), q = clamp(ivec2(b) + i, ivec2(0), lim); vec4 g = texelFetch(uRtG, q, 0);
    vec2 e = (vec2(q) + 0.5) / uRtGrid.zw + uRtShift.xy - gl_FragCoord.xy; float z = (g.z - dist - dot(slope, e)) / (dist * 0.012 + 0.01);
    vec3 m = vec3(g.x, 1.0 - abs(g.x) - abs(g.y), g.y); if (m.y < 0.0) m.xz = (1.0 - abs(m.zx)) * vec2(m.x >= 0.0 ? 1.0 : -1.0, m.z >= 0.0 ? 1.0 : -1.0);
    float c = max(dot(m, n) * inversesqrt(dot(m, m)), 0.0), w = ((i.x == 1 ? f.x : 1.0 - f.x) * (i.y == 1 ? f.y : 1.0 - f.y) + 0.01) * (c * c * c * c + 1e-3) / (1.0 + z * z * z * z) + 1e-6;
    d += texelFetch(uRtD, q, 0) * w; s += texelFetch(uRtS, q, 0) * w; o += g.a * w; sum += w;
  }
  d /= sum; s /= sum; rtDiffuse = d.rgb; rtMirror = s.rgb; rtLit = vec2(d.a, s.a); rtOpen = o / sum;
  // Second line of defence: a value that is not a number counts as nothing, and -1 sends the shadows back to the atlas.
  if (any(greaterThan(floatBitsToUint(d) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))){ rtDiffuse = vec3(0.0); rtLit.x = -1.0; }
  if (any(greaterThan(floatBitsToUint(s) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))){ rtMirror = vec3(0.0); rtLit.y = -1.0; }
  if ((floatBitsToUint(rtOpen) & 0x7fffffffu) > 0x7f7fffffu) rtOpen = 1.0;
}
#endif
`;

// Light that lamps and sky still bring to the ground under the feet of a guest who walks there. The baked light knows nothing of him.
const TREAD_GLSL = /* glsl */`
#ifdef USE_LIGHTMAP
uniform vec4 uTread[${TREAD_N}]; uniform int uTreadN;      // x, z, reach in metres, strength
float treadShade(vec3 p, vec3 n){
  float a = 1.0;
  if (!(uTreadN < 1 || n.y < 0.6)) for (int k = 0; k < ${TREAD_N}; k++){ if (k >= uTreadN) break; vec4 t = uTread[k]; vec2 d = (p.xz - t.xy) / t.z; a *= 1.0 - t.w * exp(-dot(d, d)); }
  return a;
}
#endif
`;

// ---------------------------------------------------------------- CPU side
export class Lighting {
  constructor(renderer, layout, { tile = 2048 } = {}) {
    this.layout = layout;
    const max = renderer.capabilities.maxTextureSize;
    this.tile = Math.min(tile, Math.floor(max / 3));
    const W = this.tile * 3, H = this.tile * 2;
    const depth = new THREE.DepthTexture(W, H, THREE.UnsignedIntType);
    depth.compareFunction = THREE.LessEqualCompare;
    depth.minFilter = depth.magFilter = THREE.LinearFilter;
    // Only the depth is used. three.js insists on a colour buffer, so it gets one byte per texel (RGBA would waste 75 MB at 2048).
    this.rt = new THREE.WebGLRenderTarget(W, H, { depthTexture: depth, depthBuffer: true, generateMipmaps: false, format: THREE.RedFormat });
    this.depthMat = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, colorWrite: false, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 3 });

    const v3 = () => Array.from({ length: SPOT_N }, () => new THREE.Vector3());
    const v4 = () => Array.from({ length: SPOT_N }, () => new THREE.Vector4());
    this.spots = layout.spots.map((s, i) => {
      const cam = new THREE.PerspectiveCamera(Math.min(s.half * 2 + 1, 110), 1, s.near, s.far);
      cam.position.fromArray(s.pos); cam.lookAt(...s.tgt); cam.updateMatrixWorld();
      cam.layers.set(SHADOW_LAYER);
      return { ...s, cam, on: 1, gain: 1 };
    });
    const out = (s, m, y) => { const dx = s.tgt[0] - s.pos[0], dz = s.tgt[2] - s.pos[2], l = Math.hypot(dx, dz) || 1; return [s.pos[0] + m * dx / l, s.pos[1] + y, s.pos[2] + m * dz / l]; };
    const id = n => layout.spots.findIndex(s => s.id === n);
    this.spill = layout.spots.map((s, i) => s.pos[1] > 8 ? { at: out(s, 1.5, -0.4), reach: 9.2, from: out(s, 7, 0.5), kind: 7.5, of: { [i]: 1 }, strength: s.power > 6000 ? 0.65 : 0.3, color: s.color } : null).filter(Boolean);      // see SPILL_GLSL. The wings 0.3 (round 9; was 1): the wall behind Leda stays darker than she is, 0.7 of her, as on evening clips of the place
    if (layout.walk) for (const x of [37.91, -37.61]) this.spill.push({ at: [x, 11.2, -22], reach: 12, kind: 0, of: Object.fromEntries(layout.spots.map((s, i) => [i, RING[s.id] || 0])), strength: 3.2, color: layout.spots[0].color });
    if (layout.walk) for (const [n, x] of [['wing_r', 36.5], ['wing_l', -36.5]]) if (id(n) >= 0) this.spill.push({ at: [x, 0.6, 4.2], reach: 10, kind: -1, of: { [id(n)]: 1 }, strength: 0.95, color: layout.spots[id(n)].color });      // the lit mist over the water beside Leda's drum, and beside the other statue
    this.spill.length = Math.min(this.spill.length, SPILL_N); this.spillStrength = 6.5;
    this.uniforms = {
      ...SPILL_UNIFORMS,
      uSpotPos: { value: v3() }, uSpotDir: { value: v3() }, uSpotCol: { value: v3() },
      uSpotCone: { value: v4() }, uSpotTile: { value: v4() },
      // layout: cut: [degrees above the horizon up to which the beam is full, degrees where it has ended]
      uSpotCut: { value: layout.spots.map(s => { if (!s.cut) return new THREE.Vector2(); const [a, b] = s.cut.map(d => Math.sin(THREE.MathUtils.degToRad(d))); return new THREE.Vector2(a, 1 / (b - a)); }) },
      uSpotMat: { value: this.spots.map(() => new THREE.Matrix4()) },
      uShadowAtlas: { value: depth },
      uLampVol: { value: null }, uLampDir: { value: null }, uLampDirB: { value: null }, uEnvRef: { value: 1 },
      uVolMin: { value: new THREE.Vector3(...VOL.min) }, uVolSize: { value: new THREE.Vector3(...VOL.size) },
      uVolWarp: { value: new THREE.Vector2(1 / VOL.warp, 1 / Math.log2(1 + VOL.size[1] / VOL.warp)) },
      uLampGain: { value: 1 },
      uTread: { value: Array.from({ length: TREAD_N }, () => new THREE.Vector4(0, 0, 1, 0)) }, uTreadN: { value: 0 },
      uRtBody: { value: new Float32Array(BODY_N * (2 + 2 * STICK_N) * 4) }, uRtBodyN: { value: 0 },
    };
    this.visitor = new VisitorShadow(renderer, this.spots, { waterY: layout.water_y }); Object.assign(this.uniforms, this.visitor.uniforms);
    this.updateSpots();
  }

  // Baked light volume. Call it before the first picture; without the file (or in a browser without DecompressionStream) the
  // light of lamps, sky and pools is worked out here instead, without shadows.
  async loadVolume(ld, path = 'tex/light_volume.json') {
    ld.bytes('assets/visitor.json').then(b => this.visitor.setBody(JSON.parse(new TextDecoder().decode(b)))).catch(e => console.warn('no body for the own shadow:', e));      // may arrive later
    try {
      const q = ld.numbers ? await ld.numbers(path) : { buffer: await ld.packed(path) }; if (q.grey) { this.setVolume(volumeOf(q.head, sheetReader(q))); return true; }
      this.setVolume(unpackVolume(await new Response(new Blob([q.buffer]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())); return true;
    }
    catch (e) { console.warn('light volume:', e); return false; }
  }
  setVolume({ dim, col, dirA, dirB, min = VOL.min, size = VOL.size, warp = VOL.warp }) {
    const [nx, ny, nz] = dim, u = this.uniforms, tex = (d, f, t) => {
      const q = new THREE.Data3DTexture(d, nx, nz, ny); q.format = f; q.type = t; q.minFilter = q.magFilter = THREE.LinearFilter;
      q.wrapS = q.wrapT = q.wrapR = THREE.ClampToEdgeWrapping; q.unpackAlignment = 4; q.needsUpdate = true; return q;
    };
    for (const k of ['uLampVol', 'uLampDir', 'uLampDirB']) u[k].value?.dispose();
    u.uLampVol.value = tex(col, THREE.RGBFormat, THREE.UnsignedInt5999Type);
    u.uLampDir.value = tex(dirA, THREE.RGBAFormat, THREE.UnsignedByteType); u.uLampDirB.value = tex(dirB, THREE.RGBAFormat, THREE.UnsignedByteType);
    // brightness where the environment map is taken (main.js, bake): reflections are scaled by the light of the place they are seen at
    u.uVolMin.value.fromArray(min); u.uVolSize.value.fromArray(size); u.uVolWarp.value.set(1 / warp, 1 / Math.log2(1 + size[1] / warp));
    const i = Math.floor((8 - min[0]) / size[0] * nx), k = Math.floor((13 - min[2]) / size[2] * nz), j = Math.floor(Math.log2(1 + (2.2 - min[1]) / warp) * u.uVolWarp.value.y * ny);
    const v = col[i + nx * (k + nz * j)], m = 2 ** ((v >>> 27) - 24); u.uEnvRef.value = Math.max(1e-3, m * (0.3 * (v & 511) + 0.6 * (v >>> 9 & 511) + 0.1 * (v >>> 18 & 511)));
  }

  // Call after moving, dimming or toggling a floodlight (spots[i].on / .gain).
  updateSpots() {
    const u = this.uniforms, m = new THREE.Matrix4();
    this.spots.forEach((s, i) => {
      s.cam.updateMatrixWorld();
      u.uSpotPos.value[i].copy(s.cam.position);
      s.cam.getWorldDirection(u.uSpotDir.value[i]);
      u.uSpotCol.value[i].set(...s.color).multiplyScalar(s.power * s.on * s.gain / 10); if (s.tint) u.uSpotCol.value[i].multiply(s.tint);      // tint: a lamp that is warming up (evening.js)
      const h = THREE.MathUtils.degToRad(s.half);
      u.uSpotCone.value[i].set(Math.cos(h), Math.cos(h * 0.55), s.far, u.uSpotCone.value[i].w);
      const cx = i % 3, cy = Math.floor(i / 3), e = 1.5 / this.tile;
      u.uSpotTile.value[i].set((cx + e) / 3, (cy + e) / 2, (cx + 1 - e) / 3, (cy + 1 - e) / 2);
      m.set(0.5 / 3, 0, 0, (cx + 0.5) / 3, 0, 0.5 / 2, 0, (cy + 0.5) / 2, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
      u.uSpotMat.value[i].multiplyMatrices(m, s.cam.projectionMatrix).multiply(s.cam.matrixWorldInverse);
    });
    this.spill.forEach((q, k) => { let g = 0; for (const i in q.of) g += q.of[i] * this.spots[i].on * this.spots[i].gain; u.uSpill.value[k].set(...q.at, q.reach); u.uSpillAt.value[k].set(...(q.from || q.at), q.kind); const m = Math.max(...q.color); u.uSpillCol.value[k].set(...q.color.map(c => 0.7 * c / m + 0.3)).multiplyScalar(this.spillStrength * q.strength * g); });      // a little whiter than the beam
  }

  // Everything that casts is static, so this runs once after loading (and again if something moves).
  renderShadows(renderer, scene) {
    if (!this.uniforms.uLampVol.value) this.setVolume(fallbackVolume(this.layout));
    const prev = { rt: renderer.getRenderTarget(), om: scene.overrideMaterial, bg: scene.background, auto: renderer.autoClear };
    scene.overrideMaterial = this.depthMat; scene.background = null; renderer.autoClear = false;
    this.rt.scissorTest = false; this.rt.viewport.set(0, 0, this.rt.width, this.rt.height);
    renderer.setRenderTarget(this.rt); renderer.clear(true, true, false);
    this.spots.forEach((s, i) => {
      const x = (i % 3) * this.tile, y = Math.floor(i / 3) * this.tile;
      this.rt.viewport.set(x, y, this.tile, this.tile);
      this.rt.scissor.set(x, y, this.tile, this.tile); this.rt.scissorTest = true;
      renderer.setRenderTarget(this.rt);
      renderer.render(scene, s.cam);
    });
    scene.overrideMaterial = prev.om; scene.background = prev.bg; renderer.autoClear = prev.auto;
    renderer.setRenderTarget(prev.rt);
  }

  // The visitor's own body, once per picture and before anything is drawn. eye: camera position. opts: see VisitorShadow.update().
  setVisitor(eye, yaw, opts) {
    this.visitor.update(eye, yaw, opts); const a = this.visitor.uniforms.uVisSpot.value;
    this.uniforms.uSpotCone.value.forEach((c, i) => { c.w = i === a.x || i === a.y ? 1 : 0; });      // for shaders that pick these floodlights themselves (steam)
  }
}


// Three floats as shared-exponent RGB9_E5.
function rgb9e5(r, g, b) {
  const m = Math.max(r, g, b, 1e-7); let e = Math.max(-16, Math.floor(Math.log2(m))) + 16, d = 2 ** (24 - e); if (Math.round(m * d) > 511) { d /= 2; e++; }
  return (Math.round(r * d) | Math.round(g * d) << 9 | Math.round(b * d) << 18 | e << 27) >>> 0;
}

// Reads tex/light_volume.json (unzipped): u32 length of a JSON header, the header, then nine byte planes (level by level, z rows of x):
// log2 green, log2 red/green, log2 blue/green, direction of the red-green light, direction of the blue light. Bytes are differences to
// the neighbour on the left (first column: to the row before). Levels above `fine` are stored at half resolution.
function unpackVolume(buf) {
  const len = new DataView(buf).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len))), src = new Uint8Array(buf, 4 + len); let o = 0;
  return volumeOf(h, (p, k, w, d, t) => { for (let z = 0; z < d; z++) for (let x = 0, q = z * w; x < w; x++, q++) t[q] = src[o++] + (x ? t[q - 1] : z ? t[q - w] : 0); });
}
// The same planes side by side in one grey picture (build/greys.py), three planes in a row; levels begin at multiples of 16 pixels.
function sheetReader({ head: h, grey, picture: [W] }) {
  const up = v => Math.ceil(v / 16) * 16, [nx, ny, nz] = h.dim, fx = up(nx), fz = up(nz), cx = up(nx / 2), cz = up(nz / 2), rows = Math.ceil(h.fine / 2), cw = up(Math.max(2 * fx, 4 * cx)), ch = rows * fz + Math.ceil((ny - h.fine) / 4) * cz;
  return (p, k, w, d, t) => {
    const f = k < h.fine, i = f ? k : k - h.fine, x0 = (p % 3) * cw + (f ? (i % 2) * fx : (i % 4) * cx), y0 = Math.floor(p / 3) * ch + (f ? Math.floor(i / 2) * fz : rows * fz + Math.floor(i / 4) * cz);
    for (let z = 0; z < d; z++) for (let x = 0; x < w; x++) t[z * w + x] = grey[(y0 + z) * W + x0 + x];
  };
}
// h: header. read(plane, level, width, depth, target): fills in one level.
function volumeOf(h, read) {
  const [nx, ny, nz] = h.dim, N = nx * ny * nz, F = [], hx = nx / 2, hz = nz / 2;
  for (let p = 0; p < 9; p++) {
    const out = new Float32Array(N), t = new Uint8Array(nx * nz);
    for (let k = 0; k < ny; k++) {
      const w = k < h.fine ? nx : hx, d = k < h.fine ? nz : hz; read(p, k, w, d, t);
      for (let z = 0, q = nx * nz * k; z < nz; z++) for (let x = 0; x < nx; x++, q++) {
        if (w === nx) { out[q] = t[z * w + x]; continue; }
        const X = Math.max(0, Math.min(w - 1.001, x / 2 - 0.25)), Z = Math.max(0, Math.min(d - 1.001, z / 2 - 0.25)), i = X | 0, j = Z | 0, a = X - i, b = Z - j, r = j * w + i;
        out[q] = (t[r] * (1 - a) + t[r + 1] * a) * (1 - b) + (t[r + w] * (1 - a) + t[r + w + 1] * a) * b;
      }
    }
    F.push(out);
  }
  const col = new Uint32Array(N), dirA = new Uint8Array(N * 4), dirB = new Uint8Array(N * 4), [g0, g1, c0, c1] = h.range;
  for (let i = 0; i < N; i++) {
    const g = 2 ** (g0 + (g1 - g0) * F[0][i] / 255), s = (c1 - c0) / 255; col[i] = rgb9e5(g * 2 ** (c0 + s * F[1][i]), g, g * 2 ** (c0 + s * F[2][i]));
    for (let k = 0; k < 3; k++) { dirA[i * 4 + k] = F[3 + k][i] + 0.5; dirB[i * 4 + k] = F[6 + k][i] + 0.5; }
  }
  return { dim: h.dim, min: h.min ?? [-60, -0.25, -29.5], size: h.size ?? [120, 14.25, 60], warp: h.warp ?? 1.2, col, dirA, dirB };     // (files of 22 December had no box)
}

// Stand-in for the baked volume: lamps, sky and glowing pools on a coarse grid, without shadows and bounces.
function fallbackVolume(L) {
  const nx = 100, ny = 12, nz = 50, N = nx * ny * nz, src = [];
  for (const l of localLights(L)) if (!l.dir) src.push([...l.pos, ...l.color, 0.5, 0]);
  const pool = (x, z, area, c) => src.push([x, -0.3, z, c[0] * 0.11 * area, c[1] * 0.11 * area, c[2] * 0.11 * area, 3.0, 1]), P = L.pools;
  for (let x = -22; x <= 22; x += 5.5) for (const z of [-4.5, 4.5]) pool(x, z, 50, [0.45, 0.9, 1.35]);
  for (const h of [P.thermal, P.leisure]) for (const [r, n] of [[5, 2], [11, 4], [17, 6]]) for (let i = 0; i < n; i++) {
    const a = -Math.PI / 2 + Math.PI * (i + 0.5) / n;
    pool(h.cx + h.side * Math.cos(a) * r, h.cz + Math.sin(a) * r, 55, h === P.thermal ? [0.6, 0.85, 0.8] : [0.55, 0.9, 1.0]);
  }
  const col = new Uint32Array(N), dirA = new Uint8Array(N * 4), dirB = new Uint8Array(N * 4), S = VOL.size, M = VOL.min;
  for (let j = 0, o = 0; j < ny; j++) for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++, o++) {
    const x = M[0] + (i + 0.5) / nx * S[0], y = M[1] + VOL.warp * ((1 + S[1] / VOL.warp) ** ((j + 0.5) / ny) - 1), z = M[2] + (k + 0.5) / nz * S[2];
    const c = [0.35, 0.30, 0.62], d = [0, 0.10, 0, 0, 0.30, 0];     // sky and what the walls send back
    for (const s of src) {
      const ax = s[0] - x, ay = s[1] - y, az = s[2] - z, d2 = ax * ax + ay * ay + az * az, q = Math.sqrt(d2) + 1e-4, f = (s[7] ? Math.max(0, -ay / q) * 0.9 + 0.1 : 1) / (d2 + s[6]), w = (s[3] * 0.4 + s[4] * 0.6) * f / q, b = s[5] * f / q;
      c[0] += s[3] * f; c[1] += s[4] * f; c[2] += s[5] * f; d[0] += ax * w; d[1] += ay * w; d[2] += az * w; d[3] += ax * b; d[4] += ay * b; d[5] += az * b;
    }
    const w = c[0] * 0.4 + c[1] * 0.6; col[o] = rgb9e5(...c); for (let n = 0; n < 3; n++) { dirA[o * 4 + n] = 128.5 + 127 * d[n] / w; dirB[o * 4 + n] = 128.5 + 127 * d[3 + n] / c[2]; }
  }
  return { dim: [nx, ny, nz], col, dirA, dirB };
}

// Adds the light model to a MeshStandardMaterial / MeshPhysicalMaterial.
// opts.lamps (default 1): weight of the light volume. A material with a lightmap takes only highlights and relief from it.
// opts.extraPars / opts.afterNormal / opts.afterLights: GLSL hooks (world position is vBathPos). opts.uniforms: extra uniforms.
export function patchMaterial(mat, lighting, opts = {}) {
  const lampW = { value: opts.lamps ?? 1 };
  mat.userData.lampWeight = lampW;
  const near = ['fence', 'leda'].map(k => lighting.spots.findIndex(q => q.id === k));   // floodlights with ray-traced shadows
  PATCHED.set(mat, true);
  mat.onBeforeCompile = sh => {
    sharpTextures(sh, opts.extraPars);
    Object.assign(sh.uniforms, lighting.uniforms, RT_UNIFORMS, { uLampWeight: lampW }, opts.uniforms || {});
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vBathPos;\nvarying vec3 vBathN;\n' + (opts.vertexPars || ''))
      .replace('#include <project_vertex>', `#include <project_vertex>
        { vec4 bw = vec4(transformed, 1.0); vec3 bn = objectNormal;
          #ifdef USE_INSTANCING
            bw = instanceMatrix * bw; bn = mat3(instanceMatrix) * bn;
          #endif
          vBathPos = (modelMatrix * bw).xyz; vBathN = normalize(mat3(modelMatrix) * bn); }
        ${opts.vertexMain || ''}`);
    sh.fragmentShader = '#if defined(BATH_RT) && BATH_RT > 1\n#undef USE_ENVMAP\n#endif\n' + sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vBathPos;\nvarying vec3 vBathN;\nuniform float uLampWeight, uEnvRef;\nfloat bathRelief = 1.0, bathLocal = 1.0;\n' + LIGHT_GLSL + RT_GLSL + TREAD_GLSL + SPILL_GLSL + (opts.extraPars || ''))
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + (opts.afterNormal || ''))
      .replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>
        {
          vec3 gN = normalize(vBathN) * (gl_FrontFacing ? 1.0 : -1.0);
          #ifdef BATH_RT
            float rtDist = distance(vBathPos, cameraPosition); rtShare = 1.0 - smoothstep(0.46, 0.55, material.roughness);
            rtFetch(inverseTransformDirection(geometryNormal, viewMatrix), rtDist, vec2(dFdx(rtDist), dFdy(rtDist)));
          #endif
          if (uLiveN > 0) liveNow = liveAll(vBathPos);      // guests who stand in the light, see visitor.js
          for (int i = 0; i < ${SPOT_N}; i++){
            vec3 L; float ds; float at = spotAtten(i, vBathPos, L, ds);
            if (at <= 1e-5) continue;
            float ndl = dot(gN, L);
            if (ndl <= -0.1) continue;
            #if defined(BATH_RT) && BATH_RT > 1
              // traced shadows, one share for the two near floodlights and one for the others; far away and in faint light the atlas serves (LAMPS in rays.glsl.js)
              float s = 0.0, rv = i == ${near[0]} || i == ${near[1]} ? rtLit.x : rtLit.y, rw = rv < 0.0 ? 0.0 : smoothstep(0.03, 0.05, max(uSpotCol[i].r, uSpotCol[i].g) * at * max(ndl, 0.0)) * (1.0 - smoothstep(0.8, 1.0, rtDist / uRtShift.w));
              s = rw < 1.0 ? spotShadowSoft(i, vBathPos + gN * (0.012 + 0.0016 * ds), 0.00002, vViewPosition.z > 42.0 ? 0.0 : 1.4) : 0.0;
              if (rw > 0.0) s = mix(s, rv * visitorShadow(i, vBathPos) * smoothstep(-0.02, 0.05, ndl), rw);
            #else
              float s = spotShadowSoft(i, vBathPos + gN * (0.012 + 0.0016 * ds), 0.00002, vViewPosition.z > 42.0 ? 0.0 : 1.4);
            #endif
            if (s <= 0.0) continue;
            directLight.color = uSpotCol[i] * at * s;
            directLight.direction = (viewMatrix * vec4(L, 0.0)).xyz;
            RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
          }
          // the spill of the floodlights on their own facades and the fill from the lit mist (SPILL_GLSL)
          for (int k = 0; k < ${SPILL_N}; k++){
            float sf = spillAt(vBathPos, k); vec3 sd = uSpillAt[k].xyz - vBathPos, sL = sd * inversesqrt(max(dot(sd, sd), 1e-4));
            if (sf > 0.0 && dot(gN, sL) > 0.0){
              vec3 gloss = reflectedLight.directSpecular;
              directLight.color = uSpillCol[k] * sf; directLight.direction = (viewMatrix * vec4(sL, 0.0)).xyz;
              RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
              reflectedLight.directSpecular = gloss;
            }
          }
          // everything else: lamps, sky, windows, glowing water, light sent back by walls and ground
          vec3 wN = normalize((vec4(geometryNormal, 0.0) * viewMatrix).xyz), vc = volAt(vBathPos + gN * 0.3);
          vec3 li = textureLod(uLampVol, vc, 0.0).rgb * (uLampGain * uLampWeight), ld = volDir(textureLod(uLampDir, vc, 0.0).xyz);
          bathLocal = clamp(dot(li, vec3(0.3, 0.6, 0.1)) / uEnvRef, 0.15, 1.6);
          #ifdef USE_LIGHTMAP
            bathRelief = clamp(volLobe(ld, wN) / max(volLobe(ld, gN), 0.05), 0.35, 1.9);   // the lightmap knows the flat surface only: turn the light by the normal map
          #else
            float lw = volLobe(ld, wN), lb = volLobe(volDir(textureLod(uLampDirB, vc, 0.0).xyz), wN);
            irradiance += li * 0.25 * vec3(lw, mix(lw, lb, 0.25), lb);
          #endif
          float dl = length(ld);
          #if defined(BATH_RT) && BATH_RT > 1
            dl = 0.0;                              // mirror rays and shadow rays see the lamps themselves
          #elif defined(BATH_RT)
            li *= 1.0 - rtShare;
          #endif
          if (dl > 0.05){                          // highlight of the nearest lamps
            directLight.color = li * dl * dl; directLight.direction = normalize((viewMatrix * vec4(ld, 0.0)).xyz);
            vec3 keep = reflectedLight.directDiffuse;
            RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
            reflectedLight.directDiffuse = keep;
          }
        }`)
      .replace('#include <lights_fragment_maps>', THREE.ShaderChunk.lights_fragment_maps.replace('irradiance += lightMapIrradiance;', `float tread = treadShade(vBathPos, vBathN);
#if defined(BATH_RT) && BATH_RT > 1
tread = mix(1.0, tread, 0.5);      // rays bring the wider part of this shade
#endif
irradiance += lightMapIrradiance * (bathRelief * tread);`) + `
        #if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
          iblIrradiance = vec3(0.0);               // the environment map is one picture from one place: good for reflections, not for soft light in corners
          radiance *= bathLocal;
        #endif`)
      .replace('#include <lights_fragment_end>', `
        #ifdef BATH_RT
          #if BATH_RT > 1                        // see the head of js/rt/live.js for who brings which light
            irradiance = max(irradiance * rtOpen + PI * rtDiffuse, 0.0); radiance = rtMirror;
          #endif
          #if BATH_RT < 2
            radiance = mix(radiance, rtMirror, rtShare);
          #endif
        #endif
        #include <lights_fragment_end>`)
      .replace('#include <opaque_fragment>', (opts.afterLights || '') + `
        outgoingLight = min(outgoingLight, vec3(4000.0));   // a mirror-smooth wet stone can exceed what a half float holds; one infinite pixel would spread through MSAA and mip levels
        #include <opaque_fragment>`);
  };
  // Materials with the same code share one program: far fewer shaders to compile and to switch between.
  const code = [opts.vertexPars, opts.vertexMain, opts.extraPars, opts.afterNormal, opts.afterLights].join('\u0001');
  if (!CODE.has(code)) CODE.set(code, CODE.size);
  const id = 'bath' + CODE.get(code);
  mat.customProgramCacheKey = () => id;
  return mat;
}
const CODE = new Map();
// The picture is drawn smaller than the screen and put together over several pictures (taa.js), so textures have to come from a finer level
// than the drawn size asks for. Lookups that a material has replaced by its own are left alone.
function sharpTextures(sh, more = '') {
  let hit = false;
  for (const [chunk, a, b] of [['map_fragment', 'texture2D( map, vMapUv )', 'texture2D( map, vMapUv, uMipBias )'], ['normal_fragment_maps', 'texture2D( normalMap, vNormalMapUv )', 'texture2D( normalMap, vNormalMapUv, 0.6 * uMipBias )'],
    ['roughnessmap_fragment', 'texture2D( roughnessMap, vRoughnessMapUv )', 'texture2D( roughnessMap, vRoughnessMapUv, uMipBias )']]) {
    const inc = `#include <${chunk}>`; if (!sh.fragmentShader.includes(inc)) continue;
    hit = true; sh.fragmentShader = sh.fragmentShader.replace(inc, () => THREE.ShaderChunk[chunk].replaceAll(a, b));
  }
  if (!hit) return; sh.uniforms.uMipBias = FRAME_UNIFORMS.uMipBias;
  if (!/uniform float uMipBias/.test(sh.fragmentShader + more)) sh.fragmentShader = 'uniform float uMipBias;\n' + sh.fragmentShader;
}
