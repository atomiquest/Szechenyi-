// The guests that move: a couple in bathrobes, somebody in a hurry, a woman who goes into the warm water, an old gentleman, swimmers.
// Where they go is written in routes.js, how they move in gait.js; the bodies come from build/people/motion_build.py and share pictures and skin
// with the guests who stand still (people.js). A figure costs two draw calls near the visitor and one far away.
//
// Everything follows from the page's clock: decisions are made four times a second at fixed moments, so the same time always shows the
// same picture, however many pictures were drawn on the way. Only the visitor can change it: guests step aside for him, or wait.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { material } from './people.js';
import { FRAME, FRAME_UNIFORMS } from './frame.js';
import { TREAD_N, BODY_N, STICK_N } from './lighting.js';
import { LIVE } from './visitor.js';
import { Figure, Steps, Skirt, Hem, Path, clamp, smooth, wrap, hash, curve } from './gait.js';
import { Swim } from './swim.js';
import { floorHeight, poolEdge } from './controls.js';
import { ROUTES } from './routes.js';
import { Splashes } from './splash.js';

const { sin, cos, hypot, max, min, abs, floor, PI } = Math, GRID = 0.25, SPEEDS = [1, 0.82, 0.64, 0.46, 0.25, 0];      // GRID: seconds between two decisions
const BONES_MAX = 60, PARAM = BONES_MAX * 2, WIDTH = 128;                       // the picture of the bones: two texels per bone (turn, shift), then four numbers of the guest; two rows per guest: now and one picture ago

// ------------------------------------------------------------------ shaders
const BEND = /* glsl */`
  attribute vec4 skinIndex, skinWeight; uniform highp sampler2D uBones;
  vec3 boneTurn(vec4 q, vec3 v){ return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
  // Vertex v with normal m follows its bones: linear blending keeps the outline, dual quaternions keep the volume; the mean of both looks best.
  void bend(int row, vec3 v, vec3 m, out vec3 p, out vec3 n){
    vec4 r = vec4(0.0), d = vec4(0.0), lead = vec4(0.0, 0.0, 0.0, 1.0); vec3 l = vec3(0.0);
    for (int k = 0; k < 4; k++){
      float w = skinWeight[k]; if (w <= 0.0) continue;
      int b = int(skinIndex[k] + 0.5) * 2; vec4 q = texelFetch(uBones, ivec2(b, row), 0); vec3 t = texelFetch(uBones, ivec2(b + 1, row), 0).xyz;
      l += w * (boneTurn(q, v) + t); if (k == 0) lead = q; w = dot(q, lead) < 0.0 ? -w : w;
      r += w * q; d += (0.5 * w) * vec4(t * q.w + cross(t, q.xyz), -dot(t, q.xyz));
    }
    float s = 1.0 / max(length(r), 1e-4); r *= s; d *= s;
    p = mix(l, boneTurn(r, v) + 2.0 * (r.w * d.xyz - d.w * r.xyz + cross(r.xyz, d.xyz)), 0.65); n = boneTurn(r, m);
  }
`;
const OWN = bones => ({
  name: 'walker_', occlusion: 0.45,                       // the hollows in the pictures belong to the pose of somebody who stands: weaker here
  uniforms: { uBones: bones, uPrevViewProj: FRAME_UNIFORMS.uPrevViewProj, uRenderSize: FRAME_UNIFORMS.uRenderSize },
  vertexPars: BEND + /* glsl */`
  attribute float aKind; uniform mat4 uPrevViewProj;
  varying float vKind; varying vec4 vWho, vTint; varying vec3 vSelf, vTurn, vNow, vBefore;
  `,
  bend: /* glsl */`
    vec3 bent; { int id = int(aKind * 0.25 + 0.01); vKind = aKind - 4.0 * float(id);
      vec4 A = texelFetch(uBones, ivec2(${PARAM}, id * 2), 0); vWho = texelFetch(uBones, ivec2(${PARAM + 1}, id * 2), 0); vTint = texelFetch(uBones, ivec2(${PARAM + 2}, id * 2), 0); vSelf = position; vTurn = A.xyz;
      vec3 n, was, idle; bend(id * 2, position, objectNormal, bent, n); bend(id * 2 + 1, position, objectNormal, was, idle); objectNormal = normalize(n);
      #ifdef PEOPLE_BODY
        bent += objectNormal * color.a * A.w;
      #endif
      vNow = (uPrevViewProj * (modelMatrix * vec4(bent, 1.0))).xyw; vBefore = (uPrevViewProj * (modelMatrix * vec4(was, 1.0))).xyw; }
  `,
  pars: /* glsl */`
  varying vec4 vTint; varying vec3 vNow, vBefore; uniform vec2 uRenderSize;
  // How far this point has moved on its own since the last picture, in drawn pixels: from where it would have been there if only the visitor had moved
  // to where it was. One number for the alpha channel, 2 or more, exact in sixteen bits; taa.js (motionOf) takes it apart again.
  float walkerMotion(){ vec2 m = (vNow.xy / max(vNow.z, 1e-3) - vBefore.xy / max(vBefore.z, 1e-3)) * 0.5 * uRenderSize, q = floor(sign(m) * sqrt(clamp(abs(m) / 32.0, 0.0, 1.0)) * 61.0 + 61.5); return unpackHalf2x16(uint(q.x + 123.0 * q.y) + 16384u).x; }
  `,
  look: /* glsl */`
    liveSelf = int(vTint.a + 0.5);
    #ifdef PEOPLE_BODY
      pOcc = mix(1.0, pOcc, 0.5); pThin *= step(1.43, vSelf.y) + step(0.13, vSelf.y) * step(vSelf.y, 0.42);      // light shines through ears only: at the head of those who walk, and of those who swim (they count from the shoulders)
      if (vKind < 1.5) diffuseColor.rgb *= mix(vec3(1.0), vTint.rgb, clamp(2.0 - 2.0 * sampledDiffuseColor.a, 0.0, 1.0));      // the colour of the bathrobe
    #endif
  `,
  last: 'gl_FragColor.a = walkerMotion();',
});
const PREC = 'precision highp float; precision highp int; precision highp sampler2D;\n';
const silhouette = bones => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, side: THREE.DoubleSide, blending: THREE.NoBlending, toneMapped: false,
  uniforms: { uBones: bones, uRow: { value: 0 }, uAt: { value: new THREE.Vector4() }, uTurn: { value: new THREE.Vector2(1, 0) }, uView: { value: null } },
  vertexShader: PREC + 'in vec3 position;\n' + BEND.replace('attribute', 'in') + `uniform int uRow; uniform vec4 uAt; uniform vec2 uTurn; uniform mat4 uView; out float vY;
    void main(){ vec3 p, n; bend(uRow, position, vec3(0.0, 1.0, 0.0), p, n); p = vec3(uTurn.x * p.x + uTurn.y * p.z, p.y, uTurn.x * p.z - uTurn.y * p.x) + uAt.xyz; vY = p.y; gl_Position = uView * vec4(p, 1.0); }`,
  fragmentShader: PREC + 'in float vY; uniform vec4 uAt; layout(location = 0) out vec4 o; void main(){ if (vY < uAt.w) discard; o = vec4(1.0); }' });      // what is under water throws no shadow into the air

