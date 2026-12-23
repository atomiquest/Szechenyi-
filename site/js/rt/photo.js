// Photo mode (key P). Time stands still and the picture develops: each sample is one complete rendering with its own subpixel shift, its own
// point on the lens and its own rays, nothing filtered or clamped, and the average of all samples goes through the ordinary darkroom
// (bloom, exposure, tone curve). It converges to the same clean picture on every graphics card, only at a different pace.
//
// The work of a sample is cut into pieces. After each batch of pieces a fence tells when the card is done; the next batch is sized so that it
// takes about 40 ms. A weak chip therefore gets the rays in narrow strips and the page stays usable, a strong one does whole samples at once.
import * as THREE from 'three';
import { FRAME, FRAME_UNIFORMS } from '../frame.js';

const FULL = 'void main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }';
const AVERAGE = /* glsl */`
uniform highp sampler2D tOld, tNew; uniform float uShare;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); vec4 a = texelFetch(tOld, q, 0), b = texelFetch(tNew, q, 0);
  if (any(greaterThan(floatBitsToUint(b) & uvec4(0x7fffffffu), uvec4(0x7f7fffffu)))) b = uShare > 0.999 ? vec4(0.0) : a;   // one value that is not a number would stay for good
  gl_FragColor = uShare > 0.999 ? b : mix(a, b, uShare);
}`;
const COPY = 'uniform highp sampler2D tNew; void main(){ gl_FragColor = texelFetch(tNew, ivec2(gl_FragCoord.xy), 0); }';
// Distance of the nearest thing around the middle of the picture.
const FOCUS = /* glsl */`
uniform highp sampler2D tNew;
void main(){ vec2 s = vec2(textureSize(tNew, 0)); float d = 1e3;
  for (int i = 0; i < 17; i++){ float a = float(i) * 0.7854 + (i > 8 ? 0.4 : 0.0); vec2 p = 0.5 * s + (i == 8 ? vec2(0.0) : (i > 8 ? 0.055 : 0.02) * s.y * vec2(cos(a), sin(a))); float z = texelFetch(tNew, ivec2(p), 0).z; if (z > 0.05) d = min(d, z); }
  gl_FragColor = vec4(d); }`;

export class PhotoMode {
  // rt: RayTracing. draw: the parts of a frame as the page renders them, all at canvas size and with FRAME.photo set:
  //   begin(), end()    switch the render size to that of the canvas and back; end() also restarts the live histories
  //   size()            -> [width, height] of the canvas
  //   mirror()          planar mirror of the water (left out if absent)
  //   scene()           opaque things and water into the HDR target (between rt.begin() and rt.end())
  //   fog()             the steam
  //   post(resolve)     fog composite, then resolve(renderer, hdrTexture, w, h) -> averaged texture or null, then bloom, tone curve, screen
  constructor({ renderer, camera, rt, draw, target = 256, lens = 0.006, onProgress, onStop }) {
    Object.assign(this, { renderer, camera, rt, draw, target, lens, onProgress, onStop });
    this.active = false; this.samples = 0; this.focus = 8; this.budget = 40; this.hold = 6;   // lens: radius in metres (6 mm: a 35 mm lens at f/2.8). hold: samples before the picture is shown
    this.cost = { mirror: 20, guide: 12, spec: 300, diff: 300, lamps: 400, finish: 3, scene: 30, pools: 200, fog: 40, post: 8 };   // milliseconds for the whole picture, first guess: a weak chip
    this.known = new Set(); this.home = { pos: new THREE.Vector3(), proj: new THREE.Matrix4(), bias: 0 };
    const mat = (fragmentShader, uniforms) => new THREE.ShaderMaterial({ vertexShader: FULL, fragmentShader, uniforms, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false });
    this.m = { average: mat(AVERAGE, { tOld: { value: null }, tNew: { value: null }, uShare: { value: 1 } }), copy: mat(COPY, { tNew: { value: null } }), focus: mat(FOCUS, { tNew: { value: null } }) };
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.tri = new THREE.Mesh(g, this.m.copy); this.tri.frustumCulled = false; this.sc = new THREE.Scene(); this.sc.add(this.tri); this.cam = new THREE.Camera();
    this.resolve = this.resolve.bind(this);
  }
  get progress() { return Math.min(1, this.samples / this.target); }

