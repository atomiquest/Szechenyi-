// The courtyard by ear. Everything is synthesised: bubbles (Minnaert resonances), falling water, wordless voices,
// wind, the city behind the walls, bare feet on wet stone. Nothing is downloaded.

const R = 22050;                                   // rate of the prepared loops
const RW = 44100;                                  // ... but the white one: the hiss of spray reaches past 10 kHz
const rnd = (a = 0, b = 1) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.min(b, Math.max(a, v));

// ------------------------------------------------------------------ loops
function noise(sec, kind) {                       // white | pink | brown, seamless enough after the crossfade in loopify()
  if (kind === 'white') { const n = Math.round(sec * RW), d = new Float32Array(n); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; return d; }      // nothing to fold: white has no seam
  const n = Math.round(sec * R), d = new Float32Array(n); let b0 = 0, b1 = 0, b2 = 0, br = 0;
  for (let i = 0; i < n; i++) {
    const w = Math.random() * 2 - 1;
    if (kind === 'pink') { b0 = 0.99765 * b0 + w * 0.0990460; b1 = 0.96300 * b1 + w * 0.2965164; b2 = 0.57000 * b2 + w * 1.0526913; d[i] = (b0 + b1 + b2 + w * 0.1848) * 0.2; }
    else if (kind === 'brown') { br = (br + 0.02 * w) / 1.02; d[i] = br * 3.5; } else d[i] = w;
  }
  return loopify(d, 0.35);
}
function loopify(d, sec) {                        // folds the tail over the head, so the loop point is inaudible
  const k = Math.round(sec * R), n = d.length - k, o = d.slice(0, n);
  for (let i = 0; i < k; i++) { const a = i / k; o[i] = d[i] * Math.sqrt(a) + d[n + i] * Math.sqrt(1 - a); }
  return o;
}
function level(d, rms) { let s = 0; for (const v of d) s += v * v; const k = rms / Math.sqrt(s / d.length + 1e-12); for (let i = 0; i < d.length; i++) d[i] *= k; return d; }

// Many small air bubbles: each is a decaying sine whose pitch rises a little as it nears the surface.
// pow: how unequal they are (3: a few loud ones over many faint ones, which tick; 1.5: a busy, even bubbling). tilt: how much louder the low ones are.
// soft: the share of the range, from its low end, over which they fade in, so that the loop's spectrum has no edge at f0.
function bubbles(sec, count, f0, f1, rise = 0.12, { pow = 3, tilt = 0.35, soft = 0 } = {}) {
  const n = Math.round(sec * R), d = new Float32Array(n);
  for (let k = 0; k < count; k++) {
    const u = Math.random(), f = f0 * Math.pow(f1 / f0, u), damp = 1.9 * (0.043 * f + 0.0014 * Math.pow(f, 1.5)), a = Math.pow(Math.random(), pow) * Math.pow(f0 / f, tilt) * (soft > 0 ? Math.min(1, u / soft) : 1), s = rise * damp * Math.random();
    const len = Math.min(n, Math.round(6.5 / damp * R)), t0 = Math.floor(Math.random() * n), w0 = 6.28318 * f / R, q = Math.exp(-damp / R), dw = w0 * s / R;
    // the pointer (x, y) turns by (wx, wy) each sample and shrinks by q; (wx, wy) itself turns by (cx, cy), which is the rise of the pitch
    let x = 1 / q, y = 0, wx = q * Math.cos(w0), wy = q * Math.sin(w0), j = t0; const cx = Math.cos(dw), cy = Math.sin(dw);
    for (let i = 0; i < len; i++) {
      const nx = x * wx - y * wy; y = x * wy + y * wx; x = nx; const mx = wx * cx - wy * cy; wy = wx * cy + wy * cx; wx = mx;
      d[j] += (i < 25 ? a * Math.min(1, i / R * 900) : a) * y; if (++j === n) j = 0;
    }
  }
  return d;
}