// ------------------------------------------------------------------ geometry
const KIND = { person_skin: 0, person_cloth: 1, person_eye: 2, person_hair: 0 };
function shape(node, id) {                         // -> [body, loose hair] as plain numbers
  const solid = [], loose = []; node?.updateMatrixWorld(true);
  node?.traverse(o => { if (!o.isMesh) return; const g = new THREE.BufferGeometry(), src = o.geometry.attributes; g.setIndex(o.geometry.index);
    for (const [k, to] of [['position'], ['normal'], ['uv'], ['color'], ['skinIndex'], ['skinWeight']]) { const a = src[k], n = a.itemSize, f = new Float32Array(a.count * n); for (let i = 0; i < a.count; i++) for (let j = 0; j < n; j++) f[i * n + j] = a.getComponent(i, j); g.setAttribute(to || k, new THREE.BufferAttribute(f, n)); }
    const w = g.attributes.skinWeight.array; for (let i = 0; i < w.length; i += 4) { const s = w[i] + w[i + 1] + w[i + 2] + w[i + 3] || 1; for (let j = 0; j < 4; j++) w[i + j] /= s; }
    g.setAttribute('aKind', new THREE.BufferAttribute(new Float32Array(src.position.count).fill((KIND[o.material.name] ?? 0) + 4 * id), 1));
    const joints = g.attributes.skinIndex.array.slice(), weights = w; g.applyMatrix4(o.matrixWorld); g.attributes.skinIndex.array.set(joints); g.attributes.skinWeight.array.set(weights);
    (o.material.name === 'person_hair' ? loose : solid).push(g); });
  return [solid.length ? mergeGeometries(solid) : null, loose.length ? mergeGeometries(loose) : null];
}
async function load(ld, path) {
  const j = JSON.parse(new TextDecoder().decode(await ld.bytes(path))), b = Uint8Array.fromBase64 ? Uint8Array.fromBase64(j.data) : Uint8Array.from(atob(j.data), c => c.charCodeAt(0)), l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder);
  return { ...j, data: null, scene: (await l.parseAsync(b.buffer, '')).scene };
}

// ------------------------------------------------------------------ who walks where. from: metres along the route at time 0; aside: beside the middle of the route
const CAST = [
  { name: 'him', route: 'couple', from: 9, aside: 0.31, hand: 'R', with: 'her', who: [0.12, 0.45, 0.9, 0.35] },
  { name: 'her', route: 'couple', from: 9, aside: -0.31, hand: 'L', with: 'him', who: [0.20, 0.55, 0.3, 0.15] },
  { name: 'robe', route: 'robe', from: 24, who: [0.25, 0.30, 0.7, 0.05] },
  { name: 'towel', route: 'towel', from: 96, who: [0.30, 0.60, 0.2, 0.10], wet: 0.5 },
  { name: 'wader', route: 'wader', from: 44, who: [0.10, 0.40, 0.6, 0.30], wades: true, dark: true, bare: true },
  { name: 'old', route: 'old', from: 30, who: [0.15, 0.70, 0.4, 0.20] },
  { name: 'swim1', route: 'lane1', from: 13, dark: true, who: [0.18, 0.40, 0.3, 0.12] },
  { name: 'swim2', route: 'lane2', from: 31, dark: true, who: [0.22, 0.52, 0.8, 0.25] },
  { name: 'swim3', route: 'lane3', from: 57, who: [0.12, 0.35, 0.6, 0.10] },
];

