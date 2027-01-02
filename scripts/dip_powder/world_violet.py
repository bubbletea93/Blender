"""The world of DND DC 003, Blue Violet.

Violet: a fat, inflated violet with its face to the lens. Blue: a glass butterfly at the jar's shoulder. The jar stands in a
tufted cushion. Violet things gather on the left, blue ones on the right, and the shade itself is in between: a jelly lobe that
runs from one to the other, a swoosh of cobalt lacquer, a plush pink heart (violets are blue, says the rhyme), pearls and bubbles.
"""

from math import cos, pi, radians, sin

import numpy as np
from mathutils import Vector

import jelly as J
from backdrop import Wire
from worlds import Piece

# from the shade's violet to its blue, and pink and cream as the light notes
GRAPE, VIOLET, LILAC = (74, 24, 160), (120, 62, 220), (184, 136, 252)
COBALT, AZURE, AQUA = (22, 52, 206), (58, 120, 246), (64, 190, 255)
CREAM, PINK, ROSE = (255, 244, 230), (255, 160, 220), (246, 110, 176)


def build(tray):
    violet(tray("violet"))
    butterfly(tray("butterfly"))
    seat(tray("cushion"))
    swoosh(tray("swoosh"))

    # big and deep behind the jar, violet at one end and blue at the other
    glow = J.fade(J.jelly("Violet jelly", VIOLET, deep=(170, 130, 250), rough=0.18, clear=0.84, density=0.04), (142, 78, 240), (92, 124, 255), 0.25, 0.85)
    o = J.solid("Lobe", lambda P: J.melt(0.22, J.lump(P, (-0.62, 0, 0.22), (0.92, 0.70, 0.92)), J.lump(P, (0.50, 0.1, 0.30), (0.78, 0.62, 0.66)), J.lump(P, (0.72, 0.1, -0.62), (0.66, 0.60, 0.70))),
                (-1.9, -1.1, -1.7), (1.8, 1.1, 1.5), glow, tray("lobe"), step=0.034)
    J.attribute(o, "along", (J.points(o)[:, 0] + 1.5) / 3.0)

    cream = J.rubber("Cream rubber", CREAM, edge=(255, 226, 236))
    J.solid("Bean", lambda P: J.melt(0.16, J.lump(P, (-0.42, 0, 0.10), (0.60, 0.50, 0.52)), J.lump(P, (0.48, 0, -0.10), (0.50, 0.44, 0.42))), (-1.3, -0.8, -0.9), (1.3, 0.8, 0.9), cream, tray("bean"), step=0.03)

    c = tray("heart")
    core = J.puff("Heart", J.heart(1.0), 0.95, J.rubber("Heart, inside", PINK), c, step=0.03)
    J.fur("Heart hair", core, J.plush("Heart plush", PINK, tip=(255, 216, 240)), c, count=110000, length=0.20, droop=0.06, curl=0.24, clump=0.25)

    J.ball("Glitter ball", J.glitter("Blue violet glitter", (104, 84, 232), flake=(222, 214, 255), edge=(170, 150, 255), fade_from=(-0.9, 0.5)), tray("glitter ball"))
    J.ball("Bubble", J.bubble("Bubble"), tray("bubble"))
    J.ball("Pearl", J.pearl("Cream pearl", CREAM), tray("pearl"))
    J.ball("Blue ball", J.vinyl("Blue vinyl", AZURE, edge=(150, 200, 255)), tray("blue ball"))
    J.ball("Pink ball", J.vinyl("Pink vinyl", ROSE, edge=(255, 190, 224)), tray("pink ball"))
    J.cut_stone("Gem", J.gem("Pink stone", (255, 120, 200)), tray("gem"))
    J.sparkle("Sparkle", J.glint(), tray("sparkle"))


def pillow(name, line, thick, mat, c, lift=lambda x, z: 0 * x, plump=0.6):
    """A fat pillow in the shape of a closed outline (x, z), its middle moved away from the lens by lift(x, z).

    The outline is carried inwards as a sum of waves that die out towards the middle, so the skin has no ripple anywhere and
    each pillow gets one clean highlight. "inside" is 0 at the rim and 1 in the middle.
    """
    w = line[:, 0] + 1j * line[:, 1]
    if (np.roll(w, -1) * w.conj()).imag.sum() < 0:          # clockwise it would come out inside out
        w = w[::-1]
    m = np.arange(-24, 25)
    waves = np.fft.fft(w)[m] / len(w)

    def patch(u, v):
        out, turn = np.hypot(u, v)[..., None], np.arctan2(v, u)[..., None]
        at = (waves * out ** np.abs(m) * np.exp(1j * m * turn)).sum(-1)
        return at.real, lift(at.real, at.imag), at.imag

    o = J.shell(name, patch, thick, mat, c, rings=96, segments=160, plump=plump)
    V, _ = J.globe(96, 160)
    J.attribute(o, "inside", 1 - np.hypot(V[:, 0], V[:, 1]))
    return o


