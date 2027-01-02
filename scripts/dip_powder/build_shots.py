"""Build the ten dip-powder shot files.

    blender -b --python scripts/dip_powder/build_shots.py -- all        (or: -- 3 6)

Nothing in this film stands on anything: every jar hangs in the air in front of a mesh gradient in its own shade.
Its thread is one counterclockwise turn. Each jar spins away as the next spins in with its lid in exactly the same
place, and that turn finally opens the MNS jar. The powder bursts, time stops, the camera goes round it and dives in.
It comes out in the cup a nail is dipped into, and the four finished nails turn into the four jars. Last comes a code of
gummies that a phone can read.
"""

import math
import os
import sys
from importlib import import_module
from math import cos, pi, radians, sin

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backdrop
import burst_sim as sim
import closing_row
import dip_style as d
import powder_cloud
import worlds
from floating import MIDDLE, Float, around
from shot_common import LID_MIDDLE
from shot_tools import pose_of, show_from

ORDER = ("Pyramid", "OPI", "DND", "MNS")

# ---------------------------------------------------------------- shots
def shot01():
    """All four jars hang in the air together, each in its own colour. Then they shoot up and away and the first one rises."""
    s = Float(1, "Together")
    s.scene["Shade"] = "all four"
    s.camera([(-6, *around((0, 0, 0.05), 18.2, -9, 7, 60)), (40, *around((0, 0, 0.0), 17.0, 1, 3, 60)), (78, *around((0, 0, 0.0), 16.8, 4, 1, 60))], focus=[(0, (0, -0.9, 0))], fstop=0.344)      # with this lens the petal is as soft as in shot 9
    box = s._collection("WORLD")
    look = lambda x: -x / 17.2 * 57.3
    for i, (b, at, lean, yaw) in enumerate((("OPI", (-3.35, 0.7, 0.98), (4, -9, 0), (-46, -6)), ("Pyramid", (-1.22, -0.8, -1.02), (-3, 8, 0), (-64, -3)), ("DND", (1.30, 0.5, 1.02), (6, 7, 0), (-40, 5)), ("MNS", (3.42, -0.5, -0.98), (2, -8, 0), (-58, 3)))):
        up = leaves({"Pyramid": 54.2, "MNS": 54.6, "OPI": 55.3, "DND": 55.7}[b])
        rise = [(-4, 0.10 * cos(1.9 * i)), (18, 0.10 * cos(1.9 * i + 1.6)), (38, 0.10 * cos(1.9 * i + 3.0))] + [(f, 0.10 * cos(1.9 * i + 4.0) + up(f)) for f in range(54, 79, 3)]
        s.group_jar(b, at, lean, yaw=[(-14, yaw[0]), (14, yaw[0] * 0.45), (40, look(at[0]) + yaw[1] * 0.4), (56, look(at[0]) - yaw[1] * 0.3), (78, look(at[0]) + 70)], rise=rise)
        cling(s, box, b, up, i)
    whip = leaves(55.0)                                      # it hangs over the two high jars and under the two low ones, so it goes after these and before those
    worlds.hover(s, box, "together wave", (0, 0, 0), sway=(1.5, 1.2, 0), bob=0.06, path=lambda f: (0, 0, whip(f)), label="WAVE", mirrored=False)      # in the MNS lid it looks like spilled paint
    worlds.lamps(s, box)
    sky = s.backdrop(d.TOGETHER, turn=0, Seed=3.0, Accent_side=-1.0)
    backdrop.recolor(sky.data.materials[0], [(50, d.TOGETHER), (75, d.BACKDROP["Pyramid"])])      # by the cut it is exactly the next shot's background
    s.turn(sky, [(0, -0.125), (75, 0.0)])
    s.glint("Row sweep", [(-2, -120), (26, 0), (56, 118)], radius=9.5, z=2.5, size=(1.9, 6.0), power=420, center=(0, 0, 0), feather=(0.8, 0.4))
    s.petal_wipe(0)
    s.mark(Petal_clears_lens=0, Jars_shoot_up=60)
    s.save(38)


