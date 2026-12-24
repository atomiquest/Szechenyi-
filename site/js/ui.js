// Title screen, captions, viewpoints, panel "Light and steam", touch controls. Plain DOM over the canvas; styles in ui.css, words in text.js.
import layout from './layout.js';
import { T, lang, onLang, t, say, both, num } from './text.js';
import { REFERENCE, NIGHT, hhmm } from './evening.js';

const FONTS = 'https://fonts.googleapis.com/css2?family=Forum&family=Golos+Text:wght@400;500&display=swap';
const TITLE_FONT = 'Forum, "Cormorant", "Palatino Linotype", Palatino, Georgia, serif';
const QUALITY = ['low', 'medium', 'high', 'max'], RAYS = ['off', 'reflections', 'full'];
const mb = b => num(b / 1e6, b < 1e7 ? 1 : 0);

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const k in props) { const v = props[k]; if (v == null || v === false) continue; if (k === 'class') e.className = v; else if (k === 'style') e.style.cssText = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e && k !== 'list' && k !== 'role') e[k] = v; else e.setAttribute(k, v === true ? '' : v); }
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c); return e;
}

export class UI {
  // views: [{ name, text }] with { ru, en } or plain strings, spots: [id from layout.js, or a plain name], state: { quality, density, wind, beams, exposure, spots[], showSources, sound }
  constructor({ onEnter, onView, onParam, onPhoto, onSave, onNightfall, views = [], spots = [], state = {}, root = document.body } = {}) {
    Object.assign(this, { onEnter, onView, onParam, onPhoto, onSave, onNightfall, views, state });
    this.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches; this.coarse = matchMedia('(pointer: coarse)').matches;
    this.running = false; this.timers = {}; this.words = [];
    if (!document.querySelector('link[data-bath-fonts]')) document.head.append(el('link', { rel: 'stylesheet', href: FONTS, 'data-bath-fonts': '' }));
    this.root = el('div', { class: 'ui' }); root.append(this.root); document.getElementById('first')?.remove(); this._word(() => { this.root.lang = lang; });
    if (this.coarse) { this.root.classList.add('is-touch'); document.documentElement.classList.add('touch'); for (const n of ['gesturestart', 'gesturechange']) document.addEventListener(n, e => e.preventDefault(), { passive: false }); }      // no zooming of the page
    this._title(); this._hud(spots); this._keys();
    onLang(() => { for (const f of this.words) f(); if (this.running) this._current(this.current || 0); });
  }
  _word(f) { this.words.push(f); f(); }
  _t(node, key, prop = 'textContent', ...args) { this._word(() => { const v = t(key, ...args); if (prop in node) node[prop] = v; else node.setAttribute(prop, v); }); return node; }
  // Where things come from. The licences of the scan of the bath (CC BY 4.0) and of the map (ODbL) ask for this line.
  _credit() {
    const a = (href, text) => el('a', { href, target: '_blank', rel: 'noopener', lang: 'en', textContent: text });
    return el('p', { class: 'credit' },
      this._t(el('span'), 'credit.bath'), ' ', a('https://sketchfab.com/3d-models/szechenyi-gyogyfurdo-f8d37d8b04ab47b49c9c52f71fff3d5b', 'Széchenyi Gyógyfürdő'), ' ', this._t(el('span'), 'credit.by'), ' ', a('https://sketchfab.com/szendefikft', 'szendefikft'), ' (', a('https://creativecommons.org/licenses/by/4.0/', 'CC BY 4.0'), '), ',
      a('https://www.openstreetmap.org/copyright', '© OpenStreetMap'), '. ', this._t(el('span'), 'credit.statues'), ' ', a('https://threedscans.com/', 'Three D Scans'));
  }
  _later(name, ms, fn) { clearTimeout(this.timers[name]); this.timers[name] = setTimeout(fn, ms); }

