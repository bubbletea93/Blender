"""Dress the Astro Boy (Movie 2009) base model in an oversized pullover hoodie and loose pants.

Target: assets/characters/astro_boy_movie_2009.blend, collection Character_AstroBoyMovie2009.
The garments are added under a new "Clothing Parts" empty (child of "Model Parts"); nothing that
already exists in the file is edited. The shots link only materials from this file, so they are
not affected.

How the garments are made (no cloth sim, fully rebuildable):
  * a watertight stand-in of the figure: Body + Shorts + Belt with GLB seam splits merged and
    holes capped (the body mesh is open under the shorts), voxel-remeshed at VOXEL;
  * each garment is a region of the stand-in cut by planes (neck, hem, wrists / waist, ankles),
    then fitted: inflated along normals, and alternately Laplacian-relaxed and pushed back out to
    a per-vertex ease above the stand-in, so the fabric bridges hollows instead of following
    anatomy;
  * the hoodie is oversized (Danh, 2026-12-02): ~50 mm ease on the body, 32 on the sleeves; the
    body hangs straight from chest and shoulder blades (`hang`, so the belt does not print
    through) and is lengthened to the upper thigh; relaxed waistband, sleeves stack at the cuffs;
  * by default (main(hoodie="d_style"), Danh 2026-12-03) the hoodie is rebuilt to the design of a
    downloaded hoodie, "Oversized hoodie" by Ariss (CC BY 4.0; credit in
    assets/characters/oversized_hoodie_ariss/provenance.json), none of its geometry used: longer
    body, wide kangaroo pocket with scooped hand openings, long drawstrings, drop-shoulder seams,
    flap pockets on the upper sleeves (STYLE_D). It is shaped to look unworn, straight off the
    hanger: the panels relax off the body, each torso slice takes its convex hull so the back
    spans the spine and shoulder blades (`drape_torso`), the fleece is lofted and thicker, and
    the sleeves gather in one soft blouse above clean rib cuffs. Colour: leaf green from the
    Superstar #008 collage palette, for the abstract flight on white;
  * main(hoodie="d") instead projects the fitted hoodie onto hoodie D's own front and back
    panels (low-passed, so its boxy drape and broad folds come across), grey fleece;
    main(hoodie="built") keeps the plain fitted hoodie;
  * the pants are loose and straight, ending 13 cm below the boot rim so the hems fall over the
    boot tops with a soft break, clearing the boot shaft's own outline;
  * hoodie extras: a hood worn down (rolled shawl over the shoulders, lying on the back), a
    kangaroo pocket laid on the front by rays, drawstrings laid down the chest, metal eyelets;
  * rib knit is in the shader, driven by mesh attributes: "Rib distance" (distance to the hem /
    cuff edge), "Rib around" (direction around the band) and "Rib count" (wales per turn).

Run in the open file (Blender MCP / Text Editor):
    exec(open(r"<repo>/scripts/build_astro_boy_hoodie_pants.py").read()); main(save=False)
or headless:
    blender -b assets/characters/astro_boy_movie_2009.blend --python \
        scripts/build_astro_boy_hoodie_pants.py -- --save
"""

import heapq
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

COLLECTION = "Character_AstroBoyMovie2009"
PARENT = "Model Parts"
CLOTHING_EMPTY = "Clothing Parts"
HOODIE, HOOD, POCKET, STRINGS, EYELETS, PANTS = (
    "Hoodie", "Hoodie Hood", "Hoodie Pocket", "Hoodie Drawstrings", "Hoodie Eyelets", "Pants")
SLEEVE_POCKETS = "Hoodie Sleeve Pockets"

MAT_FLEECE = "Hoodie | Heather grey fleece"
MAT_PANTS = "Pants | Loose cotton twill"
MAT_CORD = "Hoodie | Drawstring cord"
MAT_METAL = "Hoodie | Nickel aglets and eyelets"

VOXEL = 0.005
# Landmarks measured on the stand-in (metres; the model stands at the origin, front is -Y, A-pose).
NECK_CO, NECK_NO = (0.0, 0.0, 1.003), (0.0, -0.15, 1.0)      # front of the neckline sits lower
HEM_Z = 0.605                                                   # crotch is at 0.566
HEM_DROP_TO = 0.555      # oversized: after fitting, the body is lengthened to the upper thigh
STRETCH_FROM = 0.80
WRIST_CO, WRIST_NO = (0.346, 0.009, 0.725), (0.747, 0.0, -0.664)
WAIST_Z = 0.745                                                 # belt top is 0.740
ANKLE_Z = 0.392                                                 # boot rim is 0.398-0.416

RIB_W = 0.042            # hem and cuff band height
HEM_RIBS, CUFF_RIBS = 150, 40
HOODIE_THICK, HOOD_THICK, PANTS_THICK = 0.0035, 0.006, 0.003


# --------------------------------------------------------------------------- mesh helpers

def stand_in_mesh():
    bm = bmesh.new()
    for name in ("Body", "Shorts", "Belt"):
        ob = bpy.data.objects[name]
        t = bmesh.new()
        t.from_mesh(ob.data)
        t.transform(ob.matrix_world)
        bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-5)
        holes = [e for e in t.edges if e.is_boundary]
        if holes:
            bmesh.ops.holes_fill(t, edges=holes, sides=0)
        tm = bpy.data.meshes.new("_stand_in_part")
        t.to_mesh(tm)
        t.free()
        bm.from_mesh(tm)
        bpy.data.meshes.remove(tm)
    src = bpy.data.meshes.new("_stand_in_src")
    bm.to_mesh(src)
    bm.free()
    sc = bpy.data.scenes.new("_stand_in_scene")
    ob = bpy.data.objects.new("_stand_in", src)
    sc.collection.objects.link(ob)
    mod = ob.modifiers.new("voxel", "REMESH")
    mod.mode, mod.voxel_size = "VOXEL", VOXEL
    try:
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(src)
        bpy.data.scenes.remove(sc)


def bvh_of(bm):
    return BVHTree.FromBMesh(bm)


def bm_from(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    return bm


def cut(bm, co, no, region=None):
    """Remove the part of the region on the +no side of the plane, with a clean cut edge."""
    faces = [f for f in bm.faces if region is None or all(region(v.co) for v in f.verts)]
    geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=Vector(co),
                           plane_no=Vector(no).normalized(), clear_outer=True)


def keep_largest(bm):
    bm.verts.ensure_lookup_table()
    seen, comps = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                w = e.other_vert(x)
                if w.index not in seen:
                    seen.add(w.index)
                    stack.append(w)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    drop = [v for c in comps[1:] for v in c]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    # the bisect leaves slivers next to existing voxel vertices; merge them away
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0012)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.0005)
    # stray wire / loose edges from the bisect
    loose = [e for e in bm.edges if not e.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="EDGES")
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()


def boundary_loops(bm):
    """Boundary loops as ordered vertex-index lists."""
    adj = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts[0].index, e.verts[1].index
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
    seen, loops = set(), []
    for s in adj:
        if s in seen:
            continue
        loop, prev, cur = [s], None, s
        seen.add(s)
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        loops.append(loop)
    return loops


def geodesic(bm, sources):
    """Edge-path distance from a set of vertex indices (Dijkstra)."""
    n = len(bm.verts)
    dist = np.full(n, np.inf)
    heap = []
    for s in sources:
        dist[s] = 0.0
        heap.append((0.0, s))
    heapq.heapify(heap)
    bm.verts.ensure_lookup_table()
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist[i]:
            continue
        v = bm.verts[i]
        for e in v.link_edges:
            w = e.other_vert(v)
            nd = d + e.calc_length()
            if nd < dist[w.index]:
                dist[w.index] = nd
                heapq.heappush(heap, (nd, w.index))
    return dist


def coords(bm):
    return np.array([v.co[:] for v in bm.verts])


def set_coords(bm, co):
    for v, c in zip(bm.verts, co):
        v.co = c
    bm.normal_update()


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def push_out(co, bvh, ease, mask=None):
    for i in range(len(co)):
        if mask is not None and not mask[i]:
            continue
        p = Vector(co[i])
        loc, nrm, _, _ = bvh.find_nearest(p)
        if loc is None:
            continue
        if (p - loc).dot(nrm) < ease[i]:
            co[i] = loc + nrm * ease[i]


def push_out_near(co, bvh, ease, reach=0.04):
    """push_out for an open surface (the pants): only fabric within reach of it, so nothing
    far away is pulled onto an edge as its nearest point."""
    for i in range(len(co)):
        p = Vector(co[i])
        loc, nrm, _, dist = bvh.find_nearest(p, reach)
        if loc is not None and (p - loc).dot(nrm) < ease:
            co[i] = loc + nrm * ease