class Guest {
  constructor(crowd, c, rig, i) {
    Object.assign(this, { crowd, c, i, name: c.name, route: ROUTES[c.route], seed: i * 7.3 + 2.1 }); const f = this.fig = new Figure(rig), R = this.route, path = this.path = crowd.path(c.route); this.style = rig.style;
    this.cloth = [f.skirt && new Skirt(f), f.hem && new Hem(f)].filter(Boolean); this.aside = c.aside || 0; this.cruise = R.speed; this.want = this.cruise; this.stuck = 0; this.off = { a: 0, m: 0, b: 0, s0: -1, s1: 0 }; this.old = this.off; this.half = abs(this.aside) || 0; this.act = null; this.until = -1; this.lap = 0;
    this.stops = (R.stops || []).map(([k, sec, what]) => ({ s: path.mark[k], sec, what })).sort((a, b) => a.s - b.s);
    this.on = { at: (s, o) => path.at(s, o), shift: s => this.aside + this.offset(s), height: c.wades ? (x, z, s) => crowd.wadeFloor(x, z) : null, next: c.wades ? s => crowd.stairs(this, s) : null };
    this.swims = !!R.swim; this.steps = new (this.swims ? Swim : Steps)(f, this.on, rig.style, this.seed).reset(c.from, 0); this.steps.water = crowd.layout.water_y; this.lean = this.steps.c.lean; this.goal = this.nextStop(c.from); this.circle = [0, 0, 0.30]; this.root = this.steps.root; this.look = [0, 0]; this.wet = this.swims ? 1 : c.wet || 0; this.deep = 0; this.beat = 0; this.before = null;
    this.ask = (st, t) => this.answer(st, t);
  }
  nextStop(s) { if (!this.stops.length) return null; const L = this.path.length; let best = null; for (const q of this.stops) { let d = (q.s - s) % L; if (d <= 0.3) d += L; if (!best || d < best.d) best = { d, s: s + d, sec: q.sec, what: q.what }; } return best; }
  // How far beside the middle of his way he walks at s: from a (already moving sideways by m per metre) over to b. What the feet have passed stays as it was.
  offset(s, o = s < this.off.s0 ? this.old : this.off) { const l = o.s1 - o.s0, u = clamp((s - o.s0) / l, 0, 1), v = u * u; return o.a + (o.b - o.a) * v * (3 - 2 * u) + o.m * l * u * (1 - u) * (1 - u); }
  shiftTo(b) { const st = this.steps, q = this.pair?.steps, s = max((st.next || st.now).s, q ? (q.next || q.now).s + 0.02 : 0), o = this.off; if (o.s0 < s - 0.02) this.old = o; const a = this.offset(s, this.old), m = clamp((this.offset(s + 0.05, this.old) - a) / 0.05, -0.6, 0.6); this.off = { a, m, b, s0: s, s1: s + max(1.0, 2.4 * abs(b - a)) }; }
  // Called by Steps whenever a foot lands: how fast to go on, and how far it is to the next halt.
  answer(st, t) {
    if (t < this.until) return [0, 0]; if (this.act) { this.act = null; this.goal = this.nextStop(st.sp1); }
    const room = this.goal ? this.goal.s - st.sp1 : Infinity;
    if (room < 0.05) { this.until = t + this.goal.sec; this.act = { what: this.goal.what, t }; return [0, 0]; }
    let v = this.want; if (this.c.wades) v = min(v, this.crowd.wadeSpeed(this, st.now)); return [v, room];
  }
  // Four times a second: is somebody in the way? Compares a few places beside the middle of his way and a few speeds over the next seconds and takes
  // the best: far enough from everybody, no more to the side than needed, not slower than needed, and not another plan every moment.
  decide(t, folk, eye) {
    const st = this.steps, s0 = st.sp1, now = this.offset((st.next || st.now).s), px = this.root.x, pz = this.root.z, A = [], tight = this.stuck > 5 ? 0.7 : 1, half = this.half; let want = this.cruise, to = 0;
    const add = (x, z, vx, vz, r) => A.push({ x, z, vx, vz, need: (r + 0.32) * tight + half, front: vx * sin(this.root.yaw) + vz * cos(this.root.yaw) > 0.25 ? 1.4 : 0.8, a: [], l: [] });      // r: how far he reaches to the sides
    for (const q of folk) if (q !== this && !q.swims && q.c.route !== this.c.route && !(q.pair && q.aside < 0) && hypot(q.root.x - px, q.root.z - pz) < 7.5) { const o = q.pair; o ? add((q.root.x + o.root.x) / 2, (q.root.z + o.root.z) / 2, ...q.vel, 0.62) : add(q.root.x, q.root.z, ...q.vel, 0.30); }      // two hand in hand count as one
    if (eye && eye.wet === (this.swims || this.deep > 0.5) && hypot(eye.x - px, eye.z - pz) < 6) add(eye.x, eye.z, eye.vx, eye.vz, 0.8);      // a guest keeps a polite distance from the visitor, and stays out of the picture he is looking at
    if (A.length) {
      const room = this.crowd.room[this.c.route], n = room.length, P = [0, 0, 0], step = this.swims ? 0.5 : 0.28; let least = 1e9;      // step: seconds from one look ahead to the next
      for (const k of SPEEDS) {
        const v = k * this.cruise, C = [0, this.off.b], free = [];
        for (let i = 0; i < 14; i++) { this.path.at(s0 + v * i * step, P); const S = sin(P[2]), c = cos(P[2]); free.push(room[(floor(s0 + v * i * step) % n + n) % n]); for (const o of A) { const x = o.x + o.vx * i * step - P[0], z = o.z + o.vz * i * step - P[1]; o.a[i] = x * S + z * c; o.l[i] = x * c - z * S; } }
        for (const o of A) { let m = -1; for (let i = 0; i < 14; i++) if (abs(o.a[i]) < 0.9 && (m < 0 || abs(o.a[i]) < abs(o.a[m]))) m = i; if (m >= 0) C.push(o.l[m] - o.need - 0.04, o.l[m] + o.need + 0.04); }
        for (const c of C) {
          let J = 0.5 * abs(c) + 0.8 * abs(c - now) + (abs(c - this.off.b) > 0.06 ? 0.2 : 0) + 4.5 * (1 - k); const len = max(1, 2.4 * abs(c - now));
          for (let i = 0; i < 14 && J < least; i++) { const w = now + (c - now) * smooth(v * i * step, 0, len), q = free[i]; J += 3 * max(0, w - q[0] / 10 + half - 0.03, -w - q[1] / 10 + half - 0.03); for (const o of A) if (o.a[i] > -0.45 && o.a[i] < o.front) J += 4 * max(0, o.need - abs(o.l[i] - w)) / (1 + 0.1 * i); }
          if (J < least) { least = J; want = v; to = c; }
        }
      }
    }
    if (abs(to - this.off.b) > 0.06) this.shiftTo(to); this.want = want; this.stuck = want < 0.05 && !this.act ? this.stuck + GRID : max(0, this.stuck - 2 * GRID);
  }
  get vel() { const v = this.steps.next ? this.steps.speed : 0, y = this.root.yaw; return [v * sin(y), v * cos(y)]; }
  // Where the head looks: ahead, now and then to the side, about while standing.
  glance(t) {
    const h = this.seed, n = floor(t / 5.3 + h), k = t / 5.3 + h - n, a = hash(h, n), b = hash(h + 3, n), side = (a - 0.5) * 2, w = smooth(k, 0.15, 0.32) * (1 - smooth(k, 0.55, 0.75)), still = this.steps.amount < 0.2 ? 1 : 0; let y = side * w * (18 + 26 * b) * (a > 0.35 && a < 0.65 && !still ? 0.3 : 1), x = (b - 0.6) * 9 * w;
    if (this.c.with) y += (this.aside > 0 ? -1 : 1) * 24 * smooth(sin(t * 0.21 + (this.aside > 0 ? 0 : 1.3)), 0.55, 0.85); if (this.act?.what === 'talk') y += (this.aside > 0 ? -1 : 1) * 30;
    return [y, x];
  }
  move(t, dt) {
    const f = this.fig, st = this.steps, g = this.glance(t), c = st.c, k = 1 - Math.exp(-dt * 5); this.look[0] += (g[0] - this.look[0]) * k; this.look[1] += (g[1] - this.look[1]) * k; const base = this.style?.look || [0, 2, 0]; c.look = [base[0] + this.look[0], base[1] + this.look[1], base[2] + this.look[0] * 0.06];
    if (this.c.wades) c.lean = this.lean + 6 * this.deep; st.pose(t); if (this.c.wades) this.crowd.wade(this, t, dt);
  }
}

