// Real-time ray tracing on top of the ordinary renderer (WebGL2, no extensions, no compute shaders).
//
// A frame:  prepass (normal, roughness, distance at half size) -> up to 5 rays per pixel in three passes -> temporal filter ->
//           spatial filter -> the ordinary forward pass reads the result in screen space (BATH_RT in lighting.js).
//
// Which light comes from where, so that nothing counts twice (quality 'full'):
//   six floodlights, direct    forward pass as always. Their shadows are traced towards a luminous disc, so they are sharp at the contact and
//                              soften with distance. X.x and X.y are the lit shares of the two near ones and of the four on the roofs. On walls and
//                              ground a wide look into the shadow atlas tells first whether an edge is near; beyond 42 m the atlas serves alone.
//   lightmapped surfaces       E = E_lightmap * D.a + PI * D.rgb. The lightmap holds lamps, sky, pools, windows and all bounced light, shadowed by
//     (ground, walls)          everything but the people. A diffuse ray that meets a person takes away the share of light that came from there
//                              (1 - D.a, weighted by how the light volume spreads the light over the directions) and brings what the person
//                              sends back (D.rgb). Where nobody is near, no ray is needed and the lightmap stays free of noise. Rays that end
//                              on something baked within 35 cm count a little too: contact shadows finer than the lightmap's texels.
//   everything else            E = E_volume + PI * D.rgb. The light volume is the far field. A ray that meets something within 5 m replaces the
//     (props, statues, people) volume's light from that direction by what really comes from there: D.rgb = radiance of the hit - radiance of the
//                              volume (may be negative). So contacts darken, the golden wall next to a statue warms it, and the noise is only
//                              as large as that difference. In photo mode these rays reach 12 m. (photoFar >= 200,
//                              for tests: everything by rays, the lamps by shadow rays; only the soft wall washers of the bake are missing then.)
//   mirrored light             S replaces the environment map, the planar mirror on wet ground and the highlights of the lamp volume.
//                              Mirror rays and shadow rays both find the globes; they share them out (multiple importance sampling).
//                              Highlights of the floodlights stay in the forward pass, so their lenses are only as bright as they look.
//   the pools                  copies of the water materials that send their own rays (water_rays.js), full size, during the forward pass. While they
//                              are in use (rt.wet) nobody needs the flat mirror image. params.water: 'photo' = in photo mode only, true = also in
//                              real time at level 'full', false = never.
//
// Cost, in rays per pixel of the picture, measured at the six viewpoints:  full 0.05 to 0.28;  reflections up to 0.1;  photo mode 2 to 5
// per sample. params.water = true adds up to 2 for every pixel of water. A ray visits 30 to 80 boxes and triangles.
import * as THREE from 'three';
import { FRAME } from '../frame.js';
import { LIGHT_GLSL, PATCHED, RT_UNIFORMS, SHADOW_LAYER, patchMaterial } from '../lighting.js';
import { localLights } from '../local_lights.js';
import { passes, OCT_GLSL, RT_VERT, LAMP_N, FOLK_N, MOVING_N } from './rays.glsl.js';

const CLS = { none: 0, baked: 1, other: 2, metal: 3, glass: 4 };
const LEVEL = { off: 0, reflections: 1, full: 2 };

