// The lamps of the courtyard as light sources. Most are found in the models themselves: every globe of the material glass_lamp in the world
// that buildWorld() returns, so a new kind of lamp needs no entry here. The table HOUSE holds what the models do not tell.
//   localLights()  lamps that shine to all sides: { kind: 'lamp' | 'lantern' (small), pos, color, r }. Irradiance at distance d: color / max(d, r)^2.
//                  Ray-traced shadows, photo mode and the glitter in the water use this list.
//   allLights()    the same and what only the light bake needs: { kind: 'flood', dir, cos: [none, full], ... }, smoothstep between the two
//                  cosines, and { kind: 'fairy' }: the small lights in the firs, gathered into a few points for each tree.
// Not in these lists: the six floodlights of layout.spots (their direct light is always computed live), windows and pools (they glow as
// surfaces), all other lenses of the material flood_lens (they glow but throw no light), and the hidden washers of the walls (build/bake/light.py).
import { EXTRA } from './scene_data.js';

export const LAMP_COLOR = [1.0, 0.70, 0.40], LAMP_POWER = 5.2, GLOBE = 0.155;      // power of a globe with radius GLOBE
const WARM = [1.0, 0.76, 0.48];

// Per plan. lamps: [x, y, z, power, radius] of lamps whose power does not follow from their size, or that have no globe in the model.
// floods: [x, y, z, target x, y, z, power, half angle of full light, half angle without light (degrees)], LED floodlights on the attics of the portals.
const HOUSE = { 4: {
  lamps: [[-69.92, 4.69, 0.1, 4.5, 0.114], [70.76, 4.69, -0.2, 4.5, 0.114], [-24.25, 2.75, 28.1, 3, 0.09], [25.25, 2.75, 28.1, 3, 0.09]],      // in the two portal arches; at the porch doors of the restaurant
  floods: [[-69.1, 10.15, 0.92, -44.07, -1.3, 3.1], [-69.1, 10.15, -0.72, -44.07, -1.3, -2.9], [69.94, 10.15, 0.62, 44.91, -1.3, 2.8], [69.94, 10.15, -1.02, 44.91, -1.3, -3.2]].map(q => [...q, 210, 34, 82]),
} };

// Centres and radii of the globes of one mesh (its own coordinates): pieces that share corner points.
function globes(geometry) {
  const P = geometry.attributes.position, ix = geometry.index, n = P.count, up = Int32Array.from({ length: n }, (_, i) => i), at = new Map();
  const find = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  for (let i = 0; i < n; i++) { const k = [P.getX(i), P.getY(i), P.getZ(i)].map(v => Math.round(v * 2000)).join(); if (at.has(k)) up[find(i)] = find(at.get(k)); else at.set(k, i); }
  for (let t = 0; t < (ix ? ix.count : n); t += 3) { const [a, b, c] = [0, 1, 2].map(k => find(ix ? ix.getX(t + k) : t + k)); up[b] = a; up[find(c)] = find(a); }
  const box = new Map();
  for (let i = 0; i < n; i++) { const r = find(i), p = [P.getX(i), P.getY(i), P.getZ(i)], b = box.get(r) || [...p, ...p]; for (let k = 0; k < 3; k++) { b[k] = Math.min(b[k], p[k]); b[k + 3] = Math.max(b[k + 3], p[k]); } box.set(r, b); }
  const out = [];
  for (const b of [...box.values()].sort((p, q) => (q[3] - q[0]) - (p[3] - p[0]))) {
    const c = [0, 1, 2].map(k => (b[k] + b[k + 3]) / 2), r = Math.max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) / 2;
    if (r > 0.02 && !out.some(o => Math.hypot(o.c[0] - c[0], o.c[1] - c[1], o.c[2] - c[2]) < o.r + r * 0.5)) out.push({ c, r });     // inner shells and rings belong to the big one
  }
  return out;
}
// Calls f(mesh, matrix of one copy) for everything in the world with a certain material.
function each(root, name, f) {
  root.updateMatrixWorld?.(true);
  root.traverse(o => {
    if (!o.isMesh || !name.test(o.material?.name || '')) return; const W = o.matrixWorld.elements;
    const go = (m, p) => [0, 1, 2].map(k => m[k] * p[0] + m[4 + k] * p[1] + m[8 + k] * p[2] + m[12 + k]);
    for (let i = 0; i < (o.isInstancedMesh ? o.count : 1); i++) { const M = o.isInstancedMesh ? o.instanceMatrix.array.subarray(i * 16, i * 16 + 16) : null; f(o, p => go(W, M ? go(M, p) : p), M ? Math.hypot(M[0], M[1], M[2]) : 1); }
  });
}

