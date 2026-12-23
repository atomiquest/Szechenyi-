// What is different on a phone: how large the picture is drawn, how it stays fluid, and what the mirror image and a weak phone leave out.
// main.js loads this file only where a finger is the main pointer. The light models and pictures for phones come from build/phone.

// Sizes to choose from, the sharpest first. canvas, picture: factors on `dpr` and `scale` of the chosen quality level. lean: 1 the mirror image is drawn
// less often and the steam in fewer steps, 2 even less, and small things on the deck stay away.
const RUNGS = [
  { canvas: 1.34, picture: 1 }, { canvas: 1.17, picture: 1 }, { canvas: 1, picture: 1 }, { canvas: 1, picture: 0.82 },
  { canvas: 0.84, picture: 0.82 }, { canvas: 0.70, picture: 0.86 }, { canvas: 0.67, picture: 0.75, lean: 1 }, { canvas: 0.55, picture: 0.75, lean: 2 },
].map(r => ({ lean: 0, ...r, px: (r.canvas * r.picture) ** 2 }));      // px: drawn pixels, 1 = size 2
const START = 2, LAST = RUNGS.length - 1, MOST = 1.6e6;      // MOST: canvas pixels at size 2, for tablets
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export class Phone {
  constructor() {
    this.rung = START; this.fps = 0; this.trimmed = false; this.far = []; this.tick = 0;
    this.n = this.t = this.clock = 0; this.wait = 2; this.slow = this.good = 0; this.trial = null; this.hist = []; this.usual = 1 / 60; this.block = 0; this.pause = 60; this.pace = 0; this.fixed = 0.3;      // see measure(); fixed: share of the time that does not depend on the size (shapes, orders to the card)
  }
  get size() { return RUNGS[this.rung]; }
  // L: quality level (main.js, LEVELS); w, h: window in CSS pixels
  dpr(L, w, h) { return L.dpr * this.size.canvas * Math.min(1, Math.sqrt(MOST / (w * h * L.dpr * L.dpr))); }
  scale(L) { return clamp(L.scale * this.size.picture, 0.4, 1); }
  steam(L) { const k = this.size.lean; return { scale: L.fog * [1, 0.85, 0.75][k], steps: L.steps * [1, 0.8, 0.6][k], volume: L.fog < 0.48 ? 1 : 2 }; }
  get every() { return [2, 3, 5][this.size.lean]; }

  cost(r) { return this.fixed + (1 - this.fixed) * RUNGS[r].px; }
  // Before the visitor enters: draws a few pictures behind the title, small ones and larger ones, and takes the time. So the first one he sees has
  // the right size. shoot(): draws one picture in the present size and waits until the graphics card is done.
  tune(shoot) {
    const time = (r, n) => { this.rung = r; let best = 1e9; for (let i = 0; i <= n; i++) { const t = performance.now(); shoot(); const ms = performance.now() - t; if (i || ms > 300) best = Math.min(best, ms); if (ms > 300) break; } return best; };      // the first one of a size carries some building
    const small = time(LAST, 2); if (small > 45) { this.trim(); return; }
    const large = time(START, 3), pixels = Math.max(0.1, (large - small) / (1 - RUNGS[LAST].px)), rest = Math.max(1, small - pixels * RUNGS[LAST].px); this.fixed = clamp(rest / (rest + pixels), 0.05, 0.9); this.times = [rest, pixels];
    this.rung = RUNGS.findIndex(r => 1.1 * (rest + pixels * r.px) < 21 || (rest > 13 && pixels * r.px < 8)); if (this.rung < 0) this.rung = LAST; this.trim();
  }
  // After every picture. Returns true when another size is needed. Up to 60 pictures a second are drawn, 30 are the least that feels alive.
  // A halt (something arrived, was built or sent) says nothing about the size and is left out. Slow for two seconds: a smaller size, chosen to
  // reach the goal at once, three sizes at most. Steady for a few seconds: one size up. Every step is a trial: the two seconds after it are
  // compared with the time before, and the step is taken back when it did not do what it was for, so that a smaller picture stays only where it
  // makes the page faster and a sharper one only where it costs nothing. Where a battery saver, the browser or the processor sets the pace, that
  // leads to the sharp picture, because shrinking changes nothing there.
  measure(dt) {
    if (dt > Math.max(0.2, 4 * this.usual)) { this.usual += (Math.min(dt, 1) - this.usual) * 0.05; this.n = this.t = 0; if (this.wait < 1) this.wait = 1; return false; }      // a halt; where every picture takes that long, it soon counts as usual
    this.usual += (dt - this.usual) * 0.1;
    this.n++; this.t += dt; if (this.t < 0.7 || this.n < 3) return false;
    const fps = this.n / this.t; this.clock += this.t; this.n = this.t = 0; if (this.wait > 0) { this.wait--; return false; } this.fps = fps;
    const T = this.trial;
    if (T) {
      T.sum += fps; if (++T.n < 2) return false; this.trial = null; const now = T.sum / T.n; this.hist = [now];
      if (T.up) {      // sharper than before: did it cost pictures?
        if (now < T.fps * 0.88 && now < 55) { this.trial = { up: false, probe: true, rung: this.rung, fps: now, sum: 0, n: 0 }; this.block = this.clock + this.pause; this.pause = Math.min(this.pause * 2, 900); return this.go(T.rung); }
        this.good = 6; return false;      // it cost nothing: the next size is tried soon
      }
      if (now < T.fps * 1.12) {      // smaller than before and no faster: back to the sharper one, and this pace is how this phone runs
        this.pace = T.probe ? this.pace : T.fps; if (T.probe) { this.block = 0; this.pause = Math.max(60, this.pause / 2); } const r = T.rung; this.go(r); this.good = T.probe ? 4 : 0; return true;
      }
      return false;
    }
    if (fps > 50) this.pace = 0;
    if (fps < 38 && !(this.pace && fps > this.pace * 0.8)) {
      this.good = 0; this.hist.length = 0; if (++this.slow < (fps < 20 ? 1 : fps < 30 ? 2 : 3) || this.rung === LAST) return false;
      const want = this.cost(this.rung) * clamp(fps / 46, 0.3, 0.95), most = Math.min(LAST, this.rung + 3); let r = this.rung + 1; while (r < most && this.cost(r) > want) r++;
      this.trial = { up: false, probe: false, rung: this.rung, fps, sum: 0, n: 0 }; return this.go(r);
    }
    this.slow = 0; this.good++; this.hist.push(fps); if (this.hist.length > 4) this.hist.shift();
    const mean = this.hist.reduce((a, b) => a + b, 0) / this.hist.length;
    if (this.good > 7 && this.rung > 0 && this.clock >= this.block && mean >= 42) { this.trial = { up: true, rung: this.rung, fps: mean, sum: 0, n: 0 }; return this.go(this.rung - 1); }
    return false;
  }
  go(r) { this.rung = clamp(r, 0, LAST); this.wait = 1; this.slow = this.good = 0; this.hist.length = 0; this.trim(); return true; }
  rest() { this.n = this.t = 0; this.wait = 1; if (this.trial) { this.trial.sum = this.trial.n = 0; } }      // after a break: the next second does not count

  // From how many metres on the mirror image leaves a thing out: it is small and wavy.
  mirror(o) {
    const far = o.userData.mirrorFar, name = o.userData.prop; if (far === 0) return 0; if (!name) return o.userData.arch && far ? 14 : far; if (name === 'person') return far;
    return Math.min(far ?? 1e3, /^(statue|venus|triton|lamp$|pavilion|xmas)/.test(name) ? 70 : /^(tree|conifer|urn|oleander|fountain|planter|terrace|shower|fence)/.test(name) ? 18 : 8);
  }
  // From how many metres on a thing is not drawn at all: there it is a few pixels large. Fine ornaments, furniture, what lies about.
  reach(o) {
    const n = o.userData.prop; if (o.userData.arch) return o.userData.mirrorFar ? 24 : 0;
    return !n || /^(statue|venus|triton|lamp|urn|fence|pavilion|person|xmas|tree|conifer|wall_lantern|terrace_lamp|flood|shower|fountain|planter|skyline|whirl)/.test(n) ? 0 : /^(slippers|towel$|chess|small_plate|rail_plate|menu|wall_sign|roof|cable|sat|vent|lightning|wall_clock|wall_speakers|stanchion|ash|chalk|life|bin|deck_mat|info)/.test(n) ? 18 : 32;
  }
  // A new part of the courtyard.
  learn(root) {
    root.traverse(o => { const r = o.isMesh && this.reach(o); if (!r) return; if (!o.boundingSphere && !o.geometry.boundingSphere) o.geometry.computeBoundingSphere(); this.far.push({ o, r, ball: (o.boundingSphere || o.geometry.boundingSphere).clone().applyMatrix4(o.matrixWorld) }); });
    this.tick = 0;
  }
  // Once per picture; works every tenth time. The weakest phones do without these things altogether.
  look(eye) { if (this.tick++ % 10) return; for (const { o, r, ball } of this.far) o.visible = !this.trimmed && eye.distanceTo(ball.center) - ball.radius < r; }
  // The coarse shapes that the mirror image uses also serve for what is far away: 10 cm are one pixel at 50 m. Once per picture, after the mirror image.
  simple(lods, eye) {
    this.lods = lods; for (const l of lods) { const m = l.mesh; if (l.ball === undefined) l.ball = (m.isInstancedMesh ? m.boundingSphere : l.high.boundingSphere)?.clone().applyMatrix4(m.matrixWorld) ?? null; if (!l.ball) continue; l.span ??= m.userData.arch ? 38 : 26; if (eye.distanceTo(l.ball.center) - l.ball.radius > l.span) m.geometry = l.low; else if (m.geometry === l.low) m.geometry = l.high; }
  }
  // For the picture of the surroundings that glass and brass mirror (128 pixels a side; while the clock runs one side of it is drawn per picture): coarse shapes, and
  // the small things stay away. Returns what has to be hidden; simple() puts the shapes back.
  bare(lods) { for (const l of lods) if (l.ball) l.mesh.geometry = l.low; return this.far.map(q => q.o); }
  whole() { for (const q of this.far) q.o.visible = true; for (const l of this.lods || []) if (l.mesh.geometry === l.low) l.mesh.geometry = l.high; this.tick = 0; }      // before shadows are drawn: everything throws one, with its full shape
  trim() { this.trimmed = this.size.lean > 1; this.tick = 0; }
}
