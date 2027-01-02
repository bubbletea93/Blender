"""Shot 8: the finished nails squeeze a jelly bear, let it go and fan out for the four jars."""

from math import cos, degrees, exp, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import backdrop
import closing_row
import dip_style as d
import worlds
from floating import Float
from shot_common import smooth_keys
from shot_tools import BRUSH_PASS, across_lens, behave, glide, hold_brush, lens_light, pose_of, show_from

# Where shot 8 leaves the four nails: across the picture, up the picture, and how far each leans. check_shots.py measures it again.
NAILS_AT_CUT = {"Pyramid": (0.1833, 0.6882, -17.9), "OPI": (0.3804, 0.4290, -6.4), "DND": (0.6150, 0.3537, 2.0), "MNS": (0.8315, 0.4469, 7.8)}
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
FOUR = FINGERS[1:]

# Every pose: degrees at the knuckle, the middle joint, the last joint, and sideways (towards the thumb).
SQUEEZE = {"index": (11.4, 42, 5, -15), "middle": (13, 43, 5, -3), "ring": (4, 43, 5, 11), "pinky": (-4.6, 40, 7, 28), "thumb": (70, 40, 40, 10), "wrist": -8}
DEEP = {"index": 0.52, "middle": 0.55, "ring": 0.52, "pinky": 0.42}      # how far each fingertip sinks into the jelly: the pad goes in, the nail stays on top
PUSH = Vector((-0.45, 0.89, 0.0)).normalized()               # which way her fingers push: into the belly and a little against its side
HOLD = dict(place=55, tilt=-46, roll=16, middle=(-0.32, 0, -1.02))      # how the whole hand is turned while she holds the bear, and where that puts the middle nail
# The last pose: an even fan, every nail square to the lens. These numbers belong together (a least-squares fit).
FAN = {"index": (14.6, 19.7, 4.4, -2.2), "middle": (5.7, 25.9, 5.9, -1.2), "ring": (1.1, 29.2, 6.5, 1.8), "pinky": (14.6, 16.0, 5.0, 2.8), "thumb": (70, 40, 40, 10), "wrist": 0}
OPEN = dict(place=-30.7, tilt=-30.9, roll=27.6, middle=Vector((0.10, -1.5, 0.55)))      # the middle of all four nails

BEAR = Vector((-0.45, 0.0, -0.72))
WIDE, CLOSE = (Vector((0.05, -22.7, 1.44)), Vector((0.05, 0, -0.04))), (Vector((0.10, -14.25, 0.92)), Vector((0.10, -1.5, 0.60)))      # the camera on the bear, and on the fan
# Shot 7's last strokes of the brush as its lens sees them (frame, where the tips are, which way it points), so it crosses the cut at the same speed.
RUN_UP = ((541, (-0.290, 0.398, -14.545), (0.940, 0.086, -0.330)), (545, (-0.580, 0.169, -12.973), (0.973, 0.150, -0.174)))
LAND, PRESSED, EASED, WAVE, LET_GO, FANNED = 566, 572, 578, 581, 598, 623      # what happens when. After that the finished nails stay, almost still
GONE, COMPANY = 621, 608                                    # last frame that needs the bear's light, first frame with the pieces of shot 9
# Sparkles round the finished nails: where in the last picture (from the left, from below), size, when. Each is over before the cut.
GLEAMS = (((0.285, 0.33), 0.15, 627), ((0.725, 0.31), 0.12, 632), ((0.10, 0.62), 0.11, 636), ((0.955, 0.43), 0.13, 640))


def own_groups(s):
    """The node groups that move the fingers and the jelly. Shot links only those of the powder."""
    with bpy.data.libraries.load(str(d.MANICURE), link=True) as (src, own):
        own.node_groups = [g for g in src.node_groups if g.startswith("Done ")]
    s.nodes |= {g.name: g for g in own.node_groups}


