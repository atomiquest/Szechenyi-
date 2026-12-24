// Széchenyi at night: puts the parts together and runs the frame loop.
import * as THREE from 'three';
import layout from './layout.js';
import * as FILES from './manifest.js';
import { Lighting, SPOT_N } from './lighting.js';
import { Loader, buildWorld, buildSky } from './world.js';
import { Fog, FOG_APPLY_GLSL } from './fog.js';
import { Water, LaneRopes, PlanarReflection, wetGround } from './water.js';
import { Fountains } from './fountains.js';
import { setSurfaceQuality } from './surfaces.js';
import { Post } from './post.js';
import { FRAME, fetchAgain } from './frame.js';
import { drawPoolMap } from './poolmap.js';
import { Walker } from './controls.js';
import { Sound } from './audio.js';
import { UI } from './ui.js';
import { VIEWS, BATHERS, EXTRA, SCANS, LIGHTMAPS, ALONE } from './scene_data.js';
import { Evening } from './evening.js';

const Q = new URLSearchParams(location.search), TEST = Q.has('test') || !!globalThis.BATH_TEST;
const canvas = document.getElementById('view');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false, depth: false });
  if (!renderer.extensions.has('EXT_color_buffer_float') && !renderer.extensions.has('EXT_color_buffer_half_float')) throw new Error('WebGL cannot draw into float textures');
} catch (e) { new UI().error(e); throw e; }         // say so instead of leaving a black page
renderer.toneMapping = THREE.NoToneMapping; renderer.info.autoReset = false;
// The library keeps a buffer bound while a read-back that does not wait is under way; a read-back that waits fails then and returns nothing.
// So the waiting kind puts that buffer aside for its moment. (The ray tracer takes the light around it both ways.)
{ const read = renderer.readRenderTargetPixels.bind(renderer), gl = renderer.getContext();
  renderer.readRenderTargetPixels = (...a) => { const b = gl.PIXEL_PACK_BUFFER ? gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) : null; if (!b) return read(...a); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null); try { return read(...a); } finally { gl.bindBuffer(gl.PIXEL_PACK_BUFFER, b); } }; }
const coarse = matchMedia('(pointer: coarse)').matches;

// ------------------------------------------------------------------ quality
const LEVELS = {                                    // dpr: canvas pixels per CSS pixel at most; scale: share of them that is drawn, the rest comes from the pictures before (taa.js)
  low: { dpr: coarse ? 1.5 : 1, scale: coarse ? 0.67 : 0.5, taps: 6, fog: 0.4, steps: 22, refl: 0.3, interior: 'simple', tile: 1024, stone: { relief: 0, detailRange: 2 } },
  medium: { dpr: coarse ? 1.75 : 1.25, scale: 0.67, taps: 6, fog: 0.45, steps: 32, refl: 0.4, interior: 'full', tile: coarse ? 1024 : 2048, stone: { relief: 8 } },
  high: { dpr: coarse ? 2 : 1.5, scale: 0.77, taps: 9, fog: 0.5, steps: 48, refl: 0.6, interior: 'full', tile: coarse ? 1024 : 2048, stone: { relief: 16, reliefRange: 9, detailRange: 7 } },
  max: { dpr: 2, scale: 1, taps: 9, fog: 0.5, steps: 64, refl: 0.8, interior: 'full', tile: coarse ? 1024 : 2048, stone: { relief: 24, reliefRange: 12, detailRange: 9 } },
};
const gpu = (() => { try { const g = renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return String(g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER)); } catch { return ''; } })();
const strong = /RTX|GTX 1[06]|RX [6-9]\d{3}|Arc.*[AB][57]\d0|Apple M\d+ (Pro|Max|Ultra)|Apple M[3-9]/i.test(gpu);
// Laptops with two graphics chips often hand a page the weak one that sits in the processor; only the owner can change that.
const chip = !coarse && /Windows/.test(navigator.userAgent) && !/Arc/i.test(gpu) ? /Intel\(R\) [\w() ]*?Graphics|Radeon(?:\(TM\))?(?: Vega \d+| \d+M)? Graphics/i.exec(gpu)?.[0].replace(/\((R|TM)\)/g, '') : null;
const state = { quality: Q.get('q') || (coarse ? 'low' : strong ? 'high' : 'medium'), density: 1, wind: 1, beams: 1, exposure: 1, spots: Array(SPOT_N).fill(true), showSources: false, sound: true, sensitivity: 1, invertY: false };
try { Object.assign(state, JSON.parse(localStorage.getItem('bath-mouse') || '{}')); } catch { /* no storage here: the defaults stay */ }
let scaleAuto = 1, phone = null;      // phone: js/phone.js, size of the picture and pace on phones and tablets

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(64, 1, 0.08, 320);
const lighting = new Lighting(renderer, layout, { tile: LEVELS[state.quality].tile });
let ropes, world, fog, water, fountains, reflection, post, walker, sound, sky, bathers = [], markers, evening;      // evening: the clock from daylight to night

