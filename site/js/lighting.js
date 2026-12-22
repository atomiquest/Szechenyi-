// Shared light model of the courtyard. Surfaces, water and steam all call the same GLSL,
// so a statue's shadow on the ground and its shadow hanging in the steam always agree.
import * as THREE from 'three';

export const SPOT_N = 6;      // floodlights with shadow maps
export const CAP_N = 7;       // capsules that stand in for the visitor's own body
export const SHADOW_LAYER = 1; // objects on this layer cast floodlight shadows

const LAMP_COLOR = [1.0, 0.70, 0.40];
const VOL = { min: [-68, -0.5, -36], size: [136, 15, 72], dim: [136, 15, 72] };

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
uniform highp sampler2DShadow uShadowAtlas;
uniform highp sampler3D uLampVol;    // rgb: irradiance of all lamps, windows and glowing pools
uniform highp sampler3D uLampDir;    // xyz: mean direction towards that light (length = how directional)
uniform vec3 uVolMin, uVolSize;
uniform vec4 uCapA[${CAP_N}];        // visitor capsules: a.xyz, radius
uniform vec3 uCapB[${CAP_N}];
uniform vec4 uVisitor;               // sphere around all capsules: centre, radius squared
uniform float uLampGain;

// Falloff of floodlight i at p without shadow. L points from p to the light.
float spotAtten(int i, vec3 p, out vec3 L, out float dist){
  vec3 d = uSpotPos[i] - p;
  float d2 = dot(d, d);
  dist = sqrt(d2);
  L = d / dist;
  float c = dot(-L, uSpotDir[i]);
  if (c < uSpotCone[i].x || dist > uSpotCone[i].z) return 0.0;
  float cone = smoothstep(uSpotCone[i].x, uSpotCone[i].y, c);
  float w = d2 / (uSpotCone[i].z * uSpotCone[i].z); w = 1.0 - w * w;
  return cone * w * w / (d2 + 2.5);
}

// Squared distance between segments p1-q1 and p2-q2.
float segDist2(vec3 p1, vec3 q1, vec3 p2, vec3 q2){
  vec3 d1 = q1 - p1, d2 = q2 - p2, r = p1 - p2;
  float a = dot(d1, d1), e = max(dot(d2, d2), 1e-5), f = dot(d2, r), c = dot(d1, r), b = dot(d1, d2);
  float den = a * e - b * b;
  float s = den > 1e-6 ? clamp((b * f - c * e) / den, 0.0, 1.0) : 0.0;
  float t = clamp((b * s + f) / e, 0.0, 1.0);
  s = clamp((b * t - c) / a, 0.0, 1.0);
  vec3 v = r + d1 * s - d2 * t;
  return dot(v, v);
}

// The visitor's own shadow. 1 = lit.
float visitorShadow(int i, vec3 p){
  if (uSpotCone[i].w < 0.5) return 1.0;
  vec3 c = uVisitor.xyz - p, D = uSpotPos[i] - p;        // most light passes well clear of the visitor
  c -= D * clamp(dot(c, D) / dot(D, D), 0.0, 1.0);
  if (dot(c, c) > uVisitor.w) return 1.0;
  float v = 1.0;
  for (int k = 0; k < ${CAP_N}; k++){
    float r = uCapA[k].w;
    if (r <= 0.0) continue;
    float d = sqrt(segDist2(p, uSpotPos[i], uCapA[k].xyz, uCapB[k]));
    v = min(v, smoothstep(r * 0.82, r * 1.12, d));
  }
  return v;
}

// Shadow of static objects + visitor for floodlight i. 1 = lit.
float spotShadow(int i, vec3 p, float bias){
  vec4 q = uSpotMat[i] * vec4(p, 1.0);
  if (q.w <= 0.0) return 0.0;
  vec3 s = q.xyz / q.w;
  vec4 t = uSpotTile[i];
  if (s.x < t.x || s.y < t.y || s.x > t.z || s.y > t.w) return 0.0;
  float lit = texture(uShadowAtlas, vec3(s.xy, s.z - bias));
  return lit > 0.0 ? lit * visitorShadow(i, p) : 0.0;
}

