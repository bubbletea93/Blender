"""Build the six ZEN builder gel shots in place.

    blender -b --factory-startup --python scripts/zen_builder_gel/build_shots.py -- 1 2 3 4 5 6

Each shot is one canonical .blend linked to assets/products/zen_builder_gel.blend.
Running this overwrites the shot files named on the command line, so commit hand edits
first (or make them here). Style and shot plan: notes/zen_builder_gel_style_and_shots.md
"""

import random
import sys
from math import atan2, cos, exp, pi, radians, sin, sqrt
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zen_style as z  # noqa: E402
from shot_common import Shot, compatible_eulers  # noqa: E402

# Cameras that two neighbouring shots share, so the cuts land circle on circle.
CUT_1_2 = dict(eye=(-2.4, -9.0, 3.3), aim=(-0.55, 0, 1.0), lens=60, roll=0)
JAR_START = -0.9  # shot 1 sets the jar down here; the gel shoves it to the centre mark
CUT_2_3 = dict(eye=(0.0, -1.15, 7.6), aim=(0, 0, 1.45), lens=62, roll=0)
# 3 to 4: seen from the falling drop, which both shots keep in the middle of the frame
CUT_3_4 = dict(eye=(0.35, -2.25, 0.95), aim=(0, 0, 0), lens=70, roll=0)
JAR_BY_HAND = (-4.3, 1.4, 0)  # shot 4's jar; the camera ends over it as shot 5 begins over its own
CUT_4_5 = dict(eye=(0.0, -1.15, 7.6), aim=(0, 0, 1.25), lens=62, roll=0)
OVAL = (6.9, 4.0)             # shot 5 lands its drops on this ring, #06 nearest the camera
CUT_5_6 = dict(eye=(0.0, -7.9, 4.5), aim=(0, -4.02, 0.24), lens=58, roll=0)   # onto drop #06 ...
POOL_6 = dict(eye=(0.0, -4.74, 7.28), aim=(0, 0.20, 1.37), lens=58, roll=0)  # ... which becomes jar #06, seen from that jar


def shifted(cut, by):
    """A shared camera, moved along with whatever it is framed on."""
    return dict(cut, eye=tuple(a + b for a, b in zip(cut["eye"], by)), aim=tuple(a + b for a, b in zip(cut["aim"], by)))


def key(frame, cut):
    return (frame, cut["eye"], cut["aim"], cut["lens"], cut["roll"])


