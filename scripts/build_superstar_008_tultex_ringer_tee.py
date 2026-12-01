"""Build assets/products/superstar_008_tultex_ringer_tee.blend: the Tultex 246 Unisex Carolina Fine
Jersey Ringer Tee, Navy / Gold and Vintage White / Rio Red.

Base model: Wearable3D "Comfortable T-Shirt" (BlenderKit, SKU DG100297, royalty-free licence), a
regular-fit men's tee with set-in short sleeves on a ghost-mannequin drape. It is built from
separate pattern pieces (front, back, sleeves, neck band, sleeve and body hem facings, topstitch),
each with an outer and an inner shell. It replaced theVestuário's drop-shoulder oversized tee
(2026-12-01): that garment could not be bent into a set-in ringer, and its shoulders and biceps
read wrong against the S&S references.

What this script does:
  * opens the Shaka Wear cropped-tee asset as the scaffold and keeps its preview studio, world and
    render settings; everything Shaka-specific is removed;
  * appends the Wearable3D tee from the BlenderKit download, packs its jersey normal map, and
    scales it to Danh's Tultex 246 spec: body length from SNP and chest width (laid flat);
  * classifies the pattern pieces and gives the neck band and sleeve-hem pieces the Rib binding
    material; the visible rib cuffs are the last SLEEVE_HEM_IN of each sleeve, from a per-vertex
    distance-to-hem attribute ("Tultex cuff distance") read by the body shader, so the band edge is
    even and crisp at any resolution;
  * builds the colourway palette (object property "Colorway": 0 Navy / Gold, 1 Vintage White /
    Rio Red) with albedos calibrated to the S&S flat-front photos under this file's preview
    (Khronos PBR Neutral, exposure -0.3);
  * prints and stores measurements of the result against the spec.

Run headless (refuses to overwrite unless --force):
    blender -b assets/products/superstar_008_shaka_wear_cropped_tee.blend --factory-startup \
        --python scripts/build_superstar_008_tultex_ringer_tee.py -- --force
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(REPO, "assets", "products", "superstar_008_tultex_ringer_tee.blend")
SOURCE = os.path.join(os.path.expanduser("~"), "blenderkit_data", "models",
                      "comfortable-t-sh_67026203-bcb5-4a47-9015-b06300a51b51",
                      "comfortable-t-shirt_2K_975ced22-2037-4c4a-a757-0dcbf23bd7dd.blend")
SOURCE_OBJECT = "Comfortable T-Shirt"
SOURCE_CREDIT = ("Wearable3D 'Comfortable T-Shirt' (SKU DG100297), BlenderKit asset base "
                 "7b85c649-f1c8-45e9-978b-a88a969d7392, royalty-free licence, 2K download 2026-12-01")
PRODUCT_URL = "https://www.ssactivewear.com/p/tultex/246"
REFERENCES = "references/superstar_008/tultex_246_ringer_tee/"

SCENE = "Superstar #008 | Tultex 246 Ringer Tee"
COLLECTION = "Tultex 246 | Unisex Fine Jersey Ringer Tee"
TEE = "Tultex 246 | Ringer Tee"
PALETTE = "Tultex 246 | Colorway Palette"
BODY_MAT, RIB_MAT, STITCH_MAT = "Tultex 246 | Fine jersey body", "Tultex 246 | Rib binding", "Tultex 246 | Stitching"
CUFF_ATTR = "Tultex cuff distance"
SHAKA_SCENE_KEEP = "Superstar #008 | T-Shirt Asset"
SHAKA_STUDIO = "Preview studio | stays in this file"
INCH = 0.0254

# Danh's Tultex 246 measurements (inches), 2026-11-30.
SPEC = {
    "Front length from SNP": 30, "Back length from SNP": 30.5,
    "Center front length": 26, "Center back length": 29,
    "Chest (2.5 cm below armhole)": 21.5, "Waist (20 cm below armhole)": 21.5,
    "Side seam length": 19, "Hem width": 22.5, "Hem depth": 1,
    "Armhole depth from HPS": 11, "Armhole straight": 10, "Across shoulder": 19,
    "Across front (6 in from SNP)": 17.5, "Across back (6 in from SNP)": 18,
    "Shoulder (excluding neck trim)": 6.25, "Shoulder drop": 1.5,
    "Sleeve length": 9.25, "Bicep (1 in below underarm)": 9.5, "Sleeve opening": 6.75,
    "Sleeve underarm length": 6.5, "Sleeve hem height": 0.8125,
    "Back neck width": 7, "Front neck drop": 4, "Back neck drop": 1.25, "Neck trim height": 0.75,
}
SLEEVE_HEM_IN = SPEC["Sleeve hem height"]

# Colourways: name, S&S sampled body and rib (sRGB, for the record), calibrated linear albedos.
# Calibrated 2026-12-01 against the S&S flat-front photos under this file's preview (Khronos PBR
# Neutral, -0.3), 8-bit renders, medians of lit + shaded pixels:
#   Navy body #252B39 -> #252B39              Gold rib #FDB619 -> #F5BB38 neck / #EEB321 cuff
#   Vintage White #F2EFE8 -> #F4F1EA          Rio Red rib #A01929 -> #A61C2C neck / #981626 cuff
# The gold is held at its first value: pushing it brighter only washes it toward pastel.
# Print ink (last value, linear): sampled from Danh's photos of the printed shirts, not the trim:
# a muted gold #B99C68 on navy and a soft red #B63131 on Vintage White, set relative to the body and
# trim around them (the photos are phone shots): an ochre duller than the rib gold, a red a touch
# lighter than the Rio Red rib.
COLORWAYS = [
    ("Navy / Gold", "#252B39", "#FDB619", (0.01, 0.0128, 0.02), (0.42, 0.2268, 0.0), (0.29, 0.19, 0.07)),
    ("Vintage White / Rio Red", "#F2EFE8", "#A01929", (0.4084, 0.4095, 0.3988), (0.1344, 0.0062, 0.0119), (0.24, 0.016, 0.015)),
]

# Front print: the superstar! wordmark over the star (art from Danh, 008.png, cropped to its bounds).
# Size and placement measured from Danh's photos of the printed shirts: the print is 0.44 of the
# chest width (9.45 in on the 21.5 in chest) and its top sits 2.9 in below the front neck band.
# Vintage distress: procedural speckle that removes ink, "Print distress" 0..1 in the body shader.
PRINT_TEXTURE = "//../../textures/props/superstar_008_ringer_print.png"
PRINT_ASPECT = 3232 / 1454
PRINT_WIDTH_IN = 9.45
PRINT_TOP_BELOW_NECK_IN = 2.9
PRINT_DISTRESS = 0.35
PRINT_UV = "PrintUV"
# Cotton jersey shading. The source material ships Specular IOR Level 1.0 / Roughness 0.685, a satin
# look that turned the navy grey; jersey is near fully rough with low specular and a little sheen.
FABRIC = {"Roughness": 0.95, "Specular IOR Level": 0.284, "Sheen Weight": 0.03}
PREVIEW_VIEW = ("Khronos PBR Neutral", "None")
PREVIEW_EXPOSURE = -0.3
CAMERA_PULLBACK = 1.2


# ------------------------------------------------------------------------------------- scaffold

def remove_ids(ids):
    for idb in list(ids):
        try:
            idb.use_fake_user = False
            idb.user_clear()
        except (AttributeError, ReferenceError):
            pass
        for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                     bpy.data.node_groups, bpy.data.images, bpy.data.collections, bpy.data.scenes):
            if idb in list(coll):
                coll.remove(idb)
                break


def purge():
    for _ in range(3):
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def strip_shaka():
    keep_scene = bpy.data.scenes[SHAKA_SCENE_KEEP]
    studio = bpy.data.collections[SHAKA_STUDIO]
    keep_objs = set(studio.all_objects)
    for s in [s for s in bpy.data.scenes if s is not keep_scene]:
        bpy.data.scenes.remove(s)
    if bpy.context.window:
        bpy.context.window.scene = keep_scene
    for c in [c for c in bpy.data.collections if c is not studio]:
        bpy.data.collections.remove(c)
    remove_ids([o for o in bpy.data.objects if o not in keep_objs])
    keep_mats = {s.material for o in keep_objs for s in o.material_slots if s.material}
    remove_ids([m for m in bpy.data.materials if m not in keep_mats])
    remove_ids(list(bpy.data.node_groups))
    remove_ids([i for i in bpy.data.images if i.name != "Render Result"])
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    purge()
    return keep_scene


# ------------------------------------------------------------------------------------- garment

def loose_parts(me):
    """Label each vertex with its loose part (connected component)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    label = np.full(len(bm.verts), -1, np.int64)
    sizes = []
    for v0 in bm.verts:
        if label[v0.index] >= 0:
            continue
        cid = len(sizes)
        stack = [v0]
        label[v0.index] = cid
        n = 0
        while stack:
            v = stack.pop()
            n += 1
            for e in v.link_edges:
                w = e.other_vert(v)
                if label[w.index] < 0:
                    label[w.index] = cid
                    stack.append(w)
        sizes.append(n)
    boundary = np.zeros(len(bm.verts), bool)
    for e in bm.edges:
        if len(e.link_faces) == 1:
            boundary[e.verts[0].index] = boundary[e.verts[1].index] = True
    bm.free()
    return label, np.array(sizes), boundary


