// The guests of the bath. All figures share one texture atlas (colour, relief, surface), so a figure costs two draw calls near
// the visitor (body, loose locks of hair) and one far away. Breathing, bobbing and slow head turns happen in the vertex shader.
// Made by build/people/pack.sh and crowd_pack.sh. Copies of a figure differ in complexion, hair and swimwear, and some of them stand the other
// way round (left and right exchanged): their place in the list says so, and their matrix mirrors them. That costs no download, no draw
// call and no triangle. A mirrored copy shows the graphics card its faces from behind, so the skin is drawn on both sides and the shaders
// turn the normals of such a copy round (pWay, vTurn.z).
//
// people_orm: r = occlusion, g = roughness, b = 0 hair and eyes, 0.1 cloth, 0.25 thick flesh ... 1 thin parts that light shines
// through (ears, nostrils, fingers). Alpha of people_a: 1 = body, 0.5 = cloth.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { patchMaterial, SHADOW_LAYER, SPOT_N } from './lighting.js';

const time = { value: 0 };

// ------------------------------------------------------------------ shaders
const VERT_PARS = /* glsl */`
  attribute float aKind; attribute vec2 uv1; varying float vKind; varying vec4 vWho; varying vec3 vSelf; varying vec3 vTurn; uniform float uPeopleTime;
`;
// uv1 holds the lever arm of the head turn (0.5 = none), the alpha of the vertex colour how much the chest moves with the breath.
// 1 for a copy as it was made, -1 for a mirrored one. three.js turns the normal of a face seen from behind; a mirrored copy is all 'behind'.
const VERT_WAY = /* glsl */`
  float pWay = sign(dot(cross(instanceMatrix[0].xyz, instanceMatrix[1].xyz), instanceMatrix[2].xyz)); objectNormal *= pWay;
`;
const VERT_MOVE = /* glsl */`
  { vec2 at = instanceMatrix[3].xz; float ph = fract(sin(dot(at, vec2(12.9898, 78.233))) * 43758.5453) * 6.2832, t = uPeopleTime;
    vWho = fract(vec4(ph * 1.7, ph * 3.1, ph * 5.3, ph * 7.7)); vKind = aKind; vSelf = position;
    float afloat = step(instanceMatrix[3].y, -0.02); vTurn = vec3(normalize(instanceMatrix[0].xz) * pWay, afloat + 2.0 * step(pWay, 0.0));      // z: 1 = stands in the water, + 2 = mirrored
    float a = 0.055 * (sin(t * 0.31 + ph) + 0.6 * sin(t * 0.53 + ph * 2.3)); vec2 q = (uv1 - 0.5) * 0.5;
    transformed.x += sin(a) * q.x + (cos(a) - 1.0) * q.y; transformed.z += (cos(a) - 1.0) * q.x - sin(a) * q.y;
    float breath = sin(t * 1.35 + ph * 1.9);
    #ifdef PEOPLE_BODY
      transformed += objectNormal * color.a * 0.0022 * breath * pWay;
    #endif
    transformed.y += afloat * (0.0035 * sin(t * 0.8 + ph) + 0.0012 * breath); }
`;
const FRAG_PARS = /* glsl */`
  varying float vKind; varying vec4 vWho; varying vec3 vSelf, vTurn; uniform sampler2D uDrops;
  float pSkin = 0.0, pThin = 0.0, pOcc = 1.0; vec3 pFlat = vec3(0.0, 0.0, 1.0);
  // Diffuse light on skin: it seeps sideways under the surface, red farthest, so relief looks softer in red light and the edge of
  // the shadow glows. Small hollows lose light from large lamps too.
  vec3 peopleDiffuse(vec3 n, vec3 l){
    float a = dot(pFlat, l), b = dot(n, l);
    vec3 w = pSkin * vec3(0.36, 0.14, 0.09), d = mix(vec3(b), vec3(a), pSkin * vec3(0.72, 0.42, 0.30));
    d = clamp((d + w) / (1.0 + w), 0.0, 1.0); d *= mix(vec3(1.0), sqrt(d), w * 0.8);
    return d * mix(1.0, clamp(b * 0.7 + pOcc * 1.35 - 0.15, 0.0, 1.0), 0.75);
  }
  // A mirrored copy: three.js took its faces for the back of a sheet and turned the relief of the normal map round with them. Turn it back.
  float peopleMirror(inout vec3 n, vec3 flat_){ float m = step(1.5, vTurn.z); if (m > 0.5) n = reflect(-n, flat_); return m; }
  vec3 hairTone(){ return mix(vec3(0.72, 0.70, 0.68), vec3(1.75, 1.45, 1.20), vWho.w * vWho.w); }                 // copies of a figure differ in the colour of their hair
`;
const BODY_LOOK = /* glsl */`
  float pMirror = peopleMirror(normal, nonPerturbedNormal);
  { vec4 s = texelRoughness; pOcc = s.r; pSkin = smoothstep(0.17, 0.24, s.b); float cloth = clamp(2.0 - 2.0 * sampledDiffuseColor.a, 0.0, 1.0); pThin = max(s.b - 0.27, 0.0) * 1.37; pFlat = nonPerturbedNormal;
    vec3 tone = mix(hairTone(), (0.90 + 0.18 * vWho.x) * mix(vec3(1.0, 0.95, 0.90), vec3(1.0, 1.02, 1.05), vWho.y), pSkin);
    if (vKind < 1.5) diffuseColor.rgb *= mix(tone, vec3(1.0), cloth);                      // copies of a figure differ in complexion and hair
    vec3 c = diffuseColor.rgb; float sat = clamp((max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) * 8.0, 0.0, 1.0);
    vec3 other = vWho.z < 0.5 ? c.brg : c.gbr; other *= min(pow((dot(c, vec3(0.2126, 0.7152, 0.0722)) + 0.01) / (dot(other, vec3(0.2126, 0.7152, 0.0722)) + 0.01), 0.6), 1.2);      // about as bright as before: red must not turn neon green
    diffuseColor.rgb = mix(c, other, step(0.34, vWho.x) * 0.85 * sat * cloth); }                   // and in the colour of what they wear
  // drops of water on the skin of bathers, laid on along the main axis of the surface
  { vec3 dx = dFdx(vSelf), dy = dFdy(vSelf), w = abs(cross(dx, dy)); float close = (1.0 - smoothstep(3.0, 6.5, vViewPosition.z)) * step(0.5, pSkin) * (vTurn.z - 2.0 * pMirror);
    if (close > 0.01 && vKind < 0.5){
      bool side = w.x > w.y && w.x > w.z, top = !side && w.y > w.z; const float K = 11.1;
      vec2 q = side ? vSelf.zy : top ? vSelf.xz : vSelf.xy, qx = side ? dx.zy : top ? dx.xz : dx.xy, qy = side ? dy.zy : top ? dy.xz : dy.xy;
      vec3 t = textureGrad(uDrops, vec2(q.x, -q.y) * K + vWho.xy, vec2(qx.x, -qx.y) * K, vec2(qy.x, -qy.y) * K).rgb; vec2 b = t.xy * 2.0 - 1.0; b.y = -b.y;
      float patches = smoothstep(-0.25, 0.45, sin(vSelf.x * 23.0 + vWho.z * 6.0 + 2.0 * sin(vSelf.y * 17.0)) * sin(vSelf.y * 29.0 + 1.7 * sin(vSelf.z * 21.0 + vWho.w * 6.0))), k = t.z * close * patches * (1.0 - 0.78 * smoothstep(0.13, 0.20, vSelf.y));      // few on faces, where they would look like blemishes
      vec3 o = side ? vec3(0.0, b.y, b.x) : top ? vec3(b.x, 0.0, b.y) : vec3(b, 0.0); o.x *= 1.0 - 2.0 * pMirror;
      vec3 g = vec3(o.x * vTurn.x - o.z * vTurn.y, o.y, o.x * vTurn.y + o.z * vTurn.x);
      normal = normalize(normal + (viewMatrix * vec4(g, 0.0)).xyz * k * 1.3); roughnessFactor = mix(roughnessFactor, 0.07, k * 0.9); diffuseColor.rgb *= 1.0 - 0.10 * k; } }
`;
const THROUGH = /* glsl */`
  if (vKind > 2.5) outgoingLight = vColor.rgb * 1.5;                 // the picture on a phone
  if (pThin > 0.05){ vec3 gN = normalize(vBathN) * (1.0 - 2.0 * step(1.5, vTurn.z));                    // light from behind through ears, nostrils and fingers
    for (int i = 0; i < ${SPOT_N}; i++){ vec3 L; float ds; float at = spotAtten(i, vBathPos, L, ds); if (at <= 1e-5) continue;
      float b = clamp(0.25 - dot(gN, L), 0.0, 1.0); if (b <= 0.0) continue;
      outgoingLight += diffuseColor.rgb * vec3(1.0, 0.27, 0.12) * uSpotCol[i] * (at * b * pThin * 0.22 * spotShadow(i, vBathPos + L * 0.10, 0.00002)); } }
`;

