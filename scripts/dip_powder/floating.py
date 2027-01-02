"""The floating look: jars that hang in mid-air in front of a mesh gradient, with the shade's name beside them.

The motion follows our own Lapohka shot 1: rise past the mark and settle, lean a little further while it hangs,
then swing through to the other side as it spins. It is written once here for the four brand shots, so every cut
lands in the middle of one continuous move.
"""

from math import cos, pi, radians, sin

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import backdrop
import dip_style as d
from shot_common import Shot

BRAND = {2: "Pyramid", 3: "OPI", 4: "DND", 5: "MNS"}
# Centre and radius of the lower edge of each lid: the circle every cut is matched on, in film units.
LOWER_RIM = {"Pyramid": (1.048 * 1.08, 1.08), "OPI": (1.2289, 1.0), "DND": (1.161 * 1.02, 1.015), "MNS": (1.229, 1.0)}
MIDDLE = {"Pyramid": 0.79, "OPI": 0.80, "DND": 0.91, "MNS": 0.86}      # half the height of each closed jar
A = Vector((0, 0, 1.229))                    # where that circle hangs in space

# Height over the anchor, lean to the side and lean to the lens, by frame.
RISE = [(68, -4.2), (75, -3.25), (81, -0.86), (87, 0.10), (97, -0.035), (110, 0.05), (123, -0.01), (135, 0.055), (150, -0.045), (166, 0.05), (181, -0.02), (195, 0.055), (210, -0.045), (226, 0.05), (241, -0.02), (255, 0.055), (270, -0.04), (283, 0.03), (296, 0.0), (330, 0.0)]
ROLL = [(68, 3), (75, 4), (87, 8.5), (100, 10.5), (120, 13), (129, 15.5), (135, 5), (142, -7.5), (150, -8.5), (166, -8), (181, -10.5), (189, -13), (195, -3), (202, 8), (210, 9), (226, 8.5), (241, 11), (249, 13), (255, 4), (262, -7), (271, -8), (284, -5.5), (294, -1.2), (303, 0), (330, 0)]
PITCH = [(68, -10), (75, -9), (87, -4), (104, 2), (122, 5), (135, 3), (150, 1), (166, 4), (181, 6), (195, 4), (210, 7), (226, 6), (241, 4), (255, 3), (271, 5), (285, 3), (298, 0), (330, 0)]
# One turn per cut, with our Lapohka bottle's speed ramp: creep, burst, long soft landing. Frames count from the cut.
CUT = {3: 135, 4: 195, 5: 255}
SPIN = [(-13, 5), (-5, 56), (0, 180), (5, 306), (11, 349), (22, 357)]
# The camera round the anchor, in lid radii: frame, azimuth, height, distance, aim, lens. The aim's first number slides the
# picture sideways: the jar gives way to the name beside it, and is back in the middle at every cut.
CAM = [(60, -9, -5, 17.6, (0.30, 0, -0.40), 85), (75, -8, -3, 17.4, (0.34, 0, -0.40), 85), (92, -6, 4, 16.8, (0.44, 0, -0.40), 85), (122, 3, 7, 16.0, (0.44, 0, -0.40), 85), (135, 0, 3, 12.6, (0, 0, -0.30), 85),
       (149, -6, 4, 16.8, (-0.44, 0, -0.40), 85), (181, 5, 7, 16.0, (-0.44, 0, -0.40), 85), (195, 0, 3, 12.6, (0, 0, -0.28), 85), (209, -6, 7, 16.8, (0.44, 0, -0.40), 85), (241, 4, 5, 16.0, (0.44, 0, -0.40), 85),
       (255, 0, 3, 12.6, (0, 0, -0.30), 85), (269, -6, 4, 16.8, (-0.44, 0, -0.40), 85), (291, -4, 7, 15.4, (-0.44, 0, -0.34), 85), (300, -13, 28, 8.0, (0, -0.1, 0.30), 90), (306, -12, 13, 9.2, (0, -0.1, 0.141), 95), (318, -9, 6, 10.7, (0, -0.1, 0.001), 95), (330, -8, 5, 10.9, (0, -0.1, 0.0), 95)]

