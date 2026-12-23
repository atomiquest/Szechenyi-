// The packed ray tracing scene -> one block of GPU data. No three.js in here: the build script and the C test bench
// (build/rt/) run exactly the same code.
//
// File, after base64 and gzip:  Uint32 x 8 header, then four sections, each padded to 4 bytes
//   tree   one byte per node in depth-first order: 0 = inner node (its two children follow), 1..4 = leaf with that many triangles
//   mat    material of every triangle as a place in the list of names, triangles in leaf order
//   vtx    vertices, 8 x Uint16, meshopt coded: grid position x3, normal (octahedral 8+8), uv x2 (props only: 1/256 m from -128, scanned
//          statues: 1/65535 of the picture), lightmap uv (architecture) or colour (3 bytes, square root of the linear value)
//   idx    triangle corners, Uint32 x3, meshopt coded
// The boxes of the tree are not stored; they follow from the triangles.
//
// GPU data: a list of texels of 4 x Uint32
//   nodes     2 texels per inner node, one per child: x, y, z = low | high << 16 of its box on the grid, w = reference.
//             reference < 2^31: texel of the child node. Otherwise a leaf: bits 28-29 = triangles - 1, bits 0-27 = texel of the first one
//   triangles 1 texel each: corner (3 x 16 bit) and two edges (6 x 13 bit, + 4096); bit 30 of w: lets light through
//   corners   2 triangles per texel, 64 bit each: 3 x 21 bit vertex number
//   vertices  2 per texel, 64 bit each: lightmap uv or colour and roughness | normal, material << 16
export const GRID = { min: [-81.92, -2.0, -60.0], unit: 0.0025, edge: 4000 };   // 164 m, |x| < 81.9. position = min + unit * n. edge: longest triangle edge in units
export const WIDTH_LOG2 = 11;                                                    // the texture is 2048 texels wide

// Material numbers. world.js names materials 'kind:name'; what is not listed becomes 'other' (props), 'otherWall' or 'otherGround' (architecture).
// From FIRST_BAKED on, the light of lamps, sky and bounces is in the lightmaps; before it, in the light volumes.
export const RT_MAT = {
  water: 0, lampGlobe: 1, floodLens: 2, window: 3, fairy: 4, skin: 5, hair: 6, cloth: 7, foliage: 8, bark: 9, statue: 10, marble: 11,
  ironGreen: 12, ironBlack: 13, propStone: 14, propStoneGrey: 15, propZinc: 16, propWood: 17, propBrass: 18, propFlood: 19, other: 20,
  plaster: 24, stone: 25, stoneGrey: 26, tileDark: 27, ironWall: 28, copper: 29, zinc: 30, woodDoor: 31, woodWhite: 32, brass: 33, floodBody: 34, otherWall: 35,
  cobble: 36, granite: 37, tileBlue: 38, ironGround: 39, otherGround: 40,
};
export const FIRST_BAKED = 24, FIRST_GROUND = 36, MAT_N = 41;
export const MAT_OF = {
  'prop:glass_lamp': 'lampGlobe', 'walls:glass_lamp': 'lampGlobe', 'ground:glass_lamp': 'lampGlobe', 'prop:flood_lens': 'floodLens', 'walls:flood_lens': 'floodLens', 'walls:glass_window': 'window', 'prop:fairy': 'fairy',
  'prop:skin': 'skin', 'prop:hair': 'hair', 'prop:cloth': 'cloth', 'prop:foliage': 'foliage', 'prop:bark': 'bark', 'prop:marble': 'marble', 'prop:iron_green': 'ironGreen', 'prop:iron_black': 'ironBlack',
  'prop:stone_light': 'propStone', 'prop:stone_grey': 'propStoneGrey', 'prop:roof_zinc': 'propZinc', 'prop:wood_door': 'propWood', 'prop:brass': 'propBrass', 'prop:flood_body': 'propFlood',
  'walls:plaster_yellow': 'plaster', 'walls:stone_light': 'stone', 'walls:stone_grey': 'stoneGrey', 'walls:tile_dark': 'tileDark', 'walls:iron_black': 'ironWall', 'walls:copper_dark': 'copper', 'walls:roof_zinc': 'zinc',
  'walls:wood_door': 'woodDoor', 'walls:wood_white': 'woodWhite', 'walls:brass': 'brass', 'walls:flood_body': 'floodBody',
  'ground:cobble': 'cobble', 'ground:granite': 'granite', 'ground:tile_blue': 'tileBlue', 'ground:iron_black': 'ironGround',
};
export const matNumber = key => RT_MAT[MAT_OF[key] ?? (key.startsWith('scan:') ? 'statue' : key.startsWith('prop:person_') ? 'skin' : key.startsWith('ground:') ? 'otherGround' : key.startsWith('walls:') ? 'otherWall' : 'other')];

// Texel i of the list sits at x = (i >> 2) & 2047, y = (i >> 13) * 4 + (i & 3): four texels in a row stand in one column. Graphics
// cards store textures in small tiles, so a node (two texels) or a leaf mostly comes with a single memory access.
export const texelIndex = (i, log2 = WIDTH_LOG2) => (((i >> 2 + log2) << 2 | i & 3) << log2) + (i >> 2 & (1 << log2) - 1);

