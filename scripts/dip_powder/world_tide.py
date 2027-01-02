"""The world of MNS 082, Turquoise Tide.

Tide: a jelly wave that curls over the lid with a foam of pearls and bubbles, and a plump spiral shell lying on its side.
Turquoise: tumbled stones with golden veins. The jar sits in a striped swim ring like a guest in a pool. Round them a
coral starfish, a fluffy sea urchin, a glitter ball, pearls and bubbles.
"""

from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Euler, Matrix

import dip_style as d
import jelly as J
from backdrop import Wire
from worlds import Piece

# the shade itself from light to deep, and coral as the one warm note
CREAM, AQUA, TURQUOISE = (255, 244, 226), (112, 224, 220), (0, 160, 178)
CORAL = (255, 118, 98)


def build(tray):
    wave(tray("wave"))
    shell(tray("shell"))
    seat(tray("swim ring"))
    starfish(tray("starfish"))
    urchin(tray("urchin"))
    stone(tray("stone"))

    J.ball("Glitter ball", J.glitter("Turquoise glitter", (0, 150, 170), flake=(214, 250, 242), edge=(120, 222, 214), fade_from=(-0.9, 0.5)), tray("glitter ball"))
    J.ball("Bubble", J.bubble("Bubble"), tray("bubble"))
    J.ball("Pearl", J.pearl("Cream pearl", CREAM), tray("pearl"))
    J.cut_stone("Gem", J.gem("Coral stone", (255, 112, 104)), tray("gem"))
    J.sparkle("Sparkle", J.glint(), tray("sparkle"))


# ---------------------------------------------------------------- shared
def tones(m, by, *stops, into=None):
    """Colour along a shape by one of its point attributes or by a socket: stops = (where, colour), evenly blended in between."""
    w = Wire(m.node_tree)
    ramp = w.new("ValToRGB")
    if isinstance(by, str):
        at = w.new("Attribute")
        at.attribute_name, by = by, at.outputs["Fac"]
    band = ramp.color_ramp
    band.interpolation = "EASE"
    while len(band.elements) < len(stops):
        band.elements.new(0.5)
    for e, (x, color) in zip(band.elements, stops):
        e.position, e.color = x, J.rgb(color)
    w.put(by, ramp.inputs[0])
    w.put(ramp.outputs[0], into or m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def matt_where(m, name):
    """No gloss where the point attribute `name` is 1: a glossy hollow mirrors the studio as blocks with hard edges."""
    w, q = Wire(m.node_tree), m.node_tree.nodes["Principled BSDF"].inputs
    at = w.new("Attribute")
    at.attribute_name = name
    shiny = w.math("SUBTRACT", 1.0, at.outputs["Fac"])
    w.put(shiny, q["Coat Weight"])
    w.put(w.math("MULTIPLY", shiny, 0.5), q["Specular IOR Level"])
    return m


def skin(name, P, mat, c):
    """A smooth closed skin through rings of points P[row, round the ring]."""
    n, m = P.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing="ij")
    k = (j + 1) % m
    return J.mesh(name, P.reshape(-1, 3), np.stack([i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j], -1).reshape(-1, 4), mat, None, c)


def beads(name, spots, mat, c):
    """Many balls in one mesh: spots = [(middle, radius)]."""
    V, F = J.globe(24, 36)
    n = len(V)
    return J.mesh(name, np.concatenate([V * r + p for p, r in spots]), [np.concatenate([f + n * i for i in range(len(spots))]) for f in F], mat, np.tile(V, (len(spots), 1)), c)


def settle(parts, turns=(), size=2.0):
    """Turn the finished parts, one turn after the other, bring their middle to the origin and make them `size` across."""
    turn = Matrix()
    for angles in turns:
        turn = Euler([radians(a) for a in angles]).to_matrix().to_4x4() @ turn
    P = np.concatenate([J.points(o) @ np.array((turn @ o.matrix_basis).to_3x3()).T + np.array((turn @ o.matrix_basis).translation) for o in parts])
    lo, hi = P.min(0), P.max(0)
    fit = Matrix.Scale(size / (hi - lo).max(), 4) @ Matrix.Translation(-(lo + hi) / 2) @ turn
    for o in parts:
        o.data.transform(fit @ o.matrix_basis)
        o.matrix_basis.identity()
        o.data.update()


