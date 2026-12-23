// Texture coordinates run in metres, up to 150: far outside of what a glTF file can store in 16 bits. Every primitive keeps its own range instead:
// uv = packed * [su, sv] + [u0, v0], written to primitive.extras.uv0; js/world.js (Loader.glb) turns them back.
export function packUV(doc) {
  let n = 0; for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) {
    const a = p.getAttribute('TEXCOORD_0'); if (!a) continue; const q = a.getArray(); let u0 = 1e9, v0 = 1e9, u1 = -1e9, v1 = -1e9;
    for (let i = 0; i < q.length; i += 2) { u0 = Math.min(u0, q[i]); u1 = Math.max(u1, q[i]); v0 = Math.min(v0, q[i + 1]); v1 = Math.max(v1, q[i + 1]); }
    if (u0 >= 0 && v0 >= 0 && u1 <= 1 && v1 <= 1) continue; const su = Math.max(u1 - u0, 1e-6), sv = Math.max(v1 - v0, 1e-6), f = new Float32Array(q.length);
    for (let i = 0; i < q.length; i += 2) { f[i] = Math.min(Math.max((q[i] - u0) / su, 0), 1); f[i + 1] = Math.min(Math.max((q[i + 1] - v0) / sv, 0), 1); }
    p.setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(f).setBuffer(doc.getRoot().listBuffers()[0])); p.setExtras({ ...p.getExtras(), uv0: [u0, v0, su, sv] }); n++;
  } return n;
}
