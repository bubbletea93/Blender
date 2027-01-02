"""Build assets/products/zen_builder_gel.blend, the one library all six ZEN shots link.

    blender -b --factory-startup --python scripts/zen_builder_gel/build_library.py

Edits the canonical file in place (Git keeps the history). Collections sit on top of
each other on purpose: open a shot to see them assembled.
"""

import random
import sys
from math import atan2, cos, exp, pi, radians, sin, sqrt
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bristles  # noqa: E402
import hand  # noqa: E402
import zen_style as z  # noqa: E402
from zen_style import lathe, linear, material, new_mesh, new_object  # noqa: E402

GEL_TOP = 1.235   # rest height of the gel in an open jar
LID_SEAT = 1.085  # underside of the lid when it is closed


def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


# ---------------------------------------------------------------- materials
def shade_name_ink(nt, art, image):
    """Use dark ink for the two pale bands, retaining the original letterforms and foil mask."""
    if image not in {"lid_01.png", "lid_07.png"}:
        return art.outputs["Color"]

    # These two photographed labels have a shallow brightness gradient across the band.
    # Correct the green channel for it before isolating the white ink. Leave the flowers,
    # shade number and ZEN lettering alone. The source art remains linked and untouched.
    def node(kind, label, x, y):
        n = nt.nodes.new("ShaderNode" + kind)
        n.label, n.location = label, (x, y)
        return n

    art.location = (-1260, 350)
    uv = node("TexCoord", "Lid art", -1500, 80)
    xy = node("SeparateXYZ", "Print coordinates", -1260, 80)
    nt.links.new(uv.outputs["UV"], xy.inputs[0])
    band = node("Math", "Shade band only", -800, 40)
    band.operation = "COMPARE"
    band.inputs[1].default_value = 1 - 739 / 1024
    band.inputs[2].default_value = 59 / 1024
    nt.links.new(xy.outputs["Y"], band.inputs[0])

    rgb = node("SeparateColor", "White ink", -1050, 280)
    nt.links.new(art.outputs["Color"], rgb.inputs[0])
    level = node("Math", "Even out the gradient", -840, 310)
    level.operation = "MULTIPLY_ADD"
    nt.links.new(xy.outputs["X"], level.inputs[0])
    level.inputs[1].default_value = 0.18
    nt.links.new(rgb.outputs[1], level.inputs[2])
    ink = node("MapRange", "Preserve soft type edges", -630, 400)
    ink.clamp = True
    ink.inputs["From Min"].default_value = 0.675
    ink.inputs["From Max"].default_value = 0.80
    nt.links.new(level.outputs[0], ink.inputs["Value"])
    mask = node("Math", "Shade name", -430, 340)
    mask.operation = "MULTIPLY"
    nt.links.new(ink.outputs["Result"], mask.inputs[0])
    nt.links.new(band.outputs[0], mask.inputs[1])
    color = node("Mix", "Warm black lettering", -220, 450)
    color.data_type = "RGBA"
    nt.links.new(mask.outputs[0], color.inputs[0])
    nt.links.new(art.outputs["Color"], color.inputs[6])
    color.inputs[7].default_value = (*linear((28, 16, 21)), 1)
    return color.outputs[2]


def printed(name, image, rough, foil_rough=0.24):
    """Printed artwork whose alpha channel marks the metallic foil."""
    m = material(name, (0.03, 0.03, 0.03), rough)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Specular IOR Level"].default_value = 0.30
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(z.TEXTURES / image), check_existing=True)
    t.image.alpha_mode = "CHANNEL_PACKED"
    t.extension = "EXTEND"
    t.interpolation = "Cubic"
    t.location = (-620, 260)
    nt.links.new(shade_name_ink(nt, t, image), b.inputs["Base Color"])
    metal = nt.nodes.new("ShaderNodeMath")
    metal.operation = "MULTIPLY"
    metal.inputs[1].default_value = 0.92
    metal.location = (-300, 120)
    nt.links.new(t.outputs["Alpha"], metal.inputs[0])
    nt.links.new(metal.outputs[0], b.inputs["Metallic"])
    mix = nt.nodes.new("ShaderNodeMapRange")
    mix.inputs["To Min"].default_value = rough
    mix.inputs["To Max"].default_value = foil_rough
    mix.location = (-300, -80)
    nt.links.new(t.outputs["Alpha"], mix.inputs["Value"])
    nt.links.new(mix.outputs["Result"], b.inputs["Roughness"])
    return m


def saturate(c, k):
    g = sum(c) / 3
    return tuple(max(0.0, min(1.0, g + (x - g) * k)) for x in c)


