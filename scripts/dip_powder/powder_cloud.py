"""Play the cached burst in Blender: Geometry Nodes reads two neighbouring files and blends between them.

SPEED_RAMP["source_frame"] says which moment to show and SPEED_RAMP["speed"] how fast it is passing, which
sets the motion blur. No add-on, handler or script has to run when the shot is opened.
"""

from math import exp, pi

import bpy

import burst_sim as sim
import dip_style as d

FOLDER = "//../cache/dip_powder_06_coral_burst/"
MOUTH = (0.0, 0.0, sim.RIM)
# How the plumes come apart into dry powder. eddies: how far the air's churn carries the grains, on patches of about 1 / scale.
# spray, ahead: how far a grain flies past or short of its place, and how far ahead a few get, as shares of its way from the mouth.
# fuzz, stray: every grain's own small wander, and that of a few. coarse, wider: the share of coarser grains and how much wider.
LOOSE = dict(eddies=0.55, scale=0.9, detail=5.0, rough=0.66, spray=0.035, ahead=0.20, fuzz=0.012, stray=0.07, coarse=0.02, wider=2.2)
RUSH = 0.20      # how much wider the cloud gets once time starts again, on top of the simulation, so the restart is seen


def grain_material(name, rgb, deep=True):
    """Dry pigment: matte, evenly coloured, letting a little light through its edges.

    Inside a cloud, light bounces from grain to grain many times and every bounce deepens the colour. So
    there (deep) each grain is paler than the powder looks: this inverts most of that build-up, and the thick
    of the cloud matches the jar. Grains lying one by one on the stage keep the powder's own colour.
    """
    base = d.linear(rgb)
    if deep:
        base = tuple(1 - exp(0.82 * (-5.09406 * a + 2.61188 * a**2 - 4.31805 * a**3)) for a in (min(c, 0.93) for c in base))
    m = d.material(name, base, rough=1.0, Specular_IOR_Level=0.0)
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    diff, trans, mix = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeBsdfTranslucent"), nt.nodes.new("ShaderNodeMixShader")
    diff.inputs[0].default_value = trans.inputs[0].default_value = (*base, 1)
    mix.inputs[0].default_value = 0.25
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    nt.links.new(diff.outputs[0], mix.inputs[1])
    nt.links.new(trans.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


class Tree:
    """A new geometry node group with short helpers for adding and wiring nodes."""

    def __init__(self, name, inputs):
        self.group = bpy.data.node_groups.new(name, "GeometryNodeTree")
        face = self.face = self.group.interface
        face.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        for label, value in inputs.items():
            face.new_socket(label, in_out="INPUT", socket_type="NodeSocketFloat").default_value = value
        face.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.N, self.L = self.group.nodes, self.group.links
        self.input, self.output = self.N.new("NodeGroupInput"), self.N.new("NodeGroupOutput")

    def __call__(self, kind, op=None, dtype=None, **inputs):
        """Add a node. Inputs are named, or numbered as _0, _1...; a value can be another node's output."""
        n = self.N.new(kind)
        if dtype:
            n.data_type = dtype
        if op:
            n.operation = op
        for k, v in inputs.items():
            s = n.inputs[int(k[1:])] if k[0] == "_" and k[1:].isdigit() else n.inputs[k.replace("_", " ")]
            if hasattr(v, "links"):
                self.L.new(v, s)
            else:
                s.default_value = v
        return n

    def random(self, lo, hi, seed=0):
        """A steady random number per grain."""
        n = self.N.new("FunctionNodeRandomValue")
        n.data_type = "FLOAT"
        for s, v in zip([q for q in n.inputs if q.type == "VALUE" and q.name in ("Min", "Max")], (lo, hi)):
            s.default_value = v
        n.inputs["Seed"].default_value = seed
        return next(q for q in n.outputs if q.type == "VALUE")

    def random_vector(self, seed):
        """A steady random vector per grain, each part between -1 and 1."""
        n = self.N.new("FunctionNodeRandomValue")
        n.data_type = "FLOAT_VECTOR"
        for s, v in zip([q for q in n.inputs if q.type == "VECTOR"], (-1.0, 1.0)):
            s.default_value = (v,) * 3
        n.inputs["Seed"].default_value = seed
        return next(q for q in n.outputs if q.type == "VECTOR")

    def modifier(self, o):
        """Put the group on an object; hands back its inputs and their driver paths by name."""
        for i, n in enumerate(self.N):
            n.location = ((i % 8) * 220, -(i // 8) * 260)
        mod = o.modifiers.new(self.group.name, "NODES")
        mod.node_group = self.group
        # Blender 5.3 keeps modifier values under properties.inputs
        mine = [q for q in self.face.items_tree if q.in_out == "INPUT" and q.name != "Geometry"]
        return {q.name: getattr(mod.properties.inputs, q.identifier) for q in mine}, {q.name: f'modifiers["{mod.name}"].properties.inputs.{q.identifier}.value' for q in mine}


def loosen(node, at, rush, begun):
    """Dry powder, not silk: small eddies ruffle the plumes, every grain strays a little and a few fly well ahead.

    It depends only on where a grain is and which grain it is, so it is smooth in motion and perfectly still in the freeze.
    rush = how much farther out every grain is by now, as a share of its way from the mouth.
    begun = 0 while the powder still lies in the jar the way shot 5 shows it, 1 once it is in the air.
    """
    q = LOOSE
    out = node("ShaderNodeVectorMath", "SUBTRACT", _0=at, _1=MOUTH).outputs[0]
    far = node("ShaderNodeVectorMath", "LENGTH", _0=out).outputs["Value"]

    def grown(v, near, clear):
        """Nothing at the mouth, so the neck stays clean; all of it once the grains are this far out."""
        g = node("ShaderNodeMapRange", Value=far, From_Min=near, From_Max=clear, To_Min=0.0, To_Max=1.0)
        g.interpolation_type = "SMOOTHSTEP"
        return node("ShaderNodeVectorMath", "SCALE", _0=v, Scale=g.outputs[0]).outputs[0]

    rare = lambda seed: node("ShaderNodeMath", "POWER", _0=node.random(0, 1, seed), _1=6.0).outputs[0]      # near 0 for most grains, near 1 for a few
    add = lambda a, b: node("ShaderNodeVectorMath", "ADD", _0=a, _1=b).outputs[0]
    churn = node("ShaderNodeTexNoise", Vector=at, Scale=q["scale"], Detail=q["detail"], Roughness=q["rough"]).outputs["Color"]
    churn = node("ShaderNodeVectorMath", "MULTIPLY_ADD", _0=churn, _1=(2 * q["eddies"],) * 3, _2=(-q["eddies"],) * 3).outputs[0]
    reach = node("ShaderNodeMath", "MULTIPLY_ADD", _0=rare(21), _1=q["ahead"], _2=node.random(-q["spray"], q["spray"], 22)).outputs[0]
    reach = node("ShaderNodeMath", "ADD", _0=reach, _1=rush).outputs[0]
    spray = node("ShaderNodeVectorMath", "SCALE", _0=out, Scale=reach).outputs[0]
    size = node("ShaderNodeMath", "MULTIPLY_ADD", _0=rare(23), _1=q["stray"], _2=q["fuzz"]).outputs[0]
    fuzz = node("ShaderNodeVectorMath", "SCALE", _0=add(node.random_vector(24), node.random_vector(25)), Scale=size).outputs[0]
    moved = add(grown(add(churn, spray), 0.10, 2.0), grown(fuzz, 0.0, 0.5))
    return add(at, node("ShaderNodeVectorMath", "SCALE", _0=moved, Scale=begun).outputs[0])


def cloud(name, collection, parent=None, folder=FOLDER, radius=0.00125, rgb=d.POWDER["MNS"], last=round(sim.END * sim.RATE)):
    """An object holding the burst, its modifier inputs by name ("Moment", "Speed", "Grain radius") and their driver paths."""
    node = Tree("Powder burst", {"Moment": 0.0, "Speed": 0.0, "Grain radius": radius})
    N, L, gi, go = node.N, node.L, node.input, node.output
    at = node("ShaderNodeClamp", _0=gi.outputs["Moment"], _1=0.0, _2=float(last))
    lo = node("ShaderNodeMath", "FLOOR", _0=at.outputs[0])
    hi = node("ShaderNodeMath", "MINIMUM", _0=node("ShaderNodeMath", "ADD", _0=lo.outputs[0], _1=1.0).outputs[0], _1=float(last))
    part = node("ShaderNodeMath", "SUBTRACT", _0=at.outputs[0], _1=lo.outputs[0])

    def read(index):
        """Import grains_####.ply. The number is padded by adding 10000 and dropping the first digit."""
        big = node("ShaderNodeMath", "ADD", _0=index, _1=10000.0)
        text = node("FunctionNodeValueToString", _0=big.outputs[0])
        cut = node("FunctionNodeSliceString", String=text.outputs[0], Position=1, Length=4)
        join = N.new("GeometryNodeStringJoin")
        for piece in (".ply", cut.outputs[0], folder + "grains_"):      # a multi-input socket stacks newest first
            if isinstance(piece, str):
                s = N.new("FunctionNodeInputString")
                s.string = piece
                piece = s.outputs[0]
            L.new(piece, join.inputs["Strings"])
        ply = N.new("GeometryNodeImportPLY")
        L.new(join.outputs[0], ply.inputs[0])
        return ply.outputs[0]

    a, b = read(lo.outputs[0]), read(hi.outputs[0])
    here = N.new("GeometryNodeInputPosition")
    there = node("GeometryNodeSampleIndex", dtype="FLOAT_VECTOR")
    L.new(b, there.inputs["Geometry"])
    L.new(here.outputs[0], there.inputs["Value"])
    L.new(N.new("GeometryNodeInputIndex").outputs[0], there.inputs["Index"])
    step = sim.SPAN / 65535
    move = node("ShaderNodeVectorMath", "SUBTRACT", _0=there.outputs[0], _1=here.outputs[0])
    slide = node("ShaderNodeVectorMath", "SCALE", _0=move.outputs[0], Scale=part.outputs[0])
    mid = node("ShaderNodeVectorMath", "ADD", _0=here.outputs[0], _1=slide.outputs[0])
    world = node("ShaderNodeVectorMath", "ADD", _0=node("ShaderNodeVectorMath", "SCALE", _0=mid.outputs[0], Scale=step).outputs[0], _1=sim.CORNER)
    pace = node("ShaderNodeMath", "MULTIPLY", _0=gi.outputs["Speed"], _1=step * d.FPS)
    vel = node("ShaderNodeVectorMath", "SCALE", _0=move.outputs[0], Scale=pace.outputs[0])
    keep = node("GeometryNodeStoreNamedAttribute", dtype="FLOAT_VECTOR")
    keep.inputs["Name"].default_value = "velocity"
    L.new(a, keep.inputs["Geometry"])
    L.new(vel.outputs[0], keep.inputs["Value"])
    place = N.new("GeometryNodeSetPosition")
    L.new(keep.outputs[0], place.inputs["Geometry"])
    late = node("ShaderNodeMapRange", Value=at.outputs[0], From_Min=sim.FREEZE * sim.RATE, From_Max=float(last), To_Min=0.0, To_Max=1.0)
    rush = node("ShaderNodeMath", "MULTIPLY", _0=node("ShaderNodeMath", "POWER", _0=late.outputs[0], _1=1.5).outputs[0], _1=RUSH)
    begun = node("ShaderNodeMapRange", Value=at.outputs[0], From_Min=0.0, From_Max=5.0, To_Min=0.0, To_Max=1.0)
    begun.interpolation_type = "SMOOTHSTEP"
    L.new(loosen(node, world.outputs[0], rush.outputs[0], begun.outputs[0]), place.inputs["Position"])
    # sieved powder: nearly all grains alike, one in fifty up to three times as wide, so the grain shows on a big screen
    big = node("ShaderNodeMapRange", Value=node.random(0, 1, 7), From_Min=1 - LOOSE["coarse"], From_Max=1.0, To_Min=0.0, To_Max=LOOSE["wider"])
    size = node("ShaderNodeMath", "ADD", _0=node.random(0.74, 1.24), _1=big.outputs[0])
    grain = node("ShaderNodeMath", "MULTIPLY", _0=size.outputs[0], _1=gi.outputs["Grain radius"])
    pts = node("GeometryNodeMeshToPoints", Mesh=place.outputs[0], Radius=grain.outputs[0])
    mat = node("GeometryNodeSetMaterial", Geometry=pts.outputs[0], Material=grain_material("Powder grains", rgb))
    L.new(mat.outputs[0], go.inputs[0])
    o = d.new_object(name, bpy.data.meshes.new(name), collection, parent)
    return o, *node.modifier(o)


def frozen(name, burst, moment):
    """The same cloud at one moment. Nothing animates it, so Blender works the grains out once and not several times per frame."""
    o = d.new_object(name, bpy.data.meshes.new(name), burst.users_collection[0], burst.parent)
    mod = o.modifiers.new(burst.modifiers[0].name, "NODES")
    group = mod.node_group = burst.modifiers[0].node_group
    for q in group.interface.items_tree:
        if q.in_out == "INPUT" and q.name in ("Moment", "Speed"):
            getattr(mod.properties.inputs, q.identifier).value = moment if q.name == "Moment" else 0.0
    return o


def veil(name, collection, loc, turn=0.0, rgb=d.POWDER["MNS"], reach=1.6, radius=0.0007, amount=None):
    """One even layer of grains on the stage, thinning out with distance. No two grains ever touch.

    amount = [(frame, 0 to 1)] shrinks or grows every grain together, so the layer can melt away.
    A hidden second object holds where the grains lie. Nothing animates it, so Blender works that out once
    when the shot opens instead of several times per frame.
    """
    lay = Tree("Powder veil layout", {})
    here = lay("GeometryNodeInputPosition")
    oval = lay("ShaderNodeVectorMath", "MULTIPLY", _0=here.outputs[0], _1=(1.0 / reach, 0.74 / reach, 0))
    far = lay("ShaderNodeVectorMath", "LENGTH", _0=oval.outputs[0])
    drift = lay("ShaderNodeTexNoise", Vector=here.outputs[0], Scale=0.75, Detail=4.0, Roughness=0.55)
    edge = lay("ShaderNodeMath", "MULTIPLY_ADD", _0=drift.outputs[0], _1=0.9, _2=-0.45)
    out = lay("ShaderNodeMath", "ADD", _0=far.outputs["Value"], _1=edge.outputs[0])
    thick = lay("ShaderNodeMapRange", Value=out.outputs[0], From_Min=1.0, From_Max=0.12, To_Min=0.0, To_Max=1.0)
    thick.interpolation_type = "SMOOTHERSTEP"
    # density is read at the corners of the faces, so the layer grows on a fine grid
    field = lay("GeometryNodeMeshGrid", Size_X=3.8 * reach, Size_Y=3.8 * reach, Vertices_X=140, Vertices_Y=140)
    spread = lay("GeometryNodeDistributePointsOnFaces")
    spread.distribute_method = "POISSON"
    lay.L.new(field.outputs[0], spread.inputs["Mesh"])
    spread.inputs["Distance Min"].default_value = 2.5 * radius
    spread.inputs["Density Max"].default_value = 0.42 / (pi * radius**2)
    lay.L.new(thick.outputs[0], spread.inputs["Density Factor"])
    full = lay("GeometryNodeSetPointRadius", _0=spread.outputs["Points"], Radius=lay.random(0.74 * radius, 1.24 * radius))
    lay.L.new(full.outputs[0], lay.output.inputs[0])
    plan = d.new_object(f"{name} layout", bpy.data.meshes.new(f"{name} layout"), collection)
    lay.modifier(plan)
    plan.hide_render = plan.hide_viewport = True

    node = Tree("Powder veil", {"Amount": 1.0})
    share = node.input.outputs["Amount"]
    grains = node("GeometryNodeObjectInfo", Object=plan)
    size = node("ShaderNodeMath", "MULTIPLY", _0=node("GeometryNodeInputRadius").outputs[0], _1=share)
    lift = node("ShaderNodeCombineXYZ", Z=size.outputs[0])
    rest = node("GeometryNodeSetPosition", Geometry=grains.outputs["Geometry"], Offset=lift.outputs[0])
    round_ = node("GeometryNodeSetPointRadius", _0=rest.outputs[0], Radius=size.outputs[0])
    mat = node("GeometryNodeSetMaterial", Geometry=round_.outputs[0], Material=grain_material(name, rgb, deep=False))
    show = node("GeometryNodeSwitch")           # nothing to draw once the grains have shrunk away
    show.input_type = "GEOMETRY"
    node.L.new(node("FunctionNodeCompare", "GREATER_THAN", _0=share, _1=0.0).outputs[0], show.inputs["Switch"])
    node.L.new(mat.outputs[0], next(q for q in show.inputs if q.name == "True" and q.enabled))
    node.L.new(next(q for q in show.outputs if q.enabled), node.output.inputs[0])
    o = d.new_object(name, bpy.data.meshes.new(name), collection, None, loc, (0, 0, turn))
    sockets, paths = node.modifier(o)
    for f, v in amount or ():
        sockets["Amount"].value = v
        o.keyframe_insert(paths["Amount"], frame=f)
    return o
