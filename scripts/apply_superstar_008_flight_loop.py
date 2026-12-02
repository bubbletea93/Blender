"""Seamless loop for scenes/superstar_008_astro_boy_abstract_flight.blend: the world wraps through the star.

Danh (2026-12-02): the flight should loop so viewers can hardly tell where it starts and ends - the
beginning should start from the end and the end should be the beginning, adding assets where needed.
A dissolve between the end and the start was not it; the scene itself now wraps around.

Frames are animation frames (24 fps, = Landscape frames); Portrait's time remap scales them.
The loop is CUT..END (Landscape 648-1471, Portrait 810-1839): Astro Boy turns into the black star,
the camera passes through it (~f1467), and the frame after END is CUT. DELTA = END + 1 - CUT frames,
and the Flight Path travels DELTA_POS (about 110 m down -Y) over them.

  * Beyond the star is the opening. Every rendered world-space object (ribbons, banks, arcs, flecks,
    the star and moon themselves) gets a copy moved DELTA_POS on (parented to the empty
    "Loop wrap | after the star") whose animation runs DELTA frames late, so it is in the state the
    original is in at the start.
  * The star is a portal. Its opening is a hidden outline ("Loop wrap | portal opening", under the
    star) running down the middle of its outer ring, so the ring covers where the two worlds meet.
    A geometry-nodes modifier ("Loop wrap | portal clip", first on every copy and on every original
    world object but the star) follows the line from each point to the scene's active camera to
    where it crosses the star's plane, and stores PORTAL_ATTR = max(distance outside the opening
    there, distance in front of the plane): a copy shows where it is < 0 (beyond the star, seen
    through the opening), an original where it is > 0 (the value is negated on originals). Their
    materials turn transparent where it is > 0 (interpolated across faces, so the edge is cut
    per pixel, not per vertex), and faces hidden at every corner are deleted. On the approach the
    star hangs on the end's world (white, speckles, the Crown) with the opening's world inside it;
    once the camera is through, only the opening's world is there.
  * Behind the start is the star. The star (its reliefs, grains and two lights, under its moon) is
    copied DELTA_POS back with its animation DELTA frames early ("Loop wrap | before the start"), so at
    CUT Astro Boy has just come through it: the same light on him and the same star behind the lens.
  * Everything that travels with the camera (children of the Flight Path) hands over to the start.
    Persistent things - the Flight Path itself (offset by DELTA_POS), the chase cameras, the
    character lights, the Crown and Basin ribbons, every curve on them, their shape keys - ease over
    EASE frames into exactly what they do DELTA frames earlier, matching for the last HOLD frames
    (per-frame keys). Astro Boy's pose (every bone and the fist / Focus sliders, a mix of NLA tracks)
    is sampled, blended and baked into a top NLA track "Loop seam". Transient passers (star drifters,
    ringer and tee passes: scale 0 outside their pass) still on screen at CUT get a copy DELTA frames
    late, so they come in from the distance before the end; any still on at END, one DELTA early.
  * The marbling. The ink materials evolve their Noise W over the whole timeline; each animated noise
    gets a twin running DELTA frames late, and a seam value cross-fades to it over MAT_EASE frames.
  * The jet shimmer (sin / cos of the frame on the rocket exhaust shape keys) is tuned by under 1% so
    it repeats every DELTA frames.
  * No ending: the compositor's lavender fade stays at 0. The scenes render CUT..END.

Everything is stored ("Loop wrap originals" on the Landscape scene, "Loop wrap copy" on what it
makes); --remove restores it exactly. Re-running replaces it. Run it LAST, after every other
superstar_008 flight script (they rebuild what it copies or blends, e.g. the drifters' builder
deletes their copies), and again after any change to the animation.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/apply_superstar_008_flight_loop.py -- [--remove] [--save]
or main([...]) from the open file.
"""

import json
import math
import re
import sys

import bpy
from mathutils import Matrix, Vector

SCENES = ("Abstract Flight • Landscape", "Abstract Flight • Portrait")
CUT = 648                 # first frame of the loop
END = 1471                # last frame: the camera is just through the star
DELTA = END + 1 - CUT
EASE = 48                 # frames over which the camera-borne world eases into the start
HOLD = 6                  # ...matching exactly for the last HOLD frames
MAT_EASE = 72             # frames over which the marbling cross-fades to its start state
PAD = 2                   # baked past END for motion blur and Portrait's sub-frames
FLIGHT = "Flight Path"
RIG = "AstroBoy_Rig"
PORTAL = "Superstar • dimensional aperture"
TAG = "Loop wrap | "
COPY = "Loop wrap copy"
CLIP = TAG + "portal clip"
AFTER, BEFORE = TAG + "after the star", TAG + "before the start"
HOLDER = "08  Loop wrap"
OPENING = TAG + "portal opening"
RING = "Star • outer printed relief"
OPENING_RADIUS = 600.0    # metres: the disc reaches past anything the approach can see around the star
OPENING_BINS = 720
PORTAL_ATTR = "loop_portal"
TRACK = "Loop seam"
ACTION = "Astro Boy • Loop seam"
LAVENDER = 'nodes["Mix"].inputs[0].default_value'
SEAM_NODE = TAG + "seam"
MARK = "Loop | "
STORE = "Loop wrap originals"
OLD_STORE = "Flight loop originals"        # the earlier dissolve version of this script