// own: another vertex program for the same skin, used by the guests that walk (walkers.js): { name, vertexPars, bend (replaces the
// small movements, before the normal is used), look (GLSL after the material), uniforms, last (end of the fragment shader), occlusion }
export function material(lighting, tex, hair, own = null) {
  const m = new THREE.MeshStandardMaterial(hair
    ? { map: tex.locks, normalMap: tex.locksN, vertexColors: true, roughness: 0.34, metalness: 0, side: THREE.DoubleSide, alphaTest: 0.42 }
    : { map: tex.a, normalMap: tex.n, roughnessMap: tex.s, aoMap: tex.s, vertexColors: true, roughness: 1, metalness: 0, side: own ? THREE.FrontSide : THREE.DoubleSide });
  m.normalScale.set(1, 1); m.name = own ? own.name + (hair ? 'hair' : 'skin') : hair ? 'prop:person_hair' : 'prop:person_skin'; if (!hair) m.defines.PEOPLE_BODY = ''; if (own?.occlusion) m.aoMapIntensity = own.occlusion;
  patchMaterial(m, lighting, { key: m.name, uniforms: { uPeopleTime: time, uDrops: { value: tex.drops }, ...own?.uniforms }, vertexPars: own ? own.vertexPars : VERT_PARS, extraPars: FRAG_PARS + (own?.pars || ''), afterNormal: (hair ? 'peopleMirror(normal, nonPerturbedNormal); diffuseColor.rgb *= hairTone(); pFlat = nonPerturbedNormal;' : BODY_LOOK) + (own?.look || ''), afterLights: hair ? '' : THROUGH });
  const base = m.onBeforeCompile, key = m.customProgramCacheKey;
  m.onBeforeCompile = (sh, r) => { base(sh, r);
    if (own) { sh.vertexShader = sh.vertexShader.replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + own.bend).replace('#include <begin_vertex>', 'vec3 transformed = bent;'); sh.fragmentShader = sh.fragmentShader.replace(/}\s*$/, own.last + '\n}'); }
    else sh.vertexShader = sh.vertexShader.replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + VERT_WAY).replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VERT_MOVE);
    sh.fragmentShader = sh.fragmentShader.replace('#include <lights_physical_pars_fragment>', THREE.ShaderChunk.lights_physical_pars_fragment.replace(
      'reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );', 'reflectedLight.directDiffuse += peopleDiffuse( geometryNormal, directLight.direction ) * directLight.color * BRDF_Lambert( material.diffuseColor );'));
  };
  m.customProgramCacheKey = () => key() + (own ? own.name : 'people') + (hair ? 1 : 0); return m;
}

