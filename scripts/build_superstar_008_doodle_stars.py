"""Build assets/props/superstar_008_doodle_stars.blend: hand-drawn doodle stars.

Style from the Superstar moodboard collage
(references/superstar_008/instagram_lwky_brand/2026-09-17_superstar_moodboard/13_overlapping_star_collage.jpg):
flat, poster-bright fills (sunny yellow, cream, bubblegum pink, red-orange, sky blue, black) inside a
wobbly marker outline of a contrasting colour, lopsided five-point stars, a star of nested outlines,
and misregistered stacked outlines. Danh (2026-12-01) asked for a few of these, in varying sizes, as
the background drifters of the abstract flight in place of the small shirts.

Each star is a thin card cut-out (so it still reads when it tumbles edge-on): a slab whose two faces
carry the drawing in layered, slightly raised bands, and whose edge is painted in the outline colour.
The outline is a band of varying width (marker pressure) around a jittered star whose edges bow and
wobble. Origin at the centre, front face toward -Y, flat shading. Materials are flat colour with a
little self-illumination and a faint gouache value grain, so the fills stay poster-flat under the
flight's lighting.

    blender -b --factory-startup --python scripts/build_superstar_008_doodle_stars.py -- [--preview]
    ... -- --calibrate   re-derives the CALIBRATED ink table (paste it into the script)

--preview also renders renders/superstar_008_astro_boy_abstract_flight/reviews/doodle_stars/doodle_stars_preview.png
(the flight's AgX Medium High Contrast view, on white, like the moodboard).
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT_BLEND = os.path.join(REPO, "assets", "props", "superstar_008_doodle_stars.blend")
PREVIEW = os.path.join(REPO, "renders", "superstar_008_astro_boy_abstract_flight", "reviews", "doodle_stars", "doodle_stars_preview.png")
COLLECTION = "Superstar 008 | Doodle stars"
PREFIX = "Doodle star | "

# Colours sampled from the collage (sRGB).
INK = {
    "sunny yellow": "#FDC52C",
    "cream": "#FBF1DF",
    "bubblegum pink": "#F497B4",
    "red-orange": "#EE4F24",
    "brown": "#7A4530",
    "sky blue": "#36A6E6",
    "leaf green": "#5A9E4B",
    "black": "#151313",
}

# name: R (centre to tip, metres), inner ratio, jitter, seed, fill, bands, nested
#   bands: (offset from the drawn line outward in R, width in R, ink, misregistration (dx, dz) in R)
#   nested: (scale, turn in degrees, fill or None, bands) - a smaller star drawn inside
STARS = {
    "Sunny yellow · red-orange line": dict(R=0.80, ratio=0.43, jitter=0.13, seed=11, fill="sunny yellow",
                                         bands=[(0.0, 0.055, "red-orange", (0, 0))]),
    "Cream · red-orange line": dict(R=0.72, ratio=0.40, jitter=0.10, seed=23, fill="cream",
                                   bands=[(0.0, 0.05, "red-orange", (0, 0))]),
    "Red-orange · brown line": dict(R=0.66, ratio=0.41, jitter=0.07, seed=37, fill="red-orange",
                                   bands=[(0.0, 0.045, "brown", (0, 0))]),
    "Nested · black, green, pink": dict(R=0.46, ratio=0.33, jitter=0.08, seed=41, fill="black",
                                       bands=[(0.0, 0.07, "leaf green", (0, 0))],
                                       nested=[(0.5, 4.0, None, [(0.0, 0.06, "leaf green", (0, 0))]),
                                               (0.27, -6.0, "bubblegum pink", [(0.0, 0.07, "black", (0, 0))])]),
    "Echo · pink, stacked lines": dict(R=0.50, ratio=0.42, jitter=0.11, seed=53, fill="bubblegum pink",
                                      bands=[(0.20, 0.07, "sky blue", (0.03, -0.02)),
                                             (0.10, 0.07, "sunny yellow", (-0.015, 0.02)),
                                             (0.0, 0.06, "red-orange", (0, 0))]),
    "Bubblegum · black line": dict(R=0.32, ratio=0.47, jitter=0.12, seed=67, fill="bubblegum pink",
                                  bands=[(0.0, 0.08, "black", (0, 0))]),
    "Yellow · sky-blue line": dict(R=0.30, ratio=0.42, jitter=0.12, seed=79, fill="sunny yellow",
                                  bands=[(0.0, 0.075, "sky blue", (0, 0))]),
}
THICKNESS = 0.035      # x R
LAYER = 0.004          # x R between stacked bands
SUBDIV = 12            # points per star edge


def _lin(hexstr):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(hexstr[k:k + 2], 16) / 255) for k in (1, 3, 5))


# ------------------------------------------------------------------------------------------ shapes

def star_polygon(rnd, ratio, jitter):
    """Lopsided, hand-drawn five-point star in 2D (radius ~1): jittered tips and notches, edges that
    bow and wobble between sharp corners. Counter-clockwise."""
    turn = rnd.uniform(-10, 10)
    corners = []
    for k in range(10):
        tip = k % 2 == 0
        a = math.radians(90 + turn + k * 36 + rnd.uniform(-5, 5) * (1 if tip else 1.4))
        r = (1.0 if tip else ratio) * (1 + rnd.uniform(-jitter, jitter))
        corners.append(Vector((math.cos(a) * r, math.sin(a) * r)))
    pts = []
    for k in range(10):
        a, b = corners[k], corners[(k + 1) % 10]
        d = b - a
        n = Vector((d.y, -d.x)).normalized()           # outward for a CCW polygon
        bow = rnd.uniform(-0.035, 0.03)
        ph1, ph2 = rnd.uniform(0, 6.3), rnd.uniform(0, 6.3)
        for i in range(SUBDIV):
            t = i / SUBDIV
            wob = 0.012 * math.sin(math.pi * t) * (math.sin(2 * math.pi * 1.7 * t + ph1) + 0.6 * math.sin(2 * math.pi * 3.1 * t + ph2))
            pts.append(a + d * t + n * (bow * math.sin(math.pi * t) + wob))
    return pts


def _cross(p, q, r, t):
    """Intersection point of segments pq and rt, or None."""
    d1, d2 = q - p, t - r
    den = d1.x * d2.y - d1.y * d2.x
    if abs(den) < 1e-12:
        return None
    u = ((r.x - p.x) * d2.y - (r.y - p.y) * d2.x) / den
    v = ((r.x - p.x) * d1.y - (r.y - p.y) * d1.x) / den
    return p + d1 * u if 0.0 < u < 1.0 and 0.0 < v < 1.0 else None


def untangle(pts, window=24):
    """Cut out the small loops an offset curve makes where it turns a sharp corner (swallowtails):
    where a segment crosses one up to `window` segments ahead, the points between are replaced by the
    crossing point. Keeps the outline a simple polygon, so its fill triangulates cleanly."""
    pts = list(pts)
    changed = True
    while changed:
        changed = False
        n = len(pts)
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            for k in range(2, min(window, n - 2)):
                j = (i + k) % n
                x = _cross(p, q, pts[j], pts[(j + 1) % n])
                if x is not None:
                    if j > i:
                        pts = pts[:i + 1] + [x] + pts[j + 1:]
                    else:
                        pts = [x] + pts[j + 1:i + 1]
                    changed = True
                    break
            if changed:
                break
    return pts


def offset(pts, dists):
    """Offset a closed CCW polygon outward (negative: inward) by per-vertex distances, mitred, then
    untangled, so sharp tips and notches stay clean."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        e0, e1 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n0, n1 = Vector((e0.y, -e0.x)), Vector((e1.y, -e1.x))
        m = n0 + n1
        if m.length < 1e-6:
            m = n0
        m.normalize()
        miter = 1.0 / max(m.dot(n0), 0.4)
        out.append(p1 + m * dists[i] * miter)
    return untangle(out)