# ---------------------------------------------------------------- the violet
def violet(c):
    """Five heart-shaped petals as a violet has them: two standing up behind, one to each side, a broad one below with fine lines."""
    upper, side, lower = petal_skin("Violet, upper petals"), petal_skin("Violet, side petals"), petal_skin("Violet, lower petal", 0.56, lines=3)
    half = [(0.13, -0.05), (0.26, 0.09), (0.40, 0.33), (0.49, 0.59), (0.485, 0.81), (0.37, 0.955), (0.19, 1.005)]
    for name, turn, long, wide, thick, back, skin in (
        ("Upper petal, left", -26, 1.00, 1.06, 0.56, 0.20, upper), ("Upper petal, right", 24, 1.03, 1.06, 0.56, 0.10, upper),
        ("Side petal, left", -98, 0.96, 1.08, 0.58, 0.02, side), ("Side petal, right", 98, 0.96, 1.08, 0.58, 0.03, side),
        ("Lower petal", 180, 1.02, 1.30, 0.62, -0.08, lower),
    ):
        line = J.outline([(0, -0.10), *half, (0, 0.925), *[(-x, z) for x, z in reversed(half)]]) * (wide, long)
        # the roots dive into the throat, the lips roll back
        o = pillow(name, line, thick, skin, c, lambda x, z: 0.24 * np.exp(-(x * x + z * z) / 0.06) + 0.18 * J.ease(np.hypot(x, z) / long, 0.45, 1.2))
        P = J.points(o)
        J.attribute(o, "along", np.hypot(P[:, 0], P[:, 2]) / long)
        J.attribute(o, "angle", np.arctan2(P[:, 0], P[:, 2]))
        o.rotation_euler, o.location = (0, radians(turn), 0), (0, back, 0)
    J.ball("Middle", J.glitter("Gold glitter", (226, 150, 40), flake=(255, 226, 150), size=0.009, edge=(255, 206, 110)), c, 0.135, (0, -0.15, 0.01), stretch=(1, 0.9, 0.96))
    J.ball("Behind the middle", upper, c, 0.30, (0, 0.22, 0), stretch=(1, 0.5, 1))      # no gaps to look through


def petal_skin(name, pale=0.0, lines=0):
    """Glossy vinyl, deep violet at the root and lilac at the lip. pale: how far a pale throat reaches; lines: how many fine dark lines run out of it on each side."""
    m = J.vinyl(name, LILAC, rough=0.18)
    w, q = Wire(m.node_tree), m.node_tree.nodes["Principled BSDF"].inputs
    far, off = w.new("Attribute"), w.new("Attribute")
    far.attribute_name, off.attribute_name = "along", "angle"
    r, a = far.outputs["Fac"], off.outputs["Fac"]
    tone = J.rgb(GRAPE)
    if pale:                                                # it runs out along the middle of the petal, like a tongue
        tongue = w.math("MULTIPLY", r, w.math("ADD", 1.0, w.math("MULTIPLY", 0.9, w.math("MULTIPLY", a, a))))
        tone = w.mix(w.smooth(tongue, 0.10, pale), J.rgb((255, 246, 236)), tone)
    tone = w.mix(w.smooth(r, 0.30, 1.05), tone, J.rgb(LILAC))
    if lines:
        k = w.math("ROUND", w.math("DIVIDE", a, 0.19))
        aside = w.math("MULTIPLY", w.math("ABSOLUTE", w.math("SUBTRACT", a, w.math("MULTIPLY", k, 0.19))), r)
        end = w.math("SUBTRACT", 0.74, w.math("MULTIPLY", w.math("ABSOLUTE", k), 0.08))      # the middle one is the longest
        wide = w.math("MULTIPLY", w.math("MULTIPLY", 0.034, r), w.smooth(r, end, 0.30))
        line = w.math("MULTIPLY", w.smooth(aside, wide, w.math("SUBTRACT", w.math("MULTIPLY", wide, 0.5), 0.0005)), w.math("LESS_THAN", w.math("ABSOLUTE", k), lines + 0.5))
        tone = w.mix(line, tone, J.rgb((100, 48, 178)))
    w.put(tone, q["Base Color"])
    return m