// ------------------------------------------------------------------ all of them
export async function buildWalkers({ loader, lighting, layout, folk, water = null, fountains = null, visitor = null, hear = null, near = 15, time = 0 }) {
  const file = await load(loader, 'assets/walkers.json'), crowd = new Crowd(file, { lighting, layout, folk, water, fountains, visitor, hear, near }); crowd.start(time); return crowd;
}

class Crowd {
  constructor(file, o) {
    Object.assign(this, o); const cast = CAST.filter(c => file.rigs[c.name]), n = cast.length; this.paths = {}; this.room = Object.fromEntries(Object.entries(file.room).map(([k, v]) => [k, Array.from({ length: v.length / 2 }, (_, i) => [parseInt(v[i * 2], 16), parseInt(v[i * 2 + 1], 16)])]));
    this.data = new Float32Array(WIDTH * n * 2 * 4); this.texture = new THREE.DataTexture(this.data, WIDTH, n * 2, THREE.RGBAFormat, THREE.FloatType); this.texture.minFilter = this.texture.magFilter = THREE.NearestFilter; this.texture.needsUpdate = true;
    const bones = { value: this.texture }, own = OWN(bones); this.body = material(this.lighting, this.folk.tex, false, own); this.hair = material(this.lighting, this.folk.tex, true, own); this.sil = silhouette(bones);
    this.group = new THREE.Group(); this.group.name = 'walkers'; this.silScene = new THREE.Scene(); this.silScene.matrixWorldAutoUpdate = false; this.silCam = new THREE.Camera(); this.list = cast.map((c, i) => new Guest(this, c, file.rigs[c.name], i)); this.clock = 0; this.grid = 0; for (const g of this.list) g.pair = this.list.find(q => q.name === g.c.with) || null; this.eye = null; this.slots = Array.from({ length: LIVE }, () => ({ g: null, spot: -1, on: 0 }));
    for (const g of this.list) {
      const find = q => file.scene.children.find(x => x.name === q), [solid, loose] = shape(find(g.name), g.i), [low] = shape(find(g.name + '_lod1'), g.i), rig = file.rigs[g.name], make = (geo, mat) => { if (!geo) return null; geo.boundingSphere = g.swims ? new THREE.Sphere(new THREE.Vector3(0, -0.1, -0.1), 1.2) : new THREE.Sphere(new THREE.Vector3(0, 0.9, 0), 1.35); const m = new THREE.Mesh(geo, mat); m.name = 'walker_' + g.name; m.userData.prop = 'walker'; m.matrixAutoUpdate = false; m.castShadow = false; this.group.add(m); return m; };
      g.close = [make(solid, this.body), make(loose, this.hair)].filter(Boolean); g.far = make(low, this.body); g.shadow = new THREE.Mesh(low, this.sil); g.shadow.frustumCulled = false; g.shadow.visible = false; this.silScene.add(g.shadow);
      g.cloth3 = g.fig.skirt ? rig.tint.map(v => v * 0.62) : g.c.name === 'towel' ? [0.30, 0.035, 0.02] : [0.02, 0.02, 0.025]; const row = g.i * 2 * WIDTH + PARAM; this.data.set(g.c.who, (row + 1) * 4); this.data.set([...rig.tint, g.i], (row + 2) * 4);
    }
    if (this.fountains && this.list.some(g => g.swims)) { this.splash = new Splashes(this.lighting, this.fountains, this.layout.water_y); this.group.add(this.splash.object); }
    if (this.visitor) this.visitor.col.circle.push(...this.list.map(g => g.circle));
  }
  path(k) { return this.paths[k] ||= new Path(ROUTES[k].way); }

  // Plays everything that has happened since the page's clock stood at 0. For films and tests: start(168) at any moment puts everybody where he is
  // after 168 seconds, and from there they go on.
  start(time) { if (time < this.clock) this.rewind(); for (const g of this.list) g.steps.advance(0, g.ask); this.advance(time, null); for (const g of this.list) g.steps.pose(this.clock); for (const g of this.list) for (const c of g.cloth) { c.update(0); } this.write(); this.write(); }
  rewind() { this.grid = this.clock = 0; for (const g of this.list) { g.steps.reset(g.c.from, 0); g.off = g.old = { a: 0, m: 0, b: 0, s0: -1, s1: 0 }; Object.assign(g, { act: null, until: -1, want: g.cruise, stuck: 0, before: null, deep: 0, beat: 0, told: undefined, last: undefined, look: [0, 0], wet: g.swims ? 1 : g.c.wet || 0, goal: g.nextStop(g.c.from) }); for (const c of g.cloth) c.fresh = true; } }
  advance(t, eye) {
    while (this.grid + GRID <= t) { this.grid += GRID; for (const g of this.list) { g.steps.advance(this.grid, g.ask); this.place(g); } for (const g of this.list) g.decide(this.grid, this.list, eye); for (const g of this.list) if (g.c.with) this.together(g); }
    for (const g of this.list) g.steps.advance(t, g.ask); this.clock = t;
  }
  place(g) { const st = g.steps, u = st.next ? clamp((this.grid - st.t0) / st.tau, 0, 1) : 0, [x, z, yaw] = g.path.at(st.next ? st.pelvis(u) : st.sp1, PA), w = g.on.shift(st.sp1); g.root.x = x + cos(yaw) * w; g.root.z = z - sin(yaw) * w; g.root.yaw = yaw; }
  // Two who walk side by side: he sets the pace, she keeps level with him; whoever makes room, both do.
  together(g) { const o = g.pair; if (!o || g.aside > 0) return; g.off = o.off; g.old = o.old; g.want = o.want < 0.05 ? 0 : clamp(o.want + 0.9 * (o.steps.sp1 - g.steps.sp1), 0.6, 1.5); if (o.act && g.act) o.until = g.until = max(o.until, g.until); }