// ------------------------------------------------------------------ geometry
const KIND = { person_skin: 0, person_cloth: 1, person_eye: 2, person_glow: 3, person_hair: 0 }, NAMES = ['position', 'normal', 'uv', 'uv1', 'color'];
function floats(o) {                     // compressed integers -> plain floats, node transform applied
  const g = new THREE.BufferGeometry(); g.setIndex(o.geometry.index);
  for (const k of NAMES) { const a = o.geometry.attributes[k], n = a.itemSize, f = new Float32Array(a.count * n); for (let i = 0; i < a.count; i++) for (let j = 0; j < n; j++) f[i * n + j] = a.getComponent(i, j); g.setAttribute(k, new THREE.BufferAttribute(f, n)); }
  g.setAttribute('aKind', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(KIND[o.material.name] ?? 0), 1)); return g.applyMatrix4(o.matrixWorld);
}

// list: { figure: [[x, z, facing, height offset, scale, room, mirrored]] }. Bathers count from the water line, d* from the ground.
// room: metres that a walking visitor keeps away (main.js); mirrored: 1 = left and right exchanged.
// near: metres within which a figure gets all its triangles.
export async function buildPeople(ld, lighting, list, waterY, { near = 15, max } = {}) {        // max: longest side of the atlas in texels
  const T = async (n, srgb = false, repeat = false) => {             // the whole pictures at once: the page's list of small previews is already worked off when the people come
    const path = 'tex/people_' + n; if (max) (ld.limit ||= new Map()).set(path, max); if (!ld.image || ld.phone) return ld.tex(path, { srgb, repeat });
    const t = new THREE.Texture(await ld.image(path)); t.flipY = false; t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = ld.aniso || 4; t.needsUpdate = true; return t; };
  const [model, a, n, s, locks, locksN, drops] = await Promise.all([ld.glb('assets/people.glb.json'), T('a.webp', true), T('n.jpg'), T('orm.jpg'), T('locks.webp', true), T('locks_n.jpg'), T('drops.jpg', false, true)]);
  const tex = { a, n, s, locks, locksN, drops }, body = material(lighting, tex, false), hair = material(lighting, tex, true), group = new THREE.Group(), kinds = []; group.name = 'people';
  model.updateMatrixWorld(true); const UP = new THREE.Vector3(0, 1, 0);
  const shape = node => { const solid = [], loose = []; node?.traverse(o => { if (o.isMesh) (o.material.name === 'person_hair' ? loose : solid).push(floats(o)); }); return [solid.length ? mergeGeometries(solid) : null, loose.length ? mergeGeometries(loose) : null]; };
  for (const [name, all] of Object.entries(list)) {
    const node = model.children.find(c => c.name === name), low = model.children.find(c => c.name === name + '_lod1');
    if (!node) { console.warn('missing person', name); continue; }
    const [g0, h0] = shape(node), [g1] = shape(low ?? node), at = all.map(([x, z, r = 0, dy = 0, k = 1, , flip = 0]) => ({ x, z, m: new THREE.Matrix4().compose(new THREE.Vector3(x, (name[0] === 'd' ? 0 : waterY) + dy, z), new THREE.Quaternion().setFromAxisAngle(UP, r), new THREE.Vector3(flip ? -k : k, k, k)), near: null }));
    const make = (g, m) => { const o = new THREE.InstancedMesh(g, m, at.length); o.name = name; o.userData.prop = 'person'; o.userData.person = name; o.count = 0; o.matrixAutoUpdate = false; group.add(o); return o; };
    const close = [make(g0, body), ...(h0 ? [make(h0, hair)] : [])]; kinds.push({ at, close, hang: /^(w3|w6|d1)$/.test(name), far: make(g1, body) });
    if (close[1]) close[1].userData.mirrorFar = 0;                      // nobody misses loose locks in the water's mirror image: one draw call less for each figure near by
    const sh = make(g1, body); sh.count = at.length; at.forEach((q, i) => sh.setMatrixAt(i, q.m)); sh.computeBoundingSphere(); sh.layers.set(SHADOW_LAYER);   // the simple shape throws the shadow
  }
  const fill = (o, set) => { set.forEach((q, i) => o.setMatrixAt(i, q.m)); o.count = set.length; o.visible = set.length > 0; o.instanceMatrix.needsUpdate = true; if (set.length) { o.computeBoundingSphere(); o.boundingSphere.radius += 0.1; } };
  const folk = { group, kinds, near, tex, materials: { body, hair },
    // Call once per frame before anything is drawn. all: photo mode, everybody in full detail and nobody moves.
    update(camera, dt = 0, all = false) {
      if (!all) time.value += dt; const p = camera.position, R = folk.near * 0.6 / Math.tan((camera.fov || 62) * Math.PI / 360);   // a zoom lens brings them closer
      for (const k of kinds) { let change = false;
        // loose locks are finer than a pixel beyond half that distance; only long hanging hair would be missed (hang)
        for (const q of k.at) { const d = Math.hypot(q.x - p.x, q.z - p.z), c = all || d < (q.near ? R + 0.8 : R), h = c && (all || k.hang || d < R * 0.55 + (q.locks ? 0.4 : 0)); if (c !== q.near || h !== q.locks) { q.near = c; q.locks = h; change = true; } }
        if (change) { fill(k.close[0], k.at.filter(q => q.near)); if (k.close[1]) fill(k.close[1], k.at.filter(q => q.locks)); fill(k.far, k.at.filter(q => !q.near)); } }
    } };
  return folk;
}
