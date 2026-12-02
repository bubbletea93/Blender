"""White background for scenes/superstar_008_astro_boy_abstract_flight.blend.

Danh (2026-12-02): turn the flight onto a white background and recolour what no longer reads on it,
like the moodboard collage, which is drawn on white paper.

  * Background. What the camera sees of the world (its "Is Camera Ray" branch, which held the
    starry sky) is a plain white Background at PAPER, a linear value that the AgX Medium High Contrast
    view renders as #FFFFFF (8.0 measures 255); the viewport shows it too. Every other ray still sees
    the night sky, so Astro Boy and the shirts keep their light and reflections. So the white does not
    set off the fog glow (threshold 1.6), the compositor takes the Environment pass out before the
    Glare and adds it back after it: only the subject glows.
  * Ribbon palette. No grey or black on the white: the collage palette is re-applied in its paper mode
    (scripts/apply_superstar_008_collage_palette.py, PAPER), every band between its colour's deepest
    saturated shade and the collage ink, chroma boosted, cream swapped for yellow.
  * Depth haze. Far ribbons now recede toward a clear sky blue (PAPER_HAZE) instead of the night
    indigo, and only up to PAPER_HAZE_MAX: scripts/apply_superstar_008_flight_depth.py is re-applied
    with those values.
  * The pearl star of "Turn into the star" (Star ink materials) turns ink black (the collage's black,
    #151313, with a charcoal rolled edge) for the most contrast against the white; the white lunar
    disc becomes sky blue.
    Their ramp stops keep their light / dark order.
  * Speckles. The suspended pigment flecks (soft glowing sprites, mostly sub-pixel 50-150 m out, that
    read on the night sky) become small doodle stars, the drifters' assets
    (assets/props/superstar_008_doodle_stars.blend, linked): a Geometry Nodes modifier on each
    "Suspended flecks" cloud puts one star on every fleck, a random one of the seven variants, facing
    the way the fleck faced, spun at random in its own plane, sized SPECKLE_STAR_SCALE x the fleck.

Everything changed is stored ("White background originals" on the scene and materials); --remove
restores it (world, passes, compositor, ramps), and re-applies the night depth haze. Re-running replaces it.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/apply_superstar_008_white_background.py -- [--remove] [--save]
or main([...]) from the open file.
"""

import importlib.util
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = "White background originals"
TAG = "White background | "
SCENES = ("Abstract Flight • Landscape", "Abstract Flight • Portrait")
WORLD = "Night sky | suspended pigment"
PAPER = 8.0
PAPER_HAZE = (0.16, 0.42, 1.0)           # linear: a clear sky blue - far ribbons go cooler, never greyer
PAPER_HAZE_MAX = 0.35                    # gentler than the night haze: on white, more washes the collage out
# material -> ink shades (sRGB) its ramp stops spread over, darkest first
RECOLOUR = {
    "Star ink | Pearl face": ("#0E0C0C", "#151313"),
    "Star ink | Rolled pearl edge": ("#1E1B1B", "#2E2A2A"),
    "Star ink | Violet-grey return": ("#070606", "#0E0C0C"),
    "Lunar opening | powdered pearl": ("#0E2342", "#36A6E6"),
}


SPECKLE_OBJECTS = "Suspended flecks"
SPECKLE_STAR_SCALE = 1.8                # star scale per metre of fleck (sqrt of its area)
SPECKLE_GROUP = TAG + "doodle-star speckles"
DOODLE_LIB = "//../assets/props/superstar_008_doodle_stars.blend"
DOODLE_COLLECTION = "Superstar 008 | Doodle stars"


def _doodle_collection():
    """The doodle-star collection, linked through the library the star drifters already use if any."""
    lib = next((l for l in bpy.data.libraries
                if os.path.basename(bpy.path.abspath(l.filepath)) == os.path.basename(DOODLE_LIB)), None)
    for c in bpy.data.collections:
        if c.name == DOODLE_COLLECTION and c.library is not None and (lib is None or c.library == lib):
            return c
    with bpy.data.libraries.load(lib.filepath if lib else DOODLE_LIB, link=True, relative=True) as (src, dst):
        dst.collections = [DOODLE_COLLECTION]
    return dst.collections[0]


