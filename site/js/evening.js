// Nightfall. The clock of the courtyard on the evening of 22 December: 15:09, when the visitor filmed it by day, sunset at 15:52, the first
// lamps at 16:00, 16:19, when the shadows hung in the steam (the look of this page), and night at 17:30.
//
//   evening.set(975)   evening.play()   evening.stop()   evening.on(fn)      clock: minutes after midnight, 979 = 16:19
//   on(fn): fn(evening) is called whenever the clock was set, about 15 times a second while it runs, and when the light for other hours has arrived.
//   play() (key N): night falls, from 16:20 with every lamp lit to a black sky at 17:15, in 32 seconds. set(): any time; the slider begins at 16:19.
//   Daylight and the lights coming on (15:09 to 16:19) are still here for set(), begin() and ?time=15:40, but nothing in the page starts there.
//   For films: await evening.load(), evening.begin(909, 75), then one frame(dt) after the other. It knows no other time than the page's own.
//   Several places in a row: go there, evening.begin(from, seconds, until), frames until evening.playing is false, next place. The clouds
//   depend on the clock alone, so one take goes on where the last one ended. until may be as late as 1050 (17:30).
//
// One table, KEYS, says what the sky looks like and how a camera would see it at each time, ON says what is switched on when. Everything else
// follows: the light that the sky sends down (summed up from its colours), the mix of the baked light (light_layers.js), the floodlights, lamps,
// windows, pools and the steam. All numbers are in the units of the picture of 16:19, already multiplied by `cam`: by day a camera
// closes its aperture, so a lamp that burns at 15:09 counts for a tenth. At 16:19 every factor is 1 and nothing is touched.
import * as THREE from 'three';
import { SKY, SKY_UNIFORMS, WINDOW_GLOW, GLOW, LAMP_MAX } from './surfaces.js';
import { SPOT_N } from './lighting.js';
import { localLights } from './local_lights.js';
import { VIEWS } from './scene_data.js';

export const DAY = 909, REFERENCE = 979, NIGHT = 1050;
export const hhmm = c => `${Math.floor(c / 60 + 1e-6)}:${String(Math.floor(c % 60 + 1e-6)).padStart(2, '0')}`;

