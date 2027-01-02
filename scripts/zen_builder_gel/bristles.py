"""The builder-gel brush's hair: one outline shared by the hairs, the gel that clings to them and the bend.

Brush coordinates: the hair tip is the origin, the handle runs up +Z, X is the brush's broad side.
"""

from math import pi

import numpy as np

ROOT = 0.52              # where the hair disappears into the ferrule
RX, RY = 0.165, 0.070    # half-width and half-thickness of the bundle at the root


def outline(run):
    """Half-width and half-thickness of the hair bundle, run = distance up from the tip."""
    run = np.asarray(run, float)
    f = np.clip(1 - run / ROOT, 0, 1)
    round_ = np.clip((run - 0.002) / 0.21, 0, 1) ** 0.45      # a filbert: the corners are shorter than the middle
    return RX * (1 - 0.10 * f**2) * round_, RY * (1 - 0.60 * f**1.5) * np.clip(run / 0.03, 0.02, 1) ** 0.5


def hairs(count=620, rings=10, sides=5, seed=5):
    """Every hair as a thin tapering tube. Returns coordinates and faces."""
    rnd = np.random.default_rng(seed)
    a, r = rnd.uniform(0, 2 * pi, count), np.sqrt(rnd.uniform(0, 1, count))
    p, q = r * np.cos(a), r * np.sin(a)
    tip = 0.004 + 0.205 * np.abs(p) ** 2.2 + np.abs(rnd.normal(0, 0.008, count))
    clump = 0.010 * np.sin(p * 21 + 1.3) + rnd.normal(0, 0.0035, count)
    wave = rnd.uniform(0, 2 * pi, count)
    co, faces = [], []
    th = 2 * pi * np.arange(sides) / sides
    for i in range(count):
        z = np.linspace(ROOT + 0.05, tip[i], rings)
        f = np.clip(1 - z / ROOT, 0, 1)
        x = p[i] * RX * (1 - 0.10 * f**2) + clump[i] * f**1.3
        y = q[i] * RY * (1 - 0.60 * f**1.5) + 0.0025 * np.sin(6 * f + wave[i]) * f
        rad = 0.0058 * np.clip((z - tip[i]) / 0.10 + 0.22, 0.22, 1)
        base = len(co) * sides
        for k in range(rings):
            co.append(np.stack([x[k] + rad[k] * np.cos(th), y[k] + rad[k] * np.sin(th), np.full(sides, z[k])], 1))
            if k:
                o = base + k * sides
                faces += [(o - sides + j, o - sides + (j + 1) % sides, o + (j + 1) % sides, o + j) for j in range(sides)]
    return np.concatenate(co), faces


def uneven(th, seed=0.0):
    """-1..1 round the bundle: gel climbs further up some hairs than others."""
    return (0.50 * np.sin(2 * th + 1.1 + seed) + 0.45 * np.sin(5 * th + 2.3 * seed) + 0.42 * np.sin(11 * th + 0.7 + seed) + 0.30 * np.sin(19 * th + 2.1)) / 1.35


def film(top=0.27, thick=0.014, seg=112, rows=34, seed=0.6):
    """The gel left on a working brush: a wet skin that breaks up into streaks where it climbs the hair."""
    th = 2 * pi * np.arange(seg) / seg
    edge = top + 0.067 * uneven(th, seed) + 0.014 * np.sin(7 * th + seed)
    co, faces = [], []
    for i in range(rows):
        v = i / (rows - 1)
        run = -0.010 + (edge + 0.030) * v**1.25
        w, d = outline(np.maximum(run, 0.004))
        fade = np.clip((edge - run) / 0.11, 0, 1)
        skin = thick * np.sqrt(fade) * (1 + 0.25 * np.sin(3 * th + 1)) - 0.009 * (1 - fade) ** 2
        skin += 0.005 * np.clip(1.0 - run / 0.10, 0, 1)
        tip = np.sqrt(np.clip((run + 0.010) / 0.028, 0, 1))
        co.append(np.stack([np.cos(th) * (w + skin) * tip, np.sin(th) * (d + skin) * tip, run], 1))
        if i:
            o = i * seg
            faces += [(o - seg + j, o - seg + (j + 1) % seg, o + (j + 1) % seg, o + j) for j in range(seg)]
    return np.concatenate(co), [tuple(reversed(range(seg)))] + faces


def bend(co, angle=0.75, splay=0.14):
    """The same points with the hair pressed over towards +Y, as if laid down on a nail."""
    co = np.asarray(co, float).copy()
    f = np.clip(1 - co[:, 2] / ROOT, 0, 1.05)
    s = np.linspace(0, 1.05, 200)
    phi = angle * s**1.35
    dy, dz = np.concatenate([[0], np.cumsum(np.sin(phi[1:]) * np.diff(s))]) * ROOT, np.concatenate([[0], np.cumsum(np.cos(phi[1:]) * np.diff(s))]) * ROOT
    a, off, down = np.interp(f, s, phi), np.interp(f, s, dy), np.interp(f, s, dz)
    y = co[:, 1].copy()
    inside = co[:, 2] < ROOT
    co[:, 0] *= 1 + splay * f**2
    co[inside, 1] = (off + y * np.cos(a))[inside]
    co[inside, 2] = (ROOT - down + y * np.sin(a))[inside]
    return co


TIP_SHIFT = bend(np.zeros((1, 3)))[0]     # where the tip goes when fully pressed
