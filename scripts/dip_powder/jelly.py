"""The jelly kit: inflated, candy-coloured shapes and what they are made of.

The jars stay photographic. Everything that floats round them is a toy: blown up, rounded, pinched in the middle, shiny
or furry or silky. This file has the shapes and the materials; the four world_*.py files put them together.

Shapes
    solid      any smooth form from a distance field: lobes, drops, anything that melts together
    tube       a fat noodle along a path, with round ends and bulges
    puff       a flat outline blown up like a foil balloon: star, heart, leaf, wing
    shell      a curved patch blown up into a thick petal
    ball       a sphere
    cushion    two sheets of cloth sewn together, filled with air and pressed in by the jar's foot
    fur        soft hair on any surface
    sparkle    the flat four-pointed star that twinkles
    tassel     a little silk tassel
Materials
    vinyl, jelly, lacquer, rubber, glitter, satin, plush, pearl, bubble, metal, gem

Units are the film's: 1 = 27.5 mm, the radius of a jar's lid. A piece is built round its own middle, facing the lens (-Y).
"""

import math
from math import cos, pi, sin

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import dip_style as d
from backdrop import Wire

F32 = np.float32


# ================================================================ meshes
def mesh(name, verts, faces, mat=None, normals=None, collection=None, uv=None):
    """An object from arrays. faces = one array of quads (n, 4) or triangles (n, 3), or a list of such arrays."""
    groups = [np.asarray(f) for f in (faces if isinstance(faces, (list, tuple)) else [faces]) if len(f)]
    loops = np.concatenate([g.ravel() for g in groups]).astype(np.int32)
    sizes = np.concatenate([np.full(len(g), g.shape[1]) for g in groups]).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", np.asarray(verts, F32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(sizes))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(sizes), bool))
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, F32)[loops].ravel())
    if mat:
        me.materials.append(mat)
    me.update(calc_edges=True)
    me.validate()
    if normals is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(normals, float).tolist())
        me.update()
    return d.new_object(name, me, collection) if collection else me


def attribute(o, name, values):
    """A number per point, for the materials to read."""
    me = getattr(o, "data", o)
    a = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
    a.data.foreach_set("value", np.asarray(values, F32).ravel())


def points(o):
    me = getattr(o, "data", o)
    v = np.empty(len(me.vertices) * 3, F32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3).astype(float)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def ease(x, a=0.0, b=1.0):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def curve(knots, n, closed=False, radius=None):
    """A smooth path through the knots (Catmull-Rom, evenly spaced). With radius, also the radius along it."""
    K = np.asarray(knots, float)
    R = None if radius is None else np.broadcast_to(np.asarray(radius, float), (len(K),)).astype(float)
    Q = K if R is None else np.concatenate([K, R[:, None]], 1)
    ext = np.concatenate([Q[-1:], Q, Q[:2]]) if closed else np.concatenate([2 * Q[:1] - Q[1:2], Q, 2 * Q[-1:] - Q[-2:-1]])
    spans, out = len(Q) if closed else len(Q) - 1, []
    t = np.linspace(0, 1, 64, endpoint=False)[:, None]
    for i in range(spans):
        a, b, c, e = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t**2 + (3 * b - a - 3 * c + e) * t**3))
    P = np.concatenate(out + [ext[1:2] if closed else ext[-2:-1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, :3], axis=0), axis=1))])
    want = np.linspace(0, s[-1], n, endpoint=not closed)
    P = np.stack([np.interp(want, s, P[:, k]) for k in range(P.shape[1])], 1)
    return P if R is None else (P[:, :3], P[:, 3])


def frames(P, closed=False):
    """Two directions across a path that turn as little as possible along it."""
    T = unit(np.gradient(P, axis=0) if not closed else np.roll(P, -1, 0) - np.roll(P, 1, 0))
    side = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < 0.9 else (1, 0, 0))
    A = np.empty_like(P)
    A[0] = side / np.linalg.norm(side)
    for i in range(1, len(P)):
        a = A[i - 1] - T[i] * (A[i - 1] @ T[i])
        A[i] = a / np.linalg.norm(a)
    if closed:                                              # share the leftover twist out along the loop
        end = A[-1] - T[0] * (A[-1] @ T[0])
        off = math.atan2(np.cross(A[0], end) @ T[0], A[0] @ end)
        q = -off * np.arange(len(P)) / len(P)
        A = A * np.cos(q)[:, None] + np.cross(T, A) * np.sin(q)[:, None]
    return A, np.cross(T, A), T


# ================================================================ shapes
def melt(k, *fields):
    """Forms melting into one: the smaller k, the tighter the crease between them."""
    f = np.stack(np.broadcast_arrays(*fields))
    low = f.min(0)
    return low - k * np.log(np.exp(-(f - low) / k).sum(0))