def shot1():
    """Petal burst: a magnolia bud unfolds petal by petal, bursts open on the jar, hangs in the air, then the jar drops into place."""
    import numpy as np

    from build_library import petal_mesh
    from gel_ribbon import curve

    s = Shot(1)
    ramp = s.ramp([(-2, -31), (0, -30), (14, -22), (32, -9), (46, 0), (54, 4.5), (66, 12.5), (75, 16.5), (97, 26.5), (106, 34), (118, 53), (125, 62), (127, 65)])
    jar, _ = s.jar()
    jar.rotation_mode = "ZYX"      # Z = spin about the jar's own axis, X = lean towards camera
    mid = 0.88                     # half the closed jar's height
    path = [(0, (0, 0, 3.0)), (3, (0, 0, 3.0)), (15, (0, 0, 3.55)), (27, (-0.10, 0, 3.70)), (38, (-0.45, 0, 2.85)), (46, (-0.78, 0, 1.70)), (51, (JAR_START, 0, 0.96))]
    lean = [(0, 0), (3, 3), (15, 38), (27, 34), (40, 7), (51, 3.0), (55, -1.2), (58, 0.4), (61, 0)]
    spin = [(-30, -235), (0, -212), (3, -200), (15, -15), (27, 9), (50, 350), (56, 360), (61, 360)]
    poses = []
    for t in list(range(-30, 0, 5)) + list(range(0, 62)):
        th = radians(curve(lean, t)[0])
        rest = mid * cos(th) + 1.5 * sin(abs(th))   # centre height with the low edge on the paper
        c = curve(path, t)
        cz = rest if t >= 51 else max(c[2], rest)
        poses.append((t, (c[0], c[1] + mid * sin(th), cz - mid * cos(th)), (th, 0, radians(curve(spin, t)[0])), None))
    z.drive_transform(jar, ramp, poses)

    # the bud: two whorls of tepals that uncurl, then let go one by one
    rnd = random.Random(7)
    # the outer whorl folds down first, while the inner one still holds the jar half hidden
    unfold = [
        [(-30, 0.0), (-20, 0.03), (-10, 0.15), (-3, 0.27), (3, 0.36), (6, 0.52), (10, 0.92), (13, 1.06), (17, 0.98), (27, 1.05), (45, 1.10)],
        [(-30, 0.0), (-25, 0.05), (-14, 0.36), (-6, 0.54), (3, 0.64), (6, 0.74), (10, 0.98), (13, 1.06), (17, 0.98), (27, 1.05), (45, 1.10)],
    ]
    order = list(range(12))
    rnd.shuffle(order)
    for w, (length, width, opened) in enumerate([(5.2, 2.9, 66), (5.9, 2.8, 88)]):
        shapes, opening = [], unfold[w]
        for t in (-30, -25, -21, -17, -14, -11, -8, -5, -2, 0, 3, 4.5, 6, 7.5, 9, 10.5, 12, 14, 17, 22, 27, 45):
            o = curve(opening, t)[0]
            me = petal_mesh("tmp", s.mat["Magnolia petal"], length, width, 0.55 - 0.17 * o, 3.3 - 2.4 * o, 0.09, 21 + w, 40, 24, 1.2 - 0.85 * o)
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            shapes.append((t, co))
            if len(shapes) == 1:
                body = me
                body.name = f"Bloom petal {'inner' if w == 0 else 'outer'}"
            else:
                bpy.data.meshes.remove(me)
        for k in range(6):
            a, wide = 60 * k + 30 * w + rnd.uniform(-5, 5), opened + rnd.uniform(-7, 7)
            twist, late = rnd.uniform(-0.12, 0.12), rnd.uniform(-0.7, 0.7)
            leave = 27 + 1.0 * order[w * 6 + k]
            axis = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
            rate, gust = rnd.uniform(3.0, 6.5) * rnd.choice((-1, 1)), rnd.uniform(0.85, 1.35)

            def attached(t, opening=opening, late=late):
                late = late * (1 + 3 * min(1, max(0, -t / 12)))     # early on the petals take turns
                c = Vector(curve(path, min(t, 27)))
                m = Matrix.Translation(c) @ Matrix.Rotation(radians(curve([(0, 2), (3, 4), (15, 35), (27, 31)], t)[0]), 4, "X")
                m = m @ Matrix.Rotation(radians(a + curve([(-30, -46), (0, -34), (3, -32), (15, 0), (27, 9), (70, 20)], t)[0]), 4, "Z")
                m = m @ Matrix.Translation((0, 0.88, -1.95 - 0.10 * w)) @ Matrix.Rotation(pi / 2 - radians(wide * curve(opening, t - late)[0]), 4, "X")
                return m @ Matrix.Rotation(twist, 4, "Y")

            def pose(t):
                if t <= leave:
                    return attached(t)
                m, d = attached(leave), t - leave
                centre = m @ Vector((0, length * 0.45, 0))
                out = (centre - Vector(curve(path, 27))).normalized()
                go = out * (0.09 * d + 0.021 * gust * d * d) + Vector((0, 0.002, 0.004)) * d * d * (out.z > -0.1)
                return Matrix.Translation(centre + go) @ Matrix.Rotation(radians(rate * d), 4, axis) @ Matrix.Translation(-centre) @ m

            o = z.new_object(f"BLOOM {'INNER' if w == 0 else 'OUTER'} {k + 1}", body, s.action)
            sub = o.modifiers.new("Smooth", "SUBSURF")
            sub.levels, sub.render_levels = 0, 1
            ts = list(range(-30, 0, 2)) + [0, 2, 3] + [3 + 0.75 * i for i in range(1, 17)] + list(range(16, 28, 2)) + [27 + 1.5 * i for i in range(30)]
            ts = sorted(set(ts))
            ms = [pose(t) for t in ts]
            z.drive_transform(o, ramp, [(t, tuple(m.translation), e, None) for t, m, e in zip(ts, ms, compatible_eulers(ms))])
        first = bpy.data.objects[f"BLOOM {'INNER' if w == 0 else 'OUTER'} 1"]
        z.flipbook(first, shapes, ramp)

    # the flower's own heart and stem, so there is never a hole under the jar
    pink, bark = s.mat["Magnolia petal"], s.mat["Magnolia bark"]
    cup = z.lathe("Flower heart", [(0, 0.02), (0.55, 0.06), (0.92, 0.22), (1.10, 0.50), (1.13, 0.46), (0.98, 0.10), (0.66, -0.16), (0.30, -0.34), (0.17, -0.46), (0.13, -0.70), (0.12, -1.30), (0, -1.30)], [pink, bark], 96)
    for p in cup.polygons:
        p.material_index = int(p.center.z < -0.20)
    heart = z.new_object("BLOOM HEART", cup, s.action)
    rows = []
    for t in [0, 2, 3] + list(range(4, 17)) + [18, 20, 22, 24, 26, 27, 28, 30, 32, 34, 36, 38]:
        m = Matrix.Translation(Vector(curve(path, min(t, 27)))) @ Matrix.Rotation(radians(curve([(0, 2), (3, 4), (15, 35), (27, 31)], t)[0]), 4, "X") @ Matrix.Translation((0, 0, -2.02))
        rows.append((t, tuple(m.translation), tuple(m.to_euler()), max(0.001, 1 - z.smoothstep(28, 37, t))))
    z.drive_transform(heart, ramp, rows)

    # small loose petals thrown out by the burst; some hang close to the lens
    hang = [(-1.62, -5.2, 5.35, 0.34, 0), (1.72, -5.0, 4.05, 0.34, 1), (-2.35, -3.2, 3.30, 0.42, 2), (2.45, -2.8, 5.30, 0.42, 3), (-2.9, -0.8, 5.5, 0.48, 1), (3.1, -0.9, 3.4, 0.46, 2), (1.25, 0.6, 5.75, 0.46, 0), (-1.2, 1.8, 6.0, 0.50, 3), (3.1, 1.0, 5.4, 0.52, 0), (-3.4, -0.5, 3.7, 0.50, 1)]
    for i, (x, y, h, size, kind) in enumerate(hang):
        o = s.instance(f"Petal_{kind}", label=f"LOOSE PETAL {i + 1}", scale=size)
        start, goal = Vector((0, 0, 4.3)), Vector((x, y, h))
        q0 = Euler((rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))).to_quaternion()
        axis = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        rate, gust, leave = rnd.uniform(5, 9) * rnd.choice((-1, 1)), rnd.uniform(0.9, 1.4), rnd.uniform(26, 32)
        rows = []
        for t in sorted(set([0, 2.5] + [2.5 + 0.75 * k for k in range(1, 18)] + list(range(16, 28, 2)) + [27 + 1.5 * k for k in range(30)])):
            k = 1 - exp(-max(0, t - 3) / 3.0)
            p = start.lerp(goal, k) + (goal - start).normalized() * 0.035 * max(0, t - 6)
            d = max(0, t - leave)
            p += 0.5 * d * d * gust * Vector((0.030 if x > 0 else -0.030, 0.004, 0.016))
            rows.append((t, tuple(p), Matrix.Rotation(radians(rate * t), 4, axis) @ q0.to_matrix().to_4x4()))
        z.drive_transform(o, ramp, [(t, p, e, None) for (t, p, _), e in zip(rows, compatible_eulers([m for _, _, m in rows]))])
    s.camera(
        [
            (-2, (1.3, -12.6, 3.5), (0, 0, 3.1), 46, -4), (0, (1.3, -12.5, 3.5), (0, 0, 3.1), 46, -4),
            (44, (1.0, -11.6, 5.0), (0, 0, 3.3), 46, -3), (70, (0.8, -10.6, 5.7), (0, 0, 3.45), 48, -2),
            (97, (-0.9, -9.3, 5.7), (-0.06, 0, 3.60), 54, 2),
            key(121, CUT_1_2), key(127, CUT_1_2),
        ],
        focus=[(0, (0, -1.6, 3.0)), (44, (0, -1.6, 3.4)), (70, (0, -1.2, 3.7)), (97, (-0.1, -1.2, 3.8)), (121, (-0.9, -1.4, 1.0))],
        fstop=0.42,
    )
    s.mark(BUD=0, UNFOLD=14, OPENS=50, JAR_HANGS=75, LET_GO=99, LAND=117)
    s.save(review=84)


