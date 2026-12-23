// The pools mirror the traced courtyard instead of the flat mirror image: whatever stands in or beside the water is reflected right
// down to the water line, at the right distance, and nothing outside the picture is missing.
//
//   waterRays(water, rtScene)    gives every water material a ray-traced twin, m.userData.rays. live.js puts it in for the forward pass.
//                                The original stays as it is; call again after water.setQuality().
//
// water.js looks at its surroundings in one place: waterReflection() asks mirrorSmear() for the flat mirror image. In the twin
// mirrorRays() answers instead; everything around it (steam, lamps by lampGlitter()) stays. Lamps are clamped to what the mirror image
// would have shown, because lampGlitter() adds them. Direct3D allows 16 texture units: the rays need seven more than the water, one falls away.
import * as THREE from 'three';
import { TRACE_GLSL, RT_MAT } from './trace.glsl.js';
import { FRAME_UNIFORMS } from '../frame.js';

const HEAD = 'vec3 waterReflection(', CALL = 'mirrorSmear(';
const RAYS = /* glsl */`
uniform float uFrame; uniform int uWaterRays;
// Lane ropes are not part of the traced scene, because they move: four cylinders along x. Colours and wandering as in LaneRopes.
#ifdef POOL_RECT
#ifndef ROPE_DZ      // water.js says where the ropes are
#define ROPE_DZ 3.6
#define ROPE_Z0 -5.4
#endif
void waterRopes(vec3 p, vec3 d, inout RtHit h, inout bool hit){
  float a = max(dot(d.yz, d.yz), 1e-6);                  // (a ray along the ropes meets none: q stays below zero)
  for (int k = 0; k < 4; k++){
    float z = float(k) * ROPE_DZ + ROPE_Z0, x0 = p.x + d.x / max(abs(d.z), 0.2) * abs(z - p.z);
    vec2 o = vec2(p.y - WY - 0.006, p.z - z - ROPE_WANDER(clamp(x0, -24.6, 24.6), z)); float b = dot(o, d.yz), c = dot(o, o) - 0.0035, q = b * b - a * c;
    if (q <= 0.0 || c <= 0.0) continue;
    float t = (-b - sqrt(q)) / a, x = p.x + d.x * t; if (t <= 0.0 || t >= h.t || abs(x) > 24.6) continue;
    float m = mod(floor((x + 24.6) / 1.2) + float(k), 3.0);
    hit = true; h.t = t; h.n = normalize(vec3(0.0, o + d.yz * t)); h.albedo = (m < 0.5 ? vec3(0.88, 0.85, 0.77) : m < 1.5 ? vec3(0.005, 0.15, 0.056) : vec3(0.54, 0.010, 0.019)) * 0.74; h.emit = vec3(0.0); h.mat = ${RT_MAT.other};
    h.irr = rtAmbient(p + d * t + h.n * 0.25, h.n);
  }
}
#endif
// Light that reaches p over the waves inside this pixel, in place of mirrorSmear() (same arguments; dist is not needed). A pixel far away holds many waves: a few rays share their slopes out among them,
// evenly along the line of sight, where a slope moves the reflection most. Every picture takes other slopes (temporal antialiasing).
vec3 mirrorRays(vec3 p, vec3 n, float rough, float dist, float top){
  vec3 I = normalize(p - cameraPosition), h = vec3(I.x, 0.0, I.z), sum = vec3(0.0); h /= max(length(h), 1e-3); vec3 side = vec3(-h.z, 0.0, h.x);
  float w = 0.0, a = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))) + uFrame * 0.61803399), b = fract(52.9829189 * fract(dot(gl_FragCoord.yx + 37.0, vec2(0.06711056, 0.00583715))) + uFrame * 0.75487767);
  int count = rough < 0.012 ? 1 : rough < 0.030 ? min(2, uWaterRays) : uWaterRays; vec3 o = p + vec3(0.0, 0.004, 0.0);
  for (int i = 0; i < 3; i++){                            // a fixed number of turns (Direct3D), at most three rays
    if (i >= count) break;
    float u = clamp((float(i) + a) / float(count), 0.03, 0.97), v = clamp(fract(b + float(i) * 0.618034), 0.03, 0.97);
    vec2 g = 0.5513 * log(vec2(u, v) / (1.0 - vec2(u, v))) * rough;                            // close to a normal distribution
    vec3 m = normalize(n + h * g.x + side * g.y), d = reflect(I, m); float k = max(-dot(I, m), 0.0) + 0.003;      // facets turned away are seen less
    d = normalize(vec3(d.x, abs(d.y) + 0.004, d.z)); rtCone = 0.002 + 2.0 * rough;
    RtHit q; bool hit = rtHit(o, d, 260.0, q);
    #ifdef POOL_RECT
      waterRopes(o, d, q, hit);
    #endif
    vec3 c = rtShade(q, o + d * q.t, d), s = rtSky(d); sum += k * (hit ? min(c, vec3(top)) : s); w += k;
  }
  return sum / w;
}
`;

export function waterRays(water, rtScene, { rays = 3 } = {}) {
  rays = Math.min(rays, 3);
  for (const m of water.materials) {
    const f = m.fragmentShader, at = f.indexOf(HEAD), end = f.indexOf('\n}', at) + 2, body = f.slice(at, end), key = f.length + JSON.stringify(m.defines) + rays;            // the function ends at the first brace in column one
    if (at < 0 || end < 2 || !body.includes(CALL)) { console.warn('ray tracing: waterReflection() of water.js has changed'); return false; }
    if (m.userData.rays && m.userData.raysKey === key) continue; m.userData.rays?.dispose();
    const t = new THREE.ShaderMaterial({ name: m.name + '_rays', vertexShader: m.vertexShader, fragmentShader: f.slice(0, at) + TRACE_GLSL + RAYS + body.replace(CALL, 'mirrorRays(') + f.slice(end), defines: { ...m.defines, BATH_RT: 1, RT_LEAN: 1 },
      uniforms: { ...m.uniforms, ...rtScene.uniforms, uFrame: FRAME_UNIFORMS.uFrame, uWaterRays: { value: rays } }, side: m.side, transparent: m.transparent, depthWrite: m.depthWrite, blending: m.blending });
    m.userData.rays = t; m.userData.raysKey = key;
  }
  return true;
}