# ------------------------------------------------------------------------------------------ helpers

def _smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def _weight(t, ease=EASE):
    return _smooth((t - (END + 1 - HOLD - ease)) / ease)


def _window(ease=EASE):
    return range(END + 1 - HOLD - ease, END + PAD + 1)


def _channelbag(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return None
    for layer in ad.action.layers:
        for strip in layer.strips:
            cb = strip.channelbag(ad.action_slot)
            if cb:
                return cb
    return None


def _all_fcurves(action):
    return [fc for l in action.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]


def _keys(fc):
    return [[k.co.x, k.co.y, k.interpolation, k.handle_left_type, k.handle_right_type,
             k.handle_left.x, k.handle_left.y, k.handle_right.x, k.handle_right.y] for k in fc.keyframe_points]


def _set_keys(fc, keys):
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(keys))
    for k, (x, y, interp, hlt, hrt, hlx, hly, hrx, hry) in zip(fc.keyframe_points, keys):
        k.co = (x, y)
        k.interpolation = interp
        k.handle_left_type, k.handle_right_type = hlt, hrt
        k.handle_left, k.handle_right = (hlx, hly), (hrx, hry)
    fc.update()


KINDS = {"OBJECT": "objects", "CAMERA": "cameras", "LIGHT": "lights", "KEY": "shape_keys", "MESH": "meshes"}


def _kind(idb):
    for t, k in ((bpy.types.Object, "OBJECT"), (bpy.types.Camera, "CAMERA"), (bpy.types.Light, "LIGHT"),
                 (bpy.types.Key, "KEY"), (bpy.types.Mesh, "MESH")):
        if isinstance(idb, t):
            return k
    raise TypeError(idb)


def _descendants(o):
    return [o] + list(o.children_recursive)


def _rendered(o):
    return any(o.name in s.view_layers[0].objects for s in map(bpy.data.scenes.get, SCENES)) and not o.hide_render


def _shift_action(action, d):
    new = action.copy()
    new[COPY] = d
    for fc in _all_fcurves(new):
        for k in fc.keyframe_points:
            k.co.x += d
            k.handle_left.x += d
            k.handle_right.x += d
        fc.update()
    return new


def _retime(idb, d):
    """Give idb (a copy) its own copy of its action, d frames later."""
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return
    slot_id = ad.action_slot.identifier if ad.action_slot else None
    ad.action = _shift_action(ad.action, d)
    if slot_id:
        ad.action_slot = next(s for s in ad.action.slots if s.identifier == slot_id)


def _flight(f):
    land = bpy.data.scenes[SCENES[0]]
    land.frame_set(f)
    return bpy.data.objects[FLIGHT].evaluated_get(land.view_layers[0].depsgraph).matrix_world.translation.copy()


# ------------------------------------------------------------------------------------------ the clip

