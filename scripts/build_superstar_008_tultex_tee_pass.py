"""Add the Tultex 246 ringer tees (Navy / Gold, Vintage White / Rio Red) to
scenes/superstar_008_astro_boy_abstract_flight.blend as a product fly-through.

Before the Boost (f937), after "Bank below the canopy" (f495), one ringer per colourway comes out
of the field ahead of Astro Boy and flies toward the chase camera, the same grammar as the Shaka
Wear pass (scripts/build_superstar_008_shaka_tee_pass.py) but led by the front print:

    appear    far ahead and small, back turned, tumbling; scales in over a few frames
    pull up   decelerates into its hold spot, unwinding to face the lens on a diagonal
    hold      front-on above (portrait) or beside (landscape) Astro Boy, drifting
    over      crosses in front of him, wide of his head and fists, still in frame
    showcase  the last ~0.9 s before it leaves frame: the tee faces the lens squarely with the
              print centred and fully framed, filling ~60-70% of the frame width (Danh: from far
              away the design was hard to read)
    exit      leaves over the camera's shoulder

The tee is linked from assets/products/superstar_008_tultex_ringer_tee.blend as a Library
Override (one per colourway per format). The asset's palette reads the object property
"Colorway" (0 Navy / Gold, 1 Vintage White / Rio Red), so each override only sets that.

Formats, hold spots and helpers come from the Shaka pass script (same chase cameras); the "over"
waypoint and the showcase are this script's own. The showcase sizes the tee from the print's real
width (9.45 in on the asset x SCALE) and places the PRINT's centre, not the tee's, on screen. Keys are baked
into Flight Path space at build time: re-run after changing the flight or the cameras.

Run headless (or inside the open file):
    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/build_superstar_008_tultex_tee_pass.py -- --save
Idempotent: removes its own collections, overrides, pivots, lights, actions and markers first.
"""

import importlib.util
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("shaka_pass", os.path.join(HERE, "build_superstar_008_shaka_tee_pass.py"))
shaka = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shaka)

ASSET_REL = "//../assets/products/superstar_008_tultex_ringer_tee.blend"
ASSET_COLLECTION = "Tultex 246 | Unisex Fine Jersey Ringer Tee"
ASSET_TEE = "Tultex 246 | Ringer Tee"
RIG = shaka.RIG

ROOT = "06  Tultex ringer pass"
LINK_SET = "Ringer pass | lit by shirt suns"
PREFIX = "Ringer pass | "

# The ringer asset is 0.78 m tall; this matches the Shaka tees' on-screen size (0.65 m x 2.6).
SCALE = 0.647 * shaka.SCALE / 0.7797
PRINT_WIDTH_M = 9.45 * 0.0254 * SCALE     # the print's width on the scaled tee (asset: 9.45 in)

# Colourway index, the frame the tee crosses the camera plane, its side (+1 right of Astro Boy,
# -1 left) and lean (direction of the tumble).
TEES = [
    dict(name="Navy / Gold", colorway=0, cross=740, side=+1, lean=+1),
    dict(name="Vintage White / Rio Red", colorway=1, cross=845, side=-1, lean=+1),
]

FORMATS = shaka.FORMATS

