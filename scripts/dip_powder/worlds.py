"""The little world round each jar: what a piece is, and how all of them move together.

Each shade has a file of its own, world_<key>.py, with
    build(tray)    makes every piece round its own middle, facing the lens; tray("moon") hands back the collection it goes in
    PIECES         where each piece hangs on the shot's review frame, and how it moves

Everything hangs in one cluster that turns as a whole: a quarter turn away on each cut, circling on slowly while the name
is up. So pieces that touch keep touching, and the big ones behind the jar never pass in front of its lid. On top of
that each piece bobs, sways, lands a little later than the jar and wobbles like jelly when it does.
"""

from dataclasses import dataclass
from importlib import import_module
from math import atan2, degrees, exp, hypot, pi, radians, sin, tanh

import bpy
import numpy as np
from mathutils import Vector

import dip_style as d
from floating import HELD

WORLDS = {2: "rose", 3: "midnight", 4: "violet", 5: "tide"}
REVIEW = {2: 123, 3: 182, 4: 242, 5: 292}                    # the frame each world is composed for, in the middle of the calm part
QUARTER, FADE = 90.0, 8.0                                   # the cluster's turn on a cut in degrees, and how fast it dies away in frames
DRIFT = 0.36                                                # degrees a frame while the name is up
SINK = 315                                                  # shot 5: from here the cluster sinks out of the picture and the jar is alone


@dataclass
class Piece:
    name: str                       # what build() called it
    at: tuple                       # right of the jar's axis, away from the lens, above the jar's foot
    size: float = 1.0
    face: tuple = (0, 0, 0)         # how it is turned on the review frame, in degrees
    kind: str = "float"             # float. seat: under the jar, leaning with it. glint: a flat sparkle, always square to the lens
    lag: float = 1.0                # frames it trails behind the others: big and soft ones more
    bob: float = 0.05               # how far it floats up and down
    sway: tuple = (4, 5, 5)         # how far it turns about itself while the name is up, in degrees
    wobble: float = 0.07            # how much it jiggles when the turn stops: jelly 0.10, cloth and glass 0.02
    shine: tuple = ()               # glint: the frames, counted from the review frame of a two-second shot, when it flashes. Empty: it is always there
    mirrored: bool = True           # False keeps it out of reflections, if it looks like a stain on the lid


class Tray:
    """Hands out one collection per piece while a world's file is being built."""

    def __init__(self, key):
        self.key = key

    def __call__(self, name):
        c = bpy.data.collections.new(f"{self.key} {name}")
        bpy.context.scene.collection.children.link(c)
        c.use_fake_user = True
        return c


def world(key):
    return import_module(f"world_{key}")


# ---------------------------------------------------------------- the move
def swing(n, f):
    """How far round the cluster is at a frame, in degrees: about 0 while the name is up."""
    a, b = d.SHOTS[n][1], d.SHOTS[n][2] + 1
    way_in = -QUARTER * exp(-(f - a) / FADE) if n > 2 else -62 * exp(-max(f - 78, 0) / 9)
    way_out = QUARTER * exp((f - b) / FADE) if n < 5 else 0.0
    return way_in + way_out


def held(t):
    """How much of the held time is over, 0 to 1, t frames from its middle. The drift waits for it, or the cluster would turn too far
    from where it looks best; bob and sway fit one more beat in. So both whips find every piece where a two-second shot has it."""
    return (1 + tanh(t / 15)) / 2


def ring(t, period=11.0, fade=8.5):
    """The wobble of a jelly that has just stopped."""
    return 0.0 if t <= 0 else exp(-t / fade) * sin(2 * pi * t / period)


def frames_of(n):
    """A key every second frame, counted from the first frame up to the middle and from the last frame after it. Further apart, small pieces turn with a jerk."""
    a, b = d.SHOTS[n][1], d.SHOTS[n][2] + 1
    near = set(range(a - 5, a + 34, 2)) | set(range(b - 16, b + 6, 2))
    return sorted(near | set(range(a + 34, b - 16, 2)))


