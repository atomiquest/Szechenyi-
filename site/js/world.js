// Loads models and textures, builds the courtyard and gives every material its surface.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { patchMaterial, SHADOW_LAYER } from './lighting.js';

export const PROP_LAYER = 0;

// ------------------------------------------------------------------ loading
export class Loader {
  // manifest: { path: bytes }. maxSize: longest texture side in pixels (phones), aniso: default anisotropy.
  constructor(manifest, onProgress, { maxSize = Infinity, aniso = 8 } = {}) {
    this.maxSize = maxSize; this.aniso = aniso;
    this.m = manifest; this.total = Object.values(manifest).reduce((a, b) => a + b, 0); this.got = 0; this.cb = onProgress; this.cache = new Map();
  }
  async bytes(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(path + ' ' + r.status);
    if (!r.body) { const b = await r.arrayBuffer(); this.add(b.byteLength); return b; }
    const rd = r.body.getReader(), parts = []; let n = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; this.add(value.length); }
    const out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; }
    return out.buffer;
  }
  // Binary data packed as JSON text { format, data: base64 }, so that every host serves it as an ordinary page file.
  async packed(path) {
    const s = JSON.parse(new TextDecoder().decode(await this.bytes(path))).data;
    if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s).buffer;
    const b = atob(s), out = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) out[i] = b.charCodeAt(i);
    return out.buffer;
  }
  add(n) { this.got += n; this.cb?.(Math.min(this.got, this.total), this.total); }
  // Image texture. glTF UVs run top-down, so nothing is flipped.
  tex(path, { srgb = false, aniso = this.aniso, repeat = true, mip = true } = {}) {
    if (!this.cache.has(path)) this.cache.set(path, (async () => {
      const b = await this.bytes(path), url = URL.createObjectURL(new Blob([b], { type: path.endsWith('png') ? 'image/png' : path.endsWith('webp') ? 'image/webp' : 'image/jpeg' }));
      const im = new Image(); im.src = url; await im.decode(); URL.revokeObjectURL(url); const img = shrink(im, this.maxSize);
      const t = new THREE.Texture(img); t.flipY = false; t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = aniso;
      if (!mip) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
      t.needsUpdate = true; return t;
    })());
    return this.cache.get(path);
  }
  async volume(path, n, channels) {
    const t = new THREE.Data3DTexture(new Uint8Array(await this.packed(path)), n, n, n);
    t.format = channels === 4 ? THREE.RGBAFormat : THREE.RedFormat; t.minFilter = t.magFilter = THREE.LinearFilter;
    t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
  }
  async glb(path) {
    const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder);
    return (await l.parseAsync(await this.packed(path), '')).scene;
  }
}

function shrink(img, max) {
  const k = max / Math.max(img.width, img.height); if (k >= 1) return img;
  const cv = document.createElement('canvas'); cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
  const g = cv.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, cv.width, cv.height); return cv;
}

// ------------------------------------------------------------------ materials
// name: [tile metres, roughness scale, normal strength, extra]
const SETS = {
  cobble: [4, 1, 1.0], granite: [2, 0.8, 0.9], tile_blue: [1.2, 0.7, 0.8], plaster_yellow: [4, 1, 1.0], stone_light: [2, 1, 1.0],
  stone_grey: [2, 1, 1.1], marble: [2, 0.9, 0.7], iron_green: [1, 0.9, 0.6], iron_black: [1, 0.9, 0.6], copper_dark: [2, 0.8, 1.0],
  tile_dark: [1.2, 0.8, 0.8], roof_zinc: [2, 0.8, 0.8], wood_door: [1, 0.9, 0.8], brass: [0.5, 0.8, 0.5],
};
const PLAIN = { bark: [0x2b231c, 0.85], wood_white: [0xe9e6dd, 0.45] };
const METAL = { brass: 1, copper_dark: 0.6, roof_zinc: 0.6 };
const COOL = new THREE.Color(0.86, 0.93, 1.0);