# Front-print-led keys, relative to the crossing frame: (frame, place, yaw, pitch, roll, scale).
# yaw 0 = front (and the print) square to the lens; mirrored for side -1 so both tees turn away
# from Astro Boy. Places: "far", "pull", "hold" as in the Shaka script; "over" crosses in front of
# Astro Boy high and to the side (OVER, per format); "show" is the close-up showcase: the tee faces
# the lens squarely (yaw/pitch are offsets from exactly square) with the PRINT's centre at screen
# (sx, sy) and the print filling `frac` of the frame width; "cam" is metres in camera space.
# The showcase came from Danh (2026-12-01): from far away the design was hard to read, so the last
# frames before the tee leaves frame are a big, square-on, fully framed look at the print.
PRINT_KEYS = [
    (-106, ("far", 30.0), -200.0, 40.0, -75.0, 0.0),   # appears tumbling, back turned
    (-98, ("far", 27.0), -185.0, 35.0, -65.0, 1.0),
    (-52, ("pull", 1.3), -8.0, 12.0, 18.0, 1.0),       # pulled up: print to the lens, on a diagonal
    (-42, ("hold", 1.0), 6.0, 8.0, 22.0, 1.0),         # hold ends, drifting
    (-32, ("over",), 10.0, 10.0, 16.0, 1.0),           # crosses in front of him, wide, still in frame
    (-22, ("show", 0.68, 0.5, 0.56), 4.0, 0.0, 7.0, 1.0),    # showcase: print square, ~68% of the frame
    (-6, ("show", 0.85, 0.5, 0.55), -3.0, 0.0, -4.0, 1.0),   # ... drifting in to ~85%
    (2, ("cam", 0.5, 1.2, -1.6), 120.0, 20.0, 40.0, 1.0),    # leaves over the camera's shoulder
    (4, ("cam", 0.52, 1.25, -1.9), 135.0, 20.0, 45.0, 0.0),
]
# "over" waypoint per format: tee centre at screen (x for side +1, y), depth in metres - in front of
# Astro Boy (portrait camera 3.3 m behind him, landscape 2.85 m) and clear of his head and fists.
OVER = {"Portrait": (0.62, 0.78, 2.4), "Landscape": (0.84, 0.50, 1.8)}

SUNS = [
    # name, rotation (deg, world XYZ), colour, strength, angle (deg) - as the Shaka pass
    ("Ringer pass | Product key", (52.0, 0.0, 200.0), (1.0, 0.93, 0.86), 4.0, 12.0),
    ("Ringer pass | Violet rim", (-58.0, 0.0, 160.0), (0.62, 0.32, 1.0), 4.5, 6.0),
]


FOCUS_FLAG = "Ringer pass focus pull (base focus distance)"


def _focus_fcurve(cam_data, create=False):
    ad = cam_data.animation_data or (cam_data.animation_data_create() if create else None)
    if ad is None or ad.action is None:
        return None
    bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot, ensure=create)
    fc = bag.fcurves.find("dof.focus_distance")
    if fc is None and create:
        fc = bag.fcurves.new("dof.focus_distance")
    return fc


def _remove_focus_pull():
    for fmt in FORMATS.values():
        cd = bpy.data.objects[fmt["camera"]].data
        if FOCUS_FLAG in cd:
            fc = _focus_fcurve(cd)
            if fc is not None:
                fc.id_data.layers[0].strips[0].channelbag(cd.animation_data.action_slot).fcurves.remove(fc)
            cd.dof.focus_distance = cd[FOCUS_FLAG]
            del cd[FOCUS_FLAG]


def _focus_pull(scene, cam, tees_and_offsets):
    """Rack the camera's focus onto the print through each showcase and back to its base focus.
    Only for cameras with depth of field on (the portrait chase camera, f/2.8 at 10 m)."""
    cd = cam.data
    if not cd.dof.use_dof or cd.dof.focus_object is not None:
        return []
    base = cd.dof.focus_distance
    cd[FOCUS_FLAG] = base
    fc = _focus_fcurve(cd, create=True)
    keys = []
    for tee, cross, print_pc in tees_and_offsets:
        keys.append((cross - 42, base))
        for df in (-32, -26, -22, -18, -14, -10, -6, -2, 1):
            cam_m, tee_m = shaka._evaluated(scene, cross + df, cam, tee)
            p = cam_m.inverted() @ (tee_m @ print_pc)
            keys.append((cross + df, max(-p.z, 0.3)))
        keys.append((cross + 4, base))
    for f, d in keys:
        k = fc.keyframe_points.insert(f, d)
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.update()
    return keys