// ------------------------------------------------------------------ the table
// t: clock   sun: its height and compass direction in degrees   cam: aperture   ev: how bright the finished picture is, in stops
// room: light in the halls behind the windows, day: how much daylight there is (0 from 16:16 on)   the rest: see SKY in surfaces.js
const KEYS = [
  { t: 909, sun: [5.3, 227], cam: 0.10, ev: 2.17, room: 0.30, low: [1.14, 1.08, 1.09], top: [0.440, 0.450, 0.530], side: 0, rim: 0.95, puff: [0.40, 0.34, 0.86, 0.86], vary: [0.92, 0.89, 0.84], blur: 2, calm: 0.85, city: [0, 0, 0],
    amount: 0.75, gap: 0.14, torn: 1.3, soft: 0.22, reach: 1.8, steep: 2.0, glow: [1.45, 1.30, 1.10], haze: [1.0, 0.94, 0.92], lit: [0.42, 0.36, 0.27], rose: [0.20, 0.18, 0.17] },
  { t: 940, sun: [1.4, 232], cam: 0.17, ev: 1.80, room: 0.34, low: [0.65, 0.605, 0.64], top: [0.285, 0.292, 0.360], side: 0, rim: 0.60, puff: [0.55, 0.50, 1.0, 1.10], vary: [1.02, 0.97, 0.90], blur: 1.6, calm: 0.9, city: [0, 0, 0],
    amount: 0.9, gap: 0.18, torn: 1.25, soft: 0.16, reach: 2.1, steep: 2.6, glow: [1.60, 1.12, 0.60], haze: [0.62, 0.58, 0.57], lit: [0.72, 0.47, 0.22], rose: [0.24, 0.18, 0.17] },
  { t: 952, sun: [-0.2, 234.5], cam: 0.25, ev: 1.25, room: 0.45, low: [0.278, 0.258, 0.340], top: [0.142, 0.164, 0.253], side: 0.1, rim: 0.20, puff: [0.75, 0.65, 0.90, 1.0], vary: [1.18, 1.08, 0.98], blur: 1, calm: 0.9, city: [0.002, 0.0016, 0.001],
    amount: 1, gap: 0.24, torn: 1.2, soft: 0.10, reach: 2.1, steep: 3.4, glow: [2.05, 0.90, 0.20], haze: [0.47, 0.40, 0.40], lit: [1.50, 0.56, 0.155], rose: [0.50, 0.20, 0.18] },
  { t: 960, sun: [-1.4, 236], cam: 0.33, ev: 0.66, room: 0.70, low: [0.148, 0.175, 0.285], top: [0.073, 0.113, 0.237], side: 0.25, rim: 0.28, puff: [0.80, 0.75, 0.85, 1.1], vary: [1.32, 1.18, 1.04], blur: 1.3, calm: 0.75, city: [0.008, 0.007, 0.006], spread: 5.5,
    amount: 1, gap: 0.24, torn: 1.2, soft: 0.10, reach: 2.6, steep: 5.0, glow: [1.15, 0.36, 0.10], haze: [0.200, 0.186, 0.250], lit: [0.53, 0.184, 0.096], rose: [0.176, 0.080, 0.112] },
  { t: 965, sun: [-2.1, 236.7], cam: 0.45, ev: 0.27, room: 0.88, low: [0.0857, 0.146, 0.323], top: [0.0383, 0.0869, 0.244], side: 0.75, rim: 0.34, puff: [0.85, 0.82, 0.85, 1.15], vary: [1.48, 1.30, 1.12], blur: 1.6, calm: 0.52, city: [0.016, 0.014, 0.0115], spread: 5.5,
    amount: 0.8, gap: 0.20, torn: 1.1, soft: 0.11, reach: 2.8, steep: 5.5, glow: [0.44, 0.17, 0.11], haze: [0.088, 0.120, 0.240], lit: [0.155, 0.077, 0.082], rose: [0.055, 0.040, 0.082] },
  { t: 972, sun: [-3.1, 238], cam: 0.72, ev: 0.08, room: 1, low: [0.0354, 0.0874, 0.254], top: [0.0157, 0.0491, 0.179], side: 2.9, rim: 0.38, puff: [0.88, 0.84, 0.85, 1.22], vary: [1.65, 1.46, 1.24], blur: 1.75, calm: 0.30, city: [0.0245, 0.0212, 0.0172], spread: 5.5,
    amount: 0.35, gap: 0.15, torn: 1, soft: 0.12, reach: 3, steep: 6, glow: [0.105, 0.097, 0.170], haze: [0.035, 0.080, 0.245], lit: [0.024, 0.024, 0.044], rose: [0.009, 0.015, 0.037] },
  { t: 979, sun: [-4.1, 239], cam: 1, ev: 0, room: 1, ...SKY },
  { t: 990, sun: [-5.7, 241], cam: 1, ev: -0.12, room: 1, low: [0.0068, 0.0094, 0.0288], top: [0.0032, 0.0052, 0.0196], side: 9, rim: 0.40, puff: [0.88, 0.85, 0.85, 1.25], vary: [1.58, 1.42, 1.22], blur: 1.8, calm: 0.26, city: [0.030, 0.0240, 0.0160], spread: 5.3 },
  { t: 1005, sun: [-7.9, 244], cam: 1, ev: -0.25, room: 1, low: [0.0093, 0.0133, 0.0322], top: [0.0048, 0.0076, 0.0219], side: 3, rim: 0.40, puff: [0.70, 0.80, 0.85, 1.2], vary: [1.30, 1.22, 1.12], blur: 2.2, calm: 0.50, city: [0.037, 0.0260, 0.0155], spread: 5.0 },
  { t: 1020, sun: [-10.2, 247], cam: 1, ev: -0.32, room: 1, low: [0.0118, 0.0143, 0.0260], top: [0.0062, 0.0087, 0.0183], side: 1, rim: 0.42, puff: [0.65, 0.75, 0.85, 1.15], vary: [1.18, 1.14, 1.10], blur: 2, calm: 0.70, city: [0.043, 0.0290, 0.0165], spread: 4.6 },
  { t: 1050, sun: [-15, 252], cam: 1, ev: -0.36, room: 1, low: [0.0139, 0.0154, 0.0234], top: [0.0075, 0.0097, 0.0169], side: 0.4, rim: 0.42, puff: [0.60, 0.70, 0.90, 1.1], vary: [1.12, 1.10, 1.10], blur: 2, calm: 0.85, city: [0.049, 0.0325, 0.0180], spread: 4.3 },
];
// What is switched on when: [first, last] or one moment. The small lamps on the terrace of the leisure pool and those under the gates
// burn by day already: they do in his pictures of 15:09.
const ON = {
  house: [956, 959], lamps: [960, 960.12], fairy: 964.2, pools: 965.3, gates: 966.2,        // the lamps of the row hang on one switch: a ripple of a quarter second
  floods: { wing_l: 967.2, roof_l: 968.4, fence: 969.6, roof_r: 970.8, wing_r: 972, leda: 973.4 }, warm: 3.1,        // warm: minutes from the strike of the arc to full light
};
// Light of the sky on level ground that is in the baked light of 16:19 (build/bake/light.py), and what the pools send back by day compared with the glow of their lamps.
const BAKED = [0.0280, 0.1196, 0.4659], POOL_DAY = [0.65, 0.95, 0.95];
// By day, all from his pictures of 15:09: the colours of the materials in surfaces.js are matched to the evening, here are their colours in daylight
// (the same numbers as `c` there, not factors, so the evening may be retouched without changing the day). Yellow walls as bright as in his frames
// from the thermal pool, stone a neutral grey. The water sends back much of the daylight, and far less steam is seen.
const COLOUR_DAY = [[/:plaster_yellow$/, [1.50, 1.33, 1.03]], [/^(walls|ground):stone_light$/, [1.40, 1.69, 2.03]], [/:stone_grey$/, [0.60, 0.65, 0.62]], [/:granite$/, [1.26, 1.24, 1.19]], [/:copper_dark$/, [0.90, 1.11, 1.32]]];
const WATER_DAY = [0.70, 1.20, 0.99], STEAM_DAY = 0.45;
// How much each floodlight adds to the light that hangs about in the courtyard: walls all around, the wall behind Venus, what comes back from the ground.
const SHARE = { ring: { wing_l: 0.25, wing_r: 0.25, roof_l: 0.2, roof_r: 0.2, fence: 0.05, leda: 0.05 }, apse: { roof_l: 0.8, roof_r: 0.2 }, floods: { roof_l: 0.35, roof_r: 0.25, wing_l: 0.15, wing_r: 0.15, fence: 0.05, leda: 0.05 } };
// Night falls (play, key N): from EVE to DARK in EVENING seconds. The sky loses most of its light in the first ten minutes, so the clock begins slowly (EASE).
const EVE = 980, DARK = 1035, EVENING = 32, EASE = 1.8;
// The time-lapse of the hour before, for films (begin): [seconds, clock]. Slow where something happens. The lights come on from SHOW: 42 seconds for the dusk and the house (6 s),
// the lamps (one beat, then 3 s), fairy lights, pools and gates (4 s), the six floodlights (24 s), each with its own moment, and a rest (5 s). The last
// floodlight is the one behind Leda: shortly before it strikes (FINALE) the page takes the visitor round to the far side, where her shadow rises in the steam (ui.js).
const HURRY = 7;                                   // clouds move this many times faster meanwhile, and slow down over the last 9 seconds
const SHOW = 950, FINALE = ON.floods.leda - 0.45, PATH = [[0, 909], [1.2, 909.8], [15, 943], [20.6, 950], [22.8, 954], [25, 957.5], [26.8, 959.8], [27.6, 960.2], [30, 964], [33.6, 967], [57.6, 976.6], [62.6, 979]];

