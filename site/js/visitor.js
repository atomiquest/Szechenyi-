// The visitor's own shadow. A real body (assets/visitor.json: 5200 triangles, 17 bones) takes the visitor's pose in every picture and is
// drawn, as seen from each floodlight that shines on it (two at most), into a small map of what it covers. visitorShadow() reads it.
// The map holds five copies of every silhouette, each twice as soft as the one before. The lookup takes the one that fits the penumbra:
// sharp right behind the body, soft where the shadow hangs far away in the steam.
import * as THREE from 'three';

const TILE = 512, LEVELS = 5, W = TILE * 2, H = TILE * 1.5, SOFT = 1.2;      // SOFT: blur (deviation) of a level in its own texels
const EYE = 1.655, SMOOTH = THREE.MathUtils.smoothstep, clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const f = v => (Number.isInteger(v) ? v.toFixed(1) : String(v));

export const VISITOR_GLSL = /* glsl */`
uniform sampler2D uVisMap;           // two silhouettes side by side, below them the softer copies
uniform highp mat4 uVisMat[2];       // world -> tile (0..1) before the divide; w = metres in front of the lamp
uniform vec4 uVisInfo[2];            // metres from the lamp to the middle of the body, size of the penumbra, strength, half depth of the body
uniform ivec2 uVisSpot;              // the floodlights of the two tiles, -1 = none
float visTap(vec2 s, float k, float level){
  float t = exp2(-level), e = 0.5 / (${f(TILE)} * t);
  vec2 q = vec2(k + clamp(s.x, e, 1.0 - e), clamp(s.y, e, 1.0 - e)) * t;
  if (level > 0.5) q += vec2(2.0 - 4.0 * t, 1.0);
  return textureLod(uVisMap, q * vec2(0.5, ${f(TILE / H)}), 0.0).r;
}
// Share of floodlight i that passes the visitor on its way to p. 1 = all of it.
float visitorShadow(int i, vec3 p){
  float k; vec4 n, q;
  if (i == uVisSpot.x){ k = 0.0; n = uVisInfo[0]; q = uVisMat[0] * vec4(p, 1.0); }
  else if (i == uVisSpot.y){ k = 1.0; n = uVisInfo[1]; q = uVisMat[1] * vec4(p, 1.0); }
  else return 1.0;
  float b = q.w - n.x;                                     // metres behind the middle of the body
  if (b < -n.w || q.w <= 0.01) return 1.0;
  vec2 s = q.xy / q.w;
  if (abs(s.x - 0.5) > 0.5 || abs(s.y - 0.5) > 0.5) return 1.0;
  float x = n.y * max(b, 0.0) / q.w, l = min(x < 1.0 ? x : 1.0 + log2(x), ${f(LEVELS - 1 - 0.001)}), m = floor(l);
  return 1.0 - mix(visTap(s, k, m), visTap(s, k, m + 1.0), l - m) * n.z * smoothstep(-n.w, 0.3 * n.w, b);
}
`;

