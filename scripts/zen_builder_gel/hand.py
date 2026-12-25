"""Pose the CC0 Blender Studio hand and fit almond builder-gel nails to it.

Joints and nail beds are read from the mesh's own sculpt face sets, so nothing is
placed by eye. The result is a plain mesh: a porcelain stand-in for a client's hand.
"""

from collections import defaultdict
from math import cos, exp, pi, radians, sin, sqrt

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import zen_style as z

SCALE = 50.0  # source is in metres; 1 unit here is 2 cm
NAIL_SET = 10
# finger: face sets from the knuckle out (hand, proximal, middle, distal)
FINGERS = {
    "thumb": (24, 23, 22, 21),
    "index": (24, 19, 16, 3),
    "middle": (24, 18, 15, 4),
    "ring": (24, 17, 14, 5),
    "pinky": (24, 13, 12, 11),
}
# bend at each joint, then sideways spread at the knuckle (degrees)
POSE = {
    "index": (-2, 11, 6, 5),
    "middle": (3, 14, 7, 1),
    "ring": (6, 15, 8, -3),
    "pinky": (-6, 15, 9, -5),
    "thumb": (-4, 8, 6, 0),
}


def load_source():
    with bpy.data.libraries.load(str(z.HAND_SOURCE), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("Hand  - Realistic")]
    o = dst.objects[0]
    bpy.context.scene.collection.objects.link(o)
    # keep the sculpted knuckles and creases: apply the multires level before anything is scaled
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear()
    o.data = me
    return o


def survey(o):
    """Joint centres and the five nail beds, from face-set borders. Coordinates in scene units."""
    me = o.data
    fs = [a.value for a in me.attributes[".sculpt_face_set"].data]
    vs, faces = defaultdict(set), defaultdict(list)
    for p, f in zip(me.polygons, fs):
        vs[f].update(p.vertices)
        faces[f].append(p)
    co = [v.co.copy() for v in me.vertices]
    mean = lambda ids: sum((co[i] for i in ids), Vector()) / len(ids)
    joints = {}
    for name, sets in FINGERS.items():
        pts = [mean(vs[a] & vs[b]) for a, b in zip(sets, sets[1:])]
        d = (pts[2] - pts[1]).normalized()
        tip = max((co[i] for i in vs[sets[3]]), key=lambda c: c.dot(d))
        pts.append(pts[2] + d * (tip - pts[2]).dot(d))
        joints[name] = pts
    nails, left = [], list(faces[NAIL_SET])
    while left:
        group, edge = [left.pop()], set()
        edge.update(group[0].vertices)
        grew = True
        while grew:
            grew = False
            for p in left[:]:
                if edge & set(p.vertices):
                    left.remove(p)
                    group.append(p)
                    edge.update(p.vertices)
                    grew = True
        c = mean(edge)
        owner = min(joints, key=lambda n: (joints[n][3] - c).length)
        nails.append((owner, edge))
    return joints, dict(nails)


def refine(o, joints, slim=0.17, stretch=0.07):
    """Slimmer, slightly longer fingers. Moves the mesh and the joints together."""
    fs = [a.value for a in o.data.attributes[".sculpt_face_set"].data]
    owner = {}
    for name, sets in FINGERS.items():
        for p, f in zip(o.data.polygons, fs):
            if f in sets[1:] or f == NAIL_SET:
                for v in p.vertices:
                    d = min(_on_axis(o.data.vertices[v].co, joints[name])[1], 99)
                    if d < owner.get(v, (None, 99))[1]:
                        owner[v] = (name, d)
    for v, (name, _) in owner.items():
        co = o.data.vertices[v].co
        foot, _, run, total, along = _on_axis(co, joints[name])
        k = z.smoothstep(0.05, 0.62, run / total)
        amount = 0.6 if name == "thumb" else 1.0
        o.data.vertices[v].co = foot + (co - foot) * (1 - slim * amount * k) + along * (stretch * amount * run)
    for name, pts in joints.items():
        amount = 0.6 if name == "thumb" else 1.0
        run, out = 0.0, [pts[0]]
        for a, b in zip(pts, pts[1:]):
            run += (b - a).length
            out.append(b + (b - a).normalized() * (stretch * amount * run))
        joints[name] = out