// ------------------------------------------------------------------ small tools
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); }, mix = (a, b, t) => a + (b - a) * t;
const fade = (a, b, t) => t <= 0 ? a : t >= 1 ? b : Math.exp(mix(Math.log(a + 1e-4), Math.log(b + 1e-4), t)) - 1e-4;      // brightness changes by factors, not by steps
const blend = (a, b, t, f) => typeof a === 'number' ? f(a, b, t) : a.map((v, i) => f(v, b[i], t));
// A curve through points that never turns back (Fritsch and Carlson).
function curve(P) {
  const n = P.length, d = P.slice(1).map((p, i) => (p[1] - P[i][1]) / (p[0] - P[i][0])), m = P.map((_, i) => i === 0 ? d[0] : i === n - 1 ? 0 : d[i - 1] * d[i] <= 0 ? 0 : 2 / (1 / d[i - 1] + 1 / d[i]));
  return x => { if (x <= P[0][0]) return P[0][1]; if (x >= P[n - 1][0]) return P[n - 1][1]; let i = 0; while (x > P[i + 1][0]) i++; const h = P[i + 1][0] - P[i][0], t = (x - P[i][0]) / h, a = t * t, b = a * t;
    return (2 * b - 3 * a + 1) * P[i][1] + (b - 2 * a + t) * h * m[i] + (3 * a - 2 * b) * P[i + 1][1] + (b - a) * h * m[i + 1]; };
}
const LENGTH = PATH[PATH.length - 1][0], LATE = 25, path = curve(PATH), pace = s => s <= LENGTH ? path(s) : REFERENCE + (s - LENGTH) / LATE * (NIGHT - REFERENCE);      // LATE: seconds from 16:19 to 17:30, only used by begin()
// When the time-lapse gets to this clock.
function second(clock) { if (clock > REFERENCE) return LENGTH + (clock - REFERENCE) / (NIGHT - REFERENCE) * LATE; let a = 0, b = LENGTH; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (path(m) < clock) a = m; else b = m; } return clock >= REFERENCE ? LENGTH : clock <= DAY ? 0 : (a + b) / 2; }
// How far the clouds still have to go at this second. At 16:19 they stand above Leda as in his photograph.
function cloudsLeft(s) { const d = Math.max(0, (Math.min(s, LENGTH) - LENGTH + 9) / 9); return s > LENGTH ? (LENGTH - s) * 4 : LENGTH - s + HURRY * (Math.max(LENGTH - 9 - s, 0) + 9 * (0.5 - d + d ** 3 - d ** 4 / 2)); }