def lump(P, at, r):
    """Distance to a sphere, or to an egg when r is three numbers."""
    r = np.asarray(r, float)
    q = P - np.asarray(at, float)
    if r.ndim == 0:
        return np.linalg.norm(q, axis=-1) - r
    k0, k1 = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / r**2, axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def noodle(P, a, b, ra, rb):
    """Distance to a stretch between two balls of different size."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    q, ab = P - a, b - a
    t = np.clip(q @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(q - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * (t * t * (3 - 2 * t)))


def solid(name, field, lo, hi, mat, collection, step=0.03, snap=3):
    """The surface where field(P) = 0, negative inside. Every point sits exactly on it and carries its exact normal."""
    import openvdb

    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    axes = [lo[i] + step * np.arange(n[i]) for i in range(3)]
    G = np.empty(tuple(n), F32)
    Y, Z = np.meshgrid(axes[1], axes[2], indexing="ij")
    for i, x in enumerate(axes[0]):
        G[i] = field(np.stack([np.full_like(Y, x), Y, Z], -1))
    grid = openvdb.FloatGrid()
    grid.copyFromArray(G)
    V, Q = grid.convertToQuads(isovalue=0.0)
    V, Q = lo + V.astype(float) * step, Q[:, ::-1].astype(int)
    e = step * 0.05

    def slope(V):
        return np.stack([field(V + e * np.eye(3)[k]) - field(V - e * np.eye(3)[k]) for k in range(3)], -1) / (2 * e)

    for _ in range(snap):
        g = slope(V)
        move = field(V)[:, None] * g / np.maximum((g * g).sum(-1, keepdims=True), 1e-9)
        V = V - np.clip(move, -step, step)
    N = unit(slope(V))
    a, b, c = V[Q[:, 0]], V[Q[:, 1]], V[Q[:, 2]]
    if (np.cross(b - a, c - a) * N[Q[:, 0]]).sum() < 0:
        Q = Q[:, ::-1]
    return mesh(name, V, Q, mat, N, collection)


def tube(name, knots, radius, mat, collection, rows=260, ring=56, bulge=None, twist=0.0, flat=1.0, closed=False):
    """A fat noodle through the knots. radius = one number or one per knot; ends are round.
    bulge(s, a) scales the radius at s (0 to 1 along it) and angle a; flat < 1 presses it into a ribbon; twist in turns."""
    P, R = curve(knots, rows, closed, radius if hasattr(radius, "__len__") else [radius] * len(knots))
    A, B, T = frames(P, closed)
    s = np.arange(rows) / (rows if closed else rows - 1)
    length = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    ang = np.arange(ring) * 2 * pi / ring
    if not closed:                                          # round caps: the path is squeezed toward its ends so the rows follow the dome
        cap = np.minimum(R[[0, -1]], length * 0.45)
        t = np.linspace(0, 1, rows)
        near = lambda c, u: np.where(u < c, c * (1 - np.cos(np.clip(u / c, 0, 1) * pi / 2)), u)
        u = t * length
        u = near(cap[0], u)
        u = length - near(cap[1], length - u)
        at = np.interp(u, np.linspace(0, length, rows), np.arange(rows))
        pick = lambda M: np.stack([np.interp(at, np.arange(rows), M[:, k]) for k in range(M.shape[1])], 1)
        P, A, B, T, R = pick(P), unit(pick(A)), unit(pick(B)), unit(pick(T)), np.interp(at, np.arange(rows), R)
        s = u / length
        R = R * np.sqrt(np.clip(1 - np.clip(1 - u / cap[0], 0, 1) ** 2, 0, 1)) * np.sqrt(np.clip(1 - np.clip(1 - (length - u) / cap[1], 0, 1) ** 2, 0, 1))
    S, Q = np.meshgrid(s, ang, indexing="ij")
    k = R[:, None] * (bulge(S, Q) if bulge else 1.0)
    turn = Q + twist * 2 * pi * S
    X = P[:, None] + (k * np.cos(turn))[..., None] * A[:, None] + (k * flat * np.sin(turn))[..., None] * B[:, None]
    i, j = np.meshgrid(np.arange(rows if closed else rows - 1), np.arange(ring), indexing="ij")
    a, b = (i + 1) % rows, (j + 1) % ring
    quads = np.stack([i * ring + j, i * ring + b, a * ring + b, a * ring + j], -1).reshape(-1, 4)
    V = X.reshape(-1, 3)
    faces = [quads]
    if not closed:                                          # the two poles collapse to one point each
        V = np.concatenate([V, P[:1], P[-1:]])
        first = np.stack([np.full(ring, len(V) - 2), (np.arange(ring) + 1) % ring, np.arange(ring)], -1)
        last = (rows - 1) * ring
        faces.append(first)
        faces.append(np.stack([np.full(ring, len(V) - 1), last + np.arange(ring), last + (np.arange(ring) + 1) % ring], -1))
    o = mesh(name, V, faces, mat, None, collection)
    attribute(o, "along", np.concatenate([np.repeat(s, ring), [0.0, 1.0][: len(V) - rows * ring]]))
    weld(o, 1e-5)
    return o


def weld(o, dist=1e-5):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    o.data.update()
    return o


def globe(rings=96, segments=128):
    """Points of a unit sphere with its faces, poles along Z."""
    th, ph = np.linspace(0, pi, rings), np.arange(segments) * 2 * pi / segments
    T, H = np.meshgrid(th[1:-1], ph, indexing="ij")
    V = np.concatenate([np.stack([np.sin(T) * np.cos(H), np.sin(T) * np.sin(H), np.cos(T)], -1).reshape(-1, 3), [(0, 0, 1), (0, 0, -1)]])
    m = rings - 2
    i, j = np.meshgrid(np.arange(m - 1), np.arange(segments), indexing="ij")
    k = (j + 1) % segments
    quads = np.stack([i * segments + j, (i + 1) * segments + j, (i + 1) * segments + k, i * segments + k], -1).reshape(-1, 4)
    j = np.arange(segments)
    k = (j + 1) % segments
    top = np.stack([np.full(segments, m * segments), j, k], -1)
    low = np.stack([np.full(segments, m * segments + 1), (m - 1) * segments + k, (m - 1) * segments + j], -1)
    return V, [quads, top, low]


def ball(name, mat, collection, radius=1.0, at=(0, 0, 0), stretch=(1, 1, 1), rings=64, segments=96):
    V, F = globe(rings, segments)
    k = np.asarray(stretch, float)
    o = mesh(name, V * k * radius, F, mat, unit(V / k), collection)
    o.location = at
    return o


def shell(name, patch, thick, mat, collection, rings=72, segments=112, plump=0.75):
    """A thick petal: patch(u, v) is its middle surface on the unit disc (u across, v along), blown up to `thick` in the middle.
    plump: 1 is a lens, 0.5 a fat pillow with a round rim."""
    V, F = globe(rings, segments)
    u, v, up = V[:, 0], V[:, 1], V[:, 2]
    e = 1e-3
    mid = lambda a, b: np.stack(np.broadcast_arrays(*patch(a, b)), -1)
    k = 1 - 2e-3
    P = mid(u * k, v * k)
    n = unit(np.cross(mid(u * k + e, v * k) - mid(u * k - e, v * k), mid(u * k, v * k + e) - mid(u * k, v * k - e)))
    T = thick(u, v) if callable(thick) else thick
    P = P + n * (np.sign(up) * np.abs(up) ** plump * T / 2)[:, None]
    o = mesh(name, P, F, mat, None, collection)
    attribute(o, "along", v * 0.5 + 0.5)
    attribute(o, "across", np.abs(u))
    return o


def outline(knots, n=400):
    """A smooth closed outline through 2D knots."""
    return curve(np.c_[np.asarray(knots, float), np.zeros(len(knots))], n, closed=True)[:, :2]


def puff(name, line, height, mat, collection, step=0.02, pinch=0.0, folds=40, plump=0.5, seam=0.0, seam_mat=None):
    """A flat closed outline (x, z) blown up like a foil balloon and seen from the front.

    height is its thickness in the middle. pinch draws in little gathers along the welded edge, `folds` of them;
    seam adds the weld itself, a thin cord of that radius.
    """
    L = np.asarray(line, float)
    A, B = L, np.roll(L, -1, 0)
    lo, hi = L.min(0) - 6 * step, L.max(0) + 6 * step
    x, z = np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step)
    X, Z = np.meshgrid(x, z, indexing="ij")
    best, inside, where = np.full(X.shape, 1e9), np.zeros(X.shape, bool), np.zeros(X.shape)
    length = np.linalg.norm(B - A, axis=1)
    run = np.concatenate([[0], np.cumsum(length)[:-1]])
    for (ax, az), (bx, bz), s, ln in zip(A, B, run, length):
        ex, ez = bx - ax, bz - az
        t = np.clip(((X - ax) * ex + (Z - az) * ez) / max(ln * ln, 1e-12), 0, 1)
        q = (X - ax - t * ex) ** 2 + (Z - az - t * ez) ** 2
        near = q < best
        best = np.where(near, q, best)
        where = np.where(near, s + t * ln, where)
        if az != bz:
            inside ^= ((az > Z) != (bz > Z)) & (X < ex * (Z - az) / ez + ax)
    dist = np.sqrt(best) * np.where(inside, 1, -1)
    # the air pressure: a soap film over the outline
    u = np.where(inside, np.maximum(dist, 0), 0.0)
    h2 = step * step
    odd = (np.add.outer(np.arange(len(x)), np.arange(len(z))) % 2).astype(bool)
    w = 2 / (1 + sin(pi / max(X.shape)))
    for _ in range(int(2.2 * max(X.shape))):
        for half in (odd, ~odd):
            s = np.zeros_like(u)
            s[1:-1, 1:-1] = (u[2:, 1:-1] + u[:-2, 1:-1] + u[1:-1, 2:] + u[1:-1, :-2] + h2) / 4
            u = np.where(inside & half, u + w * (s - u), u)
    top = u.max()
    steep = np.percentile(u[(dist > 0) & (dist < 2 * step)] / np.maximum(dist[(dist > 0) & (dist < 2 * step)], 1e-6), 50)
    # near the outline the film follows the staircase of the grid; there the exact distance takes over, times a smoothed slope
    sure = dist > 2 * step
    a, b = np.where(sure, u / np.maximum(dist, step), 0), sure.astype(float)
    for _ in range(10):
        for ax in (0, 1):
            a, b = ((np.roll(q, 1, ax) + 2 * q + np.roll(q, -1, ax)) / 4 for q in (a, b))
    rim = 1 - ease(dist, 2 * step, 7 * step)
    u = (dist * (a + 1e-4 * steep) / (b + 1e-4) * rim + u * (1 - rim)) / top      # keeps falling outside, so the rim comes out round
    if pinch:                                               # sharp little creases between round gathers, no two alike
        q = where / length.sum() * 2 * pi
        slip = 0.9 * np.sin(3 * q + 1.0) + 0.5 * np.sin(7 * q + 2.0)
        reach = (0.30 + 0.12 * np.sin(5 * q + 0.7) + 0.08 * np.sin(11 * q)) * height
        crease = 1 - np.abs(np.sin((q * folds + slip) / 2)) ** 0.7
        u = np.where(inside, u * (1 - pinch * crease * np.exp(-(np.maximum(dist, 0) / reach) ** 1.4)), u)
    from_grid = lambda a, b: _smooth(u, (a - lo[0]) / step, (b - lo[1]) / step)
    H = height / 2

    def field(P):
        q = from_grid(P[..., 0], P[..., 2])
        q = np.sign(q) * np.abs(q) ** (plump * 2)
        return ((P[..., 1] / H) ** 2 - q) * H * 0.5

    o = solid(name, field, (lo[0], -H * 1.2, lo[1]), (hi[0], H * 1.2, hi[1]), mat, collection, step=step * 1.5)
    if seam:
        rim = tube(f"{name} seam", np.c_[L[:, 0], np.zeros(len(L)), L[:, 1]][:: max(1, len(L) // 160)], seam, seam_mat or mat, collection, rows=600, ring=12, closed=True)
        rim.parent = o
    return o


def _smooth(G, i, j):
    """Read a height map between its points through a cubic spline: its slope has no steps, so highlights stay clean."""
    i, j = np.clip(i, 1, G.shape[0] - 2.001), np.clip(j, 1, G.shape[1] - 2.001)
    a, b = i.astype(int), j.astype(int)
    w = lambda t: ((1 - t) ** 3 / 6, (3 * t**3 - 6 * t**2 + 4) / 6, (-3 * t**3 + 3 * t**2 + 3 * t + 1) / 6, t**3 / 6)
    U, V = w(i - a), w(j - b)
    return sum(U[k] * V[l] * G[a + k - 1, b + l - 1] for k in range(4) for l in range(4))


def heart(size=1.0, n=300):
    t = np.linspace(0, 2 * pi, n, endpoint=False)
    p = np.stack([16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)], 1)
    p[:, 1] -= (p[:, 1].max() + p[:, 1].min()) / 2
    return p / 17 * size


def star(size=1.0, points_=5, waist=0.56, n=400, soft=0.35):
    """A fat star with rounded tips."""
    t = np.linspace(0, 2 * pi, n, endpoint=False)
    k = 0.5 + 0.5 * np.cos(points_ * t)
    r = waist + (1 - waist) * k ** (1 + soft)
    return np.stack([r * np.sin(t), r * np.cos(t)], 1) * size


def sparkle(name, mat, collection, size=1.0, slim=0.74, sides=0.17):
    """The flat four-pointed glint, a little taller than wide, with curved-in sides."""
    q = np.linspace(0, pi / 2, 24, endpoint=False)
    pts = []
    for k in range(4):
        a = q + k * pi / 2
        x, z = np.cos(q), np.sin(q)
        r = sides / (np.abs(x * z) ** 0.62 + sides)
        pts += [(r_ * cos(b) * slim, r_ * sin(b)) for r_, b in zip(r, a)]
    P = np.array(pts) * size
    V = np.concatenate([np.c_[P[:, 0], np.zeros(len(P)), P[:, 1]], [(0, 0, 0)]])
    n = len(P)
    return mesh(name, V, np.stack([np.arange(n), (np.arange(n) + 1) % n, np.full(n, n)], -1), mat, None, collection)


def cut_stone(name, mat, collection, wide=1.0, high=1.25, deep=0.55, sides=8):
    """A faceted oval stone seen from its flat face. Every facet is flat, so it flashes when it turns."""
    a = np.arange(sides) * 2 * pi / sides
    b = a + pi / sides
    ring_ = lambda q, r, y: np.c_[r * wide / 2 * np.sin(q), np.full(sides, y), r * high / 2 * np.cos(q)]
    P = np.concatenate([ring_(a, 0.56, -deep * 0.46), ring_(b, 0.82, -deep * 0.30), ring_(a, 1.0, 0.0), ring_(b, 0.70, deep * 0.32), [(0, deep * 0.54, 0)]])
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in P]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.012 * wide, segments=2, affect="EDGES", profile=0.6)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    rng = np.random.default_rng(3)
    me.attributes.new("tone", "FLOAT", "FACE").data.foreach_set("value", np.array([rng.uniform(0.55, 1.0) if p.area > 0.004 * wide * high else 1.0 for p in me.polygons], F32))
    me.materials.append(mat)
    return d.new_object(name, me, collection)


# ================================================================ cloth and hair
def cushion(name, line, mat, collection, pressure=6.0, gather=0.10, foot=None, dent=0.16, frames_=55, stiff=12.0, detail=0.055, puckers=0.0, cord=0.022, cord_mat=None, seed=1):
    """A cushion lying flat (x, y): two sheets cut to the outline, sewn along the edge, filled with air.

    gather shrinks the seam, which puckers the cloth along it as on a real pillow. foot = radius of a jar whose foot
    presses `dent` deep into the middle. Returns the cushion; its top in the middle is at z = 0, where the jar stands.
    """
    from mathutils.geometry import delaunay_2d_cdt

    rng = np.random.default_rng(seed)
    L = np.asarray(line, float)
    n = len(L)
    lo, hi = L.min(0), L.max(0)
    gx, gy = np.arange(lo[0], hi[0], detail), np.arange(lo[1], hi[1], detail * 0.866)
    X, Y = np.meshgrid(gx, gy)
    X[1::2] += detail / 2
    grid = np.stack([X.ravel(), Y.ravel()], 1) + rng.normal(0, detail * 0.08, (X.size, 2))
    inside, near = np.zeros(len(grid), bool), np.full(len(grid), 1e9)
    for (ax, ay), (bx, by) in zip(L, np.roll(L, -1, 0)):
        t = np.clip(((grid[:, 0] - ax) * (bx - ax) + (grid[:, 1] - ay) * (by - ay)) / max((bx - ax) ** 2 + (by - ay) ** 2, 1e-12), 0, 1)
        near = np.minimum(near, np.hypot(grid[:, 0] - ax - t * (bx - ax), grid[:, 1] - ay - t * (by - ay)))
        if ay != by:
            inside ^= ((ay > grid[:, 1]) != (by > grid[:, 1])) & (grid[:, 0] < (bx - ax) * (grid[:, 1] - ay) / (by - ay) + ax)
    pts = np.concatenate([L, grid[inside & (near > detail * 0.55)]])
    out, _, tris, src, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], [(i, (i + 1) % n) for i in range(n)], [], 1, 1e-6)
    P = np.array([v[:] for v in out])
    rim = np.array([any(k < n for k in q) for q in src])
    m = len(P)
    twin = np.where(rim, np.arange(m), m + np.cumsum(~rim) - 1)      # both sheets share the points of the seam
    V = np.concatenate([np.c_[P, np.where(rim, 0, 0.012)], np.c_[P[~rim], np.full((~rim).sum(), -0.012)]])
    T = np.array(tris)
    F = np.concatenate([T, twin[T][:, ::-1]])
    o = mesh(name, V, F, mat, None, collection)
    o.vertex_groups.new(name="seam").add([int(i) for i in np.flatnonzero(rim)], 1.0, "REPLACE")
    sc = bpy.context.scene
    span = sc.frame_start, sc.frame_end, sc.frame_current
    sc.frame_start, sc.frame_end = 1, frames_
    sc.gravity, was = (0, 0, 0), tuple(sc.gravity)
    c = o.modifiers.new("cloth", "CLOTH")
    q = c.settings
    q.quality, q.mass, q.air_damping = 8, 0.25, 3.0
    q.tension_stiffness = q.compression_stiffness = stiff
    q.shear_stiffness, q.bending_stiffness = stiff * 0.5, 0.25
    q.tension_damping = q.compression_damping = 12
    q.use_pressure, q.uniform_pressure_force = True, pressure
    q.vertex_group_shrink = "seam"
    q.shrink_min, q.shrink_max = -puckers, gather
    c.collision_settings.use_self_collision = False
    c.collision_settings.distance_min = 0.004
    c.point_cache.frame_start, c.point_cache.frame_end = 1, frames_
    press = None
    if foot:                                                # a round-edged foot comes down from above and stays
        me = d.lathe("foot", d.rounded([(0, 0.0), (foot, 0.0, 0.10), (foot, 1.6)]), mat, seg=96)
        press = d.new_object("foot", me, sc.collection)
        press.modifiers.new("hit", "COLLISION")
        press.collision.thickness_outer = 0.006
        for f, z in ((1, 1.5), (int(frames_ * 0.40), 1.5), (int(frames_ * 0.78), 0.0), (frames_, 0.0)):
            press.location.z = z
            press.keyframe_insert("location", index=2, frame=f)
        # how high the cushion stands without the jar is not known yet, so the foot stops `dent` below that height
        for f in range(1, int(frames_ * 0.40) + 1):
            sc.frame_set(f)
        high = points(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
        rest = high[np.hypot(high[:, 0], high[:, 1]) < 0.4][:, 2].max()
        fc = d.fcurve_of(press, "location", 2)
        for k in fc.keyframe_points:
            k.co.y += rest - dent if k.co.x > frames_ * 0.5 else rest
        fc.update()
        c.point_cache.frame_end = frames_
    for f in range(1, frames_ + 1):
        sc.frame_set(f)
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    floor = press.location.z if press else points(done)[:, 2].max()
    if press:
        bpy.data.objects.remove(press)
    o.modifiers.clear()
    old, o.data = o.data, done
    bpy.data.meshes.remove(old)
    done.name = name
    seam = points(done)[np.flatnonzero(rim)[np.argsort([min(k for k in src[i] if k < n) for i in np.flatnonzero(rim)])]] - (0, 0, floor)
    done.transform(__import__("mathutils").Matrix.Translation((0, 0, -floor)))
    s = o.modifiers.new("smooth", "SUBSURF")
    s.levels = s.render_levels = 2
    fine = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = fine
    bpy.data.meshes.remove(done)
    fine.name = name
    fine.polygons.foreach_set("use_smooth", np.ones(len(fine.polygons), bool))
    sc.frame_start, sc.frame_end = span[:2]
    sc.gravity = was
    sc.frame_set(span[2])
    if cord:
        tube(f"{name} piping", seam[:: max(1, len(seam) // 140)], cord, cord_mat or mat, collection, rows=max(400, len(seam) * 2), ring=12, closed=True).parent = o
    o["seam"] = [float(v) for v in seam[:: max(1, len(seam) // 80)].ravel()]
    return o


def fur(name, on, mat, collection, count=60000, length=0.16, droop=0.10, curl=0.30, thick=0.0021, seed=0, parent=None, clump=0.45, keys=7):
    """Soft hair standing on a surface. length in units; droop pulls the tips down, clump gathers them into tufts."""
    rng = np.random.default_rng(seed)
    me = on.data
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    tri, co = tri.reshape(-1, 3), points(on)
    nv = np.empty(len(me.vertices) * 3, F32)
    me.vertices.foreach_get("normal", nv)
    nv = nv.reshape(-1, 3).astype(float)
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    pick = rng.choice(len(tri), count, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
    root = (co[tri[pick]] * w[..., None]).sum(1)
    up = unit((nv[tri[pick]] * w[..., None]).sum(1))
    lean = rng.normal(0, 1, (count, 3))
    # tufts: neighbours lean the same way
    cell = np.floor(root / 0.09).astype(int)
    key = (cell * (73856093, 19349663, 83492791)).sum(1) % 9973
    lean = lean * (1 - clump) + np.random.default_rng(seed + 1).normal(0, 1, (9973, 3))[key] * clump
    side = lean - up * (lean * up).sum(1, keepdims=True)
    ln = length * rng.uniform(0.62, 1.12, count)
    t = np.linspace(0, 1, keys)[None, :, None]
    P = root[:, None] + (up[:, None] * t + side[:, None] * curl * t**1.7 + np.array((0, 0, -1.0)) * droop * t**2) * ln[:, None, None]
    c_ = bpy.data.hair_curves.new(name)
    c_.add_curves([keys] * count)
    c_.attributes["position"].data.foreach_set("vector", P.astype(F32).ravel())
    r = c_.attributes.new("radius", "FLOAT", "POINT")
    r.data.foreach_set("value", (np.broadcast_to(np.linspace(1, 0.2, keys), (count, keys)) * thick * rng.uniform(0.7, 1.2, (count, 1))).astype(F32).ravel())
    shade = c_.attributes.new("shade", "FLOAT", "CURVE")
    shade.data.foreach_set("value", rng.random(count).astype(F32))
    c_.materials.append(mat)
    return d.new_object(name, c_, collection, parent or on)


def tassel(name, mat, collection, length=0.55, threads=130, seed=0, knot_mat=None):
    """A silk tassel hanging down from the origin."""
    rng = np.random.default_rng(seed)
    head = solid(f"{name} knot", lambda P: melt(0.02, lump(P, (0, 0, -0.045), 0.05), lump(P, (0, 0, -0.11), (0.052, 0.052, 0.05)), noodle(P, (0, 0, 0.05), (0, 0, -0.04), 0.012, 0.014)), (-0.09, -0.09, -0.19), (0.09, 0.09, 0.09), knot_mat or mat, collection, step=0.008)
    keys = 9
    a, r = rng.random(threads) * 2 * pi, 0.044 * np.sqrt(rng.random(threads))
    t = np.linspace(0, 1, keys)
    ln = length * rng.uniform(0.88, 1.04, threads)
    out = r[:, None] * (1 + 1.4 * t[None] ** 1.3) + 0.012 * np.sin(5 * t[None] + rng.random((threads, 1)) * 6)
    P = np.stack([out * np.cos(a)[:, None] + 0.02 * np.sin(3 * t + rng.random((threads, 1)) * 6), out * np.sin(a)[:, None] + 0.02 * np.cos(3 * t + rng.random((threads, 1)) * 6), -0.12 - ln[:, None] * t[None]], -1)
    c = bpy.data.hair_curves.new(name)
    c.add_curves([keys] * threads)
    c.attributes["position"].data.foreach_set("vector", P.astype(F32).ravel())
    c.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", np.full(threads * keys, 0.0052, F32))
    c.attributes.new("shade", "FLOAT", "CURVE").data.foreach_set("value", rng.random(threads).astype(F32))
    c.materials.append(mat)
    return d.new_object(name, c, collection, head)


# ================================================================ materials
def _node(m):
    w = Wire(m.node_tree)
    return w, m.node_tree.nodes["Principled BSDF"].inputs


def rgb(c):
    return (*d.linear(c), 1)


def _shift(m, edge, blend=0.35, face=None):
    """A second colour where the surface turns away from the lens."""
    w, q = _node(m)
    lw = w.new("LayerWeight")
    lw.inputs["Blend"].default_value = blend
    face = face if face is not None else tuple(q["Base Color"].default_value)
    w.put(w.mix(lw.outputs["Facing"], face, rgb(edge)), q["Base Color"])
    return m


def fade(m, start, end, lo=0.0, hi=1.0, by="along"):
    """Let the colour run from `start` to `end` along a shape, by one of its point attributes: shell() and tube() write "along"."""
    w, q = _node(m)
    at = w.new("Attribute")
    at.attribute_name = by
    w.put(w.mix(w.smooth(at.outputs["Fac"], lo, hi), rgb(start), rgb(end)), q["Base Color"])
    return m


def _through(m, tint, much=0.6):
    """Let part of the lamps' light pass straight through, so the form glows and its shadow is coloured, not black."""
    nt = m.node_tree
    w = Wire(nt)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    body = out.links[0].from_socket
    path, clear, mix = w.new("LightPath"), w.new("BsdfTransparent"), w.new("MixShader")
    clear.inputs["Color"].default_value = rgb(tint)
    w.put(w.math("MULTIPLY", path.outputs["Is Shadow Ray"], much), mix.inputs[0])
    for a, b in ((body, mix.inputs[1]), (clear.outputs[0], mix.inputs[2]), (mix.outputs[0], out)):
        nt.links.new(a, b)
    return m


