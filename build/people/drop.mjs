// node drop.mjs in.glb out.glb name,name... : leaves out figures (both detail levels), to keep the first release small
import { NodeIO } from '@gltf-transform/core'; import { prune } from '@gltf-transform/functions';
const [, , a, b, names] = process.argv, io = new NodeIO(), d = await io.read(a), out = new Set(names.split(',').flatMap(n => [n, n + '_lod1']));
for (const n of d.getRoot().listNodes()) if (out.has(n.getName())) { n.getMesh()?.dispose(); n.dispose(); }
await d.transform(prune({ keepAttributes: true, keepLeaves: true })); await io.write(b, d); console.log(d.getRoot().listNodes().length, 'nodes left');
