"""Add the three Shaka Wear colourway tees to scenes/superstar_008_astro_boy_abstract_flight.blend.

After the Boost (f937) and before "Turn into the star" (f1297), one tee per colourway
comes out of the field ahead of Astro Boy, flies toward the chase camera while it
turns, and sweeps past the lens. Each pass follows the hold -> burst grammar of
notes/superstar_008_flight_cutting_references.md (Jacquemus Bambino: one product per
colourway; Big Hero 6 clip 02: the giant object that wipes the frame):

    appear   far ahead and small, back turned; scales in over a few frames
    pull up  decelerates into its hold spot while it unwinds to face the lens
    hold     about half a second front-on (the side-seam star faces the lens), drifting
    pass     accelerates, arcs wide around Astro Boy and turns side-on as it passes him
    wipe     swings in across the lens showing its back, then is gone behind the camera

The tee is linked from assets/products/superstar_008_shaka_wear_cropped_tee.blend as a
Library Override, like the bottle in the Lapohka shots. The asset's palette node group
reads the object property "Colorway" (0 Burgundy, 1 Pink, 2 Yellow), so each override
only sets that property. Nothing in the asset file changes.

Portrait and Landscape frame the hold differently (above his head in the tall frame,
beside him in the wide one), so each format has its own three overrides in its own
child collection, excluded from the other scene's view layers. Pivots are parented to
"Flight Path", the rig the chase cameras and hero lights ride on. Far and hold keys are
authored as screen positions in that format's chase camera; pass and wipe keys are in
metres in camera space. All are baked into Flight Path space at build time: re-run the
script after the flight or camera animation changes.

Two sun lights, light-linked to the tees only, keep the print readable at every
distance without touching the hero lighting.

Run inside the open file (MCP / Text Editor), or headless:
    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/build_superstar_008_shaka_tee_pass.py -- --save
The script is idempotent: it removes its own collections, overrides, pivots, lights,
actions and markers, then rebuilds them.
"""

import math
import sys

import bpy
from mathutils import Euler, Matrix, Vector

# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------

ASSET_REL = "//../assets/products/superstar_008_shaka_wear_cropped_tee.blend"
ASSET_COLLECTION = "Shaka Wear | 7.5oz Max Heavyweight Cropped Tee"
ASSET_TEE = "Shaka Wear | 7.5oz Max Heavyweight Cropped Tee"
ASSET_MANNEQUIN = "Ghost Mannequin | Fit Form"
RIG = "Flight Path"

ROOT = "05  Shaka Wear pass"
LINK_SET = "Shaka Wear pass | lit by shirt suns"
PREFIX = "Tee pass | "

SCALE = 2.6  # the tee is 0.65 m tall in the asset; 2.6x reads as a giant product next to the hero

# Colourway index, the frame the tee crosses the camera plane, and its side:
# +1 holds and exits right of Astro Boy, -1 left, 0 holds high and exits over the top.
# lean flips the direction of the tumble (roll), so the three tees do not tilt alike.
# profile "star" uses STAR_KEYS (keeps the side-seam star on the lens); otherwise KEYS.
TEES = [
    dict(name="Pink", colorway=1, cross=1050, side=+1, lean=+1, profile="star"),
    dict(name="Yellow", colorway=2, cross=1155, side=-1, lean=+1, profile="star"),
    dict(name="Burgundy", colorway=0, cross=1260, side=0, lean=-1),
]

