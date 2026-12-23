// Colours of the traced scene, painted by the page's own materials: a mirrored wall shows the same stains, joints and wet stone as the
// wall itself, whatever surfaces.js does. Runs once, when ray tracing is loaded.
//   building   every wall and the ground into one picture each, laid out like the lightmaps (their uv are unique)
//   props      one colour per corner of the traced triangles: each corner is drawn as a single dot and read back
//   windows    the light of every pane, also as one colour per corner
import * as THREE from 'three';

export const WINDOW_SCALE = 3;                      // colours hold values up to 1; lit panes are brighter

// Copy of a material that writes its colour (or the light of a window pane) and puts it where 'place' says. Occlusion dims indirect light
// fully and direct light partly or not at all, as in surfaces.js: props keep the difference in alpha, the building takes the mean.
function painter(m, kind, place, pars) {
  const t = m.clone(); t.defines = { ...m.defines }; t.userData = {}; t.side = THREE.DoubleSide; t.transparent = false; t.blending = THREE.NoBlending; t.depthTest = t.depthWrite = false;
  const key = m.customProgramCacheKey() + 'skin' + kind; t.customProgramCacheKey = () => key;
  t.onBeforeCompile = (sh, r) => {
    m.onBeforeCompile(sh, r); const f = sh.fragmentShader, cut = f.indexOf('#include <lights_physical_fragment>'); if (cut < 0) throw new Error('unknown shader');
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + pars).replace(/}\s*$/, `\n${place}\n}`);
    // Seen from 12 m in front, panes from where paintWindows() says. No close-up detail, no relief, always the front side.
    sh.fragmentShader = f.slice(0, cut).replace('#include <common>', '#include <common>\n#define vViewPosition (normalize(vBathN) * 12.0)\n' + (kind === 'panes' ? 'varying vec3 vEye;\n#define cameraPosition vEye\n#define dFdx(v) (0.0 * (v) + 0.087)\n#define dFdy(v) (0.0 * (v) + 0.087)' : '#define cameraPosition (vBathPos + normalize(vBathN) * 12.0)')).replaceAll('gl_FrontFacing', 'true') + `
      float skinAo = 1.0, skinDirect = 1.0;
      ${/\bsAo\b/.test(f) ? 'skinAo = sAo; skinDirect = mix(1.0, sAo, 0.65);' : '\n#ifdef USE_AOMAP\nskinAo = texture2D(aoMap, vAoMapUv).r;\n#endif\n'}
      ${kind === 'panes' ? `vec3 skin = totalEmissiveRadiance / ${WINDOW_SCALE.toFixed(1)};` : `vec3 skin = diffuseColor.rgb * ${kind === 'dots' ? 'skinDirect' : '(0.5 * (skinAo + skinDirect))'} + totalEmissiveRadiance;`}
      gl_FragColor = ${kind !== 'flat' ? 'vec4(sqrt(clamp(skin, 0.0, 1.0)), clamp(skinAo / skinDirect, 0.02, 1.0))' : 'vec4(clamp(skin, 0.0, 1.0), 1.0)'};
    }`;
  };
  return t;
}
const GLASS = 'walls:glass_window', usable = m => m.isMeshStandardMaterial && !m.transparent && Object.hasOwn(m, 'onBeforeCompile');
const camera = () => { const c = new THREE.PerspectiveCamera(50, 1, 0.1, 500); c.position.set(0, 60, 0); c.lookAt(0, 0, 1); c.updateMatrixWorld(); return c; };
async function render(renderer, target, scene, cam) {
  const rt0 = renderer.getRenderTarget(), auto = renderer.autoClear, tone = renderer.toneMapping, col = renderer.getClearColor(new THREE.Color()), al = renderer.getClearAlpha();
  const inside = f => { renderer.toneMapping = THREE.NoToneMapping; renderer.setRenderTarget(target); try { return f(); } finally { renderer.setRenderTarget(rt0); renderer.toneMapping = tone; } };
  await inside(() => renderer.compileAsync(scene, cam));                                   // the old picture keeps running meanwhile
  inside(() => { renderer.setClearColor(0, 0); renderer.autoClear = true; renderer.render(scene, cam); renderer.autoClear = auto; renderer.setClearColor(col, al); });
}

