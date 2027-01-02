"""The gummy code of shot 10: a fat slab of milk jelly and the sweets that lie on it as a code any phone can read.

To send people somewhere else, change ADDRESS and build this file and the shot again; check_shots.py and a phone tell whether it reads.
"""

from math import pi

import bpy
import numpy as np

import dip_style as d
import jelly as J
from backdrop import Wire
from build_nails import Geo
from qrcodegen import QrCode, QrSegment

ADDRESS = "https://www.linkedin.com/in/danh-nguyen-45562712b"
CODE = 3.5                                                  # how wide the code is
OUT, THICK = 4.9, 0.62                                      # the tile from edge to edge, and from its front to its back
GAP, HIGH = 0.03, 0.42                                      # between two gummies, and how far they stick out; both in modules
# The sweets' colours along the diagonal, from the upper left to the lower right: raspberry, violet, midnight blue, deep teal. Each owns a quarter
# of them. First the deep colour in the middle of a sweet, which a phone has to see as black, then the one where light comes through its edge.
DEEP = ((176, 10, 68), (96, 36, 178), (28, 58, 172), (0, 98, 114))
LIT = ((255, 52, 106), (166, 84, 255), (62, 114, 255), (0, 178, 186))
# When the sweets land, in frames counted from the moment the code is complete. The small ones follow a spiral from the middle outwards, slowly at
# first and then faster and faster; then come the rings of the three eyes and, a little after each, its ball. All have settled by 0.
SMALL, RINGS, BALLS = (-58, -28), (-26, -19, -12), (-22, -15, -8)
DOME = 0.06                                                 # how much lower the milk lies at its corners than in the middle
MILK = 2.27                                                 # half the width of the milk


def dark():
    """The code as rows of dark and light cells. Mask 1 leaves the fewest single cells, which are the hardest to read."""
    q = QrCode.encode_segments(QrSegment.make_segments(ADDRESS), QrCode.Ecc.MEDIUM, mask=1, boostecl=False)
    n = q.get_size()
    return np.array([[q.get_module(x, y) for x in range(n)] for y in range(n)], bool)


CELLS = dark()
MODULE = CODE / len(CELLS)                                  # one cell of the code


# ---------------------------------------------------------------- shapes
def square(H, C, n):
    """n points a side round a square with round corners: H = half its width, C = the corners' radius."""
    t = np.linspace(-1, 1, n, endpoint=False)
    one = np.ones(n)
    p = np.concatenate([np.stack(v, -1) for v in ((t, one), (one, -t), (-t, -one), (-one, t))]) * H
    core = np.clip(p, C - H, H - C)
    way = p - core
    far = np.linalg.norm(way, axis=1, keepdims=True)
    return np.where(far > 1e-9, core + way / np.maximum(far, 1e-9) * C, p)


def loops(name, rings, mat, collection, around=False, lids=()):
    """A skin over a stack of rings: rings = [points (n, 3)]. around: the last ring joins the first. lids: which ends are closed by one point."""
    n, m = len(rings[0]), len(rings)
    V = np.concatenate(rings)
    i, j = np.meshgrid(np.arange(m if around else m - 1), np.arange(n), indexing="ij")
    a, b = (i + 1) % m, (j + 1) % n
    faces, k = [np.stack((i * n + j, i * n + b, a * n + b, a * n + j), -1).reshape(-1, 4)], np.arange(n)
    for end in lids:
        V = np.concatenate([V, rings[end].mean(0)[None]])
        row = (m - 1) * n if end else 0
        tri = np.stack((np.full(n, len(V) - 1), row + k, row + (k + 1) % n), -1)
        faces.append(tri if end else tri[:, ::-1])
    return J.weld(J.mesh(name, V, faces, mat, None, collection))


def profile(half, high, full, foot):
    """Half a sweet from the ground up, as (how far out, how high): a low foot that fills its cell, so deep jelly shows between two neighbours
    instead of milk, plump sides and a back that is flat enough to keep its highlight near the edge."""
    a = np.linspace(0, pi / 2, 13)
    back = np.stack((half * np.cos(a) ** (2 / full), 0.13 + (high - 0.13) * np.sin(a) ** (2 / full)), 1)
    return np.concatenate([[(foot, 0.0), (foot - 0.004, 0.025), (half + 0.004, 0.06), (half, 0.095)], back])