const PREC = 'precision highp float; precision highp int; precision highp sampler2D;\n';
const BODY_VERT = PREC + /* glsl */`
in vec3 position; in vec4 skinIndex, skinWeight;
uniform vec4 uBone[51]; uniform vec4 uBody; uniform vec2 uTurn; uniform mat4 uView;
out float vY;
void main(){
  vec4 h = vec4(position, 1.0); vec3 v = vec3(0.0);
  for (int k = 0; k < 4; k++){ int b = int(skinIndex[k] + 0.5) * 3; v += skinWeight[k] * vec3(dot(uBone[b], h), dot(uBone[b + 1], h), dot(uBone[b + 2], h)); }
  v = vec3(uTurn.x * v.x + uTurn.y * v.z, v.y, uTurn.x * v.z - uTurn.y * v.x) + uBody.xyz; vY = v.y; gl_Position = uView * vec4(v, 1.0);
}`;
const BODY_FRAG = PREC + 'in float vY; uniform vec4 uBody; layout(location = 0) out vec4 o; void main(){ if (vY < uBody.w) discard; o = vec4(1.0); }';     // uBody.w: what is under water throws no shadow into the air
const QUAD_VERT = PREC + 'in vec3 position; out vec2 vUv; void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }';
// Gaussian over 13 texels in 7 fetches along uStep, reading only the part uFrom (corner, size) of the source.
const BLUR = (() => {
  const s = SOFT * Math.sqrt(3), g = i => Math.exp(-i * i / (2 * s * s)), pairs = [[1, 2], [3, 4], [5, 6]].map(([a, b]) => [(a * g(a) + b * g(b)) / (g(a) + g(b)), g(a) + g(b)]), sum = 1 + 2 * pairs.reduce((a, p) => a + p[1], 0);
  return PREC + /* glsl */`
in vec2 vUv; uniform sampler2D tSrc; uniform vec4 uFrom; uniform vec2 uStep; layout(location = 0) out vec4 o;
float S(float x){ vec2 e = 0.5 / vec2(textureSize(tSrc, 0)); return textureLod(tSrc, clamp(uFrom.xy + vUv * uFrom.zw + uStep * x, uFrom.xy + e, uFrom.xy + uFrom.zw - e), 0.0).r; }
void main(){ o = vec4(S(0.0) * ${f(1 / sum)}${pairs.map(([x, w]) => ` + (S(${f(x)}) + S(${f(-x)})) * ${f(w / sum)}`).join('')}); }`;
})();

export class VisitorShadow {
  // spots: Lighting.spots. radius: size of the lamp's glass in metres by floodlight id; anything else 0.12.
  constructor(renderer, spots, { waterY = -0.15, radius = { fence: 0.05, leda: 0.07, wing_r: 0.14, wing_l: 0.14, roof_r: 0.16, roof_l: 0.16 } } = {}) {
    this.renderer = renderer; this.spots = spots; this.waterY = waterY; this.radius = radius;
    const rt = (w, h) => new THREE.WebGLRenderTarget(w, h, { format: THREE.RedFormat, type: THREE.UnsignedByteType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    this.map = rt(W, H); this.temp = rt(TILE, TILE);
    this.uniforms = { uVisMap: { value: this.map.texture }, uVisMat: { value: [new THREE.Matrix4(), new THREE.Matrix4()] }, uVisInfo: { value: [new THREE.Vector4(1, 0, 0, 0.3), new THREE.Vector4(1, 0, 0, 0.3)] }, uVisSpot: { value: new THREE.Vector2(-1, -1) } };
    const mat = (v, fs, u) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: v, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false, side: THREE.DoubleSide, blending: THREE.NoBlending, toneMapped: false });
    this.bones = Array.from({ length: 51 }, () => new THREE.Vector4());
    this.bodyMat = mat(BODY_VERT, BODY_FRAG, { uBone: { value: this.bones }, uBody: { value: new THREE.Vector4() }, uTurn: { value: new THREE.Vector2(1, 0) }, uView: { value: new THREE.Matrix4() } });
    this.blurMat = mat(QUAD_VERT, BLUR, { tSrc: { value: null }, uFrom: { value: new THREE.Vector4() }, uStep: { value: new THREE.Vector2() } });
    const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.quad = new THREE.Mesh(tri, this.blurMat); this.quad.frustumCulled = false; this.passes = new THREE.Scene(); this.passes.add(this.quad);
    this.scene = new THREE.Scene(); this.cam = new THREE.Camera(); this.lamp = new THREE.PerspectiveCamera(); this.body = null;
    this.slots = [{ spot: -1, on: 0 }, { spot: -1, on: 0 }]; this.time = null; this.phase = 0; this.walk = 0; this.bodyYaw = 0; this.last = new THREE.Vector3(); this.speed = 0;
  }