def pressure(rnd, n, width):
    """Marker-pressure line width along the outline."""
    f1, f2, p1, p2 = rnd.uniform(2, 4), rnd.uniform(5, 9), rnd.uniform(0, 6.3), rnd.uniform(0, 6.3)
    return [width * (1 + 0.22 * math.sin(2 * math.pi * f1 * i / n + p1) + 0.1 * math.sin(2 * math.pi * f2 * i / n + p2)) for i in range(n)]


# ------------------------------------------------------------------------------------------ materials

# Linear emission colours that come out at the INK colours through the flight's view transform (AgX,
# Medium High Contrast), from --calibrate. AgX desaturates bright colours (yellow turns beige,
# red-orange salmon), so the inks are driven harder than their sRGB values.
CALIBRATED = {
    "sunny yellow": (0.9123, 0.4909, 0.0079),     # renders #D5A742: AgX's limit for a saturated yellow
    "cream": (4.5767, 3.1965, 1.3835),            # renders #F8EEE0
    "bubblegum pink": (1.8772, 0.1332, 0.5277),   # renders #F299B3
    "red-orange": (1.0446, 0.0542, 0.0132),       # renders #E84F27
    "brown": (0.2027, 0.0807, 0.0521),            # renders #7A4530
    "sky blue": (0.0243, 0.3356, 1.0412),         # renders #5BA0DA (grid search; closest AgX reaches)
    "leaf green": (0.0981, 0.3663, 0.0853),       # renders #5A9E4B
    "black": (0.0160, 0.0127, 0.0130),            # renders #120E0E
}

