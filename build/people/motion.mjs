// Poses of gait.js for motion.py. stdin: list of jobs, stdout: one list of poses per job.
import * as G from '../../site/js/gait.js'; import { Swim } from '../../site/js/swim.js';
import fs from 'fs';
const { Figure, Steps, Skirt, Hem, straight } = G, jobs = JSON.parse(fs.readFileSync(0, 'utf8')), out = [];
const snap = (f, w, more) => ({ q: Array.from(f.q, x => +x.toFixed(6)), p: Array.from(f.p, x => +x.toFixed(6)), rest: Array.from(f.rest, x => +x.toFixed(6)), root: [w.root.x, w.root.y, w.root.z, w.root.yaw], ...more });
for (const j of jobs) {
  if (j.style?.stroke) {                                    // a swimmer: phases of one stroke, or any times
    const f = new Figure(j.rig), w = new Swim(f, straight, j.style, j.seed), list = [], ask = (st, t) => t < (j.stop ?? 1e9) ? [j.speed, j.stop ? 1e9 : Infinity] : [0, 0]; w.go(0, ask);
    if (j.phases) { let t = 6; w.go(t, ask); t = w.t0 + w.tau + 1e-6; w.go(t, ask); const a = w.t0, T = w.tau; for (let i = 0; i < j.phases; i++) { w.go(a + T * i / j.phases + 1e-6, ask); list.push(snap(f, w, { phase: i / j.phases, T, speed: w.speed })); } }
    else for (const t of j.times) { w.go(t, ask); list.push(snap(f, w, { t, kind: w.kind })); }
    if (f.short > 0.0005) console.error('leg too short by', f.short); out.push(list); continue;
  }
  const f = new Figure(j.rig), w = new Steps(f, straight, j.style, j.seed), ask = () => [j.speed, Infinity], list = [], cloth = [f.skirt && new Skirt(f), f.hem && new Hem(f)].filter(Boolean); let now = 0;
  const go = t => { const n = Math.max(1, Math.ceil((t - now) * 60)); for (let i = 1; i <= n; i++) { w.go(now + (t - now) * i / n, ask); for (const c of cloth) c.update((t - now) / n); } now = t; };      // cloth needs small steps
  w.go(0, ask);
  if (j.phases) {                                          // one double step in steady walking, beginning with the left heel
    let t = j.from_ ?? 9; go(t); while (w.side !== 1) { t = w.t0 + w.tau + 1e-6; go(t); }
    const a = w.t0 + w.tau * 2, T = 2 * w.tau; for (let i = 0; i < j.phases; i++) { go(a + T * i / j.phases + 1e-6); list.push(snap(f, w, { phase: i / j.phases, T, speed: w.speed, L: w.L1, knee: { ...w.knee } })); }
  } else for (const t of j.times) { go(t); list.push(snap(f, w, { t, u: w.u, side: w.side, knee: { ...w.knee }, speed: w.speed })); }
  if (f.short > 0.0005) console.error('leg too short by', f.short);
  out.push(list);
}
process.stdout.write(JSON.stringify(out));