def shot2():
    """Gel nudge: jelly beads flood in, tip the jar in slow motion, then the lid pops to reveal the gel."""
    import bmesh
    import numpy as np

    import bead_sim
    import gel_contact

    s = Shot(2)
    ramp = s.ramp([(124, 0.5), (126, 3), (142, 21), (148, 25), (169, 34.5), (175, 41), (185, 62), (197, 88), (199, 92)])
    jar, lid = s.jar(fill=True)
    tracks, radii, poses = bead_sim.performance(jar_start=(JAR_START, 0, 0))
    end = poses[58][1]
    ms = []
    for t, (rot, at) in enumerate(poses):
        k = z.smoothstep(46, 60, t)            # lands exactly on shot 3's mark
        m = Matrix([list(row) for row in rot])
        m = m.to_quaternion().slerp(Quaternion(), k).to_matrix().to_4x4()
        m.translation = Vector((at[0] - end[0] * k, at[1] - end[1] * k, max(0.0, at[2]) * (1 - k)))
        ms.append(m)
    ts = [t for t in range(len(ms)) if t <= 64]
    z.drive_transform(jar, ramp, [(t, tuple(ms[t].translation), e, None) for t, e in zip(ts, compatible_eulers([ms[t] for t in ts]))])
    # the lid unscrews and flies past camera
    lift = [(0, 0, 0), (59, 0, 0), (62, 0.10, -28), (66, 0.75, -80), (71, 2.3, -135), (77, 4.6, -190), (84, 7.4, -240), (92, 10.5, -280)]
    z.drive_transform(lid, ramp, [(t, (0.055 * h * h * 0.9, 0.05 * h * h * 0.6, 1.085 + h), (radians(-3.2 * h), radians(4.6 * h), radians(a)), None) for t, h, a in lift])

    balls = bpy.data.collections.new("BEAD CONTROLS")
    s.action.children.link(balls)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    unit = bpy.data.meshes.new("Bead")
    bm.to_mesh(unit)
    bm.free()
    for i, r in enumerate(radii):
        o = z.new_object(f"BEAD {i + 1:02}", unit, balls)
        o.scale = (r,) * 3
        o.display_type = "BOUNDS"
        o.display_bounds_type = "SPHERE"
        o.hide_render = True
        steps = list(range(0, 64, 2)) + list(range(64, len(tracks), 3))
        for c in range(3):
            z.drive(o, "location", ramp, [(t, float(tracks[t][i][c])) for t in steps], c)
    skin = z.new_object("GEL BEADS / contact skin", z.new_mesh("Gel beads", [], []), s.action)
    mod = skin.modifiers.new("Gel contact", "NODES")
    mod.node_group = gel_contact.build("ZEN gel contact", balls, jar, s.mat[f"Jelly_{z.HERO:02}"], s.mat["Gel bubble"])
    s.camera(
        [
            key(124, CUT_1_2), key(126, CUT_1_2),
            (142, (-1.90, -9.6, 2.75), (-0.45, 0, 1.34), 52, 2),
            (171, (0.45, -9.0, 2.95), (0.05, 0, 1.30), 54, -3),
            (182, (0.45, -5.9, 5.9), (0.02, 0, 1.30), 59, -2),
            key(195, CUT_2_3), key(199, CUT_2_3),
        ],
        focus=[(126, (-0.6, -1.3, 1.0)), (171, (0, -1.4, 1.0)), (195, (0, 0, 1.4))],
        fstop=0.42,
    )
    s.mark(FLOOD=126, HIT=142, SLOW=150, ROCK_BACK=173, LID_POPS=184)
    s.save(review=158)


