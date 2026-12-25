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
CUT_3_4 = dict(eye=(0.0, -1.15, 7.6), aim=(0, 0, 1.25), lens=62, roll=0)
OVAL = (6.9, 4.0)             # shot 4 lands its drops on this ring, #06 nearest the camera
CUT_4_5 = dict(eye=(0.0, -7.9, 4.5), aim=(0, -4.02, 0.24), lens=58, roll=0)
JAR_BY_HAND = (-4.3, 1.4, 0)  # shot 5's jar; shot 6 opens on #06 from the same angle
CUT_5_6 = dict(eye=(-4.3, -2.3, 7.9), aim=(-4.3, 0.85, 0.9), lens=50, roll=0)


def key(frame, cut):
    return (frame, cut["eye"], cut["aim"], cut["lens"], cut["roll"])


def shot1():
    """Petal burst: a magnolia bud bursts open on the jar, everything hangs in the air, then the jar drops into place."""
    import numpy as np

    from build_library import petal_mesh
    from gel_ribbon import curve

    s = Shot(1)
    ramp = s.ramp([(-2, -1), (0, 1), (4, 3), (11, 15), (14, 17), (42, 27), (59, 70)])
    jar, _ = s.jar()
    jar.rotation_mode = "ZYX"      # Z = spin about the jar's own axis, X = lean towards camera
    mid = 0.88                     # half the closed jar's height
    path = [(0, (0, 0, 3.0)), (3, (0, 0, 3.0)), (15, (0, 0, 3.55)), (27, (-0.10, 0, 3.70)), (38, (-0.45, 0, 2.85)), (46, (-0.78, 0, 1.70)), (51, (JAR_START, 0, 0.96))]
    lean = [(0, 0), (3, 3), (15, 38), (27, 34), (40, 7), (51, 3.0), (55, -1.2), (58, 0.4), (61, 0)]
    spin = [(0, -430), (3, -412), (15, -15), (27, 9), (50, 350), (56, 360), (61, 360)]
    poses = []
    for t in list(range(-1, 62)):
        th = radians(curve(lean, t)[0])
        rest = mid * cos(th) + 1.5 * sin(abs(th))   # centre height with the low edge on the paper
        c = curve(path, t)
        cz = rest if t >= 51 else max(c[2], rest)
        poses.append((t, (c[0], c[1] + mid * sin(th), cz - mid * cos(th)), (th, 0, radians(curve(spin, t)[0])), None))
    z.drive_transform(jar, ramp, poses)

    # the bud: two whorls of tepals that uncurl, then let go one by one
    rnd = random.Random(7)
    opening = [(0, 0.0), (3, 0.0), (6, 0.32), (10, 0.88), (13, 1.06), (17, 0.98), (27, 1.05), (45, 1.10)]
    order = list(range(12))
    rnd.shuffle(order)
    for w, (length, width, opened) in enumerate([(5.2, 2.9, 66), (5.9, 2.8, 88)]):
        shapes = []
        for t in (0, 3, 4.5, 6, 7.5, 9, 10.5, 12, 14, 17, 22, 27, 45):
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

            def attached(t):
                c = Vector(curve(path, min(t, 27)))
                m = Matrix.Translation(c) @ Matrix.Rotation(radians(curve([(0, 2), (3, 4), (15, 35), (27, 31)], t)[0]), 4, "X")
                m = m @ Matrix.Rotation(radians(a + curve([(0, -34), (3, -32), (15, 0), (27, 9), (70, 20)], t)[0]), 4, "Z")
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
            ts = [0, 2, 3] + [3 + 0.75 * i for i in range(1, 17)] + list(range(16, 28, 2)) + [27 + 1.5 * i for i in range(30)]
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
            (-2, (1.0, -12.4, 3.7), (0, 0, 3.1), 46, -4), (0, (1.0, -12.3, 3.8), (0, 0, 3.1), 46, -4),
            (12, (0.8, -10.6, 5.7), (0, 0, 3.45), 48, -2),
            (42, (-0.9, -9.3, 5.7), (-0.06, 0, 3.60), 54, 2),
            key(56, CUT_1_2), key(61, CUT_1_2),
        ],
        focus=[(0, (0, -1.6, 3.0)), (12, (0, -1.2, 3.7)), (42, (-0.1, -1.2, 3.8)), (56, (-0.9, -1.4, 1.0))],
        fstop=0.42,
    )
    s.mark(BUD=0, BURST=4, SLOW=14, LET_GO=42, LAND=52)
    s.save(review=26)