// Breaks up tiling: slow brightness and hue drift, and damp dark feet of walls.
const MACRO = /* glsl */`
  float bathHash(vec2 p){ p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
  float bathNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(bathHash(i), bathHash(i + vec2(1,0)), f.x), mix(bathHash(i + vec2(0,1)), bathHash(i + vec2(1,1)), f.x), f.y); }
  float bathMacro(vec3 p, vec3 n){ vec2 q = abs(n.y) > 0.6 ? p.xz : (abs(n.x) > abs(n.z) ? p.zy : p.xy);
    return 0.5 * bathNoise(q * 0.21 + 3.1) + 0.3 * bathNoise(q * 0.67) + 0.2 * bathNoise(q * 2.3); }
`;
const MACRO_APPLY = /* glsl */`
  { float mm = bathMacro(vBathPos, vBathN);
    diffuseColor.rgb *= mix(0.80, 1.14, mm);
    float foot = abs(vBathN.y) < 0.5 ? 1.0 - smoothstep(0.0, 1.5 + mm, vBathPos.y) : 0.0;
    diffuseColor.rgb *= 1.0 - 0.33 * foot; roughnessFactor *= 1.0 - 0.25 * foot; }
`;

export async function buildMaterials(ld, lighting, { ground, lightmaps }) {
  const lib = {};
  await Promise.all(Object.entries(SETS).map(async ([name, [tile, rs, ns]]) => {
    const [a, n, o] = await Promise.all([ld.tex(`tex/${name}_a.jpg`, { srgb: true }), ld.tex(`tex/${name}_n.jpg`), ld.tex(`tex/${name}_orm.jpg`)]);
    for (const t of [a, n, o]) t.repeat.setScalar(1 / tile);
    lib[name] = { a, n, o, rs, ns };
  }));
  const [atlas, lmGround, lmWalls] = await Promise.all([
    ld.tex('tex/window_atlas.jpg', { srgb: true, repeat: false }),
    lightmaps.ground ? ld.tex(lightmaps.ground, { srgb: true, repeat: false, aniso: 1 }) : null,
    lightmaps.walls ? ld.tex(lightmaps.walls, { srgb: true, repeat: false, aniso: 1 }) : null]);
  for (const t of [lmGround, lmWalls]) if (t) t.channel = 1;
  const made = new Map();

  // kind: 'ground' | 'walls' | 'prop'
  return function material(name, kind, src) {
    const key = kind + ':' + name;
    if (made.has(key)) return made.get(key);
    let m; const lm = kind === 'ground' ? lmGround : kind === 'walls' ? lmWalls : null;
    const s = lib[name];
    if (s) {
      const wet = kind === 'ground';
      m = new THREE.MeshStandardMaterial({ map: s.a, normalMap: s.n, roughnessMap: s.o, roughness: s.rs, metalness: METAL[name] || 0,
        vertexColors: kind === 'prop' && !!src?.color });
      if (name === 'plaster_yellow') m.color.setRGB(1.30, 1.31, 1.04);     // lighter in the floodlight photographs than in the overcast ones
      if (name === 'stone_light') m.color.setScalar(1.28);
      if (kind !== 'prop') { m.aoMap = s.o; m.aoMap.channel = 0; }
      m.normalScale.set(s.ns, -s.ns);
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; }
      const g = wet ? ground(name) : {};
      patchMaterial(m, lighting, { ...g, key: key, lampDiffuse: lm ? 0 : 1,
        extraPars: MACRO + (g.extraPars || ''), afterNormal: MACRO_APPLY + (g.afterNormal || '') });
    } else if (name === 'glass_window') {
      m = new THREE.MeshStandardMaterial({ color: 0x0a0d10, roughness: 0.12, metalness: 0, emissive: 0xffffff });
      patchMaterial(m, lighting, { key, uniforms: { uAtlas: { value: atlas } }, extraPars: MACRO + 'uniform sampler2D uAtlas;', afterNormal: /* glsl */`
        { vec2 q = abs(vBathN.x) > abs(vBathN.z) ? vBathPos.zy : vBathPos.xy;
          vec2 cell = vec2(floor(q.x / 4.0), floor(q.y / 4.4)); float h = bathHash(cell + 7.3), h2 = bathHash(cell + 19.7);
          vec2 f = clamp(vec2(fract(q.x / 4.0), 1.0 - fract(q.y / 4.4)), 0.02, 0.98);
          vec2 at = (vec2(floor(h * 4.0), floor(h2 * 2.0)) + f) / vec2(4.0, 2.0);
          float on = h2 > 0.55 ? 1.0 : 0.05;
          totalEmissiveRadiance = pow(texture2D(uAtlas, at).rgb, vec3(1.25)) * on * mix(0.35, 1.0, h) * 0.8;
          // the apse hall and its drum shine white: a bright vaulted room behind frosted panes
          float hall = step(length(vBathPos.xz - vec2(0.0, -30.0)), 17.5) * step(3.2, vBathPos.y);
          vec2 hp = vec2(atan(vBathPos.x, vBathPos.z + 30.0) * 15.0, vBathPos.y);
          float vault = 0.80 + 0.20 * bathNoise(hp * vec2(0.7, 0.5)) - 0.22 * smoothstep(0.86, 1.0, abs(sin(hp.x * 1.05 + 0.6 * sin(hp.y * 0.6)))) - 0.10 * bathNoise(hp * 3.0);
          totalEmissiveRadiance = mix(totalEmissiveRadiance, vec3(1.0, 0.90, 0.74) * vault * 1.9, hall);
          normal = normalize(normal + (vec3(bathNoise(q * 3.1), bathNoise(q * 2.7 + 9.0), 0.5) - 0.5) * 0.05); }` });
    } else if (name === 'glass_lamp') {
      m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, 0.72, 0.42).multiplyScalar(9) });

    } else if (name === 'flood_lens') m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, 0.80, 0.42).multiplyScalar(60) });
    else if (name === 'flood_body') m = patchMaterial(new THREE.MeshStandardMaterial({ color: 0x17181a, roughness: 0.45, metalness: 0.4 }), lighting, { key });
    else if (name === 'glass_clear') m = new THREE.MeshStandardMaterial({ color: 0xaac4c4, roughness: 0.06, transparent: true, opacity: 0.16, depthWrite: false });
    else if (name === 'skin' || name === 'hair' || name === 'cloth' || name === 'foliage') {
      m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, vertexColors: true, roughness: name === 'skin' ? 0.42 : name === 'hair' ? 0.5 : 0.8, side: name === 'foliage' ? THREE.DoubleSide : THREE.FrontSide, sheen: name === 'cloth' ? 0.4 : 0 });
      patchMaterial(m, lighting, { key, afterNormal: name === 'skin' ? 'diffuseColor.rgb *= vec3(0.94, 1.0, 1.02);' : '', afterLights: name === 'skin' ? 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.35, 0.2) * 0.05 * lampLight(vBathPos);' : '' });
    } else if (name === 'fairy') m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, 0.56, 0.22).multiplyScalar(5) });
    else if (PLAIN[name]) {
      m = new THREE.MeshStandardMaterial({ color: PLAIN[name][0], roughness: PLAIN[name][1], emissive: name === 'wood_white' ? 0x6a6152 : 0 });
      if (lm) { m.lightMap = lm; m.lightMapIntensity = lightmaps.scale; }
      patchMaterial(m, lighting, { key, lampDiffuse: lm ? 0 : 1, extraPars: MACRO, afterNormal: MACRO_APPLY });
    } else m = patchMaterial((src?.clone?.() ?? new THREE.MeshStandardMaterial({ color: 0x807868, roughness: 0.7 })), lighting, { key });
    m.name = key; made.set(key, m); return m;
  };
}