def hang(co, src, weight, axis=(0.0, -0.01), bins=96, taper=0.12):
    """Let the fabric fall from what is above it: radius about the torso axis may shrink by at
    most `taper` per metre of drop, so the body hangs from the chest and shoulder blades over the
    belt instead of wrapping into every hollow. `weight` (0..1) says how much each vertex hangs."""
    d = co[:, :2] - np.asarray(axis)
    r = np.hypot(d[:, 0], d[:, 1])
    b = ((np.arctan2(d[:, 1], d[:, 0]) + math.pi) / (2 * math.pi) * bins).astype(int) % bins
    idx = np.where(src | (weight > 0))[0]
    idx = idx[np.argsort(-co[idx, 2])]
    best = np.full(bins, -np.inf)
    for i in idx:
        if weight[i] > 0 and best[b[i]] > -np.inf:
            target = best[b[i]] + taper * co[i, 2]
            if r[i] < target:
                new_r = r[i] + weight[i] * (target - r[i])
                co[i, :2] = np.asarray(axis) + d[i] * (new_r / max(r[i], 1e-6))
        if src[i]:
            best[b[i]] = max(best[b[i]], r[i] - taper * co[i, 2])


def fit(bm, bvh, ease, iters=30, lam=0.45, pin=None, constrain=None, settle=0):
    """Inflate the region to the ease, then relax / push out so the fabric bridges hollows."""
    n = len(bm.verts)
    on_edge = np.array([v.is_boundary for v in bm.verts])
    src, dst = [], []
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        if e.is_boundary or not on_edge[a]:
            src.append(a), dst.append(b)
        if e.is_boundary or not on_edge[b]:
            src.append(b), dst.append(a)
    src, dst = np.array(src), np.array(dst)
    cnt = np.maximum(np.bincount(src, minlength=n), 1).astype(float)
    free = np.ones(n, bool) if pin is None else ~pin
    co = coords(bm)
    nrm = np.array([v.normal[:] for v in bm.verts])
    co[free] += nrm[free] * ease[free, None]
    for it in range(iters + settle):
        avg = np.stack([np.bincount(src, weights=co[dst, k], minlength=n) for k in range(3)], 1) / cnt[:, None]
        co[free] += lam * (avg[free] - co[free])
        if constrain is not None and it < iters:
            constrain(co)
        # settle: let the surface relax a little inside the full ease, which removes the creases
        # that projecting far out from a voxel surface leaves behind
        push_out(co, bvh, ease if it < iters else ease * 0.78, free)
    set_coords(bm, co)
    return co


def add_folds(bm, dist, start, length, amp, wavelength, around, seed, bvh, ease):
    """Outward-only stacked folds in a band [start, start+length] of distance from an edge."""
    co = coords(bm)
    nrm = np.array([v.normal[:] for v in bm.verts])
    s = (dist - start) / length
    m = (s >= 0) & (s <= 1)
    fall = (1 - s[m]) ** 1.3 * smoothstep(0.0, 0.12, s[m])
    phase = 2 * math.pi * (dist[m] - start) / wavelength + 1.6 * np.sin(around[m] + seed) + 0.7 * np.sin(2 * around[m] + 2.1 * seed)
    wave = (0.5 + 0.5 * np.sin(phase)) ** 2
    co[m] += nrm[m] * (amp * fall * wave)[:, None]
    push_out(co, bvh, ease * 0.85)
    set_coords(bm, co)


# unworn look (main(hoodie="d_style")): heavyweight fleece straight off the hanger
RELAX_ITERS = 80          # smoothing that lets the panels bridge the body's small hollows
RELAX_CLEAR = 0.5         # share of the ease kept while relaxing
LOFT = 0.006              # fleece loft: panels puffed out off the fitted shape
CUFF_BLOUSE = (0.06, 0.006)   # (length above the cuff band, height): one soft blouse
HEM_BLOUSE = (0.05, 0.004)