  start() {
    if (this.active) return; this.active = true; FRAME.photo = true; this.draw.begin?.();
    const [w, h] = this.draw.size(), c = this.camera, t = (type, f) => new THREE.WebGLRenderTarget(w, h, { type, minFilter: f, magFilter: f, depthBuffer: false, generateMipmaps: false });
    this.w = w; this.h = h; this.sum = [t(THREE.FloatType, THREE.NearestFilter), t(THREE.FloatType, THREE.NearestFilter)]; this.out = t(THREE.HalfFloatType, THREE.LinearFilter);
    c.updateMatrixWorld(); c.updateProjectionMatrix(); this.home.pos.copy(c.position); this.home.proj.copy(c.projectionMatrix); this.home.bias = FRAME_UNIFORMS.uMipBias.value; FRAME_UNIFORMS.uMipBias.value = FRAME.mipBias = -0.8;   // so many samples per pixel bear a finer texture level
    this.rt.photoStart(w, h); this.samples = 0; this.focused = false; this.jobs = null; this.fence = null; this.redraw = false; this.onProgress?.(0, 0);
  }
  stop() {
    if (!this.active) return; this.active = false; FRAME.photo = false; clearTimeout(this.timer); if (this.fence) this.renderer.getContext().deleteSync(this.fence.sync); this.fence = null;
    this.reset(); for (const t of [...this.sum, this.out]) t.dispose(); this.sum = this.out = null; this.rt.photoEnd(); this.draw.end?.(); this.onStop?.();
  }
  toggle() { this.active ? this.stop() : this.start(); }

  // ---- the camera of one sample
  aim(n) {
    let p = 1.5; for (let i = 0; i < 60; i++) p = Math.pow(1 + p, 1 / 9); const u = k => (0.5 + n * Math.pow(p, -k)) % 1, tent = x => x < 0.5 ? Math.sqrt(2 * x) - 1 : 1 - Math.sqrt(2 - 2 * x);   // eight dimensions of one sequence: 1-4 here, 5-8 in live.js
    const c = this.camera, e = c.projectionMatrix.copy(this.home.proj).elements, jx = 0.9 * tent(u(1)), jy = 0.9 * tent(u(2)), r = this.focused ? this.lens * Math.sqrt(u(3)) : 0, a = 2 * Math.PI * u(4), dx = r * Math.cos(a), dy = r * Math.sin(a), m = c.matrixWorld.elements;
    c.position.copy(this.home.pos); c.updateMatrixWorld(); c.position.x += m[0] * dx + m[4] * dy; c.position.y += m[1] * dx + m[5] * dy; c.position.z += m[2] * dx + m[6] * dy; c.updateMatrixWorld();
    e[8] -= e[0] * dx / this.focus; e[9] -= e[5] * dy / this.focus;                 // the plane in focus stays where it is
    c.projectionMatrixInverse.copy(c.projectionMatrix).invert(); FRAME.prevViewProj.copy(FRAME.viewProj); FRAME.viewProj.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    e[8] -= 2 * jx / this.w; e[9] -= 2 * jy / this.h; c.projectionMatrixInverse.copy(c.projectionMatrix).invert(); FRAME.jitter.set(jx, jy); FRAME.size.set(this.w, this.h); FRAME_UNIFORMS.uFrame.value = ++FRAME.index;
  }
  reset() { const c = this.camera; c.position.copy(this.home.pos); c.updateProjectionMatrix(); c.updateMatrixWorld(); FRAME.jitter.set(0, 0); FRAME_UNIFORMS.uMipBias.value = FRAME.mipBias = this.home.bias; }

  // ---- one sample as a list of jobs: [name, share of the picture, function]
  *sample() {
    const { rt, draw } = this, wet = rt.wet; if (wet !== this.wet) { this.wet = wet; this.samples = 0; }      // the pools' own rays have just become ready: begin again
    const n = this.samples + 1;
    if (!this.focused) { yield ['guide', 1, () => { this.aim(0); rt.photoGuide(this.camera, 0); this.measureFocus(); }]; }
    this.aim(n);
    if (draw.mirror && !wet) yield ['mirror', 1, () => draw.mirror()];
    yield ['guide', 1, () => rt.photoGuide(this.camera, n)];
    for (const k of ['spec', 'diff', 'lamps']) for (let a = 0; a < 1;) { const b = Math.min(1, a + this.strip(k)), from = a; yield [k, b - a, () => rt.photoRays(k, from, b)]; a = b; }
    yield ['finish', 1, () => rt.photoFinish()];
    if (!wet) yield ['scene', 1, () => { rt.begin(); draw.scene(); rt.end(); }];
    else for (let a = 0; a < 1;) { const b = Math.min(1, a + this.strip('pools')), from = a; yield ['pools', b - a, () => this.sceneStrip(from, b)]; a = b; }      // the water sends rays of its own
    yield ['fog', 1, () => draw.fog()];
    yield ['post', 1, () => draw.post(this.resolve)];
  }
  sceneStrip(a, b) {
    const t = this.rt.target, y = Math.round(a * t.height), cut = a > 0 || b < 1; if (cut) { t.scissor.set(0, y, t.width, Math.round(b * t.height) - y); t.scissorTest = true; }
    this.rt.begin(); try { this.draw.scene(); } finally { this.rt.end(); t.scissorTest = false; t.scissor.set(0, 0, t.width, t.height); }
  }
  strip(k) { return THREE.MathUtils.clamp((this.known.has(k) ? this.budget : this.budget / 3) / this.cost[k], 8 / this.h, 1); }   // height of the next strip: what fits into the time

