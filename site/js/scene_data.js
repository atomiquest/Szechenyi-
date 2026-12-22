// What the visitor meets: viewpoints, bathers, small objects.
export const VIEWS = [
  { name: 'Leda by floodlight', pos: [28.9, 1.68, 6.4], look: [31.0, 4.1, -18],
    text: 'Two yellow floodlights shine from the roof of the wing behind Leda. Droplets in the steam scatter their light, so a glow hangs around them.' },
  { name: 'Shadow in the steam', pos: [52.4, 1.68, 4.95], look: [28.4, 3.9, 0],
    text: 'Leda stands between you and the lamp. The steam around her is lit, and where she blocks the light her shadow reaches towards you through the air.' },
  { name: 'Fence shadows', pos: [27.3, 1.68, -2.85], look: [37.5, 1.7, -8.2],
    text: 'The floodlight stands low beside you and shines through the railing. Each bar blocks a little of the light and leaves a dark stripe in the steam.' },
  { name: 'Your shadow', pos: [28.75, 1.68, -3.2], look: [36.4, 3.9, -10.4],
    text: 'The floodlight is behind you, so your shadow falls on the steam ahead. Raise your arms (F) and it does the same.' },
  { name: 'Venus on the wall', pos: [10, 1.68, 13], look: [-2.5, 5, -15],
    text: 'A floodlight on the arcade roof opposite lights the cascade. Venus blocks part of the beam, so her shadow falls on the yellow wall behind her.' },
  { name: 'In the water', pos: [40.5, 0.23, 2.5], look: [28.4, 3.2, 0], water: 'thermal',
    text: 'The water is 37 °C and the air is cold, so steam rises right in front of your face. It softens the light of the lamps.' },
];
// x, z, facing, height offset, scale. Most people sit along the curved wall or stand in small groups, as on the photographs.
const R = (r, deg, turn = 0, s = 1) => { const a = deg * Math.PI / 180; return [30 + Math.cos(a) * r, Math.sin(a) * r, Math.atan2(-Math.cos(a), -Math.sin(a)) + turn, 0, s]; };
const L = (r, deg, turn = 0, s = 1) => { const [x, z, t, y, k] = R(r, deg, turn, s); return [-x, z, -t, y, k]; };
export const BATHERS = {
  bather_a: [R(19.7, 24), R(19.7, -58, 0.3), R(8.2, 52, 1.9, 0.98), L(18.4, 36), L(9.6, -30, 2.2), R(14.6, -20, 2.6)],
  bather_b: [R(19.6, 17, -0.4), R(19.7, -33), R(12.0, 63, -1.2), L(18.5, -48, 0.5), L(11.0, 48, 1.0), R(17.2, 70, 1.1)],
  bather_c: [R(19.7, 66), R(15.4, -16, 0.9), R(9.0, 46, -1.4), L(18.4, -8), L(12.4, 14, 2.4), R(18.0, -74, 0.8)],
  bather_d: [R(19.6, 60, 0.35), R(19.7, -28, -0.3), R(13.0, 5, 2.0), L(18.4, 66), R(16.4, 38, -0.7), L(7.8, -52, 1.3)],
  bather_e: [R(13.4, 1, -1.0), R(19.7, 43, 0.2), R(10.6, -47, 1.6), L(8.4, 20, -1.8), [8.5, 3.4, -1.57, -0.06], R(19.7, -8, 0.1)],
  bather_g: [R(14.2, 30, 2.4), R(19.7, 31), R(10.2, -8, 0.8), L(14.0, -22, 1.4), R(16.8, -44, 2.0), L(18.4, 52, 0.2)],
  bather_h: [R(20.25, 11), R(20.25, 54), R(20.25, -48), L(19.05, 24), L(19.05, -36), R(20.25, -80)],
  bather_f: [R(12.6, 9, 2.7), R(19.7, 48, -0.25), R(11.2, -52, -1.0), [-12.5, -3.4, 1.57, -0.06], L(18.4, 11, -0.2), R(19.7, -66, -0.2)],
};
// Things on the deck: [x, y, z, facing, scale]. ring(r, deg): on the paving around a half pool, facing the water.
const ring = (side, r, deg, turn = 0, s = 1) => { const a = deg * Math.PI / 180, c = Math.cos(a), n = Math.sin(a); return [side * (30 + c * r), 0, n * r, Math.atan2(-c * side, -n) + turn, s]; };
export const EXTRA = {
  handrail: [[24.0, 0, 9.35, 3.1416], [8, 0, 9.35, 3.1416], [-8, 0, 9.35, 3.1416], [-24.0, 0, 9.35, 3.1416], [44.6, 0, 14.9, 3.93], [44.6, 0, -14.9, -0.79]],
  oleander: [[29.0, 0, 1.72, 0.3], [28.95, 0, 2.62, 1.9, 0.85], [-29.0, 0, 1.72, 1.1], [-28.95, 0, 2.62, 3.0, 0.85], [-29.0, 0, -1.72, 4.0], [-28.95, 0, -2.6, 0.8, 0.8]],
  bench: [[14.5, 0, 18.6, 3.1416], [20.5, 0, 18.6, 3.1416], [-14.5, 0, 18.6, 3.1416], [-20.5, 0, 18.6, 3.1416], ring(1, 26.4, 22), ring(1, 26.4, 50), ring(-1, 26.4, -28), ring(-1, 26.4, 40)],
  bench_towels: [[17.5, 0, 18.6, 3.1416], [-17.5, 0, 18.6, 3.1416], ring(1, 26.4, 28), ring(1, 26.4, 44), ring(1, 26.4, -20), ring(1, 26.4, -26), ring(-1, 26.4, -22), ring(-1, 26.4, 34), ring(-1, 26.4, 20)],
  robe_rack: [ring(1, 26.6, -36), ring(1, 26.6, -43), ring(1, 26.6, -57), ring(-1, 26.6, -38), ring(-1, 26.6, -46), [21.5, 0, -25.6, 0], [-21.5, 0, -25.6, 0], [18.4, 0, -25.6, 0]],
  conifer: [ring(1, 25.6, 13.5), ring(1, 25.6, -13.5, 1), ring(-1, 25.6, 13.5, 2), ring(-1, 25.6, -13.5, 3)],
  tree_bare: [ring(1, 26.0, 36, 0.4), ring(-1, 26.0, -32, 2.2, 1.08), ring(-1, 26.0, 48, 4.0, 0.94)],
  wall_lantern: [[-25.6, 2.75, -26.84, 0.0], [-21.4, 2.75, -28.55, 0.0], [19.6, 2.75, -28.425, 0.0], [25.6, 2.75, -26.84, 0.0], [-19.1, 2.75, 29.5, 3.1416], [19.1, 2.75, 29.5, 3.1416], [43.179, 2.75, -25.245, -0.4887], [53.526, 2.75, -16.454, -0.9774], [58.186, 2.75, -6.315, -1.3439], [-44.041, 2.75, -24.31, 0.4887], [-54.062, 2.75, -15.549, 0.9774], [-58.339, 2.75, -5.273, 1.3439]],
  slippers: [ring(1, 22.8, 18), ring(1, 22.9, 25, 0.4), ring(1, 22.8, -30, 0.2), ring(1, 22.9, 61), ring(-1, 21.6, 30, 0.3), ring(-1, 21.7, -46)],
  towel: [ring(1, 21.05, 20.5).with(1, 0.16), ring(1, 21.05, 63).with(1, 0.16), ring(-1, 19.85, 39).with(1, 0.16)],
};
export const SCANS = ['leda', 'penelope', 'nymph', 'hermes'];
export const LIGHTMAPS = { ground: 'tex/lm_ground.webp', walls: 'tex/lm_walls.webp', scale: 8 };
