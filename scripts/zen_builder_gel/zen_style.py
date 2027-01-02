"""ZEN Japanese builder gel ad: the look, the measured product data and shared helpers.

Everything that has to stay identical across the six shots lives here, so a style
change is made once. Written guide: notes/zen_builder_gel_style_and_shots.md

Units: 1 Blender unit = 2 cm (scale_length 0.02), so the jar's radius is 1.5 units.
"""

import math
from math import cos, exp, pi, radians, sin, sqrt
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parents[2]
LIBRARY = REPO / "assets/products/zen_builder_gel.blend"
TEXTURES = REPO / "textures/products/zen_builder_gel"
SCENES = REPO / "scenes"
HAND_SOURCE = REPO / "assets/props/community/female_hand_scan/source/jul_hand.fbx"

FPS = 30
HERO = 6  # Yoshino Cherry. Change this, then rebuild the library and all six shots, to star another shade.

# Gel colour as sRGB 0-255, measured from the brand's jar and swatch photos.
SHADES = {
    1: ("Sand", (238, 193, 192)),
    2: ("Stone", (252, 203, 207)),
    3: ("Maple Leaf", (247, 170, 158)),
    4: ("Apricot Blossom", (235, 177, 168)),
    5: ("Oriental Poppy", (243, 156, 157)),
    6: ("Yoshino Cherry", (255, 145, 141)),
    7: ("Cherry Blossom", (244, 232, 226)),
    8: ("Camellia", (231, 156, 167)),
    9: ("Red Dragon", (247, 180, 186)),
    10: ("Wisteria", (229, 183, 212)),
    11: ("Bamboo", (237, 241, 241)),
    12: ("Water Drop", (240, 240, 240)),
}

# Shot name, first frame, last frame. Frame numbers are absolute on the 0-719 timeline (24 seconds).
SHOTS = {
    1: ("petal_spin", 0, 125),
    2: ("gel_nudge", 126, 197),
    3: ("brush_lift", 198, 319),
    4: ("nail", 320, 485),
    5: ("tones", 486, 581),
    6: ("collection", 582, 719),
}


def light_rig(shot):
    """Shots 5 and 6 fill a set wider than one jar. In 6 no branch may shade the hero jar, because 5 cuts to it."""
    return {5: "ZEN_light_wide", 6: "ZEN_light_rows"}.get(shot, "ZEN_light")


def shot_path(i):
    return SCENES / f"zen_builder_gel_{i:02}_{SHOTS[i][0]}.blend"


def linear(rgb):
    """sRGB 0-255 to scene-linear."""
    return tuple((c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)


# ---------------------------------------------------------------- scene settings
def apply_style(sc):
    """Render, colour and unit settings shared by the library and every shot."""
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.02
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
    r.fps, r.fps_base = FPS, 1
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "16"
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.4
    r.use_persistent_data = True
    c = sc.cycles
    c.device = "GPU"
    c.samples = 256
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.01
    c.use_denoising = True
    c.max_bounces = 12
    c.transmission_bounces = 12
    c.transparent_max_bounces = 12
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 6
    v = sc.view_settings
    v.view_transform = VIEW[0]
    v.look = VIEW[1]
    v.exposure = VIEW[2]


VIEW = ("Khronos PBR Neutral", "None", 0.0)


# ---------------------------------------------------------------- materials
def material(name, color, rough=0.4, metal=0.0, coat=0.0, coat_rough=0.1, ior=1.47, **sockets):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color[:3], 1)
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color[:3], 1)
    b["Roughness"].default_value = rough
    b["Metallic"].default_value = metal
    b["Coat Weight"].default_value = coat
    b["Coat Roughness"].default_value = coat_rough
    b["IOR"].default_value = ior
    for k, v in sockets.items():
        b[k.replace("_", " ")].default_value = v
    return m


