// Loads the ray tracing scene and hands the shaders everything trace.glsl.js needs.
//
//   const rt = await RtScene.load(loader, renderer, lighting, layout, { world, onProgress });   world: what buildWorld() returned (its materials give the colours)
//   rt.capture(renderer, { scene, sky, water });                                after the environment has been baked; again when lights are switched
//   rt.relight(renderer, glow);                                                 when the clock has changed the light: lightmaps of the materials, brightness of whatever glows (js/evening.js)
//   material.uniforms = { ...lighting.uniforms, ...rt.uniforms, ... }
//
// The file (about 7 MB) is only fetched when load() is called. Nothing here runs per frame, except updateSky() now and then.
import * as THREE from 'three';
import { fetchAgain } from '../frame.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { unpackScene, GRID, RT_MAT, MAT_OF, MAT_N, FIRST_BAKED, FIRST_GROUND } from './unpack.js';
import { paintBuilding, paintProps, paintWindows } from './skin.js';
import { RT_KIND, SKY_SIZE, POOL_ROWS, POOL_MAP } from './trace.glsl.js';

const LM = 1024;                                   // size of the lightmap layers
const ROUGH = { skin: 0.42, hair: 0.5, cloth: 0.8, foliage: 0.8, statue: 0.42, marble: 0.48, plaster: 0.85, stone: 0.75, stoneGrey: 0.85, cobble: 0.3, granite: 0.3, tileBlue: 0.12, window: 0.05, brass: 0.25, propBrass: 0.25 }, METAL = { brass: 1, propBrass: 1, copper: 0.6, zinc: 0.6, floodBody: 0.4, propFlood: 0.4 }, SHEEN = { ironGreen: 0.012, foliage: 0.03, statue: 0.09, skin: 0.015, propZinc: 0.04 };
export const LAMP_RADIANCE = [1, 0.7, 0.4].map(c => 5.2 * c / (Math.PI * 0.16 ** 2));   // a globe of 16 cm radius with the intensity the lightmaps were baked with

export class RtScene {
  constructor() {
    this.ready = false; this.info = null; this._own = [];
    this.uniforms = {
      uRtScene: { value: null }, uRtTex: { value: null }, uRtLight: { value: null }, uRtSky: { value: null }, uRtAt: { value: new THREE.Vector3() },
      uRtMat: { value: Array.from({ length: MAT_N * 2 }, () => new THREE.Vector4(0, 0, 0, -1)) }, uRtTexel: { value: new THREE.Vector4(1, 1, 1, 1) }, uRtEnv: { value: Array.from({ length: 6 }, () => new THREE.Vector3(0.10, 0.12, 0.22)) }, uRtLmScale: { value: 8 },
    };
  }