# ---------------------------------------------------------------- the wave
WAVE = (1.45, 1.25, 0.75)                                   # its middle, counted from the jar's foot


def wave(c):
    """A breaking wave of milky jelly: a broad foot, a hollow face, a thick lip that rolls over to the left. Soft ridges fan out
    from the lip to the foot, deep in the creases, so the eye follows the way it moves."""
    knots = np.array([(1.55, -0.95, 0.62, 0.66), (1.72, -0.35, 0.80, 0.80), (1.93, 0.30, 0.80, 0.84), (2.10, 0.90, 0.64, 0.82), (2.12, 1.40, 0.48, 0.80), (1.90, 1.82, 0.39, 0.78), (1.48, 2.10, 0.34, 0.76), (1.02, 2.13, 0.32, 0.74), (0.66, 1.92, 0.35, 0.70)])      # right, up, half as thick, half as deep: from the foot to the lip
    P = J.curve(np.c_[knots[:, 0], 0 * knots[:, 0], knots[:, 1]], 500, radius=knots[:, 2])
    deep = J.curve(np.c_[knots[:, 0], 0 * knots[:, 0], knots[:, 1]], 500, radius=knots[:, 3])[1]
    P, thick = P[0] - (WAVE[0], 0, WAVE[2]), P[1]
    way = J.unit(np.gradient(P, axis=0))
    inner = np.stack([-way[:, 2], 0 * way[:, 0], way[:, 0]], 1)
    total, at = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(), np.linspace(0, 1, 500)
    dome = lambda left, r: np.sqrt(1 - np.clip(1 - left / r, 0, 1) ** 2)
    ridges = 9

    def place(u, q):
        """A point of its skin: u from the foot (0) to the lip (1), q round it: 0 far side, a quarter the hollow face, half the
        side towards the lens. Also where it is in the colour ramp."""
        across, over = (np.sign(f(q)) * np.abs(f(q)) ** 0.82 for f in (np.cos, np.sin))
        crease = 1 - np.abs(np.cos(ridges * (q - pi) / 2)) ** 0.65
        long = 1 - 0.035 * (across + 1)                             # the far end of the crest is still on its way up
        s = u * long
        ends = lambda r0, r1: dome((long - s) * total, r1) * dome(s * total, r0)
        k = 1 - 0.085 * crease * (1 - 0.5 * np.clip(1.6 * np.sin(q), 0, 1))      # softer in the hollow
        T = np.interp(s, at, thick) * ends(thick[0], thick[-1]) * k
        W = np.interp(s, at, deep) * (1 - 0.55 * (1 - ends(0.5, 0.42))) * k
        X = np.stack([np.interp(s, at, P[:, i]) + over * T * np.interp(s, at, inner[:, i]) for i in range(3)], -1)
        return X + np.stack([-0.12 * across**2, W * across, 0 * s], -1), s - 0.13 * crease

    t = np.linspace(0, 1, 300)
    U, Q = np.meshgrid(0.5 * t + 0.25 * (1 - np.cos(pi * t)), np.arange(312) * 2 * pi / 312, indexing="ij")
    X, tone = place(U, Q)
    jelly = tones(J.jelly("Wave jelly", AQUA, deep=(0, 110, 140), clear=0.08, density=0.15), "along", (0.05, (0, 84, 120)), (0.36, (0, 132, 160)), (0.62, (0, 190, 204)), (0.82, (112, 230, 226)), (1.0, (214, 250, 242)))
    o = skin("Wave", X, matt_where(jelly, "hollow"), c)
    J.attribute(o, "along", np.clip(tone, 0, 1))
    J.attribute(o, "hollow", J.ease(np.sin(Q), -0.05, 0.20))
    J.weld(o)

    # foam on the lip: big pearls first, smaller ones fill the gaps, run up the crest and trail along the side towards the lens
    rng, spots, e, n = np.random.default_rng(4), [], 1e-3, 700
    for r in np.concatenate([[0.22, 0.19, 0.175, 0.16, 0.15, 0.14, 0.135, 0.13, 0.12, 0.115, 0.11], np.linspace(0.105, 0.04, 90)]):
        u, q = rng.uniform(0.62, 0.995, n), rng.uniform(pi - 0.5, 2 * pi + 0.35, n)
        p = place(u, q)[0]
        p = p + J.unit(np.cross(place(u + e, q)[0] - place(u - e, q)[0], place(u, q + e)[0] - place(u, q - e)[0])) * r * 0.45
        clear = len(spots) % 5 == 2                                 # every fifth is a clear bubble: it may touch a pearl but not cut it
        free = np.min([np.full(n, 1.0)] + [np.linalg.norm(p - a, axis=1) - (1.02 if clear or i % 5 == 2 else 0.88) * (r + b) for i, (a, b) in enumerate(spots)], 0) > 0
        if free.any():
            want = u + 0.16 * np.exp(-(((q - pi) / 0.55) ** 2)) - 1.2 * r * (q > 1.45 * pi) + rng.uniform(0, 0.07, n)
            k = np.flatnonzero(free)[np.argmax(want[free])]
            spots.append((p[k], r))
    beads("Foam, cream", [q for i, q in enumerate(spots) if i % 5 in (0, 1, 3)], J.pearl("Foam pearl", (255, 250, 240)), c)
    beads("Foam, mint", [q for i, q in enumerate(spots) if i % 5 == 4], J.pearl("Mint pearl", (206, 246, 234)), c)
    beads("Foam, bubbles", [q for i, q in enumerate(spots) if i % 5 == 2], J.bubble("Foam bubble"), c)