def classify(co, label, sizes):
    """Pattern-piece role per part: body, sleeve, neck (band), sleeve_end (hem facing), hem, small."""
    zmin, zmax = co[:, 2].min(), co[:, 2].max()
    h = zmax - zmin
    xmax = np.abs(co[:, 0]).max()
    roles = {}
    for cid, n in enumerate(sizes):
        pts = co[label == cid]
        zc = (pts[:, 2].mean() - zmin) / h
        xc = abs(pts[:, 0].mean()) / xmax
        if n > 15000:
            roles[cid] = "body"
        elif n > 3000:
            roles[cid] = "sleeve"
        elif zc > .9 and n > 300:
            roles[cid] = "neck"
        elif zc > .55 and xc > .5 and n > 300:
            roles[cid] = "sleeve_end"
        elif zc < .1 and n > 300:
            roles[cid] = "hem"
        else:
            roles[cid] = "small"
    return roles


def append_tee():
    assert os.path.isfile(SOURCE), f"BlenderKit download missing: {SOURCE}"
    with bpy.data.libraries.load(SOURCE, link=False) as (src, dst):
        dst.objects = [SOURCE_OBJECT]
    tee = dst.objects[0]
    for k in list(tee.keys()):
        if k not in ("cycles",):
            del tee[k]                     # BlenderKit bookkeeping; the credit goes on the collection
    return tee