def _on_axis(co, pts):
    best, run = None, 0.0
    total = sum((b - a).length for a, b in zip(pts, pts[1:]))
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        d = b - a
        t = (co - a).dot(d) / d.length_squared
        t = max(0.0, t if i == 2 else min(1.0, t))
        foot = a + d * t
        dist = (co - foot).length
        if best is None or dist < best[1]:
            best = (foot, dist, run + t * d.length, total, d.normalized())
        run += d.length
    return best


def pose_hand(o, joints, nails, pose=POSE):
    """Rig, bend and freeze. Returns the posed mesh with one vertex group per nail."""
    o.location, o.scale, o.rotation_euler = (0, 0, 0), (1, 1, 1), (0, 0, 0)
    for name, ids in nails.items():
        g = o.vertex_groups.new(name="nail_" + name)
        g.add(list(ids), 1.0, "REPLACE")
    ad = bpy.data.armatures.new("hand rig")
    rig = bpy.data.objects.new("hand rig", ad)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    knuckles = sum((joints[n][0] for n in ("index", "middle", "ring", "pinky")), Vector()) / 4
    top = max(v.co.z for v in o.data.vertices)
    wrist = Vector((knuckles.x * 0.3, knuckles.y, knuckles.z * 0.18 + top * 0.30))
    arm = ad.edit_bones.new("arm")
    arm.head, arm.tail = Vector((0, knuckles.y, top)), wrist
    palm = ad.edit_bones.new("palm")
    palm.head, palm.tail = wrist, knuckles
    palm.parent = arm
    for name, pts in joints.items():
        parent = palm
        for k in range(3):
            b = ad.edit_bones.new(f"{name}_{k}")
            b.head, b.tail = pts[k], pts[k + 1]
            b.parent = parent
            # local X = the hinge, so +X rotation closes the finger towards the palm
            along = (pts[k + 1] - pts[k]).normalized()
            back = Vector((0, -1, 0)) if name != "thumb" else Vector((0.62, -0.72, 0.30)).normalized()
            hinge = along.cross(back).normalized()
            b.align_roll(hinge.cross(along))
            parent = b
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for name, (a, b, c, spread) in pose.items():
        for k, bend in enumerate((a, b, c)):
            pb = rig.pose.bones[f"{name}_{k}"]
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (-radians(bend), 0, radians(spread) if k == 0 else 0)
    return rig


def freeze(o, rig, levels=2):
    s = o.modifiers.new("smooth", "SUBSURF")
    s.levels = s.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    beds = {}
    names = {g.index: g.name[5:] for g in o.vertex_groups if g.name.startswith("nail_")}
    for v in me.vertices:
        for g in v.groups:
            if g.group in names and g.weight > 0.98:
                beds.setdefault(names[g.group], []).append(v.index)
    bones = {b.name: (rig.matrix_world @ b.head, rig.matrix_world @ b.tail) for b in rig.pose.bones}
    return me, beds, bones


