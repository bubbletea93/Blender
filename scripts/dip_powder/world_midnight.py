"""The world of OPI DPF009, Midnight Mantra.

Midnight: a fat crescent moon in mother-of-pearl and a blown-up gold star. Mantra: a string of prayer beads with a silk
tassel, slung round the jar on a pleated meditation cushion. Round them a jelly as blue as the night, incense smoke rolled
up like the wind in a painted starry sky, a plush cloud, a ball full of stars, pearls and bubbles.

This is the blue one of the two violet-blue worlds: ultramarine and navy, ice and pearl, and gold as the only warm note.
"""

from math import atan2, cos, hypot, pi, radians, sin

import bpy
import numpy as np

import dip_style as d
import jelly as J
from worlds import Piece

# the shade itself from deep to light, and warm gold as the one loud note
MIDNIGHT, ULTRAMARINE = (40, 50, 160), (36, 62, 222)
ICE, FROST, CREAM = (206, 224, 255), (240, 246, 255), (255, 245, 232)
AMBER, GOLD, CHAMPAGNE = (240, 140, 44), (252, 184, 104), (255, 226, 178)

# the cushion: radius of its two seams, height of the upper and the lower one, radius of its belly. The jar's foot is at 0
SEAM, HIGH, LOW, BELLY = 1.24, -0.04, -0.66, 1.54
LEAN = radians(8)                                           # the jar leans this far to the left while its name is up


def build(tray):
    moon(tray("moon"))
    star(tray("star"))
    cushion(tray("cushion"))
    beads(tray("beads"))
    cloud(tray("cloud"))
    smoke(tray("smoke"))

    jelly = J.jelly("Night jelly", ULTRAMARINE, deep=(70, 110, 255), clear=0.86, rough=0.18, density=0.22, tint=(120, 160, 255))
    o = J.solid("Lobe", lambda P: J.melt(0.24, J.lump(P, (-0.86, 0, 0.42), (0.86, 0.66, 0.80)), J.lump(P, (0.62, 0.05, 0.28), (1.06, 0.76, 1.04)), J.lump(P, (-0.40, 0.05, -0.62), (0.96, 0.66, 0.72))),
                (-2.1, -1.1, -1.7), (2.1, 1.2, 1.7), jelly, tray("lobe"), step=0.034)
    J.attribute(o, "along", J.ease(J.points(o) @ (0.8, 0, -0.45), -1.3, 1.3))
    J.fade(jelly, (104, 146, 255), (44, 60, 206))                      # bright behind the smoke, deep behind the pale moon

    J.ball("Night ball", J.glitter("Night glitter", (22, 26, 118), flake=(224, 234, 255), edge=(70, 92, 226), size=0.020, share=0.30), tray("night ball"))
    J.ball("Bubble", J.bubble("Bubble"), tray("bubble"))
    J.ball("Pearl", J.pearl("Cream pearl", CREAM), tray("pearl"))
    J.ball("Gold ball", J.metal("Gold ball", GOLD, 0.22), tray("gold ball"))
    J.ball("Berry", J.vinyl("Blue vinyl", (40, 70, 230), edge=(150, 180, 255)), tray("berry"))
    J.cut_stone("Gem", J.gem("Sapphire", (92, 146, 255), film=0), tray("gem"))
    J.sparkle("Sparkle", J.glint(), tray("sparkle"))