# ---------------------------------------------------------------- the butterfly
def butterfly(c):
    """Seen from above with its wings open: four fat glass wings, cobalt at the rim and clear blue inside, a plump body with a furry chest, two curled feelers."""
    glass = J.jelly("Wing glass", AQUA, rough=0.05, clear=0.62, density=0)
    q = glass.node_tree.nodes["Principled BSDF"].inputs
    q["Thin Film Thickness"].default_value, q["Thin Film IOR"].default_value = 430, 1.5
    q["Subsurface Scale"].default_value = 0.10              # the wings are thin: any deeper and the lamp behind them bleaches the blue
    J.fade(glass, COBALT, AQUA, 0.04, 0.62, by="inside")
    fore = [(0.04, 0.12), (0.24, 0.44), (0.56, 0.78), (0.90, 0.92), (1.10, 0.76), (1.08, 0.44), (0.88, 0.16), (0.50, -0.02), (0.12, -0.06)]
    hind = [(0.04, 0.06), (0.38, 0.08), (0.74, -0.02), (0.90, -0.30), (0.82, -0.62), (0.56, -0.82), (0.32, -0.72), (0.16, -0.42), (0.05, -0.12)]
    for way in (1, -1):
        for name, line, thick, back in (("Hind wing", hind, 0.34, 0.05), ("Fore wing", fore, 0.38, -0.05)):
            o = pillow(name, J.outline(line) * (way, 1), thick, glass, c, lambda x, z: 0.10 * x * x)
            o.rotation_euler, o.location = (0, 0, radians(-24 * way)), (0.05 * way, back, 0)      # half raised, as if about to fly
    blue, pearl = J.lacquer("Body lacquer", COBALT, edge=(90, 140, 255)), J.pearl("Feeler pearl", CREAM)
    rings = lambda z: 1 + 0.05 * np.cos(2 * pi * z / 0.13)       # three soft rings round the tail
    tail = lambda P: J.lump(P / np.stack([rings(P[..., 2])] * 2 + [np.ones_like(P[..., 2])], -1), (0, 0, -0.16), (0.150, 0.145, 0.36))
    J.solid("Body", lambda P: J.melt(0.03, tail(P), J.lump(P, (0, 0, 0.40), 0.135)), (-0.3, -0.3, -0.7), (0.3, 0.3, 0.7), blue, c, step=0.014).location = (0, -0.10, 0)
    chest = J.ball("Chest", J.rubber("Chest, inside", PINK), c, 0.165, (0, -0.11, 0.17), stretch=(1.0, 0.95, 0.88), rings=32, segments=48)
    J.fur("Chest hair", chest, J.plush("Chest plush", (255, 206, 230), tip=(255, 240, 248)), c, count=30000, length=0.085, droop=0.06, curl=0.22, clump=0.25)
    t = np.linspace(0, 1, 40)
    for way in (1, -1):
        turn = 0.42 + 0.35 * t + 5.6 * t**3.2                   # nearly straight, then a curl outwards
        path = np.array((0.06, 0.48)) + np.cumsum(np.stack([np.sin(turn), np.cos(turn)], 1) * (0.026 * (1 - 0.62 * t))[:, None], 0)
        J.tube("Feeler", np.c_[path[:, 0] * way, np.full(40, -0.12), path[:, 1]], 0.024, blue, c, rows=200, ring=20)
        J.ball("Feeler tip", pearl, c, 0.074, (path[-1, 0] * way, -0.12, path[-1, 1]), rings=32, segments=48)


