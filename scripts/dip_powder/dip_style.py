"""Dip powder ad: shared look, shot table and helpers.

Everything that must stay identical across the ten shots lives here.

Units: 1 Blender unit = one MNS lid radius, about 27.5 mm (scale_length 0.0275).
"""

import json
import math
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier

REPO = Path(__file__).resolve().parents[2]
LIBRARY = REPO / "assets/products/dip_powder.blend"
MOTIFS = REPO / "assets/props/dip_powder_motifs.blend"
NAILS = REPO / "assets/props/dip_powder_nails.blend"
MANICURE = REPO / "assets/props/dip_powder_manicure.blend"
SHADES = ("rose", "midnight", "violet", "tide", "together")     # one little world per shade, and what they share
WORLD = {k: REPO / f"assets/props/dip_powder_world_{k}.blend" for k in (*SHADES, "code", "link")}      # and for shot 10 the gummy code and its company
FONT = REPO / "assets/fonts/StackSansText-Light320.ttf"
TEXTURES = REPO / "textures/products/dip_powder"
SCENES = REPO / "scenes"
FPS = 30

# How each shade looks on screen, as sRGB 0-255. Each is a real shade of that brand.
POWDER = {
    "Pyramid": (200, 150, 148),  # 385 Muted Dusty Rose
    "OPI": (62, 81, 147),        # DPF009 Midnight Mantra
    "DND": (180, 170, 206),      # DC 003 Blue Violet
    "MNS": (0, 124, 162),        # 082 Turquoise Tide
}
# The base colours that get there. The colour view takes a little off everything: dark powders gain it back from the
# light in the clear plastic, the two pale ones start lighter. The glossy nails have softer light, so OPI does too.
PIGMENT = {**POWDER, "Pyramid": (218, 169, 165), "DND": (201, 194, 224)}
# The little worlds and the bright group shots colour the light, so there the powder starts from another base colour.
PIGMENT_IN = {
    1: {"Pyramid": (215, 166, 162), "OPI": (67, 83, 140), "DND": (182, 177, 215), "MNS": (2, 136, 175)},
    2: {"Pyramid": (205, 174, 174)},
    3: {"OPI": (78, 93, 146)},
    4: {"DND": (207, 205, 227)},
    6: {"MNS": (2, 102, 142)},
    9: {"Pyramid": (212, 166, 164), "OPI": (72, 89, 148), "DND": (188, 180, 219), "MNS": (2, 132, 169)},
}
POLISH = {**PIGMENT, "OPI": (75, 95, 167), "DND": (195, 182, 219)}
SHADE = {
    "Pyramid": ("385", "Muted Dusty Rose"),
    "OPI": ("DPF009", "Midnight Mantra"),
    "DND": ("DC 003", "Blue Violet"),
    "MNS": ("082", "Turquoise Tide"),
}
# The mesh gradient behind each shade, sRGB: main, second, third, accent corner, deep side (where the name sits).
BACKDROP = {
    "Pyramid": ((240, 164, 158), (250, 194, 160), (236, 138, 152), (253, 204, 140), (208, 98, 130)),
    "OPI": ((104, 128, 234), (146, 170, 248), (78, 102, 214), (226, 188, 244), (62, 84, 198)),
    "DND": ((188, 164, 238), (214, 184, 244), (164, 144, 232), (250, 186, 222), (132, 104, 212)),
    "MNS": ((72, 192, 194), (132, 222, 208), (44, 168, 184), (196, 240, 212), (16, 130, 156)),
}
# All four shades together, for the opening and the line-up: a pale mix, so the four jars and their worlds carry the colour.
TOGETHER = ((236, 208, 240), (212, 210, 250), (250, 212, 222), (255, 224, 204), (196, 224, 244))
# Behind the gummy code: the same pale mix turned into candy, deep enough to set off the milk-white tile, cool where the raspberry bear is.
CANDY = ((196, 176, 244), (168, 196, 250), (246, 178, 214), (160, 232, 226), (142, 150, 240))
# While time stands still the air behind the burst clears to a pale lagoon with one blush of pink, so the powder is the only strong colour.
# The pink stays below 245: brighter values outweigh the mint around them and leave a white ring where the two meet.
LAGOON = ((190, 236, 230), (224, 248, 240), (150, 218, 218), (244, 216, 231), (112, 198, 206))
# The faint tint of the soft light all round, so the powder keeps its own colour.
GLOW = {"Pyramid": (230, 188, 178), "OPI": (70, 86, 142), "DND": (150, 132, 196), "MNS": (156, 208, 210), "Together": (200, 195, 197)}