def shot2():
    """Gel nudge: jelly beads flood in, tip the jar in slow motion, then the lid pops to reveal the gel."""
    import bmesh
    import numpy as np

    import bead_sim
    import gel_contact

    s = Shot(2)
    ramp = s.ramp([(58, -1), (60, 3), (71, 21), (76, 25), (98, 36), (103, 42), (110, 62), (119, 88)])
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
            key(58, CUT_1_2), key(60, CUT_1_2),
            (72, (-1.90, -9.6, 2.75), (-0.45, 0, 1.34), 52, 2),
            (100, (0.45, -9.0, 2.95), (0.05, 0, 1.30), 54, -3),
            (108, (0.45, -5.9, 5.9), (0.02, 0, 1.30), 59, -2),
            key(117, CUT_2_3), key(121, CUT_2_3),
        ],
        focus=[(60, (-0.6, -1.3, 1.0)), (100, (0, -1.4, 1.0)), (117, (0, 0, 1.4))],
        fstop=0.42,
    )
    s.mark(FLOOD=60, HIT=71, SLOW=84, ROCK_BACK=103, LID_POPS=110)
    s.save(review=88)


def shot3():
    """Brush lift: the texture shot. Fast dip, slow ribbon, snap, then the gel levels itself."""
    import gel_ribbon as g

    s = Shot(3)
    ramp = s.ramp([(118, -6), (120, -3), (127, 13), (133, 22), (150, 33), (172, 48), (184, 57), (189, 60.5), (196, 72), (209, 97)])
    s.jar(lid=False)
    # keep the black inside of the jar out of the gel's reflections (see also gel_ribbon.soften)
    bpy.data.objects["ZEN_base"].visible_glossy = False
    frames = g.bake()
    me = z.new_mesh("Gel ribbon", [tuple(v) for v in frames[0][1]], g.faces(), s.mat[f"Gel_{z.HERO:02}"])
    me.attributes.new("soften", "FLOAT", "POINT").data.foreach_set("value", g.soften())
    ribbon = z.new_object(f"GEL {z.HERO:02} / ribbon", me, s.action)
    z.flipbook(ribbon, frames, ramp)
    sub = ribbon.modifiers.new("Smooth reflections", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    brush = s.instance("Brush", label="BRUSH")
    ts = sorted(set(g.sample_times() + [-8.0, -5.0, -2.0, 0.0, 2.0, 4.0, 92.0]))
    ms = [g.brush_matrix(t) for t in ts]
    z.drive_transform(brush, ramp, [(t, tuple(m.translation), e, None) for t, m, e in zip(ts, ms, compatible_eulers(ms))])
    s.camera(
        [
            key(118, CUT_2_3), key(120, CUT_2_3),
            (129, (0.9, -4.7, 4.1), (0.05, 0, 1.55), 72, 3),
            (146, (0.6, -5.2, 3.15), (-0.06, 0, 1.86), 70, 1.5),
            (168, (-0.15, -6.5, 2.9), (-0.16, 0, 2.18), 63, -1),
            (184, (-0.6, -7.0, 2.85), (-0.20, 0, 2.34), 60, -2),
            (195, (-0.35, -4.6, 4.0), (-0.05, 0, 1.50), 68, -1),
            key(207, CUT_3_4), key(211, CUT_3_4),
        ],
        focus=[(120, (0, 0, 1.3)), (129, (0.1, -0.1, 1.45)), (146, (-0.08, -0.12, 1.75)), (168, (-0.15, -0.1, 2.1)), (184, (-0.25, -0.06, 2.3)), (195, (0, -0.2, 1.4)), (207, (0, 0, 1.25))],
        fstop=0.24,
    )
    s.instance("Magnolia_twig", loc=(10.4, 7.4, 1.5), rot=(radians(-14), radians(8), radians(160)), scale=0.95)
    s.mark(DIP=125, LIFT=133, STRETCH=165, SNAP=186, LEVEL=200)
    s.save(review=165)


def shot4():
    """Tones: the camera lifts off the jar while one drop of every shade lands around it."""
    import numpy as np

    s = Shot(4)
    ramp = s.ramp([(208, -2), (210, 0), (219, 15), (223, 18.5), (250, 31), (257, 42), (269, 74)])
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
            top = rest + (2 * ball - rest) * exp(-tau / 4.5) * cos(2 * pi * tau / 7.0) + poke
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
        o = z.new_object(f"DROP {n:02} / {z.SHADES[n][0]}", me, s.action, loc=(*spot[n], 0))
        z.flipbook(o, frames, ramp)
    s.camera(
        [
            key(208, CUT_3_4), key(210, CUT_3_4),
            (221, (0, -4.6, 17.2), (0, -0.25, 0.2), 34, -7),
            (250, (0, -5.9, 16.4), (0, -0.62, 0.2), 35, 7),
            key(264, CUT_4_5), key(271, CUT_4_5),
        ],
        focus=[(210, (0, 0, 1.25)), (221, (0, -1.0, 0.6)), (250, (0, -1.5, 0.5)), (264, (0, -4.35, 0.45))],
        fstop=[(210, 0.24), (221, 0.5), (250, 0.5), (264, 0.24)],
    )
    s.mark(LIFT_OFF=210, SLOW=223, HERO_LANDS=234, DIVE=250)
    s.save(review=240)


LID_LEANS = ((0, -2.83, 0.551), (radians(21.3), 0, 0))   # resting on the paper and the jar's own shoulder


def shot5():
    """Nail: a bead of gel runs out over a bare nail and levels itself, then the finished hand and the jar."""
    from nail_coat import NailCoat

    s = Shot(5)
    ramp = s.ramp([(268, -2), (270, 0), (279, 11), (284, 14.5), (318, 31), (326, 40), (340, 62), (361, 92)])
    hand = s.empty("HAND", loc=(0.4, -1.2, 0), rot=(0, 0, radians(-35)), size=1.5, kind="CIRCLE")
    s.instance("Hand", hand)
    coat = NailCoat(s.lib["Hand_middle_nail"].objects[0].data)
    plate = z.new_object("BARE NAIL", z.new_mesh("Bare nail", [tuple(v) for v in coat.bare()], coat.faces(), s.mat["Bare nail"]), s.action, hand)
    tip = plate.data.attributes.new("tip", "FLOAT", "POINT")
    tip.data.foreach_set("value", [z.smoothstep(0.52, 0.72, float(t)) for t in coat.t1.ravel()] * 2)
    keys = [(0, 0.00, 0.225), (2, 0.02, 0.200), (4, 0.07, 0.212), (6, 0.15, 0.198), (8, 0.24, 0.184), (10.4, 0.38, 0.160), (12.8, 0.52, 0.136), (15.2, 0.65, 0.111), (17.6, 0.765, 0.087), (20, 0.86, 0.064), (22.4, 0.93, 0.043), (24.8, 0.972, 0.026), (27.2, 0.993, 0.013), (30, 1.0, 0.004), (35, 1.0, 0.0)]
    frames = [(t, coat.shape(a, h)) for t, a, h in keys]
    gel = z.new_object(f"GEL {z.HERO:02} / self-levelling coat", z.new_mesh("Gel coat", [tuple(v) for v in frames[0][1]], coat.faces(), s.mat[f"Nail_{z.HERO:02}"]), s.action, hand)
    z.flipbook(gel, frames, ramp)
    jar, lid = s.jar(fill=True)
    jar.location = JAR_BY_HAND
    lid.location, lid.rotation_euler = LID_LEANS
    n = Vector((0.4, -1.2, 1.06))
    s.camera(
        [
            (268, tuple(n + Vector((-0.10, -1.85, 1.95))), tuple(n + Vector((-0.03, -0.05, 0))), 60, 0),
            (270, tuple(n + Vector((-0.10, -1.85, 1.95))), tuple(n + Vector((-0.03, -0.05, 0))), 60, 0),
            (284, tuple(n + Vector((0.55, -2.15, 1.70))), tuple(n + Vector((-0.02, -0.04, 0))), 60, 3),
            (318, (1.9, -6.6, 4.9), (0.35, -0.55, 0.85), 52, 2),
            (338, (0.2, -8.2, 6.8), (-1.0, 0.0, 0.7), 44, -1),
            key(357, CUT_5_6), key(361, CUT_5_6),
        ],
        focus=[(270, tuple(n + Vector((0, 0, 0.18)))), (318, tuple(n)), (338, (-1.0, -0.6, 0.9)), (357, (JAR_BY_HAND[0], JAR_BY_HAND[1] - 0.6, 1.2))],
        fstop=[(270, 0.62), (284, 0.62), (318, 0.34), (357, 0.30)],
    )
    s.mark(BEAD=270, SELF_LEVELS=284, REVEAL=318, TO_JAR=340)
    s.save(review=312)


def shot6():
    """Collection: a wave of lids lifts and leans, so every shade and every name is on show."""
    s = Shot(6)
    ramp = s.ramp([(358, -1), (360, 0), (367, 7), (371, 10), (396, 24), (404, 36), (412, 50), (449, 50.01)])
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
    for i, (x, y, k, a, size) in enumerate([(-10.4, 5.6, 0, 40, 0.62), (10.6, -5.4, 1, 205, 0.60), (-10.7, -7.4, 2, 118, 0.52), (3.3, 6.2, 3, 300, 0.58), (10.9, 1.2, 0, 78, 0.50)]):
        s.instance(f"Petal_{k}", loc=(x, y, 0.10), rot=(radians(4), radians(-5), radians(a)), scale=size, label=f"FALLEN PETAL {i + 1}")
    off = [CUT_5_6["eye"][i] - JAR_BY_HAND[i] for i in range(3)], [CUT_5_6["aim"][i] - JAR_BY_HAND[i] for i in range(3)]
    start = dict(eye=(hx + off[0][0], hy + off[0][1], off[0][2]), aim=(hx + off[1][0], hy + off[1][1], off[1][2]), lens=CUT_5_6["lens"], roll=0)
    s.camera(
        [
            key(358, start), key(360, start),
            (376, (5.4, -8.6, 14.6), (4.2, 0.4, 0.8), 50, 3),
            (408, (0, -20.4, 23.8), (0, -1.15, 0.8), 44, 0),
            (449, (0, -19.9, 23.2), (0, -1.15, 0.8), 44, 0),
        ],
        focus=[(360, (hx, hy - 0.6, 1.2)), (376, (4.2, 0.4, 1.0)), (408, (0, -1.6, 0.9))],
        fstop=[(360, 0.30), (376, 0.40), (408, 0.60)],
    )
    s.mark(WAVE=361, SLOW=371, ALL_TWELVE=412)
    s.save(review=430)


BUILD = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5, 6: shot6}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [str(k) for k in BUILD]
    for a in args:
        BUILD[int(a)]()