  // Once per picture, before the visitor's shadow (lighting.setVisitor). photo: nobody moves.
  update({ camera, dt = 0, photo = false }) {
    const p = camera.position, V = this.visitor; let eye = null;
    if (!photo && dt > 0) {
      if (V && p.y < 3.2) { const e = this.eye || p; eye = { wet: !!V.inWater || p.y < 0.75, x: p.x, z: p.z, vx: clamp((p.x - e.x) / dt, -2, 2), vz: clamp((p.z - e.z) / dt, -2, 2) }; } (this.eye ||= new THREE.Vector3()).copy(p);
      this.advance(this.clock + dt, eye); for (const g of this.list) { g.move(this.clock, dt); } this.hands(); for (const g of this.list) for (const c of g.cloth) c.update(dt); this.write(); this.traces(p); this.noise(p); this.moved = true; FRAME.movers = 1;
      for (const g of this.list) { g.circle[0] = g.root.x; g.circle[1] = g.root.z; }
    } else if (this.moved) { this.moved = false; this.write(); }                      // time stands still: so does everybody
    const R = this.near * 0.6 / Math.tan((camera.fov || 62) * PI / 360); this.group.updateMatrixWorld();
    for (const g of this.list) {
      const r = g.root, d = hypot(r.x - p.x, r.z - p.z), close = photo || d < (g.isNear ? R + 0.8 : R); g.isNear = close; g.away = d; const e = g.far.matrix.elements, c = cos(r.yaw), s = sin(r.yaw); e[0] = c; e[2] = -s; e[8] = s; e[10] = c; e[12] = r.x; e[13] = r.y; e[14] = r.z;
      for (const m of [...g.close, g.far]) { if (m !== g.far) m.matrix.copy(g.far.matrix); m.matrixWorld.copy(m.matrix); m.visible = (m !== g.far) === close; }
    }
    this.splash?.update(this.clock); this.bodies(); this.treads(p); this.casters(p, photo ? 0 : dt);
  }

  // Bones into their picture. The second row holds the picture before, seen from where the guest is now.
  write() {
    for (const g of this.list) {
      const f = g.fig, D = this.data, o = g.i * 2 * WIDTH * 4, q = f.q, p = f.p, R = f.rest, n = f.n, w = o + WIDTH * 4, r = g.root, b = g.before;
      if (b) { const a = b.yaw - r.yaw, sy = sin(a / 2), cy = cos(a / 2), s = sin(a), c = cos(a), dx = b.x - r.x, dz = b.z - r.z, cr = cos(r.yaw), sr = sin(r.yaw), X = cr * dx - sr * dz, Z = sr * dx + cr * dz, Y = b.y - r.y;
        for (let i = 0; i < n; i++) { const k = o + i * 8, m = w + i * 8, x = D[k], y = D[k + 1], z = D[k + 2], u = D[k + 3], tx = D[k + 4], ty = D[k + 5], tz = D[k + 6]; D[m] = cy * x + sy * z; D[m + 1] = cy * y + sy * u; D[m + 2] = cy * z - sy * x; D[m + 3] = cy * u - sy * y; D[m + 4] = c * tx + s * tz + X; D[m + 5] = ty + Y; D[m + 6] = c * tz - s * tx + Z; } }
      for (let i = 0; i < n; i++) { const k = o + i * 8, a = i * 4, e = i * 3, x = q[a], y = q[a + 1], z = q[a + 2], u = q[a + 3], vx = R[e], vy = R[e + 1], vz = R[e + 2], A = 2 * (y * vz - z * vy), B = 2 * (z * vx - x * vz), C = 2 * (x * vy - y * vx); D[k] = x; D[k + 1] = y; D[k + 2] = z; D[k + 3] = u; D[k + 4] = p[e] - (vx + u * A + y * C - z * B); D[k + 5] = p[e + 1] - (vy + u * B + z * A - x * C); D[k + 6] = p[e + 2] - (vz + u * C + x * B - y * A); }
      if (!b) D.copyWithin(w, o, o + n * 8); (g.before ||= { x: 0, y: 0, z: 0, yaw: 0 }); Object.assign(g.before, { x: r.x, y: r.y, z: r.z, yaw: r.yaw });
      const A = o + PARAM * 4; D[A] = cos(r.yaw); D[A + 1] = -sin(r.yaw); D[A + 2] = g.wet; D[A + 3] = 0.0022 * sin(this.clock * (g.act ? 1.4 : 2.0) + g.seed);
    }
    this.texture.needsUpdate = true;
  }

  // The couple holds hands: both inner arms reach for the same place between them.
  hands() {
    for (const g of this.list) {
      if (!g.pair || g.aside < 0) continue; const o = g.pair, d = hypot(o.root.x - g.root.x, o.root.z - g.root.z); if (d > 1.05) continue;
      const A = shoulder(g, g.c.hand), B = shoulder(o, o.c.hand), sw = 0.5 * (swing(g, g.c.hand) + swing(o, o.c.hand)), fx = sin(g.root.yaw), fz = cos(g.root.yaw), y = min(A[1] - g.fig.arm.R.lu - g.fig.arm.R.lf, B[1] - o.fig.arm.L.lu - o.fig.arm.L.lf) + 0.055 + 0.10 * abs(sw), M = [(A[0] + B[0]) / 2 + fx * (sw * 0.30 + 0.05), y, (A[2] + B[2]) / 2 + fz * (sw * 0.30 + 0.05)], ux = B[0] - A[0], uz = B[2] - A[2], l = hypot(ux, uz) || 1;
      for (const [q, k] of [[g, -1], [o, 1]]) { const s = q.c.hand, W = local(q, M[0] + k * ux / l * 0.022, M[1] + 0.045, M[2] + k * uz / l * 0.022); q.fig.armTo(s, W, [s === 'L' ? 0.25 : -0.25, -0.1, -1], null); }
    }
  }