// ------------------------------------------------------------------ twins of the scene's materials
// Every patched material gets two copies that share its textures and uniforms: one that writes the prepass and one that reads the
// ray-traced light. The originals are never touched, so switching ray tracing off leaves no trace, and the mirror image of the
// water (another camera) keeps using them.
class Twins {
  constructor(scene, lighting) {
    this.scene = scene; this.objects = []; this.base = []; this.pre = []; this.lit = {}; this.made = new Map();
    this.none = new THREE.MeshBasicMaterial({ visible: false });
    this.plain = patchMaterial(new THREE.MeshStandardMaterial({ side: THREE.DoubleSide }), lighting, {});
    this.scale = { value: 0.5 }; this.flat = this.prepass(this.plain, CLS.none); this.refresh();
  }
  refresh() {
    this.objects.length = this.base.length = 0;
    this.scene.traverse(o => { if (!o.isMesh || Array.isArray(o.material)) return; this.objects.push(o); this.base.push(o.material); this.of(o.material, o); }); this.settle();
  }
  // The copies in use. One that the driver has not finished yet does not count: its thing keeps the ordinary look and only its distance is noted.
  settle() { this.lit = {}; this.pre = this.base.map(m => { const t = this.made.get(m); return t.known && !t.ok.pre ? this.flat : t.pre; }); }
  get waiting() { return this.base.some(m => { const t = this.made.get(m); return t.known && !t.ok.pre; }); }
  // Materials for the forward pass: 1 = mirrored light only, 2 = everything. pools: the water's materials and their copies with rays.
  level(n, pools) { return this.lit[n + (pools ? ' pools' : '')] ||= this.base.map(m => { const t = this.made.get(m); return t.known && t.ok[n] ? t[n] : pools?.get(m) || m; }); }
  of(m, o) {
    let t = this.made.get(m); if (t) return t;
    const known = PATCHED.has(m), sky = o.name === 'sky' || m.side === THREE.BackSide;
    if (sky || m.transparent || !m.visible || !m.depthWrite) t = { pre: this.none };                 // glass panes, falling water, sky: no rays start there
    else if (!known) t = { pre: this.flat };                                                          // water, lamp globes: only their distance counts
    else {
      const c = m.color, dark = !m.map && !m.vertexColors && Math.max(c.r, c.g, c.b) < 0.03;
      t = { known, ok: {}, pre: this.prepass(m, m.lightMap ? CLS.baked : m.metalness > 0.8 ? CLS.metal : dark ? CLS.glass : CLS.other) };
    }
    this.made.set(m, t); return t;
  }
  forward(m, n) {
    const t = m.clone(); t.defines = { ...m.defines, BATH_RT: n }; t.userData = {};
    if (n > 1 && t.aoMap && !t.lightMap) t.aoMapIntensity *= 0.5;                                    // the rays bring most of the occlusion of scanned statues
    t.onBeforeCompile = m.onBeforeCompile; const key = m.customProgramCacheKey(); t.customProgramCacheKey = () => key; return t;
  }
  prepass(m, cls) {
    const t = m.clone(); t.defines = { ...m.defines, BATH_PRE: 1 }; t.userData = {}; t.emissive?.set(0); if (t.sheen) t.sheen = 0;
    const key = m.customProgramCacheKey() + 'pre', scale = this.scale; t.customProgramCacheKey = () => key;
    t.onBeforeCompile = (sh, r) => {
      m.onBeforeCompile(sh, r); sh.uniforms.uRtClass = { value: cls }; sh.uniforms.uRtScale = scale;
      const f = sh.fragmentShader, cut = f.indexOf('#include <lights_physical_fragment>'); if (cut < 0) throw new Error('prepass: unknown shader');
      sh.fragmentShader = f.slice(0, cut).replace('#include <common>', `#include <common>\nlayout(location = 1) out highp vec4 rtMat;\nuniform float uRtClass, uRtScale;\n${OCT_GLSL}`) + /* glsl */`
        vec3 rn = inverseTransformDirection(normal, viewMatrix), rg = normalize(vBathN) * (gl_FrontFacing ? 1.0 : -1.0);
        vec3 rd = max(abs(dFdx(nonPerturbedNormal)), abs(dFdy(nonPerturbedNormal)));
        float rr = min(max(roughnessFactor, 0.0525) + max(max(rd.x, rd.y), rd.z) * uRtScale, 1.0);
        gl_FragColor = vec4(rlOctEnc(rn), distance(vBathPos, cameraPosition), uRtClass < 0.5 ? 2.0 : rr);
        rtMat = vec4((rlOctEnc(rg) * 127.0 + 127.0) / 255.0, uRtClass / 255.0, 1.0);
      }`;
    };
    return t;
  }
  use(list) { const o = this.objects; for (let i = 0; i < o.length; i++) o[i].material = list[i]; }
  // light_layers.js puts other lightmaps into the originals, evening.js gives paint and stone their colours by day.
  relight() { for (const [m, t] of this.made) for (const k of ['pre', 1, 2]) { const q = t[k]; if (m.lightMap && q?.lightMap) { q.lightMap = m.lightMap; q.lightMapIntensity = m.lightMapIntensity; } if (k !== 'pre' && m.color) q?.color?.copy(m.color); } }
  // What has to be compiled for a level: all copies for the forward pass, all for the prepass.
  wanted(n) { return [this.base.map(m => { const t = this.made.get(m); return t.known ? t[n] ||= this.forward(m, n) : m; }), this.base.map(m => this.made.get(m).pre)]; }
  // The driver is done. A copy that it refuses is given up: that thing keeps its ordinary look. why: material -> message or nothing
  accept(n, why) {
    for (const [m, t] of this.made) if (t.known && t[n]) { const e = why(t[n]) || why(t.pre); if (!e) t.ok[n] = t.ok.pre = true; else { console.warn(`ray tracing: ${m.name} stays as it is. ${e}`); t.known = false; t.pre = this.flat; } }
    this.settle();
  }
  dispose() { for (const t of this.made.values()) for (const k of ['pre', 1, 2]) if (t[k] && t[k] !== this.none) t[k].dispose(); this.flat.dispose(); this.plain.dispose(); this.none.dispose(); }
}