# Each jar's little company in the opening: (piece, where, size, how it is turned, sway, frames it trails behind the jar)
COMPANY = {
    "Pyramid": (("together rose form", (-1.95, 2.5, -1.36), 1.06, (0, -14, 0), (3, 4, 3), 2.0), ("rose rose", (-2.44, -2.05, -1.58), 0.38, (-16, -8, 20), (6, 7, 6), 1.0), ("together pearl", (-0.10, -1.6, -1.98), 0.15, (0, 0, 0), (0, 0, 0), 1.4),
                ("rose glitter ball", (-0.02, -1.5, -0.02), 0.22, (0, 20, 0), (9, 9, 9), 0.6), ("rose berry", (-2.62, -0.6, -0.42), 0.11, (0, 0, 0), (0, 0, 0), 0.3)),
    "OPI": (("together midnight form", (-4.02, 3.2, 1.28), 1.08, (0, 10, 0), (3, 4, 3), 2.2), ("midnight moon", (-4.02, -0.8, -0.38), 0.56, (0, -14, 0), (4, 3, 5), 1.2), ("midnight star", (-2.14, -1.9, 0.17), 0.25, (4, 12, 12), (6, 7, 8), 0.7), ("together pearl", (-2.05, 0.2, 1.72), 0.17, (0, 0, 0), (0, 0, 0), 0.8)),
    "DND": (("together violet form", (1.80, 3.2, 1.36), 1.06, (0, -8, 0), (3, 4, 3), 2.2), ("violet violet", (2.57, -1.75, 1.80), 0.45, (-4, 6, -8), (5, 6, 5), 1.2), ("violet butterfly", (0.10, -0.6, 2.05), 0.34, (14, -20, 10), (7, 6, 8), 0.5), ("together bubble", (0.30, -0.3, -0.16), 0.28, (0, 0, 0), (0, 0, 0), 0.6), ("rose berry", (2.48, -1.5, 0.29), 0.095, (0, 0, 0), (0, 0, 0), 1.2)),
    "MNS": (("together tide form", (4.14, 2.6, -1.24), 1.07, (0, 12, 0), (3, 4, 3), 2.0), ("tide shell", (2.36, -1.85, -1.86), 0.48, (0, 0, 0), (4, 5, 5), 1.0), ("together bubble", (4.72, -0.6, 0.10), 0.26, (0, 0, 0), (0, 0, 0), 0.7), ("together pearl", (4.42, -1.2, -1.95), 0.14, (0, 0, 0), (0, 0, 0), 1.0)),
}
SPARKLES = {"Pyramid": ((-2.95, -1.6, -1.12), 0.22, (12, 34)), "OPI": ((-2.35, -0.3, 0.42), 0.20, (18, 44)), "DND": ((3.22, -0.9, 1.52), 0.22, (24, 50)), "MNS": ((4.36, -1.4, -0.35), 0.20, (15, 39))}


def leaves(go):
    """How far up something is that leaves the opening at frame `go`: a small dip, then up and out of the picture."""
    return lambda f: 0 if f < go else -0.16 * sin(pi * min((f - go) / 6, 1)) + 11.5 * max(0.0, (f - go - 4) / 14) ** 2.5


def cling(s, box, brand, up, i):
    """A jar's company floats with it and shoots up just behind it."""
    for k, (piece, at, size, face, sway, late) in enumerate(COMPANY[brand]):
        worlds.hover(s, box, piece, at, size, face, sway, seed=5 * i + k, path=lambda f, late=late: (0, 0, up(f - late)), turn=lambda f, late=late: 60 * max(0.0, (f - 55 - late) / 16) ** 2, label=f"{brand} {piece}", mirrored="form" not in piece)      # a form mirrored in the next lid looks like a sticker
    at, size, shine = SPARKLES[brand]
    worlds.hover(s, box, "together sparkle", at, size, seed=i, path=lambda f: (0, 0, up(f - 1)), label=f"{brand} sparkle", shine=shine)


def shot02():
    """Pyramid 385 Muted Dusty Rose: the jar rises into frame on a satin cushion, with an inflated rose and a powder puff."""
    s = Float(2)
    root, _ = s.hang()
    s.backdrop(Seed=3.0, Accent_side=-1.0)
    s.name([("Muted", 0.0), ("Dusty", 0.045), ("Rose", 0.012)], left=0.745, enter=85, leave=154)
    worlds.place(s, root)
    s.glint("Lid sweep", [(78, -140), (86, -70), (97, 60), (106, 122), (156, 128), (166, 200)], power=240)
    s.mark(Settle=97, Name=92, Spin_out=152)
    s.save(worlds.REVIEW[2])


