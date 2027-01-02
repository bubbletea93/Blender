"""Pose a scanned hand and fit builder-gel nails into its own nail folds.

The scan is "Female Hand" by yanix (CC Attribution), a real hand with natural knuckles and
nails. Joints and nail beds are read off its back in SCAN COORDINATES: u runs across the hand,
v from the wrist to the fingertips, 1 unit = 2 cm. Depth always comes from the mesh itself.
"""

from math import atan, cos, exp, pi, radians, sin, sqrt

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import zen_style as z

# finger: knuckle, middle joint, last joint, fingertip
JOINTS = {
    "thumb": ((-1.75, 3.30), (-2.45, 4.45), (-2.88, 5.42), (-3.62, 6.55)),
    "index": ((-0.72, 5.45), (-0.38, 7.75), (-0.08, 8.98), (0.16, 10.05)),
    "middle": ((0.58, 5.45), (1.17, 7.70), (1.68, 8.92), (2.05, 9.98)),
    "ring": ((1.62, 4.95), (2.42, 6.95), (3.08, 8.02), (3.62, 8.95)),
    "pinky": ((2.10, 4.40), (3.05, 5.62), (3.80, 6.28), (4.46, 6.98)),
}
# finger: middle of the cuticle line, middle of the free edge, width of the nail plate
NAILS = {
    "thumb": ((-3.24, 6.00), (-3.72, 6.60), 0.62),
    "index": ((0.08, 9.34), (0.21, 10.22), 0.51),
    "middle": ((1.90, 9.29), (2.13, 10.11), 0.55),
    "ring": ((3.38, 8.32), (3.69, 9.05), 0.54),
    "pinky": ((4.08, 6.54), (4.50, 7.05), 0.42),
}
# bend at each joint, then a turn at the knuckle that brings the spread fingers together (degrees)
POSE = {
    "index": (8, 18, 9, -1),
    "middle": (9, 21, 10, 8),
    "ring": (9, 23, 11, 15),
    "pinky": (6, 21, 12, 20),
    "thumb": (4, 8, 10, 0),
}
# Final spread in the plane of the paper. The middle finger stays on its mark.
SPREAD = {"index": 2.8, "ring": -1.5, "pinky": -4.0}


def load_source():
    """The scan as one mesh, fingers down -Z and the back of the hand towards -Y."""
    before = set(bpy.data.objects)
    units = bpy.context.scene.unit_settings
    keep, units.scale_length = units.scale_length, 1.0        # the importer rescales to the scene's units
    bpy.ops.import_scene.fbx(filepath=str(z.HAND_SOURCE))
    units.scale_length = keep
    new = [o for o in bpy.data.objects if o not in before]
    o = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    o.data.transform(Matrix.Rotation(pi, 4, "X") @ o.matrix_world)
    o.parent, o.matrix_world = None, Matrix()
    if o.data.has_custom_normals:
        bpy.context.view_layer.objects.active = o
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for x in new:
        if x is not o:
            bpy.data.objects.remove(x)
    return o


def on_back(tree, u, v):
    """The skin under scan coordinates (u, v) on the back of the hand, and the middle of the finger below it."""
    x, zz = -u, -v
    top, n, _, _ = tree.ray_cast(Vector((x, -20, zz)), Vector((0, 1, 0)))
    low = tree.ray_cast(Vector((x, 20, zz)), Vector((0, -1, 0)))[0]
    if top is None:
        raise ValueError(f"no skin at u={u}, v={v}")
    return top, (top + low) / 2, n


def survey(o):
    tree = BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons])
    return {name: [on_back(tree, *p)[1] for p in pts] for name, pts in JOINTS.items()}


def bed_vertices(o):
    """Vertices on each scanned nail plate, found from above so the fingertip below is left out."""
    tree = BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons])
    beds = {}
    for name, (a, b, width) in NAILS.items():
        a, b = on_back(tree, *a)[0], on_back(tree, a[0] + (b[0] - a[0]) * 0.80, a[1] + (b[1] - a[1]) * 0.80)[0]
        along = (b - a)
        length = along.length
        along.normalize()
        mid = (a + b) / 2
        n = on_back(tree, -mid.x, -mid.z)[2]
        n = (n - along * n.dot(along)).normalized()
        across = along.cross(n)
        ids = []
        for v in o.data.vertices:
            d = v.co - mid
            if abs(d.dot(along)) < length * 0.46 and abs(d.dot(across)) < width * 0.36 and abs(d.dot(n)) < 0.16 and v.normal.dot(n) > 0.55:
                ids.append(v.index)
        assert len(ids) > 40, f"no nail plate found on the {name}: check NAILS"
        beds[name] = ids
    return beds