# ---------------------------------------------------------------- the moon
def moon(c):
    """A crescent as fat as a bolster with thumb-prints for craters. It opens to the left.
    Its round outer edge, the tapering horns and the craters keep it from being a banana."""
    cut, aside = 0.80, 0.62                                 # a disc of radius 1, with this smaller disc taken out of its side
    way = np.radians(np.linspace(-118, 118, 41))
    hollow = lambda q: np.sqrt(cut**2 - (aside * np.sin(q)) ** 2) - aside * np.cos(q)
    fat = lambda q: np.hypot((1 - hollow(q)) / 2, 0.08)     # the horns end round
    mid = lambda q: (1 + hollow(q)) / 2
    o = J.tube("Moon", np.c_[mid(way) * np.cos(way), 0 * way, mid(way) * np.sin(way)], 0.9 * fat(way), nacre("Mother-of-pearl", (158, 172, 244), (250, 236, 222)), c, rows=560, ring=220, flat=1 / 0.9)
    V, N = J.points(o), np.empty(len(o.data.vertices) * 3, J.F32)
    o.data.vertices.foreach_get("normal", N)
    # each crater: where along the moon in degrees, how far from the middle (-1) to the outer edge (1), its radius
    deep, shade = np.zeros(len(V)), np.zeros(len(V))
    for at, side, r in ((-8, 0.10, 0.23), (26, 0.62, 0.13), (30, -0.36, 0.11), (-44, 0.55, 0.17), (58, 0.30, 0.15), (-66, -0.20, 0.09), (-26, -0.62, 0.10), (2, 1.02, 0.14), (84, 0.10, 0.07)):
        q, b = radians(at), side * pi / 2
        out = mid(q) + fat(q) * sin(b)
        t = np.linalg.norm(V - (out * cos(q), -0.9 * fat(q) * cos(b), out * sin(q)), axis=1) / r
        bowl = np.clip(1 - t**2, 0, 1) ** 1.5
        deep += r * (0.36 * bowl - 0.07 * np.exp(-(((t - 1.08) / 0.20) ** 2)))      # a soft lip round each one
        shade = np.maximum(shade, bowl)
    o.data.vertices.foreach_set("co", (V - N.reshape(-1, 3) * deep[:, None]).astype(J.F32).ravel())
    o.data.update()
    J.attribute(o, "tone", np.clip(0.5 + 0.55 * V[:, 2] + 0.16 * V[:, 0], 0, 1) - 0.45 * shade)


def nacre(name, low, high):
    """Mother-of-pearl: two pale colours by the "tone" of the shape, with veils of violet and ice that follow the light round it."""
    m = J.pearl(name, high, film=380)
    w, q = J._node(m)
    at, co, look = w.new("Attribute"), w.new("TexCoord"), w.new("LayerWeight")
    at.attribute_name, look.inputs["Blend"].default_value = "tone", 0.5
    body = w.mix(w.smooth(at.outputs["Fac"], 0.05, 0.95), J.rgb(low), J.rgb(high))
    turn = w.math("MULTIPLY", w.math("ADD", w.math("MULTIPLY", w.noise(co.outputs["Object"], 1.5, 1.0, 3.0).outputs[0], 1.5), look.outputs["Facing"]), 7.0)
    veil = lambda late, much: w.math("MULTIPLY", w.math("MAXIMUM", w.math("SINE", w.math("ADD", turn, late)), 0.0), much)
    w.put(w.mix(veil(2.6, 0.30), w.mix(veil(0.0, 0.26), body, J.rgb((226, 196, 255))), J.rgb((178, 222, 255))), q["Base Color"])
    return m


# ---------------------------------------------------------------- the star
def star(c):
    """A blown-up foil star: straight sides, round tips and a soft ridge down every arm, so it is neither a starfish nor a biscuit."""
    waist, soft, high = 0.47, 0.06, 0.40
    nook = waist * cos(pi / 5), waist * sin(pi / 5)
    lean = atan2(1 - nook[0], nook[1])                      # the way the side of an arm faces, counted from its tip
    reach = nook[1] / hypot(nook[1], 1 - nook[0])           # how far that side is from the middle

    def field(P):
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        arm = np.arccos((1 - soft) * np.cos(5 * np.arctan2(x, z))) / 5
        deep = 1 - np.hypot(x, z) * np.cos(arm - lean) / reach      # 0 at the edge, 1 in the middle
        return ((y / high) ** 2 - np.where(deep > 0, 1 - (1 - deep) ** 2, 2 * deep)) * high / 2

    J.solid("Star", field, (-1.05, -0.5, -0.95), (1.05, 0.5, 1.05), foil("Gold foil", AMBER, (255, 214, 146)), c, step=0.018)