// ------------------------------------------------------------------
export class RayTracing {
  // rtScene: RtScene (scene.js). opts.trace: GLSL of trace.glsl.js, opts.mats: its table of material numbers, opts.blueNoise: 128 x 128 RGBA,
  // opts.lights: the lamps that shadow rays go to, as from localLights().
  constructor(renderer, scene, lighting, rtScene, { trace, mats, blueNoise, lights } = {}) {
    this.renderer = renderer; this.scene = scene; this.lighting = lighting; this.rtScene = rtScene;
    this.quality = 'off'; this.ready = false; this.built = {}; this.W = this.H = 0; this.fresh = true; this.frame = 0; this.quick = 0; this.maxRough = 0.72;
    this.params = { scale: 0.5, pixels: 640000, reach: [5, 5, 0.5, 0.35], photoFar: 12, clampDiffuse: 6, clampMirror: 24, faint: 0.004, floods: [42, 0.03], steps: 4, moving: [40, 24], still: 255, water: 'photo' };   // scale: size of the real-time buffers, pixels: but no more than that many (a picture of 2560 x 1600 at full size gets rays for 1012 x 632, not 1280 x 800); reach: see uReach in rays.glsl.js; steps of the spatial filter
    this.uniforms = RT_UNIFORMS; this.lights = lights || localLights(lighting.layout);
    this.twins = new Twins(scene, lighting); this.lit = 0;      // lit: version of the light (js/light_layers.js) that the traced scene shows, 0 = as at 16:19
    this.cam = new THREE.PerspectiveCamera(); this.cam.matrixAutoUpdate = this.cam.matrixWorldAutoUpdate = false;

    this.sparse = { value: 1 };                     // 1: real time saves rays where little changes; 0: photo mode
    const v = (T, ...a) => ({ value: new T(...a) }), n = (x = 0) => ({ value: x }), V2 = THREE.Vector2, V3 = THREE.Vector3, V4 = THREE.Vector4, id = k => lighting.spots.findIndex(s => s.id === k);
    const view = this.view = { uSize: v(V2), uEye: v(V3), uCamR: v(THREE.Matrix3), uPrj: v(V4), uDep: v(V2), tGuide: n(null), tMat: n(null), tDepth: n(null) };
    const rays = this.rays = { ...view, uBlue: n(blueNoise), uFrameNo: n(), uLamp: n(vec4s(LAMP_N)), uLampI: n(vec4s(LAMP_N)), uLampN: n(), uRough: n(this.maxRough), uAll: n(0), uSparse: this.sparse, ...lighting.uniforms, ...rtScene.uniforms };
    const is = (...k) => '(' + k.map(q => `(m) == ${mats[q] ?? -9}`).join(' || ') + ')';     // people are the only things that the lightmaps do not know
    const S = this.shaders = passes(LIGHT_GLSL + trace + `\n#define RT_LAMP ${mats.lampGlobe}\n#define RT_LIGHT(m) ${is('lampGlobe', 'floodLens')}\n#define RT_PERSON(m) ${is('skin', 'hair')}\n`);
    const ray = (fs, u) => pass(fs, { ...rays, uSeq: v(V4), uClamp: n(1e5), ...u }, {}, true);
    this.m = {
      spec: ray(S.spec, { uSalt: { value: salt(0, 0) }, uShared: n(1) }),
      diff: ray(S.diff, { uSalt: { value: salt(47, 19) }, uReach: v(V4), uFolk: { value: vec4s(FOLK_N) }, uFolkN: n(), uTurn: n() }),
      lamps: ray(S.lamps, { uSalt: { value: salt(83, 101) }, uFloodR: { value: lighting.spots.map(q => q.id === 'fence' ? 0.025 : q.id === 'leda' ? 0.125 : 0.16) }, uFloodStop: { value: lighting.spots.map(q => q.near) }, uNear: { value: salt(id('fence'), id('leda')) }, uReachF: n(), uDim: n(), uRayN: n(3), uFaint: n(0) }),
      temporal: pass(S.temporal, { ...view, tD: n(null), tS: n(null), tX: n(null), hD: n(null), hS: n(null), hX: n(null), hM: n(null), hGuide: n(null), uPrevVP: v(THREE.Matrix4), uPrevEye: v(V3), uPrevR: v(THREE.Matrix3), uPrevPrj: v(V4), uHist: v(V4), uMoving: { value: vec4s(MOVING_N) }, uMovingN: n(0), uSparse: this.sparse }),
      plain: pass(S.plain, { ...view, tD: n(null), tS: n(null), tX: n(null) }),
    };
    const blur = defines => pass(S.atrous, { ...view, tD: n(null), tS: n(null), tX: n(null), tV: n(null), uStep: n(1), uPixel: n(0.001) }, defines);
    this.m.first = blur({ FIRST: 1 }); this.m.next = blur({}); this.m.last = blur({ LAST: 1 });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.tri = new THREE.Mesh(g, this.m.plain); this.tri.frustumCulled = false; this.fs = new THREE.Scene(); this.fs.add(this.tri); this.fcam = new THREE.Camera();
    this.prev = { vp: new THREE.Matrix4(), eye: new V3(), r: new THREE.Matrix3(), prj: new V4() }; this.vp = new THREE.Matrix4();
    this.live = this.still = null;                 // the two sets of buffers, made when first needed
    this.pools = null;                             // water materials -> their copies with rays, once these are ready
    this.pickLights(new V3(28, 1.7, 0)); this.findPeople(); this.pickPeople(new V3(28, 1.7, 0), 1e3);
  }

