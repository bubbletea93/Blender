"""The four dip-powder jars, modelled from measured photos of the real parts.

Each jar is built in its own units (lid radius = 1, base at z = 0, label facing -Y) and scaled as an
object by its real size relative to the MNS jar. Every jar gives three collections:

    Jar_<brand>     clear outer shell, inner cup and neck, printed label
    Powder_<brand>  the fill
    Lid_<brand>     cap, emblem and liner, in the closed position
"""

import math
from math import cos, pi, radians, sin

import bpy
import numpy as np

import dip_style as d

ARIAL_BOLD = "C:/Windows/Fonts/arialbd.ttf"

# Lid radius relative to MNS, estimated from fill weight and fitted proportions.
SCALE = {"MNS": 1.0, "Pyramid": 1.08, "OPI": 1.0, "DND": 1.02}


# ---------------------------------------------------------------- shared pieces
def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def add(c, brand, name, mesh):
    o = d.new_object(name, mesh, c)
    o.scale = (SCALE[brand],) * 3
    return o


def sheet(z):
    """Linear interpolation table for a wall radius that changes with height."""
    zs, rs = [p[0] for p in z], [p[1] for p in z]
    return lambda q: float(np.interp(q, zs, rs))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- materials
def materials():
    P = d.PIGMENT
    m = {
        "clear": d.clear_plastic(),
        "chrome": d.material("Chrome cap", (0.86, 0.865, 0.875), 0.035, 1.0),
        "sparkle": pebbled(),
        "gold": d.material("DND gold cap", (0.85, 0.695, 0.42), 0.045, 1.0),
        "silver": d.material("Silver print", (0.84, 0.84, 0.84), 0.20, 0.6),        # part ink: pure metal goes black in a dark room
        "silver_M": shaded_silver(),
        "polished": d.material("Polished silver edge", (0.83, 0.835, 0.84), 0.10, 1.0),
        "black": d.material("OPI black cap", (0.006, 0.006, 0.007), 0.07, 0.0, 1.5),
        "white": d.material("White liner", (0.80, 0.80, 0.79), 0.35, 0.0, 1.5),
        "satin": satin(),
        "gasket": d.material("Cap groove", (0.012, 0.012, 0.013), 0.5),
    }
    for k, (brand, rgb) in enumerate(P.items()):
        m["powder_" + brand] = d.powder(f"Powder {brand}", rgb, seed=k * 3.7)
    m["pyramid_ink"] = d.ink("Pyramid ink", "pyramid_ink.png", (0.004, 0.004, 0.004), 0.45)
    m["mns_back"] = d.ink("MNS back ink", "mns_back.png", (0.035, 0.035, 0.036), 0.5)
    m["opi_ink"] = d.ink("OPI ink", "opi_ink.png", (0.86, 0.86, 0.86), 0.45)
    m["dnd_foil"] = d.ink("DND gold foil", "dnd_foil.png", (0.92, 0.745, 0.41), 0.10, 1.0)
    m["dnd_ink"] = d.ink("DND ink", "dnd_ink.png", (0.010, 0.006, 0.030), 0.45)
    m["dnd_sticker"] = sticker()
    return m