// Distant conversation without words: breathy pulses through three moving formants, in syllables and pauses.
function murmur(sec, people) {
  const n = Math.round(sec * R), d = new Float32Array(n);
  const V = [[700, 1150, 2500], [400, 1900, 2550], [300, 2200, 2950], [500, 900, 2400], [330, 800, 2300], [600, 1700, 2450], [450, 1400, 2300]];
  for (let p = 0; p < people; p++) {
    const low = Math.random() < 0.6, f0 = low ? rnd(95, 135) : rnd(175, 235), scale = low ? 1 : 1.14, gain = rnd(0.4, 1), y = [0, 0, 0, 0, 0, 0];
    let i = Math.floor(rnd(0, 1.5) * R), ph = 0, F = V[0].slice();
    while (i < n) {
      const phrase = 4 + Math.floor(Math.random() * 11), tone = rnd(0.92, 1.12);
      for (let q = 0; q < phrase && i < n; q++) {
        const len = Math.round(rnd(0.10, 0.24) * R), T = V[Math.floor(Math.random() * V.length)], amp = rnd(0.45, 1), bend = rnd(-0.10, 0.10);
        for (let j = 0; j < len && i < n; j++, i++) {
          const u = j / len, env = Math.sin(Math.PI * Math.pow(u, 0.6)) ** 1.6, pitch = f0 * tone * (1 - 0.13 * q / phrase + bend * u);
          ph += pitch / R; if (ph > 1) ph -= 1;
          const src = (ph < 0.36 ? Math.sin(Math.PI * ph / 0.36) ** 2 : 0) - 0.18 + (Math.random() - 0.5) * 0.34; let s = 0;
          for (let k = 0; k < 3; k++) {
            F[k] += (T[k] * scale - F[k]) * 0.0016;
            const w = 6.28318 * F[k] / R, r = 1 - (120 + 60 * k) * 3.14159 / R, a = y[k * 2], b = y[k * 2 + 1], o = src * (1 - r) + 2 * r * Math.cos(w) * a - r * r * b;
            y[k * 2 + 1] = a; y[k * 2] = o; s += o * [0.5, 1.5, 0.9][k];
          }
          d[i] += s * env * amp * gain;
        }
        if (Math.random() < 0.4) i += Math.round(rnd(0.03, 0.13) * R);
      }
      i += Math.round(rnd(0.7, 4.2) * R);
    }
  }
  return loopify(d, 0.6);
}

function courtyardEcho(ctx) {                      // walls 30 m away: a few distinct returns, then a dull tail
  const n = Math.round(1.9 * ctx.sampleRate), b = ctx.createBuffer(2, n, ctx.sampleRate);
  for (let c = 0; c < 2; c++) {
    const d = b.getChannelData(c); let lp = 0;
    for (let i = 0; i < n; i++) { const t = i / ctx.sampleRate, k = 0.55 * Math.exp(-t * 1.6) + 0.06; lp += ((Math.random() * 2 - 1) - lp) * k; d[i] = lp * Math.exp(-t * 3.4) * Math.min(1, t / 0.05) * 0.5; }
    for (const [t, a] of [[0.061, 0.5], [0.098, 0.38], [0.171, 0.42], [0.236, 0.22], [0.345, 0.16]]) { const o = Math.round((t + c * 0.0043) * ctx.sampleRate); for (let i = 0; i < 90; i++) d[o + i] += a * Math.exp(-i / 22) * (Math.random() * 2 - 1); }
  }
  return b;
}

// ------------------------------------------------------------------ sound
export class Sound {
  constructor(layout, { alone = false } = {}) { this.layout = layout; this.alone = alone;      // alone: no guests, so no voices and nobody who stirs the still water
    this.muted = false; this.ready = false; this.steam = 0.5; this.wind = 1; this._raw = null; this.volume = 0.9; }

