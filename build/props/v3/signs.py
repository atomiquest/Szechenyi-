"""Lettering atlas (signs.webp, 1024 x 1024, own neutral texts) and everything that uses it: boards, pictograms, buoys, chess."""
from kit import *
from metal import rod, bar, lathe_on, G, K, BR
from stone import revolve, disc
from yardiron import plank, PLANK
S = 1024
# atlas cells in pixels: x0, y0, x1, y1 (y down)
CELL = dict(wall=(0, 0, 640, 420), wall_l=(0, 422, 640, 842), info=(0, 846, 118, 1022), menu=(122, 846, 302, 1022), poster=(648, 628, 1016, 895), chalk=(306, 846, 436, 1022), chess=(440, 846, 612, 1018), rail=(648, 0, 1016, 188), buoy=(648, 196, 1016, 262), clock=(648, 272, 888, 512), white=(900, 272, 940, 312), blue=(944, 272, 984, 312), exit=(648, 520, 1016, 620), nosmoke=(900, 320, 1016, 512), rules=(624, 900, 812, 1022))
def atlas(path):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    A = 2; im = Image.new('RGB', (S * A, S * A), (236, 237, 236)); d = ImageDraw.Draw(im); I = '/usr/share/fonts/opentype/inter/Inter-%s.otf'; f = lambda n, w='Medium': ImageFont.truetype(I % w, int(n * A)); T = lambda x, y, s, sz, w='Medium', c=(24, 26, 34), a='la': d.text((x * A, y * A), s, font=f(sz, w), fill=c, anchor=a); box_ = lambda x0, y0, x1, y1, c, r=0: d.rounded_rectangle([x0 * A, y0 * A, x1 * A, y1 * A], r * A, fill=c); line = lambda pts, w, c: d.line([(x * A, y * A) for x, y in pts], fill=c, width=int(w * A), joint='curve'); circ_ = lambda x, y, r, c: d.ellipse([(x - r) * A, (y - r) * A, (x + r) * A, (y + r) * A], fill=c); ring = lambda x, y, r, w, c: d.ellipse([(x - r) * A, (y - r) * A, (x + r) * A, (y + r) * A], outline=c, width=int(w * A))
    INK = (26, 28, 38); PALE = (150, 153, 160); BLUE = (18, 52, 104)
    def swimmer(x, y, k, c): circ_(x + 17 * k, y - 7 * k, 6 * k, c); line([(x - 20 * k, y + 2 * k), (x - 3 * k, y - 8 * k), (x + 8 * k, y + 2 * k)], 5 * k, c); [line([(x + (-24 + 8 * i) * k, y + (12 + 3 * (i % 2) + 9 * j) * k) for i in range(7)], 3 * k, c) for j in (0, 1)]
    def sitter(x, y, k, c): circ_(x - 4 * k, y - 18 * k, 6 * k, c); line([(x - 5 * k, y - 9 * k), (x - 8 * k, y + 8 * k), (x + 10 * k, y + 8 * k), (x + 12 * k, y + 22 * k)], 6 * k, c); line([(x - 22 * k, y + 14 * k), (x + 6 * k, y + 14 * k)], 4 * k, c); [line([(x + (14 + 7 * j) * k + 3 * k * math.sin(i * 1.6), y - 4 * k - i * 5 * k) for i in range(5)], 2.5 * k, c) for j in (0, 1)]
    def wall(y0, left):
        box_(0, y0, 640, y0 + 420, (240, 241, 241))
        for i, g in enumerate((swimmer, sitter)): box_(20, y0 + 28 + i * 122, 120, y0 + 134 + i * 122, (206, 208, 211), 6); box_(24, y0 + 32 + i * 122, 116, y0 + 130 + i * 122, (240, 241, 241), 5); g(70, y0 + (82 if i == 0 else 84) + i * 122, 1.35, INK)
        T(146, y0 + 28, 'Indoor pools', 40, 'SemiBold', INK); T(146, y0 + 78, 'Beltéri medencék', 40, 'Regular', PALE)
        for i, (e, h) in enumerate((('Saunas', 'Szaunák'), ('Lockers', 'Öltözők'), ('Palm house', 'Pálmaház'), ('Café', 'Kávézó'))): yy = y0 + 152 + i * 62; T(146, yy, e, 40, 'SemiBold', INK); w = d.textlength(e, font=f(40, 'SemiBold')) / A; T(146 + w + 11, yy, '/ ' + h, 40, 'Regular', PALE)
        s = 1 if not left else -1; cx = 70; cy = y0 + 338; line([(cx - 44 * s, cy), (cx + 36 * s, cy)], 17, BLUE); line([(cx + 0 * s, cy - 46), (cx + 42 * s, cy), (cx + 0 * s, cy + 46)], 19, BLUE)
    wall(0, False); wall(422, True)
    # blue rule board: six pictograms
    x0, y0, x1, y1 = CELL['info']; box_(x0, y0, x1, y1, (240, 241, 242)); [box_(x0 + 7 + i * 53, y0 + 7, x0 + 58 + i * 53, y1 - 7, (16, 44, 88)) for i in (0, 1)]; W = (236, 239, 244)
    for j in range(3):
        for i in range(2):
            a, b = x0 + 9 + i * 53, y0 + 10 + j * 52; box_(a, b, a + 47, b + 50, (40, 80, 134), 2); cx, cy = a + 23.5, b + 25
            if (i, j) == (0, 0): line([(cx - 14, cy + 4), (cx - 6, cy - 4), (cx + 8, cy - 4), (cx + 12, cy - 13)], 5, W); [line([(cx + q, cy - 2), (cx + q, cy + 14)], 4, W) for q in (-6, 7)]; line([(cx + 9, cy - 12), (cx + 16, cy - 10)], 4, W)
            if (i, j) == (1, 0): box_(cx - 13, cy - 8, cx + 13, cy + 10, W, 3); circ_(cx, cy + 1, 6, (34, 74, 128)); box_(cx - 5, cy - 12, cx + 5, cy - 7, W)
            if (i, j) == (0, 1): ring(cx, cy - 3, 11, 4, W); box_(cx - 2, cy - 12, cx + 2, cy + 6, W); line([(cx - 13, cy + 15), (cx + 13, cy + 15)], 4, W)
            if (i, j) == (1, 1): line([(cx - 14, cy + 6), (cx + 13, cy + 6)], 5, W); line([(cx + 9, cy + 2), (cx + 12, cy - 5), (cx + 8, cy - 12)], 3, W); box_(cx + 8, cy + 3, cx + 14, cy + 9, (210, 60, 50))
            if (i, j) == (0, 2): circ_(cx, cy - 8, 8, W); line([(cx - 12, cy + 16), (cx - 9, cy + 4), (cx + 9, cy + 4), (cx + 12, cy + 16)], 7, W)
            if (i, j) == (1, 2): circ_(cx, cy - 2, 12, W); box_(cx - 14, cy, cx + 14, cy + 6, (34, 74, 128)); line([(cx - 12, cy + 12), (cx, cy + 9), (cx + 12, cy + 12)], 4, W)
            if (i, j) in ((0, 0), (1, 0), (1, 1)): line([(cx - 18, cy + 18), (cx + 18, cy - 18)], 3.2, (214, 58, 48))
    # poster of the café in a dark frame
    x0, y0, x1, y1 = CELL['menu']; box_(x0, y0, x1, y1, (20, 34, 26)); box_(x0 + 5, y0 + 5, x1 - 5, y0 + 128, (44, 66, 40))
    for i in range(60): q = (i * 37) % 168; r = (i * 53) % 118; circ_(x0 + 8 + q, y0 + 8 + r, 3 + (i % 4), [(58, 92, 40), (84, 128, 44), (30, 50, 30), (120, 158, 50)][i % 4])
    im.paste(im.crop([x0 * A, y0 * A, x1 * A, (y0 + 128) * A]).filter(ImageFilter.GaussianBlur(5 * A)), (x0 * A, y0 * A)); d = ImageDraw.Draw(im)
    circ_(x0 + 58, y0 + 70, 36, (236, 226, 204)); circ_(x0 + 58, y0 + 70, 29, (92, 50, 24)); circ_(x0 + 58, y0 + 70, 22, (150, 96, 52)); line([(x0 + 92, y0 + 60), (x0 + 106, y0 + 66), (x0 + 104, y0 + 80), (x0 + 90, y0 + 82)], 6, (236, 226, 204)); [line([(x0 + 44 + 14 * k + 3 * math.sin(i * 1.3), y0 + 30 - i * 5) for i in range(5)], 2.4, (220, 222, 214)) for k in range(3)]
    T(x0 + 134, y0 + 20, 'CAFÉ', 24, 'ExtraBold', (240, 236, 220), 'ma'); T(x0 + 134, y0 + 48, 'KÁVÉZÓ', 13, 'SemiBold', (214, 206, 176), 'ma'); [box_(x0 + 112, y0 + 72 + i * 12, x0 + (166 - (i * 17) % 16), y0 + 77 + i * 12, (226, 222, 204)) for i in range(4)]
    box_(x0, y0 + 128, x1, y1, (24, 48, 34)); T(x0 + 90, y0 + 135, 'Hot tea · Soup · Lángos', 12.5, 'SemiBold', (232, 232, 220), 'ma'); T(x0 + 90, y0 + 154, 'Open until 20:00', 11, 'Medium', (190, 200, 180), 'ma')
    # wide poster on the terrace wall
    x0, y0, x1, y1 = CELL['poster']; box_(x0, y0, x1, y1, (22, 40, 28))
    for i in range(110): q = (i * 97) % 356; r = (i * 53) % 206; circ_(x0 + 6 + q, y0 + 6 + r, 5 + (i % 7), [(58, 92, 40), (84, 128, 44), (30, 50, 30), (128, 166, 54), (24, 44, 30)][i % 5])
    im.paste(im.crop([x0 * A, y0 * A, x1 * A, (y0 + 214) * A]).filter(ImageFilter.GaussianBlur(8 * A)), (x0 * A, y0 * A)); d = ImageDraw.Draw(im); CR = (238, 228, 206); cx, cy = x0 + 104, y0 + 122
    circ_(cx, cy + 6, 84, (28, 46, 30)); circ_(cx, cy, 72, CR); circ_(cx, cy, 59, (84, 46, 24)); circ_(cx, cy, 47, (156, 100, 56)); circ_(cx - 12, cy - 12, 20, (182, 126, 78)); line([(cx + 68, cy - 18), (cx + 96, cy - 6), (cx + 92, cy + 20), (cx + 64, cy + 24)], 12, CR); [line([(cx - 28 + 28 * k + 5 * math.sin(i * 1.3), cy - 72 - i * 7) for i in range(5)], 4, (226, 228, 220)) for k in range(3)]
    T(x0 + 282, y0 + 34, 'CAFÉ', 52, 'ExtraBold', (244, 240, 226), 'ma'); T(x0 + 282, y0 + 94, 'KÁVÉZÓ', 26, 'SemiBold', (220, 212, 184), 'ma'); [box_(x0 + 216, y0 + 140 + i * 17, x0 + (344 - (i * 37) % 40), y0 + 147 + i * 17, (228, 224, 208)) for i in range(4)]
    box_(x0, y0 + 214, x1, y1, (18, 42, 30)); T((x0 + x1) / 2, y0 + 221, 'Hot tea · Soup · Lángos', 22, 'SemiBold', (236, 236, 224), 'ma')
    # chalk board
    x0, y0, x1, y1 = CELL['chalk']; box_(x0, y0, x1, y1, (26, 32, 30)); T(x0 + 65, y0 + 12, 'MENU', 22, 'Bold', (226, 228, 220), 'ma'); line([(x0 + 20, y0 + 40), (x0 + 110, y0 + 41)], 1.4, (200, 204, 196))
    for i, (a, b) in enumerate((('Tea', '890'), ('Mulled wine', '1490'), ('Goulash soup', '2490'), ('Lángos', '1990'), ('Pretzel', '790'), ('Hot chocolate', '1290'))): T(x0 + 9, y0 + 52 + i * 19, a, 12, 'Medium', (216, 219, 210)); T(x1 - 9, y0 + 52 + i * 19, b, 12, 'Medium', (232, 214, 150), 'ra')
    x0, y0, x1, y1 = CELL['chess']; box_(x0, y0, x1, y1, (92, 58, 34)); n = (x1 - x0 - 12) / 8
    for i in range(8):
        for j in range(8): d.rectangle([(x0 + 6 + i * n) * A, (y0 + 6 + j * n) * A, (x0 + 6 + (i + 1) * n) * A - 1, (y0 + 6 + (j + 1) * n) * A - 1], fill=(226, 208, 168) if (i + j) % 2 == 0 else (84, 50, 30))
    # plate on the railing, buoy text, small plates, clock
    x0, y0, x1, y1 = CELL['rail']; box_(x0, y0, x1, y1, (242, 243, 243)); swimmer(x0 + 66, y0 + 78, 1.95, BLUE); T(x0 + 140, y0 + 24, 'Swimming pool', 28, 'SemiBold', BLUE); T(x0 + 140, y0 + 60, 'Úszómedence', 26, 'Regular', (90, 100, 124)); T(x0 + 140, y0 + 106, '26–28 °C   0.8–1.7 m', 21, 'SemiBold', BLUE); T(x0 + 140, y0 + 138, 'Swimming cap required', 18, 'Medium', (190, 44, 38))
    x0, y0, x1, y1 = CELL['buoy']; box_(x0, y0, x1, y1, (238, 238, 236)); T((x0 + x1) / 2, y0 + 10, 'BUDAPEST', 46, 'Bold', (28, 42, 88), 'ma')
    x0, y0, x1, y1 = CELL['white']; box_(x0 - 3, y0 - 3, x1 + 3, y1 + 3, (240, 241, 241)); x0, y0, x1, y1 = CELL['blue']; box_(x0 - 1, y0 - 3, x1 + 3, y1 + 3, BLUE)
    x0, y0, x1, y1 = CELL['clock']; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; box_(x0, y0, x1, y1, (244, 243, 236)); k = 2.05
    for i in range(12): q = i * math.pi / 6; r0, w = (41, 5) if i % 3 == 0 else (46, 2.6); line([(cx + math.sin(q) * r0 * k, cy - math.cos(q) * r0 * k), (cx + math.sin(q) * 53 * k, cy - math.cos(q) * 53 * k)], w * k, (24, 24, 26))
    line([(cx + 6 * k, cy - 3 * k), (cx - 27 * k, cy + 14 * k)], 4.5 * k, (20, 20, 22)); line([(cx - 2 * k, cy + 10 * k), (cx + 8 * k, cy - 44 * k)], 3 * k, (20, 20, 22)); circ_(cx, cy, 4.5 * k, (20, 20, 22))
    x0, y0, x1, y1 = CELL['exit']; box_(x0, y0, x1, y1, (20, 110, 62)); T(x0 + 20, y0 + 20, 'Kijárat · Exit', 48, 'SemiBold', (240, 246, 240))
    x0, y0, x1, y1 = CELL['nosmoke']; box_(x0, y0, x1, y1, (242, 243, 242)); cx, cy = (x0 + x1) / 2, y0 + 62; box_(cx - 34, cy - 5, cx + 26, cy + 6, (40, 40, 44)); box_(cx + 28, cy - 5, cx + 36, cy + 6, (206, 90, 40)); ring(cx, cy, 48, 9, (196, 34, 34)); line([(cx - 32, cy + 32), (cx + 32, cy - 32)], 9, (196, 34, 34)); T(cx, y0 + 122, 'No smoking', 17, 'SemiBold', INK, 'ma'); T(cx, y0 + 146, 'Tilos a dohányzás', 12, 'Medium', INK, 'ma')
    # rules of the swimming pool, on the railing of the leisure side (his shows such a board; the words are our own)
    x0, y0, x1, y1 = CELL['rules']; box_(x0 - 3, y0 - 3, x1 + 3, y1 + 2, (242, 243, 243)); T(x0 + 9, y0 + 8, 'Pool rules', 15, 'Bold', INK); T(x0 + 93, y0 + 11, 'Medencerend', 11, 'Regular', PALE)
    [box_(x0 + 9, y0 + 31 + 6 * i, x0 + (150, 128)[i], y0 + 33 + 6 * i, (150, 154, 162)) for i in (0, 1)]; Q = (74, 80, 92)
    for i in range(4):
        cx, cy = x0 + 28 + i * 44, y0 + 64; box_(cx - 16, cy - 14, cx + 16, cy + 14, (220, 223, 227), 3)
        if i == 0: circ_(cx - 1, cy - 4, 4, Q); line([(cx - 1, cy + 1), (cx - 1, cy + 11)], 5, Q); [line([(cx - 9 + 5 * k, cy - 12), (cx - 10 + 5 * k, cy - 8)], 1.6, Q) for k in range(5)]
        if i == 1: circ_(cx, cy, 8, Q); box_(cx - 9, cy + 1, cx + 9, cy + 4, (220, 223, 227)); line([(cx - 11, cy + 9), (cx - 4, cy + 7), (cx + 4, cy + 9), (cx + 11, cy + 7)], 2, Q)
        if i == 2: circ_(cx + 5, cy - 8, 3, Q); line([(cx - 8, cy + 9), (cx - 1, cy + 3), (cx + 2, cy - 3), (cx + 9, cy + 1)], 3, Q); line([(cx + 1, cy + 3), (cx + 6, cy + 10)], 3, Q)
        if i == 3: circ_(cx - 7, cy - 2, 3, Q); line([(cx + 8, cy - 9), (cx, cy - 6), (cx - 6, cy + 3)], 3, Q); line([(cx - 11, cy + 9), (cx - 4, cy + 7), (cx + 4, cy + 9), (cx + 11, cy + 7)], 2, Q)
        if i > 1: ring(cx, cy, 13, 2, (196, 40, 38)); line([(cx - 9, cy + 9), (cx + 9, cy - 9)], 2, (196, 40, 38))
    [box_(x0 + 10 + i * 19, y0 + 91, x0 + 23 + i * 19, y0 + 104, (40, 46, 60) if i % 3 else (18, 52, 104), 2) for i in range(9)]; [circ_(x0 + 16.5 + i * 19, y0 + 97.5, 3, (242, 243, 243)) for i in range(9)]; box_(x0 + 9, y0 + 111, x0 + 118, y0 + 113, (150, 154, 162))
    im = im.resize((S, S), Image.LANCZOS); im.save(path, quality=92, method=6); return im
