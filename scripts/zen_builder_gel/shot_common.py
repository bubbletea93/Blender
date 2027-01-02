"""Scaffolding every ZEN shot shares: linked library, camera rig, saving."""

import bpy
from mathutils import Matrix, Vector

import zen_style as z


class Shot:
    """An empty shot file with the shared set linked in, ready for its own action."""

    def __init__(self, number):
        self.number = number
        self.slug, self.first, self.last = z.SHOTS[number]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        sc = self.scene = bpy.context.scene
        z.apply_style(sc)
        sc.name = f"ZEN_{number:02}_{self.slug}"
        sc.frame_start, sc.frame_end = self.first, self.last
        sc.render.filepath = f"//../renders/{z.shot_path(number).stem}/frames/frame_"
        with bpy.data.libraries.load(str(z.LIBRARY), link=True) as (src, dst):
            dst.collections = list(src.collections)
            dst.worlds = list(src.worlds)
            dst.materials = [m for m in src.materials if m.split("_")[0] in ("Gel", "Jelly", "Nail") or m in ("Gel bubble", "Magnolia petal", "Magnolia bark", "Bare nail")]
        self.lib = {c.name: c for c in dst.collections}
        self.mat = {m.name: m for m in dst.materials}
        sc.world = dst.worlds[0]
        for name in ("ZEN_sweep", z.light_rig(number)):
            sc.collection.children.link(self.lib[name])
        self.controls = self._collection("CONTROLS")
        self.action = self._collection("ACTION")

    def _collection(self, name):
        c = bpy.data.collections.new(name)
        self.scene.collection.children.link(c)
        return c

    # ---- building blocks
    def empty(self, name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.3, kind="PLAIN_AXES", controls=False):
        o = z.new_object(name, None, self.controls if controls else self.action, parent, loc, rot)
        o.empty_display_size, o.empty_display_type = size, kind
        return o

    def instance(self, name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, label=None):
        o = self.empty(label or name, parent, loc, rot, 0.2)
        o.instance_type, o.instance_collection = "COLLECTION", self.lib[name]
        o.scale = (scale,) * 3
        return o

    def jar(self, shade=z.HERO, lid=True, fill=False, name=None):
        """Jar control empty. The lid hangs off its own control, whose origin is the lid's seat."""
        root = self.empty(name or f"JAR {shade:02}", size=1.8, kind="CIRCLE")
        self.instance("ZEN_base", root)
        if fill:
            self.instance(f"Fill_{shade:02}", root)
        cap = None
        if lid:
            cap = self.empty(f"LID {shade:02}", root, (0, 0, 1.085), size=1.5, kind="CIRCLE")
            self.instance("ZEN_cap", cap, (0, 0, -1.085))
            self.instance(f"Lid_{shade:02}", cap, (0, 0, -1.085))
        return root, cap

    def ramp(self, keys):
        self.speed = z.speed_ramp(self.controls, keys)
        return self.speed

    def source(self, frame):
        """Performance time shown at an output frame."""
        return z.fcurve_of(self.speed, '["source_frame"]').evaluate(frame)

    def match(self, name, loc):
        """Marks what a cut is framed on. check_shots.py compares the camera on both sides relative to it."""
        return self.empty(name, loc=tuple(loc), size=0.12, kind="SPHERE", controls=True)

    def camera(self, keys, focus=None, fstop=0.35):
        """keys = [(frame, eye, aim, lens, roll)]. Camera moves stay on output time.

        CAM_EYE carries the camera, CAM_AIM is what it looks at, CAM_FOCUS sets the focal plane.
        focus = [(frame, point)], or None to focus on the aim point.
        """
        eye = self.empty("CAM_EYE", controls=True, kind="CONE")
        at = self.empty("CAM_AIM", controls=True, kind="SPHERE", size=0.15)
        track = eye.constraints.new("TRACK_TO")
        track.target, track.track_axis, track.up_axis = at, "TRACK_NEGATIVE_Z", "UP_Y"
        data = bpy.data.cameras.new("ZEN camera")
        cam = z.new_object("CAMERA", data, self.controls, eye)
        data.clip_start, data.clip_end = 0.02, 300
        for f, e, a, lens, roll in keys:
            eye.location, at.location, data.lens = e, a, lens
            cam.rotation_euler = (0, 0, roll * 0.0174532925)
            eye.keyframe_insert("location", frame=f)
            at.keyframe_insert("location", frame=f)
            data.keyframe_insert("lens", frame=f)
            cam.keyframe_insert("rotation_euler", index=2, frame=f)
        if focus is None:
            target = at
        else:
            target = self.empty("CAM_FOCUS", controls=True, kind="CUBE", size=0.08)
            for f, p in focus:
                target.location = p
                target.keyframe_insert("location", frame=f)
        data.dof.use_dof = fstop is not None
        data.dof.focus_object = target
        if fstop is not None:
            if hasattr(fstop, "__len__"):
                for f, v in fstop:
                    data.dof.aperture_fstop = v
                    data.dof.keyframe_insert("aperture_fstop", frame=f)
            else:
                data.dof.aperture_fstop = fstop
        data.dof.aperture_blades = 7
        for owner in (eye, at, cam, data, target):
            smooth_keys(owner)
        self.scene.camera = cam
        self.cam = cam
        return cam

    def mark(self, **frames):
        for name, f in frames.items():
            self.scene.timeline_markers.new(name.replace("_", " "), frame=f)

    def save(self, review):
        self.scene["Review frame"] = review
        self.scene.frame_set(review)
        path = z.shot_path(self.number)
        bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, relative_remap=True)
        print("SHOT SAVED", path.name, path.stat().st_size // 1024, "KB", flush=True)


def smooth_keys(owner):
    ad = owner.animation_data
    if not (ad and ad.action):
        return
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            for fc in bag.fcurves if bag else ():
                fc.auto_smoothing = "CONT_ACCEL"
                for k in fc.keyframe_points:
                    k.interpolation = "BEZIER"
                    k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
                fc.update()


def compatible_eulers(matrices):
    """Euler triples without 360-degree flips between neighbouring samples."""
    out, prev = [], None
    for m in matrices:
        e = m.to_euler("XYZ", prev) if prev else m.to_euler("XYZ")
        out.append(tuple(e))
        prev = e
    return out