# Shot name, first frame, last frame: 1220 frames, 40.7 seconds. The numbers count inside each shot's own file. Every shot kept its first
# frame when shots 2 to 5 and 8 became longer, so these five run past the number the next shot starts with.
SHOTS = {
    1: ("shade_library", 0, 74),
    2: ("pyramid", 75, 164),
    3: ("opi", 135, 224),
    4: ("dnd", 195, 284),
    5: ("mns_twist", 255, 344),
    6: ("powder_burst", 315, 464),
    7: ("nail_dip", 465, 554),
    8: ("glossy_nails", 555, 649),
    9: ("lineup", 630, 719),
    10: ("gummy_code", 720, 1079),                          # how long the code stays up hangs on this last number alone
}


def shot_path(i):
    return SCENES / f"dip_powder_{i:02}_{SHOTS[i][0]}.blend"


def linked(i):
    """The asset files a shot is made of."""
    worlds = {1: SHADES, 2: ("rose",), 3: ("midnight",), 4: ("violet",), 5: ("tide",), 6: ("together",), 8: ("rose", "midnight", "violet", "together"), 9: SHADES, 10: ("code", "link", "together")}.get(i, ())
    return (LIBRARY, *(WORLD[k] for k in worlds), *{7: (NAILS,), 8: (NAILS, MANICURE)}.get(i, ()))


def linear(rgb):
    """sRGB 0-255 to scene-linear."""
    return tuple((c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)


# ---------------------------------------------------------------- scene settings
# How much of each frame the shutter stays open. Loose powder gets a fast shutter, as in real powder
# photography: at 0.4 its grains smear into fur.
SHUTTER = {n: 0.4 for n in SHOTS} | {6: 0.15, 7: 0.2}
# Samples at 4K. In the jar scenes 64 look the same as 128 and save about 40% of the time. Flying powder loses its finest
# grain with 64, and skin could shimmer; there 256 look no better than 128.
SAMPLES = {6: 128, 7: 128, 8: 128}


def apply_style(sc, shot=1):
    """Render, colour and unit settings shared by the library and every shot."""
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.0275
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
    r.fps, r.fps_base = FPS, 1
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "16"
    r.use_motion_blur = True
    r.motion_blur_shutter = SHUTTER[shot]
    r.use_persistent_data = False       # faster when on, but glass can then flash black for a frame when a jar stops turning
    c = sc.cycles
    c.device = "GPU"
    c.samples = SAMPLES.get(shot, 64)
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoising_use_gpu = True        # the same picture; on the processor it takes 11 of the 18 seconds a 4K frame needs
    c.use_light_tree = False          # it undersamples the paned window light and leaves blotches on the walls
    c.max_bounces = 16
    c.diffuse_bounces = 4
    c.glossy_bounces = 16            # light zigzags inside a thick clear base; cut short, it leaves a black crescent
    c.transmission_bounces = 16
    c.transparent_max_bounces = 24
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 6
    v = sc.view_settings
    v.view_transform, v.look, v.exposure = "Khronos PBR Neutral", "None", 0.0


def use_gpu(sc):
    """Turn on the fastest GPU backend this machine has."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            return kind


# ---------------------------------------------------------------- materials
def material(name, color, rough=0.4, metal=0.0, ior=1.47, **sockets):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color[:3], 1)
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color[:3], 1)
    b["Roughness"].default_value = rough
    b["Metallic"].default_value = metal
    b["IOR"].default_value = ior
    for k, v in sockets.items():
        b[k.replace("_", " ")].default_value = v
    return m


def clear_plastic(name="Clear plastic", ior=1.49, tint=(0.985, 0.985, 0.985)):
    """Clear acrylic that refracts for the camera and lets light straight through to the powder.

    Without that second part the powder inside a double-wall jar would be lit only by noisy
    caustic paths. The print on the wall still casts its soft shadow on the powder, as it does on the real jar.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (0.9, 0.95, 1.0, 0.25)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    glass = nt.nodes.new("ShaderNodeBsdfPrincipled")
    glass.inputs["Transmission Weight"].default_value = 1
    glass.inputs["Roughness"].default_value = 0.0
    glass.inputs["IOR"].default_value = ior
    glass.inputs["Base Color"].default_value = (*tint, 1)
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.96, 0.96, 0.96, 1)
    path = nt.nodes.new("ShaderNodeLightPath")
    either = nt.nodes.new("ShaderNodeMath")
    either.operation = "MAXIMUM"
    nt.links.new(path.outputs["Is Shadow Ray"], either.inputs[0])
    nt.links.new(path.outputs["Is Diffuse Ray"], either.inputs[1])
    nt.links.new(either.outputs[0], mix.inputs[0])
    nt.links.new(glass.outputs[0], mix.inputs[1])
    nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    for i, n in enumerate((path, either, glass, clear, mix, out)):
        n.location = (i * 200 - 600, 0)
    return m