def hull_radius(pts, thetas):
    """Radius of the 2D convex hull of `pts` (around the origin) along each angle in `thetas`."""
    p = sorted(map(tuple, pts))
    if len(p) < 3:
        return None
    def half(seq):
        h = []
        for q in seq:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (q[1] - h[-2][1])
                                   - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(q)
        return h
    hull = np.array(half(p)[:-1] + half(p[::-1])[:-1])
    a, b = hull, np.roll(hull, -1, axis=0)
    r = np.full(len(thetas), np.nan)
    for k, th in enumerate(thetas):
        d = np.array([math.cos(th), math.sin(th)])
        e = b - a
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        ok = np.abs(den) > 1e-12
        t = np.where(ok, (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(ok, den, 1), -1)
        u = np.where(ok, (a[:, 0] * d[1] - a[:, 1] * d[0]) / np.where(ok, den, 1), -1)
        hit = ok & (t > 0) & (u >= -1e-9) & (u <= 1 + 1e-9)
        if hit.any():
            r[k] = t[hit].min()
    return r


def drape_torso(co, weight, axis=(0.0, -0.01), dz=0.01, bins=180):
    """Unworn fabric spans hollows instead of following them: every horizontal slice of the torso
    takes its convex hull, and the hull profiles are smoothed up and down the body. This is what
    takes the spine groove and the shoulder blades out of the back."""
    idx = np.where(weight > 0)[0]
    if not len(idx):
        return
    d = co[idx, :2] - np.asarray(axis)
    r = np.hypot(d[:, 0], d[:, 1])
    th = np.arctan2(d[:, 1], d[:, 0])
    z = co[idx, 2]
    z0 = z.min()
    nz = int((z.max() - z0) / dz) + 1
    thetas = np.linspace(-math.pi, math.pi, bins, endpoint=False)
    grid = np.full((nz, bins), np.nan)
    for k in range(nz):
        m = np.abs(z - (z0 + k * dz)) < dz * 0.75
        if m.sum() >= 8:
            hr = hull_radius(d[m], thetas)
            if hr is not None:
                grid[k] = hr
    # fill empty rows, then low-pass: along the body (z) and around it (theta, wrapping)
    rows = np.where(~np.isnan(grid).all(1))[0]
    for j in range(bins):
        col = grid[:, j]
        good = ~np.isnan(col)
        if good.any():
            grid[:, j] = np.interp(np.arange(nz), np.where(good)[0], col[good])
    grid = np.nan_to_num(grid, nan=float(np.nanmean(grid)))
    for _ in range(12):
        grid[1:-1] = 0.25 * grid[:-2] + 0.5 * grid[1:-1] + 0.25 * grid[2:]
    for _ in range(4):
        grid = 0.25 * np.roll(grid, 1, 1) + 0.5 * grid + 0.25 * np.roll(grid, -1, 1)
    # sample: bilinear in (z, theta)
    fz = np.clip((z - z0) / dz, 0, nz - 1)
    fj = (th + math.pi) / (2 * math.pi) * bins
    k0 = np.floor(fz).astype(int); k1 = np.minimum(k0 + 1, nz - 1); tz = fz - k0
    j0 = np.floor(fj).astype(int) % bins; j1 = (j0 + 1) % bins; tj = fj - np.floor(fj)
    target = ((1 - tz) * ((1 - tj) * grid[k0, j0] + tj * grid[k0, j1])
              + tz * ((1 - tj) * grid[k1, j0] + tj * grid[k1, j1]))
    target = np.maximum(target, r * 0.98)              # never pull fabric in through the body
    new_r = r + weight[idx] * (target - r)
    co[idx, :2] = np.asarray(axis) + d * (new_r / np.maximum(r, 1e-6))[:, None]


def relax_and_loft(bm, bvh, ease, d_neck, d_hem, d_cuff, hang_fn, torso):
    """Unworn fabric: the panels stop hugging shoulder blades, spine and arm, and the fleece
    stands a little proud. The bands (hem, cuffs) and the neckline stay where they are, so the
    body blouses softly over them."""
    co = coords(bm)
    n = len(co)
    src, dst = edge_arrays(bm)
    band = np.minimum(np.minimum(d_hem, d_cuff), d_neck * 0.6)
    w = smoothstep(RIB_W - 0.005, RIB_W + 0.03, band)
    # the clearance here is lower than the fitted ease: pushing back out to the full ease would
    # re-imprint the body's shape (an offset surface of shoulder blades and spine is still lumpy)
    for _ in range(RELAX_ITERS // 4):
        co = taubin(co, src, dst, n, 0.9 * w, 4)
        hang_fn(co)
        push_out(co, bvh, ease * RELAX_CLEAR)
    # the torso drapes: fade out toward the armholes and the neckline so they keep their shape
    ax = np.abs(co[:, 0])
    tw = (torso * w * smoothstep(0.20, 0.15, ax + 0.4 * np.clip(co[:, 2] - 0.80, 0, None))
          * smoothstep(0.05, 0.10, d_neck)).astype(float)
    drape_torso(co, tw)
    co = taubin(co, src, dst, n, 0.6 * w, 4)
    push_out(co, bvh, ease * RELAX_CLEAR)
    set_coords(bm, co)
    bm.normal_update()
    nrm = np.array([v.normal[:] for v in bm.verts])
    co += nrm * (LOFT * w)[:, None]
    co = taubin(co, src, dst, n, 0.6 * w, 6)
    push_out(co, bvh, ease * RELAX_CLEAR)
    set_coords(bm, co)
    bm.normal_update()


def blouse(bm, dist, start, length, amp, around, seed, bvh, ease):
    """One soft roll of fabric just above a band, slightly uneven around."""
    co = coords(bm)
    nrm = np.array([v.normal[:] for v in bm.verts])
    s = (dist - start) / length
    m = (s >= 0) & (s <= 1)
    bump = np.sin(math.pi * s[m]) ** 2 * (0.75 + 0.25 * np.sin(2 * around[m] + seed))
    co[m] += nrm[m] * (amp * bump)[:, None]
    push_out(co, bvh, ease * RELAX_CLEAR)
    set_coords(bm, co)
    bm.normal_update()


def angle_around(co, center, axis):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    ref = np.cross(axis, [0.0, 1.0, 0.0])
    if np.linalg.norm(ref) < 1e-3:
        ref = np.cross(axis, [1.0, 0.0, 0.0])
    ref /= np.linalg.norm(ref)
    ref2 = np.cross(axis, ref)
    d = co - np.asarray(center)
    return np.arctan2(d @ ref2, d @ ref), ref, ref2


def write_attr(me, name, values, kind="FLOAT"):
    if name in me.attributes:
        me.attributes.remove(me.attributes[name])
    a = me.attributes.new(name, kind, "POINT")
    a.data.foreach_set("vector" if kind == "FLOAT_VECTOR" else "value", np.asarray(values, np.float32).ravel())


# --------------------------------------------------------------------------- materials

def _nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (600, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf


def _mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def fleece_material(name, dark, light, rib=True, sheen=0.6):
    mat = _mat(name)
    nt, bsdf = _nodes(mat)
    N, L = nt.nodes, nt.links
    tex = N.new("ShaderNodeTexCoord"); tex.location = (-1400, 0)
    heather = N.new("ShaderNodeTexNoise"); heather.location = (-1100, 300)
    heather.inputs["Scale"].default_value = 420.0
    heather.inputs["Detail"].default_value = 4.0
    L.new(tex.outputs["Object"], heather.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.location = (-850, 300)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.65
    ramp.color_ramp.elements[0].color = (*dark, 1.0)
    ramp.color_ramp.elements[1].color = (*light, 1.0)
    L.new(heather.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Sheen Weight"].default_value = sheen
    bsdf.inputs["Sheen Roughness"].default_value = 0.45
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

    knit = N.new("ShaderNodeTexNoise"); knit.location = (-1100, -100)
    knit.inputs["Scale"].default_value = 1400.0
    knit.inputs["Detail"].default_value = 2.0
    L.new(tex.outputs["Object"], knit.inputs["Vector"])
    bump = N.new("ShaderNodeBump"); bump.location = (300, -250)
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.0004
    if not rib:
        L.new(knit.outputs["Fac"], bump.inputs["Height"])
    else:
        dist = N.new("ShaderNodeAttribute"); dist.location = (-1100, -400)
        dist.attribute_name = "Rib distance"
        around = N.new("ShaderNodeAttribute"); around.location = (-1100, -600)
        around.attribute_name = "Rib around"
        count = N.new("ShaderNodeAttribute"); count.location = (-1100, -800)
        count.attribute_name = "Rib count"
        band = N.new("ShaderNodeMath"); band.location = (-850, -400)
        band.operation, band.inputs[1].default_value = "LESS_THAN", RIB_W
        L.new(dist.outputs["Fac"], band.inputs[0])
        sep = N.new("ShaderNodeSeparateXYZ"); sep.location = (-850, -600)
        L.new(around.outputs["Vector"], sep.inputs[0])
        ang = N.new("ShaderNodeMath"); ang.location = (-650, -600)
        ang.operation = "ARCTAN2"
        L.new(sep.outputs["Y"], ang.inputs[0]); L.new(sep.outputs["X"], ang.inputs[1])
        mul = N.new("ShaderNodeMath"); mul.location = (-450, -600)
        mul.operation = "MULTIPLY"
        L.new(ang.outputs[0], mul.inputs[0]); L.new(count.outputs["Fac"], mul.inputs[1])
        sin = N.new("ShaderNodeMath"); sin.location = (-250, -600)
        sin.operation = "SINE"
        L.new(mul.outputs[0], sin.inputs[0])
        wale = N.new("ShaderNodeMapRange"); wale.location = (-50, -600)
        wale.inputs["From Min"].default_value, wale.inputs["From Max"].default_value = -1.0, 1.0
        L.new(sin.outputs[0], wale.inputs["Value"])
        ribbed = N.new("ShaderNodeMath"); ribbed.location = (150, -450)
        ribbed.operation = "MULTIPLY"
        L.new(wale.outputs["Result"], ribbed.inputs[0]); L.new(band.outputs[0], ribbed.inputs[1])
        # seam ridge where the band is sewn on
        seam = N.new("ShaderNodeMapRange"); seam.location = (-650, -250)
        seam.interpolation_type = "SMOOTHSTEP"
        seam.inputs["From Min"].default_value, seam.inputs["From Max"].default_value = RIB_W - 0.004, RIB_W
        seam.inputs["To Min"].default_value, seam.inputs["To Max"].default_value = 0.0, 1.0
        L.new(dist.outputs["Fac"], seam.inputs["Value"])
        h = N.new("ShaderNodeMath"); h.location = (150, -250)
        h.operation = "MULTIPLY_ADD"
        L.new(knit.outputs["Fac"], h.inputs[0]); h.inputs[1].default_value = 0.25
        L.new(ribbed.outputs[0], h.inputs[2])
        h2 = N.new("ShaderNodeMath"); h2.location = (150, -100)
        h2.operation = "ADD"
        L.new(h.outputs[0], h2.inputs[0]); L.new(seam.outputs["Result"], h2.inputs[1])
        L.new(h2.outputs[0], bump.inputs["Height"])
        bump.inputs["Distance"].default_value = 0.0012
        # rib bands read a touch darker (tighter knit)
        shade = N.new("ShaderNodeMix"); shade.location = (300, 200)
        shade.data_type, shade.blend_type = "RGBA", "MULTIPLY"
        L.new(band.outputs[0], shade.inputs["Factor"])
        L.new(ramp.outputs["Color"], shade.inputs["A"])
        shade.inputs["B"].default_value = (0.86, 0.86, 0.86, 1.0)
        L.new(shade.outputs["Result"], bsdf.inputs["Base Color"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def simple_material(name, color, rough, metal=0.0):
    mat = _mat(name)
    nt, bsdf = _nodes(mat)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return mat


# --------------------------------------------------------------------------- garments

def build_hoodie(stand, bvh, hem_to=HEM_DROP_TO, unworn=False):
    bm = bm_from(stand)
    neck_region = lambda c: abs(c.x) < 0.2 and c.z > 0.9
    cut(bm, NECK_CO, NECK_NO, neck_region)
    cut(bm, (0, 0, HEM_Z), (0, 0, -1), lambda c: abs(c.x) < 0.28)
    for s in (1, -1):
        co = (s * WRIST_CO[0], WRIST_CO[1], WRIST_CO[2])
        no = (s * WRIST_NO[0], WRIST_NO[1], WRIST_NO[2])
        cut(bm, co, no, lambda c, s=s: s * c.x > 0.25)
    keep_largest(bm)

    loops = boundary_loops(bm)
    cen = [coords(bm)[l].mean(0) for l in loops]
    neck = [l for l, c in zip(loops, cen) if c[2] > 0.95]
    hem = [l for l, c in zip(loops, cen) if c[2] < 0.7 and abs(c[0]) < 0.2]
    cuffs = [l for l, c in zip(loops, cen) if abs(c[0]) > 0.25]
    assert len(neck) == 1 and len(hem) == 1 and len(cuffs) == 2, [len(l) for l in loops]

    def dists():
        return (geodesic(bm, neck[0]), geodesic(bm, hem[0]),
                geodesic(bm, cuffs[0] + cuffs[1]))

    d_neck, d_hem, d_cuff = dists()
    co = coords(bm)
    ax = np.abs(co[:, 0])
    # oversized: 50 mm of ease on the body, 32 on the sleeves, dropped through the shoulder
    ease = 0.050 - 0.018 * smoothstep(0.17, 0.27, ax)
    hem_band = smoothstep(RIB_W + 0.02, RIB_W - 0.005, d_hem)
    ease = ease * (1 - hem_band) + 0.036 * hem_band                     # relaxed waistband
    cuff_band = smoothstep(RIB_W + 0.03, RIB_W - 0.005, d_cuff)
    ease = ease * (1 - cuff_band) + 0.012 * cuff_band
    neck_band = smoothstep(0.09, 0.0, d_neck)          # long ramp: the hood sits on the yoke
    ease = ease * (1 - neck_band) + 0.02 * neck_band
    torso = (ax < 0.2 - 0.25 * np.clip(co[:, 2] - 0.82, 0, 1)) & (co[:, 2] < 0.9)
    src = torso & (ax < 0.16) & (d_hem > RIB_W)
    # the band gathers only a little on an oversized hoodie
    weight = np.where(torso, 0.55 + 0.45 * smoothstep(RIB_W - 0.004, RIB_W + 0.035, d_hem), 0.0)
    hang_fn = lambda c: hang(c, src, weight, bins=144)
    fit(bm, bvh, ease, iters=40, constrain=hang_fn, settle=24)

    # lengthen the body to the upper thigh (the stand-in has legs below the crotch, so the cut
    # cannot go there directly), then let it hang again and clear the pants
    co = coords(bm)
    k = (STRETCH_FROM - hem_to) / (STRETCH_FROM - HEM_Z)
    low = torso & (co[:, 2] < STRETCH_FROM)
    co[low, 2] = STRETCH_FROM - (STRETCH_FROM - co[low, 2]) * k
    hang_fn(co)
    push_out(co, bvh, np.minimum(ease, 0.03))
    set_coords(bm, co)
    if unworn:
        d_neck, d_hem, d_cuff = dists()
        relax_and_loft(bm, bvh, ease, d_neck, d_hem, d_cuff, hang_fn, torso)

    d_neck, d_hem, d_cuff = dists()
    co = coords(bm)
    for s in (1, -1):
        side = (co[:, 0] * s) > 0.2
        th, _, _ = angle_around(co, (s * WRIST_CO[0], WRIST_CO[1], WRIST_CO[2]),
                                (s * WRIST_NO[0], WRIST_NO[1], WRIST_NO[2]))
        dd = np.where(side, d_cuff, np.inf)
        if unworn:
            blouse(bm, dd, RIB_W, CUFF_BLOUSE[0], CUFF_BLOUSE[1], th, 1.7 if s > 0 else 4.2, bvh, ease)
        else:
            add_folds(bm, dd, RIB_W, 0.17, 0.012, 0.032, th, 1.7 if s > 0 else 4.2, bvh, ease)
        co = coords(bm)
    th_t, _, _ = angle_around(co, (0, -0.01, 0.7), (0, 0, 1))
    if unworn:
        blouse(bm, d_hem, RIB_W, HEM_BLOUSE[0], HEM_BLOUSE[1], th_t, 0.6, bvh, ease)
    else:
        add_folds(bm, d_hem, RIB_W, 0.06, 0.0025, 0.035, th_t, 0.6, bvh, ease)

    d_neck, d_hem, d_cuff = dists()
    co = coords(bm)
    rib_d = np.minimum(d_hem, d_cuff)
    around = np.zeros((len(co), 3))
    count = np.where(d_hem <= d_cuff, HEM_RIBS, CUFF_RIBS).astype(float)
    th_t, r1, r2 = angle_around(co, (0, -0.01, 0.7), (0, 0, 1))
    around[:, 0], around[:, 1] = np.cos(th_t), np.sin(th_t)
    for s in (1, -1):
        side = ((co[:, 0] * s) > 0.2) & (d_cuff < d_hem)
        th, _, _ = angle_around(co, (s * WRIST_CO[0], WRIST_CO[1], WRIST_CO[2]),
                                (s * WRIST_NO[0], WRIST_NO[1], WRIST_NO[2]))
        around[side, 0], around[side, 1] = np.cos(th[side]), np.sin(th[side])
    neck_loop = [Vector(bm.verts[i].co) for i in neck[0]]
    me = bpy.data.meshes.new(HOODIE + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    write_attr(me, "Rib distance", np.minimum(rib_d, 1.0))
    write_attr(me, "Rib around", around, "FLOAT_VECTOR")
    write_attr(me, "Rib count", count)
    return me, neck_loop


def build_pants(stand, bvh):
    bm = bm_from(stand)
    cut(bm, (0, 0, WAIST_Z), (0, 0, 1))
    cut(bm, (0, 0, ANKLE_Z), (0, 0, -1))
    keep_largest(bm)
    loops = boundary_loops(bm)
    cen = [coords(bm)[l].mean(0) for l in loops]
    waist = [l for l, c in zip(loops, cen) if c[2] > 0.7]
    ankles = [l for l, c in zip(loops, cen) if c[2] < 0.45]
    assert len(waist) == 1 and len(ankles) == 2, [len(l) for l in loops]
    d_w = geodesic(bm, waist[0])
    d_a = geodesic(bm, ankles[0] + ankles[1])
    ease = 0.0135 - 0.004 * smoothstep(0.03, 0.0, d_w)                 # waistband
    ease = ease - 0.006 * smoothstep(0.16, 0.0, d_a)                    # taper into the boot
    fit(bm, bvh, ease, iters=30)
    d_a = geodesic(bm, ankles[0] + ankles[1])
    co = coords(bm)
    for s in (1, -1):
        side = (co[:, 0] * s) > 0
        th, _, _ = angle_around(co, (s * 0.074, 0.0, 0.45), (0, 0, 1))
        add_folds(bm, np.where(side, d_a, np.inf), 0.004, 0.12, 0.006, 0.03, th,
                  2.9 if s > 0 else 0.4, bvh, ease)
        co = coords(bm)
    me = bpy.data.meshes.new(PANTS + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    return me


LEG_AXIS_X = 0.07        # leg centres at x = +-0.07, y = 0
KNEE_Z = 0.52
HEM_Z_LOOSE = 0.27       # 13 cm over the boot rim (0.398-0.416)
BOOT_CLEAR = 0.009       # air between the hem and the boot shaft
PROFILE_BINS = 48


def boot_profile(side):
    """Outer radius of one boot shaft about its leg axis, per angle bin, from the hem up to the
    rim, plus clearance; neighbours are max-filtered so the hem rounds over the boot."""
    me = bpy.data.objects["Boots"].data
    mw = bpy.data.objects["Boots"].matrix_world
    co = np.array([(mw @ v.co)[:] for v in me.vertices])
    m = (co[:, 0] * side > 0) & (co[:, 2] > HEM_Z_LOOSE - 0.02) & (co[:, 2] < 0.43)
    d = co[m, :2] - np.array([side * LEG_AXIS_X, 0.0])
    r = np.hypot(d[:, 0], d[:, 1])
    b = ((np.arctan2(d[:, 1], d[:, 0]) + math.pi) / (2 * math.pi) * PROFILE_BINS).astype(int) % PROFILE_BINS
    prof = np.zeros(PROFILE_BINS)
    np.maximum.at(prof, b, r)
    prof = np.maximum.reduce([np.roll(prof, k) for k in (-2, -1, 0, 1, 2)])
    return prof + BOOT_CLEAR


def build_loose_pants(stand, bvh):
    """Plain loose straight-leg pants, stylised to sit with the model: roomy seat and thighs,
    legs that fall straight down and finish over the boot tops with a soft break."""
    bm = bm_from(stand)
    cut(bm, (0, 0, WAIST_Z), (0, 0, 1))
    cut(bm, (0, 0, ANKLE_Z), (0, 0, -1))
    keep_largest(bm)
    loops = boundary_loops(bm)
    cen = [coords(bm)[l].mean(0) for l in loops]
    waist = [l for l, c in zip(loops, cen) if c[2] > 0.7]
    ankles = [l for l, c in zip(loops, cen) if c[2] < 0.45]
    assert len(waist) == 1 and len(ankles) == 2, [len(l) for l in loops]

    # the stand-in's legs stop inside the boots: lengthen the shins so the hem can fall over them
    co = coords(bm)
    low = co[:, 2] < KNEE_Z
    k = (KNEE_Z - HEM_Z_LOOSE) / (KNEE_Z - ANKLE_Z)
    co[low, 2] = KNEE_Z - (KNEE_Z - co[low, 2]) * k
    set_coords(bm, co)

    d_w = geodesic(bm, waist[0])
    co = coords(bm)
    ease = np.full(len(co), 0.022)
    ease = ease - 0.014 * smoothstep(0.05, 0.0, d_w)                    # waistband
    ease = np.where(co[:, 2] < 0.45, 0.0, ease)                         # shins: hang + boot clamp
    side = np.where(co[:, 0] >= 0, 1.0, -1.0)
    legs = co[:, 2] < 0.64
    weight = smoothstep(0.60, 0.50, co[:, 2])
    src = legs & (co[:, 2] > 0.42)

    profiles = {s: boot_profile(s) for s in (1, -1)}

    def constrain(c):
        for s in (1, -1):
            m = side == s
            hang(c, src & m, np.where(m, weight, 0.0), axis=(s * LEG_AXIS_X, 0.0), bins=96, taper=0.10)
            # clear the boot: at least the shaft's own outline (plus air) below the rim
            lo = m & (c[:, 2] < 0.47)
            if lo.any():
                ax = np.array([s * LEG_AXIS_X, 0.0])
                d = c[lo, :2] - ax
                r = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
                b = ((np.arctan2(d[:, 1], d[:, 0]) + math.pi) / (2 * math.pi) * PROFILE_BINS).astype(int) % PROFILE_BINS
                need = profiles[s][b] * smoothstep(0.47, 0.42, c[lo, 2])
                c[lo, :2] = ax + d * np.maximum(need / r, 1.0)[:, None]
        # the legs meet at the inseam but do not pass through each other
        crotch = c[:, 2] < 0.555
        c[crotch, 0] = side[crotch] * np.maximum(side[crotch] * c[crotch, 0], 0.004)

    fit(bm, bvh, ease, iters=36, lam=0.45, constrain=constrain, settle=10)
    co = coords(bm)
    constrain(co)
    set_coords(bm, co)

    # a soft break: two or three broad folds stacked above the hem
    hem = [l for l in boundary_loops(bm) if coords(bm)[l].mean(0)[2] < 0.45]
    d_h = geodesic(bm, hem[0] + hem[1])
    co = coords(bm)
    for s in (1, -1):
        th, _, _ = angle_around(co, (s * LEG_AXIS_X, 0.0, 0.4), (0, 0, 1))
        add_folds(bm, np.where(side == s, d_h, np.inf), 0.015, 0.16, 0.011, 0.05, th,
                  1.1 if s > 0 else 3.6, bvh, np.maximum(ease, 0.01))
        co = coords(bm)
    me = bpy.data.meshes.new(PANTS + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    return me


def build_hood(neck_loop, hoodie_bvh, stand_bvh):
    pts = np.array([p[:] for p in neck_loop])
    c = pts.mean(0)
    th = np.mod(np.arctan2(pts[:, 0] - c[0], -(pts[:, 1] - c[1])), 2 * math.pi)  # 0 = front
    order = np.argsort(th)
    th, pts = th[order], pts[order]
    gap = 0.07
    M, K = 120, 34
    phis = np.linspace(gap, 2 * math.pi - gap, M)
    # periodic interpolation of the neckline by angle
    th_ext = np.concatenate([th - 2 * math.pi, th, th + 2 * math.pi])
    pts_ext = np.concatenate([pts, pts, pts])
    ring = np.stack([np.interp(phis, th_ext, pts_ext[:, k]) for k in range(3)], 1)

    rows = []
    stand_rows = 4
    for j, phi in enumerate(phis):
        back = (1 - math.cos(phi)) / 2                  # 0 front, 1 back
        p = ring[j]
        n = np.array([p[0] - c[0], p[1] - c[1], 0.0])
        n /= np.linalg.norm(n)
        z = np.array([0.0, 0.0, 1.0])
        h = 0.008 + 0.020 * back
        r = 0.011 + 0.021 * back ** 0.8
        L = 0.012 + 0.17 * back ** 1.6
        k_slope = 0.9 - 0.6 * back                       # shoulders slope out, back hangs down
        prof = []
        for s in np.linspace(0, 1, stand_rows, endpoint=False):
            prof.append(p + z * h * s - n * 0.002)
        top = p + z * h - n * 0.002
        cen = top + n * r
        for a in np.linspace(math.pi, 0, 12, endpoint=False):
            prof.append(cen + r * (math.cos(a) * n + math.sin(a) * z))
        start = cen + r * n
        for s in np.linspace(0, 1, K - stand_rows - 12):
            l = L * s
            prof.append(start - z * l + n * k_slope * l * 0.35)
        rows.append(prof)
    grid = np.array(rows)                                # M x K x 3
    K = grid.shape[1]
    bm = bmesh.new()
    vs = [[bm.verts.new(grid[j, k]) for k in range(K)] for j in range(M)]
    for j in range(M - 1):
        for k in range(K - 1):
            bm.faces.new((vs[j][k], vs[j][k + 1], vs[j + 1][k + 1], vs[j + 1][k]))
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    # outward = away from the neck axis at the outer fold
    probe = vs[M // 2][stand_rows + 6]
    out_dir = Vector((probe.co.x - c[0], probe.co.y - c[1], 0)).normalized()
    if probe.normal.dot(out_dir) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    # lay the fall on the hoodie: relax + push out, neck rows pinned
    kk = np.array([[k for k in range(K)] for _ in range(M)]).ravel()
    pin = kk < stand_rows
    co = coords(bm)
    n = len(co)
    src, dst = [], []
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        src += [a, b]
        dst += [b, a]
    src, dst = np.array(src), np.array(dst)
    cnt = np.bincount(src, minlength=n).astype(float)
    ease_h = np.full(n, HOOD_THICK + 0.003)
    ease_s = np.full(n, 0.012)
    free = ~pin
    for _ in range(14):
        avg = np.stack([np.bincount(src, weights=co[dst, i], minlength=n) for i in range(3)], 1) / cnt[:, None]
        co[free] += 0.25 * (avg[free] - co[free])
        push_out(co, hoodie_bvh, ease_h, free)
        push_out(co, stand_bvh, ease_s, free)
    set_coords(bm, co)
    me = bpy.data.meshes.new(HOOD + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def kangaroo_half_width(v, xb, xt, opening):
    """Half-width of a kangaroo pocket at height v (0 = hem seam, 1 = top edge): straight sides
    up to where the hand opening ends (opening[0]), then the opening scoops in to the top corner
    (opening[1] = how concave the scoop is, 0 = a straight slant)."""
    vs, scoop = opening
    t = np.clip((v - vs) / (1 - vs), 0, 1)
    straight = xb + (xt - xb) * t
    concave = xb - (xb - xt) * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))   # quarter ellipse
    h = straight + scoop * (concave - straight)
    return np.where(v <= vs, xb, h)


def build_pocket(hoodie_bvh, hem_to=HEM_DROP_TO, zt=0.765, xb=0.125, xt=0.082, opening=None,
                 puff=0.0, gape=0.0):
    """Kangaroo pocket laid onto the hoodie front by rays from the front. Without `opening` it is
    a trapezoid with slanted sides; with it, straight sides and scooped hand openings
    (kangaroo_half_width), a soft pillow of volume (`puff`) and openings that stand a little
    proud of the body where the hands go in (`gape`)."""
    zb = hem_to + RIB_W + 0.006
    NU, NV, lift = 44, 26, 0.0045
    if opening is not None:
        NU, NV = 56, 40

    def lay(x, z):
        loc, nrm, _, _ = hoodie_bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
        return None if loc is None else loc + nrm * lift

    grid = np.zeros((NV, NU, 3))
    for j, v in enumerate(np.linspace(0, 1, NV)):
        z = zb + (zt - zb) * v
        if opening is None:
            half = xb + (xt - xb) * v
        else:
            half = float(kangaroo_half_width(np.array(v), xb, xt, opening))
        for i, u in enumerate(np.linspace(-1, 1, NU)):
            grid[j, i] = lay(u * half, z)[:]
    for _ in range(6):                                   # soften the hoodie's ripples under it
        inner = grid[1:-1, 1:-1]
        avg = (grid[:-2, 1:-1] + grid[2:, 1:-1] + grid[1:-1, :-2] + grid[1:-1, 2:]) / 4
        inner += 0.5 * (avg - inner)
        for j in range(1, NV - 1):
            for i in range(1, NU - 1):
                q = lay(grid[j, i, 0], grid[j, i, 2])
                if q is not None and q.y < grid[j, i, 1]:
                    grid[j, i] = q[:]
    if opening is not None and (puff or gape):
        # volume: a pillow over the whole pocket, and the hand openings lifted off the body
        U, V = np.meshgrid(np.linspace(-1, 1, NU), np.linspace(0, 1, NV))
        pillow = puff * np.sin(math.pi * np.clip(V * 1.15, 0, 1)) ** 0.7 * (1 - U ** 2) ** 0.6
        in_opening = smoothstep(opening[0] - 0.05, opening[0] + 0.1, V)
        lip = gape * in_opening * smoothstep(0.55, 1.0, np.abs(U)) * (1 - 0.6 * smoothstep(0.85, 1.0, V))
        off = pillow + lip
        grid[..., 1] -= off                              # toward the viewer (the front is -y)
    bm = bmesh.new()
    vs = [[bm.verts.new(grid[j, i]) for i in range(NU)] for j in range(NV)]
    for j in range(NV - 1):
        for i in range(NU - 1):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    bm.normal_update()
    if vs[NV // 2][NU // 2].normal.y > 0:                # face the viewer
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(POCKET + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    write_attr(me, "Rib distance", np.ones(len(me.vertices)))
    write_attr(me, "Rib around", np.zeros((len(me.vertices), 3)), "FLOAT_VECTOR")
    write_attr(me, "Rib count", np.zeros(len(me.vertices)))
    return me


def build_drawstrings(hood_me, surf_bvhs, length=(0.15, 0.135)):
    """Two cords leaving the hood's front edges and hanging down the chest, plus eyelets."""
    co = np.array([v.co[:] for v in hood_me.vertices])
    starts = []
    for s in (1, -1):
        cand = co[(co[:, 0] * s > 0.012) & (co[:, 0] * s < 0.05) & (co[:, 1] < -0.06)]
        top = cand[np.argsort(-cand[:, 2])[:30]]
        p = top[np.argmin(np.abs(top[:, 0] - s * 0.028))]
        starts.append(p)
    curve = bpy.data.curves.new(STRINGS, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth, curve.bevel_resolution = 0.0024, 3
    curve.use_fill_caps = True
    eyelets = bmesh.new()
    def lay(x, z):
        """Front-most point of the hoodie / hood at (x, z), lifted off by the cord radius."""
        best = None
        for bvh, off in surf_bvhs:
            loc, nrm, _, d = bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
            if loc is not None and (best is None or d < best[0]):
                best = (d, loc + nrm * off)
        return best[1] if best else None

    for idx, (p, s) in enumerate(zip(starts, (1, -1))):
        pts = []
        for t in np.linspace(0, 1, 48):
            x = p[0] + s * 0.009 * t + 0.002 * math.sin(4 * t + idx)
            q = lay(x, p[2] - length[idx] * t)
            if q is not None:
                pts.append(q)
        arr = np.array([q[:] for q in pts])
        for _ in range(8):                                # cord stiffness: smooth, keep on the chest
            arr[1:-1] += 0.5 * ((arr[:-2] + arr[2:]) / 2 - arr[1:-1])
            for i in range(1, len(arr)):
                q = lay(arr[i][0], arr[i][2])
                if q is not None and q.y < arr[i][1]:
                    arr[i] = q[:]
        pts = [Vector(a) for a in arr]
        tip = int(len(pts) * 0.91)
        for seg, mat_i in ((pts[: tip + 1], 0), (pts[tip:], 1)):
            sp = curve.splines.new("POLY")
            sp.points.add(len(seg) - 1)
            for pt, q in zip(sp.points, seg):
                pt.co = (*q, 1.0)
                pt.radius = 1.0 if mat_i == 0 else 1.12
            sp.material_index = mat_i
        # eyelet ring around the exit point, facing out of the hood
        loc, nrm, _, _ = surf_bvhs[1][0].find_nearest(Vector(p))
        disk = bmesh.ops.create_circle(eyelets, cap_ends=True, segments=20, radius=0.0048)
        face = list({f for v in disk["verts"] for f in v.link_faces})
        inset = bmesh.ops.inset_individual(eyelets, faces=face, thickness=0.0021)
        bmesh.ops.delete(eyelets, geom=face, context="FACES_ONLY")
        verts = list(disk["verts"]) + [v for f in inset["faces"] for v in f.verts]
        mat = nrm.to_track_quat("Z", "Y").to_matrix().to_4x4()
        mat.translation = Vector(p) + nrm * 0.0008
        bmesh.ops.transform(eyelets, matrix=mat, verts=list(set(verts)))
        bmesh.ops.remove_doubles(eyelets, verts=eyelets.verts, dist=1e-7)
    em = bpy.data.meshes.new(EYELETS + " | Mesh")
    eyelets.to_mesh(em)
    eyelets.free()
    return curve, em


# --------------------------------------------------------------------------- hoodie D's design, built

# Hoodie D's look rebuilt in this style (main(hoodie="d_style")): longer body, long drawstrings,
# wide kangaroo pocket, drop-shoulder armhole seams and flap pockets on the upper sleeves.
# Colour: leaf green, the Superstar #008 collage ink (#3D7B34, scripts/apply_superstar_008_collage_palette.py)
# the abstract flight uses least - it holds against the white background, sits opposite the pink / red
# ribbons and picks up his green belt (2026-12-03). Linear heather dark / light.
STYLE_D = dict(hem_to=0.50, strings=(0.205, 0.19),
               pocket=dict(zt=0.785, xb=0.148, xt=0.092, opening=(0.40, 0.65), puff=0.004, gape=0.005),
               unworn=True, thick=0.006,
               fleece=("Hoodie | Leaf green fleece", (0.040, 0.165, 0.030), (0.085, 0.290, 0.058)))
DESIGN_CREDIT = ("Design after \"Oversized hoodie\" by Ariss (sketchfab.com/1its_ariss), CC BY 4.0; "
                 "no geometry used")
ARM_S = (0.14, 0.0, 0.895)        # his shoulder joint (right; mirrored for the left)
SEAM_T = 0.10                     # armhole seam, distance from ARM_S along the arm
SLEEVE_POCKET_T = (0.118, 0.212)  # flap pocket along the arm
SLEEVE_POCKET_ARC = 0.62          # half-width around the sleeve (rad)


def arm_frame(s):
    S = np.array(ARM_S) * np.array([s, 1, 1])
    a = np.array(WRIST_NO) * np.array([s, 1, 1]); a /= np.linalg.norm(a)
    top = np.array([-a[2], 0.0, a[0]])                     # perpendicular to the arm, upward
    if top[2] < 0:
        top = -top
    out = top * 0.55 + np.array([0.0, -1.0, 0.0]) * 0.45   # outer-front, where D's flaps sit
    out /= np.linalg.norm(out)
    side = np.cross(a, out)
    return S, a, out, side


def add_armhole_seams(me):
    """Drop-shoulder seam: a sewn groove around each sleeve root."""
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    nrm = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("normal", nrm); nrm = nrm.reshape(-1, 3)
    for s in (1, -1):
        S, a, _, _ = arm_frame(s)
        rel = co - S
        t = rel @ a
        r = np.linalg.norm(rel - np.outer(t, a), axis=1)
        m = (co[:, 0] * s > 0.12) & (r < 0.11)
        g = np.exp(-((t - SEAM_T) / 0.004) ** 2) - 0.4 * np.exp(-((np.abs(t - SEAM_T) - 0.008) / 0.0035) ** 2)
        co[m] -= nrm[m] * (0.003 * g[m])[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def build_sleeve_pockets(hoodie_bvh):
    """Flap pockets on the upper sleeves (hoodie D's detail): a patch laid onto the sleeve by
    rays toward the arm axis, and a flap over its top edge."""
    bm = bmesh.new()

    def lay(S, a, out, side, t, phi, lift):
        rd = out * math.cos(phi) + side * math.sin(phi)
        o = S + a * t + rd * 0.25
        loc, nrm, _, _ = hoodie_bvh.ray_cast(Vector(o), Vector(-rd))
        return None if loc is None else np.array(loc + nrm * lift)

    def patch(S, a, out, side, t0, t1, arc, lift, NU=18, NV=22, bulge=0.0):
        grid = np.zeros((NV, NU, 3))
        for j, v in enumerate(np.linspace(0, 1, NV)):
            for i, u in enumerate(np.linspace(-1, 1, NU)):
                b = bulge * (1 - u * u) * math.sin(math.pi * v)
                q = lay(S, a, out, side, t0 + (t1 - t0) * v, u * arc, lift + b)
                grid[j, i] = q
        vs = [[bm.verts.new(grid[j, i]) for i in range(NU)] for j in range(NV)]
        faces = []
        for j in range(NV - 1):
            for i in range(NU - 1):
                faces.append(bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i])))
        bm.normal_update()
        c = vs[NV // 2][NU // 2]
        if c.normal.dot(Vector(out)) < 0:
            bmesh.ops.reverse_faces(bm, faces=faces)

    for s in (1, -1):
        S, a, out, side = arm_frame(s)
        t0, t1 = SLEEVE_POCKET_T
        patch(S, a, out, side, t0 + 0.012, t1, SLEEVE_POCKET_ARC, 0.0035, bulge=0.003)
        patch(S, a, out, side, t0, t0 + 0.038, SLEEVE_POCKET_ARC + 0.06, 0.0085, NV=10, bulge=0.0025)
    me = bpy.data.meshes.new("Hoodie Sleeve Pockets | Mesh")
    bm.to_mesh(me)
    bm.free()
    write_attr(me, "Rib distance", np.ones(len(me.vertices)))
    write_attr(me, "Rib around", np.zeros((len(me.vertices), 3)), "FLOAT_VECTOR")
    write_attr(me, "Rib count", np.zeros(len(me.vertices)))
    return me


# --------------------------------------------------------------------------- assembly

# --------------------------------------------------------------------------- hoodie D (downloaded)

HOODIE_D_GLB = "//oversized_hoodie_ariss/source/oversized_hoodie.glb"   # relative to this .blend
HOODIE_D_FACES = 120_000          # decimated from 524k
# Hoodie D ("Oversized hoodie" by Ariss, CC BY 4.0, see oversized_hoodie_ariss/provenance.json)
# is modelled ~2 units tall, hood up, arms hanging, as a solid shell (outer and inner wall). Its
# neck hole sits at z 0.39 (front) to 0.50 (back); the hood is cut off with a plane through
# D_NECK_CO tilted to follow that.
D_NECK_CO, D_NECK_NO = (0.0, 0.0, 0.43), (0.0, -0.25, 1.0)   # takes the hood's crossover front too
D_ANCHOR = (0.0, 0.0, 0.43)       # D's neck centre; lands on him at D_NECK_TO
D_SCALE = (0.46, 0.46, 0.332)     # wide/deep vs tall: his torso is short for its width
D_NECK_TO = (0.0, -0.01, 0.995)
D_PIVOT = (0.19, 0.905)           # armhole pivot (|x|, z): beyond it is sleeve
D_ARMPIT = (0.20, 0.85)           # (|x|, z) underarm, where D's relief is faded out
D_KEEP_X = 0.15                   # D is sampled only on its front / back panels (|x| below)
D_HANG = 0.03                     # D may not pull the fabric closer than this to the body
D_EASE = 0.010                    # fabric clearance over the body
D_REACH, D_REACH_IN = 0.045, 0.02  # how far a vertex may move out / in onto D
D_LOWPASS = 14                    # smoothing passes over the relief (~1.5 cm and up survives)
D_SPIKE = 0.003                   # relief steeper than this against its surroundings is dropped


def import_glb_mesh(path):
    """Import a GLB into a throwaway scene and return its meshes joined (world space) as one
    mesh; everything the importer created is removed again."""
    kinds = ("objects", "meshes", "materials", "images", "textures", "cameras", "lights", "collections")
    before = {k: set(getattr(bpy.data, k)) for k in kinds}
    sc = bpy.data.scenes.new("_glb_import")
    bm = bmesh.new()
    try:
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0],
                                       collection=sc.collection):
            bpy.ops.import_scene.gltf(filepath=path)
            dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        for ob in [o for o in bpy.data.objects if o not in before["objects"]]:
            if ob.type != "MESH":
                continue
            tmp = ob.data.copy()
            tmp.transform(ob.evaluated_get(dg).matrix_world)
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        me = bpy.data.meshes.new("_glb_joined")
        bm.to_mesh(me)
        return me
    finally:
        bm.free()
        for k in kinds:
            coll = getattr(bpy.data, k)
            for d in [d for d in coll if d not in before[k]]:
                if d.name != "_glb_joined":
                    coll.remove(d)
        bpy.data.scenes.remove(sc)


def decimated(me, faces):
    sc = bpy.data.scenes.new("_decimate_scene")
    ob = bpy.data.objects.new("_decimate", me)
    sc.collection.objects.link(ob)
    mod = ob.modifiers.new("decimate", "DECIMATE")
    mod.ratio = min(1.0, faces / max(1, len(me.polygons)))
    try:
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.scenes.remove(sc)


def components(bm):
    bm.verts.ensure_lookup_table()
    seen, comps = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                w = e.other_vert(x)
                if w.index not in seen:
                    seen.add(w.index)
                    stack.append(w)
        comps.append(comp)
    return sorted(comps, key=len, reverse=True)


def edge_arrays(bm):
    src, dst = [], []
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        src += [a, b]
        dst += [b, a]
    return np.array(src), np.array(dst)


def d_shape():
    """Hoodie D's front and back panels, hood cut off, scaled onto him; both walls kept (it
    is only used as a surface to project onto)."""
    raw = import_glb_mesh(bpy.path.abspath(HOODIE_D_GLB))
    bm = bm_from(raw)
    bpy.data.meshes.remove(raw)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    tmp = bpy.data.meshes.new("_d_merged")
    bm.to_mesh(tmp)
    bm.free()
    me = decimated(tmp, HOODIE_D_FACES)
    bpy.data.meshes.remove(tmp)
    bm = bm_from(me)
    bpy.data.meshes.remove(me)
    # hood off; drop the floating scraps the cut leaves
    cut(bm, D_NECK_CO, D_NECK_NO)
    comps = components(bm)
    drop = [v for c in comps if len(c) < 0.01 * len(bm.verts) for v in c]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    loose = [e for e in bm.edges if not e.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="EDGES")
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # onto him
    co = coords(bm)
    co = np.stack([co[:, 0] * D_SCALE[0] + D_NECK_TO[0],
                   (co[:, 1] - D_ANCHOR[1]) * D_SCALE[1] + D_NECK_TO[1],
                   (co[:, 2] - D_ANCHOR[2]) * D_SCALE[2] + D_NECK_TO[2]], 1)
    set_coords(bm, co)
    # only the front and back panels are used: D's sleeves are partly fused to its sides and
    # are twice his arm length, so the sides and sleeves keep the fitted shape
    bm.verts.ensure_lookup_table()
    side = [f for f in bm.faces if any(abs(v.co.x) > D_KEEP_X for v in f.verts)]
    bmesh.ops.delete(bm, geom=side, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    return bm


def taubin(co, src, dst, n, weight, iters):
    cnt = np.maximum(np.bincount(src, minlength=n), 1).astype(float)
    for _ in range(iters):
        for lam in (0.5, -0.53):
            avg = np.stack([np.bincount(src, weights=co[dst, i], minlength=n) for i in range(3)], 1)
            co += (lam * weight)[:, None] * (avg / cnt[:, None] - co)
    return co


def sleeve_weight(co):
    """1 on the sleeves (beyond the armhole pivot, below the shoulder), 0 on the body."""
    w = np.zeros(len(co))
    for s in (1, -1):
        px, pz = D_PIVOT
        th = np.degrees(np.arctan2(s * (co[:, 0] - s * px), -(co[:, 2] - pz)))
        ws = smoothstep(4.0, 22.0, th) * (1.0 - smoothstep(95.0, 140.0, th))
        w = np.maximum(w, np.where(co[:, 0] * s > 0, ws, 0.0))
    return w


def hoodie_d_relief(hoodie_me, d_bm, stand_bvh, other_bvhs):
    """Give the fitted hoodie hoodie D's surface: each vertex moves along its normal onto D's
    outer wall (the nearest outward-facing D surface within reach), so the clean, posed
    topology takes D's boxy drop-shoulder body, kangaroo pocket, hem band and folds. The
    sleeves keep their own shape: D's are twice his arm length and do not survive halving."""
    d_bvh = bvh_of(d_bm)
    bm = bm_from(hoodie_me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    co = coords(bm)
    nrm = np.array([v.normal[:] for v in bm.verts])
    n = len(co)
    back, reach = 0.05, 0.12
    off = np.full(n, np.nan)
    for i in range(n):
        nv = Vector(nrm[i])
        o = Vector(co[i]) - nv * back
        best, t_acc = None, 0.0
        for _ in range(8):
            loc, hn, _, dist = d_bvh.ray_cast(o, nv, reach - t_acc)
            if loc is None:
                break
            t_acc += dist
            if hn.dot(nv) > 0.2:
                s_ = t_acc - back
                if best is None or abs(s_) < abs(best):
                    best = s_
            o = loc + nv * 1e-4
            t_acc += 1e-4
        if best is not None and -D_REACH_IN < best < D_REACH:
            off[i] = best
    # D's drawstrings and pocket mouth are fused into its surface; their samples are dropped
    # and filled from the fabric around them
    cords = ((co[:, 1] < -0.02) & (np.abs(co[:, 0]) < 0.12)
             & (co[:, 2] > 0.70) & (co[:, 2] < 0.97))
    off[cords] = np.nan
    src, dst = edge_arrays(bm)
    cnt = np.maximum(np.bincount(src, minlength=n), 1).astype(float)
    # fill misses from neighbours, then take the speckle out
    known = ~np.isnan(off)
    f = np.where(known, off, 0.0)
    for _ in range(40):
        s_sum = np.bincount(src, weights=f[dst] * known[dst], minlength=n)
        k_sum = np.bincount(src, weights=known[dst].astype(float), minlength=n)
        fill = (~known) & (k_sum > 0)
        f[fill] = s_sum[fill] / k_sum[fill]
        known = known | fill
    # narrow spikes and grooves (D's fused drawstrings, pocket mouths, the sleeve roots of a
    # differently posed sleeve) are not fabric relief: replace values far off their 2-ring mean
    for _ in range(6):
        m = f.copy()
        for _ in range(3):
            m = np.bincount(src, weights=m[dst], minlength=n) / cnt
        far = np.abs(f - m) > D_SPIKE
        f[far] = m[far]
    # low-pass: D's silhouette and broad folds, not its seams, pocket mouth or hood edges
    for _ in range(D_LOWPASS):
        f = f + 0.5 * (np.bincount(src, weights=f[dst], minlength=n) / cnt - f)
    # where the built pocket goes on, only D's broadest shape: no dents under the pocket
    pocket = (smoothstep(0.0, -0.05, co[:, 1]) * smoothstep(0.20, 0.13, np.abs(co[:, 0]))
              * smoothstep(0.55, 0.60, co[:, 2]) * smoothstep(0.84, 0.79, co[:, 2]))
    g = f.copy()
    for _ in range(80):
        g = g + 0.5 * (np.bincount(src, weights=g[dst], minlength=n) / cnt - g)
    f = f + pocket * (g - f)
    w = 1.0 - smoothstep(0.02, 0.22, sleeve_weight(co))
    # the neckline stays where the hood is built on it
    top = max(boundary_loops(bm), key=lambda l: co[l][:, 2].mean())
    w *= smoothstep(0.0, 0.06, geodesic(bm, top))
    # D's armpits are stretched by the sleeve swing: keep the fitted shape there
    for s in (1, -1):
        d = np.hypot((co[:, 0] - s * D_ARMPIT[0]) * 1.4, (co[:, 2] - D_ARMPIT[1]) * 0.8)
        w *= smoothstep(0.07, 0.14, d)
    # never closer to what is underneath than the fitted drape: pulling in would print the
    # belt buckle and the pants waistband through
    room = np.zeros(n)
    for i in range(n):
        p = Vector(co[i])
        d = min((p - bvh.find_nearest(p)[0]).length for bvh in [stand_bvh] + [b for b, _ in other_bvhs])
        room[i] = max(0.0, d - D_HANG)
    co = co + nrm * np.maximum(f * w, -room)[:, None]
    # clear the body and pants again, ironing small spikes
    ease = np.full(n, D_EASE)
    for it in range(6):
        if it:
            co = taubin(co, src, dst, n, np.full(n, 0.25), 1)
        push_out(co, stand_bvh, ease)
        for bvh, e in other_bvhs:
            push_out_near(co, bvh, e)
    set_coords(bm, co)
    me = bpy.data.meshes.new(HOODIE + " | Mesh")
    bm.to_mesh(me)
    bm.free()
    return me


def remove_previous():
    for name in (HOODIE, HOOD, POCKET, STRINGS, EYELETS, PANTS, SLEEVE_POCKETS, CLOTHING_EMPTY):
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        data = ob.data
        bpy.data.objects.remove(ob)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)


def place(name, data, parent, coll, mats, thick=None, subdiv=True):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    for m in mats:
        data.materials.append(m)
    if isinstance(data, bpy.types.Mesh):
        for p in data.polygons:
            p.use_smooth = True
        if thick:
            so = ob.modifiers.new("Fabric thickness", "SOLIDIFY")
            so.thickness, so.offset, so.use_rim = thick, -1.0, True
            so.use_quality_normals = True
        if subdiv:
            sd = ob.modifiers.new("Smooth", "SUBSURF")
            sd.levels, sd.render_levels = 1, 2
    return ob


def main(save=False, hoodie="d_style"):
    coll = bpy.data.collections[COLLECTION]
    remove_previous()
    stand = stand_in_mesh()
    sbm = bm_from(stand)
    stand_bvh = bvh_of(sbm)

    style = STYLE_D if hoodie == "d_style" else dict(
        hem_to=HEM_DROP_TO, strings=(0.15, 0.135), pocket={}, unworn=False, thick=HOODIE_THICK,
        fleece=(MAT_FLEECE, (0.235, 0.235, 0.245), (0.36, 0.36, 0.37)))
    hoodie_me, neck_loop = build_hoodie(stand, stand_bvh, hem_to=style["hem_to"], unworn=style["unworn"])
    if hoodie == "d_style":
        add_armhole_seams(hoodie_me)
    pants_me = build_loose_pants(stand, stand_bvh)
    if hoodie == "d":
        d_bm = d_shape()
        pbm = bm_from(pants_me)
        fitted = hoodie_me
        hoodie_me = hoodie_d_relief(fitted, d_bm, stand_bvh, [(bvh_of(pbm), 0.006)])
        bpy.data.meshes.remove(fitted)
        hoodie_me.name = HOODIE + " | Mesh"
        d_bm.free(); pbm.free()
    hbm = bm_from(hoodie_me)
    hoodie_bvh = bvh_of(hbm)
    hood_me = build_hood(neck_loop, hoodie_bvh, stand_bvh)
    pocket_me = build_pocket(hoodie_bvh, hem_to=style["hem_to"], **style["pocket"])
    sleeve_me = build_sleeve_pockets(hoodie_bvh) if hoodie == "d_style" else None
    hood_bm = bm_from(hood_me)
    hood_bvh = bvh_of(hood_bm)
    curve, eyelet_me = build_drawstrings(hood_me, [(hoodie_bvh, 0.0045), (hood_bvh, 0.003)],
                                         length=style["strings"])
    sbm.free(); hbm.free(); hood_bm.free()
    bpy.data.meshes.remove(stand)

    fleece = fleece_material(*style["fleece"])
    for name in (MAT_FLEECE, STYLE_D["fleece"][0]):
        unused = bpy.data.materials.get(name)
        if unused is not None and unused is not fleece and unused.users == 0:
            bpy.data.materials.remove(unused)
    pants_mat = fleece_material(MAT_PANTS, (0.022, 0.026, 0.040), (0.030, 0.035, 0.052), rib=False, sheen=0.3)
    old = bpy.data.materials.get("Pants | Black jogger fleece")
    if old is not None and old.users == 0:
        bpy.data.materials.remove(old)
    cord = simple_material(MAT_CORD, (0.78, 0.76, 0.71), 0.65)
    metal = simple_material(MAT_METAL, (0.78, 0.78, 0.8), 0.28, metal=1.0)

    root = bpy.data.objects.new(CLOTHING_EMPTY, None)
    coll.objects.link(root)
    parent = bpy.data.objects[PARENT]
    root.parent = parent
    root.matrix_parent_inverse = parent.matrix_world.inverted()
    hood_ob = place(HOODIE, hoodie_me, root, coll, [fleece], style["thick"])
    if hoodie == "d":
        hood_ob["credit"] = ("Body shape from \"Oversized hoodie\" by Ariss (sketchfab.com/1its_ariss), "
                             "CC BY 4.0")
    elif hoodie == "d_style":
        hood_ob["credit"] = DESIGN_CREDIT
    place(HOOD, hood_me, root, coll, [fleece], HOOD_THICK)
    place(POCKET, pocket_me, root, coll, [fleece], 0.0025)
    if sleeve_me is not None:
        place(SLEEVE_POCKETS, sleeve_me, root, coll, [fleece], 0.0025)
    place(PANTS, pants_me, root, coll, [pants_mat], PANTS_THICK)
    place(STRINGS, curve, root, coll, [cord, metal])
    eye = place(EYELETS, eyelet_me, root, coll, [metal], subdiv=False)
    so = eye.modifiers.new("Eyelet", "SOLIDIFY")
    so.thickness, so.offset = 0.0013, 0.0
    bev = eye.modifiers.new("Bevel", "BEVEL")
    bev.width, bev.segments = 0.0004, 2
    if save:
        bpy.ops.wm.save_mainfile()
    return {o: len(bpy.data.objects[o].data.vertices) for o in (HOODIE, HOOD, POCKET, PANTS)}


if __name__ == "__main__" and "--" in sys.argv and bpy.app.background:
    main(save="--save" in sys.argv[sys.argv.index("--") + 1:])