def obey(o, paths, control):
    """Inputs with the same name as one of the control's properties follow it, so there is one place to change a move."""
    for key in control.keys():
        curves = o.driver_add(paths[key])
        for i, fc in enumerate(curves if isinstance(curves, list) else [curves]):
            fc.driver.type = "SUM"
            v = fc.driver.variables.new()
            v.targets[0].id = control
            v.targets[0].data_path = f'["{key}"]' + (f"[{i}]" if isinstance(curves, list) else "")


def act(control, name, keys):
    """Key one property of a control: keys = [(frame, value)]."""
    for f, v in keys:
        control[name] = v
        control.keyframe_insert(f'["{name}"]', frame=f)
    smooth_keys(control)


class Hand:
    """Her hand in the shot: skin, five nails and the copy the jelly feels. All of them read the pose from one empty, HAND pose."""

    def __init__(self, s):
        own_groups(s)
        self.place = s.empty("HAND place", None, size=0.8, kind="CIRCLE")
        self.turn = s.empty("HAND turn", self.place, size=0.5)
        self.turn.rotation_mode = "ZXY"                     # rolled about its own fingers first, so the nails face the lens
        self.control = s.empty("HAND pose", self.place, size=0.3, kind="CUBE", controls=True)
        self.skin, self.gloss = s._collection("SKIN"), s._collection("NAILS")
        self.nails = {}
        for f in FINGERS:
            self.control[f], self.control[f"{f} side"] = [0.0, 0.0, 0.0], 0.0
        self.control["wrist"] = 0.0
        self.hand = self.part(s, "Hand", s.lib["Done hand"].objects[0], self.skin)
        self.feeler = self.part(s, "Feeler", s.lib["Done feeler"].objects[0], s.action)
        self.feeler.hide_render, self.feeler.display_type = True, "WIRE"
        for f in FINGERS:
            own = bpy.data.collections.new(f"NAIL {f}")
            self.gloss.children.link(own)
            self.nails[f] = self.part(s, f"Nail {f}", s.lib["Done nails"].objects[f"Done nail {f}"], own)
        me = self.feeler.data
        self.tips = {}
        for f in FOUR:
            w = np.empty(len(me.vertices), np.float32)
            me.attributes[f"{f} 2"].data.foreach_get("value", w)
            self.tips[f] = np.flatnonzero(w > 0.95)

    def part(self, s, name, source, c):
        o = d.new_object(name, source.data, c, self.turn)
        obey(o, behave(o, s.nodes["Done fingers"])[1], self.control)
        return o

    def pose(self, pose):
        for f in FINGERS:
            self.control[f], self.control[f"{f} side"] = [float(v) for v in pose[f][:3]], float(pose[f][3])
        self.control["wrist"] = float(pose["wrist"])
        self.control.update_tag()
        bpy.context.view_layer.update()

    def bend(self, finger, keys):
        """keys = [(frame, (knuckle, middle joint, last joint, sideways))]"""
        act(self.control, finger, [(f, [float(a) for a in v[:3]]) for f, v in keys])
        act(self.control, f"{finger} side", [(f, float(v[3])) for f, v in keys])

    def spot(self, finger):
        """Where a nail is now: its middle, its cuticle, its tip, and which way it looks."""
        o = self.nails[finger].evaluated_get(bpy.context.evaluated_depsgraph_get())
        ids = self.nails[finger].data["Middle, cuticle, tip"]
        return *(o.matrix_world @ o.data.vertices[i].co for i in ids), (o.matrix_world.to_3x3() @ o.data.vertices[ids[0]].normal).normalized()

    def middle(self):
        return sum((self.spot(f)[0] for f in FOUR), Vector()) / 4

    def press(self, pose, deep, finger, at, body):
        """Bring one nail to its place and close the other knuckles until every fingertip is as deep in the jelly as it should be."""
        bpy.context.view_layer.update()
        skin = BVHTree.FromPolygons([body.matrix_world @ v.co for v in body.data.vertices], [p.vertices for p in body.data.polygons])
        pose, near = dict(pose), 0.0
        for _ in range(9):
            self.pose(pose)
            gap = Vector(at) - self.spot(finger)[0]
            self.place.location += Vector((gap.x, 0, gap.z)) + PUSH * near - Vector((PUSH.x, 0, 0)) * near
            bpy.context.view_layer.update()
            o = self.feeler.evaluated_get(bpy.context.evaluated_depsgraph_get())
            now = {}
            for f, want in deep.items():
                seen = [(p - hit[0]) @ PUSH for p in (o.matrix_world @ o.data.vertices[int(i)].co for i in self.tips[f][::9]) if (hit := skin.ray_cast(p - PUSH * 30, PUSH))[0]]
                now[f] = max(seen, default=want)            # beside the bear there is nothing to press
                k, *rest = pose[f]
                if f == finger:
                    near = want - now[f]                    # for this one the whole hand comes closer or goes back
                else:
                    pose[f] = (k + max(-8, min(8, degrees((want - now[f]) / 3.2))), *rest)
        self.pose(pose)
        print("PRESS", {f: (round(now[f], 2), round(pose[f][0], 1)) for f in deep}, flush=True)
        return pose