def _clip_group():
    """Store PORTAL_ATTR (see the module docstring) and delete what it hides at every corner."""
    ng = bpy.data.node_groups.get(CLIP)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(CLIP, "GeometryNodeTree")
    ng.is_modifier = True
    for name, kind in (("Geometry", "NodeSocketGeometry"), ("Keep beyond", "NodeSocketBool"),
                       ("Opening", "NodeSocketObject")):
        ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes.new, ng.links.new

    def fm(op, a, b=None, c=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def vmath(op, a, b=None):
        n = N("ShaderNodeVectorMath")
        n.operation = op
        L(a, n.inputs[0])
        if b is not None:
            scale = n.inputs["Scale"] if op == "SCALE" else None
            if isinstance(b, (int, float)):
                scale.default_value = b
            else:
                L(b, scale if scale is not None else n.inputs[1])
        return n.outputs["Value" if op in ("LENGTH", "DOT_PRODUCT") else "Vector"]

    def xyz(v):
        n = N("ShaderNodeSeparateXYZ")
        L(v, n.inputs[0])
        return n.outputs

    gi, go = N("NodeGroupInput"), N("NodeGroupOutput")
    # star space: the opening object's space (plane y = 0, -y beyond, the opening centred on its origin)
    me, me_info = N("GeometryNodeSelfObject"), N("GeometryNodeObjectInfo")
    op_info, cam, cam_info = N("GeometryNodeObjectInfo"), N("GeometryNodeInputActiveCamera"), N("GeometryNodeObjectInfo")
    me_info.transform_space = op_info.transform_space = cam_info.transform_space = "ORIGINAL"
    L(me.outputs[0], me_info.inputs["Object"])
    L(gi.outputs["Opening"], op_info.inputs["Object"])
    L(cam.outputs[0], cam_info.inputs["Object"])
    inv, mul = N("FunctionNodeInvertMatrix"), N("FunctionNodeMatrixMultiply")
    L(op_info.outputs["Transform"], inv.inputs[0])
    L(inv.outputs[0], mul.inputs[0])
    L(me_info.outputs["Transform"], mul.inputs[1])
    pos, tp, tc = N("GeometryNodeInputPosition"), N("FunctionNodeTransformPoint"), N("FunctionNodeTransformPoint")
    L(pos.outputs[0], tp.inputs["Vector"])
    L(mul.outputs[0], tp.inputs["Transform"])
    L(cam_info.outputs["Location"], tc.inputs["Vector"])
    L(inv.outputs[0], tc.inputs["Transform"])
    P, C = tp.outputs[0], tc.outputs[0]
    py, cy = xyz(P)[1], xyz(C)[1]
    # where the line from the point to the camera crosses the plane
    den = fm("SUBTRACT", py, cy)
    den = fm("ADD", den, fm("MULTIPLY", fm("COMPARE", den, 0.0, 1e-6), 1e-6))
    t = fm("DIVIDE", py, den)
    X = vmath("ADD", P, vmath("SCALE", vmath("SUBTRACT", C, P), t))
    xs = xyz(X)
    # the opening's radius at that angle: its inner ring, vertex 2 * bin
    ang = fm("ARCTAN2", xs[2], xs[0])
    b = fm("FLOOR", fm("MULTIPLY", fm("ADD", ang, math.pi), OPENING_BINS / (2 * math.pi)))
    b = fm("MINIMUM", fm("MAXIMUM", b, 0.0), OPENING_BINS - 1)
    samp = N("GeometryNodeSampleIndex")
    samp.data_type, samp.domain = "FLOAT_VECTOR", "POINT"
    pos2 = N("GeometryNodeInputPosition")
    L(op_info.outputs["Geometry"], samp.inputs["Geometry"])
    L(pos2.outputs[0], samp.inputs["Value"])
    f2i = N("FunctionNodeFloatToInt")
    f2i.rounding_mode = "ROUND"
    L(fm("MULTIPLY", b, 2.0), f2i.inputs[0])
    L(f2i.outputs[0], samp.inputs["Index"])
    flat = N("ShaderNodeCombineXYZ")
    L(xs[0], flat.inputs[0])
    L(xs[2], flat.inputs[2])
    d = fm("SUBTRACT", vmath("LENGTH", flat.outputs[0]), vmath("LENGTH", samp.outputs[0]))
    # camera through the plane: everything beyond is seen through the opening
    sw = N("GeometryNodeSwitch")
    sw.input_type = "FLOAT"
    L(fm("GREATER_THAN", cy, 0.0), sw.inputs["Switch"])
    sw.inputs["False"].default_value = -1000.0
    L(fm("MINIMUM", fm("MAXIMUM", d, -50.0), 50.0), sw.inputs["True"])
    u = fm("MAXIMUM", sw.outputs[0], py)                  # > 0: hidden on a copy
    sign = N("GeometryNodeSwitch")
    sign.input_type = "FLOAT"
    sign.inputs["False"].default_value, sign.inputs["True"].default_value = -1.0, 1.0
    L(gi.outputs["Keep beyond"], sign.inputs["Switch"])
    val = fm("MULTIPLY", u, sign.outputs[0])              # > 0: hidden on this object
    st_p, st_i = N("GeometryNodeStoreNamedAttribute"), N("GeometryNodeStoreNamedAttribute")
    for st, dom in ((st_p, "POINT"), (st_i, "INSTANCE")):
        st.data_type, st.domain = "FLOAT", dom
        st.inputs["Name"].default_value = PORTAL_ATTR
        L(val, st.inputs["Value"])
    L(gi.outputs["Geometry"], st_p.inputs["Geometry"])
    L(st_p.outputs[0], st_i.inputs["Geometry"])
    # delete: faces hidden at every corner; points / curve points / instances hidden
    read = N("GeometryNodeInputNamedAttribute")
    read.data_type = "FLOAT"
    read.inputs["Name"].default_value = PORTAL_ATTR
    hidden = fm("GREATER_THAN", read.outputs[0], 0.0)
    corners = N("GeometryNodeFieldOnDomain")
    corners.domain, corners.data_type = "POINT", "FLOAT"
    L(hidden, corners.inputs[0])
    sep = N("GeometryNodeSeparateComponents")
    L(st_i.outputs[0], sep.inputs[0])
    del_f = N("GeometryNodeDeleteGeometry")
    del_f.domain = "FACE"
    L(sep.outputs["Mesh"], del_f.inputs["Geometry"])
    L(fm("GREATER_THAN", corners.outputs[0], 0.9999), del_f.inputs["Selection"])
    join = N("GeometryNodeJoinGeometry")
    L(del_f.outputs[0], join.inputs[0])
    for comp, dom in (("Curve", "POINT"), ("Point Cloud", "POINT"), ("Instances", "INSTANCE")):
        dl = N("GeometryNodeDeleteGeometry")
        dl.domain = dom
        L(sep.outputs[comp], dl.inputs["Geometry"])
        L(hidden, dl.inputs["Selection"])
        L(dl.outputs[0], join.inputs[0])
    for comp in ("Volume",):
        if comp in sep.outputs:
            L(sep.outputs[comp], join.inputs[0])
    L(join.outputs[0], go.inputs[0])
    assert all(l.is_valid for l in ng.links), [(l.from_socket.name, l.to_socket.name) for l in ng.links if not l.is_valid]
    return ng


def _add_clip(o, keep_beyond, opening):
    if o.type not in ("MESH", "CURVE", "CURVES", "POINTCLOUD"):
        return False
    mod = o.modifiers.new(CLIP, "NODES")
    mod.node_group = _clip_group()
    ids = {s.name: s.identifier for s in mod.node_group.interface.items_tree if s.in_out == "INPUT"}
    inputs = mod.properties.inputs                   # Blender 5.3: typed RNA, not ID properties
    getattr(inputs, ids["Keep beyond"]).value = keep_beyond
    getattr(inputs, ids["Opening"]).value = opening
    o.modifiers.move(len(o.modifiers) - 1, 0)
    return True


def _portal_materials(objs, store):
    """Every material on the clipped objects turns transparent where PORTAL_ATTR > 0."""
    mats = {s.material for o in objs for s in o.material_slots if s.material and s.material.node_tree}
    for m in mats:
        nt = m.node_tree
        for out in [n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"]:
            sock = out.inputs["Surface"]
            if not sock.is_linked:
                continue
            link = sock.links[0]
            store["materials"].setdefault(m.name, []).append(
                {"from_node": link.from_node.name, "from_socket": link.from_socket.identifier,
                 "to_node": out.name, "to_socket": sock.identifier})
            x, y = out.location
            attrs = []
            for kind in ("GEOMETRY", "INSTANCER"):
                a = nt.nodes.new("ShaderNodeAttribute")
                a.name = f"{TAG}portal {kind.lower()} {out.name}"
                a.attribute_type, a.attribute_name = kind, PORTAL_ATTR
                a.location = (x - 560, y - 200 - 160 * len(attrs))
                attrs.append(a)
            mx = nt.nodes.new("ShaderNodeMath")
            mx.name, mx.operation, mx.location = f"{TAG}portal max {out.name}", "MAXIMUM", (x - 380, y - 200)
            gt = nt.nodes.new("ShaderNodeMath")
            gt.name, gt.operation, gt.location = f"{TAG}portal hidden {out.name}", "GREATER_THAN", (x - 200, y - 200)
            gt.inputs[1].default_value = 0.0
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            tr.name, tr.location = f"{TAG}portal transparent {out.name}", (x - 200, y - 380)
            mix = nt.nodes.new("ShaderNodeMixShader")
            mix.name, mix.location = f"{TAG}portal {out.name}", (x - 20, y - 200)
            nt.links.new(attrs[0].outputs["Fac"], mx.inputs[0])
            nt.links.new(attrs[1].outputs["Fac"], mx.inputs[1])
            nt.links.new(mx.outputs[0], gt.inputs[0])
            nt.links.new(gt.outputs[0], mix.inputs[0])
            nt.links.new(link.from_socket, mix.inputs[1])
            nt.links.new(tr.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], sock)
    return len(mats)


def _local(coll):
    """coll, or its nearest local parent if it is linked or a library override (those take no new objects)."""
    while coll.library or coll.override_library:
        coll = next(p for p in bpy.data.collections if coll.name in p.children)
    return coll


def _copy_tree(objs, shift, parent_root_to=None, clip=None):
    """Copy objs (closed under parenting), animation `shift` frames later; roots go under parent_root_to."""
    made = {}
    for o in objs:
        c = o.copy()
        c.name = f"{o.name} | Loop wrap {'+' if shift > 0 else '-'}"
        c[COPY] = shift
        d = o.data
        keyed = d is not None and getattr(d, "shape_keys", None) is not None and d.shape_keys.animation_data \
            and d.shape_keys.animation_data.action
        if d is not None and (keyed or (getattr(d, "animation_data", None) and d.animation_data.action)):
            c.data = d.copy()
            c.data[COPY] = shift
            _retime(c.data, shift)
            if keyed:
                assert c.data.shape_keys != d.shape_keys, d.name      # never retime the original's keys
                _retime(c.data.shape_keys, shift)
        _retime(c, shift)
        for coll in {_local(coll) for coll in o.users_collection}:
            coll.objects.link(c)
        made[o] = c
    for o, c in made.items():
        if o.parent in made:
            c.parent = made[o.parent]
        elif parent_root_to is not None:
            c.parent = parent_root_to
            c.matrix_parent_inverse = Matrix.Identity(4)
        if clip:
            _add_clip(c, *clip)
    return made


def _holder():
    coll = bpy.data.collections.get(HOLDER)
    if coll is None:
        coll = bpy.data.collections.new(HOLDER)
        coll[COPY] = 0
    for name in SCENES:
        s = bpy.data.scenes[name]
        if coll.name not in s.collection.children:
            s.collection.children.link(coll)
    return coll


def _offset_empty(name, offset):
    e = bpy.data.objects.new(name, None)
    e[COPY] = 0
    e.location = offset
    e.empty_display_type = "ARROWS"
    _holder().objects.link(e)
    return e


# ------------------------------------------------------------------------------------------ portal

def _portal_opening():
    """A hidden disc in the star's plane with a hole down the middle of the star's outer ring."""
    ring = bpy.data.objects[RING]
    star = bpy.data.objects[PORTAL]
    to_star = star.matrix_world.inverted() @ ring.matrix_world
    pts = [to_star @ v.co for v in ring.data.vertices]
    cx = sum(p.x for p in pts) / len(pts)
    cz = sum(p.z for p in pts) / len(pts)
    lo, hi = [1e9] * OPENING_BINS, [0.0] * OPENING_BINS
    for p in pts:
        dx, dz = p.x - cx, p.z - cz
        b = int((math.atan2(dz, dx) + math.pi) / (2 * math.pi) * OPENING_BINS) % OPENING_BINS
        r = math.hypot(dx, dz)
        lo[b], hi[b] = min(lo[b], r), max(hi[b], r)
    mid = [(a + b) / 2 if b > 0 else None for a, b in zip(lo, hi)]
    for i in range(OPENING_BINS):                    # fill any empty bin from its neighbours
        if mid[i] is None:
            j = next(k for k in range(1, OPENING_BINS) if mid[(i - k) % OPENING_BINS] is not None)
            mid[i] = mid[(i - j) % OPENING_BINS]
    verts, faces = [], []                            # inner vertex of bin i at index 2 * i (_clip_group)
    for i in range(OPENING_BINS):
        a = (i + 0.5) / OPENING_BINS * 2 * math.pi - math.pi
        verts.append((mid[i] * math.cos(a), 0.0, mid[i] * math.sin(a)))
        verts.append((OPENING_RADIUS * math.cos(a), 0.0, OPENING_RADIUS * math.sin(a)))
    for i in range(OPENING_BINS):
        j = (i + 1) % OPENING_BINS
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    me = bpy.data.meshes.new(OPENING)
    me.from_pydata(verts, [], faces)
    me[COPY] = 0
    disc = bpy.data.objects.new(OPENING, me)
    disc[COPY] = 0
    disc.parent = star
    disc.matrix_parent_inverse = Matrix.Identity(4)
    disc.location = (cx, 0.0, cz)                    # star space, centred on the opening
    disc.display_type = "WIRE"
    disc.hide_render = True
    disc.hide_select = True
    for attr in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission",
                 "visible_volume_scatter", "visible_shadow"):
        setattr(disc, attr, False)
    _holder().objects.link(disc)
    return disc, (round(min(mid), 2), round(max(mid), 2))


