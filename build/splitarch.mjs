// splitarch.mjs IN.glb BASE.glb FINE.glb : objects named *_fine go to a file of their own, which the page loads after the start
import { NodeIO, PropertyType } from '@gltf-transform/core'; import { prune, dedup, weld } from '@gltf-transform/functions'; import { packUV } from './uvpack.mjs';
const [,, src, base, fine] = process.argv, io = new NodeIO();
for (const [out, keep] of [[base, n => !/_fine$/.test(n)], [fine, n => /_fine$/.test(n)]]) {
  const d = await io.read(src), s = d.getRoot().listScenes()[0]; let tris = 0;
  for (const n of s.listChildren()) if (!keep(n.getName())) n.dispose(); else n.traverse(q => q.getMesh()?.listPrimitives().forEach(p => { tris += p.getIndices().getCount() / 3; }));
  await d.transform(prune({ keepAttributes: true }), dedup({ propertyTypes: [PropertyType.ACCESSOR] }), weld()); packUV(d); await io.write(out, d); console.log(out, Math.round(tris), 'triangles');
}