# ---------------------------------------------------------------- the swoosh
def swoosh(c):
    """Cobalt lacquer that starts in a fat round drop before the cushion, turns over on the right and runs up behind the jar, close to its wall. Modelled round the jar's axis."""
    way = [(2, 1.74, -0.46, 0.22), (14, 1.76, -0.50, 0.20), (28, 1.78, -0.46, 0.24), (45, 1.77, -0.33, 0.31), (64, 1.65, -0.05, 0.37), (88, 1.48, 0.38, 0.41), (112, 1.43, 0.78, 0.36), (136, 1.38, 1.06, 0.28)]

    def cross(s, a):                                        # a band that leans back in front, so its face catches the window, and lies flat at the side
        lean, flat = radians(58) * (1 - J.ease(s, 0.30, 0.66)), 0.88 - 0.42 * J.ease(s, 0.02, 0.26) * (1 - J.ease(s, 0.80, 0.98))
        return flat / np.sqrt((flat * np.cos(a - lean)) ** 2 + np.sin(a - lean) ** 2)

    J.tube("Swoosh", [(r * sin(radians(a)), -r * cos(radians(a)), z) for a, r, z, _ in way], [w for *_, w in way], J.fade(J.lacquer("Cobalt lacquer", COBALT), COBALT, (92, 136, 255), 0.40, 1.0), c, rows=420, ring=96, bulge=cross)


# ---------------------------------------------------------------- the seat
def seat(c):
    """A tufted cushion: square with very round corners, a pearl in every dip, piped, and pressed in by the jar's foot at z = 0."""
    half, high, low, seam, wide, tall, k = 1.46, 0.80, 0.18, -0.66, 0.74, 0.57, 3.0
    # following the cloth from the middle of the top down to the seam: how far out it is, how high, and how much cloth lies behind
    a = np.linspace(pi / 2, 0, 400)
    out, up = half * np.cos(a) ** (2 / k), high * np.sin(a) ** (2 / k)
    run = np.concatenate([[0], np.cumsum(np.hypot(np.diff(out), np.diff(up)))])
    size = lambda x, y: (x**4 + y**4) ** 0.25

    def spot(i, j):                                         # where button (i, j) sits on the unbuttoned cushion, and how far along the cloth that is
        X, Y = (i + j) * wide / 2, (i - j) * tall / 2
        m = np.maximum(size(X, Y), 1e-6)
        r = np.interp(m, run, out)
        return X / m * r, Y / m * r, seam + np.interp(m, run, up), m

    def sewn(i, j):                                         # 1 where there is a button: not under the jar and not down on the seam
        x, y, _, m = spot(i, j)
        return (np.hypot(x, y) > 1.08) & (m < run[-1] - 0.12)

    def plain(P):                                           # the cushion before it is buttoned, and how far a point is up its side
        r, tall_ = np.maximum(size(P[..., 0], P[..., 1]), 1e-6), np.where(P[..., 2] > seam, high, low)
        q, t = r / half, np.abs(P[..., 2] - seam) / tall_
        turn = np.arctan2(t ** (k / 2), q ** (k / 2))
        return ((q**k + t**k) ** (1 / k) - 1) / np.sqrt((np.cos(turn) / half) ** 2 + (np.sin(turn) / tall_) ** 2), turn, r

    def field(P):
        body, turn, r = plain(P)
        s = np.interp(-turn, -a, run) / r
        i, j = P[..., 0] * s / wide + P[..., 1] * s / tall, P[..., 0] * s / wide - P[..., 1] * s / tall      # whole numbers are buttons, the lines between them valleys
        u, v = i - np.round(i), j - np.round(j)
        side, along = (u + v) * wide / 2, (u - v) * tall / 2
        far = np.hypot(side, along)
        plump = (np.abs(np.sin(pi * i) * np.sin(pi * j)) ** 2 + 0.035) ** 0.32
        # every button pulls the cloth into a dip with little gathers round it; both have died out where the next button takes over
        gathers = 0.012 * np.cos(10 * np.arctan2(along, side)) * J.ease(far, 0.07, 0.13) * (1 - J.ease(far, 0.13, 0.22))
        tuck = 0.15 * (1 - plump) + (0.10 * (1 - J.ease(far, 0, 0.20)) + gathers) * sewn(np.round(i), np.round(j))
        calm = J.ease(np.hypot(P[..., 0], P[..., 1]), 0.92, 1.06) * J.ease(turn, 0.02, 0.30) * (P[..., 2] > seam)      # smooth where the jar sits and along the seam
        body = body + tuck * calm + 0.05 * np.exp(-(((P[..., 2] - seam) / 0.05) ** 2))
        d0, d1 = np.hypot(P[..., 0], P[..., 1]) - 0.97, 0.06 - P[..., 2]
        foot = np.hypot(np.maximum(d0, 0), np.maximum(d1, 0)) + np.minimum(np.maximum(d0, d1), 0) - 0.06
        return -J.melt(0.05, -body, foot)

    J.solid("Cushion", field, (-1.6, -1.6, -0.95), (1.6, 1.6, 0.30), J.satin("Lilac satin", (172, 122, 244), shine=(240, 226, 255)), c, step=0.016)
    q = np.linspace(0, 2 * pi, 160, endpoint=False)
    edge = lambda f: np.sign(f(q)) * np.sqrt(np.abs(f(q))) * (half - 0.015)
    J.tube("Piping", np.c_[edge(np.cos), edge(np.sin), np.full(160, seam)], 0.042, J.satin("Piping", (255, 206, 232), shine=(255, 244, 250)), c, rows=700, ring=16, closed=True)
    pearl = J.pearl("Button pearl", CREAM, film=330)
    for i, j in np.argwhere(sewn(*np.mgrid[-8:9, -8:9])) - 8:
        p = np.array(spot(i, j)[:3])
        n = J.unit(np.array([plain(p + 1e-3 * e)[0] - plain(p - 1e-3 * e)[0] for e in np.eye(3)]))
        for _ in range(12):                                 # straight down to the bottom of its dip
            p = p - 0.8 * field(p) * n
        o = J.ball("Button", pearl, c, 0.080, p + n * 0.024, stretch=(1, 1, 0.66), rings=24, segments=36)
        o.rotation_euler = Vector(n).to_track_quat("Z", "Y").to_euler()