const ui = new UI({
  views: VIEWS.map(v => ({ name: v.name, text: v.text })), spots: layout.spots.map(s => s.id), state,
  onEnter: () => { sound?.start(); running = true; goTo(0, true); if (back) { walker.teleport(back); back = null; } },
  onView: i => goTo(i),
  onParam: (name, value) => setParam(name, value),
  onPhoto: () => togglePhoto(), onSave: () => savePhoto(), onNightfall: () => nightfall(),
});

let reshoot = 0;
function setParam(name, v) {
  const m = /^spot(\d)$/.exec(name), shooting = photo?.active && name !== 'sound' && name !== 'sensitivity' && name !== 'invertY';
  const again = () => { if (!shooting) return; photo.stop(); clearTimeout(reshoot); if (name !== 'quality' && name !== 'rays') reshoot = setTimeout(() => { if (running && !photo.active) photo.start(); }, 300); };      // a photo that is being exposed shows the state it was started in: it starts anew, once the slider rests
  if (m) { state.spots[+m[1]] = v; lighting.spots[+m[1]].on = v ? 1 : 0; lighting.updateSpots(); fog.reset(); post.touch(); again(); return; }
  state[name] = v; post?.touch();
  if (name === 'beams') { lighting.spots.forEach((s, i) => { s.gain = v * evening.spots[i]; }); lighting.updateSpots(); }
  if (name === 'clock') evening.set(v);
  if (name === 'quality') { autoLevel = false; scaleAuto = 1; Object.assign(meter, METER); phone?.rest(); applyQuality(); }
  if (name === 'showSources') markers.visible = v;
  if (name === 'rays') setRays(v);
  if (name === 'sound') sound?.setMuted(!v);
  if (name === 'sensitivity' || name === 'invertY') { walker[name] = v; try { localStorage.setItem('bath-mouse', JSON.stringify({ sensitivity: state.sensitivity, invertY: state.invertY })); } catch { /* private window */ } }
  again();
}

let placed = null;                                // phones: which place was chosen, as long as the visitor has not moved
function goTo(i, instant = false) {
  const v = VIEWS[i], tall = coarse && innerWidth < innerHeight, u = tall && v.tall || {}; walker.teleport({ pos: u.pos || v.pos, look: u.look || v.look, zoom: u.zoom || 0, water: v.water ?? false }); if (coarse) placed = { i, tall, at: walker.position.clone(), yaw: walker.tYaw }; if (phone?.settle()) stale = true; reflection.valid = false; fog.reset(); post.resetHistory(); rt?.reset(); ui.caption(v.text);
}

