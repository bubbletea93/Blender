"""What floats round the closing row of shot 9. Some of it comes early and drifts in round the finished nails at the end of shot 8.

Both shots read the same table and the same path, so on the cut every one of these pieces is in the same place of the picture,
as big, as sharp, lit alike and moving alike: shot 8 shows them as a small model of shot 9's world, hung at the depth of the nails.
"""

import bpy
from mathutils import Vector

import dip_style as d
import worlds
from floating import around
from shot_tools import glide, pose_of, show_from

CUT = d.SHOTS[9][1]                                         # this module counts in shot 9's frames
AHEAD = d.SHOTS[8][2] + 1 - CUT                             # shot 8's own numbers run this far ahead of them
OPENING = around((0, 0, 0.05), 21.2, 6, 5, 70)              # shot 9's lens on the cut: eye, aim, lens
FOCUS = Vector((0, -0.95, 0))                               # and what is sharp in it
SOFT = 0.489                                                # its f-stop there: everything is exactly as soft as in shot 8

# What floats round the closing row: (piece, where, size, how it is turned, sway, which way it comes from, frame it has arrived)
ROW = (("together rose form", (-3.50, 2.5, 0.60), 1.22, (0, -12, 0), (3, 4, 3), 1, 652), ("together midnight form", (-1.25, 3.1, 1.02), 1.32, (0, 14, 0), (3, 4, 3), 1, 656),
       ("together violet form", (1.45, 2.6, 0.72), 1.34, (0, -6, 0), (3, 4, 3), 1, 654), ("together tide form", (3.70, 3.0, 0.90), 1.24, (0, 10, 0), (3, 4, 3), 1, 658),
       ("rose rose", (-3.98, -0.7, -1.84), 0.44, (-16, -8, 18), (6, 7, 6), -1, 654), ("midnight moon", (-2.46, 0.6, 1.98), 0.66, (0, -12, 0), (4, 3, 5), 1, 656),
       ("violet violet", (1.15, -0.8, -1.92), 0.54, (-10, 4, 4), (5, 6, 5), -1, 658), ("tide shell", (4.36, 0.6, 2.04), 0.60, (0, 0, 0), (4, 5, 5), 1, 660),
       ("violet butterfly", (2.42, 0.4, 1.86), 0.42, (14, 20, -8), (7, 6, 8), 1, 662), ("midnight star", (-1.25, -0.9, -1.72), 0.32, (4, 12, 12), (6, 7, 8), -1, 656), ("tide starfish", (3.55, -0.8, -1.72), 0.30, (-8, 14, 16), (5, 7, 6), -1, 660),
       ("rose glitter ball", (-4.45, -0.5, 1.46), 0.20, (0, 20, 0), (9, 9, 9), 1, 650), ("together pearl", (-2.55, -1.1, -1.78), 0.15, (0, 0, 0), (0, 0, 0), -1, 656), ("rose berry", (0.05, -1.0, 1.42), 0.11, (0, 0, 0), (0, 0, 0), 1, 655),
       ("together bubble", (0.02, 0.8, 2.12), 0.34, (0, 0, 0), (0, 0, 0), 1, 660), ("together bubble", (2.42, -0.4, -2.10), 0.22, (0, 0, 0), (0, 0, 0), -1, 658), ("together pearl", (0.20, -1.0, -2.02), 0.12, (0, 0, 0), (0, 0, 0), -1, 652))
STARS = (((-4.62, -1.0, -1.12), 0.24, (664, 690)), ((-0.62, -1.0, 1.62), 0.20, (672, 700)), ((1.90, -1.2, -1.58), 0.20, (680, 704)), ((4.72, -1.0, 1.10), 0.24, (668, 696)))
# Which of them keep the nails company, by their place in ROW: (where in the picture they hang on the cut, from the left and from below; where
# they come from, counted from there; frame they have arrived; how much deeper they hang). From then on they float inwards, evenly and slowly
# (DRIFT, in picture widths a frame), and that turns into the way to their places in the row, so nothing stands still before the cut or starts on it.
EARLY = {0: ((0.1038, 0.2418), (-0.75, -0.12), 612, 0.0), 2: ((0.9091, 0.6927), (0.75, 0.15), 614, 0.0), 4: ((0.2060, 0.1359), (-0.35, -0.50), 615, 0.0), 5: ((0.0841, 0.8379), (-0.50, 0.25), 617, 0.73),
         6: ((0.8633, 0.1642), (0.40, -0.40), 616, 0.0), 9: ((0.3539, 0.1128), (-0.05, -0.50), 619, 0.0), 11: ((0.0430, 0.5019), (-0.40, 0.0), 616, 0.86), 12: ((0.2909, 0.2211), (-0.15, -0.50), 617, 0.0),
         14: ((0.5053, 0.7271), (0.0, 0.60), 618, 2.05), 15: ((0.9450, 0.2350), (0.30, -0.50), 618, 0.0), 16: ((0.7514, 0.0999), (0.15, -0.50), 620, 0.0)}
SET_OFF, DRIFT = 622, 0.0018
NEARER = {15: 0.60}                                         # the noodle rises past this bubble, so meanwhile it hangs this much nearer to the lens; the picture stays the same


def drift(f, fade=16):
    """How far a piece still has to float at frame f: evenly until it sets off for the row, then less and less."""
    x = min(1.0, max(0.0, (f - SET_OFF) / fade))
    return DRIFT * (max(0.0, SET_OFF - f) + fade * (0.5 - x + x**3 - x**4 / 2))