// Light of this sky on open level ground, red, green, blue: the formula of SKY_GLSL without the pattern of the clouds, summed over the sky.
function groundLight(P) {
  const E = [0, 0, 0], N = 24, M = 24, dev = 0.151 * Math.hypot(...P.puff), a = (P.sun[1] - 225) * Math.PI / 180;
  for (let i = 0; i < N; i++) { const up = (i + 0.5) / N, f = smooth(0, 0.16, up);
    for (let j = 0; j < M; j++) { const q = (j + 0.5) / M * 2 * Math.PI, x = Math.cos(q), z = Math.sin(q), side = 0.5 + 0.5 * (0.94 * x - 0.342 * z), k = 0.5 + 0.5 * (x * Math.cos(a) + z * Math.sin(a)), k2 = k * k, k8 = k2 ** 4, sig = dev * mix(P.calm, 1, smooth(0.55, 1, side));
      const edge = smooth(-P.soft - 0.08, P.soft + 0.08, up - P.gap * (0.25 + 0.75 * k2)), near = k8 * Math.exp(-3 * up), lit = 0.45 * k2 * Math.exp(-up * P.reach), g = Math.exp(-up * P.steep) * mix(k2, k8, 0.6), t = smooth(0, 0.9, up), w = 0.75 + P.rim * Math.exp(-5 * up), glow = P.side * side * side * (1 - up) ** 1.5;
      for (let c = 0; c < 3; c++) { let v = mix(P.low[c], P.top[c], t) * (w + glow * [1.5, 1.25, 1][c]) * Math.exp(0.5 * (sig * f * P.vary[c]) ** 2);
        if (P.amount > 0) v = mix(mix(P.haze[c], P.glow[c], g), v + mix(P.rose[c], P.lit[c], near) * lit, mix(1, edge, P.amount)); E[c] += (v + P.city[c] * Math.exp(-up * P.spread)) * up * 2 * Math.PI / N / M; } } }
  return E;
}
for (const k of KEYS) { for (const n in SKY) k[n] ??= SKY[n]; k.light = groundLight(k); }
const REF = KEYS.find(k => k.t === REFERENCE), NUMBERS = ['cam', 'ev', 'room', 'side', 'rim', 'spread', 'amount', 'gap', 'torn', 'soft', 'reach', 'steep', 'puff', 'vary', 'blur', 'calm', 'sun'], COLOURS = ['low', 'top', 'city', 'glow', 'haze', 'lit', 'rose', 'light'];
// The row for any time.
export function rowAt(t) {
  t = clamp(t, DAY, NIGHT); let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1].t) i++; const a = KEYS[i], b = KEYS[i + 1], u = (t - a.t) / (b.t - a.t); if (u <= 0) return a; if (u >= 1) return b;
  const r = { t }; for (const n of NUMBERS) r[n] = blend(a[n], b[n], u, mix); for (const n of COLOURS) r[n] = blend(a[n], b[n], u, fade); r.cam = fade(a.cam, b.cam, u); r.side = fade(a.side, b.side, u); return r;
}

// A small lamp is a bulb: it is there at once and at its full light within a quarter of a minute. u: minutes since it was switched on.
const flicker = u => u <= 0 ? 0 : smooth(0, 0.03, u) * mix(0.85, 1, smooth(0, 0.2, u)), chance = seed => Math.abs(Math.sin(seed * 12.9898) * 43758.5453) % 1;
// A floodlight is a discharge lamp. It strikes without a blink, glows weak and pale green and needs minutes to reach its full golden light.
// u: 0..1 of that time. Returns the strength and writes the colour (relative to the colour of the full light).
function strike(u, tint) {
  if (u >= 1) { tint.set(1, 1, 1); return 1; } const c = smooth(0.08, 0.75, u), w = smooth(0.06, 1, u); tint.set(mix(0.55, 1, c), mix(1.25, 1, c), mix(1.7, 1, c));
  return u <= 0 ? 0 : Math.min((0.05 + 0.95 * w * w) * smooth(0, 0.03, u), 1);
}
// Along the row of lamps: out along the arcade side, past the terrace, back along the old bath, and the same way round the other half.
const along = (x, z) => z > 0 ? x > 0 ? x + 0.5 * z : 420 + x - 0.5 * z : x > 0 ? 160 - x + 0.4 * z : 200 - x - 0.4 * z;

// ------------------------------------------------------------------ the evening
export class Evening {
  // parts of the page: { renderer, scene, lighting, layout, world, water, fog, post, loader }; beams(): the slider "Floodlight brightness";
  // cut(fn): calls fn while the picture is hidden for a moment; environment(): the environment map of 16:19; hear([x, y, z], big, seconds): a lamp comes on;
  // mapSize: longest side of the mixed light maps, for weak graphics cards
  constructor(parts) {
    Object.assign(this, parts); this.clock = REFERENCE; this.playing = false; this.t = 0; this.glide = -1; this.time = 0; this.drift = 0; this.wait = 0; this.calm = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches; this.list = new Set();
    this.light = Object.fromEntries(['lamps', 'sky', 'windows', 'pools', 'apse', 'ring', 'attic', 'floods'].map(g => [g, [1, 1, 1]])); this.light.cover = 0;
    this.spots = Array(SPOT_N).fill(1); this.soft = Array(SPOT_N).fill(1); this.tint = this.spots.map(() => new THREE.Vector3(1, 1, 1)); this.glow = { globes: 1, windows: 1, lenses: 1, fairy: 1, poolLamps: 1 };
    this.lamps = null; this.layers = null; this.row = REF; this.away = false; this.ev0 = this.post?.look.ev; this.glow0 = WINDOW_GLOW.value.clone(); this.lighting.spots.forEach((s, i) => { s.tint = this.tint[i]; }); this.lighting.evening = this; this.finale = FINALE; this.farSide = VIEWS.findIndex(v => /^Shadow in the steam/.test(v.name)); this.farAt = VIEWS[this.farSide]?.pos;      // finale, farSide, farAt: when the visitor is taken round, to which viewpoint, and where that is
  }
  on(fn) { this.list.add(fn); return () => this.list.delete(fn); }