// ------------------------------------------------------------------ scene
export async function buildWorld(ld, lighting, layout, opts) {
  const root = new THREE.Group();
  const [arch, props, material] = await Promise.all([ld.glb('assets/arch.glb.json'), ld.glb('assets/props.glb.json'), buildMaterials(ld, lighting, opts)]);

  arch.updateMatrixWorld(true);
  const meshes = []; arch.traverse(o => o.isMesh && meshes.push(o));
  for (const o of meshes) {
    const isGround = nameUp(o, 'ground');
    o.material = material(o.material.name, isGround ? 'ground' : 'walls', o.material);
    o.layers.enable(SHADOW_LAYER);
    if (/glass_clear|flood_lens/.test(o.material.name)) o.layers.disable(SHADOW_LAYER);
    o.userData.arch = true;
    if (isGround && !/granite/.test(o.material.name)) o.userData.mirrorFar = 0;   // flat and seen from below by the mirror camera: never visible there
    split(o);
  }
  root.add(arch);

  // statues with their own scanned normal and occlusion maps
  const scans = {};
  for (const n of opts.scans) scans[n] = Promise.all([ld.tex(`assets/statues/${n}_normal.jpg`, { repeat: false }), ld.tex(`assets/statues/${n}_ao.jpg`, { repeat: false })]);
  const scanMat = {};
  for (const n of opts.scans) {
    const [nm, ao] = await scans[n];
    const mm = await ld.tex('tex/marble_a.jpg', { srgb: true });
    const m = new THREE.MeshPhysicalMaterial({ color: 0xffffff, normalMap: nm, aoMap: ao, roughness: 0.42, specularIntensity: 0.8 });
    m.normalScale.set(1, -1);
    patchMaterial(m, lighting, { key: 'scan', uniforms: { uMarble: { value: mm } }, extraPars: MACRO + 'uniform sampler2D uMarble;', afterNormal: /* glsl */`
      { vec3 w = pow(abs(vBathN), vec3(4.0)); w /= w.x + w.y + w.z; vec3 p = vBathPos * 0.8;
        vec3 mc = texture2D(uMarble, p.zy).rgb * w.x + texture2D(uMarble, p.xz).rgb * w.y + texture2D(uMarble, p.xy).rgb * w.z;
        float ao = texture2D(aoMap, vAoMapUv).r;
        diffuseColor.rgb = min(mc * vec3(1.42, 1.34, 1.20), vec3(0.93)) * mix(vec3(0.50, 0.42, 0.32), vec3(1.0), smoothstep(0.15, 0.85, ao)) * mix(0.85, 1.08, bathMacro(vBathPos * 2.0, vBathN));
        diffuseColor.rgb *= mix(vec3(0.88, 0.74, 0.55), vec3(1.0), smoothstep(1.5, 2.3 + 0.5 * bathNoise(vBathPos.xz * 6.0), vBathPos.y)); }`,
      // light bleeding through thin marble edges
      afterLights: 'outgoingLight += diffuseColor.rgb * vec3(1.0, 0.8, 0.6) * 0.03 * lampLight(vBathPos);' });
    scanMat[n] = m;
  }

  const protos = {};
  props.updateMatrixWorld(true);
  for (const node of [...props.children]) {
    const parts = [];
    node.traverse(o => { if (!o.isMesh) return;
      const g = unpack(o.geometry).applyMatrix4(o.matrixWorld);   // prototypes sit at the origin
      const nm = o.material.name, scan = opts.scans.find(s => nm === 'marble_' + s);
      parts.push({ g, name: nm, m: scan ? scanMat[scan] : material(nm, 'prop', { color: g.attributes.color, clone: () => o.material.clone() }) }); });
    protos[node.name] = parts;
  }
  const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0);
  const place = (name, all) => {                  // all: [x, y, z, rotY, scale, extra stretch along x]
    if (!protos[name]) { console.warn('missing prop', name); return; }
    const parts = new Map(), many = all.length * protos[name].reduce((a, p) => a + (p.g.index?.count || 0) / 3, 0) > 12000;
    // heavy groups: one batch per 30 m of the courtyard, so that whatever is behind the camera is skipped
    for (const it of all) { const k = many ? Math.floor(it[0] / 30) : 0; parts.has(k) ? parts.get(k).push(it) : parts.set(k, [it]); }
    for (const list of parts.values()) batch(name, list);
  };
  const batch = (name, list) => {
    for (const p of protos[name]) {
      const im = new THREE.InstancedMesh(p.g, p.m, list.length);
      list.forEach(([x, y, z, r = 0, s = 1, sx = 1], i) => im.setMatrixAt(i, M.compose(new THREE.Vector3(x, y, z), Q.setFromAxisAngle(UP, r), new THREE.Vector3(s * sx, s, s))));
      im.computeBoundingSphere(); im.name = name; im.userData.prop = name;
      const far = p.name === 'foliage' && name === 'urn' ? 25 : MIRROR_FAR[name]; if (far !== undefined) im.userData.mirrorFar = far;
      if (!/glass_clear|flood_lens/.test(p.name)) im.layers.enable(SHADOW_LAYER);
      root.add(im);
    }
  };
  for (const s of layout.statues) place(s.node, [[s.x, s.pedestal_h, s.z, s.rotY]]);
  place('lamp', layout.lamps.map(([x, z, r]) => [x, 0, z, r]));
  place('urn', layout.urns.map(([x, z, r]) => [x, 0.16, z, r]));
  place('pavilion', layout.pavilions.map(([x, z, r]) => [x, 0, z, r]));
  // Railings run along the rims of the pools. One unit is 1.1 m long; it is stretched a little so that whole units fill each run.
  const bars = [], posts = [];
  for (const [x0, z0, x1, z1, y = 0] of layout.fence) {
    const dx = x1 - x0, dz = z1 - z0, len = Math.hypot(dx, dz), n = Math.max(1, Math.round(len / 1.1)), turn = Math.atan2(-dz, dx);
    for (let i = 0; i < n; i++) bars.push([x0 + dx * (i + 0.5) / n, y, z0 + dz * (i + 0.5) / n, turn, 1, len / n / 1.1]);
    for (let i = 0; i <= n; i++) if (i === n || i % 2 === 0 && n - i > 1) posts.push([x0 + dx * i / n, y, z0 + dz * i / n, turn]);
  }
  place('fence_bar_unit', bars); place('fence_post', posts);
  place('flood_ground', layout.spots.filter(s => s.id === 'fence' || s.id === 'leda').map(s => [s.pos[0], s.pos[1] - 0.45, s.pos[2], Math.atan2(s.tgt[0] - s.pos[0], s.tgt[2] - s.pos[2])]));
  { const s = layout.spots.find(q => q.id === 'leda'), h = s.pos[1] - 0.5, pole = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.03, h, 10), material('iron_black', 'prop'));   // stand of the floodlight behind Leda
    pole.position.set(s.pos[0] - 0.12, h / 2, s.pos[2]); pole.updateMatrix(); pole.layers.enable(SHADOW_LAYER); root.add(pole); }
  if (opts.extra) for (const [name, list] of Object.entries(opts.extra)) place(name, list);
  for (const [name, list] of Object.entries(opts.bathers)) place(name, list.map(([x, z, r, dy = 0, s = 1]) => [x, layout.water_y + dy, z, r, s]));

  root.traverse(o => { if (o.isMesh) { o.matrixAutoUpdate = false; } });
  return { root, material };
}
// Beyond this distance (metres) a small prop is thinner than a pixel of the mirror image and is left out of it.
const MIRROR_FAR = { fence_bar_unit: 25, fence_post: 40, handrail: 25, slippers: 0, towel: 15, bench_towels: 20, robe_rack: 30 };

