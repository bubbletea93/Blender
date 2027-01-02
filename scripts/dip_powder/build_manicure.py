"""Build assets/props/dip_powder_manicure.blend: the hand with the finished nails.

    blender -b --factory-startup --python scripts/dip_powder/build_manicure.py

The hand is a real one: "Female Hand" by yanix, CC BY 4.0. Credit it wherever the film is published.

woman() is the one place where her fingers, her skin and her nails are made. build_nails.py can call it too, so shots 7
and 8 show the same person. The hand is worked out in scan units (2 cm), fingers hanging down -Z, the back of the hand
towards -Y, and scaled to the film's units (27.5 mm) at the end.
"""

import os
import sys
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d
import preview
from backdrop import Wire
from hands import K, collection
import jelly as J
from jelly import attribute, ball, curve, lump, melt, mesh, noodle, points, solid

SHADED = {"pinky": "Pyramid", "ring": "OPI", "middle": "DND", "index": "MNS"}      # left to right in the picture, the order of the jars

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
# the scan's fingers are sturdy: how wide they become at the knuckle, the two joints and the tip, and how much longer
SLIM, STRETCH = (0.88, 0.79, 0.79, 0.77), 0.05
# Each nail, measured in the frame of the scanned one: where the cuticle is, where the flesh under it ends, half its width,
# how high it lies at the cuticle and at its tip
NAIL = {
    "thumb": (-0.41, 0.30, 0.275, -0.05, -0.06),
    "index": (-0.40, 0.33, 0.236, -0.045, -0.055),
    "middle": (-0.38, 0.38, 0.236, -0.03, -0.045),
    "ring": (-0.365, 0.39, 0.228, -0.03, -0.045),
    "pinky": (-0.33, 0.31, 0.184, -0.03, -0.055),
}
FREE = 0.25                                                 # share of the nail beyond the fingertip
RIM = 0.013                                                 # half its thickness at the edge
BACK = {"thumb": (0.62, -0.72, 0.30)}                       # where the back of a finger looks, if not straight to -Y
WRIST = (0.10, 0.20, -1.80)                                 # the scan's wrist joint


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def ease(x, a=0.0, b=1.0):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