def girth_at(co, label, roles, z, shell_parts):
    """Half girth (laid-flat width) of the body at height z: perimeter of the outer-shell slice."""
    pts = []
    for cid in shell_parts:
        p = co[label == cid]
        p = p[np.abs(p[:, 2] - z) < .004]
        pts.append(p[:, :2])
    p = np.vstack(pts)
    ang = np.arctan2(p[:, 1] - p[:, 1].mean(), p[:, 0] - p[:, 0].mean())
    order = np.argsort(ang)
    bins = np.linspace(-np.pi, np.pi, 145)
    idx = np.digitize(ang[order], bins)
    ring = np.array([p[order][idx == i].mean(0) for i in np.unique(idx)])
    return float(np.linalg.norm(np.diff(np.vstack((ring, ring[:1])), axis=0), axis=1).sum() / 2)


def outer_parts(co, label, roles, role):
    """Of each mirrored pair of shells, the one further from the garment's centre line."""
    parts = [c for c, r in roles.items() if r == role]
    centre = co.mean(0)
    by_shape = {}
    for c in parts:
        p = co[label == c]
        by_shape.setdefault((round(p[:, 0].mean(), 2) > 0, round(p[:, 1].mean() - centre[1], 2) > 0, len(p)), []).append(c)
    outer = []
    for group in by_shape.values():
        outer.append(max(group, key=lambda c: np.linalg.norm((co[label == c] - centre)[:, :2], axis=1).mean()))
    return outer


