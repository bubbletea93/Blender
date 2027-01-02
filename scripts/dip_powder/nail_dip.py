"""Shot 7: a nail goes into the powder and comes up coated.

The open MNS jar floats in the middle of its cluster, leaning toward the hand that comes in from the upper right.
Everything is placed as the lens sees it on frame 512: right, up and away, counted from the jar's middle.
"""

from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import backdrop
import dip_style as d
from build_nails import ALONG, DIP_POSE, LEAN, RIM, RISE, TOUCH
from floating import MIDDLE, Float, around
from shot_common import smooth_keys
from shot_tools import across_lens, behave, hold_brush, lens_light, show_from
from worlds import lamps

JAR = Vector((0, 0, MIDDLE["MNS"]))                          # the jar's middle, round which all of it hangs
# piece, where it hangs, size, how it is turned in degrees
CLUSTER = [
    ("mint", (1.20, -0.08, 2.1), 1.22, (0, 6, 0)),
    ("cream", (-1.43, 0.44, 2.7), 1.244, (0, 20, 0)),
    ("aqua", (1.62, -0.66, 0.85), 1.0, (0, -8, 0)),
    ("ring", (1.18, -0.86, 0.0), 0.60, (18, 0, -28)),
    ("glitter", (-0.98, -0.92, -0.42), 0.34, (0, 0, 0)),
    ("bubble", (2.20, 0.16, 0.6), 0.38, (0, 0, 0)),
    ("bubble", (-2.32, 0.46, 0.9), 0.25, (0, 0, 40)),
    ("pearl", (-1.52, -0.98, -0.05), 0.24, (0, 0, 0)),
    ("pearl", (2.42, -0.46, 0.5), 0.18, (0, 0, 0)),
    ("pearl", (-0.64, -1.24, -0.55), 0.14, (0, 0, 0)),
    ("bead", (-0.74, 1.00, 0.9), 0.14, (0, 0, 0)),
    ("bead", (1.72, -1.24, -0.15), 0.12, (0, 0, 0)),
    ("gem", (0.74, -1.08, -0.72), 0.36, (8, 0, 14)),
]
# where, size, the frame on which it is brightest
SPARKLES = [((-0.72, -0.36, -1.2), 0.22, 512), ((1.86, 0.52, -0.6), 0.17, 521), ((-2.34, -0.30, -0.4), 0.13, 504), ((0.98, -0.44, -1.2), 0.15, 527)]

# The hand's whole way: how far the nail's free edge has gone in along the finger, counted from the powder's surface.
# It hovers, goes under, rests a moment, comes up a little too far, hangs still so the coat can be seen, and is tapped once.
DEPTH = [(455, -3.3), (465, -2.5), (479, -0.62), (483, -0.49), (492.3, 0.70), (497, 0.74), (501.4, 0.72), (512, -0.30), (516, -0.46), (521, -0.43), (523.5, -0.35), (526, -0.45), (534, -0.44), (541, -0.41), (548, -0.50), (562, -0.60)]
# The hand turns about its nail, in degrees. The second number lifts the wrist (below zero): the wrist always leads.
SWING = [(455, 0, -9, 0), (465, 0, -7, 0), (481, 0, -1.5, 0), (490, 0, 1.4, 0), (495, 0, 1.6, 1.2), (499, 0, 0.4, -1.4), (504, 0, -2.4, 0), (512, 0, 0, 0), (521, 0, 0.4, 0), (523.5, 1.0, 1.8, 0), (526, -0.4, -0.7, 0), (532, 0, 0, 0), (541, 0, 0.8, 0), (555, 0, -0.6, 0)]


def toward(right, up, away):
    """A direction as the lens sees it."""
    e = radians(RISE)
    return Vector((right, up * sin(e) + away * cos(e), up * cos(e) - away * sin(e)))


def seen(right, up, away):
    """A place as the lens sees it, counted from the jar's middle."""
    return JAR + toward(right, up, away)