def shot03():
    """OPI DPF009 Midnight Mantra: a pearly moon and a string of prayer beads, on a meditation cushion."""
    s = Float(3)
    root, _ = s.hang()
    s.backdrop(Seed=8.0, Accent_side=1.0)
    s.name([("Midnight", 0.05), ("Mantra", 0.0)], left=0.042, middle=0.012, enter=139, leave=211)      # gone before the big blue form swings behind it
    worlds.place(s, root)
    s.glint("Lid sweep", [(132, -130), (138, -40), (145, 84), (156, 124), (212, 130), (226, 190)], power=280)
    s.mark(Settle=157, Name=143, Spin_out=212)
    s.save(worlds.REVIEW[3])


def shot04():
    """DND DC 003 Blue Violet: an inflated violet and a blue butterfly, on a tufted cushion."""
    s = Float(4)
    root, _ = s.hang()
    s.backdrop(Seed=14.0, Accent_side=-1.0)
    s.name([("Blue", 0.0), ("Violet", 0.035)], left=0.735, enter=201, leave=277)      # the violet has passed behind it by then
    worlds.place(s, root)
    s.glint("Rim sweep", [(192, -130), (198, -40), (206, 84), (217, 124), (271, 130), (286, 190)], power=240)
    s.mark(Settle=217, Name=203, Spin_out=272)
    s.save(worlds.REVIEW[4])


# The MNS cap: turn in degrees by frame. Shot 6 picks it up from the simulation's own path, at this shot's frame 345.
TWIST = [(319, 0), (325, 64), (332, 194), (339, 327), (345, 440), (348, 497)]


def cap_lift(deg):
    """The neck's thread raises the cap 0.21 a turn; past the last turn it starts to float free."""
    return 0.21 * deg / 360 + 0.0433 * min(max((deg - 300) / 140, 0), 1) ** 2


def shot05():
    """MNS 082 Turquoise Tide: a pearly shell, a jelly wave and turquoise stones. Then the camera climbs and the lid unscrews."""
    s = Float(5)
    root, cap = s.hang()
    s.key(cap, "rotation_euler", [(f, radians(a)) for f, a in TWIST], 2)
    curve = d.fcurve_of(cap, "rotation_euler", 2)
    seat = LID_MIDDLE["MNS"]
    s.key(cap, "location", [(f, seat + cap_lift(math.degrees(curve.evaluate(f)))) for f in range(315, 349, 3)], 2)
    sky = s.backdrop(turn=0, Seed=5.0, Accent_side=1.0)
    s.turn(sky, [(255, -0.05), (344, 0.0983)])               # the pace of the others, ending where shot 6 takes it over
    s.name([("Turquoise", 0.0), ("Tide", 0.0)], left=0.045, enter=256, leave=319)      # set in, the i of Tide would hang on the tail of the q
    worlds.place(s, root)                                    # it sinks away before the lid turns: nothing solid may hang near the burst
    s.glint("Emblem sweep", [(254, -122), (264, -146), (284, -186), (299, -176), (314, -194), (330, -248), (346, -290)], radius=5.5, z=5.2, size=(2.6, 9.5), power=62, center=(0, 0, 1.5), feather=(0.95, 0.6))
    s.mark(Name=262, Climb=321, Twist=319)
    s.save(worlds.REVIEW[5])


# Output frame to cached simulation frame (60 a second): quick release, dead stop, slow resume.
BURST = [(315, 0.0), (318, 1.5), (323, 10.5), (331, sim.FREEZE * sim.RATE), (450, sim.FREEZE * sim.RATE), (458, 28.5), (466, 37.0)]
ORBIT = [(315, -9), (330, 0), (360, 60), (390, 180), (420, 300), (450, 360), (466, 372)]
# Where shot 5's camera stands on the cut: eye, aim, lens. The burst starts from exactly this picture and throws the camera back.
TAKEOVER = Vector((-1.7330, -10.5050, 2.3834)), Vector((0, -0.1, 1.2341)), 95


# Bubbles the burst throws out: where each one hangs while time stands still, its size, and how late it leaves the jar.
BUBBLES = (((-3.35, -1.3, 5.15), 0.34, 0), ((1.55, -1.0, 5.55), 0.26, 1), ((-4.55, 0.9, 3.10), 0.22, 2), ((2.75, 0.8, 2.35), 0.36, 2), ((-1.30, 2.4, 5.95), 0.24, 1), ((-2.60, -2.3, 1.75), 0.18, 3), ((3.35, -0.6, 4.35), 0.15, 1), ((0.95, 2.6, 3.60), 0.30, 2),
           ((-5.10, -0.5, 4.75), 0.13, 1), ((-3.10, 2.5, 2.35), 0.28, 3), ((1.90, -2.2, 1.35), 0.14, 3), ((0.25, -1.7, 6.25), 0.12, 0), ((2.20, 2.3, 5.60), 0.17, 1), ((-1.95, -1.9, 0.30), 0.11, 4), ((-4.10, 1.6, 6.05), 0.16, 0))