// root: the group that buildWorld() returns. Without it only the lamps that the layout and the tables name are known.
export function localLights(layout, root) {
  const out = [], put = (pos, r, power, color = LAMP_COLOR) => out.push({ kind: r > 0.13 ? 'lamp' : 'lantern', pos, color: color.map(v => v * power), r }), add = (pos, r) => put(pos, r, Math.min(Math.max((r / GLOBE) ** 2, 0.12), 1.4) * LAMP_POWER);
  if (root) { const known = new Map(); each(root, /glass_lamp/, (o, go, s) => { const k = o.geometry.attributes.position; let g = known.get(k); if (!g) known.set(k, g = globes(o.geometry)); for (const q of g) add(go(q.c), q.r * s); }); }
  if (!out.length) {
    for (const [x, z, a] of layout.lamps) for (const s of [-1, 1]) add([x + Math.cos(a) * s * layout.lamp_globe_dx, layout.lamp_globe_y, z - Math.sin(a) * s * layout.lamp_globe_dx], layout.walk ? 0.2 : GLOBE);
    for (const [x, y, z, a] of EXTRA.wall_lantern || []) add([x + Math.sin(a) * 0.42, y + 0.005, z + Math.cos(a) * 0.42], 0.125);
    for (const [x, y, z] of EXTRA.terrace_lamp || []) add([x, y + 1.425, z], 0.125);
  }
  for (const [x, y, z, power, r] of HOUSE[layout.version]?.lamps || []) {
    const i = out.findIndex(l => Math.hypot(l.pos[0] - x, l.pos[1] - y, l.pos[2] - z) < 0.4); if (i >= 0) out[i].color = WARM.map(v => v * power); else put([x, y, z], r, power, WARM);
  }
  return out;
}

export function allLights(layout, root) {
  const out = localLights(layout, root), rad = Math.PI / 180;
  for (const [x, y, z, a, b, c, power, full, none] of HOUSE[layout.version]?.floods || []) {
    const d = [a - x, b - y, c - z], l = Math.hypot(...d); out.push({ kind: 'flood', pos: [x, y, z], dir: d.map(v => v / l), cos: [Math.cos(none * rad), Math.cos(full * rad)], color: [1, 0.80, 0.50].map(v => v * power), r: 0.15 });
  }
  const POINTS = 8, glow = [1.0, 0.56, 0.22].map(v => v * 5);       // points per tree; radiance of the material fairy (surfaces.js)
  if (root) each(root, /fairy/, (o, go, s) => {
    const P = o.geometry.attributes.position, ix = o.geometry.index, n = (ix ? ix.count : P.count) / 3, at = i => { const k = ix ? ix.getX(i) : i; return [P.getX(k), P.getY(k), P.getZ(k)]; }, all = []; let area = 0;
    for (let t = 0; t < n; t++) { const [a, b, c] = [at(t * 3), at(t * 3 + 1), at(t * 3 + 2)], u = b.map((v, k) => v - a[k]), w = c.map((v, k) => v - a[k]); area += Math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]) / 2; all.push(a.map((v, k) => (v + b[k] + c[k]) / 3)); }
    all.sort((a, b) => a[1] - b[1]); const m = Math.min(POINTS, all.length), I = area * s * s / 4 / m;                     // small convex lights: radiant intensity = radiance x surface / 4
    for (let i = 0; i < m; i++) out.push({ kind: 'fairy', pos: go(all[Math.floor((i + 0.5) / m * all.length)]), color: glow.map(v => v * I), r: 0.03 });
  });
  return out;
}