def vinyl(name, color, edge=None, rough=0.16, glow=0.30):
    """Glossy inflatable vinyl: full colour, a clear coat with crisp windows in it, a little light inside."""
    m = d.material(name, d.linear(color), rough=rough + 0.12, ior=1.5, Subsurface_Weight=glow, Subsurface_Scale=0.16, Coat_Weight=1.0, Coat_Roughness=0.025, Coat_IOR=1.55)
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.55)
    return _shift(m, edge, 0.30) if edge else m


def jelly(name, color, deep=None, rough=0.30, clear=0.55, density=0.10, tint=None):
    """Translucent jelly: milky, light runs through it, thin parts glow; a clear, wet-looking skin on top.

    clear: 0.4 is a gummy sweet, 0.9 nearly glass. density makes thick parts richer; `deep` is the colour they go to.
    """
    m = d.material(name, d.linear(color), rough=rough, ior=1.36, Transmission_Weight=clear, Subsurface_Weight=1.0, Subsurface_Scale=0.45, Coat_Weight=1.0, Coat_Roughness=0.02, Coat_IOR=1.5)
    nt = m.node_tree
    nt.nodes["Principled BSDF"].inputs["Subsurface Radius"].default_value = (1.0, 0.7, 0.65)
    if density:
        v = nt.nodes.new("ShaderNodeVolumeAbsorption")
        v.inputs["Color"].default_value, v.inputs["Density"].default_value = rgb(deep or color), density
        nt.links.new(v.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Volume"])
    return _through(m, tint or color, 0.75)


def lacquer(name, color, edge=None):
    """Liquid lacquer set hard: opaque, deep and mirror-smooth."""
    m = d.material(name, d.linear(color), rough=0.10, ior=1.55, Subsurface_Weight=0.10, Subsurface_Scale=0.05, Coat_Weight=1.0, Coat_Roughness=0.012, Coat_IOR=1.6)
    return _shift(m, edge, 0.30) if edge else m


def rubber(name, color, edge=None):
    """Soft matte rubber, like a new balloon or an eraser: broad, quiet highlights."""
    m = d.material(name, d.linear(color), rough=0.46, ior=1.45, Subsurface_Weight=0.45, Subsurface_Scale=0.14, Sheen_Weight=0.18, Sheen_Roughness=0.4)
    m.node_tree.nodes["Principled BSDF"].inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.6)
    return _shift(m, edge, 0.35) if edge else m