  // opts: { world, onProgress(share 0..1), url (default: layout.files.rt or assets/rt.json), atlas: size of the building's pictures }, or just the progress callback
  static async load(loader, renderer, lighting, layout, opts = {}) {
    const { world = null, onProgress = null, url = layout.files?.rt || 'assets/rt.json', atlas = 0 } = typeof opts === 'function' ? { onProgress: opts } : opts?.material ? { world: opts } : opts || {};
    const rt = new RtScene(), u = rt.uniforms;
    const file = JSON.parse(await download(url, onProgress)), [bytes] = await Promise.all([gunzip(file.data), MeshoptDecoder.ready]); file.data = null;
    if (JSON.stringify(file.grid) !== JSON.stringify(GRID)) throw new Error(url + ' belongs to another version of unpack.js: run build/rt/build.sh');
    const s = unpackScene(bytes, MeshoptDecoder, file.names);
    if (world) try { await paintProps(renderer, world.root, s, file.names, loader, rt._own); } catch (e) { console.warn('ray tracing: colours of the props', e); }
    rt._paneAt = lighting?.evening?.glow.windows || 1;                          // painted by their own material, as bright as they are now
    try { rt.panes = await paintWindows(renderer, world?.root, s, file.names); } catch (e) { console.warn('ray tracing: light of the windows', e); await paintWindows(renderer, null, s, file.names); }
    const t = new THREE.DataTexture(s.data, s.width, s.height, THREE.RGBAIntegerFormat, THREE.UnsignedIntType); t.internalFormat = 'RGBA32UI'; t.minFilter = t.magFilter = THREE.NearestFilter; t.generateMipmaps = false; t.unpackAlignment = 4; t.needsUpdate = true;
    renderer.initTexture(t); rt._own.push(t); u.uRtScene.value = t; u.uRtAt.value.set(s.triangles, s.corners, s.vertices); rt.info = { ...s.count, stack: s.stack };
    await rt.buildSurfaces(loader, renderer, world, file, atlas);
    rt.sky = null; rt.map = new THREE.WebGLRenderTarget(SKY_SIZE, SKY_SIZE + POOL_ROWS, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false }); rt.map.texture.name = 'rtSky'; rt._own.push(rt.map); u.uRtSky.value = rt.map.texture;
    paint(renderer, rt.map, new THREE.ShaderMaterial({ vertexShader: FULL, fragmentShader: 'void main(){ gl_FragColor = vec4(0.17, 0.27, 0.33, 1.0); }', depthTest: false, depthWrite: false }));   // a guess until capture()
    const { buildSky } = await import('../world.js'); rt.setSky(buildSky()); rt.updateSky(renderer);
    rt.ready = true; return rt;
  }

  async buildSurfaces(loader, renderer, world, file, atlas) {
    const u = this.uniforms, rows = u.uRtMat.value, soft = /swiftshader|llvmpipe|software/i.test(gpuName(renderer)), size = Math.min(atlas || (soft ? 512 : loader.maxSize < 4096 ? 1024 : 2048), renderer.capabilities.maxTextureSize);
    for (const [k, id] of Object.entries(RT_MAT)) {
      const kind = id === RT_MAT.lampGlobe || id === RT_MAT.floodLens || id === RT_MAT.fairy ? RT_KIND.emitter : id === RT_MAT.window ? RT_KIND.window : RT_KIND.surface;
      rows[id * 2].set(1, 1, 1, SHEEN[k] ?? 0); rows[id * 2 + 1].set(ROUGH[k] ?? 0.5, METAL[k] ?? 0, kind, id >= FIRST_GROUND ? 0 : id >= FIRST_BAKED ? 1 : -1);
    }
    const colour = (id, key, c) => { const m = world?.root && findMaterial(world.root, key); rows[id * 2].set(...(m?.color ? [m.color.r, m.color.g, m.color.b] : c), 0); };
    rows[RT_MAT.lampGlobe * 2].set(...LAMP_RADIANCE, 0); colour(RT_MAT.floodLens, 'walls:flood_lens', [60, 48, 25.2]); colour(RT_MAT.fairy, 'prop:fairy', [5, 2.8, 1.1]); 
    this._glow = Object.fromEntries(['lampGlobe', 'floodLens', 'fairy', 'window'].map(k => [k, rows[RT_MAT[k] * 2].clone()]));
    const wall = world?.root && findMaterial(world.root, 'walls:plaster_yellow'), ground = world?.root && findMaterial(world.root, 'ground:cobble');
    const lights = await Promise.all([ground?.lightMap || loader.tex('tex/lm_ground.webp', { srgb: true, repeat: false, aniso: 1 }), wall?.lightMap || loader.tex('tex/lm_walls.webp', { srgb: true, repeat: false, aniso: 1 })]); this._lights = () => [ground?.lightMap || lights[0], wall?.lightMap || lights[1], wall?.lightMapIntensity || 8];

    const Lm = new THREE.WebGLArrayRenderTarget(LM, LM, 2, { type: THREE.UnsignedByteType, colorSpace: THREE.SRGBColorSpace, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }); Lm.texture.name = 'rtLightmaps'; this._own.push(Lm);
    this._copy = new THREE.ShaderMaterial({ vertexShader: FULL, depthTest: false, depthWrite: false, uniforms: { a: { value: null }, k: { value: 0 } }, fragmentShader: 'uniform sampler2D a; uniform float k; varying vec2 q; void main(){ gl_FragColor = vec4(textureLod(a, q, k).rgb, 1.0); }' });
    this._own.push(this._copy); this._light = Lm; this.copyLight(renderer);
    this._paint = Object.entries(MAT_OF).map(([name, k]) => { const m = RT_MAT[k] >= FIRST_BAKED && world?.root && findMaterial(world.root, name); return m?.color && [m, m.color.clone(), rows[RT_MAT[k] * 2]]; }).filter(Boolean);      // the colours that the building is painted with
    u.uRtTex.value = await paintBuilding(renderer, world?.root || new THREE.Group(), size, this._own, (t, m, l) => paint(renderer, t, m, l), FULL);
    const d = file.texels || [0.012, 0.011]; u.uRtTexel.value.set(d[0] * size, d[1] * size, d[0] * LM, d[1] * LM);
  }

  // The lightmaps of the materials, in the size that rays need.
  copyLight(renderer) {
    const [ground, walls, scale] = this._lights(), c = this._copy.uniforms; [ground, walls].forEach((t, i) => { c.a.value = t; c.k.value = Math.max(0, Math.log2((t.image?.width || LM) / LM)); paint(renderer, this._light, this._copy, i); }); c.a.value = null;
    this.uniforms.uRtLight.value = this._light.texture; this.uniforms.uRtLmScale.value = scale;
  }
  // glow: factors against the picture of 16:19 { globes, lenses, fairy, windows }, from js/evening.js
  relight(renderer, glow = {}) {
    this.copyLight(renderer); const rows = this.uniforms.uRtMat.value, put = (k, f = 1) => { const a = this._glow[k], b = rows[RT_MAT[k] * 2]; b.set(a.x * f, a.y * f, a.z * f, b.w); };
    put('lampGlobe', glow.globes); put('floodLens', glow.lenses); put('fairy', glow.fairy); put('window', (glow.windows ?? 1) / this._paneAt); this.scaleEnv();
    for (const [m, c, row] of this._paint) row.set(...['r', 'g', 'b'].map(k => c[k] > 0 ? m.color[k] / c[k] : 1), row.w);      // paint and stone look different by day
  }

  // sky: the mesh from buildSky(). Its own shader is drawn into a small map of the upper half space.
  setSky(sky) {
    this._skyMat?.dispose(); const g = this._skyGeo ??= (() => { const g = new THREE.BufferGeometry();   // zenith and four points on the horizon: between them the map is linear in the direction
      g.setAttribute('position', new THREE.Float32BufferAttribute([0, 1, 0, 1, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, -1], 3)); g.setAttribute('at', new THREE.Float32BufferAttribute([0, 0, 1, 1, 1, -1, -1, -1, -1, 1], 2)); g.setIndex([0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 1]); return g; })();
    const k = 1 - 1 / SKY_SIZE;
    this._skyMat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, depthTest: false, depthWrite: false, uniforms: sky.material.uniforms, defines: sky.material.defines, fragmentShader: sky.material.fragmentShader,
      vertexShader: `attribute vec2 at; varying vec3 d; void main(){ d = position; gl_Position = vec4(at * ${k}, 0.0, 1.0); }` });
    this._sky = new THREE.Mesh(g, this._skyMat); this._sky.frustumCulled = false;
  }
  // The clouds drift slowly: once every few seconds is enough, and once before a photo.
  updateSky(renderer) { this.map.viewport.set(0, 0, SKY_SIZE, SKY_SIZE); this.map.scissor.set(0, 0, SKY_SIZE, SKY_SIZE); this.map.scissorTest = true; draw(renderer, this.map, this._sky, CAM); this.map.scissorTest = false; }

  // What only the running page knows: the pools as their own shader paints them, the surrounding light of the raster materials, the sky.
  // around: the surrounding light as well. That one reads the card back; the clock asks for it with wait = false, then it arrives a moment later.
  capture(renderer, { scene = null, sky = null, water = null } = {}, { around = true, wait = true } = {}) {
    if (sky && sky.material.fragmentShader !== this._skyMat.fragmentShader) this.setSky(sky); else if (sky) this._skyMat.uniforms = sky.material.uniforms;
    this.updateSky(renderer);
    if (water?.object) {
      const g = water.object, cam = new THREE.PerspectiveCamera(), y = 400, near = 390, far = 410, k = near / y, x0 = POOL_MAP.x0, z0 = POOL_MAP.z0;   // far above, so that every pool is seen from the zenith
      cam.position.set(0, y, 0); cam.up.set(0, 0, -1); cam.lookAt(0, 0, 0); cam.updateMatrixWorld(); cam.matrixWorldInverse.copy(cam.matrixWorld).invert();
      cam.projectionMatrix.makePerspective(x0 * k, (x0 + POOL_MAP.w) * k, z0 * k, (z0 + POOL_MAP.d) * k, near, far); cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
      const info = water.uniforms?.uReflInfo?.value, on = info?.w; if (info) info.w = 0;                             // without the mirror image
      const cull = []; g.traverse(o => { if (o.isMesh) { cull.push([o, o.frustumCulled, o.material.side]); o.frustumCulled = false; o.material.side = THREE.DoubleSide; } });   // the map runs along +z, so the camera sees the faces turned round
      this.map.viewport.set(0, SKY_SIZE, SKY_SIZE, POOL_ROWS); this.map.scissor.copy(this.map.viewport); this.map.scissorTest = true; draw(renderer, this.map, g, cam); this.map.scissorTest = false;
      for (const [o, c, s] of cull) { o.frustumCulled = c; o.material.side = s; } if (info) info.w = on;
    }
    const env = scene?.environment; this._scene = scene || this._scene; if (around && env?.isTexture && env.mapping === THREE.CubeUVReflectionMapping && !(this._reading && !wait)) {
      const h = env.image?.height || 1024, mip = Math.log2(h) - 2, px = new Float32Array(24), t = this._envTarget ||= (() => { const t = new THREE.WebGLRenderTarget(6, 1, { type: THREE.FloatType, depthBuffer: false }); this._own.push(t); return t; })();
      if (this._envSize !== h) { this._envMat?.dispose(); this._envSize = h; this._envMat = new THREE.ShaderMaterial({ vertexShader: FULL, depthTest: false, depthWrite: false, uniforms: { e: { value: null } }, defines: { ENVMAP_TYPE_CUBE_UV: 1, CUBEUV_TEXEL_WIDTH: (1 / (3 * Math.max(2 ** mip, 112))).toFixed(10), CUBEUV_TEXEL_HEIGHT: (1 / h).toFixed(10), CUBEUV_MAX_MIP: mip.toFixed(1) },
        fragmentShader: `#include <common>\n#include <cube_uv_reflection_fragment>\nuniform sampler2D e; void main(){ int i = int(gl_FragCoord.x); vec3 n = vec3(0.0); float s = (i & 1) == 0 ? 1.0 : -1.0; if (i < 2) n.x = s; else if (i < 4) n.y = s; else n.z = s; gl_FragColor = vec4(PI * textureCubeUV(e, n, 1.0).rgb, 1.0); }` }); }
      const m = this._envMat; m.uniforms.e.value = env; const take = () => { this._env ||= this.uniforms.uRtEnv.value.map(() => new THREE.Vector3()); this._env.forEach((v, i) => { if (Number.isFinite(px[i * 4])) v.set(px[i * 4], px[i * 4 + 1], px[i * 4 + 2]); }); this.scaleEnv(); };
      paint(renderer, t, m); if (wait) { renderer.readRenderTargetPixels(t, 0, 0, 6, 1, px); take(); } else { this._reading = true; renderer.readRenderTargetPixelsAsync(t, 0, 0, 6, 1, px).then(take).catch(() => {}).finally(() => { this._reading = false; }); }
    }
  }

  scaleEnv() { if (this._env) this.uniforms.uRtEnv.value.forEach((v, i) => v.copy(this._env[i]).multiplyScalar(this._scene?.environmentIntensity ?? 1)); }

  dispose() { for (const o of this._own) o.dispose(); this._skyMat?.dispose(); this._skyGeo?.dispose(); this._envMat?.dispose(); this._own.length = 0; this.ready = false; for (const k of ['uRtScene', 'uRtTex', 'uRtLight', 'uRtSky']) this.uniforms[k].value = null; }
}