def pose_hand(o, joints, beds, pose=POSE):
    """Rig and bend. Keeps one vertex group per nail bed, plus the points that mark each nail's ends."""
    for name, ids in beds.items():
        o.vertex_groups.new(name="nail_" + name).add(list(ids), 1.0, "REPLACE")
    ad = bpy.data.armatures.new("hand rig")
    rig = bpy.data.objects.new("hand rig", ad)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    wrist, arm_end = Vector((0.05, 0, -2.1)), Vector((0.05, 0, 0.0))
    wrist.y = arm_end.y = sum(v.co.y for v in o.data.vertices if v.co.z > -1) / max(1, sum(1 for v in o.data.vertices if v.co.z > -1))
    knuckles = sum((joints[n][0] for n in ("index", "middle", "ring", "pinky")), Vector()) / 4
    arm = ad.edit_bones.new("arm")
    arm.head, arm.tail = arm_end, wrist
    palm = ad.edit_bones.new("palm")
    palm.head, palm.tail = wrist, knuckles
    palm.parent = arm
    for name, pts in joints.items():
        parent = palm
        if name != "thumb":                       # a metacarpal per finger keeps the palm from pinching
            m = ad.edit_bones.new(f"{name}_palm")
            m.head, m.tail, m.parent = wrist.lerp(pts[0], 0.25), pts[0], palm
            parent = m
        for k in range(3):
            b = ad.edit_bones.new(f"{name}_{k}")
            b.head, b.tail, b.parent = pts[k], pts[k + 1], parent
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
    for name, (a, b, c, turn) in pose.items():
        for k, bend in enumerate((a, b, c)):
            pb = rig.pose.bones[f"{name}_{k}"]
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (-radians(bend), 0, radians(turn) if k == 0 else 0)
    return rig


def freeze(o, rig, levels=1):
    s = o.modifiers.new("smooth", "SUBSURF")
    s.levels = s.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    beds = {}
    names = {g.index: g.name[5:] for g in o.vertex_groups if g.name.startswith("nail_")}
    for v in me.vertices:
        for g in v.groups:
            if g.group in names and g.weight > 0.98:
                beds.setdefault(names[g.group], []).append(v.index)
    bones = {b.name: (rig.matrix_world @ b.head, rig.matrix_world @ b.tail) for b in rig.pose.bones}
    return me, beds, bones


def nail_mesh(name, me, bed, width, mat, U=48, V=28, longer=1.26):
    """A soft-oval builder-gel nail that sits in the scanned nail's own folds, with a sculpted apex.

    longer = its length over the natural nail's, which hides the scan's squared free edge.
    """
    import numpy as np

    pts = [me.vertices[i].co for i in bed]
    n = sum((me.vertices[i].normal for i in bed), Vector()).normalized()
    c = sum(pts, Vector()) / len(pts)
    # the bed is longer than it is wide, so its long axis is the nail's direction
    D = np.array([p - c for p in pts])
    axis = Vector(np.linalg.svd(D, full_matrices=False)[2][0])
    along = (axis - n * axis.dot(n)).normalized()
    along = along if along.dot(Vector((0, 0, -1))) > 0 else -along
    across = along.cross(n).normalized()
    y = [(p - c).dot(along) for p in pts]
    seen = max(y) - min(y)
    y0, y1 = min(y) - 0.045 * seen, max(y) + 0.30 * seen      # cuticle line, natural free edge
    bed_len, W, total = seen, 0.47 * width, (y1 - min(y)) * longer
    probe = [((p - c).dot(across), (p - c).dot(along), (p - c).dot(n)) for p in pts]
    A = np.array([(1, q[0], q[1], q[0] ** 2, q[1] ** 2) for q in probe])
    k = np.linalg.lstsq(A, np.array([q[2] for q in probe]), rcond=None)[0]
    arch = min(max(-k[3], 0.24 / W), 0.42 / W)
    y1 = max(y)

    def under(px, py):
        q = min(py, y1 - 0.30 * bed_len)
        base = k[0] + k[2] * q + k[4] * q * q + (k[2] + 2 * k[4] * q) * (py - q)
        over = max(0.0, py - (y1 - 0.30 * bed_len))
        return base - arch * px * px * (1 + 0.20 * over / bed_len) - 0.30 * over * over

    def half_width(t):
        cut = min(1.0, t / 0.30)               # a round cuticle line, not a square one
        w = sqrt(max(0.0, 1 - (1 - cut) ** 2))
        if t > 0.46:                           # full width past the natural edge, then a soft oval tip
            u = (t - 0.46) / 0.54
            w *= max(0.0, 1 - u ** 2.2) ** 0.62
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
                # A low, broad apex. Ease both ends of the taper so a travelling
                # window reflection never catches a ridge just before the tip.
                body = 0.024 + 0.038 * exp(-(((t - 0.39) / 0.32) ** 2))
                top = body * edge ** 0.7 * rim ** 0.6 * (1 - 0.55 * z.smoothstep(0.80, 1, t))
                hh = under(px, py) + (top if side else -0.028 * edge - 0.012) - 0.022 * (1 - rim) - 0.012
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