TWINKLES = (((-2.45, -1.6, 4.35), 0.42, (344, 402)), ((0.75, -1.4, 4.75), 0.34, (362, 428)), ((-3.95, 0.3, 2.35), 0.30, (376, 440)), ((1.85, 0.9, 3.15), 0.36, (352, 414)), ((-0.70, 1.7, 5.10), 0.34, (388, 446)), ((-1.65, 1.5, 2.75), 0.30, (370, 432)))


def adrift(s):
    """Soap bubbles fly out with the powder and hang in the air with it; stars twinkle while nothing else moves."""
    box, mouth = s._collection("WORLD"), Vector((0, 0, sim.RIM))
    out = [(0, 0.0), (3, 0.36), (6, 0.66), (10, 0.90), (15, 1.0)]
    for i, (at, size, late) in enumerate(BUBBLES):
        at, o = Vector(at), s.instance("together soap bubble", None, scale=size, label=f"BUBBLE {i + 1}")
        s.key(o, "location", [(316 + late + f, mouth.lerp(at, k)) for f, k in out] + [(450, at), (458, mouth.lerp(at, 1.05)), (467, mouth.lerp(at, 1.22) + Vector((0, 0, 0.15)))])
        s.key(o, "scale", [(316 + late, (0.001,) * 3), (322 + late, (size * 0.8,) * 3), (330 + late, (size,) * 3)])
        s.action.objects.unlink(o)
        box.objects.link(o)
    for i, (at, size, shine) in enumerate(TWINKLES):
        worlds.hover(s, box, "together sparkle", at, size, seed=i, bob=0, label=f"TWINKLE {i + 1}", shine=shine)
    side = s.empty("WINDOW side", None, (0, 0, 3.0), size=1.0, kind="SINGLE_ARROW")      # the windows go round with the camera
    s.key(side, "rotation_euler", [(f, radians(a)) for f, a in ORBIT], 2)
    worlds.panes(s, box, side)
    worlds.sky(s, box, bright=1.75)
    worlds.spare(s, box)