  // Loads the traced scene and everything else that ray tracing needs, compiles it in the background and returns a RayTracing object.
  // world: from buildWorld(). sky, water: as in main.js. target: render target of the forward pass. onState(share 0..1 | 'build').
  static async create({ renderer, scene, camera, lighting, loader, layout, world, sky, water, target, blueNoise, onState }) {
    const [{ TRACE_GLSL, RT_MAT }, { RtScene }] = await Promise.all([import('./trace.glsl.js'), import('./scene.js')]);
    const rtScene = await RtScene.load(loader, renderer, lighting, layout, { world, onProgress: onState }), look = { scene, sky, water }; rtScene.capture(renderer, look);
    const rt = new RayTracing(renderer, scene, lighting, rtScene, { trace: TRACE_GLSL, mats: RT_MAT, blueNoise, lights: localLights(layout, world?.root) }); Object.assign(rt, { look, camera, target }); onState?.('build');
    await rt.build(2); rt.refresh(); rt.buildPools(); return rt;       // refresh: more may have come into the scene meanwhile
  }

  // Compiles the passes and the copies of the materials while the old picture keeps running. Nothing waits for the driver here:
  // three.js only asks for the state of a program when it is first used, so we ask the parallel compiler until all are finished.
  // level: 1 mirrored light only, 2 everything (also needed by photo mode)
  build(level, camera = this.camera, target = this.target) { return this.built[level] ||= this._build(level, camera, target); }
  async _build(level, camera, target) {
    const r = this.renderer, back = r.getRenderTarget(), props = r.properties, wait = new Set(), T = this.twins, [lit, pre] = T.wanted(level), take = m => { for (const p of props.get(m).programs?.values() || []) wait.add(p); };
    const scene = list => { T.use(list); try { r.compile(this.scene, camera); } finally { T.use(T.base); } new Set(list).forEach(take); };
    r.setRenderTarget(target); scene(lit);
    if (!this.ready || T.waiting) {
      const probe = this.makeSet(4, 4, false); r.setRenderTarget(probe.guide[0]); scene(pre);
      r.setRenderTarget(probe.raw); for (const m of Object.values(this.m)) { this.tri.material = m; r.compile(this.fs, this.fcam); take(m); }
      disposeSet(probe);
    }
    r.setRenderTarget(back); while ([...wait].some(p => !p.isReady())) await new Promise(f => setTimeout(f, 30));
    for (const [k, m] of Object.entries(this.m)) { const e = this.refused(m); if (e) throw new Error(`pass ${k}: ${e}`); }
    T.accept(level, m => this.refused(m)); this.ready = true;
  }
  refused(m) { const gl = this.renderer.getContext(); for (const p of this.renderer.properties.get(m).programs?.values() || []) if (!gl.getProgramParameter(p.program, gl.LINK_STATUS)) return String(gl.getProgramInfoLog(p.program) || 'no reason given').slice(0, 300); return ''; }

  // The pools with traced reflections. Until they are ready, or if the driver refuses them, the flat mirror image stays.
  buildPools() { return this.extra = this._pools().catch(e => { console.warn('ray tracing: pools', e); return false; }); }
  async _pools() {
    const W = this.look?.water, r = this.renderer; if (!W?.materials || !this.params.water) return false;
    const { waterRays } = await import('./water_rays.js'), had = W.materials.map(m => m.userData.rays), ok = waterRays(W, this.rtScene), copies = W.materials.map(m => m.userData.rays);
    if (ok && this.pools && copies.every((t, i) => t === had[i])) return true; this.pools = null; this.twins.lit = {}; if (!ok) { this.params.water = false; return false; }
    const things = [], back = r.getRenderTarget(), wait = []; W.object.traverse(o => { if (o.material?.userData.rays) things.push([o, o.material]); });
    r.setRenderTarget(this.target); for (const [o, m] of things) o.material = m.userData.rays;
    try { r.compile(W.object, this.camera, this.scene); } finally { for (const [o, m] of things) o.material = m; r.setRenderTarget(back); }
    for (const t of copies) wait.push(...(r.properties.get(t).programs?.values() || [])); while (wait.some(p => !p.isReady())) await new Promise(f => setTimeout(f, 30));
    if (W.materials.some((m, i) => m.userData.rays !== copies[i])) return false;                   // the quality has changed meanwhile: a later call takes care of it
    const e = copies.map(t => this.refused(t)).find(Boolean); if (e) { this.params.water = false; console.warn('ray tracing: the pools keep the flat mirror image. ' + e); return false; }
    this.pools = new Map(W.materials.map((m, i) => [m, copies[i]])); this.twins.lit = {}; return true;
  }
  // Are the pools mirrored by rays at the moment? Then the flat mirror image is not needed.
  get wet() { const w = this.params.water; return !!this.pools && (this.still ? !!w : w === true && this.level > 1); }