  // Optional: builds the loops ahead of the first click, one per idle slice.
  async prepare() {
    if (this._raw) return this._raw;
    // The loops are long: at the rates they are played at, none comes round again inside 12 s (the hiss was a loop of 2.75 s, the bubbling one of 7 s, the
    // city's rumble one of 8 s, and each measured as a loop). white keeps its old strength per hertz over twice the band
    const make = { white: () => level(noise(13.0, 'white'), 0.2 * Math.SQRT2), pink: () => level(noise(14.8, 'pink'), 0.2), brown: () => level(noise(9.0, 'brown'), 0.2),
      small: () => level(bubbles(13.6, 11000, 450, 5000, 0.12, { pow: 1.5, tilt: -0.4, soft: 0.35 }), 0.12), large: () => level(bubbles(14.0, 3200, 240, 1300, 0.16, { pow: 1.6, tilt: 0 }), 0.12),
      lap: () => level(bubbles(13.0, 290, 170, 620, 0.22, { pow: 1.5 }), 0.1),
      talkA: () => level(murmur(13.7, 3), 0.1), talkB: () => level(murmur(11.3, 3), 0.1) };
    if (this.alone) { delete make.talkA; delete make.talkB; }
    return this._raw = (async () => { const o = {}; for (const k in make) { o[k] = make[k](); await new Promise(r => setTimeout(r, 0)); } return o; })();
  }

  // Call from a click or key press.
  async start(ctx) {
    if (this.ctx) { this.ctx.resume?.(); return; }
    const AC = globalThis.AudioContext || globalThis.webkitAudioContext; if (!ctx && !AC) return;
    try { this.ctx = ctx || new AC({ latencyHint: 'playback' }); } catch { return; }
    this.ctx.resume?.();
    const raw = await this.prepare(), C = this.ctx;
    this.buf = {}; for (const k in raw) { const b = C.createBuffer(1, raw[k].length, k === 'white' ? RW : R); b.copyToChannel(raw[k], 0); this.buf[k] = b; }
    this._graph(); this.ready = true;
    if (typeof document !== 'undefined' && !ctx) document.addEventListener('visibilitychange', () => { document.hidden ? C.suspend() : C.resume(); });
  }

