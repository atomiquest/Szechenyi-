// How the guests swim: breaststroke with the head above the water, as most people do it here, and a slow crawl; they rest standing at the
// wall. Pure arithmetic like gait.js. A swimmer's frame: x to his left, y up from the surface of the water, z forward, origin under the root
// of his neck. Swim offers what Steps (gait.js) offers, so walkers.js treats both alike: root, sp1, speed, advance(), pose().
import { euler, mul, slerp, curve, clamp, smooth, wrap, hash } from './gait.js';
const { sin, cos, PI, max, min, floor, abs, hypot } = Math, TAU = 2 * PI, RAD = PI / 180;
const CHEST = 3, NECK = 4, HEAD = 5, SIDES = [['L', 1], ['R', -1]];

// One stroke, phase 0..1. Places of the wrist against the root of the neck when that is at its mean height; x outwards. Elbow: where it points.
const table = (rows, names) => Object.fromEntries(names.map((n, i) => [n, curve([...rows.map(r => [r[0], r[i + 1]]), [1, rows[0][i + 1]]], true)]));
// Breaststroke: glide, the hands sweep out, round and in under the chin while the shoulders rise, then shoot forward with the kick.
const BREAST = table([
  //        hand: out    up     ahead   elbow: out  up    ahead
  [0.00, 0.075, -0.105, 0.545, 0.60, -0.70, 0.0],
  [0.26, 0.080, -0.110, 0.550, 0.60, -0.70, 0.0],
  [0.36, 0.250, -0.115, 0.510, 0.70, 0.35, -0.2],
  [0.47, 0.430, -0.180, 0.350, 0.70, 0.60, -0.3],
  [0.56, 0.360, -0.290, 0.200, 0.90, 0.10, -0.4],
  [0.64, 0.150, -0.270, 0.180, 0.90, -0.45, -0.3],
  [0.72, 0.085, -0.185, 0.270, 0.75, -0.75, -0.2],
  [0.84, 0.075, -0.115, 0.470, 0.60, -0.75, 0.0]], ['x', 'y', 'z', 'ex', 'ey', 'ez']);
const RISE = curve([[0, 0], [0.36, 0.06], [0.50, 0.55], [0.62, 1], [0.74, 0.62], [0.88, 0.04], [1, 0]], true);      // how far the shoulders are out of the water
const SURGE = curve([[0, 0.55], [0.2, 0.25], [0.45, -0.35], [0.62, -0.75], [0.78, -0.35], [0.92, 0.65], [1, 0.55]], true);      // before or behind an even pace
// Crawl, one arm; the other does the same half a stroke later. Heights count from the surface.
const CRAWL = table([
  [0.00, 0.15, -0.010, 0.530, 0.60, 0.90, 0.0],
  [0.09, 0.14, -0.070, 0.640, 0.60, 0.70, 0.0],
  [0.22, 0.15, -0.150, 0.640, 0.75, 0.75, 0.0],
  [0.33, 0.22, -0.380, 0.430, 0.85, 0.60, 0.1],
  [0.43, 0.17, -0.540, 0.140, 0.95, 0.35, 0.0],
  [0.53, 0.17, -0.480, -0.190, 0.90, 0.45, -0.2],
  [0.61, 0.25, -0.240, -0.410, 0.70, 0.80, -0.3],
  [0.67, 0.29, 0.010, -0.470, 0.60, 1.00, -0.3],
  [0.75, 0.37, 0.105, -0.320, 0.55, 1.00, -0.2],
  [0.84, 0.39, 0.125, 0.000, 0.50, 1.00, -0.1],
  [0.93, 0.27, 0.085, 0.350, 0.55, 1.00, 0.0]], ['x', 'y', 'z', 'ex', 'ey', 'ez']);
const LOOK_OUT = curve([[0, 0], [0.10, 0.05], [0.24, 0.8], [0.34, 1], [0.44, 0.75], [0.56, 0.08], [0.7, 0], [1, 0]], true);      // crawl: the face turns aside for a breath while the right arm comes forward