const PEOPLE_NEAR = { low: 7, medium: 10, high: 15, max: 20 };      // metres within which people are drawn with every detail
let folk = null, crowd = null;                    // the people, those who stand and those who walk, see later()
function applyQuality() {
  if (folk) folk.near = PEOPLE_NEAR[state.quality]; if (crowd) crowd.near = PEOPLE_NEAR[state.quality];
  const L = LEVELS[state.quality];
  post.setQuality({ taps: L.taps }); fog.setQuality({ scale: L.fog });
  water.setQuality({ reflectionScale: L.refl, interior: L.interior }); fountains.setQuality(state.quality); setSurfaceQuality(L.stone); resize();
}
// The canvas keeps its size; only the picture inside is drawn smaller when the frame rate drops (the last pass enlarges and
// sharpens it). Changing the canvas itself would clear it and flash.
const seen = { w: 0, h: 0, d: 0, t: 0 };
let fovBase = 62; const zoomed = () => fovBase * (1 - 0.6 * (walker?.zoom || 0));       // right mouse button: like stepping up to it
function resize() {
  const w = innerWidth, h = innerHeight, L = LEVELS[state.quality], dpr = Math.min(devicePixelRatio || 1, phone ? phone.dpr(L, w, h) : L.dpr), k = FRAME.photo ? 1 : phone ? phone.scale(L) : Math.max(L.scale * scaleAuto, Math.min(L.scale, 0.5) * 0.84);
  Object.assign(seen, { w, h, d: devicePixelRatio, t: performance.now() }); if (!w || !h) return;
  const cw = Math.max(2, Math.floor(w * dpr)), ch = Math.max(2, Math.floor(h * dpr)), W = Math.max(2, Math.round(cw * k)), H = Math.max(2, Math.round(ch * k));
  if (canvas.width !== cw || canvas.height !== ch) renderer.setDrawingBufferSize(cw, ch, 1);
  fog.setQuality(phone ? phone.steam(L) : { steps: L.steps * (0.4 + 0.6 * scaleAuto) });                         // 0.7 of the steps at half size
  reflection.every = phone ? phone.every : state.quality === 'low' || scaleAuto < 0.8 ? 2 : 1;
  camera.aspect = w / h; fovBase = w < h ? 76 : 62; camera.fov = zoomed(); camera.updateProjectionMatrix();
  const [sw, sh] = phone ? phone.steady(L, cw, ch) : [W, H];      // phones: steam and mirror image keep their size when the picture changes its own, see phone.js
  post.setSize(W, H, cw, ch); fog.setSize(sw, sh); reflection.setSize(sw, sh); rt?.setSize(W, H);
  if (placed && placed.tall !== w < h) { const p = placed; placed = null; if (p.at.distanceTo(walker.position) < 0.05 && Math.abs(p.yaw - walker.tYaw) < 0.02) goTo(p.i); }      // the phone was turned: the same place, composed for the other format
}

// ------------------------------------------------------------------ ray tracing (js/rt): loaded and compiled in the background when it is first asked for
let rt = null, photo = null, rtLoad = null, loader = null, blueNoise = null;
function loadRT() {
  return rtLoad ||= (async () => {
    const [{ RayTracing }, { PhotoMode }] = await Promise.all([import('./rt/live.js'), import('./rt/photo.js')]);
    const r = await RayTracing.create({ renderer, scene, camera, lighting, loader, layout, world, sky, water, target: post.sceneTarget, blueNoise, onState: s => ui.rays?.(null, s) });
    r.setSize(post.w, post.h); rt = r; photo = new PhotoMode({ renderer, camera, rt, draw: photoDraw, onProgress: (p, n) => ui.photo?.(n, photo.target) }); photo.bind(walker); if (window.APP) Object.assign(window.APP, { rt, photo });
    ui.rays?.(null, null); if (window.APP) Object.assign(window.APP, { rt, photo }); return r;
  })().catch(e => { rtLoad = null; ui.rays?.(null, 'fail'); throw e; });
}
// 'off' | 'reflections' | 'full'
async function setRays(level) {
  state.rays = level; ui.rays?.(level, rtLoad && !rt ? 'build' : null); if (level === 'off') { rt?.setQuality('off'); return; }
  try { await loadRT(); if (state.rays === level) await rt.setQuality(level); } catch (e) { console.warn('ray tracing:', e); }
}
async function togglePhoto() {
  clearTimeout(reshoot); if (photo?.active) { photo.stop(); return; } if (!running && !TEST) return;
  try { await loadRT(); photo.start(); } catch (e) { console.warn('photo mode:', e); }
}
// The finished picture as a file: through the page host's own download function where there is one, else as an ordinary download.
const host = window.claude?.use?.('downloads').catch(() => null);
async function savePhoto() {
  const blob = await photo?.savePNG(); if (!blob) return;
  const filename = `szechenyi-${new Date().toLocaleString('sv').replace(/[ :]/g, '-')}.png`;
  try {
    const d = host && await Promise.race([host, new Promise(f => setTimeout(f, 3000, null))]);
    if (d) await d.save({ filename, data: blob });
    else { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 20000); }
    ui.photoNote?.('photoSaved');
  } catch { ui.photoNote?.('photoNoSave'); }
}
// The parts of a picture for photo mode, each drawn at the full size of the canvas while time stands still.
let scaleLive = 1;
const photoDraw = {
  size: () => [post.w, post.h],
  begin() { scaleLive = scaleAuto; scaleAuto = 1; resize(); walker.frozen = true; walker.disengage?.(); ui.photo?.(0, photo.target); },
  end() { scaleAuto = scaleLive; stale = true; walker.frozen = false; if (ui.panel?.hidden !== false) walker.engage?.(); ui.photo?.(null);      // while the panel is open the mouse belongs to its sliders
    reflection.valid = false; fog.reset(); post.touch(); meter.n = meter.t = 0; meter.wait = 2; },
  mirror() { reflection.valid = false; reflection.render(renderer, scene, camera, hidden, true); },
  scene() { renderer.setRenderTarget(post.sceneTarget); renderer.clear(); renderer.render(scene, camera); renderer.setRenderTarget(null); },
  fog() { fog.render(renderer, { depthTexture: post.sceneTarget.depthTexture, camera, time, dt: 0, density: state.density, wind: [-0.2 * state.wind, 0.1 * state.wind] }); },
  post(resolve) { post.render(renderer, { fogTexture: fog.texture, fogAux: fog.auxTexture, fogApplyGLSL: FOG_APPLY_GLSL, camera, time, dt: 0, exposure: state.exposure, resolve }); },
};
addEventListener('keydown', e => { if (e.code === 'KeyP' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); togglePhoto(); } });