# The tables above are written for two seconds a shot. Each of the four rests HELD frames longer, so there is time to look: from
# frame REST on everything happens that much later. Up to 20 frames into the shot and after REST nothing changes, so the cuts stay
# as they are; STAY says what the jar and the camera do in between, at the pace they had: rise, roll, pitch, spin, camera
# (azimuth, height, distance). Its frames are the shot's own.
HELD = 30
REST = {2: 110, 3: 170, 4: 230, 5: 284}
STAY = {
    2: ([(97, -0.035), (112, 0.05), (127, -0.05)], [(102, 10.6), (118, 6.9)], [(103, 1.4), (117, -0.8)], [(103, -1.6), (118, -6.0)],
        [(104, -3.0, 7.0, 16.6), (113, -2.1, 8.3, 16.8), (122, -2.0, 7.4, 16.9), (131, -1.5, 6.0, 16.8)]),
    3: ([(165, 0.05), (179, -0.045), (192, 0.062)], [(160, -8.1), (183, -11.0), (198, -7.8)], [(161, 2.1), (182, 1.4)], [(162, -1.5), (184, -3.6)],
        [(164, -3.1, 6.1, 16.8), (173, -2.4, 6.6, 17.0), (182, -1.9, 5.9, 17.1), (191, -1.0, 5.8, 16.8)]),
    4: ([(225, 0.05), (239, -0.045), (252, 0.062)], [(220, 8.6), (243, 11.2), (258, 8.3)], [(228, 7.4), (244, 4.6), (255, 5.9)], [(222, -1.5), (244, -3.6)],
        [(224, -3.3, 7.5, 16.7), (233, -2.5, 8.4, 16.8), (242, -2.1, 8.0, 17.0), (251, -1.4, 7.1, 16.8)]),
    5: ([(285, 0.045), (302, -0.05)], [(280, -7.4), (293, -9.6)], [(281, 4.5), (293, 5.8)], [(281, -1.8), (293, -4.2)],
        [(283, -4.5, 4.4, 16.8), (291, -4.1, 4.0, 17.0), (298, -4.6, 3.8, 17.1), (306, -4.9, 4.1, 16.9)]),
}


def span(n):
    return d.SHOTS[n][1:]


def around(at, dist, az, el, lens=100):
    """A camera pose on a sphere around a point: azimuth 0 faces the label, positive is to its right."""
    a, e, at = radians(az), radians(el), Vector(at)
    return at + dist * Vector((sin(a) * cos(e), -cos(a) * cos(e), sin(e))), at, lens, 0


def spin_keys(n):
    keys = [(CUT[n] + f, a - 360) for f, a in SPIN] if n in CUT else [(68, -34), (75, -28), (88, -7), (100, -3)]      # Pyramid turns to face us as it rises
    return keys + ([(CUT[n + 1] + f, a) for f, a in SPIN] if n + 1 in CUT else [(300, 0)])      # MNS ends square to the front, as shot 6 finds it