def polish(s, lid, facing):
    """Chrome is only as good as what it mirrors, and a flat top turned to the lens mirrors a single spot. So that spot gets
    a soft gradient of its own, on a sky that only the lid sees in place of the neutral flats. It stays grey: with turquoise
    in it the lid looked like frosted glass, not like metal."""
    n = facing.normalized()
    eye = toward(0, 0, -1)
    spot = np.array(2 * n.dot(eye) * n - eye)               # where a look from the lens goes after the mirror
    right, down = np.array(toward(1, 0, 0)), np.array(toward(0, -1, 0))
    az, el = np.linspace(-pi, pi, 192, endpoint=False), np.linspace(-pi / 2, pi / 2, 97)
    A, E = np.meshgrid(az, el)
    P = np.stack((np.cos(E) * np.sin(A), -np.cos(E) * np.cos(A), np.sin(E)), -1).reshape(-1, 3)
    across = (P - spot) @ right * 0.9 + (P - spot) @ down * 0.45      # the bands lie at a slant
    stops = ((-0.60, (88, 102, 110)), (-0.30, (134, 148, 154)), (-0.10, (214, 222, 224)), (0.02, (255, 255, 255)), (0.12, (236, 241, 242)), (0.30, (168, 180, 185)), (0.60, (112, 126, 134)))
    near = np.stack([np.interp(across, [x for x, _ in stops], [d.linear(c)[k] for _, c in stops]) for k in range(3)], 1)
    # elsewhere, for its side: silver below, daylight above, one deeper band and one bright window
    turn, up = np.degrees(np.arctan2(P[:, 0], -P[:, 1])), np.clip(P[:, 2] * 1.2 + 0.55, 0, 1)[:, None]
    low = np.clip((0.70 - P[:, 2]) / 0.25, 0, 1)[:, None]
    wall = (1 - up) * np.array(d.linear((188, 200, 204))) + up * np.array((0.55, 0.585, 0.595))
    wall = wall * (1 - 0.70 * low * np.exp(-(((turn[:, None] + 18) / 11) ** 2))) + 1.1 * low * np.exp(-(((turn[:, None] + 42) / 8) ** 4))
    share = np.clip((P @ spot - 0.45) / 0.35, 0, 1)[:, None]
    share = share * share * (3 - 2 * share)
    tone = share * near + (1 - share) * wall
    m, k = len(az), len(el)
    faces = [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i) for j in range(k - 1) for i in range(m)]
    me = bpy.data.meshes.new("Lid sky")
    me.from_pydata((P * 12.2).tolist(), [], faces)
    me.attributes.new("tone", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[tone, np.ones(len(P))].astype(np.float32).ravel())
    mat = bpy.data.materials.new("Lid sky")
    mat.use_nodes = True
    mat.cycles.emission_sampling = "NONE"
    nt = mat.node_tree
    nt.nodes.clear()
    out, add, clear, em, at = (nt.nodes.new(q) for q in ("ShaderNodeOutputMaterial", "ShaderNodeAddShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeAttribute"))
    at.attribute_name = "tone"
    for a, b in ((at.outputs["Color"], em.inputs["Color"]), (clear.outputs[0], add.inputs[0]), (em.outputs[0], add.inputs[1]), (add.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    me.materials.append(mat)
    o = d.new_object("Lid sky", me, s.light, None, JAR)
    o.visible_camera = o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
    o.light_linking.receiver_collection = lid
    flats = bpy.data.collections["All but the pieces"]      # made by lamps(): what the neutral flats still reach
    flats.children.link(lid)
    flats.collection_children[-1].light_linking.link_state = "EXCLUDE"


def leave_alone(s, names, *mine):
    """Copies of some of the jar's lamps that skip these things take the place of the linked ones."""
    rest = bpy.data.collections.new("All but " + " and ".join(c.name.lower() for c in mine))
    for c in mine:
        rest.children.link(c)
    for c in rest.collection_children:
        c.light_linking.link_state = "EXCLUDE"
    for name in names:
        s.scene.collection.children.unlink(s.lib[name])
        for q in s.lib[name].objects:
            o = d.new_object(q.name, q.data, s.light, None, q.location, q.rotation_euler)
            for ray in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission"):
                setattr(o, ray, getattr(q, ray))
            o.light_linking.receiver_collection = rest


def lamp(s, name, at, size, power, soft, to, receiver, color=(1, 1, 1), gloss=False):
    """A soft window that lights one kind of thing only. gloss: that thing also mirrors it."""
    L = bpy.data.lights.new(name, "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", *size, power, color
    d.feathered(L, soft)
    o = d.new_object(name, L, s.light, None, at, d.aim(at, to))
    o.visible_camera = o.visible_transmission = False
    o.visible_glossy = gloss
    o.light_linking.receiver_collection = receiver
    return o


def out_of_the_cloud(s):
    """Shot 6 ends in the thick of the powder. Two soft layers of the same cloud hang in front of the lens; they drift past and part from right to left."""
    g, wide, tall = np.random.default_rng(4), 160, 96
    X, Y = np.meshgrid(np.linspace(-1.5, 1.5, wide), np.linspace(-0.9, 0.9, tall))
    f = np.hypot(np.fft.fftfreq(tall, 1 / tall)[:, None], np.fft.fftfreq(wide, 1 / wide)[None] * tall / wide)

    def wisps(rough):                                       # cloud-like noise, about -1 to 1
        a = np.fft.ifft2(np.fft.fft2(g.normal(size=(tall, wide))) * np.exp(-((f / 11) ** 2)) / np.maximum(f, 1.2) ** rough).real
        return np.clip((a - a.mean()) / a.std() / 2, -1.2, 1.2)

    blob = lambda x, y, r: np.exp(-(((X - x) ** 2 + (Y - y) ** 2) / r**2))
    # the last picture of shot 6: pale at the lower left and the upper right, a deep streak down the middle
    last = 0.60 - 0.72 * blob(-0.86, -0.42, 0.42) - 0.42 * blob(0.98, 0.20, 0.34) - 0.16 * blob(-0.95, 0.30, 0.40) + 0.34 * np.exp(-(((X - 0.16 + 0.42 * Y) / 0.26) ** 2))
    m = bpy.data.materials.new("Cloud on the lens")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    w = backdrop.Wire(nt)
    at, last_to_go, info, clear, em, mix, out = (w.new(k) for k in ("Attribute", "Attribute", "ObjectInfo", "BsdfTransparent", "Emission", "MixShader", "OutputMaterial"))
    at.attribute_name, last_to_go.attribute_name = "thick", "holds"
    tone = lambda rgb: (*backdrop.shown(rgb), 1)
    thick = at.outputs["Fac"]
    w.put(w.mix(w.smooth(thick, 0.52, 1.0), w.mix(w.smooth(thick, -0.05, 0.52), tone((164, 232, 243)), tone((54, 201, 238))), tone((14, 176, 219))), em.inputs["Color"])
    # the object's own alpha says how much of the cloud is left; each place lets go in its own time
    left = w.math("ADD", last_to_go.outputs["Fac"], w.math("MULTIPLY", w.math("SUBTRACT", info.outputs["Alpha"], 0.5), 4.2))
    w.put(w.smooth(left, 0.30, 0.95), mix.inputs[0])
    for a, b in ((clear.outputs[0], mix.inputs[1]), (em.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    faces = [(j * wide + i, j * wide + i + 1, (j + 1) * wide + i + 1, (j + 1) * wide + i) for j in range(tall - 1) for i in range(wide - 1)]
    near = 0.30 + 0.62 * wisps(1.3)
    for name, away, body, holds, alphas, grows in (("Cloud, far", 9.0, last + 0.16 * wisps(1.5), 0.50 - 0.80 * X - 0.45 * Y + 0.48 * wisps(1.1), [(464, 1.0), (466, 0.92), (469, 0.76), (475, 0.54), (482, 0.26), (487, 0.0)], [(464, 1.0), (487, 2.4)]),
                                                    ("Cloud, near", 5.0, near, near, [(464, 0.59), (467, 0.56), (480, 0.23)], [(464, 1.0), (480, 3.0)])):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)].tolist(), [], faces)
        for key, v in (("thick", body), ("holds", holds)):
            me.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", v.ravel().astype(np.float32))
        me.materials.append(m)
        o = d.new_object(name, me, s.light, s.cam, (0, 0, -away))
        o.visible_diffuse = o.visible_glossy = o.visible_transmission = o.visible_shadow = o.visible_volume_scatter = False
        half = away * 18 / 85                               # half the picture's width at that distance
        s.key(o, "scale", [(f, (half * v,) * 3) for f, v in grows])
        s.key(o, "location", [(f, (-0.85 * half * (v - 1), 0.25 * half * (v - 1), -away)) for f, v in grows])      # it grows away from a point at the lower right, where the jar is
        s.key(o, "color", alphas, 3)
        show_from(o, None, alphas[-1][0])


def finger_only(*mine):
    """What may throw a shadow on the powder: the hand and the powder itself. The shadow of a ball beside the jar would look like a wave in it."""
    c = bpy.data.collections.new("Shadows on the powder")
    for q in mine:
        c.children.link(q)
    return c


def move_to(o, collection):
    o.users_collection[0].objects.unlink(o)
    collection.objects.link(o)


# ---------------------------------------------------------------- what moves
def path(keys, f):
    """The value between the keys, on a straight line."""
    return np.interp(f, [k[0] for k in keys], [k[1] for k in keys])


def afloat(s, o, at, face, i, much):
    """Weightless: a slow bob and a slow turn, each piece in its own time, exactly in place on frame 512."""
    way = lambda f, period, k: sin(2 * pi * (f - 512) / period + 2.4 * i + k) - sin(2.4 * i + k)
    frames = range(455, 566, 10)
    s.key(o, "location", [(f, at + toward(0.6 * much * way(f, 140, 1.0), much * way(f, 96 + 7 * (i % 4), 0.0), 0)) for f in frames])
    if face is not None:
        s.key(o, "rotation_euler", [(f, tuple(radians(a + 4.0 * way(f, 118 + 9 * (i % 3), k)) for k, a in enumerate(face))) for f in frames])


def cluster(s):
    """The forms round the jar, each on an empty of its own, and the lamps that only they see."""
    glossy = s._collection("CLUSTER")
    many = [name for name, *_ in CLUSTER]
    for i, (name, at, size, face) in enumerate(CLUSTER):
        o = s.instance(f"Dip {name}", None, scale=size, label=name.upper() if many.count(name) == 1 else f"{name.upper()} {i + 1}")
        afloat(s, o, seen(*at), face, i, 0.030 if size > 0.9 else 0.050)
        o.visible_glossy = at[0] > -0.6                     # those beside the lid would only cut its mirror to pieces
        move_to(o, glossy)
    for i, (at, size, best) in enumerate(SPARKLES):         # flat, so they always look at the lens; they swell and turn a little as they flash
        hook = s.empty(f"SPARKLE {i + 1} hook", None, seen(*at), size=0.1)
        c = hook.constraints.new("COPY_ROTATION")
        c.target = s.cam
        o = s.instance("Dip sparkle", hook, rot=(-pi / 2, 0, 0), label=f"SPARKLE {i + 1}")
        frames = range(best - 63, best + 64, 7)
        s.key(o, "scale", [(f, (size * (0.30 + 0.70 * cos(pi * (f - best) / 42) ** 2),) * 3) for f in frames])
        s.key(o, "rotation_euler", [(f, radians(0.45 * (f - best))) for f in (best - 63, best + 63)], 1)
        o.visible_glossy = o.visible_transmission = False
    lamps(s, glossy)


def her_hand(s, hand, skin_side, thumb_side):
    """Skin and bare nails on the HAND control. The index keeps its pose; the free fingers trail behind whatever the hand does."""
    fine, soft = np.arange(450, 570, 0.5), np.hanning(19)[1:-1]
    level = np.convolve(np.pad(path(DEPTH, fine), 8, "edge"), soft / soft.sum(), "valid")
    speed = np.gradient(level, 0.5)                         # units a frame, positive on the way in
    for name, side_ in (("Dipping hand", skin_side), ("Bare nails", skin_side), ("Bare thumbnail", thumb_side)):
        q = s.lib["Dip hand"].objects[name]
        o = d.new_object(name, q.data, side_, hand)
        o.matrix_basis = Matrix(np.reshape(list(q["Place"]), (4, 4)).tolist())
        o.visible_glossy = False                            # the lid would mirror the shaded side of the fingers as brown smudges
        inputs, paths = behave(o, s.nodes["Powder fingers"])
        inputs["index"].value, inputs["index side"].value = DIP_POSE["index"][:3], DIP_POSE["index"][3]
        for i, (finger, much, clear) in enumerate((("middle", 60, 15), ("ring", 72, 10), ("pinky", 86, 7), ("thumb", 34, 0))):
            a, b, c, side = DIP_POSE[finger]
            inputs[f"{finger} side"].value = side
            for f in range(459, 563, 3):
                late = np.interp(f - 1.0 - 0.8 * i, fine, speed)      # each finger a little later than its neighbour
                idle = 1.6 * (sin(2 * pi * (f - 512) / 74 + 1.1 * i) - sin(1.1 * i))
                give = idle - much * late - clear * min(max(np.interp(f - 4, fine, level) / 0.6, 0), 1)      # and clear of the rim until the index is out again
                inputs[finger].value = (a + give, b + 0.7 * give, c + 0.4 * give)
                o.keyframe_insert(paths[finger], frame=f)
        for f, v in ((459, -24), (481, -15), (494, -12), (506, -21), (516, -16), (530, -16), (560, -19)):
            inputs["wrist"].value = v
            o.keyframe_insert(paths["wrist"], frame=f)
        smooth_keys(o)


def shot07():
    """Out of the turquoise cloud to the open jar: the nail goes under, comes up coated, and is dusted clean."""
    s = Float(7, "MNS", lights=("FLOAT_lights", "FLOAT_fill", "FLOAT_streaks"))      # without the dark cards: they are made for upright lids, this slanting one would show their ends as black blocks
    skin_side, powder_side, lid_side = (s._collection(n) for n in ("SKIN", "POWDER", "LID"))
    tip = Vector(s.lib["Dip nail coated"].objects[0]["Nail tip"])
    # the jar gives a little under the finger and swings back when it is let go
    lean = s.empty("FLOAT jar", None, JAR, LEAN, size=1.3, kind="CIRCLE")
    s.key(lean, "location", [(f, JAR + Vector((0, 0, v))) for f, v in ((455, 0.03), (470, 0.0), (487, 0.012), (495, -0.045), (502, -0.030), (511, 0.004), (518, 0.024), (532, 0.0), (560, 0.022))])
    s.key(lean, "rotation_euler", [(f, (LEAN.x + radians(a), LEAN.y + radians(b), 0)) for f, a, b in ((455, -1.4, 1.2), (487, -0.5, 0.4), (495, 1.0, 1.0), (503, 0.6, 0.6), (512, 0.0, 0.0), (521, -0.7, -0.5), (540, 0.2, 0.2), (560, -0.5, 0.4))])
    root, cap = s.jar("MNS", powder=False)
    root.parent, root.location = lean, -JAR
    s.instance("Dip powder below", root)
    top = toward(-0.13, 0.52, -0.84)                        # the lid leans behind the jar, its top to the lens at a slant
    cap.parent, cap.rotation_mode = None, "QUATERNION"
    afloat(s, cap, seen(-1.46, -0.22, 0.80), None, 3, 0.030)
    for f, a, b in ((455, 0.05, 5), (512, 0.0, 0), (560, -0.04, -4)):
        cap.rotation_quaternion = (top + toward(a, 0, 0)).to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), radians(-6 + b))
        cap.keyframe_insert("rotation_quaternion", frame=f)
    smooth_keys(cap)
    move_to(bpy.data.objects["JAR MNS cap"], lid_side)

    hand = s.empty("HAND", root, size=0.25)
    s.key(hand, "location", [(f, TOUCH + ALONG * v - tip) for f, v in DEPTH])
    s.key(hand, "rotation_euler", [(f, tuple(radians(a) for a in turn)) for f, *turn in SWING])
    thumb_side = bpy.data.collections.new("THUMBNAIL")
    skin_side.children.link(thumb_side)
    her_hand(s, hand, skin_side, thumb_side)
    bare, coated = s.instance("Dip nail bare", hand), s.instance("Dip nail coated", hand)
    show_from(bare, None, 498)                              # out of sight in the powder when it changes
    show_from(coated, 499)
    move_to(bare, skin_side)
    move_to(coated, powder_side)
    # the powder makes way for this stand-in by itself: move HAND and the surface follows
    feel = d.new_object("Finger feeler", s.lib["Finger feeler"].objects[0].data, s.action, hand)
    feel.hide_render = feel.hide_viewport = True
    feel.display_type = "WIRE"
    bed = d.new_object("Jar powder", s.lib["Dip powder"].objects[0].data, powder_side, root)
    inputs, paths = behave(bed, s.nodes["Powder gives way"], Finger=feel)
    for f, v in ((502, 0.0), (511, 1.0)):                   # the hollow shows only as the finger leaves it
        inputs["Hollow left behind"].value = v
        bed.keyframe_insert(paths["Hollow left behind"], frame=f)
    dust = d.new_object("Falling powder", bpy.data.meshes.new("Falling powder"), s.action, root)
    behave(dust, s.nodes["Powder falls off"], Nail=hand, Nail_tip=tip)

    # the camera glides on out of the cloud and comes to rest in front of the jar
    at = seen(0.55, 0.52, 0)
    eye = lambda dist, az: around(at, dist, az, RISE, 85)[0]
    s.camera([(462, eye(21.4, -8), at, 85, 0), (466, eye(20.6, -7), at, 85, 0), (484, eye(17.6, -2), at, 85, 0), (512, eye(17.0, 0), at, 85, 0), (543, eye(16.5, 1.5), at, 85, 0), (560, eye(16.2, 2.3), at, 85, 0)],
             focus=[(465, seen(-0.1, 0.55, -7.0)), (479, seen(-0.1, 0.55, -0.5)), (555, seen(-0.1, 0.55, -0.5))], fstop=[(465, 0.22), (480, 0.35)])
    s.backdrop(Seed=5.0, Accent_side=1.0)
    out_of_the_cloud(s)
    cluster(s)
    polish(s, lid_side, top)
    leave_alone(s, ("FLOAT_lights", "FLOAT_fill"), skin_side, powder_side)      # from this close they wash out both
    leave_alone(s, ("FLOAT_streaks",), thumb_side, lid_side)      # made for the jar's glass: a hard white arc on the thumb's nail, a white corner on the lid
    own = s.light.objects["Float edge streak left"].copy()  # the lid has its own, from further back: its rim and the raised letters catch it, the flat top never does
    own.name, own.matrix_basis = "Lid edge streak", Matrix.Rotation(radians(-22), 4, "Z") @ own.matrix_basis
    own.light_linking.receiver_collection = lid_side
    s.light.objects.link(own)
    lamp(s, "Skin key", (-6.0, -7.0, 8.5), (4.0, 4.0), 1900, 0.4, (0.8, 0.5, 2.2), skin_side, (1.0, 0.95, 0.89), True)
    lamp(s, "Skin fill", (6.0, -9.0, 0.0), (7.0, 6.0), 520, 0.5, (0.8, 0.5, 2.0), skin_side, (0.86, 0.96, 1.0))      # its shadows pick up a little of the room's colour
    lamp(s, "Skin rim", (5.5, 7.0, 5.5), (1.6, 5.0), 1500, 0.4, (0.8, 0.5, 2.0), skin_side, (1.0, 0.96, 0.92), True)
    rake = lamp(s, "Powder key", tuple(JAR + Vector((-6.0, 3.6, 3.4))), (1.4, 1.4), 2300, 0.3, (0, 0, 1.4), powder_side)      # low from behind on the left: it rakes across the grain
    rake.light_linking.blocker_collection = finger_only(skin_side, powder_side)
    lamp(s, "Powder fill", (2.0, -5.0, 9.0), (6.0, 6.0), 520, 0.5, (0, 0, 1.4), powder_side)
    dusting(s, root, tip)
    s.mark(Touch=487, Under=497, Out=511, Tap=523, Dusted=539)
    s.save(512)