  // How far the lamp at this place is on, 0..1.
  lampOn(x, z) { if (!this.away || !this.lamps) return 1; let best = 4, on = 1; for (const l of this.lamps) { const d = (l.x - x) ** 2 + (l.z - z) ** 2; if (d < best) { best = d; on = l.on; } } return on; }
  // How brightly the lamp at this place shines, or the glass of a floodlight on a roof (y above 8 m). For the glitter on the water and the halos in the steam.
  shineAt(x, z, y = 0) {
    if (!(y > 8)) return this.glow.globes * this.lampOn(x, z);
    const i = this.lighting.spots.findIndex(s => s.pos[1] > 8 && Math.hypot(s.pos[0] - x, s.pos[2] - z) < 4); return i >= 0 ? this.spots[i] : Math.abs(x) > 65 ? this.glow.gates : this.light.ring[0];
  }
  // Every lamp of the courtyard and when it is switched on.
  findLamps() {
    const all = []; for (const l of localLights(this.layout, this.world?.root)) { const [x, y, z] = l.pos, p = Math.max(...l.color), o = all.find(o => Math.hypot(o.x - x, o.z - z) < 1.3); if (o) { o.x = (o.x + x) / 2; o.z = (o.z + z) / 2; o.power += p; } else all.push({ x, y, z, power: p, on: 1, from: 0 }); }
    const start = (list, [a, b]) => list.forEach((l, i) => { l.from = mix(a, b, list.length > 1 ? i / (list.length - 1) : 0); });
    const early = l => Math.abs(l.x) > 65 || (l.x < 0 && l.z < -20), house = l => l.z > 18;
    start(all.filter(l => house(l)).sort((a, b) => a.x - b.x), ON.house); start(all.filter(l => !house(l) && !early(l)).sort((a, b) => along(a.x, a.z) - along(b.x, b.z)), ON.lamps); return this.lamps = all.slice(0, LAMP_MAX);
  }

  // ---------------------------------------------------------------- the clock
  // Any time between 15:09 and 17:30.
  set(clock) { this.waiting = this.playing = false; this.go(clock); this.tell(); }
  go(clock) {
    clock = clamp(clock, DAY, NIGHT); if (Math.abs(clock - REFERENCE) < 0.02) clock = this.playing && this.until > REFERENCE ? REFERENCE + 0.02 : REFERENCE; if (clock === this.clock) return; const jump = Math.abs(clock - this.clock); this.clock = clock;
    if (clock === REFERENCE) { this.restore(); return; }
    // Until the baked light for other hours has arrived (load) the picture stays as it is: no stand-in, no pop.
    if (!this.away) { this.away = true; this.painted = null; this.lamps ||= this.findLamps(); this.load(); this.surroundings ||= new Surroundings(this); this.surroundings.begin(); }
    const before = this.heard; this.heard = clock; this.work(clock); if (this.layers || this.plain) this.apply(); if (this.playing && this.hear) this.listen(before, clock); if (jump > 1.5) this.post?.touch();
  }
  // Night falls. Goes on from the present time when that lies in between, else it starts at 16:20.
  async play() {
    if (this.playing) return; const from = this.clock > EVE && this.clock < DARK - 5 ? this.clock : EVE, jump = Math.abs(from - this.clock) > 1.5, cut = jump && !!this.cut, start = () => { this.begin(from, 0, DARK, jump); this.every = 0.033; this.glide = ((from - EVE) / (DARK - EVE)) ** (1 / EASE); };
    this.waiting = true; this.tell(); this.load(); await Promise.race([this.loading, new Promise(f => setTimeout(f, 20000))]); if (!this.waiting) return;
    const go = () => { if (!this.waiting) return; this.waiting = false; start(); };      // N again, or the slider, while the picture is hidden: nothing starts
    if (cut) await this.cut(go); else go();
  }
  // The same at once, from one clock to another. seconds: how long it takes (0: as long as in play()). fresh: a cut, so the clouds may jump to where they belong
  // and the whole steam volume is drawn anew (fog.restore()): the first picture after the cut is right.
  begin(from = DAY, seconds = 0, until = REFERENCE, fresh = true) {
    this.waiting = this.playing = false; this.glide = -1; this.t = second(from); this.end = second(this.until = clamp(until, from, NIGHT)); this.rate = seconds > 0 ? (this.end - this.t) / seconds : 1; this.every = 0; this.go(from);
    if (fresh) { this.drift = -this.time - cloudsLeft(this.t); if (this.away) this.surroundings.step(true); if (this.fog?.restore) this.fog.restore(); else this.fog?.reset?.(); this.post?.resetHistory?.(); } this.playing = this.end > this.t; this.tell();
  }
  stop() { this.waiting = false; if (this.playing) { this.playing = false; if (this.late) this.mixLight(); } this.tell(); }
  // Once per picture, before anything is drawn.
  update(dt) {
    this.time += dt;
    if (this.playing) {
      const s = this.t; if (this.glide >= 0) this.glide = Math.min(this.glide + dt / EVENING, 1);
      this.t = Math.min(this.glide >= 0 ? second(EVE + (DARK - EVE) * this.glide ** EASE) : s + dt * this.rate, this.end); this.drift += cloudsLeft(s) - cloudsLeft(this.t) - dt; const over = this.t > this.end - 1e-6; this.go(over ? this.until : pace(this.t));
      if (over) { this.playing = false; if (this.late) this.mixLight(); } this.wait -= dt; if (this.wait <= 0 || over) this.tell();
    }
    if (this.away && (this.layers || this.plain)) this.surroundings.step(false, dt);
  }
  tell() { this.wait = 1 / 15; for (const f of this.list) f(this); }