# ================================================================ the scan as arrays
class Flesh:
    """The hand as plain arrays: points, polygons, and how far every point follows each joint of each finger."""

    def __init__(self, co, faces, turns):
        self.co, self.turns = co, turns                     # turns[point, finger, joint]: 1 beyond the joint, 0 before it
        self.loops, self.sizes = faces.ravel(), np.full(len(faces), faces.shape[1])

    def starts(self):
        return np.concatenate([[0], np.cumsum(self.sizes)[:-1]])

    def sides(self):
        """The other end of the polygon side that starts at each corner, and the polygon it belongs to."""
        first = self.starts()
        after = np.arange(1, len(self.loops) + 1)
        after[first + self.sizes - 1] = first
        return self.loops[after], np.repeat(np.arange(len(self.sizes)), self.sizes)

    def normals(self):
        other, owner = self.sides()
        part = np.cross(self.co[self.loops], self.co[other])
        n = np.stack([np.bincount(owner, part[:, i], len(self.sizes)) for i in range(3)], 1)[owner]
        return unit(np.stack([np.bincount(self.loops, n[:, i], len(self.co)) for i in range(3)], 1))

    def mean(self, values):
        """The average over each point's neighbours."""
        other, _ = self.sides()
        many = np.maximum(np.bincount(self.loops, minlength=len(self.co)), 1)
        return np.stack([np.bincount(self.loops, v[other], len(self.co)) for v in np.atleast_2d(values.T)], 1).reshape(values.shape) / many.reshape((-1,) + (1,) * (values.ndim - 1))

    def refine(self, near):
        """Split every quad whose points are all near in four, Catmull-Clark style. Polygons next to them take the new points into their sides, so nothing opens up."""
        other, owner = self.sides()
        pick = (self.sizes == 4) & (np.bincount(owner, near[self.loops], len(self.sizes)) == self.sizes)
        n = len(self.co)
        low, high = np.minimum(self.loops, other), np.maximum(self.loops, other)
        key, side = np.unique(low.astype(np.int64) * n + high, return_inverse=True)      # one number per edge
        split = np.bincount(side, pick[owner], len(key)) > 0
        both = np.bincount(side, pick[owner], len(key)) == 2
        ends = np.stack([key // n, key % n], 1)
        mid = np.full(len(key), -1)
        mid[split] = n + np.arange(split.sum())
        middle = np.full(len(self.sizes), -1)
        middle[pick] = n + split.sum() + np.arange(pick.sum())
        quads = self.loops[pick[owner]].reshape(-1, 4)

        def grown(values):
            face = values[quads].mean(1)
            line = values[ends[split]].mean(1)
            per = np.zeros((len(key),) + values.shape[1:])
            np.add.at(per, side[pick[owner]], np.repeat(face, 4, 0) / 2)
            line = np.where(both[split].reshape((-1,) + (1,) * (values.ndim - 1)), (line + per[split]) / 2, line)
            return face, line

        face, line = grown(self.co)
        co = self.co.copy()                                 # points inside the picked part settle onto the smooth surface too
        many = np.bincount(self.loops, minlength=n)
        inner = np.flatnonzero((np.bincount(self.loops, pick[owner], n) == many) & (many > 2))
        around, across = np.zeros((n, 3)), np.zeros((n, 3))
        np.add.at(around, quads.ravel(), np.repeat(face, 4, 0))
        np.add.at(across, self.loops, (self.co[self.loops] + self.co[other]) / 2)
        m = many[inner, None]
        co[inner] = (around[inner] / m + 2 * across[inner] / m + (m - 3) * self.co[inner]) / m
        self.co = np.concatenate([co, line, face])
        self.turns = np.concatenate([self.turns, self.turns[ends[split]].mean(1), self.turns[quads].mean(1)])
        # the new polygons: four small quads for each picked one, and the rest with the new points in their sides
        s = side[pick[owner]].reshape(-1, 4)
        c = middle[pick][:, None]
        small = np.stack([quads, mid[s], np.broadcast_to(c, quads.shape), mid[np.roll(s, 1, 1)]], -1).reshape(-1, 4)
        rest = ~pick[owner]
        pairs = np.stack([self.loops[rest], mid[side[rest]]], 1)
        extra = np.bincount(owner[rest], split[side[rest]], len(self.sizes)).astype(int)
        self.loops = np.concatenate([pairs.ravel()[pairs.ravel() >= 0], small.ravel()])
        self.sizes = np.concatenate([(self.sizes + extra)[~pick], np.full(len(small), 4)])


def scan(H):
    """The scan with its joints, its nail beds and Blender's own bone weights, a little slimmer and longer in the finger."""
    o = H.load_source()
    if not o.users_collection:
        bpy.context.scene.collection.objects.link(o)
    me, joints, beds = o.data, H.survey(o), H.bed_vertices(o)
    rig = H.pose_hand(o, joints, beds, {})
    names = {g.index: g.name.partition("_") for g in o.vertex_groups}
    turns = np.zeros((len(me.vertices), 5, 3))
    for v in me.vertices:
        for g in v.groups:
            finger, _, bone = names[g.group]
            if finger in FINGERS and bone.isdigit():
                turns[v.index, FINGERS.index(finger), : int(bone) + 1] += g.weight      # each joint turns all bones beyond it
    co, faces = np.empty(len(me.vertices) * 3), np.empty(len(me.polygons) * 4, int)
    me.vertices.foreach_get("co", co)
    me.polygons.foreach_get("vertices", faces)
    flesh = Flesh(co.reshape(-1, 3), faces.reshape(-1, 4), turns)
    for x in (o, rig):
        bpy.data.objects.remove(x)
    joints = {k: np.array([p[:] for p in v]) for k, v in joints.items()}
    for i, f in enumerate(FINGERS):
        J = joints[f]
        P = curve(np.concatenate([J, 2 * J[-1:] - J[-2:-1]]), 240)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        T = unit(np.gradient(P, axis=0))
        at = [s[np.argmin(np.linalg.norm(P - j, axis=1))] for j in J]
        mine = np.flatnonzero(turns[:, i, 0] > 1e-3)

        def shaped(p, w):
            k = np.argmin(((p[:, None] - P[None]) ** 2).sum(-1), 1)
            ahead = ((p - P[k]) * T[k]).sum(1, keepdims=True)
            off = p - P[k] - ahead * T[k]
            far = np.maximum(s[k, None] + ahead, 0)
            return p + w * ((np.interp(far, at, SLIM) - 1) * off + STRETCH * far * T[k])

        flesh.co[mine] = np.concatenate([shaped(flesh.co[q], turns[q, i, :1]) for q in np.array_split(mine, len(mine) // 4000 + 1)])
        joints[f] = shaped(J, 1.0)
    # the scan ends in a round stump just behind the wrist: drawn out, an arm leaves the picture and not a stump
    t = np.clip((flesh.co[:, 2] + 1.4) / 1.42, 0, 1) ** 2
    mid = flesh.co[np.abs(flesh.co[:, 2]) < 0.1][:, :2].mean(0)
    flesh.co[:, :2] = mid + (flesh.co[:, :2] - mid) * (1 + 0.16 * t)[:, None]
    flesh.co[:, 2] += 5.0 * t
    return flesh, joints, beds


# ================================================================ the nails
class Nail:
    """A natural almond nail: x across it, y along it, z up from it. One smooth sheet, curved across and nearly straight
    along, cut out along the almond outline; so its gloss never shows where the outline was drawn."""

    def __init__(self, frame, start, flesh, half, low, tip):
        self.frame, self.start, self.half, self.flesh = frame, start, half, flesh
        self.long, self.low, self.tip = (flesh - start) / (1 - FREE), low, tip
        self.R = 1.42 * half                                # radius of the curve across
        t = 0.5 - 0.5 * np.cos(np.linspace(0, pi, 1500))
        side = np.stack([self.width(t), start + t * self.long], 1)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(side, axis=0), axis=1))])
        self.side = np.stack([np.interp(np.linspace(0, s[-1], 121), s, side[:, i]) for i in (0, 1)], 1)      # from the cuticle to the tip

    def width(self, t):
        """Half the width at t, 0 at the cuticle and 1 at the tip: a round cuticle line, widest over the bed, nearly straight sides, a slim round tip."""
        root = np.clip(1 - np.asarray(t, float) / 0.30, 0, 1)
        tip = np.clip((np.asarray(t, float) - 0.32) / 0.68, 0, 1)
        return self.half * np.maximum(1 - root**2.25, 0) ** (1 / 2.25) * np.maximum(1 - tip**2.2, 0) ** 0.5

    def ridge(self, y):
        """The height along the middle: from under the skin at the cuticle, over a low arch, to the tip."""
        t = (y - self.start) / self.long
        return self.low + (self.tip - self.low) * t + 0.155 * self.long * t * (1 - t)

    def top(self, x, y):
        return self.ridge(y) - self.R + np.sqrt(np.maximum(self.R**2 - x**2, 1e-6))

    def facing(self, x, y, e=1e-4):
        return unit(np.stack([(self.top(x - e, y) - self.top(x + e, y)) / (2 * e), (self.top(x, y - e) - self.top(x, y + e)) / (2 * e), np.ones_like(x)], -1))

    # ---- the same place counted round the curve: across, along, height above the nail's surface
    def unroll(self, q):
        z = q[:, 2] - self.ridge(q[:, 1]) + self.R
        return np.stack([self.R * np.arctan2(q[:, 0], z), q[:, 1], np.hypot(q[:, 0], z) - self.R], 1)

    def roll(self, u):
        a, r = u[:, 0] / self.R, self.R + u[:, 2]
        return np.stack([r * np.sin(a), u[:, 1], r * np.cos(a) - self.R + self.ridge(u[:, 1])], 1)

    def beyond(self, u):
        """How far each unrolled point lies outside the outline, negative inside."""
        L = self.side * 1.0
        L[:, 0] = self.R * np.arcsin(L[:, 0] / self.R)
        x, y = np.abs(u[:, 0]), u[:, 1]
        A, B = L[:-1], L[1:]
        e = B - A
        best = np.full(len(u), 9.0)
        for a, v in zip(A, e):
            t = np.clip(((x - a[0]) * v[0] + (y - a[1]) * v[1]) / (v @ v), 0, 1)
            best = np.minimum(best, np.hypot(x - a[0] - t * v[0], y - a[1] - t * v[1]))
        inside = (y > L[0, 1]) & (y < L[-1, 1]) & (x < np.interp(y, L[:, 1], L[:, 0]))
        return np.where(inside, -best, best)

    def build(self, name, mat, coat=0.0):
        """The nail as a mesh. coat = extra thickness in the middle, fading to nothing at the edge: a layer of powder."""
        line = np.concatenate([self.side, self.side[-2:0:-1] * (-1, 1)])      # round once
        way = np.roll(line, -1, 0) - np.roll(line, 1, 0)
        out = unit(np.stack([way[:, 1], -way[:, 0]], 1))
        if (out * (line - line.mean(0))).sum() < 0:
            out = -out
        x, y = line.T
        n = self.facing(x * 0.97, y)
        flat = np.sqrt(1 - (n[:, :2] * out).sum(1) ** 2)     # the surface leans here, so the edge is this much narrower seen from above
        rim = line - out * (RIM * flat)[:, None]
        spine = np.stack([np.zeros(len(line)), np.clip(y, self.start + 0.24 * self.long, self.start + 0.80 * self.long)], 1)
        rows, r = [], np.sin(np.linspace(0, pi / 2, 30))
        for k in r:
            p = spine + (rim - spine) * k
            lift = coat * max(1 - k**2.4, 0.0)
            rows.append(np.c_[p, self.top(*p.T) + lift])
        N = self.facing(*rim.T)
        base = np.c_[rim, self.top(*rim.T)]
        T = unit(np.c_[out, -(N[:, :2] * out).sum(1) / N[:, 2]])
        rows += [base + RIM * (sin(a) * T + (cos(a) - 1) * N) for a in np.linspace(0, pi, 13)[1:]]
        for k in r[::-3]:
            p = spine + (rim - spine) * k
            rows.append(np.c_[p, self.top(*p.T)] - 2 * RIM * self.facing(*p.T))
        m = len(line)
        i, j = np.meshgrid(np.arange(len(rows) - 1), np.arange(m), indexing="ij")
        k = (j + 1) % m
        V = np.concatenate(rows) @ self.frame[:3, :3].T + self.frame[:3, 3]
        me = mesh(name, V, np.stack([i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j], -1).reshape(-1, 4), mat)
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        return me


def nail_on(flesh, finger, joints, bed):
    """Where the new nail sits: the scanned nail's own place and tilt, turned halfway towards the line of the finger."""
    P, n = flesh.co[bed], unit(flesh.normals()[bed].sum(0))
    c = P.mean(0)
    along = np.linalg.svd(P - c, full_matrices=False)[2][0]
    along = unit(along - n * (along @ n))
    along = along if along[2] < 0 else -along
    bone = joints[3] - joints[2]
    along = unit(along + unit(bone - n * (bone @ n)))
    return Nail(np.block([[np.stack([np.cross(along, n), along, n], 1), c[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]), *NAIL[finger])


def seat(flesh, nail):
    """Take the scanned nail out of the flesh: draw its free edge back into a round fingertip, bed the new nail in and raise the skin beside it."""
    A, c = nail.frame[:3, :3], nail.frame[:3, 3]
    q = (flesh.co - c) @ A
    box = np.flatnonzero((np.abs(q[:, 0]) < 0.75) & (q[:, 1] > nail.start - 0.55) & (q[:, 1] < nail.flesh + 0.45) & (q[:, 2] > -0.62) & (q[:, 2] < 0.4))
    u = nail.unroll(q[box])
    off = nail.beyond(u)
    front = ease(u[:, 1], nail.flesh - 0.30, nail.flesh - 0.04)      # 1 where the flesh ends and the nail goes on alone
    soft = (off < 0.36 - 0.10 * front) & (u[:, 2] > -0.17 - 0.03 * front)
    bedded = soft & (off < -0.030) & (u[:, 1] < nail.flesh - 0.13)
    crest = soft & (off > 0.020) & (off < 0.080) & (u[:, 1] < nail.flesh - 0.26)
    goal = u.copy()
    goal[bedded, 2] = -0.045
    goal[crest, 2] = 0.010 - 0.03 * front[crest]
    p = np.where((bedded | crest)[:, None], nail.roll(goal), q[box])
    free = soft & ~bedded & ~crest
    flesh.co[box] = p @ A.T + c
    relax(flesh, box[free])


def relax(flesh, free, rounds=1500):
    """Lay these points like a thin elastic sheet through everything round them: as little bent as it can be, and without a crease at its border."""
    n = len(flesh.co)
    a, b = flesh.loops, flesh.sides()[0]
    mine, near = np.zeros(n, bool), np.zeros(n, bool)
    mine[free] = near[free] = True
    near[a[mine[b]]] = True                                 # the ring round them counts too: that keeps the border smooth
    use = near[a]
    ids, at = np.unique(np.concatenate([a[use], b[use]]), return_inverse=True)
    a, b = at[: use.sum()], at[use.sum():]
    m, near, f = len(ids), near[ids], np.flatnonzero(mine[ids])
    many = np.bincount(a, minlength=m)

    def bent(v):
        """How far every point lies from the middle of its neighbours, and what that pulls on each free point."""
        out = many[:, None] * v - np.stack([np.bincount(a, v[b, i], m) for i in range(3)], 1)
        return many[f, None] * out[f] - np.stack([np.bincount(b, out[a, i], m) for i in range(3)], 1)[f]

    x = flesh.co[ids]
    go = lambda d: bent(np.concatenate([d, np.zeros((1, 3))])[slot])
    slot = np.full(m, len(f))
    slot[f] = np.arange(len(f))
    r = -bent(x)                                            # conjugate gradients: numpy here has no fast way to solve it outright
    d, e = r.copy(), (r * r).sum(0)
    end = 1e-12 * e
    for _ in range(rounds):
        q = go(d)
        k = e / np.maximum((d * q).sum(0), 1e-30)
        x[f] += k * d
        r -= k * q
        e, old = (r * r).sum(0), e
        if (e <= end).all():
            break
        d = r + e / np.maximum(old, 1e-30) * d
    flesh.co[ids[f]] = x[f]


def tighten(flesh, nail):
    """On the fine mesh: the skin's edge, a small round lip that closes on the nail all along the cuticle and the sides."""
    A, c = nail.frame[:3, :3], nail.frame[:3, 3]
    q = (flesh.co - c) @ A
    box = np.flatnonzero((np.abs(q[:, 0]) < 0.5) & (q[:, 1] > nail.start - 0.15) & (q[:, 1] < nail.start + nail.long) & (q[:, 2] > -0.45) & (q[:, 2] < 0.3))
    u = nail.unroll(q[box])
    off = nail.beyond(u)
    k = (off < 0.05) & (u[:, 2] > -0.12)
    box, u, off = box[k], u[k], off[k]
    low, h = -2 * RIM - 0.014, u[:, 2]
    crest = 0.008 + (h - 0.008) * ease(off, 0.02, 0.05)
    lip = low + (crest - low) * np.sqrt(np.maximum(1 - np.clip((0.05 - off) / 0.062, 0, 1) ** 2, 0))
    # past the end of the folds the flesh only has to stay below the nail
    under = np.minimum(h, low + 1.6 * np.maximum(off + 0.012, 0))
    front = ease(u[:, 1], nail.flesh - 0.30, nail.flesh - 0.12)
    u[:, 2] = lip + (under - lip) * front
    flesh.co[box] = nail.roll(u) @ A.T + c


# ================================================================ poses
def turned(p, at, axis, angle):
    """Points turned about an axis through `at`, each by its own angle in radians."""
    axis = unit(np.asarray(axis, float))
    q, a = p - at, np.broadcast_to(np.asarray(angle, float), len(p))[:, None]
    return at + q * np.cos(a) + np.cross(axis, q) * np.sin(a) + axis * (q @ axis)[:, None] * (1 - np.cos(a))


def hinges(joints):
    """Every way her fingers move, from the last joint back to the knuckle: finger, joint, where, about which axis.
    Positive closes the finger; the fourth turn moves it sideways, positive towards the thumb."""
    out = []
    for i, f in enumerate(FINGERS):
        J, back = joints[f], np.array(BACK.get(f, (0, -1, 0)), float)
        for k in (2, 1, 0):
            way = unit(unit(J[k + 1] - J[k]) + (unit(J[k] - J[k - 1]) if k else 0))
            out.append((i, k, J[k], unit(np.cross(back, way))))
        out.append((i, 0, J[0], unit(back - way * (back @ way))))
    return out


def bend(p, turns, joints, pose):
    """pose = {finger: degrees at the knuckle, the middle joint, the last joint, sideways}, and "wrist": degrees towards the palm.

    turns = how far each point follows each joint. The hand keeps its place and the forearm swings, so nails stay where they are put.
    """
    arm, p, seen = ease(p[:, 2], WRIST[2] - 0.7, WRIST[2] + 0.9), p.copy(), {}
    for i, k, at, axis in hinges(joints):
        a = pose[FINGERS[i]][k if (i, k) not in seen else 3]
        seen[i, k] = 1
        w = turns[:, i, k]
        go = np.flatnonzero(w > 1e-4)
        if a and len(go):
            p[go] = turned(p[go], at, axis, radians(a) * w[go])
    go = np.flatnonzero(arm > 1e-4)
    p[go] = turned(p[go], np.array(WRIST), (1, 0, 0), -radians(pose.get("wrist", 0)) * arm[go])
    return p


def rest(H):
    """Her hand as it was scanned, fingers spread, with the new nails seated in it, and what a pose needs to know."""
    flesh, joints, beds = scan(H)
    nails = {f: nail_on(flesh, f, joints[f], beds[f]) for f in FINGERS}
    for nail in nails.values():
        seat(flesh, nail)
    # Blender's own weights change so suddenly at a joint that a bent finger gets a pale ring there: let them run out softly
    for _ in range(45):
        flesh.turns = 0.4 * flesh.turns + 0.6 * flesh.mean(flesh.turns.reshape(len(flesh.co), -1)).reshape(flesh.turns.shape)
    # from the cuticle on, the skin follows its last joint exactly as the nail does, or a gap opens when the finger bends
    for i, f in enumerate(FINGERS):
        nail, w = nails[f], flesh.turns[:, i]
        y = ((flesh.co - nail.frame[:3, 3]) @ nail.frame[:3, 1])
        mine = w[:, 2] > 0.02
        w[mine] = np.maximum(w[mine], ease(y[mine], nail.start - 0.62, nail.start - 0.10)[:, None])
    # hollows of the skin: the lines over the joints and between the fingers
    n = flesh.normals()
    hollow = ((flesh.mean(flesh.co) - flesh.co) * n).sum(1)
    for _ in range(2):
        hollow = 0.5 * hollow + 0.5 * flesh.mean(hollow)
    flesh.turns = np.concatenate([flesh.turns, np.repeat(hollow[:, None, None], 3, 2)], 1)      # it rides along while the mesh gets finer

    def close(nail, lo, hi):
        u = nail.unroll((flesh.co - nail.frame[:3, 3]) @ nail.frame[:3, :3])
        box = np.flatnonzero((np.abs(u[:, 0]) < 0.6) & (u[:, 1] > nail.start - 0.2) & (u[:, 1] < nail.start + nail.long) & (np.abs(u[:, 2]) < 0.3))
        off = np.full(len(u), 9.0)
        off[box] = nail.beyond(u[box])
        return (off > lo) & (off < hi)

    flesh.light = flesh.co, flesh.loops, flesh.turns[:, :5]      # before it gets fine: what the jelly feels for
    flesh.refine(flesh.turns[:, :5, 0].max(1) > 0.02)
    for lo, hi in ((-0.08, 0.11), (-0.05, 0.07)):
        flesh.refine(np.any([close(n, lo, hi) for n in nails.values()], 0))
    for nail in nails.values():
        tighten(flesh, nail)
    flesh.hollow, flesh.turns = flesh.turns[:, 5, 0], flesh.turns[:, :5]
    flesh.flush = blush(flesh, joints, nails)
    return flesh, joints, nails


def blush(flesh, joints, nails):
    """Where blood shows through: over the joints, at the fingertips and in the folds round the nails."""
    out = np.zeros(len(flesh.co))
    for f in FINGERS:
        for p, wide, much in zip(joints[f], (0.60, 0.42, 0.34, 0.42), (0.45, 0.70, 0.55, 0.75)):
            out = np.maximum(out, much * np.exp(-(((flesh.co - p) ** 2).sum(1) / wide**2)))
        nail = nails[f]
        u = nail.unroll((flesh.co - nail.frame[:3, 3]) @ nail.frame[:3, :3])
        near = np.flatnonzero((np.abs(u[:, 0]) < 0.7) & (u[:, 1] > nail.start - 0.35) & (u[:, 1] < nail.flesh) & (np.abs(u[:, 2]) < 0.25))
        out[near] = np.maximum(out[near], 0.95 * np.exp(-((np.maximum(nail.beyond(u[near]), 0) / 0.10) ** 2)))
    return np.clip(out, 0, 1)


def woman(ready, pose, look, finish, name="Hand"):
    """Hand and nails in one call: the hand's mesh, {finger: nail mesh}, {finger: (frame, half its width, its length)}."""
    return hand_mesh(ready, pose, look, name), *nail_meshes(ready, pose, finish, f"{name} nail")


def hand_mesh(ready, pose, look, name="Hand"):
    """Her hand in a pose, in the film's units: fingers down -Z, the back of the hand towards -Y. ready = rest(H), look = skin()."""
    flesh, joints, _ = ready
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(flesh.co))
    me.vertices.foreach_set("co", (bend(flesh.co, flesh.turns, joints, pose) * K).astype(np.float32).ravel())
    me.loops.add(len(flesh.loops))
    me.loops.foreach_set("vertex_index", flesh.loops.astype(np.int32))
    me.polygons.add(len(flesh.sizes))
    me.polygons.foreach_set("loop_start", flesh.starts().astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(flesh.sizes), bool))
    me.materials.append(look)
    me.update(calc_edges=True)
    me.validate()
    for key, v in (("flush", flesh.flush), ("hollow", np.clip(flesh.hollow / 0.0016, 0, 1))):
        me.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", v.astype(np.float32))
    me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", (flesh.co * K).astype(np.float32).ravel())      # the skin's texture sits on this, so it does not swim when a finger moves
    return me


def nail_meshes(ready, pose, finish, name="Nail", coat=0.0):
    """Her five nails for the same pose. Returns {finger: mesh} and {finger: (frame, half its width, its length)}.

    frame = across, along towards the tip, up out of the nail, and the middle of its face. coat = a layer of powder this
    thick in the middle and gone at the edge; call it again with one to get the nail after the dip.
    """
    _, joints, nails = ready
    plates, frames = {}, {}
    for i, f in enumerate(FINGERS):
        nail = nails[f]
        whole = lambda q: bend(q, np.tile(np.eye(5)[i][None, :, None], (len(q), 1, 3)), joints, pose) * K
        me = plates[f] = nail.build(f"{name} {f}", finish, coat / K)
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        me.vertices.foreach_set("co", whole(v.reshape(-1, 3)).astype(np.float32).ravel())
        me.update()
        A, mid = nail.frame[:3, :3], nail.start + 0.5 * nail.long
        top = nail.top(0, mid)
        at = whole(nail.frame[:3, 3] + np.array([(0, mid, top), (1, mid, top), (0, mid + 1, top), (0, mid, top + 1)]) @ A.T)
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = unit(at[1:] - at[0]).T, at[0]
        frames[f] = Matrix(m.tolist()), nail.half * K, nail.long * K
    return plates, frames


# ================================================================ what they are made of
def skin(name="Skin", scale=0.030):
    """Clean, soft skin: light goes a little way in, warmer over the joints and round the nails, fine lines that only a close-up shows."""
    base, pale, warm = (240, 199, 183), (248, 215, 201), (235, 158, 147)
    m = d.material(name, d.linear(base), rough=0.46, ior=1.40, Subsurface_Weight=1.0, Subsurface_Scale=scale, Specular_IOR_Level=0.42, Sheen_Weight=0.10, Sheen_Roughness=0.30)
    nt = m.node_tree
    q = nt.nodes["Principled BSDF"].inputs
    q["Subsurface Radius"].default_value = (1.0, 0.45, 0.30)
    w = Wire(nt)
    at, flush, hollow = (w.new("Attribute", attribute_name=k) for k in ("rest", "flush", "hollow"))
    at = at.outputs["Vector"]

    def noise(scale, detail, rough=0.5):
        n = w.new("TexNoise")
        nt.links.new(at, n.inputs["Vector"])
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        return n.outputs[0]

    tone = lambda c: (*d.linear(c), 1)
    color = w.mix(w.smooth(noise(1.3, 3.0), 0.36, 0.66), tone(base), tone(pale))
    red = w.math("MULTIPLY", flush.outputs["Fac"], w.smooth(noise(4.5, 3.0), 0.2, 0.8, 0.38, 0.70))
    color = w.mix(red, color, tone(warm))
    color = w.mix(w.math("MULTIPLY", hollow.outputs["Fac"], 0.22), color, tone((214, 138, 120)))
    w.put(color, q["Base Color"])
    # the net of tiny lines every skin has, bent a little so no two plates are alike
    wavy, bent, less = w.new("VectorMath", operation="ADD"), w.new("TexNoise"), w.new("VectorMath", operation="SCALE")
    bent.inputs["Scale"].default_value, less.inputs["Scale"].default_value = 26.0, 0.016
    for a, b in ((at, bent.inputs["Vector"]), (bent.outputs["Color"], less.inputs[0]), (at, wavy.inputs[0]), (less.outputs[0], wavy.inputs[1])):
        nt.links.new(a, b)
    height = w.math("MULTIPLY", noise(16.0, 4.0), 0.6)
    for scale, squash, turn, much in ((52.0, 0.55, 0.5, 0.55), (92.0, 0.70, -0.7, 0.45)):
        place, cell = w.new("Mapping"), w.new("TexVoronoi", feature="DISTANCE_TO_EDGE")
        place.inputs["Scale"].default_value, place.inputs["Rotation"].default_value = (1.0, 1.0, squash), (0.0, turn, 0.0)
        cell.inputs["Scale"].default_value = scale
        nt.links.new(wavy.outputs[0], place.inputs["Vector"])
        nt.links.new(place.outputs[0], cell.inputs["Vector"])
        height = w.math("ADD", height, w.smooth(cell.outputs["Distance"], 0.0, 0.24, 0.0, much))
    bump = w.new("Bump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.16, 0.0075
    nt.links.new(height, bump.inputs["Height"])
    nt.links.new(bump.outputs[0], q["Normal"])
    w.put(w.math("SUBTRACT", w.smooth(noise(6.0, 3.0), 0.3, 0.7, 0.44, 0.52), w.math("MULTIPLY", flush.outputs["Fac"], 0.05)), q["Roughness"])
    return m


def dark_creases(m, scale=0.030):
    """Where two fingers press together, the light under the skin piles up blood red. In such tight places it goes less deep, and the crease is simply dark."""
    w = Wire(m.node_tree)
    tight = w.new("AmbientOcclusion", samples=6, only_local=True)
    tight.inputs["Distance"].default_value = 10 * scale
    w.put(w.smooth(tight.outputs["AO"], 0.10, 0.55, 0.30 * scale, scale), m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Scale"])
    return m


def polish(name="Nail, deep teal", rgb=(0, 90, 112)):
    """Gloss over dip powder: deep, even colour under a clear, mirror-smooth coat. A top coat makes a powder deeper, not
    another colour, so on screen this has the hue of the powder that shot 7 dips the nail into."""
    return d.material(name, d.linear(rgb), rough=0.22, ior=1.5, Subsurface_Weight=0.05, Subsurface_Scale=0.02, Coat_Weight=1.0, Coat_Roughness=0.012, Coat_IOR=1.52)


# ================================================================ what the shot moves
STILL = {f: (0, 0, 0, 0) for f in FINGERS}                  # as she was scanned: the shot bends her from here


def follows(me, turns):
    """Write down how far each point follows each joint, for the node group below."""
    for i, f in enumerate(FINGERS):
        for k in range(3):
            attribute(me, f"{f} {k}", turns[:, i, k])
    attribute(me, "arm", ease(points(me)[:, 2] / K, WRIST[2] - 0.7, WRIST[2] + 0.9))


def joined(name, meshes, mat=None):
    """Several meshes as one, and how many points each brought along."""
    verts, loops, sizes, n = [], [], [], 0
    for me in meshes:
        v, q = np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32)
        me.loops.foreach_get("vertex_index", v)
        me.polygons.foreach_get("loop_total", q)
        verts.append(points(me))
        loops.append(v + n)
        sizes.append(q)
        n += len(verts[-1])
    out = bpy.data.meshes.new(name)
    out.vertices.add(n)
    out.vertices.foreach_set("co", np.concatenate(verts).astype(np.float32).ravel())
    loops, sizes = np.concatenate(loops), np.concatenate(sizes)
    out.loops.add(len(loops))
    out.loops.foreach_set("vertex_index", loops)
    out.polygons.add(len(sizes))
    out.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    out.polygons.foreach_set("use_smooth", np.ones(len(sizes), bool))
    if mat:
        out.materials.append(mat)
    out.update(calc_edges=True)
    return out, [len(v) for v in verts]


def her_parts(ready, look, finish):
    """Skin, nails and a light copy of both, spread as scanned. Every nail is an object, so each can have a window of its own to mirror."""
    flesh, joints, nails = ready
    skin_ = hand_mesh(ready, STILL, look, "Done hand")
    follows(skin_, flesh.turns)
    d.new_object("Done hand", skin_, collection("Done hand"))
    one = lambda counts: np.repeat(np.eye(5)[:, :, None].repeat(3, 2), counts, 0)      # a nail follows its own finger and nothing else
    plates, frames = nail_meshes(ready, STILL, finish)
    c = collection("Done nails")
    for i, f in enumerate(FINGERS):
        me, (m, _, long) = plates[f], frames[f]
        P = points(me)
        follows(me, one([len(P) if k == i else 0 for k in range(5)]))
        # three of its points, so the shot can say where it is: its middle, its cuticle, its tip
        want = [np.array((m @ Matrix.Translation((0, y * long, 0))).translation) for y in (0, -0.5, 0.5)]
        me["Middle, cuticle, tip"] = [int(np.argmin(((P - w) ** 2).sum(1))) for w in want]
        d.new_object(f"Done nail {f}", me, c)
    # what the jelly feels: four fingers before they were made fine, and coarse nails. Not the thumb: it holds from
    # behind, and the jelly looks for the hand from there
    co, loops, turns = flesh.light
    keep = (turns[:, 1:, 0].max(1) > 0.01) & (turns[:, 0, 0] < 0.01)
    quads = loops.reshape(-1, 4)
    quads = quads[keep[quads].all(1)]
    ids, quads = np.unique(quads, return_inverse=True)
    pads = mesh("fingers", co[ids] * K, quads.reshape(-1, 4))
    coarse = []
    for f in FINGERS[1:]:
        o = d.new_object("coarse", plates[f], bpy.context.scene.collection)
        o.modifiers.new("Fewer", "DECIMATE").ratio = 0.05
        coarse.append(bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())))
        bpy.data.objects.remove(o)
    feel, counts = joined("Done feeler", [pads, *coarse])
    follows(feel, np.concatenate([turns[ids], one([0, *counts[1:]])]))
    o = d.new_object("Done feeler", feel, collection("Done feeler"))
    o.hide_render = True
    for me in (pads, *coarse):
        bpy.data.meshes.remove(me)
    finger_group(joints)
    print("MANICURE", {"hand": len(skin_.vertices), "nails": sum(len(me.vertices) for me in plates.values()), "feeler": len(feel.vertices)}, flush=True)


