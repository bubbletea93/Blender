"""Build assets/props/dip_powder_nails.blend: the hand that dips, the powder in its jar, the dusting brush, and the forms that float round them.

    blender -b --python scripts/dip_powder/build_nails.py

The hand is a real one: "Female Hand" by yanix, CC BY 4.0. Credit it wherever the film is published.
Her fingers, skin and nails are made in build_manicure.py, so shots 7 and 8 show the same person.

Units are the film's, 1 = 27.5 mm. The hand's origin is the middle of its index nail; the powder is built to lie in
the MNS jar, whose foot is on z = 0.
"""

import os
import sys
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_manicure as W
import dip_style as d
import jelly as J
import motifs as M
import preview
from backdrop import Wire
from hands import K, collection

LEVEL, MOUTH, RIM = 1.40, 0.870, 1.600                      # the powder's surface, its radius there (the neck's inside is 0.875) and the jar's rim
SIZE = 0.88 * K                                             # a slim hand: a finger is a quarter of the jar's width
LEAN = Euler((radians(13), radians(6), 0))                  # how the jar hangs: its mouth offered to the lens and to the finger
RISE = 25                                                   # the lens looks down on it by this much, in degrees


def as_seen(right, up, near):
    """A direction as the lens sees it, turned into the leaning jar's own axes."""
    e = radians(RISE)
    return (LEAN.to_matrix().transposed() @ Vector((right, up * sin(e) - near * cos(e), up * cos(e) + near * sin(e)))).normalized()


ALONG = as_seen(-0.66, -0.67, -0.34)                        # the way the dipping nail points: down to the left and a little away
FACE = as_seen(-0.42, 0.38, 0.80)                           # the way its face looks: up and at the lens
FACE = (FACE - ALONG * FACE.dot(ALONG)).normalized()
TOUCH = Vector((-0.10, -0.10, LEVEL))                       # where the nail's free edge meets the powder. In and out go along the finger, so it leaves through the hollow it made
UNDER = TOUCH + ALONG * 0.74                                # deepest in the powder: the whole nail is under
# index long and softly bent into the jar, the others fanned up and away in even steps, the thumb relaxed below
DIP_POSE = {"index": (42, 34, 16, 0), "middle": (35, 32, 16, 2), "ring": (31, 34, 16, 4), "pinky": (27, 33, 14, 5), "thumb": (8, 24, 18, 0),
            "wrist": -16}                                       # bent back, so the forearm leaves at the top of the picture

# mint and cream round the turquoise, and one warm note
CREAM, MINT, AQUA, CORAL = (255, 243, 224), (176, 240, 220), (84, 206, 214), (255, 112, 92)