# Hold spot per format and side, as the tee centre's screen position (0..1, y up), and
# the hold depth in metres. Hero head sits near (0.5, 0.53) portrait, (0.52, 0.6) landscape.
# "pass_" is the in-frame screen spot (x for side +1, y, depth) of the star-led pass;
# "fly_in" is where it comes into the lens (metres right, up, depth in camera space). The
# landscape camera is only 2.85 m behind him, so "via" (same units, or None) keeps the tee
# wide of his arms, still in frame, while it crosses his depth, then it flies in.
# "sides" remaps a tee's side in that format: the landscape camera sits closer and its
# aim is offset, so an over-the-top exit there would pass through his raised fist.
FORMATS = {
    "Portrait": dict(
        scene="Abstract Flight • Portrait", camera="CAM • Chase • Portrait",
        hold={+1: (0.57, 0.76), -1: (0.43, 0.76), 0: (0.5, 0.76)}, depth=5.6, sides={},
        pass_=(0.8, 0.88, 3.6), via=None, fly_in=(0.32, 0.6, 1.15)),
    "Landscape": dict(
        scene="Abstract Flight • Landscape", camera="CAM • Chase • Landscape",
        hold={+1: (0.75, 0.6), -1: (0.26, 0.6)}, depth=7.0, sides={0: +1},
        pass_=(0.86, 0.68, 3.9), via=(1.15, 0.45, 2.3), fly_in=(0.2, 0.35, 0.9)),
}

# Keys relative to the crossing frame:
#   (frame, place, yaw, pitch, roll, scale)
# place is ("far", depth), ("pull", depth factor of the hold depth), ("hold", depth factor),
# or ("cam", right, up, depth) in metres in camera space, mirrored for side -1. For side 0
# the "cam" keys come from OVER_TOP instead. yaw is degrees away from "front faces the
# lens" (+ turns the front toward screen-right and the star side away; mirrored for side
# -1). pitch tips the top toward the lens; roll tilts the tee in its own plane (a
# screen-plane tilt while it faces the lens; mirrored for side -1, flipped by lean). The tee never stands straight: it
# tumbles in, holds on a diagonal, and keeps rolling through the wipe.
KEYS = [
    (-106, ("far", 30.0), -200.0, 40.0, -75.0, 0.0),   # appears tumbling, back turned
    (-98, ("far", 27.0), -185.0, 35.0, -65.0, 1.0),
    (-40, ("pull", 1.3), 0.0, 14.0, 24.0, 1.0),     # pulled up: front to the lens, on a diagonal
    (-26, ("hold", 1.0), 15.0, 10.0, 30.0, 1.0),    # hold ends, still leaning over
    (-12, ("cam", 1.75, 0.65, 3.2), 90.0, -20.0, 70.0, 1.0),  # side-on beside Astro Boy, rolling
    (-4, ("cam", 1.05, 0.45, 1.1), 170.0, -30.0, 120.0, 1.0),  # wipes across the lens, back on
    (6, ("cam", 1.4, 0.6, -2.5), 300.0, -45.0, 190.0, 1.0),  # behind the camera
    (8, ("cam", 1.45, 0.6, -2.9), 310.0, -46.0, 195.0, 0.0),  # gone
]
OVER_TOP = {-12: (0.3, 1.55, 3.3), -4: (0.1, 0.8, 1.2), 6: (0.1, 1.7, -2.5), 8: (0.1, 1.75, -2.9)}

# Star-led pass (profile "star"). The print sits on the side seam on the wearer's left
# (asset +X) and faces fully sideways, so it is visible for any yaw between -180 and 0
# and square to the lens at -90. These keys stay in that range while the tee is in frame:
# the tee swings from back-three-quarter to a star-side three-quarter hold, drifts toward
# the front, then swings back to the star, square to the lens, as it passes Astro Boy
# ("pass", in frame; see FORMATS) before it wipes. The yaw is not mirrored for side -1.
STAR_KEYS = [
    (-106, ("far", 30.0), -165.0, 40.0, -75.0, 0.0),   # appears tumbling, back three-quarter
    (-98, ("far", 27.0), -155.0, 35.0, -65.0, 1.0),
    (-40, ("pull", 1.3), -52.0, 14.0, 24.0, 1.0),      # pulled up: front and star three-quarter
    (-26, ("hold", 1.0), -38.0, 10.0, 30.0, 1.0),      # hold ends, drifting toward the front
    (-12, ("pass",), -90.0, -14.0, 42.0, 1.0),         # star square to the lens, beside him
    # Flies into the lens like Burgundy's over-the-top exit: near the centre, filling the
    # frame, then over the camera's shoulder on its own side.
    (-8, ("via",), -112.0, -22.0, 70.0, 1.0),                 # landscape only: wide past him
    (-4, ("fly",), -132.0, -28.0, 95.0, 1.0),                 # into the lens, star leading
    (6, ("cam", 0.6, 1.5, -2.5), -250.0, -45.0, 170.0, 1.0),   # over the camera's shoulder
    (8, ("cam", 0.62, 1.55, -2.9), -260.0, -46.0, 175.0, 0.0),
]

