// Széchenyi at night: puts the parts together and runs the frame loop.
import * as THREE from 'three';
import layout from './layout.js';
import { MANIFEST } from './manifest.js';
import { Lighting, SPOT_N } from './lighting.js';
import { Loader, buildWorld, buildSky } from './world.js';
import { Fog, FOG_APPLY_GLSL } from './fog.js';
import { Water, Fountains, LaneRopes, PlanarReflection, wetGround } from './water.js';
import { Post } from './post.js';
import { Walker } from './controls.js';
import { Sound } from './audio.js';
import { UI } from './ui.js';
import { VIEWS, BATHERS, EXTRA, SCANS, LIGHTMAPS } from './scene_data.js';

const Q = new URLSearchParams(location.search), TEST = Q.has('test');
const canvas = document.getElementById('view');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false, depth: false });
  if (!renderer.extensions.has('EXT_color_buffer_float') && !renderer.extensions.has('EXT_color_buffer_half_float')) throw new Error('WebGL cannot draw into float textures');
} catch (e) { new UI().error(e); throw e; }         // say so instead of leaving a black page
renderer.toneMapping = THREE.NoToneMapping; renderer.info.autoReset = false;
const coarse = matchMedia('(pointer: coarse)').matches;

// ------------------------------------------------------------------ quality
const LEVELS = {                                    // dpr: a phone packs three pixels into one CSS pixel, so it needs more than a laptop to look sharp
  low: { dpr: coarse ? 1.25 : 0.75, msaa: 0, fog: 0.3, steps: 22, refl: 0.3, interior: 'simple', tile: 1024 },
  medium: { dpr: coarse ? 1.5 : 1, msaa: 2, fog: 0.4, steps: 32, refl: 0.4, interior: 'full', tile: 2048 },
  high: { dpr: coarse ? 1.75 : 1.5, msaa: 4, fog: 0.5, steps: 44, refl: 0.5, interior: 'full', tile: 2048 },
  max: { dpr: 2, msaa: 4, fog: 0.5, steps: 56, refl: 0.7, interior: 'full', tile: 2048 },
};
const gpu = (() => { try { const g = renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return String(g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER)); } catch { return ''; } })();
const strong = /RTX|GTX 1[06]|RX [6-9]\d{3}|Arc.*[AB][57]\d0|Apple M\d+ (Pro|Max|Ultra)|Apple M[3-9]/i.test(gpu);
// Laptops with two graphics chips often hand a page the weak one that sits in the processor; only the owner can change that.
const chip = !coarse && /Windows/.test(navigator.userAgent) && !/Arc/i.test(gpu) ? /Intel\(R\) [\w() ]*?Graphics|Radeon(?:\(TM\))?(?: Vega \d+| \d+M)? Graphics/i.exec(gpu)?.[0].replace(/\((R|TM)\)/g, '') : null;
const state = { quality: Q.get('q') || (coarse ? 'low' : strong ? 'high' : 'medium'), density: 1, wind: 1, beams: 1, exposure: 1, spots: Array(SPOT_N).fill(true), showSources: false, sound: true, sensitivity: 1, invertY: false };
try { Object.assign(state, JSON.parse(localStorage.getItem('bath-mouse') || '{}')); } catch { /* no storage here: the defaults stay */ }
let scaleAuto = 1;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(64, 1, 0.08, 320);
const lighting = new Lighting(renderer, layout, { tile: LEVELS[state.quality].tile });
let ropes, world, fog, water, fountains, reflection, post, walker, sound, sky, bathers = [], markers;

const ui = new UI({
  views: VIEWS.map(v => ({ name: v.name, text: v.text })), spots: layout.spots.map(s => s.id), state,
  onEnter: () => { sound?.start(); running = true; goTo(0, true); },
  onView: i => goTo(i),
  onParam: (name, value) => setParam(name, value),
});