def glitter(name, color, flake=None, size=0.014, share=0.5, edge=None, fade_from=None):
    """Fine glitter under a clear coat. Every flake has its own tilt: most only shimmer, a few flash as the thing turns.

    fade_from = (low, high): heights between which the glitter thins out to the bare glossy colour below.
    """
    m = d.material(name, d.linear(color), rough=0.32, ior=1.5, Subsurface_Weight=0.35, Subsurface_Scale=0.08, Coat_Weight=1.0, Coat_Roughness=0.03)
    nt = m.node_tree
    w, q = _node(m)
    co, cell, geo = w.new("TexCoord"), w.new("TexVoronoi"), w.new("NewGeometry")
    cell.inputs["Scale"].default_value = 1 / size
    nt.links.new(co.outputs["Object"], cell.inputs["Vector"])
    off, scaled, add, norm = (w.new("VectorMath") for _ in range(4))
    off.operation, scaled.operation, add.operation, norm.operation = "SUBTRACT", "SCALE", "ADD", "NORMALIZE"
    off.inputs[1].default_value, scaled.inputs["Scale"].default_value = (0.5, 0.5, 0.5), 0.9
    for a, b in ((cell.outputs["Color"], off.inputs[0]), (off.outputs[0], scaled.inputs[0]), (scaled.outputs[0], add.inputs[0]), (geo.outputs["Normal"], add.inputs[1]), (add.outputs[0], norm.inputs[0])):
        nt.links.new(a, b)
    white = w.new("TexWhiteNoise", noise_dimensions="3D")
    nt.links.new(cell.outputs["Position"], white.inputs["Vector"])
    much = share
    if fade_from:
        z = w.new("SeparateXYZ")
        nt.links.new(co.outputs["Object"], z.inputs[0])
        much = w.math("MULTIPLY", share, w.smooth(z.outputs[2], *fade_from))
    on = w.math("MULTIPLY", w.math("LESS_THAN", white.outputs["Value"], much), w.math("LESS_THAN", cell.outputs["Distance"], 0.5))
    pale = flake or [min(255, c + 60) for c in color]
    flakes = nt.nodes.new("ShaderNodeBsdfPrincipled")
    f = flakes.inputs
    f["Metallic"].default_value, f["Roughness"].default_value, f["Base Color"].default_value = 0.7, 0.30, rgb(pale)
    f["Coat Weight"].default_value, f["Coat Roughness"].default_value = 1.0, 0.03
    # a flake that happens to face the lens flashes
    side = w.new("VectorMath")
    side.operation = "DOT_PRODUCT"
    nt.links.new(norm.outputs[0], side.inputs[0])
    nt.links.new(geo.outputs["Incoming"], side.inputs[1])
    w.put(rgb(pale), f["Emission Color"])
    w.put(w.math("ADD", 0.16, w.math("MULTIPLY", w.smooth(side.outputs["Value"], 0.965, 0.998), 2.6)), f["Emission Strength"])
    nt.links.new(norm.outputs[0], f["Normal"])
    nt.links.new(geo.outputs["Normal"], f["Coat Normal"])
    m.cycles.emission_sampling = "NONE"
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    body, mix = out.links[0].from_socket, w.new("MixShader")
    w.put(on, mix.inputs[0])
    for a, b in ((body, mix.inputs[1]), (flakes.outputs[0], mix.inputs[2]), (mix.outputs[0], out)):
        nt.links.new(a, b)
    return _shift(m, edge, 0.35) if edge else m