def powder(name, rgb, seed=0.0):
    """Ultrafine matte powder: even colour, the faintest grain, never a clump."""
    base = linear(rgb)
    m = material(name, base, rough=1.0, Specular_IOR_Level=0.15)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Subsurface Weight"].default_value = 0.35
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.5)
    b.inputs["Subsurface Scale"].default_value = 0.012
    geo = nt.nodes.new("ShaderNodeTexCoord")
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 260
    grain.inputs["Detail"].default_value = 3
    grain.noise_dimensions = "4D"
    grain.inputs["W"].default_value = seed
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.3, 0.7
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.955, 1.04
    tint = nt.nodes.new("ShaderNodeVectorMath")
    tint.operation = "SCALE"
    tint.inputs[0].default_value = base
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.10
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(geo.outputs["Object"], grain.inputs["Vector"])
    nt.links.new(grain.outputs[0], ramp.inputs["Value"])
    nt.links.new(ramp.outputs[0], tint.inputs["Scale"])
    nt.links.new(tint.outputs[0], b.inputs["Base Color"])
    nt.links.new(grain.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    for i, n in enumerate((geo, grain, ramp, tint, bump)):
        n.location = (i * 180 - 1100, -200)
    return m


def image(path):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    return im


def ink(name, mask, color, rough=0.35, metal=0.0, density=1.0, spread=10):
    """Printed ink: the label's distance mask decides where it is solid."""
    m = material(name, color, rough, metal)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image(TEXTURES / mask)
    tex.interpolation, tex.extension = "Linear", "CLIP"
    edge = nt.nodes.new("ShaderNodeMapRange")
    half = 0.25 / spread
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.5 - half, 0.5 + half
    edge.inputs["To Max"].default_value = density
    nt.links.new(tex.outputs["Color"], edge.inputs["Value"])
    nt.links.new(edge.outputs[0], b.inputs["Alpha"])
    tex.location, edge.location = (-600, 0), (-250, -100)
    return m


# ---------------------------------------------------------------- geometry
def new_object(name, data, collection, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    collection.objects.link(o)
    o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def rounded(path, arc_deg=9.0):
    """Turn corner points [(r, z, fillet[, material])] into segments [(p0, p1, n0, n1, material)] with exact normals.

    Walking the path outward along a base and up a wall puts the material on the left, normals on the right.
    `material` on a corner colours its fillet; the straight run after a corner keeps the last run material.
    """
    pts = [(p[0], p[1]) for p in path]
    fil = [p[2] if len(p) > 2 else 0 for p in path]
    mats = [p[3] if len(p) > 3 else 0 for p in path]
    segs, start = [], np.array(pts[0], float)

    def nrm(d):
        return (d[1], -d[0])

    for i in range(1, len(pts)):
        c = np.array(pts[i], float)
        d0 = c - np.array(pts[i - 1], float)
        L0 = np.hypot(*d0)
        d0 /= L0
        if i == len(pts) - 1 or fil[i] <= 0:
            segs.append((tuple(start), tuple(c), nrm(d0), nrm(d0), 0))
            start = c
            continue
        d1 = np.array(pts[i + 1], float) - c
        L1 = np.hypot(*d1)
        d1 /= L1
        turn = math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0 @ d1)
        if abs(turn) < 1e-4:
            segs.append((tuple(start), tuple(c), nrm(d0), nrm(d0), 0))
            start = c
            continue
        t = min(fil[i] * math.tan(abs(turn) / 2), L0 * 0.49, L1 * 0.49)
        R = t / math.tan(abs(turn) / 2)
        a, b = c - d0 * t, c + d1 * t
        segs.append((tuple(start), tuple(a), nrm(d0), nrm(d0), 0))
        side = 1 if turn > 0 else -1
        centre = a + side * R * np.array((-d0[1], d0[0]))
        n = max(3, int(abs(math.degrees(turn)) / arc_deg))
        prev = a
        a0 = math.atan2(*(a - centre)[::-1])
        for k in range(1, n + 1):
            q = a0 + turn * k / n
            p = centre + R * np.array((cos(q), sin(q)))
            q0 = a0 + turn * (k - 1) / n
            segs.append((tuple(prev), tuple(p), (side * cos(q0), side * sin(q0)), (side * cos(q), side * sin(q)), mats[i]))
            prev = p
        start = b
    return [s for s in segs if np.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]) > 1e-7]