def fit_to_spec(tee):
    """Uniform-ish scale: Z to the body length from SNP, X/Y to the chest width (laid flat)."""
    me = tee.data
    co = np.array([v.co[:] for v in me.vertices])
    label, sizes, boundary = loose_parts(me)
    roles = classify(co, label, sizes)
    body = [c for c, r in roles.items() if r == "body"]
    sleeves = [c for c, r in roles.items() if r == "sleeve"]
    body_pts = co[np.isin(label, body)]
    hps_z, hem_z = body_pts[:, 2].max(), body_pts[:, 2].min()
    # underarm: lowest sleeve vertex that touches a body panel (the armhole seam's bottom)
    kd = KDTree(len(body_pts))
    for i, p in enumerate(body_pts):
        kd.insert(p, i)
    kd.balance()
    sl = co[np.isin(label, sleeves)]
    near = np.array([kd.find(p)[2] < .004 * (hps_z - hem_z) / .45 for p in sl])
    underarm_z = sl[near, 2].min()
    length_now = (hps_z - hem_z) / INCH
    target_len = (SPEC["Front length from SNP"] + SPEC["Back length from SNP"]) / 2
    sz = target_len / length_now
    chest_now = girth_at(co, label, roles, underarm_z - (2.5 / 2.54) * INCH / sz, outer_parts(co, label, roles, "body")) / INCH
    sxy = SPEC["Chest (2.5 cm below armhole)"] / chest_now
    centre = (co.min(0) + co.max(0)) / 2
    me.transform(Matrix.Diagonal((sxy, sxy, sz, 1.0)) @ Matrix.Translation(-Vector(centre)))
    me.update()
    return {"scale_xy": sxy, "scale_z": sz, "length_before_in": length_now, "chest_before_in": chest_now}


def hem_edge_vertices(co, label, roles, boundary):
    """Sleeve-panel boundary vertices that meet the sleeve-hem facing pieces: the sleeve openings."""
    ends = co[np.isin(label, [c for c, r in roles.items() if r == "sleeve_end"])]
    kd_end = KDTree(len(ends))
    for i, p in enumerate(ends):
        kd_end.insert(p, i)
    kd_end.balance()
    sleeve_mask = np.isin(label, [c for c, r in roles.items() if r == "sleeve"])
    hem_edge = [i for i in np.flatnonzero(sleeve_mask & boundary) if kd_end.find(co[i])[2] < .012]
    assert len(hem_edge) > 50, f"sleeve hem edge not found ({len(hem_edge)} vertices)"
    return np.array(hem_edge), sleeve_mask


def cuff_distance(tee):
    """Per-vertex distance (m) to the sleeve hem edge for the sleeve panels; large elsewhere."""
    me = tee.data
    co = np.array([v.co[:] for v in me.vertices])
    label, sizes, boundary = loose_parts(me)
    roles = classify(co, label, sizes)
    hem_edge, sleeve_mask = hem_edge_vertices(co, label, roles, boundary)
    kd_hem = KDTree(len(hem_edge))
    for j, i in enumerate(hem_edge):
        kd_hem.insert(co[i], j)
    kd_hem.balance()
    dist = np.full(len(co), 1.0, np.float32)
    for i in np.flatnonzero(sleeve_mask):
        dist[i] = kd_hem.find(co[i])[2]
    attr = me.attributes.get(CUFF_ATTR) or me.attributes.new(CUFF_ATTR, "FLOAT", "POINT")
    attr.data.foreach_set("value", dist)
    return label, roles, co, hem_edge


# ------------------------------------------------------------------------------------- materials

def build_palette():
    ng = bpy.data.node_groups.new(PALETTE, "ShaderNodeTree")
    for name in ("Body", "Rib", "Stitch", "Print"):
        ng.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketColor")
    n = ng.nodes
    out = n.new("NodeGroupOutput"); out.location = (900, 0)
    attr = n.new("ShaderNodeAttribute"); attr.location = (-400, 0)
    attr.attribute_type = "OBJECT"; attr.attribute_name = "Colorway"; attr.label = "Object › Colorway"
    pick = n.new("ShaderNodeMath"); pick.location = (-150, 0)
    pick.operation = "GREATER_THAN"; pick.inputs[1].default_value = 0.5
    pick.label = f"= 1 {COLORWAYS[1][0]}"
    ng.links.new(attr.outputs["Fac"], pick.inputs[0])
    (n0, _, _, body0, rib0, ink0), (n1, _, _, body1, rib1, ink1) = COLORWAYS
    rows = {"Body": (body0, body1), "Rib": (rib0, rib1), "Stitch": (body0, body1),   # thread matches the body
            "Print": (ink0, ink1)}
    for r, (socket, (c0, c1)) in enumerate(rows.items()):
        a = n.new("ShaderNodeRGB"); a.location = (150, 300 - r * 260); a.label = f"{n0} {socket}"
        a.outputs[0].default_value = (*c0, 1.0)
        b = n.new("ShaderNodeRGB"); b.location = (150, 180 - r * 260); b.label = f"{n1} {socket}"
        b.outputs[0].default_value = (*c1, 1.0)
        mix = n.new("ShaderNodeMix"); mix.location = (600, 240 - r * 260); mix.data_type = "RGBA"
        ng.links.new(pick.outputs[0], mix.inputs["Factor"])
        ng.links.new(a.outputs[0], mix.inputs[6])
        ng.links.new(b.outputs[0], mix.inputs[7])
        ng.links.new(mix.outputs[2], out.inputs[socket])
    return ng


