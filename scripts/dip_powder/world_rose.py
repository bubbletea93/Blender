"""The world of Pyramid 385, Muted Dusty Rose.

Rose: a fat, inflated rose. Dusty: a plush powder puff with a satin bow. The jar sits on a satin cushion shaped like a
blossom. Round them apricot jelly, a pour of cream lacquer, a coral rubber ring, a twisted raspberry noodle, pearls and bubbles.
"""

from math import cos, pi, radians, sin

import numpy as np

import jelly as J
from worlds import Piece

# the shade itself from light to deep, and raspberry as the one loud note
CREAM, SHELL, BLUSH, APRICOT = (255, 240, 222), (255, 222, 204), (252, 200, 194), (255, 186, 150)
DUSTY, ROSE, RASPBERRY = (236, 150, 152), (230, 108, 130), (200, 36, 88)


def build(tray):
    flower(tray("rose"))
    puff(tray("powder puff"))
    seat(tray("cushion"))

    apricot = J.jelly("Apricot jelly", APRICOT, deep=(255, 170, 128), clear=0.45)
    J.solid("Lobe", lambda P: J.melt(0.24, J.lump(P, (-0.18, 0, 0.72), (0.98, 0.74, 0.80)), J.lump(P, (0.18, 0.05, -0.62), (1.06, 0.84, 0.90)), J.lump(P, (1.10, 0.1, 0.06), (0.42, 0.40, 0.42))),
            (-1.7, -1.3, -2.0), (2.0, 1.4, 2.0), apricot, tray("lobe"), step=0.034)

    # cream lacquer, caught as it runs over the edge: a soft cloud, one long neck and a drop that has just let go
    cream, c = J.lacquer("Cream lacquer", CREAM, edge=(255, 210, 188)), tray("pour")
    J.solid("Pour", lambda P: J.melt(0.15, J.lump(P, (-0.62, 0, 0.02), 0.50), J.lump(P, (0.06, 0.06, 0.40), 0.47), J.lump(P, (0.70, 0, 0.20), 0.36), J.noodle(P, (0.80, -0.04, 0.10), (0.98, -0.08, -0.62), 0.24, 0.13), J.lump(P, (1.00, -0.08, -0.74), 0.23)),
            (-1.4, -0.8, -1.2), (1.5, 0.8, 1.2), cream, c, step=0.026)
    J.ball("Drop", cream, c, 0.10, (1.03, -0.08, -1.18), stretch=(0.94, 0.94, 1.12))

    raspberry = J.vinyl("Raspberry vinyl", RASPBERRY, edge=(246, 120, 150))
    J.tube("Twist", [(-1.04, 0.25, 0.66), (-1.16, 0.08, 0.16), (-0.93, -0.10, -0.30), (-0.35, -0.14, -0.52), (0.36, -0.02, -0.28), (1.06, 0.12, 0.08)], [0.23, 0.24, 0.24, 0.245, 0.26, 0.30], raspberry, tray("twist"),
           rows=420, ring=96, bulge=lambda s, a: 1 + 0.13 * np.cos(3 * a), twist=2.2)

    J.tube("Ring", [(0.60 * cos(q), 0, 0.60 * sin(q)) for q in np.arange(8) * pi / 4], 0.27, J.rubber("Coral rubber", (250, 150, 138), edge=(255, 206, 190)), tray("ring"), rows=220, ring=64, closed=True)

    gold = J.glitter("Rose gold glitter", (222, 96, 112), flake=(255, 214, 190), edge=(250, 170, 160), fade_from=(-0.9, 0.5))
    J.ball("Glitter ball", gold, tray("glitter ball"))
    J.ball("Bubble", J.bubble("Bubble"), tray("bubble"))
    J.ball("Pearl", J.pearl("Cream pearl", CREAM), tray("pearl"))
    J.ball("Berry", J.vinyl("Berry", (206, 52, 104), edge=(255, 150, 176)), tray("berry"))
    J.cut_stone("Gem", J.gem("Rose stone", (240, 84, 128), film=0), tray("gem"))
    J.sparkle("Sparkle", J.glint(), tray("sparkle"))