  // What came on since the last picture.
  listen(a, b) {
    const now = t => t > a && t <= b; for (const l of this.lamps) if (now(l.from) && (l.from < 960 || chance(l.x + l.z) < 0.3)) this.hear([l.x, l.y, l.z]);      // of the row only a few are heard
    for (const s of this.layout.spots) if (now(ON.floods[s.id])) this.hear(s.pos, true, (second(ON.floods[s.id] + ON.warm) - second(ON.floods[s.id])) / this.rate);
  }

  // ---------------------------------------------------------------- what the time means
  work(t) {
    const R = this.row = rowAt(t), K = R.cam, L = this.light, G = this.glow, day = this.day = 1 - smooth(952, 976, t), sky = R.light, ids = this.layout.spots.map(s => s.id), put = (g, a, b, c) => { const v = L[g]; v[0] = a; v[1] = b; v[2] = c; };
    // the sky: on the walls more than in the picture of the sky itself. A camera holds a bright sky back: in his pictures of 15:09 the walls have 0.4 of its brightness
    const lift = [0.60, 0.44, 0.52].map(v => 1 + v * (1 - smooth(935, 975, t))); L.cover = 1 - smooth(945, 968, t); put('sky', ...sky.map((v, i) => t < REFERENCE ? 1 + Math.max(v - REF.light[i], 0) * lift[i] / BAKED[i] : v / REF.light[i]));
    // lamps. A lit globe is at the top of the scale in every exposure from 16:00 on (globes); what it lights on walls and water is held back less than the
    // camera factor says, so that its patch and its streak are there with the strike
    let sum = 0, on = 0; for (const l of this.lamps) { l.on = l.from ? flicker(t - l.from) : 1; sum += l.power; on += l.power * l.on; } on = K ** 0.7 * on / sum; put('lamps', on, on, on); G.globes = mix(K, mix(1.15, 1, smooth(968, 978, t)), smooth(SHOW, 960, t)); G.lampsMean = on;
    G.windows = R.room; put('windows', ...Array(3).fill(t >= REFERENCE ? 1 : K * R.room));
    // floodlights
    // spots: the lamp and its beam. soft: what the walls all around get from it (the same).
    let mean = 0; ids.forEach((id, i) => { const q = strike((t - ON.floods[id]) / ON.warm, this.tint[i]); this.spots[i] = this.soft[i] = K * q; mean += q / SPOT_N; }); this.floods = mean;
    for (const g of ['ring', 'apse', 'floods']) { const v = [0, 0, 0]; ids.forEach((id, i) => { const w = (SHARE[g][id] || 0) * this.soft[i], c = this.tint[i]; v[0] += w * c.x; v[1] += w * c.y; v[2] += w * c.z; }); if (t >= REFERENCE) v.fill(1); put(g, ...v); }
    const gates = K * smooth(0, 0.12, t - ON.gates); put('attic', gates, gates, gates); G.lenses = K * mean; G.gates = gates;
    G.trees = smooth(ON.fairy, ON.fairy + 0.1, t); G.fairy = K * G.trees;
    // pools: daylight that comes back out of the water, then the lamps in their walls
    const pool = smooth(ON.pools, ON.pools + 0.25, t); G.poolLamps = K * pool; put('pools', ...POOL_DAY.map((v, i) => K * pool + (1 - pool) * v * sky[i] / KEYS[0].light[i])); if (t >= REFERENCE) put('pools', 1, 1, 1);
  }

