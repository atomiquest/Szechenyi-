// What is different on a phone: how large the picture is drawn, how it stays fluid, and what the mirror image and a weak phone leave out.
// main.js loads this file only where a finger is the main pointer. The light models and pictures for phones come from build/phone.

// Sizes to choose from, the sharpest first. canvas, picture: factors on `dpr` and `scale` of the chosen quality level. lean: 1 the mirror image is drawn
// less often, the steam in fewer steps, small things far away are left out and far shapes are coarse; 2 even less, and no small things at all.
// A phone that keeps the screen's pace shows everything; lean 1 also comes when the pace is lost and a smaller picture would not bring it back.
const RUNGS = [
  { canvas: 1.34, picture: 1 }, { canvas: 1.17, picture: 1 }, { canvas: 1, picture: 1 }, { canvas: 1, picture: 0.82 },
  { canvas: 0.84, picture: 0.82 }, { canvas: 0.70, picture: 0.86 }, { canvas: 0.67, picture: 0.75, lean: 1 }, { canvas: 0.55, picture: 0.75, lean: 2 },
].map(r => ({ lean: 0, ...r, px: (r.canvas * r.picture) ** 2 }));      // px: drawn pixels, 1 = size 2
const START = 2, LAST = RUNGS.length - 1, LEAN = RUNGS.findIndex(r => r.lean) - 1, MOST = 1.6e6, LOW = 0.33;      // MOST: canvas pixels at size 2, for tablets. LOW: the least share of the canvas' width that is drawn; below a third the pictures before cannot make up for it
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export class Phone {
  constructor() {
    this.rung = this.home = START; this.unit = this.real = 1.5; this.L = null; this.w = this.h = 0; this.fps = 0; this.trimmed = false; this.far = []; this.tick = 0; this.beat = 16.7; this.last = this.due = this.skipped = 0; this.fast = -1e9; this.gapBefore = 100; this.eye = null; this.seen = false; this.blind = true;
    this.n = this.t = this.clock = this.d1 = this.d2 = 0; this.wait = 2; this.slow = this.good = 0; this.trial = null; this.hist = []; this.usual = 1 / 60; this.block = 0; this.pause = 60; this.seek = 0; this.again = 30; this.need = 0.88; this.pace = 0; this.fixed = 0.3; this.less = 0; this.thinAt = 0; this.calm = 0; this.back = 60;      // see measure(); fixed: share of the time that does not depend on the size (shapes, orders to the card)
  }
  get size() { return RUNGS[this.rung]; }
  get thin() { return Math.max(this.size.lean, this.less); }      // how lean the page runs: by the rung, or because the pace was lost although the size of the picture is not what costs (measure)
  // L: quality level (main.js, LEVELS); w, h: window in CSS pixels.
  // The canvas keeps the size of the rung the page started with (`home`). Another size would clear it and start the last pass's memory anew: a flash and a
  // jump of sharpness. So every later change of size happens inside: the picture is drawn smaller or larger, and the last pass, which keeps its memory,
  // brings it up to the canvas. Only when the window itself changes (the phone is turned) the canvas follows the present rung.
  dpr(L, w, h) {
    if (this.w && (w !== this.w || h !== this.h)) this.home = this.rung;
    this.w = w; this.h = h; this.L = L; this.unit = L.dpr * Math.min(1, Math.sqrt(MOST / (w * h * L.dpr * L.dpr)));
    const want = this.unit * RUNGS[this.home].canvas; this.real = Math.min(globalThis.devicePixelRatio || 1, want); return want;
  }
  // A cut (another place, the veil of steam) hides everything, also a canvas of another size: then it takes the size of the present rung. True: resize.
  settle() { this.blind = true; this.tick = 0; if (this.home === this.rung) return false; this.home = this.rung; return true; }      // blind: nobody sees what look() and simple() change next
  // Share of the canvas, per side, that rung r draws.
  part(r, L = this.L) { const q = RUNGS[r]; return clamp(this.unit * q.canvas * L.scale * q.picture / this.real, LOW, 1); }
  scale(L) { return this.part(this.rung, L); }
  // Drawn pixels of rung r, 1 = rung 2: what the canvas and LOW leave of them.
  px(r) { if (!this.L) return RUNGS[r].px; const p = this.part(r) * this.real / (this.unit * this.L.scale); return p * p; }
  // Steam and mirror image keep the size that belongs to `home`: with a new size they would lose their memory, which shows as a moment of grain.
  // A leaner rung takes fewer steps through the steam and draws the mirror image less often. cw, ch: canvas in pixels.
  steady(L, cw, ch) { const k = this.part(this.home, L); return [Math.max(2, Math.round(cw * k)), Math.max(2, Math.round(ch * k))]; }
  steam(L) { const k = this.thin, h = RUNGS[this.home].lean; return { scale: L.fog * [1, 0.85, 0.75][h], steps: L.steps * [1, 0.8, 0.6][k], volume: L.fog < 0.48 ? 1 : 2 }; }
  get every() { return [2, 3, 5][this.thin]; }      // the mirror image is drawn anew after so many pictures at most. It costs as many orders to the card as half a picture, and an older one still lies right: water.js keeps its matrix
  // Screens that show 100 pictures a second and more: every second one is enough and keeps the phone cool. Called for every picture the screen offers;
  // true: leave this one out. The screen's own beat is the shortest time between two offers. Pictures are due on a fixed grid of two beats (three or
  // four on faster screens), so a late one does not cost the next: the rule before (none within 10 ms of the last) dropped the picture after every late one.
  skip(now) {
    const d = now - this.last; this.last = now; if (d > 2 && d < 100) this.beat = Math.min(this.beat * 1.01, d); if (d < 10.5 && this.gapBefore < 10.5) this.fast = now; this.gapBefore = d;
    if (now - this.fast > 3000 || this.beat > 10.5) return false;      // two short gaps in a row: only a fast screen does that. One alone follows every late picture on any screen
    const P = this.beat * Math.max(2, Math.round(16.7 / this.beat)); if (now < this.due - this.beat / 2) { this.skipped++; return true; }
    this.due = (now - this.due > P ? now : this.due) + P; return false;
  }

  cost(r) { return this.fixed + (1 - this.fixed) * this.px(r); }
  // Before the visitor enters: draws a few pictures behind the title, small ones and larger ones, and takes the time. So the first one he sees has
  // the right size. shoot(): draws one picture in the present size and waits until the graphics card is done.
  tune(shoot) {
    const time = (r, n) => { this.rung = r; let best = 1e9; for (let i = 0; i <= n; i++) { const t = performance.now(); shoot(); const ms = performance.now() - t; if (i || ms > 300) best = Math.min(best, ms); if (ms > 300) break; } return best; };      // the first one of a size carries some building
    const small = time(LAST, 2), large = time(START, small > 45 ? 1 : 3), pixels = Math.max(0.1, (large - small) / (1 - this.px(LAST))), rest = Math.max(1, small - pixels * this.px(LAST)); this.fixed = clamp(rest / (rest + pixels), 0.05, 0.9); this.times = [rest, pixels];
    // The sharpest size that is fluid; where no size is (a slow processor sets the pace), the sharpest whose pixels cost little beside the rest: a smaller picture would not be faster there.
    // (The sizes above the usual one come with a larger canvas, whose cost was not measured: they need some room.)
    this.rung = RUNGS.findIndex((r, i) => 1.1 * (rest + pixels * r.px) < 21 - 2.5 * Math.max(0, START - i) || (rest > 13 && pixels * r.px < Math.max(8, 0.3 * rest))); if (this.rung < 0) this.rung = LAST; this.home = this.rung; this.less = 1.1 * (rest + pixels * RUNGS[this.rung].px) > 17 ? 1 : 0; this.trim();      // no room to spare: lean from the start
  }
  // After every picture. Returns true when another size is needed. Up to 60 pictures a second are drawn, 30 are the least that feels alive.
  // A halt (something arrived, was built or sent) says nothing about the size and is left out. Slow for two seconds: a smaller size, chosen to
  // reach the goal at once, three sizes at most. Between 38 and 54 a second: now and then a smaller size is tried, and kept where it brings the
  // pictures of the screen. Steady for a few seconds: one size up. Every step is a trial: the two seconds after it are
  // compared with the time before, and the step is taken back when it did not do what it was for, so that a smaller picture stays only where it
  // makes the page faster and a sharper one only where it costs nothing. Where a battery saver, the browser or the processor sets the pace, that
  // leads to the sharp picture, because shrinking changes nothing there.
  measure(dt) {
    if (dt > Math.max(0.2, 4 * this.usual)) { this.usual += (Math.min(dt, 1) - this.usual) * 0.05; this.n = this.t = this.d1 = this.d2 = 0; if (this.wait < 1) this.wait = 1; return false; }      // a halt; where every picture takes that long, it soon counts as usual
    this.usual += (dt - this.usual) * 0.1;
    this.n++; this.t += dt; if (dt > this.d1) { this.d2 = this.d1; this.d1 = dt; } else if (dt > this.d2) this.d2 = dt; if (this.t < 0.7 || this.n < 3) return false;
    const fps = this.n > 11 ? (this.n - 2) / (this.t - this.d1 - this.d2) : this.n / this.t; this.clock += this.t; this.n = this.t = this.d1 = this.d2 = 0; if (this.wait > 0) { this.wait--; return false; } this.fps = fps;      // the two longest pictures of a window do not count: something was sent or cleared away
    const T = this.trial;
    if (T) {
      T.sum += fps; if (++T.n < 2) return false; this.trial = null; const now = T.sum / T.n; this.hist = [now];
      if (T.up) {      // sharper than before: did it cost pictures?
        if (now < T.fps * this.need && now < 55) { this.trial = { up: false, probe: true, rung: this.rung, fps: now, sum: 0, n: 0 }; this.block = this.clock + this.pause; this.pause = Math.min(this.pause * 2, 900); return this.go(T.rung); }
        this.need = clamp(this.need * T.fps / now, 0.88, 0.98); this.good = 6; return false;      // it cost little: the next size is tried soon, and may cost only what is left, see below
      }
      if (T.probe ? T.fps >= now * this.need : now < T.fps * 1.12) {      // smaller than before and no faster: back to the sharper one, and this pace is how this phone runs
        this.pace = T.probe ? this.pace : T.fps; if (!T.probe) this.seek = Math.max(this.seek, this.clock + this.again); if (T.probe) { this.block = 0; this.pause = Math.max(60, this.pause / 2); this.need = clamp(this.need * now / T.fps, 0.88, 0.98); } const r = T.rung; this.go(r); this.good = T.probe ? 4 : 0; return true;
      }
      // A smaller size that is faster by an eighth is kept, and the sizes are counted from it: the way up from here may cost a tenth of the pace in all, not an
      // eighth at every step. Else a phone on which every step costs a little went round for ever: two sizes down, two up, six changes a minute.
      if (!T.probe) { this.again = 30; this.need = 0.9; } return false;
    }
    if (fps > 50) this.pace = 0;
    if (fps < 38 && !(this.pace && fps > this.pace * 0.8)) {
      this.good = 0; this.hist.length = 0; if (++this.slow < (fps < 20 ? 1 : fps < 30 ? 2 : 3) || this.rung === LAST) return false;
      const want = this.cost(this.rung) * clamp(fps / 46, 0.3, 0.95), most = Math.min(LAST, this.rung + 3); let r = this.rung + 1; while (r < most && this.cost(r) > want) r++;
      this.trial = { up: false, probe: false, rung: this.rung, fps, sum: 0, n: 0 }; return this.go(r);
    }
    this.slow = 0; this.good++; this.hist.push(fps); if (this.hist.length > 4) this.hist.shift();
    const mean = this.hist.reduce((a, b) => a + b, 0) / this.hist.length;
    // Below the screen's pace although a smaller picture does not help (the processor sets the pace, or the shapes): things far away are left out and far
    // shapes are coarse, see look() and simple(); nobody sees them go. Fluid for half a minute: they come back, more seldom each time.
    if (!this.less && this.pace && mean < 52 && this.hist.length > 3 && this.clock >= this.thinAt) { this.less = 1; this.calm = 0; return this.go(this.rung); }
    if (this.less && (this.calm = fps > 56 ? this.calm + 1 : 0) > 42) { this.less = 0; this.thinAt = this.clock + this.back; this.back = Math.min(this.back * 2, 600); return this.go(this.rung); }
    if (this.good > 3 && this.hist.length > 3 && mean < 54 && !this.pace && this.rung < LEAN && this.clock >= this.seek) {      // fluid, but not as fluid as the screen: would a smaller picture be? Two sizes at most, seldom, and never down to the lean ones
      const want = this.cost(this.rung) * clamp(mean / 58, 0.3, 0.95), most = Math.min(LEAN, this.rung + 2); let r = this.rung + 1; while (r < most && this.cost(r) > want) r++;
      this.seek = this.clock + this.again; this.again = Math.min(this.again * 4, 900); this.trial = { up: false, probe: false, rung: this.rung, fps: mean, sum: 0, n: 0 }; return this.go(r);
    }
    if (this.good > 7 && this.rung > 0 && this.clock >= this.block && mean >= 42) { this.trial = { up: true, rung: this.rung, fps: mean, sum: 0, n: 0 }; return this.go(this.rung - 1); }
    return false;
  }
  go(r) { this.rung = clamp(r, 0, LAST); this.wait = 1; this.slow = this.good = 0; this.hist.length = 0; this.trim(); return true; }
  rest() { this.n = this.t = this.d1 = this.d2 = 0; this.wait = 1; if (this.trial) { this.trial.sum = this.trial.n = 0; } }      // after a break: the next second does not count

  // From how many metres on the mirror image leaves a thing out: it is small and wavy (a phone's is some 150 pixels wide). 0: never in it, like the fine
  // ornaments of the buildings, which are smaller than its pixels.
  mirror(o) {
    const far = o.userData.mirrorFar, name = o.userData.prop; if (far === 0) return 0; if (!name) return o.userData.arch && far ? 0 : far; if (name === 'person') return far;
    return Math.min(far ?? 1e3, /^(statue|venus|triton|lamp$|pavilion|xmas)/.test(name) ? 70 : /^(tree|conifer|urn|oleander|fountain|planter|terrace|shower|fence)/.test(name) ? 18 : 6);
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
  // Is the ball in the picture, or nearly? The mirror image sees a little further to the sides, hence the margin.
  view(cam) { const e = cam.matrixWorld.elements; this.eye = [e[12], e[13], e[14], -e[8], -e[9], -e[10], Math.atan(Math.tan(cam.fov * Math.PI / 360) * Math.hypot(1, cam.aspect)) + 0.17]; }
  gap(ball) { const E = this.eye, c = ball.center, x = c.x - E[0], y = c.y - E[1], z = c.z - E[2], d = Math.hypot(x, y, z) || 1e-3; this.seen = Math.acos(clamp((x * E[3] + y * E[4] + z * E[5]) / d, -1, 1)) - Math.asin(Math.min(1, ball.radius / d)) < E[6]; return d - ball.radius; }
  // Once per picture; works every tenth time. Small things far away. A phone that keeps its pace shows them all (leaving them out saves a twentieth of
  // the draw calls, and they would pop). A lean rung leaves out what is beyond its reach, the leanest all of it. Nothing vanishes before the visitor's
  // eyes: a thing is taken away only while it is out of the picture (or behind a cut). What comes within reach appears.
  look(cam) {
    if (this.tick++ % 10) return; const lean = this.thin; this.view(cam);
    for (const q of this.far) { const g = this.gap(q.ball), want = lean === 0 || (lean === 1 && g < q.r); if (want !== q.o.visible && (want || this.blind || !this.seen)) q.o.visible = want; }
  }
  // The coarse shapes that the mirror image uses also serve a lean rung for what is far away. Once per picture, after the mirror image (which puts the
  // fine shapes back). The choice is made in the pictures in which look() works; a shape becomes coarse only while it is out of the picture.
  simple(lods, cam) {
    this.lods = lods; const lean = this.thin, judge = this.tick % 10 === 1; if (judge) this.view(cam);
    for (const l of lods) {
      const m = l.mesh; if (l.ball === undefined) l.ball = (m.isInstancedMesh ? m.boundingSphere : l.high.boundingSphere)?.clone().applyMatrix4(m.matrixWorld) ?? null; if (!l.ball) continue; l.span ??= m.userData.arch ? 38 : 26;
      if (judge) { const g = this.gap(l.ball), want = lean > 0 && g > l.span; if (want !== !!l.far && (!want || this.blind || !this.seen)) l.far = want; }
      m.geometry = l.far ? l.low : l.high;
    }
    if (judge) this.blind = false;
  }
  // For the picture of the surroundings that glass and brass mirror (128 pixels a side; while the clock runs a side of it is drawn every third picture): coarse
  // shapes, and the small things and the guests (more) stay away. Returns what has to be hidden; simple() puts the shapes back.
  bare(lods, more = []) { for (const l of lods) if (l.ball) l.mesh.geometry = l.low; return [...this.far.map(q => q.o), ...more.filter(Boolean)]; }
  whole() { for (const q of this.far) q.o.visible = true; for (const l of this.lods || []) if (l.mesh.geometry === l.low) l.mesh.geometry = l.high; this.tick = 0; }      // before shadows are drawn: everything throws one, with its full shape
  trim() { this.trimmed = this.thin > 1; this.tick = 0; }      // look() works in the next picture
}