# ------------------------------------------------------------------------------------------ remove

def _remove_store(store):
    for rec in store.get("fcurves", []):
        idb = getattr(bpy.data, KINDS[rec["kind"]]).get(rec["id"])
        cb = _channelbag(idb) if idb else None
        fc = cb.fcurves.find(rec["path"], index=rec["index"]) if cb else None
        if fc:
            _set_keys(fc, rec["keys"])
    for name, rec in store.get("scenes", {}).items():
        s = bpy.data.scenes[name]
        s.frame_start, s.frame_end = rec["range"]
        fc = _channelbag(s.compositing_node_group).fcurves.find(LAVENDER)
        _set_keys(fc, rec["lavender"])
    for rec in store.get("drivers", []):
        key = bpy.data.shape_keys.get(rec["id"])
        if key:
            for d in key.animation_data.drivers:
                if d.data_path == rec["path"]:
                    d.driver.expression = rec["expression"]
    for mname, links in store.get("materials", {}).items():
        m = bpy.data.materials.get(mname)
        if not m:
            continue
        nt = m.node_tree
        for rec in links:
            src, dst = nt.nodes.get(rec["from_node"]), nt.nodes.get(rec["to_node"])
            if src and dst:
                out = next(s for s in src.outputs if s.identifier == rec["from_socket"])
                inp = next(s for s in dst.inputs if s.identifier == rec["to_socket"])
                nt.links.new(out, inp)
        cb = _channelbag(nt)
        if cb:
            for fc in [fc for fc in cb.fcurves if TAG in fc.data_path]:
                cb.fcurves.remove(fc)
        for node in [n for n in nt.nodes if n.name.startswith(TAG)]:
            nt.nodes.remove(node)