def quad(m, cell, P, col=(1, 1, 1), inset=0.):
    """textured rectangle: P = lower left, lower right, upper right, upper left"""
    x0, y0, x1, y1 = CELL[cell]; e = 1.5 + inset; u = np.array([(x0 + e, y1 - e), (x1 - e, y1 - e), (x1 - e, y0 + e), (x0 + e, y0 + e)]) / S; V = np.asarray(P, float); f = np.array([[0, 1, 2], [0, 2, 3]]); m.add(V, f, u[f], 'sign', np.tile(col, (4, 1)))
def panel(m, cell, w, h, at=(0, 0, 0), R=None, z=0.): R = np.eye(3) if R is None else R; V = np.array([(-w, -h, z), (w, -h, z), (w, h, z), (-w, h, z)]) @ np.asarray(R).T + np.asarray(at, float); quad(m, cell, V)
P_ = lambda p, c: np.ones((len(p[0]), 3)) * np.asarray(c)
def add(m, p, mat, c=None): m.add(*p, mat, None if c is None else P_(p, c))
def _wallsign(cell):
    m = Mesh(); add(m, box((0, 0, .032), (1.0, .66, .014), ch=.003), 'paint', (.80, .81, .81)); panel(m, cell, .993, .653, z=.0475)
    for x in (-.8, .8): add(m, box((x, 0, .010), (.022, .69, .010), ch=.002), 'roof_zinc')
    return m, dict(angle=35, ao=(24, .2, False))