def dusting(s, root, tip):
    """The brush comes from the left, strokes the nail from its root to its tip, lifts off above the jar's rim and goes on past the lens."""
    s.scene.frame_set(537)
    nail = lambda along, off, up: root.matrix_world @ (TOUCH + ALONG * (path(DEPTH, 537) + along) - tip) + toward(0, up, -off)      # a place on the nail, counted from its middle towards its tip, and how far off it
    way, on = toward(0.90, 0.16, 0.40), toward(0.92, 0.10, 0.36)
    keys = [(524, seen(-5.2, -0.4, -1.6), way), (530, seen(-2.6, 0.45, -1.1), way), (534, nail(-0.50, 0.16, 0), way), (538, nail(-0.02, 0.24, 0.04), on), (541, nail(0.15, 1.10, 0.18), on), (545, nail(0.50, 2.80, 0.18), toward(0.93, 0.16, 0.20))]
    s.scene.frame_set(555)                                  # from here on it hangs on the lens, exactly as shot 8 takes it over
    brush = hold_brush(s, [*keys, *across_lens(s.cam.matrix_world.copy())])
    brush.visible_glossy = False                            # nor in the lid's mirror
    show_from(brush, 524)
    lens_light(s)


# ---------------------------------------------------------------- what check_shots.py asks of this shot
NECK, THREAD, WALL = 0.875, 0.93, 1.0                       # the jar's neck inside and outside, and its body