def foil(name, low, high, size=0.0085):
    """Glitter so fine and dense that it is all metal, from `low` at the bottom to `high` at the top. Every flake has its
    own tilt and tone, some flash, and a clear coat lies over it."""
    m = d.material(name, d.linear(high), rough=0.28, metal=0.70, Coat_Weight=1.0, Coat_Roughness=0.03, Coat_IOR=1.7)
    w, q = J._node(m)
    link = m.node_tree.links.new
    co, cell, geo, at, own = w.new("TexCoord"), w.new("TexVoronoi"), w.new("NewGeometry"), w.new("SeparateXYZ"), w.new("SeparateColor")
    cell.inputs["Scale"].default_value = 1 / size
    for a, b in ((co.outputs["Object"], cell.inputs["Vector"]), (co.outputs["Object"], at.inputs[0]), (cell.outputs["Color"], own.inputs[0])):
        link(a, b)

    def vector(op, *values):
        n = w.new("VectorMath", operation=op)
        for v, s in zip(values, n.inputs):
            w.put(v, s)
        return n.outputs["Value" if op == "DOT_PRODUCT" else "Vector"]

    way = vector("NORMALIZE", vector("MULTIPLY_ADD", vector("SUBTRACT", cell.outputs["Color"], (0.5, 0.5, 0.5)), (0.6, 0.6, 0.6), geo.outputs["Normal"]))
    tone = w.math("ADD", w.smooth(at.outputs[2], -0.9, 0.8, 0.0, 0.75), w.math("MULTIPLY", own.outputs[0], 0.45))
    color = w.mix(tone, J.rgb(low), J.rgb(high))
    w.put(color, q["Base Color"])
    w.put(color, q["Emission Color"])
    flash = w.math("MULTIPLY", w.smooth(vector("DOT_PRODUCT", way, geo.outputs["Incoming"]), 0.945, 0.998), w.math("GREATER_THAN", own.outputs[1], 0.66))
    w.put(w.math("ADD", 0.08, w.math("MULTIPLY", flash, 3.4)), q["Emission Strength"])
    link(way, q["Normal"])
    link(geo.outputs["Normal"], q["Coat Normal"])
    m.cycles.emission_sampling = "NONE"
    return m


# ---------------------------------------------------------------- the seat
def outline(n=60):
    """The cushion's outline without its pleats, as (radius, height): top, side, bottom. The jar's foot presses a dent into the top."""
    r = np.linspace(0, SEAM, n)
    q = np.linspace(0, pi, n)[1:-1]
    top = 0.075 * J.ease(r, 0.96, 1.08) * (1 - J.ease(r, 1.06, SEAM)) + HIGH * J.ease(r, 1.06, SEAM)
    side = np.c_[SEAM + (BELLY - SEAM) * np.sin(q) ** 0.75, (HIGH + LOW) / 2 + (HIGH - LOW) / 2 * np.cos(q)]
    return np.concatenate([np.c_[r, top], side, np.c_[r, LOW - 0.07 * (1 - (r / SEAM) ** 2)][::-1]])


def cushion(c):
    """A round meditation cushion in midnight satin, its side gathered into forty pleats between two gold cords."""
    P, turns, folds = outline(), 1800, 40
    rows = len(P)
    n = (rows + 2) // 3
    a = np.arange(turns) * 2 * pi / turns
    s = np.arange(rows)
    side = np.clip((s - n + 1) / (rows - 2 * n + 1), 0, 1)[:, None]      # 0 at the upper seam, 1 at the lower one
    slip = a + 0.030 * np.sin(3 * a + 1) + 0.016 * np.sin(7 * a + 2) + 0.012 * np.sin(5 * a + 4) * np.sin(pi * side)      # no two pleats alike
    size = 1 + 0.22 * np.sin(5 * a + 0.6) + 0.16 * np.sin(13 * a + 2)
    crease = lambda q, power: np.sqrt(np.cos(q) ** 2 + 0.02) ** power - 1      # round backs, narrow valleys
    away = np.minimum(side, 1 - side)                       # from the nearer seam
    short = 0.10 + 0.07 * np.sin(11 * a + 1) + 0.05 * np.sin(17 * a)
    onto = np.where((s >= n) & (s < rows - n), 0.60 + 0.40 * np.cos(2 * pi * side[:, 0]), 0.35 * J.ease(P[:, 0], 0.98, SEAM))[:, None]
    push = 0.080 * onto * crease(folds * slip / 2, 0.8) * size
    push = push + 0.030 * onto * np.exp(-((away / short) ** 2)) * crease(1.5 * folds * slip + 1.3 * np.sin(9 * a), 0.7)      # short gathers between the long ones
    push = push + 0.0045 * onto * np.sin(150 * a + 4 * np.sin(23 * a) + 5 * side) * np.sin(61 * a + 9 * side + 2 * np.sin(8 * a))      # the drag of the silk
    out = J.unit(np.gradient(P, axis=0))[:, None] * (1, -1)      # across the outline, pointing out of the cushion
    R, Z = P[:, :1] - push * out[..., 1], P[:, 1:] + push * out[..., 0]
    V = np.stack([R * np.sin(a), -R * np.cos(a), Z], -1)[1:-1].reshape(-1, 3)
    m = rows - 2
    i, j = np.meshgrid(np.arange(m - 1), np.arange(turns), indexing="ij")
    k, one = (j + 1) % turns, np.arange(turns)
    quads = np.stack([(i + 1) * turns + j, (i + 1) * turns + k, i * turns + k, i * turns + j], -1).reshape(-1, 4)
    top, low = len(V), (m - 1) * turns
    ends = [np.stack([np.full(turns, top), one, (one + 1) % turns], -1), np.stack([np.full(turns, top + 1), low + (one + 1) % turns, low + one], -1)]
    J.mesh("Cushion", np.concatenate([V, [(0, 0, P[0, 1]), (0, 0, P[-1, 1])]]), [quads, *ends], J.satin("Midnight satin", MIDNIGHT, shine=(186, 206, 255), gloss=0.32), None, c)
    cord = J.satin("Gold cord", GOLD, shine=CHAMPAGNE)
    for name, z in (("Upper cord", HIGH), ("Lower cord", LOW)):
        J.tube(name, [((SEAM + 0.012) * sin(q), -(SEAM + 0.012) * cos(q), z) for q in np.arange(24) * pi / 12], 0.034, cord, c, rows=400, ring=16, closed=True)


