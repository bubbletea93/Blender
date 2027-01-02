"""Render the modelled jars through the cameras solved from the real photos.

    blender -b --python scripts/dip_powder/match_photos.py -- [view ...]

Views come from references/dip_powder/solved_cameras.json. Pictures go to renders/dip_powder_match/.
mns_teal is the jar the film uses. The other four MNS views show the salon's older, thick-walled jar with a flat
cap; they are kept for its thread, the raised M and the print on the back, and only render when asked for.
"""

import json
import os
import sys
from math import pi, radians

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d
import jars

REF = d.REPO / "references/dip_powder"
OUT = d.REPO / "renders/dip_powder_match"
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
views = json.loads((REF / "solved_cameras.json").read_text())
OLDER = ("mns_front", "mns_top", "mns_back", "mns_open")
names = [a for a in args if a in views] or [n for n in views if n not in OLDER]
WIDTH = 760
TOP = {"MNS": 1.85, "Pyramid": 1.6, "OPI": 1.6, "DND": 1.90}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
d.apply_style(sc)
d.use_gpu(sc)
sc.cycles.samples, sc.cycles.adaptive_threshold = 128, 0.02
sc.render.image_settings.color_depth = "8"
m = jars.build()
OUT.mkdir(parents=True, exist_ok=True)