PIECES = [
    Piece("cushion", (0, 0, 0.0), face=(0, 0, 16), kind="seat", wobble=0.02),
    Piece("lobe", (-0.55, 1.62, 1.26), 0.98, lag=2.5, wobble=0.09, sway=(3, 4, 3)),
    Piece("bean", (-1.92, -0.20, -0.50), 0.62, (0, -14, 0), lag=1.3, wobble=0.06),
    Piece("violet", (-1.72, -1.10, 0.66), 0.91, (-4, -8, 6), lag=1.0, wobble=0.05, sway=(5, 6, 5)),
    Piece("butterfly", (1.64, -0.62, 2.00), 0.65, (14, 24, -8), lag=0.8, bob=0.05, wobble=0.03, sway=(7, 6, 8), mirrored=False),      # in the lid it looks like a blue drip
    Piece("swoosh", (0, 0, 0.0), 1.0, lag=1.2, bob=0.03, wobble=0.03, sway=(0, 0, 0)),
    Piece("heart", (1.46, -0.72, 0.52), 0.36, (0, 16, 0), lag=1.6, wobble=0.05, sway=(5, 6, 6)),
    Piece("glitter ball", (-0.96, -1.48, -0.16), 0.30, (0, 20, 0), lag=0.5, wobble=0.03),
    Piece("bubble", (-0.55, 0.70, 2.28), 0.28, lag=2.2, bob=0.06, wobble=0.06),
    Piece("bubble", (0.38, 0.35, 2.34), 0.14, lag=1.2, bob=0.07, wobble=0.06),
    Piece("blue ball", (-0.22, 0.34, 2.20), 0.11, lag=1.4, bob=0.07, wobble=0.03),
    Piece("pearl", (-2.42, 0.10, 1.70), 0.24, lag=1.4, bob=0.07, wobble=0.03),
    Piece("pearl", (1.92, -0.40, -0.54), 0.18, lag=0.8, bob=0.06, wobble=0.03),
    Piece("pink ball", (-1.20, -0.75, 1.70), 0.12, lag=0.4, bob=0.08, wobble=0.03),
    Piece("gem", (1.92, -0.80, 0.00), 0.30, (8, 14, -12), lag=0.5, wobble=0.0, sway=(9, 9, 14)),
    Piece("sparkle", (-1.06, -1.50, 1.34), 0.22, kind="glint", shine=(-6, 13)),
    Piece("sparkle", (-2.66, -0.60, 1.10), 0.17, kind="glint", shine=(1, 20)),
    Piece("sparkle", (1.12, -1.35, 1.20), 0.18, kind="glint", shine=(-2, 9)),
    Piece("sparkle", (-0.62, -1.80, -0.62), 0.17, kind="glint", shine=(-4, 9)),
    Piece("sparkle", (0.86, 0.20, 2.42), 0.15, kind="glint", shine=(4,)),
]