// Nightfall (js/evening.js): key N, or the button. The same key stops it.
const nightfall = () => { if (!evening || photo?.active || (!running && !TEST)) return; evening.playing || evening.waiting ? evening.stop() : evening.play(); };
addEventListener('keydown', e => { if (e.code === 'KeyN' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) nightfall(); });
// Shows a cut (another time of day) through a breath of steam, like the way to another place.
const cut = change => new Promise(done => ui.through(() => { change(); reflection.valid = false; fog.reset(); post.resetHistory(); rt?.reset(); done(); }));

// ------------------------------------------------------------------ boot
const mark = n => performance.mark('bath:' + n);
async function boot() {
  mark('boot'); if (coarse) phone = new (await import('./phone.js')).Phone();
  const ld = new Loader(FILES.MANIFEST, (a, b) => ui.setProgress(a, b), coarse ? { maxSize: 1024, aniso: 4, phone: FILES.PHONE, renderer } : Q.has('tex') ? { maxSize: +Q.get('tex'), aniso: 2 } : {});   // phones: light files of their own (build/phone)
  const T = p => ld.phone ? null : ld.tex('tex/' + p); loader = ld;          // no shader reads these pictures any more: a phone does without
  reflection = new PlanarReflection({ size: 960, scale: LEVELS[state.quality].refl });
  const [n3, nh, blue, wn, wn2, ca, pa, pn, po, ta, colliders] = await Promise.all([
    ld.volume('tex/noise3d.json', 64, 4), ld.volume('tex/noise3d_hi.json', 32, 1), ld.tex('tex/bluenoise.png', { mip: false, aniso: 1 }),
    T('water_n.jpg'), T('water_n2.jpg'), T('caustics.jpg'), ld.phone ? null : ld.tex('tex/pool_tile_a.jpg', { srgb: true }), T('pool_tile_n.jpg'), T('pool_tile_orm.jpg'),
    ld.phone ? null : ld.tex('tex/tile_blue_a.jpg', { srgb: true }), fetchAgain(layout.files?.colliders || 'assets/colliders.json').then(r => r.json()).catch(() => null), lighting.loadVolume(ld, layout.files?.volume)]);
  blue.minFilter = blue.magFilter = THREE.NearestFilter; blueNoise = blue; mark('textures');
  poolMap();
  world = await buildWorld(ld, lighting, layout, { ground: name => wetGround({ reflection, mask: name === 'cobble' ? 'b' : name === 'tile_blue' ? 0.8 : 0.5 }), lightmaps: LIGHTMAPS, scans: SCANS, bathers: BATHERS, extra: EXTRA });
  mark('world'); scene.add(world.root); sky = buildSky(); scene.add(sky);
  world.root.traverse(o => { if (o.isInstancedMesh && o.userData.prop?.startsWith('bather')) bathers.push(o); });
  world.root.traverse(o => { if (o.isMesh && /glass_lamp|flood_lens/.test(o.material.name)) o.castShadow = false; });
  water = new Water(lighting, layout, { waterN: wn, waterN2: wn2, poolTile: { a: pa, n: pn, orm: po }, tileBlue: ta, caustics: ca }, reflection, { root: world.root });
  fountains = new Fountains(lighting, layout); fountains.prepare(renderer); scene.add(water.object, fountains.object);
  ropes = new LaneRopes(lighting); scene.add(ropes.object);
  markers = buildMarkers(); scene.add(markers);
  fog = new Fog(renderer, lighting, layout, { noise3d: n3, noiseHi: nh, blueNoise: blue });
  post = new Post(renderer, { blueNoise: blue });
  const people = Object.values(BATHERS).flat().map(([x, z, , , , room = 1.15]) => [x, z, room]);     // one keeps a polite distance, in a crowd less
  walker = new Walker(camera, canvas, layout, colliders && { ...colliders, circles: [...(colliders.circles || []), ...people], things: EXTRA }); sound = new Sound(layout, { alone: ALONE }); ui.bindWalker(walker);      // things: furniture and plants get their colliders from the table FOOT in controls.js
  walker.sensitivity = state.sensitivity; walker.invertY = state.invertY;
  walker.on('step', s => sound.step?.(s)); walker.on('enterWater', p => sound.splash?.(p)); walker.on('leaveWater', e => { if (!e?.silent) post.wetLens(1); sound.splash(e); }); walker.on('splash', e => sound.splash(e));
  applyQuality();
  if (TEST) addEventListener('resize', resize);     // the live loop looks at the window size itself
  { const v = VIEWS[0], u = coarse && innerWidth < innerHeight && v.tall || {}; walker.teleport({ pos: u.pos || v.pos, look: u.look || v.look, zoom: u.zoom || 0, water: v.water ?? false }); }
  scene.updateMatrixWorld();
  mirrorList(scene);
  const blank = blankEnvironment(); scene.environment = blank.texture; scene.environmentIntensity = 0.55;
  mark('compile'); await precompile().catch(e => console.warn(e)); blank.dispose(); mark('compiled');
  bake(); mark('baked');
  evening = new Evening({ renderer, scene, lighting, layout, world, water, fog, post, loader, beams: () => state.beams, environment: () => env?.texture, unseen: () => [fountains.object, markers, ...(phone?.bare(reflection.lods, [folk?.group, crowd?.group]) || [])], mapSize: strong || coarse ? undefined : 2048, cut, hear: (...a) => sound?.lamp?.(...a) }); ui.bindEvening(evening);
  const at = /^(\d\d?):(\d\d)$/.exec(Q.get('time') || ''); if (at) evening.set(+at[1] * 60 + +at[2]);      // ?time=15:40 opens the page at another time of day
  if (!TEST) {                                      // one hidden picture with everything in view: drivers finish pipelines and uploads at the first draw
    const all = []; scene.traverse(o => { if (o.isMesh && o.frustumCulled) { o.frustumCulled = false; all.push(o); } });
    frame(0.016); for (const o of all) o.frustumCulled = true;
  }
  if (phone && !TEST) { const g = renderer.getContext(), px = new Uint8Array(4); phone.tune(() => { resize(); frame(0.016); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px); }); resize(); }
  frame(0.016, true); mark('ready'); ui.ready(); if (chip) ui.gpuNote(chip); setTimeout(() => sound.prepare(), 300);
}

