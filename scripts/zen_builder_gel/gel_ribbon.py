"""Shot 3's performance: a brush dips into the jar, lifts a ribbon that thins and snaps, and the gel levels.

One closed mesh with a fixed topology runs from the jar floor, across the gel surface, up a
fillet into the ribbon, and round the bristles. Reference: LIBRA Honey Rose (B1).
All times here are performance frames; SPEED_RAMP decides when they are seen.
"""

from math import exp, pi, sin

import numpy as np
from mathutils import Matrix, Vector

import bristles

REST = 1.235      # gel level in the jar
WALL = 1.279
SEG = 112
TOUCH = 5.0       # the bristles meet the gel
SNAP = 58.0       # the thread parts
PINCH = 0.60      # where along the ribbon it parts
DRIP = 82.0       # the drop lets go of the brush
BALL = 0.166      # its radius: the same amount of gel as the bead that lands in shot 4
HANG = 0.40       # how far below the brush it hangs when it lets go
PULL, SHOVE = 0.020, 0.030   # its fall: acceleration and first speed, in units and performance frames

TIP = [  # brush tip path
    (-8, (-2.9, 1.5, 5.6)), (-3, (-1.0, 0.62, 3.2)), (2, (0.10, 0.16, 1.62)), (6, (0.36, 0.03, 1.10)),
    (10, (0.42, -0.04, 1.00)), (15, (0.24, -0.08, 1.01)), (20, (0.06, -0.08, 1.14)), (26, (-0.05, -0.07, 1.50)),
    (34, (-0.15, -0.05, 2.02)), (43, (-0.25, -0.02, 2.52)), (52, (-0.33, 0.01, 2.93)), (58, (-0.40, 0.03, 3.16)),
    (63, (-0.62, 0.01, 3.36)), (69, (-1.25, -0.12, 3.47)), (76, (-2.02, -0.28, 3.47)),
    (82, (-2.36, -0.36, 3.44)), (88, (-2.46, -0.38, 3.50)), (98, (-2.62, -0.36, 3.72)),
]
LEAN = [(-8, 50), (2, 40), (10, 34), (20, 36), (34, 41), (52, 45), (72, 50), (98, 53)]  # handle angle from vertical


def curve(keys, s):
    """Smooth (monotone-ish Catmull-Rom) interpolation of scalar or vector keys."""
    t = [k[0] for k in keys]
    v = [np.atleast_1d(np.asarray(k[1], float)) for k in keys]
    if s <= t[0]:
        return v[0]
    if s >= t[-1]:
        return v[-1]
    i = max(j for j in range(len(t) - 1) if t[j] <= s)
    h = t[i + 1] - t[i]

    def slope(j):
        if j == 0:
            return (v[1] - v[0]) / (t[1] - t[0])
        if j == len(t) - 1:
            return (v[-1] - v[-2]) / (t[-1] - t[-2])
        a, b = (v[j] - v[j - 1]) / (t[j] - t[j - 1]), (v[j + 1] - v[j]) / (t[j + 1] - t[j])
        m = (a + b) / 2
        return np.where(a * b <= 0, 0, np.clip(m, -3 * np.minimum(abs(a), abs(b)), 3 * np.minimum(abs(a), abs(b))))

    u = (s - t[i]) / h
    a, b = slope(i), slope(i + 1)
    return (2 * u**3 - 3 * u**2 + 1) * v[i] + (u**3 - 2 * u**2 + u) * h * a + (3 * u**2 - 2 * u**3) * v[i + 1] + (u**3 - u**2) * h * b


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / max(1e-9, np.linalg.norm(v))


def brush_frame(s):
    """Tip position, handle direction, broad axis and thin axis of the brush."""
    tip = curve(TIP, s)
    lean = np.radians(curve(LEAN, s)[0])
    out = unit(np.array([-0.90, 0.44, 0.0]))
    axis = out * np.sin(lean) + np.array([0, 0, 1.0]) * np.cos(lean)
    wide = unit(np.array([0.93, 0.36, 0.0]))
    wide = unit(wide - axis * wide.dot(axis))
    return tip, axis, wide, np.cross(axis, wide)


def brush_matrix(s):
    tip, axis, wide, thin = brush_frame(s)
    m = Matrix((wide, thin, axis)).transposed().to_4x4()
    m.translation = Vector(tip)
    return m