  // Soft dark places under the feet of those who are near.
  treads(p) {
    const T = this.lighting.uniforms.uTread.value, near = this.list.filter(g => g.away < 22 && !g.swims && g.deep < 0.3).sort((a, b) => a.away - b.away).slice(0, floor(TREAD_N / 5)); let k = 0;
    for (const g of near) { const f = g.fig, r = g.root, c = cos(r.yaw), s = sin(r.yaw), fade = 1 - smooth(g.away, 15, 22), put = (x, y, z, reach, dark) => T[k++].set(r.x + c * x + s * z, r.z - s * x + c * z, reach, dark * fade);
      for (const [F, b] of [[f.foot.L, 21], [f.foot.R, 26]]) { const P = f.p, i = b * 3, j = i + 3, up = max(0, P[i + 1] - F[0]), tip = max(0, P[j + 1] - 0.05), h = 1 - smooth(up, 0.01, 0.16), t = 1 - smooth(tip, 0.0, 0.10); put(P[i] , 0, P[i + 2], 0.095 + 0.25 * up, 0.62 * h * h); put(P[j], 0, P[j + 2], 0.085 + 0.25 * tip, 0.60 * t * t); }
      put(f.p[0], 0, f.p[2], 0.42, 0.26); }
    this.lighting.uniforms.uTreadN.value = k;
  }

  // The guests whose shadows matter most get one of the live silhouettes: before the low floodlights always, elsewhere when the visitor is near.
  casters(eye, dt) {
    const L = this.lighting, u = L.uniforms, all = [];
    for (const g of this.list) {
      if (g.swims) continue; const r = g.root, lo = max(g.fig.p[1] - 0.95 + r.y, g.low ?? -9), hi = g.fig.p[5 * 3 + 1] + 0.22 + r.y; g.mid ||= new THREE.Vector3(); g.mid.set(r.x, (lo + hi) / 2, r.z); g.R = hypot((hi - lo) / 2, 0.42);
      L.spots.forEach((s, i) => {
        const D = _a.copy(g.mid).sub(s.cam.position), l = D.length(), cone = smooth(D.dot(u.uSpotDir.value[i]) / l + g.R / l * 0.7, u.uSpotCone.value[i].x, u.uSpotCone.value[i].y), low = s.pos[1] < 5, e = l < s.far ? u.uSpotCol.value[i].x * 10 * cone / (18 + l * l) * (low ? 3 * (1 - smooth(g.away, 38, 60)) : (0.3 + (s.fog ?? 1)) / (1 + (g.away / 7) ** 2)) : 0;
        if (e > 0.12) all.push({ g, spot: i, e }); });
    }
    all.sort((a, b) => b.e - a.e); const S = this.slots, key = q => q.g.i * 8 + q.spot, best = all.slice(0, this.near < 9 ? 2 : LIVE), ids = new Set(best.map(key)), fade = dt || 1;
    for (const s of S) if (s.g) { const has = ids.has(key(s)), still = all.find(q => key(q) === key(s)); s.on = clamp(s.on + (has ? fade / 0.3 : -fade / (still ? 0.25 : 0.12)), 0, 1); if (!has && s.on <= 0) s.g = null; }
    for (const b of best) if (!S.some(s => s.g && key(s) === key(b))) { const s = S.find(q => !q.g); if (s) { s.g = b.g; s.spot = b.spot; s.on = dt ? 0.02 : 1; } }
    L.visitor.casters = S.filter(s => s.g && s.on > 0).map(s => ({ spot: s.spot, who: s.g.i, mid: s.g.mid, R: s.g.R, on: s.on, deep: 0.30, draw: (r, view) => {
      const m = this.sil.uniforms, g = s.g; m.uRow.value = g.i * 2; m.uAt.value.set(g.root.x, g.root.y, g.root.z, this.layout.water_y); m.uTurn.value.set(cos(g.root.yaw), sin(g.root.yaw)); m.uView.value = view; for (const q of this.list) q.shadow.visible = q === g; r.render(this.silScene, this.silCam); } }));
  }