// What the mirror image may leave out, see `small`.
function mirrorList(root) {
  root.traverse(o => { const far = phone && o.isMesh ? phone.mirror(o) : o.userData.mirrorFar; if (far === undefined) return; if (!o.boundingSphere && !o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
    small.push({ o, far, ball: (o.boundingSphere || o.geometry.boundingSphere).clone().applyMatrix4(o.matrixWorld) }); });
}
// Things that arrive after the start. On a slow line the order counts: furniture and statues, people and the traced scene (rays), fine
// ornaments; the full pictures come in beside them. Shaders are compiled before anything appears, so nothing stutters.
async function later(rays) {
  const show = async (g, parent = world.root) => {
    renderer.setRenderTarget(post.sceneTarget); const ready = renderer.compileAsync(g, camera, scene); renderer.setRenderTarget(null); await ready.catch(e => console.warn(e));
    parent.add(g); g.updateMatrixWorld(true); mirrorList(g); phone?.whole(); lighting.renderShadows(renderer, scene); rt?.refresh(); fog.reset(); post.touch();
  };
  const add = async load => { const g = await load?.({ attach: false }); if (g) { await show(g); if (phone) { phone.learn(g); if (load === world.things) reflection.simplify(g).catch(() => {}); } } };
  const guests = async () => {
    if (ALONE) return;                             // the visitor has the courtyard to himself: the guests' files are not even asked for
    const { buildPeople } = await import('./people.js'), p = await buildPeople(loader, lighting, BATHERS, layout.water_y, { near: PEOPLE_NEAR[state.quality] }); p.update(camera, 0); p.group.updateMatrixWorld(true);
    await show(p.group, scene); folk = p; if (window.APP) window.APP.folk = p; water.setBodies?.(BODY.map(([x, z, turn]) => [x, z, 0.2, 0.75, turn]));
  };
  const walkers = async () => {                    // they share the pictures of the others
    if (ALONE) return;
    const { buildWalkers } = await import('./walkers.js'), w = await buildWalkers({ loader, lighting, layout, folk, water, fountains, visitor: walker, hear: (...a) => sound?.other?.(...a), near: PEOPLE_NEAR[state.quality], time }); w.update({ camera });
    await renderer.compileAsync(w.silScene, w.silCam).catch(() => {}); await show(w.group, scene); w.start(time); crowd = w; if (window.APP) window.APP.crowd = w;
  };
  const models = (async () => { await add(world.things); await Promise.all([guests(), rays?.()]); await add(world.more); await walkers().catch(e => console.warn('walkers:', e)); })();
  await Promise.all([loader.fetchFull(models), models]).catch(e => console.warn('later:', e)); window.SHARP = true;
}

// Compiles all shaders before the first picture, in parallel where the browser can. The render target matters: three.js builds
// another variant for the canvas. The mirror pass and the environment map use the same programs as the main pass.
function precompile() {
  const jobs = [], add = (target, sc, cam) => { renderer.setRenderTarget(target); jobs.push(renderer.compileAsync(sc, cam)); };
  add(post.sceneTarget, scene, camera);
  jobs.push(...fog.precompile(renderer));
  add(water.sim.b, water.simScene, water.simCam);
  jobs.push(...post.precompile(renderer, FOG_APPLY_GLSL)); renderer.setRenderTarget(null);
  return Promise.all(jobs);
}

const poolMap = () => { if (layout.pools.swim.pts) drawPoolMap(renderer, layout, coarse ? 1024 : 2048); };      // where the water is, for the shaders of water and paving

// Pictures that are drawn once: the floodlights' shadow maps, and the courtyard as mirror-like materials see it.
let env = null;
function blankEnvironment() {                      // black, but of the same kind as the real one, so that materials need only one shader
  const t = new THREE.WebGLRenderTarget(coarse ? 384 : 768, coarse ? 512 : 1024, { type: THREE.HalfFloatType, depthBuffer: false }); t.texture.mapping = THREE.CubeUVReflectionMapping;
  renderer.setRenderTarget(t); renderer.clear(); renderer.setRenderTarget(null); return t;
}
function bake() {
  reflection.valid = false; reflection.uniforms.uReflInfo.value.w = 0; reflection.uniforms.uReflTex.value = reflection.black;
  phone?.whole(); lighting.renderShadows(renderer, scene);
  const pm = new THREE.PMREMGenerator(renderer), blank = blankEnvironment(), hide = [water.object, fountains.object]; hide.forEach(o => { o.visible = false; });
  scene.environment = blank.texture; env?.dispose();
  env = pm.fromScene(scene, 0.02, 0.1, 250, { size: coarse ? 128 : 256, position: new THREE.Vector3(8, 2.2, 13) }); hide.forEach(o => { o.visible = true; });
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
const BODY = Object.entries(BATHERS).filter(([n]) => !/^d\d/.test(n)).flatMap(([, l]) => l);     // who is in the water makes rings; d*: on the deck
let rippleT = 0, running = false, time = 0, last = 0;
const small = [], hidden = [];                     // small: { o, far, ball } things that the mirror image leaves out beyond far metres
function frame(dt, force) {
  renderer.info.reset(); time += dt;
  walker.update(dt);
  if (!walker.frozen && Math.abs(camera.fov - zoomed()) > 0.01) { camera.fov = zoomed(); camera.updateProjectionMatrix(); }
  folk?.update(camera, dt, FRAME.photo);                      // who is near gets all his triangles; breath and small movements
  crowd?.update({ camera, dt, photo: FRAME.photo });          // those who walk and swim, their steps, shadows and traces
  post.begin(camera, FRAME.index + 1, dt);                    // the camera is in place: subpixel shift, matrices for everything below
  lighting.setVisitor(camera.position, walker.yaw, { wave: walker.waving, time, floorY: walker.floorY ?? 0, pitch: walker.pitch });
  evening?.update(dt);                                        // the clock, when it runs
  sky.material.uniforms.uTime.value = time + (evening?.drift || 0);
  rippleT += dt;
  if (rippleT > 0.16) { rippleT = 0;
    if (walker.inWater && walker.moving > 0.1) water.addRipple(camera.position.x, camera.position.z, 0.5);
    if (BODY.length) { const all = BODY[(Math.random() * BODY.length) | 0]; water.addRipple(all[0], all[1], 0.12 + Math.random() * 0.15); } }
  water.update({ time, dt, camera, steam: fog.fresh ? null : fog.texture, steamFar: fog.auxTexture }); fountains.update(time); ropes.update(time);
  hidden.length = 0; hidden.push(water.object, markers); phone?.look(camera);
  for (const s of small) if (s.far === 0 || camera.position.distanceTo(s.ball.center) - s.ball.radius > s.far) hidden.push(s.o);
  const e = camera.matrixWorld.elements, below = -e[9] - Math.tan(camera.fov * Math.PI / 360) * e[5] < 0.03;   // does the lower edge of the picture look down?
  if (rt?.wet) reflection.valid = false; else reflection.render(renderer, scene, camera, hidden, below);      // wet: the pools send rays of their own
  phone?.simple(reflection.lods, camera);
  rt?.render(renderer, { camera, dt });
  renderer.setRenderTarget(post.sceneTarget); renderer.clear(); rt?.begin(); renderer.render(scene, camera); rt?.end(); renderer.setRenderTarget(null);
  fog.render(renderer, { depthTexture: post.sceneTarget.depthTexture, camera, time, dt, density: state.density, wind: [-0.2 * state.wind, 0.1 * state.wind] });
  post.render(renderer, { fogTexture: fog.texture, fogAux: fog.auxTexture, fogApplyGLSL: FOG_APPLY_GLSL, camera, time, dt, exposure: state.exposure, clock: evening?.clock });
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
  if (phone) { if (phone.measure(dt)) stale = true; if (phone.fps) ui.setFps?.(phone.fps); return; }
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
document.addEventListener('visibilitychange', () => { meter.n = meter.t = 0; meter.wait = 1; phone?.rest(); });
if (coarse) for (const n of ['touchend', 'click']) addEventListener(n, () => { if (running && sound?.ctx && sound.ctx.state !== 'running') sound.ctx.resume?.(); }, { passive: true });      // a call or another app may have silenced the page

// The browser may take the graphics card away (sleep, driver reset, too many tabs). Usually it comes back within moments.
let lost = false, lostTimer = 0, back = null;
// Phones often do that while another app is in front. If the card does not come back, the page starts afresh and leads to where the visitor stood.
try { const q = JSON.parse(sessionStorage.getItem('bath-back') || 'null'); sessionStorage.removeItem('bath-back'); if (coarse && q && Date.now() - q.when < 6e5) back = q; } catch { /* no storage here */ }
const afresh = () => { try { const p = walker?.position; if (sessionStorage.getItem('bath-again') > Date.now() - 9e4) return false; sessionStorage.setItem('bath-again', Date.now()); if (running && p) sessionStorage.setItem('bath-back', JSON.stringify({ when: Date.now(), pos: [p.x, walker.inWater ? 0 : 1.7, p.z], yaw: walker.tYaw, pitch: walker.tPitch, water: walker.inWater || false })); } catch { return false; } location.reload(); return true; };
canvas.addEventListener('webglcontextlost', () => {
  const tell = () => { if (document.hidden) { lostTimer = setTimeout(tell, 2500); return; } lostTimer = 0; document.exitPointerLock?.(); if (coarse && afresh()) return;
    ui.error(new Error('context lost'), 'The graphics card stopped responding. Try again. If it happens once more, choose a lower picture quality.'); };
  lost = true; clearTimeout(lostTimer); lostTimer = setTimeout(tell, 2500);
  if (coarse) document.addEventListener('visibilitychange', () => { if (lostTimer && !document.hidden) { clearTimeout(lostTimer); lostTimer = setTimeout(tell, 2500); } }, { once: true });      // back from another app: the card gets its chance first
});
canvas.addEventListener('webglcontextrestored', async () => {
  if (!lostTimer || !env) return;                  // the message is already up, or loading had not finished
  clearTimeout(lostTimer); lostTimer = 0; if (phone) { await loader.revive(); if (renderer.getContext().isContextLost()) return; } lost = false; poolMap(); fog.restore(); water.grid?.changed?.(); bake(); evening?.renew(); fog.reset(); post.resetHistory(); post.snap = 2; meter.wait = 2;
  if (rtLoad) { photo?.stop(); rt?.setQuality('off'); rt = photo = rtLoad = null; setRays(state.rays || 'off'); }     // its pictures were made on the lost card: load it afresh
});

let idle = 0;
function loop(now) {
  requestAnimationFrame(loop); if (phone?.skip(now)) return;                 // screens with 120 pictures a second: every other one is enough and keeps the phone cool
  const dt = (now - last) / 1000; last = now;
  if (!running || lost || document.hidden) { if (!running && !lost && ++idle % 5 === 0) loader?.sharpen(renderer); return; }      // the title is up: the full pictures go on arriving behind it
  if (photo?.active) { if (innerWidth === seen.w && innerHeight === seen.h) { photo.tick(); return; } photo.stop(); }
  if (stale || ((innerWidth !== seen.w || innerHeight !== seen.h || devicePixelRatio !== seen.d) && now - seen.t > 150)) { stale = false; resize(); }   // before drawing, so nothing flashes
  frame(Math.min(dt, 0.1)); measure(dt); if (FRAME.index % 5 === 0) loader?.sharpen(renderer);
}

boot().then(() => {
  // test hook: render n frames from a given eye point without the live loop
  window.shot = (pos, look, n = 24, opt = {}) => { ui.hide?.(); if (opt.fov) { camera.fov = opt.fov; camera.updateProjectionMatrix(); } walker.frozen = true;
    camera.position.set(...pos); camera.lookAt(...look); camera.updateMatrixWorld(); const e = new THREE.Euler().setFromQuaternion(camera.quaternion, 'YXZ'); walker.yaw = e.y; reflection.valid = false; fog.reset(); post.resetHistory(); rt?.reset(); for (let i = 0; i < n; i++) frame(1 / 30); return JSON.stringify(renderer.info.render); };
  window.APP = { rt, photo, reflection, layout, loader, setRays, togglePhoto, THREE, renderer, scene, camera, lighting, world, fog, water, post, walker, state, setParam, goTo, frame, ui, evening, phone, sound, folk, crowd, fountains, ropes };
  // Ray tracing is on from the start where the card is made for it. ?rt=off|reflections|full|live|photo decides otherwise.
  const wish = Q.get('rt'), able = /RTX [2-9]0|RTX [2-9]\d{3}|RX [67]\d{3}/.test(gpu) && /high|max/.test(state.quality); if (!coarse) ui.offerRays?.();
  later(() => wish !== 'photo' && !state.rays && setRays({ live: 'full', full: 'full', reflections: 'reflections', off: 'off' }[wish] || (able && !TEST ? 'full' : 'off')));
  window.READY = true; if (!TEST) requestAnimationFrame(loop);
}).catch(e => { console.error(e); ui.error?.(e); });
