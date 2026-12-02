"""Volume and no gaps for the marbled ribbons of scenes/superstar_008_astro_boy_abstract_flight.blend.

Danh (2026-12-02): on the white background the ribbons showed gaps, and from any other axis they looked
flat. Each marbled ribbon ("04  Marbled ink currents": Vault, Undertow, Bank sweep, Crown and Basin) is
a stack of 6-8 zero-thickness sheets standing nearly in one plane (the Basin stack is 76 m long and
2.6 m deep): face-on, the slivers between the sheets show (on the night sky they passed for dark bands),
and edge-on the whole curtain is a line.

  * Near the lens: the flight skims some sheets; each sheet's closest pass to either camera caps its
    widening (NEAR_WIDEN within NEAR m) and thickness (half-thickness under CLEAR_SHARE of the pass).
  * No gaps: every sheet is widened WIDEN x across its width about its own centreline. A sheet is a
    grid of cross-section columns (11 or 15 vertices across, read from its "Current flow" UVs); each
    column of the rest shape is scaled about its centre, and each wave shape key ("Travelling crest",
    "Following trough") moves by the same amount as the rest shape under it, so the waves keep their
    exact offsets.
  * Volume: each sheet is thickened into a lens-shaped band - THICKNESS x its own width in the middle,
    tapering to nothing at the edges - by a Solidify modifier (centred, rim; not even thickness, which
    flings spikes kilometres out on frames where the waves fold) driven by a vertex group
    "Ribbon volume | lens" of sin(pi * across) weights. From the side the ribbons are rounded bands,
    not lines; the shading and the painted "Pigment edge" carry over.

Everything is stored on each mesh ("Ribbon volume originals": the rest and shape-key coordinates);
--remove restores them exactly and removes the modifier and vertex group. Re-running replaces it.
Leaves Edit Mode first (writing any edits back), since Edit Mode holds its own copy of a mesh.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/apply_superstar_008_ribbon_volume.py -- [--remove] [--save]
or main([...]) from the open file.
"""

import math
import sys

import bpy
from mathutils import Vector

COLLECTION = "04  Marbled ink currents"
WIDEN = 1.85
THICKNESS = 0.3                  # x the sheet's own (widened) width, at its middle
# The flight skims some sheets (Vault, Bank sweep, Undertow) within 0.6-4 m of the lens. Each sheet's
# closest pass to either format's camera (over its frame range) caps it: within NEAR metres it is only
# widened NEAR_WIDEN, and its half-thickness stays under CLEAR_SHARE of the closest pass.
NEAR = 8.0
NEAR_WIDEN = 1.2
CLEAR_SHARE = 0.35
SCENES = ("Abstract Flight • Landscape", "Abstract Flight • Portrait")
STORE = "Ribbon volume originals"
GROUP = "Ribbon volume | lens"
MODIFIER = "Ribbon volume | lens"


def _columns(me):
    """Vertices per cross-section column: a column shares one "along" UV coordinate (Current flow u)."""
    uv = me.uv_layers[0].data
    u = {}
    for l in me.loops:
        u.setdefault(l.vertex_index, uv[l.index].uv.x)
    u0 = u[0]
    rows = next(i for i in range(1, len(me.vertices)) if abs(u[i] - u0) > 1e-6)
    assert len(me.vertices) % rows == 0, (me.name, rows)
    return rows


def _sheets():
    return [o for o in bpy.data.collections[COLLECTION].all_objects if o.type == "MESH"]


def _clearance(objs):
    """Each sheet's closest pass to either camera, over its scene's frame range (every 8 frames)."""
    best = {o.name: 1e9 for o in objs}
    for name in SCENES:
        s = bpy.data.scenes[name]
        keep = s.frame_current
        for f in range(s.frame_start, s.frame_end + 1, 8):
            s.frame_set(f)
            dg = s.view_layers[0].depsgraph
            cp = s.camera.evaluated_get(dg).matrix_world.translation
            for o in objs:
                oe = o.evaluated_get(dg)
                mw, vs = oe.matrix_world, oe.data.vertices
                d = min((mw @ vs[i].co - cp).length for i in range(0, len(vs), 5))
                best[o.name] = min(best[o.name], d)
        s.frame_set(keep)
    return best