def pillow(name, H, C, mat, collection, high=HIGH, n=12, full=2.3, glow=0.5):
    """A plump sweet that lies on the plane y = 0 and faces the lens. H = half its width, C = its corners' radius, in modules."""
    rings = []
    for w, y in profile(H, high, full, H + GAP / 2):
        p = square(max(w, 0.012), C * max(w, 0.012) / H, n)
        rings.append(np.stack((p[:, 0], np.full(len(p), -y), p[:, 1]), -1) * MODULE)
    o = loops(name, rings, mat, collection, lids=(0, -1))
    P = J.points(o)[:, ::2] / MODULE
    core = np.clip(P, C - H, H - C)
    J.attribute(o, "edge", 1 - np.clip((C - np.linalg.norm(P - core, axis=1) + np.minimum(H - C - np.abs(core).max(1), 0)) / glow, 0, 1))
    return o


def ring(name, mat, collection, high=HIGH, full=2.3):
    """The outer square of an eye, one cell thick and in one piece."""
    half = (1 - GAP) / 2
    side = profile(half, high, full, 0.5)
    rings = []
    for w, y in np.concatenate([side, side[-2::-1] * (-1, 1)]):
        p = square(3 + w, 0.60 + 0.20 * w / half, 40)
        rings.append(np.stack((p[:, 0], np.full(len(p), -y), p[:, 1]), -1) * MODULE)
    o = loops(name, rings, mat, collection, around=True)
    P = np.abs(J.points(o) / MODULE)
    J.attribute(o, "edge", np.clip(np.abs(np.max(P[:, ::2], axis=1) - 3) / half, 0, 1))
    return o