def way(k):
    """Where piece k is, by shot 9's frame: straight to its place in the row, or by way of the nails."""
    piece, at, size, face, sway, side, there = ROW[k]
    home = Vector(at)
    if k not in EARLY:
        return lambda f: home + Vector((0, 0, side * 4.6 * max(0.0, min(1.0, (there - f) / 26)) ** 2.2)), lambda f: 90 * max(0.0, min(1.0, (there + 4 - f) / 30)) ** 2
    (u, v), (du, dv), arrived, deeper = EARLY[k]
    eye, aim, lens = OPENING[:3]
    view = pose_of(eye, aim)
    far = -(view.inverted() @ home).z + deeper
    spot = lambda u, v: view @ Vector(((u - 0.5) * 36 / lens * far, (v - 0.5) * 20.25 / lens * far, -far))
    here, off = spot(u, v), spot(u + du, v + dv) - spot(u, v)
    slow = off.normalized() * (36 / lens * far)              # one picture width towards where it comes from
    begun = glide((CUT - SET_OFF) / (there - SET_OFF))

    def path(f):
        gone = (glide((f - SET_OFF) / (there - SET_OFF)) - begun) / (1 - begun)      # 0 on the cut, 1 at home
        p = here.lerp(home, gone) + off * max(0.0, min(1.4, (arrived - f) / 24)) ** 2.4 + slow * (drift(f) - drift(CUT) * (1 - max(0.0, gone)))
        return p + (eye - p).normalized() * NEARER.get(k, 0.0) * glide((f - CUT) / 9) * glide((CUT + 30 - f) / 10)

    return path, lambda f: 60 * max(0.0, min(1.0, (there + 4 - f) / 60)) ** 2


def pieces(s, receiver, which, into=None):
    """Hang these pieces in shot s. into = the small model they belong to, in shot 8."""
    out = []
    for k in which:
        path, turn = way(k)
        piece, at, size, face, sway, *_ = ROW[k]
        o = worlds.hover(s, receiver, piece, (0, 0, 0), size, face, sway, seed=k, path=path, turn=turn, label=f"ROW {k + 1} {piece}", into=into)
        out += into.solid(o, receiver) if into else [o]
    return out


class Model:
    """Shot 9's world in small, so that another lens shows the same picture of it: focus falls on focus, and the sizes follow."""

    def __init__(self, camera, lens, focus):
        first = pose_of(*OPENING[:2])
        self.a, self.b, self.ahead = first.inverted(), camera.copy(), AHEAD
        self.near = (self.b.inverted() @ Vector(focus)).z / (self.a @ FOCUS).z      # depths shrink by this much
        self.size = self.near * OPENING[2] / lens           # and the pieces by this, because the longer lens enlarges them
        self.turn, self.mine = self.b.to_3x3() @ self.a.to_3x3(), {}

    def point(self, p):
        x, y, z = self.a @ Vector(p)
        return self.b @ Vector((x * self.size, y * self.size, z * self.near))

    def lamp(self, p, middle=22.0):
        """The lamps keep their distances from each other: they shrink round the middle of the pieces."""
        x, y, z = self.a @ Vector(p)
        return self.b @ Vector((x * self.size, y * self.size, (z + middle) * self.size - middle * self.near))

    def solid(self, o, receiver):
        """Light runs a fixed way into jelly, so a small piece would look paler and flatter. Here it runs as much less far as the piece is smaller."""
        out = [o]
        for src in o.instance_collection.all_objects:
            copy = d.new_object(f"{o.name}, {src.name}", src.data, receiver, o)
            copy.matrix_basis = src.matrix_basis             # none of them has a parent
            copy.visible_glossy = o.visible_glossy
            for slot in copy.material_slots:
                m = slot.material
                if m.name not in self.mine:
                    self.mine[m.name] = mine = m.copy()
                    mine.name = f"{m.name}, small"
                    for n in mine.node_tree.nodes:
                        if n.type == "BSDF_PRINCIPLED":
                            n.inputs["Subsurface Scale"].default_value *= self.size
                        elif n.type == "VOLUME_ABSORPTION":
                            n.inputs["Density"].default_value /= self.size
                slot.link, slot.material = "OBJECT", self.mine[m.name]
            out.append(copy)
        o.instance_type, o.instance_collection = "NONE", None
        return out

    def light(self, s, receiver, first):
        """All of shot 9's lamps and windows in small, from frame `first` on. They light and show in these pieces only."""
        before = set(bpy.data.objects)
        worlds.lamps(s, receiver)
        rig = [o for o in bpy.data.objects if o not in before]
        for src in (o for name in ("FLOAT_lights", "FLOAT_fill", "FLOAT_streaks", "FLOAT_cards") for o in s.lib[name].objects):
            o = d.new_object(f"{src.name}, small", src.data.copy() if src.type == "LIGHT" else src.data, s.light, None, src.location, src.rotation_euler)
            o.scale = src.scale
            for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
                setattr(o, f"visible_{ray}", getattr(src, f"visible_{ray}"))
            o.light_linking.receiver_collection = receiver
            rig.append(o)
        for o in rig:
            o.location, o.rotation_euler = self.lamp(o.location), (self.turn @ o.rotation_euler.to_matrix()).to_euler()
            if o.type == "LIGHT":
                o.data.size, o.data.size_y, o.data.energy = o.data.size * self.size, o.data.size_y * self.size, o.data.energy * self.size**2
            else:
                o.scale = o.scale * self.size
            show_from(o, first)
        return rig