def lathe(name, segs, mats, seg=320, relief=None, relief_rows=(0, 0, 0)):
    """Revolve segments about Z with exact normals. The seam sits at the back (+Y), the label faces -Y.

    relief(theta, z) adds to the radius on near-vertical outer runs inside z0..z1 = relief_rows[:2],
    split into relief_rows[2] rows. theta is 0 at the front and grows toward +X.
    """
    th = 2 * pi * np.arange(seg) / seg - pi
    st, ct, nxt = np.sin(th), np.cos(th), (np.arange(seg) + 1) % seg
    co, count, rows = [], 0, {}
    loops, totals, normals, fmats = [], [], [], []

    def row(r, z, bump):
        nonlocal count
        key = (round(r, 7), round(z, 7), bump)
        if key not in rows:
            if r < 1e-6:
                p = np.array([[0, 0, z]], float)
            else:
                rr = r + (relief(th, z) if bump else 0 * th)
                p = np.stack([rr * st, -rr * ct, np.full(seg, z)], 1)
            co.append(p)
            rows[key] = (count, len(p))
            count += len(p)
        return rows[key]

    def bent(z, r):
        """Normals of the radius field r + relief(theta, z)."""
        e = 1e-4
        dz = (relief(th, z + e) - relief(th, z - e)) / (2 * e)
        dt = (relief(th + e, z) - relief(th - e, z)) / (2 * e)
        n = np.stack([np.ones(seg), -dt / (r + relief(th, z)), -dz], 1)
        n /= np.linalg.norm(n, axis=1)[:, None]
        return np.stack([n[:, 0] * st + n[:, 1] * ct, -n[:, 0] * ct + n[:, 1] * st, n[:, 2]], 1)

    for p0, p1, n0, n1, m in segs:
        runs = [(p0, p1, n0, n1, False)]
        if relief and n0[0] > 0.98 and p1[1] > p0[1] and p0[1] < relief_rows[1] and p1[1] > relief_rows[0]:
            z0, z1 = max(p0[1], relief_rows[0]), min(p1[1], relief_rows[1])
            at = lambda z: p0[0] + (p1[0] - p0[0]) * (z - p0[1]) / (p1[1] - p0[1])
            zs = np.linspace(z0, z1, relief_rows[2] + 1)
            runs = [(p0, (at(z0), z0), n0, n0, False)] if z0 > p0[1] + 1e-7 else []
            runs += [((at(a), a), (at(b), b), n0, n1, True) for a, b in zip(zs, zs[1:])]
            runs += [((at(z1), z1), p1, n1, n1, False)] if z1 < p1[1] - 1e-7 else []
        for q0, q1, m0, m1, bump in runs:
            inside = lambda z: bump and relief_rows[0] < z < relief_rows[1]
            (a, na), (b, nb) = row(*q0, inside(q0[1])), row(*q1, inside(q1[1]))
            if na == nb == 1:
                continue
            flat = lambda n: np.stack([n[0] * st, -n[0] * ct, np.full(seg, n[1])], 1)
            N0, N1 = (bent(q0[1], q0[0]), bent(q1[1], q1[0])) if bump else (flat(m0), flat(m1))
            k = np.arange(seg)
            if na == 1:
                v, n = (np.full(seg, a), b + nxt, b + k), (np.tile((0, 0, m0[1]), (seg, 1)), N1[nxt], N1)
            elif nb == 1:
                v, n = (a + k, a + nxt, np.full(seg, b)), (N0, N0[nxt], np.tile((0, 0, m1[1]), (seg, 1)))
            else:
                v, n = (a + k, a + nxt, b + nxt, b + k), (N0, N0[nxt], N1[nxt], N1)
            loops.append(np.stack(v, 1).ravel())
            normals.append(np.stack(n, 1).reshape(-1, 3))
            totals.append(np.full(seg, len(v)))
            fmats.append(np.full(seg, m))
    co, loops, totals, fmats = np.concatenate(co), np.concatenate(loops), np.concatenate(totals), np.concatenate(fmats)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(totals))
    me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(totals)[:-1]]).astype(np.int32))
    for m in mats if isinstance(mats, (list, tuple)) else [mats]:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", fmats.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(totals), bool))
    me.update(calc_edges=True)
    assert not me.validate(), name
    me.normals_split_custom_set(np.concatenate(normals).tolist())
    me.update()
    return me