def lamp(s, name, at, to, size, power, feather=0.5, color=(1, 1, 1), only=None, gloss=True, diffuse=True):
    """A soft window that hides from the lens. only = the one collection it lights."""
    L = bpy.data.lights.new(name, "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", *size, power, color
    if feather:
        d.feathered(L, feather)
    o = d.new_object(name, L, s.light, None, at, d.aim(at, to))
    o.visible_camera = o.visible_transmission = False
    o.visible_glossy, o.visible_diffuse = gloss, diffuse
    o.light_linking.receiver_collection = only
    return o


def leave(f):
    """How far she is on her way from the bear to the fan: off quickly, then a long soft landing."""
    return glide(max(0.0, (f - LET_GO) / (FANNED - LET_GO)) ** 0.75)


def ride(f, late=0.0):
    """How far something is off its place: it bobs up out of the depth, floats, and sinks out of the picture when she lets go."""
    come, go = max(0.0, f - 555 - late), max(0.0, f - LET_GO - 3 - late)
    return -3.2 * exp(-come / 6.5) * cos(2 * pi * come / 44) - 0.0195 * go**2


def after(f, *shoves, period=8.5, fade=8.0):
    """The wobble of something soft: shoves = [(frame, how much)], each one rings and dies away."""
    return sum(much * exp(-(f - at) / fade) * sin(2 * pi * (f - at) / period) for at, much in shoves if f > at)


def the_bear(s, hand):
    """The jelly bear on its rig. BEAR carries it; its two properties make the belly ring and the whole bear sway."""
    c = s._collection("JELLY")
    hug = s.empty("BEAR", None, BEAR, (radians(-3), radians(-5), radians(12)), 1.2, "CIRCLE", controls=True)
    hug["Ring"], hug["Sway"] = 0.0, [0.0, 0.0, 0.0]
    bpy.context.view_layer.update()
    push = (hug.matrix_world.to_3x3().inverted() @ PUSH).normalized()
    parts = [d.new_object(o.name, o.data, c, hug, o.location, o.rotation_euler) for o in sorted(s.lib["Done bear"].objects, key=lambda o: -len(o.data.vertices))]
    for i, o in enumerate(parts):
        # only the body is made finer, and once: twice looks the same at 4K and costs 5 s more a frame
        obey(o, behave(o, s.nodes["Done jelly gives way"], Hand=hand.feeler, Press=push, Swell=1.25, Finer=int(i == 0))[1], hug)
    return hug, parts, c


def shot08():
    """The brush clears the lens: her nails are done. A jelly bear bobs up into her hand; she squeezes it twice, lets it go, and her fingers open into a fan."""
    s = Float(8, "MNS", lights=(), stage=None)
    frames = range(s.first - 9, s.last + 8)
    hand = Hand(s)
    hug, bear, jelly = the_bear(s, hand)
    heavy = [m for o in (hand.hand, *bear) for m in o.modifiers]      # not needed while the poses are worked out
    for m in heavy:
        m.show_viewport = False

    # the squeeze first: everything else is counted from it
    hand.turn.rotation_euler, hand.place.rotation_euler = (radians(HOLD["tilt"]), 0, radians(HOLD["roll"])), (0, radians(HOLD["place"]), 0)
    hand.place.location = (0, -1.4, 0)
    tight = hand.press(SQUEEZE, DEEP, "middle", HOLD["middle"], bear[0])
    there = hand.place.location.copy()

    def lift(finger, by):
        """The squeeze with one fingertip this far out of the jelly."""
        k, m, last, side = tight[finger]
        return k - 0.75 * degrees(by / 3.2), m - 0.5 * degrees(by / 3.2), last, side

    for i, f in enumerate(("pinky", "ring", "middle", "index")):      # the second squeeze runs through her fingers as one soft wave
        w = WAVE + 2.5 * i
        hand.bend(f, [(546, lift(f, 1.3)), (558, lift(f, 1.05)), (LAND, lift(f, 0.40)), (PRESSED, tight[f]), (EASED - 3 + i, lift(f, 0.28)), (w, lift(f, 0.66)), (w + 5, lift(f, -0.08)), (LET_GO - 1, lift(f, 0.0)), (LET_GO + 5, lift(f, 0.9)), (FANNED, FAN[f]), (FANNED + 14, FAN[f])])
    hand.bend("thumb", [(546, FAN["thumb"])])                # out of sight behind the bear, later behind her hand
    act(hand.control, "wrist", [(LET_GO, float(SQUEEZE["wrist"])), (FANNED, float(FAN["wrist"]))])
    going = range(LET_GO, frames[-1] + 1, 2)
    turn = lambda k, f: radians(HOLD[k] + (OPEN[k] - HOLD[k]) * leave(f))
    s.key(hand.place, "rotation_euler", [(546, radians(HOLD["place"] + 7)), (LAND, radians(HOLD["place"]))] + [(f, turn("place", f) + radians(2.4 * glide((f - FANNED) / 48))) for f in going], 1)      # she never quite stands still
    for i, k in ((0, "tilt"), (2, "roll")):
        s.key(hand.turn, "rotation_euler", [(f, turn(k, f)) for f in going], i)
    s.key(hand.place, "location", [(f, there + Vector(v)) for f, v in ((546, (0.9, -1.5, 0.6)), (558, (0.6, -1.15, 0.4)), (LAND, (0.1, -0.30, 0.05)), (PRESSED, (0, 0, 0)), (EASED, (0.03, -0.16, 0)), (WAVE + 4, (0, 0, 0)), (LET_GO - 1, (0, 0, 0)))])
    # from here on the nails lead: their middle goes to its place while the hand swings round it, by the right and towards the lens, so the bear's face stays free
    s.scene.frame_set(LET_GO - 1)
    begin, path = hand.middle(), []
    for f in going:
        s.scene.frame_set(f)
        arc_ = sin(pi * leave(f))
        path.append((f, hand.place.location + begin.lerp(OPEN["middle"], leave(f)) + Vector((1.15 * arc_, -0.9 * arc_, 0.25 * arc_)) - hand.middle()))
    s.key(hand.place, "location", path)

    # the bear answers her hand
    s.key(hug, "location", [(f, BEAR + Vector((0, 0, ride(f)))) for f in frames[::2]])
    s.key(hug, "scale", [(f, (1 - 0.5 * v, 1 - 0.5 * v, 1 + v)) for f, v in ((548, 0.07), (558, 0.05), (LAND + 2, -0.045), (EASED - 3, 0.015), (EASED + 4, 0), (LET_GO, 0), (LET_GO + 4, 0.05), (LET_GO + 9, -0.03), (LET_GO + 14, 0.03))])
    for i, keys in ((0, ((548, 4), (LAND, -3), (PRESSED, -6), (EASED, -3), (WAVE + 8, -6), (LET_GO, -5), (LET_GO + 7, -17), (LET_GO + 20, -9))), (1, ((548, 6), (LAND, -4), (PRESSED, -1), (EASED, -5), (WAVE + 8, -1), (LET_GO, -2), (LET_GO + 7, -9), (LET_GO + 20, -4)))):
        s.key(hug, "rotation_euler", [(f, radians(a)) for f, a in keys], i)
    act(hug, "Ring", [(f, after(f, (LAND, 0.03), (EASED - 3, 0.05), (LET_GO + 1, 0.17))) for f in frames])
    act(hug, "Sway", [(f, [after(f, (LAND, 0.05), (EASED - 3, 0.05), (LET_GO + 1, 0.15), period=11, fade=9), after(f, (LET_GO + 1, 0.10), period=9.5, fade=9), 0.0]) for f in frames])

    # the camera waits behind the brush, draws back a little for the squeeze and closes in on the fan
    near = (WIDE[0].lerp(WIDE[1], 0.12), WIDE[1])
    s.camera([(548, *near, 85, 0), (556, *near, 85, 0), (LAND + 4, *WIDE, 85, 0), (LET_GO, *WIDE, 85, 0), (FANNED + 1, *CLOSE, 85, 0), (FANNED + 44, CLOSE[0] + Vector((0, 0.5, 0)), CLOSE[1], 85, 0)],
             focus=[(555, (0.0, -1.7, -0.9)), (LET_GO, (0.0, -1.7, -0.9)), (FANNED, OPEN["middle"] - Vector((0, 0.1, 0)))], fstop=1.2)
    sky = s.backdrop(turn=0, Seed=3.0, Accent_side=-1.0)
    backdrop.recolor(sky.data.materials[0], [(LET_GO + 1, d.BACKDROP["MNS"]), (FANNED, d.TOGETHER)])
    s.turn(sky, [(555, -0.42), (LET_GO, -0.3512), (s.last + 1, -0.30)])
    lens_light(s)
    view = pose_of(*near)
    brush = hold_brush(s, [*((f, view @ Vector(at), view.to_3x3() @ Vector(way)) for f, at, way in RUN_UP), *across_lens(view)])
    brush.visible_glossy = False                             # mirrored in the gloss it would look like a scratch on the finished nail
    show_from(brush, None, BRUSH_PASS[-1][0])

    # what floats round it: each piece a little later than the bear
    toys = s._collection("TOYS")
    for i, (name, at, size, face, late, aside) in enumerate((("pearl", (-2.55, 1.2, -0.72), 0.95, (0, 0, 0), 2.0, -0.7), ("bubble", (1.30, 0.5, 1.62), 0.58, (0, 0, 0), 1.0, 3.4), ("fur ball", (-2.12, -0.75, -1.55), 0.58, (0, 0, 0), 1.0, -0.8), ("glitter ball", (1.42, -0.1, -2.02), 0.42, (0, 0, 0), 1.5, 0.5),
                                                            ("gem", (-1.42, -1.45, -1.92), 0.46, (8, -24, 14), 0.5, -0.5), ("pearl", (1.98, 0.0, -1.78), 0.20, (0, 0, 0), 2.5, 0.9), ("pearl", (-2.72, -0.35, -0.78), 0.20, (0, 0, 0), 3.0, -1.1))):
        worlds.hover(s, toys, f"Done {name}", at, size, face, seed=i, bob=0.04, label=f"{name.upper()} {i + 1}", path=lambda f, late=late, aside=aside: (aside * glide((f - LET_GO - 4) / 20), 0, ride(f, late)))
    for i, (at, size, shine) in enumerate((((-2.95, -0.6, 1.05), 0.30, (569, 590)), ((2.55, -0.4, 1.52), 0.20, (577, 600)), ((-1.72, -1.4, 2.12), 0.15, (573, 594)), ((1.62, -1.3, -2.12), 0.24, (588,)))):
        worlds.hover(s, toys, "Done sparkle", at, size, seed=i, label=f"SPARKLE {i + 1}", shine=shine)

    # the finished nails get company: pieces of the closing row, which stay where they are on the cut (closing_row.py)
    s.scene.frame_set(s.last + 1)
    company, last, sharp = s._collection("COMPANY"), s.cam.matrix_world.copy(), OPEN["middle"] - Vector((0, 0.1, 0))
    small = closing_row.Model(last, 85, sharp)
    for o in closing_row.pieces(s, company, closing_row.EARLY, small):
        show_from(o, COMPANY)
    small.light(s, company, COMPANY)
    far = -(last.inverted() @ sharp).z
    for i, ((u, v), size, shine) in enumerate(GLEAMS):
        worlds.hover(s, company, "Done sparkle", last @ Vector(((u - 0.5) * 36 / 85 * far, (v - 0.5) * 20.25 / 85 * far, -far)), size, seed=i, bob=0.02, label=f"GLEAM {i + 1}", shine=(shine,))

    # light: a bright soft one for the skin, a tall window for every nail, the studio of the other worlds for the toys, and a glow inside the bear
    lamp(s, "Skin key", (-6.5, -9.0, 8.0), (0.5, 0, 0), (7, 7), 1900, 0.4, (1.0, 0.975, 0.95), hand.skin, gloss=False)
    lamp(s, "Skin fill", (7.0, -10.0, 0.0), (0.5, 0, 0), (8, 8), 800, 0.5, (1.0, 0.97, 0.97), hand.skin, gloss=False)
    lamp(s, "Skin rim", (7.0, 6.0, 6.0), (1, 0, 0.5), (2.5, 7), 900, 0.3, (1.0, 0.93, 0.90), hand.skin)
    lamp(s, "Skin sheen", (-5.0, -7.5, 8.0), (0.5, 0, 0), (4, 4), 300, 0.8, only=hand.skin, diffuse=False)
    lamp(s, "Nail key", (-3.0, -13.0, 3.0), (0, 0, 0), (8, 8), 1700, 0.4, only=hand.gloss, gloss=False)
    windows(s, hand, frames)
    worlds.lamps(s, toys)
    # the bear: one long window over head and belly, soft light from the front, and a lot from behind that shines through it
    worlds.sky(s, jelly)
    arc(s, "Bear window", (-0.55, 0, 0.2), -38, (-30, 78), 15, 7.0, jelly)
    arc(s, "Bear window, right", (-0.55, 0, 0.2), 60, (-32, 14), 8, 2.2, jelly)
    lamp(s, "Bear key", (-5.0, -10.0, 6.0), (-0.8, 0, 0), (7, 7), 1500, 0.5, only=jelly, gloss=False)
    lamp(s, "Bear glow", (-2.4, 7.0, 2.2), (-0.55, 0, 0.0), (7, 7), 3600, 0.5, (1.0, 0.92, 0.88), jelly, gloss=False)
    for o in s.light.objects:
        if o.light_linking.receiver_collection in (toys, jelly):
            show_from(o, None, GONE)                         # each lamp that is on costs samples, also where it lights nothing
    for m in heavy:
        m.show_viewport = True
    s.mark(Hand_lands=LAND, Squeeze=PRESSED, Wave=WAVE, Lets_go=LET_GO, Fan=FANNED)
    s.save(640)


def arc(s, name, middle, side, heights, wide, strength, only, far=12.0):
    """A tall window bent round the set, so a round form carries one long highlight from top to bottom. Only reflections see it.

    side = degrees to the right of the lens, heights = from which to which height in degrees, wide = degrees across.
    """
    u, v = np.meshgrid(np.linspace(-0.5, 0.5, 17), np.linspace(0, 1, 65))
    a, e = np.radians(side + wide * u), np.radians(heights[0] + (heights[1] - heights[0]) * v)
    P = far * np.stack((np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)), -1).reshape(-1, 3)
    soft = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    i, j = np.meshgrid(np.arange(16), np.arange(64))
    q = (j * 17 + i).ravel()
    me = bpy.data.meshes.new(name)
    me.from_pydata(P.tolist(), [], np.stack((q, q + 1, q + 18, q + 17), 1).tolist())
    me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", (soft((0.5 - np.abs(u)) / 0.22) * soft(v / 0.16) * soft((1 - v) / 0.16)).ravel().astype(np.float32))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    out, add, clear, em, t, x = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeAddShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeAttribute", "ShaderNodeMath"))
    t.attribute_name, x.operation, x.inputs[1].default_value = "tone", "MULTIPLY", strength
    for a_, b_ in ((t.outputs["Fac"], x.inputs[0]), (x.outputs[0], em.inputs["Strength"]), (clear.outputs[0], add.inputs[0]), (em.outputs[0], add.inputs[1]), (add.outputs[0], out.inputs["Surface"])):
        nt.links.new(a_, b_)
    me.materials.append(m)
    o = d.new_object(name, me, s.light, None, middle)
    o.visible_camera = o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
    o.light_linking.receiver_collection = only
    return o