# ---------------------------------------------------------------- geometry
def new_mesh(name, verts, faces, mats=(), smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats if isinstance(mats, (list, tuple)) else [mats]:
        me.materials.append(m)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return me


def new_object(name, data, collection, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    collection.objects.link(o)
    o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def lathe(name, profile, mats, seg=192, uv=None):
    """Revolve (radius, z) pairs about Z. uv=(z0, z1) lays the mesh out as a wrap, seam at the back."""
    verts, faces, poles = [], [], []
    rows = []
    for r, z in profile:
        if r < 1e-6:
            rows.append([len(verts)])
            verts.append((0, 0, z))
        else:
            rows.append(list(range(len(verts), len(verts) + seg)))
            # k=0 sits at the back (+Y) so the wrap's seam never faces camera
            verts += [(r * sin(2 * pi * k / seg - pi), -r * cos(2 * pi * k / seg - pi), z) for k in range(seg)]
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                faces.append((a[0], b[j], b[k]))
            elif len(b) == 1:
                faces.append((a[k], a[j], b[0]))
            else:
                faces.append((a[k], a[j], b[j], b[k]))
    me = new_mesh(name, verts, faces, mats)
    if uv:
        layer = me.uv_layers.new(name="Wrap")
        for p in me.polygons:
            ks = [me.loops[i].vertex_index % seg for i in p.loop_indices]
            wrap = max(ks) - min(ks) > seg / 2
            for i, k in zip(p.loop_indices, ks):
                z = verts[me.loops[i].vertex_index][2]
                layer.data[i].uv = ((k + (seg if wrap and k < seg / 2 else 0)) / seg, (z - uv[0]) / (uv[1] - uv[0]))
    return me


# ---------------------------------------------------------------- animation
def smoothstep(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def fcurve_of(owner, path, index=-1):
    """The F-curve on an ID's active action, across Blender's layered actions."""
    ad = owner.id_data.animation_data
    act = ad.action
    if hasattr(act, "layers") and len(act.layers):
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                for fc in bag.fcurves if bag else ():
                    if fc.data_path == path and (index < 0 or fc.array_index == index):
                        return fc
    for fc in getattr(act, "fcurves", ()):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            return fc


def speed_ramp(collection, keys):
    """The shot's one timing control: SPEED_RAMP["source_frame"], keyed on output frames.

    Its slope is the playback speed. Every subject channel reads it through a driver,
    so reshaping this single curve re-times the whole performance. Cameras do not.
    """
    e = bpy.data.objects.new("SPEED_RAMP", None)
    collection.objects.link(e)
    e.empty_display_type = "SINGLE_ARROW"
    e.empty_display_size = 0.6
    e.location = (-4, 3, 0)
    e["source_frame"] = 0.0
    e.id_properties_ui("source_frame").update(description="Performance time. The slope of this curve is the speed: steep is fast, shallow is slow motion.")
    for frame, src in keys:
        e["source_frame"] = float(src)
        e.keyframe_insert('["source_frame"]', frame=frame)
    fc = fcurve_of(e, '["source_frame"]')
    for k in fc.keyframe_points:
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.auto_smoothing = "CONT_ACCEL"
    fc.extrapolation = "LINEAR"
    fc.update()
    return e


def drive(owner, path, ramp, samples, index=-1, interpolation="BEZIER"):
    """Drive a channel from the ramp. samples = [(source_frame, value), ...], stored as an editable response curve."""
    fc = owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = "AVERAGE"
    v = d.variables.new()
    v.name = "source_frame"
    v.targets[0].id = ramp
    v.targets[0].data_path = '["source_frame"]'
    fc.keyframe_points.clear()  # a new driver curve is born with keys at (0, 0) and (1, 1)
    fc.keyframe_points.add(len(samples))
    for k, (x, y) in zip(fc.keyframe_points, samples):
        k.co = (x, y)
        k.interpolation = interpolation
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.extrapolation = "CONSTANT"
    fc.update()
    return fc


def drive_transform(o, ramp, samples):
    """samples = [(source_frame, location, euler_radians, scale or None), ...]"""
    for c in range(3):
        drive(o, "location", ramp, [(s[0], s[1][c]) for s in samples], c)
        drive(o, "rotation_euler", ramp, [(s[0], s[2][c]) for s in samples], c)
        if samples[0][3] is not None:
            drive(o, "scale", ramp, [(s[0], s[3][c] if hasattr(s[3], "__len__") else s[3]) for s in samples], c)


def flipbook(o, frames, ramp):
    """Bake shapes as absolute shape keys played by the ramp.

    frames = [(source_frame, [vertex coordinates]), ...]. The motion stays inside the
    .blend, needs no cache, and blurs correctly at any ramp speed.
    """
    import numpy as np

    o.shape_key_add(name=f"src {frames[0][0]:g}")
    for f, _ in frames[1:]:
        o.shape_key_add(name=f"src {f:g}")
    key = o.data.shape_keys
    for block, (_, co) in zip(key.key_blocks, frames):
        block.data.foreach_set("co", np.asarray(co, dtype=np.float32).ravel())
        block.interpolation = "KEY_CARDINAL"
    key.use_relative = False
    times = [b.frame for b in key.key_blocks]
    drive(key, "eval_time", ramp, [(f, t) for (f, _), t in zip(frames, times)], interpolation="LINEAR")
    return key


def aim(eye, at, roll=0.0):
    q = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    q.rotate_axis("Z", radians(roll))
    return q
