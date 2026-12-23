// First-person walking: mouse, keyboard, touch; collisions with the courtyard; stepping into the pools and out again.
import * as THREE from 'three';
import { polyEdge, insideOf } from './poolmap.js';

const EYE = 1.68, BODY = 0.28, WATER_EYE = 0.38, TAU = Math.PI * 2;
const STEP_UP = 0.32, STEP_DOWN = 0.7;          // the highest step one walks up, the highest ledge one steps down from
const CELL = 0.25, IN_REACH = 3;               // grid on which ways are looked for (metres); how far off the rim E still leads into the water
const NONE = { box: [], circle: [], seg: [] };
const DIRS = Array.from({ length: 16 }, (_, i) => [Math.cos(i * TAU / 16), Math.sin(i * TAU / 16)]);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = t => t * t * t * (t * (t * 6 - 15) + 10), damp = (rate, dt) => 1 - Math.exp(-rate * dt);
const wrap = a => { a = (a + Math.PI) % TAU; return a < 0 ? a + Math.PI : a - Math.PI; };

// ------------------------------------------------------------------ plan geometry
// Signed distance to a pool's water edge (negative inside), nearest edge point (ex, ez) and outward normal (nx, nz).
export function poolEdge(p, x, z) {
  if (p.type === 'poly') return polyEdge(p, x, z);
  if (p.type === 'rect') {
    const cx = clamp(x, p.x0, p.x1), cz = clamp(z, p.z0, p.z1);
    if (cx !== x || cz !== z) { const d = Math.hypot(x - cx, z - cz); return { d, ex: cx, ez: cz, nx: (x - cx) / d, nz: (z - cz) / d }; }
    const s = [[x - p.x0, p.x0, z, -1, 0], [p.x1 - x, p.x1, z, 1, 0], [z - p.z0, x, p.z0, 0, -1], [p.z1 - z, x, p.z1, 0, 1]].sort((a, b) => a[0] - b[0])[0];
    return { d: -s[0], ex: s[1], ez: s[2], nx: s[3], nz: s[4] };
  }
  const dx = x - p.cx, dz = z - p.cz, front = p.side * dx >= 0, r = Math.hypot(dx, dz) || 1e-6;
  const sz = clamp(z, p.cz - p.r, p.cz + p.r), dSeg = Math.hypot(dx, z - sz);
  if (front) {
    const inside = r < p.r;
    if (inside && Math.abs(dx) < p.r - r) return { d: -Math.abs(dx), ex: p.cx, ez: z, nx: -p.side, nz: 0, straight: true };
    return { d: r - p.r, ex: p.cx + dx / r * p.r, ez: p.cz + dz / r * p.r, nx: dx / r, nz: dz / r };
  }
  const d = dSeg || 1e-6; return { d, ex: p.cx, ez: sz, nx: dx / d, nz: (z - sz) / d, straight: true };
}

// Bands of stone beside the water: B = [outer edge of the first band, its height, outer edge of the second, its height, ...], d = metres from the water.
// soft > 0 turns each kerb between two bands into a ramp of that width.
function bands(d, B, soft) {
  let h = 0; for (let i = 0; i < B.length; i += 2) h += (B[i + 1] - (B[i + 3] ?? 0)) * (soft ? clamp((B[i] - d) / soft + 0.5, 0, 1) : d < B[i] ? 1 : 0);
  return h;
}
// Height of the paving, copings and gutters around the pools. soft = 0: as built, with sharp kerbs (where the guests put their feet);
// soft > 0: every kerb is a ramp that wide (what the visitor's eye rides on, so that it does not hop along the edge of a band).
export function floorHeight(layout, x, z, soft = 0) {
  for (const k in layout.pools) {
    const p = layout.pools[k], b = p.box; if (b && (x < b[0] - 2 || z < b[1] - 2 || x > b[2] + 2 || z > b[3] + 2)) continue;
    const e = poolEdge(p, x, z); if (e.d < 0 || e.d > 1.9 + soft / 2) continue;
    if (p.type === 'poly') {                       // coping, gutter and kerb run round the curved side and its corners; elsewhere there is only a coping
      const R = layout.rim, round = p.side && (Math.abs(e.ex) > 33 || Math.abs(e.ez) > 11.7);
      if (round) return bands(e.d, [0.3, 0.02, R.coping, 0.16, R.coping + R.gutter, 0.05, R.coping + R.gutter + R.kerb, 0.13], soft);
      if (e.d < 0.55 + soft / 2) return bands(e.d, [0.55, 0.10], soft); continue;
    }
    if (p.type === 'half' && !e.straight) return bands(e.d, [0.32, 0.02, 0.9, 0.16, 1.45, 0.05, 1.85, 0.13], soft);
    if (e.d < 0.55 + soft / 2) return bands(e.d, [0.55, 0.10], soft);
  }
  return 0;
}

// ------------------------------------------------------------------ furniture and plants
// Footprint of each kind of thing in EXTRA (scene_data) at the height of a body, 0.15 to 1.75 m over its foot, in its own frame:
// [x0, x1, z0, z1] in metres, measured from the props packs of the page; a single number is a radius round its foot (plants: out to
// where the leaves end, so that the eye stays outside them). Lamps, urns, statues, railings, showers, the fountain and the planter
// have their colliders elsewhere; what hangs on a wall, lies flat or stands out of reach needs none.
const BENCH = [-0.88, 0.87, -0.4, 0.33], CHAIR = [-0.37, 0.36, -0.36, 0.3], RACK = [-1.17, 1.17, -0.15, 0.19];
const FOOT = {
  bench_iron: BENCH, bench_towels_a: BENCH, bench_towels_b: BENCH, bench_towels_c: BENCH, bench_towels_d: BENCH, table_towels: [-0.75, 0.75, -0.3, 0.33], table_iron: [-0.75, 0.75, -0.3, 0.3],
  chair_iron: CHAIR, chair_towels_a: CHAIR, chair_towels_b: CHAIR, chair_towels_c: CHAIR, chair_towels_d: CHAIR, lounger: [-0.37, 0.37, -1, 0.99], lounger_up: [-0.37, 0.37, -0.83, 0.99], lounger_stack: [-2.16, 2.17, -0.58, 0.59],
  towel_rack_a: RACK, towel_rack_b: RACK, towel_rack_c: RACK, info_sign: [-0.32, 0.32, -0.07, 0.04], chalk_stand: [-0.36, 0.36, -0.24, 0.24], guard_podium: [-0.7, 0.7, -0.7, 1.01], rules_board: [-0.5, 0.5, 0, 0.05],
  bin_dome: [-0.3, 0.3, -0.23, 0.23], bin_ribbed: [-0.21, 0.21, -0.18, 0.18], ash_post: 0.11, stanchion: 0.05,
  conifer: 0.65, oleander: 0.68, tub_shrub: 0.55, pot_shrub: 0.42, tree_guard: 0.41,
};
// Colliders for them: a circle for what is about as long as it is wide, a bar with round ends (a segment with a radius) for the rest,
// both inside the footprint, so that nobody is held off by air. extra: { kind: [[x, y, z, facing, scale, stretch along x], ...] }.
// The hand rails of the pool stairs are taken from the layout, in their full length (they go on under water).
export function propColliders(extra, layout) {
  const circles = [], segments = [];
  for (const k in extra || {}) {
    const f = FOOT[k]; if (!f) continue;
    for (const [x, , z, r = 0, s = 1, sx = 1] of extra[k]) {
      if (typeof f === 'number') { circles.push([x, z, f * s]); continue; }
      const c = Math.cos(r), n = Math.sin(r), at = (lx, lz) => [x + (lx * sx * c + lz * n) * s, z + (-lx * sx * n + lz * c) * s];
      const hx = (f[1] - f[0]) / 2 * sx, hz = (f[3] - f[2]) / 2, mx = (f[0] + f[1]) / 2, mz = (f[2] + f[3]) / 2;
      if (Math.max(hx, hz) < 1.2 * Math.min(hx, hz)) circles.push([...at(mx, mz), (hx + hz) / 2 * s]);
      else if (hx > hz) segments.push([...at(mx - (hx - hz) / sx, mz), ...at(mx + (hx - hz) / sx, mz), hz * s]);
      else segments.push([...at(mx, mz - (hz - hx)), ...at(mx, mz + (hz - hx)), hx * s]);
    }
  }
  for (const q of layout?.rails || []) segments.push([q[0], q[1], q[2], q[3], 0.04]);
  return { circles, segments };
}