def wrap(name, box, radius, mat, offset=0.0012, cols=160, rows=12, uv_box=None):
    """A printed panel on the jar wall. box = (u0, u1, z0, z1), u in arc length; radius(z) is the wall."""
    u0, u1, z0, z1 = box
    U0, U1, V0, V1 = uv_box or box
    verts, normals, uvs = [], [], []
    for j in range(rows + 1):
        z = z0 + (z1 - z0) * j / rows
        r = radius(z) + offset
        for i in range(cols + 1):
            u = u0 + (u1 - u0) * i / cols
            a = u / radius((z0 + z1) / 2)
            verts.append((r * sin(a), -r * cos(a), z))
            normals.append((sin(a), -cos(a), 0))
            uvs.append(((u - U0) / (U1 - U0), (z - V0) / (V1 - V0)))
    W = cols + 1
    faces = [(j * W + i, j * W + i + 1, (j + 1) * W + i + 1, (j + 1) * W + i) for j in range(rows) for i in range(cols)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    layer = me.uv_layers.new(name="Label")
    for p in me.polygons:
        for li in p.loop_indices:
            layer.data[li].uv = uvs[me.loops[li].vertex_index]
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    me.normals_split_custom_set_from_vertices(normals)
    return me


def text_loops(text, font, box, steps=8):
    """Closed outlines of a line of text, fitted to box = (x0, x1, y0, y1)."""
    cu = bpy.data.curves.new("text", "FONT")
    cu.body, cu.font = text, bpy.data.fonts.load(font, check_existing=True)
    o = bpy.data.objects.new("text", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="CURVE")
    loops = []
    for s in o.data.splines:
        q, loop = s.bezier_points, []
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            chord = b.co - a.co
            bow = max(abs(chord.x * (h - a.co).y - chord.y * (h - a.co).x) for h in (a.handle_right, b.handle_left))
            n = steps if bow > 1e-3 * max(chord.length_squared, 1e-9) else 1
            loop += [tuple(v[:2]) for v in interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, n + 1)[:-1]]
        loops.append(np.array(loop))
    old = o.data
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(old)
    lo, hi = np.concatenate(loops).min(0), np.concatenate(loops).max(0)
    return [(p - lo) / (hi - lo) * (box[1] - box[0], box[3] - box[2]) + (box[0], box[2]) for p in loops]


