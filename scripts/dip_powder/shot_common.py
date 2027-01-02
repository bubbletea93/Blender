"""Scaffolding every dip-powder shot shares: linked library, jars, camera rig, saving."""

import bpy

import dip_style as d

# Where each jar's cap sits, in that jar's own units (seam height, height of the lid's middle).
LID_MIDDLE = {"MNS": 1.53, "Pyramid": 1.25, "OPI": 1.41, "DND": 1.48}
SCALE = {"MNS": 1.0, "Pyramid": 1.08, "OPI": 1.0, "DND": 1.02}


class Shot:
    """An empty shot file with the shared set linked in, ready for its own action."""

    def __init__(self, number, stage, lights):
        self.number = number
        self.slug, self.first, self.last = d.SHOTS[number]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        sc = self.scene = bpy.context.scene
        d.apply_style(sc, number)
        sc.name = f"DIP_{number:02}_{self.slug}"
        sc.frame_start, sc.frame_end = self.first, self.last
        sc.render.filepath = f"//../renders/{d.shot_path(number).stem}/frames/frame_"
        with bpy.data.libraries.load(str(d.LIBRARY), link=True) as (src, dst):
            dst.collections = list(src.collections)
            dst.worlds = list(src.worlds)
            dst.materials = list(src.materials)
            dst.node_groups = ["Mesh gradient", "Mesh gradient, all round"]
        self.lib, self.nodes = {c.name: c for c in dst.collections}, {}
        self.shelf = {}                                     # the worlds' pieces: linked one by one, when a shot uses them
        for path in d.linked(number)[1:]:
            with bpy.data.libraries.load(str(path), link=True) as (src, own):
                if path in d.WORLD.values():
                    self.shelf |= dict.fromkeys(src.collections, path)
                    continue
                own.collections, own.node_groups = list(src.collections), [g for g in src.node_groups if g.startswith("Powder ")]
            self.lib |= {c.name: c for c in own.collections}
            self.nodes |= {g.name: g for g in own.node_groups}
        self.mat = {m.name: m for m in dst.materials}
        self.worlds = {w.name: w for w in dst.worlds}
        self.gradient, self.gradient_round = dst.node_groups
        for name in (stage, *lights) if stage else lights:
            sc.collection.children.link(self.lib[name])
        self.controls = self._collection("CONTROLS")
        self.action = self._collection("ACTION")
        self.light = self._collection("SHOT LIGHTS")

    def _collection(self, name):
        c = bpy.data.collections.new(name)
        self.scene.collection.children.link(c)
        return c

    # ---- building blocks
    def empty(self, name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.3, kind="PLAIN_AXES", controls=False):
        o = d.new_object(name, None, self.controls if controls else self.action, parent, loc, rot)
        o.empty_display_size, o.empty_display_type = size, kind
        return o

    def instance(self, name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, label=None):
        if name not in self.lib:
            with bpy.data.libraries.load(str(self.shelf[name]), link=True) as (src, own):
                own.collections = [name]
            self.lib[name] = own.collections[0]
        o = self.empty(label or name, parent, loc, rot, 0.2)
        o.instance_type, o.instance_collection = "COLLECTION", self.lib[name]
        o.scale = (scale,) * 3
        return o

    def jar(self, brand, loc=(0, 0, 0), turn=0.0, name=None, powder=True):
        """Jar control empty plus a lid control whose origin is the middle of the cap, on the jar's axis."""
        root = self.empty(name or f"JAR {brand}", None, loc, (0, 0, turn), 1.3, "CIRCLE")
        self.instance(f"Jar_{brand}", root, label=f"{root.name} glass")
        if powder:
            fill = self.instance(f"Powder_{brand}", root, label=f"{root.name} powder")
            if brand in d.PIGMENT_IN.get(self.number, {}):
                self.repaint(fill, d.PIGMENT_IN[self.number][brand])
        z = LID_MIDDLE[brand] * SCALE[brand]
        cap = self.empty(f"LID {root.name[4:]}", root, (0, 0, z), size=1.15, kind="CIRCLE")
        self.instance(f"Lid_{brand}", cap, (0, 0, -z), label=f"{root.name} cap")
        return root, cap

    def repaint(self, fill, rgb):
        """The colours round a jar tint its powder. This shot gets its own copy of the material, so the shade on screen stays true."""
        src, name, root = fill.instance_collection.objects[0], fill.name, fill.parent
        bpy.data.objects.remove(fill)
        o = d.new_object(name, src.data, self.action, root)
        o.matrix_basis = src.matrix_world
        m = src.data.materials[0].copy()
        m.name = f"{name}, true shade here"
        next(n for n in m.node_tree.nodes if n.type == "VECT_MATH").inputs[0].default_value = d.linear(rgb)
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = m

    def ramp(self, keys):
        return d.speed_ramp(self.controls, keys)

    def key(self, o, path, keys, index=-1):
        """Plain eased keyframes: keys = [(frame, value)]."""
        for f, v in keys:
            if index >= 0:
                getattr(o, path)[index] = v
            else:
                setattr(o, path, v)
            o.keyframe_insert(path, index=index, frame=f)
        smooth_keys(o)

    def sweep(self, name, keys, radius=7.0, z=2.6, size=(0.9, 5.0), power=260, center=(0, 0, 1.0), color=(1, 0.98, 0.97), feather=None):
        """A strip light that circles the jar, so its reflection glides across lid and glass.

        keys = [(frame, azimuth in degrees)]; 0 is the camera side, negative is screen left.
        """
        pivot = self.empty(f"{name} pivot", None, center, size=0.5, kind="SINGLE_ARROW")
        L = bpy.data.lights.new(name, "AREA")
        L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", *size, power, color
        if feather:
            d.feathered(L, feather)
        o = d.new_object(name, L, self.light, pivot, (0, -radius, z - center[2]), d.aim((0, -radius, z - center[2]), (0, 0, 0)))
        o.visible_camera = False
        self.key(pivot, "rotation_euler", [(f, a * 0.0174532925) for f, a in keys], 2)
        return o

    def match(self, name, loc, parent=None):
        """Marks what a cut is framed on. check_shots.py compares the camera on both sides relative to it."""
        return self.empty(name, parent, tuple(loc), size=0.12, kind="SPHERE", controls=True)

    def camera(self, keys, focus=None, fstop=0.22):
        """keys = [(frame, eye, aim, lens, roll)]. Camera moves stay on output time.

        CAM_EYE carries the camera, CAM_AIM is what it looks at, CAM_FOCUS sets the focal plane.
        focus = [(frame, point)], or None to focus on the aim point.
        """
        eye = self.empty("CAM_EYE", controls=True, kind="CONE")
        at = self.empty("CAM_AIM", controls=True, kind="SPHERE", size=0.15)
        track = eye.constraints.new("TRACK_TO")
        track.target, track.track_axis, track.up_axis = at, "TRACK_NEGATIVE_Z", "UP_Y"
        data = bpy.data.cameras.new("DIP camera")
        cam = d.new_object("CAMERA", data, self.controls, eye)
        data.clip_start, data.clip_end = 0.02, 300
        for f, e, a, lens, roll in keys:
            eye.location, at.location, data.lens = e, a, lens
            cam.rotation_euler = (0, 0, roll * 0.0174532925)
            eye.keyframe_insert("location", frame=f)
            at.keyframe_insert("location", frame=f)
            data.keyframe_insert("lens", frame=f)
            cam.keyframe_insert("rotation_euler", index=2, frame=f)
        target = at
        if focus is not None:
            target = self.empty("CAM_FOCUS", controls=True, kind="CUBE", size=0.08)
            for f, p in focus:
                target.location = p
                target.keyframe_insert("location", frame=f)
        data.dof.use_dof = fstop is not None
        data.dof.focus_object = target
        if hasattr(fstop, "__len__"):
            for f, v in fstop:
                data.dof.aperture_fstop = v
                data.dof.keyframe_insert("aperture_fstop", frame=f)
        elif fstop is not None:
            data.dof.aperture_fstop = fstop
        data.dof.aperture_blades = 9
        for owner in (eye, at, cam, data, target):
            smooth_keys(owner)
        self.scene.camera = cam
        self.cam = cam
        return cam

    def mark(self, **frames):
        for name, f in frames.items():
            self.scene.timeline_markers.new(name.replace("_", " "), frame=f)

    def save(self, review):
        """Saved so it opens through the camera in Material Preview, on the frame worth looking at first."""
        self.scene["Review frame"] = review
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    view = area.spaces.active
                    view.shading.type = "MATERIAL"
                    view.shading.use_scene_lights = view.shading.use_scene_world = True
                    view.overlay.show_overlays = False
                    if view.region_3d:
                        view.region_3d.view_perspective = "CAMERA"
        self.scene.frame_set(review)
        path = d.shot_path(self.number)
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