def remove():
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    rig = bpy.data.objects[RIG]
    for t in [t for t in rig.animation_data.nla_tracks if t.name == TRACK]:
        rig.animation_data.nla_tracks.remove(t)
    if ACTION in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[ACTION])
    for s in bpy.data.scenes:
        for m in [m for m in s.timeline_markers if m.name.startswith(MARK)]:
            s.timeline_markers.remove(m)
    copies = [o for o in bpy.data.objects if COPY in o]
    for o in copies:
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.actions, bpy.data.collections):
        for idb in [i for i in coll if COPY in i]:
            coll.remove(idb)
    for o in bpy.data.objects:
        for mod in [m for m in o.modifiers if m.name.startswith(CLIP)]:
            o.modifiers.remove(mod)
    if CLIP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[CLIP])
    land = bpy.data.scenes[SCENES[0]]
    found = False
    for key in (STORE, OLD_STORE):
        if key in land:
            _remove_store(json.loads(land[key]))
            del land[key]
            found = True
    return {"restored": found, "copies_removed": len(copies)}


# ------------------------------------------------------------------------------------------ apply

def _scale_alive(o, f):
    cb = _channelbag(o)
    fcs = [fc for fc in cb.fcurves if fc.data_path == "scale"] if cb else []
    return all(fc.evaluate(f) > 1e-6 for fc in fcs)