# ---------------------------------------------------------------- the shell
def shell(c):
    """A sea snail's house blown up like a toy: soft ribs all the way to its tip, and a mouth that hugs its body, pearly outside,
    with a thin coral rim, coral inside and a pearl in it. Built with its tip up and its mouth to the lens, then laid on its side."""
    grow, high, hub, fat, tall, turns, ribs = 1.50, 1.70, 0.72, 0.66, 1.00, 5, 8

    def whorl(T, F, inside=1.0):
        """T: the angle back from the mouth, F: round the tube. Every turn is the last one again, smaller by `grow`; each covers
        the lower half of the one before. The last turn hardly grows, so the mouth stays close to the body."""
        x = T / (2 * pi)
        r, open_ = grow ** (x - 0.27 * np.clip(x + 1, 0, 1) ** 2), np.clip(1 + T / 1.2, 0, 1) ** 2
        crease = (1 - np.abs(np.sin(ribs * T / 2)) ** 0.6) * np.clip(-T / 0.45, 0, 1)
        k = inside * (1 - 0.12 * crease * (0.6 + 0.4 * np.cos(F)))
        a = fat * r * (1 - 0.14 * (1 - np.sin(F))) * (1 + 0.32 * open_ * np.clip(np.cos(F), 0, 1))
        out, up = hub * r + a * k * np.cos(F), -(high + tall) * r + tall * r * k * np.sin(F)
        return np.stack([out * np.cos(T), -out * np.sin(T), up], -1), crease

    F = np.arange(144) * 2 * pi / 144
    T, Q = np.meshgrid(np.linspace(-turns * 2 * pi, 0, 1200), F, indexing="ij")
    X, crease = whorl(T, Q)
    o = skin("Shell", X, tones(J.pearl("Mother-of-pearl", CREAM), "tone", (0.0, CREAM), (0.45, (200, 240, 232)), (1.0, (70, 188, 200))), c)
    J.attribute(o, "tone", np.clip(0.36 * J.ease(T, -turns * 2 * pi, -3.0) + 0.64 * crease, 0, 1))
    coral = tones(J.lacquer("Coral lacquer", CORAL), "along", (0.0, (255, 196, 180)), (0.55, (255, 162, 146)), (1.0, (255, 128, 110)))
    matt_where(coral, "hollow")
    T, Q = np.meshgrid(np.linspace(-2.4, 0, 100), F, indexing="ij")
    throat = skin("Throat", whorl(T, Q, 0.95 + 0.05 * T)[0], coral, c)
    J.attribute(throat, "along", J.ease(T, -1.2, 0))
    J.attribute(throat, "hollow", 1 - J.ease(T, -0.25, 0))
    rim = whorl(np.zeros(144), F)[0]
    lip = J.tube("Lip", rim[::4], [0.045 * (1 + 0.4 * max(0.0, cos(q + 0.5))) for q in F[::4]], coral, c, rows=360, ring=40, closed=True)
    J.attribute(lip, "along", np.ones(len(lip.data.vertices)))
    white = J.pearl("Shell pearl", (255, 250, 240))
    tip = J.ball("Tip", white, c, fat * grow**-turns * 1.25, X[0].mean(0))
    middle = whorl(np.array([-0.16]), np.array([-0.75]), 0.50)[0][0]
    pearl = J.ball("Pearl in its mouth", white, c, 0.24, middle)
    settle([o, throat, lip, tip, pearl], [(0, 0, -47), (14, 60, 0)])


