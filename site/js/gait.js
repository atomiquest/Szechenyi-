// How the guests move: footsteps that stay where they are put, legs and arms with two bones each, trunk, head and hanging cloth (how
// they swim: swim.js). Pure arithmetic without three.js, so that build/people/motion.py can draw the same poses without the page.
//
// Every figure has a rest pose: upright, arms where the pose of the figure has them, all bones turned by nothing. A pose is one rotation
// (quaternion, x y z w) and one place per bone, both in the frame of the walker: x to his left, y up, z forward, origin on the path at the
// height of the deck. A vertex goes along with its bones: q * (v - rest) + p.
export const BONES = ['pelvis', 'spineA', 'spineB', 'chest', 'neck', 'head', ...['L', 'R'].flatMap(s => ['clav', 'arm', 'arm2', 'fore', 'fore2', 'hand'].map(n => n + s)), ...['L', 'R'].flatMap(s => ['thigh', 'thigh2', 'shin', 'foot', 'toes'].map(n => n + s))];
export const N_BODY = BONES.length;                       // 28; the bones of the cloth follow
const PELVIS = 0, SPINE_A = 1, SPINE_B = 2, CHEST = 3, NECK = 4, HEAD = 5, ARM = { L: 6, R: 12 }, LEG = { L: 18, R: 23 };
const PI = Math.PI, TAU = 2 * PI, RAD = PI / 180, { sin, cos, sqrt, abs, min, max, hypot, acos, atan2, floor, exp } = Math;
export const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
export const smooth = (x, a = 0, b = 1) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;
export const wrap = a => atan2(sin(a), cos(a));
export const hash = (a, b = 0) => { const s = sin(a * 127.1 + b * 311.7 + 1.7) * 43758.5453; return s - floor(s); };      // 0..1, always the same for the same numbers