def hand_clearance(sc):
    """How close any skin comes to the jar, in mm, and on which frame. Below zero it goes through it."""
    hand, jar, closest = bpy.data.objects["Dipping hand"], bpy.data.objects["JAR MNS"], (9.0, 0)
    for f in range(sc.frame_start, sc.frame_end + 1, 2):
        sc.frame_set(f)
        o = hand.evaluated_get(bpy.context.evaluated_depsgraph_get())
        v = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", v)
        m = np.array(jar.matrix_world.inverted() @ o.matrix_world)
        p = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        r, up, middle = np.hypot(p[:, 0], p[:, 1]), p[:, 2] - RIM, (NECK + 0.908) / 2
        # below the rim the wall is beside the skin, above it the distance is to the rim's rounded edge
        gap = np.where(up < 0, np.where(r < middle, NECK - r, r - np.where(p[:, 2] < 1.22, WALL, THREAD)), np.hypot(up, np.maximum(np.abs(r - middle) - 0.0165, 0)))
        closest = min(closest, (float(gap[p[:, 2] > -0.05].min()), f))
    return closest[0] * 27.5, closest[1]


def brush_clearance(sc):
    """How high the lowest hair of the brush stays above the jar's rim while it is over the jar, in mm, and on which frame."""
    brush, jar, lowest = bpy.data.objects["BRUSH"], bpy.data.objects["JAR MNS"], (9.0, 0)
    hair = next(o for o in brush.instance_collection.all_objects if o.type == "CURVES")
    v = np.empty(len(hair.data.points) * 3, np.float32)
    hair.data.points.foreach_get("position", v)
    m = np.array(hair.matrix_world)
    v = v.reshape(-1, 3)[::5] @ m[:3, :3].T + m[:3, 3]
    for f in range(531, 551):
        sc.frame_set(f)
        m = np.array(jar.matrix_world.inverted() @ brush.matrix_world)
        p = v @ m[:3, :3].T + m[:3, 3]
        over = np.hypot(p[:, 0], p[:, 1]) < WALL + 0.05
        if over.any():
            lowest = min(lowest, (float(p[over, 2].min()) - RIM, f))
    return lowest[0] * 27.5, lowest[1]


def check(sc):
    """Called by check_shots.py with the shot open. Returns a note and a list of what is wrong."""
    (gap, f), (high, g) = hand_clearance(sc), brush_clearance(sc)
    wrong = [f"the hand touches the jar at frame {f} ({gap:.2f} mm)"] if gap < 0.4 else []
    if high < 0:
        wrong.append(f"the brush sinks {-high:.1f} mm below the jar's rim at frame {g}")
    return f"the hand stays {gap:.1f} mm clear of the jar, the brush {high:.1f} mm above it", wrong