  // Hands everything to the shaders.
  apply() {
    const R = this.row, U = SKY_UNIFORMS, L = this.light, G = this.glow, t = this.clock, sky = R.light, a = (R.sun[1] - 225) * Math.PI / 180, day = this.day, white = sky.map(v => v / Math.PI);
    U.uSkyLow.value.set(...R.low, R.side); U.uSkyTop.value.set(...R.top, R.rim); U.uSkyPuff.value.fromArray(R.puff); U.uSkyVary.value.fromArray(R.vary); U.uSkyForm.value.set(R.blur, R.calm); U.uSkyCity.value.set(...R.city, R.spread);
    U.uSkySun.value.set(Math.cos(a), Math.sin(a), R.amount, R.gap); U.uSkyEdge.value.set(R.torn, R.soft, R.reach, R.steep); U.uSkyGlow.value.fromArray(R.glow); U.uSkyHaze.value.fromArray(R.haze); U.uSkyLit.value.fromArray(R.lit); U.uSkyRose.value.fromArray(R.rose);
    // what shines
    this.lamps.forEach((l, i) => GLOW.uLampAt.value[i].set(l.x, l.z, l.on)); GLOW.uGlobe.value.set(G.globes, t < REFERENCE ? clamp((REFERENCE - t) / 4) : 0);
    this.spots.forEach((p, i) => GLOW.uLensOn.value[i].copy(this.tint[i]).multiplyScalar(p)); GLOW.uLensOn.value[SPOT_N].setScalar(G.gates); GLOW.uLensOn.value[SPOT_N + 1].fromArray(L.ring); GLOW.uFairy.value.set(G.trees, R.cam);
    GLOW.uSkyShine.value.fromArray(white).multiplyScalar(0.8 * day); GLOW.uRoomDay.value.fromArray(white).multiplyScalar(0.045 * day); GLOW.uPane.value.set(0.25, 0.21, 0.235, day);
    WINDOW_GLOW.value.x = this.glow0.x * G.windows; WINDOW_GLOW.value.y = this.glow0.y * G.windows;
    // floodlights
    const beams = this.beams?.() ?? 1; this.lighting.spots.forEach((s, i) => { s.gain = beams * this.spots[i]; }); this.lighting.updateSpots();
    // steam: its light comes from the volume, by day too
    if (this.fog) { this.fog.lampOn = (x, z, y) => this.shineAt(x, z, y); this.fog.params.density = mix(1, STEAM_DAY, day); this.fog.params.calm = day; }      // calm: in the mild air of the day the pools steam only where the hottest water flows in
    // water: what falls in from above, the lamps in the walls, the glitter of every lamp. w: as much of the light of 16:19, its sky included, is there
    if (this.water) { const u = this.water.uniforms, n = smooth(REFERENCE, 1010, t), w = 0.12 * G.lampsMean + 0.88 * R.cam * this.floods; if (t < REFERENCE) u.uDay.value.setScalar(w); else u.uDay.value.set(1 - 0.10 * n, 1 - 0.18 * n, 1 - 0.40 * n);
      u.uSkyIn.value.set(...sky.map((v, i) => Math.max(v - REF.light[i] * w, 0) * mix(0.92, WATER_DAY[i], day))); u.uPoolOn.value.set(G.lampsMean, G.poolLamps, this.spots[this.layout.spots.findIndex(s => s.id === 'roof_l')] ?? 1); this.water.setLamps((x, z, y) => this.shineAt(x, z, y)); }
    this.paint(day); if (this.post) this.post.look.ev = this.ev0 + R.ev;
    this.mixLight();
  }
  // The baked light of walls, ground and air: mixed on the graphics card when light_layers.js has arrived, a crude stand-in until then.
  // While the clock runs the layers are asked every 0.033 s (`every`): they then repaint ground and air at one call and the walls at the next,
  // each 15 times a second, at even intervals. The temporal filter hides what is left of the steps (flicker.py, jobs step_old and step_each).
  mixLight() {
    const L = this.light, now = this.time;
    if (this.layers) { if (this.playing && this.every && Math.abs(now - this.mixed) < this.every) { this.late = true; return; } this.mixed = now; this.late = false; this.layers.set(L); return; }
    const bright = c => 0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2]; this.crude = Math.max(0.02, 0.10 * bright(L.lamps) + 0.055 * bright(L.sky) + 0.06 * bright(L.pools) + 0.66 * bright(L.ring) + 0.125 * bright(L.floods));
    this.lighting.uniforms.uLampGain.value = this.crude; this.eachMap(m => { m.userData.lightMap0 ??= m.lightMapIntensity; m.lightMapIntensity = m.userData.lightMap0 * this.crude; });
  }
  // Colours of paint, stone and copper: 0 = as at 16:19, 1 = as by day.
  paint(day) {
    if (!this.painted) { const all = new Map(); this.world?.root.traverse(o => { const m = o.material, f = m?.color && !all.has(m) && COLOUR_DAY.find(([key]) => key.test(m.name)); if (f) all.set(m, [m.color.clone(), f[1]]); }); this.painted = [...all]; }
    for (const [m, [c, f]] of this.painted) m.color.setRGB(mix(c.r, f[0], day), mix(c.g, f[1], day), mix(c.b, f[2], day));
  }
  eachMap(f) { const done = new Set(); this.world?.root.traverse(o => { const m = o.material; if (m?.lightMap && !done.has(m)) { done.add(m); f(m); } }); }
  load() {
    return this.loading ||= import('./light_layers.js').then(m => m.LightLayers.load({ loader: this.loader, renderer: this.renderer, lighting: this.lighting, world: this.world, size: this.mapSize })).then(l => { this.uncrude(); this.layers = l; if (this.away) { this.apply(); this.tell(); } this.surroundings?.begin(); this.post?.touch(); return l; }).catch(e => { console.warn('evening:', e); this.plain = true; if (this.away) this.apply(); return null; });      // plain: it could not be loaded, the crude stand-in takes its place
  }
  uncrude() { if (this.crude === undefined) return; this.crude = undefined; this.lighting.uniforms.uLampGain.value = 1; this.eachMap(m => { m.lightMapIntensity = m.userData.lightMap0 ?? m.lightMapIntensity; }); }

  // After a lost graphics context: everything that was drawn once has to be drawn again.
  renew() { this.surroundings?.dispose(); this.surroundings = null; this.layers?.renew?.(); if (!this.away) return; this.surroundings = new Surroundings(this); this.surroundings.begin(); this.apply(); }

  // Back at 16:19: exactly the page as it is without this file.
  restore() {
    this.away = false; this.row = REF; this.day = 0; for (const g in this.light) if (g !== 'cover') this.light[g].fill(1); this.light.cover = 0; this.spots.fill(1); this.tint.forEach(v => v.set(1, 1, 1)); Object.assign(this.glow, { globes: 1, windows: 1, lenses: 1, fairy: 1, poolLamps: 1, gates: 1, trees: 1, lampsMean: 1 }); this.floods = 1; this.lamps?.forEach(l => { l.on = 1; });
    const U = SKY_UNIFORMS; U.uSkyLow.value.set(...SKY.low, SKY.side); U.uSkyTop.value.set(...SKY.top, SKY.rim); U.uSkyPuff.value.fromArray(SKY.puff); U.uSkyVary.value.fromArray(SKY.vary); U.uSkyForm.value.set(SKY.blur, SKY.calm); U.uSkyCity.value.set(...SKY.city, SKY.spread); U.uSkySun.value.set(1, 0, 0, 0);
    GLOW.uGlobe.value.set(1, 0); GLOW.uLensOn.value.forEach(v => v.set(1, 1, 1)); GLOW.uFairy.value.set(1, 1); GLOW.uSkyShine.value.set(0, 0, 0); GLOW.uRoomDay.value.set(0, 0, 0); GLOW.uPane.value.set(0, 0, 0, 0); WINDOW_GLOW.value.copy(this.glow0);
    const beams = this.beams?.() ?? 1; this.lighting.spots.forEach(s => { s.gain = beams; }); this.lighting.updateSpots();
    this.paint(0); if (this.fog) { this.fog.lampOn = null; this.fog.params.density = 1; this.fog.params.calm = 0; } if (this.water) { const u = this.water.uniforms; u.uDay.value.set(1, 1, 1); u.uSkyIn.value.set(0, 0, 0); u.uPoolOn.value.set(1, 1, 1); this.water.setLamps(null); }
    if (this.post) this.post.look.ev = this.ev0; if (this.layers) this.layers.set(this.light); else this.uncrude(); this.surroundings?.end(this.playing && !!this.layers);
  }
}