def finger_group(joints):
    """bend() as a node group, so the shot can key every finger: knuckle, middle and last joint in degrees, and sideways."""
    from build_nails import Geo                             # here, because that file reads this one

    g = Geo("Done fingers", [q for f in FINGERS for q in ((f, "Vector", None), (f"{f} side", "Float", 0.0))] + [("wrist", "Float", 0.0)])
    at, seen = g("GeometryNodeInputPosition").outputs[0], set()

    def swing(at, middle, axis, degrees, share):
        turn = g.math("MULTIPLY", g.math("RADIANS", degrees), g.named(share))
        return g("ShaderNodeVectorRotate", {"rotation_type": "AXIS_ANGLE"}, Vector=at, Center=tuple(np.asarray(middle) * K), Axis=tuple(axis), Angle=turn).outputs[0]

    for i, k, middle, axis in hinges(joints):
        f = FINGERS[i]
        much = g.input[f"{f} side"] if (i, k) in seen else g("ShaderNodeSeparateXYZ", Vector=g.input[f]).outputs[k]
        seen.add((i, k))
        at = swing(at, middle, axis, much, f"{f} {k}")
    at = swing(at, WRIST, (-1, 0, 0), g.input["wrist"], "arm")
    g.put(g("GeometryNodeSetPosition", Geometry=g.input["Geometry"], Position=at).outputs[0], g.output.inputs[0])
    return g.group