function defaultColliders(layout, given) {
  const box = [], circle = [], seg = [];
  for (const s of layout.statues) box.push([s.x - 0.7, s.z - 0.7, s.x + 0.7, s.z + 0.7]);
  if (!layout.version) box.push([-14.3, -11.8, 14.3, -9.2]);
  else { box.push([-12.6, -12.3, 12.6, -10.4]); for (const s of [1, -1]) { box.push([s * 12.6, -10.4, s * 9.6, -9.0].map((v, i, a) => i === 0 ? Math.min(a[0], a[2]) : i === 2 ? Math.max(a[0], a[2]) : v)); circle.push([s * layout.platform.drum[0], 0, layout.platform.lip_r + 0.05]); } for (const [x, z, r] of layout.fountains) circle.push([x, z, r + 0.1]); for (const [x, z] of layout.showers || layout.lamps_low || []) circle.push([x, z, 0.3]); for (const [x, z, r] of layout.planters || []) circle.push([x, z, r + 0.1]); }
  for (const [x, z] of layout.lamps) circle.push([x, z, 0.45]);
  for (const [x, z] of layout.urns) circle.push([x, z, 0.5]);
  for (const [x, z] of layout.pavilions) circle.push([x, z, 1.1]);
  for (const s of layout.spots) if (s.pos[1] < 1.5) circle.push([s.pos[0], s.pos[2], 0.22]);
  for (const f of layout.fence) seg.push([f[0], f[1], f[2], f[3], 0.06]);
  if (layout.version) circle.push([...layout.court.apse.slice(0, 2), layout.court.apse[2] + 0.4]); else circle.push([0, -30, 16.1]);
  if (!given?.circles?.length && !given?.boxes?.length) for (let i = 0; i < 6; i++) box.push([-11 + i * 4.4 - 0.55, 21.2, -11 + i * 4.4 + 0.55, 21.8]);   // loggia piers until the model says better
  return { box, circle, seg };
}

// ------------------------------------------------------------------ walker
export class Walker {
  // colliders (optional): { boxes: [[x0,z0,x1,z1]], circles: [[x,z,r]], segments: [[x0,z0,x1,z1,r]], ring: { cx, cz, r, z_min, z_max } or a polygon [[x,z],...],
  //   things: EXTRA of scene_data (furniture and plants: they get their colliders from the table FOOT) }
  constructor(camera, dom, layout, colliders = null) {
    this.camera = camera; this.dom = dom; this.layout = layout; camera.rotation.order = 'YXZ';
    this.position = new THREE.Vector3(0, 0, 14); this.vel = new THREE.Vector2();
    this.yaw = this.tYaw = 0; this.pitch = this.tPitch = 0; this.inWater = null; this.moving = 0; this.waving = 0; this.frozen = false;
    this.nearPool = null; this.floorY = 0; this.enabled = true;
    this.reduced = typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.sensitivity = 1; this.invertY = false; this.walkSpeed = 1.7; this.runSpeed = 4.0;
    this.zoom = 0; this._zoomHeld = false; this._pinch = 0;                  // 0..1: the right mouse button, or two fingers, bring things closer
    this._fingers = new Map(); this._spin = 0;                               // touch: who is on the glass and what for; how fast a flick still turns the head (radians per second)
    this.keys = new Set(); this.waveHeld = new Set(); this.axis = { x: 0, y: 0 };
    this.stick = { active: false, x0: 0, y0: 0, dx: 0, dy: 0 };
    // How the head is steered with a mouse. locked: the browser hides the cursor and hands over raw movement (as in a first-person
    // game). free: the same without that permission, the cursor is hidden and the head keeps turning at the edges. Neither: the
    // cursor belongs to the buttons; a click on the picture takes it back.
    this.locked = false; this.free = false; this.lockRefused = !('requestPointerLock' in (dom || {})); this._ever = false; this._ptr = null;
    this._h = {}; this._t = 0; this._phase = 0; this._stroke = 0; this._press = 0; this._glide = null; this._floor = 0; this._fv = 0; this._lvl = 0; this._bob = 0; this._drift = 0; this._idle = 0; this._sway = 1; this._ly = 0; this._lp = 0;
    this.setColliders(colliders);
    this._bind();
  }

  on(ev, fn) { (this._h[ev] ||= []).push(fn); return this; }
  off(ev, fn) { this._h[ev] = (this._h[ev] || []).filter(f => f !== fn); }
  emit(ev, arg) { for (const f of this._h[ev] || []) f(arg); }