  _graph() {
    const C = this.ctx, G = v => { const g = C.createGain(); g.gain.value = v; return g; }, F = (type, f, q = 0.7) => { const b = C.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; return b; };
    this._G = G; this._F = F;
    this.master = G(0); const comp = C.createDynamicsCompressor(); comp.threshold.value = -16; comp.ratio.value = 3; comp.attack.value = 0.01; comp.release.value = 0.3;
    this.master.connect(comp).connect(C.destination);
    this.air = F('lowpass', 9000, -3); this.air.connect(this.master);                       // steam between the visitor and the world. -3: no ridge below the cut-off
    this.near = G(1.0); this.near.connect(this.master);                                       // the visitor's own sounds stay clear
    this.room = C.createConvolver(); this.room.buffer = courtyardEcho(C); const wet = G(0.55); this.room.connect(wet).connect(this.air);
    const loop = (name, rate = 1) => { const s = C.createBufferSource(); s.buffer = this.buf[name]; s.loop = true; s.playbackRate.value = rate; s.start(0, rnd(0, s.buffer.duration * 0.9)); return s; };
    const chain = (...n) => { for (let i = 1; i < n.length; i++) n[i - 1].connect(n[i]); return n[n.length - 1]; };
    const place = (x, y, z, { ref = 3, roll = 1.1, send = 0.2, hrtf = true } = {}) => {
      const p = C.createPanner(); p.panningModel = hrtf ? 'HRTF' : 'equalpower'; p.distanceModel = 'inverse'; p.refDistance = ref; p.rolloffFactor = roll;
      if (p.positionX) { p.positionX.value = x; p.positionY.value = y; p.positionZ.value = z; } else p.setPosition(x, y, z);
      p.connect(this.air); const s = G(send); s.connect(this.room); const i = G(1); i.connect(p); i.connect(s); return i;
    };
    // slow random swell on a gain, made from the brown loop played very slowly
    const drift = (param, amount, rate = 0.012) => { const s = loop('brown', rate), g = G(amount * 3); s.connect(g).connect(param); };

    const L = this.layout, st = L.statues.filter(s => /^statue/.test(s.node));
    for (const s of st) {                                                                   // jets by the two statues
      const i = place(s.x + Math.sign(s.x) * 4.5, 0.2, s.z, { ref: 3.2, roll: 1.25, send: 0.16 }), h = G(0.60), m = G(0.34), b = G(0.64);
      chain(loop('white', rnd(0.92, 1.05)), F('bandpass', 3400, 0.45), h, i); drift(h.gain, 0.10, 0.05);
      chain(loop('pink', rnd(0.9, 1.1)), F('bandpass', 760, 0.5), m, i); chain(loop('small', rnd(0.8, 1)), b, i); chain(loop('large', 1.1), G(0.32), i);
    }
    const v = L.statues.find(s => /venus/.test(s.node)) || { x: 0, z: -10 };
    for (const dx of [-6, 0, 6]) {                                                          // water falling over the cascade's lip
      const i = place(v.x + dx, 0.6, v.z + 0.8, { ref: 2.6, roll: 1.2, send: 0.18, hrtf: dx === 0 });
      chain(loop('white', rnd(0.85, 1)), F('bandpass', 2100, 0.35), G(0.30), i); chain(loop('pink', rnd(0.8, 1)), F('bandpass', 420, 0.5), G(0.36), i); chain(loop('large', rnd(0.9, 1.15)), G(0.42), i); chain(loop('small', rnd(0.6, 0.8)), G(0.5), i);
    }
    for (const [x, z, r] of this.alone ? [] : [[44, 9, 0.62], [40, -12, 0.55], [-43, 6, 0.6], [4, 5, 0.5]]) {   // still water stirred by bathers
      const i = place(x, -0.1, z, { ref: 4, roll: 1, send: 0.06, hrtf: false }), g = G(0.34); chain(loop('large', r), g, i); chain(loop('small', r * 0.7), F('lowpass', 1800), G(0.16), i); drift(g.gain, 0.24, 0.09);
    }
    for (const [x, z, n, r] of this.alone ? [] : [[46, 6.5, 'talkA', 0.97], [38, -13, 'talkB', 1], [-41, 8, 'talkB', 0.94], [-37, -12, 'talkA', 1.03]]) {
      const i = place(x, 0.4, z, { ref: 3.2, roll: 1.05, send: 0.4, hrtf: false }), g = G(0.9); chain(loop(n, r), F('lowpass', 1700, 0.4), F('highpass', 260), g, i); drift(g.gain, 0.42, 0.04);
    }
    this.windG = G(0.05); const wf = F('bandpass', 420, 0.8), wh = F('bandpass', 1500, 2.2), whG = G(0.10);
    const ws = loop('pink', 0.8); chain(ws, wf, this.windG, this.air); chain(ws, wh, whG, this.windG); drift(wf.frequency, 190, 0.05); drift(this.windG.gain, 0.035, 0.07); drift(wh.frequency, 380, 0.06);
    this.cityG = G(0.085); chain(loop('brown', 0.7), F('lowpass', 105), this.cityG, this.master); chain(loop('pink', 0.45), F('bandpass', 260, 0.7), G(0.10), this.cityG);
    // in the pool
    this.poolG = G(0); chain(loop('lap', 1), F('lowpass', 1100), this.poolG, this.near); chain(loop('large', 0.7), F('lowpass', 900), G(0.35), this.poolG); drift(this.poolG.gain, 0.0, 0.05);
    this.swishG = G(0); this.swishF = F('bandpass', 500, 0.6); chain(loop('pink', 1.2), this.swishF, this.swishG, this.near); chain(loop('small', 0.6), G(0.5), this.swishG);
    this._level(1.6);
  }

  _level(sec = 0.25) { if (this.master) { const g = this.master.gain, t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(this.muted ? 0 : this.volume, t, sec / 3); } }
  setMuted(m) { this.muted = !!m; this._level(); }
  toggle() { this.setMuted(!this.muted); return this.muted; }
  setSteam(v) { this.steam = v; }                   // 0 clear air .. 1 thick steam around the visitor
  setWind(v) { this.wind = v; }