def jelly_group():
    """The jelly gives way by itself: move the hand and it dimples round every finger, swells between them and springs back.

    Press = which way the fingers push. From behind, each point looks back along that line for the hand; where the hand
    reaches deeper than the jelly, the jelly goes along. Then the dent spreads out like a sheet stretched over the finger.
    """
    from build_nails import Geo

    g = Geo("Done jelly gives way", (("Hand", "Object", None), ("Press", "Vector", (0.0, 1.0, 0.0)), ("Swell", "Float", 0.9), ("Ring", "Float", 0.0), ("Sway", "Vector", (0.0, 0.0, 0.0)), ("Finer", "Int", 2)))
    m, v, i, far = g.math, g.vmath, g.input, 4.0
    new = g.group.nodes.new

    def keep(geometry, name, value):
        return g("GeometryNodeStoreNamedAttribute", {"data_type": "FLOAT", "domain": "POINT"}, Geometry=geometry, Name=name, Value=value).outputs[0]

    def spread(value, rounds):
        n = g("GeometryNodeBlurAttribute", {"data_type": "FLOAT"}, Value=value, Iterations=rounds, Weight=1.0)
        return next(s for s in n.outputs if s.enabled)

    hand = g("GeometryNodeObjectInfo", {"transform_space": "RELATIVE"}, Object=i["Hand"]).outputs["Geometry"]
    here, way = g("GeometryNodeInputPosition").outputs[0], v("NORMALIZE", i["Press"])
    back = g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=way, Scale=far).outputs[0]
    ray = g("GeometryNodeRaycast", Target_Geometry=hand, Source_Position=v("ADD", here, back), Ray_Direction=v("MULTIPLY", way, (-1, -1, -1)), Ray_Length=far).outputs
    dent = m("MULTIPLY", ray["Is Hit"], m("SUBTRACT", far, ray["Hit Distance"]))
    geometry = keep(keep(i["Geometry"], "dent", dent), "give", dent)
    first, last = new("GeometryNodeRepeatInput"), new("GeometryNodeRepeatOutput")
    first.pair_with_output(last)
    first.inputs["Iterations"].default_value = 26
    g.put(geometry, first.inputs["Geometry"])
    g.put(keep(first.outputs["Geometry"], "give", m("MAXIMUM", g.named("dent"), m("MULTIPLY", spread(g.named("give"), 6), 0.90))), last.inputs["Geometry"])
    geometry = last.outputs["Geometry"]
    # what is pushed in comes out again beside it, and at the flanks
    loose = m("SUBTRACT", 1.0, spread(m("GREATER_THAN", g.named("dent"), 0.0), 3))
    geometry = keep(geometry, "swell", m("MULTIPLY", spread(g.named("give"), 160), loose))
    out = m("ADD", m("MULTIPLY", g.named("swell"), i["Swell"]), m("MULTIPLY", i["Ring"], g.named("belly")))
    scaled = lambda a, b: g("ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=a, Scale=b).outputs[0]
    move = v("ADD", v("ADD", scaled(way, g.named("give")), scaled(g("GeometryNodeInputNormal").outputs[0], out)), scaled(i["Sway"], g.named("loose")))
    geometry = g("GeometryNodeSetPosition", Geometry=geometry, Offset=move).outputs[0]
    # finer in two steps, evened out in between: the coarse mesh leaves a ripple that tears the edges of a highlight
    once = m("MINIMUM", i["Finer"], 1)                       # 0 for the parts of the face: they stay as they are
    geometry = g("GeometryNodeSubdivisionSurface", Mesh=geometry, Level=once).outputs[0]
    even = g("GeometryNodeBlurAttribute", {"data_type": "FLOAT_VECTOR"}, Value=g("GeometryNodeInputPosition").outputs[0], Iterations=m("MULTIPLY", once, 8), Weight=1.0)
    geometry = g("GeometryNodeSetPosition", Geometry=geometry, Position=next(o for o in even.outputs if o.enabled)).outputs[0]
    g.put(g("GeometryNodeSubdivisionSurface", Mesh=geometry, Level=m("SUBTRACT", i["Finer"], once)).outputs[0], g.output.inputs[0])
    return g.group


# ================================================================ the jelly bear and what floats round it
def settle(me, field, rounds=40):
    """Let the points of a solid() slide along its surface until they are evenly spaced. Where they bunch up, a highlight gets torn edges."""
    P, E = points(me), np.array([e.vertices for e in me.edges])
    many = np.bincount(E.ravel(), minlength=len(P))[:, None]

    def slope(P, e=0.003):
        g = np.stack([field(P + e * np.eye(3)[k]) - field(P - e * np.eye(3)[k]) for k in range(3)], -1) / (2 * e)
        return g, (g * g).sum(1, keepdims=True)

    for _ in range(rounds):
        mean = np.zeros_like(P)
        np.add.at(mean, E[:, 0], P[E[:, 1]])
        np.add.at(mean, E[:, 1], P[E[:, 0]])
        g, gg = slope(P)
        way = mean / many - P
        P = P + 0.6 * (way - g * (way * g).sum(1, keepdims=True) / gg)
        g, gg = slope(P)
        P = P - field(P)[:, None] * g / gg                  # back onto the surface
    me.vertices.foreach_set("co", P.astype(np.float32).ravel())
    me.update()


def bear(collection_, mat, dark):
    """A chubby jelly bear, blown up like everything in this film: round belly, small ears, stubby arms, its head leaning towards her hand.

    Coarse on purpose: the shot dents it first and makes it fine afterwards.
    """
    neck, lean = np.array((0, 0, 1.10)), radians(11)
    tilt = np.array(((cos(lean), 0, sin(lean)), (0, 1, 0), (-sin(lean), 0, cos(lean))))      # to the right, where the hand comes from
    on_head = lambda q: (np.asarray(q, float) - neck) @ tilt.T + neck

    def body(P):
        side, head = P.copy(), (P - neck) @ tilt + neck
        ears = head.copy()
        side[..., 0], ears[..., 0] = np.abs(side[..., 0]), np.abs(ears[..., 0])      # left and right are the same
        # soft creases: in a sharp one the window breaks into crumbs of light. The neck, where arms, head and belly meet, is the softest
        top = melt(
            0.12,
            lump(head, (0, -0.06, 1.86), (1.20, 0.96, 0.96)),
            lump(ears, (0.50, -0.42, 1.52), (0.56, 0.50, 0.46)),                     # cheeks
            lump(head, (0, -0.88, 1.56), (0.46, 0.40, 0.34)),
            lump(ears, (0.90, 0.04, 2.60), (0.40, 0.28, 0.40)),
        )
        low = melt(
            0.12,
            lump(P, (0, 0.0, -0.05), (1.36, 1.06, 1.36)),
            lump(P, (0, -0.32, -0.22), (1.16, 0.98, 1.08)),
            lump(side, (0.83, -0.66, -1.20), (0.57, 0.78, 0.50)),
        )
        out = melt(0.19, top, melt(0.15, low, noodle(side, (1.10, -0.25, 0.72), (1.66, -0.62, 0.40), 0.44, 0.42)))
        for at, r, soft, where in (((0.92, -0.34, 2.64), 0.23, 0.06, ears), ((0.83, -1.60, -1.20), 0.22, 0.05, side), ((0.40, -1.07, 1.98), (0.17, 0.13, 0.20), 0.04, ears)):
            out = -melt(soft, -out, lump(where, at, r))     # pressed in: the ears, the soles, a seat for each eye
        return out

    o = solid("Jelly bear", body, (-2.5, -2.0, -2.4), (2.6, 1.5, 3.5), mat, collection_, step=0.055)
    me = o.data
    settle(me, body)
    if "custom_normal" in me.attributes:                    # they would stay behind when the belly gives way
        me.attributes.remove(me.attributes["custom_normal"])
    P = points(me)
    n = np.empty(len(P) * 3)
    me.vertices.foreach_get("normal", n)
    tree = BVHTree.FromPolygons(P.tolist(), [q.vertices for q in me.polygons])
    through = [tree.ray_cast(Vector(a - 0.02 * b), Vector(-b))[3] or 0.0 for a, b in zip(P, n.reshape(-1, 3))]
    attribute(me, "thin", np.exp(-np.array(through) / 0.95))      # light comes through where it is thin
    # its face is the same jelly, a little darker, pressed into the surface
    skin_ = lambda x, z, out=0.0: np.array(tree.ray_cast(Vector((*on_head((x, -1, z))[:1], -4, on_head((x, -1, z))[2])), Vector((0, 1, 0)))[0]) - (0, out, 0)
    face = [ball(f"Jelly bear {name}", dark, collection_, 1.0, skin_(x, z, out), r) for name, x, z, out, r in (
        ("eye left", -0.40, 1.98, 0.0, (0.130, 0.080, 0.155)), ("eye right", 0.40, 1.98, 0.0, (0.130, 0.080, 0.155)), ("nose", 0, 1.74, -0.01, (0.165, 0.10, 0.115)))]
    for q in face:
        q.rotation_euler = (0, lean, 0)
    face.append(J.tube("Jelly bear smile", [skin_(x, 1.435 + 0.95 * x * x, 0.004) for x in np.linspace(-0.25, 0.25, 11)], 0.027, dark, collection_, rows=60, ring=20))
    for q in (o, *face):
        P = points(q) + np.array(q.location)
        attribute(q, "belly", np.exp(-((np.linalg.norm(P - (0, -1.1, -0.1), axis=1) / 0.95) ** 2)) * (q == o))
        loose = np.sign(P[:, 2]) * (np.abs(P[:, 2]) / 2.2) ** 2
        attribute(q, "loose", loose if q == o else np.full(len(P), loose.mean()))      # how much a point swings when the bear does. A face must not stretch
    return o


def gummy(name, thick, thin):
    """The kit's jelly, lit from inside: rich where it is thick, paler and brighter where light comes through and where it is stretched beside a finger."""
    m = J.jelly(name, thick, thick, rough=0.24, clear=0.34, density=0.05, tint=thin)
    w = Wire(m.node_tree)
    q = m.node_tree.nodes["Principled BSDF"].inputs
    light, swell = w.new("Attribute", attribute_name="thin"), w.new("Attribute", attribute_name="swell")
    rim, way = w.new("LayerWeight"), w.new("VectorMath", operation="DOT_PRODUCT")
    w.put(w.new("NewGeometry").outputs["Normal"], way.inputs[0])
    way.inputs[1].default_value = (0.50, -0.25, -0.83)      # away from the key lamp: there its light gathers again, deep inside
    much = w.math("ADD", w.smooth(light.outputs["Fac"], 0.08, 0.80), w.smooth(swell.outputs["Fac"], 0.04, 0.24, 0.0, 0.85))
    much = w.math("ADD", much, w.math("ADD", w.smooth(rim.outputs["Facing"], 0.45, 0.95, 0.0, 0.75), w.smooth(way.outputs["Value"], 0.05, 0.95, 0.0, 0.60)))
    much = w.math("MINIMUM", much, 1.0)
    color = w.mix(much, (*d.linear(thick), 1), (*d.linear(thin), 1))
    w.put(color, q["Base Color"])
    w.put(color, q["Emission Color"])
    w.put(w.math("ADD", 0.08, w.math("MULTIPLY", much, 0.20)), q["Emission Strength"])
    return m


def cluster():
    """The few small things that nestle against the bear, each in a collection of its own. No two neighbours feel the same."""
    ball("Milk pearl", J.pearl("Done milk pearl", (255, 240, 226), 430), collection("Done pearl"))
    ball("Bubble", J.bubble("Done bubble"), collection("Done bubble"))
    ball("Glitter ball", J.glitter("Done glitter", (255, 150, 168), (255, 226, 214), size=0.03, share=0.55), collection("Done glitter ball"))
    c, soft = collection("Done fur ball"), J.plush("Done fur", (255, 206, 210), (255, 236, 234))
    core = ball("Fur ball", d.material("Done fur, inside", d.linear((255, 200, 206)), rough=0.8), c)
    J.fur("Fur ball hair", core, soft, c, count=95000, length=0.30, thick=0.0034)
    J.cut_stone("Gem", J.gem("Done gem", (255, 120, 150)), collection("Done gem"))
    J.sparkle("Sparkle", J.glint("Done sparkle"), collection("Done sparkle"))


def main():
    sys.path.append(str(d.REPO / "scripts/zen_builder_gel"))
    import hand as H

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    d.apply_style(bpy.context.scene)
    bpy.context.scene.name = "DIP_manicure"
    parts(rest(H))
    preview.materials()
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    d.MANICURE.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(d.MANICURE), compress=True, relative_remap=True)
    print("MANICURE SAVED", d.MANICURE.stat().st_size // 1024, "KB", [c.name for c in bpy.data.collections], flush=True)


def parts(ready):
    """Everything shot 8 links."""
    her_parts(ready, dark_creases(skin()), polish())
    jelly_group()
    berry = J.lacquer("Done jelly, face", (190, 14, 58))
    bear(collection("Done bear"), gummy("Done jelly", (255, 62, 100), (255, 122, 128)), berry)
    cluster()


if __name__ == "__main__":
    main()
