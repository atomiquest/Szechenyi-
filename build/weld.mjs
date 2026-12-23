// weld.mjs IN.glb OUT.glb [LIST.json first|more] : drops what is not used and shares equal vertices.
// With a list only the models named there are kept ('first': loaded before the start), or all others ('more').
import { NodeIO, PropertyType } from '@gltf-transform/core'; import { prune, dedup, weld } from '@gltf-transform/functions'; import { packUV } from './uvpack.mjs'; import fs from 'node:fs';
const [, , IN, OUT, LIST, part] = process.argv, io = new NodeIO(), d = await io.read(IN);
if (LIST) { const first = new Set(JSON.parse(fs.readFileSync(LIST, 'utf8'))); let n = 0; for (const q of d.getRoot().listNodes()) if (q.getMesh() && first.has(q.getName().replace(/_rt$/, '')) !== (part === 'first')) { q.dispose(); n++; } console.log(part, 'left out', n, 'models'); }
await d.transform(prune({ keepAttributes: true }), dedup({ propertyTypes: [PropertyType.ACCESSOR] }), weld()); packUV(d); await io.write(OUT, d);
