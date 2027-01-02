"""Shot 10, the company of the gummy code: what floats round the tile and tells what the code is for.

The raspberry bear of shot 8 holds a puffy toy phone up: scan me. A speech bubble says write to me, two linked rings say let's
connect, a heart says like. Everything is modelled here; hang() puts it round the tile and moves it.

All places are in the tile's own coordinates: 0 is the middle of its front face, x to the right, y away from the lens, z up.
"""

from math import cos, exp, pi, radians, sin

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import dip_style as d
import jelly as J
import worlds
from build_manicure import gummy, settle
from jelly import attribute, ball, ease, lump, melt, noodle, points, solid
from shot_tools import behave, glide
from world_together import rainbow

EDGE, RIM = 2.43, 0.25                                      # the tile reaches this far to every side; radius of its plump edge


def placed(at, turn, size=1.0):
    return Matrix.LocRotScale(Vector(at), Euler([radians(a) for a in turn]), Vector((size,) * 3))


# ---------------------------------------------------------------- the pose: the arms are modelled to fit it
BEAR = dict(at=(-3.56, 0.84, -0.50), turn=(-3, -5, 18), size=0.75)      # sits on the noodle beside the tile, its head free
REST = placed(**BEAR)
PAW = Vector((-2.61, -0.14, -0.58))                         # the paw that lies on the tile's edge, in front of the rim
PHONE = dict(at=(-4.27, -0.52, 0.66), turn=(-6, -9, 14), size=0.86)      # held up beside its head, screen towards us
GRIP = Vector((-4.14, -0.76, -0.08))                        # the paw that holds it, in front of its lower end
PAT_AT = (-EDGE + 0.12, PAW.z)
SHOULDER = np.array((1.10, -0.25, 0.72))                    # the bear's own units; the other one is mirrored
NECK = np.array((0, 0, 1.10))                               # and what its head turns on
inside = lambda p: np.array(REST.inverted() @ Vector(p))    # from the tile's coordinates into the bear's
ARMS = {"pat": (SHOULDER, inside(PAW)), "lift": (SHOULDER * (-1, 1, 1), inside(GRIP))}
# what each arm turns about: away from the tile, and down beside its body
AXIS = {"pat": np.cross(ARMS["pat"][1] - ARMS["pat"][0], (-0.45, -0.60, 0.75)), "lift": np.cross((0, 0, 1), ARMS["lift"][1] - ARMS["lift"][0])}
AXIS = {k: v / np.linalg.norm(v) for k, v in AXIS.items()}


# ================================================================ the bear
def sways():
    """What the shot moves in the jelly. The belly rings and the whole bear sways; the head turns on its neck; one arm pats the tile (Pat turns it
    at the shoulder, Plant and Twist hold its paw where it is wanted while the bear moves), the other lifts the phone."""
    from build_nails import Geo

    zero = (0.0, 0.0, 0.0)
    g = Geo("Link jelly moves", (("Ring", "Float", 0.0), ("Sway", "Vector", zero), ("Head", "Vector", zero), ("Pat", "Float", 0.0), ("Plant", "Vector", zero), ("Twist", "Vector", zero), ("Lift", "Float", 0.0), ("Even", "Int", 1)))
    i, v = g.input, g.vmath
    scaled = lambda a, b: g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=a, Scale=b).outputs[0]
    turned = lambda p, about, how, share: g("ShaderNodeVectorRotate", {"rotation_type": "EULER_XYZ"}, Vector=p, Center=tuple(about), Rotation=scaled(how, share)).outputs[0]
    p = g("GeometryNodeInputPosition").outputs[0]
    p = v("ADD", p, v("ADD", scaled(g("GeometryNodeInputNormal").outputs[0], g.math("MULTIPLY", i["Ring"], g.named("belly"))), scaled(i["Sway"], g.named("loose"))))
    p = turned(p, NECK, i["Head"], g.named("head"))
    p = turned(p, ARMS["pat"][1], i["Twist"], g.named("arm pat"))
    for name, label in (("pat", "Pat"), ("lift", "Lift")):
        p = g("ShaderNodeVectorRotate", {"rotation_type": "AXIS_ANGLE"}, Vector=p, Center=tuple(ARMS[name][0]), Axis=tuple(AXIS[name]), Angle=g.math("MULTIPLY", i[label], g.named(f"arm {name}"))).outputs[0]
    p = v("ADD", p, scaled(i["Plant"], g.named("arm pat")))
    geometry = g("GeometryNodeSetPosition", Geometry=i["Geometry"], Position=p).outputs[0]
    # evened out: the mesh is made of small squares, and their ripple would tear the edges of a highlight. Not for the parts of the face
    even = g("GeometryNodeBlurAttribute", {"data_type": "FLOAT_VECTOR"}, Value=g("GeometryNodeInputPosition").outputs[0], Iterations=g.math("MULTIPLY", i["Even"], 8), Weight=1.0)
    g.put(g("GeometryNodeSetPosition", Geometry=geometry, Position=next(o for o in even.outputs if o.enabled)).outputs[0], g.output.inputs[0])