def skin():
    """Broad warmth at the finger pads, finer relief over knuckles and nail folds."""
    base, pale, blush = z.linear((226, 181, 157)), z.linear((239, 205, 183)), z.linear((213, 136, 119))
    m = z.material("Skin", base, rough=0.44, ior=1.42, Subsurface_Weight=0.72, Subsurface_Scale=0.033, Specular_IOR_Level=0.50)
    nt = m.node_tree
    N, L = nt.nodes, nt.links.new
    for node in N:
        node.location.x += 280
    p = N["Principled BSDF"]
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.42, 0.30)
    at = N.new("ShaderNodeTexCoord")
    at.location = (-1700, 0)

    def noise(scale, detail, y, rough=0.55):
        t = N.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value, t.inputs["Roughness"].default_value = scale, detail, rough
        t.location = (-1400, y)
        L(at.outputs["Object"], t.inputs["Vector"])
        return t.outputs[0]

    def spread(value, a, b, lo, hi, y):
        r = N.new("ShaderNodeMapRange")
        for key_, v in (("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)):
            r.inputs[key_].default_value = v
        r.location = (-1150, y)
        L(value, r.inputs["Value"])
        return r.outputs[0]

    def blend(fac, a, b, y, x=-700):
        q = N.new("ShaderNodeMix")
        q.data_type = "RGBA"
        q.location = (x, y)
        L(fac, q.inputs[0])
        for socket, v in ((q.inputs[6], a), (q.inputs[7], b)):
            if isinstance(v, tuple):
                socket.default_value = (*v, 1)
            else:
                L(v, socket)
        return q.outputs[2]

    def maths(op, a, b, y, x=-950):
        q = N.new("ShaderNodeMath")
        q.operation = op
        q.location = (x, y)
        for socket, v in zip(q.inputs, (a, b)):
            if isinstance(v, (int, float)):
                socket.default_value = v
            else:
                L(v, socket)
        return q.outputs[0]

    def mask(name, y):
        a = N.new("ShaderNodeAttribute")
        a.attribute_name = name
        a.location = (-1400, y)
        return a.outputs["Fac"]

    flush = mask("flush", 520)
    creases = mask("creases", 740)
    blotch = spread(noise(1.6, 4, 300), 0.35, 0.70, 0.0, 0.55, 300)          # slow uneven tone
    colour = blend(blotch, base, pale, 300)
    red = maths("MULTIPLY", flush, spread(noise(5.0, 4, 80), 0.25, 0.75, 0.40, 1.0, 80), 520)
    colour = blend(maths("MULTIPLY", red, 0.60, 460, -820), colour, blush, 420, -480)
    freckle = spread(noise(34.0, 3, -120), 0.60, 0.74, 0.0, 0.10, -120)
    colour = blend(freckle, colour, z.linear((206, 138, 112)), 420, -260)
    colour = blend(maths("MULTIPLY", creases, 0.19, 740), colour, z.linear((169, 101, 86)), 420, -40)
    L(colour, p.inputs["Base Color"])

    # skin lines: two crossing nets of tiny plates, softened by noise
    height = None
    for scale, squash, turn, weight, y in ((44.0, 0.55, 0.5, 0.6, -420), (78.0, 0.7, -0.7, 0.4, -640)):
        mp = N.new("ShaderNodeMapping")
        mp.location = (-1400, y)
        mp.inputs["Scale"].default_value = (1.0, squash, 1.0)
        mp.inputs["Rotation"].default_value = (0, 0, turn)
        L(at.outputs["Object"], mp.inputs["Vector"])
        v = N.new("ShaderNodeTexVoronoi")
        v.feature = "DISTANCE_TO_EDGE"
        v.inputs["Scale"].default_value = scale
        v.location = (-1200, y)
        L(mp.outputs[0], v.inputs["Vector"])
        groove = N.new("ShaderNodeMapRange")
        groove.interpolation_type = "SMOOTHSTEP"
        groove.inputs["From Max"].default_value = 0.22
        groove.inputs["To Max"].default_value = weight
        groove.location = (-1000, y)
        L(v.outputs["Distance"], groove.inputs["Value"])
        height = groove.outputs[0] if height is None else maths("ADD", height, groove.outputs[0], y, -780)
    height = maths("ADD", height, maths("MULTIPLY", noise(14.0, 4, -860), 0.75, -860), -760, -600)
    height = maths("SUBTRACT", height, maths("MULTIPLY", creases, 1.25, -260), -560, -410)
    b = N.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.15   # higher reads as cracked skin in 4K
    b.inputs["Distance"].default_value = 0.010
    b.location = (-200, -560)
    L(height, b.inputs["Height"])
    L(b.outputs[0], p.inputs["Normal"])
    rough = spread(noise(7.0, 3, -1080), 0.3, 0.7, 0.44, 0.54, -1080)
    rough = maths("SUBTRACT", rough, maths("MULTIPLY", flush, 0.065, -1280), -1080, -700)
    rough = maths("ADD", rough, maths("MULTIPLY", creases, 0.12, -1440), -1080, -440)
    L(rough, p.inputs["Roughness"])
    return m


def flushed(me, joints, frames):
    """Paint skin masks in the posed finger frames so the lines follow each knuckle."""
    import numpy as np

    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    out = np.zeros(len(co), np.float32)
    creases = np.zeros_like(out)
    for name, pts in joints.items():
        f, w, ln = frames[name]
        across, along, back = f.to_3x3().col
        for j, (p, reach, amount) in enumerate(zip(pts, (0.62, 0.49, 0.40, 0.52), (0.42, 0.76, 0.74, 0.80))):
            delta = co - np.array(p, np.float32)
            d = np.linalg.norm(delta, axis=1)
            out = np.maximum(out, amount * np.exp(-((d / reach) ** 2)))
            if j not in (1, 2):
                continue
            near = d < 0.72
            axis = (pts[j + 1] - pts[j - 1]).normalized()
            side = axis.cross(back).normalized()
            x, y, zed = (delta[near] @ np.array(v, np.float32) for v in (side, axis, side.cross(axis)))
            # Taper the two fine arcs out before the sides of the finger.
            u = x / (1.16 * w)
            arc = y + 0.045 * u * u + 0.013 * np.sin(4 * u + j + p.x)
            fold = np.exp(-((arc / 0.026) ** 2)) + 0.6 * np.exp(-(((arc + 0.077 + 0.017 * u) / 0.021) ** 2))
            fold *= np.exp(-(u ** 4)) * np.clip((zed - 0.04) / 0.20, 0, 1)
            creases[near] = np.maximum(creases[near], fold)

        # The origin of a nail frame is 42% down its length. Follow its
        # elliptical root rather than colouring the entire nail bed pink.
        delta = co - np.array(f.translation, np.float32)
        near = np.linalg.norm(delta, axis=1) < ln
        x, y, h = (delta[near] @ np.array(v, np.float32) for v in (across, along, back))
        t = y / ln + 0.42
        gap = w * (np.hypot(x / w, np.maximum(0, 1 - t / 0.30)) - 1)
        root = np.clip((0.55 - t) / 0.30, 0, 1) * np.clip((h + 0.35) / 0.14, 0, 1)
        out[near] = np.maximum(out[near], root * np.exp(-((gap / 0.15) ** 2)))
        creases[near] = np.maximum(creases[near], 0.48 * root * np.exp(-((gap / 0.025) ** 2)))
    for key, values in (("flush", out), ("creases", creases)):
        a = me.attributes.new(key, "FLOAT", "POINT")
        a.data.foreach_set("value", np.clip(values, 0, 1).astype(np.float32))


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
        # skin tucks under the plate's outline and rises into a soft fold just outside it
        root = 1 - z.smoothstep(0.30, 0.55, t[i])
        at = (px[i], py[i]) if inside else line[k]
        # Fill the deep slot at the root, keeping the sides below the bare
        # plate. Leave the existing relief beneath the free edge unchanged.
        cap = under(*at) - 0.055 + 0.014 * root
        if not inside:
            cap += (0.030 + 0.020 * root) * z.smoothstep(0, 0.054, out) + 0.60 * max(0.0, out - 0.030)
        if hgt[i] > cap:
            co[i] += np.array(n) * (cap - hgt[i])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def build_hand(collection, nail_material, pose=POSE, levels=1, apart=()):
    """apart = {finger: collection} puts that finger's nail in a collection of its own."""
    src = load_source()
    bpy.context.scene.collection.objects.link(src) if not src.users_collection else None
    rig = pose_hand(src, survey(src), bed_vertices(src), pose)
    me, beds, bones = freeze(src, rig, levels)
    me.name = "Hand"
    me.materials.clear()
    me.materials.append(skin())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    frames, made = {}, []
    for name, bed in beds.items():
        nm, frame, w, ln = nail_mesh(f"Nail {name}", me, bed, NAILS[name][2], nail_material)
        frames[name] = (frame, w, ln)
        made.append(z.new_object(f"Nail {name}", nm, dict(apart).get(name, collection)))
    flushed(me, {n: [bones[f"{n}_0"][0], bones[f"{n}_1"][0], bones[f"{n}_2"][0], bones[f"{n}_2"][1]] for n in JOINTS}, frames)
    for a in [a.name for a in me.attributes if a.name.startswith((".", "sharp", "custom")) and not a.is_required]:
        me.attributes.remove(me.attributes[a])
    hand = z.new_object("Hand", me, collection)
    placement = settle([hand] + made, frames, bones)
    if pose is POSE:
        relax_fingers(me, src.vertex_groups, dict(zip(beds, made)), frames, bones, placement)
    for o in (src, rig):
        bpy.data.objects.remove(o)
    return hand, made, frames


def settle(objects, frames, bones):
    """Lay the hand palm-down on z=0, fingers towards -Y, middle nail over the origin."""
    lay = Matrix.Rotation(-pi / 2, 4, "X")
    tip = {n: lay @ bones[f"{n}_2"][1] for n in ("index", "pinky")}
    # roll until the index and little fingertips rest at the same height
    d = tip["pinky"] - tip["index"]
    lay = Matrix.Rotation(atan(d.z / d.x), 4, "Y") @ lay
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
    return m


def relax_fingers(me, groups, nails, frames, bones, placement):
    """Fan the outer fingers in XY, preserving the contact height of every point."""
    fingers, turns = {}, {}
    for name, degrees in SPREAD.items():
        # Use the rig's own weights to ease into the turn at the middle joint.
        # Both distal bones rotate together so the nail and its fold stay fitted.
        pivot = placement @ bones[f"{name}_1"][0]
        turn = Matrix.Translation(pivot) @ Matrix.Rotation(radians(degrees), 4, "Z") @ Matrix.Translation(-pivot)
        turns[name] = turn
        for j in (1, 2):
            fingers[groups[f"{name}_{j}"].index] = name
        nails[name].data.transform(turn)
        nails[name].data.update()
        f, w, ln = frames[name]
        frames[name] = (turn @ f, w, ln)

    for v in me.vertices:
        weights = {}
        for g in v.groups:
            name = fingers.get(g.group)
            if name:
                weights[name] = weights.get(name, 0.0) + g.weight
        for name, weight in weights.items():
            if weight > 0.30:
                v.co = v.co.lerp(turns[name] @ v.co, z.smoothstep(0.30, 0.75, weight))
    me.update()
