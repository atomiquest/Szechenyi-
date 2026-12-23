"""python3 build.py part NAME[,NAME] : makes parts/NAME.pkl ; python3 build.py glb : writes props_v3.glb from all parts + the older models that stay"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))
import sys, os, time, pickle, importlib, traceback; import kit
D = os.path.dirname(os.path.abspath(__file__)); PD = D + '/parts'; os.makedirs(PD, exist_ok=True)
NEW = {  # node name in the page: module.function
 'triton_group_l': 'tritons.triton_group_l',
 'triton_group_r': 'tritons.triton_group_r',      # sculpted in ../tritons.py (maps and pickle, about 4 minutes)
 'lamp': 'metal.lamp', 'lamp_half': 'metal.lamp_half', 'shower_post': 'metal.shower_post', 'terrace_lamp': 'metal.terrace_lamp', 'wall_lantern': 'metal.wall_lantern', 'stair_rail': 'metal.stair_rail', 'swim_rail': 'metal.swim_rail',
 'urn': 'stone.urn', 'fountain_tiered': 'stone.fountain_tiered', 'planter_tiered': 'stone.planter_tiered',
 'bench_iron': 'yardiron.bench_iron', 'chair_iron': 'yardiron.chair_iron', 'tree_guard': 'yardiron.tree_guard', 'lounger': 'yardiron.lounger', 'lounger_up': 'yardiron.lounger_up', 'guard_podium': 'rails.guard_podium', 'whirl_walls': 'rails.whirl_walls', 'table_iron': 'yardiron.table_iron', 'bin_dome': 'yardiron.bin_dome', 'bin_ribbed': 'yardiron.bin_ribbed', 'ash_post': 'yardiron.ash_post', 'stanchion': 'yardiron.stanchion', 'roof_ladder': 'yardiron.roof_ladder', 'roof_hooks': 'yardiron.roof_hooks', 'flood_pair': 'yardiron.flood_pair', 'flood_pair_off': 'yardiron.flood_pair_off', 'vent_elbow': 'yardiron.vent_elbow', 'sat_dish': 'yardiron.sat_dish', 'lightning_rod': 'yardiron.lightning_rod', 'wall_speakers': 'yardiron.wall_speakers', 'cable_run': 'yardiron.cable_run',
 'towel_rack_a': 'fabric.towel_rack_a', 'towel_rack_b': 'fabric.towel_rack_b', 'towel_rack_c': 'fabric.towel_rack_c', 'bench_towels_a': 'fabric.bench_towels_a', 'bench_towels_b': 'fabric.bench_towels_b', 'bench_towels_c': 'fabric.bench_towels_c', 'bench_towels_d': 'fabric.bench_towels_d', 'chair_towels_a': 'fabric.chair_towels_a', 'chair_towels_b': 'fabric.chair_towels_b', 'chair_towels_c': 'fabric.chair_towels_c', 'chair_towels_d': 'fabric.chair_towels_d', 'table_towels': 'fabric.table_towels', 'lounger_stack': 'fabric.lounger_stack',
 'fence_bar_unit': 'rails.fence_bar_unit', 'fence_post': 'rails.fence_post', 'fence_half': 'rails.fence_half', 'fence_swim_r': 'rails.fence_swim_r', 'fence_swim_l': 'rails.fence_swim_l', 'lamp_base': 'rails.lamp_base', 'broken_pier': 'rails.broken_pier', 'skyline_dome': 'rails.skyline_dome', 'rules_board': 'signs.rules_board',
 'wall_sign': 'signs.wall_sign', 'wall_sign_left': 'signs.wall_sign_left', 'info_sign': 'signs.info_sign', 'menu_board': 'signs.menu_board', 'chalk_stand': 'signs.chalk_stand', 'rail_plate': 'signs.rail_plate', 'small_plate': 'signs.small_plate', 'wall_clock': 'signs.wall_clock', 'life_buoy': 'signs.life_buoy', 'life_buoy_post': 'signs.life_buoy_post', 'pole_hook': 'signs.pole_hook', 'guard_chair': 'signs.guard_chair', 'chess_board': 'signs.chess_board', 'deck_mat': 'signs.deck_mat',
 'statue_thermal': 'leda2.final',      # Leda, sculpted in ../leda2.py (numbers in leda2_data.npz; writes its two maps itself, about 5 minutes)
 'venus_group': 'venus.final', 'statue_leisure': 'bather2.final',      # sculpted in ../venus.py (writes its pickle and maps itself, 2-3 minutes)
 'oleander': 'plants.oleander_pot', 'conifer': 'plants.conifer', 'xmas_tree': 'plants.xmas_tree', 'tree_bare': 'plants.tree_bare', 'tree_bare_wide': 'plants.tree_bare_wide', 'pot_shrub': 'plants.pot_shrub', 'tub_shrub': 'plants.tub_shrub'}
OLD = ['pavilion', 'flood_ground', 'slippers', 'towel']
def part(n):
    mod, fn = NEW[n].split('.'); t = time.time(); r = getattr(importlib.import_module(mod), fn)(); m, o = r if isinstance(r, tuple) else (r, {}); p = r if isinstance(r, kit.Part) else kit.finish(n, m, **o); f = PD + '/' + n + '.pkl'; pickle.dump(p, open(f + '.tmp', 'wb')); os.replace(f + '.tmp', f)
    print('%-18s %6d tris %s %s %s %.1f s' % (n, p.tris, p.lo.round(2), p.hi.round(2), {k: len(v['I']) // 3 for k, v in p.prims.items()}, time.time() - t), flush=True)
def glb():
    old = kit.read_glb(ROOT+'/build/bake/props_new.glb'); P = []; miss = []
    for n in OLD + [n for n in NEW if n in old and not os.path.exists(PD + '/' + n + '.pkl')]:      # a new model that is still being made: the older one stands in for it
        if n not in old: miss.append(n); continue
        p = kit.Part(n); p.prims = {m: dict(P=d['P'].astype('<f4'), N=d['N'].astype('<f4'), U=d['U'].astype('<f4'), C=d['C'], I=d['I'].astype('<u4')) for m, d in old[n].items()}; p.tris = sum(len(d['I']) // 3 for d in p.prims.values()); P.append(p)
    for n in NEW:
        f = PD + '/' + n + '.pkl'
        if os.path.exists(f): P.append(pickle.load(open(f, 'rb')))
        elif n not in old: miss.append(n)
    sys.path.insert(0, D + '/../../arch'); import oneplane        # a sign 1 mm before its board, a face doubled: they flicker. The hidden face is cut away (build/arch/oneplane.py); pairs left: build/arch/coplanar.py
    def cut(p):
        try: return oneplane.part(p, print)
        except Exception as e: print('  %s: not cut (%s)' % (p.name, e)); return 0.
    print('faces in one plane: %.0f cm2 taken away' % (1e4 * sum(cut(p) for p in P)))
    import coarse, rails; Q = [q for q in (coarse.coarse(p) for p in P) if q is not None]; P += Q
    for n, f in rails.RT.items(): q = kit.finish(n + '_rt', f(), angle=40, ao=None); q.prims['iron_green']['C'] *= .8; P.append(q)
    out = next((a for a in sys.argv[2:] if a.endswith('.glb')), D + '/props_v3.glb'); s = kit.write_glb(out, P); print('%s %.1f MB, %d nodes, missing %s' % (out, s / 1e6, len(P), miss)); return P      # python3 build.py glb [OUT.glb]
if __name__ == '__main__':
    if sys.argv[1] == 'part':
        for n in (NEW if sys.argv[2] == 'all' else sys.argv[2].split(',')):
            try: part(n)
            except Exception: print('FAILED', n); traceback.print_exc()
    else:
        for p in glb(): print('%-18s %6d %s' % (p.name, p.tris, ' '.join(p.prims)))