def bear(c, mat, dark):
    """The bear of shot 8 (build_manicure.py), the same body, head and face, with two new arms."""
    neck, lean = NECK, radians(11)
    tilt = np.array(((cos(lean), 0, sin(lean)), (0, 1, 0), (-sin(lean), 0, cos(lean))))
    on_head = lambda q: (np.asarray(q, float) - neck) @ tilt.T + neck
    # the tile's edge as the bear feels it: an upright round bar that the paw moulds itself to
    k = BEAR["size"]
    bar = [inside((-EDGE + 0.14 + 0.26, 0.26, z)) for z in (PAW.z - 1.2, PAW.z + 1.2)]

    def arm(P, name):
        a, b = ARMS[name]
        if name == "lift":
            return noodle(P, a, b, 0.44, 0.40)
        palm = melt(0.10, noodle(P, a, inside(PAW - Vector((0.10, 0, 0))), 0.42, 0.29), lump(P, inside(PAW - Vector((0.09, 0, 0))), np.array((0.25, 0.23, 0.31)) / k))
        # three fat toes that point across the edge towards the code
        toe = lambda j: lump(P, inside(PAW + Vector((0.205 - 0.015 * j * j, -0.03, 0.225 * j))), np.array((0.140, 0.165, 0.132)) / k)
        out = melt(0.04, palm, *(toe(j) for j in (-1, 0, 1)))
        return out

    def trunk(P):
        side, head = P.copy(), (P - neck) @ tilt + neck
        ears = head.copy()
        side[..., 0], ears[..., 0] = np.abs(side[..., 0]), np.abs(ears[..., 0])
        top = melt(
            0.12,
            lump(head, (0, -0.06, 1.86), (1.20, 0.96, 0.96)),
            lump(ears, (0.50, -0.42, 1.52), (0.56, 0.50, 0.46)),                     # cheeks
            lump(head, (0, -0.88, 1.56), (0.46, 0.40, 0.34)),
            lump(ears, (0.90, 0.04, 2.60), (0.40, 0.28, 0.40)),
        )
        low = melt(
            0.12,
            lump(P, (0, 0.0, -0.05), (1.36, 1.06, 1.36)),
            lump(P, (0, -0.32, -0.22), (1.16, 0.98, 1.08)),
            lump(side, (0.83, -0.66, -1.20), (0.57, 0.78, 0.50)),
        )
        return top, low, side, ears

    def body(P):
        top, low, side, ears = trunk(P)
        out = melt(0.19, top, melt(0.15, low, arm(P, "pat"), arm(P, "lift")))
        for at, r, soft, where in (((0.92, -0.34, 2.64), 0.23, 0.06, ears), ((0.83, -1.60, -1.20), 0.22, 0.05, side), ((0.40, -1.07, 1.98), (0.17, 0.13, 0.20), 0.04, ears)):
            out = -melt(soft, -out, lump(where, at, r))     # pressed in: the ears, the soles, a seat for each eye
        return -melt(0.09, -out, noodle(P, *bar, 0.25 / k, 0.25 / k))

    o = solid("Bear", body, (-2.6, -2.4, -2.2), (2.6, 1.5, 3.3), mat, c, step=0.055)
    me = o.data
    settle(me, body)
    if "custom_normal" in me.attributes:                    # they would stay behind when the belly rings
        me.attributes.remove(me.attributes["custom_normal"])
    P = points(me)
    n = np.empty(len(P) * 3)
    me.vertices.foreach_get("normal", n)
    tree = BVHTree.FromPolygons(P.tolist(), [q.vertices for q in me.polygons])
    through = [tree.ray_cast(Vector(a - 0.02 * b), Vector(-b))[3] or 0.0 for a, b in zip(P, n.reshape(-1, 3))]
    paw = np.exp(-((np.linalg.norm(P - ARMS["pat"][1], axis=1) / 0.66) ** 6))      # between the toes it would jump from pale to dark
    attribute(me, "thin", np.exp(-np.array(through) / 0.95) * (1 - paw) + 0.16 * paw)      # light comes through where it is thin
    skin_ = lambda x, z, out=0.0: np.array(tree.ray_cast(Vector((*on_head((x, -1, z))[:1], -4, on_head((x, -1, z))[2])), Vector((0, 1, 0)))[0]) - (0, out, 0)
    face = [ball(f"Bear {name}", dark, c, 1.0, skin_(x, z, out), r) for name, x, z, out, r in (
        ("eye left", -0.40, 1.98, 0.0, (0.130, 0.080, 0.155)), ("eye right", 0.40, 1.98, 0.0, (0.130, 0.080, 0.155)), ("nose", 0, 1.74, -0.01, (0.165, 0.10, 0.115)))]
    for q in face:
        q.rotation_euler = (0, lean, 0)
    face.append(J.tube("Bear smile", [skin_(x, 1.435 + 0.95 * x * x, 0.004) for x in np.linspace(-0.25, 0.25, 11)], 0.027, dark, c, rows=60, ring=20))
    for q in (o, *face):
        P = points(q) + np.array(q.location)
        attribute(q, "belly", np.exp(-((np.linalg.norm(P - (0, -1.1, -0.1), axis=1) / 0.95) ** 2)) * (q == o))
        loose = np.sign(P[:, 2]) * (np.abs(P[:, 2]) / 2.2) ** 2
        attribute(q, "loose", loose if q == o else np.full(len(P), loose.mean()))      # a face must not stretch
        head = ease(P[:, 2], 0.50, 1.30)                    # the face rides on the head (the_bear), so its parts have none of the rest
        for name, (a, b) in ARMS.items():                   # how far a point goes along when an arm turns: not at the shoulder, all the way at the paw
            if q == o:
                top, low, *_ = trunk(P)
                own = 1 / (1 + np.exp(np.clip((arm(P, name) - melt(0.15, top, low)) / 0.10, -40, 40)))
                head = head * (1 - own)
                attribute(q, f"arm {name}", own * ease((P - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 0.85))
            else:
                attribute(q, f"arm {name}", np.zeros(len(P)))
        attribute(q, "head", head if q == o else np.zeros(len(P)))
    P = (points(o) - neck) @ tilt + neck                    # round eyes, nose and mouth the skin is softer: see build()
    attribute(me, "face", (1 - ease(np.hypot(P[:, 0] / 0.80, (P[:, 2] - 1.72) / 0.58), 0.75, 1.30)) * ease(-P[:, 1], 0.0, 0.4))
    # finer once and for all: done in the shot it would take a second for every frame
    s = o.modifiers.new("finer", "SUBSURF")
    s.levels = s.render_levels = 1
    fine = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = fine
    bpy.data.meshes.remove(me)
    fine.name = "Bear"
    fine.polygons.foreach_set("use_smooth", np.ones(len(fine.polygons), bool))
    return o


# ================================================================ the toys
def slab(P, wide, high, deep, corner, edge, puffed=0.0):
    """Distance to an upright plate with round corners and round edges; puffed blows its faces up a little."""
    x, y, z = np.abs(P[..., 0]), np.abs(P[..., 1]), np.abs(P[..., 2])
    a, b = x - (wide / 2 - corner), z - (high / 2 - corner)
    flat = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - corner
    half = deep / 2 + puffed * np.clip(1 - (2 * x / wide) ** 2, 0, 1) * np.clip(1 - (2 * z / high) ** 2, 0, 1)
    u, v = flat + edge, y - (half - edge)
    return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - edge


def plump(line, notch, tip):
    """A heart's outline with its point rounded off. notch, tip = share of the way round that is evened out up there and down there."""
    q = J.outline(line, 512)
    k = np.fft.fftfreq(len(q)) * len(q)
    even = lambda soft: np.fft.ifft(np.fft.fft(q[:, 0] + 1j * q[:, 1]) * np.exp(-0.5 * (2 * pi * k * soft) ** 2)).view(float).reshape(-1, 2)
    low = ease(-q[:, 1] / np.abs(q[:, 1]).max(), -0.35, 0.65)[:, None]
    return even(notch) * (1 - low) + even(tip) * low


def corners(name, wide, high, arm, thick, y, mat, c, soft=0.10):
    """Four fat corner brackets, as a phone's camera draws them round a code."""
    out = []
    for k, (sx, sz) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
        x, z = sx * wide / 2, sz * high / 2
        bend = [(x - sx * soft * (1 - sin(a)), y, z - sz * soft * (1 - cos(a))) for a in np.linspace(0, pi / 2, 7)]
        out.append(J.tube(f"{name} {k + 1}", [(x - sx * arm, y, z), (x - sx * (arm + soft) / 2, y, z), *bend, (x, y, z - sz * (arm + soft) / 2), (x, y, z - sz * arm)], thick, mat, c, rows=120, ring=28))
    return out


def screen(name, low, high):
    """A lit screen under glossy glass, one colour melting into the other from bottom to top."""
    m = J.lacquer(name, low)
    w, q = J._node(m)
    co, sep = w.new("TexCoord"), w.new("SeparateXYZ")
    m.node_tree.links.new(co.outputs["Object"], sep.inputs[0])
    tone = w.mix(w.smooth(sep.outputs[2], -0.70, 0.70), J.rgb(low), J.rgb(high))
    w.put(tone, q["Base Color"])
    w.put(tone, q["Emission Color"])
    q["Emission Strength"].default_value = 0.75
    m.cycles.emission_sampling = "NONE"
    return m


def lit(m, much):
    """A thing drawn on the screen shines with it."""
    q = m.node_tree.nodes["Principled BSDF"].inputs
    q["Emission Color"].default_value, q["Emission Strength"].default_value = q["Base Color"].default_value, much
    m.cycles.emission_sampling = "NONE"
    return m


def phone(c):
    """A puffy toy phone: lit screen with a camera's four corners round a heart, a speaker slot, two fat buttons."""
    wide, high, deep = 1.04, 1.80, 0.36
    solid("Phone", lambda P: slab(P, wide, high, deep, 0.30, 0.17, 0.02), (-0.62, -0.30, -1.0), (0.62, 0.30, 1.0), J.vinyl("Phone vinyl", (255, 208, 84), edge=(255, 232, 160)), c, step=0.026)
    glass = solid("Phone screen", lambda P: slab(P - (0, -deep / 2 - 0.005, 0), 0.84, 1.56, 0.07, 0.21, 0.034, 0.018), (-0.50, -0.30, -0.86), (0.50, -0.08, 0.86), screen("Phone screen", (226, 96, 196), (96, 84, 236)), c, step=0.018)
    white = lit(J.lacquer("Phone white", (255, 250, 246)), 0.55)
    front = -deep / 2 - 0.058
    corners("Phone corner", 0.58, 0.62, 0.17, 0.034, front, white, c, soft=0.09)
    h = J.puff("Phone heart", J.heart(0.155), 0.12, white, c, step=0.008)
    h.location = (0, front - 0.004, 0)
    J.tube("Phone speaker", [(-0.10, front + 0.012, 0.655), (0, front + 0.012, 0.655), (0.10, front + 0.012, 0.655)], 0.026, J.lacquer("Phone dark", (52, 34, 120)), c, rows=60, ring=20)
    for z, long in ((0.46, 0.13), (0.10, 0.08)):
        J.tube(f"Phone button {z}", [(wide / 2 - 0.004, 0, z - long), (wide / 2 - 0.004, 0, z), (wide / 2 - 0.004, 0, z + long)], 0.042, bpy.data.materials["Phone vinyl"], c, rows=60, ring=20)
    return glass


def toys(tray):
    # a speech bubble with three pearls: somebody is about to answer
    c = tray("chat")
    talk = lambda P: melt(0.07, slab(P, 1.70, 1.24, 0.62, 0.56, 0.30, 0.03), noodle(P, (-0.34, 0.0, -0.34), (-0.64, -0.02, -0.76), 0.30, 0.165))
    solid("Speech bubble", talk, (-1.1, -0.5, -1.1), (1.1, 0.5, 0.85), J.pearl("Chat shell", (255, 246, 240), 440), c, step=0.032)
    ball("Chat dot", J.lacquer("Chat dots", (232, 32, 92), edge=(255, 120, 150)), tray("chat dot"), 0.158)
    # two links of a chain, one through the other
    c = tray("rings")
    oval = lambda at, turn: [tuple(Matrix.Translation(at) @ Euler([radians(q) for q in turn]).to_matrix().to_4x4() @ Vector((0.50 * cos(a), 0, 0.41 * sin(a)))) for a in np.arange(12) * pi / 6]
    J.tube("Link one", oval((-0.29, 0, 0), (-26, 0, 0)), 0.150, J.lacquer("Link lacquer", (255, 190, 40), edge=(255, 232, 150)), c, rows=260, ring=48, closed=True)
    J.tube("Link two", oval((0.29, 0, 0), (46, 0, 0)), 0.150, J.glitter("Link glitter", (142, 84, 230), flake=(240, 222, 255), size=0.016, share=0.45, edge=(214, 184, 255)), c, rows=260, ring=48, closed=True)
    # a heart, blown up like a foil balloon, with its weld
    J.puff("Heart", plump(J.heart(0.78), 0.016, 0.055), 0.66, J.satin("Heart satin", (240, 44, 104), shine=(255, 190, 206), gloss=0.26), tray("heart"), step=0.02, seam=0.022, seam_mat=J.satin("Heart cord", (255, 150, 176)))
    # a powder-puff ball
    c, soft = tray("fur ball"), J.plush("Link fur", (255, 212, 226), (255, 238, 244))
    core = ball("Fur ball", d.material("Link fur, inside", d.linear((255, 212, 226)), rough=0.8), c)
    J.fur("Fur ball hair", core, soft, c, count=80000, length=0.30, thick=0.0036)
    peach = J.jelly("Link peach jelly", (255, 192, 168), deep=(255, 168, 146), clear=0.45)      # as in shot 9; here, far from the lamps, it needs a little light of its own
    q = peach.node_tree.nodes["Principled BSDF"].inputs
    q["Emission Color"].default_value, q["Emission Strength"].default_value = (*d.linear((255, 180, 150)), 1), 0.42
    # what sets the pale tile off: a deep grape form, a peach one, and a fat noodle that is the bear's seat and runs behind the tile to the links
    J.solid("Grape form", lambda P: melt(0.22, lump(P, (-0.30, 0, 0.42), (0.98, 0.70, 0.92)), lump(P, (0.72, 0.05, 0.10), (0.74, 0.60, 0.72)), lump(P, (0.02, 0, -0.66), (0.80, 0.62, 0.66))),
            (-1.7, -1.1, -1.7), (1.8, 1.1, 1.7), J.vinyl("Grape vinyl", (122, 74, 214), edge=(196, 158, 255)), tray("grape form"), step=0.036)
    J.solid("Peach form", lambda P: melt(0.24, lump(P, (-0.42, 0, 0.36), (0.86, 0.62, 0.80)), lump(P, (0.62, 0.05, -0.06), (0.86, 0.62, 0.78)), lump(P, (-0.20, 0, -0.62), (0.78, 0.58, 0.60))),
            (-1.6, -1.0, -1.6), (1.8, 1.0, 1.5), peach, tray("peach form"), step=0.036)
    J.tube("Noodle", NOODLE, THICK, rainbow("Link noodle vinyl", [(0.0, (84, 112, 236)), (0.26, (112, 122, 244)), (0.42, (150, 120, 240)), (0.60, (96, 160, 244)), (0.80, (40, 190, 200)), (1.0, (120, 232, 208))]), tray("noodle"), rows=700, ring=64)


NOODLE = [(-5.02, 0.95, -1.12), (-5.00, 0.92, -1.62), (-4.52, 0.88, -1.98), (-3.55, 0.90, -2.06), (-2.45, 1.25, -1.84), (-0.90, 1.75, -1.10), (0.90, 1.80, -0.60), (2.30, 1.30, -0.42), (3.10, 1.00, -0.56), (3.95, 0.86, -0.60), (4.76, 0.76, -0.26), (5.04, 0.68, 0.34), (4.78, 0.62, 0.80)]
THICK = [0.28, 0.31, 0.33, 0.34, 0.34, 0.34, 0.33, 0.31, 0.30, 0.30, 0.31, 0.31, 0.28]


def build(tray):
    sways()
    skin = gummy("Link jelly", (255, 62, 100), (255, 122, 128))      # the very jelly of shot 8
    for n in skin.node_tree.nodes:                          # light runs a fixed way into it: a smaller bear would look paler and flatter
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Subsurface Scale"].default_value *= BEAR["size"]
        elif n.type == "VOLUME_ABSORPTION":
            n.inputs["Density"].default_value /= BEAR["size"]
    # eyes, snout and cheeks would tear a clear window into splinters. There the skin is rougher, and the window turns into a soft sheen
    w, q = J._node(skin)
    face = w.new("Attribute", attribute_name="face").outputs["Fac"]
    for name, more in (("Roughness", 0.24), ("Coat Roughness", 0.54)):
        w.put(w.math("ADD", q[name].default_value, w.math("MULTIPLY", face, more)), q[name])
    bear(tray("bear"), skin, J.lacquer("Link jelly, face", (190, 14, 58)))
    phone(tray("phone"))
    toys(tray)


PIECES = []                                                 # hang() places them


# ================================================================ in the shot
# Until the code is complete the bear only looks out from behind the tile. HIDE: just the tip of an ear is seen. PEEK: it leans out head first, one
# paw on the tile's edge. Head = nod, tilt, turn in degrees
HIDE = dict(at=(-1.38, 2.00, -0.35), turn=(4, -21, 4), head=(0, 6, 0))
PEEK = dict(at=(-2.30, 1.96, -0.26), turn=(5, -46, 2), head=(-5, 16, 4))
HOLDS = [Vector(q) for q in ((-1.95, 1.05, 0.10), (-3.45, 0.75, 0.16), (-2.60, -0.10, 0.02))]      # that paw comes round the edge and stays on it
DOWN, UP = dict(Pat=0.0, Lift=1.35), dict(Pat=0.85, Lift=-0.85)      # the arms in radians: one hangs beside the body; both thrown up when it jumps out

# (piece, where, size, how it is turned, sway, bob, where it comes from, frame it sets off counted from the shot's first). No way: it is there from the start
HANG = (
    ("link noodle", (0, 0, 0), 1.0, (0, 0, 0), (0.6, 0.8, 0.5), 0.03, None, 0),
    ("link grape form", (3.75, 2.6, 1.25), 1.55, (0, 8, 0), (3, 4, 3), 0.05, None, 0),
    ("together tide form", (-4.18, 4.40, 0.72), 1.80, (0, -8, 0), (3, 4, 3), 0.05, None, 0),
    ("link peach form", (3.81, 4.80, -1.97), 1.33, (0, 18, 0), (3, 4, 3), 0.05, None, 0),
    ("link rings", (4.12, 0.02, -0.72), 1.06, (0, 32, -10), (6, 5, 8), 0.05, (4.2, 0, 0.6), 34),
    ("link heart", (2.94, -0.62, -1.58), 1.0, (-6, 10, -10), (5, 5, 8), 0.05, (1.2, 0, -3.4), 26),
    ("link fur ball", (4.50, -0.35, -2.08), 0.40, (0, 0, 0), (8, 8, 8), 0.06, (2.6, 0, -2.6), 54),
    ("together pearl", (2.66, -0.45, 0.08), 0.18, (0, 0, 0), (0, 0, 0), 0.05, (4.4, 0, -1.2), 62),
    ("together pearl", (4.86, -0.40, 0.72), 0.24, (0, 0, 0), (0, 0, 0), 0.06, (2.6, 0, 1.0), 58),
    ("together pearl", (-2.72, -0.25, -2.02), 0.26, (0, 0, 0), (0, 0, 0), 0.06, (-1.4, 0, -2.6), 50),
    ("together pearl", (-4.95, -0.30, -0.72), 0.15, (0, 0, 0), (0, 0, 0), 0.06, (-2.2, 0, -0.6), 66),
)
CHAT = ((3.42, -0.42, 1.40), 1.20, (4, 6, -10), (3.4, 0, 2.4), 42)      # the speech bubble: where, size, how it is turned, where it comes from, when
# bubbles that rise beside the tile, in lanes where nothing else hangs, and never in front of the fur ball: (across, away, size, frame it enters from below counted from the first, how fast)
RISING = ((-5.00, 1.95, 0.24, -40, 0.030), (-2.98, 2.55, 0.33, 58, 0.031), (4.72, 1.33, 0.17, 40, 0.034), (-5.10, 1.95, 0.29, 150, 0.027), (4.70, 1.33, 0.165, 205, 0.032))
# (where, size, which share of the hold is over when it flashes)
STARS = (((-4.64, -0.8, 2.14), 0.26, (0.16, 0.62)), ((2.62, -0.8, 2.34), 0.22, (0.34, 0.86)), ((4.62, -0.8, 2.16), 0.24, (0.08, 0.50)), ((-2.72, -0.8, 2.00), 0.17, (0.26, 0.74)), ((2.62, -0.8, -2.34), 0.18, (0.42, 0.94)))


def spring(t, period=26.0, fade=5.0):
    """From 0 to 1 the way something soft arrives: quick, a little too far, back again."""
    w = 2 * pi / period
    return 0.0 if t <= 0 else 1 - exp(-t / fade) * (cos(w * t) + sin(w * t) / (w * fade))


def after(f, shoves, period=9.0, fade=9.0):
    """The wobble of something soft: shoves = [(frame, how much)], each one rings and dies away."""
    return sum(much * exp(-(f - at) / fade) * sin(2 * pi * (f - at) / period) for at, much in shoves if f > at)


def pat(t):
    """How high the paw is lifted, t frames from the moment it lands: up softly, down with a slap, one tiny bounce."""
    if t <= -20 or t >= 14:
        return 0.0
    if t < -7:
        return glide((t + 20) / 13)
    return 1 - (t + 7) ** 2 / 49 if t < 0 else 0.10 * sin(pi * t / 7) * exp(-t / 4) if t < 7 else 0.0


def fetch(s, name):
    """One of this file's collections, linked when a shot first asks for it."""
    if name not in s.lib:
        with bpy.data.libraries.load(str(d.WORLD["link"]), link=True) as (src, own):
            own.collections = [name]
        s.lib[name] = own.collections[0]
    return s.lib[name]


def the_bear(s, tile, done, pats):
    """The bear on its rig. BEAR carries it; its properties make the belly ring, the whole bear sway, one paw pat and the other lift the phone.

    done = the frame the code is complete: until then the bear only looks out from behind the tile (and ducks when the first big eye lands beside it),
    then it pops out and holds the phone up.
    """
    from gummy_code import RINGS
    from nail_done import act, obey

    with bpy.data.libraries.load(str(d.WORLD["link"]), link=True) as (src, own):
        own.node_groups = ["Link jelly moves"]
    c, frames = s._collection("BEAR"), range(s.first - 3, s.last + 6)
    hug = s.empty("BEAR", tile, REST.translation, REST.to_euler(), 1.2, "CIRCLE", controls=True)
    for key in ("Ring", "Sway", "Head", "Pat", "Plant", "Twist", "Lift"):
        hug[key] = [0.0, 0.0, 0.0] if key in ("Sway", "Head", "Plant", "Twist") else 0.0

    def follow(o, path, key):
        """A turning part takes its angles from one of the bear's properties, like the jelly itself."""
        curves = o.driver_add(*path)
        for i, fc in enumerate(curves if isinstance(curves, list) else [curves]):
            fc.driver.type = "SUM"
            v = fc.driver.variables.new()
            v.targets[0].id, v.targets[0].data_path = hug, f'["{key}"]' + (f"[{i}]" if isinstance(curves, list) else "")

    skull = s.empty("BEAR HEAD", hug, NECK, size=0.4)
    follow(skull, ("rotation_euler",), "Head")
    for k, o in enumerate(sorted(fetch(s, "link bear").objects, key=lambda o: -len(o.data.vertices))):
        q = d.new_object(o.name, o.data, c, skull if k else hug, o.location - Vector(NECK) if k else o.location, o.rotation_euler)
        obey(q, behave(q, own.node_groups[0], Even=int(k == 0))[1], hug)

    look, thump, again, out, land = s.first + 16, done + RINGS[0], done + RINGS[0] + 11, done + 3, done + 15      # it looks out, ducks, looks again, pops out, sits down
    lean = lambda f: spring(f - look, 34, 8.0) * (1 - glide((f - thump) / 5)) + spring(f - again, 26, 7.0)
    free = lambda f, late=0.0: spring(f - out - late, 30, 6.0)
    beats = [(p, 1.0) for p in pats]
    gaze = lambda f: sum(glide((f - q + 30) / 14) * (1 - glide((f - q - 4) / 16)) for q in pats)      # it looks at the code, pats it, and looks at us again
    sits = dict(BEAR, head=(0, 0, 0))

    def way(key, f, late=0.0, most=9.0):
        a, b, r = (np.array(q[key], float) for q in (HIDE, PEEK, sits))
        p = a + (b - a) * lean(f)
        return p + (r - p) * min(most, free(f, late))

    def at(f):
        p, deep = way("at", f), way("at", f, 2.5, 1.0)       # sideways first, forward a little later: round the tile's edge, not through it
        hop = 0.42 * sin(pi * min(1.0, max(0.0, (f - out) / (land - out))))
        return Vector((p[0], deep[1], p[2] + hop + 0.020 * sin(2 * pi * (f - land) / 84) * (f > land) + 0.03 * sin((f - look) / 7.0) * (look < f < out)))

    def turn(f):
        rock = 2.2 * sum(pat(f - q) for q in pats)           # it leans back while the paw is up, and in when it lands
        return way("turn", f, 1.0) + (0.8 * sin(2 * pi * f / 96), -rock + after(f, [(q, 1.6) for q in pats], 13, 9) + 1.0 * sin(2 * pi * f / 124), 2.0 * sin(2 * pi * f / 150))

    def head(f):
        # its eyes follow the first big eye from the right over the top until that lands beside it
        seek = (1 - free(f)) * glide((f - look) / 8)
        return way("head", f, 1.0) + np.array((-3.0, 0.0, 16.0 * (1 - glide((f - look - 4) / 30)))) * seek + np.array((2.0, 3.0, 11.0)) * gaze(f) + (after(f, [(thump, 5.0), (land, 6.0)] + [(q, 2.0) for q in pats], 14, 9), 0, 0)

    def shape(f):
        v = after(f, [(look, 0.05), (thump, -0.08), (again, 0.05), (out, 0.07), (land, -0.10)] + [(q, -0.030) for q in pats], 11, 8) + 0.007 * sin(2 * pi * f / 60)
        return tuple(BEAR["size"] * k for k in (1 - 0.5 * v, 1 - 0.5 * v, 1 + v))

    def planted(f):
        """What holds the paw in place on the tile while the bear moves: how far to push it and how to turn it, in the bear's own units."""
        early = 1 - glide((f - out - 1) / 6)                 # while it peeks, and again from the moment the paw has come down beside the code
        hold = glide((f - land - 6) / 8)
        u, (a, b, r) = glide((f - look + 5) / 9), HOLDS
        holds = a * (1 - u) ** 2 + b * 2 * u * (1 - u) + r * u * u
        spin = Euler([radians(q) for q in turn(f)])
        back = Matrix.LocRotScale(at(f), spin, Vector(shape(f))).inverted()
        push = (back @ holds - Vector(ARMS["pat"][1])) * early + (back @ PAW - Vector(ARMS["pat"][1])) * hold
        twist = (spin.to_matrix().inverted() @ REST.to_quaternion().to_matrix()).to_euler()
        return tuple(push), tuple(q * (early + hold) for q in twist)

    up = lambda f: glide((f - out - 1) / 7)                 # arms from beside the body to thrown up, and from there to their work
    swing = lambda key, f, landed: (DOWN[key] + (UP[key] - DOWN[key]) * up(f)) * (1 - landed)
    s.key(hug, "location", [(f, at(f)) for f in frames])
    s.key(hug, "rotation_euler", [(f, [radians(q) for q in turn(f)]) for f in frames])
    s.key(hug, "scale", [(f, shape(f)) for f in frames])
    act(hug, "Ring", [(f, after(f, [(thump, 0.04), (done, 0.05), (land, 0.16)] + [(q, 0.060) for q in pats], 8.5, 9)) for f in frames])
    act(hug, "Sway", [(f, [after(f, [(look, -0.06), (thump, 0.10), (again, -0.05), (out, -0.10), (land, 0.13)] + [(q, 0.045) for q in pats], 11, 10), after(f, [(land, 0.08)], 9.5, 9), 0.0]) for f in frames])
    act(hug, "Head", [(f, [radians(q) for q in head(f)]) for f in frames])
    act(hug, "Plant", [(f, planted(f)[0]) for f in frames])
    act(hug, "Twist", [(f, planted(f)[1]) for f in frames])
    act(hug, "Pat", [(f, swing("Pat", f, spring(f - land + 6, 20, 5.0)) + 0.40 * sum(pat(f - q) for q in pats)) for f in frames])
    act(hug, "Lift", [(f, swing("Lift", f, spring(f - out - 6, 24, 6.5)) + 0.05 * sin(2 * pi * f / 110) + 0.04 * after(f, beats, 14, 10)) for f in frames])

    # the phone hangs on the arm that lifts it, tips in the paw, and is not there before the bear comes out
    axis, start = AXIS["lift"], ARMS["lift"][0]
    arm = s.empty("PHONE ARM", hug, start, size=0.3)
    arm.rotation_mode, arm.rotation_axis_angle = "AXIS_ANGLE", (0.0, *axis)
    follow(arm, ("rotation_axis_angle", 0), "Lift")
    hold = s.empty("PHONE", arm, Vector(ARMS["lift"][1] - start), size=0.5, kind="SPHERE", controls=True)
    rel = placed((0, 0, 0), BEAR["turn"], 1).inverted() @ placed((0, 0, 0), PHONE["turn"], 1)
    off = placed((0, 0, 0), BEAR["turn"], BEAR["size"]).inverted() @ (Vector(PHONE["at"]) - GRIP)
    toy = s.instance("link phone", hold, off, rel.to_euler(), PHONE["size"] / BEAR["size"], label="PHONE toy")
    s.key(hold, "scale", [(f, (max(0.001, spring(f - out - 4, 22, 4.0)),) * 3) for f in frames])
    s.key(hold, "rotation_euler", [(f, (radians(2.5 * sin(2 * pi * f / 70) + 5 * after(f, beats, 16, 11)), radians(3.0 * sin(2 * pi * f / 104 + 1)), radians(4.0 * sin(2 * pi * f / 132)))) for f in frames])
    toy.visible_glossy = False                              # mirrored in the bear it would cut its long window in two
    return hug, c, toy


def light_bear(s, c):
    """As in shot 8: one long window over head and belly, soft light from the front, and a lot from behind that shines through it."""
    from nail_done import arc, lamp

    worlds.sky(s, c, bright=0.25)                            # any brighter and it lies on the deep red like a veil
    x, y, z = BEAR["at"]
    # so far to the side that it never tears on the cheek beside the snout, and inside the neutral shell (13.4), which swallows what is behind it
    arc(s, "Bear window", (x, y, z + 0.6), -57, (-30, 78), 16, 7.5, c, far=9.0)
    alone(s, c)
    lamp(s, "Bear key", (x - 4.4, -10.0, 6.0), (x, 0, 0), (7, 7), 900, 0.5, only=c, gloss=False)
    lamp(s, "Bear glow", (x - 1.8, 7.8, 2.2), (x, 0, 0), (7, 7), 3600, 0.5, (1.0, 0.92, 0.88), c, gloss=False).light_linking.blocker_collection = c      # what floats behind the bear would shut it out


def alone(s, c):
    """The set's lamps are made for jars and would bleach the bear. Copies that skip it take their place; everything else keeps its light."""
    others = bpy.data.collections.new("All but the bear")
    others.children.link(c)
    others.collection_children[0].light_linking.link_state = "EXCLUDE"
    for name in ("FLOAT_lights", "FLOAT_fill", "FLOAT_streaks"):
        if name not in s.scene.collection.children:
            continue
        s.scene.collection.children.unlink(s.lib[name])
        for src in s.lib[name].objects:
            o = d.new_object(f"{src.name}, not on the bear", src.data, s.light, None, src.location, src.rotation_euler)
            o.scale = src.scale
            for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
                setattr(o, f"visible_{ray}", getattr(src, f"visible_{ray}"))
            o.light_linking.receiver_collection = others
    flats = bpy.data.collections.get("All but the pieces")
    if flats:
        flats.children.link(c)
        for q in flats.collection_children:
            q.light_linking.link_state = "EXCLUDE"


def hang(s, tile, box):
    """Everything round the tile. box = the collection that worlds.lamps() lights."""
    from gummy_code import COMPLETE, PATS

    first, last = s.first, s.last
    hug, c, toy = the_bear(s, tile, COMPLETE, PATS)
    s.action.objects.unlink(toy)
    box.objects.link(toy)
    light_bear(s, c)
    middle = s.empty("COMPANY", None, tile.location, size=2.0, kind="CIRCLE")
    come = lambda way, start: (lambda f: Vector(way) * (1 - spring(f - first - start))) if way else None
    toys = {}
    for k, (name, at, size, face, sway, bob, way, start) in enumerate(HANG):
        toys[name] = worlds.hover(s, box, name, at, size, face, sway, seed=k, bob=bob, path=come(way, start), parent=middle, label=f"{name.split(' ', 1)[1].upper()} {k + 1}")
    # the heart beats
    beat = lambda f: sum(0.07 * exp(-(((f - first - 34 * i - 9 * j) / 2.6) ** 2)) * (1.0 if j == 0 else 0.7) for i in range((last - first) // 34 + 2) for j in (0, 1))
    s.key(toys["link heart"], "scale", [(f, (1 + beat(f),) * 3) for f in range(first - 2, last + 6)])
    # the speech bubble: its three dots jump one after another, somebody is writing
    at, size, face, way, start = CHAT
    chat = worlds.hover(s, box, "link chat", at, size, face, (4, 4, 6), seed=20, path=come(way, start), parent=middle, label="CHAT")
    for i in (-1, 0, 1):
        dot = s.instance("link chat dot", chat, (0.46 * i, -0.35, 0.02), label=f"CHAT dot {i + 2}")
        hop = lambda f: sum(0.15 * sin(pi * t / 12) for t in [(f - first - 6 * i) % 58 - 30] if 0 < t < 12)
        s.key(dot, "location", [(f, 0.02 + hop(f)) for f in range(first - 2, last + 6)], 2)
        s.action.objects.unlink(dot)
        box.objects.link(dot)
    for k, (x, y, size, start, pace) in enumerate(RISING):
        worlds.hover(s, box, "together bubble", (x, y, 0), size, (0, 0, 0), (0, 0, 0), seed=30 + k, bob=0, path=lambda f, k=k, start=start, pace=pace: (0.10 * sin((f + 40 * k) / 19), 0, -3.7 + pace * (f - first - start)), parent=middle, label=f"RISING BUBBLE {k + 1}")
    hold = last + 1 - COMPLETE
    for k, (at, size, when) in enumerate(STARS):
        worlds.hover(s, box, "together sparkle", at, size, seed=k, parent=middle, label=f"SPARKLE {k + 1}", shine=[COMPLETE + round(w * hold) for w in when])