# ---------------------------------------------------------------- the prayer beads
def beads(c):
    """A string of fat beads slung round the jar's foot, the big one lowest in front with a silk tassel under it."""
    count, big = 29, 0.20
    r = np.full(count, 0.13)
    r[0] = big
    X = drape(r)
    blue, pearl, gold = J.lacquer("Bead lacquer", ULTRAMARINE, edge=(110, 140, 255)), J.pearl("Bead pearl", FROST), J.metal("Bead gold", GOLD, 0.18)
    kinds = [J.ball(f"Bead {m.name}", m, c, r[1], X[0], rings=40, segments=60) for m in (blue, pearl, gold)]
    for i in range(1, count):
        d.new_object(f"Bead {i}", kinds[2 if i % 7 == 0 else i % 2].data, c, loc=X[i])
    for o in kinds:
        bpy.data.objects.remove(o)
    J.ball("Big bead", J.pearl("Big bead", CREAM, film=380, edge=(190, 204, 252)), c, big, X[0])
    J.tube("Thread", X, 0.024, J.rubber("Thread", CHAMPAGNE), c, rows=900, ring=10, closed=True)
    tassel(c, X[0], big, gold)


def tassel(c, at, big, gold, length=0.48, threads=1100):
    """A silk tassel under the big bead: a gold cap that holds it, and long threads that fall straight although the jar leans."""
    cap = J.solid("Tassel cap", lambda P: J.melt(0.012, J.lump(P, (0, 0, 0.035), 0.045), J.lump(P, (0, 0, -0.03), (0.088, 0.088, 0.060)), J.lump(P, (0, 0, -0.075), (0.098, 0.098, 0.028))), (-0.14, -0.14, -0.14), (0.14, 0.14, 0.12), gold, c, step=0.010)
    rng = np.random.default_rng(4)
    a, r, t = rng.random((threads, 1)) * 2 * pi, np.sqrt(rng.random((threads, 1))), np.linspace(0, 1, 14)
    out = r * (0.070 + 0.050 * np.sin(np.minimum(t * 3.2, pi / 2)) + 0.030 * t**2)      # they swell below the cap and open a little at the end
    way = a + 0.10 * np.sin(2.4 * t + 3 * a) * t
    P = np.stack([out * np.cos(way), out * np.sin(way), -0.085 - length * rng.uniform(0.93, 1.03, (threads, 1)) * t], -1)
    hair = bpy.data.hair_curves.new("Tassel")
    hair.add_curves([14] * threads)
    hair.attributes["position"].data.foreach_set("vector", P.astype(J.F32).ravel())
    hair.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", np.full(threads * 14, 0.0034, J.F32))
    hair.attributes.new("shade", "FLOAT", "CURVE").data.foreach_set("value", rng.random(threads).astype(J.F32))
    silk = J.plush("Tassel silk", (255, 200, 128), tip=(255, 234, 196))
    q = silk.node_tree.nodes["Principled BSDF"].inputs
    q["Roughness"].default_value, q["Specular IOR Level"].default_value = 0.26, 0.9
    hair.materials.append(silk)
    d.new_object("Tassel", hair, c, cap)
    cap.location, cap.rotation_euler = np.asarray(at) + (big + 0.045) * np.array((-sin(LEAN), 0, -cos(LEAN))) - (0, 0.05, 0), (0, LEAN, 0)