def distance_field(loops, h, pad):
    """Exact signed distance (inside positive, even-odd) to closed outlines on a grid of spacing h."""
    P = [np.asarray(p, float) for p in loops]
    P = [p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 1e-6] for p in P]
    A, B = np.concatenate(P), np.concatenate([np.roll(p, -1, 0) for p in P])
    lo, hi = A.min(0) - pad, A.max(0) + pad
    # an odd offset keeps grid points off the outlines' own coordinates
    x, y = np.arange(lo[0] + h * 0.317, hi[0], h), np.arange(lo[1] + h * 0.411, hi[1], h)
    X, Y = np.meshgrid(x, y)
    best, inside = np.full(X.shape, 1e9), np.zeros(X.shape, bool)
    for (ax, ay), (bx, by) in zip(A, B):
        ex, ey = bx - ax, by - ay
        t = np.clip(((X - ax) * ex + (Y - ay) * ey) / (ex * ex + ey * ey), 0, 1)
        np.minimum(best, (X - ax - t * ex) ** 2 + (Y - ay - t * ey) ** 2, out=best)
        if ay != by:
            inside ^= ((ay > Y) != (by > Y)) & (X < ex * (Y - ay) / ey + ax)
    return x, y, np.where(inside, 1, -1) * np.sqrt(best)


def contour(x, y, F):
    """Zero contour of a grid as points and index pairs (marching squares)."""
    up = F > 0
    H, V = up[:, :-1] != up[:, 1:], up[:-1] != up[1:]
    ih, iv = np.full(H.shape, -1), np.full(V.shape, -1)
    ih[H], iv[V] = np.arange(H.sum()), H.sum() + np.arange(V.sum())
    i, j = np.nonzero(H)
    t = F[i, j] / (F[i, j] - F[i, j + 1])
    P = [np.stack([x[j] + t * (x[j + 1] - x[j]), y[i]], 1)]
    i, j = np.nonzero(V)
    t = F[i, j] / (F[i, j] - F[i + 1, j])
    P.append(np.stack([x[j], y[i] + t * (y[i + 1] - y[i])], 1))
    E = np.stack([ih[:-1], iv[:, :-1], ih[1:], iv[:, 1:]], -1).reshape(-1, 4)
    n = (E >= 0).sum(1)
    pairs = np.sort(E[n == 2], 1)[:, 2:]
    saddle = E[n == 4]
    return np.concatenate(P), np.concatenate([pairs, saddle[:, :2], saddle[:, 2:]])