def place(s, root):
    """Hang shot s's world round its jar. Everything stays editable: turn "WORLD turn" and the whole cluster turns."""
    n = s.number
    key, first, best = WORLDS[n], d.SHOTS[n][1], REVIEW[n] - HELD // 2      # the review frame if the shot were not held: up to there nothing changes
    middle = swing(n, best) + swing(n, best + HELD)
    receiver = s._collection("WORLD")
    frames = frames_of(n)
    travel, lean = bpy.data.objects["FLOAT travel"], bpy.data.objects["FLOAT lean"]
    foot = root.location.z                                  # the jar's foot, counted from the edge of its lid
    rise = d.fcurve_of(travel, "location", 2)
    # the cluster leans half as far as the jar and a little later, so the jar seems to rock in it
    half = s.empty("WORLD lean", travel, size=1.6, kind="CIRCLE")
    for i in (0, 1):
        tilt = d.fcurve_of(lean, "rotation_euler", i)
        s.key(half, "rotation_euler", [(f, 0.5 * tilt.evaluate(f - 3)) for f in frames], i)
    lands = first + 10 if n > 2 else 86
    for i, p in enumerate(world(key).PIECES):
        x, y, z = p.at
        far, hold, w = hypot(x, y), degrees(atan2(x, -y)), 2.4 * i
        label = p.name.upper() if [q.name for q in world(key).PIECES].count(p.name) == 1 else f"{p.name.upper()} {i + 1}"
        about = lambda f: swing(n, f - p.lag) - middle + DRIFT * (f - best - HELD * held(f - best - 5))
        late = lambda f: 0.4 * (rise.evaluate(f - p.lag) - rise.evaluate(f)) if n == 2 else 0.0      # more, and they would sink into the lid
        sink = lambda f: -0.024 * max(0.0, f - SINK - 0.7 * p.lag) ** 2 if n == 5 else 0.0
        beat = lambda f, period: 2 * pi * ((f - best) / period + (1 - HELD / period) * held(f - best - 13))      # one more beat in the held time
        bob = lambda f: p.bob * (sin(beat(f, 78) + w) - sin(w))
        pivot = s.empty(f"{label} orbit", lean if p.kind == "seat" else half, size=0.4, kind="SINGLE_ARROW")
        s.key(pivot, "rotation_euler", [(f, radians(hold + about(f)) if far > 1e-3 else radians(about(f))) for f in frames], 2)
        s.key(pivot, "location", [(f, foot + z + (bob(f) if p.kind != "seat" else 0.0) + late(f) + sink(f)) for f in frames], 2)
        if p.kind == "glint":
            hook = s.empty(f"{label} hook", pivot, (0, -far, 0), size=0.1)
            c = hook.constraints.new("COPY_ROTATION")
            c.target = s.cam
            o = s.instance(f"{key} {p.name}", hook, rot=(-pi / 2, 0, 0), scale=p.size, label=label)
            if p.shine:                                     # the first flash comes early, the last one late, and one more in the held time between them
                shine = [best + round(f0) for f0 in (p.shine[0], sum(p.shine) / len(p.shine) + HELD / 2, p.shine[-1] + HELD)]
                s.key(o, "scale", [(f0 + k, (p.size * max(v, 0.001),) * 3) for f0 in shine for k, v in ((-8, 0.0), (-3, 0.75), (0, 1.0), (3, 0.75), (8, 0.0))])
                s.key(o, "rotation_euler", [(f0 + k, radians(v)) for f0 in shine for k, v in ((-8, -30), (0, 0), (8, 30))], 1)
            o.visible_glossy = o.visible_transmission = False
        else:
            o = s.instance(f"{key} {p.name}", pivot, (0, -far, 0), scale=p.size, label=label)
            still = [radians(a) for a in p.face]
            still[2] -= radians(hold) if far > 1e-3 else 0.0
            for k in range(3):
                s.key(o, "rotation_euler", [(f, still[k] + radians(p.sway[k]) * sin(beat(f, 88)) * (p.kind != "seat")) for f in frames], k)

            def shape(f):
                j = p.wobble * ring(f - lands - p.lag) + 0.012 * sin(2 * pi * f / 46 + w) * (p.wobble > 0.05)
                return p.size * (1 + 0.6 * j), p.size * (1 + 0.6 * j), p.size * (1 - j)

            s.key(o, "scale", [(f, shape(f)) for f in frames])
            o.visible_glossy = p.mirrored
        s.action.objects.unlink(o)
        receiver.objects.link(o)
    lamps(s, receiver)
    return receiver