def slab(name, mat, collection, half, front, back, corner, r, n=96, flat=1.80, plump=0.0, dome=0.0):
    """A slab with a fat round edge between two depths. half = to its outer edge, corner = its corners' radius there, r = how far the edge
    rounds off, plump = how far each side swells out in the middle, dome = how much lower the front lies at the corners than in the middle."""
    deep, rings = (back - front) / 2, []
    ease = lambda x: x * x * (3 - 2 * x)
    inner = corner - r
    for x in np.linspace(0, 1, 10)[:-1]:
        rings.append((flat + (half - r - flat) * x, inner * ease(x), front))
    rings += [(half - r + r * np.sin(a), inner + r * np.sin(a), front + deep - deep * np.cos(a)) for a in np.linspace(0, np.pi, 37)]
    rings += [(half - r - (half - r - flat) * x, inner * ease(1 - x), back) for x in np.linspace(0, 1, 10)[1:]]
    P = []
    for H, C, y in rings:
        p = square(H, max(C, 0.0), n)
        P.append(np.stack((p[:, 0], np.full(len(p), y), p[:, 1]), -1))
    c = np.linspace(-flat, flat, n + 1)
    X, Z = np.meshgrid(c, c, indexing="ij")
    grid = np.stack((X, np.full_like(X, front), Z), -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    q = i * (n + 1) + j
    sheet, first, m = np.stack((q, q + n + 1, q + n + 2, q + 1), -1).reshape(-1, 4), len(grid), 4 * n
    i, j = np.meshgrid(np.arange(len(P) - 1), np.arange(m), indexing="ij")
    b = (j + 1) % m
    side = np.stack((first + i * m + j, first + (i + 1) * m + j, first + (i + 1) * m + b, first + i * m + b), -1).reshape(-1, 4)
    V = np.concatenate([grid, *P, grid + (0, back - front, 0)])
    x, z = V[:, 0] / half, V[:, 2] / half
    swell = lambda a, b: plump * a * np.clip(1 - b * b, 0, 1)
    V = V + np.stack((swell(x, z), dome * (x * x + z * z) / 2 * (back - V[:, 1]) / (back - front), swell(z, x)), -1)
    o = J.weld(J.mesh(name, V, [sheet, side, sheet[:, ::-1] + first + len(P) * m], mat, None, collection), 1e-4)
    P = J.points(o)
    J.attribute(o, "rim", J.ease(np.maximum(np.abs(P[:, 0]), np.abs(P[:, 2])), half - 2.2 * r, half))
    return o


def ground(x, z):
    """How far back the milk lies under a point of the code."""
    return DOME * (x * x + z * z) / MILK**2 / 2


def eyes():
    """The middles of the three big eyes, in the order they land."""
    n = len(CELLS)
    return [((c + 0.5 - n / 2) * MODULE, (n / 2 - r - 0.5) * MODULE) for r, c in ((3, 3), (3, n - 4), (n - 4, 3))]


def spots():
    """Every sweet: where it lies, and everything about it that the node group reads from its point."""
    n, rng = len(CELLS), np.random.default_rng(10)
    free = CELLS.copy()
    for r, c in ((0, 0), (0, n - 7), (n - 7, 0)):
        free[r:r + 7, c:c + 7] = False
    r, c = np.nonzero(free)
    x, z = (c + 0.5 - n / 2) * MODULE, (n / 2 - r - 0.5) * MODULE
    # along the spiral: which of its turns runs past a sweet, and how far round it is there
    turn, far = np.arctan2(z, x) / (2 * pi) % 1.0, np.hypot(x, z) / (2.6 * MODULE)
    order = np.argsort(np.argsort(np.round(far - turn) + turn)) / (len(x) - 1)
    diagonal = (r + c).astype(float)
    rank = lambda v: (np.searchsorted(np.sort(diagonal), v, "left") + np.searchsorted(np.sort(diagonal), v, "right")) / 2 / len(diagonal)      # each colour gets as many sweets as the others
    big, both = np.repeat(eyes(), 2, 0), lambda *three: np.repeat(three, 2)
    m, late = len(x), np.tile((0, BALLS[0] - RINGS[0]), 3)
    a = {
        "x": np.r_[x, big[:, 0]], "z": np.r_[z, big[:, 1]],
        "kind": np.r_[np.zeros(m), np.tile((1, 2), 3)],
        "tone": rank(np.r_[diagonal, both(6, n - 1, n - 1)]),
        "land": np.r_[SMALL[0] + (SMALL[1] - SMALL[0]) * order**0.62, both(*RINGS) + late], "late": np.r_[np.zeros(m), late],      # a ball lands so much later than its ring
        "fall": np.r_[rng.uniform(19, 27, m), both(40, 40, 40)],                # how long the way in takes, in frames
        # where it circles before: how far round, how far out, how near the lens. The eyes wait above and below the picture and wind in from there
        "round": np.r_[rng.uniform(0, 2 * pi, m), both(1.25, 1.95, 4.95)], "wind": np.r_[np.full(m, 2.3), both(0.6, -0.6, -0.6)], "circle": np.r_[np.full(m, 0.020), np.zeros(6)],
        "wide": np.r_[rng.uniform(2.9, 5.7, m), both(3.4, 3.4, 3.4)], "tall": np.r_[rng.uniform(2.3, 3.2, m), both(5.2, 5.2, 5.2)],
        "near": np.r_[rng.uniform(2.4, 7.0, m), both(5.0, 5.0, 5.0)],
        **{f"turn {w}": np.r_[rng.uniform(-0.16, 0.16, m), both(*rng.uniform(0.04, 0.08, 3) * rng.choice((-1, 1), 3))] for w in "xyz"},      # how it tumbles there, radians a frame
        "lean": np.r_[rng.normal(0, 0.035, m), np.zeros(6)], "size": np.r_[rng.uniform(0.965, 1.0, m), np.ones(6)],      # no two sweets lie quite alike
    }
    return a


# ---------------------------------------------------------------- materials
def milk():
    """Panna cotta. White, clean and even under the code; toward the edge it gets thin, and the light of the fruit below shines through."""
    m = d.material("Milk jelly", d.linear((246, 239, 231)), rough=0.34, ior=1.4, Subsurface_Scale=0.16, Coat_Weight=1.0, Coat_Roughness=0.025, Coat_IOR=1.5)
    w = Wire(m.node_tree)
    q, rim = m.node_tree.nodes["Principled BSDF"].inputs, w.new("Attribute", attribute_name="rim").outputs["Fac"]
    q["Subsurface Radius"].default_value = (1.0, 0.66, 0.54)
    w.put(w.mix(rim, J.rgb((246, 239, 231)), J.rgb((255, 222, 190))), q["Base Color"])
    w.put(rim, q["Subsurface Weight"])
    q["Emission Color"].default_value = J.rgb((255, 170, 104))
    w.put(w.math("MULTIPLY", w.math("POWER", rim, 3.0), 0.22), q["Emission Strength"])
    m.cycles.emission_sampling = "NONE"
    return m


def mango():
    """The fruit layer under the milk: half clear, juicy where it is thick, and glowing where light comes out of its edge, most of all low down."""
    thick, thin = (255, 138, 22), (255, 218, 104)
    m = J.jelly("Mango jelly", thick, thick, rough=0.12, clear=0.65, density=0.3, tint=thin)
    w = Wire(m.node_tree)
    q, face, way = m.node_tree.nodes["Principled BSDF"].inputs, w.new("LayerWeight").outputs["Facing"], w.new("VectorMath", operation="DOT_PRODUCT")
    q["Subsurface Scale"].default_value = 0.25
    w.put(w.new("NewGeometry").outputs["Normal"], way.inputs[0])
    way.inputs[1].default_value = (0.35, 0.0, -0.94)
    much = w.math("MINIMUM", w.math("ADD", w.smooth(face, 0.06, 0.72, 0.0, 0.70), w.smooth(way.outputs["Value"], 0.0, 0.9, 0.0, 0.50)), 1.0)
    color = w.mix(much, J.rgb(thick), J.rgb(thin))
    w.put(color, q["Base Color"])
    w.put(color, q["Emission Color"])
    w.put(w.math("ADD", 0.14, w.math("MULTIPLY", much, 0.40)), q["Emission Strength"])
    m.cycles.emission_sampling = "NONE"
    return m


def sweet():
    """Deep jelly, wet and lit from inside: dark in the middle, where a phone looks, clearer toward its edge, and brightest at the lower right,
    where the light that came in at the upper left gathers again. Each sweet takes its colours from its place on the diagonal."""
    m = d.material("Gummy", (1, 1, 1), rough=0.20, ior=1.4, Subsurface_Weight=0.35, Subsurface_Scale=0.02, Transmission_Weight=0.20, Coat_Weight=1.0, Coat_Roughness=0.015, Coat_IOR=1.5)
    nt = m.node_tree
    w = Wire(nt)
    q, tone, colors = nt.nodes["Principled BSDF"].inputs, w.new("Attribute", attribute_type="INSTANCER", attribute_name="tone"), []
    for four in (DEEP, LIT):
        ramp = w.new("ValToRGB")
        nt.links.new(tone.outputs["Fac"], ramp.inputs[0])
        e = ramp.color_ramp
        e.interpolation = "EASE"
        e.elements[0].position, e.elements[1].position = 0.125, 0.875
        e.elements[0].color, e.elements[1].color = J.rgb(four[0]), J.rgb(four[-1])
        for i, c in enumerate(four[1:-1]):
            e.elements.new(0.375 + 0.25 * i).color = J.rgb(c)
        colors.append(ramp.outputs[0])
    way = w.new("VectorMath", operation="DOT_PRODUCT")
    w.put(w.new("NewGeometry").outputs["Normal"], way.inputs[0])
    way.inputs[1].default_value = (0.62, 0.0, -0.78)
    edge = w.new("Attribute", attribute_name="edge").outputs["Fac"]
    lit = w.math("MULTIPLY", w.smooth(edge, 0.68, 1.0), w.smooth(way.outputs["Value"], -0.35, 0.80, 0.30, 1.0))
    color = w.mix(lit, *colors)
    w.put(color, q["Base Color"])
    w.put(color, q["Emission Color"])
    w.put(w.math("ADD", 0.03, w.math("MULTIPLY", lit, 0.45)), q["Emission Strength"])
    m.cycles.emission_sampling = "NONE"
    # part of the light goes straight through and takes the colour along: a glow on the milk instead of a grey shadow
    path, clear, mix = w.new("LightPath"), w.new("BsdfTransparent"), w.new("MixShader")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    body = out.links[0].from_socket
    w.put(colors[1], clear.inputs["Color"])
    w.put(w.math("MULTIPLY", path.outputs["Is Shadow Ray"], 0.45), mix.inputs[0])
    for a, b in ((body, mix.inputs[1]), (clear.outputs[0], mix.inputs[2]), (mix.outputs[0], out)):
        nt.links.new(a, b)
    return m


# ---------------------------------------------------------------- what moves them
CLOCK = (("Frame", "Float", 0.0), ("Complete", "Float", 800.0), ("First pat", "Float", 840.0), ("Every", "Float", 60.0), ("Pats", "Float", 4.0), ("Pat from", "Vector", (-2.35, 0.0, -0.5)))


class Ripple:
    """What runs through the jelly when an eye lands or the bear pats it. The tile and everything on it move by this one formula, so they never come apart.

    A ring of soft waves leaves the spot, gets there later the farther away it is, and dies down. lift = toward the lens; lean = how the ground
    slopes, across and up; push = sideways; jump = how high it throws the sweets round a landing eye.
    """

    PACE, BEAT, FADE = 0.17, 13.0, 9.0                      # units a frame, frames from crest to crest, frames until little is left

    def __init__(self, g, at):
        self.g, self.at = g, at
        i, m = g.input, g.math
        now = m("SUBTRACT", i["Frame"], i["Complete"])
        self.lift, self.across, self.up, self.jump, self.squeeze = 0.0, 0.0, 0.0, 0.0, 0.0
        for (x, z), when in zip(eyes(), RINGS):
            self.wave(m("SUBTRACT", now, float(when)), (x, 0.0, z), 0.045, 0.016, 0.13)
        since = m("SUBTRACT", i["Frame"], i["First pat"])
        count = m("MINIMUM", m("FLOOR", m("DIVIDE", since, i["Every"])), m("SUBTRACT", i["Pats"], 1.0))
        since = m("SUBTRACT", since, m("MULTIPLY", count, i["Every"]))
        self.wave(since, i["Pat from"], 0.030, 0.0028)
        self.wave(m("ADD", since, i["Every"]), i["Pat from"], m("MULTIPLY", 0.030, m("GREATER_THAN", count, 0.5)), 0.0)      # what is left of the pat before
        self.push = g.xyz(m("MULTIPLY", self.across, -0.05), 0.0, m("MULTIPLY", self.up, -0.05))

    def wave(self, since, spot, high, squeeze, jump=0.0):
        g = self.g
        m, away = g.math, g.vmath("MULTIPLY", g.vmath("SUBTRACT", self.at, spot), (1.0, 0.0, 1.0))
        far = g.vmath("LENGTH", away)
        old = m("SUBTRACT", since, m("DIVIDE", far, self.PACE))      # how long ago it passed here
        there = g.ease(old, 0.0, 5.0)
        size = m("MULTIPLY", m("MULTIPLY", there, high), m("MULTIPLY", m("EXPONENT", m("DIVIDE", m("MAXIMUM", old, 0.0), -self.FADE)), m("EXPONENT", m("DIVIDE", far, -3.5))))
        turn = m("MULTIPLY", old, 2 * pi / self.BEAT)
        self.lift = m("ADD", self.lift, m("MULTIPLY", size, m("SINE", turn)))
        slope = m("DIVIDE", m("MULTIPLY", m("MULTIPLY", size, m("COSINE", turn)), -2 * pi / self.BEAT / self.PACE), m("MAXIMUM", far, 0.3))
        part = g("ShaderNodeSeparateXYZ", Vector=away).outputs
        self.across = m("ADD", self.across, m("MULTIPLY", slope, part[0]))
        self.up = m("ADD", self.up, m("MULTIPLY", slope, part[2]))
        if jump:
            hop = m("MULTIPLY", m("SINE", m("MULTIPLY", m("MINIMUM", m("MAXIMUM", old, 0.0), 8.0), pi / 8)), m("EXPONENT", m("DIVIDE", far, -0.9)))
            self.jump = m("ADD", self.jump, m("MULTIPLY", hop, jump))
        if squeeze:                                         # the whole slab gets a little wider and lower, then narrower and taller
            whole = m("MULTIPLY", m("EXPONENT", m("DIVIDE", m("MAXIMUM", since, 0.0), -11.0)), m("SINE", m("MULTIPLY", m("MAXIMUM", since, 0.0), 2 * pi / 15)))
            self.squeeze = m("ADD", self.squeeze, m("MULTIPLY", whole, squeeze))

    def moved(self, much=1.0):
        """Where a point of the ground has gone. much = 0 at the tile's back, which hardly moves."""
        g = self.g
        part = g("ShaderNodeSeparateXYZ", Vector=self.at).outputs
        wide = g.xyz(g.math("MULTIPLY", part[0], self.squeeze), 0.0, g.math("MULTIPLY", part[2], g.math("MULTIPLY", self.squeeze, -1.0)))
        off = g.vmath("ADD", self.push, g.xyz(0.0, g.math("MULTIPLY", self.lift, -1.0), 0.0))
        return g.vmath("ADD", g.vmath("ADD", self.at, wide), g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=off, Scale=much).outputs[0])