def wall_sign(): return _wallsign('wall')
def wall_sign_left(): return _wallsign('wall_l')
def info_sign():
    """blue board with white pictograms on a small steel stand"""
    m = Mesh(); w, h, y = .325, .485, .62; T = rot('x', -7); at = (0, y, 0)
    add(m, xf(box((0, 0, 0), (w, h, .012), ch=.003), T, at), 'paint', (.80, .81, .82)); panel(m, 'info', w - .006, h - .006, at, T, .0135); add(m, xf(box((0, 0, -.0135), (w - .02, h - .02, .001), ch=.0004), T, at), 'paint', (.30, .31, .32))
    for x in (-.24, .24): m.add(*tube(np.array([(x, .28, .02), (x, .03, .055), (x, .012, .15)]), .011, 7, up=(1, 0, 0)), 'roof_zinc'); m.add(*tube(np.array([(x, .60, -.02), (x, .03, -.18), (x, .012, -.24)]), .011, 7, up=(1, 0, 0)), 'roof_zinc')
    m.add(*rod((-.24, .10, .046), (.24, .10, .046), .009, 6), 'roof_zinc'); return m, dict(angle=35, ao=(32, .3, True))
def menu_board():
    """wide poster of the café on the terrace wall, green shelf below it; origin on the wall, middle of the poster"""
    m = Mesh(); w, h = .60, .435; add(m, box((0, 0, .014), (w, h, .014), ch=.003), 'paint', (.020, .024, .022)); panel(m, 'poster', w - .008, h - .008, z=.0290)
    add(m, box((0, -h - .125, .125), (w + .02, .016, .125), ch=.005), 'paint', (.022, .052, .040)); add(m, box((0, -h - .20, .012), (w + .02, .075, .012), ch=.004), 'paint', (.020, .046, .036))
    for x in (-.42, .42): q = poly(np.array([(0, -h - .143), (.21, -h - .143), (0, -h - .33)]), x - .010, x + .010); add(m, (q[0][:, [2, 1, 0]], q[1][:, ::-1], q[2][:, ::-1]), 'paint', (.018, .040, .032))
    return m, dict(angle=35, ao=(24, .2, False))