# ---------------------------------------------------------------- the seat
def seat(c):
    """A striped swim ring with a weld round its waist. The jar's foot just fits."""
    n, m, stripes, R, fat = 400, 144, 10, 1.40, 0.41
    v = np.arange(m) * 2 * pi / m
    A, V = np.meshgrid(np.arange(n) * 2 * pi / n, v - 0.45 * np.sin(v), indexing="ij")      # more points round the waist, for the weld
    a = A + 2 * V / stripes                                 # the stripes lean: once round the tube shifts them by one pair
    weld = np.exp(-(((stripes * A / (2 * pi) + 0.5) % 1 - 0.5) / 0.035) ** 2)
    k = fat * (1 - 0.010 * weld) + 0.016 * np.exp(-((np.sin(V) / 0.035) ** 2)) * (np.cos(V) > 0)
    X = np.stack([(R + k * np.cos(V)) * np.cos(a), (R + k * np.cos(V)) * np.sin(a), k * np.sin(V)], -1)
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    over, b = (i + (j == m - 1) * 2 * n // stripes) % n, (j + 1) % m
    faces = np.stack([i * m + j, (i + 1) % n * m + j, (over + 1) % n * m + b, over * m + b], -1).reshape(-1, 4)
    blue, cream = J.vinyl("Turquoise vinyl", (0, 146, 170), edge=(70, 204, 208)), J.vinyl("Cream vinyl", CREAM, edge=(255, 255, 250))
    o = J.mesh("Swim ring", X.reshape(-1, 3), faces, blue, None, c)
    o.data.materials.append(cream)
    o.data.polygons.foreach_set("material_index", ((i * stripes // n) % 2).ravel().astype(np.int32))


# ---------------------------------------------------------------- the starfish
def starfish(c):
    """Five fat arms that all bend the same way, like a pinwheel. Standing straight on two of them it would look like a little person."""
    flat, arms = 0.70, []
    for i, (bend, long) in enumerate(((20, 1.0), (26, 0.95), (16, 1.02), (24, 0.97), (18, 1.0))):
        a = radians(-90 + 72 * i)
        path = [(0.0, a), (0.48, a + radians(bend) * 0.15), (1.0 * long, a + radians(bend))]
        arms.append([(r * cos(q), h, r * sin(q)) for (r, q), h in zip(path, (0, 0, 0.10 * (-1) ** i))])

    def field(P):
        Q = P / (1, flat, 1)
        return flat * J.melt(0.055, J.lump(Q, (0, 0, 0), 0.36), *(f for a, b, e in arms for f in (J.noodle(Q, a, b, 0.27, 0.215), J.noodle(Q, b, e, 0.215, 0.135))))

    o = J.solid("Starfish", field, (-1.3, -0.5, -1.3), (1.3, 0.5, 1.3), tones(J.rubber("Coral rubber", CORAL), "along", (0.0, (246, 84, 76)), (0.45, CORAL), (1.0, (255, 176, 150))), c, step=0.026)
    J.attribute(o, "along", np.linalg.norm(J.points(o)[:, (0, 2)], axis=1) / 1.12)
    # raised dots along the middle of every arm and in two finer rows beside it
    spots = [((0, 0), 0.062)]
    for a, b, e in arms:
        line = J.curve([a, b, e], 60)[:, (0, 2)]
        side = np.gradient(line, axis=0)[:, ::-1] * (-1, 1)
        side /= np.linalg.norm(side, axis=1)[:, None]
        spots += [(line[k], r) for k, r in ((13, 0.050), (24, 0.047), (34, 0.042), (43, 0.036), (51, 0.029))]
        spots += [(line[k] + s * out * side[k], r) for k, out, r in ((18, 0.135, 0.026), (29, 0.125, 0.024), (39, 0.10, 0.021), (47, 0.080, 0.018)) for s in (-1, 1)]
    lo, hi = np.full(len(spots), -0.6), np.zeros(len(spots))
    P = np.array([(x, 0, z) for (x, z), _ in spots])
    for _ in range(40):                                     # where a line from the lens meets the skin
        P[:, 1] = (lo + hi) / 2
        out = field(P) > 0
        lo, hi = np.where(out, P[:, 1], lo), np.where(out, hi, P[:, 1])
    beads("Dots", [(p, r) for p, (_, r) in zip(P, spots)], J.rubber("Dots", (255, 214, 192), edge=(255, 240, 226)), c)


# ---------------------------------------------------------------- the sea urchin
def urchin(c):
    """A soft-toy sea urchin: its hairs lean together into slim fluffy spikes, dark between them and pale at the tips."""
    rng, count, spikes, keys, core = np.random.default_rng(5), 130000, 150, 8, 0.52
    i = np.arange(spikes) + 0.5
    z, a = 1 - 2 * i / spikes, i * pi * (1 + 5**0.5)
    way = J.unit(np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1) + rng.normal(0, 0.05, (spikes, 3)))
    root = J.unit(rng.normal(size=(count, 3)))
    near = np.argmax(root @ way.T, 1)
    long = rng.uniform(0.42, 0.58, spikes)[near] * (1 - 0.6 * rng.random(count) ** 1.5)      # shorter hairs at the outside give each spike its cone
    tip = way[near] * (core + long)[:, None] + (root - way[near]) * (0.5 * (1 - long / 0.58) + 0.04)[:, None]
    mid = root * (core + 0.35 * long)[:, None]
    t = np.linspace(0, 1, keys)[None, :, None]
    P = (1 - t) ** 2 * (root * core)[:, None] + 2 * t * (1 - t) * mid[:, None] + t**2 * tip[:, None]
    height = (np.linalg.norm(P, axis=2) - core) / 0.58
    deep = (0, 92, 124)
    plush = J.plush("Urchin plush", deep)
    tones(plush, "height", (0.0, deep), (0.30, (0, 150, 166)), (0.65, (120, 222, 208)), (1.0, (240, 255, 246)), into=next(n for n in plush.node_tree.nodes if n.type == "HUE_SAT").inputs["Color"])
    ball = J.ball("Urchin", J.rubber("Urchin, inside", deep), c, core, rings=40, segments=64)
    hair = bpy.data.hair_curves.new("Urchin hair")
    hair.add_curves([keys] * count)
    hair.attributes["position"].data.foreach_set("vector", P.astype(np.float32).ravel())
    for name, where, values in (("radius", "POINT", np.linspace(1, 0.3, keys)[None] * 0.0034 * rng.uniform(0.7, 1.2, (count, 1))), ("height", "POINT", height), ("shade", "CURVE", rng.random(count))):
        hair.attributes.new(name, "FLOAT", where).data.foreach_set("value", values.astype(np.float32).ravel())
    hair.materials.append(plush)
    d.new_object("Urchin hair", hair, c, ball)


# ---------------------------------------------------------------- turquoise
def stone(c):
    """A tumbled stone, smooth as an egg."""
    V, F = J.globe(110, 150)
    k, w = np.random.default_rng(8).normal(0, 1.5, (5, 3)), (0.4, 2.1, 3.9, 5.2, 1.3)
    r = 1 + 0.050 * sum(np.sin(V @ a + b) for a, b in zip(k, w))
    J.mesh("Turquoise stone", np.stack([V[:, 0] * r * (0.80 + 0.05 * V[:, 2]), V[:, 1] * r * 0.66, V[:, 2] * r], 1), F, turquoise(), None, c)


def turquoise():
    """Robin's-egg blue in soft clouds, polished like satin, with fine golden-brown veins running round the whole stone."""
    m = d.material("Turquoise", d.linear(TURQUOISE), rough=0.36, ior=1.6, Coat_Weight=0.6, Coat_Roughness=0.12, Subsurface_Weight=0.12, Subsurface_Scale=0.05)
    w, q = Wire(m.node_tree), m.node_tree.nodes["Principled BSDF"].inputs
    co = w.new("TexCoord").outputs["Object"]
    bend = w.new("VectorMath", operation="MULTIPLY_ADD")
    w.put(w.noise(co, 1.8, 3.0).outputs["Color"], bend.inputs[0])
    bend.inputs[1].default_value = (0.9, 0.9, 0.9)
    w.put(co, bend.inputs[2])
    cell = w.new("TexVoronoi", feature="DISTANCE_TO_EDGE")
    cell.inputs["Scale"].default_value = 1.9
    w.put(bend.outputs[0], cell.inputs["Vector"])
    thin = w.smooth(w.noise(co, 2.6, 1.0, 7.0).outputs[0], 0.35, 0.65, 0.25, 1.3)      # the veins swell and fade
    vein = w.math("SUBTRACT", 1.0, w.smooth(w.math("DIVIDE", cell.outputs["Distance"], thin), 0.008, 0.026))
    cloud = w.mix(w.smooth(w.noise(bend.outputs[0], 1.5, 2.0, 3.0).outputs[0], 0.35, 0.68), J.rgb((0, 140, 160)), J.rgb((88, 214, 206)))
    w.put(w.mix(vein, cloud, J.rgb((150, 104, 52))), q["Base Color"])
    w.put(w.math("MULTIPLY", vein, 0.6), q["Metallic"])
    return m


PIECES = [
    Piece("swim ring", (0, 0, -0.11), kind="seat", lag=0.5, wobble=0.02),
    Piece("wave", WAVE, 1.06, (0, 0, 16), lag=0.5, wobble=0.05, sway=(1, 2, 2)),
    Piece("shell", (1.78, -1.02, 0.86), 0.64, lag=0.5, wobble=0.04, sway=(2, 3, 3), mirrored=False),
    Piece("stone", (2.26, -0.40, 0.02), 0.36, (0, -50, -30), lag=0.5, wobble=0.0, sway=(6, 6, 8)),
    Piece("stone", (1.66, -1.04, -0.36), 0.25, (10, 70, 20), lag=0.5, wobble=0.0, sway=(6, 6, 8)),
    Piece("starfish", (-1.30, -0.72, 2.07), 0.42, (-8, 14, 16), lag=0.6, wobble=0.06, sway=(5, 7, 6), mirrored=False),
    Piece("urchin", (-1.58, -0.66, 0.50), 0.46, (20, 0, 30), lag=0.6, wobble=0.06, sway=(5, 6, 6)),
    Piece("glitter ball", (-0.98, -1.40, 0.42), 0.27, (0, 20, 0), lag=0.5, wobble=0.03),
    Piece("stone", (-1.62, -0.85, -0.42), 0.25, (20, 30, 60), lag=0.6, wobble=0.0, sway=(8, 8, 10)),
    Piece("bubble", (-0.48, 1.42, 2.18), 0.35, lag=1.2, bob=0.08, wobble=0.06),
    Piece("bubble", (0.12, 1.40, 2.40), 0.14, lag=1.0, bob=0.09, wobble=0.06),
    Piece("pearl", (-0.12, 1.20, 1.99), 0.13, lag=1.0, bob=0.07, wobble=0.03),
    Piece("gem", (-0.42, -1.74, -0.40), 0.34, (8, 14, -12), lag=0.5, wobble=0.0, sway=(9, 9, 14)),
    Piece("sparkle", (-0.98, -1.30, 1.18), 0.22, kind="glint", shine=(-1,)),
    Piece("sparkle", (1.10, -1.35, 1.50), 0.20, kind="glint", shine=(-3,)),
    Piece("sparkle", (2.90, 0.20, 1.60), 0.17, kind="glint", shine=(3,)),
    Piece("sparkle", (0.95, -1.60, -0.56), 0.16, kind="glint", shine=(-6, 3)),
]