def hover(s, receiver, name, at, size=1.0, face=(0, 0, 0), sway=(4, 5, 5), seed=0, bob=0.05, path=None, turn=None, parent=None, label=None, shine=None, mirrored=True, into=None):
    """One piece floating on its own, for shots with several jars. path(frame) gives an offset, for coming and going;
    turn(frame) an extra turn about its own upright axis, in degrees. shine = frames when a sparkle flashes.
    into = a small model of another shot (closing_row.py): then all of this counts in that shot's frames and places."""
    w, frames = 2.4 * seed, range(s.first - 2, s.last + 6, 2)
    time, put = (lambda f: f - into.ahead, into.point) if into else (lambda f: f, Vector)
    label = label or f"{name.upper()} {seed}"
    away = path or (lambda f: Vector((0, 0, 0)))
    float_ = lambda f: Vector(at) + Vector((0, 0, bob * sin(2 * pi * f / 84 + w))) + Vector(away(f))
    hold = s.empty(f"{label} path", parent, size=0.3, kind="SINGLE_ARROW")
    s.key(hold, "location", [(f, put(float_(time(f)))) for f in frames])
    if into:
        hold.rotation_euler, hold.scale = into.turn.to_euler(), (into.size,) * 3
    if shine is None:
        o = s.instance(name, hold, scale=size, label=label)
        for k in range(3):
            s.key(o, "rotation_euler", [(f, radians(face[k] + sway[k] * sin(2 * pi * time(f) / 88 + w + k) + (turn(time(f)) if turn and k == 2 else 0))) for f in frames], k)
        o.visible_glossy = mirrored
    else:
        c = hold.constraints.new("COPY_ROTATION")
        c.target = s.cam
        o = s.instance(name, hold, rot=(-pi / 2, 0, 0), scale=size, label=label)
        if shine:
            s.key(o, "scale", [(f0 + k, (size * max(v, 0.001),) * 3) for f0 in shine for k, v in ((-8, 0.0), (-3, 0.75), (0, 1.0), (3, 0.75), (8, 0.0))])
        o.visible_glossy = o.visible_transmission = False
    s.action.objects.unlink(o)
    receiver.objects.link(o)
    return o


def lamps(s, receiver):
    """Big soft studio windows that only the pieces see, so the jars and lids keep the reflections they were tuned for."""
    for name, at, size, power, soft, to, shows in (
        ("Jelly window", (-5.3, -7.4, 7.0), (8.6, 2.8), 1000, 0.06, (0, 0, 1.0), "gloss"),        # the one long highlight on everything shiny. It must hang inside the neutral shell (13.4), which swallows what is behind it
        ("Jelly square", (4.8, -10.0, 5.0), (0.95, 0.95), 170, 0.0, (0, 0, 0.8), "gloss"),        # and the small square one
        ("Jelly side", (8.0, -1.5, 1.8), (1.5, 6.5), 420, 0.35, (0, 0, 0.8), "all"),
        ("Jelly key", (-6.0, -8.5, 8.0), (7.0, 6.0), 620, 0.5, (0, 0, 1.0), "soft"),
        ("Jelly from below", (-1.0, -7.0, -6.0), (9.0, 5.0), 420, 0.5, (0, 0, 0.5), "soft"),
        ("Jelly glow", (-2.5, 8.0, 5.5), (7.0, 6.0), 950, 0.5, (0, 0, 0.8), "all"),
    ):
        L = bpy.data.lights.new(name, "AREA")
        L.shape, L.size, L.size_y, L.energy = "RECTANGLE", *size, power
        if soft:
            d.feathered(L, soft)
        o = d.new_object(name, L, s.light, None, at, d.aim(at, to))
        o.visible_camera = o.visible_transmission = False
        o.visible_glossy, o.visible_diffuse = shows != "soft", shows != "gloss"
        o.light_linking.receiver_collection = receiver
    sky(s, receiver)
    spare(s, receiver)


