// The baked light for other times of day. The page's lightmaps and its light volume hold everything that shines at 16:19 (lamps, sky, windows,
// pools, lit walls), added up. Here that sum is taken apart again and put together with a factor for every group, on the graphics card.
//
//   const layers = await LightLayers.load({ loader, renderer, lighting, world });     the first time the clock leaves 16:19; loads 2.7 MB
//   layers.set(evening.light);       { lamps, sky, windows, pools, apse, ring, attic, floods: [r, g, b], cover }, factors, 1 = as at 16:19
//
// With all factors 1 the original textures are back in place, bit for bit. Otherwise every material reads a mixed picture instead of its
// lightmap (same size, same coding) and all shaders read a mixed volume. No material needs another texture or another program.
// While the light changes from picture to picture (the clock runs, the slider is dragged) the pictures are mixed at half their size, a quarter
// of the work: so air, ground and walls all change in the same picture, as often as the page asks. When the light stands, they are drawn once
// more at full size.
//
//   mix = sky * (dusk shape, day shape) + sum over the electric groups       electric light = original - sky at 16:19, shared out by the maps of shares
//
// The sky has a bake of its own (build/bake/evening.py), because by day it is nearly all the light there is: what is left of it in the
// original maps, with 8 bits, would show steps when it is multiplied by up to 150. It comes in two shapes: at the blue hour the sky is several
// times brighter at the horizon than overhead, by day the clouds are nearly even. `cover` blends them, 0 = blue hour, 1 = day.
// Files and their coding: build/bake/evening_pack.py.
import * as THREE from 'three';

