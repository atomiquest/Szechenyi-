// First-person walking: mouse, keyboard, touch; collisions with the courtyard; stepping into the pools and out again.
import * as THREE from 'three';
import { polyEdge, insideOf } from './poolmap.js';

const EYE = 1.68, BODY = 0.28, WATER_EYE = 0.38, TAU = Math.PI * 2;
const STEP_UP = 0.32, STEP_DOWN = 0.7;          // the highest step one walks up, the highest ledge one steps down from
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

// Height of the paving, copings and gutters around the pools.
export function floorHeight(layout, x, z) {
  for (const k in layout.pools) {
    const p = layout.pools[k], b = p.box; if (b && (x < b[0] - 2 || z < b[1] - 2 || x > b[2] + 2 || z > b[3] + 2)) continue;
    const e = poolEdge(p, x, z); if (e.d < 0 || e.d > 1.9) continue;
    if (p.type === 'poly') {                       // coping, gutter and kerb run round the curved side and its corners; elsewhere there is only a coping
      const R = layout.rim, round = p.side && (Math.abs(e.ex) > 33 || Math.abs(e.ez) > 11.7);
      if (round) return e.d < 0.3 ? 0.02 : e.d < R.coping ? 0.16 : e.d < R.coping + R.gutter ? 0.05 : e.d < R.coping + R.gutter + R.kerb ? 0.13 : 0;
      if (e.d < 0.55) return 0.10; continue;
    }
    if (p.type === 'half' && !e.straight) return e.d < 0.32 ? 0.02 : e.d < 0.9 ? 0.16 : e.d < 1.45 ? 0.05 : e.d < 1.85 ? 0.13 : 0;
    if (e.d < 0.55) return 0.10;
  }
  return 0;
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
  // colliders (optional): { boxes: [[x0,z0,x1,z1]], circles: [[x,z,r]], segments: [[x0,z0,x1,z1,r]], ring: { cx, cz, r, z_min, z_max } or a polygon [[x,z],...] }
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
    this._h = {}; this._t = 0; this._phase = 0; this._stroke = 0; this._press = 0; this._glide = null; this._floor = 0; this._lvl = 0; this._bob = 0; this._drift = 0;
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
    this.col = c;
    this.ring = { zmin: -27.9, zmax: 28.9, cx: 30, cz: 0.5, r: 28.3 };
    const r = given?.ring; this.poly = null; if (this.layout.walk && !given?.walk) { this.poly = this.layout.walk; this._rims = null; return; }
    if (given?.walk) { this.poly = given.walk; this._rims = null; return; }
    if (Array.isArray(r) && r.length > 2 && Array.isArray(r[0])) this.poly = r;
    else if (r && typeof r === 'object') { const g = (...k) => k.map(n => r[n]).find(Number.isFinite); this.ring = { zmin: g('zmin', 'z0', 'z_min', 'zCzigler') ?? -27.9, zmax: g('zmax', 'z1', 'z_max', 'zFrancsek') ?? 28.9, cx: Math.abs(g('cx') ?? 30), cz: g('cz') ?? 0.5, r: g('r', 'R', 'r_walk') ?? 28.3, portal: 60.9 }; }
    this._rims = null;
  }

  // Keeps a body of the given radius out of everything solid. Pools count as solid on foot, their walls do in the water.
  // level: height of the ground one stands on, null = any ground will do.
  _solve(x, z, rad = BODY, pool = this.inWater, water = true, level = this._lvl) {
    const { box, circle, seg } = this.col;
    for (let it = 0; it < 5; it++) {
      let moved = 0;
      const push = (nx, nz, d) => { if (d > 0) { x += nx * d; z += nz * d; moved = Math.max(moved, d); } };
      for (const b of box) {
        const cx = clamp(x, b[0], b[2]), cz = clamp(z, b[1], b[3]), dx = x - cx, dz = z - cz, d = Math.hypot(dx, dz);
        if (d > 1e-6) { if (d < rad) push(dx / d, dz / d, rad - d); } else {
          const s = [[x - b[0], -1, 0], [b[2] - x, 1, 0], [z - b[1], 0, -1], [b[3] - z, 0, 1]].sort((p, q) => p[0] - q[0])[0]; push(s[1], s[2], s[0] + rad);
        }
      }
      for (const c of circle) { const dx = x - c[0], dz = z - c[1], d = Math.hypot(dx, dz) || 1e-6; push(dx / d, dz / d, c[2] + rad - d); }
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
  _heightAt(x, z) { return this._levelAt(x, z) || floorHeight(this.layout, x, z); }
  // The low round walls of the whirl circle in the leisure pool.
  _whirl(x, z, rad, push) {
    const w = this.layout.whirl, dx = x - w.cx, dz = z - w.cz, r = Math.hypot(dx, dz) || 1e-6; let g = Math.atan2(dz, dx) * 180 / Math.PI; if (g < 0) g += 360;
    for (const q of [w.inner_ring, w.outer_wall]) { if (g > q.gap_deg[0] && g < q.gap_deg[1]) continue; const m = (q.r_in + q.r_out) / 2, h = (q.r_out - q.r_in) / 2 + rad, d = r - m; if (Math.abs(d) < h) push(dx / r * Math.sign(d || 1), dz / r * Math.sign(d || 1), h - Math.abs(d)); }
  }
  isFree(x, z, rad = BODY, pool = null) { const [a, b] = this._solve(x, z, rad, pool, true, null); return Math.hypot(a - x, b - z) < 0.03; }

  // Places on each rim where one can step in or out.
  _rimPoints() {
    if (this._rims) return this._rims;
    const out = [];
    const add = (pool, x, z, nx, nz) => {
      const ix = x - nx * 0.8, iz = z - nz * 0.8;
      for (const o of [1.05, 0.7]) { const ox = x + nx * o, oz = z + nz * o; if (this.isFree(ox, oz) && this.isFree(ix, iz, BODY, pool) && !this._railed(ox, oz, ix, iz)) { out.push({ pool, x, z, nx, nz, ix, iz, ox, oz }); return; } }
    };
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
  // Does a railing stand between two points?
  _railed(x0, z0, x1, z1) {
    const side = (ax, az, bx, bz, px, pz) => (bx - ax) * (pz - az) - (bz - az) * (px - ax);
    for (const s of this.col.seg) {
      const ex = (s[2] - s[0]), ez = (s[3] - s[1]), l = Math.hypot(ex, ez) || 1, k = 0.35 / l, a = [s[0] - ex * k, s[1] - ez * k, s[2] + ex * k, s[3] + ez * k];   // room for the shoulders at its ends
      if (side(x0, z0, x1, z1, a[0], a[1]) * side(x0, z0, x1, z1, a[2], a[3]) < 0 && side(a[0], a[1], a[2], a[3], x0, z0) * side(a[0], a[1], a[2], a[3], x1, z1) < 0) return true;
    }
    return false;
  }
  _clearPath(x0, z0, x1, z1) {
    const n = Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 0.12);
    for (let i = 1; i < n; i++) { const [a, b] = [x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * i / n], q = this._solve(a, b, 0.1, null, false, null); if (Math.hypot(q[0] - a, q[1] - b) > 0.02) return false; }
    return true;
  }
  _nearestRim(reach) {
    const { x, z } = this.position, w = this.inWater, c = [];
    for (const r of this._rimPoints()) { if (w && r.pool !== w) continue; const d = w ? Math.hypot(r.ix - x, r.iz - z) : Math.hypot(r.ox - x, r.oz - z); if (d < reach) c.push([d, r]); }
    c.sort((a, b) => a[0] - b[0]);
    for (const [, r] of c.slice(0, 12)) if (w || this._clearPath(x, z, r.ox, r.oz)) return r;
    return null;
  }

  // Into the nearest pool, or out of the one the visitor is in. Returns false when no rim is within reach.
  toggleWater() {
    if (this._glide) return false;
    const r = this._nearestRim(this.inWater ? 60 : 3); if (!r) return false;
    return this.inWater ? this._climbOut(r) : this._stepIn(r);
  }
  _stepIn(r) {
    const eye = this.layout.water_y + WATER_EYE, from = this.camera.position.clone(), pool = r.pool, self = this;
    const land = () => { this.inWater = pool; this.vel.set(-r.nx, -r.nz).multiplyScalar(0.35); this.emit('enterWater', { pool, x: this.position.x, z: this.position.z, strength: 1 }); };
    const end = () => { this.position.set(r.ix, 0, r.iz); this._lvl = 0; };
    if (this.reduced) { end(); land(); return true; }
    const d = Math.hypot(from.x - r.ix, from.z - r.iz);
    this._glide = { t: 0, dur: 1.5 + d * 0.28, from, a: new THREE.Vector3(r.x + r.nx * 0.15, 0, r.z + r.nz * 0.15), to: new THREE.Vector3(r.ix, eye, r.iz), y: t => { const s = smooth(clamp((t - 0.3) / 0.62, 0, 1)); return from.y + (eye - from.y) * s - 0.07 * Math.sin(Math.PI * clamp((t - 0.72) / 0.28, 0, 1)); }, mark: 0.62, land, end };
    return true;
  }
  _climbOut(r) {
    const from = this.camera.position.clone(), y1 = EYE + this._heightAt(r.ox, r.oz), swim = Math.hypot(from.x - r.ix, from.z - r.iz);
    const land = () => { const pool = this.inWater; this.inWater = null; this.vel.set(0, 0); this.emit('leaveWater', { pool, x: r.x, z: r.z, strength: 0.6 }); };
    const end = () => { this.position.set(r.ox, 0, r.oz); this._lvl = this._levelAt(r.ox, r.oz) ?? 0; this._floor = this._heightAt(r.ox, r.oz); };
    if (this.reduced) { land(); end(); return true; }
    const rise = 1.9, tot = rise + Math.min(swim / 2, 5.5), k = 1 - rise / tot;
    this._glide = { t: 0, dur: tot, from, a: new THREE.Vector3(r.ix, 0, r.iz), to: new THREE.Vector3(r.ox, y1, r.oz), knee: k, y: t => from.y + (y1 - from.y) * smooth(clamp((t - k) / (1 - k) * 1.08, 0, 1)), mark: k + (1 - k) * 0.3, land, end };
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
    this._floor = pool ? 0 : this._heightAt(x, z);
    const ey = pool ? this.layout.water_y + WATER_EYE : EYE + this._floor;
    if (look) { const L = Array.isArray(look) ? look : look.toArray(), dx = L[0] - x, dy = L[1] - ey, dz = L[2] - z; yaw = Math.atan2(-dx, -dz); pitch = Math.atan2(dy, Math.hypot(dx, dz)); }
    this.tYaw = this.yaw = yaw ?? this.yaw; this.tPitch = this.pitch = clamp(pitch ?? this.pitch, -1.45, 1.45);
    if (duration > 0 && !this.reduced) {
      const y1 = this.yaw, p1 = this.pitch; this.yaw = y0; this.pitch = p0;
      this._glide = { t: 0, dur: duration, from, a: null, to: new THREE.Vector3(x, ey, z), y: t => from.y + (ey - from.y) * smooth(t), mark: 2, land() {}, end() {}, turn: [y0, y0 + wrap(y1 - y0), p0, p1] };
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
      if (e && into > 0.55 && !this.inWater) { this._press += dt; if (this._press > 0.28) { this._press = 0; const r = this._nearestRim(1.8); if (r?.pool === e.pool) this._stepIn(r); } } else this._press = Math.max(0, this._press - dt * 2);
      this._gait(dt);
    }
    const near = this._glide ? null : this.inWater || this._nearCache(dt); if (near !== this.nearPool) { this.nearPool = near; this.emit('near', near); }
    this._place(dt);
  }
  _nearCache(dt) { this._nt = (this._nt || 0) - dt; if (this._nt <= 0) { this._nt = 0.2; this._np = this._nearestRim(3)?.pool || null; } return this._np; }

  _stepGlide(dt) {
    const g = this._glide, a = clamp(g.t / g.dur, 0, 1); g.t += dt; const t = clamp(g.t / g.dur, 0, 1), P = this.position;
    if (!g.a) { const s = smooth(t); P.x = g.from.x + (g.to.x - g.from.x) * s; P.z = g.from.z + (g.to.z - g.from.z) * s; }
    else {
      const k = g.knee ?? 0.42, L = (u, v, s) => u + (v - u) * s;                    // two eased legs through the rim, rounded at the joint
      const p1 = clamp(t / k, 0, 1), p2 = clamp((t - k * 0.8) / (1 - k * 0.8), 0, 1), s1 = p1 * p1 * (3 - 2 * p1), s2 = p2 * p2 * (3 - 2 * p2);
      P.x = L(L(g.from.x, g.a.x, s1), g.to.x, s2); P.z = L(L(g.from.z, g.a.z, s1), g.to.z, s2);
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
    const target = this._heightAt(this.position.x, this.position.z); this._floor += (target - this._floor) * damp(11, dt);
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
      y = this.layout.water_y + WATER_EYE; if (!this.reduced) { y += 0.016 * Math.sin(t * 1.15) + 0.009 * Math.sin(t * 1.93 + 1); roll = 0.006 * Math.sin(t * 0.83 + 0.4); dp = 0.004 * Math.sin(t * 1.15 + 0.9); }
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
    const typing = e => e.target?.closest?.('input, select, textarea, [contenteditable], [role=slider], [role=radiogroup]');
    const MOVE = /^(Key[WASDEF]|Arrow(Up|Down|Left|Right)|Shift(Left|Right)|Page(Up|Down))$/;
    on(window, 'keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey || !MOVE.test(e.code) || typing(e)) return;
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

  // Touch. One finger on the left half walks: a stick appears where it lands. One on the right half looks around. Two fingers that land together,
  // or side by side on the right half, look closer: spread them, or draw them together to step back.
  _touchDown(e) {
    try { this.dom.setPointerCapture(e.pointerId); } catch { /* synthetic event */ }
    const F = this._fingers, now = performance.now(), q = { id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: now, at: now, v: 0, role: '' }, right = e.clientX >= innerWidth / 2; this._spin = 0;
    if ([...F.values()].some(o => o.role === 'pinch')) return; F.set(q.id, q);
    const mate = [...F.values()].find(o => o !== q && o.role && ((now - o.t < 260 && Math.hypot(o.x - o.x0, o.y - o.y0) < 18) || (right && o.role === 'look' && o.x0 >= innerWidth / 2)));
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

function nearestOnPoly(poly, x, z) {           // d > 0 inside; normal points inwards
  let best = 1e9, qx = 0, qz = 0, inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [x1, z1] = poly[j], [x2, z2] = poly[i], ax = x2 - x1, az = z2 - z1, t = clamp(((x - x1) * ax + (z - z1) * az) / (ax * ax + az * az || 1), 0, 1), px = x1 + ax * t, pz = z1 + az * t, d = Math.hypot(x - px, z - pz);
    if (d < best) { best = d; qx = px; qz = pz; }
    if ((z1 > z) !== (z2 > z) && x < (x2 - x1) * (z - z1) / (z2 - z1) + x1) inside = !inside;
  }
  const s = inside ? 1 : -1, d = best || 1e-6; return { d: best * s, nx: (x - qx) / d * s, nz: (z - qz) / d * s };
}
