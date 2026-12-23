// The three pools as one map seen from above, drawn once on the graphics card from the outlines in layout.js.
// Everything that wants to know "where is water, how deep, how far is the edge" reads this texture (GLSL) or the functions below (JS).
import * as THREE from 'three';

export const POOL_RECT = { x: -56, z: -24, w: 112, h: 48 };      // metres covered by the map
const KEYS = ['swim', 'thermal', 'leisure'];

// poolMap(xz): x = metres to the water's edge (negative inside the water), y = depth of the floor below the surface in metres (steps included),
//              z = 0 swim, 1 thermal, 2 leisure, w = metres to the nearest edge that has steps under water (99 where there is none)
export const POOL_GLSL = /* glsl */`
#ifndef BATH_POOLMAP
#define BATH_POOLMAP
uniform highp sampler2D uPoolMap;
vec4 poolMap(vec2 xz){ return textureLod(uPoolMap, (xz - vec2(${POOL_RECT.x.toFixed(1)}, ${POOL_RECT.z.toFixed(1)})) / vec2(${POOL_RECT.w.toFixed(1)}, ${POOL_RECT.h.toFixed(1)}), 0.0); }
#endif
`;
export const POOL_UNIFORMS = { uPoolMap: { value: null } };       // shared by reference

// size: texels along x. 2048 gives 5.5 cm. Call once before the first picture; again after a lost context.
export function drawPoolMap(renderer, layout, size = 2048) {
  const w = size, h = Math.round(size * POOL_RECT.h / POOL_RECT.w), N = 128;
  const rt = POOL_UNIFORMS.uPoolMap.value?.isRenderTargetTexture ? POOL_UNIFORMS.uPoolMap.value.userData.rt : new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
  const u = { uP: { value: Array.from({ length: N }, () => new THREE.Vector4()) }, uN: { value: 0 }, uInfo: { value: new THREE.Vector4() }, uSize: { value: new THREE.Vector2(w, h) }, uWhirl: { value: Array.from({ length: 2 }, () => new THREE.Vector4(0, 0, 0, 0)) }, uGap: { value: Array.from({ length: 2 }, () => new THREE.Vector2()) } };
  const m = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, toneMapped: false, uniforms: u, vertexShader: 'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: /* glsl */`
      uniform vec4 uP[${N}]; uniform int uN; uniform vec4 uInfo; uniform vec2 uSize; uniform vec4 uWhirl[2]; uniform vec2 uGap[2];   // uP: x, z, kind of the edge that starts here; uInfo: depth, step width, number of steps, pool number
      void main(){
        vec2 p = gl_FragCoord.xy / uSize * vec2(${POOL_RECT.w.toFixed(1)}, ${POOL_RECT.h.toFixed(1)}) + vec2(${POOL_RECT.x.toFixed(1)}, ${POOL_RECT.z.toFixed(1)});
        float d = 1e6, s = 1e6; bool inside = false; vec4 a = uP[uN - 1];
        for (int i = 0; i < ${N}; i++){
          if (i >= uN) break;
          vec4 b = uP[i]; vec2 e = b.xy - a.xy, q = p - a.xy; float t = clamp(dot(q, e) / max(dot(e, e), 1e-9), 0.0, 1.0); vec2 r = q - e * t; float l = dot(r, r);
          d = min(d, l); if (a.z > 0.5) s = min(s, l);
          if ((a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) inside = !inside;
          a = b;
        }
        d = sqrt(d); s = min(sqrt(s), 99.0); float D = uInfo.x, k = s / uInfo.y, y = k < uInfo.z ? (floor(k) + 1.0) * D / (uInfo.z + 1.0) : D;
        for (int i = 0; i < 2; i++){                                     // low walls that stand in the pool (whirl circle)
          vec4 c = uWhirl[i]; if (c.w <= 0.0) continue; vec2 q = p - c.xy; float r = length(q), g = degrees(atan(q.y, q.x)); if (g < 0.0) g += 360.0;
          if (r > c.z && r < c.w && !(g > uGap[i].x && g < uGap[i].y)) y = i == 0 ? 0.42 : 0.10; }
        gl_FragColor = vec4(inside ? -d : d, y, uInfo.w, s); }` });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const tri = new THREE.Mesh(g, m), cam = new THREE.Camera(); tri.frustumCulled = false; const sc = new THREE.Scene(); sc.add(tri);
  const keep = [renderer.getRenderTarget(), renderer.autoClear]; renderer.autoClear = false;
  const X = x => Math.round((x - POOL_RECT.x) / POOL_RECT.w * w), cut = [-27.4, 27.4];
  KEYS.forEach((key, n) => {
    const p = layout.pools[key]; if (!p?.pts) return; if (p.pts.length > N) console.warn('pool outline too long:', key, p.pts.length);
    p.pts.forEach(([x, z, k], i) => u.uP.value[i]?.set(x, z, k || 0, 0)); u.uN.value = Math.min(p.pts.length, N); u.uInfo.value.set(p.depth, p.step_w || 0.38, p.step_n || 0, n);
    const wh = key === 'leisure' && layout.whirl; u.uWhirl.value.forEach(v => v.set(0, 0, 0, 0));
    if (wh) { u.uWhirl.value[0].set(wh.cx, wh.cz, wh.inner_ring.r_in, wh.inner_ring.r_out); u.uGap.value[0].set(...wh.inner_ring.gap_deg); u.uWhirl.value[1].set(wh.cx, wh.cz, wh.outer_wall.r_in, wh.outer_wall.r_out); u.uGap.value[1].set(...wh.outer_wall.gap_deg); }
    const [a, b] = [n === 0 ? X(cut[0]) : n === 1 ? X(cut[1]) : 0, n === 0 ? X(cut[1]) : n === 1 ? w : X(cut[0])];
    rt.scissorTest = true; rt.scissor.set(a, 0, b - a, h); rt.viewport.set(0, 0, w, h); renderer.setRenderTarget(rt); renderer.render(sc, cam);
  });
  rt.scissorTest = false; renderer.setRenderTarget(keep[0]); renderer.autoClear = keep[1]; m.dispose(); g.dispose();
  rt.texture.userData.rt = rt; POOL_UNIFORMS.uPoolMap.value = rt.texture; return rt.texture;
}

// ------------------------------------------------------------------ the same on the processor
// Signed distance to a pool's water edge (negative inside), nearest edge point (ex, ez), outward normal (nx, nz), kind of that edge.
export function polyEdge(p, x, z) {
  const P = p.pts, n = P.length; let best = 1e18, ex = 0, ez = 0, tx = 1, tz = 0, kind = 0, inside = false;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const a = P[j], b = P[i], dx = b[0] - a[0], dz = b[1] - a[1], l = dx * dx + dz * dz || 1e-12, t = Math.min(1, Math.max(0, ((x - a[0]) * dx + (z - a[1]) * dz) / l)), qx = a[0] + dx * t, qz = a[1] + dz * t, d = (x - qx) ** 2 + (z - qz) ** 2;
    if (d < best) { best = d; ex = qx; ez = qz; const k = Math.sqrt(l); tx = dx / k; tz = dz / k; kind = a[2] || 0; }
    if ((a[1] > z) !== (b[1] > z) && x < dx * (z - a[1]) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  const d = Math.sqrt(best), s = inside ? -1 : 1; let nx, nz;
  if (d > 1e-4) { nx = (x - ex) / d * s; nz = (z - ez) / d * s; } else { nx = tz; nz = -tx; const e = 0.01; if (insideOf(P, ex + nx * e, ez + nz * e)) { nx = -nx; nz = -nz; } }
  return { d: d * s, ex, ez, nx, nz, kind };
}
export function insideOf(P, x, z) { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const a = P[j], b = P[i]; if ((a[1] > z) !== (b[1] > z) && x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]) c = !c; } return c; }