def chalk_stand():
    """folding chalk board in a red-brown frame (right of the portal)"""
    m = Mesh(); rng = np.random.default_rng(2)
    for s in (1, -1):
        T = rot('y', 0 if s > 0 else 180) @ rot('x', -10); at = lambda p: xf(p, T, (0, .78, s * .150)); c = PLANK * .8
        for q in (box((-.335, 0, 0), (.028, .78, .013), ch=.004), box((.335, 0, 0), (.028, .78, .013), ch=.004), box((0, .755, 0), (.31, .028, .013), ch=.004), box((0, -.42, 0), (.31, .028, .013), ch=.004)): add(m, at(q), 'wood_door', np.clip(c * rng.uniform(.8, 1), 0, 1))
        add(m, at(box((0, .165, -.004), (.31, .565, .005), ch=.001)), 'paint', (.02, .026, .024))
        quad(m, 'chalk', np.array([(-.305, -.395, .0025), (.305, -.395, .0025), (.305, .725, .0025), (-.305, .725, .0025)]) @ T.T + [0, .78, s * .150])
    for x in (-.33, .33): m.add(*rod((x, .30, -.225), (x, .30, .225), .005, 5), K)
    return m, dict(angle=35, ao=(32, .3, True))
def rail_plate():
    """plate wired to a railing; origin = foot of the railing, plate in front of the bars"""
    m = Mesh(); add(m, box((0, .56, .040), (.42, .215, .004), ch=.0015), 'paint', (.78, .79, .79)); quad(m, 'rail', [(-.415, .35, .0447), (.415, .35, .0447), (.415, .77, .0447), (-.415, .77, .0447)])
    for x in (-.36, .36):
        for y in (.40, .72): m.add(*rod((x, y, .0), (x, y, .046), .005, 5, (0, 1, 0)), 'roof_zinc')
    return m, dict(angle=35, ao=(24, .15, False))