EMISSION = 0.85        # share of each ink that is self-lit: poster-flat, whatever the scene light
DIFFUSE = 0.35         # share that takes the scene's light, so a tumbling star still shades a little


def ink_material(name):
    mname = f"Doodle ink | {name}"
    m = bpy.data.materials.get(mname)
    if m:
        return m
    m = bpy.data.materials.new(mname)
    nt = m.node_tree
    nt.nodes.clear()
    col = CALIBRATED.get(name, _lin(INK[name]))
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.7
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    bsdf.inputs["Emission Strength"].default_value = 1.0
    # faint gouache grain: value varies a few percent across the card
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 6.0
    rng = nt.nodes.new("ShaderNodeMapRange")
    rng.inputs["To Min"].default_value = 0.95
    rng.inputs["To Max"].default_value = 1.04
    ink = nt.nodes.new("ShaderNodeRGB")
    ink.outputs[0].default_value = (*col, 1.0)
    ink.label = f"Ink · {INK[name]}"
    grain = nt.nodes.new("ShaderNodeMix")
    grain.data_type = "RGBA"
    grain.blend_type = "MULTIPLY"
    grain.inputs["Factor"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], rng.inputs["Value"])
    nt.links.new(ink.outputs[0], grain.inputs["A"])
    nt.links.new(rng.outputs["Result"], grain.inputs["B"])
    shade = {}
    for key, k in (("Base Color", DIFFUSE), ("Emission Color", EMISSION)):
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs["B"].default_value = (k, k, k, 1.0)
        nt.links.new(grain.outputs["Result"], mul.inputs["A"])
        nt.links.new(mul.outputs["Result"], bsdf.inputs[key])
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    m.diffuse_color = (*_lin(INK[name]), 1.0)
    return m