def gel(n):
    """Builder gel in the jar, on the brush and on a nail: milky, wet, light travels through it."""
    name, rgb = z.SHADES[n]
    c = saturate(linear(rgb), 1.12)
    m = material(f"Gel_{n:02}", c, rough=0.07, ior=1.48)
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Subsurface Weight"].default_value = 1.0
    b["Subsurface Radius"].default_value = tuple(0.62 + 0.38 * x for x in c)  # near-even, so edges do not go grey
    b["Subsurface Scale"].default_value = 0.13
    # optional mesh attribute "soften" (0 to 1) calms the reflection where a shot needs it
    nt = m.node_tree
    calm, rough = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMapRange")
    calm.attribute_name, calm.location, rough.location = "soften", (-520, -220), (-300, -220)
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.07, 0.48
    nt.links.new(calm.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], b["Roughness"])
    # gel that leaves the jar as a drop loses its inner glow, so it matches the "Nail" version it is cut to:
    # mesh attribute "firm" says where, the object's own property "firming" (0 to 1) says how far along it is
    where, when, less = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMath")
    where.attribute_name, when.attribute_name, when.attribute_type = "firm", "firming", "OBJECT"
    less.operation, less.inputs[2].default_value, less.use_clamp = "MULTIPLY_ADD", 1.0, True
    flip = nt.nodes.new("ShaderNodeMath")
    flip.operation, flip.inputs[1].default_value = "MULTIPLY", -1.0
    where.location, when.location, flip.location, less.location = (-760, -420), (-760, -600), (-560, -420), (-380, -420)
    nt.links.new(where.outputs["Fac"], flip.inputs[0])
    nt.links.new(flip.outputs[0], less.inputs[0])
    nt.links.new(when.outputs["Fac"], less.inputs[1])
    nt.links.new(less.outputs[0], b["Subsurface Weight"])
    if n == 7:  # Cherry Blossom carries a pearl shift
        face = nt.nodes.new("ShaderNodeLayerWeight")
        face.inputs[0].default_value = 0.55
        face.location = (-520, 200)
        pearl = nt.nodes.new("ShaderNodeMix")
        pearl.data_type = "RGBA"
        pearl.location = (-300, 260)
        pearl.inputs[6].default_value = (*c, 1)
        pearl.inputs[7].default_value = (*linear((252, 212, 226)), 1)
        nt.links.new(face.outputs["Facing"], pearl.inputs[0])
        nt.links.new(pearl.outputs[2], b["Base Color"])
    if n == 12:  # Water Drop is the clear one
        # Both the swatch and the jar transmit the light of the set without pigment.
        b["Base Color"].default_value = (1, 1, 1, 1)
        nt.links.remove(b["Subsurface Weight"].links[0])
        b["Subsurface Weight"].default_value = 0.0
        b["Transmission Weight"].default_value = 1.0
        rough.inputs["To Min"].default_value = 0.045
        # let sunlight through instead of casting a black shadow
        path, lit, mix, out = (nt.nodes.new(k) for k in ("ShaderNodeLightPath", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
        nt.nodes.remove(nt.nodes["Material Output"])
        path.location, lit.location, mix.location, out.location = (60, 420), (320, -80), (560, 160), (780, 160)
        lit.inputs[0].default_value = (0.93, 0.93, 0.93, 1)
        nt.links.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
        nt.links.new(nt.nodes["Principled BSDF"].outputs[0], mix.inputs[1])
        nt.links.new(lit.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["shade"] = name
    m.use_fake_user = True
    return m


def nail_gel(n):
    """The same shade as a cured coat or a small drop."""
    m = gel(n)
    m.name = f"Nail_{n:02}"
    # a thin coat with scattering turns dark wherever skin or paper buries its rim, so it has none
    glow = m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"]
    for l in glow.links:
        m.node_tree.links.remove(l)
    glow.default_value = 0.0
    if n == 12:
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)
    return m


def jelly(n):
    """The same gel as a clear, bubbly bead: colour comes from depth, so thin edges go pale."""
    name, rgb = z.SHADES[n]
    c = saturate(linear(rgb), 1.30)
    m = bpy.data.materials.new(f"Jelly_{n:02}")
    m.use_nodes = True
    m.diffuse_color = (*c, 1)
    nt = m.node_tree
    N, L = nt.nodes, nt.links.new
    clear = N["Principled BSDF"]
    clear.name = clear.label = "Clear body"
    b = clear.inputs
    b["Base Color"].default_value = (1, 1, 1, 1)
    b["Roughness"].default_value = 0.0
    b["IOR"].default_value = 1.36
    b["Transmission Weight"].default_value = 1.0
    milk = N.new("ShaderNodeBsdfPrincipled")
    milk.name = milk.label = "Milky body"
    milk.location = (10, -420)
    mi = milk.inputs
    mi["Base Color"].default_value = (*c, 1)
    mi["Roughness"].default_value = 0.03
    mi["Subsurface Weight"].default_value = 1.0
    mi["Subsurface Radius"].default_value = tuple(0.25 + 0.75 * x for x in c)
    mi["Subsurface Scale"].default_value = 0.6
    body = N.new("ShaderNodeMixShader")
    body.name = body.label = "Milkiness"
    body.location = (420, 120)
    body.inputs[0].default_value = 0.40
    L(clear.outputs[0], body.inputs[1])
    L(milk.outputs[0], body.inputs[2])
    # sunlight passes through as a warm glow instead of a black shadow
    path = N.new("ShaderNodeLightPath")
    path.location = (420, 480)
    facing = N.new("ShaderNodeLayerWeight")
    facing.location = (10, 420)
    facing.inputs[0].default_value = 0.35
    glow = N.new("ShaderNodeMix")
    glow.data_type = "RGBA"
    glow.location = (220, 420)
    glow.inputs[6].default_value = (*(0.55 + 0.45 * x for x in c), 1)
    glow.inputs[7].default_value = (*(0.55 * x for x in c), 1)
    L(facing.outputs["Facing"], glow.inputs[0])
    lit = N.new("ShaderNodeBsdfTransparent")
    lit.location = (420, 300)
    L(glow.outputs[2], lit.inputs[0])
    final = N.new("ShaderNodeMixShader")
    final.location = (660, 220)
    L(path.outputs["Is Shadow Ray"], final.inputs[0])
    L(body.outputs[0], final.inputs[1])
    L(lit.outputs[0], final.inputs[2])
    out = N["Material Output"]
    out.location = (880, 120)
    L(final.outputs[0], out.inputs["Surface"])
    vol = N.new("ShaderNodeVolumeAbsorption")
    vol.name = vol.label = "Depth colour"
    vol.location = (660, -80)
    vol.inputs["Color"].default_value = (*saturate(c, 1.1), 1)
    vol.inputs["Density"].default_value = 0.27
    L(vol.outputs[0], out.inputs["Volume"])
    m["shade"] = name
    return m


def bare_nail():
    """An uncoated nail: pink over the bed, milky towards the free edge (mesh attribute "tip", 0 to 1)."""
    m = material("Bare nail", linear((238, 188, 178)), 0.30, Specular_IOR_Level=0.42)
    nt = m.node_tree
    tip = nt.nodes.new("ShaderNodeAttribute")
    tip.attribute_name = "tip"
    tip.location = (-560, 200)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.location = (-320, 240)
    mix.inputs[6].default_value = (*linear((238, 188, 178)), 1)
    mix.inputs[7].default_value = (*linear((250, 232, 224)), 1)
    nt.links.new(tip.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def bubble_material():
    """Air trapped in the gel."""
    m = material("Gel bubble", (1, 1, 1), rough=0.0, ior=1 / 1.36, Transmission_Weight=1.0)
    return m


def petal_material():
    """Magnolia tepal: deep pink base outside, near-white inside, veined, and lit through."""
    m = bpy.data.materials.new("Magnolia petal")
    m.use_nodes = True
    m.diffuse_color = (0.8, 0.42, 0.6, 1)
    nt = m.node_tree
    N, L = nt.nodes, nt.links.new
    p = N["Principled BSDF"]
    uv = N.new("ShaderNodeUVMap")
    uv.location = (-1500, 0)
    sep = N.new("ShaderNodeSeparateXYZ")
    sep.location = (-1320, 0)
    L(uv.outputs[0], sep.inputs[0])

    def ramp(stops, loc):
        r = N.new("ShaderNodeValToRGB")
        r.location = loc
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (x, c) in zip(e, stops):
            el.position, el.color = x, (*linear(c), 1)
        L(sep.outputs["Y"], r.inputs[0])
        return r

    outside = ramp([(0.0, (178, 58, 118)), (0.30, (214, 108, 162)), (0.66, (243, 190, 215)), (1.0, (255, 238, 243))], (-1080, 220))
    inside = ramp([(0.0, (226, 132, 176)), (0.35, (246, 196, 215)), (1.0, (254, 232, 236))], (-1080, -40))
    geo = N.new("ShaderNodeNewGeometry")
    geo.location = (-1080, 420)
    side = N.new("ShaderNodeMix")
    side.data_type = "RGBA"
    side.location = (-740, 160)
    L(geo.outputs["Backfacing"], side.inputs[0])
    L(inside.outputs[0], side.inputs[6])
    L(outside.outputs[0], side.inputs[7])
    # long veins that fan out from the claw
    stretch = N.new("ShaderNodeMapping")
    stretch.location = (-1300, -320)
    stretch.inputs["Scale"].default_value = (26, 1.3, 1)
    L(uv.outputs[0], stretch.inputs[0])
    wave = N.new("ShaderNodeTexNoise")
    wave.location = (-1080, -320)
    wave.inputs["Scale"].default_value = 1.0
    wave.inputs["Detail"].default_value = 5
    L(stretch.outputs[0], wave.inputs["Vector"])
    vein = N.new("ShaderNodeMix")
    vein.data_type = "RGBA"
    vein.blend_type = "MULTIPLY"
    vein.location = (-520, 120)
    vein.inputs[7].default_value = (*linear((232, 176, 204)), 1)
    amt = N.new("ShaderNodeMath")
    amt.operation = "MULTIPLY"
    amt.inputs[1].default_value = 0.55
    amt.location = (-740, -240)
    L(wave.outputs[0], amt.inputs[0])
    L(amt.outputs[0], vein.inputs[0])
    L(side.outputs[2], vein.inputs[6])
    p.inputs["Roughness"].default_value = 0.46
    p.inputs["Sheen Weight"].default_value = 0.18
    L(vein.outputs[2], p.inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.location = (-300, -260)
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.03
    L(wave.outputs[0], bump.inputs["Height"])
    L(bump.outputs[0], p.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTranslucent")
    tr.location = (10, -420)
    L(vein.outputs[2], tr.inputs[0])
    mix = N.new("ShaderNodeMixShader")
    mix.location = (340, 80)
    mix.inputs[0].default_value = 0.38
    L(p.outputs[0], mix.inputs[1])
    L(tr.outputs[0], mix.inputs[2])
    L(mix.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def shade_petal():
    """Petals that only cast shadows. Sun filters through them, so overlapping petals stay readable."""
    m = bpy.data.materials.new("Petal shade")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    t, out = nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeOutputMaterial")
    t.inputs[0].default_value = (0.50, 0.34, 0.40, 1)
    out.location = (220, 0)
    nt.links.new(t.outputs[0], out.inputs["Surface"])
    return m


def paper_material():
    """The brand's own set: ivory and blush paper meeting on a diagonal that runs under the jar."""
    m = material("Ivory and blush paper", linear((250, 246, 242)), rough=0.62)
    nt = m.node_tree
    N, L = nt.nodes, nt.links.new
    p = N["Principled BSDF"]
    p.inputs["Specular IOR Level"].default_value = 0.3
    uv = N.new("ShaderNodeUVMap")  # U = metres across, V = distance along the sweep, so the line climbs the wall
    uv.location = (-1300, 100)
    line = N.new("ShaderNodeVectorMath")
    line.name = line.label = "Which side of the diagonal"
    line.operation = "DOT_PRODUCT"
    line.location = (-1100, 100)
    ang = radians(60)
    line.inputs[1].default_value = (sin(ang), -cos(ang), 0)
    L(uv.outputs[0], line.inputs[0])
    edge = N.new("ShaderNodeMapRange")
    edge.name = edge.label = "Diagonal position"
    edge.location = (-900, 100)
    edge.inputs["From Min"].default_value = -0.454
    edge.inputs["From Max"].default_value = -0.446
    L(line.outputs["Value"], edge.inputs["Value"])
    two = N.new("ShaderNodeMix")
    two.data_type = "RGBA"
    two.location = (-660, 100)
    two.inputs[6].default_value = (*linear((250, 246, 242)), 1)
    two.inputs[7].default_value = (*linear((248, 202, 205)), 1)
    L(edge.outputs[0], two.inputs[0])
    L(two.outputs[2], p.inputs["Base Color"])
    n = N.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 6
    n.inputs["Detail"].default_value = 8
    n.location = (-660, -240)
    L(uv.outputs[0], n.inputs["Vector"])
    b = N.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.06
    b.inputs["Distance"].default_value = 0.02
    b.location = (-400, -240)
    L(n.outputs[0], b.inputs["Height"])
    L(b.outputs[0], p.inputs["Normal"])
    return m


# ---------------------------------------------------------------- jar
def build_jar(M):
    c = collection("ZEN_base")
    neck = [(1.500, 1.045), (1.495, 1.062), (1.478, 1.072), (1.43, 1.076), (1.405, 1.079), (1.398, 1.092)]
    for k in range(4):  # moulded thread
        zc = 1.128 + 0.062 * k
        neck += [(1.398, zc - 0.024), (1.426, zc - 0.012), (1.430, zc), (1.426, zc + 0.012), (1.398, zc + 0.024)]
    rim = [(1.398, 1.362), (1.392, 1.378), (1.376, 1.388), (1.340, 1.392), (1.308, 1.388), (1.293, 1.376), (1.287, 1.356)]
    body = [(0, 0.012), (1.30, 0.012), (1.34, 0), (1.470, 0), (1.492, 0.007), (1.500, 0.026)] + neck + rim + [(1.287, 0.30), (1.26, 0.215), (1.18, 0.18), (0, 0.18)]
    new_object("Jar body", lathe("Jar body", body, M["lacquer"]), c)
    new_object("Printed wrap", lathe("Printed wrap", [(1.5035, 0.030), (1.5035, 1.044)], M["wrap"], 256, uv=(0.030, 1.044)), c)

    c = collection("ZEN_cap")
    cap = [(0, 1.690), (1.425, 1.690), (1.436, 1.67), (1.436, 1.10), (1.445, 1.088), (1.462, 1.085), (1.494, 1.085), (1.509, 1.091), (1.516, 1.106), (1.517, 1.13), (1.517, 1.698), (1.512, 1.728), (1.498, 1.748), (1.474, 1.758), (1.440, 1.760), (0, 1.760)]
    new_object("Lid", lathe("Lid", cap, M["satin"]), c)

    for n in z.SHADES:
        c = collection(f"Lid_{n:02}")
        me = lathe(f"Printed lid {n:02}", [(1.366, 1.7598), (1.366, 1.7628), (1.361, 1.7640), (0, 1.7640)], M[f"lid{n}"], 160)
        uv = me.uv_layers.new(name="Lid art")
        for l in me.loops:
            v = me.vertices[l.vertex_index].co
            uv.data[l.index].uv = (0.5 + 0.5 * v.x / 1.366, 0.5 + 0.5 * v.y / 1.366)
        o = new_object(f"Printed lid {n:02}", me, c)
        o["shade"] = z.SHADES[n][0]

        c = collection(f"Fill_{n:02}")
        t = GEL_TOP
        prof = [(0, 0.19), (1.18, 0.19), (1.255, 0.225), (1.281, 0.30), (1.283, t + 0.034), (1.279, t + 0.040)]
        if n == 12:
            # An ivory bounce below the jar floor would be blocked by the black
            # lacquer. Put it immediately under the clear fill, inside the cup.
            # Its curved lip remains visible through the refracting surface.
            bounce = material("Water Drop / inner bounce", (0.64, 0.685, 0.71), rough=0.24)
            base = bounce.node_tree.nodes["Principled BSDF"].inputs
            base["Emission Color"].default_value = (0.9, 0.95, 1.0, 1)
            base["Emission Strength"].default_value = 0.22
            bounce.cycles.emission_sampling = 'NONE'
            floor = [(1.283, 0.50), (1.283, 0.30), (1.257, 0.220),
                     (1.182, 0.185), (1.14, 0.184), (0.0, 0.184)]
            new_object("Water Drop / inner bounce", lathe("Clear base", floor, bounce, 160), c)
            # A curved wet perimeter and a shallow crown pick up the reflected
            # window. Keep the gel transparent right down to the jar floor.
            prof += [(r, t + 0.040 * exp((r - 1.279) / 0.062)
                      + 0.046 * (1 - (r / 1.279) ** 2)) for r in (1.279 * (1 - i/72) for i in range(1, 73))]
        else:
            prof += [(1.279 - 0.012 * i, t + 0.040 * exp(-0.012 * i / 0.034)) for i in range(1, 15)] + [(0.95, t), (0.6, t), (0.3, t), (0, t)]
        new_object(f"Gel fill {n:02}", lathe(f"Gel fill {n:02}", prof, M[n], 160), c)


# ---------------------------------------------------------------- magnolia
def petal_mesh(name, mat, length=2.0, width=1.05, cup=0.42, curl=0.75, tip=0.035, seed=0, U=30, V=18, lean=0.34):
    """One tepal, growing from the origin along +Y with its inside facing +Z.

    It starts out leaning back by `lean` radians and curls forward again by `curl`.
    """
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 2 * pi) for _ in range(4)]
    peak = (0.64 ** 0.75) * (0.36 ** 0.42)
    y = zc = 0.0
    spine = []
    for i in range(U + 1):
        t = i / U
        a = -lean + curl * (1.25 * t - 0.62 * t * t)
        spine.append((y, zc, a))
        y += length / U * cos(a)
        zc += length / U * sin(a)
    verts, faces = [], []
    for i in range(U + 1):
        t = i / U
        w = 0.5 * width * (t ** 0.75) * (max(0, 1 - t) ** 0.42) / peak + 0.055 * (1 - t) ** 3 + 0.004
        sy, sz, a = spine[i]
        point = tip * exp(-(((1 - t) / 0.06) ** 2))
        for j in range(V + 1):
            s = 2 * j / V - 1
            lift = cup * w * (s * s) * (1.15 - 0.55 * t)
            ruffle = 0.035 * abs(s) ** 3 * (sin(5 * t * pi + ph[0]) * (1 if s > 0 else 0.7) + 0.6 * sin(9 * t + ph[1])) * smooth(t)
            crease = 0.025 * exp(-((s / 0.13) ** 2)) * (1 - 0.6 * t)
            h = lift + ruffle - crease
            ly = sy + point * exp(-((s / 0.22) ** 2)) * cos(a)
            verts.append((s * w * (1 - 0.10 * s * s) + 0.05 * sin(2.2 * t + ph[2]) * t, ly - h * sin(a), sz + h * cos(a)))
            if i and j:
                q = i * (V + 1) + j
                faces.append((q - V - 2, q - V - 1, q, q - 1))
    me = new_mesh(name, verts, faces, mat)
    uv = me.uv_layers.new(name="Petal")
    for l in me.loops:
        i, j = divmod(l.vertex_index, V + 1)
        uv.data[l.index].uv = (0.5 + (j / V - 0.5) * (0.35 + 0.65 * (i / U)), i / U)
    return me


def smooth(t):
    return z.smoothstep(0.15, 0.6, t)


def merged(name, parts, mats):
    """Join (mesh, matrix, material index) parts into one mesh, keeping UVs."""
    verts, faces, idx, uvs = [], [], [], []
    for me, mw, mi in parts:
        off = len(verts)
        verts += [tuple(mw @ v.co) for v in me.vertices]
        layer = me.uv_layers[0].data if me.uv_layers else None
        for p in me.polygons:
            faces.append(tuple(off + i for i in p.vertices))
            idx.append(mi)
            uvs += [tuple(layer[l].uv) if layer else (0.5, 0.5) for l in p.loop_indices]
    out = new_mesh(name, verts, faces, mats)
    out.polygons.foreach_set("material_index", idx)
    layer = out.uv_layers.new(name="Petal")
    for l, u in zip(layer.data, uvs):
        l.uv = u
    return out


def blossom_mesh(name, M, open_=1.0, seed=0, count=9, size=1.0, slim=1.0):
    rnd = random.Random(seed)
    parts = []
    for k in range(count):
        whorl = k * 3 // count
        me = petal_mesh("tmp", M["petal"], length=(1.75 + 0.12 * whorl) * size, width=(0.86 + 0.16 * whorl) * size * slim, cup=0.62 - 0.12 * whorl, curl=0.35 + 0.45 * open_ * whorl / 2, seed=seed * 31 + k)
        tilt = radians((8, 26, 54)[whorl] * open_ + rnd.uniform(-4, 5))
        a = 2 * pi * (k % (count // 3)) / (count // 3) + whorl * pi / 3 + rnd.uniform(-0.12, 0.12)
        # petal grows +Y, inside +Z; stand it up, inside facing the axis, then lean it out
        m = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, 0.05 * size, 0)) @ Matrix.Rotation(pi / 2 - tilt, 4, "X") @ Matrix.Rotation(rnd.uniform(-0.12, 0.12), 4, "Y")
        parts.append((me, m, 0))
    cone = lathe("tmp", [(0, 0), (0.13 * size, 0.02), (0.15 * size, 0.18 * size), (0.09 * size, 0.42 * size), (0, 0.5 * size)], M["stamen"], 24)
    parts.append((cone, Matrix(), 1))
    sepal = lathe("tmp", [(0, -0.22 * size), (0.07 * size, -0.2 * size), (0.12 * size, -0.02 * size), (0.10 * size, 0.06 * size), (0, 0.06 * size)], M["bark"], 20)
    parts.append((sepal, Matrix(), 2))
    return merged(name, parts, [M["petal"], M["stamen"], M["bark"]])


def tube(points, radii, seg=12):
    verts, faces = [], []
    up = Vector((0.2, 0.1, 1)).normalized()
    for i, (p, r) in enumerate(zip(points, radii)):
        t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        n = t.cross(up).normalized()
        b = n.cross(t)
        for k in range(seg):
            a = 2 * pi * k / seg
            verts.append(tuple(p + (n * cos(a) + b * sin(a)) * r * (1 + 0.10 * sin(3 * a + i * 1.7))))
            if i:
                j = (k + 1) % seg
                q = i * seg
                faces.append((q - seg + k, q - seg + j, q + j, q + k))
    return verts, faces


def twig_mesh(name, M, seed, length=9.0, flowers=4, spread=1.0, bloom=1.0, slim=1.0, opens=(0.18, 0.75, 1.05, 1.2)):
    """A bare magnolia twig with blossoms and buds, lying roughly in the XY plane along +X."""
    rnd = random.Random(seed)
    parts = []

    def branch(start, direction, n, step, r0, depth):
        p, d, pts, rad = Vector(start), Vector(direction).normalized(), [], []
        for i in range(n):
            f = i / (n - 1)
            pts.append(p.copy())
            rad.append(r0 * (1 - 0.62 * f) * (1.28 if i % 4 == 2 else 1.0))
            d = (d + Vector((rnd.gauss(0, 0.10), rnd.gauss(0, 0.17), rnd.gauss(0, 0.10)))).normalized()
            p = p + d * step
        v, f = tube(pts, rad)
        parts.append((new_mesh("tmp", v, f, M["bark"]), Matrix(), 2))
        if depth:
            for k in range(flowers):
                i = int(n * (0.28 + 0.62 * (k + 0.5) / flowers))
                side = 1 if k % 2 else -1
                dd = (pts[min(i + 1, n - 1)] - pts[i]).normalized()
                out = Vector((dd.x * 0.7 - side * dd.y, dd.y * 0.7 + side * dd.x, 0.35 * rnd.uniform(-0.4, 1)))
                branch(pts[i], out, 7, step * rnd.uniform(0.62, 1.0) * spread, r0 * 0.55, 0)
        else:
            q = (pts[-1] - pts[-2]).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            s = rnd.uniform(0.62, 0.92) * bloom
            open_ = rnd.choice(opens)
            fl = blossom_mesh("tmp", M, open_, seed=rnd.randrange(999), count=9 if open_ > 0.5 else 6, size=s, slim=slim)
            parts.append((fl, Matrix.Translation(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.18 * s) @ q, None))

    branch((0, 0, 0), (1, 0.12, 0.05), 26, length / 25, 0.105, 1)
    # flowers arrive with their own material indices
    flat = []
    for me, mw, mi in parts:
        if mi is not None:
            flat.append((me, mw, mi))
            continue
        for slot in range(3):
            sel = [p for p in me.polygons if p.material_index == slot]
            used = sorted({v for p in sel for v in p.vertices})
            remap = {v: i for i, v in enumerate(used)}
            sub = new_mesh("tmp", [tuple(me.vertices[v].co) for v in used], [[remap[v] for v in p.vertices] for p in sel], M["bark"])
            layer = sub.uv_layers.new(name="Petal")
            src = me.uv_layers[0].data
            loops = [l for p in sel for l in p.loop_indices]
            for d, l in zip(layer.data, loops):
                d.uv = src[l].uv
            flat.append((sub, mw, slot))
    return merged(name, flat, [M["petal"], M["stamen"], M["bark"]])


def fallen_petal(name, mat, seed):
    """A tepal some hours after it dropped: folded, twisted and crinkled along its edges."""
    rnd = random.Random(seed)
    length = rnd.uniform(1.9, 2.7)
    me = petal_mesh(name, mat, length, length * rnd.uniform(0.44, 0.60), rnd.uniform(0.34, 0.62), rnd.uniform(0.9, 1.7), 0.05, seed, 44, 26, rnd.uniform(0.2, 0.5))
    twist, side, fold = rnd.uniform(-0.61, 0.61), rnd.uniform(-0.30, 0.30), rnd.uniform(0.21, 0.74) * rnd.choice((-1, 1))
    ph = [rnd.uniform(0, 2 * pi) for _ in range(5)]
    half = length * 0.26
    for v in me.vertices:
        x, y, h = v.co
        t, e = y / length, max(-1.5, min(1.5, x / half))
        rim = min(1.0, abs(e)) ** 3
        h += 0.075 * rim * (sin(9 * t + ph[0]) + 0.6 * sin(17 * t + ph[1] + 2 * e)) + 0.030 * sin(5 * e + 7 * t + ph[2]) * (0.3 + rim)
        lap = max(0.0, e * (1 if fold > 0 else -1) - 0.35)                 # one edge rolls over
        h += abs(fold) * lap * lap * length * 0.39
        if seed in (8, 29):
            h += length * (0.19 if seed == 8 else -0.145) * max(0, t - 0.38) ** 2.0
        x -= (1 if fold > 0 else -1) * 0.22 * lap * lap * half
        a = twist * (t - 0.5) * 1.6
        x, h = x * cos(a) - h * sin(a), x * sin(a) + h * cos(a)
        x += side * length * (t - 0.5) ** 2
        v.co = (x, y, h)
    me.update()
    return me


def resting(me):
    """Turn a petal the way it would come to rest on the table: on a stable face of its hull, touching z=0."""
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(me)
    hull = bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    faces = [g for g in hull["geom"] if isinstance(g, bmesh.types.BMFace)]
    c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    best = None
    for f in faces:
        n = f.normal if f.normal.dot(f.calc_center_median() - c) > 0 else -f.normal
        a, b, d = (v.co for v in f.verts[:3])
        p = c + n * (a - c).dot(n)
        # is the centre of mass above this triangle?
        w = [(q - p).cross(r - p).dot(n) for q, r in ((a, b), (b, d), (d, a))]
        if min(w) >= -1e-9 or max(w) <= 1e-9:
            h = (a - c).dot(n)
            if best is None or h < best[0]:
                best = (h, n.copy())
    bm.free()
    turn = best[1].rotation_difference(Vector((0, 0, -1))).to_matrix().to_4x4()
    me.transform(turn @ Matrix.Translation(-c))
    low = min(v.co.z for v in me.vertices)
    me.transform(Matrix.Translation((0, 0, 0.006 - low)))
    me.update()
    up = sum(p.normal.z * p.area for p in me.polygons)
    return me, bool(up < 0)


def build_magnolia(M):
    for k, (ln, wd, cup, curl) in enumerate([(2.05, 1.16, 0.46, 0.80), (1.85, 1.30, 0.40, 0.62), (2.20, 1.02, 0.52, 1.00), (1.55, 0.96, 0.44, 0.72)]):
        c = collection(f"Petal_{k}")
        o = new_object(f"Magnolia petal {k}", petal_mesh(f"Magnolia petal {k}", M["petal"], ln, wd, cup, curl, seed=11 + k), c)
        s = o.modifiers.new("Smooth", "SUBSURF")
        s.levels, s.render_levels = 0, 1
        # turn about the middle of the petal, not its claw
        c.instance_offset = (0, ln * 0.46, 0.10)
    for k, seed in enumerate((3, 8, 14, 21, 29, 34)):
        rest, face = resting(fallen_petal(f"Fallen petal {k}", M["petal"], seed))
        c = collection(f"Fallen_{k}")
        o = new_object(f"Fallen petal {k}", rest, c)
        o["pink side up"] = face
        d = o.modifiers.new("Petal thickness", "SOLIDIFY")
        d.thickness, d.offset = 0.012, 0
        w = o.modifiers.new("Smooth", "SUBSURF")
        w.levels, w.render_levels = 0, 1
    new_object("Magnolia blossom", blossom_mesh("Magnolia blossom", M, 1.0, seed=4), collection("Blossom"))
    new_object("Magnolia twig", twig_mesh("Magnolia twig", M, seed=8), collection("Magnolia_twig"))


# ---------------------------------------------------------------- brush
def build_brush(M):
    """Oval builder-gel brush. The bristle tip is the origin and the handle runs up +Z."""
    c = collection("Brush")

    def oval(name, rows, mat, seg=64, groove=0.0):
        verts, faces = [], []
        for i, (zz, rx, ry) in enumerate(rows):
            for k in range(seg):
                a = 2 * pi * k / seg
                g = 1 + groove * (sin(k * 2.399 * 3) + 0.6 * sin(k * 5.1)) * min(1, i / 3)
                verts.append((rx * g * cos(a), ry * g * sin(a), zz))
                if i:
                    j = (k + 1) % seg
                    q = i * seg
                    faces.append((q - seg + k, q - seg + j, q + j, q + k))
        faces.append(tuple(reversed(range(seg))))
        faces.append(tuple((len(rows) - 1) * seg + k for k in range(seg)))
        return new_object(name, new_mesh(name, verts, faces, mat), c)

    # a solid core stops light leaking through, and hundreds of separate hairs make the outline
    rows = []
    for run in (0.03, 0.06, 0.10, 0.15, 0.20, 0.28, 0.36, 0.44, 0.52, 0.60):
        w, d = bristles.outline(run)
        rows.append((run, 0.86 * float(w), 0.80 * float(d)))
    oval("Bristle core", rows, M["bristle"], 64)
    co, faces = bristles.hairs()
    new_object("Bristles", new_mesh("Bristles", [tuple(v) for v in co], faces, M["bristle"]), c)
    oval("Ferrule", [(0.500, 0.170, 0.074), (0.500, 0.183, 0.086), (0.508, 0.188, 0.091), (0.62, 0.188, 0.094), (0.90, 0.176, 0.112), (1.20, 0.158, 0.140), (1.40, 0.150, 0.150), (1.425, 0.158, 0.158), (1.45, 0.150, 0.150), (1.49, 0.150, 0.150), (1.515, 0.158, 0.158), (1.54, 0.150, 0.150), (1.72, 0.150, 0.150), (1.735, 0.146, 0.146), (1.735, 0.12, 0.12)], M["ferrule"])
    oval("Handle", [(1.70, 0.140, 0.140), (1.80, 0.150, 0.150), (2.2, 0.172, 0.172), (2.9, 0.168, 0.168), (4.2, 0.128, 0.128), (6.4, 0.085, 0.085), (7.4, 0.060, 0.060), (7.48, 0.03, 0.03)], M["lacquer"])
    # shot 4 bends the hair, so it needs handle and hair apart, plus the gel a working brush carries
    stiff, soft, load = collection("Brush_handle"), collection("Brush_hair"), collection("Brush_load")
    for o in c.objects:
        (soft if o.name.startswith("Bristle") else stiff).objects.link(o)
    co, faces = bristles.film()
    new_object("Gel on the bristles", new_mesh("Gel on the bristles", [tuple(v) for v in co], faces, M["nail"]), load)


# ---------------------------------------------------------------- set and light
def build_set(M):
    c = collection("ZEN_sweep")
    prof = [(-70, 0), (15, 0)] + [(15 + 9 * sin(t * pi / 48), 9 - 9 * cos(t * pi / 48)) for t in range(1, 25)] + [(24, 60)]
    verts = [(x, y, zz) for y, zz in prof for x in (-90, 90)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
    me = new_mesh("Paper sweep", verts, faces, M["paper"])
    run, lengths = 0.0, []
    for i, q in enumerate(prof):
        run = run + sqrt((q[0] - prof[i - 1][0]) ** 2 + (q[1] - prof[i - 1][1]) ** 2) if i else prof[0][0]
        lengths.append(run)
    layer = me.uv_layers.new(name="Paper")
    for l in me.loops:
        layer.data[l.index].uv = (verts[l.vertex_index][0], lengths[l.vertex_index // 2])
    new_object("Paper sweep", me, c)

    c = collection("ZEN_light")
    sun_dir = Vector((-0.62, -0.42, 0.72)).normalized()
    sun = bpy.data.lights.new("01 / morning sun", "SUN")
    sun.energy, sun.angle, sun.color = 2.75, radians(1.5), (1.0, 0.962, 0.925)
    o = new_object("01 / morning sun", sun, c, loc=sun_dir * 12)
    o.rotation_euler = sun_dir.to_track_quat("Z", "Y").to_euler()

    # 02: a paper-window softbox. Its panes are the highlight you see in the gel, lids and nails.
    em = bpy.data.materials.new("Window light")
    em.use_nodes = True
    nt = em.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (1.0, 0.95, 0.91, 1)
    e.inputs[1].default_value = 10.5
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (220, 0)
    nt.links.new(e.outputs[0], out.inputs[0])
    verts, faces = [], []
    cols, rows, w, h, bar = 3, 2, 1.05, 1.20, 0.13
    for i in range(cols):
        for j in range(rows):
            x0, y0 = (i - cols / 2) * w + bar / 2, (j - rows / 2) * h + bar / 2
            n = len(verts)
            verts += [(x0, y0, 0), (x0 + w - bar, y0, 0), (x0 + w - bar, y0 + h - bar, 0), (x0, y0 + h - bar, 0)]
            faces.append((n, n + 3, n + 2, n + 1))  # faces look down -Z
    win = new_object("02 / paper window", new_mesh("Paper window", verts, faces, em, False), c, loc=(1.6, 6.4, 6.6))
    win.rotation_euler = (Vector((0, 0, 1.0)) - win.location).to_track_quat("-Z", "Y").to_euler()
    win.visible_camera = False

    def area(name, loc, power, sx, sy, color):
        l = bpy.data.lights.new(name, "AREA")
        l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", sx, sy, power, color
        ob = new_object(name, l, c, loc=loc)
        ob.rotation_euler = (Vector((0, 0, 0.9)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    area("03 / cool edge", (6.2, 1.6, 3.4), 210, 0.7, 5.0, (0.90, 0.94, 1.0))
    area("04 / soft fill", (-5.5, -6.5, 5.0), 110, 5.0, 4.0, (1.0, 0.97, 0.95))

    # the signature: magnolia branches between the sun and the set, breathing slightly.
    # Each is named by where its shadow falls. Nearer branches draw sharper petals than far ones.
    sprays = [
        twig_mesh("Shadow spray 1", {**M, "petal": M["shade petal"], "stamen": M["shade petal"]}, seed=8, length=10.0, flowers=6, spread=1.25, bloom=1.75, slim=0.72, opens=(0.30, 0.80, 0.95, 1.10)),
        twig_mesh("Shadow spray 2", {**M, "petal": M["shade petal"], "stamen": M["shade petal"]}, seed=23, length=8.0, flowers=5, spread=1.3, bloom=1.60, slim=0.70, opens=(0.25, 0.70, 0.90, 1.15)),
    ]

    def branch(target, k, ground, dist, spin, s, which):
        ob = new_object(f"Branch shadow {k + 1}", sprays[which], target, loc=Vector((*ground, 0)) + sun_dir * dist)
        ob.rotation_mode = "XYZ"
        # lie flat to the sun, first bough pointing `spin` degrees from the set's +X
        across = Vector((cos(radians(spin)), sin(radians(spin)), 0))
        x = (across - sun_dir * across.dot(sun_dir)).normalized()
        e3 = Matrix((x, sun_dir.cross(x), sun_dir)).transposed().to_euler()
        ob.rotation_euler, ob.scale = e3, (s, s, s)
        ob.visible_camera = ob.visible_glossy = ob.visible_transmission = ob.visible_diffuse = False
        fc = ob.driver_add("rotation_euler", 2)
        fc.driver.type = "SCRIPTED"
        fc.driver.expression = f"{e3.z:.5f}+0.018*sin(frame*0.052+{k * 1.9:.1f})"

    branch(c, 0, (-11.5, 6.8), 9.0, -14, 0.92, 0)
    branch(c, 1, (12.5, -6.5), 6.0, 163, 0.90, 1)
    branch(c, 2, (16.6, 7.4), 11.0, 190, 0.95, 0)

    # The same rig for the wide sets (shots 5 and 6), where the cool edge light would stand among the jars.
    # It moves far out and grows by the same factor, so every jar gets what a single jar in the middle gets.
    wide, far, middle = collection("ZEN_light_wide"), 20, Vector((0, 0, 1.2))
    for ob in list(c.objects):
        if not ob.name.startswith("03"):
            wide.objects.link(ob)
            continue
        l = ob.data.copy()
        l.name = f"{ob.name}, wide set"
        l.size, l.size_y, l.energy = l.size * far, l.size_y * far, l.energy * far**2
        new_object(l.name, l, wide, loc=middle + (ob.location - middle) * far, rot=ob.rotation_euler)

    # The rows and swatches need different framing. Keep the original light
    # direction and shift only the shadow casters on the swatch set.
    rows = collection("ZEN_light_rows")
    for ob in list(wide.objects):
        if ob.name != "Branch shadow 3":
            rows.objects.link(ob)
        if ob.name.startswith("Branch shadow"):
            wide.objects.unlink(ob)
    branch(wide, 0, (-13.6, 7.9), 9.4, -12, 0.85, 0)
    branch(wide, 1, (13.85, -6.90), 6.5, 158, 0.88, 1)
    branch(wide, 2, (19.15, 9.35), 11.5, 192, 0.87, 0)   # clear of the Wisteria drop
    branch(wide, 3, (-11.9, 2.8), 6.0, 6, 0.86, 1)
    branch(rows, 3, (-10.4, 2.1), 5.5, 0, 1.00, 1)

    # Small reflection-only sections of the paper window. The broad fill
    # and sun haven't moved. Direction is chosen from each jar's mirror ray
    # during its hero framing. Neither card lights nor shadows the labels.
    def glass_card(name, centre, width, height, turn, power, panes=True):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        tree = m.node_tree
        tree.nodes.clear()
        emit = tree.nodes.new("ShaderNodeEmission")
        emit.inputs[0].default_value = (1, 0.969, 0.949, 1)
        emit.inputs[1].default_value = power
        surface = tree.nodes.new("ShaderNodeOutputMaterial")
        tree.links.new(emit.outputs[0], surface.inputs[0])
        m.cycles.emission_sampling = 'NONE'
        vs, fs = [], []
        nx, ny = (3, 2) if panes else (1, 1)
        for i in range(nx):
            for j in range(ny):
                ix = len(vs)
                for u, v in ((.04,.055), (.04,.945), (.96,.945), (.96,.055)):
                    vs.append((width * ((i+u)/nx-0.5), height * ((j+v)/ny-0.5), 0))
                fs.append((ix, ix+1, ix+2, ix+3))
        ob = new_object(name, new_mesh(name, vs, fs, m, False), rows, loc=centre, rot=(0, 0, radians(turn)))
        ob.visible_camera = ob.visible_transmission = ob.visible_shadow = False
        ob.visible_diffuse = ob.visible_volume_scatter = False

    glass_card("Water Drop / window", (10.94, 5.06, 10.0), 1.44, 0.83, -19, 22.0)
    glass_card("Water Drop / edge", (12.73, 3.86, 10.0), 0.24, 2.47, 25, 18.0, False)
    glass_card("Yoshino / match", (8.40, 7.36, 5.0), 0.61, 0.34, -11, 11.0)
    glass_card("Yoshino / strip", (9.43, 6.33, 5.0), 0.72, 0.09, -23, 9.0, False)

    w = bpy.data.worlds.new("ZEN_world")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*linear((255, 248, 245)), 1)
    bg.inputs[1].default_value = 0.38
    bpy.context.scene.world = w


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    z.apply_style(bpy.context.scene)
    M = {
        "lacquer": material("Black lacquer", (0.0035, 0.003, 0.004), 0.20, coat=0.12, coat_rough=0.04, Specular_IOR_Level=0.32),
        "satin": material("Satin black lid", (0.005, 0.0045, 0.0055), 0.34, Specular_IOR_Level=0.27),
        "copper": material("Copper foil", linear((196, 158, 134)), 0.22, metal=1.0),
        "ferrule": material("Rose gold ferrule", linear((236, 190, 166)), 0.27, metal=1.0),
        "bristle": material("Bristle", (0.045, 0.022, 0.015), 0.30, coat=0.35, coat_rough=0.12),
        "bark": material("Magnolia bark", linear((92, 58, 48)), 0.72),
        "stamen": material("Magnolia stamen", linear((222, 190, 120)), 0.6),
        "petal": petal_material(),
        "shade petal": shade_petal(),
        "paper": paper_material(),
        "wrap": printed("Printed wrap", "side_label.png", 0.30),
    }
    for n in z.SHADES:
        M[n] = gel(n)
        M[f"lid{n}"] = printed(f"Lid art {n:02}", f"lid_{n:02}.png", 0.34)
    M["jelly"] = jelly(z.HERO)
    for n in z.SHADES:
        M[f"nail{n}"] = nail_gel(n)
    M["nail"] = M[f"nail{z.HERO}"]
    M["bark"].use_fake_user = True
    M["bare"] = bare_nail()
    M["bare"].use_fake_user = True
    M["bubble"] = bubble_material()
    M["jelly"].use_fake_user = M["bubble"].use_fake_user = True
    build_jar(M)
    build_magnolia(M)
    build_brush(M)
    build_set(M)
    # the middle nail is its own collection: shot 4 coats that one live
    hand.build_hand(collection("Hand"), M["nail"], apart={"middle": collection("Hand_middle_nail")})
    for me in [m for m in bpy.data.meshes if m.name.startswith("tmp")]:
        bpy.data.meshes.remove(me)
    bpy.context.scene["Note"] = "Shared ZEN library. Collections overlap on purpose: open a shot to see them assembled."
    bpy.context.scene.name = "ZEN_library"
    return M


if __name__ == "__main__":
    build()
    z.LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(z.LIBRARY), compress=True, relative_remap=True)
    print("LIBRARY SAVED", z.LIBRARY.stat().st_size // 1024, "KB", len(bpy.data.collections), "collections")