function setParam(name, v) {
  const m = /^spot(\d)$/.exec(name);
  if (m) { state.spots[+m[1]] = v; lighting.spots[+m[1]].on = v ? 1 : 0; lighting.updateSpots(); fog.reset(); return; }
  state[name] = v;
  if (name === 'beams') { lighting.spots.forEach(s => { s.gain = v; }); lighting.updateSpots(); }
  if (name === 'quality') { autoLevel = false; scaleAuto = 1; Object.assign(meter, METER); applyQuality(); }
  if (name === 'showSources') markers.visible = v;
  if (name === 'sound') sound?.setMuted(!v);
  if (name === 'sensitivity' || name === 'invertY') { walker[name] = v; try { localStorage.setItem('bath-mouse', JSON.stringify({ sensitivity: state.sensitivity, invertY: state.invertY })); } catch { /* private window */ } }
}

function goTo(i, instant = false) {
  const v = VIEWS[i]; walker.teleport({ pos: v.pos, look: v.look, water: v.water ?? false }); reflection.valid = false; fog.reset(); post.resetExposure(); ui.caption(v.text);
}

function applyQuality() {
  const L = LEVELS[state.quality];
  post.setQuality({ msaa: L.msaa, bloom: true }); fog.setQuality({ scale: L.fog });
  water.setQuality({ reflectionScale: L.refl, interior: L.interior }); resize();
}
// The canvas keeps its size; only the picture inside is drawn smaller when the frame rate drops (the last pass enlarges and
// sharpens it). Changing the canvas itself would clear it and flash.
const seen = { w: 0, h: 0, d: 0, t: 0 };
let fovBase = 62; const zoomed = () => fovBase * (1 - 0.6 * (walker?.zoom || 0));       // right mouse button: like stepping up to it
function resize() {
  const w = innerWidth, h = innerHeight, L = LEVELS[state.quality], dpr = Math.min(devicePixelRatio || 1, L.dpr);
  Object.assign(seen, { w, h, d: devicePixelRatio, t: performance.now() }); if (!w || !h) return;
  const cw = Math.max(2, Math.floor(w * dpr)), ch = Math.max(2, Math.floor(h * dpr)), W = Math.max(2, Math.floor(cw * scaleAuto)), H = Math.max(2, Math.floor(ch * scaleAuto));
  if (canvas.width !== cw || canvas.height !== ch) renderer.setDrawingBufferSize(cw, ch, 1);
  fog.setQuality({ steps: L.steps * (0.4 + 0.6 * scaleAuto) });                         // 0.7 of the steps at half size
  reflection.every = state.quality === 'low' || scaleAuto < 0.8 ? 2 : 1;
  camera.aspect = w / h; fovBase = w < h ? 76 : 62; camera.fov = zoomed(); camera.updateProjectionMatrix();
  post.setSize(W, H, cw, ch); fog.setSize(W, H); reflection.setSize(W, H);
}