// ------------------------------------------------------------------ helpers
const FULL = 'varying vec2 q; void main(){ q = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const CAM = new THREE.Camera(), TRI = new THREE.BufferGeometry(); TRI.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
const QUAD = new THREE.Mesh(TRI); QUAD.frustumCulled = false;
function draw(renderer, target, object, cam, layer = 0) {
  const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear, tone = renderer.toneMapping; renderer.autoClear = false; renderer.toneMapping = THREE.NoToneMapping;
  renderer.setRenderTarget(target, layer); renderer.render(object, cam); renderer.setRenderTarget(rt0); renderer.autoClear = auto; renderer.toneMapping = tone;
}
function paint(renderer, target, material, layer = 0) { QUAD.material = material; draw(renderer, target, QUAD, CAM, layer); }

const gpuName = r => { const g = r.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return String(g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER)); };
const findMaterial = (root, name) => { let m = null; root.traverse(o => { if (!m && o.isMesh && o.material.name === name) m = o.material; }); return m; };
async function download(url, onProgress) {
  const r = await fetchAgain(url); if (!r.ok) throw new Error(url + ' ' + r.status);
  const total = +r.headers.get('content-length') || 7.5e6; if (!r.body || !onProgress) return r.text();
  const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(), parts = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; onProgress(Math.min(n / total, 1)); }
  return parts.join('');
}
async function gunzip(base64) {
  let b; if (Uint8Array.fromBase64) b = Uint8Array.fromBase64(base64); else { const s = atob(base64); b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); }
  return new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
}