  // 'off', 'reflections': mirror rays only, 'full': everything. Resolves when the new level is on the screen.
  async setQuality(q) {
    if (!(q in LEVEL)) throw new Error('ray tracing: unknown quality ' + q); this.wish = q;
    if (LEVEL[q]) { await this.build(LEVEL[q]); if (!this.pools) this.buildPools(); } if (this.wish !== q || q === this.quality) return;
    this.quality = q; this.fresh = true; if (!LEVEL[q]) { disposeSet(this.live); this.live = null; }
  }
  get level() { return this.still ? 2 : this.ready ? LEVEL[this.quality] : 0; }
  get patience() { return Math.round(Math.min(Math.max(0.45 / (this.pace || 1 / 60), 24), 96)); }      // pictures of 0.45 seconds: how long the past counts while the light drifts
  get active() { return this.level > 0; }
  setSize(W, H) { this.W = W; this.H = H; if (this.pools) this.buildPools(); }      // another picture quality may have changed the water's shaders
  reset() { this.fresh = true; }                   // after a cut to another place
  // After adding things to the scene. New materials keep their ordinary look until their copies are compiled.
  refresh() { this.twins.refresh(); this.findPeople(); if (this.ready && this.twins.waiting) { this.built = {}; this.build(LEVEL[this.quality] || 2).catch(e => console.warn('ray tracing:', e)); } }

  makeSet(w, h, history) {
    const target = (count, depth) => {
      const t = new THREE.WebGLRenderTarget(w, h, { count, type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: depth, generateMipmaps: false }); return t;
    };
    const guide = () => { const t = target(2, true); t.textures[1].type = THREE.UnsignedByteType; t.depthTexture = new THREE.DepthTexture(w, h, THREE.UnsignedIntType); t.depthTexture.minFilter = t.depthTexture.magFilter = THREE.NearestFilter; return t; };
    return { w, h, guide: history ? [guide(), guide()] : [guide()], raw: target(3), hist: history ? [target(4), target(4)] : [], chain: history ? [target(4), target(4)] : [], out: target(3), flip: 0 };
  }

  // ---- one real-time picture
  render(renderer, { camera, dt = 0 } = {}) {
    if (!this.active || !this.W || this.still) return;
    const size = Math.min(this.params.scale, Math.sqrt(this.params.pixels / (this.W * this.H))), w = Math.max(8, Math.ceil(this.W * size)), h = Math.max(8, Math.ceil(this.H * size)), full = this.quality === 'full';
    if (dt > 0) this.pace = this.pace ? this.pace + 0.1 * (Math.min(dt, 0.05) - this.pace) : Math.min(dt, 0.05);      // seconds per picture, smoothed
    if (!this.live || this.live.w !== w || this.live.h !== h) { disposeSet(this.live); this.live = this.makeSet(w, h, true); this.fresh = true; }
    const B = this.live, state = this.keep(), P = this.params, m = this.m, drift = this.follow(); B.flip ^= 1; this.frame++;
    this.setCamera(camera, true, w, h); this.twins.scale.value = w / this.W;
    const guide = B.guide[B.flip], old = B.guide[B.flip ^ 1], hist = B.hist[B.flip], past = B.hist[B.flip ^ 1];
    this.drawGuide(guide);
    this.sequence(this.frame, 2); if (this.frame % 60 === 1) this.pickLights(this.view.uEye.value); if (this.fresh || this.frame % 15 === 1) this.pickPeople(this.view.uEye.value, 45); if (this.look && this.frame % 240 === 0) this.rtScene.updateSky(renderer);   // the clouds drift
    m.spec.uniforms.uClamp.value = P.clampMirror; m.diff.uniforms.uClamp.value = P.clampDiffuse; m.lamps.uniforms.uClamp.value = P.clampMirror; this.rays.uAll.value = 0; m.diff.uniforms.uReach.value.fromArray(P.reach); this.sparse.value = 1; m.diff.uniforms.uTurn.value = [0, 3, 1, 2][this.frame & 3]; m.lamps.uniforms.uFaint.value = P.faint; m.lamps.uniforms.uReachF.value = P.floods[0]; m.lamps.uniforms.uDim.value = P.floods[1];
    m.spec.uniforms.uShared.value = full ? 1 : 0;
    this.clear(B.raw); this.draw(m.spec, B.raw); if (full) { this.draw(m.diff, B.raw); this.draw(m.lamps, B.raw); }

    // how much of the past may be kept
    const same = !this.fresh && maxDiff(this.vp, this.prev.vp) < 1e-6, sig = this.signature(); if (sig !== this.sig) { if (this.sig !== undefined && !drift) { this.quick = 24; if (this.look) this.rtScene.capture(renderer, this.look); } this.sig = sig; }   // a light was switched
    const u = m.temporal.uniforms, cap = this.quick > 0 ? 6 : this.slow > 0 ? this.patience : Infinity; if (this.quick > 0) this.quick--; if (this.slow > 0) this.slow--;
    u.uHist.value.set(Math.min(same ? P.still : P.moving[0], cap), Math.min(same ? P.still : P.moving[1], cap), same ? 1 : 0, this.fresh ? 0 : 1);
    bind(u, B.raw.textures, 'tD', 'tS', 'tX'); bind(u, past.textures, 'hD', 'hS', 'hX', 'hM'); u.hGuide.value = old.textures[0];
    u.uPrevVP.value.copy(this.prev.vp); u.uPrevEye.value.copy(this.prev.eye); u.uPrevR.value.copy(this.prev.r); u.uPrevPrj.value.copy(this.prev.prj);
    const about = this.lighting.walking || []; u.uMovingN.value = Math.min(about.length, MOVING_N); for (let i = 0; i < u.uMovingN.value; i++) u.uMoving.value[i].copy(about[i]);      // guests who move (walkers.js)
    this.draw(m.temporal, hist);

    const n = Math.max(2, P.steps), pixel = 2 * this.view.uPrj.value.y / h; let src = hist;
    for (let i = 0; i < n; i++) {
      const k = i === 0 ? m.first : i === n - 1 ? m.last : m.next, to = i === n - 1 ? B.out : B.chain[i & 1];
      bind(k.uniforms, src.textures, 'tD', 'tS', 'tX', 'tV'); k.uniforms.uStep.value = 1 << i; k.uniforms.uPixel.value = pixel; this.draw(k, to); src = to;
    }
    this.publish(B, false); this.fresh = false;
    this.prev.vp.copy(this.vp); this.prev.eye.copy(this.view.uEye.value); this.prev.r.copy(this.view.uCamR.value); this.prev.prj.copy(this.view.uPrj.value);
    this.restore(state);
  }