// ------------------------------------------------------------------ boot
async function boot() {
  const ld = new Loader(MANIFEST, (a, b) => ui.setProgress(a, b), coarse ? { maxSize: 1024, aniso: 4 } : {});   // phones: a quarter of the texture memory
  const T = p => ld.tex('tex/' + p);
  reflection = new PlanarReflection({ size: 960, scale: LEVELS[state.quality].refl });
  const [n3, nh, blue, wn, wn2, ca, pa, pn, po, ta, colliders] = await Promise.all([
    ld.volume('tex/noise3d.json', 64, 4), ld.volume('tex/noise3d_hi.json', 32, 1), ld.tex('tex/bluenoise.png', { mip: false, aniso: 1 }),
    T('water_n.jpg'), T('water_n2.jpg'), T('caustics.jpg'), ld.tex('tex/pool_tile_a.jpg', { srgb: true }), T('pool_tile_n.jpg'), T('pool_tile_orm.jpg'),
    ld.tex('tex/tile_blue_a.jpg', { srgb: true }), fetch('assets/colliders.json').then(r => r.json()).catch(() => null)]);
  blue.minFilter = blue.magFilter = THREE.NearestFilter;
  world = await buildWorld(ld, lighting, layout, { ground: name => wetGround({ reflection, mask: name === 'cobble' ? 'b' : name === 'tile_blue' ? 0.8 : 0.5 }), lightmaps: LIGHTMAPS, scans: SCANS, bathers: BATHERS, extra: EXTRA });
  scene.add(world.root); sky = buildSky(); scene.add(sky);
  world.root.traverse(o => { if (o.isInstancedMesh && o.userData.prop?.startsWith('bather')) bathers.push(o); });
  world.root.traverse(o => { if (o.isMesh && /glass_lamp|flood_lens/.test(o.material.name)) o.castShadow = false; });
  water = new Water(lighting, layout, { waterN: wn, waterN2: wn2, poolTile: { a: pa, n: pn, orm: po }, tileBlue: ta, caustics: ca }, reflection);
  fountains = new Fountains(lighting, layout); scene.add(water.object, fountains.object);
  ropes = new LaneRopes(lighting); scene.add(ropes.object);
  markers = buildMarkers(); scene.add(markers);
  fog = new Fog(renderer, lighting, layout, { noise3d: n3, noiseHi: nh, blueNoise: blue });
  post = new Post(renderer, { blueNoise: blue }); Object.assign(post.look, { ev: 0.3, contrast: 1.44 });
  water.setBodies?.(Object.values(BATHERS).flat().map(([x, z]) => [x, z, 0.2, 0.75]).slice(0, 24));
  const people = Object.values(BATHERS).flat().map(([x, z]) => [x, z, 1.15]);     // one keeps a polite distance
  walker = new Walker(camera, canvas, layout, colliders && { ...colliders, circles: [...(colliders.circles || []), ...people] }); sound = new Sound(layout); ui.bindWalker(walker);
  walker.sensitivity = state.sensitivity; walker.invertY = state.invertY;
  walker.on('step', s => sound.step?.(s)); walker.on('enterWater', p => sound.splash?.(p)); walker.on('leaveWater', e => { if (!e?.silent) post.wetLens(1); sound.splash(e); }); walker.on('splash', e => sound.splash(e));
  applyQuality();
  if (TEST) addEventListener('resize', resize);     // the live loop looks at the window size itself
  walker.teleport({ pos: VIEWS[0].pos, look: VIEWS[0].look, water: VIEWS[0].water });
  scene.updateMatrixWorld();
  scene.traverse(o => { const far = o.userData.mirrorFar; if (far === undefined) return; if (!o.boundingSphere && !o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
    small.push({ o, far, ball: (o.boundingSphere || o.geometry.boundingSphere).clone().applyMatrix4(o.matrixWorld) }); });
  const blank = blankEnvironment(); scene.environment = blank.texture; scene.environmentIntensity = 0.55;
  await precompile().catch(e => console.warn(e)); blank.dispose();
  bake();
  if (!TEST) {                                      // one hidden picture with everything in view: drivers finish pipelines and uploads at the first draw
    const all = []; scene.traverse(o => { if (o.isMesh && o.frustumCulled) { o.frustumCulled = false; all.push(o); } });
    frame(0.016); for (const o of all) o.frustumCulled = true;
  }
  frame(0.016, true); ui.ready(); if (chip) ui.gpuNote(chip); setTimeout(() => sound.prepare(), 300);
}

// Compiles all shaders before the first picture, in parallel where the browser can. The render target matters: three.js builds
// another variant for the canvas. The mirror pass and the environment map use the same programs as the main pass.
function precompile() {
  const jobs = [], add = (target, sc, cam) => { renderer.setRenderTarget(target); jobs.push(renderer.compileAsync(sc, cam)); };
  add(post.sceneTarget, scene, camera);
  for (const m of [fog.march, fog.resolve]) { fog.mesh.material = m; add(fog.raw, fog.scene, fog.cam); }
  add(water.sim.b, water.simScene, water.simCam);
  jobs.push(...post.precompile(renderer, FOG_APPLY_GLSL)); renderer.setRenderTarget(null);
  return Promise.all(jobs);
}

// Pictures that are drawn once: the floodlights' shadow maps, and the courtyard as mirror-like materials see it.
let env = null;
function blankEnvironment() {                      // black, but of the same kind as the real one, so that materials need only one shader
  const t = new THREE.WebGLRenderTarget(768, 1024, { type: THREE.HalfFloatType, depthBuffer: false }); t.texture.mapping = THREE.CubeUVReflectionMapping;
  renderer.setRenderTarget(t); renderer.clear(); renderer.setRenderTarget(null); return t;
}
function bake() {
  reflection.valid = false; reflection.uniforms.uReflInfo.value.w = 0; reflection.uniforms.uReflTex.value = reflection.black;
  lighting.renderShadows(renderer, scene);
  const pm = new THREE.PMREMGenerator(renderer), blank = blankEnvironment(), hide = [water.object, fountains.object]; hide.forEach(o => { o.visible = false; });
  scene.environment = blank.texture; env?.dispose();
  env = pm.fromScene(scene, 0.02, 0.1, 250, { size: 256, position: new THREE.Vector3(8, 2.2, 13) }); hide.forEach(o => { o.visible = true; });
  scene.environment = env.texture; blank.dispose(); pm.dispose();
}

function buildMarkers() {                          // thin cones that show where each floodlight stands and points
  const g = new THREE.Group(); g.visible = false;
  layout.spots.forEach(s => {
    const len = 5, a = Math.tan(THREE.MathUtils.degToRad(s.half)) * len, geo = new THREE.ConeGeometry(a, len, 28, 1, true); geo.translate(0, -len / 2, 0); geo.rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: new THREE.Color(...s.color).multiplyScalar(1.6), wireframe: true, transparent: true, opacity: 0.35, depthWrite: false }));
    m.position.fromArray(s.pos); m.lookAt(...s.tgt); g.add(m);
  });
  return g;
}