def rules_board():
    """white board 1.0 x .65 m wired to the pool side of a railing; origin = foot of the railing, board in front of the bars, its top as high as the handrail"""
    m = Mesh(); y = .445; add(m, box((0, y, .040), (.50, .325, .004), ch=.0015), 'paint', (.80, .81, .81)); quad(m, 'rules', [(-.496, y - .321, .0447), (.496, y - .321, .0447), (.496, y + .321, .0447), (-.496, y + .321, .0447)])
    for x in (-.43, .43):
        for q in (.17, .72): m.add(*rod((x, q, .0), (x, q, .046), .005, 5, (0, 1, 0)), 'roof_zinc')
    return m, dict(angle=35, ao=(24, .15, False))
def small_plate():
    """'no smoking' plate on a wall or pedestal; origin on the wall, middle"""
    m = Mesh(); add(m, box((0, 0, .006), (.13, .215, .006), ch=.002), 'paint', (.78, .79, .79)); panel(m, 'nosmoke', .127, .212, z=.0125); return m, dict(angle=35, ao=None)
def wall_clock():
    """square clock .8 m of the Francsek wing: white face, dark frame; origin on the wall, middle"""
    m = Mesh(); w = .40; add(m, box((0, 0, .035), (w, w, .035), ch=.008), 'paint', (.03, .032, .035)); panel(m, 'clock', w - .035, w - .035, z=.0712)
    for c, s in (((0, w - .017, .078), (w, .018, .010)), ((0, -w + .017, .078), (w, .018, .010)), ((-w + .017, 0, .078), (.018, w, .010)), ((w - .017, 0, .078), (.018, w, .010))): add(m, box(c, s, ch=.004), 'paint', (.035, .037, .040))
    return m, dict(angle=35, ao=(24, .15, False))