// -> array texture: layer 0 ground, layer 1 walls (linear colour). paint(target, material, layer) draws a full picture.
export async function paintBuilding(renderer, root, size, own, paint, FULL) {
  const opt = { type: THREE.UnsignedByteType, colorSpace: THREE.SRGBColorSpace, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter };
  // painted finer than it is kept: joints are thin
  const fine = Math.min(size * 2, 4096, renderer.capabilities.maxTextureSize), out = new THREE.WebGLArrayRenderTarget(size, size, 2, opt), tmp = new THREE.WebGLRenderTarget(fine, fine, opt), cam = camera(), made = new Map(); own.push(out); out.texture.name = 'rtBuilding';
  const fill = new THREE.ShaderMaterial({ vertexShader: FULL, depthTest: false, depthWrite: false, uniforms: { s: { value: tmp.texture }, k: { value: Math.log2(fine / size) } },         // empty texels take the mean of what lies around them
    fragmentShader: 'uniform sampler2D s; uniform float k; varying vec2 q; void main(){ vec4 c = vec4(0.3, 0.25, 0.2, 1.0); for (int i = 0; i < 11; i++){ vec4 x = textureLod(s, q, k + float(i)); if (x.a > 0.02){ c = x / x.a; break; } } gl_FragColor = vec4(c.rgb, 1.0); }' });
  for (const layer of [0, 1]) {
    const sc = new THREE.Scene(); sc.matrixWorldAutoUpdate = false;
    root.traverse(o => { if (!o.isMesh || !o.userData.arch || o.material.name === GLASS || !usable(o.material) || !o.geometry.attributes.uv1 || o.material.name.startsWith('ground:') !== (layer === 0)) return;
      let t = made.get(o.material); if (!t) made.set(o.material, t = painter(o.material, 'flat', 'gl_Position = vec4(uv1 * 2.0 - 1.0, 0.0, 1.0);', '#ifndef USE_UV1\nattribute vec2 uv1;\n#endif'));
      const q = new THREE.Mesh(o.geometry, t); q.matrixAutoUpdate = false; q.matrix.copy(o.matrixWorld); q.matrixWorld.copy(o.matrixWorld); q.frustumCulled = false; sc.add(q); });
    await render(renderer, tmp, sc, cam); paint(out, fill, layer);
  }
  tmp.dispose(); fill.dispose(); for (const t of made.values()) t.dispose(); return out.texture;
}