// bytes: Uint8Array after gunzip. decoder: MeshoptDecoder (ready). names: the materials of the file.
export function unpackScene(bytes, decoder, names) {
  const h = new Uint32Array(bytes.buffer, bytes.byteOffset, 8), [magic, nv, nt, ni, lv, li, stack] = h;
  if (magic !== 0x32545242) throw new Error('ray tracing scene: unknown format');
  let o = 32; const take = n => { const a = bytes.subarray(o, o + n); o += n + 3 & ~3; return a; };
  const tree = take(2 * ni + 1), mat = take(nt), cv = take(lv), ci = take(li);
  const V = new Uint8Array(nv * 16), I = new Uint8Array(nt * 12); decoder.decodeVertexBuffer(V, nv, 16, cv); decoder.decodeIndexBuffer(I, nt * 3, 4, ci);
  const vtx = new Uint16Array(V.buffer), idx = new Uint32Array(I.buffer);

  // sections, each starting on a multiple of four texels
  const up = n => n + 3 & ~3, id = names.map(matNumber), OT = up(2 * ni), OC = OT + up(nt), OV = OC + up(nt + 1 >> 1), total = OV + up(nv + 1 >> 1);
  const row = 4 << WIDTH_LOG2, H = Math.ceil(total / row) * 4, data = new Uint32Array((H << WIDTH_LOG2) * 4), at = i => texelIndex(i) * 4;

  const src = new Uint8Array(nv);
  for (let t = 0; t < nt; t++) {
    const a = idx[t * 3], b = idx[t * 3 + 1], c = idx[t * 3 + 2], p = a * 8, q = b * 8, r = c * 8, d = at(OT + t);
    const x = vtx[p], y = vtx[p + 1], z = vtx[p + 2], A = vtx[r] - x + 4096;
    data[d] = x | y << 16;
    data[d + 1] = z | vtx[q] - x + 4096 << 16 | (A & 7) << 29;
    data[d + 2] = vtx[q + 1] - y + 4096 | vtx[q + 2] - z + 4096 << 13 | (A >> 3 & 63) << 26;
    data[d + 3] = vtx[r + 1] - y + 4096 | vtx[r + 2] - z + 4096 << 13 | (A >> 9 & 15) << 26 | (id[mat[t]] === RT_MAT.lampGlobe || id[mat[t]] === RT_MAT.floodLens ? 1 << 30 : 0);
    const e = at(OC + (t >> 1)) + (t & 1) * 2;
    data[e] = a | b << 21; data[e + 1] = b >>> 11 | c << 10;
    src[a] = src[b] = src[c] = mat[t];                                            // no vertex is shared between materials
  }
  const slot2 = i => at(OV + (i >> 1)) + (i & 1) * 2;                             // where vertex i stands in data
  for (let i = 0; i < nv; i++) { const s = i * 8, d = slot2(i); data[d] = vtx[s + 6] | vtx[s + 7] << 16; data[d + 1] = vtx[s + 3] | id[src[i]] << 16; }

  // boxes from the leaves up. parent: slot that waits for each open node
  let node = 0, tri = 0, depth = 0; const size = new Uint16Array(6 * 64), slot = new Int32Array(64), side = new Uint8Array(64);   // one entry per level
  const put = (d, B, ref) => { data[d] = B[0] | B[3] << 16; data[d + 1] = B[1] | B[4] << 16; data[d + 2] = B[2] | B[5] << 16; data[d + 3] = ref; };
  let sp = 0; const box = new Uint16Array(6);
  for (let i = 0; i < tree.length; i++) {
    const n = tree[i];
    if (n === 0) { slot[sp] = node++; side[sp] = 0; const b = sp * 6; size[b] = size[b + 1] = size[b + 2] = 65535; size[b + 3] = size[b + 4] = size[b + 5] = 0; if (++sp > depth) depth = sp; continue; }
    box[0] = box[1] = box[2] = 65535; box[3] = box[4] = box[5] = 0;
    for (let t = tri; t < tri + n; t++) for (let k = 0; k < 3; k++) { const s = idx[t * 3 + k] * 8; for (let j = 0; j < 3; j++) { const v = vtx[s + j]; if (v < box[j]) box[j] = v; if (v > box[j + 3]) box[j + 3] = v; } }
    let ref = (0x80000000 | n - 1 << 28 | OT + tri) >>> 0; tri += n;
    while (sp > 0) {                                 // hand the finished box to the waiting parent
      const p = sp - 1, b = p * 6; put(at(slot[p] * 2 + side[p]), box, ref);
      for (let j = 0; j < 3; j++) { if (box[j] < size[b + j]) size[b + j] = box[j]; if (box[j + 3] > size[b + j + 3]) size[b + j + 3] = box[j + 3]; }
      if (side[p]++ === 0) break;                    // now the second child
      for (let j = 0; j < 6; j++) box[j] = size[b + j];
      ref = slot[p] * 2; sp--;
    }
  }
  if (node !== ni || tri !== nt || sp !== 0) throw new Error('ray tracing scene: damaged tree');
  return { data, width: 1 << WIDTH_LOG2, height: H, corners: OC, vertices: OV, triangles: OT, count: { nodes: ni, triangles: nt, vertices: nv }, stack, depth, vtx, idx, src, vertexSlot: slot2, grid: GRID };
}