const FILES = { data: 'tex/ev_light.json', ground: ['tex/ev_ground.webp', 'tex/ev_ground_low.webp', 'tex/ev_ground_shares.webp'], walls: ['tex/ev_walls.webp', 'tex/ev_walls_low.webp', 'tex/ev_walls_shares.webp'] };
const N = 7;                                       // electric groups, in the order of the files: head.groups; the last one is what the others leave
const VERT = 'in vec3 position;\nvoid main(){ gl_Position = vec4(position.xy, 0.0, 1.0); }';
const HEAD = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D;
uniform vec4 uCode;                                // largest difference in octaves, exponent of the steps | darkest and range of the coarsest map, in octaves
vec3 octaves(vec3 c){ vec3 x = (c * 255.0 - 128.0) / 127.0; return sign(x) * pow(abs(x), vec3(uCode.y)) * uCode.x; }
`;
// Once: the coarse tiles of a map -> light of the day sky and of the blue-hour sky for a light of 1 on open level ground.
const OPEN = HEAD + /* glsl */`
layout(location = 0) out vec4 oDay; layout(location = 1) out vec4 oDusk; uniform sampler2D tSheet, tBase; uniform int uSide;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); vec3 day = exp2(textureLod(tBase, gl_FragCoord.xy / float(uSide), 0.0).rgb * uCode.w + uCode.z + octaves(texelFetch(tSheet, q, 0).rgb));
  oDay = vec4(day, 1.0); oDusk = vec4(day * exp2(octaves(texelFetch(tSheet, q + ivec2(uSide, 0), 0).rgb)), 1.0);
}`;
// Once: six grey tiles -> two colour pictures with the roots of the shares.
const PART = HEAD + /* glsl */`
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1; uniform sampler2D tSheet; uniform int uSide;
float at(ivec2 q, int x, int y){ return texelFetch(tSheet, q + ivec2(x, y) * uSide, 0).g; }
void main(){ ivec2 q = ivec2(gl_FragCoord.xy); o0 = vec4(at(q, 0, 0), at(q, 1, 0), at(q, 2, 0), 1.0); o1 = vec4(at(q, 0, 1), at(q, 1, 1), at(q, 2, 1), 1.0); }`;
// Factors of all groups at one place. s: roots of the shares.
const SHARES = /* glsl */`
uniform vec3 uTint[${N}], uFactor[${N}];             // colour of each group, brightness 1; its factor now
uniform vec3 uSky, uSkyDay, uLevel, uHold;      // light of the open sky on level ground, the part with the blue-hour shape and the part with the day shape; at 16:19; how much of that is there now, at most 1
void weights(vec3 a, vec3 b, out float s[${N}]){ a *= a; b *= b; s[0] = a.r; s[1] = a.g; s[2] = a.b; s[3] = b.r; s[4] = b.g; s[5] = b.b; s[6] = max(1.0 - dot(a + b, vec3(1.0)), 0.0) + 1e-4; }
`;
const WEIGH = HEAD + SHARES + /* glsl */`
out vec4 o; uniform sampler2D tS0, tS1;
void main(){
  ivec2 q = ivec2(gl_FragCoord.xy); float s[${N}]; weights(texelFetch(tS0, q, 0).rgb, texelFetch(tS1, q, 0).rgb, s);
  vec3 a = vec3(0.0), b = vec3(0.0); for (int i = 0; i < ${N}; i++){ vec3 e = uTint[i] * s[i]; a += e; b += e * uFactor[i]; }
  o = vec4(b / a, 1.0);
}`;
// The mixed lightmap. own: the sky of 16:19 in the original, the rest of it is electric light.
const MIX = HEAD + /* glsl */`
out vec4 o; uniform sampler2D tLive, tFine, tDay, tDusk, tLamps; uniform vec3 uSky, uSkyDay, uLevel, uHold; uniform vec2 uSize; uniform float uScale;
float grain(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
void main(){
  vec2 uv = gl_FragCoord.xy / uSize; vec3 d = exp2(octaves(textureLod(tFine, uv, 0.0).rgb)), all = textureLod(tLive, uv, 0.0).rgb * uScale;            // by place, not by pixel: on phones the original is larger than the mix
  vec3 day = textureLod(tDay, uv, 0.0).rgb, dusk = textureLod(tDusk, uv, 0.0).rgb, was = uLevel * dusk * d, own = min(was, all);
  vec3 c = (all - own) * textureLod(tLamps, uv, 0.0).rgb + (uSky * dusk + uSkyDay * day) * d - (was - own) * uHold;
  c = clamp(c / uScale, 0.0, 1.0); c = mix(12.92 * c, 1.055 * pow(max(c, 1e-6), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));      // the card rounds to 8 bits in this coding: spread the rounding error
  c = clamp(c + (grain(gl_FragCoord.xy) - 0.5) / 255.0, 0.0, 1.0); o = vec4(mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)), 1.0);
}`;
// One level of the light volume: colour and the two directions (js/lighting.js, volAt()).
const AIR = HEAD + SHARES + /* glsl */`
layout(location = 0) out vec4 oC; layout(location = 1) out vec4 oA; layout(location = 2) out vec4 oB;
uniform sampler3D tVol, tDirA, tDirB, tSky1, tS0, tS1, tSky2, tDusk2, tDirs; uniform int uLevelNo; uniform vec3 uGrid; uniform vec4 uFit, uSpans;      // uFit: cells of 1 m and 2 m per texture. uSpans: darkest and range of the day sky, octaves of its colours, of the blue-hour sky
vec3 dir(vec3 c){ return c * 2.007874 - 1.007874; }
vec3 pack(vec3 m, float w){ vec3 d = m / max(w, 1e-6); d *= min(1.0, 0.98 / max(length(d), 1e-6)); return (d + 1.007874) / 2.007874; }
void main(){
  ivec3 q = ivec3(gl_FragCoord.xy, uLevelNo); float k = (float(uLevelNo) + 0.5) / uGrid.z; vec3 u = vec3(gl_FragCoord.xy * uFit.xy, k), v = vec3(gl_FragCoord.xy * uFit.zw, k);
  const vec3 WA = vec3(0.4, 0.6, 0.0); vec3 all = texelFetch(tVol, q, 0).rgb, dA = dir(texelFetch(tDirA, q, 0).xyz), dB = dir(texelFetch(tDirB, q, 0).xyz);
  vec4 s1 = textureLod(tSky1, u, 0.0), h = (textureLod(tSky2, v, 0.0) * 255.0 - 128.0) / 127.0 * uSpans.z, r = textureLod(tDusk2, v, 0.0);
  float g = exp2(s1.a * uSpans.y + uSpans.x); vec3 day = g * exp2(vec3(h.r, 0.0, h.g)), dusk = g * exp2((r.a * 255.0 - 128.0) / 127.0 * uSpans.w) * exp2(vec3(h.b, 0.0, h.a));
  vec3 dDay = dir(s1.rgb), dDusk = dir(r.rgb), was = uLevel * dusk, own = min(was, all), rest = all - own;
  float s[${N}]; weights(textureLod(tS0, u, 0.0).rgb, textureLod(tS1, u, 0.0).rgb, s);
  vec3 a = vec3(0.0), b = vec3(0.0); for (int i = 0; i < ${N}; i++){ vec3 e = uTint[i] * s[i]; a += e; b += e * uFactor[i]; }
  vec3 unit = rest / a, m0 = vec3(0.0), m1 = vec3(0.0), n0 = vec3(0.0), n1 = vec3(0.0);      // first moments of the electric light: red and green, blue; as at 16:19, now
  for (int i = 0; i < ${N}; i++){ vec3 e = unit * uTint[i] * s[i], f = e * uFactor[i], d = dir(textureLod(tDirs, vec3(v.xy, (k + float(i)) / ${N}.0), 0.0).xyz); m0 += d * dot(e, WA); n0 += d * e.b; m1 += d * dot(f, WA); n1 += d * f.b; }
  vec3 lit = rest * b / a, x = uSky * dusk - (was - own) * uHold, y = uSkyDay * day, c = lit + x + y;
  // what the coarse directions do not know is kept in proportion to the light
  vec3 left0 = dA * dot(all, WA) - dDusk * dot(own, WA) - m0, left1 = dB * all.b - dDusk * own.b - n0;
  m1 += left0 * ((dot(lit, WA) + 1e-4) / (dot(rest, WA) + 1e-4)) + dDusk * dot(x, WA) + dDay * dot(y, WA); n1 += left1 * ((lit.b + 1e-4) / (rest.b + 1e-4)) + dDusk * x.b + dDay * y.b;
  oC = vec4(c, 1.0); oA = vec4(pack(m1, dot(c, WA)), 1.0); oB = vec4(pack(n1, c.b), 1.0);
}`;

const CAM = new THREE.Camera(), QUAD = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3))); QUAD.frustumCulled = false;
const val = v => ({ value: v }), v3s = n => Array.from({ length: n }, () => new THREE.Vector3());
const bright = c => 0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2];

export class LightLayers {
  static async load({ loader, renderer, lighting, world, size = Infinity }) {      // size: longest side of the mixed maps, for weak graphics cards
    const [head, ...pictures] = await Promise.all([loader.numbers(FILES.data), ...[...FILES.ground, ...FILES.walls].map(async p => picture(await loader.bytes(p)))]);
    const L = new LightLayers(renderer, lighting, world, head, { ground: pictures.slice(0, 3), walls: pictures.slice(3) }, Math.min(size, loader.maxSize || Infinity)); await L.ready(); L.open(); return L;
  }
  constructor(renderer, lighting, world, head, pictures, size) {
    Object.assign(this, { renderer, lighting, world, head, size }); this.now = null; this.mixed = false; this.coarse = false; this.last = -1e9; lighting.lightVersion ??= 0;
    const u = this.shared = { uCode: val(new THREE.Vector4(head.span, 1 / head.bend, head.low[0], head.low[1] - head.low[0])), uTint: val(head.tint.map(c => new THREE.Vector3(...c))), uFactor: val(v3s(N)), uSky: val(new THREE.Vector3()), uSkyDay: val(new THREE.Vector3()), uLevel: val(new THREE.Vector3(...head.sky)), uHold: val(new THREE.Vector3()) };
    const pass = (fragmentShader, uniforms) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader, uniforms: { ...u, ...uniforms }, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false }), T = (...n) => Object.fromEntries(n.map(k => [k, val(null)]));
    this.m = { open: pass(OPEN, { ...T('tSheet', 'tBase'), uSide: val(1) }), part: pass(PART, { ...T('tSheet'), uSide: val(1) }), weigh: pass(WEIGH, T('tS0', 'tS1')), mix: pass(MIX, { ...T('tLive', 'tFine', 'tDay', 'tDusk', 'tLamps'), uSize: val(new THREE.Vector2()), uScale: val(8) }) };
    // the two maps. original: texture of the page
    this.maps = ['ground', 'walls'].map(name => {
      const [fine, low, shares] = pictures[name], b = unbase64(head[name]), n = Math.round(Math.sqrt(b.length / 3)), rgba = new Uint8Array(n * n * 4).fill(255); for (let i = 0; i < n * n; i++) rgba.set(b.subarray(i * 3, i * 3 + 3), i * 4);
      return { name, low, shares: this.size > 1024 ? shares : shrink(shares, shares.width / 2), fine: plain(new THREE.Texture(shrink(fine, this.size)), THREE.LinearFilter), base: plain(new THREE.DataTexture(rgba, n, n), THREE.LinearFilter), sky: null, parts: null, out: null, half: null };
    });
    this.watch = () => { if (this.mixed) queueMicrotask(() => this.mixed && this.again()); };      // the page exchanges a lightmap for its full version: mix again
    this.air = this.volume(head);
  }
  // The driver compiles in the background.
  async ready() {
    const r = this.renderer, back = r.getRenderTarget(), wait = [], sc = new THREE.Scene(); sc.add(QUAD); const s = new THREE.WebGLRenderTarget(2, 2, { count: 4, depthBuffer: false });
    r.setRenderTarget(s); for (const m of Object.values(this.m)) { QUAD.material = m; r.compile(sc, CAM); wait.push(...(r.properties.get(m).programs?.values() || [])); } r.setRenderTarget(back); s.dispose(); sc.remove(QUAD);
    while (wait.some(p => !p.isReady())) await new Promise(f => setTimeout(f, 20));
  }
  draw(m, target, layer = 0) { const r = this.renderer, back = r.getRenderTarget(), auto = r.autoClear; r.autoClear = false; QUAD.material = m; r.setRenderTarget(target, layer); r.render(QUAD, CAM); r.setRenderTarget(back); r.autoClear = auto; }
  // Unpacks what stays the same.
  open() {
    const H = THREE.HalfFloatType, B = THREE.UnsignedByteType, once = (m, picture, side, t) => { const q = plain(new THREE.Texture(picture), THREE.NearestFilter); m.uniforms.tSheet.value = q; m.uniforms.uSide.value = side; this.draw(m, t); q.dispose(); };
    for (const M of this.maps) {
      const a = M.low.width / 2, b = M.shares.width / 3; this.m.open.uniforms.tBase.value = M.base;
      once(this.m.open, M.low, a, M.sky ||= target(a, a, [H, H])); once(this.m.part, M.shares, b, M.parts ||= target(b, b, [B, B])); this.sum ||= target(b, b, [H]);
    }
  }

  // ---------------------------------------------------------------- the light volume
  volume(head) {
    const V = head.volume, W = head.picture[0], g = head.grey, u = this.lighting.uniforms, [nx, ny, nz] = V.dim, at = {};
    for (const [name, f, x0, y0] of V.planes) at[name] = { f, x0, y0 };
    // planes side by side, six levels in a row -> one texture; names: what goes into red, green, blue, alpha; deep: sets of levels behind each other
    const tex = (sets) => { const f = at[sets[0].find(Boolean)].f, [w, d, pw, pd] = V.grid[f], a = new Uint8Array(w * d * ny * sets.length * 4).fill(255); let o = 0;
      for (const names of sets) for (let k = 0; k < ny; k++) for (let z = 0; z < d; z++) for (let x = 0; x < w; x++, o += 4) for (let c = 0; c < 4; c++) { const p = names[c] && at[names[c]]; if (p) a[o + c] = g[(p.y0 + Math.floor(k / 6) * pd + z) * W + p.x0 + (k % 6) * pw + x]; }
      const t = plain(new THREE.Data3DTexture(a, w, d, ny * sets.length), THREE.LinearFilter); t.wrapR = THREE.ClampToEdgeWrapping; t.unpackAlignment = 4; return t; };
    const E = head.groups, own = { tSky1: tex([['dayX', 'dayY', 'dayZ', 'day']]), tS0: tex([E.slice(0, 3).map(n => 's:' + n)]), tS1: tex([E.slice(3, 6).map(n => 's:' + n)]), tSky2: tex([['dayRed', 'dayBlue', 'duskRed', 'duskBlue']]), tDusk2: tex([['duskX', 'duskY', 'duskZ', 'dusk']]), tDirs: tex(E.map(n => ['x:' + n, 'y:' + n, 'z:' + n])) };
    head.grey = null; const first = { uLampVol: u.uLampVol.value, uLampDir: u.uLampDir.value, uLampDirB: u.uLampDirB.value, uEnvRef: u.uEnvRef.value }, G1 = V.grid[2], G2 = V.grid[4], im = first.uLampVol.image; if (im.width !== nx || im.height !== nz || im.depth !== ny) throw new Error('light layers: another light volume');
    const m = this.m.air = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: AIR, depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false, uniforms: { ...this.shared, tVol: val(first.uLampVol), tDirA: val(first.uLampDir), tDirB: val(first.uLampDirB), ...Object.fromEntries(Object.entries(own).map(([k, t]) => [k, val(t)])), uLevelNo: val(0), uGrid: val(new THREE.Vector3(nx, nz, ny)), uFit: val(new THREE.Vector4(1 / (2 * G1[0]), 1 / (2 * G1[1]), 1 / (4 * G2[0]), 1 / (4 * G2[1]))), uSpans: val(new THREE.Vector4(V.day[0], V.day[1] - V.day[0], V.tone, V.dusk)) } });
    return { dim: V.dim, own, first, m, env: V.env, out: null };
  }
  mixAir() {
    const A = this.air, u = this.lighting.uniforms, [nx, ny, nz] = A.dim, F = this.shared.uFactor.value, S = this.shared;
    const t = A.out ||= (() => { const t = new THREE.WebGL3DRenderTarget(nx, nz, ny, { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false }); for (let i = 1; i < 3; i++) { const q = t.textures[i] = new THREE.Data3DTexture(null, nx, nz, ny); q.format = THREE.RGBAFormat; q.type = THREE.UnsignedByteType; q.minFilter = q.magFilter = THREE.LinearFilter; q.isRenderTargetTexture = true; } for (const q of t.textures) q.wrapS = q.wrapT = q.wrapR = THREE.ClampToEdgeWrapping; return t; })();
    for (let k = 0; k < ny; k++) { A.m.uniforms.uLevelNo.value = k; this.draw(A.m, t, k); }
    [u.uLampVol.value, u.uLampDir.value, u.uLampDirB.value] = t.textures;
    // the same mix at the place where the environment map is taken
    const e = A.env, sum = [0, 1, 2].map(c => e.groups.reduce((a, g, i) => a + g[c] * F[i].getComponent(c), 0) + S.uSky.value.getComponent(c) * e.dusk[c] + S.uSkyDay.value.getComponent(c) * e.day[c]), was = [0, 1, 2].map(c => e.groups.reduce((a, g) => a + g[c], 0) + S.uLevel.value.getComponent(c) * e.dusk[c]);
    u.uEnvRef.value = Math.max(A.first.uEnvRef * bright(sum) / bright(was), 1e-3);
  }

  // ---------------------------------------------------------------- lightmaps
  original(M) { const light = this.world.material.light; if (!M.live) { M.live = light[M.name]; M.live.addEventListener('dispose', this.watch); } return M.live; }
  put(M, t) { const light = this.world.material.light, mine = [M.live, M.out?.texture, M.half?.texture]; light[M.name] = t; for (const m of this.world.material.made.values()) if (m.lightMap && mine.includes(m.lightMap)) m.lightMap = t; }
  // coarse: at half the size (not below 1024), into a picture of its own
  mixMap(M, coarse = false) {
    const live = this.original(M), full = Math.min(live.image.width, this.size), n = coarse && full > 1024 ? Math.max(full >> 1, 1024) : full, k = n < full ? 'half' : 'out', u = this.m.mix.uniforms, w = this.m.weigh.uniforms;
    for (const [q, size] of [['out', full], ['half', M.half ? Math.max(full >> 1, 1024) : 0]]) if (M[q] && M[q].width !== size) { this.put(M, live); M[q].dispose(); M[q] = null; }      // the page has exchanged the original for a larger one
    const t = M[k] ||= (() => { const t = new THREE.WebGLRenderTarget(n, n, { type: THREE.UnsignedByteType, format: THREE.RGBAFormat, colorSpace: THREE.SRGBColorSpace, depthBuffer: false, generateMipmaps: true, minFilter: live.minFilter, magFilter: live.magFilter, wrapS: live.wrapS, wrapT: live.wrapT, anisotropy: live.anisotropy }); t.texture.channel = live.channel; t.texture.name = 'light ' + M.name + (k === 'half' ? ', coarse' : ''); return t; })();
    [w.tS0.value, w.tS1.value] = M.parts.textures; this.draw(this.m.weigh, this.sum);
    u.tLive.value = live; u.tFine.value = M.fine; [u.tDay.value, u.tDusk.value] = M.sky.textures; u.tLamps.value = this.sum.texture; u.uSize.value.set(n, n); this.draw(this.m.mix, t); this.put(M, t.texture);
  }

  // ---------------------------------------------------------------- what the page calls
  // The object is only read during the call. busy: the light changes all the time (the clock runs, or the last change is less than 150 ms old):
  // everything is mixed coarsely in this call, and finely once it has come to rest (by the next call with the same light, or by itself).
  set(light) {
    const f = [...this.head.groups, 'sky'].map(g => light[g]), key = f.map(c => c.map(v => v.toFixed(5))).join() + (light.cover ?? '').toString().slice(0, 7);
    const t = performance.now(), busy = !!this.lighting.evening?.playing || (this.mixed && t - this.last < 150);
    if (key === this.now) { if (this.coarse && this.mixed && !busy) this.again(); return; } this.now = key; this.last = t; clearTimeout(this.later);
    if (f.every(c => c.every(v => v === 1))) { this.restore(); return; }
    const S = this.shared, L = S.uLevel.value.toArray(), sky = f[N].map((v, i) => v * L[i]), lum = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2], x = THREE.MathUtils.clamp(Math.log2(Math.max(lum(sky) / lum(L), 1e-6)) / 3, 0, 1), cover = light.cover ?? x * x * (3 - 2 * x);
    for (let i = 0; i < N; i++) S.uFactor.value[i].fromArray(f[i]); S.uSky.value.set(...sky.map(v => v * (1 - cover))); S.uSkyDay.value.set(...sky.map(v => v * cover)); S.uHold.value.set(...f[N].map(v => Math.min(v, 1) * (1 - cover)));
    clearTimeout(this.timer); this.again(busy); if (busy) this.later = setTimeout(() => { if (this.mixed && this.coarse && !this.lighting.evening?.playing) this.again(); }, 400);
  }
  // Air, ground and walls, all in one go: they belong to the same picture.
  again(coarse = false) { this.mixAir(); for (const M of this.maps) this.mixMap(M, coarse); this.coarse = coarse && this.maps.some(M => M.half); this.mixed = true; this.lighting.lightVersion++; }
  // The page as it is without this file. The big pictures are given back when nobody asks for another time for a while.
  restore() {
    clearTimeout(this.timer); clearTimeout(this.later); if (!this.mixed) return; this.timer = setTimeout(() => { if (!this.mixed) this.free(); }, 45000); this.mixed = this.coarse = false; const u = this.lighting.uniforms, A = this.air; u.uLampVol.value = A.first.uLampVol; u.uLampDir.value = A.first.uLampDir; u.uLampDirB.value = A.first.uLampDirB; u.uEnvRef.value = A.first.uEnvRef;
    for (const M of this.maps) this.put(M, M.live); this.lighting.lightVersion++;
  }
  // Milliseconds of one complete change on this card: [at full size, coarse as while the clock runs]. Waits for the card, for tests only; the clock must stand at another time than 16:19.
  measure(n = 10) {
    const r = this.renderer, gl = r.getContext(), px = new Uint8Array(4), wait = () => { gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null); r.setRenderTarget(this.maps[1].out); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); r.setRenderTarget(null); }, time = f => { f(); wait(); const t = performance.now(); for (let i = 0; i < n; i++) f(); wait(); return +((performance.now() - t) / n).toFixed(2); };
    if (!this.mixed) return null; const ms = [time(() => this.again(true)), time(() => this.again())].reverse(); return ms;
  }
  // After a lost graphics context everything that was drawn has to be drawn again.
  renew() { this.open(); if (this.mixed) this.again(); }
  free() { for (const M of this.maps) for (const k of ['out', 'half']) { M[k]?.dispose(); M[k] = null; } this.air.out?.dispose(); this.air.out = null; }
  dispose() { this.restore(); clearTimeout(this.timer); clearTimeout(this.later); this.free(); for (const M of this.maps) { M.live?.removeEventListener('dispose', this.watch); for (const t of [M.fine, M.base, M.sky, M.parts]) t?.dispose(); } this.sum?.dispose(); for (const t of Object.values(this.air.own)) t.dispose(); for (const m of Object.values(this.m)) m.dispose(); }
}

// ------------------------------------------------------------------ small tools
function plain(t, filter) { t.colorSpace = THREE.NoColorSpace; t.flipY = false; t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; t.minFilter = t.magFilter = filter; t.generateMipmaps = false; t.needsUpdate = true; return t; }
function target(w, h, types) { const t = new THREE.WebGLRenderTarget(w, h, { count: types.length, type: types[0], format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, generateMipmaps: false }); types.forEach((k, i) => { t.textures[i].type = k; }); return t; }
function unbase64(s) { if (Uint8Array.fromBase64) return Uint8Array.fromBase64(s); const b = atob(s), o = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) o[i] = b.charCodeAt(i); return o; }
async function picture(bytes) {
  const blob = new Blob([bytes], { type: 'image/webp' }); if (globalThis.createImageBitmap) try { return await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }); } catch { /* the old way, then */ }
  const url = URL.createObjectURL(blob), im = new Image(); im.src = url; await im.decode(); URL.revokeObjectURL(url); return im;
}
function shrink(img, max) { const k = max / img.width; if (k >= 1) return img; const c = document.createElement('canvas'); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k); const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, c.width, c.height); img.close?.(); return c; }      // the large picture is given back at once (phones)