def shot06():
    """The lid blows off, time stops, and the camera goes once round the hanging powder."""
    s = Float(6, "MNS", lights=("FLOAT_lights",))            # no fill, so the cloud keeps its light and dark sides
    # shot 5's dark cards draw the lid's edges over the cut, then narrow to nothing: from other sides one would show up
    # in the clear base as a black block and in the glass as a dark drip. After that the neutral flats do the job
    for card in s.lib["FLOAT_cards"].objects:
        o = d.new_object(f"{card.name}, on the cut", card.data, s.light, None, card.location, card.rotation_euler)
        o.visible_camera = o.visible_shadow = o.visible_diffuse = o.visible_transmission = False
        s.key(o, "scale", [(315, 1.0), (318, 1.0), (326, 0.001)], 0)
        show_from(o, None, 326)
    L = bpy.data.lights.new("Burst fill", "AREA")
    L.shape, L.size, L.size_y, L.energy = "RECTANGLE", 9.0, 6.0, 420
    o = d.new_object("Burst fill", L, s.light, None, (3.5, -15.0, 6.0), d.aim((3.5, -15.0, 6.0), (0, 0, 2.6)))
    o.visible_camera = o.visible_glossy = o.visible_transmission = False
    sky = s.surround(name="Mesh gradient, all round", Seed=5.0, Folds=0.8, Fold_width=1.7)
    backdrop.recolor(sky.data.materials[0], [(317, d.BACKDROP["MNS"]), (340, d.LAGOON)])
    ramp = s.ramp(BURST)
    fc = d.fcurve_of(ramp, '["source_frame"]')
    ramp["speed"] = 0.0
    for f in range(315, 467):
        ramp["speed"] = fc.evaluate(f + 0.5) - fc.evaluate(f - 0.5)
        ramp.keyframe_insert('["speed"]', frame=f)
    root, cap = s.jar("MNS")
    # on the cut the powder has to look as it did in shot 5, under a slightly brighter light; it shifts while the air clears
    base = next(n for n in bpy.data.materials["JAR MNS powder, true shade here"].node_tree.nodes if n.type == "VECT_MATH").inputs[0]
    for f, rgb in ((317, (1, 115, 155)), (340, d.PIGMENT_IN[6]["MNS"])):
        base.default_value = d.linear(rgb)
        base.keyframe_insert("default_value", frame=f)
    samples = []
    for i in range(0, round(sim.END * sim.RATE) + 1):
        (x, y, z), spin, lean, roll = sim.cap_pose(i / sim.RATE)
        on = max(0.0, i - sim.FREEZE * sim.RATE) / 13        # when time starts again the lid sails on, a little faster than simulated
        x, z, spin = x + 0.9 * on**1.5, z + 0.5 * on**1.5, spin + radians(70) * on**1.5
        m = Matrix.Rotation(lean, 3, "X") @ Matrix.Rotation(roll, 3, "Y") @ Matrix.Rotation(spin, 3, "Z")
        samples.append((i, (x, y, z), m))
    prev, rows = None, []
    for i, loc, m in samples:
        e = m.to_euler("XYZ", prev) if prev else m.to_euler("XYZ")
        prev = e
        rows.append((i, loc, tuple(e), None))
    d.drive_transform(cap, ramp, rows)
    burst, sockets, paths = powder_cloud.cloud("BURST", s.action)
    for label, key in (("Moment", '["source_frame"]'), ("Speed", '["speed"]')):
        drv = burst.driver_add(paths[label]).driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.targets[0].id, v.targets[0].data_path = ramp, key
    show_from(burst, 332, 449, flip=True)                    # while time stands still, a twin without animation stands in: much faster
    show_from(powder_cloud.frozen("BURST, frozen", burst, sim.FREEZE * sim.RATE), 332, 449)
    # shot 5's streaks at the glass edges carry over the cut, then fade: from other sides they would flash in the base
    for name, az, wide, power in (("Edge streak left", -106, 1.1, 250), ("Edge streak right", 118, 0.7, 170)):
        g = s.glint(name, [(315, az)], radius=8.0, z=1.4, size=(wide, 9.0), power=power, center=(0, 0, 0.9), feather=(0.5, 0.35))
        s.key(g.data, "energy", [(322, power), (340, 0)])
    c = Vector((-0.45, 0, 0))
    keys, angle = [], s.empty("ORBIT", controls=True, size=1.0)
    s.key(angle, "rotation_euler", [(f, radians(a)) for f, a in ORBIT], 2)
    path = d.fcurve_of(angle, "rotation_euler", 2)
    for f in [315, 318, 321, 324, 327, 330, *range(334, 451, 4), 454, 458, 462, 466]:
        a = path.evaluate(f)
        back = 0.5 - 0.5 * cos(a)                        # 0 at the label, 1 behind the jar
        push = min(max((f - 450) / 16, 0), 1) ** 1.6
        recoil = max(1 - (f - 315) / 16, 0) ** 2.2       # 1 on the cut, 0 once the camera has been thrown back
        R = 25.4 + 0.7 * back - 18.4 * push
        eye = c + Vector((R * sin(a), -R * cos(a), 3.1 + 2.4 * back + 0.4 * push))
        at = Vector((-0.45, 0, 3.26 + 0.22 * back)).lerp(Vector((-1.95, -0.3, 4.35)), push)
        keys.append((f, eye.lerp(TAKEOVER[0], recoil), at.lerp(TAKEOVER[1], recoil), 65 + (TAKEOVER[2] - 65) * recoil, 0))
    # in the dive the focus melts away, and the next shot opens on the same soft turquoise
    s.camera(keys, focus=[(315, (0, -0.98, 0.83)), (324, (0, -0.8, 2.0)), (450, (0, -0.8, 2.0)), (458, (-0.9, -1.4, 3.2)), (466, (-0.8, -4.4, 3.7))],
             fstop=[(315, 0.30), (326, 0.80), (452, 0.80), (459, 0.45), (465, 0.18)])
    bpy.data.objects.remove(angle)
    adrift(s)
    # shot 5's own background, still fixed to the lens on the cut, melts into the one that stays put in the world
    front = s.backdrop(turn=0, lens=85, Seed=5.0, Accent_side=1.0)
    s.turn(front, [(315, 0.10), (331, 0.127)])
    backdrop.fading(front, [(316, 1.0), (331, 0.0)])
    show_from(front, None, 331)
    # a soft lamp on the camera for the dive, so the thick of the cloud is as bright as the powder the next shot opens on
    L = bpy.data.lights.new("Dive light", "AREA")
    L.shape, L.size = "DISK", 5.0
    o = d.new_object("Dive light", L, s.light, s.cam, (0, 0, 0.5))
    o.visible_camera = o.visible_glossy = o.visible_transmission = False
    s.key(L, "energy", [(449, 0), (457, 90), (464, 460), (468, 540)])
    s.mark(Release=316, Freeze=331, Halfway_round=390, Resume=451)
    s.save(331)




