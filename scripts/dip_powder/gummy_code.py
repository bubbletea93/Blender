"""Shot 10: sweets rain onto a slab of milk jelly and lie there as a code any phone can read, up long enough to be scanned."""

from math import exp, pi, radians, sin

import bpy
from mathutils import Vector

import backdrop
import dip_style as d
import world_link
import worlds
from floating import Float, around
from nail_done import arc
from shot_tools import behave, show_from
from world_code import RINGS, eyes
from world_link import PAT_AT

FIRST, LAST = d.SHOTS[10][1:]
MIDDLE = Vector((0, 0, 0.05))                               # where the middle of the code hangs
COMPLETE = FIRST + 80                                       # the last eye lands: from here on phones can read it
COVERED = LAST + 1 - 10                                     # and here the petal begins to cross it
EVERY = 60                                                  # frames from one pat of the bear to the next
PATS = tuple(range(COMPLETE + 40, COVERED - 29, EVERY))     # when it pats the tile


def linked_parts():
    """The sweets, the tile and what moves them. They get animated here, so the shot takes them out of their collections."""
    with bpy.data.libraries.load(str(d.WORLD["code"]), link=True) as (src, own):
        own.objects, own.node_groups = list(src.objects), [g for g in src.node_groups if g.startswith("Code ")]
    return {o.name: o for o in own.objects}, {g.name: g for g in own.node_groups}


def pose(f):
    """How the tile hangs in the air at a frame: height, and in degrees its tilt to the lens and to the side. It floats, and it gives way where an
    eye lands or the bear pats it."""
    height, back, side = 0.028 * sin(2 * pi * (f - COMPLETE) / 100), 0.5 * sin(2 * pi * f / 134), 0.6 * sin(2 * pi * f / 118 + 1)
    for (x, z), when, hard in [(e, COMPLETE + w, 1.3) for e, w in zip(eyes(), RINGS)] + [(PAT_AT, w, 0.5) for w in PATS]:
        swing = hard * exp(-(f - when) / 9) * sin(2 * pi * (f - when) / 22) if f > when else 0.0
        back, side = back - swing * z / 1.4, side + swing * x / 1.4
    return height, back, side


def light(s, box, sweets):
    """The studio of the other worlds. Its long window would draw a white line across every ring of an eye and cut it in two for a phone. So the sweets
    get it as a faint sheen, and a small window for one short glint each, at the upper left."""
    both = bpy.data.collections.new("Everything that floats")
    for c in (box, sweets):
        both.children.link(c)
    worlds.lamps(s, both)
    long = bpy.data.objects["Jelly window"]
    for o in (long, bpy.data.objects["Jelly side"]):
        o.light_linking.receiver_collection = box
    for name, size, power in (("Sweet sheen", (long.data.size, long.data.size_y), 130), ("Sweet window", (4.2, 2.2), 760)):
        L = bpy.data.lights.new(name, "AREA")
        L.shape, L.size, L.size_y, L.energy = "RECTANGLE", *size, power
        o = d.new_object(name, L, s.light, None, long.location, long.rotation_euler)
        o.visible_camera = o.visible_transmission = o.visible_diffuse = False
        o.light_linking.receiver_collection = sweets
    # one more window glides over the tile while the code is up, from the left to the right and a little aslant
    slab = bpy.data.collections.new("The bare tile")
    for name in ("Tile", "Tile mango"):
        slab.objects.link(bpy.data.objects[name])
    glide = arc(s, "Gliding window", MIDDLE, 0, (-34, 34), 9, 40, slab)
    glide.rotation_euler.y = radians(18)
    s.key(glide, "rotation_euler", [(f, radians(-30 + 0.2 * (f - COMPLETE + 20))) for f in range(COMPLETE - 20, LAST + 21, 20)], 2)


def shot10():
    s = Float(10, "Together")
    s.scene["Shade"] = "all four"
    look = lambda f, az, el, dist: (f, *around(MIDDLE, dist, az, el, 70))
    span = COVERED - COMPLETE
    # the lens is as wide open as in the shots before and after while the petal crosses, and sharper in between
    s.camera([look(FIRST - 4, -3.6, 4.4, 21.3), look(COMPLETE - 5, -1.6, 3.0, 20.8), look(COMPLETE + round(0.45 * span), 3.0, 3.8, 20.7), look(LAST + 6, -2.2, 2.6, 21.1)],
             focus=[(FIRST, MIDDLE + Vector((0, -0.03, 0)))], fstop=[(FIRST + 2, 0.40), (FIRST + 14, 0.60), (COVERED, 0.60), (LAST - 1, 0.40)])
    box, sweets = s._collection("WORLD"), s._collection("SWEETS")
    parts, groups = linked_parts()
    tile = s.empty("TILE", None, MIDDLE, size=1.2, kind="CIRCLE", controls=True)
    hangs = [(f, *pose(f)) for f in range(FIRST - 4, LAST + 7, 2)]
    s.key(tile, "location", [(f, MIDDLE.z + up) for f, up, _, _ in hangs], 2)
    s.key(tile, "rotation_euler", [(f, radians(back)) for f, _, back, _ in hangs], 0)
    s.key(tile, "rotation_euler", [(f, radians(side)) for f, _, _, side in hangs], 2)
    clock = {"Complete": COMPLETE, "First pat": PATS[0], "Every": EVERY, "Pats": len(PATS), "Pat from": (PAT_AT[0], 0.0, PAT_AT[1])}
    for name, mesh, group, more in (("Tile", "Tile", "Code tile", {}), ("Tile mango", "Tile mango", "Code tile", {}), ("Code", "Code points", "Code sweets", {"Gummy": parts["Gummy"], "Ring": parts["Eye ring"], "Ball": parts["Eye ball"]})):
        o = d.new_object(name, parts[mesh].data, sweets if name == "Code" else box, tile)
        o.driver_add(behave(o, groups[group], **clock, **more)[1]["Frame"]).driver.expression = "frame"
    light(s, box, sweets)
    world_link.hang(s, tile, box)
    # the pale mix of the shots on both sides turns into candy while the petal is still close, and back while it covers everything
    sky = s.backdrop(d.TOGETHER, turn=0, Seed=3.0, Accent_side=-1.0)
    backdrop.recolor(sky.data.materials[0], [(FIRST + 1, d.TOGETHER), (FIRST + 25, d.CANDY), (LAST - 2, d.CANDY), (LAST + 1, d.TOGETHER)])
    s.turn(sky, [(f, -0.125 + 0.35 * sin(pi * (f - FIRST) / (LAST + 1 - FIRST)) ** 2) for f in range(FIRST, LAST + 2, 6)])
    show_from(s.petal_wipe(FIRST).children[0], None, FIRST + 20)
    out = s.petal_wipe(LAST + 1)
    out.name = "LENS WIPE, out"
    show_from(out.children[0], LAST - 20)
    s.mark(Code_complete=COMPLETE, Petal_passes=COVERED)
    s.save(COMPLETE + 60)
