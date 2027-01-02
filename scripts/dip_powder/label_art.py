"""Draw the four dip-powder labels as signed-distance masks.

Every number was measured from flattened photos of the real jars: `u` runs around the jar wall and
`z` runs up it, both in lid radii. Each mask stores distance to the ink edge (0.5 = edge), so the
print stays sharp at any camera distance.

    python scripts/dip_powder/label_art.py [--fonts DIR]
"""
import argparse, json, math, os, sys
sys.path.append(os.path.expandvars(r'%APPDATA%\Python\Python314\site-packages'))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'textures', 'products', 'dip_powder')
WIN = 'C:/Windows/Fonts/'
DENSITY = 2600      # finished pixels per lid radius
SS = 2              # drawing supersample
SPREAD = 10         # finished pixels from edge value 0.5 to 0 or 1


class Art:
    """One ink layer covering u0..u1 by z0..z1."""

    def __init__(self, u0, u1, z0, z1, density=DENSITY):
        self.box, self.k = (u0, u1, z0, z1), density * SS
        self.size = (round((u1 - u0) * density) * SS, round((z1 - z0) * density) * SS)
        self.im = Image.new('L', self.size, 0)

    def px(self, p):
        return ((p[0] - self.box[0]) * self.k, (self.box[3] - p[1]) * self.k)

    def poly(self, pts, ink=255):
        ImageDraw.Draw(self.im).polygon([self.px(p) for p in pts], fill=ink)

    def rect(self, u0, u1, z0, z1, ink=255):
        self.poly([(u0, z0), (u1, z0), (u1, z1), (u0, z1)], ink)

    def ellipse(self, u, z, ru, rz=None, ink=255):
        rz = ru if rz is None else rz
        a, b = self.px((u - ru, z + rz)), self.px((u + ru, z - rz))
        ImageDraw.Draw(self.im).ellipse([*a, *b], fill=ink)

    def stroke(self, pts, width, ink=255, cap='round'):
        """Constant-width pen along a polyline."""
        p = np.array([self.px(q) for q in pts]); r = width * self.k / 2; d = ImageDraw.Draw(self.im)
        for a, b in zip(p[:-1], p[1:]):
            v = b - a; L = np.hypot(*v)
            if L < 1e-6: continue
            n = np.array([-v[1], v[0]]) / L * r
            d.polygon([tuple(a + n), tuple(b + n), tuple(b - n), tuple(a - n)], fill=ink)
        for q in (p if cap == 'round' else p[1:-1]):
            d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=ink)

    def paste(self, mask, u0, u1, z0, z1, ink=255):
        """Fit a grey mask into a box of the label."""
        a, b = self.px((u0, z1)), self.px((u1, z0)); w, h = round(b[0] - a[0]), round(b[1] - a[1])
        m = mask.resize((max(w, 1), max(h, 1)), Image.LANCZOS); self.im.paste(ink, (round(a[0]), round(a[1])), m)

    def text(self, s, font, u0, u1, base, cap, weight=0.0, track=0.0, up=False, ink=255, ref='H'):
        """Set a line so its ink spans u0..u1 with capitals from `base` to `base + cap`.

        `weight` fattens (+) or thins (-) the strokes, in lid radii. `up` turns the line to read
        bottom to top; u0..u1 is then its z span and base/cap run along -u.
        """
        f = ImageFont.truetype(font, 1000); x, glyphs = 0.0, []
        for i, c in enumerate(s):
            glyphs.append((c, x)); x += f.getlength(s[i:i + 2]) - f.getlength(s[i + 1:i + 2]) + track * 1000
        g = Image.new('L', (int(x) + 800, 2200), 0); d = ImageDraw.Draw(g)
        for c, gx in glyphs: d.text((400 + gx, 1500), c, font=f, fill=255, anchor='ls')
        top = 1500 - f.getbbox(ref, anchor='ls')[1] * -1; b = g.getbbox()
        sy = cap * self.k / (1500 - top); span = abs(u1 - u0) * self.k; sx = span / (b[2] - b[0])
        w = weight * self.k; pad = int(abs(w) + 4)
        g = g.crop(b); g = g.resize((max(1, round(g.width * sx)), max(1, round(g.height * sy))), Image.LANCZOS)
        if w:
            big = Image.new('L', (g.width + 2 * pad, g.height + 2 * pad), 0); big.paste(g, (pad, pad))
            g = Image.fromarray(((sdf(np.asarray(big) > 127) + w).clip(-.5, .5) * 255 + 127.5).astype(np.uint8))
        else: pad = 0
        rise = (1500 - b[1]) * sy                               # ink top above the baseline, pixels
        if up:
            g = g.transpose(Image.ROTATE_90); x0, y0 = self.px((base, u1)); self.im.paste(ink, (round(x0 - rise - pad), round(y0 - pad)), g)
        else:
            x0, y0 = self.px((u0, base)); self.im.paste(ink, (round(x0 - pad), round(y0 - rise - pad)), g)

    def save(self, name):
        a = np.asarray(self.im); d = sdf(a > 127)
        d = cv2.resize(d, None, fx=1 / SS, fy=1 / SS, interpolation=cv2.INTER_AREA) / SS
        v = np.clip(d / SPREAD * .5 + .5, 0, 1); os.makedirs(OUT, exist_ok=True)
        cv2.imwrite(os.path.join(OUT, name + '.png'), (v * 65535).astype(np.uint16))
        return dict(file=name + '.png', box=[round(b, 5) for b in self.box], px=[d.shape[1], d.shape[0]])