class Float(Shot):
    """A shot on the floating set. The gradient and the lettering hang on the camera; everything else is in the world."""

    def __init__(self, number, brand=None, lights=("FLOAT_lights", "FLOAT_fill", "FLOAT_streaks", "FLOAT_cards"), stage="FLOAT_flats"):
        super().__init__(number, stage, lights)
        self.brand = brand or BRAND[number]
        self.scene.world = self.worlds[f"FLOAT_world_{self.brand}"]
        if number in BRAND:
            code, name = d.SHADE[self.brand]
            self.scene["Shade"] = f"{self.brand} {code} {name}"

    def rest(self, o, path, index, keys):
        """Put the held time into a curve made from the tables. keys = [(frame, value)]: what it does meanwhile."""
        fc, start, end = d.fcurve_of(o, path, index), self.first + 20, REST[self.number]
        points = fc.keyframe_points
        for k in points:
            k.handle_left_type = k.handle_right_type = "FREE"
        for f in (start, end):
            points.insert(f, fc.evaluate(f))                # Blender divides the curve there and keeps its shape
        for f in [k.co.x for k in points if start + 0.5 < k.co.x < end - 0.5]:
            points.remove(next(k for k in points if k.co.x == f))
        for k in points:
            k.handle_left_type = k.handle_right_type = "FREE"
            if k.co.x > end - 0.5:
                for p in (k.co, k.handle_left, k.handle_right):
                    p.x += HELD
        for f, v in keys:
            k = points.insert(f, v)
            k.interpolation = "BEZIER"
            k.handle_left_type = k.handle_right_type = "AUTO"      # not clamped: that would stop it at every turn
        fc.update()
        if keys:                                            # turn into the old move early, a third of the way from the last key, or the speed jumps
            before, k = [k for k in sorted(points, key=lambda k: k.co.x) if k.co.x < end + HELD + 0.5][-2:]
            h, reach = k.handle_left, (k.co.x - before.co.x) / 3
            k.handle_left = k.co.x - reach, k.co.y - (h.y - k.co.y) / (h.x - k.co.x) * reach

    def hang(self, brand=None):
        """The jar on the shared flight path. Returns its spin control and its lid."""
        brand = brand or self.brand
        root, cap = self.jar(brand)
        travel = self.empty("FLOAT travel", None, A, size=1.5, kind="CIRCLE")
        lean = self.empty("FLOAT lean", travel, size=0.9, kind="ARROWS")
        z, r = LOWER_RIM[brand]
        root.parent, root.location = lean, (0, 0, -z)
        self.key(travel, "location", [(f, A.z + v) for f, v in RISE], 2)
        self.key(lean, "rotation_euler", [(f, radians(a)) for f, a in ROLL], 1)
        self.key(lean, "rotation_euler", [(f, radians(a)) for f, a in PITCH], 0)
        self.key(root, "rotation_euler", [(f, radians(a)) for f, a in spin_keys(self.number)], 2)
        self.match("MATCH lower rim", (0, 0, z), root)
        keys = []
        for f, az, el, dist, at, lens in CAM:
            eye, aim, *_ = around(A + Vector(at) * r, dist * r, az, el, lens)
            keys.append((f, eye, aim, lens, 0))
        front = A + Vector((0, -0.98 * r, -0.4 * r))
        self.camera(keys, focus=[(60, front), (330, front)], fstop=0.30)
        if self.number in STAY:
            rise, roll, pitch, spin, cam = STAY[self.number]
            self.rest(travel, "location", 2, [(f, A.z + v) for f, v in rise])
            self.rest(lean, "rotation_euler", 1, [(f, radians(a)) for f, a in roll])
            self.rest(lean, "rotation_euler", 0, [(f, radians(a)) for f, a in pitch])
            self.rest(root, "rotation_euler", 2, [(f, radians(a)) for f, a in spin])
            aim = bpy.data.objects["CAM_AIM"]
            at = Vector([d.fcurve_of(aim, "location", i).evaluate(self.first + 20) for i in range(3)])
            eyes = [(f, around(at, dist * r, az, el)[0]) for f, az, el, dist in cam]
            for i in range(3):
                self.rest(bpy.data.objects["CAM_EYE"], "location", i, [(f, e[i]) for f, e in eyes])
                self.rest(aim, "location", i, [])
            self.rest(self.cam.data, "lens", -1, [])
        return root, cap

    def backdrop(self, colors=None, name="Mesh gradient", turn=0.10, lens=None, **settings):
        """The gradient, square to the lens far behind everything, so its colours stay where the name needs them. It slowly reshapes itself."""
        far, lens = 34.0, lens or d.fcurve_of(self.cam.data, "lens").evaluate(self.first)
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
        m = backdrop.material(name, colors or d.BACKDROP[self.brand], self.gradient, **settings)
        me.materials.append(m)
        o = d.new_object(name, me, self.light, self.cam, (0, 0, -far))
        o.scale = (far * 18 / lens,) * 3                    # one unit is half the picture's width
        self.drift(m, turn)
        return o

    def surround(self, colors=None, name="Mesh gradient, all round", turn=0.10, **settings):
        """The gradient as a sky that stays put in the world, for a camera that circles the jar."""
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=70)
        bm.to_mesh(me)
        bm.free()
        m = backdrop.material(name, colors or d.BACKDROP[self.brand], self.gradient_round, **settings)
        me.materials.append(m)
        o = d.new_object(name, me, self.light, None, (0, 0, 3.0))
        self.drift(m, turn)
        return o

    def drift(self, m, turn):
        """The folds slowly reshape themselves, evenly over the whole shot."""
        if turn:
            self.turn(m, [(self.first, 0.0), (self.last, turn * (self.last - self.first) / 60)])

    def turn(self, sky, keys):
        """keys = [(frame, how far the folds have moved on)]."""
        m = sky.data.materials[0] if hasattr(sky.data if hasattr(sky, "data") else None, "materials") else sky
        inputs = m.node_tree.nodes["Mesh gradient"].inputs
        q = inputs["Turn"]
        for f, v in keys:
            q.default_value = v
            q.keyframe_insert("default_value", frame=f)
        mine = f"inputs[{inputs.find('Turn')}].default_value"
        for fc in d.curves(m.node_tree):
            for k in fc.keyframe_points if fc.data_path.endswith(mine) else ():
                k.interpolation = "LINEAR"

    def name(self, words, left, enter, leave, middle=0.0, size=0.0365, lead=1.41):
        """The shade's name in white beside the jar, one word per line, the way the OPI film sets its shades.

        words = [(word, how far it is set in)]; left, middle and set-in are shares of the picture's width, measured from
        its left edge and its middle. size is the height of a capital. The name hangs on the camera, exactly in the plane
        the lens is focused on, so it is always sharp, never moves with the shot, and near objects pass in front of it.

        Words drop into place from the last to the first, each one appearing as it lands, and lift away from the first
        to the last. Every word is a normal text object: click it, press Tab and type to change it.
        """
        focus = bpy.data.objects["CAM_FOCUS"]
        page = self.empty("SHADE NAME", self.cam, size=0.05, controls=True)
        lens = self.cam.data
        for i in range(4):
            fc = page.driver_add("location", 2) if i == 3 else page.driver_add("scale", i)
            for m in list(fc.modifiers):
                fc.modifiers.remove(m)
            v = fc.driver.variables.new()
            v.name, v.type = "away", "LOC_DIFF"
            v.targets[0].id, v.targets[1].id = self.cam, focus
            fc.driver.type = "SCRIPTED"
            if i < 3:
                v = fc.driver.variables.new()
                v.name = "lens"
                v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "CAMERA", lens, "lens"
            fc.driver.expression = "-away" if i == 3 else "away * 36 / lens"
        font = bpy.data.fonts.load(str(d.FONT), check_existing=True)
        top = middle + (size * (1 + lead * (len(words) - 1))) / 2 - size
        out = []
        for i, (word, inset) in enumerate(words):
            cu = bpy.data.curves.new(f"Name - {word}", "FONT")
            cu.body, cu.font, cu.size = word, font, size / CAP
            cu.resolution_u, cu.fill_mode = 16, "FRONT"
            cu.materials.append(self.mat["Shade name"])
            line = self.empty(f"LINE {i + 1}", page, (left - 0.5 + inset, top - i * lead * size, 0), size=0.01, controls=True)
            o = d.new_object(f"Name - {word}", cu, self.action, line)
            o.visible_diffuse = o.visible_glossy = o.visible_transmission = o.visible_shadow = o.visible_volume_scatter = False
            a, b = enter + (len(words) - 1 - i) * 1.7, leave + i * 1.0
            for f, y, kind in ((a, DROP, "OUT"), (a + 10, 0.0, None), (b, 0.0, "IN"), (b + 6, DROP, None)):
                o.location.y = y
                o.keyframe_insert("location", index=1, frame=f)
            fc = d.fcurve_of(o, "location", 1)
            for k, kind in zip(fc.keyframe_points, ("EASE_OUT", None, "EASE_IN", None)):
                k.interpolation = "EXPO" if kind else "CONSTANT"
                k.easing = kind or "AUTO"
            hold = fc.modifiers.new("STEPPED")              # no smear while it drops: each frame shows the letters standing still
            hold.frame_step, hold.frame_offset = 1, 0.5
            for f, v in ((a, 0.0), (a + 1, 0.50), (a + 2, 0.88), (a + 3.5, 1.0), (b + 3.5, 1.0), (b + 5, 0.55), (b + 6, 0.0)):
                o.color[3] = v
                o.keyframe_insert("color", index=3, frame=f)
            for k in d.fcurve_of(o, "color", 3).keyframe_points:
                k.interpolation = "LINEAR"
            out.append(o)
        return out

    def glint(self, name, keys, **kw):
        """A moving streak that only reflections see, so the powder keeps one even colour while it passes."""
        o = self.sweep(name, keys, **{"feather": (0.95, 0.75), "size": (1.5, 6.5), **kw})
        o.visible_diffuse = o.visible_transmission = False
        return o

    # ---- several jars at once
    def group_jar(self, brand, at, lean, bob=(), yaw=(), rise=()):
        """One of several jars, turning about its own middle. bob, yaw and rise = [(frame, value)]; angles in degrees."""
        hang = self.empty(f"FLOAT {brand}", None, at, size=1.2, kind="CIRCLE")
        tilt = self.empty(f"LEAN {brand}", hang, rot=tuple(radians(a) for a in lean), size=0.8, kind="ARROWS")
        root, cap = self.jar(brand)
        root.parent, root.location = tilt, (0, 0, -MIDDLE[brand])
        self.key(hang, "location", [(f, at[2] + v) for f, v in (rise or bob)], 2)
        self.key(root, "rotation_euler", [(f, radians(a)) for f, a in yaw], 2)
        return hang, tilt, root

    def adrift(self, prop, name, at, size, seed, drift=(0.25, 0.0, 0.12), rise=(), face=None, way_in=None):
        """A small weightless piece on a slow straight drift, tumbling on its own. face = how it is turned halfway through.
        way_in = (first frame, last frame, from where): it floats in from there, kept on its delta location."""
        rng = np.random.default_rng(seed)
        o = self.instance(prop, None, at, scale=size, label=name)
        a, b = self.first - 2, self.last + 3
        way = Vector(drift) * float(rng.choice((-1, 1)))
        lift = dict(rise)
        frames = sorted({a, b, *lift})
        self.key(o, "location", [(f, Vector(at) + way * ((f - a) / (b - a) - 0.5) + Vector((0, 0, lift.get(f, 0)))) for f in frames])
        e, v = rng.uniform(-180, 180, 3), rng.uniform(0.3, 0.8, 3) * rng.choice((-1, 1), 3)
        if face:
            v *= 0.6
            e = np.array(face, float) - v * (b - a) / 2
        for i in range(3):
            self.key(o, "rotation_euler", [(f, radians(e[i] + v[i] * (f - a))) for f in (a, b)], i)
        if way_in:
            start, end, off = way_in
            self.key(o, "delta_location", [(start, Vector(off)), (end, Vector((0, 0, 0)))])
        return o

    def petal_wipe(self, zero):
        """The rose's petal crosses right in front of the lens, on the same path at the end and the start, so the film loops."""
        away = 1.15 * self.cam.data.lens / 70               # the depth follows the lens, so the petal is the same size and in the same place in both shots
        rig = self.empty("LENS WIPE", self.cam, (0, 0, -away), size=0.2)
        self.instance("together wipe petal", rig, rot=(radians(78), radians(24), radians(-52)))
        for f, u in ((-18, -0.98), (18, 0.98)):
            rig.location = (-u * 1.75, -u * 0.62, -away)
            rig.keyframe_insert("location", frame=zero + f)
        for i in range(3):
            for q in d.fcurve_of(rig, "location", i).keyframe_points:
                q.interpolation = "LINEAR"
        return rig

    # ---- things that circle the jar
    def carousel(self, prop, name, keys, hold, face=(0, 0, 0), size=1.0, ring=(0, 0), tumble=None):
        """keys = [(frame, azimuth, distance, height)]: 0 is in front of the lens, 90 to its right, 180 behind the jar.
        At azimuth `hold` the object faces the lens. tumble = [(frame, x, y, z)] turns it about itself, in degrees."""
        plane = self.empty(f"{name} ring", None, (0, 0, 0), (radians(ring[0]), radians(ring[1]), 0), 0.3)
        pivot = self.empty(f"{name} orbit", plane, size=0.5, kind="SINGLE_ARROW")
        self.key(pivot, "rotation_euler", [(k[0], radians(k[1])) for k in keys], 2)
        self.key(pivot, "location", [(k[0], k[3]) for k in keys], 2)
        arm = self.empty(f"{name} arm", pivot)
        self.key(arm, "location", [(k[0], -k[2]) for k in keys], 1)
        turn = self.empty(f"{name} pose", arm, rot=(radians(face[0]), radians(face[1]), radians(face[2] - hold)), size=0.3)
        o = self.instance(prop, turn, scale=size, label=name)
        for i in range(3) if tumble else ():
            self.key(o, "rotation_euler", [(k[0], radians(k[1 + i])) for k in tumble], i)
        return pivot

    def wind(self, hold, creep=6, lead=0):
        """Azimuths for a loose piece: swept round by the spin at both cuts, almost still in between."""
        a, b = self.first, self.last + 1
        if self.number > 2:
            k = [(a - 13, hold - 300), (a - 5 + lead, hold - 236), (a + lead, hold - 128), (a + 6 + lead, hold - 42), (a + 14 + lead, hold - 8), (a + 26, hold)]
        else:
            k = [(a - 9, hold - 95), (a + 8, hold - 26), (a + 20, hold - 4), (a + 28, hold)]
        return k + [(b - 14, hold + creep), (b - 5 + lead, hold + creep + 38), (b + lead, hold + creep + 128), (b + 6 + lead, hold + creep + 232), (b + 14, hold + creep + 300)]

    def loose(self, prop, hold, dist, height, size, seed, name, bob=0.07, rise=0.0, early=0, face=None):
        """One weightless piece: it drifts, bobs and slowly tumbles on its own. face = how it is turned halfway through."""
        rng = np.random.default_rng(seed)
        az = self.wind(hold, creep=float(rng.uniform(3, 9)), lead=int(rng.integers(-1, 2)) - early)
        w = float(rng.uniform(0, 6.28))
        close = lambda f: 0.86 if abs(f - self.first) < 3 or abs(f - self.last - 1) < 3 else 1
        lift = lambda f: rise * max(0.0, 1 - (f - 66) / 26) ** 1.6 if self.number == 2 else 0
        keys = [(f, a, dist * close(f), height + bob * sin(w + 2 * pi * f / 78) - lift(f)) for f, a in az]
        e = rng.uniform(-180, 180, 3)
        v = rng.uniform(0.35, 0.8, 3) * rng.choice((-1, 1), 3)
        f0, f1 = keys[0][0], keys[-1][0]
        if face:
            v *= 0.6
            e = np.array(face, float) - v * ((self.first + self.last) / 2 - f0)
        return self.carousel(prop, name, keys, hold, size=size, tumble=[(f, *(e + v * (f - f0))) for f in (f0, (f0 + f1) // 2, f1)])


CAP = 0.5848                                 # height of a capital in this font at text size 1
DROP = 0.0325                                # a word drops this far into place, in picture widths
