"""The background of the floating shots: a mesh gradient, several neighbouring colours melting into each other in soft,
slanted folds, as in the OPI shade film. One node group; every shot picks its own colours.

It is far behind the jar and adds only a breath of its colour to the light on it. Metal and glass never mirror it.
"""

import bpy

import dip_style as d

COLORS = ("Main", "Second", "Third", "Accent", "Deep")


def shown(rgb):
    """The scene-linear colour that the film's view transform (Khronos PBR Neutral) turns back into this sRGB colour."""
    c = [min(v, 0.97) for v in d.linear(rgb)]
    top = max(c)
    if top > 0.76:                                          # undo the shoulder above 0.76
        raw = 0.24**2 / (1 - top) - 0.24 + 0.76
        c = [v * raw / top for v in c]
    low = min(c)
    lift = (0.4 * low**0.5 if low < 0.04 else low + 0.04) - low
    return tuple(v + lift for v in c)


class Wire:
    """Short helpers for wiring a shader node tree."""

    def __init__(self, tree):
        self.tree, self.count = tree, 0

    def new(self, kind, **settings):
        n = self.tree.nodes.new("ShaderNode" + kind)
        n.location = (220 * (self.count % 9), -240 * (self.count // 9))
        self.count += 1
        for k, v in settings.items():
            setattr(n, k, v)
        return n

    def put(self, value, socket):
        if hasattr(value, "links"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, *values):
        n = self.new("Math", operation=op)
        for v, s in zip(values, n.inputs):
            self.put(v, s)
        return n.outputs[0]

    def smooth(self, value, lo, hi, a=0.0, b=1.0):
        n = self.new("MapRange", interpolation_type="SMOOTHERSTEP")
        for k, v in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (value, lo, hi, a, b)):
            self.put(v, n.inputs[k])
        return n.outputs[0]

    def mix(self, share, a, b):
        n = self.new("Mix", data_type="RGBA", clamp_factor=True)
        for k, v in zip(("Factor", "A", "B"), (share, a, b)):
            self.put(v, n.inputs[k])
        return n.outputs["Result"]

    def vector(self, x=0.0, y=0.0, z=0.0):
        n = self.new("CombineXYZ")
        for v, s in zip((x, y, z), n.inputs):
            self.put(v, s)
        return n.outputs[0]

    def noise(self, vector, scale=1.0, detail=0.0, w=0.0):
        n = self.new("TexNoise", noise_dimensions="4D")
        for k, v in (("Vector", vector), ("Scale", scale), ("Detail", detail), ("W", w)):
            self.put(v, n.inputs[k])
        return n


ALL_ROUND = "Mesh gradient, all round"
CIRCLE = 3.7                                                # a full turn in half picture widths, over 2 pi, at the burst's 65 mm lens


def group(name="Mesh gradient"):
    """The gradient as a node group, in two versions.

    "Mesh gradient" lies on a card behind the jar. Across and Up run -1 to 1 over the picture's width.
    "Mesh gradient, all round" closes on itself without a seam, for a camera that circles the jar. Its Across is an
    angle in radians and Up counts in half picture widths.
    Turn slowly reshapes the folds.
    """
    old = bpy.data.node_groups.get(name)
    if old:
        return old
    closed = name == ALL_ROUND
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    face = g.interface
    for label in ("Across", "Up"):
        face.new_socket(label, in_out="INPUT", socket_type="NodeSocketFloat")
    for label in COLORS:
        face.new_socket(label, in_out="INPUT", socket_type="NodeSocketColor")
    for label, v, lo, hi in (("Seed", 0.0, -100, 100), ("Turn", 0.0, -100, 100), ("Folds", 1.0, 0, 3), ("Accent side", 1.0, -1, 1), ("Accent height", 0.45, -2, 2), ("Deep height", 0.0, -2, 2), ("Slant", 1.0, -3, 3), ("Fold width", 1.0, 0.2, 5)):
        s = face.new_socket(label, in_out="INPUT", socket_type="NodeSocketFloat")
        s.default_value, s.min_value, s.max_value = v, lo, hi
    face.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    w = Wire(g)
    i, o = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    i.location, o.location = (-300, 0), (2200, 0)
    q = i.outputs
    m, seed = w.math, w.math("ADD", q["Seed"], q["Turn"])
    fine = m("DIVIDE", 1.0, q["Fold width"])

    def spot(across, up, wide, tall):
        """Where to read the noise: on a flat sheet, or on a drum whose two ends meet."""
        if not closed:
            return w.vector(m("MULTIPLY", across, wide), m("MULTIPLY", up, tall), 0.0)
        ring = m("MULTIPLY", CIRCLE, wide)
        return w.vector(m("MULTIPLY", m("COSINE", across), ring), m("MULTIPLY", up, tall), m("MULTIPLY", m("SINE", across), ring))

    # everything is bent by one slow, wide noise first: that is what makes the colours flow instead of sitting in blobs
    bend = w.new("SeparateColor")
    w.put(w.noise(spot(q["Across"], q["Up"], fine, fine), 0.85, 1.0, seed).outputs["Color"], bend.inputs[0])
    per = CIRCLE if closed else 1.0
    x = m("ADD", q["Across"], m("MULTIPLY", m("SUBTRACT", bend.outputs[0], 0.5), 0.95 / per))
    y = m("ADD", q["Up"], m("MULTIPLY", m("SUBTRACT", bend.outputs[1], 0.5), 0.75))
    # the folds lean to the right as they rise: `over` counts across them, `along` runs down their length
    over = m("SUBTRACT", x, m("MULTIPLY", m("MULTIPLY", y, q["Slant"]), 1 / per))
    along = m("MULTIPLY", y, 0.80) if closed else m("ADD", m("MULTIPLY", x, 0.35), m("MULTIPLY", y, 0.45))
    lay = spot(over, along, fine, fine)
    one, two = (w.noise(lay, s, 0.6, m("ADD", seed, k)).outputs[0] for s, k in ((1.05, 11.3), (1.35, 27.9)))
    color = w.mix(w.smooth(one, 0.34, 0.66), q["Main"], q["Second"])
    color = w.mix(m("MULTIPLY", w.smooth(two, 0.46, 0.70), 0.9), color, q["Third"])

    def far(at_x, at_y, sx, sy, x=x, y=y):
        side = m("SUBTRACT", x, at_x)
        if closed:                                          # the short way round
            side = m("MULTIPLY", m("ARCTAN2", m("SINE", side), m("COSINE", side)), CIRCLE)
        return m("SQRT", m("ADD", m("POWER", m("MULTIPLY", side, sx), 2.0), m("POWER", m("MULTIPLY", m("SUBTRACT", y, at_y), sy), 2.0)))

    edge = 1.12 / per
    # the deep side hardly bends, so it is always behind the name and white letters stay readable
    calm = m("ADD", q["Across"], m("MULTIPLY", m("SUBTRACT", bend.outputs[0], 0.5), 0.40 / per)), m("ADD", q["Up"], m("MULTIPLY", m("SUBTRACT", bend.outputs[1], 0.5), 0.35))
    color = w.mix(m("MULTIPLY", w.smooth(far(m("MULTIPLY", q["Accent side"], -0.74 / per), q["Deep height"], 1.20, 1.55, *calm), 1.10, 0.26), 0.96), color, q["Deep"])
    color = w.mix(m("MULTIPLY", w.smooth(far(m("MULTIPLY", q["Accent side"], edge), q["Accent height"], 1.0, 1.2), 0.85, 0.05), 0.95), color, q["Accent"])
    # soft folds of light, a wide set and a narrow one, like satin far out of focus
    long = spot(over, along, m("MULTIPLY", 2.1, fine), m("MULTIPLY", 0.75, fine))
    small = spot(over, along, m("MULTIPLY", 4.6, fine), m("MULTIPLY", 1.1, fine))
    wide = m("SUBTRACT", w.smooth(w.noise(long, 1.0, 0.5, m("ADD", seed, 41.0)).outputs[0], 0.28, 0.72), 0.5)
    thin = m("SUBTRACT", w.smooth(w.noise(small, 1.0, 0.3, m("ADD", seed, 57.0)).outputs[0], 0.30, 0.70), 0.5)
    # a fold catches light by turning paler and hides from it by turning richer, hardly darker: no grey in the hollows
    fold = lambda a, b: m("MULTIPLY", q["Folds"], m("ADD", m("MULTIPLY", wide, a), m("MULTIPLY", thin, b)))
    out = w.new("HueSaturation")
    w.put(color, out.inputs["Color"])
    w.put(m("SUBTRACT", 1.0, fold(0.15, 0.07)), out.inputs["Saturation"])
    w.put(m("ADD", 1.0, fold(0.075, 0.03)), out.inputs["Value"])
    g.links.new(out.outputs[0], o.inputs["Color"])
    return g


def material(name, colors, gradient=None, **settings):
    """colors = five sRGB colours in the order of COLORS.

    On a card, object space counts in half picture widths. The all-round version reads the direction from the object's
    middle, 0 being straight ahead of a camera in front of the label.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    w = Wire(nt)
    co, sep, node = w.new("TexCoord"), w.new("SeparateXYZ"), w.new("Group")
    node.node_tree, node.name, node.label = gradient or group(), "Mesh gradient", "Mesh gradient"
    nt.links.new(co.outputs["Object"], sep.inputs[0])
    x, y, z = sep.outputs
    if node.node_tree.name == ALL_ROUND:
        reach = w.math("SQRT", w.math("ADD", w.math("MULTIPLY", x, x), w.math("MULTIPLY", y, y)))
        x, y = w.math("ARCTAN2", x, y), w.math("DIVIDE", w.math("MULTIPLY", z, CIRCLE), reach)
    nt.links.new(x, node.inputs["Across"])
    nt.links.new(y, node.inputs["Up"])
    for k, rgb in zip(COLORS, colors):
        node.inputs[k].default_value = (*shown(rgb), 1)
    for k, v in settings.items():
        node.inputs[k.replace("_", " ")].default_value = v
    em, out = w.new("Emission"), w.new("OutputMaterial")
    nt.links.new(node.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*d.linear(colors[0]), 1)
    return m


def fading(o, keys):
    """Let a gradient card melt away. keys = [(frame, 0..1)], kept in the object's own alpha."""
    nt = o.data.materials[0].node_tree
    new = lambda k: nt.nodes.new("ShaderNode" + k)
    info, clear, mix = new("ObjectInfo"), new("BsdfTransparent"), new("MixShader")
    end = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    solid = end.links[0].from_socket
    for a, b in ((info.outputs["Alpha"], mix.inputs[0]), (clear.outputs[0], mix.inputs[1]), (solid, mix.inputs[2]), (mix.outputs[0], end)):
        nt.links.new(a, b)
    o.data.materials[0].surface_render_method = "BLENDED"
    for f, v in keys:
        o.color[3] = v
        o.keyframe_insert("color", index=3, frame=f)


def recolor(m, keys):
    """Change the five colours over time. keys = [(frame, five sRGB colours)], blended in display values, so it looks even."""
    q = m.node_tree.nodes["Mesh gradient"].inputs
    for (a, one), (b, two) in zip(keys, keys[1:]):
        steps = max(1, round((b - a) / 3))
        for i in range(steps + 1):
            t = i / steps
            t = t * t * (3 - 2 * t)
            for k, u, v in zip(COLORS, one, two):
                q[k].default_value = (*shown([p + (r - p) * t for p, r in zip(u, v)]), 1)
                q[k].keyframe_insert("default_value", frame=a + (b - a) * i / steps)