def tile_group():
    """The slab: the ripple moves its front most and its back least, and its edge swings out sideways, which is what one sees from the front."""
    g = Geo("Code tile", CLOCK)
    m, here = g.math, g("GeometryNodeInputPosition").outputs[0]
    r = Ripple(g, here)
    deep = m("DIVIDE", g("ShaderNodeSeparateXYZ", Vector=here).outputs[1], THICK)
    out = g.vmath("NORMALIZE", g.vmath("MULTIPLY", here, (1.0, 0.0, 1.0)))
    swing = g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=out, Scale=m("MULTIPLY", m("MULTIPLY", r.lift, g.named("rim")), 1.5)).outputs[0]
    g.put(g("GeometryNodeSetPosition", Geometry=g.input["Geometry"], Position=g.vmath("ADD", r.moved(m("SUBTRACT", 1.0, m("MULTIPLY", deep, 0.8))), swing)).outputs[0], g.output.inputs[0])
    return g.group


def sweets_group():
    """Puts a sweet on every point and brings it there: circling in the swarm, swooping in ever faster, plop, wobble, still."""
    g = Geo("Code sweets", (("Gummy", "Object", None), ("Ring", "Object", None), ("Ball", "Object", None), *CLOCK))
    i, m, v, own = g.input, g.math, g.vmath, g.named
    home = g("GeometryNodeInputPosition").outputs[0]
    now = m("SUBTRACT", i["Frame"], i["Complete"])
    age, big, ball = m("SUBTRACT", now, own("land")), m("GREATER_THAN", own("kind"), 0.5), m("GREATER_THAN", own("kind"), 1.5)
    way = m("MINIMUM", m("MAXIMUM", m("ADD", 1.0, m("DIVIDE", m("ADD", age, own("late")), own("fall"))), 0.0), 1.0)      # 0 in the swarm, 1 on the tile
    # a sweet first gets over its place, winding round the middle, and then drops. An eye is heavy: it comes in ever faster until it hits
    aside = m("ADD", m("MULTIPLY", g.ease(way, 0.0, 0.9, 1.0, 0.0), m("SUBTRACT", 1.0, big)), m("MULTIPLY", m("SUBTRACT", 1.0, m("POWER", way, 3.5)), big))
    above = m("SUBTRACT", 1.0, m("MULTIPLY", way, way))
    # the swarm: ellipses round the tile, always in front of it, so nothing goes through it. They look as wide as "wide" says, however near they are
    near = m("ADD", own("near"), m("MULTIPLY", 0.35, m("SINE", m("ADD", m("MULTIPLY", now, 0.07), m("MULTIPLY", own("round"), 5.0)))))
    small = m("DIVIDE", m("SUBTRACT", 21.0, near), 21.0)
    angle = m("ADD", m("ADD", own("round"), m("MULTIPLY", now, own("circle"))), m("MULTIPLY", m("MULTIPLY", way, way), own("wind")))
    swarm = g.xyz(m("MULTIPLY", m("MULTIPLY", own("wide"), small), m("COSINE", angle)), m("MULTIPLY", near, -1.0), m("MULTIPLY", m("MULTIPLY", own("tall"), small), m("SINE", angle)))
    # a ball waits over its ring until that lies still
    falls = m("MINIMUM", m("MAXIMUM", m("ADD", 1.0, m("DIVIDE", age, 4.0)), 0.0), 1.0)
    waits = m("MULTIPLY", m("MULTIPLY", ball, 0.32), m("MULTIPLY", g.ease(way, 0.6, 1.0), m("SUBTRACT", 1.0, m("MULTIPLY", falls, falls))))
    r = Ripple(g, home)
    down = g.ease(way, 0.85, 1.0)
    ground = v("ADD", g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=v("SUBTRACT", r.moved(), home), Scale=down).outputs[0], home)
    at = v("ADD", v("ADD", ground, v("MULTIPLY", v("SUBTRACT", swarm, home), g.xyz(aside, above, aside))), g.xyz(0.0, m("SUBTRACT", m("MULTIPLY", m("MULTIPLY", r.jump, m("SUBTRACT", 1.0, big)), m("MULTIPLY", down, -1.0)), waits), 0.0))
    # an eye slides a little too far and swings back, ring and ball together
    hit = m("MAXIMUM", m("ADD", age, own("late")), 0.0)
    slide = m("MULTIPLY", m("MULTIPLY", big, 0.14), m("MULTIPLY", m("EXPONENT", m("DIVIDE", hit, -2.6)), m("SINE", m("MULTIPLY", hit, 2 * pi / 9))))
    at = v("ADD", at, g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=v("NORMALIZE", v("MULTIPLY", v("SUBTRACT", home, swarm), (1.0, 0.0, 1.0))), Scale=slide).outputs[0])
    # plop: flat and wide, tall and slim, and so on, dying down; the eyes are heavier and slower. Later the ripple plays with it a little
    old = m("MAXIMUM", age, 0.0)
    beat, fade = m("ADD", 6.5, m("MULTIPLY", big, 2.5)), m("ADD", 4.0, m("MULTIPLY", big, 0.6))
    squash = m("MULTIPLY", m("MULTIPLY", m("EXPONENT", m("DIVIDE", old, m("MULTIPLY", fade, -1.0))), m("SINE", m("DIVIDE", m("MULTIPLY", old, 2 * pi), beat))), -0.52)
    high = m("ADD", m("ADD", 1.0, squash), m("MULTIPLY", m("MULTIPLY", r.lift, 4.5), down))
    flat = m("POWER", high, -0.28)
    size = m("MULTIPLY", own("size"), m("ADD", 1.0, m("MULTIPLY", aside, 0.75)))
    plump = m("SUBTRACT", 2.1, m("MULTIPLY", down, 1.1))      # a plump cube in the air, a flat sweet on the tile
    scale = g.xyz(m("MULTIPLY", size, flat), m("MULTIPLY", m("MULTIPLY", size, high), plump), m("MULTIPLY", size, flat))
    # it tumbles in the swarm and lies flat before it lands. On the tile it leans with the ground
    left = m("MULTIPLY", m("SUBTRACT", m("SUBTRACT", own("land"), own("late")), now), aside)
    x, z = (g("ShaderNodeSeparateXYZ", Vector=home).outputs[k] for k in (0, 2))
    back, side = m("SUBTRACT", r.up, m("MULTIPLY", z, DOME / MILK**2)), m("SUBTRACT", m("MULTIPLY", x, DOME / MILK**2), r.across)
    tilt = g.xyz(m("ADD", m("MULTIPLY", own("turn x"), left), m("MULTIPLY", back, down)), m("ADD", m("MULTIPLY", own("turn y"), left), own("lean")), m("ADD", m("MULTIPLY", own("turn z"), left), m("MULTIPLY", side, down)))
    turn = g("FunctionNodeEulerToRotation", Euler=tilt).outputs[0]
    whole = g("GeometryNodeJoinGeometry")
    for kind, name in enumerate(("Gummy", "Ring", "Ball")):
        what = g("GeometryNodeObjectInfo", {"transform_space": "ORIGINAL"}, Object=i[name], As_Instance=True).outputs["Geometry"]
        mine = m("COMPARE", own("kind"), float(kind), 0.1)
        moved = g("GeometryNodeSetPosition", Geometry=i["Geometry"], Position=at).outputs[0]
        g.put(g("GeometryNodeInstanceOnPoints", Points=moved, Selection=mine, Instance=what, Rotation=turn, Scale=scale).outputs[0], whole.inputs[0])
    g.put(whole.outputs[0], g.output.inputs[0])
    return g.group


def build(tray):
    base, parts, gum = tray("tile"), tray("sweets"), sweet()
    slab("Tile", milk(), base, half=MILK, front=0.0, back=0.42, corner=0.50, r=0.26, plump=0.03, dome=DOME)
    slab("Tile mango", mango(), base, half=OUT / 2, front=0.10, back=THICK, corner=0.70, r=0.26, plump=0.03)
    pillow("Gummy", (1 - GAP) / 2, 0.30, gum, parts)
    ring("Eye ring", gum, parts)
    pillow("Eye ball", 1.5 - GAP / 2, 1.30, gum, parts, n=24, glow=0.7)
    a = spots()
    me = bpy.data.meshes.new("Code points")
    me.from_pydata([(x, ground(x, z), z) for x, z in zip(a.pop("x"), a.pop("z"))], [], [])
    for name, values in a.items():
        J.attribute(me, name, values)
    d.new_object("Code points", me, tray("points"))
    tile_group()
    sweets_group()


PIECES = []                                                 # gummy_code.py places these itself
