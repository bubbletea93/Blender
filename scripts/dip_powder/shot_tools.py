"""Small helpers that several shots use: node groups on linked meshes, taking turns on screen, the dusting brush, soft lamps."""

import bpy
from mathutils import Matrix, Vector

import dip_style as d
from shot_common import smooth_keys


def behave(o, group, **values):
    """Give an object one of the powder's node groups and set its inputs. Hands back the inputs and their paths by name."""
    m = o.modifiers.new(group.name, "NODES")
    m.node_group = group
    face = {q.name: q.identifier for q in group.interface.items_tree if q.in_out == "INPUT" and q.name != "Geometry"}
    inputs = {k: getattr(m.properties.inputs, i) for k, i in face.items()}
    for k, v in values.items():
        inputs[k.replace("_", " ")].value = v
    return inputs, {k: f'modifiers["{m.name}"].properties.inputs.{i}.value' for k, i in face.items()}


def show_from(o, first, last=None, flip=False):
    """Visible only from one frame on, up to another, or in between. flip = hidden there and visible everywhere else."""
    keys = [(-10, first is not None)] + [(first, False)] * (first is not None) + ([] if last is None else [(last + 1, True)])
    for f, hide in keys:
        for path in ("hide_render", "hide_viewport"):
            setattr(o, path, hide != flip)
            o.keyframe_insert(path, frame=f)
    for fc in d.curves(o):
        for k in fc.keyframe_points if fc.data_path.startswith("hide") else ():
            k.interpolation = "CONSTANT"


def glide(t):
    """From 0 to 1, soft at both ends."""
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def pose_of(eye, at):
    return Matrix.Translation(eye) @ (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_matrix().to_4x4()


def hold_brush(s, keys):
    """keys = [(frame, where the tips are, which way the brush points)]."""
    o = s.instance("Dusting brush", label="BRUSH")
    o.rotation_mode = "QUATERNION"
    last = None
    for f, tips, way in keys:
        way = Vector(way).normalized()
        q = way.to_track_quat("Z", "Y")
        if last and last.dot(q) < 0:
            q.negate()
        last = q
        o.location, o.rotation_quaternion = Vector(tips) - way * 0.95, q
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_quaternion", frame=f)
    smooth_keys(o)
    return o


BRUSH_PASS = [(550, 0.34, -0.10, 3.2), (555, 0.52, 0.17, 1.15), (562, 0.30, 1.22, 1.25)]      # frame, right, up, away from the lens: the same in both shots


def across_lens(view):
    """The brush sweeps right past the lens and covers the picture on the cut."""
    way = view.to_3x3() @ Vector((0.93, 0.36, -0.05))
    return [(f, view @ Vector((x, y, -away)), way) for f, x, y, away in BRUSH_PASS]


def lens_light(s):
    """A small lamp on the camera while the brush passes it, so the hair stays white. The hand is too far away to feel it."""
    L = bpy.data.lights.new("Brush light", "AREA")
    L.shape, L.size = "DISK", 1.6
    o = d.new_object("Brush light", L, s.light, s.cam, (0, 0, 0.35))
    o.visible_camera = o.visible_glossy = o.visible_transmission = False
    s.key(L, "energy", [(545, 0), (550, 5), (553, 9), (557, 9), (562, 0)])


def half_flats(s):
    """The neutral flats at half strength. At full strength, which metal lids need, they draw dark lines on nails and on the dish's rim."""
    flats = d.new_object("Neutral flats, half", s.lib["FLOAT_flats"].objects[0].data, s.light, None, (0, 0, 0.9))
    flats["amount"] = 0.45
    flats.visible_camera = flats.visible_diffuse = flats.visible_shadow = flats.visible_volume_scatter = False
    return flats


def soft_fill(s):
    """Up this close the jar shots' fill would wash out the skin. This is a third of it, from one side."""
    L = bpy.data.lights.new("Soft fill", "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", 7.0, 5.0, 430, (1.0, 0.985, 0.97)
    o = d.new_object("Soft fill", L, s.light, None, (4.5, -10.0, 4.0), d.aim((4.5, -10.0, 4.0), (0, 0, 0.8)))
    o.visible_camera = o.visible_glossy = o.visible_transmission = False