def drape(r, toward=radians(44), slack=1.034):
    """Let a closed string of balls slide over the cushion until it hangs still, held back by the jar. toward: the side it slides to, 0 is the lens."""
    P = outline()
    A, B = P[:-1], P[1:]
    along, n, gap = J.unit(B - A), len(r), (r + np.roll(r, -1)) * slack
    front = np.array((sin(toward), -cos(toward), 0))
    pull = 0.0008 * (0.2 * front - (0, 0, 1))
    a, wide = toward + np.arange(n) * 2 * pi / n, gap.sum() / 2 / pi
    X = np.c_[wide * np.sin(a), -wide * np.cos(a), np.full(n, 0.35)] + 0.38 * front
    old = X.copy()
    for _ in range(600):
        X, old = X + 0.96 * (X - old) + pull, X
        for _ in range(20):
            for first in (0, 1):                            # the string: every second link, then the others
                i = np.arange(first, n, 2)
                k = (i + 1) % n
                way = X[k] - X[i]
                far = np.linalg.norm(way, axis=1)
                push = ((far - gap[i]) / far / 2)[:, None] * way
                X[i] += push
                X[k] -= push
            out = np.hypot(X[:, 0], X[:, 1])
            hit = (out < 1.012 + r) & (X[:, 2] > 0)         # the jar
            X[hit, :2] *= ((1.012 + r) / out)[hit, None]
            q = np.c_[np.hypot(X[:, 0], X[:, 1]), X[:, 2]]    # the cushion: the nearest point of its outline
            foot = A + np.clip(((q[:, None] - A) * (B - A)).sum(-1) / ((B - A) ** 2).sum(-1), 0, 1)[..., None] * (B - A)
            best = np.linalg.norm(q[:, None] - foot, axis=-1).argmin(1)
            foot, tan = foot[np.arange(n), best], along[best]
            off = q - foot
            dist = np.linalg.norm(off, axis=1) * np.where(off[:, 1] * tan[:, 0] - off[:, 0] * tan[:, 1] < 0, -1, 1)
            hit = dist < r
            up = J.unit(off) * np.sign(dist)[:, None] * (r - dist)[:, None]
            X[hit] += np.c_[X[:, :2] / q[:, :1] * up[:, :1], up[:, 1:]][hit]
    return X


# ---------------------------------------------------------------- cloud and smoke
def cloud(c):
    """A plush cloud like a handful of popcorn: nearly white, pale blue underneath and in the folds between its heads."""
    heads = (((0.10, 0.04, 0.26), 0.44), ((-0.42, 0.02, 0.10), 0.36), ((0.60, 0.02, 0.02), 0.34), ((0.92, -0.02, -0.12), 0.22), ((-0.82, 0.0, -0.10), 0.24), ((-0.10, -0.28, 0.04), 0.30), ((0.38, -0.24, -0.04), 0.27), ((-0.52, -0.20, -0.12), 0.22))
    core = J.solid("Cloud", lambda P: J.melt(0.018, *(J.lump(P, at, r) for at, r in heads)), (-1.2, -0.75, -0.5), (1.3, 0.6, 0.85), J.rubber("Cloud, inside", FROST), c, step=0.026)
    plush = J.plush("Cloud plush", (228, 236, 255), tip=(255, 253, 252))
    w, _ = J._node(plush)
    tint, shade = next(n for n in plush.node_tree.nodes if n.type == "HUE_SAT").inputs["Color"], w.new("Attribute")
    shade.attribute_name = "shadow"
    w.put(w.mix(shade.outputs["Fac"], tint.links[0].from_socket, J.rgb((186, 206, 255))), tint)
    hair = J.fur("Cloud hair", core, plush, c, count=130000, length=0.075, droop=0.06, curl=0.22, clump=0.25).data
    P = np.empty(len(hair.points) * 3, J.F32)
    hair.attributes["position"].data.foreach_get("vector", P)
    root = P.reshape(len(hair.curves), -1, 3)[:, 0]
    near = np.sort([J.lump(root, at, r) for at, r in heads], 0)      # in a fold two heads are equally near
    shadow = 0.5 * np.exp(-(((near[1] - near[0]) / 0.10) ** 2)) + 0.45 * J.ease(-root[:, 2], -0.25, 0.42)
    hair.attributes.new("shadow", "FLOAT", "CURVE").data.foreach_set("value", shadow.astype(J.F32))