def sdf(mask):
    m = mask.astype(np.uint8)
    return (cv2.distanceTransform(m, cv2.DIST_L2, cv2.DIST_MASK_PRECISE) - cv2.distanceTransform(1 - m, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)).astype(np.float32)


def arc(u, z, ru, rz, a0, a1, n=64):
    a = np.radians(np.linspace(a0, a1, n)); return list(zip(u + ru * np.cos(a), z + rz * np.sin(a)))


# ---------------------------------------------------------------- Pyramid: black ink
def pyramid():
    X, Z = (lambda x: x / 900 - 1.35 - .003), (lambda y: 1.19 - y / 900)
    a = Art(-.90, .50, .28, .98); ar = WIN + 'arial.ttf'
    a.text('PYR', ar, X(816), X(1146), Z(417), (417 - 295) / 900, weight=.0006)
    a.text('ID', ar, X(1483), X(1620), Z(414), (414 - 293) / 900, weight=.0006)
    # interlocked triangle mark, in pixels from the first apex (right) and the foot line (up)
    Q = lambda pts, dx=0: a.poly([(X(1249 + dx + x), Z(414 - y)) for x, y in pts])
    Q([(0, 153), (87.2, 0), (56.3, 0), (0, 96.8), (-42.2, 26.4), (-5.6, 26.4), (12.9, 59), (28.1, 36), (10.1, 0), (-89.4, 0)])
    for dx in (65.3, 130.6): Q([(0, 153), (87.2, 0), (56.3, 0), (-1.2, 98.5), (-15.8, 81.6), (-29.3, 104)], dx)
    a.text('Dipping Powder', ar, X(850), X(1551), Z(588), (588 - 520) / 900, weight=.0014, ref='D')
    a.text('2 OZ (volume)', ar, X(931), X(1503), Z(757), (757 - 697) / 900, weight=.0002, ref='Z')
    a.text('FOR PROFESSIONAL', ar, Z(795), Z(225), X(490), 38 / 900, weight=.0016, up=True)
    a.text('USE ONLY', ar, Z(645), Z(370), X(556), 37 / 900, weight=.0016, up=True)
    return {'pyramid_ink': a.save('pyramid_ink')}


# ---------------------------------------------------------------- MNS Gel USA
def mns():
    """Only the small print on the back. The silver logo on the front is raised metal, built in jars.py."""
    b = Art(-.80, .80, .06, 1.0); f = WIN + 'arial.ttf'
    def line(s, z, cap=.040, u=-.62, k=1.0):
        w = ImageFont.truetype(f, 1000).getlength(s) / 716 * cap * k; b.text(s, f, u, u + w, z, cap)
    for s, z in (('For professional use only', .865), ('Pour usage professionnel seulement', .785), ('Solo para uso profesional', .705), ('Ingredients: Titanium Dioxide, Benzoyl', .575), ('Peroxide, Acrylic Ester Polymer, Organically', .495), ('Processed Pigments', .415)): line(s, z)
    # flammable-style box and recycling loop
    b.rect(-.60, -.505, .275, .365); b.poly([(-.5525, .352), (-.530, .318), (-.538, .292), (-.567, .292), (-.575, .318)], 0)
    c, r = (-.40, .318), .040
    for k in range(3):
        t = 90 + 120 * k; p = arc(*c, r, r, t - 48, t + 34, 24); b.stroke(p, .016, cap='flat')
        e, d = np.array(p[-1]), math.radians(t + 34 + 90); tip = e + .026 * np.array([math.cos(d), math.sin(d)]); n = .017 * np.array([math.cos(math.radians(t + 34)), math.sin(math.radians(t + 34))])
        b.poly([tuple(tip), tuple(e + n), tuple(e - n)])
    line('MNS GEL USA', .175, .046, -.60)
    return {'mns_back': b.save('mns_back')}


