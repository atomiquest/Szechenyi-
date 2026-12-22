// node export.mjs [folder of the page's js files]  -> JSON on stdout: { layout, items, lights }
// items: every prop that buildWorld() in world.js places, m = [x, y, z, rotY, scale, stretch along x]. Same rules as there.
import path from 'node:path'; import { pathToFileURL } from 'node:url';
const dir = path.resolve(process.argv[2] || new URL('../../site/js', import.meta.url).pathname), get = f => import(pathToFileURL(path.join(dir, f)));
const layout = (await get('layout.js')).default, { EXTRA, BATHERS } = await get('scene_data.js'), { localLights } = await get('local_lights.js');
const out = [], put = (name, all, kind) => { for (const [x, y, z, r = 0, s = 1, sx = 1] of all) out.push({ name, kind, m: [x, y, z, r, s, sx] }); };
for (const s of layout.statues) put(s.node, [[s.x, s.pedestal_h, s.z, s.rotY]], 'statue');
put('lamp', layout.lamps.map(([x, z, r]) => [x, 0, z, r]), 'lamp');
put('urn', layout.urns.map(([x, z, r]) => [x, 0.16, z, r]), 'urn');
put('pavilion', layout.pavilions.map(([x, z, r]) => [x, 0, z, r]), 'pavilion');
const bars = [], posts = [];
for (const [x0, z0, x1, z1, y = 0] of layout.fence) {
  const dx = x1 - x0, dz = z1 - z0, len = Math.hypot(dx, dz), n = Math.max(1, Math.round(len / 1.1)), turn = Math.atan2(-dz, dx);
  for (let i = 0; i < n; i++) bars.push([x0 + dx * (i + 0.5) / n, y, z0 + dz * (i + 0.5) / n, turn, 1, len / n / 1.1]);
  for (let i = 0; i <= n; i++) if (i === n || i % 2 === 0 && n - i > 1) posts.push([x0 + dx * i / n, y, z0 + dz * i / n, turn]);
}
put('fence_bar_unit', bars, 'fence'); put('fence_post', posts, 'fence');
put('flood_ground', layout.spots.filter(s => s.id === 'fence' || s.id === 'leda').map(s => [s.pos[0], s.pos[1] - 0.45, s.pos[2], Math.atan2(s.tgt[0] - s.pos[0], s.tgt[2] - s.pos[2])]), 'flood');
for (const [name, list] of Object.entries(EXTRA)) put(name, list, 'extra');
for (const [name, list] of Object.entries(BATHERS)) put(name, list.map(([x, z, r, dy = 0, s = 1]) => [x, layout.water_y + dy, z, r, s]), 'bather');
console.log(JSON.stringify({ layout, items: out, lights: localLights(layout) }));
