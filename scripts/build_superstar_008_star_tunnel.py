"""Build scenes/superstar_008_astro_boy_star_tunnel.blend.

Recreates the motion language of reference clip
references/superstar_008/fortnite_travis_scott_astronomical/shots/shot_95_star_tunnel_flight.mp4
with the project's own Astro Boy jet-flight rig: a locked chase camera behind
the boots, a procedural warp-streak tunnel, an edge-on horizon light plane with a
vanishing-point bloom that grows into a whiteout.

Run headless (keeps any interactive Blender session untouched):
    blender -b --factory-startup --python scripts/build_superstar_008_star_tunnel.py

Blender 5.3 features used:
  * Geometry Nodes field that wraps endlessly (floored modulo on a keyed travel
    distance) and stretches each streak by the keyed speed -- no baked mesh.
  * EEVEE "Blended" render method for true additive streaks.
  * Node-group compositor (scene.compositing_node_group) with socket-driven
    Glare (Sun Beams aimed at the vanishing point, anamorphic Streaks, Bloom)
    and Lens Distortion dispersion, all keyframed on sockets.
  * Library override of the jet-flight character plus slotted actions on NLA.
"""

import math
import os

import bpy

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CHAR_DIR = os.path.join(REPO, "assets", "characters")
OUT_BLEND = os.path.join(REPO, "scenes", "superstar_008_astro_boy_star_tunnel.blend")

FPS = 24
DURATION = 20.4  # seconds, matches the reference clip
F_START = 1
F_END = F_START + round(DURATION * FPS) - 1  # 490

CAM_DIST = 4.2     # camera to character centre
HORIZON_Z = 0.85
CHAR_CENTRE_Z = -0.08  # evaluated flight-pose body centre (root at origin)   # camera height == tunnel axis == horizon plane height
BACKDROP_Y = -1500.0
LENS = 28.0


def fr(t):
    """Reference seconds -> scene frame."""
    return F_START + round(t * FPS)


def smoothstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def key_curve(target, path, pairs, interp="BEZIER", index=-1):
    """pairs: [(seconds, value)]; sets & keys target.path at each time."""
    for t, v in pairs:
        if index >= 0:
            getattr(target, path)[index] = v
        else:
            setattr(target, path, v)
        target.keyframe_insert(path, index=index, frame=fr(t))
    _set_interp(target, path, interp)


def _set_interp(owner, path, interp):
    ad = getattr(owner, "id_data", owner).animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad):
        if fc.data_path.endswith(path):
            for kp in fc.keyframe_points:
                kp.interpolation = interp


def _fcurves(ad):
    act = ad.action
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return list(act.fcurves)
    # Slotted/layered actions (4.4+): curves live in channelbags.
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            cb = strip.channelbag(ad.action_slot) if ad.action_slot else None
            if cb:
                out.extend(cb.fcurves)
    return out


def key_socket(sock, pairs, interp="BEZIER"):
    for t, v in pairs:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=fr(t))
    if interp == "BEZIER":
        return
    path = sock.path_from_id("default_value")
    for fc in _fcurves(sock.id_data.animation_data):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = interp


def add_noise(id_owner, data_path, index, strength, scale, phase=0.0, offset=0):
    ad = id_owner.animation_data
    for fc in _fcurves(ad):
        if fc.data_path == data_path and fc.array_index == index:
            m = fc.modifiers.new("NOISE")
            m.strength = strength
            m.scale = scale
            m.phase = phase
            m.offset = offset
            return m
    raise RuntimeError(f"no fcurve {data_path}[{index}] on {id_owner.name}")


# --------------------------------------------------------------------------
# Node helpers
# --------------------------------------------------------------------------

def _avail(s):
    return getattr(s, "enabled", True) and not getattr(s, "is_unavailable", False)


ALIASES = {"Fac": ("Factor",), "Factor": ("Fac",)}  # socket renames across 4.x -> 5.x


def sock(node, name, out=False, typ=None):
    pool = node.outputs if out else node.inputs
    names = {name, *ALIASES.get(name, ())}
    cands = [s for s in pool if s.name in names and _avail(s)]
    if typ:
        typed = [s for s in cands if s.type == typ]
        cands = typed or cands
    if not cands:
        raise KeyError(f"{node.bl_idname}: no {'output' if out else 'input'} {name!r}")
    return cands[0]