// ------------------------------------------------------------------ rotations. Q: array of quaternions, i: which one
export function euler(Q, i, y, x, z) {                           // turn (y), nod (x, positive = forward), tilt (z, positive = left side up), in degrees; tilt first
  const a = y * RAD / 2, b = x * RAD / 2, c = z * RAD / 2, sy = sin(a), cy = cos(a), sx = sin(b), cx = cos(b), sz = sin(c), cz = cos(c); i *= 4;
  Q[i] = cy * sx * cz + sy * cx * sz; Q[i + 1] = sy * cx * cz - cy * sx * sz; Q[i + 2] = cy * cx * sz - sy * sx * cz; Q[i + 3] = cy * cx * cz + sy * sx * sz;
}
export function mul(O, o, A, a, B, b) {                          // O[o] = A[a] * B[b]
  a *= 4; b *= 4; o *= 4; const ax = A[a], ay = A[a + 1], az = A[a + 2], aw = A[a + 3], bx = B[b], by = B[b + 1], bz = B[b + 2], bw = B[b + 3];
  O[o] = aw * bx + ax * bw + ay * bz - az * by; O[o + 1] = aw * by - ax * bz + ay * bw + az * bx; O[o + 2] = aw * bz + ax * by - ay * bx + az * bw; O[o + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
export function slerp(O, o, A, a, B, b, t) {                     // short way, normalised: exact enough for the small angles here
  a *= 4; b *= 4; o *= 4; let d = A[a] * B[b] + A[a + 1] * B[b + 1] + A[a + 2] * B[b + 2] + A[a + 3] * B[b + 3], s = d < 0 ? -1 : 1; d = abs(d);
  let u = 1 - t, v = t; if (d < 0.995) { const w = acos(min(d, 1)), k = 1 / sin(w); u = sin(u * w) * k; v = sin(v * w) * k; } v *= s;
  const x = u * A[a] + v * B[b], y = u * A[a + 1] + v * B[b + 1], z = u * A[a + 2] + v * B[b + 2], w = u * A[a + 3] + v * B[b + 3], l = 1 / sqrt(x * x + y * y + z * z + w * w); O[o] = x * l; O[o + 1] = y * l; O[o + 2] = z * l; O[o + 3] = w * l;
}
const V = [0, 0, 0];
export function turn(Q, i, x, y, z, out = V) {                   // out = Q[i] applied to (x, y, z)
  i *= 4; const a = Q[i], b = Q[i + 1], c = Q[i + 2], w = Q[i + 3], u = 2 * (b * z - c * y), v = 2 * (c * x - a * z), t = 2 * (a * y - b * x);
  out[0] = x + w * u + b * t - c * v; out[1] = y + w * v + c * u - a * t; out[2] = z + w * t + a * v - b * u; return out;
}
export function axisAngle(Q, i, x, y, z, a) { i *= 4; const s = sin(a / 2) / (hypot(x, y, z) || 1); Q[i] = x * s; Q[i + 1] = y * s; Q[i + 2] = z * s; Q[i + 3] = cos(a / 2); }
// Rotation that takes direction d0 with the hinge n0 to d1 with n1 (each pair is made upright to each other here).
const F0 = new Float64Array(9), F1 = new Float64Array(9);
function frame(F, d, n) {
  let l = 1 / (hypot(d[0], d[1], d[2]) || 1); const x = d[0] * l, y = d[1] * l, z = d[2] * l, k = n[0] * x + n[1] * y + n[2] * z; let a = n[0] - x * k, b = n[1] - y * k, c = n[2] - z * k; l = 1 / (hypot(a, b, c) || 1); a *= l; b *= l; c *= l;
  F[0] = x; F[1] = y; F[2] = z; F[3] = a; F[4] = b; F[5] = c; F[6] = y * c - z * b; F[7] = z * a - x * c; F[8] = x * b - y * a;
}
function align(Q, i, d0, n0, d1, n1) {
  frame(F0, d0, n0); frame(F1, d1, n1); const m = (r, c) => F1[r] * F0[c] + F1[3 + r] * F0[3 + c] + F1[6 + r] * F0[6 + c];
  const a = m(0, 0), b = m(1, 1), c = m(2, 2), t = a + b + c; let x, y, z, w; i *= 4;
  if (t > 0) { const s = 2 * sqrt(t + 1); w = s / 4; x = (m(2, 1) - m(1, 2)) / s; y = (m(0, 2) - m(2, 0)) / s; z = (m(1, 0) - m(0, 1)) / s; }
  else if (a > b && a > c) { const s = 2 * sqrt(1 + a - b - c); w = (m(2, 1) - m(1, 2)) / s; x = s / 4; y = (m(0, 1) + m(1, 0)) / s; z = (m(0, 2) + m(2, 0)) / s; }
  else if (b > c) { const s = 2 * sqrt(1 + b - a - c); w = (m(0, 2) - m(2, 0)) / s; x = (m(0, 1) + m(1, 0)) / s; y = s / 4; z = (m(1, 2) + m(2, 1)) / s; }
  else { const s = 2 * sqrt(1 + c - a - b); w = (m(1, 0) - m(0, 1)) / s; x = (m(0, 2) + m(2, 0)) / s; y = (m(1, 2) + m(2, 1)) / s; z = s / 4; }
  Q[i] = x; Q[i + 1] = y; Q[i + 2] = z; Q[i + 3] = w;
}
const T = new Float64Array(4 * 8);                        // scratch quaternions

// Curve through points [x, y] with even slopes (Catmull-Rom on uneven steps). loop: the curve closes over x = 0..1.
export function curve(P, loop = false) {
  const X = P.map(p => p[0]), Y = P.map(p => p[1]), n = P.length, S = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const a = i > 0 ? i - 1 : loop ? n - 2 : 0, b = i < n - 1 ? i + 1 : loop ? 1 : n - 1, xa = i > 0 ? X[a] : loop ? X[a] - 1 : X[a], xb = i < n - 1 ? X[b] : loop ? X[b] + 1 : X[b], h0 = X[i] - xa, h1 = xb - X[i], s0 = h0 ? (Y[i] - Y[a]) / h0 : 0, s1 = h1 ? (Y[b] - Y[i]) / h1 : 0;
    S[i] = !h0 ? s1 : !h1 ? s0 : (s0 * h1 + s1 * h0) / (h0 + h1);
  }
  return x => {
    if (loop) x -= floor(x); if (x <= X[0]) return Y[0]; if (x >= X[n - 1]) return Y[n - 1]; let i = 0; while (x > X[i + 1]) i++;
    const h = X[i + 1] - X[i], t = (x - X[i]) / h, u = t * t, v = u * t; return (2 * v - 3 * u + 1) * Y[i] + (v - 2 * u + t) * h * S[i] + (3 * u - 2 * v) * Y[i + 1] + (v - u) * h * S[i + 1];
  };
}

// ------------------------------------------------------------------ the figure
// data: { rest: [x, y, z, ...] of the bones, foot: { L: [height of the ankle, heel behind it, ball before it, turned out by], R }, elbow: { L: axis, R }, ... }
export class Figure {
  constructor(data) {
    Object.assign(this, data); const R = this.rest = Float64Array.from(data.rest), n = this.n = R.length / 3; this.q = new Float64Array(n * 4); this.p = new Float64Array(n * 3); for (let i = 0; i < n; i++) this.q[i * 4 + 3] = 1;
    const d = (a, b) => [R[b * 3] - R[a * 3], R[b * 3 + 1] - R[a * 3 + 1], R[b * 3 + 2] - R[a * 3 + 2]], len = v => hypot(...v); this.leg = {}; this.arm = {};
    for (const s of ['L', 'R']) {
      const l = LEG[s], a = ARM[s], t = d(l, l + 2), k = d(l + 2, l + 3); this.leg[s] = { t, k, lt: len(t), lk: len(k), nt: [t[1], -t[0], 0], nk: [k[1], -k[0], 0] };      // nt, nk: hinge of the knee at rest = down the bone x forwards
      const u = d(a + 1, a + 3), f = d(a + 3, a + 5); this.arm[s] = { u, f, lu: len(u), lf: len(f), n: data.elbow?.[s] || [-1, 0, 0] };
    }
    this.hipY = (R[LEG.L * 3 + 1] + R[LEG.R * 3 + 1]) / 2; this.half = (R[LEG.L * 3] - R[LEG.R * 3]) / 2; this.reach = (this.leg.L.lt + this.leg.L.lk + this.leg.R.lt + this.leg.R.lk) / 2; this.ankle = (this.foot.L[0] + this.foot.R[0]) / 2;
  }
  // place of bone i from its parent
  hang(i, j) { const R = this.rest, P = this.p, v = turn(this.q, j, R[i * 3] - R[j * 3], R[i * 3 + 1] - R[j * 3 + 1], R[i * 3 + 2] - R[j * 3 + 2]); P[i * 3] = P[j * 3] + v[0]; P[i * 3 + 1] = P[j * 3 + 1] + v[1]; P[i * 3 + 2] = P[j * 3 + 2] + v[2]; }
  // Trunk and head. All angles [turn, nod, tilt] in degrees against the walker's frame; pelvis: its place is given by the middle between the hips.
  trunk(x, y, z, pelvis, chest, head) {
    const { q, p, rest: R } = this, a = LEG.L * 3, b = LEG.R * 3; euler(q, PELVIS, ...pelvis); euler(q, CHEST, ...chest); euler(q, HEAD, ...head);
    const v = turn(q, PELVIS, (R[a] + R[b]) / 2 - R[0], (R[a + 1] + R[b + 1]) / 2 - R[1], (R[a + 2] + R[b + 2]) / 2 - R[2]); p[0] = x - v[0]; p[1] = y - v[1]; p[2] = z - v[2];
    slerp(q, SPINE_A, q, PELVIS, q, CHEST, 0.30); slerp(q, SPINE_B, q, PELVIS, q, CHEST, 0.66); slerp(q, NECK, q, CHEST, q, HEAD, 0.48);
    this.hang(SPINE_A, PELVIS); this.hang(SPINE_B, SPINE_A); this.hang(CHEST, SPINE_B); this.hang(NECK, CHEST); this.hang(HEAD, NECK);
  }
  // Leg from the hip to the ankle at (x, y, z). F[f]: rotation of the foot, F[t]: of the toes. ky: direction of the knee (radians, 0 = forwards). Returns the bend of the knee in degrees.
  legTo(s, x, y, z, ky, F, f, t) {
    const l = LEG[s], g = this.leg[s], { q, p } = this; this.hang(l, PELVIS); const H = l * 3, hx = p[H], hy = p[H + 1], hz = p[H + 2]; let dx = x - hx, dy = y - hy, dz = z - hz, L = hypot(dx, dy, dz); const most = (g.lt + g.lk) * 0.9995, r = min(L, most); dx /= L; dy /= L; dz /= L;
    const a = (g.lt * g.lt - g.lk * g.lk + r * r) / (2 * r), h = sqrt(max(g.lt * g.lt - a * a, 0)); let kx = sin(ky), kz = cos(ky), c = kx * dx + kz * dz, u = kx - dx * c, v = -dy * c, w = kz - dz * c, m = 1 / (hypot(u, v, w) || 1); u *= m; v *= m; w *= m;
    const K = [dx * a + u * h, dy * a + v * h, dz * a + w * h], n = [dy * w - dz * v, dz * u - dx * w, dx * v - dy * u], S = [dx * r - K[0], dy * r - K[1], dz * r - K[2]];
    align(q, l + 1, g.t, g.nt, K, n); align(q, l + 2, g.k, g.nk, S, n);
    halfTwist(q, l, q, PELVIS, q, l + 1, g.t);
    this.hang(l + 1, l); p[H + 6] = hx + K[0]; p[H + 7] = hy + K[1]; p[H + 8] = hz + K[2]; p[H + 9] = hx + dx * r; p[H + 10] = hy + dy * r; p[H + 11] = hz + dz * r; q.set(F.subarray(f * 4, f * 4 + 4), (l + 3) * 4); q.set(F.subarray(t * 4, t * 4 + 4), (l + 4) * 4); this.hang(l + 4, l + 3);
    this.short = max(this.short || 0, L - most); return 180 - acos(clamp((g.lt * g.lt + g.lk * g.lk - r * r) / (2 * g.lt * g.lk), -1, 1)) / RAD;
  }
  // Arm by angles against the chest: swing (degrees forwards), out (away from the body), roll (about its own length, + = inwards), bend of the elbow, shoulder girdle [forwards, up], hand [nod].
  armBy(s, swing, out, roll, bend, fwd = 0, up = 0, hand = 0) {
    const a = ARM[s], k = s === 'L' ? 1 : -1, { q } = this, E = this.arm[s]; euler(T, 0, -fwd * k, 0, up * k); mul(q, a, q, CHEST, T, 0);
    euler(T, 0, 0, -swing, out * k); const u = E.u, l = 1 / E.lu; axisAngle(T, 1, u[0] * l, u[1] * l, u[2] * l, roll * k * RAD); mul(T, 2, T, 0, T, 1); mul(q, a + 2, q, a, T, 2); axisAngle(T, 1, u[0] * l, u[1] * l, u[2] * l, roll * k * RAD * 0.5); mul(T, 2, T, 0, T, 1); mul(q, a + 1, q, a, T, 2);
    axisAngle(T, 0, E.n[0], E.n[1], E.n[2], bend * RAD); mul(q, a + 3, q, a + 2, T, 0); mul(q, a + 4, q, a + 2, T, 0); axisAngle(T, 1, E.n[0], E.n[1], E.n[2], hand * RAD); mul(q, a + 5, q, a + 4, T, 1); this.armPlaces(s);
  }
  armPlaces(s) { const a = ARM[s]; this.hang(a, CHEST); this.hang(a + 1, a); this.hang(a + 2, a + 1); this.hang(a + 3, a + 2); this.hang(a + 4, a + 3); this.hang(a + 5, a + 4); }
  // Arm to a place: wrist at W, elbow towards the direction E (both in the walker's frame), hand turned by F[f] (or going on straight when f < 0).
  armTo(s, W, E, F, f = -1, fwd = 0, up = 0) {
    const a = ARM[s], k = s === 'L' ? 1 : -1, g = this.arm[s], { q, p } = this; euler(T, 0, -fwd * k, 0, up * k); mul(q, a, q, CHEST, T, 0); this.hang(a, CHEST); this.hang(a + 1, a); const H = (a + 1) * 3;
    let dx = W[0] - p[H], dy = W[1] - p[H + 1], dz = W[2] - p[H + 2], L = hypot(dx, dy, dz); const r = clamp(L, abs(g.lu - g.lf) * 1.05 + 0.02, (g.lu + g.lf) * 0.9985); dx /= L; dy /= L; dz /= L;
    const x = (g.lu * g.lu - g.lf * g.lf + r * r) / (2 * r), h = sqrt(max(g.lu * g.lu - x * x, 0)), c = E[0] * dx + E[1] * dy + E[2] * dz; let u = E[0] - dx * c, v = E[1] - dy * c, w = E[2] - dz * c, m = 1 / (hypot(u, v, w) || 1); u *= m; v *= m; w *= m;
    const K = [dx * x + u * h, dy * x + v * h, dz * x + w * h], S = [dx * r - K[0], dy * r - K[1], dz * r - K[2]], n = [v * dz - w * dy, w * dx - u * dz, u * dy - v * dx];           // hinge: the elbow points to E, the forearm folds to the other side
    align(q, a + 2, g.u, g.n, K, n); align(q, a + 3, g.f, g.n, S, n); halfTwist(q, a + 1, q, a, q, a + 2, g.u);
    if (f < 0) { q.copyWithin((a + 4) * 4, (a + 3) * 4, (a + 4) * 4); q.copyWithin((a + 5) * 4, (a + 3) * 4, (a + 4) * 4); } else { q.set(F.subarray(f * 4, f * 4 + 4), (a + 5) * 4); halfTwist(q, a + 4, q, a + 3, q, a + 5, g.f, 0.62, true); }
    this.armPlaces(s);
  }
}
// O[o] = parent A[a] followed by the swing of B[b] and only a share of its twist about the axis d. only: nothing but the twist
function halfTwist(O, o, A, a, B, b, d, share = 0.5, only = false) {
  const x = A[a * 4], y = A[a * 4 + 1], z = A[a * 4 + 2]; T[28] = -x; T[29] = -y; T[30] = -z; T[31] = A[a * 4 + 3]; mul(T, 6, T, 7, B, b); if (T[27] < 0) for (let i = 24; i < 28; i++) T[i] = -T[i];
  const l = hypot(d[0], d[1], d[2]), t = (T[24] * d[0] + T[25] * d[1] + T[26] * d[2]) / l, w = T[27], ang = 2 * atan2(t, w);
  if (only) { axisAngle(T, 5, d[0], d[1], d[2], ang * share); mul(O, o, A, a, T, 5); return; }
  axisAngle(T, 5, d[0], d[1], d[2], ang * (share - 1)); mul(T, 4, T, 6, T, 5); mul(O, o, A, a, T, 4);
}

// ------------------------------------------------------------------ walking
// One foot over a whole double step, phase 0 = its heel strikes. While it stands it rolls over the heel and later over the ball; the place it was
// put down does not move. Angles: + = toes down.
const DUTY = v => clamp(0.665 - 0.040 * v, 0.585, 0.665);        // share of the double step during which a foot stands (0.61 at 1.35 m/s)
const SWING_PITCH = curve([[0, 1], [0.10, 1.10], [0.24, 0.86], [0.42, 0.40], [0.60, 0.06], [0.74, -0.12], [1, 0]]);     // share of the angle at toe-off
const SWING_LAND = curve([[0, 0], [0.55, 0], [0.74, 0.62], [0.90, 1.06], [1, 1]]);                                       // share of the angle at the next strike
const CLEAR = curve([[0, 0], [0.12, 0.066], [0.27, 0.086], [0.46, 0.048], [0.64, 0.035], [0.80, 0.040], [0.92, 0.025], [1, 0]]);   // how high the ball of the foot goes, metres; the end is added by the angle at the strike
const HEEL_UP = 0.26, ROLL = 4;                          // when the heel leaves the ground, and how the angle grows from there
const quintic = (w, v0, v1) => { const a = w * w * w; return a * (10 - 15 * w + 6 * w * w) + v0 * (w - 6 * a + 8 * a * w - 3 * a * w * w) + v1 * (-4 * a + 7 * a * w - 3 * a * w * w); };

export class Steps {
  // fig: Figure. path: { at(s, out) -> [x, z, yaw], length }. style: see STYLE. seed: a number that makes this person's steps differ a little
  constructor(fig, path, style = {}, seed = 1) {
    this.f = fig; this.path = path; this.c = { ...STYLE, ...style }; this.seed = seed; this.k = 0; this.a = [0, 0, 0]; this.b = [0, 0, 0];
    this.root = { x: 0, y: 0, z: 0, yaw: 0 }; this.knee = { L: 0, R: 0 }; this.F = new Float64Array(16); this.reset(0, 0);
  }
  // Stands at s with both feet together at time t.
  reset(s, t) {
    const c = this.c; this.k = 0; const foot = side => this.put(side, s, 0, 0); this.s = s;
    this.old = foot(-1); this.now = foot(1); this.next = null; this.t0 = t; this.tau = 1e9; this.v0 = this.v1 = 0; this.sp0 = this.sp1 = s; this.L0 = 0; this.L1 = 0; this.yl = this.yn = this.stand(this.now, this.old, 0); this.ym = this.yb = this.yl; this.speed = 0; this.moving = 0; this.last = null; return this;
  }
  // A footprint: side +1 left, -1 right, s: how far along the path. Everything about its place is fixed here, once.
  put(side, s, L, pace) {
    const c = this.c, k = this.k, [x, z, yaw] = this.path.at(s, this.a), w = side * c.width * (1 + 0.25 * (hash(this.seed, k) - 0.5)) + (this.path.shift?.(s) || 0), o = side * c.toeOut * RAD + (hash(this.seed, k + 0.5) - 0.5) * 3 * RAD, cy = cos(yaw), sy = sin(yaw);
    return { side, s, x: x + cy * w, z: z - sy * w, yaw: yaw + o, y: this.path.height ? this.path.height(x + cy * w, z - sy * w, s) : 0, L, pace };
  }
  // Height of the middle between the hips at the moment both feet stand, L metres apart. n: front foot, o: the one behind
  stand(n, o, L) {
    const f = this.f, c = this.c, q = min(L / 0.7, 1), th = this.strike(L) * RAD, r = this.push(L) * ((0.5 - HEEL_UP) / (DUTY(1.3) - HEEL_UP)) ** ROLL * RAD, up = f.half * sin(c.drop * 0.58 * q * RAD), [h, heel, ball] = f.foot.L;
    const a = this.legLong(c.kneeLand, c.lead * L - h * sin(th)), b = this.legLong(c.kneeLand + 6 * q, (1 - c.lead) * L - h * sin(r) - ball * (1 - cos(r)));
    return min(n.y + h * cos(th) + heel * sin(th) + a - up, o.y + h * cos(r) + ball * sin(r) + b + up) - c.crouch;
  }
  // How far a leg reaches down when its knee is bent by k degrees and the foot stands d metres before or behind the hip
  legLong(k, d) { const f = this.f, a = f.leg.L.lt, b = f.leg.L.lk, w = f.half - this.c.width; return sqrt(max(a * a + b * b + 2 * a * b * cos(k * RAD) - d * d - w * w, 0.04)); }
  strike(L) { return this.c.heel * smooth(L, 0.12, 0.75) * (this.c.flat || 1); }            // angle of the foot when the heel strikes
  push(L) { return this.c.push * (0.30 + 0.70 * smooth(L, 0.05, 0.70)); }                    // and at toe-off
  // Decides the next step: length and duration. want: speed asked for; room: metres to a halt, Infinity = none.
  plan(want, room) {
    const at = want > 0.05 && this.path.next?.(this.now.s); if (at) return at;              // stairs: every foot has its place
    const c = this.c, v = this.speed, dv = clamp(want - v, -0.55, 0.40); let u = max(v + dv, 0); if (want > 0.05 && u < 0.45) u = min(0.45 + 0.35 * want, want); if (want <= 0.05) u = min(u, v * 0.55);
    // walk ratio: long steps go with a quick cadence (step length / steps per minute is about the same at every speed)
    let step = clamp(sqrt(max(u, 0) * 60 * c.ratio) * (1 + 0.035 * (hash(this.seed, this.k + 0.25) - 0.5)), 0, c.longest), tau = u > 0.05 ? step / u : 0.55;
    if (v < 0.1) { step *= 0.62; tau = max(tau * 1.05, 0.62); }                             // the first step is short
    const front = this.now.s, left = room - (front - this.sp1);                              // how far the front foot is from where he wants to stand
    if (left < step * 2.6 && Number.isFinite(room)) { const n = max(1, Math.round(left / max(step, 0.3))); step = clamp(left / n, 0, step * 1.15); if (left < 0.05) step = 0; tau = clamp(tau * (0.9 + 0.3 * (1 - step / 0.6)), 0.5, 0.8); }
    if (want <= 0.05 && v < 0.5) step = 0;
    return [step, tau];
  }
  begin(want, room) {                                      // the foot in the air has just landed (or he stands and wants to go)
    const c = this.c, [L, tau] = this.plan(want, room), still = L < 0.02 && abs(this.now.s - this.old.s) < 0.02;
    this.k++; if (still) { this.next = null; this.tau = 0.4; this.v0 = this.v1 = 0; this.sp0 = this.sp1; this.speed = 0; this.moving = 0; return; }
    const was = this.now, n = this.put(-was.side, was.s + L, L, tau); this.next = n; this.tau = tau; this.sp0 = this.sp1; this.v0 = this.v1; this.sp1 = n.s - c.lead * L;
    const v = (this.sp1 - this.sp0) / tau, len = L; this.speed = L < 0.02 ? 0 : L / tau; this.v1 = L < 0.02 ? 0 : 0.5 * (v + this.speed); this.L0 = this.L1; this.L1 = len; this.duty = DUTY(this.speed) + (this.L0 < 0.05 ? 0.06 : 0);
    this.yl = this.yn; this.yn = this.stand(n, was, len); this.yb = this.ym; this.moving = 1;
    const f = this.f, d = this.pelvis(0.56) - was.s, w = c.sway; this.ym = min(was.y + f.ankle + this.legLong(c.kneeMid, hypot(d, w)) - f.half * sin(c.drop * 0.7 * min(len / 0.7, 1) * RAD) - c.crouch, max(this.yl, this.yn) + 0.075);
  }
  pelvis(u) { const T0 = this.tau, a = this.sp0, b = this.sp1, u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * T0 * this.v0 + (3 * u2 - 2 * u3) * b + (u3 - u2) * T0 * this.v1 + 0.011 * this.speed / 1.3 * sin(TAU * (u - 0.08)) * min(this.L0, this.L1) / 0.7; }
  hips(u) {                                                // height of the hips: lowest a little after the heel strikes, highest over the standing leg
    const a = 0.10, m = 0.55, mix = (p, q, t) => p + (q - p) * (0.5 - 0.5 * cos(PI * t)); return u < a ? mix(this.yb, this.yl, (u + 1 - m) / (1 - m + a)) : u < m ? mix(this.yl, this.ym, (u - a) / (m - a)) : mix(this.ym, this.yn, (u - m) / (1 + a - m));
  }
  // Ankle, angle of foot and toes for the foot of print P (to the next print N while it swings). ph: phase of its double step. out: x, y, z, pitch, toes, yaw
  ankle(P, N, ph, L, LN, out) {
    const f = this.f, c = this.c, [h, heel, ball] = f.foot[P.side > 0 ? 'L' : 'R'], D = this.duty, off = this.push(L), roll = p => p < HEEL_UP ? 0 : off * ((p - HEEL_UP) / (D - HEEL_UP)) ** ROLL;
    const stands = ph < D || !N, over = (Q, o, a, e) => { const y = Q.yaw, r = a * RAD; e[1] = Q.y + h * cos(r) - o * sin(r); const b = h * sin(r) + o * (cos(r) - 1), d = o * 0 + b; e[0] = Q.x + sin(y) * d; e[2] = Q.z + cos(y) * d; };      // o: heel (+) or ball (-) as seen from the ankle
    if (stands) {
      const th = P.L > 0 ? this.strike(P.L) : 0, land = 0.10; let a = ph < land ? -th * (1 - ph / land) ** 1.4 : ph < HEEL_UP || !this.next ? 0 : roll(ph);
      over(P, a < 0 ? heel : -ball, a, out); out[3] = a; out[4] = a > 0 ? max(0, a - 34) * 0.75 : a - (th > 0 ? 9 * (1 - smooth(ph / land)) : 0); out[5] = P.yaw; return out;
    }
    const w = (ph - D) / (1 - D), th = this.strike(LN), a = off * SWING_PITCH(w) - th * SWING_LAND(w), A = OA, B = OB; over(P, -ball, off, A); over(N, heel, -th, B);
    const d = hypot(B[0] - A[0], B[2] - A[2]), T1 = (1 - D) * 2 * this.tau, v0 = d > 0.05 ? min((ball * sin(off * RAD) + h * cos(off * RAD)) * (ROLL * off * RAD / (D - HEEL_UP)) / (2 * this.tau) * T1 / d, 1.2) * 0.35 : 0, q = quintic(w, v0, 0.32), k = min(d / 1.2, 1), r = a * RAD, wide = P.side * 0.012 * sin(PI * w), y = lerp(P.yaw, P.yaw + wrap(N.yaw - P.yaw), smooth(w, 0.05, 0.8));
    out[0] = lerp(A[0], B[0], q) + cos(y) * wide; out[2] = lerp(A[2], B[2], q) - sin(y) * wide; const up = N.y - P.y, lift = max(0, up) * 1.15 + max(0, -up) * 0.1, land = (heel + ball) * sin(th * RAD) * smooth(w, 0.55, 1);
    out[1] = lerp(P.y, N.y, up > 0 ? smooth(w, 0.05, 0.62) : smooth(w, 0.45, 1)) + (CLEAR(w) * (0.45 + 0.55 * k) * c.lift + land * 1) + h * cos(r) + ball * sin(r) + lift * 0.3 * sin(PI * w);
    out[3] = a; out[4] = a - 9 * smooth(w, 0.15, 0.5) - lerp(min(off, 34 + 0.25 * max(0, off - 34)), 0, smooth(w, 0, 0.3)); out[5] = y; return out;
  }
  // The leg is too short for the place of the hips: a foot that stands lifts its heel a little more, rolling over the ball.
  stretch(s, P, A) {
    const f = this.f, l = LEG[s], g = f.leg[s], [h, , ball] = f.foot[s]; f.hang(l, PELVIS); const x = f.p[l * 3], y = f.p[l * 3 + 1], z = f.p[l * 3 + 2], most = sqrt(g.lt * g.lt + g.lk * g.lk + 2 * g.lt * g.lk * cos(3.5 * RAD)), yaw = A[5] - this.root.yaw;
    for (let i = 0; i < 5; i++) {
      const dx = A[0] - x, dy = A[1] - y, dz = A[2] - z, L = hypot(dx, dy, dz), e = L - most; if (e < 1e-5) return; const r = A[3] * RAD, b = h * cos(r) + ball * sin(r), c = ball * cos(r) - h * sin(r), slope = (dy * c + (dx * sin(yaw) + dz * cos(yaw)) * b) / L; if (slope > -0.01) return;      // how fast the leg gets shorter as the heel goes up
      const d = min(-e / slope, 0.2), q = r + d, o = x => h * sin(x) + ball * (1 - cos(x)), k = o(q) - o(r); A[0] += sin(yaw) * k; A[2] += cos(yaw) * k; A[1] = P.y + h * cos(q) + ball * sin(q); A[3] = q / RAD; if (A[4] < A[3] - 34) A[4] = max(0, A[3] - 34) * 0.75;
    }
  }
  // Advances to time t. ask(steps, time) -> [speed, room]: called whenever a foot lands. go() also fills in the pose.
  go(t, ask) { this.advance(t, ask); this.pose(t); }
  advance(t, ask) {
    for (let i = 0; i < 4000 && t >= this.t0 + this.tau; i++) { const T1 = this.t0 + this.tau; if (this.next) { this.last = { ...this.next, t: T1 }; this.old = this.now; this.now = this.next; } this.t0 = T1; this.begin(...ask(this, T1)); }
    if (this.tau > 1e8) { this.t0 = t; this.begin(...ask(this, t)); }
  }
  pose(t) {
    const f = this.f, c = this.c, st = !this.next, u = st ? 0.5 : clamp((t - this.t0) / this.tau, 0, 1), side = this.now.side, sp = st ? this.sp1 : this.pelvis(u), vk = this.speed / 1.3, go = st ? 0 : min(this.L1, max(this.L0, 0.2)) / 0.70, R = this.root;
    const [x, z, yaw] = this.path.at(sp, this.a), sh = this.path.shift?.(sp) || 0; this.at = sp; const dir = this.path.at(sp + 0.22, this.b)[2]; R.yaw = yaw + 0.6 * wrap(dir - yaw); R.x = x + cos(yaw) * sh; R.z = z - sin(yaw) * sh; R.y = 0;
    const cy = cos(R.yaw), sy = sin(R.yaw), local = (a, b, o) => { const p = a - R.x, q = b - R.z; o[0] = cy * p - sy * q; o[2] = sy * p + cy * q; }, q = PI * u;
    // pelvis: goes over the standing foot, drops a little on the side of the leg in the air, turns with the leg in front
    const sway = side * c.sway * sin(q) * min(1, go * 1.2), hipY = this.hips(st ? 0.6 : u), idle = 1 - min(1, go * 1.6), br = sin(t * 1.6 + this.seed) * idle, sw = sin(t * 0.55 + this.seed * 2.1) * idle;
    const turnP = -side * c.twist * cos(q) * go, tiltP = side * c.drop * sin(q + 0.62) * go, turnT = side * c.counter * cos(q - 0.16) * go, bob = cos(2 * (q - 0.35)) * go, lean = c.lean + c.leanGo * vk * go;
    f.trunk(sway + sw * 0.014, hipY, 0, [turnP, c.pelvis + 1.2 * bob, tiltP + sw * 1.2], [turnT + c.chestTurn, lean + 1.0 * bob + br * 0.5, -side * c.sideLean * sin(q) * go - sw * 0.8], [c.look[0] + turnT * 0.18, c.look[1] + lean * 0.35 - 0.9 * bob, c.look[2] - side * 0.5 * sin(q) * go]);
    // legs
    const D2 = this.duty || 0.62, A = this.A ||= new Float64Array(6), F = this.F;
    for (const [P, N, ph, L, LN] of st ? [[this.now, null, 0.2, 0, 0], [this.old, null, 0.2, 0, 0]] : [[this.now, null, u / 2, this.L1, 0], [this.old, this.next, 0.5 + u / 2, this.L0, this.L1]]) {
      const s = P.side > 0 ? 'L' : 'R', o = f.foot[s][3] || 0; this.ankle(P, N, ph, P === this.old ? this.now.L : this.L1, LN, A); let w = A[1]; local(A[0], A[2], A); A[1] = w; const y = (A[5] - R.yaw) / RAD;
      if (ph > 0.12 && (ph < D2 || !N)) this.stretch(s, P, A);
      euler(T, 0, y, A[3], 0); euler(T, 1, -o / RAD, 0, 0); mul(F, 0, T, 0, T, 1); euler(T, 0, y, A[4], 0); mul(F, 1, T, 0, T, 1);
      this.knee[s] = f.legTo(s, A[0], A[1], A[2], y * RAD * 0.55 + P.side * c.kneeOut * RAD, F, 0, 1);
    }
    this.u = u; this.side = side; this.amount = go;
    // arms: against the leg of their own side, hands a little late
    if (!c.hold) for (const [s, k] of SIDES) {
      const e = side * k, g = -e * cos(q - 0.10), g2 = -e * cos(q - 0.42), A2 = c.swing * vk ** 0.8 * go * (k > 0 ? 1 : c.uneven);
      f.armBy(s, c.armBias + A2 * g + br * 0.6, c.armOut + 1.5 * sin(q) * go, c.armRoll, c.elbow + (c.elbowGo * vk * go) * (0.5 + 0.5 * g2), 2.5 * g * go, br * 0.4, 4 * g2 * go);
    } else for (const [s, k] of SIDES) { const e = side * k, g = -e * cos(q - 0.10), h = c.hold[s] || c.hold; f.armBy(s, h[0] + h[4] * g * go + br * 0.4, h[1], h[2], h[3], 2.0 * g * go + (h[5] || 0), (h[6] || 0) + br * 0.4 + 0.7 * bob, 0); }
  }
}
const OA = [0, 0, 0], OB = [0, 0, 0], SIDES = [['L', 1], ['R', -1]];
// Angles in degrees, lengths in metres, for an even walk at 1.3 m/s; most of them grow with the speed by themselves.
export const STYLE = {
  ratio: 0.0065, longest: 0.86, width: 0.045, toeOut: 7, heel: 19, push: 61, lift: 1, lead: 0.45, kneeLand: 5, kneeMid: 10, crouch: 0, kneeOut: 2,
  sway: 0.020, twist: 5, drop: 4.2, counter: 5.5, pelvis: 2, lean: 2, leanGo: 1.5, sideLean: 1.3, chestTurn: 0, look: [0, 2, 0],
  swing: 18, uneven: 0.92, armBias: -3, armOut: 0, armRoll: 0, elbow: 4, elbowGo: 17, hold: null,
};

// ------------------------------------------------------------------ hanging cloth
// A skirt (bathrobe, towel) hangs from the pelvis on rows of helper bones. Legs push it outwards at once, it comes back late: lower rows later than upper ones.
export class Skirt {
  constructor(fig) {
    const { first, rows, cols, r } = fig.skirt, R = fig.rest; Object.assign(this, { f: fig, first, rows, cols, r }); const n = rows * cols; this.x = new Float64Array(n * 2); this.fresh = true; this.c = new Float64Array(rows * 4);
    this.u = Array.from({ length: cols }, (_, k) => [sin(k / cols * TAU), cos(k / cols * TAU)]); this.top = (R[LEG.L * 3 + 1] + R[LEG.R * 3 + 1]) / 2 + 0.10;
    const q0 = new Float64Array(fig.q.length), p0 = new Float64Array(R); for (let i = 0; i < fig.n; i++) q0[i * 4 + 3] = 1; this.axes(p0, 0); this.d = new Float64Array(n * 2);       // d: from the rounded outline of the legs to the cloth, at rest
    for (let j = 0; j < rows; j++) for (let k = 0; k < cols; k++) { const o = this.outline(j, this.u[k]), i = j * cols + k; this.d[i * 2] = R[(first + i) * 3] - o[0]; this.d[i * 2 + 1] = R[(first + i) * 3 + 2] - o[1]; }
    this.rest0 = Array.from({ length: n }, (_, i) => [R[(first + i) * 3], R[(first + i) * 3 + 2]]);
  }
  // Where the axes of both legs are at the height of each row
  axes(P, down) {
    const R = this.f.rest, c = this.c; for (let j = 0; j < this.rows; j++) { const y = R[(this.first + j * this.cols) * 3 + 1] + down; for (const [m, l] of [[0, LEG.L], [2, LEG.R]]) { const K = (l + 2) * 3, up = y > P[K + 1], a = up ? l * 3 : K, b = up ? K : K + 3, t = clamp((P[a + 1] - y) / max(P[a + 1] - P[b + 1], 0.05), 0, 1.15); c[j * 4 + m] = lerp(P[a], P[b], t); c[j * 4 + m + 1] = lerp(P[a + 2], P[b + 2], t); } }
  }
  // Point of the outline around both legs where it faces the direction u; between the legs it runs straight.
  outline(j, u, o = V2) { const c = this.c, i = j * 4, r = this.r[j], a = c[i] * u[0] + c[i + 1] * u[1], b = c[i + 2] * u[0] + c[i + 3] * u[1], w = 1 / (1 + exp(clamp((b - a) * 45, -30, 30))); o[0] = c[i] * w + c[i + 2] * (1 - w) + u[0] * r; o[1] = c[i + 1] * w + c[i + 3] * (1 - w) + u[1] * r; o[2] = max(a, b) + r; return o; }
  update(dt) {
    const f = this.f, { q, p, rest: R } = f, { rows, cols, first, x, u } = this, down = p[1] - R[1], yaw = atan2(2 * (q[1] * q[3] + q[0] * q[2]), 1 - 2 * (q[1] * q[1] + q[0] * q[0])) * 0.6, c = cos(yaw), s = sin(yaw); this.axes(p, down);
    for (let j = 0; j < rows; j++) {
      const back = 1 - exp(-dt / (0.085 + 0.045 * j)), out = 1 - exp(-dt / 0.020), side = 1 - exp(-dt / 0.028);
      for (let k = 0; k < cols; k++) {
        const i = j * cols + k, b = (first + i) * 3, e = u[k], o = this.outline(j, e), dx = this.d[i * 2], dz = this.d[i * 2 + 1], tx = o[0] + c * dx + s * dz, tz = o[1] - s * dx + c * dz; let X = x[i * 2], Z = x[i * 2 + 1];
        if (this.fresh) { X = tx; Z = tz; } else { const ex = tx - X, ez = tz - Z, n = ex * e[0] + ez * e[1], t = ex * e[1] - ez * e[0], g = n * (n > 0 ? out : back), h = t * side; X += e[0] * g + e[1] * h; Z += e[1] * g - e[0] * h; const inside = o[2] + 0.014 - X * e[0] - Z * e[1]; if (inside > 0) { X += e[0] * inside; Z += e[1] * inside; } }
        x[i * 2] = X; x[i * 2 + 1] = Z;
      }
      // a knee pushes a round bulge, not a corner: neighbours share a part of it
      for (let k = 0; k < cols; k++) {
        const i = j * cols + k, l = j * cols + (k + 1) % cols, m = j * cols + (k + cols - 1) % cols, b = (first + i) * 3, e = u[k], w = 0.16; let X = 0, Z = 0;
        for (const [q, g] of [[i, 1 - 2 * w], [l, w], [m, w]]) { const o = this.rest0[q]; X += g * (x[q * 2] - o[0] * c - o[1] * s); Z += g * (x[q * 2 + 1] + o[0] * s - o[1] * c); }
        const o = this.rest0[i]; X += o[0] * c + o[1] * s; Z += -o[0] * s + o[1] * c; const inside = this.outline(j, e)[2] + 0.010 - X * e[0] - Z * e[1]; if (inside > 0) { X += e[0] * inside; Z += e[1] * inside; }
        p[b] = X; p[b + 2] = Z;
      }
    }
    // heights and turns: the cloth keeps its length, so it rises where it is pushed out
    for (let j = 0; j < rows; j++) for (let k = 0; k < cols; k++) {
      const i = j * cols + k, b = (first + i) * 3, a = b - cols * 3, top = j === 0, x0 = top ? R[b] : R[a], y0 = top ? this.top : R[a + 1], z0 = top ? R[b + 2] : R[a + 2], X0 = top ? c * (R[b] - R[0]) + s * (R[b + 2] - R[2]) + p[0] : p[a], Y0 = top ? this.top + down : p[a + 1], Z0 = top ? -s * (R[b] - R[0]) + c * (R[b + 2] - R[2]) + p[2] : p[a + 2];
      const ex = R[b] - x0, ey = R[b + 1] - y0, ez = R[b + 2] - z0, len = hypot(ex, ey, ez), fx = p[b] - X0, fz = p[b + 2] - Z0, fl = min(hypot(fx, fz), len * 0.9), fy = -sqrt(len * len - fl * fl); p[b + 1] = Y0 + fy;
      const L = b + ((k + 1) % cols - k) * 3, M = b + ((k + cols - 1) % cols - k) * 3, ax = R[L] - R[M], az = R[L + 2] - R[M + 2], bx = p[L] - p[M], bz = p[L + 2] - p[M + 2], turnY = atan2(bx * az - bz * ax, ax * bx + az * bz);
      arc(T, 0, ex, ey, ez, fx, fy, fz); axisAngle(T, 1, 0, 1, 0, clamp(turnY, -0.9, 0.9)); mul(q, first + i, T, 0, T, 1);
    }
    this.fresh = false;
  }
}
const V2 = [0, 0, 0];
function arc(Q, i, ax, ay, az, bx, by, bz) {              // shortest turn from direction a to direction b
  const a = 1 / hypot(ax, ay, az), b = 1 / hypot(bx, by, bz); ax *= a; ay *= a; az *= a; bx *= b; by *= b; bz *= b; let x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx, w = 1 + ax * bx + ay * by + az * bz; const l = 1 / hypot(x, y, z, w); i *= 4; Q[i] = x * l; Q[i + 1] = y * l; Q[i + 2] = z * l; Q[i + 3] = w * l;
}
// The lower edge of a towel over the shoulders follows the chest a little late.
export class Hem {
  constructor(fig) { this.f = fig; this.i = fig.hem; this.q = new Float64Array([0, 0, 0, 1]); this.p = [0, 0, 0]; this.fresh = true; }
  update(dt) { const f = this.f, i = this.i, k = this.fresh ? 1 : 1 - exp(-dt / 0.11), m = this.fresh ? 1 : 1 - exp(-dt / 0.05); f.hang(i, CHEST); slerp(this.q, 0, this.q, 0, f.q, CHEST, k); f.q.set(this.q, i * 4); for (let j = 0; j < 3; j++) { this.p[j] += (f.p[i * 3 + j] - this.p[j]) * m; f.p[i * 3 + j] = this.p[j]; } this.fresh = false; }
}

// ------------------------------------------------------------------ routes
// Smooth closed curve through points [x, z] (Catmull-Rom, centripetal), measured in metres.
export class Path {
  constructor(way, step = 0.05) {
    const n = way.length, X = [], Z = [], S = [0]; this.mark = [];
    for (let i = 0; i < n; i++) {
      const [a, b, c, d] = [-1, 0, 1, 2].map(k => way[(i + k + n) % n]), l = (p, q) => max(sqrt(hypot(q[0] - p[0], q[1] - p[1])), 1e-3), t1 = l(a, b), t2 = l(b, c), t3 = l(c, d), m = hypot(c[0] - b[0], c[1] - b[1]), k = max(2, Math.ceil(m / step)), T = [0, 1].map(j => [(b[j] - a[j]) / t1 - (c[j] - a[j]) / (t1 + t2) + (c[j] - b[j]) / t2, (c[j] - b[j]) / t2 - (d[j] - b[j]) / (t2 + t3) + (d[j] - c[j]) / t3].map(v => v * t2));
      this.mark.push(X.length); for (let j = 0; j < k; j++) { const u = j / k, u2 = u * u, u3 = u2 * u, h = [2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, 3 * u2 - 2 * u3, u3 - u2]; X.push(h[0] * b[0] + h[1] * T[0][0] + h[2] * c[0] + h[3] * T[0][1]); Z.push(h[0] * b[1] + h[1] * T[1][0] + h[2] * c[1] + h[3] * T[1][1]); }
    }
    X.push(X[0]); Z.push(Z[0]); for (let i = 1; i < X.length; i++) S.push(S[i - 1] + hypot(X[i] - X[i - 1], Z[i] - Z[i - 1])); this.X = Float64Array.from(X); this.Z = Float64Array.from(Z); this.S = Float64Array.from(S); this.length = S[S.length - 1]; this.mark = this.mark.map(i => S[i]); this.last = 0;
  }
  at(s, o) {                                              // -> [x, z, direction (0 = +z, a quarter turn = +x)]
    const { S, X, Z } = this, n = S.length - 1; s -= floor(s / this.length) * this.length; let i = this.last; if (S[i] > s || S[i + 1] < s) { let a = 0, b = n; while (b - a > 1) { const m = (a + b) >> 1; if (S[m] > s) b = m; else a = m; } this.last = i = a; }
    const t = (s - S[i]) / max(S[i + 1] - S[i], 1e-9), p = i > 0 ? i - 1 : n - 1, q = i + 2 > n ? 1 : i + 2; o[0] = X[i] + (X[i + 1] - X[i]) * t; o[1] = Z[i] + (Z[i + 1] - Z[i]) * t;
    const ax = X[i + 1] - X[p], az = Z[i + 1] - Z[p], bx = X[q] - X[i], bz = Z[q] - Z[i]; o[2] = atan2(ax + (bx - ax) * t, az + (bz - az) * t); return o;
  }
}
// A straight path for tests.
export const straight = { at: (s, o) => { o[0] = 0; o[1] = s; o[2] = 0; return o; }, length: 1e9 };