# ---------------------------------------------------------------- DND DC
def dc_mark(a, X, Z, letters=True):
    """Gold logo in flattened-wall pixels: a round D and C beside the small ambigram DND."""
    t = 45                                                        # pen width
    y0, y1, xl, xr = 127, 442, 1097, 1369; r = (y1 - y0) / 2; cy = (y0 + y1) / 2
    P = lambda pts, ink=255: a.poly([(X(x), Z(y)) for x, y in pts], ink)
    ring = lambda cx, R, a0, a1, n=160: [(cx + R * math.cos(q), cy - R * math.sin(q)) for q in np.radians(np.linspace(a0, a1, n))]
    P([(xl, y1), (xl, y0)] + ring(xr - r, r, 90, -90)); P([(xl + t, y1 - t), (xl + t, y0 + t)] + ring(xr - r, r - t, 90, -90), 0)
    P(ring(1543, 157, 34, 326) + ring(1543, 157 - t, 326, 34))
    if not letters: return
    # DND reads upward; the top D is the lower one turned 180 degrees, so it reads both ways
    xa, xb, s, h = 960, 1073, 20, 96; w = (xb - xa) / 2; m = (xa + xb) / 2; k = h - w * .92; q = np.linspace(0, math.pi, 64)
    for yb, d in ((441, 1), (123, -1)):
        P([(m - w, yb), (m + w, yb)] + [(m + w * math.cos(v), yb - d * (k + (h - k) * math.sin(v))) for v in q])
        P([(m - w + s, yb - d * s), (m + w - s, yb - d * s)] + [(m + (w - s) * math.cos(v), yb - d * (k + (h - k - s) * math.sin(v))) for v in q], 0)
    yt, yb = 231, 333
    P([(xa, yt), (xb, yt), (xb, yt + s), (xa, yt + s)]); P([(xa, yb - s), (xb, yb - s), (xb, yb), (xa, yb)])
    P([(xa, yb), (xa, yb - s * 1.45), (xb, yt), (xb, yt + s * 1.45)])


