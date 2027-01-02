"""What the two nail assets share: the scan's scale, trimming it, and drawing the scan's own nail back under ours.

The hand is a real one: "Female Hand" by yanix, CC BY 4.0. Credit it wherever the film is published.
Its scan is posed and fitted with nails by scripts/zen_builder_gel/hand.py, which this folder only reads.
"""

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree

K = 20 / 27.5                                               # the scan's unit is 2 cm


def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    c.use_fake_user = True
    return c


def trim(me, keep):
    """Leave out the part of the hand no camera sees, so the file stays light."""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    away = np.flatnonzero(~keep(co.reshape(-1, 3)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in away], context="VERTS")
    for layer in list(bm.verts.layers.deform):
        bm.verts.layers.deform.remove(layer)
    bm.to_mesh(me)
    bm.free()
    me.update()


def tuck(me, nail, f):
    """The scan's own nail sticks out under ours like a second one. Draw it back to the fingertip, smooth the skin there and close the gap over it."""
    axes, mid = np.array(f.to_3x3().transposed()), np.array(f.translation)

    def local(points, key, n):
        v = np.empty(n * 3, np.float32)
        points.foreach_get(key, v)
        return v.reshape(-1, 3).astype(float)

    flesh, facing = (local(me.vertices, "co", len(me.vertices)) - mid) @ axes.T, local(me.vertices, "normal", len(me.vertices)) @ axes.T
    plate = (local(nail.vertices, "co", len(nail.vertices)) - mid) @ axes.T
    below = plate[len(plate) // 2:]                         # its underside
    W, start, end = np.abs(plate[:, 0]).max(), plate[:, 1].min(), plate[:, 1].max()
    tree = KDTree(len(below))
    for i, (x, y, _) in enumerate(below):
        tree.insert((x, y, 0), i)
    tree.balance()
    near = np.flatnonzero((np.abs(flesh[:, 0]) < 1.5 * W) & (flesh[:, 1] > start) & (flesh[:, 1] < end + 0.1) & (flesh[:, 2] > -0.9))
    q, up = flesh[near], facing[near, 2]
    step = lambda a, b, v: (lambda k: k * k * (3 - 2 * k))(np.clip((v - a) / (b - a), 0, 1))

    def under():
        """How deep each point lies under the plate, and how far it is outside the plate's outline."""
        hit = [tree.find((x, y, 0)) for x, y, _ in q]
        return np.array([below[k, 2] for _, k, _ in hit]) - q[:, 2], np.array([g for _, _, g in hit])

    # where the fingertip itself ends, across its width
    deep, off = under()
    mids, front = np.linspace(-0.8, 0.8, 9) * W, []
    for m in mids:
        k = (np.abs(q[:, 0] - m) < 0.12 * W) & (deep > 0.19) & (deep < 0.26)
        front.append(q[k, 1].max() if k.any() else np.nan)
    good = ~np.isnan(front)
    curve = np.polynomial.Polynomial.fit(mids[good], np.array(front)[good], 2)
    past = np.maximum(q[:, 1] - np.minimum(curve(np.clip(q[:, 0], -W, W)), curve(0) + 0.02), 0)
    q[:, 1] -= (1 - step(0.13, 0.24, deep)) * (past - 0.03 * (1 - np.exp(-past / 0.03)))
    # let the skin relax there, so nothing of the old nail's edge is left
    where = -np.ones(len(flesh), int)
    where[near] = np.arange(len(near))
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = where[e.reshape(-1, 2)]
    e = e[(e >= 0).all(1)]
    e = np.concatenate([e, e[:, ::-1]])
    many = np.maximum(np.bincount(e[:, 0], minlength=len(q)), 1)[:, None]
    soft = (step(0.32, 0.50, (q[:, 1] - start) / (end - start)) * (1 - step(0.24, 0.38, deep)) * (1 - step(1.05, 1.45, np.abs(q[:, 0]) / W)))[:, None]

    def relax(times):
        for _ in range(times):
            mean = np.stack([np.bincount(e[:, 0], q[e[:, 1], i], len(q)) for i in range(3)], 1) / many
            q[:] += soft * 0.6 * (mean - q)

    relax(120)
    # up against the plate, never through it
    for again in range(3):
        deep, off = under()
        q[:, 2] += step(0.36, 0.52, (q[:, 1] - start) / (end - start)) * step(0.15, 0.60, up) * (1 - step(0.004, 0.030, off)) * (1 - step(0.10, 0.20, deep)) * (deep - 0.010)
        relax(6)
    deep, off = under()
    q[:, 2] -= np.where((off < 0.012) & (soft[:, 0] > 0.02), np.maximum(0.006 - deep, 0), 0)
    flesh[near] = q
    me.vertices.foreach_set("co", (flesh @ axes + mid).astype(np.float32).ravel())
    me.update()
