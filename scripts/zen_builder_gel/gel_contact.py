"""Geometry Nodes group: soft gel beads that flatten against each other, the paper and the jar.

Each bead is a plain sphere object in a control collection (its location is the centre, its
scale the radius). The group turns every vertex into a direction from its bead's centre and
pulls it in to the nearest contact plane with a smooth minimum, so neighbours share a flat
wall without ever intersecting. Move, scale or key a bead and the contacts follow.
"""

import bpy


def build(name, beads, jar, gel, bubble, jar_radius=1.517, jar_height=1.764):
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def option(label, kind, default, lo=None, hi=None):
        s = g.interface.new_socket(label, in_out="INPUT", socket_type=kind)
        if default is not None:
            s.default_value = default
        if lo is not None:
            s.min_value, s.max_value = lo, hi
        return s

    option("Firmness", "NodeSocketFloat", 15.0, 4, 60)
    option("Bulge", "NodeSocketFloat", 0.16, 0, 1)
    option("Bubbles", "NodeSocketFloat", 0.010, 0, 0.1)
    N, L = g.nodes, g.links.new
    x = [0]

    def node(kind, **props):
        n = N.new(kind)
        n.location = ((x[0] % 14) * 190, -(x[0] // 14) * 260)
        x[0] += 1
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def math(op, a, b=None, clamp=False):
        n = node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                s.default_value = v
            else:
                L(v, s)
        return n.outputs[0]

    def vec(op, a, b=None, scale=None):
        n = node("ShaderNodeVectorMath", operation=op)
        for s, v in zip(n.inputs, (a, b)):
            if v is None:
                continue
            if isinstance(v, tuple):
                s.default_value = v
            else:
                L(v, s)
        if scale is not None:
            if isinstance(scale, (int, float)):
                n.inputs["Scale"].default_value = scale
            else:
                L(scale, n.inputs["Scale"])
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def store(geo, label, value, kind="FLOAT", domain="POINT"):
        n = node("GeometryNodeStoreNamedAttribute", data_type=kind, domain=domain)
        n.inputs["Name"].default_value = label
        L(geo, n.inputs[0])
        sock = next(s for s in n.inputs if s.name == "Value" and s.enabled)
        if isinstance(value, (int, float)):
            sock.default_value = value
        else:
            L(value, sock)
        return n.outputs[0]

    def attr(label, kind="FLOAT"):
        n = node("GeometryNodeInputNamedAttribute", data_type=kind)
        n.inputs["Name"].default_value = label
        return next(s for s in n.outputs if s.enabled)

    gi, go = node("NodeGroupInput"), node("NodeGroupOutput")
    ci = node("GeometryNodeCollectionInfo", transform_space="RELATIVE")
    ci.inputs["Collection"].default_value = beads
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = False
    pos, idx = node("GeometryNodeInputPosition"), node("GeometryNodeInputIndex")
    scl = node("GeometryNodeInputInstanceScale")
    sx = node("ShaderNodeSeparateXYZ")
    L(scl.outputs[0], sx.inputs[0])
    inst = store(ci.outputs[0], "centre", pos.outputs[0], "FLOAT_VECTOR", "INSTANCE")
    inst = store(inst, "radius_", sx.outputs[0], "FLOAT", "INSTANCE")
    inst = store(inst, "bead", idx.outputs[0], "INT", "INSTANCE")
    pts = node("GeometryNodeInstancesToPoints")
    L(inst, pts.inputs[0])
    size = node("GeometryNodeAttributeDomainSize", component="POINTCLOUD")
    L(pts.outputs[0], size.inputs[0])
    real = node("GeometryNodeRealizeInstances")
    L(inst, real.inputs[0])
    c, r, me = attr("centre", "FLOAT_VECTOR"), attr("radius_"), attr("bead", "INT")

    def sample(source, label, kind, at):
        n = node("GeometryNodeSampleIndex", data_type=kind, domain="POINT")
        L(source, n.inputs[0])
        L(attr(label, kind), next(s for s in n.inputs if s.name == "Value" and s.enabled))
        L(at, n.inputs["Index"])
        return next(s for s in n.outputs if s.enabled)

    def every_bead(geo_in):
        """A loop over the beads: (repeat input, repeat output, iteration index)."""
        a, b = node("GeometryNodeRepeatInput"), node("GeometryNodeRepeatOutput")
        a.pair_with_output(b)
        L(size.outputs["Point Count"], a.inputs["Iterations"])
        L(geo_in, a.inputs["Geometry"])
        return a, b, a.outputs["Iteration"]

    def neighbour(i):
        """Bead i as seen from this one: (direction, distance, radius, 1 unless it is this bead)."""
        ci_, ri_ = sample(pts.outputs[0], "centre", "FLOAT_VECTOR", i), sample(pts.outputs[0], "radius_", "FLOAT", i)
        to_ = vec("SUBTRACT", ci_, c)
        differ = node("FunctionNodeCompare", data_type="INT", operation="NOT_EQUAL")
        ab = [s for s in differ.inputs if s.enabled]
        L(i, ab[0])
        L(me, ab[1])
        return to_, math("MAXIMUM", vec("LENGTH", to_), 1e-4), ri_, differ.outputs[0]

    # how hard each bead is squeezed, worked out once per bead
    first, last, i = every_bead(store(pts.outputs[0], "squash", 0.0))
    _, D, rj, other = neighbour(i)
    lap = math("MULTIPLY", math("DIVIDE", math("MAXIMUM", math("SUBTRACT", math("ADD", r, rj), D), 0.0), r), other)
    L(store(first.outputs["Geometry"], "squash", math("ADD", attr("squash"), lap)), last.inputs["Geometry"])
    squeezed = last.outputs["Geometry"]

    away = vec("NORMALIZE", vec("SUBTRACT", pos.outputs[0], c))
    geo = store(real.outputs[0], "dir", away, "FLOAT_VECTOR")
    geo = store(geo, "wall", 0.0)
    geo = store(geo, "squash", sample(squeezed, "squash", "FLOAT", me))
    d = attr("dir", "FLOAT_VECTOR")
    firm = gi.outputs["Firmness"]

    def plane(normal, dist):
        """(cos / distance) ^ firmness: this plane's share of the smooth minimum."""
        cosv = math("MAXIMUM", vec("DOT_PRODUCT", d, normal), 0.0)
        return math("POWER", math("DIVIDE", cosv, math("MAXIMUM", dist, math("MULTIPLY", r, 0.22))), firm)

    first, last, i = every_bead(geo)
    to, D, rj, other = neighbour(i)
    t = math("DIVIDE", math("SUBTRACT", math("ADD", math("MULTIPLY", D, D), math("MULTIPLY", r, r)), math("MULTIPLY", rj, rj)), math("MULTIPLY", D, 2.0))
    share = math("MULTIPLY", plane(vec("NORMALIZE", to), t), other)
    L(store(first.outputs["Geometry"], "wall", math("ADD", attr("wall"), share)), last.inputs["Geometry"])
    geo = last.outputs["Geometry"]

    # paper
    cz = node("ShaderNodeSeparateXYZ")
    L(c, cz.inputs[0])
    floor = plane((0, 0, -1), cz.outputs[2])
    # jar: the tangent plane at its closest point, easing off past the jar's own edges
    oi = node("GeometryNodeObjectInfo", transform_space="RELATIVE")
    oi.inputs["Object"].default_value = jar
    inv = node("FunctionNodeInvertMatrix")
    L(oi.outputs["Transform"], inv.inputs[0])
    loc = node("FunctionNodeTransformPoint")
    L(c, loc.inputs[0])
    L(inv.outputs[0], loc.inputs[1])
    lp = node("ShaderNodeSeparateXYZ")
    L(loc.outputs[0], lp.inputs[0])
    rho = math("SQRT", math("ADD", math("MULTIPLY", lp.outputs[0], lp.outputs[0]), math("MULTIPLY", lp.outputs[1], lp.outputs[1])))
    k = math("MINIMUM", math("DIVIDE", jar_radius, math("MAXIMUM", rho, 1e-4)), 1.0)
    near = node("ShaderNodeCombineXYZ")
    L(math("MULTIPLY", lp.outputs[0], k), near.inputs[0])
    L(math("MULTIPLY", lp.outputs[1], k), near.inputs[1])
    L(math("MINIMUM", math("MAXIMUM", lp.outputs[2], 0.0), jar_height), near.inputs[2])
    back = node("FunctionNodeTransformPoint")
    L(near.outputs[0], back.inputs[0])
    L(oi.outputs["Transform"], back.inputs[1])
    tj = vec("SUBTRACT", back.outputs[0], c)
    dist = vec("LENGTH", tj)
    facing = math("MAXIMUM", vec("DOT_PRODUCT", d, vec("NORMALIZE", tj)), 1e-3)
    flat = math("DIVIDE", math("MAXIMUM", dist, math("MULTIPLY", r, 0.22)), facing)
    hit = node("FunctionNodeTransformPoint")          # where this vertex would meet that plane, in the jar's space
    L(vec("ADD", c, vec("SCALE", d, scale=flat)), hit.inputs[0])
    L(inv.outputs[0], hit.inputs[1])
    hp = node("ShaderNodeSeparateXYZ")
    L(hit.outputs[0], hp.inputs[0])
    wide = math("SQRT", math("ADD", math("MULTIPLY", hp.outputs[0], hp.outputs[0]), math("MULTIPLY", hp.outputs[1], hp.outputs[1])))
    past = math("ADD", math("MAXIMUM", math("SUBTRACT", hp.outputs[2], jar_height), 0.0), math("MAXIMUM", math("SUBTRACT", wide, jar_radius), 0.0))
    past = math("DIVIDE", math("MULTIPLY", past, past), math("ADD", past, 0.10))   # a rounded start, so the rim leaves no crease
    jar_reach = math("ADD", flat, math("MULTIPLY", past, 2.0))
    press = math("ADD", math("DIVIDE", math("MAXIMUM", math("SUBTRACT", r, dist), 0.0), r), math("DIVIDE", math("MAXIMUM", math("SUBTRACT", r, cz.outputs[2]), 0.0), r))

    squash = math("MINIMUM", math("ADD", attr("squash"), press), 1.6)
    grown = math("MULTIPLY", r, math("ADD", math("MULTIPLY", squash, gi.outputs["Bulge"]), 1.0))
    total = math("ADD", math("ADD", attr("wall"), floor), math("POWER", math("DIVIDE", 1.0, grown), firm))
    rad = math("POWER", total, math("DIVIDE", -1.0, firm))
    # the jar joins with a rounder blend than bead against bead, so the bulge over its rim stays soft
    soft = 6.0
    rad = math("POWER", math("ADD", math("POWER", math("DIVIDE", 1.0, rad), soft), math("POWER", math("DIVIDE", 1.0, jar_reach), soft)), -1.0 / soft)
    geo = store(geo, "reach", rad)
    sp = node("GeometryNodeSetPosition")
    L(geo, sp.inputs[0])
    L(vec("ADD", c, vec("SCALE", d, scale=attr("reach"))), sp.inputs["Position"])
    sm = node("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = gel
    L(sp.outputs[0], sm.inputs[0])

    # air bubbles ride inside each bead
    pick = node("FunctionNodeRandomValue", data_type="BOOLEAN")
    L(gi.outputs["Bubbles"], pick.inputs["Probability"])
    pick.inputs["Seed"].default_value = 3
    m2p = node("GeometryNodeMeshToPoints")
    L(sp.outputs[0], m2p.inputs[0])
    L(next(s for s in pick.outputs if s.enabled), m2p.inputs["Selection"])

    def rnd(lo, hi, seed):
        n = node("FunctionNodeRandomValue", data_type="FLOAT")
        fl = [s for s in n.inputs if s.enabled]
        fl[0].default_value, fl[1].default_value = lo, hi
        n.inputs["Seed"].default_value = seed
        return next(s for s in n.outputs if s.enabled)

    sp2 = node("GeometryNodeSetPosition")
    L(m2p.outputs[0], sp2.inputs[0])
    L(vec("ADD", c, vec("SCALE", d, scale=math("MULTIPLY", attr("reach"), rnd(0.30, 0.90, 5)))), sp2.inputs["Position"])
    ico = node("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value = 1.0
    ico.inputs["Subdivisions"].default_value = 3
    sb = node("GeometryNodeSetMaterial")
    sb.inputs["Material"].default_value = bubble
    L(ico.outputs[0], sb.inputs[0])
    iop = node("GeometryNodeInstanceOnPoints")
    L(sp2.outputs[0], iop.inputs["Points"])
    L(sb.outputs[0], iop.inputs["Instance"])
    bs = math("MULTIPLY", math("POWER", rnd(0.0, 1.0, 8), 3.0), 0.040)
    L(math("MULTIPLY", math("ADD", bs, 0.010), math("ADD", math("MULTIPLY", r, 0.5), 0.45)), iop.inputs["Scale"])
    join = node("GeometryNodeJoinGeometry")
    L(iop.outputs[0], join.inputs[0])
    L(sm.outputs[0], join.inputs[0])
    smooth = node("GeometryNodeSetShadeSmooth")
    L(join.outputs[0], smooth.inputs[0])
    L(smooth.outputs[0], go.inputs[0])
    return g