SUNS = [
    # name, rotation (deg, world XYZ), colour, strength, angle (deg)
    ("Shirt pass | Product key", (52.0, 0.0, 200.0), (1.0, 0.93, 0.86), 4.0, 12.0),
    ("Shirt pass | Violet rim", (-58.0, 0.0, 160.0), (0.62, 0.32, 1.0), 4.5, 6.0),
]


# --------------------------------------------------------------------------------------
# Clean-up of a previous build
# --------------------------------------------------------------------------------------

def _remove_previous():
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


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------

def _linked_tee_collection():
    path = bpy.path.abspath(ASSET_REL)
    for c in bpy.data.collections:
        if c.library and c.name == ASSET_COLLECTION and bpy.path.abspath(c.library.filepath) == path:
            return c
    with bpy.data.libraries.load(path, link=True, relative=True) as (src, dst):
        dst.collections = [ASSET_COLLECTION]
    return dst.collections[0]


def _fcurves(obj):
    ad = obj.animation_data
    action = ad.action
    if hasattr(action, "layers") and action.layers:
        return action.layers[0].strips[0].channelbag(ad.action_slot, ensure=True).fcurves
    return action.fcurves


def _scene_frame(scene, frame):
    """The scene's own frame number for animation-time `frame`. The portrait scene renders at
    30 fps for Instagram through time remapping (Old 100 -> New 125) over animation keyed at
    24 fps, so its frame numbers run 1.25x the action's; the landscape scene's are the same."""
    return frame * scene.render.frame_map_new / scene.render.frame_map_old


def _evaluated(scene, frame, *objs):
    """World matrices at animation-time `frame` from this scene's own depsgraph. Only the active
    scene's depsgraph writes back to the original objects, so reading obj.matrix_world after
    frame_set on the other scene returns stale values."""
    f = _scene_frame(scene, frame)
    scene.frame_set(math.floor(f), subframe=f - math.floor(f))
    dg = scene.view_layers[0].depsgraph
    return [o.evaluated_get(dg).matrix_world.copy() for o in objs]


def _screen_to_camera(scene, cam, sx, sy, depth):
    """Camera-space point at `depth` metres in front of the lens, at screen (sx, sy)."""
    corners = [Vector(v) for v in cam.data.view_frame(scene=scene)]
    xs = [v.x for v in corners]
    ys = [v.y for v in corners]
    d0 = -corners[0].z
    x = min(xs) + sx * (max(xs) - min(xs))
    y = min(ys) + sy * (max(ys) - min(ys))
    return Vector((x * depth / d0, y * depth / d0, -depth))


def _override_tee(linked, holder, scene, label, colorway):
    """One fully editable override of the tee collection, instanced under `holder`."""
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
    for o in ov.all_objects:
        ref = o.override_library.reference.name if o.override_library else o.name
        if ref == ASSET_MANNEQUIN:
            o.hide_viewport = True
            o.hide_render = True
        o.name = f"{label} | {ref.split(' | ')[0]}"
    for c in ov.children_recursive:
        c.name = f"{label} | {c.override_library.reference.name if c.override_library else c.name}"
    ov.name = f"{label} | {ASSET_COLLECTION}"
    return ov, tee


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------