  // ---------------------------------------------------------------- title screen
  _title() {
    this.beam = el('canvas', { class: 'title-beam' }); this.fogA = el('canvas', { class: 'title-fog a' }); this.fogB = el('canvas', { class: 'title-fog b' });
    this.h1 = el('h1', {}, [0, 1].flatMap(i => [i ? ' ' : null, el('span', { class: 'line' }, this._t(el('span'), 'title.' + i))]));
    this.bar = this._t(el('div', { class: 'title-bar', role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': 100 }, el('i')), 'loading', 'aria-label');
    this.loadText = el('p', { class: 'title-load' }); this._word(() => this._loadWords());
    this.enterBtn = this._t(el('button', { class: 'enter', type: 'button', hidden: true, onclick: () => this._enter() }), 'enter');
    this.slot = el('div', { class: 'title-slot' }, this.bar, this.loadText, this.enterBtn);
    this.title = el('div', { class: 'title' }, el('div', { class: 'title-air', 'aria-hidden': 'true' }, this.beam, this.fogA, this.fogB), el('div', { class: 'title-text' }, this.h1, this._t(el('p', { class: 'title-intro' }), 'intro'), this.slot), this._credit());
    this.root.append(this.title); this._fogTiles();
    const draw = () => this._drawBeam(); this._onResize = () => { if (!this.running) this._later('beam', 80, draw); };
    const again = () => { if (!this.running) draw(); };                          // the shadows in the steam belong to these very letters
    addEventListener('resize', this._onResize); this._word(() => { again(); document.fonts?.load?.('80px Forum', this.h1.textContent).then(again, again); }); document.fonts?.ready?.then(again);
  }
  // Two tiles of soft noise that slide over the beam: moving steam in fixed light.
  _fogTiles() {
    const S = 256, make = (cv, seed) => {
      cv.width = cv.height = S; const c = cv.getContext('2d'), im = c.createImageData(S, S); let s = seed; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647, oct = [];
      for (const n of [4, 8, 16, 32]) { const g = Float32Array.from({ length: n * n }, rnd); oct.push([n, g]); }
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        let v = 0, a = 0.5; for (const [n, g] of oct) { const u = x / S * n, w = y / S * n, i = u | 0, j = w | 0, f = u - i, h = w - j, p = f * f * (3 - 2 * f), q = h * h * (3 - 2 * h), G = (a1, b1) => g[(b1 % n) * n + a1 % n]; v += a * ((G(i, j) * (1 - p) + G(i + 1, j) * p) * (1 - q) + (G(i, j + 1) * (1 - p) + G(i + 1, j + 1) * p) * q); a *= 0.55; }
        const k = Math.min(1, Math.max(0, (v - 0.32) * 2.1)), o = (y * S + x) * 4; im.data[o] = 118 + 137 * k; im.data[o + 1] = 122 + 133 * k; im.data[o + 2] = 130 + 125 * k; im.data[o + 3] = 255;
      }
      c.putImageData(im, 0, 0);
    }; make(this.fogA, 4711); make(this.fogB, 90210);
  }
  // The title stands in a floodlight: every letter throws its shadow into the steam, the way the statue does outside.
  _drawBeam() {
    const W = innerWidth, H = innerHeight, k = Math.min(1, 900 / Math.max(W, H)), w = Math.ceil(W * k), h = Math.ceil(H * k), cv = this.beam; cv.width = w; cv.height = h;
    const c = cv.getContext('2d'), t = this.h1.getBoundingClientRect(); if (!t.width) return;
    const lx = (t.left + t.width * 0.30) * k, foot = this.coarse && W < 700 && this.title.lastChild.getBoundingClientRect().top, ly = Math.min(H * 0.985, t.bottom + H * 0.42, foot > t.bottom ? foot - 12 : H) * k, R = Math.hypot(w, h);
    const sky = c.createLinearGradient(0, 0, 0, h); sky.addColorStop(0, '#060e19'); sky.addColorStop(0.62, '#0a1826'); sky.addColorStop(1, '#0a202b'); c.fillStyle = sky; c.fillRect(0, 0, w, h);
    const cone = document.createElement('canvas'); cone.width = w; cone.height = h; const d = cone.getContext('2d');
    const g = d.createRadialGradient(lx, ly, 0, lx, ly, R * 0.98);
    for (const [o, a] of [[0, 1], [0.02, 0.95], [0.08, 0.78], [0.2, 0.62], [0.36, 0.46], [0.55, 0.3], [0.75, 0.15], [0.9, 0.06], [1, 0]]) g.addColorStop(o, `rgba(255,${Math.round(188 + 4 * o)},${Math.round(112 + 40 * o)},${Math.min(1, a * 1.18)})`);
    d.fillStyle = g; d.fillRect(0, 0, w, h);
    if (d.createConicGradient) {                    // soft edges of the beam
      d.globalCompositeOperation = 'destination-in'; const q = d.createConicGradient(-Math.PI, lx, ly), A = x => x / 360;
      for (const [o, a] of [[0, 0.03], [A(28), 0.10], [A(58), 0.92], [A(80), 1], [A(112), 1], [A(140), 0.80], [A(166), 0.10], [A(180), 0.03], [1, 0.03]]) q.addColorStop(o, `rgba(0,0,0,${a})`);
      d.fillStyle = q; d.fillRect(0, 0, w, h); d.globalCompositeOperation = 'source-over';
    }
    const two = () => { const m = document.createElement('canvas'); m.width = w; m.height = h; return m; }; let a = two(), b = two(); const m = a.getContext('2d');
    const cs = getComputedStyle(this.h1), size = parseFloat(cs.fontSize) * k; m.font = `${cs.fontWeight} ${size}px ${TITLE_FONT}`; m.textBaseline = 'alphabetic'; m.fillStyle = '#000';
    if ('letterSpacing' in m) m.letterSpacing = (parseFloat(cs.letterSpacing) || 0) * k + 'px';
    for (const s of this.h1.querySelectorAll('.line > span')) { const r = s.getBoundingClientRect(), f = m.measureText(s.textContent), asc = f.fontBoundingBoxAscent, desc = f.fontBoundingBoxDescent; m.fillText(s.textContent, r.left * k, (r.top + r.height / 2) * k + (asc - desc) / 2); }
    // average of ever larger copies about the lamp, doubled each time: 2^11 copies in 11 draws
    let f = 1.0009; for (let i = 0; i < 11; i++) {
      const n = b.getContext('2d'), far = i < 8 ? 0.5 : [0.46, 0.40, 0.32][i - 8]; n.setTransform(1, 0, 0, 1, 0, 0); n.globalCompositeOperation = 'source-over'; n.clearRect(0, 0, w, h); n.globalAlpha = 1 - far; n.drawImage(a, 0, 0);
      n.globalCompositeOperation = 'lighter'; n.globalAlpha = far; n.setTransform(f, 0, 0, f, lx * (1 - f), ly * (1 - f)); n.drawImage(a, 0, 0); f *= f; [a, b] = [b, a];
    }
    d.globalCompositeOperation = 'destination-out'; for (const o of [1, 1, 0.8]) { d.globalAlpha = o; d.drawImage(a, 0, 0); }
    c.globalCompositeOperation = 'lighter'; c.drawImage(cone, 0, 0);
  }

  setProgress(loaded, total) {
    const p = total > 0 ? Math.min(1, loaded / total) : 0; this.progress = p;
    this.title.style.setProperty('--lit', (0.10 + 0.62 * p).toFixed(3)); this.bar.firstChild.style.transform = `scaleX(${p.toFixed(4)})`; this.bar.setAttribute('aria-valuenow', Math.round(p * 100));
    this._load = [p, loaded, total]; this._loadWords();
  }
  _loadWords() {
    const [p, a, b] = this._load || [], n = Math.floor(p * 100), E = this._error;
    this.loadText.textContent = E ? say(E.text) || t(E.gl ? 'errorGl' : 'errorLoad') : !this._load ? t('loading') : p >= 1 ? t('lampsOn') : b > 1e5 ? t('loadingSize', n, mb(a), mb(b)) : t('loadingPart', n);
  }
  ready() {
    this.setProgress(1, 1); this.title.style.setProperty('--lit', 1); this.title.classList.add('is-ready'); this.bar.hidden = this.loadText.hidden = true; this.enterBtn.hidden = false;
    this.isReady = true;
    if (!this.coarse && (window.top === window || navigator.userActivation?.hasBeenActive) && !this.title.contains(document.activeElement)) this.enterBtn.focus({ preventScroll: true, focusVisible: false });
  }
  error(e, text) {
    const m = String(e?.message || e || ''), gl = /webgl/i.test(m);
    this.root.append(this.title); this.title.classList.remove('is-gone'); this.title.hidden = this.title.inert = false; this.bar.hidden = true; this.enterBtn.hidden = true; this.loadText.hidden = false; this.loadText.setAttribute('role', 'alert');
    this._error = { text, gl }; this._loadWords();
    this.slot.querySelector('.retry')?.remove(); if (!gl) this.slot.append(this._t(el('button', { class: 'enter retry', type: 'button', onclick: () => location.reload() }), 'retry'));
  }
  _enter() {
    if (this.running) return; this.running = true; if (!this.coarse) this.walker?.engage(); this.enterBtn.blur(); this.title.inert = true; this.title.classList.add('is-gone'); this.hud.hidden = false; removeEventListener('resize', this._onResize);
    this._later('title', this.reduced ? 0 : 1500, () => { this.title.hidden = true; });
    if (this.coarse) this.showHints(10000);         // a small screen: first how to move, then what one sees
    this._current(0); this.onEnter?.(); if (!this.coarse) this.showHints(12000); this._wake(9000);
  }

  // ---------------------------------------------------------------- heads-up layer
  _hud(spots) {
    const S = this.state, P = (n, v) => { S[n] = v; this.onParam?.(n, v); };
    this.veil = el('div', { class: 'veil', 'aria-hidden': 'true' });
    this.hints = this._t(el('div', { class: 'hints plate', role: 'note' }), 'controls', 'aria-label'); this._word(() => this._hintText());
    this.cap = el('p', { class: 'caption', role: 'status' }); this._word(() => this._capWords());
    this.relook = el('button', { class: 'relook', type: 'button', hidden: true, onclick: () => this.walker?.engage() }, this._t(el('span'), 'relook'), this._t(el('small'), 'relookNote'));
    this.btnWater = el('button', { class: 'act', type: 'button', hidden: true, onclick: () => this.walker?.toggleWater() }, el('kbd', { textContent: 'E' }), this.waterText = el('span')); this._word(() => this._waterWords());
    this.btnWave = el('button', { class: 'act', type: 'button', 'aria-pressed': 'false' }, el('kbd', { textContent: 'F' }), this._t(el('span'), 'arms')); if (!this.coarse) this._t(this.btnWave, 'armsTip', 'title');
    const wave = on => { this.walker?.setWave(on, 'button'); this.btnWave.setAttribute('aria-pressed', on); }; this._wave = wave;
    this.btnWave.addEventListener('pointerdown', e => { try { this.btnWave.setPointerCapture(e.pointerId); } catch { /* synthetic */ } wave(true); });
    let down = 0; this.btnWave.addEventListener('pointerdown', () => { down = performance.now(); clearTimeout(this.timers.wave); });
    for (const t of ['pointerup', 'pointercancel', 'lostpointercapture', 'blur']) this.btnWave.addEventListener(t, () => { if (this.coarse && t === 'pointerup' && performance.now() - down < 400) { down = 0; this._later('wave', 3200, () => wave(false)); } else if (down || !this.coarse) wave(false); });      // a tap: three seconds; as long as one likes while the finger stays
    this.btnWave.addEventListener('keydown', e => { if (!e.repeat && (e.code === 'Space' || e.code === 'Enter')) wave(true); }); this.btnWave.addEventListener('keyup', () => wave(false)); this.btnWave.addEventListener('contextmenu', e => e.preventDefault());

    // nightfall: a button that starts and stops the clock and shows its time while it runs
    this.btnDusk = el('button', { class: 'act dusk', type: 'button', 'aria-pressed': 'false', onclick: () => this.onNightfall?.() }, el('kbd', { textContent: 'N' }), this.duskText = el('span')); this._t(this.btnDusk, 'nightfallTip', 'title');

    // ray-traced photo: a button that starts it, and a strip that shows how far the picture has come
    this.btnPhoto = el('button', { class: 'act', type: 'button', hidden: true, onclick: () => this.onPhoto?.() }, el('kbd', { textContent: 'P' }), this._t(el('span'), 'photo')); this._t(this.btnPhoto, 'photoTip', 'title');
    this.photoCount = el('span', { class: 'count' }); this.photoBar = el('i');
    this.photoSave = this._t(el('button', { type: 'button', hidden: !this.onSave, onclick: () => this.onSave?.() }), 'photoSave');
    this.photoStrip = el('div', { class: 'photo plate', hidden: true, role: 'status' }, el('div', { class: 'photo-line', 'aria-hidden': 'true' }, this.photoBar), this._t(el('span', { class: 'name' }), 'photo'), this.photoCount, this.photoSave,
      el('button', { type: 'button', onclick: () => this.onPhoto?.() }, this._t(el('span'), 'photoBack'), this.coarse ? null : el('kbd', { textContent: 'P' })));

    this.viewBtns = this.views.map((v, i) => { const b = el('button', { type: 'button', onclick: () => this.go(i) }); this._word(() => { b.textContent = say(v.name); }); return this.coarse ? b : this._t(b, 'placeKey', 'title', i + 1); });
    this.strip = el('div', { class: 'views-scroll' }, this.viewBtns); const strip = el('div', { class: 'views-strip' }, this.strip);
    this.places = this._t(el('button', { class: 'places', type: 'button', 'aria-expanded': 'true', onclick: () => { this._wake(9000); this.viewBtns[this.current || 0]?.focus({ preventScroll: true }); } }), 'places');
    this.viewsNav = this._t(el('nav', { class: 'views' }, strip, this.places), 'placesAll', 'aria-label');
    this.dock = el('div', { class: 'dock' }, this.cap, el('div', { class: 'acts' }, this.btnWater, this.btnWave, this.btnDusk, this.btnPhoto), this.viewsNav);

    // panel
    const slider = (name, min, max, step, fmt, { get = v => v, set = v => v, home = 1 } = {}) => {      // home: where a double click leads
      const out = el('output'), inp = el('input', { type: 'range', min, max, step }), show = () => { const v = +inp.value, f = (v - min) / (max - min); inp.style.setProperty('--f', f); out.textContent = fmt(v); inp.setAttribute('aria-valuetext', fmt(v)); };
      inp.value = get(S[name] ?? set(home)); this._word(show); inp.addEventListener('input', () => { show(); P(name, set(+inp.value)); });
      inp.addEventListener('dblclick', () => { inp.value = get(home); show(); P(name, home); });
      const adj = on => { this.panel.classList.toggle('is-adjusting', on); row.classList.toggle('is-held', on); }; inp.addEventListener('pointerdown', () => adj(true)); for (const t of ['pointerup', 'pointercancel', 'blur', 'change']) inp.addEventListener(t, () => adj(false));
      const row = el('label', { class: 'slider' }, this._t(el('span'), name), out, inp); this.sync[name] = v => { inp.value = get(v); show(); }; return row;
    }; this.sync = {};
    const pct = v => t('percent', Math.round(v * 100)), ev = v => (Math.abs(v) < 0.05 ? '0' : (v > 0 ? '+' : '−') + num(Math.abs(v), 1));
    const check = (key, on, fn, cls = '', style) => { const i = el('input', { type: 'checkbox', checked: on }); i.addEventListener('change', () => fn(i.checked)); const l = el('label', { class: 'check ' + cls, style }, i, el('i', { 'aria-hidden': 'true' }), this._t(el('span'), key)); l.input = i; return l; };
    S.spots ||= spots.map(() => true);
    const lamps = spots.map((n, i) => { const c = layout.spots[i]?.color || [1, 0.8, 0.55]; return check(T.en.spot[n] ? 'spot.' + n : n, S.spots[i] !== false, v => { S.spots[i] = v; this.onParam?.('spot' + i, v); }, 'lamp', `--beam: rgb(${c.map(x => Math.round(255 * Math.pow(x, 0.6))).join(' ')})`); });
    const q = el('fieldset', { class: 'quality' }, this._t(el('legend'), 'quality'), el('div', { class: 'seg' }, QUALITY.map(id => el('label', {}, el('input', { type: 'radio', name: 'bath-quality', value: id, checked: S.quality === id, onchange: () => P('quality', id) }), this._t(el('span'), 'level.' + id)))));
    this.rayNote = el('p', { class: 'note' }); this._word(() => this._rayWords());
    this.rayBox = el('fieldset', { class: 'quality rays', hidden: true }, this._t(el('legend'), 'rays'), el('div', { class: 'seg' }, RAYS.map(id => el('label', {}, el('input', { type: 'radio', name: 'bath-rays', value: id, checked: (S.rays || 'off') === id, onchange: () => P('rays', id) }), this._t(el('span'), 'rayLevel.' + id)))), this.rayNote);
    this.fps = el('p', { class: 'fps' }); this._word(() => this._fpsWords());
    this.soundBox = check('sound', S.sound !== false, v => P('sound', v), 'plain');
    const full = document.fullscreenEnabled ? el('button', { class: 'text', type: 'button', onclick: () => this._fullscreen() }) : null; this.fullBtn = full;
    if (full) { const f = () => { full.textContent = t(document.fullscreenElement ? 'fullOff' : 'fullOn'); }; this._word(f); document.addEventListener('fullscreenchange', f); }
    this.panel = el('section', { class: 'panel plate', id: 'bath-panel', hidden: true },
      el('header', {}, this._t(el('h2'), 'panel'), this._t(el('button', { class: 'close', type: 'button', onclick: () => this.togglePanel(false) }, el('i', { 'aria-hidden': 'true' })), 'close', 'aria-label')),
      slider('clock', REFERENCE, NIGHT, 0.25, v => hhmm(Math.max(v, REFERENCE + 1)), { home: REFERENCE }), slider('density', 0, 2.5, 0.05, pct), slider('wind', 0, 3, 0.05, pct), slider('beams', 0, 2.5, 0.05, pct),
      slider('exposure', -2, 2, 0.1, ev, { get: v => Math.log2(v || 1), set: v => 2 ** v }),
      el('fieldset', { class: 'lamps' }, this._t(el('legend'), 'lamps'), el('div', { class: 'grid' }, lamps)),
      check('sources', !!S.showSources, v => P('showSources', v), 'plain'), this.rayBox, q,
      this.coarse ? null : el('fieldset', { class: 'mouse' }, this._t(el('legend'), 'mouseLook'), slider('sensitivity', 0.3, 3, 0.05, pct), check('invertY', !!S.invertY, v => P('invertY', v), 'plain')), el('div', { class: 'row' }, this.soundBox, full), this.fps, this._credit());
    this._t(this.panel, 'panel', 'aria-label');
    this.panelBtn = el('button', { class: 'open-panel', type: 'button', 'aria-expanded': 'false', 'aria-controls': 'bath-panel', onclick: () => this.togglePanel() }, this._t(el('span'), 'panel'), this.coarse ? null : el('kbd', { textContent: 'L' }));
    this.stickEl = el('div', { class: 'stick', hidden: true, 'aria-hidden': 'true' }, el('i'));
    this.zoomBtn = this._t(el('button', { class: 'zoomed', type: 'button', hidden: true, onclick: () => this.walker?.unzoom() }), 'zoomBack', 'aria-label');
    this.hud = el('div', { class: 'hud', hidden: true }, this.stickEl, this.hints, this.zoomBtn, this.relook, this.photoStrip, this.dock, this.panelBtn, this.panel); this.root.append(this.veil, this.hud); this.root.append(this.title);
    // the row of places comes back when the pointer nears the bottom edge
    addEventListener('pointermove', e => { if (e.pointerType !== 'touch' && !e.buttons && e.clientY > innerHeight * 0.74) this._wake(5000); }, { passive: true });
    this.dock.addEventListener('focusin', () => this._wake(9000));
  }
  _hintText() {                                    // E and F are named on their own buttons
    const K = k => el('kbd', { textContent: k }), row = (k, ...t) => el('li', {}, el('span', { class: 'k' }, k.map(K)), el('span', {}, t));
    this.hints.replaceChildren(this.coarse ? el('ul', { class: 'touch' }, el('li', { class: 'walk', textContent: t('touchWalk') }), el('li', { class: 'look', textContent: t('touchLook') }), el('li', { class: 'pinch', textContent: t('touchPinch') }))
      : el('ul', {}, row(['W', 'A', 'S', 'D'], t('hintWalk')), row([t('mouse')], t('hintLook')), row([t('right')], t('hintZoom')), row([`1–${this.views.length || 6}`], t('hintPlaces')), row(['L'], t('hintPanel')), row(['N'], t('hintNightfall')), this.hasRays ? row(['P'], t('hintPhoto')) : null, row(['Esc'], t('hintFree')), row(['H'], t('hintHelp') + ' ', K('M'), ' ' + t('hintSound'))));
  }
  _keys() {
    addEventListener('keydown', e => {
      if (!this.running && this.isReady && e.code === 'Enter' && !e.target?.closest?.('button, a')) { this._enter(); return; }
      if (!this.running || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      if (e.code === 'Escape' && !this.panel.hidden) { this.togglePanel(false); return; }
      if (e.code === 'KeyL') this.togglePanel();
      else if (e.code === 'KeyH') this.hints.classList.contains('is-on') ? this.hideHints() : (this.showHints(0), this._recap());
      else if (e.code === 'KeyM') { this.soundBox.input.click(); this.flash(both(this.state.sound ? 'soundOn' : 'soundOff')); }
      else { const n = /^(?:Digit|Numpad)([1-9])$/.exec(e.code); if (n && this.views[n[1] - 1]) this.go(n[1] - 1); }
    });
  }
  _fullscreen() { try { const p = document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); p?.catch?.(() => this.fullBtn?.remove()); } catch { this.fullBtn?.remove(); } }

  togglePanel(on = this.panel.hidden) {
    this.panel.hidden = !on; this.panelBtn.setAttribute('aria-expanded', on); this.root.classList.toggle('has-panel', on);
    if (on) { this.hideHints(); this.walker?.disengage(); this.panel.scrollTop = 0; this.panel.querySelector('.close').focus({ preventScroll: true }); if (!this.coarse) this.evening?.load?.(); }      // the slider "Time of day" then answers at once
    else if (!this.coarse && this.walker) { document.activeElement?.blur?.(); this.walker.engage(); } else this.panelBtn.focus({ preventScroll: true });
    this._steer();
  }
  // While the mouse steers the head, the buttons at the edges step back. When it is free, a note says how to take it again.
  _steer() {
    const w = this.walker, on = !!w?.steering; this.root.classList.toggle('is-steering', on && !this.coarse);
    this.relook.hidden = this.coarse || !this.running || on || !this.panel.hidden || !w || this.inPhoto;
    if (!on && this.running && !this.coarse) this._wake(60000);
  }
  // Ray tracing is offered once the main module says that this browser can do it.
  offerRays() { this.hasRays = true; this.rayBox.hidden = false; this.btnPhoto.hidden = this.coarse; this._hintText(); }
  // state: a number 0..1 while it loads, 'build', 'fail' or null
  rays(level, state = null) { if (level) { this.state.rays = level; const r = this.rayBox.querySelector(`input[value="${level}"]`); if (r) r.checked = true; } this._ray = state; this._rayWords(); }
  _rayWords() { const s = this._ray; this.rayNote.textContent = typeof s === 'number' ? t('raysLoading', Math.round(s * 100)) : s === 'build' ? t('raysBuild') : s === 'fail' ? t('raysFail') : t('raysNote'); }
  // n: finished passes of the photo, m: how many make a clean picture; null when photo mode ends
  photo(n, m = 256) {
    const on = n != null; if (on !== !!this.inPhoto) { this.inPhoto = on; this.photoStrip.hidden = !on; this.root.classList.toggle('in-photo', on); if (on) { this.hideHints(); this.cap.classList.remove('is-on'); } this._steer(); }
    if (on) { if (!this._note) this.photoCount.textContent = t('photoPass', n, m); this.photoBar.style.transform = `scaleX(${Math.min(1, n / m)})`; }
  }
  photoNote(key) { this._note = true; this.photoCount.textContent = t(key); this._later('note', 2600, () => { this._note = false; }); }
  // name: the graphics chip as the driver calls it
  gpuNote(name) {
    const make = () => el('div', { class: 'gpu-note' }, el('b', { textContent: t('gpuTitle', name) }), el('p', { textContent: t('gpuNote') }));
    this.title.querySelector('.title-text').append(make()); this.panel.insertBefore(make(), this.fps);
  }
  showHints(ms = 12000) {
    if (this.coarse) { const top = this.btnDusk.parentNode.getBoundingClientRect().top; if (top > 0) this.hints.style.bottom = `${innerHeight - top + 16}px`; }      // above the buttons: in the water there is one more, on a narrow phone in a second row
    this.hints.classList.add('is-on'); clearTimeout(this.timers.hints); if (ms) this._later('hints', ms, () => this.hideHints()); }
  hideHints() { this.hints.classList.remove('is-on'); clearTimeout(this.timers.hints); if (this._held) { this._held = false; this._recap(); } }
  _wake(ms = 6000) { this.viewsNav.classList.remove('is-away'); this.root.classList.remove('is-idle'); this.places.setAttribute('aria-expanded', 'true'); this._later('views', ms, () => { if (this.dock.contains(document.activeElement) && document.activeElement?.matches(':focus-visible')) return this._wake(ms); this.viewsNav.classList.add('is-away'); this.root.classList.add('is-idle'); this.places.setAttribute('aria-expanded', 'false'); }); }
  _current(i) { this.current = i; this.viewBtns.forEach((b, k) => k === i ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')); const b = this.viewBtns[i]; if (b) this.strip.scrollTo?.({ left: b.offsetLeft - (this.strip.clientWidth - b.offsetWidth) / 2, behavior: this.reduced ? 'auto' : 'smooth' }); }

  // Goes to viewpoint i through a breath of steam (a plain cut with reduced motion).
  go(i) { if (this.coarse && this.running) { this._held = false; this.hideHints(); } this._current(i); this._wake(6000); this.through(() => this.onView?.(i)); }
  // Does something while the picture is hidden behind that steam. Two changes in quick succession (a place and the clock) are both done, in their order.
  through(change) {
    if (this.reduced) { change(); return; }
    (this._changes ||= []).push(change); this.veil.classList.add('is-on');
    this._later('veil', 260, () => { const all = this._changes; this._changes = []; for (const f of all) try { f(); } catch (e) { console.error(e); }
      requestAnimationFrame(() => requestAnimationFrame(() => this.veil.classList.remove('is-on'))); setTimeout(() => this.veil.classList.remove('is-on'), 400); });
  }
  // text: { ru, en } or a plain string
  caption(text, ms) {
    if (this.coarse && text && this.hints.classList.contains('is-on')) { this._text = this._cap = text; this._held = true; this.cap.classList.remove('is-on'); return; }      // one plate at a time
    this._said = performance.now();
    this._text = this._cap = text; const s = this._capWords(); this.cap.classList.toggle('is-on', !!s);
    if (s) this._later('cap', ms ?? 5000 + s.length * 70, () => this.cap.classList.remove('is-on'));
  }
  _capWords() { let s = say(this._cap); if (this.coarse) s = s.replace(/\s*\(F\)/g, ''); return this.cap.textContent = s; }     // no keyboard, no key names
  _recap() { if (this._text) this.caption(this._text); }
  flash(text) { const keep = this._text; this.caption(text, 2200); this._text = keep; }
  setFps(n) { this._fps = Math.round(n); this._fpsWords(); }
  _fpsWords() { this.fps.textContent = this._fps == null ? '' : t('fps', this._fps); }
  setParam(name, v) { this.state[name] = v; this.sync[name]?.(v); }      // show a value that was changed elsewhere
  setCurrentView(i) { this._current(i); }
  hide(all = true) { this.root.classList.toggle('is-hidden', all); this.title.hidden = true; }
  show() { this.root.classList.remove('is-hidden'); }

  // Connects the on-screen buttons, the stick and the prompts to the walker.
  bindWalker(w) {
    this.walker = w;
    const near = () => { this.btnWater.hidden = !w.inWater && !w.nearPool; this._waterWords(); };
    w.on('lock', () => this._steer()); w.on('lockRefused', () => this._steer()); this._steer();
    w.on('near', near); w.on('enterWater', near); w.on('leaveWater', near); w.on('teleport', near); near();
    w.on('noExit', e => { const keep = this._text; this.caption(t('waterFar')[e?.side] ?? t('waterFarAny'), 3200); this._text = keep; });      // E in the water, no way out within reach: say which way the steps are
    w.on('stick', s => { this.stickEl.hidden = !s.active; if (s.active) { this.stickEl.style.transform = `translate(${s.x0}px, ${s.y0}px)`; this.stickEl.firstChild.style.transform = `translate(${s.dx * 44}px, ${s.dy * 44}px)`; this.stickEl.classList.toggle('is-fast', !!s.full); } });
    w.on('zoom', z => { this.zoomBtn.hidden = !(z > 0); this.zoomBtn.textContent = `${num(1 / (1 - 0.6 * z), 1)}\u00d7`; });
    if (this.coarse) {
      // a touch on the picture closes the panel; whoever moves has understood the hints, and has read the words by then
      w.dom.addEventListener('pointerdown', () => { if (!this.panel.hidden) this.togglePanel(false); if (this.hints.classList.contains('is-on')) this._later('hints', 1500, () => this.hideHints()); else if (performance.now() - (this._said || 0) > 6000) this._later('cap', 900, () => this.cap.classList.remove('is-on')); });
      const fit = () => { this.strip.classList.toggle('is-long', this.strip.scrollWidth > this.strip.clientWidth + 4); if (this.running) this._current(this.current || 0); }; addEventListener('resize', () => this._later('fit', 250, fit)); w.on('teleport', () => this._later('fit', 60, fit));
    }
    return this;
  }
  // The clock of the evening: the slider follows it, the button shows the time while it runs, and a few words say what happens.
  bindEvening(e) {
    this.evening = e; let on = false, said = -1, playing = false, stood = null, led = true; const show = () => {
      const run = e.playing || e.waiting, now = hhmm(e.clock); this.sync.clock?.(e.clock); this.state.clock = e.clock; this.duskText.textContent = e.waiting ? t('nightfallWait') : run ? now : t('nightfall'); this.btnDusk.setAttribute('aria-pressed', !!run);
      if (e.playing) { const i = T.en.dusk.findLastIndex(([from]) => e.clock >= from); if (i !== said) { said = i; if (i >= 0) { const keep = this._text; this.caption(T.en.dusk[i][1], 7000); this._text = keep; } } } else if (on) { said = -1; if (!run && e.clock !== e.until) this.cap.classList.remove('is-on'); }      // stopped: the words go at once; at the end the last ones stay until they are read
      // The last floodlight stands behind Leda. Who has watched the show from one place is taken round to the far side, where her shadow rises in the steam.
      if (e.playing && !playing) { stood = this.walker?.position?.clone?.() || null; led = e.clock >= e.finale; }
      else if (e.playing && !led && e.clock >= e.finale) { led = true; const i = e.farSide ?? -1, p = this.walker?.position;
        if (i >= 0 && i < this.views.length && e.farAt && stood && p && stood.distanceTo(p) < 2.5 && Math.hypot(p.x - e.farAt[0], p.z - e.farAt[2]) > 4) this.go(i); }
      playing = e.playing; on = run; };
    e.on(show); show();
  }
  _waterWords() { this.waterText.textContent = t((this.walker?.inWater ? 'waterOut' : 'waterIn') + (this.coarse ? 'Short' : '')); }
}