// ------------------------------------------------------------------ frame
const BODY = Object.values(BATHERS).flat();
let rippleT = 0, running = false, time = 0, last = 0;
const small = [], hidden = [];                     // small: { o, far, ball } things that the mirror image leaves out beyond far metres
function frame(dt, force) {
  renderer.info.reset(); time += dt;
  walker.update(dt);
  if (!walker.frozen && Math.abs(camera.fov - zoomed()) > 0.01) { camera.fov = zoomed(); camera.updateProjectionMatrix(); }
  lighting.setVisitor(camera.position, walker.yaw, { wave: walker.waving, time, floorY: walker.floorY ?? 0 });
  sky.material.uniforms.uTime.value = time;
  rippleT += dt;
  if (rippleT > 0.16) { rippleT = 0;
    if (walker.inWater && walker.moving > 0.1) water.addRipple(camera.position.x, camera.position.z, 0.5);
    const all = BODY[(Math.random() * BODY.length) | 0]; water.addRipple(all[0], all[1], 0.12 + Math.random() * 0.15); }
  water.update({ time, dt, camera }); fountains.update(time); ropes.update(time);
  hidden.length = 0; hidden.push(water.object, markers);
  for (const s of small) if (s.far === 0 || camera.position.distanceTo(s.ball.center) - s.ball.radius > s.far) hidden.push(s.o);
  const e = camera.matrixWorld.elements, below = -e[9] - Math.tan(camera.fov * Math.PI / 360) * e[5] < 0.03;   // does the lower edge of the picture look down?
  reflection.render(renderer, scene, camera, hidden, below);
  renderer.setRenderTarget(post.sceneTarget); renderer.clear(); renderer.render(scene, camera); renderer.setRenderTarget(null);
  fog.render(renderer, { depthTexture: post.sceneTarget.depthTexture, camera, time, dt, density: state.density, wind: [-0.2 * state.wind, 0.1 * state.wind] });
  post.render(renderer, { fogTexture: fog.texture, fogAux: fog.auxTexture, fogApplyGLSL: FOG_APPLY_GLSL, camera, time, dt, exposure: state.exposure });
  if (sound) { sound.steam = Math.min(1, state.density * 0.5); sound.wind = state.wind; sound.update(camera, walker); }
}