// Repaints the corner colours inside the packed scene s (see unpack.js) before it goes to the graphics card.
export async function paintProps(renderer, root, s, names, loader, own) {
  const mats = new Map(); root.traverse(o => { if (o.isMesh && usable(o.material)) mats.set(o.material.name || o.material.aoMap?.uuid, o.material); });
  const find = async n => n.startsWith('scan:') ? mats.get((await loader.tex(`assets/statues/${n.slice(5)}_ao.jpg`, { repeat: false })).uuid) : /^prop:/.test(n) ? mats.get(n) : null;
  const which = await Promise.all(names.map(find)), flat = /skin|hair|cloth|foliage|fairy|person/, take = which.map((m, i) => m && !flat.test(names[i]) ? m : null), nv = s.src.length;
  const count = new Uint32Array(names.length); let total = 0; for (let i = 0; i < nv; i++) if (take[s.src[i]]) { count[s.src[i]]++; total++; } if (!total) return 0;
  const W = 1024, H = Math.ceil(total / W), list = new Uint32Array(total), sc = new THREE.Scene(), made = []; sc.matrixWorldAutoUpdate = false; let base = 0; const start = count.map(c => (base += c) - c), at = start.slice(), G = s.grid;
  for (let i = 0; i < nv; i++) if (take[s.src[i]]) list[at[s.src[i]]++] = i;
  take.forEach((m, k) => { const n = count[k]; if (!m || !n) return;
    const P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2), C = new Float32Array(n * 3), D = new Float32Array(n * 2), scan = names[k].startsWith('scan:');
    for (let j = 0; j < n; j++) { const v = list[start[k] + j] * 8, x = s.vtx, o = start[k] + j; let a = (x[v + 3] & 255) / 127 - 1, b = (x[v + 3] >> 8) / 127 - 1, c = 1 - Math.abs(a) - Math.abs(b), t = Math.max(-c, 0); a += a >= 0 ? -t : t; b += b >= 0 ? -t : t; const l = 1 / Math.hypot(a, b, c);
      for (let i = 0; i < 3; i++) P[j * 3 + i] = G.min[i] + G.unit * x[v + i]; N[j * 3] = a * l; N[j * 3 + 1] = b * l; N[j * 3 + 2] = c * l;
      for (let i = 0; i < 2; i++) U[j * 2 + i] = scan ? x[v + 4 + i] / 65535 : x[v + 4 + i] / 256 - 128;
      const e = x[v + 6] | x[v + 7] << 16; for (let i = 0; i < 3; i++) C[j * 3 + i] = ((e >> i * 8 & 255) / 255) ** 2; D[j * 2] = (o % W + 0.5) / W * 2 - 1; D[j * 2 + 1] = ((o / W | 0) + 0.5) / H * 2 - 1; }
    const g = new THREE.BufferGeometry(); for (const [name, a, n] of [['position', P, 3], ['normal', N, 3], ['uv', U, 2], ['color', C, 3], ['rtDot', D, 2]]) g.setAttribute(name, new THREE.BufferAttribute(a, n));
    const t = painter(m, 'dots', 'gl_Position = vec4(rtDot, 0.0, 1.0); gl_PointSize = 1.0;', 'attribute vec2 rtDot;'), o = new THREE.Points(g, t); o.frustumCulled = false; o.matrixAutoUpdate = false; sc.add(o); made.push(g, t); });
  const target = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), px = new Uint8Array(W * H * 4);
  await render(renderer, target, sc, camera()); renderer.readRenderTargetPixels(target, 0, 0, W, H, px); target.dispose(); for (const d of made) d.dispose();
  // a dot sees the finest grain of the textures; averaging it with its neighbours leaves the tone
  const sum = new Float32Array(total * 4), rank = new Int32Array(nv).fill(-1); for (let o = 0; o < total; o++) rank[list[o]] = o;
  for (let o = 0; o < total; o++) { sum[o * 4 + 3] = 1; for (let i = 0; i < 3; i++) sum[o * 4 + i] = px[o * 4 + i]; }
  for (let t = 0; t < s.idx.length; t += 3) for (let k = 0; k < 3; k++) { const a = rank[s.idx[t + k]], b = rank[s.idx[t + (k + 1) % 3]]; if (a < 0 || b < 0) continue; for (const [p, q] of [[a, b], [b, a]]) { for (let i = 0; i < 3; i++) sum[p * 4 + i] += px[q * 4 + i] * 0.5; sum[p * 4 + 3] += 0.5; } }
  for (let o = 0; o < total; o++) { if (!px[o * 4 + 3]) continue; const w = 1 / sum[o * 4 + 3]; s.data[s.vertexSlot(list[o])] = sum[o * 4] * w + 0.5 | (sum[o * 4 + 1] * w + 0.5 | 0) << 8 | (sum[o * 4 + 2] * w + 0.5 | 0) << 16 | px[o * 4 + 3] << 24; }
  return total;
}