  // The forward pass between begin() and end() reads the traced light.
  begin() {
    if (!this.active) return; const pools = this.wet ? this.pools : null; this.twins.use(this.twins.level(this.level, pools));
    if (pools) for (const t of pools.values()) t.uniforms.uWaterRays.value = this.still ? 1 : 2;       // rays per pixel; the many samples of a photo need no more than one each
  }
  end() { if (this.active) this.twins.use(this.twins.base); }

  // ---- photo mode (photo.js): the same rays at full size, one sample per call, nothing filtered. The work is cut into pieces.
  photoStart(w, h) { this.photoEnd(); if (this.lit || this.lighting.lightVersion || this.lighting.evening?.away) this.follow(true); if (!this.pools) this.buildPools(); this.still = this.makeSet(w, h, false); if (this.look) this.rtScene.updateSky(this.renderer); }        // build(2) must have finished
  photoEnd() { if (!this.still) return; disposeSet(this.still); this.still = null; this.fresh = true; this.rays.uAll.value = 0; }
  photoGuide(camera, sample) {
    const B = this.still, s = this.keep(), m = this.m, P = this.params; this.setCamera(camera, false, B.w, B.h); this.twins.scale.value = 1; this.drawGuide(B.guide[0]);
    this.sequence(sample, 8); this.rays.uFrameNo.value = sample; if (sample <= 1) { this.pickLights(this.view.uEye.value); this.pickPeople(this.view.uEye.value, 1e3); }
    for (const k of [m.spec, m.diff, m.lamps]) k.uniforms.uClamp.value = 1e4; m.diff.uniforms.uReach.value.fromArray(P.reach).setY(P.photoFar); this.rays.uAll.value = P.photoFar > 200 ? 1 : 0; m.spec.uniforms.uShared.value = 1; this.sparse.value = 0; m.lamps.uniforms.uFaint.value = 0; m.lamps.uniforms.uReachF.value = 1e3; m.lamps.uniforms.uDim.value = 1e-4; this.clear(B.raw); this.restore(s);
  }
  // name: 'spec' | 'diff' | 'lamps'; a, b: part of the picture's height, 0..1
  photoRays(name, a = 0, b = 1) {
    const B = this.still, s = this.keep(), t = B.raw, y0 = Math.round(a * B.h), y1 = Math.round(b * B.h); t.scissorTest = true; t.scissor.set(0, y0, B.w, y1 - y0);
    this.draw(this.m[name], t); t.scissorTest = false; this.restore(s);
  }
  photoFinish() { const B = this.still, s = this.keep(), u = this.m.plain.uniforms; bind(u, B.raw.textures, 'tD', 'tS', 'tX'); this.draw(this.m.plain, B.out); this.publish(B, true); this.restore(s); }
  get photoGuideTexture() { return this.still?.guide[0].textures[0]; }