def emblem(name, loops, mat, fillet, wall, crown, h=0.002, lift=None, slope=None, bend=None):
    """Raised lettering as moulded metal: a fillet up from the lid, a wall, then a rounded crown.

    fillet and crown are (width, height). The outlines sit where the wall is. lift(r) and its slope(r)
    drape the piece over a domed lid; bend wraps it round a jar wall of that radius, with the front at -Y.
    Every normal is exact, so mirror chrome stays clean in close-up.
    """
    (a0, b0), (a1, b1) = fillet, crown
    levels = [(-a0 + a0 * sin(q), b0 * (1 - cos(q)), math.atan2(b0 * sin(q), a0 * cos(q))) for q in np.radians((0, 25, 50, 70, 83))]
    levels += [(a1 * (1 - cos(q)), b0 + wall + b1 * sin(q), math.atan2(b1 * cos(q), a1 * sin(q))) for q in np.radians((7, 18, 30, 42, 54, 66, 78, 90))]
    x, y, S = distance_field(loops, h, a0 + 3 * h)
    gy, gx = np.gradient(S, h)
    pts, edges, lev, count = [], [], [], 0
    for k, (dist, _, _) in enumerate(levels):
        p, e = contour(x, y, S - dist)
        pts.append(p), edges.append(e + count), lev.append(np.full(len(p), k))
        count += len(p)
    if lift or bend:      # extra points across the flat tops so they follow the curve
        i, j = np.nonzero(S[::12, ::12] > levels[-1][0] + 2 * h)
        pts.append(np.stack([x[::12][j], y[::12][i]], 1)), lev.append(np.full(len(i), len(levels) - 1))
    pts, edges, lev = np.concatenate(pts), np.concatenate(edges), np.concatenate(lev)
    out, _, faces, src, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], edges.tolist(), [], 0, 1e-7)
    lev = np.array([lev[q[0]] if q else -1 for q in src])
    P = np.array([v[:] for v in out])
    faces = np.array([f for f in faces if len(f) == 3])
    faces = faces[(lev[faces] > 0).any(1)]      # all three corners on the outer edge means it lies outside the letter
    Z, slant = np.array([q[1] for q in levels])[lev], np.tan(np.minimum([q[2] for q in levels], radians(84)))[lev]
    i, j = np.clip(((P[:, 1] - y[0]) / h).astype(int), 0, len(y) - 2), np.clip(((P[:, 0] - x[0]) / h).astype(int), 0, len(x) - 2)
    v, u = (P[:, 1] - y[i]) / h, (P[:, 0] - x[j]) / h
    g = np.stack([G[i, j] * (1 - u) * (1 - v) + G[i, j + 1] * u * (1 - v) + G[i + 1, j] * (1 - u) * v + G[i + 1, j + 1] * u * v for G in (gx, gy)], 1)
    g *= (slant / np.maximum(np.linalg.norm(g, axis=1), 1e-9))[:, None]
    if lift:
        r = np.maximum(np.hypot(*P.T), 1e-9)
        Z = Z + lift(r)
        g -= P / r[:, None] * slope(r)[:, None]
    N = np.concatenate([-g, np.ones((len(g), 1))], 1)
    N /= np.linalg.norm(N, axis=1)[:, None]
    a, b, c = P[faces[:, 0]], P[faces[:, 1]], P[faces[:, 2]]
    turn = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    faces[turn < 0] = faces[turn < 0][:, ::-1]
    co = np.concatenate([P, Z[:, None]], 1)
    if bend:
        s, c, r = np.sin(P[:, 0] / bend), np.cos(P[:, 0] / bend), bend + Z
        co = np.stack([r * s, -r * c, P[:, 1]], 1)
        N = np.stack([N[:, 0] * c + N[:, 2] * s, N[:, 0] * s - N[:, 2] * c, N[:, 1]], 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(), [], faces.tolist())
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    me.normals_split_custom_set_from_vertices(N.tolist())
    me.update()
    return me


# ---------------------------------------------------------------- animation
def fcurve_of(owner, path, index=-1):
    """The F-curve on an ID's active action, across Blender's layered actions."""
    ad = owner.id_data.animation_data
    act = ad.action
    if hasattr(act, "layers") and len(act.layers):
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                for fc in bag.fcurves if bag else ():
                    if fc.data_path == path and (index < 0 or fc.array_index == index):
                        return fc
    for fc in getattr(act, "fcurves", ()):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            return fc