  update(camera, walker) {
    if (!this.ready) return; const C = this.ctx, t = C.currentTime, l = C.listener, p = camera.position, e = camera.matrixWorld.elements, k = 0.06;
    const set = (a, v) => a.setTargetAtTime(v, t, k);
    if (l.positionX) { set(l.positionX, p.x); set(l.positionY, p.y); set(l.positionZ, p.z); set(l.forwardX, -e[8]); set(l.forwardY, -e[9]); set(l.forwardZ, -e[10]); set(l.upX, e[4]); set(l.upY, e[5]); set(l.upZ, e[6]); }
    else { l.setPosition(p.x, p.y, p.z); l.setOrientation(-e[8], -e[9], -e[10], e[4], e[5], e[6]); }
    // thicker steam near the hot pools swallows the high end; low over the water it is thickest
    let s = this.steam; const P = this.layout.pools, d = Math.min(...['thermal', 'leisure'].map(n => Math.hypot(p.x - P[n].cx - P[n].side * 9, p.z - P[n].cz))), low = clamp(1.6 - p.y, 0, 1);
    s = clamp(s * (0.45 + 0.75 * clamp(1.4 - d / 22, 0, 1) + 0.25 * low), 0, 1);
    this.air.frequency.setTargetAtTime(19000 * Math.pow(0.36, s), t, 0.5);
    this.windG.gain.setTargetAtTime(0.05 * (0.35 + 0.65 * this.wind) * (walker?.inWater ? 0.6 : 1), t, 0.6);
    const w = walker?.inWater ? 1 : 0, m = +walker?.moving || 0;
    this.poolG.gain.setTargetAtTime(w * 0.55, t, 0.5); this.swishG.gain.setTargetAtTime(w * m * 0.10, t, 0.25); this.swishF.frequency.setTargetAtTime(380 + 420 * m, t, 0.3);
  }

  _burst(buf, { t = 0, dur = 0.1, attack = 0.002, gain = 0.3, type = 'bandpass', f = 1000, f2 = f, q = 1, rate = 1, pan = 0, send = 0.1 }) {
    const C = this.ctx, T = C.currentTime + t + 0.005, s = C.createBufferSource(); s.buffer = this.buf[buf]; s.loop = true; s.playbackRate.value = rate;
    const b = this._F(type, f, q), g = this._G(0); b.frequency.setValueAtTime(f, T); b.frequency.exponentialRampToValueAtTime(Math.max(30, f2), T + dur);
    g.gain.setValueAtTime(0.0001, T); g.gain.linearRampToValueAtTime(gain, T + attack); g.gain.exponentialRampToValueAtTime(0.0001, T + dur);
    s.connect(b).connect(g); let o = g; if (C.createStereoPanner) { o = C.createStereoPanner(); o.pan.value = pan; g.connect(o); }
    o.connect(this.near); const r = this._G(send); g.connect(r).connect(this.room); s.start(T, rnd(0, s.buffer.duration * 0.8)); s.stop(T + dur + 0.05);
  }

  // Bare foot: dull heel, soft slap, and on wet paving a thin film of water that tears off.
  step({ foot = 0, speed = 1.5, wet = 0.6, stone = false } = {}) {
    if (!this.ready || this.muted) return; const v = 2.4 * clamp(0.55 + speed * 0.22, 0.5, 1.25) * rnd(0.8, 1.1), pan = foot ? 0.14 : -0.14, k = stone ? 1.15 : 1;
    this._burst('brown', { dur: 0.09, gain: 0.55 * v, type: 'lowpass', f: 210 * k * rnd(0.9, 1.1), f2: 90, pan });
    this._burst('pink', { t: 0.012, dur: 0.055, gain: 0.30 * v, f: 780 * k * rnd(0.85, 1.2), f2: 480, q: 0.9, pan });
    this._burst('white', { t: 0.045 + rnd(0, 0.02), dur: 0.07 + 0.05 * wet, attack: 0.012, gain: 0.10 * v * wet, f: 2600 * rnd(0.8, 1.25), f2: 4200, q: 1.1, pan, send: 0.05 });
    if (wet > 0.55 && Math.random() < 0.6) this._burst('small', { t: 0.05, dur: 0.12, gain: 0.22 * v * wet, type: 'highpass', f: 500, rate: rnd(0.7, 1.1), pan, send: 0.05 });
  }