def anchors(samples):
    """Where the ribbon meets the pool: it trails the brush, then stays put once the thread parts."""
    out, base, last = {}, None, None
    for s in np.arange(-8, max(samples) + 0.26, 0.25):
        tip, axis, _, _ = brush_frame(s)
        cross = tip + axis * (REST - tip[2]) / axis[2]
        if s > SNAP:
            goal, tau = base, 1.0
        else:
            free = smooth(0.05, 0.50, tip[2] - REST)
            goal = cross[:2] * (1 - free) + (tip[:2] * 0.55 + (base if base is not None else cross[:2]) * 0.45) * free
            tau = 0.8 + 14.2 * free
        base = goal.copy() if base is None else base + (goal - base) * (1 - exp(-0.25 / tau))
        out[round(float(s), 2)] = base.copy()
    # before the brush arrives the root waits, flat, where it is going to land
    return {s: (out[TOUCH] if s < TOUCH else xy) for s, xy in out.items()}


def rings_closed():
    """Jar floor and wall below the surface, so the gel is a solid body light can travel through."""
    return [(0.02, 0.19), (0.7, 0.19), (1.18, 0.19), (1.255, 0.225), (1.281, 0.30), (1.283, 0.7), (1.283, 1.05), (1.283, REST + 0.034), (WALL, REST + 0.040)]


def body(x):
    """Half-width and half-thickness of the gel round the bristles, x from 0 (bottom) to 1 (top)."""
    x = np.clip(np.asarray(x, float), 0, 1)
    bulge = np.maximum(0, np.sin(pi * np.minimum(1, x / 0.72))) ** 0.9
    taper = smooth(0.72, 1.0, x)
    return np.where(x < 0.72, 0.205 + 0.050 * bulge, 0.205 - 0.055 * taper), np.where(x < 0.72, 0.120 + 0.045 * bulge, 0.120 - 0.062 * taper)


N_POOL, N_FIL, N_LOW, N_UP, N_BLOB = 40, 30, 26, 44, 36


def fallen(age):
    """How far the drop has fallen, age = performance frames since it let go."""
    return SHOVE * age + 0.5 * PULL * age * age


def _hang(axis, l):
    """Offsets along what hangs from the brush: it leaves in line with the hair, then turns straight down."""
    fine = np.linspace(0, max(0.8, float(np.max(l))), 400)
    w = np.exp(-((fine / 0.16) ** 2))[:, None]
    d = -(axis * w + np.array([0, 0, 1.0]) * (1 - w))
    d /= np.linalg.norm(d, axis=1)[:, None]
    at = np.concatenate([np.zeros((1, 3)), np.cumsum(0.5 * (d[1:] + d[:-1]) * (fine[1] - fine[0]), axis=0)])
    pick = lambda v: np.stack([np.interp(l, fine, v[:, c]) for c in range(3)], -1)
    return pick(at), pick(d)


def drop_centre(s):
    """Middle of the drop on or below the brush, for the camera."""
    hold = min(s, DRIP)
    tip, axis, _, _ = brush_frame(hold)
    a = float(smooth(SNAP + 3, DRIP, hold))
    return tip - axis * 0.11 + _hang(axis, 0.10 + (HANG - 0.10) * a**1.6)[0] + _lag(hold) - np.array([0, 0, fallen(max(0.0, s - DRIP))])


def _lag(s):
    """A hanging drop trails behind the moving brush."""
    v = np.array(curve(TIP, s + 0.5)) - np.array(curve(TIP, s - 2.5))
    return -0.16 * v * np.array([1, 1, 0]) * float(smooth(SNAP + 2, SNAP + 9, s))