// A facade runs around half the courtyard, so as a single mesh it would always be in view. Large meshes are cut into cells of
// 20 to 40 m that share the vertex buffers; each cell is culled on its own and nearer cells are drawn first.
function split(mesh) {
  const g = mesh.geometry, ix = g.index?.array, P = g.attributes.position; if (!ix || ix.length < 3 * 4000) return;
  const n = ix.length / 3, cell = n > 50000 ? 20 : 40, of = new Int32Array(n), cells = new Map(), v = new THREE.Vector3();
  for (let t = 0; t < n; t++) {
    v.fromBufferAttribute(P, ix[t * 3]).applyMatrix4(mesh.matrixWorld);
    const k = Math.floor(v.x / cell) * 64 + Math.floor(v.z / cell); let c = cells.get(k);
    if (!c) cells.set(k, c = { id: cells.size, n: 0, box: new THREE.Box3() });
    of[t] = c.id; c.n += 3;
  }
  if (cells.size < 2) return;
  const list = [...cells.values()]; for (const c of list) { c.ix = new ix.constructor(c.n); c.n = 0; }
  for (let t = 0; t < n; t++) { const c = list[of[t]]; for (let i = 0; i < 3; i++) { const q = ix[t * 3 + i]; c.ix[c.n++] = q; c.box.expandByPoint(v.fromBufferAttribute(P, q)); } }
  for (const c of list) {
    const part = new THREE.BufferGeometry(); for (const k in g.attributes) part.setAttribute(k, g.attributes[k]);
    part.setIndex(new THREE.BufferAttribute(c.ix, 1)); part.boundingBox = c.box; part.boundingSphere = c.box.getBoundingSphere(new THREE.Sphere());
    const o = mesh.clone(false); o.geometry = part; o.matrixWorld.copy(mesh.matrixWorld); mesh.parent.add(o);
  }
  mesh.removeFromParent();
}