  // arg: the walker's event ({ strength, silent }) or nothing for a plain splash.
  splash(arg) {
    if (!this.ready || this.muted || arg?.silent) return; const s = clamp(arg?.strength ?? 0.6, 0.05, 1), big = s > 0.45, pan = rnd(-0.25, 0.25);
    if (big) this._burst('brown', { dur: 0.5, attack: 0.03, gain: 0.8 * s, type: 'lowpass', f: 320, f2: 80, pan });
    this._burst('pink', { t: 0.02, dur: 0.35 + 0.9 * s, attack: 0.03 + 0.05 * s, gain: 0.55 * s, f: 1300, f2: 420, q: 0.5, pan });
    this._burst('white', { t: 0.05, dur: 0.3 + 0.8 * s, attack: 0.06, gain: 0.16 * s, f: 4200, f2: 1800, q: 0.6, pan: -pan });
    this._burst('large', { t: 0.08, dur: 0.6 + 1.6 * s, attack: 0.08, gain: 1.0 * s, type: 'lowpass', f: 2400, f2: 900, pan });
    if (big) for (let i = 0; i < 7; i++) this._burst('small', { t: 0.4 + i * rnd(0.10, 0.22), dur: 0.10, gain: 0.35 * s * (1 - i / 9), type: 'highpass', f: 400, rate: rnd(0.6, 1.2), pan: rnd(-0.6, 0.6) });
  }

  // Somebody else close by (walkers.js): 'bare' wet feet, 'slipper', 'wade' through deep water, 'dip' of a foot into shallow water, 'stroke' of a
  // swimmer's arm. force about 1. Quiet, from where he is, no two alike, and two of a kind never at the same moment.
  other(kind, x, y, z, force = 1) {
    if (!this.ready || this.muted) return; const C = this.ctx, T = C.currentTime + 0.01, last = this.heard ||= {}; if (T - (last[kind] ?? -1) < 0.10) return; last[kind] = T;
    const p = C.createPanner(), out = this._G(1), echo = this._G(0.10), water = kind === 'wade' || kind === 'stroke' || kind === 'dip'; p.panningModel = 'equalpower'; p.distanceModel = 'inverse'; p.refDistance = water ? 2.2 : 1.5; p.rolloffFactor = 1.3;
    if (p.positionX) { p.positionX.value = x; p.positionY.value = y; p.positionZ.value = z; } else p.setPosition(x, y, z); out.connect(p).connect(this.air); out.connect(echo).connect(this.room);
    const v = force * rnd(0.7, 1.1), k = rnd(0.88, 1.14), hit = (buf, type, f, f2, q, gain, dur, attack = 0.002, at = 0, rate = 1) => { const s = C.createBufferSource(), b = this._F(type, f, q), g = this._G(0), t = T + at; s.buffer = this.buf[buf]; s.loop = true; s.playbackRate.value = rate; b.frequency.setValueAtTime(f, t); b.frequency.exponentialRampToValueAtTime(f2, t + dur);
      g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(gain * v, t + attack); g.gain.exponentialRampToValueAtTime(0.0001, t + dur); s.connect(b).connect(g).connect(out); s.start(t, rnd(0, s.buffer.duration * 0.8)); s.stop(t + dur + 0.05); };
    if (kind === 'bare') { hit('brown', 'lowpass', 220 * k, 95, 1, 0.85, 0.085); hit('pink', 'bandpass', 820 * k, 500, 0.9, 0.42, 0.06, 0.004, 0.012); hit('white', 'bandpass', 2700 * k, 4300, 1.1, 0.15, rnd(0.07, 0.12), 0.014, rnd(0.045, 0.065)); if (Math.random() < 0.5) hit('small', 'highpass', 500, 700, 0.7, 0.30, 0.12, 0.01, 0.05, rnd(0.7, 1.1)); }
    else if (kind === 'slipper') { hit('brown', 'lowpass', 190 * k, 90, 1, 0.70, 0.075); hit('pink', 'bandpass', 560 * k, 330, 0.8, 0.34, 0.05, 0.003, 0.008); if (Math.random() < 0.8) hit('pink', 'bandpass', 1350 * k, 900, 1.4, 0.22 * rnd(0.5, 1), 0.032, 0.002, rnd(0.20, 0.27)); }      // the sole claps against the heel as the foot goes on
    else if (kind === 'dip') { hit('pink', 'bandpass', 700 * k, 380, 0.6, 0.30, 0.22, 0.02); hit('large', 'lowpass', 1900, 800, 0.7, 0.60, 0.38, 0.03, 0.02, k); }
    else if (kind === 'wade') { hit('pink', 'bandpass', 430 * k, 300, 0.5, 0.20, rnd(0.6, 0.8), 0.22); hit('large', 'lowpass', 1100, 650, 0.7, 0.42, rnd(0.55, 0.8), 0.18, 0.05, 0.85 * k); }
    else { hit('pink', 'bandpass', 950 * k, 420, 0.5, 0.26, 0.30, 0.018); hit('white', 'bandpass', 3300 * k, 1900, 0.6, 0.05, 0.22, 0.03, 0.02); hit('large', 'lowpass', 2000, 800, 0.7, 0.70, rnd(0.45, 0.65), 0.05, 0.04, k); }
  }