def pebbled():
    """The cap's small raised letters glitter: chrome over a fine pebbled mould texture."""
    m = d.material("Chrome pebbled letters", (0.86, 0.865, 0.875), 0.05, 1.0)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    co, n, bump = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeBump")
    n.feature, n.inputs["Scale"].default_value = "SMOOTH_F1", 105
    n.inputs["Smoothness"].default_value = 0.6
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.8, 0.0035
    bump.invert = True
    nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    nt.links.new(n.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def shaded_silver():
    """The big M in the photo is shaded silver: white outer stems, dark inner edges, grey diagonals."""
    m = d.material("Silver print, shaded M", (0.84, 0.84, 0.84), 0.20, 0.6)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    co, split, side, tone = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeValToRGB"))
    side.operation = "ABSOLUTE"
    e = tone.color_ramp.elements
    grey = lambda v: (v, v, v, 1)
    e[0].position, e[0].color = 0.0, grey(.42)
    e[1].position, e[1].color = .235, grey(.95)
    for x, v in ((.10, .30), (.168, .36), (.178, .16), (.196, .50), (.210, .90)):       # distance from the middle of the M
        e.new(x).color = grey(v)
    nt.links.new(co.outputs["Object"], split.inputs[0])
    nt.links.new(split.outputs[0], side.inputs[0])
    nt.links.new(side.outputs[0], tone.inputs[0])
    nt.links.new(tone.outputs[0], b.inputs["Base Color"])
    return m


def satin():
    """Bead-blasted silver: broad soft reflections with a very fine tooth."""
    m = d.material("Pyramid satin silver", (0.60, 0.615, 0.61), 0.34, 1.0)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    co, n, bump = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 190, 2
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.22, 0.0011
    nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    nt.links.new(n.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def sticker():
    """DND's shade band: purple film with a blue ombre patch and white lettering."""
    L = d.labels()["dnd_sticker_layout"]
    m = d.material("DND sticker", (0.25, 0.05, 0.5), 0.32, 0.0, 1.45)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = d.image(d.TEXTURES / "dnd_sticker.png"), "CLIP"
    edge = nt.nodes.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.475, 0.525
    uv, split = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeSeparateXYZ")
    box = d.labels()["dnd_sticker"]["box"]
    blue = nt.nodes.new("ShaderNodeValToRGB")
    f = lambda u: (u - box[0]) / (box[1] - box[0])
    purple, navy, film = (*d.linear((112, 44, 178)), 1), (*d.linear((28, 18, 166)), 1), (*d.linear((176, 130, 214)), 1)
    e = blue.color_ramp
    e.interpolation = "CONSTANT"
    e.elements[0].position, e.elements[0].color = 0, purple
    e.elements[1].position, e.elements[1].color = f(L["seam"]) - 0.001, film
    for pos, col in ((f(L["seam"]) + 0.0012, purple), (f(L["blue"][0]), navy), (f(L["blue"][1]), purple)):
        e.elements.new(pos).color = col
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (0.80, 0.80, 0.82, 1)
    nt.links.new(uv.outputs[0], split.inputs[0])
    nt.links.new(split.outputs[0], blue.inputs[0])
    nt.links.new(tex.outputs[0], edge.inputs["Value"])
    nt.links.new(edge.outputs[0], mix.inputs["Factor"])
    nt.links.new(blue.outputs[0], mix.inputs["A"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


# ---------------------------------------------------------------- MNS Gel USA
LEAD = 0.21  # the neck's double-start thread rises this much per turn, and so does the cap
MNS_EDGE, MNS_RISE, MNS_POWER = 1.7268, 0.109, 2.53  # edge and crown of the domed cap, fitted to the photo outline


def mns_neck(th, z):
    """Two raised threads and the bead below them, read from the open-jar photo."""
    out = 0.020 * (1 - step(0.010, 0.026, np.abs(z - 1.264))) * np.ones_like(th)
    for start in (radians(1.5), radians(181.5)):
        for turn in (-2, -1, 0, 1):
            t = (start - (th + 2 * pi * turn)) / (2 * pi)      # turns below the top end
            on = step(0, 0.012, t) * (1 - step(1.055, 1.067, t))
            out = np.maximum(out, 0.020 * on * (1 - step(0.0085, 0.0215, np.abs(z - (1.550 - LEAD * t)))))
    return out


def mns_outline(k, mid=(1030, 467.75), stem=97, bar=0.0245):
    """The MNS mark as outlines: M pieces cut at the two bars, the bars, and boxes for "MNS GEL" and "TM".

    k is the size of one pixel of the measured art, mid the art point that lands on the origin. stem is the width of
    the outer strokes in art pixels and bar half the thickness of the bars; the print has wider stems and finer bars.
    """
    X, Y = lambda x: (x - mid[0]) * k, lambda y: (mid[1] - y) * k
    a, b, l, r = 387.5, 548, 600 + stem, 1460 - stem
    pieces = [
        [(600, 101), (745, 101), (880.9, a), (785, a), (l, 197 + 2.165 * (stem - 97)), (l, a), (600, a)],
        [(1460, 101), (1460, a), (r, a), (r, 204 + 2.085 * (stem - 97)), (1275, a), (1179.4, a), (1315, 101)],
        [(600, b), (l, b), (l, 805), (600, 805)],
        [(859.2, b), (957, b), (1030, 702), (1103.4, b), (1203.3, b), (1084, 805), (978, 805)],
        [(r, b), (1460, b), (1460, 805), (r, 805)],
    ]
    pieces = [[(X(x), Y(y)) for x, y in p] for p in pieces]
    bars = []
    for y in (a, b):
        x0, x1 = X(437), X(1608)
        cap = [(x1 - bar + bar * cos(q), Y(y) + bar * sin(q)) for q in np.linspace(-pi / 2, pi / 2, 24)]
        cap += [(x0 + bar + bar * cos(q), Y(y) + bar * sin(q)) for q in np.linspace(pi / 2, 3 * pi / 2, 24)]
        bars.append(cap)
    return pieces, bars, (X(633), X(1452), Y(524.1), Y(415.8)), (X(1470), X(1512), Y(508), Y(470))


def mns(m, floor=.206):
    """Slim clear walls, a thick clear base and a domed chrome cap, as in the salon's teal product photo.

    The powder fills the body right out to the wall and carries on up into the neck. The thread, the raised
    M on the cap and the small print on the back come from photos of the salon's own jar. The hollow under the base
    has to stay above z = 0.02, where the sheet of the neutral flats lies, or the base turns grey.
    """
    body, fill, lid = collection("Jar_MNS"), collection("Powder_MNS"), collection("Lid_MNS")
    R = d.rounded
    add(body, "MNS", "MNS jar", d.lathe("MNS jar", R([
        (0, .044), (.876, .044, .016), (.902, 0, .007), (1.0, 0, .058), (1.0, 1.205, .020), (.945, 1.212, .012), (.908, 1.222, .008),
        (.908, 1.600, .009), (.875, 1.600, .009), (.875, 1.135, .010), (.945, 1.110, .014), (.945, floor, .036), (0, floor)]),
        m["clear"], seg=480, relief=mns_neck, relief_rows=(1.232, 1.582, 420)))      # fine rows, or the threads show steps
    add(fill, "MNS", "MNS powder", d.lathe("MNS powder", R([
        (0, floor + .0015), (.9432, floor + .0015, .0345), (.9432, 1.1128, .0140), (.8732, 1.1378, .0100), (.8732, 1.255, .003), (0, 1.255)]), m["powder_MNS"], seg=512))
    back = add(body, "MNS", "MNS back label", d.wrap("MNS back label", d.labels()["mns_back"]["box"], lambda z: 1.0, m["mns_back"], cols=260))
    back.rotation_euler.z, back.location.z = pi, .085
    back.visible_shadow = False
    text = lambda t, box: d.text_loops(t, ARIAL_BOLD, box)
    # Raised silver print on the wall: the M, its bars, the small name between them and the brand line below.
    # Its shadow on the powder and its mirror image in the inner wall read as a second, smudged logo, so both are off.
    pieces, bars, letters, _ = mns_outline(.000546, (1030, 453), 108, .0058)
    for name, loops, fillet, crown, h in (
        ("MNS print M", pieces, (.0012, .0012), (.0070, .0030), .0013),
        ("MNS print bars", bars, (.0010, .0010), (.0055, .0040), .0012),
        ("MNS print letters", text("MNS GEL", letters), (.0008, .0008), (.0035, .0022), .0008),
        ("MNS print TM", text("TM", (.2560, .3220, .1840, .2160)), (.0006, .0006), (.0018, .0020), .0006),
        ("MNS print name", text("MNS GEL USA", (-.3630, .3630, -.3645, -.2675)), (.0010, .0010), (.0055, .0025), .0011),
    ):
        mat = m["silver_M" if name == "MNS print M" else "silver"]
        o = add(body, "MNS", name, d.emblem(name, loops, mat, fillet, 0, crown, h=h, bend=1.0))
        o.location.z = .779
        o.visible_shadow = o.visible_diffuse = o.visible_transmission = False
    # chrome cap: straight side, crisp shoulder, shallow dome
    edge, top = .955, MNS_EDGE
    lift = lambda r: MNS_RISE * (1 - np.minimum(r, 1) ** MNS_POWER)
    slope = lambda r: MNS_RISE * MNS_POWER * r ** (MNS_POWER - 1)
    cap = R([(0, 1.690), (.962, 1.690, .010), (.962, 1.229, .003), (1.0, 1.229, .010), (1.0, top, .032), (edge, top + lift(edge))])
    cap += dome(edge, top, lift, slope)
    add(lid, "MNS", "MNS cap", d.lathe("MNS cap", cap, m["chrome"], seg=512))
    add(lid, "MNS", "MNS liner", d.lathe("MNS liner", R([
        (0, 1.6008), (.926, 1.6008, .010), (.932, 1.2575, .012), (.958, 1.2575, .010), (.958, 1.688), (0, 1.688)]), m["white"]))
    pieces, bars, letters, tm = mns_outline(.00126)
    for name, loops, mat, fillet, crown, h in (
        ("MNS emblem M", pieces, m["chrome"], (.006, .004), (.020, .010), .002),
        ("MNS emblem bars", bars, m["chrome"], (.004, .003), (.0235, .014), .002),
        ("MNS emblem letters", text("MNS GEL", letters), m["sparkle"], (.0025, .002), (.0075, .008), .001),
        ("MNS emblem TM", text("TM", tm), m["chrome"], (.001, .001), (.003, .004), .0006),
    ):
        add(lid, "MNS", name, d.emblem(name, loops, mat, fillet, 0, crown, h=h, lift=lift, slope=slope)).location.z = top


def dome(edge, z, lift, slope, n=64):
    """Lathe segments from radius `edge` up over the crown of a cap, each with its own exact normal."""
    r = np.linspace(edge, 0, n)
    nz = lambda q: tuple(np.array([slope(q), 1]) / math.hypot(slope(q), 1))
    return [((a, z + lift(a)), (b, z + lift(b)), nz(a), nz(b), 0) for a, b in zip(r, r[1:])]


# ---------------------------------------------------------------- Pyramid
def pyramid(m, floor=.243):
    body, fill, lid = collection("Jar_Pyramid"), collection("Powder_Pyramid"), collection("Lid_Pyramid")
    R = d.rounded
    add(body, "Pyramid", "Pyramid jar", d.lathe("Pyramid jar", R([
        (0, .040), (.850, .040, .020), (.875, 0, .010), (.9720, 0, .085), (.9900, 1.000), (.9890, 1.0010), (.9900, 1.0020), (.9900, 1.0370, .014), (.880, 1.0420, .010),
        (.8650, 1.060, .006), (.8650, 1.3500, .010), (.8200, 1.3500, .010), (.8300, 1.015, .050), (.8880, .965, .050), (.8760, floor, .060), (0, floor)]), m["clear"]))
    add(fill, "Pyramid", "Pyramid powder", d.lathe("Pyramid powder", R([
        (0, floor + .002), (.8735, floor + .002, .058), (.8855, .964, .048), (.8275, 1.014, .048), (.8170, 1.130, .003), (0, 1.130)]), m["powder_Pyramid"]))
    wall = sheet([(0, .9720), (1.0, .9900)])
    add(body, "Pyramid", "Pyramid label", d.wrap("Pyramid label", d.labels()["pyramid_ink"]["box"], wall, m["pyramid_ink"], cols=240))
    add(lid, "Pyramid", "Pyramid cap", d.lathe("Pyramid cap", R([
        (0, 1.400), (.965, 1.400, .010), (.965, 1.0480, .003), (1.0, 1.0480, .006), (1.0, 1.4550, .034, 1), (0, 1.4550)]), [m["satin"], m["polished"]], seg=512))
    add(lid, "Pyramid", "Pyramid liner", d.lathe("Pyramid liner", R([
        (0, 1.3510), (.900, 1.3510, .010), (.905, 1.072, .012), (.950, 1.072, .012), (.950, 1.398), (0, 1.398)]), m["white"]))


# ---------------------------------------------------------------- OPI Powder Perfection
def opi(m):
    body, fill, lid = collection("Jar_OPI"), collection("Powder_OPI"), collection("Lid_OPI")
    R = d.rounded
    add(body, "OPI", "OPI jar", d.lathe("OPI jar", R([
        (0, .030), (.900, .030, .014), (.918, 0, .008), (.9960, 0, .050), (1.0050, 1.1954, .024), (.9290, 1.1954, .008), (.9290, 1.500, .010),
        (.8850, 1.500, .010), (.8850, 1.185, .030), (.9600, 1.150, .050), (.9520, .128, .040), (0, .128)]), m["clear"]))
    add(fill, "OPI", "OPI powder", d.lathe("OPI powder", R([
        (0, .1305), (.9495, .1305, .038), (.9575, 1.148, .050), (.8825, 1.183, .030), (.8825, 1.300, .003), (0, 1.300)]), m["powder_OPI"]))
    wall = sheet([(0, .9960), (1.1954, 1.0050)])
    add(body, "OPI", "OPI label", d.wrap("OPI label", d.labels()["opi_ink"]["box"], wall, m["opi_ink"], cols=240))
    add(lid, "OPI", "OPI cap", d.lathe("OPI cap", R([
        (0, 1.540), (.955, 1.540, .010), (.955, 1.2289, .003), (1.0, 1.2289, .005), (1.0, 1.5889, .038), (0, 1.5889)]), m["black"], seg=512))
    add(lid, "OPI", "OPI liner", d.lathe("OPI liner", R([
        (0, 1.5010), (.938, 1.5010, .008), (.938, 1.250, .010), (.952, 1.250, .006), (.952, 1.538), (0, 1.538)]), m["black"]))


# ---------------------------------------------------------------- DND DC
DND_RISE, DND_POWER = 0.0729, 3.11  # crown of the cap, fitted to the photo outline


def dc_outline():
    """The raised logo for the cap: round D and C, ambigram DND, in lid units."""
    k, cx0, cy = 1.0 / 705, 1312.5, 284.5
    F = lambda pts: [((x - cx0) * k, (cy - y) * k) for x, y in pts]
    ring = lambda cx, r, a0, a1, n=72: [(cx + r * cos(q), cy - r * sin(q)) for q in np.radians(np.linspace(a0, a1, n))]
    t, y0, y1, xl, xr = 45, 127, 442, 1097, 1369
    r = (y1 - y0) / 2
    loops = [F([(xl, y1), (xl, y0)] + ring(xr - r, r, 90, -90)), F([(xl + t, y1 - t), (xl + t, y0 + t)] + ring(xr - r, r - t, 90, -90)),
             F(ring(1546, 157, 34, 326, 120) + ring(1546, 157 - t, 326, 34, 120))]
    xa, xb, s, h = 960, 1073, 21, 96
    w, mid = (xb - xa) / 2, (xa + xb) / 2
    c, q = h - w * .92, np.linspace(0, pi, 40)
    for yb, g in ((441, 1), (123, -1)):
        loops.append(F([(mid - w, yb), (mid + w, yb)] + [(mid + w * cos(v), yb - g * (c + (h - c) * sin(v))) for v in q]))
        loops.append(F([(mid - w + s, yb - g * s), (mid + w - s, yb - g * s)] + [(mid + (w - s) * cos(v), yb - g * (c + (h - c - s) * sin(v))) for v in q]))
    a, b = 231, 333
    loops.append(F([(xa, a), (xb, a), (xb, a + s * 1.45), (xa + 34, b - s), (xb, b - s), (xb, b), (xa, b), (xa, b - s * 1.45), (xb - 34, a + s), (xa, a + s)]))
    return loops


def dnd(m, floor=.215):
    body, fill, lid = collection("Jar_DND"), collection("Powder_DND"), collection("Lid_DND")
    R = d.rounded
    add(body, "DND", "DND jar", d.lathe("DND jar", R([
        (0, .045), (.855, .045, .020), (.880, 0, .010), (.9920, 0, .045), (1.0070, 1.1300), (1.0060, 1.1310), (1.0070, 1.1320), (1.0070, 1.1540, .008), (.905, 1.1700, .012),
        (.8800, 1.190, .008), (.8800, 1.660, .010), (.8350, 1.660, .010), (.8450, 1.130, .050), (.8850, 1.085, .050), (.8720, floor, .060), (0, floor)]), m["clear"]))
    add(fill, "DND", "DND powder", d.lathe("DND powder", R([
        (0, floor + .002), (.8695, floor + .002, .058), (.8825, 1.084, .048), (.8425, 1.129, .048), (.8385, 1.290, .003), (0, 1.290)]), m["powder_DND"]))
    wall = sheet([(0, .9920), (1.13, 1.0070)])
    L = d.labels()
    add(body, "DND", "DND foil logo", d.wrap("DND foil logo", L["dnd_foil"]["box"], wall, m["dnd_foil"]))
    add(body, "DND", "DND label", d.wrap("DND label", L["dnd_ink"]["box"], wall, m["dnd_ink"]))
    ledge, rim, edge = 1.7707, 1.7887, .9005
    lift = lambda r: DND_RISE * (1 - np.minimum(r / edge, 1) ** DND_POWER)
    cap = R([(0, 1.715), (.950, 1.715, .010), (.950, 1.1610, .003), (.9950, 1.1610, .006), (.9950, ledge, .0427), (.9080, ledge, .004), (.9060, rim, .006), (edge * .994, rim + lift(edge * .994))])
    slope = lambda r: DND_RISE * DND_POWER * r ** (DND_POWER - 1) / edge**DND_POWER
    cap += dome(edge * .994, rim, lift, slope)
    add(lid, "DND", "DND cap", d.lathe("DND cap", cap, m["gold"], seg=512))
    add(lid, "DND", "DND liner", d.lathe("DND liner", R([
        (0, 1.6610), (.905, 1.6610, .010), (.910, 1.190, .012), (.940, 1.190, .010), (.940, 1.713), (0, 1.713)]), m["white"]))
    me = d.emblem("DND emblem", dc_outline(), m["gold"], (.004, .004), .018, (.010, .010), lift=lift, slope=slope)
    add(lid, "DND", "DND emblem", me).location.z = rim * SCALE["DND"]
    s = d.wrap("DND shade sticker", L["dnd_sticker_layout"]["band"], lambda z: .9950, m["dnd_sticker"], offset=.0022, cols=260, uv_box=L["dnd_sticker"]["box"])
    add(lid, "DND", "DND shade sticker", s)


def build(m=None):
    m = m or materials()
    mns(m), pyramid(m), opi(m), dnd(m)
    return m