def pendant(s, collar):
    """The gel hanging from the brush after the snap: it gathers into a drop, necks and falls.

    collar is the section where it joins the coat. Returns N_UP sections, from the lowest point up.
    """
    th = 2 * pi * np.arange(SEG) / SEG
    # the round sections share the collar's own start angle and direction, so nothing twists
    tip, axis, wide, _ = brush_frame(s)
    e_w = unit(np.array([wide[0], wide[1], 0]))
    e_d = np.cross(np.array([0, 0, 1.0]), e_w)
    circle = np.outer(np.cos(th), e_w) + np.outer(np.sin(th), e_d)
    top = collar.mean(0)
    off = collar - top
    r0 = float(np.linalg.norm(off, axis=1).mean())
    a = float(smooth(SNAP + 3, DRIP, min(s, DRIP)))
    loose = s > DRIP
    away = max(0.0, s - DRIP)

    def stack(length, radius, bend, count, reach):
        """Sections evenly spaced along the skin of a body that hangs `length` below the collar."""
        l = np.linspace(0, length, 700)
        r = radius(l)
        run = np.concatenate([[0], np.cumsum(np.hypot(np.diff(l), np.diff(r)))])
        at = np.interp(np.linspace(run[-1], 0, count + 1)[:-1], run, l)
        rows = []
        for x in at:
            q, near = float(radius(np.array([x]))[0]), exp(-((x / 0.14) ** 2))
            along, way = _hang(axis, x)
            c = top + bend * min(1.0, x / max(reach, 1e-6)) ** 1.5 + along
            # sections stay square to the way the gel hangs, so they never cross
            e1 = unit(e_w - way * e_w.dot(way))
            e2 = np.cross(-way, e1)
            ring = np.outer(np.cos(th), e1) + np.outer(np.sin(th), e2)
            rows.append(c + off * near * (q / r0) + ring * q * (1 - near))
        return rows

    if not loose:
        ball = 0.105 + (BALL - 0.105) * a**0.8
        mid = 0.10 + (HANG - 0.10) * a**1.6
        neck = 0.115 * (1 - a) ** 0.9 + 0.0025
        lag = _lag(s)

        def radius(l):
            stem = neck + (r0 - neck) * np.exp(-((np.minimum(l, mid) / (0.10 + 0.05 * (1 - a))) ** 1.4))
            under = np.sqrt(np.maximum(0, 1 - (np.maximum(0, l - mid) / ball) ** 2))      # closes as one round tip
            orb = np.sqrt(np.maximum(0, ball**2 - np.minimum(0, l - mid) ** 2))
            return (stem**4 + orb**4) ** 0.25 * under

        rows = stack(mid + ball, radius, lag, N_UP - 4, mid)
        return [np.repeat(rows[0].mean(0)[None], SEG, 0)] * 4 + rows
    # free: a ball that quivers as it falls, and a stub that draws back into the brush
    hold = brush_frame(DRIP)
    c = drop_centre(s)
    n_ball = 21
    st = 1 + 0.13 * np.cos(2 * pi * away / 7.5) * exp(-away / 6)
    rows = []
    for k in range(n_ball):
        phi = pi * k / (n_ball - 1)
        rows.append(c + circle * BALL / st**0.5 * sin(phi) - np.array([0, 0, 1.0]) * BALL * st * np.cos(phi))
    left = 0.055 + (HANG - BALL - 0.055) * exp(-away / 2.0)

    def stub(l):
        body = 0.0025 + (r0 - 0.0025) * np.exp(-((l / 0.10) ** 1.4))
        return body * np.sqrt(np.maximum(0, 1 - (l / left) ** 6))

    # points repeated at each end keep the smoothing from drawing a visible thread between the parts
    tail = stack(left, stub, _lag(s), N_UP - n_ball - 9, HANG)
    still = lambda r: [np.repeat(r.mean(0)[None], SEG, 0)] * 3
    return still(rows[0]) + rows + still(rows[-1]) + still(tail[0]) + tail


