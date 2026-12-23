// Small splashes where a swimmer's hands and feet strike the water: a crown and a few drops each. They borrow the tiles that the fountains draw
// at the start (fountains.js). One draw call, and only while something flies.
import * as THREE from 'three';
import { LIGHT_GLSL, SPOT_N } from './lighting.js';
export const HITS = 12;                                    // splashes in the air at the same time
const DROPS = 7, CARDS = 2 + DROPS, LIFE = 0.62;
const VERT = /* glsl */`precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D; precision highp sampler2DShadow;
uniform mat4 viewMatrix, projectionMatrix; uniform vec3 cameraPosition; uniform float uTime, uWater; uniform vec4 uHits[${HITS}];      // x, z, when, how hard
${LIGHT_GLSL}
vec3 h3(vec2 p){ vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
in vec3 position; in vec2 aId; out vec4 vQ; out vec3 vC; out vec2 vA;
void main(){
  vec4 H = uHits[int(aId.x + 0.5)]; float t = uTime - H.z, k = sqrt(max(H.w, 0.0)); vQ = vec4(0.0); vC = vec3(0.0); vA = vec2(0.0); gl_Position = vec4(2.0, 2.0, 2.0, 1.0); if (t < 0.0 || t > ${LIFE} || H.w <= 0.0) return;
  vec3 r = h3(vec2(aId.x * 7.0 + aId.y, floor(H.z * 60.0))), q = h3(vec2(aId.y + 0.5, floor(H.z * 60.0) + 3.0)), c = vec3(H.x, uWater, H.y); vec3 V = cameraPosition - c; float D = length(V); V /= D; vec3 S = normalize(vec3(V.z, 0.0, -V.x)), U = normalize(mix(vec3(0.0, 1.0, 0.0), cross(V, S), 0.3));
  vec3 d, p = c + vec3(0.0, 0.10, 0.0), amb = lampLight(p, d); amb *= 0.0796 * (1.0 - 0.55 * dot(d, V)); vec3 key = vec3(0.0), thru = vec3(0.0);
  for (int i = 0; i < ${SPOT_N}; i++){ vec3 L; float ds, at = spotAtten(i, p, L, ds); if (at < 1e-5) continue; float s = spotShadow(i, p, 0.00004), g = 1.4225 + 1.3 * dot(L, V); vec3 E = uSpotCol[i] * (at * s); key += E; thru += E * (0.0460 / (g * sqrt(g))); }
  vC = amb * 1.3 + key * 0.10 + thru * 0.9;
  if (aId.y < 1.5){                                        // the crown: eight pictures of it one after the other
    float a = t / (0.30 + 0.12 * k), w = (0.13 + 0.09 * r.x) * k * (0.8 + 0.5 * a), h = w * mix(1.0, 1.5, r.y); if (a > 1.0) return; c.xz += (q.xy - 0.5) * 0.10 * k * aId.y;
    float fr = a * 8.0 - 0.5, row = floor(q.z * 3.999); vec2 e = clamp(vec2(position.x * 0.5 + 0.5, position.y), 0.01, 0.99); if (r.z > 0.5) e.x = 1.0 - e.x;
    vQ = vec4((clamp(floor(fr), 0.0, 7.0) + e.x) / 8.0, (row + e.y) / 4.0, (clamp(floor(fr) + 1.0, 0.0, 7.0) + e.x) / 8.0, clamp(fr - floor(fr), 0.0, 1.0)); vA = vec2(0.75 * (1.0 - smoothstep(0.75, 1.0, a)), 0.0);
    c += S * (position.x * w) + V * 0.02 + U * ((position.y - 0.12) * h);
  } else {                                                 // drops, each on its own flight
    float a = 6.2832 * r.x, up = mix(0.9, 2.1, q.x) * k, y; vec3 v = vec3(cos(a) * (0.25 + 0.6 * r.y), up, sin(a) * (0.25 + 0.6 * r.y)); c += v * t - vec3(0.0, 4.905 * t * t, 0.0) + vec3(0.0, 0.01, 0.0); y = c.y - uWater; if (y < 0.0) return;
    float w = mix(0.022, 0.050, q.y * q.y) * (0.6 + 0.4 * k); vec2 e = position.xy * vec2(1.0, 1.0); vQ.xy = (floor(vec2(fract(r.z * 7.0), r.z) * 3.999) + 0.5 + 0.5 * vec2(e.x, e.y * 2.0 - 1.0)) * 0.25; vA = vec2(0.8, 1.0); c += S * (position.x * w) + cross(V, S) * ((position.y * 2.0 - 1.0) * w);
  }
  gl_Position = projectionMatrix * viewMatrix * vec4(c, 1.0);
}`;
const FRAG = /* glsl */`precision highp float; precision highp sampler2D; in vec4 vQ; in vec3 vC; in vec2 vA; out vec4 o; uniform sampler2D uCrown, uDrops;
void main(){ vec2 a = textureLod(uCrown, vQ.xy, 0.0).xy, b = textureLod(uCrown, vec2(vQ.z, vQ.y), 0.0).xy, c = vA.y > 0.5 ? textureLod(uDrops, vQ.xy, 0.0).xy : mix(a, b, vQ.w); float k = c.x * vA.x; if (k < 0.004) discard; o = vec4(vC * (0.55 + 0.6 * c.y) * k, k); }`;

export class Splashes {
  constructor(lighting, fountains, waterY) {
    this.hits = Array.from({ length: HITS }, () => new THREE.Vector4(0, 0, -9, 0)); this.n = 0; this.last = -9;
    const P = [], Q = [], I = []; for (let s = 0; s < HITS; s++) for (let c = 0; c < CARDS; c++) { const b = P.length / 3; for (const [x, y] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { P.push(x, y, 0); Q.push(s, c); } I.push(b, b + 1, b + 2, b, b + 2, b + 3); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aId', new THREE.Float32BufferAttribute(Q, 2)); g.setIndex(I);
    const u = fountains.uniforms, m = new THREE.RawShaderMaterial({ name: 'swim_splash', glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, uniforms: { ...lighting.uniforms, uTime: { value: 0 }, uWater: { value: waterY }, uHits: { value: this.hits }, uCrown: u.uCrown, uDrops: u.uDrops }, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
      blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquationAlpha: THREE.ReverseSubtractEquation, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor });      // the alpha tells the upscaler that something flies here, as with the fountains
    this.object = new THREE.Mesh(g, m); this.object.name = 'swim_splash'; this.object.frustumCulled = false; this.object.renderOrder = 6.5; this.object.userData.mirrorFar = 0; this.object.matrixAutoUpdate = false;
  }
  add(x, z, time, strength) { this.hits[this.n++ % HITS].set(x, z, time, strength); this.last = time; }
  update(time) { this.object.material.uniforms.uTime.value = time; this.object.visible = time - this.last < LIFE; }
}