def _buoy(m, y=0., z=0.):
    R, r = .285, .072; n, k = 40, 10; V = []; C = []
    for i in range(n):
        a = i * 2 * math.pi / n
        for j in range(k): b = j * 2 * math.pi / k; V.append(((R + r * math.cos(b)) * math.sin(a), y + (R + r * math.cos(b)) * math.cos(a), z + .085 + r * .72 * math.sin(b))); C.append((.72, .075, .030) if (i % 10) in (4, 5, 6) else (.80, .80, .78))
    F = []
    for i in range(n):
        for j in range(k): a, b, c, d = i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k; F += [(a, b, c), (a, c, d)]
    V = np.array(V); F = np.array(F); F = F if signed_volume(V - V.mean(0), F) > 0 else F[:, ::-1]; m.add(V, F, boxuv(V, F), 'paint', np.array(C)); q = []
    for i in range(33): a = i * 2 * math.pi / 32; g = R + .078 + .030 * abs(math.sin(2 * a)); q.append((g * math.sin(a + math.pi / 4), y + g * math.cos(a + math.pi / 4), z + .085))
    add(m, tube(np.array(q), .0065, 5), 'paint', (.62, .56, .42))
    for s in (1, -1): b = np.array([(-.115, .235, 0), (.115, .235, 0), (.105, .315, 0), (-.105, .315, 0)]) if s > 0 else np.array([(-.105, -.315, 0), (.105, -.315, 0), (.115, -.235, 0), (-.115, -.235, 0)]); quad(m, 'buoy', b + [0, y, z + .1405])
    m.add(*tube(np.array([(0, y + .335, z + .02), (0, y + .345, z + .10), (0, y + .375, z + .16), (0, y + .41, z + .165)]), .009, 6, up=(1, 0, 0)), 'roof_zinc')