def _speckle_group(stars):
    g = bpy.data.node_groups.get(SPECKLE_GROUP)
    if g:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(SPECKLE_GROUP, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes, g.links
    gin, gout = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    area, normal = N.new("GeometryNodeInputMeshFaceArea"), N.new("GeometryNodeInputNormal")
    cap = N.new("GeometryNodeCaptureAttribute"); cap.domain = "FACE"
    cap.capture_items.new("FLOAT", "Area"); cap.capture_items.new("VECTOR", "Normal")
    L.new(gin.outputs[0], cap.inputs[0]); L.new(area.outputs[0], cap.inputs["Area"]); L.new(normal.outputs[0], cap.inputs["Normal"])
    pts = N.new("GeometryNodeMeshToPoints"); pts.mode = "FACES"
    L.new(cap.outputs[0], pts.inputs["Mesh"])
    info = N.new("GeometryNodeCollectionInfo"); info.transform_space = "ORIGINAL"
    info.inputs["Collection"].default_value = stars
    info.inputs["Separate Children"].default_value = True
    info.inputs["Reset Children"].default_value = True
    pick = N.new("FunctionNodeRandomValue"); pick.data_type = "INT"
    pick.inputs["Min"].default_value, pick.inputs["Max"].default_value = 0, len(stars.objects) - 1
    pick.inputs["Seed"].default_value = 8
    align = N.new("FunctionNodeAlignRotationToVector"); align.axis = "Y"
    L.new(cap.outputs["Normal"], align.inputs["Vector"])
    spin_angle = N.new("FunctionNodeRandomValue"); spin_angle.data_type = "FLOAT"
    spin_angle.inputs["Max"].default_value = 6.2832; spin_angle.inputs["Seed"].default_value = 80
    spin = N.new("FunctionNodeAxisAngleToRotation"); spin.inputs["Axis"].default_value = (0.0, 1.0, 0.0)
    L.new(spin_angle.outputs["Value"], spin.inputs["Angle"])
    rot = N.new("FunctionNodeRotateRotation"); rot.rotation_space = "LOCAL"
    L.new(align.outputs[0], rot.inputs["Rotation"]); L.new(spin.outputs[0], rot.inputs["Rotate By"])
    root = N.new("ShaderNodeMath"); root.operation = "SQRT"
    L.new(cap.outputs["Area"], root.inputs[0])
    size = N.new("ShaderNodeMath"); size.operation = "MULTIPLY"; size.inputs[1].default_value = SPECKLE_STAR_SCALE
    L.new(root.outputs[0], size.inputs[0])
    inst = N.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    L.new(pts.outputs[0], inst.inputs["Points"]); L.new(info.outputs[0], inst.inputs["Instance"])
    L.new(pick.outputs[2] if len(pick.outputs) > 2 else pick.outputs["Value"], inst.inputs["Instance Index"])
    L.new(rot.outputs[0], inst.inputs["Rotation"]); L.new(size.outputs[0], inst.inputs["Scale"])
    L.new(inst.outputs[0], gout.inputs[0])
    for k, n in enumerate(N):
        n.location = (k * 180, 0)
    return g


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _lin(h):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(h[k:k + 2], 16) / 255) for k in (1, 3, 5))