def _flat(cos):
    return [x for co in cos for x in co]


def _unflat(xs):
    return [Vector(xs[i:i + 3]) for i in range(0, len(xs), 3)]


def _object_mode():
    """Edit Mode keeps its own copy of the mesh: leave it (writing any edits back) before changing them."""
    if any(o.mode == "EDIT" for o in _sheets()) and bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def remove():
    _object_mode()
    n = 0
    for o in _sheets():
        for mod in [m for m in o.modifiers if m.name == MODIFIER]:
            o.modifiers.remove(mod)
        vg = o.vertex_groups.get(GROUP)
        if vg:
            o.vertex_groups.remove(vg)
        me = o.data
        if STORE not in me:
            continue
        store = me[STORE]
        for v, co in zip(me.vertices, _unflat(list(store["rest"]))):
            v.co = co
        if me.shape_keys:
            for kb in me.shape_keys.key_blocks:
                if kb.name in store["keys"]:
                    for d, co in zip(kb.data, _unflat(list(store["keys"][kb.name]))):
                        d.co = co
        del me[STORE]
        me.update()
        n += 1
    return n


def apply():
    remove()
    done = []
    clear = _clearance(_sheets())
    for o in _sheets():
        me = o.data
        near = clear[o.name] < NEAR
        widen = NEAR_WIDEN if near else WIDEN
        rest = [v.co.copy() for v in me.vertices]
        blocks = list(me.shape_keys.key_blocks) if me.shape_keys else []
        keys = {kb.name: [d.co.copy() for d in kb.data] for kb in blocks}
        me[STORE] = {"rest": _flat(rest), "keys": {k: _flat(v) for k, v in keys.items()}}
        rows = _columns(me)

        # widen the rest shape column by column; every key moves with the rest shape under it
        new_rest, across, widths = list(rest), [0.0] * len(rest), []
        for c0 in range(0, len(rest) - rows + 1, rows):
            col = rest[c0:c0 + rows]
            centre = sum(col, Vector()) / rows
            for r in range(rows):
                new_rest[c0 + r] = centre + (col[r] - centre) * widen
                across[c0 + r] = r / (rows - 1)
            widths.append((col[-1] - col[0]).length * widen)
        delta = [b - a for a, b in zip(rest, new_rest)]
        for v, co in zip(me.vertices, new_rest):
            v.co = co
        for kb in blocks:
            base = keys[kb.name]
            for i, d in enumerate(kb.data):
                d.co = base[i] + delta[i]
        me.update()

        # lens-shaped volume
        vg = o.vertex_groups.new(name=GROUP)
        for i, t in enumerate(across):
            vg.add([i], math.sin(math.pi * t) ** 0.6, "REPLACE")
        width = sorted(widths)[len(widths) // 2]
        mod = o.modifiers.new(MODIFIER, "SOLIDIFY")
        mod.thickness = min(THICKNESS * width, 2 * CLEAR_SHARE * clear[o.name])
        mod.offset = 0.0
        mod.use_even_offset = False          # even thickness flings spikes kilometres out where the waves fold
        mod.use_quality_normals = True
        mod.use_rim = True
        mod.vertex_group = GROUP
        mod.thickness_vertex_group = 0.0
        done.append((o.name, rows, round(clear[o.name], 2), widen, round(mod.thickness, 2)))
    after = _clearance(_sheets())            # now with the volume: how close does the lens come?
    return {"sheets": len(done), "examples": done[:4],
            "closest_pass_after": sorted(((round(v, 2), k) for k, v in after.items()))[:4]}


def main(argv):
    result = {"restored": remove()} if "--remove" in argv else apply()
    print("RIBBON VOLUME", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
