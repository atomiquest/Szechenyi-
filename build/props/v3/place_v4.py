"""Placements for the true plan v4: build/props/placements_v4.json and (with 'js') the EXTRA block of site/js/scene_data_v4.js.
Sources: the scan of the bath (loungers, tables, benches of the leisure side, mats, tubs), three calibrated photographs for the thermal side
(across the pool, towards the portal, from Leda to the Czigler side). Pools, lamps, rails mirror about x=0, buildings about x=0.5."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))
import json, math, os, sys, numpy as np
W = ROOT+'/'; L = json.load(open(W + 'build/layout_v4.json')); E = {}; rng = np.random.default_rng(4); PI = math.pi
def add(n, x, z, r=0., y=0., s=1., both=None):
    """both: 'p' = mirrored with the pools (-x), 'b' = mirrored with the buildings (1-x)"""
    E.setdefault(n, []).append([round(float(x), 2), round(float(y), 3), round(float(z), 2), round(float((r + PI) % (2 * PI) - PI), 3), round(float(s), 3)])
    if both: add(n, -x if both == 'p' else 1 - x, z, -r, y, s)
def face(x, z, tx, tz): return math.atan2(tx - x, tz - z)          # props look along +z
def pool(x, z): return face(x, z, 33 if x > 0 else -33, 0)
def J(a): return float(rng.normal(0, a))
R0 = 21.6                                                          # furniture ring, measured from the pool's centre
def ring(n, side, d, turn=0., r=R0, y=0., s=1., j=.02): a = math.radians(d); x, z = side * (33 + math.cos(a) * r), math.sin(a) * r; add(n, x + J(j), z + J(j), pool(x, z) + turn + J(j), y, s)
# ---- thermal side: what stood there on the day of the photographs, angle on the ring in degrees
for n, d in (('bench_iron', -90.5), ('bench_towels_b', -85.4), ('table_towels', -53.9), ('chair_towels_a', -36.4), ('chair_towels_b', -34.1), ('chair_towels_c', -31.8), ('chair_towels_a', -28.9), ('bench_towels_b', -25.5), ('bench_towels_d', -20.6), ('bench_iron', -15.8), ('table_iron', -11.4), ('bench_towels_d', -6.7), ('chair_towels_d', 13.5), ('chair_towels_d', 15.6), ('bench_towels_a', 18.6), ('chair_towels_c', 22.4), ('table_iron', 26.6), ('chair_towels_a', 29.7), ('chair_iron', 32.0)): ring(n, 1, d, J(.03))
seq = [('bench_iron', 5.0), ('table_iron', 4.7), ('bench_towels_a', 5.0), ('chair_iron', 2.4), ('chair_towels_b', 2.5), ('bench_iron', 5.1), ('bench_towels_b', 5.1), ('table_towels', 4.7), ('bench_iron', 5.0), ('chair_towels_d', 2.5), ('bench_towels_c', 5.0), ('bench_iron', 5.1), ('bench_iron', 5.1), ('table_iron', 4.7)]; d = 33.6
for n, w in seq: ring(n, 1, d + w / 2, J(.03)); d += w + .12
ring('info_sign', 1, -3.4, 0., 21.5); add('info_sign', 36.3, -20.95, .04); add('bin_dome', 54.59, .29, -PI / 2, 0, 1.27)
for i, x in enumerate((37.55, 40.45, 43.45)): add('towel_rack_' + 'bca'[i], x, -20.15, J(.02), 0, .93)
add('bin_ribbed', 45.15, -20.35, 0)
# ---- leisure side: benches and racks near the Czigler side and the Francsek side, loungers towards the portal (scan)
B = ['bench_iron', 'bench_towels_b', 'bench_iron', 'bench_towels_a', 'bench_iron', 'bench_iron', 'bench_towels_c']; k = 0
def bench(x, z, r=None):
    global k; add(B[k % len(B)], x + J(.03), z + J(.03), (pool(x, z) if r is None else r) + J(.035)); k += 1
for (x0, z0), (x1, z1), n in (((-47.6, -16.2), (-42.2, -19.7), 4), ((-37.9, -21.3), (-31.0, -22.0), 4), ((-49.9, 13.7), (-47, 16.5), 3), ((-45.2, 18.0), (-40.3, 20.2), 3), ((-37.4, 21.3), (-31.6, 21.8), 4)):
    for i in range(n): t = i / (n - 1); bench(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t)
for s in (1, -1): [bench(s * 25.0, z, s * PI / 2) for z in (-17.5, -15.6, -13.7)]
for x, z, a, up in ((-53.4, -9.69, 10, 1), (-53.7, -8.8, 6, 0), (-53.85, -7.96, 6, 0), (-53.85, -6.67, 5, 1), (-54.3, -5.15, 3, 0), (-54.5, -1.98, 6, 0), (-55.06, -1.08, 2, 1), (-54.2, .54, -2, 0), (-54.4, 1.52, -2, 0), (-54.75, 2.56, -6, 0), (-57.98, 3.29, 0, 0), (-59.6, 5.48, -8, 1), (-57.4, 6.06, -22, 0), (-54.5, 6.25, -12, 1), (-54.3, 7.25, -9, 0), (-56.25, 8.98, -24, 0), (-54.75, -10.9, 82, 0), (-51.6, -13.6, 38, 0), (-49.6, -15.3, 40, 1), (-53.4, 14.4, -40, 0), (-54.2, 16.1, -46, 0), (-46.3, 23.4, -80, 0), (-34.3, 23.6, -88, 1)): add('lounger_up' if up else 'lounger', x, z, PI / 2 - math.radians(a) if abs(a) < 60 else (0 if a > 0 else PI) + J(.1))
for x, z, r, up in ((29.9, -22.6, .1, 0), (25.7, -22.4, 1.5, 1), (24.4, -19.9, 1.6, 0), (43.9, 24.0, PI - .3, 1), (42.6, 24.5, PI - .28, 0), (34.2, 24.2, PI - .05, 0), (35.5, 24.2, PI + .04, 0)): add('lounger_up' if up else 'lounger', x, z, r)
add('towel_rack_b', -40.2, -20.6, .1, 0, .93); add('towel_rack_c', -28.3, -21.9, 0, 0, .93); add('towel_rack_a', -36.6, 24.2, PI + .1, 0, .93); add('towel_rack_c', 40.2, 24.6, PI - .22, 0, .93); add('towel_rack_a', -46.4, -22.0, 0, 0, .93)
for x, z in ((-52.0, -12.4), (-51.7, 11.4)): add('bin_dome', x, z, pool(x, z), 0, 1.27)
add('info_sign', -36.4, -19.9, .05); add('info_sign', -53.1, .1, PI / 2)
# ---- Francsek side of both pools and the walk between the kiosks
for s in (1, -1): add('bin_dome', s * 29.3, 19.6, s * (PI - .4), 0, 1.27); add('info_sign', s * 34.8, 19.9, PI + s * .1); add('info_sign', s * 27.3, 12.9, -s * PI / 2); add('bin_ribbed', s * 27.0, -20.9, s * PI / 2)
# ---- rubber mats: strips along the usual ways (none on the thermal deck in reference pictures)
ST = [[(30, 19.2), (29.2, 20.7), (28.8, 22.2), (28.3, 23.7)], [(25.5, -11.4), (27.3, -11.9)],
      [(-24.2, 13.7), (-20.5, 13), (-17.4, 12.6), (-15.1, 11.9)], [(-11.4, 11.4), (-9.4, 11.5)], [(-2, 12), (1.1, 12), (3.9, 12.4), (5.9, 12.7), (9.4, 13.1), (11.3, 12.4), (14.9, 12.2), (18, 12.1), (20.2, 12.4), (24, 13.1)], [(-56.7, -21.4), (-55.4, -19.9), (-54.9, -18.1), (-54.2, -16.3), (-53.1, -14.6)], [(-52.4, 11.4), (-53.7, 12.2), (-55.5, 13.1), (-57.5, 15.5), (-58, 17.5)], [(-30.4, 20.3), (-29.3, 21.9), (-28.5, 23.5)]]
for S in ST:
    for i, (x, z) in enumerate(S): a, b = S[max(i - 1, 0)], S[min(i + 1, len(S) - 1)]; add('deck_mat', x, z, math.atan2(-(b[1] - a[1]), b[0] - a[0]) + J(.06), .001 + .0007 * (i % 2))
# ---- plants
for x, z in ((31.1, 24.9), (31, 25.8), (31, 26.7), (-30.2, 24.6), (-29.7, 25.5), (-29.5, 26.4), (-11.2, 14.4), (-6, 14.4), (6.6, 14.4), (11.8, 14.4), (21.9, 14.4), (-25.1, 17.9), (25.7, 18.8), (-66.4, 13.4), (-62.7, 16.0), (-59.6, 18.4), (-56.7, 20.0), (-53.7, 21.6)): add('pot_shrub', x, z, rng.uniform(0, 6), 0, rng.uniform(.62, .82))
for t in L['trees']: big = t['r'] > 2.9; a = rng.uniform(0, 6); add('tree_bare_wide' if big else 'tree_bare', t['x'], t['z'], a, 0, t['r'] / 3.8 if big else t['r'] / 2.45); add('tree_guard', t['x'], t['z'], a)
for x, z, s in ((67.0, 1.4, 1.0), (66.0, -10.4, .98), (63.2, -20.35, .60), (-66.0, 1.4, 1.0), (-65.4, -11.2, .95), (-53.9, -16.9, .70), (-57.4, -4.3, .93), (-58.1, 7.4, .93)): add('conifer', x, z, rng.uniform(0, 6), 0, s)
for x, z, r in ((32.42, -.12, PI / 2 + .05), (31.70, -.22, PI / 2 - .06), (30.95, .10, PI / 2 + .1)): add('oleander', x, z, r, .1, .95, 'p')
add('tub_shrub', 59.4, -15.55, 0); add('tub_shrub', 64.0, -8.8, 1, 0, .9); add('tub_shrub', -62.0, 9.6, 2); add('tub_shrub', -64.4, -12.4, 3, 0, .95); add('xmas_tree', 1.0, 21.1, .4, 4.0)
# ---- water's edge: brass rails, showers, fountain, planted basin
for x0, z0, x1, z1 in L['rails']: hp = abs(x0) > 20; add('stair_rail' if hp else 'swim_rail', x0, z0, math.atan2(x1 - x0, z1 - z0), .125 if hp else .10)
for x, z in ((50.55, 15.2), (50.55, -15.2), (-50.55, 15.2), (-50.55, -15.2)): add('shower_post', x, z, face(x, z, 33 * np.sign(x), 0))
for x, z, r in L['fountains']: add('fountain_tiered', x, z, PI / 8, 0, .95)
for x, z, r in L.get('planters', []): add('planter_tiered', x, z)
# ---- Czigler side: terrace, wall lights, signs, roof things (mirrored with the building)
for x in (43.4, 53.9): add('terrace_lamp', x, -23.1, 0, 2.85, both='b')
add('wall_lantern', 48.15, -26.0, 0, 4.15, both='b')
add('wall_sign', 44.70, -25.10, 0, 4.53, 1.2); add('wall_sign_left', -43.52, -25.10, 0, 4.28, 1.1)      # measured in reference pictures: 2.4 m wide at x 43.5 to 45.9, 2.2 m at x -44.4 to -42.2; the left one 22 cm further left: its end stood inside the pilaster (x -42.40), front faces 1 mm apart
add('menu_board', 53.02, -22.93, 0, 1.47, both='b')
add('small_plate', 21.4, -9.38, PI, .595, .75, both='p'); add('small_plate', 21.4, 9.26, 0, .595, .75, both='p'); add('small_plate', 28.75, -15.56, PI, .595, .75, both='p')      # on the panels of the lamps' pedestals
for q in L['spots']:                                               # the lenses stand where the lights are
    if q['id'] in ('wing_r', 'wing_l'): add('flood_pair', q['pos'][0], q['pos'][2] - .018, 0, q['pos'][1] - .418)
add('roof_hooks', 62.3, -26.72, 0, 9.62, .8, 'b'); add('roof_hooks', 48.7, -25.75, 0, 7.55, 1, 'b')
add('vent_elbow', 50.9, -27.4, .7, 7.6, 1.15, 'b'); add('lightning_rod', 59.7, -30.5, 0, 9.9, both='b'); add('sat_dish', 46.0, -29.3, .5, 11.0); add('wall_speakers', 50.2, -26.75, 0, 5.75, both='b'); add('cable_run', 57.2, -26.72, 0, 9.5, both='b'); add('cable_run', 60.4, -26.72, 0, 9.5, both='b')
add('roof_ladder', 45.6, -25.42, 0, 8.0, .75, both='b');      # (no clock here: the model has the square clock of each wing, at x 40.3 and -39.3)
add('broken_pier', 11.94, -9.39)                                     # brick behind the lost facing at the right end of the cascade
add('skyline_dome', .2, -79.2)                                      # the entrance dome of the bath, over the roofs of the wing
# ---- portal, service
for z in (-.70, -.31, .0, .26, .44): add('stanchion', 66.7, z, 0, both='b')
add('bin_ribbed', 66.8, 2.75, -PI / 2, both='b'); add('ash_post', 66.1, 3.95, -PI / 2, both='b'); add('chalk_stand', 65.4, 6.9, -PI / 2 - .2, 0, .95)
add('life_buoy', 20.3, -9.17, PI, .50, both='p'); add('rail_plate', 15.4, -9.17, PI, .02, both='p'); add('rail_plate', 18.3, -9.17, PI, .02, both='p'); add('rules_board', -24.90, -6.42, 1.489, .10); add('guard_podium', 24.4, 8.1, .70); add('guard_podium', -24.3, 8.4, -.70);      # in the corner bastions of the swimming pool, inside the railing (scan)
add('ash_post', 28.6, -21.6, 0, both='p')
for x, z in ((27.0, 16.6), (27.0, 18.1)): add('stanchion', x, z, 0, both='p')
# ---- loungers under tarps for the winter (origin .45 m in front of the wall)
for x in (61.9, 66.0): add('lounger_stack', x, -26.12, 0)
for x, z, r in ((17.6, -27.6, 0), (22.0, -27.6, 0), (26.4, -27.6, 0), (-60.9, -26.12, 0), (-21.0, -27.6, 0), (-68.95, -20.6, PI / 2)): add('lounger_stack', x, z, r)
# ---- small things on the rim
for s, d in ((1, 18), (1, 25), (1, -30), (1, 41), (1, -47), (1, 61), (1, 78), (-1, 30), (-1, -46), (-1, 12), (-1, 63)): ring('slippers', s, d, J(.35), 19.25 + J(.07))
for s, d in ((1, 20.5), (1, 63), (1, -21), (-1, 37), (-1, -52)): ring('towel', s, d, J(.2), 17.6, .125)
for s, d in ((1, 36.5), (1, -35.5), (-1, 41)): ring('chess_board', s, d, J(.1), 17.62, .125)
# ---- scan: the walls of the whirl corridor; more mats on the leisure side (second row of the way to the terrace, the walk between the pools). Their own dice, so that nothing above moves
add('whirl_walls', L['whirl']['cx'], L['whirl']['cz'])
r2 = np.random.default_rng(11); AL = -PI / 2
for S in ([(-54.1, -20.9), (-53.2, -19.3), (-52.6, -17.7), (-51.9, -15.9), (-51.1, -14.72), (-50.1, -13.7), (-49.1, -12.3)], [(-57.3, -23.9), (-57.1, -25.3)], [(-56.6, 14.3), (-56.0, 15.2)], [(-54.9, 13.7), (-56.4, 14.9)][:1], [(-27.6, -5.3), (-27.6, -3.7)], [(-28.6, -.6)], [(-27.0, 3.8)], [(-25.7, 8.7)], [(-26.1, -14.7)]):
    for i, (x, z) in enumerate(S): a, b = S[max(i - 1, 0)], S[min(i + 1, len(S) - 1)]; add('deck_mat', x, z, (math.atan2(-(b[1] - a[1]), b[0] - a[0]) if len(S) > 1 else AL if x > -40 else -.7) + float(r2.normal(0, .06)), .001 + .0007 * (i % 2))
# ---- no mat lies on another one: their ribs would share a plane, and two faces in one plane flicker (the page shifts the picture by a part of a pixel in every frame).
# Of two mats that overlap, the later one moves away along the line between them, 2 cm at a time, until 2 cm are free between them.
def settle(M, gap=.02):
    import shapely.geometry as sg
    def foot(m): x, _, z, r, s = m; c, sn = math.cos(r), math.sin(r); a, b = .7624 * s + gap / 2, .475 * s + gap / 2; return sg.Polygon([(x + i * a * c + j * b * sn, z - i * a * sn + j * b * c) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))])
    for turn in range(600):
        F = [foot(m) for m in M]; hit = [(i, j) for i in range(len(M)) for j in range(i + 1, len(M)) if F[i].intersection(F[j]).area > 1e-6]
        if not hit: return turn
        for i, j in hit: d = np.array([M[j][0] - M[i][0], M[j][2] - M[i][2]]); d = d / max(float(np.hypot(*d)), 1e-6); M[j][0] = round(M[j][0] + float(d[0]) * .02, 3); M[j][2] = round(M[j][2] + float(d[1]) * .02, 3)
    raise SystemExit('mats still overlap')
print('mats moved apart in %d steps' % settle(E['deck_mat']))
f = W + 'build/props/placements_v4.json'; json.dump(E, open(f + '.tmp', 'w'), separators=(',', ':')); os.replace(f + '.tmp', f); print({n: len(v) for n, v in E.items()})
if __name__ == '__main__' and 'js' in sys.argv:
    f = W + 'site/js/scene_data_v4.js'; s = open(f).read(); a = s.index('export const EXTRA = {'); b = s.index('};', a) + 2; T = lambda v: '[' + ','.join('%g' % q for q in v) + ']'; H = '// written by build/props/v3/place_v4.py from the scan of the bath and the photographs\n'
    s = s[:a].replace(H, '') + H + 'export const EXTRA = {\n' + ''.join('  %s: [%s],\n' % (n, ', '.join(T(v) for v in E[n])) for n in E) + '};' + s[b:]
    open(f + '.tmp.mjs', 'w').write(s); assert os.system('node --check ' + f + '.tmp.mjs') == 0; os.replace(f + '.tmp.mjs', f); print('scene_data_v4.js written')
