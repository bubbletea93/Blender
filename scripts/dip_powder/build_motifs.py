"""Build assets/props/dip_powder_motifs.blend: the objects that float round the four jars, one collection each.

    blender -b --python scripts/dip_powder/build_motifs.py
"""

import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d
import motifs as M
import preview


class Tray:
    """Stands in for a shot, so each object lands in a collection of its own."""

    def __init__(self, name):
        self.action = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.action)

    def empty(self, name, size=0.4):
        o = d.new_object(name, None, self.action)
        o.empty_display_size = size
        return o


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    d.apply_style(bpy.context.scene)
    bpy.context.scene.name = "DIP_motifs"
    satin = M.rose(Tray("Rose"), (192, 134, 129))[1]
    M.petal(Tray("Rose petal"), satin, "Rose petal", 1.0)
    M.hammered(M.crescent(Tray("Moon"))[1])
    t = Tray("Beads")
    M.beads(t, 2.02, 0.044)
    for o in t.action.objects:                              # their thin shadow and mirror image on the jar look like a scratch
        o.visible_shadow = o.visible_glossy = False
    glass = M.violet(Tray("Violet"))[1]
    for name, wide in (("Violet petal slim", 0.44), ("Violet petal", 0.50)):
        t = Tray(name)
        M.violet_petal(glass, t, None, 0.95, wide, name=name)
    M.shell(Tray("Shell"))
    blue, rng = M.turquoise(), np.random.default_rng(5)
    for i in range(1, 9):
        t = Tray(f"Turquoise {i}")
        M.stone(t, i, 1.0, rng if i < 7 else np.random.default_rng(64 + i), blue)
        for o in t.action.objects:                          # its mirror image in the chrome looks like a crack
            o.visible_glossy = False
    # the petal that sweeps across the lens where the film loops: so close that it is pure soft colour, so it carries its own light
    soft = M.satin("Wipe petal", (206, 150, 147))
    q = soft.node_tree.nodes["Principled BSDF"].inputs
    q["Emission Color"].default_value, q["Emission Strength"].default_value = (*d.linear((214, 160, 156)), 1), 0.50
    o = M.petal(Tray("Wipe petal"), soft, "Wipe petal", 0.92)
    o.visible_shadow = o.visible_glossy = o.visible_diffuse = o.visible_transmission = False
    preview.materials()
    for c in bpy.data.collections:
        c.use_fake_user = True
    d.MOTIFS.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(d.MOTIFS), compress=True, relative_remap=True)
    print("MOTIFS SAVED", d.MOTIFS.stat().st_size // 1024, "KB", [c.name for c in bpy.data.collections], flush=True)


if __name__ == "__main__":
    main()