  setColliders(given) {
    // terraces, platforms and steps: [height, outline], the highest first
    this.floors = (given?.floors || []).filter(f => Array.isArray(f?.[1]) && f[1].length > 2).map(([y, poly]) => ({ y, poly, box: [Math.min(...poly.map(p => p[0])), Math.min(...poly.map(p => p[1])), Math.max(...poly.map(p => p[0])), Math.max(...poly.map(p => p[1]))] })).sort((a, b) => b.y - a.y);
    const c = defaultColliders(this.layout, given), num = a => Array.isArray(a) && a.every(Number.isFinite);
    for (const b of given?.boxes || []) if (num(b)) c.box.push([Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])]);
    for (const a of given?.circles || []) if (num(a)) c.circle.push(a);
    for (const s of given?.segments || []) if (num(s)) c.seg.push([s[0], s[1], s[2], s[3], s[4] ?? 0.05]);
    if (given?.things) { const t = propColliders(given.things, this.layout); c.circle.push(...t.circles); c.seg.push(...t.segments); }
    this.col = c; this._index();
    this.ring = { zmin: -27.9, zmax: 28.9, cx: 30, cz: 0.5, r: 28.3 };
    const r = given?.ring; this.poly = null; if (this.layout.walk && !given?.walk) { this.poly = this.layout.walk; this._rims = null; return; }
    if (given?.walk) { this.poly = given.walk; this._rims = null; return; }
    if (Array.isArray(r) && r.length > 2 && Array.isArray(r[0])) this.poly = r;
    else if (r && typeof r === 'object') { const g = (...k) => k.map(n => r[n]).find(Number.isFinite); this.ring = { zmin: g('zmin', 'z0', 'z_min', 'zCzigler') ?? -27.9, zmax: g('zmax', 'z1', 'z_max', 'zFrancsek') ?? 28.9, cx: Math.abs(g('cx') ?? 30), cz: g('cz') ?? 0.5, r: g('r', 'R', 'r_walk') ?? 28.3, portal: 60.9 }; }
    this._rims = null;
  }

  // Which solid things can a body meet in each square of 2 m? Whatever is in the lists now stands still; circles that are added later
  // (the guests who walk) are asked one by one.
  _index() {
    const G = this._grid = new Map(), M = 1, { box, circle, seg } = this.col;
    const put = (k, o, x0, z0, x1, z1) => { for (let i = Math.floor((x0 - M) / 2); i <= Math.floor((x1 + M) / 2); i++) for (let j = Math.floor((z0 - M) / 2); j <= Math.floor((z1 + M) / 2); j++) { const key = i * 4096 + j; let c = G.get(key); if (!c) G.set(key, c = { box: [], circle: [], seg: [] }); c[k].push(o); } };
    for (const b of box) put('box', b, b[0], b[1], b[2], b[3]);
    for (const c of circle) put('circle', c, c[0] - c[2], c[1] - c[2], c[0] + c[2], c[1] + c[2]);
    for (const s of seg) put('seg', s, Math.min(s[0], s[2]) - s[4], Math.min(s[1], s[3]) - s[4], Math.max(s[0], s[2]) + s[4], Math.max(s[1], s[3]) + s[4]);
    this._nc = circle.length; this._still = { box, circle: circle.slice(), seg }; this._deck = new Map(); this._wet = {}; this._rims = null;
  }
  // Keeps a body of the given radius out of everything solid. Pools count as solid on foot, their walls do in the water.
  // level: height of the ground one stands on, null = any ground will do. walkers: mind the guests who walk as well.
  // probe: do not move; return how far the first round of pushes would shove the body (0 = nothing touches it).
  _solve(x, z, rad = BODY, pool = this.inWater, water = true, level = this._lvl, walkers = true, probe = false) {
    const all = this.col.circle, nc = this._nc;
    for (let it = 0; it < 5; it++) {
      let moved = 0;
      const push = (nx, nz, d) => { if (d > 0) { x += nx * d; z += nz * d; moved = Math.max(moved, d); } };
      const { box, circle, seg } = rad > 0.9 ? this._still : this._grid.get(Math.floor(x / 2) * 4096 + Math.floor(z / 2)) || NONE;
      for (const b of box) {
        const cx = clamp(x, b[0], b[2]), cz = clamp(z, b[1], b[3]), dx = x - cx, dz = z - cz, d = Math.hypot(dx, dz);
        if (d > 1e-6) { if (d < rad) push(dx / d, dz / d, rad - d); } else {
          const s = [[x - b[0], -1, 0], [b[2] - x, 1, 0], [z - b[1], 0, -1], [b[3] - z, 0, 1]].sort((p, q) => p[0] - q[0])[0]; push(s[1], s[2], s[0] + rad);
        }
      }
      for (const c of circle) { const dx = x - c[0], dz = z - c[1], d = Math.hypot(dx, dz) || 1e-6; push(dx / d, dz / d, c[2] + rad - d); }
      if (walkers) for (let i = nc; i < all.length; i++) { const c = all[i], dx = x - c[0], dz = z - c[1], d = Math.hypot(dx, dz) || 1e-6; push(dx / d, dz / d, c[2] + rad - d); }
      for (const s of seg) {
        const ax = s[2] - s[0], az = s[3] - s[1], t = clamp(((x - s[0]) * ax + (z - s[1]) * az) / (ax * ax + az * az || 1), 0, 1);
        const dx = x - s[0] - ax * t, dz = z - s[1] - az * t, d = Math.hypot(dx, dz) || 1e-6; push(dx / d, dz / d, s[4] + rad - d);
      }
      if (pool) { const e = poolEdge(this.layout.pools[pool], x, z); push(-e.nx, -e.nz, e.d + rad + 0.06); if (pool === 'leisure' && this.layout.whirl) this._whirl(x, z, rad, push); }
      else {
        if (water) for (const k in this.layout.pools) { const b = this.layout.pools[k].box; if (b && (x < b[0] - 0.2 || z < b[1] - 0.2 || x > b[2] + 0.2 || z > b[3] + 0.2)) continue; const e = poolEdge(this.layout.pools[k], x, z); if (e.d < 0.02) { push(e.nx, e.nz, 0.02 - e.d); this._edge = { pool: k, ...e }; } }
        if (this.poly) { if (this.floors.some(f => x > f.box[0] - rad && z > f.box[1] - rad && x < f.box[2] + rad && z < f.box[3] + rad)) this._ledges(x, z, rad, level, push); else { const q = nearestOnPoly(this.poly, x, z); if (q.d < rad) push(q.nx, q.nz, rad - q.d); } } else {
          const R = this.ring; if (z < R.zmin + rad) push(0, 1, R.zmin + rad - z); if (z > R.zmax - rad) push(0, -1, z - R.zmax + rad);
          const ox = Math.abs(x) - R.cx; if (R.portal && ox > R.r - 2 && Math.abs(z - R.cz) < 1.8) push(-Math.sign(x), 0, Math.abs(x) - R.portal + rad);   // the two gateways are deeper
          else if (ox > 0) { const dx = ox * Math.sign(x), dz = z - R.cz, d = Math.hypot(dx, dz) || 1e-6; push(-dx / d, -dz / d, d - R.r + rad); }
        }
      }
      if (probe) return moved;
      if (moved < 1e-4) break;
    }
    return [x, z];
  }
  // Height of the walkable ground at a point: a terrace or a step, 0 for the deck, null where nobody can stand.
  _levelAt(x, z) {
    for (const f of this.floors) { const b = f.box; if (x >= b[0] && z >= b[1] && x <= b[2] && z <= b[3] && insideOf(f.poly, x, z)) return f.y; }
    return !this.poly || insideOf(this.poly, x, z) ? 0 : null;
  }
  // Keeps the body away from walls and ledges where terraces, steps and the deck meet. It feels its way in 16 directions.
  _ledges(x, z, rad, level, push) {
    const ok = (a, b) => { const y = this._levelAt(a, b); return y !== null && (level === null || (y - level < STEP_UP && level - y < STEP_DOWN)); };
    if (!ok(x, z)) { for (let r = 0.05; r < 1.5; r += 0.05) for (const [c, s] of DIRS) if (ok(x + c * r, z + s * r)) { push(c, s, r + 0.02); return; } return; }
    let nx = 0, nz = 0, deep = 0;
    for (const [c, s] of DIRS) {
      if (ok(x + c * rad, z + s * rad)) continue;
      let lo = 0, hi = rad; for (let i = 0; i < 6; i++) { const m = (lo + hi) / 2; if (ok(x + c * m, z + s * m)) lo = m; else hi = m; }
      const d = rad - lo; nx -= c * d * d; nz -= s * d * d; deep = Math.max(deep, d);
    }
    const l = Math.hypot(nx, nz); if (deep > 0 && l > 1e-9) push(nx / l, nz / l, deep);
  }
  // What the eye rides on: terraces and steps as they are, the kerbs of the copings as ramps of 20 cm.
  _heightAt(x, z) { return this._levelAt(x, z) || floorHeight(this.layout, x, z, 0.2); }
  // The low round walls of the whirl circle in the leisure pool: each a bent bar with round ends. Inside its opening only the two ends
  // are in the way, so the push grows from nothing as the body comes round an end (it used to set in at full depth there).
  _whirl(x, z, rad, push) {
    const w = this.layout.whirl, dx = x - w.cx, dz = z - w.cz, r = Math.hypot(dx, dz) || 1e-6; let g = Math.atan2(dz, dx) * 180 / Math.PI; if (g < 0) g += 360;
    for (const q of [w.inner_ring, w.outer_wall]) {
      const m = (q.r_in + q.r_out) / 2, h = (q.r_out - q.r_in) / 2 + rad, [g0, g1] = q.gap_deg;
      if (g > g0 && g < g1) { const a = (g - g0 < g1 - g ? g0 : g1) * Math.PI / 180, ex = dx - Math.cos(a) * m, ez = dz - Math.sin(a) * m, d = Math.hypot(ex, ez) || 1e-6; push(ex / d, ez / d, h - d); }
      else { const d = r - m; if (Math.abs(d) < h) push(dx / r * Math.sign(d || 1), dz / r * Math.sign(d || 1), h - Math.abs(d)); }
    }
  }
  // Does nothing solid touch a body here? (Asked of this very place: two things that overlap used to pass for free between them.)
  isFree(x, z, rad = BODY, pool = null, walkers = true) { return this._solve(x, z, rad, pool, true, null, walkers, true) < 0.03; }

  // ---------------------------------------------------------------- into the water and out of it
  // Every half metre of every rim: the point on the water's edge and the direction away from the water. Whether one can step in or
  // climb out there is worked out when it is first asked (_rimIn, _rimOut) and kept; the guests who walk are asked each time.
  _rimPoints() {
    if (this._rims) return this._rims;
    const out = [], add = (pool, x, z, nx, nz) => out.push({ pool, x, z, nx, nz });
    for (const k in this.layout.pools) {
      const p = this.layout.pools[k];
      if (p.type === 'poly') {
        const P = p.pts; for (let i = 0; i < P.length; i++) {
          const a = P[i], b = P[(i + 1) % P.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(l / 0.5)); if (l < 0.15) continue;
          for (let j = 0; j < n; j++) { const t = (j + 0.5) / n, x = a[0] + (b[0] - a[0]) * t, z = a[1] + (b[1] - a[1]) * t, e = polyEdge(p, x, z); add(k, x, z, e.nx, e.nz); }
        }
      } else if (p.type === 'rect') {
        for (let x = p.x0 + 1; x <= p.x1 - 1; x += 0.5) { add(k, x, p.z0, 0, -1); add(k, x, p.z1, 0, 1); }
        for (let z = p.z0 + 1; z <= p.z1 - 1; z += 0.5) { add(k, p.x0, z, -1, 0); add(k, p.x1, z, 1, 0); }
      } else {
        const n = Math.round(Math.PI * p.r / 0.5);
        for (let i = 2; i < n - 1; i++) { const a = -Math.PI / 2 + Math.PI * i / n, c = Math.cos(a) * p.side, s = Math.sin(a); add(k, p.cx + c * p.r, p.cz + s * p.r, c, s); }
        for (let z = p.cz - p.r + 1; z <= p.cz + p.r - 1; z += 0.5) add(k, p.cx, z, -p.side, 0);
      }
    }
    return this._rims = out;
  }
  // Where one stands in the water after stepping in over this bit of rim: [x, z], or null if somebody or something is in the way.
  _rimIn(r) {
    if (r.in === undefined) { r.in = null; for (const d of [0.8, 0.55, 1.1, 0.4]) { const x = r.x - r.nx * d, z = r.z - r.nz * d; if (this.isFree(x, z, BODY, r.pool, false) && this._open(r.x, r.z, x, z, r.pool, false)) { r.in = [x, z]; break; } } }
    return r.in;
  }
  // Where one stands on the paving after climbing out over this bit of rim: [x, z], or null. Nothing solid on the way across, no railing,
  // and the place must lead on: a stone pier between water, a lamp and a wall is no way out.
  _rimOut(r) {
    if (r.out === undefined) {
      r.out = null; const a = this._rimIn(r);
      if (a) for (const d of [1.05, 0.7, 0.45]) { const x = r.x + r.nx * d, z = r.z + r.nz * d; if (this.isFree(x, z, BODY, null, false) && !this._railed(x, z, a[0], a[1]) && this._open(a[0], a[1], x, z, r.pool, false) && this._leadsOn(x, z)) { r.out = [x, z]; break; } }
    }
    return r.out;
  }
  // Can one walk on from here? Feels its way over the paving in steps of 25 cm, the farthest place first, until it is `far` metres away.
  _leadsOn(x, z, far = 3.5) {
    const M = this._deck, key = (i, j) => (i + 4096) * 8192 + j + 4096, seen = new Set(), open = [];
    const lvl = (i, j) => { const k = key(i, j); let v = M.get(k); if (v === undefined) M.set(k, v = this.isFree(i * CELL, j * CELL, BODY, null, false) ? this._levelAt(i * CELL, j * CELL) ?? -9 : -9); return v; };
    const add = (i, j, from) => { const k = key(i, j); if (seen.has(k)) return; seen.add(k); const v = lvl(i, j); if (v === -9 || v - from >= STEP_UP || from - v >= STEP_DOWN) return; open.push([Math.hypot(i * CELL - x, j * CELL - z), i, j, v]); };
    const i0 = Math.round(x / CELL), j0 = Math.round(z / CELL), l0 = this._levelAt(x, z) ?? 0; for (const [a, b] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) add(i0 + a, j0 + b, l0);
    for (let n = 0; open.length && n < 500; n++) {
      let m = 0; for (let k = 1; k < open.length; k++) if (open[k][0] > open[m][0]) m = k;
      const [d, i, j, v] = open.splice(m, 1)[0]; if (d >= far) return true;
      add(i + 1, j, v); add(i - 1, j, v); add(i, j + 1, v); add(i, j - 1, v);
    }
    return false;
  }
  // Can a body be here on its way between the paving and the water of this pool? In the water it keeps clear of walls and people,
  // on the paving of everything that stops a walker, and on the rim between the two of everything solid.
  _passable(x, z, pool, walkers = true, wet = false) {
    const d = poolEdge(this.layout.pools[pool], x, z).d;
    return (wet || d < -BODY - 0.03 ? this._solve(x, z, BODY, pool, true, null, walkers, true) : this._solve(x, z, BODY, null, d > 0.05, null, walkers, true)) < 0.03;
  }
  // No guest who walks is in the way here?
  _noWalker(x, z, rad = BODY) { const c = this.col.circle; for (let i = this._nc; i < c.length; i++) if (Math.hypot(x - c[i][0], z - c[i][1]) < c[i][2] + rad) return false; return true; }
  // Is the straight line between two places passable all the way (every 10 cm)? wet: it has to stay in the water.
  _open(x0, z0, x1, z1, pool, walkers = true, wet = false) {
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 0.1));
    for (let i = 0; i <= n; i++) if (!this._passable(x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * i / n, pool, walkers, wet)) return false;
    return true;
  }
  // Does a railing stand between two points?
  _railed(x0, z0, x1, z1) {
    const side = (ax, az, bx, bz, px, pz) => (bx - ax) * (pz - az) - (bz - az) * (px - ax);
    for (const s of this.col.seg) {
      const ex = (s[2] - s[0]), ez = (s[3] - s[1]), l = Math.hypot(ex, ez) || 1, k = 0.35 / l, a = [s[0] - ex * k, s[1] - ez * k, s[2] + ex * k, s[3] + ez * k];   // room for the shoulders at its ends
      if (side(x0, z0, x1, z1, a[0], a[1]) * side(x0, z0, x1, z1, a[2], a[3]) < 0 && side(a[0], a[1], a[2], a[3], x0, z0) * side(a[0], a[1], a[2], a[3], x1, z1) < 0) return true;
    }
    return false;
  }
  // The nearest place where one can step into the water from where the visitor stands: { pool, r, path } or null. Straight from where
  // he is to a free place in the water behind one of the nearest bits of rim, or by way of that bit of rim; it never asks for room
  // on the paving beyond the place where he already stands. The path's middle point is where it meets the water's edge.
  _wayIn(reach, pool = null, tries = 12) {
    const { x, z } = this.position, c = [];
    for (const r of this._rimPoints()) { if (pool && r.pool !== pool) continue; const d = Math.hypot(r.x - x, r.z - z); if (d < reach) c.push([d, r]); }
    c.sort((a, b) => a[0] - b[0]);
    for (const [, r] of c.slice(0, tries)) {
      const a = this._rimIn(r); if (!a) continue;
      const dx = a[0] - x, dz = a[1] - z, l = Math.hypot(dx, dz), p = this.layout.pools[r.pool];
      if (-(dx * r.nx + dz * r.nz) > 0.5 * l && this._open(x, z, a[0], a[1], r.pool)) { let t = 0; while (t < 1 && poolEdge(p, x + dx * t, z + dz * t).d > 0.15) t += 0.05 / l; return { pool: r.pool, r, path: [[x, z], [x + dx * t, z + dz * t], a] }; }
      const ax = r.x + r.nx * 0.15, az = r.z + r.nz * 0.15; if (this._open(x, z, ax, az, r.pool) && this._open(ax, az, a[0], a[1], r.pool)) return { pool: r.pool, r, path: [[x, z], [ax, az], a] };
    }
    return null;
  }
  // The free water of a pool on a grid of 25 cm: memo 1 = a body can be there, 2 = it cannot, 0 = not asked yet (the guests who walk are
  // asked each time). The grid is one cell wider than the pool, so that its border is never free.
  _water(pool) {
    if (this._wet[pool]) return this._wet[pool];
    const p = this.layout.pools[pool], b = p.box || (p.type === 'rect' ? [p.x0, p.z0, p.x1, p.z1] : [p.cx - p.r, p.cz - p.r, p.cx + p.r, p.cz + p.r]);
    const i0 = Math.floor(b[0] / CELL) - 2, j0 = Math.floor(b[1] / CELL) - 2, nx = Math.ceil(b[2] / CELL) + 3 - i0, nz = Math.ceil(b[3] / CELL) + 3 - j0;
    const g = this._wet[pool] = { i0, j0, nx, memo: new Uint8Array(nx * nz), seen: 0, rim: 0, goal: new Map() };
    // where ways out may begin: the grid corners round the places in the water before each bit of rim (whether it leads out is asked when the search gets there)
    for (const r of this._rimPoints()) if (r.pool === pool) for (const d of [0.8, 0.55, 1.1, 0.4]) { const k = (Math.floor((r.z - r.nz * d) / CELL) - j0) * nx + Math.floor((r.x - r.nx * d) / CELL) - i0; for (const c of [k, k + 1, k + nx, k + nx + 1]) { const l = g.goal.get(c); if (!l) g.goal.set(c, [r]); else if (!l.includes(r)) l.push(r); } }
    return g;
  }
  _wetCell(pool, g, k) { let v = g.memo[k]; if (!v) v = g.memo[k] = k >= 0 && k < g.memo.length && this.isFree((g.i0 + k % g.nx) * CELL, (g.j0 + (k / g.nx | 0)) * CELL, BODY, pool, false) ? 1 : 2; return v === 1; }
  // A little of that is asked ahead in every picture while the visitor is in the water (at most 0.4 ms), so that E answers at once.
  _warm() {
    const pool = this.inWater, g = this._water(pool), R = this._rimPoints(), t = performance.now(); if (g.seen >= g.memo.length && g.rim >= R.length) return;
    while (performance.now() - t < 0.4) {
      if (g.rim < R.length) { const r = R[g.rim++]; if (r.pool === pool) this._rimOut(r); }
      else if (g.seen < g.memo.length) { for (let n = 0; n < 16 && g.seen < g.memo.length; n++) this._wetCell(pool, g, g.seen++); }
      else break;
    }
  }
  // The shortest way out of the pool the visitor is in, from wherever he is: { r, path } or null if there is none (reach: a limit in
  // metres, for tests). It is looked for on the grid of free water, outwards from the visitor until the nearest place before a bit of
  // rim that leads out is certain (Dijkstra); then it is pulled straight wherever nothing is in the way, every piece is checked
  // against the colliders themselves, and it ends with one straight step over the rim.
  _wayOut(reach = Infinity) {
    const pool = this.inWater, { x, z } = this.position, g = this._water(pool), { i0, j0, nx } = g, N = g.memo.length, walkers = this.col.circle.length > this._nc;
    const px = k => (i0 + k % nx) * CELL, pz = k => (j0 + (k / nx | 0)) * CELL, free = k => this._wetCell(pool, g, k) && (!walkers || this._noWalker(px(k), pz(k)));
    const corners = (qx, qz) => { const k = (Math.floor(qz / CELL) - j0) * nx + Math.floor(qx / CELL) - i0; return [k, k + 1, k + nx, k + nx + 1]; };
    const leads = r => { const o = this._rimOut(r); return !!o && this._passable(o[0], o[1], pool); };      // does this bit of rim lead out, and is its landing free just now?
    const cost = new Float64Array(N).fill(Infinity), back = new Int32Array(N).fill(-1), heap = [], found = [], tried = new Set();
    const put = (c, k, from) => {
      if (c >= cost[k]) return; cost[k] = c; back[k] = from;
      let n = heap.push([c, k]) - 1; while (n > 0) { const p = (n - 1) >> 1; if (heap[p][0] <= heap[n][0]) break; [heap[p], heap[n]] = [heap[n], heap[p]]; n = p; }
    };
    const pop = () => {
      const top = heap[0], last = heap.pop(); if (!heap.length) return top; heap[0] = last;
      for (let n = 0; ;) { const a = 2 * n + 1, b = a + 1; let m = n; if (a < heap.length && heap[a][0] < heap[m][0]) m = a; if (b < heap.length && heap[b][0] < heap[m][0]) m = b; if (m === n) break; [heap[m], heap[n]] = [heap[n], heap[m]]; n = m; }
      return top;
    };
    for (const k of corners(x, z)) if (free(k) && this._open(x, z, px(k), pz(k), pool, true, true)) put(Math.hypot(px(k) - x, pz(k) - z), k, -1);
    if (!heap.length) for (const r of this._rimPoints()) if (r.pool === pool && Math.hypot(r.x - x, r.z - z) < 3 && leads(r) && this._open(x, z, r.in[0], r.in[1], pool, true, true)) found.push({ t: Math.hypot(r.in[0] - x, r.in[1] - z), r, k: -1 });      // hemmed in: straight to a rim close by
    const next = () => {                             // goes on until the nearest beginning of a way out is certain
      for (;;) {
        let b = null; for (const q of found) if (!tried.has(q.r) && (!b || q.t < b.t)) b = q;
        if (!heap.length || (b && heap[0][0] >= b.t)) return b;
        const [c, k] = pop(); if (c > cost[k]) continue; if (c > reach) { heap.length = 0; continue; }
        for (const r of g.goal.get(k) || []) { if (tried.has(r) || !leads(r)) continue; const t = c + Math.hypot(px(k) - r.in[0], pz(k) - r.in[1]); if (t <= reach && this._open(px(k), pz(k), r.in[0], r.in[1], pool, true, true)) found.push({ t, r, k }); }
        for (const d of [1, -1, nx, -nx]) if (free(k + d)) put(c + CELL, k + d, k);
        for (const a of [1, -1]) for (const b of [nx, -nx]) if (free(k + a + b) && free(k + a) && free(k + b)) put(c + 1.4142 * CELL, k + a + b, k);
      }
    };
    const sight = (a, b) => { const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.12); for (let i = 1; i < n; i++) for (const k of corners(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)) if (!free(k)) return false; return true; };
    for (let best; tried.size < 6 && (best = next());) {
      const r = best.r, raw = [r.in]; for (let n = best.k; n >= 0; n = back[n]) raw.unshift([px(n), pz(n)]); raw.unshift([x, z]);
      // pulled straight: from each corner to the farthest place on the way that the grid shows in plain sight
      let P = [raw[0]];
      for (let a = 0; a < raw.length - 1;) { let lo = a + 1, hi = raw.length - 1; if (!sight(raw[a], raw[hi])) { while (hi - lo > 1) { const m = (lo + hi) >> 1; if (sight(raw[a], raw[m])) lo = m; else hi = m; } hi = lo; } P.push(raw[hi]); a = hi; }
      if (!P.every((p, i) => !i || this._open(P[i - 1][0], P[i - 1][1], p[0], p[1], pool, true, true))) P = raw;      // the colliders themselves have the last word
      // over the rim from the first place that has a clear line to the landing (whoever stands at the rim already goes straight out)
      const [ox, oz] = r.out; let k = Math.max(0, P.length - 3);
      for (; k < P.length; k++) { const dx = ox - P[k][0], dz = oz - P[k][1]; if ((k === P.length - 1 || (Math.hypot(P[k][0] - r.x, P[k][1] - r.z) < 1.6 && dx * r.nx + dz * r.nz > 0.6 * Math.hypot(dx, dz))) && this._open(P[k][0], P[k][1], ox, oz, pool)) break; }
      if (k < P.length) return { r, path: [...this._round(P.slice(0, k + 1), pool), [ox, oz]] };
      tried.add(r);                                  // a guest who walks stands on this rim just now: the next best way
    }
    return null;
  }
  // Rounds the corners of a way through the water as far as the room allows (the last point, where it turns to the rim, stays as it is).
  _round(P, pool) {
    const out = [P[0]];
    for (let i = 1; i < P.length - 1; i++) {
      const a = out[out.length - 1], b = P[i], c = P[i + 1], la = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-6, lc = Math.hypot(c[0] - b[0], c[1] - b[1]) || 1e-6; let arc = null;
      for (const r of [1.6, 0.7, 0.35, 0.15]) {
        const u = Math.min(r, la * 0.45) / la, v = Math.min(r, lc * 0.45) / lc, p = [b[0] + (a[0] - b[0]) * u, b[1] + (a[1] - b[1]) * u], q = [b[0] + (c[0] - b[0]) * v, b[1] + (c[1] - b[1]) * v];
        const pts = [0, 0.2, 0.4, 0.6, 0.8, 1].map(t => [(1 - t) * (1 - t) * p[0] + 2 * t * (1 - t) * b[0] + t * t * q[0], (1 - t) * (1 - t) * p[1] + 2 * t * (1 - t) * b[1] + t * t * q[1]]);
        if (pts.every((m, n) => !n || this._open(pts[n - 1][0], pts[n - 1][1], m[0], m[1], pool, true, true))) { arc = pts; break; }
      }
      out.push(...(arc || [b]));
    }
    if (P.length > 1) out.push(P[P.length - 1]);
    return out;
  }

  // Into the nearest pool, or out of the one the visitor is in, from wherever he is in it. Returns false when there is no way. In the
  // water it then says so: 'noExit' with the pool and where the nearest steps are as the visitor looks (0 ahead, 1 right, 2 behind,
  // 3 left), so that the page can tell him which way to wade.
  toggleWater() {
    if (this._glide) return false;
    const w = this.inWater ? this._wayOut() : this._wayIn(IN_REACH); if (!w) { if (this.inWater) this.emit('noExit', { pool: this.inWater, side: this._stepsSide() }); return false; }
    return this.inWater ? this._climbOut(w) : this._stepIn(w);
  }
  _stepsSide() {
    const { x, z } = this.position, c = this._rimPoints().filter(r => r.pool === this.inWater).map(r => [Math.hypot(r.x - x, r.z - z), r]).sort((a, b) => a[0] - b[0]), r = c.find(q => this._rimOut(q[1]))?.[1]; if (!r) return null;
    const dx = r.x - x, dz = r.z - z, s = Math.sin(this.yaw), k = Math.cos(this.yaw); return Math.round(Math.atan2(dx * k - dz * s, -dx * s - dz * k) / (Math.PI / 2) + 4) % 4;
  }
  _stepIn({ pool, r, path }) {
    const eye = this.layout.water_y + WATER_EYE, from = this.camera.position.clone(), [ix, iz] = path[path.length - 1];
    const land = () => { this.inWater = pool; this.vel.set(-r.nx, -r.nz).multiplyScalar(0.35); this.emit('enterWater', { pool, x: this.position.x, z: this.position.z, strength: 1 }); };
    const end = () => { this.position.set(ix, 0, iz); this._lvl = 0; };
    if (this.reduced) { end(); land(); return true; }
    const g = route([[from.x, from.z], ...path.slice(1)]);
    this._glide = { t: 0, dur: 1.5 + (g.l1 + g.l2) * 0.28, from, ...g, knee: 0.42, y: t => { const s = smooth(clamp((t - 0.3) / 0.62, 0, 1)); return from.y + (eye - from.y) * s - 0.07 * Math.sin(Math.PI * clamp((t - 0.72) / 0.28, 0, 1)); }, mark: 0.62, land, end };
    return true;
  }
  _climbOut({ r, path }) {
    const from = this.camera.position.clone(), [ox, oz] = path[path.length - 1], y1 = EYE + this._heightAt(ox, oz), g = route([[from.x, from.z], ...path.slice(1)]);
    const land = () => { const pool = this.inWater; this.inWater = null; this.vel.set(0, 0); this.emit('leaveWater', { pool, x: r.x, z: r.z, strength: 0.6 }); };
    const end = () => { this.position.set(ox, 0, oz); this._lvl = this._levelAt(ox, oz) ?? 0; this._floor = this._heightAt(ox, oz); this._fv = 0; };
    if (this.reduced) { land(); end(); return true; }
    const rise = 1.9, tot = rise + Math.min(g.l1 / 2, 2.1), k = 1 - rise / tot;      // through the water at 2 m a second, faster where the way is long (never more than 2.1 s), then up over the rim
    this._glide = { t: 0, dur: tot, from, ...g, knee: k, y: t => from.y + (y1 - from.y) * smooth(clamp((t - k) / (1 - k) * 1.08, 0, 1)), mark: k + (1 - k) * 0.3, land, end };
    return true;
  }

  // pos: [x, y, z] or Vector3. In a pool only if water names one, or if pos lies in one with y below 0.9; otherwise the
  // visitor stands on the nearest free spot of the paving.
  // look: point to face. duration > 0 flies there instead of cutting (never with reduced motion).
  // zoom: 0..1, how far the view is zoomed in at first (touch: two fingers change it).
  teleport({ pos, look, yaw, pitch, water, duration = 0, zoom = 0 }) {
    const P = Array.isArray(pos) ? new THREE.Vector3(...pos) : pos.clone(), before = this.inWater, from = this.camera.position.clone(), y0 = this.yaw, p0 = this.pitch;
    let pool = typeof water === 'string' && this.layout.pools[water] ? water : null;
    if (!pool && water !== false && P.y < 0.9) for (const k in this.layout.pools) if (poolEdge(this.layout.pools[k], P.x, P.z).d < -0.05) pool = k;
    this.inWater = pool; const [x, z] = this._solve(P.x, P.z, BODY, pool, true, null); this._lvl = pool ? 0 : this._levelAt(x, z) ?? 0;
    this.position.set(x, 0, z); this.vel.set(0, 0); this._glide = null; this._phase = 0; this._press = 0;
    this._floor = pool ? 0 : this._heightAt(x, z); this._fv = 0;
    const ey = pool ? this.layout.water_y + WATER_EYE : EYE + this._floor;
    if (look) { const L = Array.isArray(look) ? look : look.toArray(), dx = L[0] - x, dy = L[1] - ey, dz = L[2] - z; yaw = Math.atan2(-dx, -dz); pitch = Math.atan2(dy, Math.hypot(dx, dz)); }
    this.tYaw = this.yaw = yaw ?? this.yaw; this.tPitch = this.pitch = clamp(pitch ?? this.pitch, -1.45, 1.45);
    if (duration > 0 && !this.reduced) {
      const y1 = this.yaw, p1 = this.pitch; this.yaw = y0; this.pitch = p0;
      this._glide = { t: 0, dur: duration, from, to: new THREE.Vector3(x, ey, z), y: t => from.y + (ey - from.y) * smooth(t), mark: 2, land() {}, end() {}, turn: [y0, y0 + wrap(y1 - y0), p0, p1] };
    }
    this.waveHeld.clear(); this.waving = 0; this._spin = 0; if (this._pinch !== zoom) { this._pinch = this.zoom = zoom; this.emit('zoom', zoom); }
    if (pool !== before) this.emit(pool ? 'enterWater' : 'leaveWater', { pool: pool || before, x, z, strength: 0, silent: true });
    this._place(0); this.emit('teleport', { pool });
  }

  setWave(on, who = 'api') { on ? this.waveHeld.add(who) : this.waveHeld.delete(who); }
  look(dx, dy) { this.tYaw -= dx; this.tPitch = clamp(this.tPitch - dy, -1.45, 1.45); }
  release() { this.keys.clear(); this.waveHeld.clear(); this._stickEnd(); this._zoomHeld = false; this._ptr = null; this._fingers.clear(); this._spin = 0; }

  // ---------------------------------------------------------------- frame
  update(dt) {
    if (this.frozen) return;
    dt = clamp(dt, 0, 0.1); this._t += dt;
    this.waving += ((this.waveHeld.size && this.enabled ? 1 : 0) - this.waving) * damp(3.6, dt); if (this.waving < 0.002) this.waving = 0;
    const K = this.keys, g = this._glide, P = this.position;
    if (K.has('ArrowLeft')) this.tYaw += 1.5 * dt; if (K.has('ArrowRight')) this.tYaw -= 1.5 * dt;
    if (K.has('PageUp')) this.tPitch = clamp(this.tPitch + dt, -1.45, 1.45); if (K.has('PageDown')) this.tPitch = clamp(this.tPitch - dt, -1.45, 1.45);
    if (g?.turn) { const s = smooth(clamp(g.t / g.dur, 0, 1)); this.yaw = this.tYaw = g.turn[0] + (g.turn[1] - g.turn[0]) * s; this.pitch = this.tPitch = g.turn[2] + (g.turn[3] - g.turn[2]) * s; }
    if (this.free && this._ptr) this._edgeTurn(dt);
    if (this._spin) { this.tYaw += this._spin * dt; this._spin *= Math.exp(-4.2 * dt); if (Math.abs(this._spin) < 0.03) this._spin = 0; }
    if (this._pinch && this.stick.active && Math.hypot(this.stick.dx, this.stick.dy) > 0.3) { this._pinch *= Math.exp(-1.1 * dt); if (this._pinch < 0.03) this._pinch = 0; this.emit('zoom', this._pinch); }      // whoever walks on wants to see where
    const lk = this._touchLook ? damp(22, dt) : 1;                              // a mouse steers the head directly, without any lag
    this.yaw += (this.tYaw - this.yaw) * lk; this.pitch += (this.tPitch - this.pitch) * lk;
    const z = this._zoomHeld && this.enabled ? 1 : this._pinch; this.zoom += (z - this.zoom) * damp(this._pinch ? 16 : 9, dt); if (Math.abs(z - this.zoom) < 0.002) this.zoom = z;

    let ix = this.axis.x + this.stick.dx, iy = this.axis.y - this.stick.dy;
    if (K.has('KeyD')) ix++; if (K.has('KeyA')) ix--; if (K.has('KeyW') || K.has('ArrowUp')) iy++; if (K.has('KeyS') || K.has('ArrowDown')) iy--;
    if (!this.enabled) ix = iy = 0;
    const len = Math.hypot(ix, iy), m = Math.min(1, len), run = K.has('ShiftLeft') || K.has('ShiftRight') || this.stick.full;
    const top = this.inWater ? (run ? 1.5 : 0.85) : (run ? this.runSpeed : this.walkSpeed), s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    const wx = len ? (ix * c - iy * s) / len * m * top : 0, wz = len ? (-ix * s - iy * c) / len * m * top : 0;

    if (g) this._stepGlide(dt); else {
      const k = damp(this.inWater ? (len ? 1.9 : 1.1) : (len ? 10 : 13), dt);
      this.vel.x += (wx - this.vel.x) * k; this.vel.y += (wz - this.vel.y) * k;
      const x0 = P.x, z0 = P.z, n = Math.max(1, Math.ceil(this.vel.length() * dt / 0.12)); this._edge = null;
      for (let i = 0; i < n; i++) { const q = this._solve(P.x + this.vel.x * dt / n, P.z + this.vel.y * dt / n); P.x = q[0]; P.z = q[1]; if (!this.inWater && this.floors.length) this._lvl = this._levelAt(P.x, P.z) ?? this._lvl; }
      if (dt > 0) { const vx = (P.x - x0) / dt, vz = (P.z - z0) / dt, a = this.vel.length(), b = Math.hypot(vx, vz); if (b < a) { this.vel.x += (vx - this.vel.x) * 0.6; this.vel.y += (vz - this.vel.y) * 0.6; } }
      // leaning over the rim for a moment means: step in
      const e = this._edge, into = e ? -(wx * e.nx + wz * e.nz) / top : 0;
      if (e && into > 0.55 && !this.inWater) { this._press += dt; if (this._press > 0.28) { this._press = 0; const w = this._wayIn(1.3, e.pool); if (w) this._stepIn(w); } } else this._press = Math.max(0, this._press - dt * 2);
      this._gait(dt);
    }
    // in the water the head rolls and nods while one moves or looks about; at rest only the rise and fall stays, so that the picture can settle
    const busy = len > 0 || !!g || this.yaw !== this._ly || this.pitch !== this._lp; this._ly = this.yaw; this._lp = this.pitch; this._idle = busy ? 0 : this._idle + dt;
    this._sway += ((this._idle > 0.6 ? 0 : 1) - this._sway) * damp(this._idle > 0.6 ? 2.2 : 4, dt); if (this._sway < 0.004 && this._idle > 0.6) this._sway = 0;
    const near = this._glide ? null : this.inWater || this._nearCache(dt); if (near !== this.nearPool) { this.nearPool = near; this.emit('near', near); }
    if (this.inWater && !this._glide) this._warm();
    this._place(dt);
  }
  // Is there a way into the water from here? Asked five times a second, and not again while the visitor stands where he stood.
  _nearCache(dt) {
    this._nt = (this._nt || 0) - dt; const P = this.position, q = this._nq ||= { x: 1e9, z: 0 };
    if (this._nt <= 0) { this._nt = 0.2; if (Math.hypot(P.x - q.x, P.z - q.z) > 0.05 || this.col.circle.length > this._nc) { q.x = P.x; q.z = P.z; this._np = this._wayIn(IN_REACH)?.pool || null; } }
    return this._np;
  }

  _stepGlide(dt) {
    const g = this._glide, a = clamp(g.t / g.dur, 0, 1); g.t += dt; const t = clamp(g.t / g.dur, 0, 1), P = this.position;
    if (!g.path) { const s = smooth(t); P.x = g.from.x + (g.to.x - g.from.x) * s; P.z = g.from.z + (g.to.z - g.from.z) * s; }
    else {                                           // along the way that was found, never beside it: eased up to the rim (l1), eased over it (l2), the two overlapping a little
      const k = Math.max(g.knee, 1e-3), p1 = clamp(t / k, 0, 1), p2 = clamp((t - k * 0.8) / (1 - k * 0.8), 0, 1), q = along(g.path, g.l1 * p1 * p1 * (3 - 2 * p1) + g.l2 * p2 * p2 * (3 - 2 * p2));
      P.x = q[0]; P.z = q[1];
    }
    this._gy = g.y(t); this.moving = 0.5;
    if (a < g.mark && t >= g.mark) g.land();
    if (t >= 1) { g.end(); this._glide = null; this._gy = null; }
  }

  _gait(dt) {
    const v = this.vel.length(); this.moving = v < 0.05 ? 0 : Math.min(1, v / (this.inWater ? 0.85 : this.walkSpeed));
    if (this.inWater) {
      this._stroke += dt * v; if (this._stroke > 1.15) { this._stroke = 0; this.emit('splash', { x: this.position.x, z: this.position.z, strength: 0.08 + 0.16 * v }); }
      return;
    }
    // the eye follows the ground like a sprung weight (critically damped, exact for any dt): it starts to rise gently where a step begins
    const target = this._heightAt(this.position.x, this.position.z), W = 13, E = Math.exp(-W * dt), fx = this._floor - target, fv = this._fv + W * fx;
    this._floor = target + (fx + fv * dt) * E; this._fv = (this._fv - W * fv * dt) * E;
    const stride = 0.62 + 0.12 * v, before = Math.floor(this._phase); this._phase += dt * v / stride;
    if (Math.floor(this._phase) !== before && v > 0.25) {
      let near = 9; for (const k in this.layout.pools) near = Math.min(near, poolEdge(this.layout.pools[k], this.position.x, this.position.z).d);
      this.emit('step', { foot: Math.floor(this._phase) & 1, speed: v, wet: clamp(1.25 - near / 7, 0.25, 1), stone: target > 0.08, x: this.position.x, z: this.position.z });
    }
    this._bob += ((this.reduced ? 0 : Math.min(1, v / this.walkSpeed)) - this._bob) * damp(6, dt);
  }

  _place() {
    const C = this.camera, P = this.position, t = this._t; let y, roll = 0, sx = 0, dp = 0;
    if (this._glide && this._gy != null) y = this._gy;
    else if (this.inWater) {
      y = this.layout.water_y + WATER_EYE; if (!this.reduced) { y += 0.016 * Math.sin(t * 1.15) + 0.009 * Math.sin(t * 1.93 + 1); roll = 0.006 * this._sway * Math.sin(t * 0.83 + 0.4); dp = 0.004 * this._sway * Math.sin(t * 1.15 + 0.9); }
    } else {
      const a = this._phase * Math.PI, b = this._bob; y = EYE + this._floor - 0.022 * b * (1 - Math.abs(Math.sin(a)));
      sx = 0.011 * b * Math.sin(a); roll = -0.0022 * b * Math.sin(a);
    }
    this.floorY = this.inWater ? this.layout.water_y - this.layout.pools[this.inWater].depth : this._floor;
    C.position.set(P.x + Math.cos(this.yaw) * sx, y, P.z - Math.sin(this.yaw) * sx);
    C.rotation.set(this.pitch + dp, this.yaw, roll, 'YXZ'); C.updateMatrixWorld();
  }

  // ---------------------------------------------------------------- input
  _bind() {
    const d = this.dom; if (!d || typeof window === 'undefined') return;
    const L = this._l = [], on = (t, e, f, o) => { t.addEventListener(e, f, o); L.push([t, e, f, o]); };
    if (d.tabIndex < 0 && !d.hasAttribute('tabindex')) d.tabIndex = -1; d.style.touchAction = 'none'; d.style.outline = 'none';
    // Letters belong to the walk unless somebody writes: in a text field, a text area, a list (it searches by letter) or editable text.
    // A slider, a radio group, a checkbox or a list that has the focus keeps only its own arrow and page keys.
    const typing = e => { const t = e.target; return !!t?.closest?.('textarea, select, [contenteditable=""], [contenteditable="true"], [role=textbox]') || (t?.tagName === 'INPUT' && !/^(range|radio|checkbox|button|submit|reset|color|file|image)$/.test(t.type)); };
    const steers = e => /^(Arrow|Page)/.test(e.code) && !!e.target?.closest?.('input, select, [role=slider], [role=radiogroup], [role=listbox]');
    const MOVE = /^(Key[WASDEF]|Arrow(Up|Down|Left|Right)|Shift(Left|Right)|Page(Up|Down))$/;
    on(window, 'keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey || !MOVE.test(e.code) || typing(e) || steers(e)) return;
      if (e.code.startsWith('Arrow') || e.code.startsWith('Page')) e.preventDefault();
      if (!this.enabled) return;
      if (e.code === 'KeyE') { if (!e.repeat) this.toggleWater(); return; }
      if (e.code === 'KeyF') { this.setWave(true, 'key'); return; }
      this.keys.add(e.code);
    });
    on(window, 'keyup', e => { if (e.code === 'KeyF') this.setWave(false, 'key'); this.keys.delete(e.code); });
    on(window, 'blur', () => this.release()); on(document, 'visibilitychange', () => { if (document.hidden) this.release(); });
    on(d, 'contextmenu', e => e.preventDefault());

    // Moving the mouse turns the head, no button needed. A click on the picture asks for the mouse (pointer lock).
    const coarse = matchMedia('(pointer: coarse)').matches, finger = e => e.pointerType === 'touch' || (coarse && e.pointerType === 'pen');
    on(d, 'pointerdown', e => {
      if (!this.enabled) return; d.focus?.({ preventScroll: true });
      if (finger(e)) { this._touchDown(e); return; }
      if (e.button === 2) { this._zoomHeld = true; return; }
      if (e.button === 0 && !this.locked) this.engage();
    });
    on(d, 'pointermove', e => {
      if (finger(e)) { this._touchMove(e); return; }
      if (this.locked) return;
      const q = this._ptr; this._ptr = { x: e.clientX, y: e.clientY };
      if (this.free && q && this.enabled) this._mouse(e.clientX - q.x, e.clientY - q.y);
    });
    const up = e => { if (finger(e)) this._touchUp(e); };
    on(d, 'pointerup', up); on(d, 'pointercancel', up); on(d, 'lostpointercapture', up);
    on(d, 'pointerleave', e => { if (!finger(e)) this._ptr = null; });       // over a button or outside: the head rests
    on(window, 'mouseup', e => { if (e.button === 2) this._zoomHeld = false; });
    on(document, 'mousedown', e => { if (this.locked && e.button === 2) this._zoomHeld = true; });
    on(document, 'mousemove', e => { if (this.locked && this.enabled && Math.abs(e.movementX) < 500 && Math.abs(e.movementY) < 500) this._mouse(e.movementX, e.movementY); });   // some drivers report a wild jump now and then
    on(document, 'pointerlockchange', () => {
      this.locked = document.pointerLockElement === d; if (this.locked) { this._ever = true; this.lockRefused = false; this._setFree(false); } else this._zoomHeld = false;
      this.emit('lock', this.locked);
    });
    on(document, 'pointerlockerror', () => this._lockFailed());
    on(window, 'keydown', e => { if (e.code === 'Escape' && this.free) this.disengage(); });
  }
  _rad() { return (this.camera.fov || 60) * Math.PI / 180 / Math.max(300, this.dom.clientHeight || 600) * 1.15 * this.sensitivity; }
  // 1000 pixels of mouse travel turn the head by about 120 degrees; less when zoomed in, so that aiming stays easy.
  _mouse(dx, dy) { const k = 0.0021 * this.sensitivity * (1 - 0.6 * this.zoom); this._touchLook = false; this.look(dx * k, dy * k * (this.invertY ? -1 : 1)); }
  // Without pointer lock the cursor meets the edge of the window: there the head keeps turning.
  _edgeTurn(dt) {
    const w = innerWidth, h = innerHeight, f = (v, n) => { const m = Math.min(170, n * 0.16), t = v < m ? -(m - v) / m : v > n - m ? (v - n + m) / m : 0; return t * Math.abs(t); };
    this.look(f(this._ptr.x, w) * 2.6 * dt * this.sensitivity, f(this._ptr.y, h) * 1.3 * dt * this.sensitivity * (this.invertY ? -1 : 1));
  }
  // Gives the mouse to the head / back to the buttons. engage() must run inside a click or key handler.
  engage() {
    if (this.locked) return;
    if (this.lockRefused) { this._setFree(true); if (!('requestPointerLock' in this.dom)) return; }
    this.lock();
  }
  disengage() { this._setFree(false); if (document.pointerLockElement === this.dom) document.exitPointerLock(); }
  get steering() { return this.locked || this.free; }
  _setFree(on) { if (this.free === on) return; this.free = on; this.dom.style.cursor = on ? 'none' : ''; this.emit('lock', this.steering); }
  lock() {
    if (this.locked) return;
    try { const p = this.dom.requestPointerLock(); p?.catch?.(() => this._lockFailed()); } catch { this._lockFailed(); }
  }
  // Right after Esc a browser refuses for a second: then the next click asks again. A page that may never lock steers without it.
  _lockFailed() {
    if (this.locked) return; if (this._ever) { this.emit('lock', false); return; }
    this.lockRefused = true; this._setFree(true); this.emit('lockRefused');
  }

  // Touch. One finger on the left half walks: a stick appears where it lands. One on the right half looks around. Two fingers that land together
  // and near each other, or side by side on the right half, look closer: spread them, or draw them together to step back. Two that land together
  // far apart, one on each half, are the two thumbs: the left one walks, the right one looks.
  _touchDown(e) {
    try { this.dom.setPointerCapture(e.pointerId); } catch { /* synthetic event */ }
    const F = this._fingers, now = performance.now(), q = { id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: now, at: now, v: 0, role: '' }, right = e.clientX >= innerWidth / 2; this._spin = 0;
    if ([...F.values()].some(o => o.role === 'pinch')) return; F.set(q.id, q);
    const thumbs = o => (o.x0 >= innerWidth / 2) !== right && Math.hypot(o.x - q.x, o.y - q.y) > clamp(0.42 * Math.min(innerWidth, innerHeight), 120, 200);
    const mate = [...F.values()].find(o => o !== q && o.role && ((now - o.t < 260 && Math.hypot(o.x - o.x0, o.y - o.y0) < 18 && !thumbs(o)) || (right && o.role === 'look' && o.x0 >= innerWidth / 2)));
    if (mate) { if (mate.role === 'walk') this._stickEnd(); mate.role = q.role = 'pinch'; this._pair = { a: mate, b: q, d: Math.max(30, Math.hypot(mate.x - q.x, mate.y - q.y)), m: 1 - 0.6 * this.zoom }; }
    else if (!right && !this.stick.active) { q.role = 'walk'; this.stick = { active: true, id: q.id, x0: q.x, y0: q.y, dx: 0, dy: 0, full: false }; this.emit('stick', this.stick); }
    else if (![...F.values()].some(o => o.role === 'look')) q.role = 'look';
  }
  _touchMove(e) {
    const s = this.stick, q = this._fingers.get(e.pointerId); if (!q) return; const dx = e.clientX - q.x, dy = e.clientY - q.y, now = performance.now(), k = this._rad(); q.x = e.clientX; q.y = e.clientY;
    if (q.role === 'walk') {
      const R = 52, x = (q.x - s.x0) / R, y = (q.y - s.y0) / R, n = Math.hypot(x, y), k = n > 1 ? 1 / n : 1, dead = n < 0.12 ? 0 : 1;
      s.dx = x * k * dead; s.dy = y * k * dead; s.full = n > 1.5; this.emit('stick', s);       // pushing well past the ring = faster
    } else if (q.role === 'look') {                  // slow: exact, as if one held the picture; quick: a short swipe of the thumb turns far
      const v = Math.abs(dx) / Math.max(now - q.at, 4), g = 1.25 + 1.75 * clamp((v - 0.25) / 1.4, 0, 1), turn = dx * k * g; q.v += ((now - q.at > 80 ? 0 : turn / Math.max(now - q.at, 4) * 1000) - q.v) * 0.5; q.at = now;
      this._touchLook = true; this.look(-turn, -dy * k * 1.25);
    } else if (q.role === 'pinch') {
      const { a, b, d, m } = this._pair, z = clamp((1 - m * d / Math.max(30, Math.hypot(a.x - b.x, a.y - b.y))) / 0.6, 0, 1); this._pinch = z < 0.04 ? 0 : z; this._touchLook = true; this.look(-dx * k * 0.5, -dy * k * 0.5); this.emit('zoom', this._pinch);
    }
  }
  _touchUp(e) {
    const F = this._fingers, q = F.get(e.pointerId); if (!q) return; F.delete(e.pointerId);
    if (q.role === 'walk') this._stickEnd();
    else if (q.role === 'look') { if (!this.reduced && performance.now() - q.at < 60 && Math.abs(q.v) > 0.6) this._spin = clamp(q.v, -3.2, 3.2); }                 // the head swings on after a flick
    else if (q.role === 'pinch') { const o = q === this._pair.a ? this._pair.b : this._pair.a; if (F.has(o.id)) { o.role = 'look'; o.at = performance.now(); o.v = 0; } this._pair = null; }
  }
  // Back to the ordinary view.
  unzoom() { this._pinch = 0; this.emit('zoom', 0); }
  _stickEnd() { if (!this.stick.active) return; this.stick = { active: false, x0: 0, y0: 0, dx: 0, dy: 0, full: false }; this.emit('stick', this.stick); }

  dispose() { for (const [t, e, f, o] of this._l || []) t.removeEventListener(e, f, o); if (document.pointerLockElement === this.dom) document.exitPointerLock(); }
}