  // Body from assets/visitor.json (already parsed). Its format is described in the file itself.
  setBody(d) {
    const raw = s => { const b = atob(s), a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a.buffer; };
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(raw(d.position)), 3)); g.setIndex(new THREE.BufferAttribute(new Uint16Array(raw(d.index)), 1));
    g.setAttribute('skinIndex', new THREE.BufferAttribute(new Uint8Array(raw(d.skinIndex)), 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(new Float32Array(raw(d.skinWeight)), 4));
    if (this.body) { this.scene.remove(this.body); this.body.geometry.dispose(); }
    this.body = new THREE.Mesh(g, this.bodyMat); this.body.frustumCulled = false; this.scene.add(this.body);
    const id = this.id = new Map(d.bones.map((b, i) => [b.name, i])); this.parent = d.bones.map(b => (b.parent == null ? -1 : id.get(b.parent))); this.rest = d.bones.map(b => new THREE.Vector3(b.rest[12], b.rest[13], b.rest[14]));
    this.poses = Object.fromEntries(Object.entries(d.poses).map(([k, p]) => [k, { hips: new THREE.Vector3(...p.hips), q: p.q.map(v => new THREE.Quaternion(...v)) }]));
    this.cycle = d.walkCycle.map(k => this.poses[k]); this.stride = d.strideMetres; this.q = this.rest.map(() => new THREE.Quaternion()); this.wq = this.rest.map(() => new THREE.Quaternion()); this.wp = this.rest.map(() => new THREE.Vector3());
  }

  // Joint angles for this moment: idle with breath, walk cycle by the distance covered, arms raised and waving, head turned with the view.
  pose(time, wave, pitch, turn) {
    const { q, id, poses } = this, n = this.cycle.length, c = ((this.phase % 1) + 1) % 1 * n, a = this.cycle[c | 0], b = this.cycle[((c | 0) + 1) % n], t = c - (c | 0), w = this.walk, idle = poses.idle, up = poses.armsUp, e = SMOOTH(wave, 0, 1);
    for (let i = 0; i < q.length; i++) { _q.slerpQuaternions(a.q[i], b.q[i], t); q[i].slerpQuaternions(idle.q[i], _q, w); }
    const breath = Math.sin(time * 1.5), sway = Math.sin(time * 0.62) * (1 - w), rot = (name, axis, angle) => { const i = id.get(name); if (i !== undefined) q[i].premultiply(_r.setFromAxisAngle(axis, angle)); };
    for (const side of ['Left', 'Right']) {
      const s = this.rest[id.get('upperArm' + side)].x > 0 ? 1 : -1;                       // +1: the arm on the +x side
      for (const part of ['upperArm', 'forearm', 'hand']) { const i = id.get(part + side); if (i !== undefined) q[i].slerp(up.q[i], e); }
      rot('upperArm' + side, Z, s * breath * 0.012 * (1 - e) + Math.sin(time * 4.7) * 0.17 * e); rot('forearm' + side, Z, Math.sin(time * 4.7 - 0.7) * 0.30 * e);
    }
    rot('chest', X, breath * 0.010 + pitch * 0.10); rot('spine', Z, sway * 0.018); rot('chest', Y, turn * 0.22);
    rot('neck', Y, turn * 0.33); rot('head', Y, turn * 0.45); rot('neck', X, pitch * 0.30); rot('head', X, pitch * 0.50);
    const hips = _h.lerpVectors(a.hips, b.hips, t).lerpVectors(idle.hips, _v.copy(_h), w); hips.x += sway * 0.014; hips.y += breath * 0.001;
    for (let i = 0; i < q.length; i++) {
      const p = this.parent[i];
      if (p < 0) { this.wq[i].copy(q[i]); this.wp[i].copy(this.rest[i]).add(hips); }
      else { this.wp[i].copy(this.rest[i]).sub(this.rest[p]).applyQuaternion(this.wq[p]).add(this.wp[p]); this.wq[i].multiplyQuaternions(this.wq[p], q[i]); }
      const m = _m.makeRotationFromQuaternion(this.wq[i]).elements, r = this.rest[i], P = this.wp[i];
      for (let k = 0; k < 3; k++) this.bones[i * 3 + k].set(m[k], m[4 + k], m[8 + k], P.getComponent(k) - m[k] * r.x - m[4 + k] * r.y - m[8 + k] * r.z);
    }
  }

  // Once per picture, before anything reads the map. eye: camera position. yaw, pitch: view. wave: 0..1 raised arms. floorY: ground or bottom of the pool.
  update(eye, yaw, { wave = 0, time = 0, floorY = 0, pitch = 0, visible = true } = {}) {
    const u = this.uniforms;
    if (!visible || !this.body) { u.uVisSpot.value.set(-1, -1); for (const s of this.slots) { s.spot = -1; s.on = 0; } this.time = null; return; }
    const jump = this.time === null || this.last.distanceToSquared(eye) > 4, dt = jump ? 0 : clamp(time - this.time, 0, 0.1), wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
    if (jump) { this.bodyYaw = yaw; this.speed = 0; this.walk = 0; }
    if (dt > 0) {
      const dx = eye.x - this.last.x, dz = eye.z - this.last.z, v = Math.hypot(dx, dz) / dt, back = -(dx * Math.sin(yaw) + dz * Math.cos(yaw)) < -0.3 * v * dt ? -1 : 1;      // walking backwards runs the cycle backwards
      this.speed += (Math.min(v, 4) - this.speed) * (1 - Math.exp(-dt * 10)); this.walk += (SMOOTH(this.speed, 0.08, 0.9) - this.walk) * (1 - Math.exp(-dt * 9)); this.phase += back * this.speed * dt / this.stride;
      let d = wrap(yaw - this.bodyYaw); d *= Math.exp(-dt * lerp(1.2, 7, this.walk)); this.bodyYaw = yaw - clamp(d, -0.75, 0.75);       // the head turns first, the body follows
    }
    this.time = time; this.last.copy(eye);
    this.pose(time, wave, clamp(pitch, -0.9, 0.9), wrap(yaw - this.bodyYaw));
    const by = this.bodyYaw, feet = eye.y - floorY > EYE + 0.1 ? eye.y - EYE : floorY, x = eye.x + Math.sin(yaw) * 0.10, z = eye.z + Math.cos(yaw) * 0.10;      // the eyes sit in front of the body's axis
    this.bodyMat.uniforms.uBody.value.set(x, feet, z, this.waterY); this.bodyMat.uniforms.uTurn.value.set(Math.cos(by), Math.sin(by));
    const lo = Math.max(feet, this.waterY), hi = feet + lerp(1.80, 2.30, wave), mid = _c.set(x, (lo + hi) / 2, z), R = Math.hypot((hi - lo) / 2, lerp(0.36, 0.62, wave) + 2.0 * wave * (1 - wave) + 0.22 * this.walk);

    // the two floodlights that light him best; a change fades, so nothing pops
    const best = this.spots.map((s, i) => {
      const d = _v.copy(mid).sub(s.cam.position), l = d.length(), cone = SMOOTH(d.dot(s.cam.getWorldDirection(_w)) / l + R / l * 0.7, Math.cos(THREE.MathUtils.degToRad(s.half)), Math.cos(THREE.MathUtils.degToRad(s.half * 0.55)));
      return { i, e: l < s.far ? s.power * s.on * s.gain * (0.25 + (s.fog ?? 1)) * cone / (18 + l * l) : 0 };
    }).filter(s => s.e > 0.2).sort((a, b) => b.e - a.e).slice(0, 2).map(s => s.i);
    for (const s of this.slots) if (s.spot >= 0) { const keep = best.includes(s.spot); s.on = jump ? (keep ? 1 : 0) : clamp(s.on + (keep ? dt / 0.25 : -dt / 0.2), 0, 1); if (!keep && s.on <= 0) s.spot = -1; }
    for (const i of best) if (!this.slots.some(s => s.spot === i)) { const s = this.slots.find(q => q.spot < 0); if (s) { s.spot = i; s.on = jump ? 1 : 0.01; } }
    u.uVisSpot.value.set(this.slots[0].spot, this.slots[1].spot);
    if (this.slots.every(s => s.spot < 0)) return;

    const r = this.renderer, before = r.getRenderTarget(), auto = r.autoClear, alpha = r.getClearAlpha(), M = this.map, C = this.lamp; r.getClearColor(_col); r.autoClear = false;
    M.viewport.set(0, 0, W, H); r.setClearColor(0, 0); r.setRenderTarget(M); r.clear(true, false, false); r.setClearColor(_col, alpha);
    this.slots.forEach((s, k) => {
      if (s.spot < 0) return;
      const L = this.spots[s.spot].cam.position, a = Math.max(L.distanceTo(mid), 0.05), half = Math.min(Math.asin(Math.min(R / a, 0.97)) * 1.12 + 0.01, 1.35), steep = Math.abs(L.y - mid.y) > a * 0.98;
      C.fov = THREE.MathUtils.radToDeg(half * 2); C.aspect = 1; C.near = Math.min(0.05, a * 0.2); C.far = a + 60; C.position.copy(L); C.up.set(0, steep ? 0 : 1, steep ? 1 : 0); C.lookAt(mid); C.updateMatrixWorld(); C.updateProjectionMatrix();
      const V = this.bodyMat.uniforms.uView.value.multiplyMatrices(C.projectionMatrix, C.matrixWorldInverse);
      M.viewport.set(k * TILE, 0, TILE, TILE); r.setRenderTarget(M); r.render(this.scene, this.cam);
      u.uVisMat.value[k].multiplyMatrices(HALF, V);
      const texels = TILE / (2 * a * Math.tan(half));                                                // per metre at the body
      u.uVisInfo.value[k].set(a, 0.5 * (this.radius[this.spots[s.spot].id] ?? 0.12) * texels / (2 * SOFT), s.on, Math.min(0.32, a * 0.4));       // the deviation of a disc is half its radius; level 1 is 2 x SOFT texels soft
    });
    const B = this.blurMat.uniforms, blit = (src, x0, y0, w, h, sx, sy, target, X0, Y0, ww, hh) => {
      B.tSrc.value = src.texture; B.uFrom.value.set(x0 / src.width, y0 / src.height, w / src.width, h / src.height); B.uStep.value.set(sx / src.width, sy / src.height); target.viewport.set(X0, Y0, ww, hh); r.setRenderTarget(target); r.render(this.passes, this.cam);
    };
    for (let l = 1; l < LEVELS; l++) {                                                                 // both tiles at once: across into the spare target, down back into the map
      const w = W >> l, h = TILE >> l, px = l === 1 ? 0 : W - (W >> (l - 2)), py = l === 1 ? 0 : TILE;
      blit(M, px, py, w * 2, h * 2, 1, 0, this.temp, 0, 0, w, h * 2); blit(this.temp, 0, 0, w, h * 2, 0, 1, M, W - (W >> (l - 1)), TILE, w, h);
    }
    M.viewport.set(0, 0, W, H); r.setRenderTarget(before); r.autoClear = auto;
  }

  dispose() { this.map.dispose(); this.temp.dispose(); this.bodyMat.dispose(); this.blurMat.dispose(); this.quad.geometry.dispose(); this.body?.geometry.dispose(); }
}
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1), _v = new THREE.Vector3(), _w = new THREE.Vector3(), _c = new THREE.Vector3(), _h = new THREE.Vector3(), _q = new THREE.Quaternion(), _r = new THREE.Quaternion(), _m = new THREE.Matrix4(), _col = new THREE.Color();
const HALF = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