def _animate(pivot, t, fmt, scene, cam, rig):
    side = fmt["sides"].get(t["side"], t["side"])
    mirror = -1.0 if side < 0 else 1.0
    hx, hy = fmt["hold"][side]
    keep = scene.frame_current
    prev = None
    lean = t.get("lean", 1)
    star = t.get("profile") == "star"
    for (df, place, yaw, pitch, roll, sc) in (STAR_KEYS if star else KEYS):
        if place[0] == "via" and fmt.get("via") is None:
            continue
        f = t["cross"] + df
        cam_m, rig_m = _evaluated(scene, f, cam, rig)
        rig_inv = rig_m.inverted()

        kind = place[0]
        if kind == "far":
            p_cam = _screen_to_camera(scene, cam, 0.5 + (hx - 0.5) * 0.5, hy - 0.06, place[1])
        elif kind in ("pull", "hold"):
            drift = 0.0 if kind == "pull" else 0.01 * mirror
            p_cam = _screen_to_camera(scene, cam, hx + drift, hy + 0.005, fmt["depth"] * place[1])
        elif kind == "pass":
            px, py, pd = fmt["pass_"]
            p_cam = _screen_to_camera(scene, cam, 0.5 + (px - 0.5) * mirror, py, pd)
        elif kind in ("via", "fly"):
            r, u, d = fmt["via" if kind == "via" else "fly_in"]
            p_cam = Vector((r * mirror, u, -d))
        else:
            r, u, d = OVER_TOP[df] if side == 0 else place[1:]
            p_cam = Vector((r * mirror if side else r, u, -d))
        p_local = rig_inv @ (cam_m @ p_cam)

        # Yaw that turns the tee's front (-Y in the asset) toward the lens, in rig space.
        # The facing angle is unwrapped against the previous key; the authored yaw is
        # already continuous (-200 .. 310), so the spin keeps its direction and amount.
        to_cam = rig_inv @ cam_m.translation - p_local
        face = math.atan2(to_cam.x, -to_cam.y)
        if prev is not None:
            face += round((prev - face) / (2 * math.pi)) * 2 * math.pi
        prev = face
        # The star is on one side only, so star keys are never mirrored.
        z = face + (1.0 if star else mirror) * math.radians(yaw)

        pivot.location = p_local
        pivot.rotation_euler = Euler((math.radians(pitch), lean * mirror * math.radians(roll), z), "XYZ")
        pivot.scale = (SCALE * sc,) * 3
        for path in ("location", "rotation_euler", "scale"):
            pivot.keyframe_insert(path, frame=f)
    scene.frame_set(keep)

    for fc in _fcurves(pivot):
        fc.extrapolation = "CONSTANT"  # scale 0 before and after: hidden outside the pass
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        if fc.data_path == "scale":
            fc.keyframe_points[-2].interpolation = "LINEAR"  # snap out once behind the lens
        fc.update()


def build():
    _remove_previous()
    rig = bpy.data.objects[RIG]
    linked = _linked_tee_collection()

    root = bpy.data.collections.new(ROOT)
    root["Built by"] = "scripts/build_superstar_008_shaka_tee_pass.py"
    link_set = bpy.data.collections.new(LINK_SET)

    format_colls = {}
    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        scene.collection.children.link(root)
        fcoll = bpy.data.collections.new(f"{PREFIX}{fname}")
        root.children.link(fcoll)
        format_colls[fname] = fcoll

    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        cam = bpy.data.objects[fmt["camera"]]
        for t in TEES:
            label = f"{PREFIX}{t['name']} • {fname}"
            holder = bpy.data.collections.new(label)
            format_colls[fname].children.link(holder)
            ov, tee = _override_tee(linked, holder, scene, label, t["colorway"])
            link_set.children.link(ov)

            # Pivot at the tee's bounding-box centre, so it turns about its own middle.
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
            _animate(pivot, t, fmt, scene, cam, rig)

        for t in TEES:
            scene.timeline_markers.new(f"{PREFIX}{t['name']} crosses the lens", frame=round(_scene_frame(scene, t["cross"])))

    # Each scene sees only its own format's tees.
    for fname, fmt in FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        for vl in scene.view_layers:
            root_lc = vl.layer_collection.children[ROOT]
            for other, coll in format_colls.items():
                root_lc.children[coll.name].exclude = other != fname

    # Product suns, light-linked to the tees only.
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

    return {"tees": [t["name"] for t in TEES],
            "frames": (min(t["cross"] for t in TEES) + KEYS[0][0], max(t["cross"] for t in TEES) + KEYS[-1][0])}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    print("Tee pass built:", build())
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()


if __name__ == "__main__":
    main()