def _transient_roots(fp):
    """Children of the flight that pass by: their scale is keyed to 0 outside the pass."""
    roots = []
    for o in fp.children_recursive:
        cb = _channelbag(o)
        if cb and any(fc.data_path == "scale" and any(abs(k.co.y) < 1e-6 for k in fc.keyframe_points)
                      for fc in cb.fcurves):
            if not any(a in roots for a in _ancestors(o)):
                roots.append(o)
    return roots


def _ancestors(o):
    out = []
    while o.parent:
        o = o.parent
        out.append(o)
    return out


def _blend_curves(idb, store, offset=None, ease=EASE):
    """Per-frame keys easing each curve into its value DELTA frames earlier (+ offset for location).
    Baking starts at the curve's last key before the ease, from the original curve, so nothing
    before the ease moves (a key dropped from inside the window would reshape the span leading in)."""
    cb = _channelbag(idb)
    if cb is None:
        return 0
    lo, end = END + 1 - HOLD - ease, END + PAD
    n = 0
    for fc in cb.fcurves:
        off = offset[fc.array_index] if offset is not None and fc.data_path == "location" else 0.0
        if max(abs(_weight(t, ease) * (fc.evaluate(t - DELTA) + off - fc.evaluate(t))) for t in range(lo, end + 1)) < 1e-7:
            continue
        orig = _keys(fc)
        prev = max((k[0] for k in orig if k[0] < lo), default=lo - 1)
        bake = range(int(math.floor(prev)) + 1, end + 1)
        vals = [(t, fc.evaluate(t) + _weight(t, ease) * (fc.evaluate(t - DELTA) + off - fc.evaluate(t))) for t in bake]
        store["fcurves"].append({"id": idb.name, "kind": _kind(idb), "path": fc.data_path,
                                 "index": fc.array_index, "keys": orig})
        keys = [k for k in orig if k[0] <= prev + 1e-6 or k[0] > end + 0.5]
        keys += [[t, v, "BEZIER", "AUTO_CLAMPED", "AUTO_CLAMPED", t - 0.33, v, t + 0.33, v] for t, v in vals]
        _set_keys(fc, sorted(keys))
        n += 1
    return n