def light(name, loc, target, size, power, color=(1, 1, 1), size_y=None, shape="RECTANGLE"):
    L = bpy.data.lights.new(name, "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = shape, size, size_y or size, power, color
    o = bpy.data.objects.new(name, L)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = d.aim(loc, target)
    return o


world = bpy.data.worlds.new("test")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"].inputs
table = d.new_object("table", d.lathe("table", d.rounded([(0, -.05), (40, -.05), (40, 0), (0, 0)]), d.material("table", (0.60, 0.585, 0.56), 0.35)), sc.collection)


def kitchen():
    bg[0].default_value, bg[1].default_value = (0.30, 0.27, 0.24, 1), 0.8
    return [light(f"can {i}", p, (0, 0, 0), 1.1, 900, (1, .93, .84), shape="DISK") for i, p in enumerate(((-6, 5, 17), (5, 8, 17), (7, -4, 17), (-5, -7, 17)))] + [light("window", (-14, -6, 9), (0, 0, 1), 9, 900, (.95, .97, 1))]


def studio():
    bg[0].default_value, bg[1].default_value = (0.9, 0.9, 0.9, 1), 0.75
    return [light("left strip", (-9, -9, 5), (0, 0, .8), 4, 700, size_y=9), light("right strip", (10, -7, 5), (0, 0, .8), 3, 420, size_y=9), light("top", (0, -1, 10), (0, 0, 0), 8, 500)]


def packshot():
    """A white table ringed by the panels and black flags that the chrome cap mirrors in the teal photo.

    The brightness round the ring was read off that cap, so the same reflections land in the same places. The clear
    wall mirrors the ring further down, below the cap's part and past the table, so that part has its own tones:
    in the photo only the sides of the wall and the stems of the silver M catch light.
    """
    bg[0].default_value, bg[1].default_value = (1, 1, 1, 1), 1.0
    seen = [(-180, .70), (-155, .60), (-147, .55), (-142, .80), (-139, .80), (-138, .03), (-124, .01), (-121, .70), (-117, .75), (-108, .55), (-105, .10), (-96, .10), (-92, .20), (-85, .85), (-78, 1.0),
            (-56, .99), (-46, .84), (-36, .59), (-27, .52), (-19, .45), (-16.5, .10), (-14.5, .22), (-13, .004), (8, .008), (9.2, .37), (14, .46), (23, .54), (32, .73), (42, .92), (47, .99),
            (70, .99), (82, .75), (90, .30), (97, .08), (140, .08), (146, .5), (155, .60), (180, .70)]
    low = [(-180, .70), (-140, .85), (-108, .75), (-100, .15), (-93, .15), (-90, .50), (-80, .50), (-77, .01), (-46, .01), (-36, .40), (-22, .40), (-12, .01), (12, .01), (20, .40), (32, .40), (44, .01), (100, .01), (108, .60), (140, .85), (180, .70)]
    N, R, rows = 720, 12.0, (-4.0, .42, .46, 9.0)              # the cap mirrors the ring above .46, the wall below .42
    az = np.linspace(-180, 180, N, endpoint=False)
    tone, wall = np.interp(az, *zip(*seen)), np.interp(az, *zip(*low))
    clear, through = (np.where(np.abs(az) > 150, .97, v) for v in (tone, wall))             # straight through the glass the backdrop is white
    verts = [(R * np.sin(np.radians(q)), -R * np.cos(np.radians(q)), z) for z in rows for q in az] + [(0, 0, rows[-1])]
    faces = [(j * N + i, j * N + (i + 1) % N, (j + 1) * N + (i + 1) % N, (j + 1) * N + i) for j in range(3) for i in range(N)] + [(3 * N + i, 3 * N + (i + 1) % N, 4 * N) for i in range(N)]
    me = bpy.data.meshes.new("flags")
    me.from_pydata(verts, [], faces)
    for name, v in (("tone", (wall, wall, tone, tone)), ("clear", (through, through, clear, clear))):
        me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", [*np.concatenate(v), .9])
    mat = bpy.data.materials.new("flags")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_, em, path, mix, a, b = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeEmission", "ShaderNodeLightPath", "ShaderNodeMix", "ShaderNodeAttribute", "ShaderNodeAttribute"))
    a.attribute_name, b.attribute_name = "clear", "tone"
    nt.links.new(path.outputs["Is Glossy Ray"], mix.inputs["Factor"])
    nt.links.new(a.outputs["Fac"], mix.inputs[2])
    nt.links.new(b.outputs["Fac"], mix.inputs[3])
    lit = nt.nodes.new("ShaderNodeMapRange")                   # the table and the powder get a well-lit studio
    lit.inputs["To Min"].default_value, lit.inputs["To Max"].default_value = 1.0, 1.9
    nt.links.new(path.outputs["Is Diffuse Ray"], lit.inputs["Value"])
    nt.links.new(lit.outputs[0], em.inputs["Strength"])
    nt.links.new(mix.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out_.inputs[0])
    me.materials.append(mat)
    o = d.new_object("flags", me, sc.collection)
    o.visible_camera = False
    return [o]


def shoot(n, out=None, width=WIDTH, turn=0.0):
    """Render one solved view. `turn` spins the lid about its axis, since a cap stops at any angle."""
    v = views[n]
    for c in bpy.data.collections:
        on = c.name.endswith(v["brand"])
        c.hide_render = not on or (n == "mns_open" and c.name.startswith("Lid"))
    for o in bpy.data.collections["Lid_" + v["brand"]].objects:
        if "emblem" in o.name:
            o.rotation_euler.z = turn
    white = v.get("rig") == "packshot"
    q = table.data.materials[0].node_tree.nodes["Principled BSDF"].inputs
    q["Base Color"].default_value, q["Roughness"].default_value = ((.97, .97, .97, 1), .55) if white else ((.60, .585, .56, 1), .35)
    table.visible_glossy = not white
    rig = {"packshot": packshot, "kitchen": kitchen}.get(v.get("rig"), studio)()
    W, H = v["size"]
    cx, cy = v.get("center", (W / 2, H / 2))       # where the lens axis meets the picture
    cam = bpy.data.cameras.new(n)
    cam.sensor_fit, cam.sensor_width = "HORIZONTAL", 36
    cam.lens = v["f"] / W * 36
    cam.shift_x, cam.shift_y = (W / 2 - cx) / W, (cy - H / 2) / W
    o = bpy.data.objects.new(n, cam)
    sc.collection.objects.link(o)
    k = jars.SCALE[v["brand"]]
    A = np.array(v["axes"])
    o.matrix_world = Matrix.Translation(Vector(v["pos"]) * k) @ Matrix(A.tolist()).to_4x4()
    sc.camera = o
    a = np.linspace(0, 2 * pi, 60)
    P = np.array([[1.02 * np.cos(t), 1.02 * np.sin(t), z] for t in a for z in (0, TOP[v["brand"]])])
    q = (P - np.array(v["pos"])) @ A
    x, y = cx + v["f"] * q[:, 0] / -q[:, 2], cy - v["f"] * q[:, 1] / -q[:, 2]
    pad = 0.04 * np.ptp(x)
    x0, x1, y0, y1 = max(0, x.min() - pad), min(W, x.max() + pad), max(0, y.min() - pad), min(H, y.max() + pad)
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / W, x1 / W, 1 - y1 / H, 1 - y0 / H
    s = width / (x1 - x0)
    r.resolution_x, r.resolution_y, r.resolution_percentage = round(W * s), round(H * s), 100
    r.filepath = str(OUT / f"{out or n}.png")
    bpy.ops.render.render(write_still=True)
    json.dump(dict(view=n, crop=[float(t) for t in (x0, y0, x1, y1)]), open(OUT / f"{out or n}.json", "w"))
    for l in rig:
        bpy.data.objects.remove(l)
    print("MATCH", out or n, flush=True)


def photo_powder(view):
    """The film's MNS powder is Turquoise Tide; the photos show the salon's teal and black jars."""
    for node in m["powder_MNS"].node_tree.nodes:
        if node.type == "VECT_MATH":
            node.inputs[0].default_value = (0.0, 0.240, 0.420) if view == "mns_teal" else (0.012, 0.012, 0.012)


if __name__ == "__main__":
    for n in names:
        photo_powder(n)
        shoot(n, turn={"dnd_front": radians(108), "mns_front": radians(-62), "mns_top": radians(-62)}.get(n, 0))