def shot09():
    """Each jar takes the place and the lean of its nail, spins upright and settles with the others on one long soft noodle."""
    from nail_done import NAILS_AT_CUT
    from world_together import FEET, STEP

    s = Float(9, "Together")
    s.scene["Shade"] = "all four"
    look = [(630, *closing_row.OPENING), (652, *around((0, 0, 0.05), 20.0, 3, 5.0, 70)), (735, *around((0, 0, 0.05), 21.0, -7, 3.0, 70))]
    s.camera(look, focus=[(630, closing_row.FOCUS)], fstop=[(630, closing_row.SOFT), (652, 0.40)])
    eye, at, lens = look[0][1:4]
    view, far = pose_of(eye, at), (at - eye).length
    box, row = s._collection("WORLD"), s.empty("ROW", None, size=2.0, kind="CIRCLE")
    # the noodle gives a little under the jars, springs back and then floats
    s.key(row, "location", [(622, 0), (650, 0), (657, -0.09), (664, 0.03), (671, 0)] + [(f, 0.06 * sin(2 * pi * (f - 671) / 84)) for f in range(681, 746, 8)], 2)
    for i, b in enumerate(ORDER):
        x, z = (i - 1.5) * STEP, FEET[i] + MIDDLE[b]
        rest, back = -x / 21 * 57.3, 175 + 45 * i             # they arrive spinning, back to front, and stop one after another
        hang, tilt, root = s.group_jar(b, (x, 0.0, z), (0, 0, 0), yaw=[(618, rest - back - 150), (630, rest - back), (650 + 5 * i, rest - 2), (735, rest + 4)])
        hang.parent = row
        u, v, lean = NAILS_AT_CUT[b]
        first, home = view @ Vector(((u - 0.5) * 36 / lens * far, (v - 0.5) * 20.25 / lens * far, -far)), Vector((x, 0, z))
        s.key(hang, "location", [(624, first + (first - home) * 0.10), (630, first), (645 + i, home + Vector((0, 0, 0.22))), (651 + i, home), (736, home)])
        s.key(tilt, "rotation_euler", [(624, radians(-lean - 4)), (630, radians(-lean)), (651 + i, radians(3.0 * (-1) ** i)), (735, radians(1.6 * (-1) ** i))], 1)
        s.key(tilt, "rotation_euler", [(630, 0), (655, radians(3.0 - 1.6 * i)), (735, radians(2.0 - 1.2 * i))], 0)
    # from below, after the cut: the finished nails of shot 8 have no noodle round them
    worlds.hover(s, box, "together noodle", (0, 0, 0), sway=(0, 0, 0), bob=0, path=lambda f: (0, 0, -4.6 * max(0.0, min(1.0, (652 - f) / 21)) ** 2.2), parent=row, label="NOODLE")
    closing_row.pieces(s, box, range(len(closing_row.ROW)))
    for k, (at, size, shine) in enumerate(closing_row.STARS):
        worlds.hover(s, box, "together sparkle", at, size, seed=k, label=f"SPARKLE {k + 1}", shine=shine)
    worlds.lamps(s, box)
    s.turn(s.backdrop(d.TOGETHER, turn=0, Seed=3.0, Accent_side=-1.0), [(630, -0.30), (720, -0.125)])
    # this lamp passes inside the picture: only reflections see it, and it is dark while it waits beside the row
    g = s.glint("Row sweep", [(646, -115), (676, 0), (706, 115)], radius=8.5, z=2.5, size=(1.7, 4.8), power=330, center=(0, 0, 0), feather=(0.7, 0.10))
    s.key(g.data, "energy", [(648, 0), (658, 330), (694, 330), (704, 0)])
    s.petal_wipe(720)
    s.mark(Last_jar_stops=665, Petal_passes=706)
    s.save(680)


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
    for n in d.SHOTS:
        if "all" in want or str(n) in want:
            home = import_module({7: "nail_dip", 8: "nail_done", 10: "gummy_code"}[n]) if n in (7, 8, 10) else sys.modules[__name__]
            getattr(home, f"shot{n:02}")()