def surface(s, base_xy):
    tip, axis, wide, thin = brush_frame(s)
    up = np.array([0, 0, 1.0])
    e_w = unit(np.array([wide[0], wide[1], 0]))
    e_d = np.cross(up, e_w)
    th = 2 * pi * np.arange(SEG) / SEG
    ct, st = np.cos(th), np.sin(th)
    sq = lambda c, p: np.sign(c) * np.abs(c) ** p
    rows = []
    for r, zz in rings_closed():
        rows.append(np.outer(ct, e_w) * r + np.outer(st, e_d) * r + up * zz)

    dry = s < TOUCH                          # nothing hangs from the brush yet
    parted = s > SNAP or dry
    age = max(0.0, s - SNAP) if not dry else 99.0
    junction = tip - axis * 0.11             # lowest point of the gel hanging off the bristles
    H = max(0.02, junction[2] - REST)
    # 1 while the bristles are dipped (the pool hugs them), 0 once a ribbon hangs free
    dipped = 0.0 if parted else float(1 - smooth(0.04, 0.22, junction[2] - REST))
    load = 0.0 if dry else float(smooth(TOUCH, TOUCH + 3, s))
    ew_b = unit(e_w - axis * e_w.dot(axis))
    ed_b = np.cross(axis, ew_b)

    def coat(run):
        """Gel round the bristles, run = distance up the handle from the tip."""
        w, d = body((run + 0.11) / 0.58)
        # near the ferrule the gel breaks up: it climbs some hairs and leaves others showing
        hair_w, hair_d = bristles.outline(np.maximum(run, 0.004))
        # During entry the gel wets a little farther up the bundle. Without
        # this the exposed hair ends form dark dots inside the meniscus.
        edge = 0.358 + 0.066 * bristles.uneven(th) + 0.092 * dipped
        bare = smooth(edge - 0.115, edge + 0.020, run)
        w = np.maximum(w, hair_w + 0.026 * dipped)
        d = np.maximum(d, hair_d + 0.024 * dipped)
        w, d = w * (1 - bare) + (hair_w - 0.014) * bare, d * (1 - bare) + (hair_d - 0.014) * bare
        return w * load + 0.02 * (1 - load), d * load + 0.02 * (1 - load)

    def level_slice(h):
        """Level cut through that coat, h above the rest surface (continued along the handle if the brush is higher)."""
        run = (REST + h - tip[2]) / axis[2]
        w, d = coat(run)
        off = np.outer(sq(ct, 0.92) * w, ew_b) + np.outer(st * d, ed_b)
        return tip + np.outer(run - off[:, 2] / axis[2], axis) + off

    hem_w, hem_d, lip = 0.17, 0.15, 0.050 * float(smooth(TOUCH, TOUCH + 2.5, s))

    def draped(j):
        """While dipped: section j of the coat, from the level cut at the surface up to the ferrule.

        Every section lies on the visible gel, so nothing hides inside it to cast grey shapes.
        """
        v = j / (N_LOW + N_UP + N_BLOB)
        run0 = (REST + lip - tip[2]) / axis[2]
        w, d = coat(run0)
        off = np.outer(sq(ct, 0.92) * w, ew_b) + np.outer(st * d, ed_b)
        run = (run0 - off[:, 2] / axis[2]) * (1 - v) + 0.47 * v
        w, d = coat(run)
        if j == N_LOW + N_UP + N_BLOB:
            w = d = np.full(SEG, 0.004)       # closed off inside the bristles
        return tip + np.outer(run, axis) + np.outer(sq(ct, 0.92) * w, ew_b) + np.outer(st * d, ed_b)
    stretch = smooth(16, SNAP, s)
    # neck gets thinner as the ribbon is drawn out
    neck_w = 0.255 * (1 - stretch) ** 1.25 + 0.030 * (1 - smooth(SNAP - 7, SNAP, s)) + 0.0015
    neck_d = 0.125 * (1 - stretch) ** 1.35 + 0.017 * (1 - smooth(SNAP - 7, SNAP, s)) + 0.0012
    if H < 0.3:
        neck_w = max(neck_w, 0.235 + 0.03 * smooth(0.02, 0.2, H) - 0.05 * H)
        neck_d = max(neck_d, 0.105 + 0.04 * smooth(0.02, 0.2, H))
    web = 0.62 * smooth(22, 40, s) * (1 - smooth(50, SNAP, s))  # thin centre, thick edges

    # --- lower half: pool, fillet, cone
    contact = smooth(TOUCH, TOUCH + 2.5, s)
    if parted:
        cone = 0.0 if dry else H_AT_SNAP() * PINCH * exp(-age / 6.5)
        cone = cone if cone > 0.004 else 0.0
        top_h, bw, bd = cone, 0.0015, 0.0012
    else:
        top_h, bw, bd = H * PINCH, neck_w, neck_d
    live = contact if not parted else 1.0
    grow = smooth(0.05, 1.5, H if not parted else H_AT_SNAP())
    ar_w = (0.12 + 0.62 * grow) * (1 + 0.35 * (1 - exp(-age / 9)))
    ar_d = (0.11 + 0.56 * grow) * (1 + 0.35 * (1 - exp(-age / 9)))
    az = min(0.92 * top_h, 0.16 + 0.52 * top_h) if top_h > 0 else 0.0
    if not parted and H <= 0.05:
        az = 0.035 * contact
        top_h = max(top_h, az)
    foot_w, foot_d = bw + ar_w, bd + ar_d
    settle = exp(-age / 10)
    broad = -0.050 * smooth(TOUCH, 9, s) * (1 - smooth(20, 32, s)) + 0.050 * smooth(24, 44, s) * settle
    sag = -0.016 * smooth(26, 50, s) * settle
    c0 = np.array([base_xy[0], base_xy[1], 0.0])

    def pool_height(xy):
        d2 = ((xy[:, 0] - base_xy[0]) ** 2 + (xy[:, 1] - base_xy[1]) ** 2)
        r = np.hypot(xy[:, 0], xy[:, 1])
        return REST + 0.040 * np.exp(-np.maximum(0, WALL - r) / 0.034) + broad * np.exp(-d2 / 0.38) + sag * np.exp(-((r - 0.95) ** 2) / 0.10) * (1 - np.exp(-d2 / 0.5))

    circle = (np.outer(ct, e_w) + np.outer(st, e_d)) * WALL
    foot = c0 + np.outer(ct, e_w) * foot_w + np.outer(st, e_d) * foot_d
    if dipped:
        hem = level_slice(0.0) + np.outer(ct, e_w) * hem_w + np.outer(st, e_d) * hem_d
        free_foot, foot = foot.copy(), foot * (1 - dipped) + hem * dipped
    else:
        free_foot = foot
    # keep the footprint inside the jar
    fr = np.hypot(foot[:, 0], foot[:, 1])
    k = np.minimum(1, (WALL - 0.10) / np.maximum(fr, 1e-6))
    foot[:, :2] *= k[:, None]
    for j in range(1, N_POOL + 1):
        u = (j / N_POOL)
        lam = 1 - (1 - u) ** 1.0
        if j <= 9:
            lam = 0.012 * j / (1 + 0.0)      # tight rings follow the meniscus at the wall
        else:
            lam = 0.108 + 0.892 * smooth_lin((j - 9) / (N_POOL - 9))
        p = circle * (1 - lam) + foot * lam
        p[:, 2] = pool_height(p)
        rows.append(p)

    # path of the ribbon from the pool to the brush
    p0 = np.array([base_xy[0], base_xy[1], REST + broad])
    if parted:
        lean = np.array([-0.10, 0.03, 0]) * (1 - exp(-age / 5))
        p3 = p0 + up * top_h / PINCH + lean / PINCH * (top_h > 0)
        t0, t3 = up * top_h * 0.5, -up * top_h * 0.5
        frozen = None
    else:
        p3 = junction
        t0 = up * H * 0.55
        turn = 0.45 * float(smooth(0.05, 0.35, H))   # a short neck stays level, a long one leans with the brush
        t3 = -unit(axis * turn + up * (1 - turn)) * H * 0.42

    def path(q):
        a, b, c, d = p0, p0 + t0, p3 + t3, p3
        return (1 - q) ** 3 * a + 3 * (1 - q) ** 2 * q * b + 3 * (1 - q) * q * q * c + q**3 * d

    def tangent(q):
        a, b, c, d = p0, p0 + t0, p3 + t3, p3
        return unit(3 * (1 - q) ** 2 * (b - a) + 6 * (1 - q) * q * (c - b) + 3 * q * q * (d - c) + up * 1e-6)

    qs = np.linspace(0, 1, 200)
    zs = np.array([path(q)[2] for q in qs]) - p0[2]

    def at_height(h):
        if zs[-1] <= 0.03:
            return 0.0
        return float(np.interp(h, np.maximum.accumulate(zs), qs))

    def web_at(q):
        """Thin centre and thick edges, fading in and out along the ribbon so no section shows."""
        return 0.0 if parted else web * smooth(0.06, 0.60, q) * (1 - smooth(0.66, 1.0, q))

    def plate(beta):
        return (1 - beta) + beta * np.minimum(1, (np.abs(ct) / 0.80) ** 2.4)

    # once parted, the needle slumps into a soft mound that sinks away
    slump = smooth(1.0, 6.5, age) if parted and not dry else 0.0
    rho, sig = 0.06 + 0.40 * smooth(2, 14, age), 0.20 + 0.16 * smooth(2, 14, age)

    def mound(j):
        rn = 1 - min(1.0, j / (N_FIL + N_LOW - 5))
        ring = c0 + np.outer(ct * foot_w * rn, e_w) + np.outer(st * foot_d * rn, e_d)
        k = min(1.0, (WALL - 0.10) / max(1e-6, np.hypot(ring[:, 0], ring[:, 1]).max()))
        ring[:, :2] *= k
        edge = np.exp(-np.sqrt(1 + rho**2) / sig)
        ring[:, 2] = pool_height(ring) + top_h * (np.exp(-np.sqrt(rn**2 + rho**2) / sig) - edge) / (np.exp(-rho / sig) - edge)
        return ring

    def width_at(q):
        """Ribbon half-width and half-thickness: narrowest at the pinch, opening to both ends."""
        a = max(0.0, (q - PINCH) / (1 - PINCH))
        b = max(0.0, (PINCH - q) / PINCH)
        top_w, top_d = 0.205, 0.120
        w = neck_w + (top_w - neck_w) * a**2.3 + 0.55 * neck_w * b**1.5
        d = neck_d + (top_d - neck_d) * a**2.3 + 0.75 * neck_d * b**1.5
        return max(w, neck_w), max(d, neck_d)

    if not parted:
        bw, bd = width_at(at_height(az) if top_h > 0.05 else 0.0)
    for j in range(1, N_FIL + 1):
        f = j / N_FIL * pi / 2
        h = az * (1 - np.cos(f)) ** 1.45
        q = at_height(h) if top_h > 0.05 else 0.0
        c = path(q) if top_h > 0.05 else p0
        w = bw + (foot_w - bw) * (1 - np.sin(f)) ** 1.05
        d = bd + (foot_d - bd) * (1 - np.sin(f)) ** 1.05
        # sections square up to the ribbon as it leans, so none of them cross higher up
        tan = tangent(q) if top_h > 0.05 and not parted else up
        ew = unit(e_w - tan * e_w.dot(tan))
        box = 1 - 0.08 * float(smooth(0.2, 1, h / max(az, 1e-6))) if not parted else 1.0
        ring = np.outer(sq(ct, box) * w, ew) + np.outer(st * d * plate(web_at(q)), np.cross(tan, ew))
        tilt = ring[:, 2] * smooth(0.35, 0.9, h / max(az, 1e-6))
        ring[:, 0] += c[0] * 1.0
        ring[:, 1] += c[1] * 1.0
        # outermost fillet rings must meet the clamped footprint
        blend = max(0.0, 1 - j / 7)
        ring[:, :2] = ring[:, :2] * (1 - blend) + (free_foot[:, :2] + (ring[:, :2] - (c0[:2] + np.outer(ct * foot_w, e_w)[:, :2] + np.outer(st * foot_d, e_d)[:, :2]))) * blend
        ring[:, 2] = pool_height(ring) * (1 - j / N_FIL) + p0[2] * (j / N_FIL) + h * (live if not parted else 1) + tilt
        if dipped:
            hs, out = lip * (1 - np.cos(f)) ** 1.45, (1 - np.sin(f)) ** 1.05
            hug = level_slice(hs) + np.outer(ct, e_w) * hem_w * out + np.outer(st, e_d) * hem_d * out
            hug[:, 2] = pool_height(hug) + hs
            ring = ring * (1 - dipped) + hug * dipped
        if slump:
            ring = ring * (1 - slump) + mound(j) * slump
        rows.append(ring)

    def ribbon_ring(center, tan, w, d, beta, box=0.92):
        ew = unit(e_w - tan * e_w.dot(tan))
        ed = np.cross(tan, ew)
        prof = d * plate(beta)
        return center + np.outer(sq(ct, box) * w, ew) + np.outer(st * prof, ed)

    q_fil = at_height(az) if top_h > 0.05 else 0.0
    q_pin = PINCH
    if parted:
        for j in range(1, N_LOW + 1):
            u = min(1.0, j / (N_LOW - 5))
            h = az + (top_h - az) * u
            rr = bw * (1 - u)
            ring = ribbon_ring(path(min(1, h / max(top_h, 1e-6)) * PINCH) if top_h > 0 else p0, up, rr, rr, 0)
            rows.append(ring * (1 - slump) + mound(N_FIL + j) * slump if slump else ring)
    else:
        for j in range(1, N_LOW + 1):
            q = q_fil + (q_pin - q_fil) * j / N_LOW
            ring = ribbon_ring(path(q), tangent(q) if H > 0.05 else up, *width_at(q), web_at(q))
            rows.append(ring * (1 - dipped) + draped(j) * dipped if dipped else ring)

    # --- upper half: what hangs from the brush
    tail_full = None
    if dry:
        for j in range(1, N_UP + 1):
            rows.append(ribbon_ring(p0, up, 0, 0, 0))
    elif parted:
        start = junction - unit(axis * 0.35 + up * 0.65) * (0.16 + H_AT_SNAP() * (1 - PINCH) * exp(-age / 3.2))
        for j in range(1, N_UP + 1):
            u = max(0.0, (j - 5) / (N_UP - 5))
            c = start * (1 - u) + junction * u + (up * 0 if u in (0, 1) else -up * 0.03 * sin(pi * u))
            tan = unit(junction - start)
            drop = 0.050 * np.sqrt(max(0, 1 - (1 - min(1, u / 0.18)) ** 2))
            w = max(drop, 0.205 * u**2.0)
            d = max(drop, 0.120 * u**2.0)
            rows.append(ribbon_ring(c, tan, w if j > 5 else 0, d if j > 5 else 0, 0))
    else:
        for j in range(1, N_UP + 1):
            u = j / N_UP
            q = q_pin + (1 - q_pin) * u
            w, d = width_at(q)
            ring = ribbon_ring(path(q), tangent(q) if H > 0.05 else up, w, d, web_at(q))
            rows.append(ring * (1 - dipped) + draped(N_LOW + j) * dipped if dipped else ring)

    # --- round the bristles
    t_end = axis if parted else (tangent(1.0) if H > 0.05 else up)
    for j in range(1, N_BLOB + 1):
        u = j / N_BLOB
        run = 0.11 * min(1, u / 0.22) + max(0.0, u - 0.22) / 0.78 * 0.47 - 0.11   # along the axis from the junction
        if u < 0.22:
            run = -0.11 * (1 - u / 0.22)
        c = tip + axis * run
        if dry:                               # parked flush with the surface until the brush touches
            rows.append(ribbon_ring(p0, up, 0, 0, 0))
            continue
        w, d = coat(run)
        # the heavy side hangs down
        c = c - unit(up - axis * up.dot(axis)) * 0.034 * load * sin(pi * min(1.0, (run + 0.11) / 0.46))
        if j == N_BLOB:
            w = d = 0.004                     # closed off inside the bristles
        tan = unit(t_end * (1 - smooth(0, 0.6, u)) + axis * smooth(0, 0.6, u))
        ring = ribbon_ring(c, tan, w, d, 0)
        rows.append(ring * (1 - dipped) + draped(N_LOW + N_UP + j) * dipped if dipped else ring)
    grid = np.stack(rows)
    # While the neck is short its sections crowd together and leave little steps. Space them evenly
    # along the surface, then relax, so foot, neck and coat read as one skin.
    even = 0.0 if parted else float(smooth(TOUCH, TOUCH + 1, s) * (1 - smooth(32, 42, s)))
    if even:
        i0, i1 = len(rings_closed()) + N_POOL + 8, len(grid) - 4
        old = grid[i0:i1 + 1]
        run = np.concatenate([np.zeros((1, SEG)), np.cumsum(np.linalg.norm(np.diff(old, axis=0), axis=2), axis=0)])
        new, at = np.empty_like(old), np.linspace(0, 1, len(old))
        for k in range(SEG):
            for c in range(3):
                new[:, k, c] = np.interp(at * run[-1, k], run[:, k], old[:, k, c])
        for _ in range(70):
            new[1:-1] = 0.25 * new[:-2] + 0.5 * new[1:-1] + 0.25 * new[2:]
        grid[i0:i1 + 1] = old * (1 - even) + new * even
    # relax along the flow so neighbouring sections blend without a crease
    a = len(rings_closed()) + 14
    joins = [a + N_POOL - 14 + N_FIL + N_LOW] if parted else []
    for _ in range(10):
        soft = grid.copy()
        soft[a:-3] = 0.25 * grid[a - 1:-4] + 0.5 * grid[a:-3] + 0.25 * grid[a + 1:-2]
        for q in joins:                       # do not drag the two parted ends together
            soft[q - 6:q + 6] = grid[q - 6:q + 6]
        grid = soft
    if parted and not dry:
        up0 = len(rings_closed()) + N_POOL + N_FIL + N_LOW
        k = float(smooth(1.0, 6.0, age))
        grid[up0:up0 + N_UP] = grid[up0:up0 + N_UP] * (1 - k) + np.stack(pendant(s, grid[up0 + N_UP])) * k
        # one skin from the coat into what hangs below it
        early = 1 - float(smooth(SNAP + 9, DRIP - 5, s))      # later the neck must be free to thin and part
        for i0, count in ((up0 + 12, int(40 * k * early)), (up0 + N_UP - 7, int(40 * k * (1 - early)))):
            i1 = up0 + N_UP + 14
            for _ in range(count):
                grid[i0:i1] = 0.25 * grid[i0 - 1:i1 - 1] + 0.5 * grid[i0:i1] + 0.25 * grid[i0 + 1:i1 + 1]
    return grid.reshape(-1, 3)