// A way as a list of [x, z, metres from its start]; l1: up to its last corner, l2: the last straight piece.
function route(pts) { let s = 0; const path = pts.map(([x, z], i) => [x, z, s += i ? Math.hypot(x - pts[i - 1][0], z - pts[i - 1][1]) : 0]), l1 = path[path.length - 2][2]; return { path, l1, l2: s - l1 }; }
function along(path, s) { let i = 1; while (i < path.length - 1 && path[i][2] < s) i++; const a = path[i - 1], b = path[i], t = clamp((s - a[2]) / (b[2] - a[2] || 1), 0, 1); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; }

function nearestOnPoly(poly, x, z) {           // d > 0 inside; normal points inwards
  let best = 1e9, qx = 0, qz = 0, inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [x1, z1] = poly[j], [x2, z2] = poly[i], ax = x2 - x1, az = z2 - z1, t = clamp(((x - x1) * ax + (z - z1) * az) / (ax * ax + az * az || 1), 0, 1), px = x1 + ax * t, pz = z1 + az * t, d = Math.hypot(x - px, z - pz);
    if (d < best) { best = d; qx = px; qz = pz; }
    if ((z1 > z) !== (z2 > z) && x < (x2 - x1) * (z - z1) / (z2 - z1) + x1) inside = !inside;
  }
  const s = inside ? 1 : -1, d = best || 1e-6; return { d: best * s, nx: (x - qx) / d * s, nz: (z - qz) / d * s };
}