# ---------------------------------------------------------------- the rose
def flower(c):
    """Three rings of blown-up petals round a coiled heart. Built along +Z, then turned to face the lens."""
    tone = lambda name, base, lip: J.fade(J.vinyl(name, lip, rough=0.18), base, lip, 0.30, 0.95)
    inner, middle, outer = tone("Rose, heart", (196, 52, 92), (232, 104, 130)), tone("Rose, middle", (206, 66, 100), (242, 138, 152)), tone("Rose, rim", (214, 84, 112), (250, 176, 176))
    made = []

    def petal(name, at, half, profile, thick, mat, twist=0.0):
        P = J.curve(np.array([(r, 0, h) for r, h in profile]), 200)

        def patch(u, v):
            t = np.clip(np.asarray(v, float) * 0.5 + 0.5, 0, 1)
            r, h = np.interp(t, np.linspace(0, 1, 200), P[:, 0]), np.interp(t, np.linspace(0, 1, 200), P[:, 2])
            a = radians(at) + radians(half) * np.asarray(u, float) * (0.70 + 0.42 * t) + twist * t
            lift = 0.05 * np.cos(np.asarray(u, float) * pi) * t                    # the lip dips a little at its corners
            return r * np.cos(a), r * np.sin(a), h + lift

        made.append(J.shell(name, patch, lambda u, v: thick * (0.72 + 0.28 * np.clip(v, -1, 1)), mat, c, rings=64, segments=104, plump=0.62))

    for i in range(5):
        petal(f"Outer petal {i + 1}", 20 + 72 * i, 47, [(0.16, -0.10), (0.72, -0.20), (1.16, 0.02), (1.42, 0.24), (1.66, 0.16)], 0.34, outer)
    for i in range(4):
        petal(f"Middle petal {i + 1}", 62 + 90 * i, 56, [(0.14, 0.0), (0.60, 0.02), (0.88, 0.34), (0.98, 0.66), (1.16, 0.74)], 0.29, middle)
    for i in range(3):
        petal(f"Inner petal {i + 1}", 15 + 120 * i, 74, [(0.08, 0.10), (0.38, 0.18), (0.54, 0.52), (0.56, 0.88), (0.68, 1.02)], 0.23, inner, twist=0.35)
    t = np.linspace(0, 1, 26)
    a, r = 2 * pi * 1.85 * t, 0.03 + 0.31 * t**0.8
    made.append(J.tube("Heart", np.c_[r * np.cos(a), r * np.sin(a), 1.02 - 0.20 * t**1.5], 0.115 + 0.035 * t, inner, c, rows=360, ring=40))
    made.append(J.ball("Heart, inside", inner, c, 0.46, (0, 0, 0.40), stretch=(1, 1, 1.05)))
    made.append(J.ball("Cup, inside", inner, c, 0.86, (0, 0, 0.10), stretch=(1, 1, 0.42)))      # no gaps to look through
    turn = __import__("mathutils").Matrix.Rotation(pi / 2, 4, "X")
    for o in made:
        o.data.transform(turn @ o.matrix_basis)
        o.matrix_basis.identity()
        o.data.update()


# ---------------------------------------------------------------- the powder puff
def puff(c):
    """A round plush puff, the kind that sits in a powder box, with a satin bow on top."""
    hair = J.plush("Puff plush", (255, 188, 186), tip=(255, 228, 222))
    core = J.ball("Puff", J.rubber("Puff, inside", (250, 200, 194)), c, 0.50, stretch=(1.0, 0.72, 0.92), rings=40, segments=64)
    J.fur("Puff hair", core, hair, c, count=120000, length=0.19, droop=0.08, curl=0.24, clump=0.25)
    satin = J.satin("Bow satin", (222, 92, 124), shine=(255, 206, 216))
    t = np.linspace(0, 2 * pi, 60, endpoint=False)
    drop = np.stack([0.34 - 0.34 * np.cos(t), 0.235 * np.sin(t) * (np.abs(np.sin(t / 2)) ** 0.7)], 1)      # a loop, narrow at the knot
    for way in (1, -1):
        loop = J.puff("Bow loop", drop * (way, 1), 0.25, satin, c, step=0.012)
        loop.location, loop.rotation_euler = (0.03 * way, -0.10, 0.70), (0.1, -0.30 * way, 0.25 * way)
        tail = J.tube("Bow tail", [(0, 0, 0), (0.12 * way, -0.16, -0.08), (0.24 * way, -0.33, -0.22), (0.34 * way, -0.42, -0.44)], [0.045, 0.075, 0.085, 0.095], satin, c, rows=120, ring=40, flat=0.32)
        tail.location = (0, -0.16, 0.68)
    J.ball("Bow knot", satin, c, 0.115, (0, -0.15, 0.70), stretch=(0.85, 0.8, 1.0), rings=32, segments=48)