def satin(name, color, shine=None, gloss=0.36):
    """Silky satin: a rich colour that turns pale and silvery wherever a fold catches the window."""
    m = d.material(name, d.linear(color), rough=gloss, ior=1.7, metal=0.55, Sheen_Weight=0.5, Sheen_Roughness=0.35, Specular_IOR_Level=0.8, Coat_Weight=0.25, Coat_Roughness=0.30)
    q = m.node_tree.nodes["Principled BSDF"].inputs
    pale = rgb(shine or [min(255, c + 80) for c in color])
    q["Sheen Tint"].default_value = q["Specular Tint"].default_value = q["Coat Tint"].default_value = pale
    return m


def plush(name, color, tip=None):
    """The hair of a soft toy or a powder puff: light runs through it, a little deeper at the root, pale at the tip, every hair its own."""
    m = d.material(name, d.linear(color), rough=0.65, ior=1.45, Sheen_Weight=0.4, Sheen_Roughness=0.5, Specular_IOR_Level=0.15)
    nt = m.node_tree
    w, q = _node(m)
    info, own = w.new("HairInfo"), w.new("Attribute")
    own.attribute_name = "shade"
    tone = w.mix(w.math("POWER", info.outputs["Intercept"], 0.6), rgb(color), rgb(tip or [min(255, c + 34) for c in color]))
    h = w.new("HueSaturation")
    w.put(tone, h.inputs["Color"])
    w.put(w.math("ADD", 0.92, w.math("MULTIPLY", own.outputs["Fac"], 0.16)), h.inputs["Value"])
    w.put(h.outputs[0], q["Base Color"])
    # deep between hairs that point at the lens no lamp gets in and it goes grey, so the hair gives back a little light itself
    w.put(h.outputs[0], q["Emission Color"])
    q["Emission Strength"].default_value = 0.22
    far, mix, out = w.new("BsdfTranslucent"), w.new("MixShader"), next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    body = out.links[0].from_socket
    w.put(h.outputs[0], far.inputs["Color"])
    mix.inputs[0].default_value = 0.5
    for a, b in ((body, mix.inputs[1]), (far.outputs[0], mix.inputs[2]), (mix.outputs[0], out)):
        nt.links.new(a, b)
    return m