def build_materials(tee, palette):
    """Body (with the rib-cuff mask), Rib and Stitch materials from the source jersey material:
    its normal map is kept and packed; its diffuse/print textures are dropped for the palette."""
    src = tee.material_slots[0].material
    src["Source material"] = src.name

    def from_source(name, output, normal=True):
        m = src.copy()
        m.name = name
        nt = m.node_tree
        bsdf = next(nd for nd in nt.nodes if nd.bl_idname == "ShaderNodeBsdfPrincipled")
        for nd in [nd for nd in nt.nodes if nd.bl_idname == "ShaderNodeTexImage" and nd.image and "normal" not in nd.image.name.lower()]:
            nt.nodes.remove(nd)
        if not normal:
            for link in list(bsdf.inputs["Normal"].links):
                nt.links.remove(link)
        for k, v in FABRIC.items():
            bsdf.inputs[k].default_value = v
        grp = nt.nodes.new("ShaderNodeGroup"); grp.node_tree = palette
        grp.label = "Colorway (object property)"; grp.location = (bsdf.location.x - 700, bsdf.location.y)
        nt.links.new(grp.outputs[output], bsdf.inputs["Base Color"])
        for nd in nt.nodes:
            if nd.bl_idname == "ShaderNodeTexImage" and nd.image:
                img = nd.image
                if img.packed_file is None:
                    img.filepath = bpy.path.abspath(img.filepath, library=None) if not os.path.isabs(img.filepath) else img.filepath
                    if not os.path.isfile(img.filepath):
                        img.filepath = os.path.join(os.path.dirname(SOURCE), "textures_2k", os.path.basename(img.filepath))
                    img.pack()
                img.name = "Wearable3D DG100297 | jersey normal (2K)"
        return m, nt, bsdf, grp

    body, nt, bsdf, grp = from_source(BODY_MAT, "Body")
    # Rib cuff mask: sleeve vertices within the sleeve hem height of the hem edge take the Rib colour.
    att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_type = "GEOMETRY"; att.attribute_name = CUFF_ATTR
    att.label = "Cuff band | distance to sleeve hem"; att.location = (bsdf.location.x - 900, bsdf.location.y - 300)
    lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = SLEEVE_HEM_IN * INCH
    lt.label = f"Cuff band | within {SLEEVE_HEM_IN} in"; lt.location = (bsdf.location.x - 700, bsdf.location.y - 300)
    nt.links.new(att.outputs["Fac"], lt.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.label = "Cuff band | body or rib"
    mix.location = (bsdf.location.x - 300, bsdf.location.y)
    nt.links.new(lt.outputs[0], mix.inputs["Factor"])
    nt.links.new(grp.outputs["Body"], mix.inputs[6])
    nt.links.new(grp.outputs["Rib"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    add_print(nt, bsdf, grp, mix)

    rib, *_ = from_source(RIB_MAT, "Rib")
    stitch, *_ = from_source(STITCH_MAT, "Stitch", normal=False)
    tee.data.materials.clear()
    for m in (body, rib, stitch):
        tee.data.materials.append(m)
    bpy.data.materials.remove(src)
    return body, rib, stitch


def add_print(nt, bsdf, grp, base_mix):
    """Front print over the body colour: art alpha (PrintUV, clipped) minus a vintage speckle."""
    x, y = bsdf.location.x - 1400, bsdf.location.y + 500

    def node(kind, label, dx, dy, **props):
        nd = nt.nodes.new(kind)
        nd.name = nd.label = f"Print | {label}"
        nd.location = (x + dx, y + dy)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    uv = node("ShaderNodeUVMap", "PrintUV", 0, 0, uv_map=PRINT_UV)
    img = bpy.data.images.load(bpy.path.abspath(PRINT_TEXTURE), check_existing=True)
    img.filepath = PRINT_TEXTURE
    img.name = "Superstar 008 | ringer print art"
    tex = node("ShaderNodeTexImage", "art", 220, 0, image=img, extension="CLIP", interpolation="Cubic")
    nt.links.new(uv.outputs[0], tex.inputs["Vector"])
    # Distress: fine noise in object space; ink is removed where it falls below a threshold that rises
    # with "Print distress" (0 = clean, 1 = heavily worn).
    tc = node("ShaderNodeTexCoord", "coords", 0, -300)
    noise = node("ShaderNodeTexNoise", "speckle", 220, -300)
    noise.inputs["Scale"].default_value = 140.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    amount = node("ShaderNodeValue", "Print distress", 220, -560)
    amount.outputs[0].default_value = PRINT_DISTRESS
    thr = node("ShaderNodeMath", "threshold", 420, -560, operation="MULTIPLY_ADD")
    nt.links.new(amount.outputs[0], thr.inputs[0])
    thr.inputs[1].default_value = 0.22
    thr.inputs[2].default_value = 0.28
    keep = node("ShaderNodeMapRange", "keep ink", 620, -300, interpolation_type="SMOOTHSTEP")
    nt.links.new(noise.outputs["Fac"], keep.inputs["Value"])
    nt.links.new(thr.outputs[0], keep.inputs["From Min"])
    lift = node("ShaderNodeMath", "edge", 620, -560, operation="ADD")
    nt.links.new(thr.outputs[0], lift.inputs[0])
    lift.inputs[1].default_value = 0.04
    nt.links.new(lift.outputs[0], keep.inputs["From Max"])
    ink = node("ShaderNodeMath", "ink coverage", 860, 0, operation="MULTIPLY")
    nt.links.new(tex.outputs["Alpha"], ink.inputs[0])
    nt.links.new(keep.outputs["Result"], ink.inputs[1])
    over = node("ShaderNodeMix", "over body", 1100, 0, data_type="RGBA")
    nt.links.new(ink.outputs[0], over.inputs["Factor"])
    nt.links.new(base_mix.outputs[2], over.inputs[6])
    nt.links.new(grp.outputs["Print"], over.inputs[7])
    nt.links.new(over.outputs[2], bsdf.inputs["Base Color"])


def print_uv(tee, co, label, roles):
    """PrintUV: a straight-on (front) projection of the art onto the front panel's outer shell; every
    other vertex maps outside 0..1, where the clipped texture is transparent."""
    me = tee.data
    centre_y = (co[:, 1].min() + co[:, 1].max()) / 2
    fronts = [c for c in outer_parts(co, label, roles, "body") if co[label == c][:, 1].mean() < centre_y]
    assert len(fronts) == 1, f"front outer shell not unique: {fronts}"
    front = label == fronts[0]
    neck = np.isin(label, [c for c, r in roles.items() if r == "neck"])
    cf = neck & (np.abs(co[:, 0]) < .6 * INCH) & (co[:, 1] < centre_y)
    neck_bottom = co[cf, 2].min()
    w = PRINT_WIDTH_IN * INCH
    h = w / PRINT_ASPECT
    top = neck_bottom - PRINT_TOP_BELOW_NECK_IN * INCH
    uv_v = np.full((len(co), 2), -1.0, np.float32)
    uv_v[front, 0] = (co[front, 0] + w / 2) / w
    uv_v[front, 1] = (co[front, 2] - (top - h)) / h
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    layer = me.uv_layers.get(PRINT_UV) or me.uv_layers.new(name=PRINT_UV, do_init=False)
    layer.data.foreach_set("uv", uv_v[loops].ravel())
    base = me.uv_layers[0]
    me.uv_layers.active = base
    base.active_render = True
    return {"neck_bottom_z": float(neck_bottom), "print_top_z": float(top), "width_m": w, "height_m": h}


def assign_materials(tee, label, roles):
    me = tee.data
    vidx = np.empty(len(me.polygons), np.int64)
    loop_start = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_start", loop_start)
    loops = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", loops)
    vidx[:] = loops[loop_start]
    part = label[vidx]
    role_of = np.array([roles[c] for c in range(len(roles))])[part]
    mat = np.where(np.isin(role_of, ["neck", "sleeve_end"]), 1, np.where(role_of == "small", 2, 0)).astype(np.int32)
    me.polygons.foreach_set("material_index", mat)
    me.update()
    return {r: int((role_of == r).sum()) for r in ("body", "sleeve", "neck", "sleeve_end", "hem", "small")}


# ------------------------------------------------------------------------------------- measure

def measure(tee):
    me = tee.data
    co = np.array([v.co[:] for v in me.vertices])
    label, sizes, boundary = loose_parts(me)
    roles = classify(co, label, sizes)
    body = outer_parts(co, label, roles, "body")
    body_pts = co[np.isin(label, [c for c, r in roles.items() if r == "body"])]
    neck = co[np.isin(label, [c for c, r in roles.items() if r == "neck"])]
    sleeves = [c for c, r in roles.items() if r == "sleeve"]
    hps_z, hem_z = body_pts[:, 2].max(), body_pts[:, 2].min()
    kd = KDTree(len(body_pts))
    for i, p in enumerate(body_pts):
        kd.insert(p, i)
    kd.balance()
    rep = {"Body length from HPS (avg front/back)": (hps_z - hem_z) / INCH}
    sl = co[np.isin(label, sleeves)]
    seam = np.array([kd.find(p)[2] < .004 for p in sl])
    underarm_z = sl[seam, 2].min()
    rep["Armhole depth from HPS"] = (hps_z - underarm_z) / INCH
    rep["Chest (2.5 cm below armhole)"] = girth_at(co, label, roles, underarm_z - 2.5 / 100, body) / INCH
    rep["Waist (20 cm below armhole)"] = girth_at(co, label, roles, underarm_z - .20, body) / INCH
    rep["Hem width"] = girth_at(co, label, roles, hem_z + .5 * INCH, body) / INCH
    # shoulder points: outermost-top of the armhole seam on each side
    tips = []
    for sgn in (-1, 1):
        s = sl[seam & (np.sign(sl[:, 0]) == sgn)]
        tips.append(s[np.argmax(s[:, 2])])
    rep["Across shoulder (straight, 3D)"] = float(np.linalg.norm(tips[0] - tips[1])) / INCH
    rep["Shoulder drop (HPS to shoulder point)"] = (hps_z - np.mean([t[2] for t in tips])) / INCH
    # sleeve: straight from the shoulder point to the farthest point of that sleeve's hem edge
    hem_idx, _ = hem_edge_vertices(co, label, roles, boundary)
    hem = co[hem_idx]
    for sgn, name in ((-1, "right"), (1, "left")):
        tip = tips[0] if sgn == -1 else tips[1]
        edge = hem[np.sign(hem[:, 0]) == sgn]
        rep[f"Sleeve length ({name}, straight)"] = float(np.linalg.norm(edge - tip, axis=1).max()) / INCH
        # opening laid flat = half the hem-ring circumference (ring ordered by angle in its own plane)
        c = edge.mean(0)
        _, _, vt = np.linalg.svd(edge - c)
        ang = np.arctan2((edge - c) @ vt[1], (edge - c) @ vt[0])
        ring = edge[np.argsort(ang)]
        bins = np.linspace(-np.pi, np.pi, 97)
        idx = np.digitize(np.sort(ang), bins)
        ring = np.array([ring[idx == i].mean(0) for i in np.unique(idx)])
        rep[f"Sleeve opening ({name}, laid flat)"] = float(np.linalg.norm(np.diff(np.vstack((ring, ring[:1])), axis=0), axis=1).sum()) / 2 / INCH
    rep["Neck band height (approx)"] = (neck[:, 2].max() - neck[:, 2].min()) / INCH
    return {k: round(float(v), 2) for k, v in rep.items()}


# ------------------------------------------------------------------------------------- build

def build(scene):
    tee = append_tee()
    coll = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(coll)
    coll.objects.link(tee)
    tee.name = TEE
    tee.data.name = f"{TEE} | Mesh (Wearable3D DG100297 base)"
    tee.location = (0, 0, 0)
    tee.rotation_euler = (0, 0, 0)
    tee.scale = (1, 1, 1)
    scale_info = fit_to_spec(tee)
    label, roles, co, hem_edge = cuff_distance(tee)
    placement = print_uv(tee, co, label, roles)
    palette = build_palette()
    build_materials(tee, palette)
    counts = assign_materials(tee, label, roles)
    tee["Colorway"] = 0
    # Library Overrides (scene fly-throughs) only keep a custom property flagged overridable.
    tee.property_overridable_library_set('["Colorway"]', True)
    tee["Colorway values"] = "0 Navy / Gold, 1 Vintage White / Rio Red"
    tee["Base state"] = (f"Wearable3D Comfortable T-Shirt drape, scaled to the Tultex 246 spec "
                         f"(XY x{scale_info['scale_xy']:.3f}, Z x{scale_info['scale_z']:.3f}).")
    tee["Orientation"] = "-Y front, +Z up, centred on the origin. 1 unit = 1 m."

    report = measure(tee)
    coll["Source model"] = SOURCE_CREDIT
    coll["Source file"] = SOURCE
    coll["Product reference"] = PRODUCT_URL
    coll["Product"] = "Tultex 246 Unisex Carolina Fine Jersey Ringer T-Shirt"
    coll["Product fabric"] = "4.5 oz/yd², 100% ring-spun cotton, 30 singles. Contrast rib binding at neck and sleeves."
    coll["Reference images"] = REFERENCES
    coll["Colorways"] = "; ".join(f"{i} {c[0]} (body {c[1]}, rib {c[2]})" for i, c in enumerate(COLORWAYS))
    coll["Measurements (inches)"] = SPEC
    coll["Measured on the model (inches)"] = report
    coll["Front print"] = (f"superstar! wordmark and star ({PRINT_TEXTURE}), {PRINT_WIDTH_IN} in wide, top "
                           f"{PRINT_TOP_BELOW_NECK_IN} in below the front neck band, ink per colourway, "
                           f"distress {PRINT_DISTRESS} (node 'Print | Print distress' in {BODY_MAT})")
    coll["Built by"] = "scripts/build_superstar_008_tultex_ringer_tee.py"
    coll.asset_mark()
    coll.asset_data.author = "Wearable3D (base mesh)"
    coll.asset_data.description = "Tultex 246 ringer tee, Navy/Gold and Vintage White/Rio Red, on the Wearable3D set-in tee."
    for tag in ("Apparel", "T-Shirt", "Ringer", "Tultex 246"):
        coll.asset_data.tags.new(tag)

    t = bpy.data.texts.new("Tultex 246 | Garment Measurement Spec")
    t.use_fake_user = True
    t.write("TULTEX 246 UNISEX CAROLINA FINE JERSEY RINGER TEE\nSUPERSTAR #008\n\n"
            f"Base: {SOURCE_CREDIT}.\n"
            "Scaled to the spec's body length from SNP (Z) and chest width laid flat (X/Y).\n"
            f"Rib binding: neck band and sleeve-hem pieces use the Rib material; visible cuffs are the last {SLEEVE_HEM_IN} in "
            f"of each sleeve (attribute '{CUFF_ATTR}').\n\nSPEC (INCHES, from Danh)\n"
            + "".join(f"{k}: {v:g}\n" for k, v in SPEC.items())
            + "\nMEASURED ON THE MODEL (INCHES)\n" + "".join(f"{k}: {v}\n" for k, v in report.items()))

    scene.name = SCENE
    scene.view_settings.view_transform, scene.view_settings.look = PREVIEW_VIEW
    scene.view_settings.exposure = PREVIEW_EXPOSURE
    cam = bpy.data.objects.get("Studio | Hero Camera")
    if cam:
        scene.camera = cam
        cam.location = cam.location * CAMERA_PULLBACK
    return tee, scale_info, counts, report, len(hem_edge)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    assert bpy.data.filepath.replace("\\", "/").endswith("assets/products/superstar_008_shaka_wear_cropped_tee.blend"), \
        "Open the Shaka Wear asset as the scaffold"
    if os.path.exists(OUT) and "--force" not in argv:
        raise SystemExit(f"{OUT} exists; pass -- --force to rebuild it")
    scene = strip_shaka()
    tee, scale_info, counts, report, hem_n = build(scene)
    purge()
    bpy.ops.wm.save_as_mainfile(filepath=OUT, relative_remap=True, compress=True)
    print("TULTEX BUILD", {"scale": scale_info, "faces_by_role": counts, "hem_edge_vertices": hem_n,
                           "dims_m": [round(v, 4) for v in tee.dimensions],
                           "materials": [m.name for m in tee.data.materials],
                           "images": [(i.name, bool(i.packed_file)) for i in bpy.data.images]})
    for k, v in report.items():
        print(f"  MEASURED {k}: {v}")


if __name__ == "__main__":
    main()