export const STROKE = {
  // beat: seconds per stroke; neck: height of the root of the neck above the surface, + rise at the best moment; chest, pelvis, head: nod in the glide and at that moment
  breast: { beat: 2.5, neck: [-0.030, 0.075], chest: [55, 38], pelvis: [66, 52], head: [6, -3], surge: 0.075, roll: 0, back: 0.30 },
  crawl: { beat: 2.7, neck: [-0.024, 0.0], chest: [84, 84], pelvis: [87, 87], head: [66, 66], surge: 0.0, roll: 37, breath: 76, back: 0.45 },
};
const STAND = { neck: 0.175, chest: 3, pelvis: 1, head: 2 };

export class Swim {
  constructor(fig, path, style = {}, seed = 1) {
    this.f = fig; this.path = path; this.c = { ...STROKE[style.stroke || 'breast'], ...style }; this.seed = seed; this.root = { x: 0, y: 0, z: 0, yaw: 0 }; this.a = [0, 0, 0]; this.b = [0, 0, 0]; this.T = new Float64Array(16); this.now = { s: 0, y: 0 }; this.swims = true; this.W = { L: [0, 0, 0], R: [0, 0, 0] }; this.E = { L: [0, 0, 0], R: [0, 0, 0] }; this.reset(0, 0);
  }
  reset(s, t) { this.sp0 = this.sp1 = s; this.v0 = this.v1 = 0; this.t0 = t; this.tau = 1e9; this.kind = 'rest'; this.speed = 0; this.next = null; this.k = 0; this.was = 1; this.now.s = s; return this; }
  // The next stroke, or getting up, resting, setting off. want: speed asked for, room: metres to the next halt
  begin(want, room) {
    const c = this.c, stands = this.kind === 'rest' || this.kind === 'rise', beat = c.beat * (1 + 0.05 * (hash(this.seed, this.k) - 0.5)); this.k++; this.sp0 = this.sp1; this.v0 = this.v1; let L = 0, kind = 'rest', tau = 0.5, v = 0;
    if (stands) { if (want > 0.05) { kind = 'lie'; tau = 1.7; v = want; L = 0.62 * want * tau; } }
    else if (want <= 0.05 || room < 0.42 * want * beat) { kind = 'rise'; tau = 1.5; L = Number.isFinite(room) ? clamp(room, 0.08, 0.6 * this.v0 * tau + 0.1) : 0.35 * this.v0 * tau; }
    else { kind = 'stroke'; v = want; L = want * beat; tau = beat; if (Number.isFinite(room)) { const n = max(1, Math.round((room - 0.35 * L) / L)); L = clamp((room - 0.3) / n, 0.5 * L, 1.15 * L); v = L / tau; } }
    this.kind = kind; this.tau = tau; this.v1 = v; this.sp1 += L; this.speed = L / tau; this.next = kind === 'rest' ? null : this.now; this.now.s = this.sp1;
  }
  go(t, ask) { this.advance(t, ask); this.pose(t); }
  advance(t, ask) {
    for (let i = 0; i < 4000 && t >= this.t0 + this.tau; i++) { this.t0 += this.tau; this.begin(...ask(this, this.t0)); }
    if (this.tau > 1e8) { this.t0 = t; this.begin(...ask(this, t)); }
  }
  // Where he is at the share u of this stroke.
  pelvis(u) { const T = this.tau, a = this.sp0, b = this.sp1, u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * T * this.v0 + (3 * u2 - 2 * u3) * b + (u3 - u2) * T * this.v1; }
  pose(t) {
    const f = this.f, c = this.c, { q, p } = f, T = this.T, u = clamp((t - this.t0) / this.tau, 0, 1), k = this.kind, up = this.up = k === 'rest' ? 1 : k === 'rise' ? smooth(u, 0.05, 0.95) : k === 'lie' ? 1 - smooth(u, 0.15, 0.95) : 0, ph = this.phase = k === 'stroke' ? u : 0, low = 1 - up, crawl = c.roll > 0;
    const s = this.pelvis(u) + c.surge * SURGE(ph) * low, [x, z, yaw] = this.path.at(s, this.a), sh = this.path.shift?.(s) || 0, R = this.root, far = this.path.at(s - c.back, this.b)[2]; this.at = s; R.yaw = yaw + 0.5 * wrap(far - yaw); R.x = x + cos(yaw) * sh; R.z = z - sin(yaw) * sh; R.y = this.water || 0;
    const rise = crawl ? 0 : RISE(ph), br = sin(t * 1.5 + this.seed), sway = sin(t * 0.7 + this.seed * 2), mix = (a, b) => a + (b - a) * up, at = o => o[0] + (o[1] - o[0]) * rise, look = c.look || [0, 0, 0];
    const roll = -c.roll * sin(TAU * ph + 0.12) * low, bend = wrap(far - yaw) / RAD * 0.5;          // - = the left shoulder is deep: the arm in the air has the high one
    // trunk: nod forward, then roll about its own length. In a curve the hips come behind
    this.set(0, mix(0, 0) - bend * low, mix(at(c.pelvis), STAND.pelvis), roll * 0.72); this.set(CHEST, 0, mix(at(c.chest), STAND.chest + br * 0.6), roll);
    const air = crawl ? LOOK_OUT(ph) * low : 0; this.set(HEAD, look[0] * (up + (crawl ? 0 : 0.6 * low)) + sway * 2 * up, mix(at(c.head) + (crawl ? 0 : look[1]), STAND.head + look[1]) - 14 * air, -(c.breath || 0) * air + (crawl ? roll * 0.10 : 0));
    slerp(q, 1, q, 0, q, CHEST, 0.30); slerp(q, 2, q, 0, q, CHEST, 0.66); slerp(q, NECK, q, CHEST, q, HEAD, 0.48);
    p[0] = p[1] = p[2] = 0; for (const [i, j] of [[1, 0], [2, 1], [CHEST, 2], [NECK, CHEST], [HEAD, NECK]]) f.hang(i, j);
    const y = mix(c.neck[0] + c.neck[1] * rise, STAND.neck + 0.012 * br), lift = crawl ? 0.012 * cos(2 * TAU * ph) * low : 0, X = p[NECK * 3], Y = p[NECK * 3 + 1] - y - lift, Z = p[NECK * 3 + 2]; for (let i = 0; i <= HEAD; i++) { p[i * 3] -= X; p[i * 3 + 1] -= Y; p[i * 3 + 2] -= Z; }
    // arms
    for (const [n, m] of SIDES) {
      const g = crawl ? CRAWL : BREAST, a = crawl ? ph + (m > 0 ? 0 : 0.5) : ph, W = this.W[n], E = this.E[n], h = crawl ? 0 : 0.7 * (c.neck[0] + c.neck[1] * rise - c.neck[0]) + (c.neck[0] + 0.030), sc = sin(t * 1.9 + this.seed + (m > 0 ? 0 : 0.6));
      W[0] = m * mix(g.x(a), 0.36 + 0.05 * sc); W[1] = mix(g.y(a) + h, -0.055 + 0.018 * sin(t * 1.9 + 1.4)); W[2] = mix(g.z(a), 0.24 + 0.045 * cos(t * 1.9 + this.seed)); E[0] = m * mix(g.ex(a), 0.8); E[1] = mix(g.ey(a), -0.55); E[2] = mix(g.ez(a), -0.45);
      const reach = smooth(W[2], 0.35, 0.6) * low; f.armTo(n, W, E, null, -1, 14 * reach, crawl ? 10 * reach + 8 * smooth(W[1], 0.0, 0.15) * low : 6 * reach);
    }
    for (const l of [18, 23]) for (let i = l; i < l + 5; i++) { q.copyWithin(i * 4, 0, 4); f.hang(i, i === l ? 0 : i - 1); }      // the legs only mark where the feet are
    this.u = u; this.amount = low; this.rise = rise; this.y = y;
  }
  set(i, turn, nod, roll) { const { q } = this.f, T = this.T; euler(T, 0, turn, nod, 0); euler(T, 1, roll, 0, 0); mul(q, i, T, 0, T, 1); }
}