// ------------------------------------------------------------------ what mirrors the courtyard
// The environment map (what glass, brass and wet stone mirror) of the page belongs to 16:19. While it is another time a second one is
// kept up to date from the running scene: one side of a cube per picture, then all of it is filtered, so no picture has to wait.
class Surroundings {
  constructor(evening) { this.e = evening; this.side = -1; this.left = 0; this.map = null; }
  begin() {
    if (!this.cube) {
      this.target = new THREE.WebGLCubeRenderTarget((this.e.environment?.()?.image.height || 1024) / 4, {      // as large as the map that is there (smaller on phones), so that no material needs another program
         type: THREE.HalfFloatType, generateMipmaps: false, depthBuffer: true }); this.cube = new THREE.CubeCamera(0.1, 250, this.target); this.cube.position.set(8, 2.2, 13); this.cube.coordinateSystem = this.e.renderer.coordinateSystem; this.cube.updateCoordinateSystem(); this.cube.updateMatrixWorld(true);
      this.filter = new THREE.PMREMGenerator(this.e.renderer);
    }
    this.left = 12;
  }
  // keep: the clock ran up to 16:19 by itself, so the live map shows 16:19 and stays: no change of maps under the visitor's eyes. The first map comes back with the next jump to 16:19.
  end(keep = false) {
    this.left = 0; this.side = -1; const { scene, lighting } = this.e, first = this.e.environment?.();
    if (keep && this.map && scene.environment === this.map.texture) { scene.environmentIntensity = this.strength * lighting.uniforms.uEnvRef.value / (this.ref || 1); return; }
    if (first && scene.environment !== first) { scene.environment = first; scene.environmentIntensity = this.strength ?? 0.55; }
  }
  // all: the whole map at once (tests).
  // dt: seconds since the picture before. While the clock runs one side every 0.05 s is enough: the whole map then follows within a third of a second.
  step(all = false, dt = 0) {
    const { renderer, scene, lighting } = this.e, u = lighting.uniforms; if (this.e.playing) this.left = Math.max(this.left, 7); if (this.seen !== this.e.clock) { this.seen = this.e.clock; this.left = 12; }
    if (!all && this.left <= 0) return; this.strength ??= scene.environmentIntensity; this.wait = all || !this.e.playing ? 0 : (this.wait || 0) - dt;
    if (this.wait > 0) { if (scene.environment === this.map?.texture) scene.environmentIntensity = this.strength * u.uEnvRef.value / (this.ref || 1); return; } if (this.e.playing) this.wait = 0.05;
    const cams = this.cube.children, keep = renderer.getRenderTarget(), hide = [this.e.water?.object, ...(this.e.unseen?.() || [])].filter(o => o?.visible), draw = i => { renderer.setRenderTarget(this.target, i); renderer.clear(); renderer.render(scene, cams[i]); }, power = scene.environmentIntensity, flat = this.e.water?.uniforms.uReflInfo?.value || {}, on = flat.w;      // flat: the mirror image of the pools belongs to another camera
    hide.forEach(o => { o.visible = false; }); scene.environmentIntensity = 0; flat.w = 0; if (all) for (let i = 0; i < 6; i++) draw(i); else { this.side = (this.side + 1) % 6; draw(this.side); this.left--; } hide.forEach(o => { o.visible = true; }); scene.environmentIntensity = power; flat.w = on; renderer.setRenderTarget(keep);
    if (all || this.side === 5) { this.map = this.filter.fromCubemap(this.target.texture, this.map); this.ref = u.uEnvRef.value; if (scene.environment !== this.map.texture) scene.environment = this.map.texture; }
    if (scene.environment === this.map?.texture) scene.environmentIntensity = this.strength * u.uEnvRef.value / (this.ref || 1);
  }
  dispose() { this.target?.dispose(); this.map?.dispose(); this.filter?.dispose(); }
}
