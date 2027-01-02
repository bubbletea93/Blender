"""Build assets/products/dip_powder.blend: the four jars with their powder, and the floating set that lights them.

    blender -b --python scripts/dip_powder/build_library.py
"""

import os
import sys
from math import cos, pi, radians, sin

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backdrop
import dip_style as d
import jars
import preview


# ---------------------------------------------------------------- the floating set: no floor, no wall, only light
def world():
    """Soft light all round: pale above, deeper below, so metal always has something to reflect."""
    w = bpy.data.worlds.new("Soft light")
    w.use_nodes = True
    nt = w.node_tree
    co, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp
    e.interpolation = "B_SPLINE"
    stops = [(0.0, (0.30, 0.20, 0.20)), (0.46, (0.22, 0.14, 0.145)), (0.60, (0.55, 0.42, 0.415)), (1.0, (1.0, 0.93, 0.92))]
    e.elements[0].position, e.elements[0].color = stops[0][0], (*stops[0][1], 1)
    e.elements[1].position, e.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, col in stops[1:-1]:
        e.elements.new(p).color = (*col, 1)
    half = nt.nodes.new("ShaderNodeMapRange")
    half.inputs["From Min"].default_value = -1
    nt.links.new(co.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], half.inputs["Value"])
    nt.links.new(half.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    nt.nodes["Background"].inputs[1].default_value = 0.75
    return w


def softbox(c, name, loc, at, size, power, color=(1, 1, 1), feather=0.35, roll=0.0):
    """A diffused panel that fades toward its edges, the way a real softbox reads in glass and chrome."""
    L = bpy.data.lights.new(name, "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", size[0], size[1], power, color
    d.feathered(L, feather)
    o = d.new_object(name, L, c, None, loc, d.aim(loc, at, roll))
    o.visible_camera = False
    return o


def floating():
    """Lights and neutral panels for jars that hang in mid-air, plus the mesh gradient and the lettering's material.

    The big lamps light the powder but stay out of every reflection. What the jars mirror is chosen on its own: the
    neutral panels, and a soft streak near each edge of the glass, clear of the label.
    """
    c, fill, streaks, cards = (jars.collection(n) for n in ("FLOAT_lights", "FLOAT_fill", "FLOAT_streaks", "FLOAT_cards"))
    one, middle = (1.0, 0.985, 0.975), (0, 0, 0.9)
    for name, at, to, size, power, color, feather in (
        ("Float key left", (-8.2, -5.6, 4.6), middle, (5.0, 9.0), 1420, (1.0, 0.975, 0.955), 0.35),
        ("Float strip right", (8.0, -3.4, 4.2), middle, (1.8, 8.6), 720, (1.0, 0.97, 0.965), 0.45),
        ("Float overhead", (0.0, 2.5, 10.5), (0, 0.3, 0), (9.0, 5.0), 640, (1.0, 0.97, 0.965), 0.6),
        ("Float front fill", (1.5, -10.5, 9.5), (0, 0, 0.8), (8.0, 4.0), 1430, (1.0, 0.975, 0.97), 0.6),
    ):
        softbox(fill if "fill" in name else c, name, at, to, size, power, color, feather)
    for name, at, to, size, power, color in (("Float under fill", (0, -5.5, -7.5), (0, 0, 0.6), (8.0, 5.0), 300, (1, 1, 1)), ("Float rim", (7.0, 8.5, 7.5), (0, 0, 1.0), (3.0, 7.0), 520, (1.0, 0.985, 0.97))):
        L = bpy.data.lights.new(name, "AREA")
        L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", *size, power, color
        d.new_object(name, L, fill if "fill" in name else c, None, at, d.aim(at, to)).visible_camera = False
    for o in (*c.objects, *fill.objects):                   # a lamp seen through clear plastic is a white patch
        o.visible_glossy = o.visible_transmission = False
    for name, az, wide, power in (("Float edge streak left", -106, 1.1, 250), ("Float edge streak right", 118, 0.7, 170)):
        at = (8 * sin(radians(az)), -8 * cos(radians(az)), 1.4)
        o = softbox(streaks, name, at, middle, (wide, 9.0), power, one, (0.5, 0.35))
        o.visible_diffuse = False
    dark = d.material("Dark card", (0.017, 0.017, 0.019), 0.9)      # the dark lines that draw the edges of chrome and gold; only reflections see them
    for name, x, w in (("Card left", -8.6, 1.3), ("Card right", 8.8, 1.5)):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, 9), (-w / 2, 0, 9)], [], [(0, 1, 2, 3)])
        me.materials.append(dark)
        o = d.new_object(name, me, cards, None, (x, 1.2, 0), (0, 0, pi / 2))
        o.visible_camera = o.visible_shadow = o.visible_diffuse = False
    closed_flats(jars.collection("FLOAT_flats"))
    for name in ("Mesh gradient", backdrop.ALL_ROUND):
        backdrop.group(name).use_fake_user = True
    white = bpy.data.materials.new("Shade name")            # the lettering: pure white, seen by the lens only, faded by the object's own alpha
    white.use_nodes = True
    white.cycles.emission_sampling = "NONE"
    nt = white.node_tree
    nt.nodes.clear()
    w = backdrop.Wire(nt)
    info, clear, em, mix, out = w.new("ObjectInfo"), w.new("BsdfTransparent"), w.new("Emission"), w.new("MixShader"), w.new("OutputMaterial")
    em.inputs["Strength"].default_value = 2.2                 # just reaches white; any brighter and the soft edges fatten the letters
    for a, b in ((info.outputs["Alpha"], mix.inputs[0]), (clear.outputs[0], mix.inputs[1]), (em.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    white.surface_render_method = "DITHERED"                # Blended would blur the name like the far background in Material Preview
    white.use_fake_user = True


def closed_flats(c):
    """Neutral light and dark flags all the way round the jar, the way metal packaging is photographed.

    A gold or silver cap in front of a coloured gradient mirrors that colour and turns to rose or green metal. These
    give it neutral light and soft dark flags to mirror, as in the brands' own photos. Only reflections see them.
    """
    step = lambda x, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - lo) / (hi - lo), 0, 1))
    az, el, R = np.linspace(-180, 180, 240, endpoint=False), np.linspace(-90, 90, 91), 13.4
    front = np.full(len(az), 0.86)
    for mid, half, soft, deep in ((-60, 7, 15, 0.90), (30, 3, 13, 0.80), (98, 11, 17, 0.88)):
        front *= 1 - deep * (1 - step(np.abs(az - mid), half, half + soft))
    back = step(np.abs(az), 118, 150)
    verts, tone = [], []
    for e in el:
        z = R * sin(radians(e))
        verts += [(R * cos(radians(e)) * sin(radians(a)), -R * cos(radians(e)) * cos(radians(a)), z) for a in az]
        behind = 0.05 + 0.62 * step(z, 0.6, 8.5) - 0.12 * step(z, 8.5, 13.4)
        tone += list((front * (1 - back) + behind * back) * (1 - 0.72 * step(-z, 1.5, 9.0)))      # darker underneath: open space, not a table
    n = len(az)
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(el) - 1) for i in range(n)]
    me = bpy.data.meshes.new("Neutral flats")
    me.from_pydata(verts, [], faces)
    me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", tone)
    me.materials.append(flats_material())
    o = d.new_object("Neutral flats", me, c, None, (0, 0, 0.9))
    o.visible_camera = o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
    o["amount"] = 0.9