// Slightly wider penumbra for surfaces (5 taps). radius 0: one tap, for pixels larger than the penumbra.
float spotShadowSoft(int i, vec3 p, float bias, float radius){
  vec4 q = uSpotMat[i] * vec4(p, 1.0);
  if (q.w <= 0.0) return 0.0;
  vec3 s = q.xyz / q.w;
  vec4 t = uSpotTile[i];
  if (s.x < t.x || s.y < t.y || s.x > t.z || s.y > t.w) return 0.0;
  float z = s.z - bias, lit = texture(uShadowAtlas, vec3(s.xy, z)) * 2.0;
  if (radius > 0.0){
    vec2 e = radius / vec2(textureSize(uShadowAtlas, 0));
    lit += texture(uShadowAtlas, vec3(s.xy + e * vec2( 0.9, 0.4), z));
    lit += texture(uShadowAtlas, vec3(s.xy + e * vec2(-0.4, 0.9), z));
    lit += texture(uShadowAtlas, vec3(s.xy + e * vec2(-0.9,-0.4), z));
    lit += texture(uShadowAtlas, vec3(s.xy + e * vec2( 0.4,-0.9), z));
  } else lit *= 3.0;
  return lit > 0.0 ? lit / 6.0 * visitorShadow(i, p) : 0.0;
}