class NT:
    """Small builder for shader / geometry node trees."""

    def __init__(self, tree):
        self.t = tree
        self.x = 0

    def node(self, typ, **props):
        n = self.t.nodes.new(typ)
        for k, v in props.items():
            setattr(n, k, v)
        n.location = (self.x, 0)
        self.x += 160
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def feed(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value, socket)
        elif value is not None:
            socket.default_value = value

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.feed(n.inputs[i], v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.feed(n.inputs[0], a)
        if b is not None:
            self.feed(n.inputs[1], b)
        if scale is not None:
            self.feed(sock(n, "Scale"), scale)
        out = [s for s in n.outputs if _avail(s)]
        return out[0] if op not in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else sock(n, "Value", out=True)

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.feed(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.feed(n.inputs[i], v)
        return n.outputs[0]

    def smooth(self, a, b, x):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP", clamp=True)
        self.feed(sock(n, "Value"), x)
        sock(n, "From Min").default_value = a
        sock(n, "From Max").default_value = b
        return sock(n, "Result", out=True)

    def value(self, name, v):
        n = self.node("ShaderNodeValue")
        n.name = n.label = name
        n.outputs[0].default_value = v
        return n

    def expdecay(self, x, k):
        """exp(-x/k)"""
        return self.math("EXPONENT", self.math("DIVIDE", x, -k))


# --------------------------------------------------------------------------
# Scene
# --------------------------------------------------------------------------

def new_collection(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def setup_scene():
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Star Tunnel • Landscape"
    sc.render.engine = "CYCLES"
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = F_START, F_END
    sc.frame_current = fr(7.5)
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.filepath = "//../renders/superstar_008_astro_boy_star_tunnel/frames/frame_"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    cy = sc.cycles
    cy.device = "GPU"  # OptiX on this workstation; falls back to CPU elsewhere
    cy.samples = 512
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    # Additive streak cards stack many layers deep toward the vanishing point;
    # the default 8 transparent bounces would clip them.
    cy.transparent_max_bounces = 64
    # EEVEE stays configured for fast look-dev previews.
    sc.eevee.taa_render_samples = 64
    world = bpy.data.worlds.new("Star tunnel | deep navy void")
    world.color = (0.002, 0.003, 0.009)

    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.004, 0.007, 0.022, 1)
        bg.inputs[1].default_value = 1.0
    sc.world = world
    return sc


# --------------------------------------------------------------------------
# Character
# --------------------------------------------------------------------------

GESTURES = [
    # (action, start seconds, influence)
    ("Astro Boy • Course check", 0.0, 0.7),
    ("Astro Boy • Slip left", 3.3, 0.85),
    ("Astro Boy • Slip right", 7.3, 0.85),
    ("Astro Boy • Scissor correction", 11.4, 0.65),
    ("Astro Boy • Slip left", 15.6, 0.7),
]


def build_character(sc, parent_coll):
    path = os.path.join(CHAR_DIR, "astro_boy_jet_flight.blend")
    with bpy.data.libraries.load(path, link=True, relative=True) as (src, dst):
        dst.collections = ["Astro Boy • Jet flight"]
    linked = dst.collections[0]
    sc.collection.children.link(linked)
    ov = linked.override_hierarchy_create(sc, bpy.context.view_layer, do_fully_editable=True)
    for c in list(sc.collection.children):
        if c.library is not None:
            sc.collection.children.unlink(c)
    sc.collection.children.unlink(ov)
    parent_coll.children.link(ov)

    objs = {o.name: o for o in ov.all_objects}
    root = objs["Astro Boy"]
    rig = objs["AstroBoy_Rig"]

    # Flight actions (slotted actions) on the rig override's NLA.
    apath = os.path.join(CHAR_DIR, "animations", "astro_boy_flight_actions.blend")
    with bpy.data.libraries.load(apath, link=True, relative=True) as (src, dst):
        dst.actions = list(src.actions)
    ad = rig.animation_data_create()
    ad.action = None
    # The jet-flight asset already ships a "Base flight pose" track; reuse it.
    base = ad.nla_tracks.get("Base flight pose") or ad.nla_tracks[-1] if len(ad.nla_tracks) else None
    if base is None:
        base = ad.nla_tracks.new()
        base.name = "Base flight pose"
        s = base.strips.new("Base flight pose", F_START, bpy.data.actions["Astro Boy • Base flight pose"])
        s.blend_type = "REPLACE"
        s.extrapolation = "HOLD"
    gest = ad.nla_tracks.new(prev=base)
    gest.name = "Flight gestures"
    for name, t, infl in GESTURES:
        st = gest.strips.new(name.split("• ")[-1], fr(t), bpy.data.actions[name])
        st.blend_type = "COMBINE"
        st.extrapolation = "NOTHING"
        st.use_auto_blend = False
        st.blend_in = st.blend_out = 10
        st.use_animated_influence = True
        st.influence = infl
        st.keyframe_insert("influence", frame=st.frame_start)
        if st.frame_end > F_END:
            st.action_frame_end = st.action_frame_start + (F_END - st.frame_start)

    # Root drift: glide sway, bob, bank (roll about the flight axis) and yaw.
    root.rotation_mode = "XYZ"
    base_rot_x = math.radians(-6)  # nose slightly down: more soles to camera
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (base_rot_x, 0.0, 0.0)
    for path in ("location", "rotation_euler"):
        root.keyframe_insert(path, frame=F_START)
    add_noise(root, "location", 0, strength=0.34, scale=78, phase=3.0)
    add_noise(root, "location", 2, strength=0.10, scale=41, phase=11.0)
    add_noise(root, "rotation_euler", 1, strength=0.30, scale=52, phase=5.0)   # bank +-8.5 deg
    add_noise(root, "rotation_euler", 2, strength=0.10, scale=90, phase=17.0)  # yaw
    add_noise(root, "rotation_euler", 0, strength=0.07, scale=63, phase=29.0)  # pitch
    return ov, root, rig


# --------------------------------------------------------------------------
# Camera
# --------------------------------------------------------------------------

# Horizon height in the reference (fraction of frame from top) -> camera pitch.
HORIZON_TRACK = [
    (0.0, 0.59), (0.5, 0.56), (1.0, 0.52), (1.5, 0.48), (3.0, 0.46),
    (5.0, 0.45), (6.5, 0.46), (7.5, 0.47), (8.5, 0.46), (9.5, 0.44),
    (10.5, 0.43), (16.5, 0.43), (17.0, 0.44), (17.5, 0.47), (18.0, 0.51),
    (18.5, 0.56), (19.0, 0.58), (19.5, 0.59), (20.4, 0.61),
]


def build_camera(sc, coll):
    cam_data = bpy.data.cameras.new("CAM • Star tunnel")
    cam_data.lens = LENS
    cam_data.sensor_width = 36
    cam_data.clip_start = 0.05
    cam_data.clip_end = 4000
    cam = bpy.data.objects.new("CAM • Star tunnel", cam_data)
    coll.objects.link(cam)
    sc.camera = cam
    cam.rotation_mode = "XYZ"

    half_v = math.atan((36 * 9 / 16) / 2 / LENS)
    base_pitch = None
    for t, h in HORIZON_TRACK:
        pitch_down = math.atan((0.5 - h) * 2 * math.tan(half_v))
        if base_pitch is None:
            base_pitch = math.atan((0.5 - 0.43) * 2 * math.tan(half_v))
        # Keep the character parked in frame while the horizon slides: the
        # camera drops as it pitches up (and vice versa).
        dz = -CAM_DIST * (math.tan(base_pitch) - math.tan(pitch_down))
        cam.location = (0.0, CAM_DIST - 0.1, HORIZON_Z + dz)
        cam.rotation_euler = (math.radians(90) - pitch_down, 0.0, math.radians(180))
        cam.keyframe_insert("location", frame=fr(t))
        cam.keyframe_insert("rotation_euler", frame=fr(t))
    add_noise(cam, "rotation_euler", 1, strength=0.035, scale=37, phase=7.0)  # roll float
    add_noise(cam, "location", 0, strength=0.025, scale=29, phase=13.0)
    add_noise(cam, "location", 2, strength=0.02, scale=23, phase=19.0)
    return cam


# --------------------------------------------------------------------------
# Warp streak field (Geometry Nodes)
# --------------------------------------------------------------------------

def build_streak_nodegroup():
    ng = bpy.data.node_groups.new("Warp streak field", "GeometryNodeTree")
    ng.is_modifier = True
    itf = ng.interface

    def inp(name, typ, default, lo=None, hi=None, panel=None):
        s = itf.new_socket(name, in_out="INPUT", socket_type=typ, parent=panel)
        s.default_value = default
        if lo is not None:
            s.min_value = lo
        if hi is not None:
            s.max_value = hi
        return s

    itf.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    itf.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    p_motion = itf.new_panel("Motion")
    p_shape = itf.new_panel("Tunnel shape")
    p_look = itf.new_panel("Streak look")
    S = {}
    S["Travel"] = inp("Travel", "NodeSocketFloat", 0.0, panel=p_motion)
    S["Speed"] = inp("Speed", "NodeSocketFloat", 170.0, 0.0, 5000.0, p_motion)
    S["Stretch"] = inp("Stretch per m/s", "NodeSocketFloat", 0.004, 0.0, 1.0, p_motion)
    S["Density"] = inp("Density", "NodeSocketFloat", 0.5, 0.0, 1.0, p_motion)
    S["Count"] = inp("Count", "NodeSocketInt", 6000, 1, 200000, p_shape)
    S["Seed"] = inp("Seed", "NodeSocketInt", 0, panel=p_shape)
    S["Length"] = inp("Tunnel length", "NodeSocketFloat", 1600.0, 10.0, 100000.0, p_shape)
    S["Near"] = inp("Near end", "NodeSocketFloat", 8.0, panel=p_shape)
    S["RMin"] = inp("Radius min", "NodeSocketFloat", 1.2, 0.0, 1000.0, p_shape)
    S["RMax"] = inp("Radius max", "NodeSocketFloat", 45.0, 0.0, 1000.0, p_shape)
    S["RBias"] = inp("Radius bias", "NodeSocketFloat", 1.7, 0.1, 8.0, p_shape)
    S["Ellipse"] = inp("Ellipse X/Z", "NodeSocketVector", (1.5, 0.0, 0.75), panel=p_shape)
    S["KeepZ"] = inp("Keep-out centre Z", "NodeSocketFloat", -1000.0, panel=p_shape)
    S["KeepHalf"] = inp("Keep-out half size", "NodeSocketVector", (0.0, 0.0, 0.0), panel=p_shape)
    S["WMin"] = inp("Width min", "NodeSocketFloat", 0.02, 0.0, 100.0, p_look)
    S["WMax"] = inp("Width max", "NodeSocketFloat", 0.07, 0.0, 100.0, p_look)
    S["LMin"] = inp("Length min", "NodeSocketFloat", 4.0, 0.0, 1000.0, p_look)
    S["LMax"] = inp("Length max", "NodeSocketFloat", 28.0, 0.0, 1000.0, p_look)
    S["TMin"] = inp("Tint min", "NodeSocketFloat", 0.0, 0.0, 1.0, p_look)
    S["TMax"] = inp("Tint max", "NodeSocketFloat", 1.0, 0.0, 1.0, p_look)
    S["GMin"] = inp("Gain min", "NodeSocketFloat", 0.4, 0.0, 100.0, p_look)
    S["GMax"] = inp("Gain max", "NodeSocketFloat", 1.0, 0.0, 100.0, p_look)
    S["Material"] = itf.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial", parent=p_look)

    b = NT(ng)
    gi = b.node("NodeGroupInput")
    go = b.node("NodeGroupOutput")

    def g(key):
        name = S[key].name
        return [s for s in gi.outputs if s.name == name][0]

    seed_cache = {}

    def rnd(lo, hi, salt):
        n = b.node("FunctionNodeRandomValue", data_type="FLOAT")
        b.feed(sock(n, "Min", typ="VALUE"), lo)
        b.feed(sock(n, "Max", typ="VALUE"), hi)
        if salt not in seed_cache:
            seed_cache[salt] = b.math("ADD", g("Seed"), salt * 7919)
        b.link(seed_cache[salt], sock(n, "Seed"))
        return sock(n, "Value", out=True, typ="VALUE")

    theta = rnd(0.0, math.tau, 1)
    u = rnd(0.0, 1.0, 2)
    r = b.math("ADD", g("RMin"), b.math("MULTIPLY", b.math("SUBTRACT", g("RMax"), g("RMin")),
                                           b.math("POWER", u, g("RBias"))))
    y0 = rnd(0.0, 1.0, 3)
    y0 = b.math("MULTIPLY", y0, g("Length"))
    y = b.math("FLOORED_MODULO", b.math("ADD", y0, g("Travel")), g("Length"))
    y = b.math("ADD", b.math("SUBTRACT", y, g("Length")), g("Near"))
    ex, _, ez = b.sep(g("Ellipse"))
    x = b.math("MULTIPLY", b.math("MULTIPLY", b.math("COSINE", theta), r), ex)
    z = b.math("MULTIPLY", b.math("MULTIPLY", b.math("SINE", theta), r), ez)

    pts = b.node("GeometryNodePoints")
    b.link(g("Count"), sock(pts, "Count"))
    b.link(b.comb(x, y, z), sock(pts, "Position"))

    # Density gate (keyed).
    gate = b.math("GREATER_THAN", rnd(0.0, 1.0, 4), g("Density"))
    # Keep-out box in the tunnel cross-section around the character, so no
    # streak ever passes through the body while it sweeps past.
    khx, _, khz = b.sep(g("KeepHalf"))
    inside_x = b.math("LESS_THAN", b.math("ABSOLUTE", x), khx)
    inside_z = b.math("LESS_THAN", b.math("ABSOLUTE", b.math("SUBTRACT", z, g("KeepZ"))), khz)
    gate = b.math("MAXIMUM", gate, b.math("MULTIPLY", inside_x, inside_z))
    dele = b.node("GeometryNodeDeleteGeometry", domain="POINT")
    b.link(sock(pts, "Points", out=True), sock(dele, "Geometry"))
    b.link(gate, sock(dele, "Selection"))

    # Per-streak shading attributes.
    cur = sock(dele, "Geometry", out=True)
    for attr, lo, hi, salt in (("streak_tint", "TMin", "TMax", 7), ("streak_gain", "GMin", "GMax", 8)):
        st = b.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
        sock(st, "Name").default_value = attr
        b.link(cur, sock(st, "Geometry"))
        b.link(rnd(g(lo), g(hi), salt), sock(st, "Value"))
        cur = sock(st, "Geometry", out=True)

    # Card: 1x1 quad in XY (x = width, y = length) with a UV map.
    grid = b.node("GeometryNodeMeshGrid")
    sock(grid, "Size X").default_value = 1.0
    sock(grid, "Size Y").default_value = 1.0
    sock(grid, "Vertices X").default_value = 2
    sock(grid, "Vertices Y").default_value = 2
    uvs = b.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT2", domain="CORNER")
    sock(uvs, "Name").default_value = "UVMap"
    b.link(sock(grid, "Mesh", out=True), sock(uvs, "Geometry"))
    b.link(sock(grid, "UV Map", out=True), sock(uvs, "Value"))

    # Face the card toward the tunnel axis: rotate about Y by pi/2 - theta.
    beta = b.math("SUBTRACT", math.pi / 2, theta)
    e2r = b.node("FunctionNodeEulerToRotation")
    b.link(b.comb(0.0, beta, 0.0), e2r.inputs[0])

    width = rnd(g("WMin"), g("WMax"), 5)
    stretch = b.math("MULTIPLY_ADD", g("Speed"), g("Stretch"), 1.0)
    length = b.math("MULTIPLY", rnd(g("LMin"), g("LMax"), 6), stretch)

    inst = b.node("GeometryNodeInstanceOnPoints")
    b.link(cur, sock(inst, "Points"))
    b.link(sock(uvs, "Geometry", out=True), sock(inst, "Instance"))
    b.link(e2r.outputs[0], sock(inst, "Rotation"))
    b.link(b.comb(width, length, 1.0), sock(inst, "Scale"))

    real = b.node("GeometryNodeRealizeInstances")
    b.link(sock(inst, "Instances", out=True), real.inputs[0])
    smat = b.node("GeometryNodeSetMaterial")
    b.link(real.outputs[0], sock(smat, "Geometry"))
    b.link(g("Material"), sock(smat, "Material"))
    b.link(sock(smat, "Geometry", out=True), go.inputs[0])
    return ng, S


def streak_material(name, palette, across_pow=1.4, head_pow=1.3):
    m = bpy.data.materials.new(name)
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = True
    nt = m.node_tree
    nt.nodes.clear()
    b = NT(nt)
    out = b.node("ShaderNodeOutputMaterial")
    tint = b.node("ShaderNodeAttribute", attribute_name="streak_tint")
    gain = b.node("ShaderNodeAttribute", attribute_name="streak_gain")
    ramp = b.node("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    for i, (pos, col) in enumerate(palette):
        el = cr.elements[i] if i < len(cr.elements) else cr.elements.new(pos)
        el.position = pos
        el.color = (*col, 1.0)
    b.link(sock(tint, "Fac", out=True), ramp.inputs[0])

    uv = b.node("ShaderNodeUVMap", uv_map="UVMap")
    uu, vv, _ = b.sep(uv.outputs[0])
    across = b.math("SUBTRACT", 1.0, b.math("ABSOLUTE", b.math("MULTIPLY_ADD", uu, 2.0, -1.0)), clamp=True)
    across = b.math("POWER", across, across_pow)
    along = b.math("MULTIPLY_ADD", b.math("POWER", vv, head_pow), 0.9, 0.1)

    camd = b.node("ShaderNodeCameraData")
    dist = sock(camd, "View Distance", out=True)
    far = b.math("SUBTRACT", 1.0, b.smooth(650.0, 1450.0, dist))
    near = b.smooth(0.8, 4.0, dist)

    bright = b.value("Streak brightness", 1.0)
    k = b.math("MULTIPLY", sock(gain, "Fac", out=True), across)
    k = b.math("MULTIPLY", k, along)
    k = b.math("MULTIPLY", k, far)
    k = b.math("MULTIPLY", k, near)
    k = b.math("MULTIPLY", k, bright.outputs[0])

    em = b.node("ShaderNodeEmission")
    b.link(ramp.outputs[0], sock(em, "Color"))
    b.link(k, sock(em, "Strength"))
    tr = b.node("ShaderNodeBsdfTransparent")
    add = b.node("ShaderNodeAddShader")
    b.link(tr.outputs[0], add.inputs[0])
    b.link(em.outputs[0], add.inputs[1])
    b.link(add.outputs[0], out.inputs[0])
    return m


WARP_PALETTE = [  # (position, linear RGB)
    (0.00, (0.55, 0.85, 1.00)),  # white-cyan
    (0.25, (0.12, 0.58, 1.00)),  # cyan
    (0.62, (0.08, 0.20, 1.00)),  # electric blue
    (0.88, (0.42, 0.16, 1.00)),  # violet
    (0.96, (1.00, 0.18, 0.75)),  # magenta
]
LASER_PALETTE = [
    (0.00, (0.38, 0.14, 1.00)),
    (0.45, (0.62, 0.18, 1.00)),
    (0.75, (1.00, 0.20, 0.70)),
    (0.92, (0.25, 0.80, 1.00)),
]
RIBBON_PALETTE = [
    (0.00, (0.20, 0.22, 1.00)),
    (0.55, (0.40, 0.18, 0.95)),
    (0.85, (0.15, 0.45, 1.00)),
]


def speed_profile(t):
    """Warp speed in m/s at reference time t (seconds)."""
    if t < 1.0:
        return 260 + (170 - 260) * smoothstep(0, 1.0, t)
    if t < 9.5:
        return 170 + 8 * math.sin(t * 1.3)
    if t < 16.5:
        return 170 + (360 - 170) * smoothstep(9.5, 16.5, t) ** 1.2
    return 360 * math.exp(math.log(900 / 360) * min((t - 16.5) / 3.9, 1.0))


def mod_in(mod, item):
    """Blender 5.3: modifier inputs are typed RNA under properties.inputs."""
    return getattr(mod.properties.inputs, item.identifier)


def key_mod_in(ob, mod, item, value, frame):
    slot = mod_in(mod, item)
    slot.value = value
    ob.keyframe_insert(slot.path_from_id("value"), frame=frame)


def build_streaks(sc, coll):
    ng, S = build_streak_nodegroup()
    layers = {
        "Warp streaks": dict(
            mat=streak_material("Warp streak | cyan field", WARP_PALETTE),
            Count=16000, Seed=11, RMin=1.8, RMax=48.0, RBias=1.8, WMin=0.012, WMax=0.035,
            LMin=2.0, LMax=14.0, TMin=0.0, TMax=1.0, GMin=0.25, GMax=1.1, Stretch=0.006,
            Ellipse=(1.7, 0.0, 0.42)),
        "Horizon dashes": dict(
            mat=streak_material("Warp streak | horizon dashes", WARP_PALETTE),
            Count=14000, Seed=53, RMin=2.0, RMax=70.0, RBias=1.3, WMin=0.015, WMax=0.045,
            LMin=1.0, LMax=6.0, TMin=0.1, TMax=0.75, GMin=0.4, GMax=1.2, Stretch=0.006,
            Ellipse=(2.0, 0.0, 0.22)),
        "Warp lasers": dict(
            mat=streak_material("Warp streak | violet lasers", LASER_PALETTE, across_pow=1.0, head_pow=0.8),
            Count=110, Seed=23, RMin=1.6, RMax=30.0, RBias=1.4, WMin=0.04, WMax=0.10,
            LMin=40.0, LMax=120.0, TMin=0.0, TMax=1.0, GMin=0.8, GMax=1.8, Stretch=0.003,
            Ellipse=(1.4, 0.0, 0.9)),
        "Light ribbons": dict(
            mat=streak_material("Warp streak | soft ribbons", RIBBON_PALETTE, across_pow=2.6, head_pow=0.6),
            Count=70, Seed=37, RMin=2.5, RMax=14.0, RBias=1.2, WMin=0.5, WMax=1.8, Ellipse=(1.3, 0.0, 0.8),
            LMin=60.0, LMax=160.0, TMin=0.0, TMax=1.0, GMin=0.10, GMax=0.30, Stretch=0.002),
    }

    objs = {}
    for name, cfg in layers.items():
        me = bpy.data.meshes.new(name)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.location = (0.0, 0.0, HORIZON_Z)
        ob.visible_shadow = False
        ob.cycles.use_motion_blur = False
        mod = ob.modifiers.new("Warp streak field", "NODES")
        mod.node_group = ng
        for key, val in cfg.items():
            if key == "mat":
                mod_in(mod, S["Material"]).value = val
                me.materials.append(val)
            else:
                mod_in(mod, S[key]).value = val
        mod_in(mod, S["KeepZ"]).value = CHAR_CENTRE_Z - HORIZON_Z
        mod_in(mod, S["KeepHalf"]).value = (1.35, 0.0, 0.75)
        objs[name] = (ob, mod, cfg["mat"])

    # Travel = integral of speed, keyed every frame (linear) for all layers.
    travel = 0.0
    dt = 1.0 / FPS
    for f in range(F_START, F_END + 1):
        t = (f - F_START) / FPS
        v = speed_profile(t)
        for ob, mod, _ in objs.values():
            key_mod_in(ob, mod, S["Travel"], travel, f)
            key_mod_in(ob, mod, S["Speed"], v, f)
        travel += v * dt
    for ob, _, _ in objs.values():
        for fc in _fcurves(ob.animation_data):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    def key_mod(ob, mod, key, pairs):
        for t, v in pairs:
            key_mod_in(ob, mod, S[key], v, fr(t))

    ob, mod, mat = objs["Warp streaks"]
    key_mod(ob, mod, "Density", [(0.0, 0.6), (1.0, 0.2), (9.5, 0.25), (12.5, 0.45), (16.5, 0.8), (20.4, 1.0)])
    key_socket(mat.node_tree.nodes["Streak brightness"].outputs[0],
               [(0.0, 1.8), (0.5, 1.1), (1.2, 0.8), (9.5, 0.85), (13.0, 1.1), (16.5, 1.5), (18.5, 2.4), (20.4, 4.5)])
    ob, mod, mat = objs["Horizon dashes"]
    key_mod(ob, mod, "Density", [(0.0, 0.6), (1.0, 0.3), (9.5, 0.35), (16.5, 0.8), (20.4, 1.0)])
    key_socket(mat.node_tree.nodes["Streak brightness"].outputs[0],
               [(0.0, 2.0), (1.0, 0.7), (9.5, 0.75), (16.5, 1.3), (20.4, 4.0)])
    ob, mod, mat = objs["Warp lasers"]
    key_mod(ob, mod, "Density", [(0.0, 1.0), (9.5, 1.0), (16.5, 0.6), (20.4, 0.4)])
    key_socket(mat.node_tree.nodes["Streak brightness"].outputs[0],
               [(0.0, 1.5), (1.0, 0.7), (9.5, 0.7), (16.5, 1.0), (20.4, 2.0)])
    ob, mod, mat = objs["Light ribbons"]
    key_mod(ob, mod, "Density", [(0.0, 1.0)])
    key_socket(mat.node_tree.nodes["Streak brightness"].outputs[0],
               [(0.0, 0.6), (1.8, 0.6), (2.6, 1.8), (3.6, 0.5), (6.4, 0.5), (7.1, 1.6), (8.2, 0.5),
                (11.6, 0.6), (12.6, 2.0), (13.8, 0.6), (20.4, 1.2)])
    return objs


# --------------------------------------------------------------------------
# Backdrop: horizon line, halo, vanishing bloom, crystal shards
# --------------------------------------------------------------------------

def build_backdrop(coll):
    W, H = 3200.0, 1800.0
    me = bpy.data.meshes.new("Warp backdrop")
    me.from_pydata([(-W / 2, -H / 2, 0), (W / 2, -H / 2, 0), (W / 2, H / 2, 0), (-W / 2, H / 2, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Warp backdrop | horizon & core", me)
    coll.objects.link(ob)
    ob.location = (0.0, BACKDROP_Y, HORIZON_Z)
    ob.rotation_euler = (math.radians(90), 0.0, 0.0)
    ob.visible_shadow = False
    ob.cycles.use_motion_blur = False

    m = bpy.data.materials.new("Warp backdrop | horizon light")
    nt = m.node_tree
    nt.nodes.clear()
    b = NT(nt)
    out = b.node("ShaderNodeOutputMaterial")
    tc = b.node("ShaderNodeTexCoord")
    lx, ly, _ = b.sep(sock(tc, "Object", out=True))
    D = -BACKDROP_Y
    ax = b.math("DIVIDE", lx, D)
    ay = b.math("DIVIDE", ly, D)
    aax = b.math("ABSOLUTE", ax)
    aay = b.math("ABSOLUTE", ay)

    line_gain = b.value("Horizon line", 2.0)
    halo_gain = b.value("Horizon halo", 1.0)
    core_gain = b.value("Vanishing core", 1.0)
    shard_gain = b.value("Crystal shards", 1.0)
    shard_phase = b.value("Shard phase", 0.0)

    # Hairline: gaussian across, brightest toward the centre.
    across = b.math("EXPONENT", b.math("MULTIPLY", -1.0, b.math("POWER", b.math("DIVIDE", aay, 0.0026), 2.0)))
    centre = b.math("MULTIPLY_ADD", b.expdecay(aax, 0.45), 0.6, 0.4)
    line = b.math("MULTIPLY", b.math("MULTIPLY", across, centre), line_gain.outputs[0])

    halo = b.math("MULTIPLY", b.expdecay(aay, 0.012), b.expdecay(aax, 0.6))
    halo = b.math("MULTIPLY", b.math("MULTIPLY", halo, 0.35), halo_gain.outputs[0])

    r = b.math("SQRT", b.math("ADD", b.math("MULTIPLY", ax, ax), b.math("MULTIPLY", ay, ay)))
    core = b.math("ADD", b.expdecay(r, 0.010), b.math("MULTIPLY", b.expdecay(r, 0.055), 0.30))
    core = b.math("MULTIPLY", core, core_gain.outputs[0])

    # Crystal shards: angular noise around the vanishing point, mostly above.
    phi = b.math("ARCTAN2", ay, ax)
    noise = b.node("ShaderNodeTexNoise", noise_dimensions="1D")
    b.link(b.math("MULTIPLY_ADD", phi, 2.2, shard_phase.outputs[0]), sock(noise, "W"))
    sock(noise, "Scale").default_value = 1.6
    sock(noise, "Detail").default_value = 3.0
    sock(noise, "Roughness").default_value = 0.55
    sh = b.math("MAXIMUM", b.math("SUBTRACT", sock(noise, "Fac", out=True), 0.56), 0.0)
    sh = b.math("POWER", b.math("MULTIPLY", sh, 4.0), 1.3)
    radial = b.math("MULTIPLY", b.expdecay(r, 0.11), b.smooth(0.004, 0.03, r))
    above = b.math("MULTIPLY_ADD", b.smooth(0.0, 0.03, ay), 0.97, 0.03)
    shards = b.math("MULTIPLY", b.math("MULTIPLY", sh, radial), above)
    shards = b.math("MULTIPLY", shards, shard_gain.outputs[0])

    haze = b.math("MULTIPLY", b.expdecay(r, 0.7), 0.16)

    def tinted(scalar, rgb):
        return b.vmath("SCALE", rgb, scale=scalar)

    col = tinted(line, (0.78, 0.92, 1.0))
    for s, rgb in ((halo, (0.30, 0.55, 1.0)), (core, (0.55, 0.85, 1.0)),
                   (shards, (0.40, 0.50, 1.0)), (haze, (0.06, 0.12, 0.45))):
        col = b.vmath("ADD", col, tinted(s, rgb))
    em = b.node("ShaderNodeEmission")
    b.link(col, sock(em, "Color"))
    sock(em, "Strength").default_value = 1.0
    b.link(em.outputs[0], out.inputs[0])
    me.materials.append(m)

    key_socket(line_gain.outputs[0], [(0.0, 14.0), (0.6, 7.0), (1.2, 5.5), (9.5, 5.5), (16.0, 7.0), (18.5, 10.0), (20.4, 20.0)])
    key_socket(halo_gain.outputs[0], [(0.0, 4.0), (1.0, 1.0), (9.5, 1.1), (16.5, 2.2), (20.4, 6.0)])
    key_socket(core_gain.outputs[0], [(0.0, 40.0), (0.6, 4.0), (1.2, 0.8), (9.5, 0.9), (11.0, 2.8),
                                      (14.0, 7.0), (16.5, 11.0), (18.5, 16.0), (20.4, 40.0)])
    # The superstar carries the crystalline form now; shards stay as faint texture.
    key_socket(shard_gain.outputs[0], [(0.0, 1.5), (1.0, 0.6), (5.0, 0.8), (9.5, 0.6), (16.5, 1.0), (20.4, 2.0)])
    key_socket(shard_phase.outputs[0], [(0.0, 0.0), (20.4, 3.0)], interp="LINEAR")
    return ob


# --------------------------------------------------------------------------
# Superstar silhouette (stands in for the reference's butterfly)
# --------------------------------------------------------------------------
#
# Reference: a translucent blue, glassy butterfly sits at the vanishing point
# with wings spread to camera from ~2 s to ~9 s, is swallowed by the growing
# core bloom, then returns 14-17.25 s as a white backlit silhouette (about 23%
# of frame width) flexing its wings roughly once a second before it dissolves
# into the whiteout. Here the project's screenprint superstar takes only the late,
# white role: hidden through the cruise, fading in from 12.5 s, no wing flex.

STAR_TEXTURE = os.path.join(REPO, "textures", "props", "screenprint_star.png")
STAR_DIST = 1350.0
STAR_SIZE = 360.0   # ~20% of frame width at STAR_DIST with the 28 mm lens
STAR_BLUR = 0.011   # UV radius of the soft-focus taps


def build_superstar(coll):
    me = bpy.data.meshes.new("Superstar | tunnel silhouette")
    h = 0.5
    me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    ob = bpy.data.objects.new("Superstar | tunnel silhouette", me)
    coll.objects.link(ob)
    ob.location = (0.0, -STAR_DIST, HORIZON_Z + 0.006 * STAR_DIST)  # centred just above the hairline
    ob.rotation_mode = "XYZ"
    # Face the chase camera (which looks down -Y) without mirroring the print.
    ob.rotation_euler = (math.radians(90), 0.0, math.radians(180))
    ob.visible_shadow = False
    ob.cycles.use_motion_blur = False

    img = bpy.data.images.load(STAR_TEXTURE, check_existing=True)
    img.name = "Superstar | screenprint star"
    img.colorspace_settings.name = "Non-Color"

    m = bpy.data.materials.new("Superstar | tunnel silhouette")
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    nt = m.node_tree
    nt.nodes.clear()
    b = NT(nt)
    out = b.node("ShaderNodeOutputMaterial")
    uvn = b.node("ShaderNodeUVMap", uv_map="UVMap")

    # Soft focus: average five taps of the ink so the grainy print reads as a glow.
    taps = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7), (-0.7, -0.7)]
    acc = None
    for dx, dy in taps:
        tex = b.node("ShaderNodeTexImage", image=img, interpolation="Cubic", extension="CLIP")
        b.link(b.vmath("ADD", uvn.outputs[0], (dx * STAR_BLUR, dy * STAR_BLUR, 0.0)), tex.inputs[0])
        r = b.sep(tex.outputs[0])[0]
        acc = r if acc is None else b.math("ADD", acc, r)
    mask = b.math("MULTIPLY", acc, 1.0 / len(taps))

    presence = b.value("Star presence", 0.0)
    whiteness = b.value("Star whiteness", 0.0)
    facet_w = b.value("Facet drift", 0.0)

    # Crystalline facets for the blue phase: Voronoi cells shimmer across the ink.
    vor = b.node("ShaderNodeTexVoronoi", voronoi_dimensions="4D", feature="F1")
    b.link(uvn.outputs[0], sock(vor, "Vector"))
    b.link(facet_w.outputs[0], sock(vor, "W"))
    sock(vor, "Scale").default_value = 7.0
    facet = b.math("MULTIPLY_ADD", b.sep(sock(vor, "Color", out=True))[0], 0.6, 0.55)
    glass = b.math("MULTIPLY", mask, facet)

    # Blue glass -> white silhouette, blended by "Star whiteness".
    blue_k = b.math("MULTIPLY", glass, 0.6)
    white_k = b.math("MULTIPLY", mask, 1.7)
    k = b.math("ADD", b.math("MULTIPLY", blue_k, b.math("SUBTRACT", 1.0, whiteness.outputs[0])),
               b.math("MULTIPLY", white_k, whiteness.outputs[0]))
    k = b.math("MULTIPLY", k, presence.outputs[0])
    col = b.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
    b.link(whiteness.outputs[0], sock(col, "Factor", typ="VALUE"))
    sock(col, "A", typ="RGBA").default_value = (0.08, 0.26, 1.0, 1.0)
    sock(col, "B", typ="RGBA").default_value = (0.85, 0.95, 1.0, 1.0)

    em = b.node("ShaderNodeEmission")
    b.link(sock(col, "Result", out=True, typ="RGBA"), sock(em, "Color"))
    b.link(k, sock(em, "Strength"))
    tr = b.node("ShaderNodeBsdfTransparent")
    add = b.node("ShaderNodeAddShader")
    b.link(tr.outputs[0], add.inputs[0])
    b.link(em.outputs[0], add.inputs[1])
    b.link(add.outputs[0], out.inputs[0])
    me.materials.append(m)

    # Hidden for the cruise; fades in out of the core bloom as the shot nears its
    # end, then the breakthrough whiteout swallows it.
    key_socket(presence.outputs[0], [(0.0, 0.0), (12.5, 0.0), (14.5, 1.0), (18.6, 1.0), (19.8, 0.0), (20.4, 0.0)])
    key_socket(whiteness.outputs[0], [(0.0, 1.0)])
    key_socket(facet_w.outputs[0], [(0.0, 0.0), (20.4, 2.5)], interp="LINEAR")

    # Size: slow approach in each phase.
    s = STAR_SIZE
    for t, f in ((12.5, 0.9), (19.8, 1.3)):
        ob.scale = (s * f, s * f, 1.0)
        ob.keyframe_insert("scale", frame=fr(t))

    # No wing flex: the star keeps its printed proportions (the reference
    # butterfly flaps; the superstar deliberately does not).

    # Slow roll wobble about the view axis.
    ob.keyframe_insert("rotation_euler", index=1, frame=F_START)
    add_noise(ob, "rotation_euler", 1, strength=0.09, scale=70, phase=41.0)
    return ob


# --------------------------------------------------------------------------
# Lights
# --------------------------------------------------------------------------

def area(coll, name, loc, rot, color, power, size):
    ld = bpy.data.lights.new(name, "AREA")
    ld.color = color
    ld.energy = power
    ld.size = size
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = [math.radians(a) for a in rot]
    coll.objects.link(ob)
    return ob


def build_lights(coll):
    # Area lights emit along their local -Z.
    key = area(coll, "Tunnel core | front key", (0.0, -5.5, HORIZON_Z + 0.2), (-90, 0, 0), (0.75, 0.9, 1.0), 120, 4.0)
    floor = area(coll, "Streak floor | blue bounce", (0.0, 0.6, -2.4), (0, 0, 0), (0.25, 0.42, 1.0), 220, 5.0)
    chase = area(coll, "Chase | soft fill", (0.6, 5.0, 1.6), (72, 0, 180), (0.80, 0.88, 1.0), 160, 3.0)
    rim = area(coll, "Violet pulse | rim", (-1.8, -1.2, 0.6), (-90, 0, -60), (0.55, 0.2, 1.0), 0, 1.5)
    rim.rotation_euler = (math.radians(90), 0, math.radians(-120))
    key_curve(key.data, "energy", [(0.0, 900), (0.6, 220), (1.2, 120), (9.5, 130), (16.5, 320), (18.5, 700), (20.4, 2500)])
    key_curve(floor.data, "energy", [(0.0, 600), (1.0, 220), (9.5, 220), (16.5, 380), (20.4, 900)])
    key_curve(rim.data, "energy", [(0.0, 0), (13.8, 0), (14.1, 260), (14.5, 260), (14.9, 0), (20.4, 0)])
    return key, floor, chase, rim


# --------------------------------------------------------------------------
# Compositor (node-group compositor, 5.x)
# --------------------------------------------------------------------------

def build_compositor(sc, cam):
    ng = bpy.data.node_groups.new("Star tunnel | warp grade", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    b = NT(ng)
    rl = b.node("CompositorNodeRLayers")
    rl.scene = sc

    def glare(img, typ, **vals):
        n = b.node("CompositorNodeGlare")
        b.link(img, sock(n, "Image"))
        sock(n, "Type").default_value = typ
        sock(n, "Quality").default_value = "High"
        for k, v in vals.items():
            sock(n, k).default_value = v
        return n

    beams = glare(sock(rl, "Image", out=True), "Sun Beams", Threshold=1.2, Strength=0.35, Size=0.35)
    beams.name = beams.label = "VP sun beams"
    streaks = glare(sock(beams, "Image", out=True), "Streaks", Threshold=1.4, Strength=0.55,
                    Streaks=2, Fade=0.92, **{"Streaks Angle": 0.0, "Iterations": 4})
    streaks.name = streaks.label = "Anamorphic horizon streak"
    bloom = glare(sock(streaks, "Image", out=True), "Bloom", Threshold=0.9, Strength=0.45, Size=0.8,
                  Tint=(0.62, 0.82, 1.0, 1.0))
    bloom.name = bloom.label = "Halation bloom"

    lens = b.node("CompositorNodeLensdist")
    lens.name = lens.label = "End glitch | dispersion"
    b.link(sock(bloom, "Image", out=True), sock(lens, "Image"))
    expo = b.node("CompositorNodeExposure")
    expo.name = expo.label = "Breakthrough exposure"
    b.link(lens.outputs[0], sock(expo, "Image"))
    white = b.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
    white.name = white.label = "Whiteout"
    b.link(expo.outputs[0], sock(white, "A", typ="RGBA"))
    sock(white, "B", typ="RGBA").default_value = (1.7, 2.4, 3.2, 1.0)
    go = b.node("NodeGroupOutput")
    b.link(sock(white, "Result", out=True, typ="RGBA"), go.inputs[0])

    key_socket(sock(white, "Factor", typ="VALUE"), [(0.0, 0.3), (0.3, 0.12), (0.7, 0.0),
                                                     (19.4, 0.0), (20.4, 0.18)])
    key_socket(sock(expo, "Exposure"), [(0.0, 3.2), (0.3, 1.8), (0.7, 0.4), (1.1, 0.0), (16.5, 0.0), (18.5, 0.6), (20.4, 1.9)])
    key_socket(sock(lens, "Dispersion"), [(0.0, 0.0), (17.6, 0.0), (19.0, 0.035), (20.4, 0.08)])
    key_socket(sock(lens, "Distortion"), [(0.0, 0.0), (17.6, 0.0), (20.4, -0.04)])
    key_socket(sock(beams, "Strength"), [(0.0, 0.5), (1.0, 0.2), (9.5, 0.2), (16.5, 0.35), (20.4, 0.7)])

    # Aim the sun beams at the vanishing point: follow the horizon track.
    sp = sock(beams, "Sun Position")
    for t, h in HORIZON_TRACK:
        v = list(sp.default_value)
        v[0], v[1] = 0.5, 1.0 - h
        sp.default_value = v
        sp.keyframe_insert("default_value", frame=fr(t))
    return ng


# --------------------------------------------------------------------------

def main():
    sc = setup_scene()
    root = sc.collection
    c_char = new_collection("01  Astro Boy", root)
    c_cam = new_collection("02  Chase camera", root)
    c_tunnel = new_collection("03  Star tunnel", root)
    c_light = new_collection("04  Tunnel light", root)

    build_character(sc, c_char)
    cam = build_camera(sc, c_cam)
    build_streaks(sc, c_tunnel)
    build_backdrop(c_tunnel)
    build_superstar(c_tunnel)
    build_lights(c_light)
    build_compositor(sc, cam)

    sc["reference"] = "references/superstar_008/fortnite_travis_scott_astronomical/shots/shot_95_star_tunnel_flight.mp4"
    sc["build_script"] = "scripts/build_superstar_008_star_tunnel.py"
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print("BUILD> saved", OUT_BLEND, "frames", F_START, F_END)


if __name__ == "__main__":
    main()