def flats_material():
    m = bpy.data.materials.new("Neutral flats")
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    out, mix, clear, em, t, amount, tint = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeAttribute", "ShaderNodeAttribute", "ShaderNodeVectorMath"))
    t.attribute_name = "tone"
    amount.attribute_type, amount.attribute_name = "OBJECT", "amount"      # how strongly they show, a property of the object
    tint.operation, tint.inputs[0].default_value = "SCALE", (1.0, 0.955, 0.935)
    nt.links.new(t.outputs["Fac"], tint.inputs["Scale"])
    nt.links.new(tint.outputs[0], em.inputs["Color"])
    nt.links.new(amount.outputs["Fac"], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def glows(base):
    """One soft light per shade: the shared one, leaning a little toward the colour behind the jar."""
    lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    for brand, rgb in d.GLOW.items():
        w = base.copy()
        w.name, w.use_fake_user = f"FLOAT_world_{brand}", True
        light = d.linear(rgb)
        for e in next(n for n in w.node_tree.nodes if n.type == "VALTORGB").color_ramp.elements:
            c = [(v / lum(light)) ** 0.35 for v in light]
            k = lum(e.color[:3]) / lum(c)
            e.color = (*[v * k for v in c], 1)
        preview.world(w.node_tree)
    bpy.data.worlds.remove(base)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    d.apply_style(sc)
    sc.name = "DIP_library"
    m = jars.build()
    floating()
    glows(world())
    sc.world = bpy.data.worlds["FLOAT_world_MNS"]
    preview.materials()
    for q in m.values():
        q.use_fake_user = True
    d.LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(d.LIBRARY), compress=True, relative_remap=True)
    print("LIBRARY SAVED", d.LIBRARY.stat().st_size // 1024, "KB", [c.name for c in bpy.data.collections], flush=True)


if __name__ == "__main__":
    main()