def smoke(c):
    """Incense smoke that rolls up at both ends, like the wind in a painted starry night: one fat tube, a big curl and a small one."""
    s = np.linspace(-4.4, 3.5, 320)
    turn = lambda start, most: most * np.tanh(start * np.abs(s) / most)      # it bends more and more, but never tighter than the tube is thick
    way = np.cumsum(np.where(s < 0, turn(1.0, 2.6), -turn(1.5, 2.8))) * (s[1] - s[0])
    way += radians(40) - np.interp(0, s, way)
    P = np.c_[np.cumsum(np.cos(way)) * (s[1] - s[0]), -0.06 * s**2, np.cumsum(np.sin(way)) * (s[1] - s[0])]      # the rolled-up ends come towards the lens
    J.tube("Smoke", P - (P.min(0) + P.max(0)) / 2, 0.25, J.lacquer("Ice lacquer", ICE, edge=FROST), c, rows=900, ring=96)


PIECES = [
    Piece("cushion", (0, 0, 0), kind="seat", wobble=0.02),
    Piece("beads", (0, 0, 0), kind="seat", wobble=0.02),
    Piece("lobe", (0.32, 1.75, 1.18), 1.0, lag=2.5, wobble=0.09, sway=(3, 4, 3)),      # any further left and it swings behind the name before that has gone
    Piece("moon", (1.42, 0.25, 1.33), 1.18, (0, -14, 0), lag=1.2, wobble=0.03, sway=(4, 3, 5)),
    Piece("star", (-1.42, -0.85, 0.06), 0.52, (4, 14, 14), lag=0.8, wobble=0.04, sway=(6, 7, 8)),
    Piece("cloud", (1.90, -0.80, 0.02), 0.70, (4, 6, 0), lag=1.6, wobble=0.05, sway=(4, 4, 4)),
    Piece("smoke", (-0.80, 0.30, 2.12), 0.58, (0, -8, 0), lag=1.4, wobble=0.05, sway=(4, 4, 6), mirrored=False),      # its shaded underside looked like a stain on the black lid
    Piece("night ball", (1.36, -0.55, 0.62), 0.25, lag=0.6, wobble=0.03),
    Piece("bubble", (0.42, 0.80, 2.12), 0.24, lag=2.0, bob=0.08, wobble=0.06),
    Piece("bubble", (2.50, 0.10, 0.72), 0.14, lag=1.2, bob=0.09, wobble=0.06),
    Piece("pearl", (2.46, -0.55, 0.44), 0.13, lag=1.4, bob=0.07, wobble=0.03),
    Piece("berry", (-1.82, -0.50, -0.42), 0.13, lag=0.8, bob=0.07, wobble=0.03),
    Piece("gold ball", (1.56, -1.20, -0.42), 0.09, lag=0.6, bob=0.07, wobble=0.03),
    Piece("gem", (-0.94, -1.42, -0.42), 0.30, (8, 14, -12), lag=0.5, wobble=0.0, sway=(9, 9, 14)),
    Piece("sparkle", (-1.56, -1.40, 0.30), 0.22, kind="glint", shine=(-6, 13)),
    Piece("sparkle", (1.02, -1.35, 1.34), 0.22, kind="glint", shine=(-2, 16)),
    Piece("sparkle", (2.45, -0.40, 2.05), 0.18, kind="glint", shine=(1, 20)),
    Piece("sparkle", (0.10, -1.70, -0.62), 0.16, kind="glint", shine=(-4, 9)),
]