def spare(s, receiver):
    """The flags the metal lids need would draw bands on glossy pieces: swap them for a copy that skips the pieces."""
    if "FLOAT_flats" not in s.scene.collection.children:
        return
    shell = s.lib["FLOAT_flats"].objects[0]
    s.scene.collection.children.unlink(s.lib["FLOAT_flats"])
    o, others = d.new_object("Neutral flats", shell.data, s.light, None, shell.location), bpy.data.collections.new("All but the pieces")
    o["amount"] = shell["amount"]
    for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
        setattr(o, f"visible_{ray}", getattr(shell, f"visible_{ray}"))
    others.children.link(receiver)
    others.collection_children[0].light_linking.link_state = "EXCLUDE"
    o.light_linking.receiver_collection = others


def panes(s, receiver, parent=None):
    """The two bright windows as glowing cards that only the pieces mirror. Unlike lamps they cost the powder no samples."""
    m = bpy.data.materials.new("Window pane")
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    out, add, clear, em = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeAddShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission"))
    em.inputs["Strength"].default_value = 11.0
    for a, b in ((clear.outputs[0], add.inputs[0]), (em.outputs[0], add.inputs[1]), (add.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)                                  # see-through, or the chrome lid would mirror the cards as black blocks
    for name, at, (w, h) in (("Pane long", (-5.3, -7.4, 6.4), (8.0, 2.6)), ("Pane square", (4.6, -9.4, 4.4), (1.0, 1.0))):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(m)
        o = d.new_object(name, me, s.light, parent, at, d.aim(at, (0, 0, 0)))
        o.visible_camera = o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
        o.light_linking.receiver_collection = receiver


def sky(s, receiver, R=12.6, middle=0.9, bright=1.0):
    """What the pieces mirror instead of the flags the metal lids need: an even studio, bright above, quieter in front.

    It only adds light, and only for the pieces; for them the neutral shell behind it stays dark.
    """
    step = lambda x, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - lo) / (hi - lo), 0, 1))
    az, el = np.linspace(-np.pi, np.pi, 96, endpoint=False), np.radians(np.linspace(-90, 90, 49))
    A, E = np.meshgrid(az, el)
    P = np.stack((np.cos(E) * np.sin(A), -np.cos(E) * np.cos(A), np.sin(E)), -1).reshape(-1, 3)
    front = step(-P[:, 1], 0.2, 1.0)
    tone = bright * (0.30 + 0.62 * step(P[:, 2], -0.75, 0.85)) * (1 - 0.52 * front)
    n = len(az)
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(el) - 1) for i in range(n)]
    me = bpy.data.meshes.new("Jelly sky")
    me.from_pydata((P * R).tolist(), [], faces)
    me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", tone)
    m = bpy.data.materials.new("Jelly sky")
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    out, add, clear, em, t = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeAddShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission", "ShaderNodeAttribute"))
    t.attribute_name, em.inputs["Color"].default_value = "tone", (1.0, 0.965, 0.955, 1)
    for a, b in ((t.outputs["Fac"], em.inputs["Strength"]), (clear.outputs[0], add.inputs[0]), (em.outputs[0], add.inputs[1]), (add.outputs[0], out.inputs["Surface"])):
        nt.links.new(a, b)
    me.materials.append(m)
    o = d.new_object("Jelly sky", me, s.light, None, (0, 0, middle))
    o.visible_camera = o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
    o.light_linking.receiver_collection = receiver
    return o