def nail_mesh(name, me, tree, bed, along, mat, U=48, V=28, fill=0.74, ratio=2.05):
    """Almond builder-gel nail grown over one nail bed, with a sculpted apex.

    fill = share of the finger's width the nail covers, ratio = length over width.
    """
    import numpy as np

    pts = [me.vertices[i].co for i in bed]
    n = sum((me.vertices[i].normal for i in bed), Vector()).normalized()
    across = along.cross(n).normalized()
    along = n.cross(across).normalized()
    c = sum(pts, Vector()) / len(pts)
    y = [(p - c).dot(along) for p in pts]
    y0, y1 = min(y), max(y)
    bed_len = y1 - y0
    # read the finger's own curvature from above the nail bed
    probe = []
    finger = 0.0
    for px in np.linspace(-0.6, 0.6, 61):
        for py in np.linspace(y0, y1 - 0.2 * bed_len, 9):
            hit = tree.ray_cast(c + across * px + along * py + n * 0.6, -n, 1.0)[0]
            if hit is not None:
                hgt = (hit - c).dot(n)
                if hgt > -0.34:
                    finger = max(finger, abs(px))
                    probe.append((px, py, hgt))
    W = fill * finger
    A = np.array([(1, q[0], q[1], q[0] ** 2, q[1] ** 2) for q in probe if abs(q[0]) < W * 0.92])
    h = np.array([q[2] for q in probe if abs(q[0]) < W * 0.92])
    k = np.linalg.lstsq(A, h, rcond=None)[0]
    y0 -= 0.10 * bed_len
    total = 2 * W * ratio
    arch = max(-k[3], 0.36 / W)

    def under(px, py):
        q = min(py, y1 - 0.30 * bed_len)
        base = k[0] + k[2] * q + k[4] * q * q + (k[2] + 2 * k[4] * q) * (py - q)
        over = max(0.0, py - (y1 - 0.30 * bed_len))
        return base - arch * px * px * (1 + 0.20 * over / bed_len) - 0.10 * over * over

    def half_width(t):
        cut = min(1.0, t / 0.30)               # a round cuticle line, not a square one
        w = sqrt(max(0.0, 1 - (1 - cut) ** 2))
        if t > 0.48:
            u = (t - 0.48) / 0.52
            w *= max(0.0, 1 - u ** 2.15) ** 0.62
        return W * w

    verts, faces = [], []
    for side in (1, 0):
        for i in range(U + 1):
            t = 0.5 - 0.5 * cos(pi * i / U)
            hw = max(half_width(t), 0.004)
            for j in range(V + 1):
                s = sin((j / V - 0.5) * pi)
                px, py = s * hw, y0 + t * total
                edge = sqrt(max(0.0, 1 - s * s))
                # 0 on the rounded cuticle line, 1 a little way in; plays no part further down the nail
                rho = min(1.0, sqrt((1 - min(1.0, t / 0.30)) ** 2 + (px / W) ** 2))
                rim = 1 - (1 - z.smoothstep(0.14, 0.36, t)) * (1 - min(1.0, (1 - rho) / 0.22))
                body = 0.040 + 0.070 * exp(-(((t - 0.36) / 0.26) ** 2))  # apex over the stress point
                top = body * edge ** 0.7 * rim ** 0.6 * (0.45 + 0.55 * min(1.0, (1 - t) / 0.12))
                hh = under(px, py) + (top if side else -0.028 * edge - 0.012) - 0.022 * (1 - rim)
                verts.append(c + across * px + along * py + n * hh)
    row = V + 1
    off = (U + 1) * row
    for i in range(U):
        for j in range(V):
            a = i * row + j
            faces.append((a, a + 1, a + row + 1, a + row))
            faces.append((off + a, off + a + row, off + a + row + 1, off + a + 1))
    ring = [j for j in range(row)] + [i * row + V for i in range(1, U + 1)] + [U * row + j for j in range(V - 1, -1, -1)] + [i * row for i in range(U - 1, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        faces.append((b, a, off + a, off + b))
    seat_nail(me, c, across, along, n, y0, total, half_width, under)
    out = z.new_mesh(name, verts, faces, mat)
    frame = Matrix((across, along, n)).transposed().to_4x4()
    frame.translation = c + along * (y0 + total * 0.42) + n * (under(0, y0 + total * 0.42) + 0.10)
    return out, frame, W, total


def porcelain():
    m = z.material("Bisque porcelain", z.linear((243, 214, 200)), rough=0.38, ior=1.45, Subsurface_Weight=0.65, Subsurface_Scale=0.10, Specular_IOR_Level=0.38)
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.45)
    return m


def seat_nail(me, c, across, along, n, y0, total, half_width, under):
    """Press the flesh in just under the plate, leaving a thin fold of skin that follows the cuticle line."""
    import numpy as np

    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(float)
    d = co - np.array(c)
    px, py, hgt = d @ np.array(across), d @ np.array(along), d @ np.array(n)
    t = (py - y0) / total
    near = np.nonzero((np.abs(px) < 0.6) & (t > -0.2) & (t < 1.02) & (hgt > -0.45) & (hgt < 0.6))[0]
    ts = 0.5 - 0.5 * np.cos(pi * np.arange(601) / 600)
    hw = np.array([half_width(q) for q in ts])
    line = np.concatenate([np.stack([side * hw, y0 + ts * total], 1) for side in (-1, 1)])
    for i in near:
        gaps = np.hypot(line[:, 0] - px[i], line[:, 1] - py[i])
        k = int(gaps.argmin())
        out = float(gaps[k])                              # distance to the nail's outline
        inside = 0 < t[i] < 1 and abs(px[i]) < half_width(t[i])
        if not inside and out > 0.16:
            continue
        # the fold gets narrower down the sides, so the plate slides out of the skin without a corner
        width = 0.045 * (1 - z.smoothstep(0.06, 0.30, t[i])) + 1e-4
        fold = 0.060 * (1 - z.smoothstep(0.24, 0.48, t[i]))
        at = (px[i], py[i]) if inside else line[k]
        cap = under(*at) - 0.014 + (fold * (1 - z.smoothstep(0.0, width, out)) if inside else fold + 0.55 * max(0.0, out - 0.012))
        if hgt[i] > cap:
            co[i] += np.array(n) * (cap - hgt[i])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def build_hand(collection, nail_material, pose=POSE, levels=3, apart=()):
    """apart = {finger: collection} puts that finger's nail in a collection of its own."""
    src = load_source()
    for v in src.data.vertices:
        v.co = v.co * SCALE
    joints, nails = survey(src)
    refine(src, joints)
    rig = pose_hand(src, joints, nails, pose)
    me, beds, bones = freeze(src, rig, levels)
    me.name = "Porcelain hand"
    me.materials.clear()
    me.materials.append(porcelain())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    frames = {}
    made = []
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    for name, bed in beds.items():
        head, tail = bones[f"{name}_2"]
        nm, frame, w, ln = nail_mesh(f"Nail {name}", me, tree, bed, (tail - head).normalized(), nail_material)
        frames[name] = (frame, w, ln)
        made.append(z.new_object(f"Nail {name}", nm, dict(apart).get(name, collection)))
    hand = z.new_object("Porcelain hand", me, collection)
    settle([hand] + made, frames, bones)
    for o in (src, rig):
        bpy.data.objects.remove(o)
    return hand, made, frames


def settle(objects, frames, bones):
    """Lay the hand palm-down on z=0, fingers towards -Y, middle nail over the origin."""
    lay = Matrix.Rotation(-pi / 2, 4, "X")
    co = [lay @ v.co for v in objects[0].data.vertices]
    knuckle = (lay @ bones["middle_0"][0]).y
    tips = [c for c in co if c.y < knuckle - 1.8]
    heel = [c for c in co if c.y > knuckle + 1.0]

    def gap(a):
        low = lambda pts: min(c.y * sin(a) + c.z * cos(a) for c in pts)
        return low(tips) - low(heel)

    lo, hi = radians(-35), radians(35)
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) * gap(lo) > 0 else (lo, mid)
    m = Matrix.Rotation(lo, 4, "X") @ lay
    low = min((m @ v.co).z for v in objects[0].data.vertices)
    at = m @ frames["middle"][0].translation
    m = Matrix.Translation((-at.x, -at.y, -low)) @ m
    for o in objects:
        o.data.transform(m)
        o.data.update()
    for k, (f, w, ln) in list(frames.items()):
        frames[k] = (m @ f, w, ln)