// Keeps it fluid: trades resolution for frame rate. Measured once a second. A step down is sized to reach the goal at once and
// taken when two seconds in a row are slow; a step up is small, needs four good seconds, and is taken back (and not tried again
// for a while) when it was too much. Between 40 and 56 frames nothing changes, so the picture does not pump.
const METER = { n: 0, t: 0, wait: 2, low: 0, high: 0, from: null, back: 0, ceil: 1, until: 0, pause: 20, cap: 0 }, MIN_SCALE = 0.5;
const meter = { ...METER, clock: 0 };
let autoLevel = !Q.has('q'), stale = false;
function setScale(s) { scaleAuto = THREE.MathUtils.clamp(s, MIN_SCALE, 1); stale = true; meter.wait = 1; meter.low = meter.high = 0; }
function measure(dt) {
  const m = meter; m.n++; m.t += dt; if (m.t < 1 || m.n < 4) return;
  const fps = m.n / m.t; m.clock += m.t; m.n = m.t = 0;
  if (m.wait > 0) { m.wait--; return; }            // new render targets cost a slow frame or two
  ui.setFps?.(fps);
  if (m.clock > m.until) m.ceil = 1;
  if (m.back) { const b = m.back; m.back = 0; if (fps < 48) { m.ceil = b; m.until = m.clock + m.pause; m.pause = Math.min(m.pause * 2, 320); setScale(b); return; } }
  if (fps >= 40) {
    m.low = 0; m.from = null; if (fps > 50) m.cap = 0;
    if (fps > 56 && scaleAuto < m.ceil) { if (++m.high > 3) { m.back = scaleAuto; setScale(Math.min(m.ceil, scaleAuto * 1.12)); } } else m.high = 0;
    return;
  }
  m.high = 0; if (++m.low < (fps < 25 ? 1 : 2) || (m.cap && fps > m.cap * 0.7)) return;
  m.from ||= { s: scaleAuto, fps };
  if (scaleAuto > MIN_SCALE) setScale(scaleAuto * THREE.MathUtils.clamp(Math.sqrt(fps / 50), 0.6, 0.9));
  else if (m.from.s > MIN_SCALE && fps < m.from.fps * 1.15) { m.cap = fps; const s = m.from.s; m.from = null; setScale(s); }   // far fewer pixels changed nothing: a battery saver or the processor sets the pace, so keep the sharp picture
  else if (autoLevel && fps < 24 && state.quality === 'medium') {
    setParam('quality', 'low'); setScale(0.67); const r = document.querySelector('input[name="bath-quality"][value="low"]'); if (r) r.checked = true;
  }
}
document.addEventListener('visibilitychange', () => { meter.n = meter.t = 0; meter.wait = 1; });

// The browser may take the graphics card away (sleep, driver reset, too many tabs). Usually it comes back within moments.
let lost = false, lostTimer = 0;
canvas.addEventListener('webglcontextlost', () => {
  const tell = () => { if (document.hidden) { lostTimer = setTimeout(tell, 2500); return; } lostTimer = 0; document.exitPointerLock?.();
    ui.error(new Error('context lost'), 'The graphics card stopped responding. Try again. If it happens once more, choose a lower picture quality.'); };
  lost = true; clearTimeout(lostTimer); lostTimer = setTimeout(tell, 2500);
});
canvas.addEventListener('webglcontextrestored', () => {
  if (!lostTimer || !env) return;                  // the message is already up, or loading had not finished
  clearTimeout(lostTimer); lostTimer = 0; lost = false; bake(); fog.reset(); post.snap = 2; meter.wait = 2;
});

function loop(now) {
  requestAnimationFrame(loop);
  const dt = (now - last) / 1000; last = now;
  if (!running || lost || document.hidden) return;
  if (stale || ((innerWidth !== seen.w || innerHeight !== seen.h || devicePixelRatio !== seen.d) && now - seen.t > 150)) { stale = false; resize(); }   // before drawing, so nothing flashes
  frame(Math.min(dt, 0.1)); measure(dt);
}

boot().then(() => {
  // test hook: render n frames from a given eye point without the live loop
  window.shot = (pos, look, n = 24, opt = {}) => { ui.hide?.(); if (opt.fov) { camera.fov = opt.fov; camera.updateProjectionMatrix(); } walker.frozen = true;
    camera.position.set(...pos); camera.lookAt(...look); camera.updateMatrixWorld(); const e = new THREE.Euler().setFromQuaternion(camera.quaternion, 'YXZ'); walker.yaw = e.y; reflection.valid = false; fog.reset(); post.resetExposure(); for (let i = 0; i < n; i++) frame(1 / 30); return JSON.stringify(renderer.info.render); };
  window.APP = { THREE, renderer, scene, camera, lighting, world, fog, water, post, walker, state, setParam, goTo, frame, ui };
  window.READY = true; if (!TEST) requestAnimationFrame(loop);
}).catch(e => { console.error(e); ui.error?.(e); });