# ---------------------------------------------------------------- materials
def velvet(name, grain, depth):
    """The MNS powder from close by, like pressed eyeshadow: one even colour, dead matte, every grain a tiny ball that a low lamp picks out."""
    m = d.material(name, d.linear(d.POWDER["MNS"]), rough=1.0, Specular_IOR_Level=0.0)      # any gloss turns it into paint
    w, q = J._node(m)
    at, cell, tone, bump = w.new("TexCoord"), w.new("TexVoronoi"), w.new("VectorMath"), w.new("Bump")
    cell.inputs["Scale"].default_value = grain
    w.put(at.outputs["Object"], cell.inputs["Vector"])
    own = w.new("SeparateXYZ")
    w.put(cell.outputs["Color"], own.inputs[0])
    tone.operation, tone.inputs[0].default_value = "SCALE", d.linear(d.POWDER["MNS"])
    w.put(w.smooth(own.outputs[0], 0.0, 1.0, 0.80, 1.22), tone.inputs["Scale"])
    w.put(tone.outputs[0], q["Base Color"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value, bump.invert = 0.8, depth, True
    w.put(cell.outputs["Distance"], bump.inputs["Height"])
    w.put(bump.outputs[0], q["Normal"])
    return m


def materials():
    return {
        "bare": d.material("Nail, bare", d.linear((238, 190, 176)), rough=0.34, ior=1.45, Subsurface_Weight=0.6, Subsurface_Scale=0.03, Coat_Weight=0.35, Coat_Roughness=0.20),
        "coat": velvet("Nail, dipped", 190, 0.0024),
        "powder": velvet("Jar powder", 150, 0.0032),
        # single grains in the finger's shadow would read as dark specks, so they carry some light of their own
        "dust": d.material("Falling powder", d.linear((40, 156, 190)), rough=1.0, Specular_IOR_Level=0.0, Emission_Color=(*d.linear((60, 178, 208)), 1), Emission_Strength=0.45),
    }


# ---------------------------------------------------------------- the hands
def with_forearm(p):
    """The scan ends in a round stump just behind the wrist. Draw that end out, so an arm leaves the picture and not a stump."""
    p = p.copy()
    t = np.clip((p[:, 2] + 1.4) / 1.42, 0, 1) ** 2
    mid = p[np.abs(p[:, 2]) < 0.1][:, :2].mean(0)
    p[:, :2] = mid + (p[:, :2] - mid) * (1 + 0.16 * t)[:, None]
    p[:, 2] += 5.0 * t
    return p


def dipping_hand(H, mats):
    """The whole hand up to its forearm, the same woman as in shot 8.

    Skin and bare nails lie here as she was scanned; the shot bends them with the node group "Powder fingers". The index
    keeps DIP_POSE all the time, so its nail always meets the powder in the same place. That nail comes twice, before and
    after the dip, each in its own collection. Returns the posed hand, its index nail and the nail's tip, for the powder to feel.
    """
    W.FREE = 0.12                                           # bare nails before the manicure: a short free edge
    ready = flesh, joints, _ = W.rest(H)
    flesh.co = with_forearm(flesh.co)
    look = W.skin("Skin, dipping hand", 0.030 * SIZE / K)
    nails, frames = W.nail_meshes(ready, DIP_POSE, mats["bare"], "Dipping nail")
    done = W.nail_meshes(ready, DIP_POSE, mats["coat"], "Dipped nail", 0.016)[0]["index"]
    # turned so the index nail points into the jar with its face to the lens, and the nail's middle is the origin
    frame, half, long = frames["index"]
    place = Matrix((ALONG.cross(FACE), ALONG, FACE)).transposed().to_4x4() @ Matrix.Scale(SIZE / K, 4) @ frame.inverted()
    posed = W.hand_mesh(ready, DIP_POSE, look, "Dipping hand, posed")
    for x in (posed, nails["index"], done):
        x.transform(place)
        x.update()
    c = collection("Dip hand")
    me = W.hand_mesh(ready, W.STILL, look, "Dipping hand")
    W.follows(me, flesh.turns)
    still, parts = W.nail_meshes(ready, W.STILL, mats["bare"], "Bare nail")[0], [("Dipping hand", me)]
    for name, fingers in (("Bare nails", ("middle", "ring", "pinky")), ("Bare thumbnail", ("thumb",))):      # the thumb's on its own, so the shot can keep a lamp off it
        bare, many = W.joined(name, [still[f] for f in fingers], mats["bare"])
        own = np.eye(5)[[W.FINGERS.index(f) for f in fingers]]
        W.follows(bare, np.repeat(own[:, :, None].repeat(3, 2), many, 0))      # a nail follows its own finger and nothing else
        parts.append((name, bare))
    for name, data in parts:
        d.new_object(name, data, c)["Place"] = [v for row in place for v in row]      # where the shot hangs it on its HAND control
    W.finger_group(joints).name = "Powder fingers"
    d.new_object("Nail before the dip", nails["index"], collection("Dip nail bare"))
    tip = ALONG * (0.5 * long * SIZE / K)                   # from the origin to the nail's free edge
    d.new_object("Nail after the dip", done, collection("Dip nail coated"))["Nail tip"] = list(tip)
    print(f"NAILS index nail {long * SIZE / K * 27.5:.1f} mm long, {2 * half * SIZE / K * 27.5:.1f} mm wide; hand {len(me.vertices)} vertices", flush=True)
    return posed, nails["index"], tip


# ---------------------------------------------------------------- powder, brush
def turned(name, profile, mat, c, seg=192, parent=None):
    a = np.arange(seg) * 2 * pi / seg
    r, z = np.array(profile).T
    return M.grid(name, np.stack([np.cos(a)[:, None] * r, np.sin(a)[:, None] * r, np.broadcast_to(z, (seg, len(z)))], -1), mat, wrap_u=True, collection=c, parent=parent)


def swell(x, y):
    """All but level, as if the jar had just been shaken flat. More than this looks like waves on paint."""
    a, b = x * cos(0.5) + y * sin(0.5), y * cos(0.5) - x * sin(0.5)
    return 0.007 * np.sin(2.7 * a + 0.5 * np.sin(1.6 * b) + 2.4) + 0.003 * np.sin(4.1 * b + 1.3 * a)


def powder_bed(mats, hand, nail, tip):
    """The powder in the jar, with two things baked in: which points are free to move, and the hollow the finger leaves."""
    ring, spokes = 230, 512
    a = np.arange(spokes) * 2 * pi / spokes
    r = np.linspace(0, 1, ring) ** 0.8 * MOUTH
    X, Y = r[None] * np.cos(a)[:, None], r[None] * np.sin(a)[:, None]
    Z = LEVEL + swell(X, Y) + 0.012 * (r[None] / MOUTH) ** 8
    side = np.stack([np.stack([np.cos(a) * MOUTH, np.sin(a) * MOUTH, np.full(spokes, z)], -1) for z in np.linspace(LEVEL - 0.02, 1.17, 8)], 1)
    P = np.stack([X, Y, Z], -1)
    # below the neck it fills the jar like the library's own powder. A piece of its own, because the jar's lamps light it and not the surface's
    body = d.lathe("Jar powder, below", d.rounded([(0, 0.2075), (0.9432, 0.2075, 0.0345), (0.9432, 1.1128, 0.014), (0.8732, 1.1378, 0.010), (0.8732, 1.18), (0, 1.18)]), d.powder("Jar powder, below", d.POWDER["MNS"], 3.0))
    d.new_object("Jar powder, below", body, collection("Dip powder below"))
    o = M.grid("Jar powder", np.concatenate([P, side], 1), mats["powder"], wrap_u=True, collection=collection("Dip powder"))
    tree = finger_tree(hand, nail)
    at = np.array(UNDER - tip)
    deep = np.full(X.shape, 9.0)
    for i, j in np.argwhere(np.linalg.norm(P - at, axis=-1) < 1.75):
        q = Vector(P[i, j] - at)
        dist = tree.find_nearest(q)[3]
        low, high = tree.ray_cast(Vector((q.x, q.y, -9)), Vector((0, 0, 1)))[0], tree.ray_cast(Vector((q.x, q.y, 9)), Vector((0, 0, -1)))[0]
        deep[i, j] = -dist if low and high and low.z < q.z < high.z else dist
    # the hollow it leaves: loose powder slides until its slope is under 35 degrees, and comes to rest with a low, even lip
    well = -0.150 * J.ease((0.15 - deep) / 0.30) + 0.024 * np.exp(-(((deep - 0.205) / 0.075) ** 2))
    well = well * (1 - J.ease(r[None], 0.70, MOUTH))
    free = np.concatenate([np.ones(X.shape), np.zeros(side.shape[:2])], 1)
    for name, v in (("free", free), ("hollow", np.concatenate([well, np.zeros(side.shape[:2])], 1))):
        J.attribute(o, name, v)
    return o


def finger_tree(hand, nail):
    pts, tris = near_finger(hand, nail)
    return BVHTree.FromPolygons(pts.tolist(), tris)


def near_finger(hand, nail):
    """The last few centimetres of the finger with its nail, as one simple mesh."""
    co = np.empty(len(hand.vertices) * 3, np.float32)
    hand.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    keep = np.linalg.norm(co, axis=1) < 1.9
    ids = np.flatnonzero(keep)
    index = -np.ones(len(co), int)
    index[ids] = np.arange(len(ids))
    faces = [[int(index[v]) for v in p.vertices] for p in hand.polygons if all(keep[v] for v in p.vertices)]
    nc = np.empty(len(nail.vertices) * 3, np.float32)
    nail.vertices.foreach_get("co", nc)
    faces += [[int(v) + len(ids) for v in p.vertices] for p in nail.polygons]
    return np.concatenate([co[ids], nc.reshape(-1, 3)]), faces


def feeler(hand, nail):
    """A light stand-in for the finger. The powder feels where it is; no render ever shows it."""
    pts, faces = near_finger(hand, nail)
    me = bpy.data.meshes.new("Finger feeler")
    me.from_pydata(pts.tolist(), [], faces)
    o = d.new_object("Finger feeler", me, collection("Finger feeler"))
    m = o.modifiers.new("Fewer faces", "DECIMATE")
    m.ratio = min(1.0, 9000 / len(faces))
    dg = bpy.context.evaluated_depsgraph_get()
    small = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data, small.name = small, "Finger feeler"
    o.hide_render = True
    print(f"NAILS feeler {len(small.polygons)} faces", flush=True)


def brush():
    """A soft dusting brush: fine cream hair in a full round dome, a satin ferrule and a pearly handle, pointing along +Z."""
    c = collection("Dusting brush")
    g, N, keys = np.random.default_rng(9), 15000, 9
    a, q, u = g.random(N) * 2 * pi, np.sqrt(g.random(N)), np.linspace(0, 1, keys)
    long = 1.06 * (1 - 0.36 * q**2.4) * g.uniform(0.94, 1.03, N)
    # it swells out of the ferrule and closes softly again at the tips
    wide = 0.18 * q[:, None] + 0.31 * q[:, None] * np.sin(pi * 0.62 * u[None]) ** 1.3
    lean = g.normal(0, 0.030, (N, 2, 1)) * u[None, None] ** 2
    P = np.stack([wide * np.cos(a)[:, None] + lean[:, 0], wide * np.sin(a)[:, None] + lean[:, 1], long[:, None] * u[None]], -1)
    hair = bpy.data.hair_curves.new("Hair")
    hair.add_curves([keys] * N)
    hair.attributes["position"].data.foreach_set("vector", P.astype(np.float32).ravel())
    hair.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", (0.0026 * (1 - 0.72 * u[None] ** 1.5) * g.uniform(0.8, 1.15, (N, 1))).astype(np.float32).ravel())
    hair.attributes.new("shade", "FLOAT", "CURVE").data.foreach_set("value", g.random(N).astype(np.float32))
    hair.materials.append(J.plush("Brush hair", (246, 232, 220), (255, 250, 244)))
    d.new_object("Hair", hair, c)
    turned("Ferrule", [(0.001, -0.42), (0.150, -0.42), (0.163, -0.40), (0.190, -0.06), (0.193, 0.0), (0.190, 0.05), (0.176, 0.055), (0.001, 0.05)], J.metal("Ferrule", (236, 206, 176), 0.24), c, 96)
    turned("Handle", [(0.001, -2.10), (0.060, -2.09), (0.105, -2.02), (0.128, -1.86), (0.122, -1.45), (0.128, -0.95), (0.146, -0.60), (0.158, -0.44), (0.150, -0.40), (0.001, -0.40)], J.pearl("Handle", CREAM), c, 96)


# ---------------------------------------------------------------- what floats round the jar
def forms():
    """The cluster. Big soft shapes first, each in its own material, then the small bright ones."""
    c = collection("Dip mint")                              # the big jelly behind the jar
    J.solid("Mint lobe", lambda P: J.melt(0.20, J.lump(P, (-0.30, 0, 0.32), (1.05, 0.80, 0.92)), J.lump(P, (0.78, 0.05, -0.42), (0.86, 0.68, 0.70)), J.lump(P, (0.10, 0, -0.30), 0.62)),
            (-1.7, -1.2, -1.5), (2.0, 1.2, 1.6), J.jelly("Mint jelly", MINT, deep=(60, 196, 186), clear=0.15, density=0.25), c, 0.04)
    c = collection("Dip cream")                             # two pearls run together
    J.solid("Cream pebble", lambda P: J.melt(0.13, J.lump(P, (-0.34, 0, 0.16), (0.66, 0.60, 0.62)), J.lump(P, (0.50, 0.05, -0.24), (0.48, 0.46, 0.46))),
            (-1.3, -0.9, -1.0), (1.3, 0.9, 1.1), J.pearl("Cream pearl", CREAM), c, 0.03)
    c = collection("Dip aqua")                              # a bent bean of deeper jelly
    J.solid("Aqua bean", lambda P: J.melt(0.10, J.noodle(P, (-0.62, 0, 0.42), (0.05, 0, -0.10), 0.40, 0.36), J.noodle(P, (0.05, 0, -0.10), (0.72, 0, 0.12), 0.36, 0.50)),
            (-1.3, -0.8, -0.8), (1.5, 0.8, 1.1), J.jelly("Aqua jelly", AQUA, deep=(0, 130, 160), clear=0.35), c, 0.03)
    J.tube("Coral ring", [(0.62 * cos(t), 0, 0.62 * sin(t)) for t in np.arange(12) * pi / 6], 0.27, J.lacquer("Coral lacquer", CORAL, edge=(255, 176, 156)), collection("Dip ring"), rows=200, ring=72, closed=True)
    J.ball("Coral bead", J.vinyl("Coral vinyl", CORAL, edge=(255, 184, 164)), collection("Dip bead"))
    J.ball("Pearl", J.pearl("White pearl", (255, 250, 242)), collection("Dip pearl"))
    J.ball("Glitter ball", J.glitter("Turquoise glitter", (0, 150, 172), flake=(210, 250, 244), edge=(110, 220, 216)), collection("Dip glitter"))
    J.ball("Bubble", J.bubble("Bubble"), collection("Dip bubble"))
    J.cut_stone("Gem", J.gem("Coral stone", (255, 118, 108)), collection("Dip gem"))
    J.sparkle("Sparkle", J.glint(), collection("Dip sparkle"))


# ---------------------------------------------------------------- the powder's behaviour, as node groups
class Geo:
    """A geometry node group and short helpers for wiring it."""

    def __init__(self, name, inputs):
        g = self.group = bpy.data.node_groups.new(name, "GeometryNodeTree")
        g.use_fake_user = True
        g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        for label, kind, value in inputs:
            s = g.interface.new_socket(label, in_out="INPUT", socket_type=f"NodeSocket{kind}")
            if value is not None:
                s.default_value = value
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.w = Wire(g)
        self.count = 0
        self.input, self.output = self("NodeGroupInput").outputs, self("NodeGroupOutput")

    def __call__(self, kind, settings=(), **inputs):
        n = self.group.nodes.new(kind)
        n.location = (220 * (self.count % 9), -260 * (self.count // 9))
        self.count += 1
        for k, v in dict(settings).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            self.put(v, next(s for s in n.inputs if s.name == k.replace("_", " ") and s.enabled))
        return n

    def put(self, v, s):
        if hasattr(v, "links"):
            self.group.links.new(v, s)
        else:
            s.default_value = v

    def math(self, op, *values):
        n = self("ShaderNodeMath", {"operation": op})
        for v, s in zip(values, n.inputs):
            self.put(v, s)
        return n.outputs[0]

    def vmath(self, op, *values):
        n = self("ShaderNodeVectorMath", {"operation": op})
        for v, s in zip(values, [s for s in n.inputs if s.enabled]):
            self.put(v, s)
        return next(s for s in n.outputs if s.enabled)

    def ease(self, v, lo, hi, a=0.0, b=1.0):
        return self("ShaderNodeMapRange", {"interpolation_type": "SMOOTHERSTEP"}, Value=v, From_Min=lo, From_Max=hi, To_Min=a, To_Max=b).outputs[0]

    def xyz(self, x=0.0, y=0.0, z=0.0):
        return self("ShaderNodeCombineXYZ", X=x, Y=y, Z=z).outputs[0]

    def named(self, name):
        n = self("GeometryNodeInputNamedAttribute", {"data_type": "FLOAT"}, Name=name)
        return next(s for s in n.outputs if s.enabled)

    def noise(self, at, scale, detail=2.0):
        """Smooth noise, about -0.3 to 0.3."""
        return self.math("SUBTRACT", self("ShaderNodeTexNoise", Vector=at, Scale=scale, Detail=detail).outputs[0], 0.5)

    def random(self, lo, hi, seed):
        n = self("FunctionNodeRandomValue", {"data_type": "FLOAT"}, Min=lo, Max=hi, Seed=seed)
        return next(s for s in n.outputs if s.enabled)


def gives_way():
    """The powder follows the finger by itself: move the finger and the surface parts, swells round it and keeps the hollow."""
    g = Geo("Powder gives way", (("Finger", "Object", None), ("Hollow left behind", "Float", 0.0)))
    m, i = g.math, g.input
    finger = g("GeometryNodeObjectInfo", {"transform_space": "RELATIVE"}, Object=i["Finger"]).outputs["Geometry"]
    here = g("GeometryNodeInputPosition").outputs[0]
    at = g("ShaderNodeSeparateXYZ", Vector=here).outputs
    near = g("GeometryNodeProximity", {"target_element": "FACES"}, Geometry=finger, Sample_Position=here).outputs["Distance"]
    seen = []
    for z, way in ((-9.0, 1.0), (9.0, -1.0)):
        ray = g("GeometryNodeRaycast", Target_Geometry=finger, Source_Position=g.xyz(at[0], at[1], z), Ray_Direction=(0, 0, way), Ray_Length=20.0).outputs
        height = g("ShaderNodeSeparateXYZ", Vector=ray["Hit Position"]).outputs[2]
        seen.append(m("MULTIPLY", ray["Is Hit"], m("GREATER_THAN", m("MULTIPLY", m("SUBTRACT", at[2], height), way), 0.0)))
    inside = m("MULTIPLY", *seen)                           # skin both below and above this point
    into = m("MULTIPLY", near, m("SUBTRACT", 1.0, m("MULTIPLY", inside, 2.0)))
    stats = g("GeometryNodeAttributeStatistic", {"data_type": "FLOAT"}, Geometry=i["Geometry"], Attribute=into)
    lowest = next(s for s in stats.outputs if s.name == "Min" and s.enabled)
    touch = m("MINIMUM", m("MAXIMUM", m("DIVIDE", lowest, -0.08), 0.0), 1.0)
    swell = m("EXPONENT", m("MULTIPLY", m("POWER", m("DIVIDE", m("MAXIMUM", into, 0.0), 0.130), 2.0), -1.0))
    swell = m("MULTIPLY", m("MULTIPLY", m("MULTIPLY", touch, 0.060), swell), m("SUBTRACT", 1.0, m("MULTIPLY", i["Hollow left behind"], 0.5)))
    part = m("MULTIPLY", g.ease(m("DIVIDE", into, -0.07), 0.0, 1.0), -0.09)
    move = m("ADD", m("ADD", swell, part), m("MULTIPLY", g.named("hollow"), i["Hollow left behind"]))
    put = g("GeometryNodeSetPosition", Geometry=i["Geometry"], Offset=g.xyz(0.0, 0.0, m("MULTIPLY", move, g.named("free"))))
    g.put(put.outputs[0], g.output.inputs[0])


def falls_off(mats):
    """Fine loose powder that leaves the finger three times: a little as it lifts, more at the tap, the rest under the brush. Single grains, no lumps."""
    g = Geo("Powder falls off", (("Nail", "Object", None), ("Nail tip", "Vector", None), ("Lift starts", "Float", 505.0), ("Lift ends", "Float", 518.0), ("Tap", "Float", 522.0), ("Brushed", "Float", 538.5), ("Grains", "Int", 900000)))
    m, i = g.math, g.input
    grip = g("GeometryNodeObjectInfo", {"transform_space": "RELATIVE"}, Object=i["Nail"]).outputs["Location"]
    now = g("GeometryNodeInputSceneTime").outputs["Frame"]
    bell = lambda seed: m("ADD", m("ADD", g.random(-0.5, 0.5, seed), g.random(-0.5, 0.5, seed + 1)), g.random(-0.5, 0.5, seed + 2))      # close to a bell curve
    vec = lambda seed, much: g.vmath("SCALE", g.xyz(bell(seed), bell(seed + 3), bell(seed + 6)), much)
    pick = g.random(0.0, 1.0, 5)
    lifted, brushed = m("LESS_THAN", pick, 0.55), m("GREATER_THAN", pick, 0.75)
    tapped = m("SUBTRACT", 1.0, m("ADD", lifted, brushed))
    late = m("POWER", g.random(0.0, 1.0, 4), 3.0)          # most go at once, a few linger
    born = m("ADD", m("ADD", m("MULTIPLY", lifted, m("ADD", i["Lift starts"], m("MULTIPLY", m("SUBTRACT", i["Lift ends"], i["Lift starts"]), g.random(0.0, 1.0, 1)))),
                      m("MULTIPLY", tapped, m("ADD", m("ADD", i["Tap"], m("MULTIPLY", bell(40), 2.0)), m("MULTIPLY", late, 7.0)))),
             m("MULTIPLY", brushed, m("ADD", i["Brushed"], m("MULTIPLY", bell(50), 3.0))))
    age = m("DIVIDE", m("SUBTRACT", now, born), 30.0)
    alive = m("MULTIPLY", m("GREATER_THAN", age, 0.0), m("LESS_THAN", age, 0.70))
    # from anywhere on the nail and the skin beside it, never from one line
    along = m("POWER", g.random(0.0, 1.0, 6), 1.3)
    back = g.vmath("SCALE", tuple(-ALONG), m("ADD", 0.01, m("MULTIPLY", along, 0.55)))
    side = g.vmath("SCALE", tuple(ALONG.cross(FACE)), m("MULTIPLY", g.random(-1.0, 1.0, 7), m("ADD", 0.03, m("MULTIPLY", m("SQRT", along), 0.19))))
    below = g.vmath("SCALE", tuple(-FACE), m("ADD", 0.10, m("MULTIPLY", along, 0.16)))      # it falls from the underside, so skin and nail stay clean in the picture
    start = g.vmath("ADD", g.vmath("ADD", g.vmath("ADD", g.vmath("ADD", g.vmath("ADD", grip, i["Nail tip"]), back), side), below), vec(60, 0.045))
    # the brush strokes from the root of the nail to its tip and takes its share along; the air stops it again
    reach = m("MULTIPLY", brushed, m("MULTIPLY", m("ADD", 0.05, m("MULTIPLY", m("POWER", g.random(0.0, 1.0, 8), 1.6), 0.7)), m("SUBTRACT", 1.0, m("EXPONENT", m("MULTIPLY", age, -9.0)))))
    flick = g.vmath("SCALE", tuple(ALONG), reach)
    apart = g.vmath("SCALE", vec(10, 1.0), m("MULTIPLY", age, m("ADD", 0.22, m("MULTIPLY", brushed, 0.20))))
    # so fine that the air carries it: after a moment every grain sinks at its own slow, steady speed, and a few of the finest hang
    speed = m("ADD", 0.35, m("MULTIPLY", m("POWER", g.random(0.0, 1.0, 9), 1.5), 3.2))
    fall = m("MULTIPLY", speed, m("SUBTRACT", m("DIVIDE", m("SUBTRACT", 1.0, m("EXPONENT", m("MULTIPLY", age, -7.0))), 7.0), age))
    # slow eddies fold it into thin sheets
    drift = g.vmath("SCALE", g.vmath("SUBTRACT", g("ShaderNodeTexNoise", Vector=g.vmath("ADD", start, g.xyz(0.0, 0.0, m("MULTIPLY", age, 0.8))), Scale=5.0, Detail=1.0).outputs["Color"], (0.5, 0.5, 0.5)), m("MULTIPLY", age, 1.5))
    at = g.vmath("ADD", g.vmath("ADD", g.vmath("ADD", g.vmath("ADD", start, flick), apart), drift), g.xyz(0.0, 0.0, fall))
    where = g("ShaderNodeSeparateXYZ", Vector=at).outputs
    landed = m("MULTIPLY", m("LESS_THAN", where[2], LEVEL - 0.10), m("LESS_THAN", m("SQRT", m("ADD", m("POWER", where[0], 2.0), m("POWER", where[1], 2.0))), MOUTH))
    size = m("MULTIPLY", m("ADD", 0.0004, m("MULTIPLY", m("POWER", g.random(0.0, 1.0, 30), 2.0), 0.0006)), m("MULTIPLY", m("MULTIPLY", alive, g.ease(age, 0.70, 0.45)), m("SUBTRACT", 1.0, landed)))
    pts = g("GeometryNodePoints", Count=i["Grains"], Position=at, Radius=size)
    # only grains in the air stay, the rest would cost render time. Counted in whole frames, so their number is the same while the shutter is open
    whole = m("SUBTRACT", m("ROUND", now), born)
    idle = m("SUBTRACT", 1.0, m("MULTIPLY", m("GREATER_THAN", whole, -1.0), m("LESS_THAN", whole, 22.0)))
    pts = g("GeometryNodeDeleteGeometry", {"domain": "POINT"}, Geometry=pts.outputs[0], Selection=idle)
    out = g("GeometryNodeSetMaterial", Geometry=pts.outputs[0], Material=mats["dust"])
    g.put(out.outputs[0], g.output.inputs[0])


def main():
    sys.path.append(str(d.REPO / "scripts/zen_builder_gel"))
    import hand as H

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    d.apply_style(bpy.context.scene)
    bpy.context.scene.name = "DIP_nails"
    mats = materials()
    hand, nail, tip = dipping_hand(H, mats)
    powder_bed(mats, hand, nail, tip)
    feeler(hand, nail)
    brush()
    forms()
    gives_way()
    falls_off(mats)
    preview.materials()
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    d.NAILS.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(d.NAILS), compress=True, relative_remap=True)
    print("NAILS SAVED", d.NAILS.stat().st_size // 1024, "KB", [c.name for c in bpy.data.collections], flush=True)


if __name__ == "__main__":
    main()