// Compressed files store small integers; instanced copies need plain floats so the node's scale can be baked in.
function unpack(src) {
  const g = src.clone();
  for (const k of ['position', 'normal']) { const a = g.attributes[k], f = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) { f[i * 3] = a.getX(i); f[i * 3 + 1] = a.getY(i); f[i * 3 + 2] = a.getZ(i); }
    g.setAttribute(k, new THREE.BufferAttribute(f, 3)); }
  return g;
}
const nameUp = (o, n) => { for (let p = o; p; p = p.parent) if (p.name === n || p.name?.startsWith(n + '_')) return true; return false; };

// ------------------------------------------------------------------ blue-hour sky: heavy moving cloud, city glow low down
export function buildSky() {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: true, uniforms: { uTime: { value: 0 }, uNight: { value: 0 } },
    vertexShader: 'varying vec3 d; void main(){ d = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.0); gl_Position = p.xyww; }',
    fragmentShader: /* glsl */`varying vec3 d; uniform float uTime, uNight;
      float h(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
      float n(vec2 x){ vec2 i = floor(x), f = fract(x); f = f*f*f*(f*(f*6.0-15.0)+10.0);
        return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      float fbm(vec2 p){ float a = 0.5, s = 0.0; mat2 r = mat2(0.8, 0.6, -0.6, 0.8); for (int i = 0; i < 6; i++){ s += a * n(p); p = r * p * 2.03 + 1.7; a *= 0.5; } return s; }
      void main(){ vec3 v = normalize(d); float up = max(v.y, 0.0);
        // clear part: deep blue overhead, a little paler towards the last light in the south-west
        float west = 0.5 + 0.5 * dot(normalize(v.xz + 1e-4), normalize(vec2(0.65, -0.76)));
        vec3 c = mix(vec3(0.060, 0.120, 0.300), vec3(0.013, 0.036, 0.150), smoothstep(0.0, 0.75, up));
        c *= mix(0.72, 1.35, west * (1.0 - up));
        vec2 q = v.xz / (up + 0.18); float t = uTime * 0.006;
        vec2 w = vec2(fbm(q * 0.55 + t), fbm(q * 0.55 + 7.3 - t));
        float a = fbm(q * vec2(0.75, 1.15) + w * 1.5 + vec2(t * 1.6, t)), b = fbm(q * 2.1 + w * 2.0 - t);
        float cl = smoothstep(0.36, 0.72, a * 0.75 + b * 0.25);
        vec3 dark = mix(vec3(0.021, 0.034, 0.088), vec3(0.010, 0.020, 0.062), up);          // cloud bellies
        vec3 lite = mix(vec3(0.105, 0.165, 0.330), vec3(0.040, 0.082, 0.235), up);          // thin edges still catching light
        vec3 cloud = mix(lite, dark, smoothstep(0.25, 0.95, cl + (b - 0.5) * 0.5));
        c = mix(c, cloud, smoothstep(0.0, 0.6, cl) * 0.92);
        c += vec3(0.050, 0.030, 0.014) * exp(-up * 9.0) * (0.5 + cl);                         // the city on the horizon
        c *= mix(1.0, 0.10, uNight) * vec3(1.30, 1.36, 1.48);
        gl_FragColor = vec4(c, 1.0); }` });
  const s = new THREE.Mesh(new THREE.SphereGeometry(200, 32, 20), m); s.frustumCulled = false; s.name = 'sky';
  s.renderOrder = 10; return s;                   // after everything opaque: the clouds are costly and most of the sky is covered
}