  // ---- parts
  setCamera(camera, straight, w, h) {              // straight: without this picture's subpixel shift, so that the buffers stay in register
    camera.updateMatrixWorld(); const c = this.cam, v = this.view, P = c.projectionMatrix.copy(camera.projectionMatrix), e = P.elements;
    if (straight && (FRAME.jitter.x || FRAME.jitter.y)) P.multiplyMatrices(FRAME.viewProj, camera.matrixWorld);
    c.projectionMatrixInverse.copy(P).invert(); c.matrixWorld.copy(camera.matrixWorld); c.matrixWorldInverse.copy(camera.matrixWorldInverse); c.near = camera.near; c.far = camera.far; c.layers.mask = camera.layers.mask;
    this.vp.multiplyMatrices(P, c.matrixWorldInverse);
    v.uSize.value.set(w, h); v.uEye.value.setFromMatrixPosition(c.matrixWorld); v.uCamR.value.setFromMatrix4(c.matrixWorld);
    v.uPrj.value.set(1 / e[0], 1 / e[5], e[8], e[9]); v.uDep.value.set(e[14], e[10]);
  }
  drawGuide(t) {
    const r = this.renderer, T = this.twins, bg = this.scene.background; this.scene.background = null; this.clear(t, true); T.use(T.pre);
    try { r.render(this.scene, this.cam); } finally { T.use(T.base); this.scene.background = bg; }
    const v = this.view; v.tGuide.value = t.textures[0]; v.tMat.value = t.textures[1]; v.tDepth.value = t.depthTexture;
  }
  draw(m, t) { this.tri.material = m; this.renderer.setRenderTarget(t); this.renderer.render(this.fs, this.fcam); }
  clear(t, depth = false) { const r = this.renderer; r.setRenderTarget(t); r.setClearColor(0x000000, 0); r.clear(true, depth, false); }
  publish(B, exact) {
    const u = this.uniforms; bind(u, B.out.textures, 'uRtD', 'uRtS', 'uRtG'); u.uRtGrid.value.set(B.w, B.h, exact ? 1 : B.w / this.W, exact ? 1 : B.h / this.H);
    u.uRtShift.value.set(FRAME.jitter.x, FRAME.jitter.y, exact ? 1 : 0, exact ? 1e3 : this.params.floods[0]);
  }
  // Additive recurrence with the generalised golden ratio of d dimensions: even coverage at every length.
  sequence(n, d) {
    let p = 1.5; for (let i = 0; i < 40; i++) p = Math.pow(1 + p, 1 / (d + 1)); const at = (k, o) => (o + n * Math.pow(p, -k)) % 1, m = this.m;
    if (d === 2) { m.spec.uniforms.uSeq.value.set(at(1, 0), at(2, 0), at(1, 0.5), at(2, 0.5)); m.diff.uniforms.uSeq.value.copy(m.spec.uniforms.uSeq.value); m.lamps.uniforms.uSeq.value.copy(m.spec.uniforms.uSeq.value); }
    else { m.spec.uniforms.uSeq.value.set(at(5, 0), at(6, 0), at(7, 0), at(8, 0)); m.diff.uniforms.uSeq.value.copy(m.spec.uniforms.uSeq.value); m.lamps.uniforms.uSeq.value.copy(m.spec.uniforms.uSeq.value); }
    this.rays.uFrameNo.value = n % 1024;
  }
  // Another time of day (js/evening.js): lamps, whatever glows, the light at the hit points, sky and pools of the traced scene go along. all: and the
  // surrounding light at once. Says whether the light is only drifting: then the pictures of the past fade out within half a second and nothing starts anew.
  // While the clock runs it always drifts, also when a lamp strikes: a fresh start would show as a burst of noise.
  follow(all = false) {
    const L = this.lighting, v = L.lightVersion || 0, e = L.evening; if (v === this.lit && e?.crude === this.crude && !all) return this.slow > 0; const was = this.level0, first = !was; this.lit = v; this.crude = e?.crude;      // crude: the stand-in until light_layers.js has arrived
    this.twins.relight(); this.rtScene.relight(this.renderer, e?.glow); this.pickLights(this.view.uEye.value);
    const t = performance.now(), around = all || first || t - (this.asked || 0) > 400; if (around) this.asked = t; if (this.look) this.rtScene.capture(this.renderer, this.look, { around, wait: all || first }); this.slow = this.patience; const now = this.level0 = [L.uniforms.uEnvRef.value, ...L.uniforms.uSpotCol.value.map(c => c.x)], top = Math.max(...now, 1e-3);
    return !first && !!was && (!!e?.playing || now.every((x, i) => Math.abs(x - was[i]) < 0.12 * Math.max(x, was[i], i ? 0.3 * top : 0)));
  }
  pickLights(eye) {                                // the strongest ones here, if there are too many
    const k = q => q.color[0] / (4 + eye.distanceToSquared(_v.fromArray(q.pos))), L = this.lights.length > LAMP_N ? [...this.lights].sort((a, b) => k(b) - k(a)).slice(0, LAMP_N) : this.lights, u = this.rays, g = this.lighting.uniforms.uLampGain?.value ?? 1, e = this.lighting.evening, f = e?.glow.globes ?? 1;
    L.forEach((q, i) => { const on = e ? e.lampOn(q.pos[0], q.pos[2]) : 1; u.uLamp.value[i].set(...q.pos, q.r); u.uLampI.value[i].set(...q.color.map(c => c * g * f * on), on); }); u.uLampN.value = L.length;      // w: is it switched on?
  }
  // A ball around everybody. One person can be drawn by several meshes (body, hair, simple shapes for the distance and for shadows).
  findPeople() {
    const M = new THREE.Matrix4(), seen = new Map();
    this.twins.objects.forEach((o, i) => {
      if (!/:(skin|person|people)/.test(this.twins.base[i].name)) return; const g = o.geometry; if (!g.boundingSphere) g.computeBoundingSphere();
      for (let j = 0; j < (o.isInstancedMesh ? o.count : 1); j++) {
        M.copy(o.matrixWorld); if (o.isInstancedMesh) { o.getMatrixAt(j, M); M.premultiply(o.matrixWorld); } const c = g.boundingSphere.center.clone().applyMatrix4(M), r = g.boundingSphere.radius * M.getMaxScaleOnAxis(), e = M.elements;
        const key = o.isInstancedMesh ? e[12].toFixed(1) + ',' + e[14].toFixed(1) : c.x.toFixed(1) + ' ' + c.z.toFixed(1), q = seen.get(key); if (!q) seen.set(key, new THREE.Vector4(c.x, c.y, c.z, r)); else if (r > q.w) q.set(c.x, c.y, c.z, r);
      }
    }); this.people = [...seen.values()];
  }
  pickPeople(eye, far) {                           // those near enough for the shadow at their feet to be seen
    const u = this.m.diff.uniforms, d = q => (q.x - eye.x) ** 2 + (q.z - eye.z) ** 2, all = this.people.length > FOLK_N ? [...this.people].sort((a, b) => d(a) - d(b)) : this.people; let k = 0; for (const l of [this.lighting.walking || [], all]) for (const q of l) if (k < FOLK_N && Math.hypot(q.x - eye.x, q.y - eye.y, q.z - eye.z) < far + q.w) u.uFolk.value[k++].copy(q); u.uFolkN.value = k;
  }
  // Rays per pixel of the ray tracing buffers in the last picture (reads the card back: for tests only).
  count() { const B = this.live, t = B.raw, a = new Uint16Array(B.w * B.h * 4); this.renderer.readRenderTargetPixels(t, 0, 0, B.w, B.h, a, undefined, 2); let n = 0; for (let i = 2; i < a.length; i += 4) n += THREE.DataUtils.fromHalfFloat(a[i]); return n / (B.w * B.h); }
  // Milliseconds of every pass on this card, at the present size and view (waits for the card: for tests only). forward: [without, with] ray tracing.
  measure(camera = this.camera, target = this.target, k = 12) {
    if (!this.live) this.render(this.renderer, { camera }); const r = this.renderer, gl = r.getContext(), B = this.live, m = this.m, state = this.keep(), out = { size: B.w + 'x' + B.h, rays: +this.count().toFixed(2) }, px = new Float32Array(4), T = this.twins;
    const sync = () => { r.setRenderTarget(B.out); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.FLOAT, px); }, time = f => { f(); sync(); const t = performance.now(); for (let i = 0; i < k; i++) f(); sync(); return +((performance.now() - t) / k).toFixed(2); };
    out.sync = time(() => {}); this.setCamera(camera, true, B.w, B.h); out.guide = time(() => this.drawGuide(B.guide[B.flip])); for (const n of ['spec', 'diff', 'lamps']) out[n] = time(() => this.draw(m[n], B.raw));
    out.temporal = time(() => this.draw(m.temporal, B.hist[B.flip])); const src = B.hist[B.flip].textures; for (const n of ['first', 'next', 'last']) { bind(m[n].uniforms, src, 'tD', 'tS', 'tX', 'tV'); out[n] = time(() => this.draw(m[n], n === 'last' ? B.out : B.chain[0])); }
    const scene = () => { r.setRenderTarget(target); r.clear(); r.render(this.scene, camera); }; out.forward = [time(scene), 0]; this.begin(); out.forward[1] = time(scene); this.end(); this.restore(state); this.fresh = true;
    out.total = +(out.guide + out.spec + out.diff + out.lamps + out.temporal + out.first + (this.params.steps - 2) * out.next + out.last).toFixed(2); return out;
  }
  signature() { const u = this.lighting.uniforms; let s = (u.uLampGain?.value ?? 1).toFixed(3); for (const c of u.uSpotCol.value) s += c.y.toFixed(2); return s; }   // changes when a light is switched or dimmed
  keep() { const r = this.renderer, c = new THREE.Color(); r.getClearColor(c); const s = { t: r.getRenderTarget(), a: r.autoClear, c, k: r.getClearAlpha() }; r.autoClear = false; return s; }
  restore(s) { const r = this.renderer; r.setRenderTarget(s.t); r.autoClear = s.a; r.setClearColor(s.c, s.k); }
  dispose() { disposeSet(this.live); disposeSet(this.still); this.live = this.still = null; this.twins.dispose(); for (const m of Object.values(this.m)) m.dispose(); this.tri.geometry.dispose(); this.rtScene.dispose?.(); }
}

const _v = new THREE.Vector3();
const vec4s = n => Array.from({ length: n }, () => new THREE.Vector4());
const salt = (x, y) => new THREE.Vector2(x, y);
const bind = (u, tex, ...names) => names.forEach((n, i) => { u[n].value = tex[i]; });
const disposeSet = s => { if (s) for (const t of [...s.guide, s.raw, ...s.hist, ...s.chain, s.out]) { t.depthTexture?.dispose(); t.dispose(); } };
const maxDiff = (a, b) => { let d = 0; for (let i = 0; i < 16; i++) d = Math.max(d, Math.abs(a.elements[i] - b.elements[i])); return d; };
function pass(fragmentShader, uniforms, defines = {}, add = false) {
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: RT_VERT, fragmentShader, uniforms, defines, depthTest: false, depthWrite: false, toneMapped: false,
    ...(add ? { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor } : { blending: THREE.NoBlending }) });
}