def windows(s, hand, frames, far=9.0, size=(9.0, 12.0), power=2000, beside=28, own=0.5):
    """The shine on her nails: a big soft window off to the side of where a nail would mirror the lens, so the light lies along one flank.

    A nail turns by 40 degrees from its middle to its side: a window this wide fills a third of it, and each nail's own curve
    and lean decide where. The four hang almost as one (own = how far each goes with its nail). They swing round slower than
    her hand does, so the light slides over the gloss. Only the nails can stand in their way: a swelling of the jelly would
    cut the light short.
    """
    def hang(f):
        """Which way each window hangs from its nail on this frame."""
        s.scene.frame_set(f)
        eye, seen = s.cam.matrix_world.translation, {}
        for n in FOUR:
            mid, cuticle, tip, up = hand.spot(n)
            view = (eye - mid).normalized()
            seen[n] = 2 * (view @ up) * up - view, (tip - cuticle).normalized()
        both = [sum((v[k] for v in seen.values()), Vector()) / 4 for k in (0, 1)]
        for n in FOUR:
            out, along = (a.lerp(b, own).normalized() for a, b in zip(both, seen[n]))
            side = along.cross(out).normalized()             # up while she holds the bear, left when the fingers point down
            out = cos(radians(beside)) * out + sin(radians(beside)) * side
            side = along.cross(out).normalized()
            seen[n] = Matrix((side, out.cross(side), out)).transposed().to_quaternion()      # it shines along -Z and lies along the nail
        return seen

    first, last, lamps = hang(WAVE + 9), hang(s.last + 1), {}
    for n in FOUR:
        lamps[n] = L = lamp(s, f"Window, {n}", (0, 0, 0), (0, 1, 0), size, power, (0.6, 0.35), only=bpy.data.collections[f"NAIL {n}"], diffuse=False)
        L.light_linking.blocker_collection = hand.gloss
        L.rotation_mode = "QUATERNION"
        # on the fan every nail hangs straight down and a long window would look like a painted stripe: there it is shorter,
        # brightest in the middle and gone before the cuticle and the tip
        ends = [m for m in L.data.node_tree.nodes if m.type == "MAP_RANGE"][1].inputs["From Max"]
        for f, tall, soft in ((LET_GO + 8, size[1], 0.35), (FANNED - 5, 6.0, 1.0)):
            L.data.size_y, L.data.energy, ends.default_value = tall, power * tall / size[1], soft / 2
            L.data.keyframe_insert("size_y", frame=f)
            L.data.keyframe_insert("energy", frame=f)
            ends.keyframe_insert("default_value", frame=f)
    for f in frames:
        s.scene.frame_set(f)
        for n, L in lamps.items():
            L.rotation_quaternion = first[n].slerp(last[n], glide((f - LET_GO + 2) / (FANNED - LET_GO + 12)))
            L.location = hand.spot(n)[0] + L.rotation_quaternion @ Vector((0, 0, far))
            L.keyframe_insert("location", frame=f)
            L.keyframe_insert("rotation_quaternion", frame=f)


# ---------------------------------------------------------------- what check_shots.py asks of this shot
def nails():
    """Where each nail is and which way it points, by the jar that takes its place on the cut."""
    from build_manicure import SHADED

    out, deps = {}, bpy.context.evaluated_depsgraph_get()
    for finger, brand in SHADED.items():
        o = bpy.data.objects[f"Nail {finger}"]
        now = o.evaluated_get(deps)
        mid, cuticle, tip = (now.matrix_world @ now.data.vertices[i].co for i in o.data["Middle, cuticle, tip"])
        out[brand] = mid, (tip - cuticle).normalized()
    return out