def digit(a, c, x0, x1, y0, y1, X, Z, pen=18.5):
    """One Gill-style figure drawn with a round pen to fill x0..x1: 0, 1, 3 or 9, as on the real sticker."""
    r = pen / 2; top, bot = y0 + r, y1 - r; l, e = x0 + r, x1 - r; cx = (l + e) / 2; w = (e - l) / 2
    P = lambda px, py: (X(px), Z(py)); arc_ = lambda cx, cy, rx, ry, a0, a1: [P(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in np.radians(np.linspace(a0, a1, 90))]
    if c == '0': a.stroke(arc_(cx, (top + bot) / 2, w, (bot - top) / 2, 0, 360), pen / 900)
    elif c == '1': a.stroke([P(cx, top), P(cx, bot)], pen / 900)
    elif c == '9':
        ry = w * 1.0; cy = top + ry; a.stroke(arc_(cx, cy, w, ry, 0, 360), pen / 900)
        a.stroke([P(e - (e - l) * .62 * f ** 1.55, cy + (bot - cy) * f) for f in np.linspace(0, 1, 40)], pen / 900)
    elif c == '3':
        j = top + (bot - top) * .46; r1, r2 = (j - top) / 2, (bot - j) / 2; w1 = (e - l) * .43
        a.stroke(arc_(l + (e - l) * .42, top + r1, w1, r1, -152, 80) + [P(l + (e - l) * .34, j)] + arc_(l + (e - l) * .42, j + r2, (e - l) * .58, r2, -86, 142), pen / 900)


def dnd(fonts):
    X, Z = (lambda x: x / 900 - 1.35 + .003), (lambda y: 1.21 - y / 900)
    g = Art(-.33, .54, .69, 1.10); dc_mark(g, X, Z)
    n = Art(-.45, .62, .22, .65)
    n.text('DIP POWDER', fonts + '/texgyrebonum-regular.otf', X(868), X(1730), Z(629), (629 - 531) / 900, weight=-.0003, ref='D')
    gil = fonts + '/GilliusADFNo2-Regular.otf'
    n.text('WT:1.6oz (45 g)', gil, X(1070), X(1515), Z(775), 50 / 900, weight=.0004, ref='T')
    n.text('U.S.A.', gil, X(1197), X(1378), Z(865), 52 / 900, weight=.0010, ref='U')
    # purple sticker around the cap: white lettering plus the blue ombre patch
    X2, Z2 = (lambda x: x / 900 - 1.35), (lambda y: 1.7143 - y / 900)
    s = Art(-.92, 1.05, 1.21, 1.62)
    k, kx = 124 / 315, .358                                       # the logo again, squeezed to the sticker lettering
    for x0 in (454, 1016): dc_mark(s, lambda x, x0=x0: X2(x0 + (x - 960) * kx), lambda y: Z2(203 + (y - 127) * k))
    for c, x0, x1 in (('0', 752, 826), ('0', 838, 908), ('3', 916, 980), ('0', 1290, 1362), ('0', 1371, 1441), ('3', 1449, 1514),
                      ('0', 1592, 1666), ('1', 1702, 1722), ('9', 1748, 1826), ('0', 1866, 1938), ('0', 1949, 2019), ('3', 2028, 2096)):
        digit(s, c, x0, x1, 203, 327, X2, Z2)
    s.text('OMBRE', fonts + '/GilliusADFNo2-Bold.otf', X2(1766), X2(1928), Z2(170), 38 / 900, ref='B')
    return {'dnd_foil': g.save('dnd_foil'), 'dnd_ink': n.save('dnd_ink'), 'dnd_sticker': s.save('dnd_sticker'),
            'dnd_sticker_layout': dict(band=[X2(400), X2(2150), Z2(443), Z2(97)], blue=[X2(1562), X2(1845)], seam=X2(1553))}


# ---------------------------------------------------------------- OPI: white ink
def opi(fonts):
    """Read from the front pack shot, where the lettering sits flat: 637 px per lid radius across, 663 up."""
    X, Z = (lambda x: (x - 1003) / 637), (lambda y: 1.1954 - (y - 1051) / 663)
    a = Art(-.68, .68, .22, 1.10)
    # O: Didone oval, heavy sides and hairline top and bottom
    def oval(cx, cy, rx, ry, p, n=160): return [(X(cx + rx * math.copysign(abs(math.cos(t)) ** (2 / p), math.cos(t))), Z(cy + ry * math.copysign(abs(math.sin(t)) ** (2 / p), math.sin(t)))) for t in np.linspace(0, 2 * math.pi, n)]
    a.poly(oval(785, 1225, 84, 93.5, 2.06)); a.poly(oval(785, 1225, 44.5, 87, 2.32), 0)
    for cx in (923, 1169): a.ellipse(X(cx), Z(1229), 16.7 / 637, 16.7 / 663)
    # P
    a.rect(X(962), X(1052), Z(1140), Z(1135)); a.rect(X(962), X(1052), Z(1315), Z(1309)); a.rect(X(985), X(1028), Z(1313), Z(1137))
    bowl = [(1026, 1135), (1064, 1135)] + [(1064 + 60 * math.sin(t), 1183.5 - 48.5 * math.cos(t)) for t in np.linspace(0, math.pi, 80)] + [(1026, 1232)]
    a.poly([(X(x), Z(y)) for x, y in bowl]); hole = [(1028, 1140.5), (1055, 1140.5)] + [(1055 + 27.5 * math.sin(t) ** .9, 1183.7 - 43.2 * math.cos(t)) for t in np.linspace(0, math.pi, 80)] + [(1028, 1227)]
    a.poly([(X(x), Z(y)) for x, y in hole], 0)
    # I
    a.rect(X(1217), X(1305), Z(1140), Z(1135)); a.rect(X(1217), X(1305), Z(1315), Z(1309)); a.rect(X(1240), X(1282), Z(1313), Z(1137))
    a.rect(X(711), X(1299), Z(1352), Z(1348.5))
    h, hc = fonts + '/texgyreheros-regular.otf', fonts + '/texgyreheroscn-'
    a.text('POWDER', h, X(710), X(1305), Z(1480), 95 / 663, weight=-.0018, ref='E', track=.012)
    a.text('PERFECTION', h, X(709), X(1300), Z(1565), 67 / 663, weight=-.0012, ref='E', track=.014)
    a.text('COLOR POWDER / POUDRE DE COULEUR', hc + 'bold.otf', X(644), X(1377), Z(1633), 31.5 / 663, ref='E', track=.045)
    # "PROUDRE" is how OPI prints it on the jar
    a.text('DIPPING SYSTEM / SYSTEME DE PROUDRE ET RESINE', hc + 'regular.otf', X(603), X(1417), Z(1676), 27.5 / 663, weight=-.0009, ref='E', track=.045)
    return {'opi_ink': a.save('opi_ink')}


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--fonts', default=os.path.join(ROOT, 'references', 'dip_powder', 'fonts')); o = p.parse_args()
    meta = dict(spread=SPREAD, density=DENSITY); meta.update(pyramid()); meta.update(mns()); meta.update(dnd(o.fonts)); meta.update(opi(o.fonts))
    json.dump(meta, open(os.path.join(OUT, 'labels.json'), 'w'), indent=1); print({k: v.get('px') if isinstance(v, dict) else v for k, v in meta.items()})
