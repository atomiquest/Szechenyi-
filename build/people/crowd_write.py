"""Writes the list of guests into the page's data. The file is only replaced when node can load the result and finds everybody and every other export."""
import json, os, subprocess, sys
W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..')) + '/'
HEAD = """// Everybody who stays where he is: { figure: [[x, z, facing, height offset, scale, room, mirrored], ...] }, made by build/people/crowd_place.py.
// m*, w*: in the water, d*: on the deck and the terraces. room: metres that a visitor keeps away, mirrored: 1 = left and right exchanged.
"""


def write(A, copy=None):
    src = W + 'site/js/scene_data_v4.js'; dst = copy or src; s = open(src).read(); order = sorted(A, key=lambda n: ('dmw'.index(n[0]), int(n[1:])))      # the deck first: ray tracing looks out for the first 128 only, and only these stand on lightmapped ground
    js = 'export const BATHERS = {\n' + ''.join(f"  {n}: {json.dumps(A[n]).replace(' ', '').replace('],[', '], [')},\n" for n in order) + '};'
    a = s.index('\n// Everybody') + 1 if '\n// Everybody' in s else s.index('\nexport const BATHERS = {') + 1; b = s.index('\n};', s.index('export const BATHERS = {', a)) + 3; n = s[:a] + HEAD + js + s[b:]; t = W + 'site/js/_crowd_check.tmp.mjs'; open(t, 'w').write(n)
    try: r = subprocess.run(['node', '--input-type=module', '-e', f"const m = await import('{t}'); console.log(JSON.stringify([Object.keys(m).sort(), Object.fromEntries(Object.entries(m.BATHERS).map(([k, l]) => [k, l.length]))]))"], capture_output=True, text=True)
    finally: os.remove(t)
    if r.returncode: sys.exit('NOT written, node cannot load the result:\n' + r.stderr[-800:])
    names, count = json.loads(r.stdout); miss = {'VIEWS', 'BATHERS', 'EXTRA', 'SCANS', 'LIGHTMAPS'} - set(names)
    if miss or count != {k: len(l) for k, l in A.items()}: sys.exit(f'NOT written: missing {miss}, people {count}')
    open(dst + '.tmp', 'w').write(n); os.replace(dst + '.tmp', dst); print('written', dst, sum(count.values()), 'guests')
