"""What the four jars share when they are all in one picture: a soft form in each jar's colour, a long noodle that weaves
between them in the opening, another that carries the closing row, and the petal that sweeps past the lens at the loop.
"""

import numpy as np

import jelly as J

STEP = 2.32                                                 # between two jars of the closing row
FEET = (-0.88, -0.72, -0.98, -0.77)                         # how high each of them hangs, by its foot
THICK = 0.36                                                # the noodle's radius: its back carries the jars


def build(tray):
    x = [(i - 1.5) * STEP for i in range(4)]
    under = [(at, -0.02, z - THICK - 0.09) for at, z in zip(x, FEET)]      # where it climbs, a jar's edge just touches it
    between = lambda a, b, dip: ((a[0] + b[0]) / 2, -0.10, (a[2] + b[2]) / 2 - dip)
    path = [(-4.12, 1.04, 0.66), (-4.68, 0.84, 0.28), (-4.84, 0.46, -0.52), (-4.32, 0.10, -1.38), under[0], between(under[0], under[1], 0.10), under[1], between(under[1], under[2], 0.02), under[2], between(under[2], under[3], 0.12), under[3], (4.28, 0.10, -1.15), (4.76, 0.46, -0.40), (4.62, 0.84, 0.44), (4.04, 1.04, 0.76)]
    J.tube("Noodle", path, [0.30, 0.34, 0.36, 0.37] + [THICK] * 7 + [0.37, 0.36, 0.33, 0.28],
           rainbow("Noodle vinyl", [(0.0, (250, 150, 150)), (0.24, (238, 116, 140)), (0.42, (138, 118, 226)), (0.60, (176, 146, 240)), (0.80, (70, 186, 206)), (1.0, (120, 224, 208))]), tray("noodle"), rows=900, ring=72)
    # the opening: over the two high jars, under the two low ones, always behind them
    wave = [(-6.8, 1.8, -0.6), (-5.6, 1.8, 0.9), (-4.42, 1.75, 2.14), (-3.10, 1.75, 2.36), (-2.30, 1.75, 1.22), (-2.56, 1.3, -0.60), (-2.32, 0.7, -2.06), (-1.15, 0.4, -2.44), (0.04, 0.7, -1.94), (0.18, 1.3, -0.30), (0.00, 1.65, 1.42),
            (0.74, 1.75, 2.36), (1.98, 1.75, 2.28), (2.68, 1.7, 1.02), (2.16, 1.3, -0.70), (2.44, 0.7, -2.10), (3.52, 0.4, -2.42), (4.78, 0.8, -1.84), (5.6, 1.3, -0.4), (6.8, 1.6, 0.6)]
    J.tube("Wave", wave, [0.27] * len(wave), rainbow("Wave vinyl", [(0.0, (104, 112, 226)), (0.20, (138, 132, 240)), (0.40, (246, 132, 152)), (0.52, (244, 150, 178)), (0.68, (186, 156, 246)), (0.84, (92, 196, 214)), (1.0, (116, 224, 208))]), tray("wave"), rows=1400, ring=56)

    J.solid("Rose form", lambda P: J.melt(0.24, J.lump(P, (-0.55, 0, 0.30), (0.86, 0.70, 0.84)), J.lump(P, (0.55, 0.05, 0.62), (0.66, 0.58, 0.66)), J.lump(P, (0.20, 0, -0.62), (1.00, 0.76, 0.76))),
            (-1.8, -1.1, -1.7), (1.7, 1.1, 1.7), J.jelly("Peach jelly", (255, 178, 160), deep=(255, 150, 140), clear=0.45), tray("rose form"), step=0.036)
    J.solid("Midnight form", lambda P: J.melt(0.20, J.lump(P, (-0.50, 0, -0.30), (0.74, 0.62, 0.80)), J.lump(P, (0.30, 0, 0.52), (0.78, 0.64, 0.74)), J.lump(P, (0.98, 0, -0.42), (0.46, 0.44, 0.50))),
            (-1.6, -1.0, -1.5), (1.8, 1.0, 1.6), J.vinyl("Periwinkle vinyl", (128, 128, 232), edge=(196, 196, 255)), tray("midnight form"), step=0.034)
    J.solid("Violet form", lambda P: J.melt(0.22, J.lump(P, (-0.62, 0, 0.18), (0.62, 0.56, 0.62)), J.lump(P, (0.16, 0.05, 0.42), (0.80, 0.64, 0.80)), J.lump(P, (0.86, 0, -0.30), (0.62, 0.54, 0.66)), J.lump(P, (-0.10, 0, -0.62), (0.72, 0.58, 0.60))),
            (-1.7, -1.0, -1.6), (1.9, 1.0, 1.6), J.glitter("Lilac glitter", (186, 154, 244), flake=(252, 238, 255), size=0.022, share=0.34, edge=(232, 210, 255)), tray("violet form"), step=0.034)
    J.solid("Tide form", lambda P: J.melt(0.24, J.lump(P, (0.45, 0, 0.42), (0.82, 0.68, 0.82)), J.lump(P, (-0.55, 0.05, 0.02), (0.62, 0.56, 0.60)), J.lump(P, (0.30, 0, -0.66), (0.92, 0.72, 0.68))),
            (-1.6, -1.1, -1.7), (1.7, 1.1, 1.7), J.jelly("Aqua jelly", (126, 224, 214), deep=(70, 200, 200), clear=0.55), tray("tide form"), step=0.036)

    J.ball("Bubble", J.bubble("Bubble"), tray("bubble"))
    J.ball("Soap bubble", J.soap("Soap film"), tray("soap bubble"))
    J.ball("Pearl", J.pearl("Cream pearl", (255, 244, 230)), tray("pearl"))
    J.sparkle("Sparkle", J.glint(), tray("sparkle"))
    wipe(tray("wipe petal"))


def rainbow(name, stops):
    """Shades melting into each other along a noodle, from its first end to its last."""
    m = J.vinyl(name, (255, 255, 255))
    w, q = J._node(m)
    at, ramp = w.new("Attribute"), w.new("ValToRGB")
    at.attribute_name = "along"
    m.node_tree.links.new(at.outputs["Fac"], ramp.inputs[0])
    e = ramp.color_ramp
    e.interpolation = "B_SPLINE"
    e.elements[0].position, e.elements[1].position = stops[0][0], stops[-1][0]
    e.elements[0].color, e.elements[1].color = J.rgb(stops[0][1]), J.rgb(stops[-1][1])
    for p, c in stops[1:-1]:
        e.elements.new(p).color = J.rgb(c)
    w.put(ramp.outputs[0], q["Base Color"])
    return m


def wipe(c):
    """One petal of the inflated rose, so close to the lens that it is all soft colour. It carries some light of its own."""
    m = J.fade(J.vinyl("Wipe petal", (244, 150, 162)), (222, 92, 122), (252, 190, 184), 0.10, 0.90)
    nt = m.node_tree
    q = nt.nodes["Principled BSDF"].inputs
    nt.links.new(q["Base Color"].links[0].from_socket, q["Emission Color"])
    q["Emission Strength"].default_value = 0.45
    m.cycles.emission_sampling = "NONE"

    def patch(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        wide = 0.62 * (0.80 + 0.26 * v - 0.16 * v * v)
        return u * wide, 0.16 * u * u + 0.10 * v * v, 0.70 * v

    o = J.shell("Wipe petal", patch, 0.22, m, c, rings=64, segments=112, plump=0.6)
    o.visible_shadow = o.visible_glossy = o.visible_diffuse = o.visible_transmission = False


PIECES = []                                                 # shots 1 and 9 place these themselves, see build_shots.py