def _bake_pose(land):
    rig = bpy.data.objects[RIG]
    channels = set()
    for track in rig.animation_data.nla_tracks:
        for strip in track.strips:
            cb = strip.action.layers[0].strips[0].channelbag(strip.action_slot) if strip.action else None
            channels |= {(fc.data_path, fc.array_index) for fc in (cb.fcurves if cb else ())}
    channels = sorted(channels)

    def sample(f):
        land.frame_set(f)
        re_ = rig.evaluated_get(land.view_layers[0].depsgraph)
        out = {}
        for path, i in channels:
            v = re_.path_resolve(path)
            out[(path, i)] = v[i] if hasattr(v, "__len__") else v
        return out

    frames = _window()
    baked = {c: [] for c in channels}
    quats = {p for p, _ in channels if p.endswith("rotation_quaternion")}
    for t in frames:
        a, b, w = sample(t), sample(t - DELTA), _weight(t)
        for p in quats:
            qa = [a.get((p, i), 0.0) for i in range(4)]
            qb = [b.get((p, i), 0.0) for i in range(4)]
            if sum(x * y for x, y in zip(qa, qb)) < 0:
                qb = [-x for x in qb]
            q = [x + w * (y - x) for x, y in zip(qa, qb)]
            n = math.sqrt(sum(x * x for x in q)) or 1.0
            for i in range(4):
                if (p, i) in baked:
                    baked[(p, i)].append((t, q[i] / n))
        for c in channels:
            if c[0] not in quats:
                baked[c].append((t, a[c] + w * (b[c] - a[c])))
    act = bpy.data.actions.new(ACTION)
    slot = act.slots.new("OBJECT", rig.name)
    bag = act.layers.new("Layer").strips.new(type="KEYFRAME").channelbags.new(slot)
    for (path, i), pts in baked.items():
        fc = bag.fcurves.new(path, index=i)
        fc.keyframe_points.add(len(pts))
        for k, (t, v) in zip(fc.keyframe_points, pts):
            k.co = (t, v)
            k.interpolation = "LINEAR"
        fc.update()
    track = rig.animation_data.nla_tracks.new()
    track.name = TRACK
    strip = track.strips.new(ACTION, frames[0], act)
    strip.action_slot = slot
    strip.blend_type = "REPLACE"
    strip.extrapolation = "NOTHING"
    strip.use_auto_blend = False
    strip.blend_in = strip.blend_out = 0.0
    return len(channels)


def _marbling(store):
    """Each animated node input in a material gets a twin node DELTA frames late, cross-faded in."""
    lo = END + 1 - HOLD - MAT_EASE
    done = 0
    for m in bpy.data.materials:
        nt = m.node_tree
        cb = _channelbag(nt) if nt else None
        if not cb:
            continue
        animated = {}
        for fc in cb.fcurves:
            mm = re.match(r'nodes\["(.+?)"\]\.inputs\[(\d+)\]\.default_value', fc.data_path)
            if mm and TAG not in mm.group(1):
                animated.setdefault(mm.group(1), []).append((int(mm.group(2)), fc))
        if not animated:
            continue
        seam = nt.nodes.new("ShaderNodeValue")
        seam.name = seam.label = SEAM_NODE
        fc_seam = cb.fcurves.new(f'nodes["{SEAM_NODE}"].outputs[0].default_value')
        pts = [(t, _weight(t, MAT_EASE)) for t in range(lo - 1, END + PAD + 1)]
        fc_seam.keyframe_points.add(len(pts))
        for k, (t, v) in zip(fc_seam.keyframe_points, pts):
            k.co = (t, v)
            k.interpolation = "LINEAR"
        fc_seam.update()
        links = []
        for name, curves in animated.items():
            src = nt.nodes[name]
            twin = nt.nodes.new(src.bl_idname)
            twin.name = twin.label = f"{TAG}{name} (start)"
            twin.location = (src.location.x, src.location.y - 260)
            seam.location = (src.location.x - 200, src.location.y - 260)
            for prop in src.bl_rna.properties:
                if not prop.is_readonly and prop.identifier not in ("name", "label", "location", "parent",
                                                                     "select", "width", "height"):
                    try:
                        setattr(twin, prop.identifier, getattr(src, prop.identifier))
                    except (AttributeError, TypeError, ValueError):
                        pass
            for si, so in zip(src.inputs, twin.inputs):
                if hasattr(si, "default_value"):
                    so.default_value = si.default_value
                for l in si.links:
                    nt.links.new(l.from_socket, so)
            for index, fc in curves:
                tf = cb.fcurves.new(f'nodes["{twin.name}"].inputs[{index}].default_value')
                _set_keys(tf, [[k[0] + DELTA, k[1], k[2], k[3], k[4], k[5] + DELTA, k[6], k[7] + DELTA, k[8]]
                               for k in _keys(fc)])
                tf.extrapolation = fc.extrapolation
            for out, tout in zip(src.outputs, twin.outputs):
                for l in list(out.links):
                    dst = l.to_socket
                    links.append({"from_node": src.name, "from_socket": out.identifier,
                                  "to_node": l.to_node.name, "to_socket": dst.identifier})
                    mix = nt.nodes.new("ShaderNodeMix")
                    mix.name = f"{TAG}{name} {out.name} -> {l.to_node.name}"
                    mix.location = (src.location.x + 200, src.location.y - 160)
                    mix.data_type = {"VALUE": "FLOAT", "VECTOR": "VECTOR"}.get(out.type, "RGBA")
                    a_in, b_in, res = {"FLOAT": (2, 3, 0), "VECTOR": (4, 5, 1), "RGBA": (6, 7, 2)}[mix.data_type]
                    nt.links.new(seam.outputs[0], mix.inputs[0])
                    nt.links.new(out, mix.inputs[a_in])
                    nt.links.new(tout, mix.inputs[b_in])
                    nt.links.new(mix.outputs[res], dst)
        store["materials"].setdefault(m.name, []).extend(links)
        done += 1
    return done