  // A lamp comes on somewhere in the courtyard (evening.js). A small one only ticks. A floodlight: its relay clacks, the walls answer, and the
  // choke hums until the lamp has its full light. sec: how long that takes
  lamp([x, y, z], big = false, sec = 8) {
    if (!this.ready || this.muted) return; const C = this.ctx, T = C.currentTime + 0.01, p = C.createPanner(), out = this._G(1), echo = this._G(big ? 0.7 : 0.12); p.distanceModel = 'inverse'; p.refDistance = big ? 12 : 4; p.rolloffFactor = big ? 1 : 2.2;      // a small lamp is heard only from close by
    if (p.positionX) { p.positionX.value = x; p.positionY.value = y; p.positionZ.value = z; } else p.setPosition(x, y, z); out.connect(p).connect(this.air); out.connect(echo).connect(this.room);
    const hit = (buf, type, f, q, gain, dur, at = 0) => { const s = C.createBufferSource(), b = this._F(type, f, q), g = this._G(0), t = T + at; s.buffer = this.buf[buf]; s.loop = true; g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(gain, t + 0.0015); g.gain.exponentialRampToValueAtTime(0.0001, t + dur); s.connect(b).connect(g).connect(out); s.start(t, rnd(0, s.buffer.duration * 0.8)); s.stop(t + dur + 0.05); };
    if (!big) { hit('white', 'bandpass', rnd(1500, 2100), 1.8, 0.28, 0.022); return; }      // one soft, dull tick
    hit('brown', 'lowpass', 260, 0.8, 1.0, 0.11); hit('white', 'bandpass', 1500, 1.6, 0.75, 0.035); hit('white', 'bandpass', 2600, 2, 0.4, 0.03, 0.045);
    for (const [f, a] of [[100, 0.05], [200, 0.032], [300, 0.018], [600, 0.007]]) { const o = C.createOscillator(), g = this._G(0); o.frequency.value = f * 1.0007; g.gain.setValueAtTime(0.0001, T); g.gain.linearRampToValueAtTime(a, T + 0.25); g.gain.setTargetAtTime(a * 0.12, T + sec * 0.45, sec * 0.2); g.gain.setTargetAtTime(0.0001, T + sec * 1.4, sec * 0.25); o.connect(g).connect(out); o.start(T); o.stop(T + sec * 2.6); }
  }

  stop() { this.ctx?.close?.(); this.ctx = null; this.ready = false; }
}