def shot3():
    """Brush lift: the texture shot. The brush dips, draws a slow ribbon until it snaps, then the gel it kept falls as one drop."""
    import gel_ribbon as g

    s = Shot(3)
    ramp = s.ramp([(196, -5), (198, -3), (209, 13), (216, 21), (238, 33), (262, 47), (272, 54.5), (279, 60), (291, 69), (305, 78), (312, 82.5), (319, 88), (321, 89.6)])
    s.jar(lid=False)
    # keep the black inside of the jar out of the gel's reflections (see also gel_ribbon.soften)
    bpy.data.objects["ZEN_base"].visible_glossy = False
    frames = g.bake()
    me = z.new_mesh("Gel ribbon", [tuple(v) for v in frames[0][1]], g.faces(), s.mat[f"Gel_{z.HERO:02}"])
    me.attributes.new("soften", "FLOAT", "POINT").data.foreach_set("value", g.soften())
    me.attributes.new("firm", "FLOAT", "POINT").data.foreach_set("value", g.firm())
    ribbon = z.new_object(f"GEL {z.HERO:02} / ribbon", me, s.action)
    ribbon["firming"] = 0.0
    z.drive(ribbon, '["firming"]', ramp, [(g.SNAP, 0.0), (g.DRIP - 3, 1.0)])
    z.flipbook(ribbon, frames, ramp)
    sub = ribbon.modifiers.new("Smooth reflections", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    brush = s.instance("Brush", label="BRUSH")
    ts = sorted(set(g.sample_times() + [-8.0, -5.0, -2.0, 0.0, 2.0, 4.0, 92.0]))
    ms = [g.brush_matrix(t) for t in ts]
    z.drive_transform(brush, ramp, [(t, tuple(m.translation), e, None) for t, m, e in zip(ts, ms, compatible_eulers(ms))])
    # the camera leaves the jar with the brush, closes in on the drop and falls with it into the next shot
    stay = [(279, (-0.6, -7.0, 2.85), (-0.20, 0, 2.34), 60, -2), (300, (-1.5, -5.6, 3.3), (-1.7, -0.2, 2.9), 64, -1)]
    follow = []
    for f in range(282, 322):
        c = Vector(g.drop_centre(s.source(f)))
        k = z.smoothstep(281, 308, f)
        wide = min(1.0, (f - 279) / 21)
        eye, at = (Vector(stay[0][i]).lerp(Vector(stay[1][i]), wide) for i in (1, 2))
        near = shifted(CUT_3_4, c)
        follow.append((f, tuple(eye.lerp(Vector(near["eye"]), k)), tuple(at.lerp(Vector(near["aim"]), k)), 60 + 10 * k, -2 * (1 - k)))
    s.match("MATCH OUT", g.drop_centre(s.source(s.last)))
    s.camera(
        [
            key(196, CUT_2_3), key(198, CUT_2_3),
            (211, (0.9, -4.7, 4.1), (0.05, 0, 1.55), 72, 3),
            (234, (0.6, -5.2, 3.15), (-0.06, 0, 1.86), 70, 1.5),
            (260, (-0.15, -6.5, 2.9), (-0.16, 0, 2.18), 63, -1),
            *follow,
        ],
        focus=[(198, (0, 0, 1.3)), (211, (0.1, -0.1, 1.45)), (234, (-0.08, -0.12, 1.75)), (260, (-0.15, -0.1, 2.1)), (276, (-0.25, -0.06, 2.3))]
        + [(f, tuple(g.drop_centre(s.source(f)) + (0, -0.10, 0.05))) for f in range(284, 322)],
        fstop=[(272, 0.24), (308, 0.50)],
    )
    s.instance("Magnolia_twig", loc=(10.4, 7.4, 1.5), rot=(radians(-14), radians(8), radians(160)), scale=0.95)
    s.mark(DIP=204, LIFT=216, STRETCH=250, SNAP=277, DROP_GATHERS=290, LETS_GO=311)
    s.save(review=250)


LID_LEANS = ((0, -2.83, 0.551), (radians(21.3), 0, 0))   # resting on the paper and the jar's own shoulder


def shot4():
    """Nail: the drop lands, the brush nudges it to the cuticle and strokes it down the nail, the gel levels, the hand turns."""
    import bristles
    import nail_coat
    import numpy as np

    s = Shot(4)
    # Keep the drop's velocity through the join, then spend the old pause on a
    # legible lift, a short recoil and a longer turn of the finished manicure.
    ramp = s.ramp([(318, -26.6), (320, -25), (327, -19.4), (332, -13.0), (340, 1),
                   (346, 8), (356, 15.5), (370, 23), (399, 47), (404, 51),
                   (421, 62), (430, 71), (441, 79), (463, 88), (485, 104), (487, 106.5)])
    hand = s.empty("HAND", size=1.5, kind="CIRCLE")
    # the finished nails catch the window as the wrist turns
    z.drive_transform(hand, ramp, [(t, (0.4, -1.2, 0.0), (radians(tilt), radians(roll), radians(-35 + turn)), None) for t, tilt, roll, turn in ((0, 0, 0, 0), (62, 0, 0, 0), (74, 0.6, -3.0, 3), (92, 1.2, -6.5, 8), (112, 1.4, -8.0, 10))])
    s.instance("Hand", hand)
    mat = s.mat[f"Nail_{z.HERO:02}"]
    coat = nail_coat.NailCoat(s.lib["Hand_middle_nail"].objects[0].data)
    coat.simulate()
    co, faces, length = coat.bare()
    plate = z.new_object("BARE NAIL", z.new_mesh("Bare nail", [tuple(v) for v in co], faces, s.mat["Bare nail"]), s.action, hand)
    plate.data.attributes.new("tip", "FLOAT", "POINT").data.foreach_set("value", [z.smoothstep(0.56, 0.76, float(t)) for t in length])
    early = [-28, -26, -25, -24, -23, -22, -21, -20.01] + [nail_coat.LAND + 0.5 * i for i in range(17)] + list(range(-11, 0))
    frames = [(t, coat.landing(t)) for t in early] + [(t, coat.shape(t)) for t in nail_coat.SAMPLES]
    gel = z.new_object(f"GEL {z.HERO:02} / on the nail", z.new_mesh("Gel on the nail", [tuple(v) for v in frames[0][1]], coat.faces(), mat), s.action, hand)
    z.flipbook(gel, frames, ramp)
    times = [48 + k * 0.5 for k in range(41)]
    frames = [(t, coat.thread(t)) for t in times]
    strand = z.new_object(f"GEL {z.HERO:02} / last thread", z.new_mesh("Gel thread", [tuple(v) for v in frames[0][1]], coat.thread_faces(), mat), s.action, hand)
    for p in strand.data.polygons:            # flat end caps, so the hidden join between the halves never shades as a step
        p.use_smooth = len(p.vertices) == 4
    z.flipbook(strand, frames, ramp)
    # the brush: a stiff handle, hair that bends when it is pressed, and the gel it carries
    brush = s.empty("BRUSH", hand, size=0.5)
    ts = [-24, -20, -17, -14, -12, -10, -8] + list(range(-6, 12)) + list(range(12, 60, 2)) + list(range(60, 86, 2))
    ms = [coat.brush_matrix(t) for t in ts]
    z.drive_transform(brush, ramp, [(t, tuple(m.translation), e, None) for t, m, e in zip(ts, ms, compatible_eulers(ms))])
    s.instance("Brush_handle", brush)
    for o in [*s.lib["Brush_hair"].objects, *s.lib["Brush_load"].objects]:
        me = o.data.copy()
        soft = z.new_object(f"BRUSH / {o.name.lower()}", me, s.action, brush)
        straight = [tuple(v.co) for v in me.vertices]
        soft.shape_key_add(name="Straight")
        pressed = soft.shape_key_add(name="Pressed on the nail", from_mix=False)
        pressed.data.foreach_set("co", bristles.bend(straight).ravel())
        z.drive(pressed, "value", ramp, [(t, float(nail_coat.curve(nail_coat.PRESS, t)[0])) for t in ts])
    jar, lid = s.jar(fill=True)
    jar.location = JAR_BY_HAND
    lid.location, lid.rotation_euler = LID_LEANS
    n = Vector((0.4, -1.2, 0.92))
    at = lambda x, y, zz: tuple(n + Vector((x, y, zz)))
    # the camera is still falling with the drop at the cut, then brakes and lets it land
    place = Matrix.Translation((0.4, -1.2, 0)) @ Matrix.Rotation(radians(-35), 4, "Z")
    ground = place @ Vector(coat.surface(np.array([nail_coat.BEAD[0]]), np.array([nail_coat.BEAD[1]]))[0])
    middle = lambda f: ground + Vector((0, 0, coat.fall_height(s.source(f)) + nail_coat.BALL))
    begin, rest = middle(s.first), ground + Vector((0, 0, 0.13))
    speed = (middle(s.first - 0.5) - middle(s.first + 0.5)).z
    brake = (begin.z - rest.z) / speed
    follow = []
    for f in range(318, 346):
        c = rest + Vector((0, 0, (begin.z - rest.z) * exp(-(f - s.first) / brake)))
        # the camera brakes like something heavy, and tips down to keep the drop in view while it does
        ahead = sum((max(middle(f + i).z, rest.z) for i in (-1, 0, 1, 2)), 0.0) / 4 - c.z
        enter = z.smoothstep(s.first, s.first + 6, f)
        ahead *= 0.80 * z.smoothstep(s.first, s.first + 3, f)
        k = shifted(CUT_3_4, c)
        # Brake just below the falling bead. The bare plate and the shadow
        # arrive together in the lower half of the picture before contact.
        eye = Vector(k["eye"]) + enter * Vector((0.20, -0.40, 0.60))
        aim = Vector(k["aim"]) + Vector((0, -0.055 * enter, ahead - 0.085 * enter))
        follow.append((f, tuple(eye), tuple(aim), k["lens"] - 6 * enter, 0))
    print("cut 3-4: drop falls", round(speed, 3), "per frame, camera brakes over", round(brake, 1), "frames")
    s.match("MATCH IN", begin)
    s.match("MATCH OUT", JAR_BY_HAND)
    s.camera(
        [
            *follow,
            (357, at(0.92, -2.26, 1.78), at(-0.06, -0.04, 0.045), 66, 2),
            (394, at(1.14, -2.55, 1.86), at(-0.13, -0.11, 0.01), 62, 1),
            (412, at(1.02, -2.72, 1.99), at(-0.21, -0.12, 0.025), 62, 0.5),
            (422, at(0.88, -3.04, 2.24), at(-0.23, -0.09, 0.02), 61, 0),
            (441, (-0.25, -6.98, 6.7), (-0.72, 0.00, 0.76), 41, -1),
            (463, (-0.47, -7.41, 6.96), (-0.86, 0.09, 0.72), 40, -1),
            key(482, shifted(CUT_4_5, JAR_BY_HAND)), key(487, shifted(CUT_4_5, JAR_BY_HAND)),
        ],
        focus=[(f, tuple(Vector(k[2]) + Vector((0, -0.08, 0.04)))) for f, k in zip(range(318, 346), follow)]
        + [(356, at(-0.03, -0.05, 0.08)), (394, at(-0.09, -0.10, 0.02)), (417, at(-0.26, -0.28, 0.04)),
           (442, (-0.10, -1.17, 0.82)), (463, (-0.22, -1.1, 0.82)), (482, tuple(Vector(JAR_BY_HAND) + Vector((0, 0, 1.25))))],
        fstop=[(320, 0.50), (330, 0.96), (361, 0.92), (410, 1.08), (422, 1.12), (441, 1.4), (463, 1.4), (482, 0.24)],
    )
    s.mark(FALLS=320, LANDS=327, BRUSH=341, STROKE=377, LIFTS=402, THREAD_BREAK=421, LEVELS=428, HAND_TURNS=441, TO_JAR=463)
    s.save(review=404)


def shot5():
    """Tones: the camera lifts off the jar while one drop of every shade lands around it."""
    import numpy as np

    s = Shot(5)
    # All twelve colors land before we slow down. Leave room for the last
    # ripple to settle before the push to #06.
    ramp = s.ramp([(484, -1.8), (486, 0), (499, 14), (508, 22.8), (521, 31), (550, 36.5), (562, 46), (581, 74), (583, 77)])
    s.jar(lid=False, fill=True)
    volume, rest, seg, rings = 1.30, 0.63, 96, 46
    ball = (3 * volume / (4 * pi)) ** (1 / 3)

    def drop(tau, poke):
        """Outline of one drop: a falling ball that lands and wobbles, always the same volume."""
        phi_u = np.linspace(0, 1, rings)
        if tau < 0:
            st = 1 + 0.10 * min(1.0, -tau / 4)
            phi = phi_u * pi
            r, h = ball / sqrt(st) * np.sin(phi), ball * st * np.cos(phi) + ball * st - tau * 0.62
        else:
            top = rest + (2 * ball - rest) * exp(-tau / 3.15) * cos(2 * pi * tau / 7.0) + poke
            a = sqrt(max(1e-4, (6 * volume / (pi * top) - top * top) / 3))
            rho = (a * a + top * top) / (2 * top)
            mid = top - rho
            end = pi - np.arccos(np.clip(mid / rho, -1, 1))
            phi = phi_u * end
            r, h = rho * np.sin(phi), np.maximum(0, mid + rho * np.cos(phi))
            r = r * (1 - 0.055 * np.exp(-((h / 0.055) ** 2)) * min(1, tau / 2))   # a soft, rolled edge
        r[0], th = 0, 2 * pi * np.arange(seg) / seg
        rows = [np.array([[0, 0, h[0]]])]
        for q, y in zip(r[1:-1], h[1:-1]):
            rows.append(np.stack([q * np.cos(th), q * np.sin(th), 0 * th + y], 1))
        rows.append(np.stack([max(r[-1], 1e-4) * np.cos(th), max(r[-1], 1e-4) * np.sin(th), 0 * th + h[-1]], 1))
        rows.append(np.array([[0, 0, h[-1]]]))
        return np.concatenate(rows)

    faces = [(0, 1 + k, 1 + (k + 1) % seg) for k in range(seg)]
    for i in range(rings - 2):
        a, b = 1 + i * seg, 1 + (i + 1) * seg
        faces += [(a + k, b + k, b + (k + 1) % seg, a + (k + 1) % seg) for k in range(seg)]
    last = 1 + (rings - 2) * seg
    faces += [(last + (k + 1) % seg, last + k, last + seg) for k in range(seg)]
    landing = {6: 3, 5: 5, 4: 7.5, 3: 10.5, 2: 14, 1: 18.5, 0: 23}
    # evenly spaced round an oval that fills the frame
    fine = [(OVAL[0] * cos(q), OVAL[1] * sin(q)) for q in (-pi / 2 + 2 * pi * i / 2000 for i in range(2001))]
    run = [0.0]
    for p, q in zip(fine, fine[1:]):
        run.append(run[-1] + sqrt((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2))
    spot = {n: fine[min(range(2001), key=lambda i: abs(run[i] - run[-1] * ((n - z.HERO) % 12) / 12))] for n in z.SHADES}
    for n in z.SHADES:
        k = min(abs(n - z.HERO), 12 - abs(n - z.HERO))
        t0 = landing[k] + (0.9 if n > z.HERO else 0)
        taus = [-24, -12, -4, -1, 0] + [0.75 * i for i in range(1, 25)] + [20, 24]
        frames = []
        for tau in taus:
            t = t0 + tau
            poke = 0.0
            frames.append((t, drop(tau, poke)))
        if n == z.HERO:                       # it quivers again as the camera arrives
            for i in range(0, 26):
                t = 50 + i
                frames.append((t, drop(t - t0, 0.075 * sin(2 * pi * i / 7.0) * exp(-i / 9) * min(1, i / 2))))
        me = z.new_mesh(f"Drop {n:02}", [tuple(v) for v in frames[0][1]], faces, s.mat[f"Nail_{n:02}"])
        o = z.new_object(f"DROP {n:02} / {z.SHADES[n][0]}", me, s.action, loc=(*spot[n], 0.015 if n == 12 else 0))
        # ^ the clear drop sits a hair above the paper: level with it, its underside renders black
        z.flipbook(o, frames, ramp)
    s.camera(
        [
            key(484, CUT_4_5), key(486, CUT_4_5),
            (502, (0, -4.6, 17.7), (0, -0.25, 0.2), 34, -6),
            (551, (0, -5.9, 17.15), (0, -0.58, 0.2), 35, 6),
            key(576, CUT_5_6), key(583, CUT_5_6),
        ],
        focus=[(486, (0, 0, 1.25)), (502, (0, -1.0, 0.6)), (551, (0, -1.5, 0.5)), (576, (0, -4.35, 0.45))],
        fstop=[(486, 0.24), (502, 0.5), (551, 0.5), (576, 0.24)],
    )
    s.mark(LIFT_OFF=486, HERO_LANDS=508, SLOW=521, DIVE=553)
    s.save(review=540)


def settle_down(rest, land, wind, seed, high=30):
    """A petal's fall: it rocks from side to side, slides on the air and comes to rest exactly in `rest`. Rows of (time, matrix)."""
    rnd = random.Random(seed)
    beat, sway, spin = rnd.uniform(0.30, 0.42), rnd.uniform(0.7, 1.3), rnd.uniform(1.2, 2.6) * rnd.choice((-1, 1))
    a = rnd.uniform(0, 2 * pi)
    side = Vector((cos(a), sin(a), 0))
    rows = []
    for i in range(high + 1):
        d = high - i                              # time left before it lands
        k = 1 - exp(-d / 4.0)
        swing = sin(beat * d) * k
        p = Vector((wind[0], wind[1], 0)) * (d / 30) + side * sway * swing + Vector((0, 0, 0.30 * d * k + 0.16 * abs(cos(beat * d)) * k))
        tilt = Matrix.Rotation(0.62 * cos(beat * d) * k, 4, side.cross(Vector((0, 0, 1)))) @ Matrix.Rotation(radians(spin * d), 4, "Z") @ Matrix.Rotation(0.4 * sin(beat * 0.7 * d) * k, 4, "X")
        rows.append((land - d, Matrix.Translation(Vector(rest.translation) + p) @ tilt @ rest.to_3x3().to_4x4()))
    return rows


def shot6():
    """Collection: a wave of lids lifts and leans, then magnolia petals drift down among the twelve shades."""
    s = Shot(6)
    ramp = s.ramp([(580, -1.5), (582, 0), (592, 7), (599, 10.5), (623, 23), (635, 37), (645, 49), (658, 56), (719, 88)])
    rnd = random.Random(3)
    spots = {n: (((n - 1) % 6 - 2.5) * 3.3, 3.4 if n <= 6 else -2.8) for n in z.SHADES}
    hx, hy = spots[z.HERO]
    (lx, ly, lz), (la, _, _) = LID_LEANS
    for n, (x, y) in spots.items():
        jar, lid = s.jar(n, fill=True)
        jar.location = (x, y, 0)
        if n == z.HERO:
            lid.location, lid.rotation_euler = LID_LEANS
            continue
        t0 = 1.0 + 1.55 * sqrt((x - hx) ** 2 + (y - hy) ** 2) / 3.3
        turn = radians(rnd.choice((-1, 1)) * rnd.uniform(14, 24))
        rows = [
            (0, (0, 0, 1.085), (0, 0, 0)), (1.5, (0, 0, 1.12), (0, 0, turn * 0.3)), (5, (0, -0.35, 2.35), (radians(-7), 0, turn)),
            (9, (0, -1.75, 2.75), (radians(10), 0, turn * 0.8)), (13, (0, -2.72, 1.65), (radians(30), 0, turn * 0.25)),
            (16, (0, ly, lz + 0.02), (la + radians(1.5), 0, 0)), (17.5, (0, ly, lz + 0.075), (la - radians(1.0), 0, 0)), (19.5, (0, ly, lz), (la, 0, 0)), (21, (0, ly, lz), (la, 0, 0)),
        ]
        z.drive_transform(lid, ramp, [(t0 + t, p, e, None) for t, p, e in rows])
    # petals already on the paper: loose clusters in the corners and along the edges, clear of every name
    lying = [
        (-11.6, 4.9, 0, 40, 1.00), (-10.6, 6.3, 3, 150, 0.82), (-12.4, 6.9, 5, 260, 0.70), (-11.3, -1.0, 1, 95, 0.78),
        (11.4, 5.6, 2, 205, 0.95), (12.6, 4.1, 4, 320, 0.78), (11.2, -0.6, 5, 60, 0.74), (3.4, 6.7, 1, 300, 0.80), (-4.8, 7.0, 4, 20, 0.88),
        (-11.0, -7.2, 2, 118, 1.00), (-9.5, -8.3, 0, 230, 0.76), (10.7, -7.4, 3, 28, 1.02), (12.0, -5.9, 1, 170, 0.80), (1.6, -8.1, 5, 285, 0.72),
    ]
    for i, (x, y, k, a, size) in enumerate(lying):
        s.instance(f"Fallen_{k}", loc=(x, y, 0), rot=(0, 0, radians(a)), scale=size, label=f"FALLEN PETAL {i + 1:02}")
    # and petals that drift in behind the wave of lids and settle through the hold: (x, y, kind, turn, size, lands at)
    falling = [(-7.2, -7.9, 4, 75, 0.80, 46), (8.2, 6.9, 0, 130, 0.84, 52), (-10.2, 2.2, 5, 10, 0.72, 57), (5.4, -7.9, 2, 200, 0.86, 63), (-1.2, 6.9, 3, 260, 0.76, 69), (-3.0, -8.3, 1, 330, 0.78, 76), (10.4, 2.4, 4, 110, 0.74, 82)]
    for i, (x, y, k, a, size, land) in enumerate(falling):
        o = s.instance(f"Fallen_{k}", scale=size, label=f"DRIFTING PETAL {i + 1}")
        rest = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(radians(a), 4, "Z")
        # each comes in over its own edge of the frame, so none of them crosses a name during the hold
        wind = (rnd.uniform(-2, 1), -8.5) if y < -6 else (rnd.uniform(-4, -1), 3.0) if y > 6 else (7.0 if x > 0 else -7.0, 1.0)
        rows = settle_down(rest, land, wind, i + 5, 40)
        z.drive_transform(o, ramp, [(t, tuple(m.translation), e, None) for (t, m), e in zip(rows, compatible_eulers([m for _, m in rows]))])
    start = shifted(POOL_6, (hx, hy, 0))
    s.camera(
        [
            key(580, start), key(582, start),
            (603, (5.4, -8.6, 14.6), (4.2, 0.4, 0.8), 50, 3),
            (640, (0, -20.4, 23.8), (0, -1.15, 0.8), 44, 0),
            (719, (0, -19.7, 23.2), (0, -1.15, 0.8), 44, 0),
        ],
        focus=[(582, (hx, hy - 0.6, 1.2)), (603, (4.2, 0.4, 1.0)), (640, (0, -1.6, 0.9))],
        fstop=[(582, 0.24), (603, 0.40), (640, 0.60)],
    )
    s.mark(WAVE=583, SLOW=599, ALL_TWELVE=645)
    s.save(review=690)


BUILD = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5, 6: shot6}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [str(k) for k in BUILD]
    for a in args:
        BUILD[int(a)]()
