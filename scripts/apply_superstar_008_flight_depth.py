"""Depth read for the ribbons of scenes/superstar_008_astro_boy_abstract_flight.blend.

Danh (2026-12-02): nothing should fade into the scene as Astro Boy flies through, and with every
ribbon in the same collage palette it was hard to read the depth of the scene. Two changes to the
ribbon / trail / pigment materials (the PREFIXES below, the same set the collage palette recolours):

  * No fade-in. The marbled currents and horizons were transparent beyond 25 m from the camera and
    faded in between 25 and 12 m (a Camera Data View Distance -> Map Range -> Transparent mix), so
    they materialised as the camera closed in. The Map Range now outputs 1 at every distance: they
    are there from the start. (The painted "Pigment edge" alpha that softens their borders stays.)
  * Aerial perspective. Every colour that feeds an emission (Emission Color, Principled Base /
    Emission Color) is mixed toward HAZE, a deep night-sky indigo, by the camera distance: none at
    NEAR metres, up to HAZE_MAX at FAR (smootherstep). Near ribbons keep the full collage colours,
    far ones go cool and dim but never disappear, so the layers separate in depth.

Inserted nodes are named "Depth haze | ..."; --remove takes them out and restores the original
links, values and Map Range. Re-running replaces it. Apply it after the collage palette
(scripts/apply_superstar_008_collage_palette.py): to re-run the palette, --remove this first, because
the haze moves the constant emission colours the palette recolours into its mix nodes.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/apply_superstar_008_flight_depth.py -- [--remove] [--save]
or main([...]) from the open file.
"""

import json
import sys

import bpy

PREFIXES = ("Ink |", "Marbled current", "Marbled horizon", "Fine trail", "Passage |", "Suspended pigment |")
TAG = "Depth haze | "
STORE = "Depth haze originals"
NEAR, FAR = 7.0, 42.0            # metres from the camera (most of the frame-filling ribbons are 10-40 m out)
HAZE_MAX = 0.8
HAZE = (0.030, 0.035, 0.140)     # linear: a cool night indigo (#30346A), lifted above the sky so far layers stay legible
TARGETS = {"ShaderNodeEmission": ("Color",), "ShaderNodeBsdfPrincipled": ("Base Color", "Emission Color")}


def remove():
    n = 0
    for m in bpy.data.materials:
        if STORE not in m or not m.node_tree:
            continue
        nt = m.node_tree
        store = json.loads(m[STORE])
        for rec in store["sockets"]:
            node = nt.nodes.get(rec["node"])
            if node is None:
                continue
            sock = node.inputs[rec["input"]]
            src = nt.nodes.get(rec["from_node"]) if rec["from_node"] else None
            for l in list(sock.links):
                nt.links.remove(l)
            if src is not None:
                nt.links.new(src.outputs[rec["from_socket"]], sock)
            n += 1
        for rec in store["map_ranges"]:
            node = nt.nodes.get(rec["node"])
            if node is not None:
                node.inputs[4].default_value = rec["to_max"]
        for node in [x for x in nt.nodes if x.name.startswith(TAG)]:
            nt.nodes.remove(node)
        del m[STORE]
    return n


def apply():
    remove()
    mats, sockets, fades = 0, 0, 0
    for m in bpy.data.materials:
        if not m.name.startswith(PREFIXES) or not m.node_tree:
            continue
        nt = m.node_tree
        store = {"sockets": [], "map_ranges": []}

        # 1. the distance fade-in: View Distance -> Map Range feeding a mix with a Transparent BSDF
        for node in nt.nodes:
            if node.bl_idname == "ShaderNodeMapRange" and node.inputs[0].is_linked \
                    and node.inputs[0].links[0].from_node.bl_idname == "ShaderNodeCameraData":
                store["map_ranges"].append({"node": node.name, "to_max": node.inputs[4].default_value})
                node.inputs[4].default_value = node.inputs[3].default_value     # constant: no fade
                fades += 1

        # 2. aerial perspective
        targets = [(node, name) for node in list(nt.nodes) for name in TARGETS.get(node.bl_idname, ())
                   if name in node.inputs]
        if not targets:
            continue
        x0 = min(n.location.x for n, _ in targets) - 260
        y0 = max(n.location.y for n, _ in targets) + 320
        cam = nt.nodes.new("ShaderNodeCameraData"); cam.name = TAG + "camera"; cam.location = (x0 - 400, y0)
        rng = nt.nodes.new("ShaderNodeMapRange"); rng.name = TAG + "distance"; rng.location = (x0 - 200, y0)
        rng.interpolation_type = "SMOOTHERSTEP"; rng.clamp = True
        rng.inputs[1].default_value, rng.inputs[2].default_value = NEAR, FAR
        rng.inputs[3].default_value, rng.inputs[4].default_value = 0.0, HAZE_MAX
        nt.links.new(cam.outputs["View Distance"], rng.inputs[0])
        for k, (node, name) in enumerate(targets):
            sock = node.inputs[name]
            if name == "Emission Color" and node.bl_idname == "ShaderNodeBsdfPrincipled" \
                    and node.inputs["Emission Strength"].default_value == 0 and not sock.is_linked:
                continue
            link = sock.links[0] if sock.is_linked else None
            store["sockets"].append({"node": node.name, "input": list(node.inputs).index(sock),
                                     "from_node": link.from_node.name if link else None,
                                     "from_socket": list(link.from_node.outputs).index(link.from_socket) if link else 0})
            mix = nt.nodes.new("ShaderNodeMix"); mix.name = f"{TAG}{node.name} {name}"
            mix.data_type = "RGBA"; mix.blend_type = "MIX"; mix.clamp_result = True
            mix.location = (node.location.x - 220, node.location.y - 160 * k)
            nt.links.new(rng.outputs[0], mix.inputs["Factor"])
            if link:
                nt.links.new(link.from_socket, mix.inputs[6])
            else:
                mix.inputs[6].default_value = sock.default_value
            mix.inputs[7].default_value = (*HAZE, 1.0)
            nt.links.new(mix.outputs[2], sock)
            sockets += 1
        m[STORE] = json.dumps(store)
        mats += 1
    return {"materials": mats, "hazed_colours": sockets, "fades_removed": fades}


def main(argv):
    result = {"restored": remove()} if "--remove" in argv else apply()
    print("FLIGHT DEPTH", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