# ---------------------------------------------------------------- the seat
def seat(c):
    """A satin cushion cut like a blossom with five soft lobes, piped in apricot, with a pearl in every notch."""
    q = np.linspace(0, 2 * pi, 200, endpoint=False)
    r = 1.78 * (1 + 0.055 * np.cos(5 * q + pi / 2))
    o = J.cushion("Cushion", np.stack([r * np.cos(q), 0.95 * r * np.sin(q)], 1), J.satin("Rose satin", (224, 92, 126), shine=(255, 206, 216)), c, pressure=1.6, stiff=30, dent=0.52, gather=0.05, foot=1.08,
                  cord=0.028, cord_mat=J.satin("Piping", (255, 196, 170), shine=(255, 236, 220)))
    seam = np.array(o["seam"]).reshape(-1, 3)
    pearl = J.pearl("Notch pearl", CREAM)
    angle = np.degrees(np.arctan2(seam[:, 1], seam[:, 0])) % 360
    for i in range(5):
        at = 18 + 72 * i
        k = int(np.argmin(np.abs((angle - at + 180) % 360 - 180)))
        J.ball(f"Notch pearl {i + 1}", pearl, c, 0.10, seam[k] + (0.05 * cos(radians(at)), 0.05 * sin(radians(at)), -0.02), rings=24, segments=36).parent = o


PIECES = [
    Piece("cushion", (0, 0, 0.0), kind="seat", wobble=0.02),
    Piece("lobe", (-1.46, 1.58, 0.94), 0.98, lag=2.5, wobble=0.09, sway=(3, 4, 3)),
    Piece("pour", (0.84, 1.44, 1.80), 0.92, (0, 2, 0), lag=2.0, wobble=0.05, sway=(3, 3, 4)),
    Piece("ring", (1.38, 0.98, 0.98), 0.74, (12, 0, 28), lag=1.5, wobble=0.07, sway=(5, 6, 8)),
    Piece("rose", (-1.90, -0.37, 1.34), 0.54, (-16, -10, 22), lag=1.0, wobble=0.05, sway=(6, 7, 6)),
    Piece("powder puff", (1.29, -1.13, 0.12), 0.74, (4, -14, -6), lag=1.2, wobble=0.05, sway=(5, 6, 6)),
    Piece("twist", (-1.92, -0.67, 0.02), 0.78, (10, 0, 12), lag=0.8, wobble=0.08),
    Piece("glitter ball", (-1.02, -1.18, 0.34), 0.31, (0, 20, 0), lag=0.5, wobble=0.03),
    Piece("bubble", (-0.30, 0.70, 2.10), 0.38, lag=2.2, bob=0.08, wobble=0.06),
    Piece("bubble", (0.14, 0.35, 2.48), 0.14, lag=1.2, bob=0.09, wobble=0.06),
    Piece("berry", (0.05, 0.25, 2.02), 0.12, lag=1.4, bob=0.07, wobble=0.03),
    Piece("pearl", (-2.62, 0.30, 0.62), 0.26, lag=1.4, bob=0.07, wobble=0.03),
    Piece("pearl", (-0.88, -0.50, 2.06), 0.13, lag=0.4, bob=0.08, wobble=0.03),
    Piece("pearl", (0.84, -1.46, -0.50), 0.13, lag=0.8, bob=0.06, wobble=0.03),
    Piece("berry", (-2.62, -0.60, 2.02), 0.10, lag=0.6, bob=0.08, wobble=0.03),
    Piece("gem", (0.34, -1.50, -0.34), 0.34, (8, 14, -12), lag=0.5, wobble=0.0, sway=(9, 9, 14)),
    Piece("sparkle", (-1.00, -1.40, 1.02), 0.24, kind="glint", shine=(-6, 13)),
    Piece("sparkle", (-2.62, -0.60, 1.86), 0.17, kind="glint", shine=(1, 20)),
    Piece("sparkle", (1.02, -1.35, 1.34), 0.20, kind="glint", shine=(-2, 16)),
    Piece("sparkle", (-0.40, -1.70, -0.62), 0.17, kind="glint", shine=(-4, 9)),
    Piece("sparkle", (1.90, 0.20, 2.10), 0.14, kind="glint", shine=(4,)),
]