def life_buoy():
    """ring buoy with grab line on a board; origin on the wall or railing, middle"""
    m = Mesh(); _buoy(m); add(m, box((0, 0, .012), (.045, .42, .012), ch=.003), 'paint', (.72, .73, .72)); return m, dict(angle=45, ao=(32, .2, False))
def life_buoy_post():
    m = Mesh(); _buoy(m, 1.20, .03); m.add(*rod((0, 0, 0), (0, 1.72, 0), .024, 9), 'iron_white'); m.add(*lathe([(.13, 0), (.13, .012), (.05, .022), (.03, .05)], 14), 'iron_white'); return m, dict(angle=45, ao=(32, .3, True))
def pole_hook():
    """long rescue pole with a loop, hung on two hooks; along x, origin on the wall, middle"""
    m = Mesh(); m.add(*rod((-1.6, 0, .06), (1.5, 0, .06), .015, 7), 'steel'); m.add(*tube([(1.5 + .20 - .20 * math.cos(t), .20 * math.sin(t), .06) for t in np.linspace(0, 5.6, 17)], .009, 6), 'steel')
    for x in (-1.0, .9): m.add(*tube(np.array([(x, .02, 0), (x, -.02, .03), (x, -.022, .07), (x, .015, .085)]), .007, 6, up=(1, 0, 0)), K)
    return m, dict(angle=45, ao=None)
def guard_chair():
    """high chair of the pool attendant: white tube frame, slatted seat, three steps"""
    m = Mesh(); rng = np.random.default_rng(3); W = 'iron_white'; r = .019
    for s in (-1, 1): m.add(*rod((s * .40, 0, .50), (s * .28, 1.50, .16), r, 8), W); m.add(*tube(np.array([(s * .40, 0, -.50), (s * .28, 1.50, -.22), (s * .27, 2.10, -.33)]), r, 8, up=(1, 0, 0)), W); m.add(*tube(np.array([(s * .285, 1.46, .17), (s * .285, 1.72, .16), (s * .285, 1.74, .10), (s * .275, 1.745, -.26)]), .015, 7, up=(1, 0, 0)), W); m.add(*rod((s * .372, .35, .42), (s * .372, .35, -.435), .013, 7), W)
    for y, z in ((.38, .414), (.74, .332), (1.10, .251)): w = .40 - y * .08; plank(m, (0, y, z + .02), (w, .012, .055), rng, col=np.array([.95, .9, .85]), mat='wood_white')
    for z in (-.40, .40): m.add(*rod((-.37, .35, z * 1.05), (.37, .35, z * 1.05), .013, 7), W)
    for i in range(5): plank(m, (0, 1.50, -.17 + i * .085), (.30, .010, .036), rng, col=np.array([1., 1, 1]), mat='wood_white')
    for y in (1.72, 1.84, 1.96): plank(m, (0, y, -.255 - (y - 1.5) * .18), (.285, .040, .009), rng, rot('x', -10), col=np.array([1., 1, 1]), mat='wood_white')
    return m, dict(angle=40, ao=(32, .4, True))
