"""What Blender's Material Preview shows when somebody opens a file. Renders and Rendered view are not touched.

Material Preview can't look through thick plastic or show panels that only reflections see, and it lights matte
colours too brightly. So those materials and the world get a second output that only Material Preview uses.
"""

from math import radians

import bpy

from backdrop import Wire

DIM = {"Powder Pyramid": 0.66, "Powder OPI": 0.71, "Powder DND": 0.82, "Powder MNS": 0.60, "Rose satin": 0.61, "Shell glaze": 0.55, "Shell inside": 0.62, "Turquoise stone": 0.70, "Brushed silver": 0.66}


def materials():
    for m in bpy.data.materials:
        nt = m.node_tree
        real = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None) if nt else None
        if not real or any(x.type == "OUTPUT_MATERIAL" and x.target == "EEVEE" for x in nt.nodes):
            continue
        q, name = real.inputs, m.name.split(".")[0]
        clear = q["Transmission Weight"].default_value > 0.5 or q["Transmission Weight"].is_linked
        dim = next((v for k, v in DIM.items() if name.startswith(k)), None)
        if not clear and dim is None:
            continue
        for x in nt.nodes:
            if x.type == "OUTPUT_MATERIAL":
                x.target = "CYCLES"
        new = lambda k: nt.nodes.new("ShaderNode" + k)
        end = new("OutputMaterial")
        end.target = "EEVEE"
        if clear:
            mix, through, shine, rim, half = new("MixShader"), new("BsdfTransparent"), new("BsdfGlossy"), new("LayerWeight"), new("Math")
            m.surface_render_method = "DITHERED"
            through.inputs[0].default_value = (0.97, 0.97, 0.97, 1)
            shine.inputs["Roughness"].default_value, rim.inputs["Blend"].default_value = 0.08, 0.12
            half.operation = "MULTIPLY"
            half.inputs[1].default_value = 0.5
            for a, b in ((rim.outputs["Fresnel"], half.inputs[0]), (half.outputs[0], mix.inputs[0]), (through.outputs[0], mix.inputs[1]), (shine.outputs[0], mix.inputs[2]), (mix.outputs[0], end.inputs["Surface"])):
                nt.links.new(a, b)
            if name == "Lilac glass":                       # mostly body colour here, or the petals would vanish against the wall
                body = new("BsdfPrincipled")
                body.inputs["Base Color"].default_value, body.inputs["Roughness"].default_value = (0.077, 0.056, 0.287, 1), 0.12
                through.inputs[0].default_value = (0.80, 0.77, 1.0, 1)
                half.operation, half.inputs[1].default_value = "ADD", 0.62
                nt.links.new(body.outputs[0], mix.inputs[2])
        else:
            twin, scale = new("BsdfPrincipled"), new("VectorMath")
            scale.operation = "SCALE"
            scale.inputs["Scale"].default_value = dim
            for a, b in zip(q, twin.inputs):
                if a.is_linked:
                    nt.links.new(a.links[0].from_socket, scale.inputs[0] if a.name == "Base Color" else b)
                elif a.name == "Base Color":
                    scale.inputs[0].default_value = a.default_value[:3]
                elif hasattr(a, "default_value"):
                    b.default_value = a.default_value
            nt.links.new(scale.outputs[0], twin.inputs["Base Color"])
            nt.links.new(twin.outputs[0], end.inputs["Surface"])


def world(nt):
    """The same light and dark flats that the lids mirror in a render, painted on the sky."""
    for x in nt.nodes:
        if x.type == "OUTPUT_WORLD":
            x.target = "CYCLES"
    w = Wire(nt)
    co, sep, end, sky = w.new("TexCoord"), w.new("SeparateXYZ"), w.new("OutputWorld"), w.new("Background")
    end.target = "EEVEE"
    nt.links.new(co.outputs["Generated"], sep.inputs[0])
    x, y, z = sep.outputs
    az, tone = w.math("ARCTAN2", x, w.math("MULTIPLY", y, -1.0)), 0.86
    for mid, half, soft, deep in ((-60, 7, 15, 0.90), (30, 3, 13, 0.80), (98, 11, 17, 0.88)):
        near = w.math("ABSOLUTE", w.math("SUBTRACT", az, radians(mid)))
        tone = w.math("MULTIPLY", tone, w.smooth(near, radians(half), radians(half + soft), 1 - deep, 1.0))
    back = w.smooth(w.math("ABSOLUTE", az), radians(118), radians(150))
    behind = w.smooth(z, 0.05, 0.63, 0.05, 0.67)
    total = w.math("ADD", w.math("MULTIPLY", tone, w.math("SUBTRACT", 1.0, back)), w.math("MULTIPLY", behind, back))
    nt.links.new(w.math("MULTIPLY", total, w.smooth(z, -0.67, -0.11, 0.28, 1.0)), sky.inputs["Color"])
    sky.inputs["Strength"].default_value = 0.9
    nt.links.new(sky.outputs[0], end.inputs["Surface"])