  // Called once per screen refresh, and again as soon as the card has finished. Returns true while there is something to do.
  tick() {
    if (!this.active) return false; if (this.fence) { this.poll(); if (this.fence) return true; }
    const names = []; let sum = 0, whole = 0;
    for (;;) {
      this.jobs ||= this.sample(); this.next ||= this.jobs.next().value; if (!this.next) { this.jobs = null; continue; }
      const [k, share, run] = this.next, ms = this.cost[k] * share; if (names.length && (sum + ms > this.budget || !this.known.has(k))) break;   // an unknown job runs alone, to be measured
      run(); this.next = null; names.push([k, ms]); sum += ms; if (!this.known.has(k) || k === 'post' && ++whole > 2) break;      // at most three pictures at once
    }
    const gl = this.renderer.getContext(); this.fence = { sync: gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0), t: performance.now(), names, sum }; gl.flush();
    clearTimeout(this.timer); this.timer = setTimeout(() => this.wake(), 2); return true;
  }
  wake() { if (!this.active) return; this.poll(); if (this.fence) this.timer = setTimeout(() => this.wake(), 2); else if (!document.hidden) this.tick(); }
  poll() {
    const gl = this.renderer.getContext(), f = this.fence; if (!f || gl.getSyncParameter(f.sync, gl.SYNC_STATUS) !== gl.SIGNALED) return;
    gl.deleteSync(f.sync); this.fence = null; const ms = performance.now() - f.t, q = THREE.MathUtils.clamp(ms / f.sum, 0.05, 8), one = f.names.length === 1;
    for (const [k] of f.names) { this.cost[k] = Math.max(this.cost[k] * (one ? Math.pow(q, 0.8) : Math.pow(q, 0.35)), 0.2); if (one || q > 1.5) this.known.add(k); }
  }
  // For tests: n samples at once.
  run(n) { for (let i = 0; i < n; i++) for (const [, , job] of this.sample()) job(); return this.samples; }

  // ---- the average
  resolve(renderer, hdr, w, h) {
    const m = this.m;
    if (!this.redraw) {
      this.samples++; const [a, b] = this.sum; m.average.uniforms.tOld.value = a.texture; m.average.uniforms.tNew.value = hdr; m.average.uniforms.uShare.value = 1 / this.samples; this.pass(m.average, b); this.sum = [b, a];
      this.onProgress?.(this.progress, this.samples); if (this.samples < this.hold) return null;     // the first few are too grainy: the live picture stays on the screen
    }
    m.copy.uniforms.tNew.value = this.sum[0].texture; this.pass(m.copy, this.out); return this.out.texture;
  }
  pass(m, target) { const r = this.renderer, t = r.getRenderTarget(), auto = r.autoClear; r.autoClear = false; this.tri.material = m; r.setRenderTarget(target); r.render(this.sc, this.cam); r.setRenderTarget(t); r.autoClear = auto; }
  measureFocus() {
    const t = new THREE.WebGLRenderTarget(1, 1, { type: THREE.FloatType, depthBuffer: false }), px = new Float32Array(4); this.m.focus.uniforms.tNew.value = this.rt.photoGuideTexture; this.pass(this.m.focus, t);
    this.renderer.readRenderTargetPixels(t, 0, 0, 1, 1, px); t.dispose(); this.focus = Number.isFinite(px[0]) ? THREE.MathUtils.clamp(px[0], 0.5, 200) : 20; this.focused = true;
  }

  // The picture as a PNG file. Drawn again right before it is read, because the canvas does not keep its contents.
  savePNG() {
    if (!this.active || !this.samples) return Promise.resolve(null);
    this.redraw = true; try { this.draw.post(this.resolve); } finally { this.redraw = false; }
    return new Promise(done => this.renderer.domElement.toBlob(done, 'image/png'));
  }

  // Leaves on any walking key, a click into the picture, or, while the mouse still turns the head, on more than 25 pixels within 0.3 s.
  // The key P itself belongs to main.js, because the first time everything has to be loaded.
  bind(walker) {
    const keep = new Set(['KeyP', 'ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight', 'AltLeft', 'AltRight', 'MetaLeft', 'MetaRight', 'PrintScreen', 'Tab', 'KeyL', 'KeyM', 'KeyH', 'F11', 'F12']); let trail = [];
    addEventListener('keydown', e => { if (this.active && !keep.has(e.code) && !((e.code === 'Enter' || e.code === 'Space') && e.target?.tagName === 'BUTTON')) this.stop(); }, true);
    this.renderer.domElement.addEventListener('pointerdown', () => { if (this.active) this.stop(); });
    addEventListener('mousemove', e => {
      if (!this.active || !walker?.steering) { trail.length = 0; return; } const t = performance.now(); trail.push([t, Math.hypot(e.movementX || 0, e.movementY || 0)]); while (trail.length && t - trail[0][0] > 300) trail.shift();
      if (trail.reduce((a, q) => a + q[1], 0) > 25) this.stop();
    }, true);
  }
  dispose() { this.stop(); for (const m of Object.values(this.m)) m.dispose(); this.tri.geometry.dispose(); }
}
