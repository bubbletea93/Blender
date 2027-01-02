"""Build the asset file of each jar's little world, and those of the gummy code.

    blender -b --factory-startup --python scripts/dip_powder/build_worlds.py -- rose          (or: midnight, violet, tide, together, code, link, all)

Writes assets/props/dip_powder_world_<key>.blend with one collection per piece.
"""

import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d
import worlds


def main(key):
    began = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    d.apply_style(bpy.context.scene)
    bpy.context.scene.name = f"DIP_world_{key}"
    w = worlds.world(key)
    w.build(worlds.Tray(key))
    have, want = {c.name for c in bpy.data.collections}, {f"{key} {p.name}" for p in w.PIECES}
    if want - have:
        sys.exit(f"WORLD {key}: PIECES names pieces that build() does not make: {sorted(want - have)}")
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    out = d.WORLD[key]
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=True)
    faces = {c.name: sum(len(o.data.polygons) for o in c.all_objects if o.type == "MESH") for c in bpy.data.collections}
    print(f"WORLD SAVED {out.name} {out.stat().st_size / 1e6:.1f} MB, {time.time() - began:.0f} s; faces per piece: {faces}", flush=True)
    if have - want:
        print(f"WORLD {key}: not used in PIECES: {sorted(have - want)}", flush=True)


if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
    for key in d.WORLD if "all" in names else names:
        main(key)