def curves(owner):
    """Every F-curve on an ID's active action."""
    ad = owner.animation_data
    out = []
    for layer in ad.action.layers if ad and ad.action else ():
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            out += list(bag.fcurves) if bag else []
    return out


def speed_ramp(collection, keys):
    """The shot's one timing control: SPEED_RAMP["source_frame"], keyed on output frames.

    Its slope is the playback speed. Every subject channel reads it through a driver,
    so reshaping this single curve re-times the whole performance. Cameras do not.
    """
    e = bpy.data.objects.new("SPEED_RAMP", None)
    collection.objects.link(e)
    e.empty_display_type = "SINGLE_ARROW"
    e.empty_display_size = 0.6
    e.location = (-4, 3, 0)
    e["source_frame"] = 0.0
    e.id_properties_ui("source_frame").update(description="Performance time. The slope of this curve is the speed: steep is fast, shallow is slow motion.")
    for frame, src in keys:
        e["source_frame"] = float(src)
        e.keyframe_insert('["source_frame"]', frame=frame)
    fc = fcurve_of(e, '["source_frame"]')
    for k in fc.keyframe_points:
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.auto_smoothing = "CONT_ACCEL"
    fc.extrapolation = "LINEAR"
    fc.update()
    return e


def drive(owner, path, ramp, samples, index=-1, interpolation="BEZIER"):
    """Drive a channel from the ramp. samples = [(source_frame, value), ...], stored as an editable response curve."""
    fc = owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = "AVERAGE"
    v = d.variables.new()
    v.name = "source_frame"
    v.targets[0].id = ramp
    v.targets[0].data_path = '["source_frame"]'
    fc.keyframe_points.clear()  # a new driver curve is born with keys at (0, 0) and (1, 1)
    fc.keyframe_points.add(len(samples))
    for k, (x, y) in zip(fc.keyframe_points, samples):
        k.co = (x, y)
        k.interpolation = interpolation
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.extrapolation = "CONSTANT"
    fc.update()
    return fc


def drive_transform(o, ramp, samples):
    """samples = [(source_frame, location, euler_radians, scale or None), ...]"""
    for c in range(3):
        drive(o, "location", ramp, [(s[0], s[1][c]) for s in samples], c)
        drive(o, "rotation_euler", ramp, [(s[0], s[2][c]) for s in samples], c)
        if samples[0][3] is not None:
            drive(o, "scale", ramp, [(s[0], s[3][c] if hasattr(s[3], "__len__") else s[3]) for s in samples], c)


def feathered(L, feather=0.35):
    """Fade an area light toward its edges, the way a real softbox reads in glass and chrome.

    feather is the faded share of its size, or a pair: (across, along).
    """
    L.use_nodes = True
    nt = L.node_tree
    em = next(n for n in nt.nodes if n.type == "EMISSION")
    geo, sep = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Parametric"], sep.inputs[0])
    last = None
    for axis, share in enumerate(feather if hasattr(feather, "__len__") else (feather, feather)):
        tri = nt.nodes.new("ShaderNodeMath")       # 0 at both edges, 0.5 in the middle
        tri.operation = "PINGPONG"
        tri.inputs[1].default_value = 0.5
        fade = nt.nodes.new("ShaderNodeMapRange")
        fade.interpolation_type = "SMOOTHERSTEP"
        fade.inputs["From Max"].default_value = max(share / 2, 1e-3)
        nt.links.new(sep.outputs[axis], tri.inputs[0])
        nt.links.new(tri.outputs[0], fade.inputs["Value"])
        if last:
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            nt.links.new(last, mul.inputs[0])
            nt.links.new(fade.outputs[0], mul.inputs[1])
            last = mul.outputs[0]
        else:
            last = fade.outputs[0]
    nt.links.new(last, em.inputs["Strength"])


def aim(eye, at, roll=0.0):
    q = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    q.rotate_axis("Z", radians(roll))
    return q


def labels():
    return json.loads((TEXTURES / "labels.json").read_text())