def smooth_lin(u):
    return 0.75 * u + 0.25 * u * u * (3 - 2 * u)


_h = None


def H_AT_SNAP():
    global _h
    if _h is None:
        tip, axis, _, _ = brush_frame(SNAP)
        _h = float((tip - axis * 0.11)[2] - REST)
    return _h


def faces():
    rows = len(rings_closed()) + N_POOL + N_FIL + N_LOW + N_UP + N_BLOB
    out = [tuple(reversed(range(SEG)))]
    for i in range(1, rows):
        a, b = (i - 1) * SEG, i * SEG
        for k in range(SEG):
            j = (k + 1) % SEG
            out.append((a + k, a + j, b + j, b + k))
    out.append(tuple((rows - 1) * SEG + k for k in range(SEG)))
    return out


def firm():
    """Per-vertex 0..1: the part that gathers into the drop, fading out up the brush."""
    ring = np.arange(len(rings_closed()) + N_POOL + N_FIL + N_LOW + N_UP + N_BLOB) - len(rings_closed()) - N_POOL - N_FIL - N_LOW
    return np.repeat((ring >= 0) * (1 - smooth(N_UP + 6, N_UP + N_BLOB, ring)), SEG)


def soften():
    """Per-vertex 0..1: the sides and back of the ribbon's foot, where the curve would mirror the far pool as dark slits."""
    ring = np.arange(len(rings_closed()) + N_POOL + N_FIL + N_LOW + N_UP + N_BLOB) - len(rings_closed()) - N_POOL
    near = smooth(-14, -6, ring) * (1 - smooth(13, 22, ring))
    a = 2 * pi * np.arange(SEG) / SEG
    side = np.maximum(smooth(0.35, 0.75, np.abs(np.cos(a))), smooth(-0.25, 0.25, np.sin(a)))   # both sides and the back
    return np.outer(near, side).ravel()


def sample_times():
    # two resting keys before contact: shape keys blend one key ahead
    dense = [-6, 4.9, 4.95, 5.0] + list(np.arange(5.5, 9, 0.5)) + list(np.arange(9, 20, 1.0)) + list(np.arange(20, 30, 0.75)) + list(np.arange(30, 56, 2.0)) + [56, 57, 57.6, 58.0, 58.05, 58.5, 59, 60, 61, 62, 63.5, 65, 66.5, 68, 69.5, 71, 72.5, 74, 75.5, 77, 78, 79, 80, 81, 81.5, 82.0, 82.05, 82.5, 83, 83.5, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 96, 98]
    return [float(s) for s in dense]


def bake():
    ts = sample_times()
    a = anchors(ts)
    keys = sorted(a)
    out = []
    for s in ts:
        near = min(keys, key=lambda q: abs(q - s))
        out.append((s, surface(s, a[near])))
    return out