def calibrate(rounds=8):
    """Find, per ink, the linear emission that renders at the ink's sRGB value through AgX Medium High
    Contrast (8-bit PNG readback is sRGB). Prints the CALIBRATED table."""
    import tempfile
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.render.resolution_x, sc.render.resolution_y = 16 * len(INK), 16
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("calibration black")
    sc.world = world
    next(nd for nd in world.node_tree.nodes if nd.bl_idname == "ShaderNodeBackground").inputs["Strength"].default_value = 0.0
    cam = bpy.data.objects.new("cal cam", bpy.data.cameras.new("cal cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = float(len(INK))
    cam.location = (len(INK) / 2, -5, 0)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    names = list(INK)
    target = {n: [int(INK[n][k:k + 2], 16) / 255 for k in (1, 3, 5)] for n in names}
    cur = {n: list(_lin(INK[n])) for n in names}
    ems = {}
    for i, n in enumerate(names):
        me = bpy.data.meshes.new(n)
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.radians(90), 3, "X"))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(n, me)
        ob.location = (i + 0.5, 0, 0)
        sc.collection.objects.link(ob)
        m = bpy.data.materials.new("cal " + n)
        nt = m.node_tree; nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs[0], o.inputs[0])
        me.materials.append(m)
        ems[n] = em
    path = os.path.join(tempfile.gettempdir(), "doodle_calibration.png")

    def measure(values):
        """Render every ink patch with its linear emission in `values`; return sRGB (0..1) per ink."""
        for n in names:
            ems[n].inputs["Color"].default_value = (*values[n], 1.0)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path, check_existing=False)
        px, w = list(img.pixels), img.size[0]
        bpy.data.images.remove(img)
        return {n: [px[((8 * w) + 16 * i + 8) * 4 + c] for c in range(3)] for i, n in enumerate(names)}

    def solve3(A, y):
        """3x3 linear solve (Cramer)."""
        det = lambda M: (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                         + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))
        d = det(A)
        if abs(d) < 1e-12:
            return [0.0, 0.0, 0.0]
        out = []
        for c in range(3):
            M = [row[:] for row in A]
            for r in range(3):
                M[r][c] = y[r]
            out.append(det(M) / d)
        return out

    # Damped Gauss-Newton per ink, in log space (keeps every channel positive); the Jacobian comes
    # from three extra renders per round, each nudging one channel of every ink by 12%.
    for r in range(rounds):
        f0 = measure(cur)
        err = max(abs(f0[n][c] - target[n][c]) for n in names for c in range(3))
        print(f"CALIBRATE round {r}: worst channel error {err * 255:.1f}/255")
        jac = {n: [[0.0] * 3 for _ in range(3)] for n in names}
        for c in range(3):
            nudged = {n: [v * (1.12 if k == c else 1.0) + (1e-3 if k == c else 0.0) for k, v in enumerate(cur[n])] for n in names}
            f1 = measure(nudged)
            for n in names:
                dlog = math.log(nudged[n][c] / cur[n][c])
                for o in range(3):
                    jac[n][o][c] = (f1[n][o] - f0[n][o]) / dlog
        for n in names:
            J = jac[n]
            res = [target[n][o] - f0[n][o] for o in range(3)]
            lam = 0.02
            JtJ = [[sum(J[o][i] * J[o][j] for o in range(3)) + (lam if i == j else 0.0) for j in range(3)] for i in range(3)]
            Jtr = [sum(J[o][i] * res[o] for o in range(3)) for i in range(3)]
            step = solve3(JtJ, Jtr)
            cur[n] = [min(max(cur[n][i] * math.exp(max(min(step[i], 1.0), -1.0)), 1e-4), 50.0) for i in range(3)]
    final = measure(cur)
    for n in names:
        got = "#%02X%02X%02X" % tuple(round(v * 255) for v in final[n])
        print(f"CALIBRATE {n:15s} target {INK[n]} renders {got}")
    print("CALIBRATED = {")
    for n in names:
        print(f'    "{n}": ({cur[n][0]:.4f}, {cur[n][1]:.4f}, {cur[n][2]:.4f}),')
    print("}")


# ------------------------------------------------------------------------------------------ build