// A pane covers only a few texels of the lightmap layout, its picture would drown in the frame around it. So every corner takes the mean
// of points between itself and the middle of the pane, seen from below, from the left and from the right, as most rays come.
const EYES = [[-0.5, 0.10], [0.5, 0.10], [-0.2, 0.30], [0.2, 0.30]], INTO = [0.2, 0.5, 0.8];      // slope along the wall, slope upwards | share of the way to the middle
export async function paintWindows(renderer, root, s, names) {
  const id = names.indexOf(GLASS), G = s.grid, at = new Map(), all = [], key = (x, y, z) => x + y * 65536 + z * 4294967296; if (id < 0) return 0;
  for (let i = 0; i < s.src.length; i++) if (s.src[i] === id) { const k = key(s.vtx[i * 8], s.vtx[i * 8 + 1], s.vtx[i * 8 + 2]), l = at.get(k); all.push(i); if (l) l.push(i); else at.set(k, [i]); }
  const A = { position: [], normal: [], aWin: [], aPane: [], aHalf: [], rtEye: [] }, who = [], seen = new Set(), v = new THREE.Vector3(), n3 = new THREE.Matrix3(); let mat = null;
  root?.traverse(o => { if (!o.isMesh || o.material.name !== GLASS || !usable(o.material) || !o.geometry.attributes.aPane || seen.has(o.geometry.attributes.position)) return;
    const g = o.geometry.attributes; seen.add(g.position); mat = o.material; n3.getNormalMatrix(o.matrixWorld);           // cells of one facade share their corners
    for (let i = 0; i < g.position.count; i++) {
      const p = v.fromBufferAttribute(g.position, i).applyMatrix4(o.matrixWorld).toArray(), q = p.map((x, j) => Math.round((x - G.min[j]) / G.unit)); let l = null;
      for (let d = 0; d < 27 && !l; d++) l = at.get(key(q[0] + [0, 1, -1][d % 3], q[1] + [0, 1, -1][(d / 3 | 0) % 3], q[2] + [0, 1, -1][d / 9 | 0])); if (!l) continue;
      const n = v.fromBufferAttribute(g.normal, i).applyMatrix3(n3).normalize().toArray();
      for (const e of EYES) for (const k of INTO) { who.push(l); A.position.push(...p); A.normal.push(...n); A.rtEye.push(...e, k); for (const [m, c] of [['aWin', 4], ['aPane', 4], ['aHalf', 2]]) for (let j = 0; j < c; j++) A[m].push(g[m].getComponent(i, j)); }
    } });
  const sum = new Map(), mean = [0, 0, 0, 0], N = who.length;
  if (N) {
    const W = 1024, H = Math.ceil(N / W), g = new THREE.BufferGeometry(), sc = new THREE.Scene(), px = new Uint8Array(W * H * 4), D = new Float32Array(N * 2); sc.matrixWorldAutoUpdate = false;
    for (let o = 0; o < N; o++) { D[o * 2] = (o % W + 0.5) / W * 2 - 1; D[o * 2 + 1] = ((o / W | 0) + 0.5) / H * 2 - 1; }
    for (const [k, a] of Object.entries(A)) g.setAttribute(k, new THREE.Float32BufferAttribute(a, a.length / N)); g.setAttribute('rtDot', new THREE.BufferAttribute(D, 2));
    const t = painter(mat, 'panes', `{ vec3 w = normalize(vec3(vBathN.x, 0.0, vBathN.z)), a = vec3(w.z, 0.0, -w.x); vBathPos = mix(vBathPos, aWin.xyz + a * aPane.x + vec3(0.0, aPane.y, 0.0), rtEye.z);
      vEye = vBathPos + 12.0 * (w + a * rtEye.x - vec3(0.0, rtEye.y, 0.0)); } gl_Position = vec4(rtDot, 0.0, 1.0); gl_PointSize = 1.0;`, 'attribute vec2 rtDot; attribute vec3 rtEye; varying vec3 vEye;');
    const o = new THREE.Points(g, t), target = new THREE.WebGLRenderTarget(W, H, { depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); o.frustumCulled = false; o.matrixAutoUpdate = false; sc.add(o);
    await render(renderer, target, sc, camera()); renderer.readRenderTargetPixels(target, 0, 0, W, H, px); target.dispose(); g.dispose(); t.dispose();
    for (let o = 0; o < N; o++) { if (!px[o * 4 + 3]) continue; for (const i of who[o]) { let c = sum.get(i); if (!c) sum.set(i, c = [0, 0, 0, 0]); for (let j = 0; j < 3; j++) c[j] += (px[o * 4 + j] / 255) ** 2; c[3]++; } for (let j = 0; j < 3; j++) mean[j] += (px[o * 4 + j] / 255) ** 2; mean[3]++; }
  }
  const rest = mean[3] ? mean : [0.24, 0.186, 0.132, 1];                                        // corners that nothing was found for take the mean
  for (const i of all) { const c = sum.get(i) || rest, b = c.map(x => Math.round(Math.sqrt(Math.min(x / c[3], 1)) * 255)); s.data[s.vertexSlot(i)] = b[0] | b[1] << 8 | b[2] << 16 | 255 << 24; }
  return sum.size / all.length;
}