// Light of all lamps, windows and glowing water at p. dir: towards it, length 0..1.
vec3 lampLight(vec3 p, out vec3 dir){
  vec3 c = (p - uVolMin) / uVolSize;
  dir = textureLod(uLampDir, c, 0.0).xyz;          // explicit level: this runs inside loops and branches
  return textureLod(uLampVol, c, 0.0).rgb * uLampGain;
}
vec3 lampLight(vec3 p){ return textureLod(uLampVol, (p - uVolMin) / uVolSize, 0.0).rgb * uLampGain; }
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
    const vol = buildLampVolume(layout);
    this.uniforms = {
      uSpotPos: { value: v3() }, uSpotDir: { value: v3() }, uSpotCol: { value: v3() },
      uSpotCone: { value: v4() }, uSpotTile: { value: v4() },
      uSpotMat: { value: this.spots.map(() => new THREE.Matrix4()) },
      uShadowAtlas: { value: depth },
      uLampVol: { value: vol.col }, uLampDir: { value: vol.dir },
      uVolMin: { value: new THREE.Vector3(...VOL.min) }, uVolSize: { value: new THREE.Vector3(...VOL.size) },
      uCapA: { value: Array.from({ length: CAP_N }, () => new THREE.Vector4(0, -99, 0, 0)) },
      uCapB: { value: Array.from({ length: CAP_N }, () => new THREE.Vector3(0, -99, 0)) },
      uVisitor: { value: new THREE.Vector4(0, -99, 0, 0) },
      uLampGain: { value: 1 },
    };
    this.updateSpots();
  }

  // Call after moving, dimming or toggling a floodlight (spots[i].on / .gain).
  updateSpots() {
    const u = this.uniforms, m = new THREE.Matrix4();
    this.spots.forEach((s, i) => {
      s.cam.updateMatrixWorld();
      u.uSpotPos.value[i].copy(s.cam.position);
      s.cam.getWorldDirection(u.uSpotDir.value[i]);
      u.uSpotCol.value[i].set(...s.color).multiplyScalar(s.power * s.on * s.gain / 10);
      const h = THREE.MathUtils.degToRad(s.half);
      u.uSpotCone.value[i].set(Math.cos(h), Math.cos(h * 0.55), s.far, u.uSpotCone.value[i].w);
      const cx = i % 3, cy = Math.floor(i / 3), e = 1.5 / this.tile;
      u.uSpotTile.value[i].set((cx + e) / 3, (cy + e) / 2, (cx + 1 - e) / 3, (cy + 1 - e) / 2);
      m.set(0.5 / 3, 0, 0, (cx + 0.5) / 3, 0, 0.5 / 2, 0, (cy + 0.5) / 2, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
      u.uSpotMat.value[i].multiplyMatrices(m, s.cam.projectionMatrix).multiply(s.cam.matrixWorldInverse);
    });
  }

  // Everything that casts is static, so this runs once after loading (and again if something moves).
  renderShadows(renderer, scene) {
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

  // Visitor body for self-shadowing. eye: Vector3 (camera), yaw: radians, wave: 0..1 raised arms, floorY: feet.
  setVisitor(eye, yaw, { wave = 0, time = 0, floorY = 0, visible = true } = {}) {
    const A = this.uniforms.uCapA.value, B = this.uniforms.uCapB.value;
    if (!visible) { A.forEach(a => { a.w = 0; }); this.uniforms.uVisitor.value.w = 0; return; }
    const sx = Math.cos(yaw), sz = -Math.sin(yaw);       // visitor's right-hand direction
    const top = eye.y + 0.02, put = (k, ax, ay, bx, by, r, fwd = 0) => {
      A[k].set(eye.x + sx * ax + sz * fwd, ay, eye.z + sz * ax - sx * fwd, r);
      B[k].set(eye.x + sx * bx + sz * fwd, by, eye.z + sz * bx - sx * fwd);
    };
    const back = -0.06, sh = top - 0.24, hip = top - 0.78;
    put(0, 0, top + 0.02, 0, top - 0.06, 0.105, back);            // head
    put(1, 0, sh - 0.06, 0, hip, 0.165, back);                    // torso
    put(2, -0.13, sh, 0.13, sh, 0.085, back);                     // shoulders
    put(3, -0.09, hip, -0.12, Math.max(floorY, hip - 0.86), 0.085, back);
    put(4, 0.09, hip, 0.12, Math.max(floorY, hip - 0.86), 0.085, back);
    const w = Math.sin(time * 5) * 0.16 * wave;
    const hx = THREE.MathUtils.lerp(0.27, 0.52, wave), hy = THREE.MathUtils.lerp(sh - 0.62, sh + 0.56, wave);
    put(5, -0.22, sh, -hx + w, hy, 0.045, back);
    put(6, 0.22, sh, hx + w, hy, 0.045, back);
    const ball = this.uniforms.uVisitor.value.set(eye.x, (top + Math.min(A[3].y, B[3].y)) / 2, eye.z, 0); let R = 0;
    for (let k = 0; k < CAP_N; k++) R = Math.max(R, 1.15 * A[k].w + Math.max(Math.hypot(A[k].x - ball.x, A[k].y - ball.y, A[k].z - ball.z), Math.hypot(B[k].x - ball.x, B[k].y - ball.y, B[k].z - ball.z)));
    ball.w = R * R;
    this.uniforms.uSpotCone.value.forEach((c, i) => {             // only test beams the visitor stands in
      const s = this.spots[i], d = _v.copy(eye).sub(s.cam.position), l = d.length();
      const cos = d.dot(this.uniforms.uSpotDir.value[i]) / l;
      c.w = l < s.far && cos > Math.cos(THREE.MathUtils.degToRad(Math.min(s.half + 24, 89))) ? 1 : 0;
    });
  }
}

const _v = new THREE.Vector3();

// Irradiance of lamps, lit windows and the glowing pools on a 1 m grid.
function buildLampVolume(L) {
  const [nx, ny, nz] = VOL.dim, N = nx * ny * nz;
  const src = [];
  for (const [x, z, r] of L.lamps) for (const s of [-1, 1])
    src.push([x + Math.cos(r) * s * L.lamp_globe_dx, L.lamp_globe_y, z - Math.sin(r) * s * L.lamp_globe_dx, ...LAMP_COLOR.map(c => c * 5.2), 0.5, 0]);
  // underwater lights make the pools glow upwards
  const pool = (x, z, area, c, k) => src.push([x, -0.3, z, c[0] * k * area, c[1] * k * area, c[2] * k * area, 3.0, 1]);
  const P = L.pools, K = 0.11;
  for (let x = -22; x <= 22; x += 5.5) for (const z of [-4.5, 4.5]) pool(x, z, 50, [0.45, 0.9, 1.35], K);
  for (const h of [P.thermal, P.leisure]) for (const [r, n] of [[5, 2], [11, 4], [17, 6]]) for (let i = 0; i < n; i++) {
    const a = -Math.PI / 2 + Math.PI * (i + 0.5) / n;
    pool(h.cx + h.side * Math.cos(a) * r, h.cz + Math.sin(a) * r, 55, h === P.thermal ? [0.6, 0.85, 0.8] : [0.55, 0.9, 1.0], K);
  }
  const col = new Uint16Array(N * 4), dir = new Uint16Array(N * 4), H = THREE.DataUtils.toHalfFloat;
  let o = 0;
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++, o += 4) {
    const x = VOL.min[0] + (i + 0.5), y = VOL.min[1] + (j + 0.5), z = VOL.min[2] + (k + 0.5);
    let r = 0.085, g = 0.145, b = 0.36, dx = 0, dy = 0.12, dz = 0, w = 0.16; // blue-hour sky (irradiance of an open horizontal surface)
    for (const s of src) {
      const ax = s[0] - x, ay = s[1] - y, az = s[2] - z, d2 = ax * ax + ay * ay + az * az, q = Math.sqrt(d2) + 1e-4;
      let f = 1 / (d2 + s[6]);
      if (s[7]) f *= Math.max(0, -ay / q) * 0.9 + 0.1;       // a water surface radiates like a Lambertian panel
      r += s[3] * f; g += s[4] * f; b += s[5] * f;
      const l = (s[3] * 0.3 + s[4] * 0.6 + s[5] * 0.1) * f;
      dx += ax / q * l; dy += ay / q * l; dz += az / q * l; w += l;
    }
    col[o] = H(r); col[o + 1] = H(g); col[o + 2] = H(b); col[o + 3] = H(1);
    dir[o] = H(dx / w); dir[o + 1] = H(dy / w); dir[o + 2] = H(dz / w); dir[o + 3] = H(1);
  }
  const tex = d => {
    const t = new THREE.Data3DTexture(d, nx, ny, nz);
    t.format = THREE.RGBAFormat; t.type = THREE.HalfFloatType; t.minFilter = t.magFilter = THREE.LinearFilter;
    t.wrapS = t.wrapT = t.wrapR = THREE.ClampToEdgeWrapping; t.needsUpdate = true; return t;
  };
  return { col: tex(col), dir: tex(dir) };
}