def pearl(name, color=(248, 236, 226), film=420, edge=None):
    """Mother-of-pearl: soft and milky, with a rainbow that only shows where it catches light."""
    m = d.material(name, d.linear(color), rough=0.26, ior=1.6, Subsurface_Weight=0.35, Subsurface_Scale=0.10, Coat_Weight=0.9, Coat_Roughness=0.05, Coat_IOR=1.5)
    q = m.node_tree.nodes["Principled BSDF"].inputs
    q["Thin Film Thickness"].default_value, q["Thin Film IOR"].default_value = film, 1.42
    return _shift(m, edge, 0.35) if edge else m


def bubble(name, tint=(255, 255, 255), film=(260, 620), strength=1.0):
    """An iridescent glass bubble: a thin wall you look straight through, with rainbow reflections."""
    m = d.material(name, d.linear(tint), rough=0.0, ior=1.45, Transmission_Weight=1.0)
    m.surface_render_method = "DITHERED"
    w, q = _node(m)
    q["Thin Wall"].default_value = True
    co, n = w.new("TexCoord"), w.new("TexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = 1.3, 1.0, 1.2
    m.node_tree.links.new(co.outputs["Object"], n.inputs["Vector"])
    w.put(w.smooth(n.outputs[0], 0.25, 0.75, *film), q["Thin Film Thickness"])
    q["Thin Film IOR"].default_value = 1.60
    return preview_look(_through(m, (250, 250, 255), 0.96))


def soap(name, film=(260, 620)):
    """A soap bubble for a powder cloud: the view goes straight through, so grains behind it keep their colour, and only the
    rainbow reflections lie on top, stronger toward the edge."""
    m = d.material(name, (1, 1, 1), rough=0.0, ior=1.45, metal=1.0)
    m.surface_render_method = "DITHERED"
    nt = m.node_tree
    w, q = _node(m)
    co, n, edge, clear, mix = w.new("TexCoord"), w.new("TexNoise"), w.new("LayerWeight"), w.new("BsdfTransparent"), w.new("MixShader")
    n.inputs["Scale"].default_value, n.inputs["Distortion"].default_value, edge.inputs["Blend"].default_value = 1.3, 1.2, 0.5
    nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    w.put(w.smooth(n.outputs[0], 0.25, 0.75, *film), q["Thin Film Thickness"])
    q["Thin Film IOR"].default_value = 1.60
    out = next(k for k in nt.nodes if k.type == "OUTPUT_MATERIAL").inputs["Surface"]
    body = out.links[0].from_socket
    w.put(w.math("ADD", 0.04, w.math("MULTIPLY", w.math("POWER", edge.outputs["Facing"], 3.2), 0.80)), mix.inputs[0])      # not Fresnel: from inside, that turns the back wall into a mirror
    for a, b in ((clear.outputs[0], mix.inputs[1]), (body, mix.inputs[2]), (mix.outputs[0], out)):
        nt.links.new(a, b)
    return preview_look(m)


def preview_look(m):
    """Blender's Material Preview draws a clear film as a black ball. That view gets a simpler bubble of its own; renders never see it."""
    nt = m.node_tree
    w = Wire(nt)
    for out in [k for k in nt.nodes if k.type == "OUTPUT_MATERIAL"]:
        out.target = "CYCLES"
    edge, clear, shine, mix, show = w.new("LayerWeight"), w.new("BsdfTransparent"), w.new("BsdfAnisotropic"), w.new("MixShader"), w.new("OutputMaterial")
    show.target, edge.inputs["Blend"].default_value, shine.inputs["Roughness"].default_value = "EEVEE", 0.5, 0.05
    w.put(w.math("ADD", 0.05, w.math("MULTIPLY", w.math("POWER", edge.outputs["Facing"], 3.0), 0.85)), mix.inputs[0])
    for a, b in ((clear.outputs[0], mix.inputs[1]), (shine.outputs[0], mix.inputs[2]), (mix.outputs[0], show.inputs[0])):
        nt.links.new(a, b)
    return m


def metal(name, color, rough=0.16):
    """A polished metal bead."""
    return d.material(name, d.linear(color), rough=rough, metal=1.0, Coat_Weight=0.4, Coat_Roughness=0.03)


def gem(name, color, film=480):
    """A cut stone: clear candy colour, every facet its own shade, and the ones that happen to face the lens flash."""
    m = d.material(name, d.linear(color), rough=0.05, ior=1.9, metal=0.10, Transmission_Weight=0.35, Coat_Weight=1.0, Coat_Roughness=0.0, Coat_IOR=1.7)
    q = m.node_tree.nodes["Principled BSDF"].inputs
    q["Thin Film Thickness"].default_value, q["Thin Film IOR"].default_value = film, 1.7
    w = Wire(m.node_tree)
    own, geo, side = w.new("Attribute"), w.new("NewGeometry"), w.new("VectorMath")
    own.attribute_name = "tone"
    # broken reflections inside the stone: a pattern read along the bent line of sight, so it jumps from facet to facet and moves as the stone turns
    link, co, bent, deep, cell, white = m.node_tree.links.new, w.new("TexCoord"), w.new("VectorMath"), w.new("VectorMath"), w.new("TexVoronoi"), w.new("TexWhiteNoise", noise_dimensions="3D")
    bent.operation, bent.inputs["Scale"].default_value, deep.operation = "REFRACT", 0.53, "MULTIPLY_ADD"
    link(geo.outputs["Incoming"], bent.inputs[0]), link(geo.outputs["Normal"], bent.inputs[1])
    link(bent.outputs[0], deep.inputs[0]), link(co.outputs["Object"], deep.inputs[2])
    deep.inputs[1].default_value, cell.inputs["Scale"].default_value = (1.3, 1.3, 1.3), 3.4
    link(deep.outputs[0], cell.inputs["Vector"]), link(cell.outputs["Position"], white.inputs["Vector"])
    fire = w.math("ADD", w.math("MULTIPLY", own.outputs["Fac"], 0.45), w.math("MULTIPLY", white.outputs["Value"], 0.55))
    rich = [max(0.0, c - (max(color) - c) * 0.40) * 0.86 for c in color]      # darker and more saturated, never grey
    shade = w.mix(fire, rgb(rich), rgb([c + (255 - c) * 0.58 for c in color]))
    w.put(shade, q["Base Color"])
    side.operation = "DOT_PRODUCT"
    m.node_tree.links.new(geo.outputs["Normal"], side.inputs[0])
    m.node_tree.links.new(geo.outputs["Incoming"], side.inputs[1])
    w.put(shade, q["Emission Color"])
    w.put(w.math("ADD", 0.08, w.math("MULTIPLY", w.smooth(side.outputs["Value"], 0.93, 0.99), 0.40)), q["Emission Strength"])
    m.cycles.emission_sampling = "NONE"
    return _through(m, color, 0.7)


def glint(name="Sparkle", color=(255, 252, 246), strength=2.2):
    """The flat sparkle: pure light, seen by the lens only."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Color"].default_value, em.inputs["Strength"].default_value = rgb(color), strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = rgb(color)
    return m