def build_star(name, spec):
    rnd = random.Random(spec["seed"])
    R = spec["R"]
    base = star_polygon(rnd, spec["ratio"], spec["jitter"])
    n = len(base)
    me = bpy.data.meshes.new(f"{PREFIX}{name}")
    bm = bmesh.new()
    mats = []

    def mat_index(ink):
        m = ink_material(ink)
        if m not in mats:
            mats.append(m)
        return mats.index(m)

    t = THICKNESS * R / 2

    def to3(p, side, layer):
        y = side * (t + layer * LAYER * R)          # side -1: front (-Y), +1: back
        return Vector((p.x * R, y, p.y * R))

    def poly(loop, side, layer, ink):
        vs = [bm.verts.new(to3(p, side, layer)) for p in loop]
        f = bm.faces.new(vs if side < 0 else list(reversed(vs)))
        f.material_index = mat_index(ink)

    def bands_of(shape, bands, rnd_):
        out = []
        for off, width, ink, (dx, dz) in bands:
            w = pressure(rnd_, len(shape), width)
            shifted = [p + Vector((dx, dz)) for p in shape]
            outer = offset(shifted, [off + wi / 2 for wi in w])
            inner = offset(shifted, [off - wi / 2 for wi in w])
            out.append((outer, inner, ink))
        return out

    main_bands = bands_of(base, spec["bands"], rnd)
    edge_outer = max(main_bands, key=lambda b: sum((p.length for p in b[0])))[0]   # the outermost band
    edge_ink = max(main_bands, key=lambda b: sum((p.length for p in b[0])))[2]

    nested = []
    centre = sum(base, Vector((0.0, 0.0))) / n
    for scale, turn, fill, bands in spec.get("nested", []):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        shape = [centre + Vector(((p - centre).x * c - (p - centre).y * s, (p - centre).x * s + (p - centre).y * c)) * scale for p in base]
        nested.append((shape, fill, bands_of(shape, [(o * scale, w, ink, d) for o, w, ink, d in bands], rnd)))

    # Painter's layering on each face, each layer raised a hair above the last: a band is its outer
    # outline filled in its ink, then its inner outline filled in the colour inside it.
    layers = []
    for outer, inner, ink in main_bands:                          # outermost first
        layers += [(outer, ink), (inner, spec["fill"])]
    for shape, fill, bands in nested:
        inside = fill or spec["fill"]
        if fill and not bands:
            layers.append((shape, fill))
        for outer, inner, ink in bands:
            layers += [(outer, ink), (inner, inside)]
    for side in (-1, 1):
        for layer, (loop, ink) in enumerate(layers):
            poly(loop, side, layer, ink)

    # the card's edge, in the outline colour
    front = [bm.verts.new(to3(p, -1, 0)) for p in edge_outer]
    back = [bm.verts.new(to3(p, 1, 0)) for p in edge_outer]
    ei = mat_index(edge_ink)
    for i in range(len(edge_outer)):
        j = (i + 1) % len(edge_outer)
        f = bm.faces.new([front[i], back[i], back[j], front[j]])
        f.material_index = ei
        f.normal_update()
        mid = (front[i].co + front[j].co) / 2
        if f.normal.dot(Vector((mid.x, 0.0, mid.z))) < 0:      # face outward
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(f"{PREFIX}{name}", me)
    ob["Doodle radius"] = R
    ob["Doodle fill"] = spec["fill"]
    return ob


def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    coll = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(coll)
    x = 0.0
    made = []
    for name, spec in STARS.items():
        ob = build_star(name, spec)
        coll.objects.link(ob)
        ob.location = (x + spec["R"], 0.0, 0.0)
        x += 2 * spec["R"] + 0.25
        made.append(ob)
    # line them up around the origin for the asset browser / preview
    shift = x / 2
    for ob in made:
        ob.location.x -= shift
        ob.asset_mark()
        ob.asset_data.description = "Superstar 008 doodle star (moodboard 13): card cut-out, hand-drawn outline"
    coll["Built by"] = "scripts/build_superstar_008_doodle_stars.py"
    coll["Reference"] = "references/superstar_008/instagram_lwky_brand/2026-09-17_superstar_moodboard/13_overlapping_star_collage.jpg"
    return coll, made, x


def preview(width_m):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.resolution_x, sc.render.resolution_y = 2400, 640
    sc.render.film_transparent = False
    world = bpy.data.worlds.new("Doodle stars | white card")
    sc.world = world
    world.color = (1, 1, 1)
    if hasattr(world, "use_nodes"):
        world.use_nodes = True
    bg = next(nd for nd in world.node_tree.nodes if nd.bl_idname == "ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.92, 0.92, 0.92, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    cam_data = bpy.data.cameras.new("Doodle stars | preview")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = width_m + 0.4
    cam = bpy.data.objects.new("Doodle stars | preview camera", cam_data)
    sc.collection.objects.link(cam)
    cam.location = (0.0, -10.0, 0.0)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    sc.camera = cam
    sun = bpy.data.objects.new("Doodle stars | key", bpy.data.lights.new("Doodle stars | key", "SUN"))
    sun.data.energy = 2.5
    sun.rotation_euler = (math.radians(70), 0.0, math.radians(-25))
    sc.collection.objects.link(sun)
    os.makedirs(os.path.dirname(PREVIEW), exist_ok=True)
    sc.render.filepath = PREVIEW
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    return PREVIEW


def main(argv):
    if "--calibrate" in argv:
        calibrate()
        return
    coll, made, width = build()
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    out = {"stars": [(o.name, round(o.dimensions.x, 2), len(o.data.polygons)) for o in made]}
    if "--preview" in argv:
        out["preview"] = preview(width)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    print("DOODLE STARS", out)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