// Adds the light model to a MeshStandardMaterial / MeshPhysicalMaterial.
// opts.lamps (default 1): weight of the lamp volume. opts.lampDiffuse: 0 when a baked lightmap already holds the lamps' diffuse light
// (their highlights still come from here).
// opts.extraPars / opts.afterNormal / opts.afterLights: GLSL hooks (world position is vBathPos). opts.uniforms: extra uniforms.
export function patchMaterial(mat, lighting, opts = {}) {
  const lampW = { value: opts.lamps ?? 1 }, lampD = { value: opts.lampDiffuse ?? 1 };
  mat.userData.lampWeight = lampW;
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, lighting.uniforms, { uLampWeight: lampW, uLampDiffuse: lampD }, opts.uniforms || {});
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vBathPos;\nvarying vec3 vBathN;\n' + (opts.vertexPars || ''))
      .replace('#include <project_vertex>', `#include <project_vertex>
        { vec4 bw = vec4(transformed, 1.0); vec3 bn = objectNormal;
          #ifdef USE_INSTANCING
            bw = instanceMatrix * bw; bn = mat3(instanceMatrix) * bn;
          #endif
          vBathPos = (modelMatrix * bw).xyz; vBathN = normalize(mat3(modelMatrix) * bn); }
        ${opts.vertexMain || ''}`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vBathPos;\nvarying vec3 vBathN;\nuniform float uLampWeight;\nuniform float uLampDiffuse;\n' + LIGHT_GLSL + (opts.extraPars || ''))
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + (opts.afterNormal || ''))
      .replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>
        {
          vec3 gN = normalize(vBathN) * (gl_FrontFacing ? 1.0 : -1.0);
          for (int i = 0; i < ${SPOT_N}; i++){
            vec3 L; float ds; float at = spotAtten(i, vBathPos, L, ds);
            if (at <= 1e-5) continue;
            float ndl = dot(gN, L);
            if (ndl <= -0.1) continue;
            float s = spotShadowSoft(i, vBathPos + gN * (0.012 + 0.0016 * ds), 0.00002, vViewPosition.z > 42.0 ? 0.0 : 1.4);
            if (s <= 0.0) continue;
            directLight.color = uSpotCol[i] * at * s;
            directLight.direction = (viewMatrix * vec4(L, 0.0)).xyz;
            RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
          }
          vec3 ld; vec3 li = lampLight(vBathPos + gN * 0.4, ld) * uLampWeight;
          float dl = clamp(length(ld), 0.0, 1.0);
          if (dl > 0.02){
            directLight.color = li * dl * dl;
            directLight.direction = normalize((viewMatrix * vec4(ld, 0.0)).xyz);
            vec3 keep = reflectedLight.directDiffuse;
            RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
            reflectedLight.directDiffuse = mix(keep, reflectedLight.directDiffuse, uLampDiffuse);
          }
          irradiance += li * (1.0 - dl * dl) * 0.35 * uLampDiffuse;
        }`)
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