def chess_board():
    """a game in progress on the pool rim: board .42 m, turned pieces"""
    m = Mesh(); rng = np.random.default_rng(12); s = .21; add(m, box((0, .011, 0), (s, .011, s), ch=.003), 'wood_door', (.7, .6, .55)); quad(m, 'chess', [(-s + .003, .0225, s - .003), (s - .003, .0225, s - .003), (s - .003, .0225, -s + .003), (-s + .003, .0225, -s + .003)]); q = (2 * s - .03) / 8
    H_ = dict(p=.046, r=.050, n=.056, b=.064, q=.074, k=.082)
    def piece(c, r, k, white):
        h = H_[k]; b = .0145 if k == 'p' else .0170; pr = [(b, 0), (b, .004), (b * .78, .008), (b * .42, h * .30), (b * .34, h * .58), (b * .62, h * .62), (b * .36, h * .66)] + dict(p=[(b * .55, h * .80), (b * .42, h * .94), (0, h)], r=[(b * .66, h * .72), (b * .70, h * .98), (b * .45, h), (0, h * .93)], n=[(b * .60, h * .80), (b * .45, h * .98), (0, h)], b=[(b * .50, h * .78), (b * .30, h * .92), (0, h)], q=[(b * .70, h * .90), (b * .30, h * .94), (0, h)], k=[(b * .66, h * .86), (b * .22, h * .90), (b * .20, h), (0, h)])[k]
        x = (c - 3.5) * q; z = (3.5 - r) * q; add(m, xf(lathe(pr, 8), rot('y', rng.uniform(0, 45)), (x + rng.normal(0, .0015), .0225, z + rng.normal(0, .0015))), 'paint', (.72, .60, .40) if white else (.030, .020, .016))
    W = [(0, 0, 'r'), (2, 0, 'b'), (4, 0, 'k'), (3, 1, 'q'), (5, 2, 'n'), (2, 2, 'n'), (0, 1, 'p'), (1, 1, 'p'), (3, 3, 'p'), (4, 3, 'p'), (5, 1, 'p'), (6, 1, 'p'), (7, 1, 'p'), (5, 0, 'r')]; B = [(0, 7, 'r'), (4, 7, 'k'), (3, 7, 'q'), (5, 5, 'n'), (2, 5, 'n'), (6, 6, 'b'), (0, 6, 'p'), (1, 6, 'p'), (3, 5, 'p'), (4, 4, 'p'), (5, 6, 'p'), (6, 5, 'p'), (7, 6, 'p'), (7, 7, 'r')]
    [piece(*w, True) for w in W]; [piece(*b, False) for b in B]
    for i, (k, wh) in enumerate((('p', True), ('b', False), ('p', False))): x, z = s + .035 + .02 * i, -.05 + .055 * i; add(m, xf(lathe([(.0145, 0), (.0145, .004), (.006, .014), (.005, .027), (.008, .036), (0, .046)], 8), t=(x, 0, z)), 'paint', (.72, .60, .40) if wh else (.03, .02, .016))
    return m, dict(angle=45, ao=(24, .06, True))
def deck_mat():
    """rubber mat of the barefoot paths, 1.50 x .95 m, ribbed, slightly worn; dark blue-grey (scan). Not brighter: at dusk the wet setts are hardly brighter than this, and the mats must stay the darker of the two"""
    m = Mesh(); n = 15; V = []; w, l = .475, .75
    for i in range(n): x = -l + 2 * l * i / (n - 1); add(m, cube((x * .965, .0085, 0), (l / (n - 1) * .72, .0045, w - .012)), 'rubber', (.034, .040, .052))
    add(m, cube((0, .0035, 0), (l, .0035, w)), 'rubber', (.025, .029, .038)); return m, dict(angle=30, ao=None)