def _remove_previous():
    _remove_focus_pull()
    root = bpy.data.collections.get(ROOT)
    if root:
        colls = [root] + list(root.children_recursive)
        for o in set(root.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for c in reversed(colls):
            bpy.data.collections.remove(c)
    ls = bpy.data.collections.get(LINK_SET)
    if ls:
        bpy.data.collections.remove(ls)
    for a in [a for a in bpy.data.actions if a.name.startswith(PREFIX)]:
        bpy.data.actions.remove(a)
    for s in bpy.data.scenes:
        for m in [m for m in s.timeline_markers if m.name.startswith(PREFIX)]:
            s.timeline_markers.remove(m)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def _linked_tee_collection():
    path = bpy.path.abspath(ASSET_REL)
    for c in bpy.data.collections:
        if c.library and c.name == ASSET_COLLECTION and bpy.path.abspath(c.library.filepath) == path:
            return c
    with bpy.data.libraries.load(path, link=True, relative=True) as (src, dst):
        dst.collections = [ASSET_COLLECTION]
    return dst.collections[0]


def _override_tee(linked, holder, scene, label, colorway):
    holder.children.link(linked)
    ov = linked.override_hierarchy_create(scene, scene.view_layers[0], do_fully_editable=True)
    if linked.name in holder.children:
        holder.children.unlink(linked)
    for s in bpy.data.scenes:
        if ov.name in s.collection.children:
            s.collection.children.unlink(ov)
    if ov.name not in holder.children:
        holder.children.link(ov)
    tee = next(o for o in ov.all_objects
               if o.override_library and o.override_library.reference.name == ASSET_TEE)
    tee["Colorway"] = colorway
    tee.name = f"{label} | Ringer Tee"
    ov.name = f"{label} | {ASSET_COLLECTION}"
    return ov, tee


def _print_centre_mesh(tee):
    """The print's centre in the tee's mesh space (front-shell vertices inside PrintUV)."""
    me = tee.data
    uv = me.uv_layers.get("PrintUV")
    pts = {}
    for poly in me.polygons:
        for li in poly.loop_indices:
            u, v = uv.data[li].uv
            if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0:
                vi = me.loops[li].vertex_index
                pts[vi] = me.vertices[vi].co
    return sum(pts.values(), Vector()) / len(pts)


def _print_offset(tee):
    """The print's centre relative to the tee's bounding-box centre, in the tee's mesh space:
    the mean position of the front-shell vertices whose PrintUV falls inside the art."""
    me = tee.data
    uv = me.uv_layers.get("PrintUV")
    pts = {}
    for poly in me.polygons:
        for li in poly.loop_indices:
            u, v = uv.data[li].uv
            if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0:
                vi = me.loops[li].vertex_index
                pts[vi] = me.vertices[vi].co
    pc = sum(pts.values(), Vector()) / len(pts)
    centre = sum((Vector(c) for c in tee.bound_box), Vector()) / 8.0
    return pc - centre


def _animate(pivot, t, fmt, fname, scene, cam, rig, print_offset, print_width_m):
    side = t["side"]
    mirror = -1.0 if side < 0 else 1.0
    hx, hy = fmt["hold"][side]
    keep = scene.frame_current
    prev = None
    corners = [Vector(v) for v in cam.data.view_frame(scene=scene)]
    width_at_1m = (max(v.x for v in corners) - min(v.x for v in corners)) / -corners[0].z
    for (df, place, yaw, pitch, roll, sc) in PRINT_KEYS:
        f = t["cross"] + df
        cam_m, rig_m = shaka._evaluated(scene, f, cam, rig)
        rig_inv = rig_m.inverted()
        kind = place[0]
        show = kind == "show"
        if kind == "far":
            p_cam = shaka._screen_to_camera(scene, cam, 0.5 + (hx - 0.5) * 0.5, hy - 0.06, place[1])
        elif kind in ("pull", "hold"):
            drift = 0.0 if kind == "pull" else 0.01 * mirror
            p_cam = shaka._screen_to_camera(scene, cam, hx + drift, hy + 0.005, fmt["depth"] * place[1])
        elif kind == "over":
            ox, oy, od = OVER[fname]
            p_cam = shaka._screen_to_camera(scene, cam, 0.5 + (ox - 0.5) * mirror, oy, od)
        elif show:
            frac, sx, sy = place[1:]
            depth = print_width_m / (frac * width_at_1m)
            p_cam = shaka._screen_to_camera(scene, cam, 0.5 + (sx - 0.5) * mirror, sy, depth)
        else:
            r, u, d = place[1:]
            p_cam = Vector((r * mirror, u, -d))
        p_local = rig_inv @ (cam_m @ p_cam)          # the tee centre, or for "show" the print centre
        to_cam = rig_inv @ cam_m.translation - p_local
        face = math.atan2(to_cam.x, -to_cam.y)
        if prev is not None:
            face += round((prev - face) / (2 * math.pi)) * 2 * math.pi
        prev = face
        z = face + mirror * math.radians(yaw)
        if show:   # tip the front exactly at the lens, plus the authored offset
            pitch_rad = math.atan2(-to_cam.z, math.hypot(to_cam.x, to_cam.y)) + math.radians(pitch)
        else:
            pitch_rad = math.radians(pitch)
        rot = Euler((pitch_rad, t["lean"] * mirror * math.radians(roll), z), "XYZ")
        if show:   # place the pivot so the print's centre lands on the target point
            p_local = p_local - rot.to_matrix() @ (print_offset * SCALE)
        pivot.location = p_local
        pivot.rotation_euler = rot
        pivot.scale = (SCALE * sc,) * 3
        for path in ("location", "rotation_euler", "scale"):
            pivot.keyframe_insert(path, frame=f)
    scene.frame_set(keep)
    for fc in shaka._fcurves(pivot):
        fc.extrapolation = "CONSTANT"
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        if fc.data_path == "scale":
            fc.keyframe_points[-2].interpolation = "LINEAR"
        fc.update()


def build():
    _remove_previous()
    rig = bpy.data.objects[RIG]
    linked = _linked_tee_collection()
    root = bpy.data.collections.new(ROOT)
    root["Built by"] = "scripts/build_superstar_008_tultex_tee_pass.py"
    link_set = bpy.data.collections.new(LINK_SET)

    format_colls = {}
    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        scene.collection.children.link(root)
        fcoll = bpy.data.collections.new(f"{PREFIX}{fname}")
        root.children.link(fcoll)
        format_colls[fname] = fcoll

    focus = {}
    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        cam = bpy.data.objects[fmt["camera"]]
        showcased = []
        for t in TEES:
            label = f"{PREFIX}{t['name']} • {fname}"
            holder = bpy.data.collections.new(label)
            format_colls[fname].children.link(holder)
            ov, tee = _override_tee(linked, holder, scene, label, t["colorway"])
            link_set.children.link(ov)
            centre = sum((Vector(c) for c in tee.bound_box), Vector()) / 8.0
            pivot = bpy.data.objects.new(f"{label} | Pivot", None)
            pivot.empty_display_type = "ARROWS"
            pivot.empty_display_size = 0.4
            holder.objects.link(pivot)
            pivot.parent = rig
            pivot.matrix_parent_inverse = Matrix.Identity(4)
            pivot.rotation_mode = "XYZ"
            tee.parent = pivot
            tee.matrix_parent_inverse = Matrix.Identity(4)
            tee.location = -centre
            tee.rotation_euler = (0.0, 0.0, 0.0)
            tee.scale = (1.0, 1.0, 1.0)
            pivot.animation_data_create()
            pivot.animation_data.action = bpy.data.actions.new(f"{label} | Pass")
            _animate(pivot, t, fmt, fname, scene, cam, rig, _print_offset(tee), PRINT_WIDTH_M)
            showcased.append((tee, t["cross"], _print_centre_mesh(tee)))
        focus[fname] = len(_focus_pull(scene, cam, showcased))
        for t in TEES:
            scene.timeline_markers.new(f"{PREFIX}{t['name']} crosses the lens", frame=round(shaka._scene_frame(scene, t["cross"])))

    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        for vl in scene.view_layers:
            root_lc = vl.layer_collection.children[ROOT]
            for other, coll in format_colls.items():
                root_lc.children[coll.name].exclude = other != fname

    for name, rot, col, strength, angle in SUNS:
        data = bpy.data.lights.new(name, "SUN")
        data.color = col
        data.energy = strength
        data.angle = math.radians(angle)
        sun = bpy.data.objects.new(name, data)
        root.objects.link(sun)
        sun.rotation_euler = Euler([math.radians(v) for v in rot], "XYZ")
        sun.light_linking.receiver_collection = link_set
        sun.light_linking.blocker_collection = link_set

    return {"tees": [t["name"] for t in TEES], "focus_keys": focus,
            "frames": (min(t["cross"] for t in TEES) + PRINT_KEYS[0][0], max(t["cross"] for t in TEES) + PRINT_KEYS[-1][0])}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    print("Ringer pass built:", build())
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()


if __name__ == "__main__":
    main()