  // ---- the way into the pool and through it
  wadeFloor(x, z) {
    const L = this.layout, P = L.pools.thermal, e = poolEdge(P, x, z); if (e.d >= 0) return floorHeight(L, x, z); const k = floor(-e.d / P.step_w), y = e.kind ? (k < P.step_n ? (k + 1) * P.depth / (P.step_n + 1) : P.depth) : P.depth; return max(L.water_y - y, L.water_y - 1.27);
  }
  wadeSpeed(g, foot) { return foot.y < this.layout.water_y - 0.5 ? g.route.water : g.cruise; }
  // Between the deck and the bottom every step has its place: kerb, gutter, coping, lip, then the six treads under water. d: metres from the edge of the water
  rims(g) {
    const P = this.layout.pools.thermal, T = g.path, at = [2.13, 1.63, 1.10, 0.50, 0.16, ...Array.from({ length: P.step_n }, (_, k) => -(k + 0.5) * P.step_w)], q = [0, 0, 0], list = []; let was = null;      // each is the middle of a foot, the ankle is 7.5 cm behind it
    for (let s = 0; s < T.length; s += 0.01) { T.at(s, q); if (abs(abs(q[1]) - 14.2) > 0.9 || q[0] > 33) { was = null; continue; } const e = poolEdge(P, q[0], q[1]).d; if (was !== null) for (const d of at) { if (was > d + 0.075 && e <= d + 0.075) list.push({ s, d }); if (was < d - 0.075 && e >= d - 0.075) list.push({ s, d }); } was = e; }
    return list;
  }
  // -> [length, seconds] of the next step while he is on them, null elsewhere
  stairs(g, s) {
    const L = g.path.length, R = g.rim ||= this.rims(g), at = s - floor(s / L) * L; let best = null; for (const r of R) { let d = r.s - at; if (d < -L / 2) d += L; if (d > 0.14 && (!best || d < best)) best = d; }
    if (best === null || best > 1.7) return null; const n = max(1, Math.round(best / 0.55 - 0.12)), l = best / n, y = q => { g.path.at(q, PA); return this.wadeFloor(PA[0], PA[1]); }, up = y(s + l) - y(s), low = smooth(this.layout.water_y - y(s), 0.1, 1.0);
    return [l, clamp(0.50 + 0.10 * l / 0.55 + 1.35 * abs(up) + 0.22 * low, 0.55, 1.15)];
  }
  // Wading: the hands balance on the surface; whoever comes out of the water stays wet for a while.
  wade(g, t, dt) {
    const f = g.fig, st = g.steps, W = this.layout.water_y, deep = g.deep = smooth(W - (f.p[1] - f.rest[1]), 0.55, 1.12); g.low = W; g.wet = deep > 0.2 ? 1 : max(0, g.wet - dt / 90); if (deep < 0.01) return;
    for (const [s, k] of [['L', 1], ['R', -1]]) {
      const a = (s === 'L' ? 7 : 13) * 3, e = a + 6, h = a + 12, P = f.p, go = st.amount, sw = -st.side * k * cos(PI * st.u - 0.5) * go, idle = 1 - min(1, go * 1.5), c = sin(t * 1.7 + k), X = k * (0.43 + 0.05 * c * idle - 0.03 * sw), Y = W + 0.012 * sin(t * 2.1 + k * 2), Z = 0.17 + 0.13 * sw + 0.06 * cos(t * 1.7 + k) * idle, m = (p, q) => p + (q - p) * deep;
      const E = [P[e] - (P[a] + P[h]) / 2, P[e + 1] - (P[a + 1] + P[h + 1]) / 2, P[e + 2] - (P[a + 2] + P[h + 2]) / 2], l = 1 / (hypot(...E) || 1); f.armTo(s, [m(P[h], X), m(P[h + 1], Y), m(P[h + 2], Z)], [m(E[0] * l, k * 0.7), m(E[1] * l, -0.45), m(E[2] * l, -0.55)], null, -1, 4 * deep, 3 * deep);
    }
  }
  // What the water sees of them: rings where a hand goes in or somebody pushes through, bodies under the surface (water.setMovers).
  traces(eye) {
    const w = this.water, W = this.layout.water_y, near = [];
    for (const g of this.list) {
      if (!g.swims && g.deep < 0.05) continue; const r = g.root, d = hypot(r.x - eye.x, r.z - eye.z), was = g.beat, st = g.steps, c = cos(r.yaw), s = sin(r.yaw), push = (x, z, k, up = 0) => { const X = r.x + c * x + s * z, Z = r.z - s * x + c * z; if (d < 16) w?.addRipple?.(X, Z, k); if (up && d < 30) this.splash?.add(X, Z, this.clock, up); };
      if (g.swims) { const n = g.beat = st.k + st.u; if (d < 30 && n > was && n - was < 3) { const P = g.fig.p, on = at => floor(n - at) > floor(was - at);
        if (st.kind === 'stroke') { if (st.c.roll) { if (on(0.02)) push(P[33], P[35], 0.75, 0.9); if (on(0.52)) push(P[51], P[53], 0.75, 0.9); if (on(0.25) || on(0.75)) push(0, -0.1, 0.35); for (const a of [0.12, 0.29, 0.46, 0.62, 0.79, 0.96]) if (on(a)) push(0.08 * (a > 0.5 ? 1 : -1), -1.35, 0.4, 0.4); } else { if (on(0.58)) push(0, 0.12, 0.45); if (on(0.30)) push(0, 0.25, 0.25); if (on(0.42)) { push(P[33], P[35], 0.22); push(P[51], P[53], 0.22); } if (on(0.88)) push(0, -1.1, 0.3); } }
        else if (on(0.3) || on(0.6)) push(0, 0, st.kind === 'rest' ? 0.12 : 0.5); } }
      else { const n = g.beat = this.clock * (st.next ? 3.4 : 1.2); if (d < 16 && floor(n) > floor(was)) { const k = floor(n) % 3; push(k === 1 ? 0.33 : k === 2 ? -0.33 : 0, 0.14, st.next ? 0.32 * g.deep + 0.12 : 0.10); } }
      if (d < 45) near.push(g);
    }
    w?.setMovers?.(near.sort((a, b) => a.away - b.away).slice(0, 4).map(g => this.limbs(g)));
  }
  // The nearest ones as rounded sticks for the traced rays, which mirror them and find the soft shade at their feet (js/rt/trace.glsl.js).
  bodies() {
    const L = this.lighting, B = L.uniforms.uRtBody.value, size = (2 + 2 * STICK_N) * 4, near = this.list.filter(g => g.away < 45).sort((a, b) => a.away - b.away); let n = 0; L.walking = near.map(g => (g.ball ||= new THREE.Vector4()));
    for (const g of near) {
      const f = g.fig, { q, p } = f, r = g.root, c = cos(r.yaw), s = sin(r.yaw), at = i => [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]], mid = g.swims ? at(3) : on(at(0), at(3), 0.1), o = n * size, X = v => r.x + c * v[0] + s * v[2], Z = v => r.z - s * v[0] + c * v[2]; g.ball.set(X(mid), r.y + mid[1], Z(mid), g.swims ? 0.9 : 1.0);
      if (n >= BODY_N) continue; let m = 0; const side = i => { const a = q[i * 4], b = q[i * 4 + 1], d = q[i * 4 + 2], w = q[i * 4 + 3]; return [1 - 2 * (b * b + d * d), 2 * (a * b + w * d), 2 * (a * d - w * b)]; }, put = (a, b, k, tone) => { const i = o + 8 + m++ * 8; B[i] = X(a); B[i + 1] = r.y + a[1]; B[i + 2] = Z(a); B[i + 3] = k; B[i + 4] = X(b); B[i + 5] = r.y + b[1]; B[i + 6] = Z(b); B[i + 7] = tone; }, add = (a, b, k) => a.map((v, i) => v + b[i] * k);
      const H = at(5), up = [0, 1, 2].map(i => H[i] - p[12 + i]), robe = !!f.skirt, trunk = robe || g.c.dark ? 1 : 0; put(H, add(H, up, 1.15), 0.082, 0); const a = side(3), b = side(0), sh = add(at(3), up, 1.9);      // head, trunk (wider than deep)
      for (const k of [-1, 1]) put(add(sh, a, k * 0.075), add(at(0), b, k * 0.07), robe ? 0.13 : 0.105, trunk); for (const i of [7, 13]) { put(at(i), at(i + 2), robe ? 0.062 : 0.042, robe ? 1 : 0); put(at(i + 2), on(at(i + 2), at(i + 4), 1.35), robe ? 0.045 : 0.034, 0); }
      if (!g.swims) { if (robe) { const k = on(at(20), at(25), 0.5); put(add(at(0), [0, 1, 0], -0.08), [k[0], k[1] + 0.02, k[2]], 0.165, 1); } else for (const i of [18, 23]) put(at(i), at(i + 2), 0.072, g.c.dark ? 0 : 1); for (const i of [20, 25]) put(at(i), at(i + 1), 0.043, 0); }
      B[o] = g.ball.x; B[o + 1] = g.ball.y; B[o + 2] = g.ball.z; B[o + 3] = g.ball.w; B[o + 4] = g.cloth3[0]; B[o + 5] = g.cloth3[1]; B[o + 6] = g.cloth3[2]; B[o + 7] = m + 32 * g.i; n++;
    }
    L.uniforms.uRtBodyN.value = n;
  }
  // What the visitor hears of them: feet and strokes close by.
  noise(eye) {
    for (const g of this.list) {
      const st = g.steps, k = st.k; if (g.told === undefined) g.told = k; if (g.swims) { const n = g.beat; if (this.hear && st.kind === 'stroke' && g.away < 15) for (const [at, i, f] of st.c.roll ? [[0.02, 33, 1], [0.52, 51, 1]] : [[0.50, 9, 0.5]]) if (floor(n - at) > floor((g.last ?? n) - at)) { const c = cos(g.root.yaw), s = sin(g.root.yaw), x = g.fig.p[i], z = g.fig.p[i + 2]; this.hear('stroke', g.root.x + c * x + s * z, this.layout.water_y, g.root.z - s * x + c * z, f); } g.last = n; continue; }
      if (k === g.told) continue; g.told = k; if (!this.hear || g.away > 11 || !st.last) continue; const f = st.now, low = this.layout.water_y - f.y;
      this.hear(g.deep > 0.35 ? 'wade' : low > 0.05 ? 'dip' : g.c.bare ? 'bare' : 'slipper', f.x, f.y, f.z, clamp(0.55 + 0.35 * st.speed, 0.5, 1.15));
    }
  }
  // Trunk and limbs as rounded sticks for the water, which draws what is below its surface: from, radius, to, tone (0 skin, 1 dark cloth)
  limbs(g) {
    const f = g.fig, { q, p } = f, r = g.root, c = cos(r.yaw), s = sin(r.yaw), o = g.under ||= { x: 0, z: 0, r: 1.2, n: 0, limbs: new Float32Array(96), speed: 0, yaw: 0, kick: 0 }, L = o.limbs, st = g.steps, at = i => [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]], dark = g.c.dark ? 1 : 0; let n = 0;
    const put = (a, b, k, tone = 0) => { const i = n++ * 8; L[i] = r.x + c * a[0] + s * a[2]; L[i + 1] = r.y + a[1]; L[i + 2] = r.z - s * a[0] + c * a[2]; L[i + 3] = k; L[i + 4] = r.x + c * b[0] + s * b[2]; L[i + 5] = r.y + b[1]; L[i + 6] = r.z - s * b[0] + c * b[2]; L[i + 7] = tone; }, on = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
    put(at(3), at(0), 0.135, dark); for (const a of [7, 13]) { put(at(a), at(a + 2), 0.046); put(at(a + 2), at(a + 4), 0.036); put(at(a + 4), on(at(a + 2), at(a + 4), 1.5), 0.030); }
    if (g.swims) { const [x, y, z, w] = q, ph = st.phase, D = [-2 * (x * y - w * z), -(1 - 2 * (x * x + z * z)), -2 * (y * z + w * x)], F = [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], fold = st.c.roll ? 0 : FOLD(ph), low = 1 - st.up, lt = f.leg.L.lt, lk = f.leg.L.lk;
      for (const [i, k] of [[18, 1], [23, -1]]) { const beat = st.c.roll ? sin(PI * 6 * ph + (k > 0 ? 0 : PI)) * low : 0, a = 0.80 * fold + 0.16 * beat, b = -1.75 * fold + 0.10 * beat - 0.10, H = at(i), K = H.map((v, j) => v + lt * (D[j] * cos(a) + F[j] * sin(a) + (j ? 0 : k * 0.42 * fold))), A = K.map((v, j) => v + lk * (D[j] * cos(b) + F[j] * sin(b) + (j ? 0 : k * 0.30 * fold))); put(H, K, 0.074); put(K, A, 0.048); } }
    else for (const i of [18, 23]) { put(at(i), at(i + 2), 0.074); put(at(i + 2), at(i + 3), 0.048); }
    o.x = r.x - (g.swims ? s * 0.45 : 0); o.z = r.z - (g.swims ? c * 0.45 : 0); o.r = g.swims ? 1.3 : 0.7; o.n = n; o.speed = st.next ? st.speed : 0; o.yaw = r.yaw; o.kick = g.swims ? (st.c.roll ? 0.6 : st.phase > 0.76 && st.phase < 0.93 ? 1 : 0) * (1 - st.up) : 0; return o;
  }
}
const FOLD = curve([[0, 0], [0.54, 0], [0.66, 0.55], [0.76, 1], [0.84, 0.55], [0.93, 0], [1, 0]], true);      // breaststroke: how far the legs are drawn up
const on = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const PA = [0, 0, 0], _a = new THREE.Vector3();
const shoulder = (g, s) => { const f = g.fig, i = (s === 'L' ? 7 : 13) * 3, c = cos(g.root.yaw), n = sin(g.root.yaw), x = f.p[i], z = f.p[i + 2]; return [g.root.x + c * x + n * z, g.root.y + f.p[i + 1], g.root.z - n * x + c * z]; };
const swing = (g, s) => { const f = g.fig, a = (s === 'L' ? 9 : 15) * 3, b = (s === 'L' ? 7 : 13) * 3; return (f.p[a + 2] - f.p[b + 2]) / 0.3; };
const local = (g, x, y, z) => { const c = cos(g.root.yaw), s = sin(g.root.yaw), a = x - g.root.x, b = z - g.root.z; return [c * a - s * b, y - g.root.y, s * a + c * b]; };