def _lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ramps(m):
    return [n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeValToRGB"]


def _env_socket(rl):
    return next(o for o in rl.outputs if o.name in ("Env", "Environment"))


def remove():
    n = 0
    w = bpy.data.worlds.get(WORLD)
    if w and STORE in w:
        store = json.loads(w[STORE])
        nt = w.node_tree
        mix = nt.nodes[store["mix"]]
        src = nt.nodes.get(store["camera_from"])
        for node in [x for x in nt.nodes if x.name.startswith(TAG)]:
            nt.nodes.remove(node)
        if src:
            nt.links.new(src.outputs[0], mix.inputs[2])
        del w[STORE]
        n += 1
    for name in SCENES:
        s = bpy.data.scenes.get(name)
        if s is None or STORE not in s:
            continue
        store = json.loads(s[STORE])
        s.render.film_transparent = store["film_transparent"]
        if "env_pass" in store:
            for vl, on in zip(s.view_layers, store["env_pass"]):
                vl.use_pass_environment = on
        ct = s.compositing_node_group
        glare = next(x for x in ct.nodes if x.bl_idname == "CompositorNodeGlare")
        rl = next(x for x in ct.nodes if x.bl_idname == "CompositorNodeRLayers")
        dst = []                                     # by name: removing nodes invalidates socket refs
        for node in [x for x in ct.nodes if x.name.startswith(TAG)]:
            dst += [(l.to_node.name, l.to_socket.identifier) for out in node.outputs for l in out.links
                    if not l.to_node.name.startswith(TAG) and l.to_node != glare]
        glare_name = glare.name
        for node in [x for x in ct.nodes if x.name.startswith(TAG)]:
            ct.nodes.remove(node)
        glare = ct.nodes[glare_name]
        ct.links.new(rl.outputs["Image"], glare.inputs["Image"])
        for node_name, ident in dst:
            to = ct.nodes[node_name]
            ct.links.new(glare.outputs[0], next(i for i in to.inputs if i.identifier == ident))
        del s[STORE]
        n += 1
    for m in bpy.data.materials:
        if STORE not in m:
            continue
        store = json.loads(m[STORE])
        for ramp in _ramps(m):
            for e, c in zip(ramp.color_ramp.elements, store.get(ramp.name, [])):
                e.color = c
            positions = store.get("positions", {}).get(ramp.name)
            if positions:
                for e, pos in zip(ramp.color_ramp.elements, positions):
                    e.position = pos
        del m[STORE]
        n += 1
    for o in bpy.data.objects:
        for mod in [m for m in o.modifiers if m.name == SPECKLE_GROUP]:
            o.modifiers.remove(mod)
            n += 1
    g = bpy.data.node_groups.get(SPECKLE_GROUP)
    if g:
        bpy.data.node_groups.remove(g)
    for me in bpy.data.meshes:
        if STORE in me:
            k = me[STORE]
            del me[STORE]
            for o in bpy.data.objects:
                if o.data == me and o.name.startswith(SPECKLE_OBJECTS):
                    for poly in me.polygons:
                        c = poly.center.copy()
                        for vi in poly.vertices:
                            me.vertices[vi].co = c + (me.vertices[vi].co - c) / k
                    me.update()
                    n += 1
                    break
    return n


def apply():
    remove()
    # the camera sees white; every other ray still sees the night sky
    w = bpy.data.worlds[WORLD]
    nt = w.node_tree
    mix = next(x for x in nt.nodes if x.bl_idname == "ShaderNodeMixShader" and x.inputs[0].is_linked
               and x.inputs[0].links[0].from_socket.name == "Is Camera Ray")
    w[STORE] = json.dumps({"mix": mix.name, "camera_from": mix.inputs[2].links[0].from_node.name})
    paper = nt.nodes.new("ShaderNodeBackground")
    paper.name = paper.label = TAG + "paper"
    paper.location = (mix.location.x - 220, mix.location.y - 260)
    paper.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    paper.inputs["Strength"].default_value = PAPER
    nt.links.new(paper.outputs[0], mix.inputs[2])

    for name in SCENES:
        s = bpy.data.scenes[name]
        s[STORE] = json.dumps({"film_transparent": s.render.film_transparent,
                               "env_pass": [vl.use_pass_environment for vl in s.view_layers]})
        s.render.film_transparent = False
        for vl in s.view_layers:
            vl.use_pass_environment = True
        ct = s.compositing_node_group
        rl = next(x for x in ct.nodes if x.bl_idname == "CompositorNodeRLayers")
        glare = next(x for x in ct.nodes if x.bl_idname == "CompositorNodeGlare")
        dst = [l.to_socket for l in glare.outputs[0].links]
        env = _env_socket(rl)
        sub = ct.nodes.new("ShaderNodeMix"); sub.name = sub.label = TAG + "without background"
        sub.data_type = "RGBA"; sub.blend_type = "SUBTRACT"; sub.inputs["Factor"].default_value = 1.0
        sub.location = (glare.location.x - 220, glare.location.y - 200)
        ct.links.new(rl.outputs["Image"], sub.inputs[6]); ct.links.new(env, sub.inputs[7])
        ct.links.new(sub.outputs[2], glare.inputs["Image"])
        add = ct.nodes.new("ShaderNodeMix"); add.name = add.label = TAG + "background back"
        add.data_type = "RGBA"; add.blend_type = "ADD"; add.inputs["Factor"].default_value = 1.0
        add.location = (glare.location.x + 220, glare.location.y - 200)
        ct.links.new(glare.outputs[0], add.inputs[6]); ct.links.new(env, add.inputs[7])
        for d in dst:
            ct.links.new(add.outputs[2], d)
    recoloured = []
    for name, (dark, light) in RECOLOUR.items():
        m = bpy.data.materials.get(name)
        if m is None:
            continue
        m[STORE] = json.dumps({r.name: [list(e.color) for e in r.color_ramp.elements] for r in _ramps(m)})
        lo, hi = _lin(dark), _lin(light)
        for r in _ramps(m):
            lums = [_lum(e.color) for e in r.color_ramp.elements]
            a, b = min(lums), max(lums)
            for e, L in zip(r.color_ramp.elements, lums):
                t = 1.0 if b - a < 1e-6 else (L - a) / (b - a)
                e.color = (*(x + (y - x) * t for x, y in zip(lo, hi)), e.color[3])
        recoloured.append(name)
    depth = _load("flight_depth", "apply_superstar_008_flight_depth.py")
    depth.remove()                               # the palette recolours the constants the haze moves
    collage = _load("collage_palette", "apply_superstar_008_collage_palette.py")
    collage.PAPER = True
    collage.apply()
    depth.HAZE, depth.HAZE_MAX = PAPER_HAZE, PAPER_HAZE_MAX
    depth_result = depth.apply()

    # speckles: one small doodle star per fleck
    group = _speckle_group(_doodle_collection())
    flecks = 0
    for o in bpy.data.objects:
        if o.name.startswith(SPECKLE_OBJECTS) and o.type == "MESH":
            mod = o.modifiers.new(SPECKLE_GROUP, "NODES")
            mod.node_group = group
            flecks += 1
    return {"scenes": len(SCENES), "recoloured": recoloured, "depth": depth_result, "fleck_objects": flecks}


def main(argv):
    if "--remove" in argv:
        restored = remove()
        depth = _load("flight_depth", "apply_superstar_008_flight_depth.py")
        depth.remove()
        _load("collage_palette", "apply_superstar_008_collage_palette.py").apply()     # the night palette
        result = {"restored": restored, "depth": depth.apply()}
    else:
        result = apply()
    print("WHITE BACKGROUND", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