def _periodic_drivers(store):
    """sin/cos(frame * w) on shape keys: nudge w so it repeats every DELTA frames."""
    n = 0
    for key in bpy.data.shape_keys:
        ad = key.animation_data
        for d in (ad.drivers if ad else ()):
            expr = d.driver.expression

            def nudge(mm):
                w = float(mm.group(1))
                k = max(1, round(w * DELTA / (2 * math.pi)))
                return f"frame*{2 * math.pi * k / DELTA:.6f}"
            new = re.sub(r"frame\s*\*\s*([0-9]*\.?[0-9]+)", nudge, expr)
            if new != expr:
                store["drivers"].append({"id": key.name, "path": d.data_path, "expression": expr})
                d.driver.expression = new
                n += 1
    return n


def apply():
    remove()
    land = bpy.data.scenes[SCENES[0]]
    assert land.render.frame_map_old == land.render.frame_map_new, "Landscape must play animation frames 1:1"
    keep = land.frame_current
    store = {"fcurves": [], "scenes": {}, "materials": {}, "drivers": []}
    fp = bpy.data.objects[FLIGHT]
    rig = bpy.data.objects[RIG]
    step = _flight(END + 1) - _flight(CUT)
    report = {"DELTA_POS": [round(x, 2) for x in step]}

    # 1. the camera-borne world: transient passers get shifted copies, the rest eases into the start
    transient = _transient_roots(fp)
    crossing = {"start": [], "end": []}
    for root in transient:
        tree = _descendants(root)
        if _scale_alive(root, CUT - 1):
            _copy_tree(tree, DELTA)
            crossing["start"].append(root.name)
        if _scale_alive(root, END + 1):
            _copy_tree(tree, -DELTA)
            crossing["end"].append(root.name)
    report["passers_copied"] = crossing
    skip = set(o for r in transient for o in _descendants(r)) | {rig}
    blended = _blend_curves(fp, store, offset=step)
    for o in fp.children_recursive:
        if o in skip or COPY in o:
            continue
        for idb in (o, o.data, getattr(o.data, "shape_keys", None)):
            if idb is not None:
                blended += _blend_curves(idb, store)
    report["curves_eased"] = blended
    report["pose_channels_baked"] = _bake_pose(land)

    # 2. the world wraps through the star
    world = [o for o in land.objects if not (o == fp or fp in _ancestors(o)) and o.type != "CAMERA"
             and COPY not in o and not (o.type == "LIGHT" and o.data.type == "SUN")]
    world = [o for o in world if _rendered(o) or o.type == "EMPTY"]
    chosen = set()
    for o in world:
        if o.type != "EMPTY":
            chosen.add(o)
            chosen.update(_ancestors(o))
    portal = set(_descendants(bpy.data.objects[PORTAL]))
    after = _offset_empty(AFTER, step)
    before = _offset_empty(BEFORE, -step)
    opening, radius = _portal_opening()
    made = _copy_tree(sorted(chosen, key=lambda o: o.name), DELTA, after, clip=(True, opening))
    star = portal | set(_ancestors(bpy.data.objects[PORTAL]))
    _copy_tree(sorted(star, key=lambda o: o.name), -DELTA, before)
    clipped = sum(_add_clip(o, False, opening) for o in chosen if o not in portal)
    report["portal_materials"] = _portal_materials([o for o in bpy.data.objects
                                                    if any(m.name == CLIP for m in o.modifiers)], store)
    report.update({"world_copied": len(made), "star_copied_behind": len(star), "originals_clipped": clipped,
                   "opening_radius_m": radius})

    # 3. marbling, jet shimmer
    report["materials_crossfaded"] = _marbling(store)
    report["drivers_made_periodic"] = _periodic_drivers(store)

    # 4. per scene: no lavender ending, the loop's range, markers
    for name in SCENES:
        s = bpy.data.scenes[name]
        fc = _channelbag(s.compositing_node_group).fcurves.find(LAVENDER)
        store["scenes"][name] = {"range": [s.frame_start, s.frame_end], "lavender": _keys(fc)}
        for k in fc.keyframe_points:
            k.co.y = k.handle_left.y = k.handle_right.y = 0.0
        fc.update()
        k = s.render.frame_map_new / s.render.frame_map_old
        s.frame_start = round(CUT * k)
        s.frame_end = math.floor((END + 1) * k) - 1
        for label, f in (("first frame (comes out of the star)", s.frame_start),
                         ("world eases into the start", round((END + 1 - HOLD - EASE) * k)),
                         ("through the star (last frame)", s.frame_end)):
            s.timeline_markers.new(MARK + label, frame=f)
    land[STORE] = json.dumps(store)
    land.frame_set(keep)
    report["ranges"] = {n[-9:]: (bpy.data.scenes[n].frame_start, bpy.data.scenes[n].frame_end) for n in SCENES}
    return report


def main(argv):
    result = remove() if "--remove" in argv else apply()
    print("LOOP WRAP", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
