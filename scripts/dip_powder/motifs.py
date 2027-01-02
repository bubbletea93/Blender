"""The objects that float round the jars, one idea per shade, taken from the shade's name.

    Muted Dusty Rose   a satin rose and loose petals
    Midnight Mantra    a hammered silver moon and a ring of 108 beads, the number a mantra is counted on
    Blue Violet        a violet blown from blue-violet glass, and its petals
    Turquoise Tide     a glazed spiral shell and tumbled turquoise

Run by build_motifs.py. Every builder makes its object facing the lens (-Y) and centred on the origin,
about 2 units across (1 unit = 27.5 mm, the MNS lid's radius).
"""

import math
from math import cos, pi, radians, sin

import bmesh
import bpy
import numpy as np

import dip_style as d


def grid(name, P, mat, wrap_u=False, wrap_v=False, collection=None, parent=None):
    """A smooth mesh from an array of points P[i, j]."""
    nu, nv = P.shape[:2]
    i, j = np.meshgrid(np.arange(nu if wrap_u else nu - 1), np.arange(nv if wrap_v else nv - 1), indexing="ij")
    a, b = (i + 1) % nu, (j + 1) % nv
    F = np.stack([i * nv + j, a * nv + j, a * nv + b, i * nv + b], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.from_pydata(P.reshape(-1, 3).tolist(), [], F.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    me.materials.append(mat)
    me.update()
    return d.new_object(name, me, collection, parent)


def thicken(o, t, levels=0):
    m = o.modifiers.new("thickness", "SOLIDIFY")
    m.thickness, m.offset = t, 0
    if levels:
        s = o.modifiers.new("smooth", "SUBSURF")
        s.levels = s.render_levels = levels
    return o


def group(s, name):
    return s.empty(name, size=0.4)


def attribute(me, name, values):
    me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", np.asarray(values, np.float32).ravel())


def nodes(m, *kinds):
    return [m.node_tree.nodes.new("ShaderNode" + k) for k in kinds]


# ---------------------------------------------------------------- Muted Dusty Rose
def satin(name, rgb):
    m = d.material(name, d.linear(rgb), rough=0.38, ior=1.45, Sheen_Weight=0.45, Sheen_Roughness=0.35, Subsurface_Weight=0.35, Subsurface_Scale=0.05)
    q = m.node_tree.nodes["Principled BSDF"].inputs
    q["Sheen Tint"].default_value = (*d.linear((255, 214, 222)), 1)
    q["Anisotropic"].default_value = 0.35
    q["Subsurface Radius"].default_value = (1.0, 0.72, 0.70)       # light comes through a petal without turning it orange; with none its far side looks brown
    return m


def rose(s, rgb, petals=27):
    """Petals set round the axis by the golden angle: shut and tall in the middle, wide, open and rolled at the rim outside."""
    root = group(s, "MOTIF rose")
    mat = satin("Rose satin", rgb)
    rng = np.random.default_rng(3)
    u, v = np.meshgrid(np.linspace(-1, 1, 34), np.linspace(0, 1, 44), indexing="ij")
    dv = 1 / 43
    for k in range(petals):
        t = (k / (petals - 1)) ** 0.9
        long, wide, cup = 0.66 + 0.34 * t, 0.36 + 0.44 * t, 0.22 + 0.62 * t
        base, top, roll = radians(-2 + 46 * t ** 1.5), radians(-16 + 92 * t ** 1.2), radians(20 + 78 * t) * rng.uniform(0.8, 1.2)
        lean = base + (top - base) * v ** 1.4 + roll * np.clip((v - 0.74) / 0.26, 0, 1) ** 2 * (1 - 0.35 * u ** 2)
        r = 0.035 + 0.13 * t + np.cumsum(np.sin(lean), 1) * dv * long
        z = np.cumsum(np.cos(lean), 1) * dv * long
        w = wide * np.sin(pi * (0.10 + 0.80 * v)) ** 0.55 * (1 - 0.10 * np.exp(-((v - 1) / 0.1) ** 2))
        b = np.clip(w * u / cup, -1.9, 1.9)
        out = r - cup * (1 - np.cos(b)) * (1 - 0.45 * t) + 0.09 * t * np.abs(u) ** 4 * v + 0.018 * np.sin(5 * u + 6 * v + k) * v * t
        side = cup * np.sin(b)
        z = z - 0.10 * np.abs(u) ** 3 * v + 0.02 * np.sin(4 * u + k) * v
        a = k * 2.39996 + rng.normal(0, 0.10)
        P = np.stack([out * cos(a) - side * sin(a), 0.42 - z, out * sin(a) + side * cos(a)], -1) * 1.18                # the bloom looks along -Y
        thicken(grid(f"Rose petal {k + 1:02}", P, mat, collection=s.action, parent=root), 0.014, 1)
    return root, mat


def petal(s, mat, name="Petal", size=0.62):
    """A loose petal, rolled along its edge and curling like a ribbon."""
    u, v = np.meshgrid(np.linspace(-1, 1, 40), np.linspace(0, 1, 70), indexing="ij")
    w = 0.44 * np.sin(pi * (0.03 + 0.94 * v) ** 0.80) ** 0.8
    twist = radians(-38) + radians(96) * v
    x, lift = u * w, 0.34 * np.abs(u) ** 2.4 * w
    X, Y = x * np.cos(twist) - lift * np.sin(twist), x * np.sin(twist) + lift * np.cos(twist)
    bend = 1.75 * (v - 0.5)
    P = np.stack([X, Y + 0.62 * (1 - np.cos(bend)), 0.86 * np.sin(bend) + 0.03 * np.sin(6 * u + 3 * v)], -1) * size
    return thicken(grid(name, P, mat, collection=s.action), 0.012, 1)


# ---------------------------------------------------------------- Midnight Mantra
def silver(name="Brushed silver"):
    m = d.material(name, (0.80, 0.82, 0.86), rough=0.24, metal=1.0)
    nt = m.node_tree
    q = nt.nodes["Principled BSDF"].inputs
    co, st, n, r = (nt.nodes.new(k) for k in ("ShaderNodeUVMap", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeMapRange"))
    st.inputs["Scale"].default_value = (2.0, 150.0, 1.0)
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0, 2.0
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = 0.17, 0.36
    nt.links.new(co.outputs[0], st.inputs[0])
    nt.links.new(st.outputs[0], n.inputs["Vector"])
    nt.links.new(n.outputs[0], r.inputs["Value"])
    nt.links.new(r.outputs[0], q["Roughness"])
    return m


def blade(name, mat, s, parent, radius, width, sweep, thick=0.30, taper=0.85, rows=220, ring=48, turn=0.0):
    """An arc in the picture plane that swells in the middle and runs out to points."""
    a, k = np.meshgrid(np.linspace(-1, 1, rows), np.arange(ring) * 2 * pi / ring, indexing="ij")
    w = width / 2 * np.cos(a * pi / 2).clip(1e-4) ** taper
    edge = np.cos(k)
    deep = thick * np.sign(np.sin(k)) * np.abs(np.sin(k)) ** 1.15                             # a soft lens section with a fine edge
    q = radians(turn) + a * radians(sweep) / 2
    R = radius + w * edge
    P = np.stack([R * np.cos(q), w * deep, R * np.sin(q)], -1)
    o = grid(name, P, mat, wrap_v=True, collection=s.action, parent=parent)
    uv = o.data.uv_layers.new(name="UVMap").data
    co = np.stack([a, k / (2 * pi)], -1).reshape(-1, 2)
    for L in o.data.loops:
        uv[L.index].uv = co[L.vertex_index]
    return o


def crescent(s):
    root = group(s, "MOTIF crescent")
    mat = silver()
    o = blade("Crescent", mat, s, root, 1.22, 0.56, 186, thick=0.34, taper=0.95)
    o.location.x = -0.62
    return root, mat


def hammered(mat):
    """Small worn dents over the crescent, the way silver jewellery is beaten, with a few wider craters."""
    nt = mat.node_tree; b = nt.nodes["Principled BSDF"]
    co, small, big, a, c, add, bump = nodes(mat, "TexCoord", "TexVoronoi", "TexVoronoi", "MapRange", "MapRange", "Math", "Bump")
    for n, scale in ((small, 9.0), (big, 3.4)):
        n.feature, n.inputs["Scale"].default_value = "SMOOTH_F1", scale; n.inputs["Smoothness"].default_value = 0.35; nt.links.new(co.outputs["Object"], n.inputs["Vector"])
    for n, src, hi, to in ((a, small, 0.55, 0.35), (c, big, 0.34, 1.0)):
        n.interpolation_type = "SMOOTHERSTEP"; n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = 0.0, hi
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = 0.0, to; nt.links.new(src.outputs["Distance"], n.inputs["Value"])
    add.operation = "ADD"; nt.links.new(a.outputs[0], add.inputs[0]); nt.links.new(c.outputs[0], add.inputs[1])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.30, 0.035
    nt.links.new(add.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = 0.24, 0.62                                # part pearl: catches lamps as well as mirroring
    b.inputs["Base Color"].default_value = (*d.linear((236, 238, 246)), 1)


def beads(s, radius=2.15, bead=0.052):
    root = group(s, "MOTIF beads")
    night = d.material("Midnight bead", d.linear((20, 34, 92)), rough=0.08, ior=1.52, Coat_Weight=1.0, Coat_Roughness=0.03)
    silver = d.material("Silver bead", (0.80, 0.82, 0.86), rough=0.14, metal=1.0)
    def ball(name, mat):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=18, radius=1.0)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(mat)
        return me
    dark, light = ball("Bead, midnight", night), ball("Bead, silver", silver)
    for i in range(108):
        a, big = 2 * pi * i / 108, i % 27 == 0
        o = d.new_object(f"Bead {i + 1:03}", light if i % 3 == 0 else dark, s.action, root, (radius * sin(a), -radius * cos(a), 0))
        o.scale = (bead * (1.75 if big else 1.0),) * 3
    return root


# ---------------------------------------------------------------- Blue Violet
def lilac_glass():
    m = d.material("Lilac glass", d.linear((226, 208, 255)), rough=0.06, ior=1.36, Transmission_Weight=1.0)
    nt = m.node_tree
    q = nt.nodes["Principled BSDF"].inputs
    rim, mix = nt.nodes.new("ShaderNodeLayerWeight"), nt.nodes.new("ShaderNodeMix")
    rim.inputs["Blend"].default_value = 0.42
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value, mix.inputs["B"].default_value = (*d.linear((232, 216, 255)), 1), (*d.linear((104, 108, 236)), 1)
    nt.links.new(rim.outputs["Facing"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], q["Base Color"])
    return m


def violet_petal(mat, s, parent, length, width, cup=0.30, name="Glass petal"):
    u, v = np.meshgrid(np.linspace(-1, 1, 44), np.linspace(0, 1, 56), indexing="ij")
    w = width * (np.sin(pi * v ** 0.86) ** 0.62) * (0.42 + 0.58 * v)
    tip = 1 - 0.055 * np.exp(-(u / 0.32) ** 2) * v ** 6                                       # the notch at the end
    ripple = 0.030 * np.sin(3.2 * u + 5 * v) * v
    P = np.stack([u * w, -cup * length * (v ** 2) * 0.55 + 0.42 * (u * w) ** 2 + ripple, (0.06 + v * tip) * length], -1)
    return thicken(grid(name, P, mat, collection=s.action, parent=parent), 0.035, 1)


def violet(s):
    """Two petals up, two to the sides, a wide one below, and dark honey lines running to a golden throat."""
    root = group(s, "MOTIF violet")
    mat = lilac_glass(); mat.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.90   # a little frost, so the petals catch the light
    for n in mat.node_tree.nodes:
        if n.type == "MIX": n.inputs["A"].default_value, n.inputs["B"].default_value = (*d.linear((190, 180, 255)), 1), (*d.linear((88, 88, 240)), 1)
    nt = mat.node_tree; q = nt.nodes["Principled BSDF"].inputs; was = q["Base Color"].links[0].from_socket
    line, mix = nodes(mat, "Attribute", "Mix"); line.attribute_name, mix.data_type = "line", "RGBA"
    mix.inputs["B"].default_value = (*d.linear((58, 40, 170)), 1)
    nt.links.new(line.outputs["Fac"], mix.inputs["Factor"]); nt.links.new(was, mix.inputs["A"]); nt.links.new(mix.outputs["Result"], q["Base Color"])
    for k, (a, L, W, lines) in enumerate(((22, 1.08, 0.50, 0), (-22, 1.08, 0.50, 0), (98, 1.00, 0.47, 3), (-98, 1.00, 0.47, 3), (180, 1.12, 0.66, 5))):
        o = violet_petal(mat, s, root, L, W, name=f"Glass petal {k + 1}")
        o.rotation_euler = (0, radians(a), 0); o.location.y = (0.05, 0.02, -0.01, -0.01, -0.05)[k]
        u, v = np.meshgrid(np.linspace(-1, 1, 44), np.linspace(0, 1, 56), indexing="ij")
        ink = np.zeros_like(u)
        for j in range(lines):
            at = (j - (lines - 1) / 2) * 0.24
            ink = np.maximum(ink, np.exp(-((u - at * (0.35 + 0.95 * v)) / 0.040) ** 2) * np.clip(1 - v / (0.66 - 0.35 * abs(at)), 0, 1) ** 0.6)
        attribute(o.data, "line", np.clip(ink, 0, 1) * 0.9)
    gold = d.material("Stamen gold", d.linear((240, 190, 84)), rough=0.22, metal=1.0)
    for k in range(17):
        a, r = k * 2.39996, 0.040 * math.sqrt(k)
        me = bpy.data.meshes.new("Stamen"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.030); bm.to_mesh(me); bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(gold)
        d.new_object("Stamen", me, s.action, root, (r * cos(a), -0.12 + 0.9 * r * r, r * sin(a)))
    return root, mat


# ---------------------------------------------------------------- Turquoise Tide
def glaze(name, deep, pale, inner=False):
    """Porcelain glaze: deep colour in the grooves, pale on the ribs and toward the old whorls, a faint pearl on top."""
    m = d.material(name, d.linear(deep), rough=0.22, ior=1.5, Coat_Weight=0.8, Coat_Roughness=0.06, Subsurface_Weight=0.12, Subsurface_Scale=0.05)
    nt = m.node_tree; q = nt.nodes["Principled BSDF"].inputs
    q["Subsurface Radius"].default_value = (0.6, 0.9, 1.0)
    q["Thin Film Thickness"].default_value, q["Thin Film IOR"].default_value = (430 if inner else 330), 1.38
    rib, age, mix, old = nodes(m, "Attribute", "Attribute", "Mix", "Mix")
    rib.attribute_name, age.attribute_name = "rib", "age"
    for x, a, b in ((mix, deep, pale), (old, None, (246, 238, 224))):
        x.data_type = "RGBA"
        if a: x.inputs["A"].default_value = (*d.linear(a), 1)
        x.inputs["B"].default_value = (*d.linear(b), 1)
    nt.links.new(rib.outputs["Fac"], mix.inputs["Factor"]); nt.links.new(mix.outputs["Result"], old.inputs["A"])
    nt.links.new(age.outputs["Fac"], old.inputs["Factor"]); nt.links.new(old.outputs["Result"], q["Base Color"])
    return m


def shell(s, deep=(0, 108, 132), pale=(108, 206, 208), turns=3.15, growth=2.75, ribs=27, size=1.0):
    """An argonaut-like shell: every whorl grows by the same factor, fine ribs run across it and end in a scalloped keel."""
    root = group(s, "MOTIF shell")
    nu, nv = 1500, 120
    b = math.log(growth) / (2 * pi)
    q = np.linspace(-turns * 2 * pi, 0, nu); f = np.linspace(-pi, pi, nv, endpoint=False)
    Q, F = np.meshgrid(q, f, indexing="ij")
    r = np.exp(b * Q)
    k = (growth - 1) / (growth + 1) * 1.04                                           # whorls just overlap
    mouth = np.clip((Q + 1.15) / 1.15, 0, 1) ** 2.2
    wide = 0.60 * (1 + 0.42 * mouth); tall = k * (1 + 0.16 * mouth)
    wave = 0.5 + 0.5 * np.cos(ribs * Q + 0.9 * np.abs(np.sin(F)) * 2.0)              # ribs lean back a little across the side
    wave = wave ** 1.5
    keel = np.exp(-((np.abs(F) - 0.42) / 0.20) ** 2)                                 # two rows of knobs along the outer edge
    fade = np.clip((Q - q[0]) / (1.6 * 2 * pi), 0, 1)                                # the first whorls stay smooth
    bump = fade * (0.034 * wave * (0.35 + 0.65 * np.cos(F / 2)) + 0.075 * keel * wave ** 1.6)
    a = np.sign(np.cos(F)) * np.abs(np.cos(F)) ** 0.92
    R = r * (1 + (tall + bump) * a)
    Y = r * (wide + bump * 0.9) * np.sin(F) * (1 - 0.18 * np.cos(F))                 # narrower toward the outer edge
    P = np.stack([R * np.cos(Q + 0.55), Y, R * np.sin(Q + 0.55)], -1)
    c = (P.reshape(-1, 3).max(0) + P.reshape(-1, 3).min(0)) / 2; c[1] = 0
    P = (P - c) * (2.1 * size / (P[..., 2].max() - P[..., 2].min()))
    mat, pearl = glaze("Shell glaze", deep, pale), glaze("Shell inside", (206, 232, 230), (246, 246, 240), inner=True)
    o = grid("Shell", P, mat, wrap_v=True, collection=s.action, parent=root)
    o.data.flip_normals()                                                            # glaze outside, mother-of-pearl inside
    attribute(o.data, "rib", wave * fade * 0.85 + (1 - fade) * 0.4); attribute(o.data, "age", np.clip(1 - (Q - q[0]) / (1.9 * 2 * pi), 0, 1) ** 1.3)
    o.data.materials.append(pearl)
    t = thicken(o, 0.026 * size, 0).modifiers["thickness"]; t.offset, t.material_offset, t.material_offset_rim = -1, 1, 1
    return root, mat


def stone(s, i, size, rng, mat):
    """A tumbled turquoise pebble."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    cut = rng.normal(0, 1, (13, 3)); cut /= np.linalg.norm(cut, axis=1)[:, None]; depth = rng.uniform(0.62, 1.0, 13)
    k, w, shape = rng.normal(0, 1, (4, 3)) * 1.6, rng.uniform(0, 6.28, 4), np.array((1.0, rng.uniform(0.78, 0.92), rng.uniform(0.66, 0.84)))
    for v in bm.verts:                                                               # worn-down facets: a soft minimum over a few flat cuts
        p = np.array(v.co); r = (np.sum((np.clip(cut @ p, 0, None) / depth) ** 9) + 0.9) ** (-1 / 9)
        v.co = p * shape * r * (1 + 0.018 * float(np.sin(k @ p + w).sum()))
    me = bpy.data.meshes.new(f"Turquoise stone {i}"); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(mat)
    o = d.new_object(f"Turquoise stone {i}", me, s.action); o.scale = (size,) * 3
    return o


def turquoise():
    """Polished turquoise: robin's-egg blue with fine brown-gold matrix veins."""
    m = d.material("Turquoise stone", d.linear((38, 172, 176)), rough=0.24, ior=1.61, Coat_Weight=0.6, Coat_Roughness=0.05, Subsurface_Weight=0.08, Subsurface_Scale=0.03)
    nt = m.node_tree; q = nt.nodes["Principled BSDF"].inputs
    co, warp, add, cell, vein, cloud, tone, mix, info = nodes(m, "TexCoord", "TexNoise", "VectorMath", "TexVoronoi", "MapRange", "TexNoise", "Mix", "Mix", "ObjectInfo")
    warp.inputs["Scale"].default_value, warp.inputs["Detail"].default_value = 2.6, 4.0
    add.operation, cell.feature = "MULTIPLY_ADD", "DISTANCE_TO_EDGE"; add.inputs[1].default_value = (0.62,) * 3
    cell.inputs["Scale"].default_value = 1.35
    vein.interpolation_type = "SMOOTHSTEP"; vein.inputs["From Min"].default_value, vein.inputs["From Max"].default_value = 0.004, 0.034
    vein.inputs["To Min"].default_value, vein.inputs["To Max"].default_value = 0.0, 1.0
    cloud.inputs["Scale"].default_value = 1.7
    tone.data_type = mix.data_type = "RGBA"
    tone.inputs["A"].default_value, tone.inputs["B"].default_value = (*d.linear((22, 148, 160)), 1), (*d.linear((92, 206, 200)), 1)
    mix.inputs["A"].default_value = (*d.linear((104, 74, 46)), 1)
    nt.links.new(co.outputs["Object"], warp.inputs["Vector"]); nt.links.new(warp.outputs["Color"], add.inputs[0]); nt.links.new(co.outputs["Object"], add.inputs[2])
    nt.links.new(add.outputs[0], cell.inputs["Vector"]); nt.links.new(cell.outputs["Distance"], vein.inputs["Value"])
    nt.links.new(add.outputs[0], cloud.inputs["Vector"]); nt.links.new(cloud.outputs[0], tone.inputs["Factor"])
    nt.links.new(tone.outputs["Result"], mix.inputs["B"]); nt.links.new(vein.outputs[0], mix.inputs["Factor"]); nt.links.new(mix.outputs["Result"], q["Base Color"])
    return m
