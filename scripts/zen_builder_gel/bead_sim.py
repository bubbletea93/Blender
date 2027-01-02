"""Shot 2's performance: jelly beads flood in and shove the jar.

A small soft-sphere simulation (numpy, a few seconds). Beads push each other, the paper
and the jar; the jar is a rigid body standing on its rim, so its tilt and slide come from
real contact. The result is sampled to keys, and Geometry Nodes flattens the contacts.
Lengths are scene units; time is performance frames at 30 fps.
"""

import numpy as np

JAR_R, JAR_H = 1.517, 1.764
DT = 1 / 30 / 60


def cylinder_contact(p, r):
    """Closest point of the closed jar (a cylinder in its own space) to sphere centres p."""
    rho = np.hypot(p[:, 0], p[:, 1])
    radial = np.stack([p[:, 0], p[:, 1]], 1) / np.maximum(rho, 1e-6)[:, None]
    q = np.empty_like(p)
    cr = np.minimum(rho, JAR_R)
    q[:, :2] = radial * cr[:, None]
    q[:, 2] = np.clip(p[:, 2], 0, JAR_H)
    inside = (rho < JAR_R) & (p[:, 2] > 0) & (p[:, 2] < JAR_H)
    if inside.any():
        side = JAR_R - rho < JAR_H - p[:, 2]
        a = inside & side
        q[a, :2] = radial[a] * JAR_R
        b = inside & ~side
        q[b, 2] = JAR_H
    d = p - q
    dist = np.linalg.norm(d, axis=1)
    sign = np.where(inside, -1.0, 1.0)
    n = d / np.maximum(dist, 1e-6)[:, None] * sign[:, None]
    return q, n, r - dist * sign


def rot(w):
    a = np.linalg.norm(w)
    if a < 1e-12:
        return np.eye(3)
    k = w / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def simulate(beads, flow, frames=130, jar_start=(0, 0, 0), jar_mass=9.0, gravity=26.0, grip=0.46):
    """beads = [(x, y, z, r)], flow(t_frame, positions) -> target velocity. Returns bead tracks and jar poses per frame."""
    p = np.array([b[:3] for b in beads], float)
    r = np.array([b[3] for b in beads], float)
    m = 0.75 * r**3 + 0.05
    v = flow(0.0, p).copy()
    n = len(r)
    c = np.array([jar_start[0], jar_start[1], JAR_H * 0.42])      # centre of mass
    com = np.array([0, 0, JAR_H * 0.42])
    R, vc, w = np.eye(3), np.zeros(3), np.zeros(3)
    inertia = np.array([jar_mass * (3 * JAR_R**2 + JAR_H**2) / 12] * 2 + [jar_mass * JAR_R**2 / 2])
    ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    rim = np.concatenate([np.stack([np.cos(ang) * 1.47, np.sin(ang) * 1.47, 0 * ang], 1)]) - com
    ri, rj = np.triu_indices(n, 1)
    k_bead, k_jar, k_floor = 170.0, 260.0, 5200.0
    P, J = [], []
    for f in range(frames + 1):
        P.append(p.copy())
        J.append((R.copy(), c - R @ com))
        for sub in range(60):
            t = f + sub / 60
            F = np.zeros_like(p)
            # steer towards the flow, light weight so the gel floats like syrup
            F += (m * 5.0)[:, None] * (flow(t, p) - v)
            F[:, 2] -= m * gravity * 0.10
            d = p[rj] - p[ri]
            L = np.linalg.norm(d, axis=1)
            o = r[ri] + r[rj] - L
            hit = o > 0
            if hit.any():
                i, j, nn = ri[hit], rj[hit], d[hit] / np.maximum(L[hit], 1e-6)[:, None]
                rel = ((v[j] - v[i]) * nn).sum(1)
                size = np.minimum(r[i], r[j])
                fm = k_bead * size * o[hit] * (1 + 1.6 * o[hit] / size) - 6.0 * size * rel
                np.add.at(F, j, nn * fm[:, None])
                np.add.at(F, i, -nn * fm[:, None])
            low = r - p[:, 2]
            on = low > 0
            F[on, 2] += k_bead * 1.3 * r[on] * low[on] * (1 + 1.6 * low[on] / r[on]) - 7 * r[on] * v[on, 2]
            # jar contacts
            local = (p - c) @ R + com
            q, nl, depth = cylinder_contact(local, r)
            Fj, Tj = np.array([0, 0, -jar_mass * gravity]), np.zeros(3)
            h = depth > 0
            if h.any():
                nw = nl[h] @ R.T
                arm = (q[h] - com) @ R.T
                vq = vc + np.cross(w, arm)
                rel = ((v[h] - vq) * nw).sum(1)
                fm = np.maximum(0, k_jar * r[h] * depth[h] * (1 + 1.6 * depth[h] / r[h]) - 7.0 * r[h] * rel)
                push = nw * fm[:, None]
                F[h] += push
                Fj -= push.sum(0)
                Tj -= np.cross(arm, push).sum(0)
            arm = rim @ R.T
            z = c[2] + arm[:, 2]
            g = z < 0
            if g.any():
                vq = vc + np.cross(w, arm[g])
                fn = np.maximum(0, -k_floor * z[g] - 90 * vq[:, 2]) / 6
                slip = vq.copy()
                slip[:, 2] = 0
                sp = np.linalg.norm(slip, axis=1)
                ff = -slip / np.maximum(sp, 0.12)[:, None] * (grip * fn)[:, None]
                ff[:, 2] = fn
                Fj += ff.sum(0)
                Tj += np.cross(arm[g], ff).sum(0)
            v += F / m[:, None] * DT
            p += v * DT
            vc += Fj / jar_mass * DT
            wl = R.T @ w
            wl += (R.T @ Tj - np.cross(wl, inertia * wl)) / inertia * DT
            wl *= 1 - 0.8 * DT
            w = R @ wl
            c += vc * DT
            R = rot(w * DT) @ R
        u, _, vt = np.linalg.svd(R)
        R = u @ vt
    return np.array(P), r, J


# (start x, y, z, radius, goal x, y, z, arrival frame). Goals inside the jar are what push it.
BEADS = [
    # the shove: three heavy beads from the left, one after another
    (-13.0, -0.2, 2.6, 1.34, -0.9, 0.10, 1.35, 0), (-16.5, 1.7, 1.6, 1.10, -1.3, 0.95, 1.10, 3), (-17.5, -1.2, 1.2, 0.86, -1.6, -0.75, 0.85, 7),
    # the wall of jelly behind
    (-15.0, 4.6, 6.0, 1.70, -4.2, 3.1, 2.1, 1), (-13.0, 6.0, 9.0, 1.45, -2.0, 3.4, 3.7, 4), (-4.0, 8.5, 12.0, 1.60, 0.9, 3.7, 2.2, 5),
    (3.0, 9.0, 12.5, 1.35, 3.3, 3.5, 3.4, 7), (9.5, 8.0, 10.0, 1.62, 5.4, 3.3, 1.9, 9), (-18.0, 3.4, 4.0, 1.42, -6.3, 2.2, 1.6, 6),
    (-15.5, 5.5, 10.0, 1.28, -5.2, 3.6, 4.4, 8), (-1.0, 9.5, 14.0, 1.22, -0.2, 4.0, 5.0, 9), (6.5, 10.0, 14.0, 1.15, 1.9, 4.2, 5.2, 11),
    (12.5, 7.5, 9.0, 1.20, 7.4, 3.2, 3.6, 12), (13.5, 6.0, 5.0, 1.05, 7.8, 2.4, 1.2, 13), (-20.0, 2.8, 7.5, 1.12, -7.8, 3.0, 3.7, 10),
    (11.0, 9.5, 14.0, 1.30, 5.2, 4.3, 4.9, 12), (-11.0, 8.0, 14.0, 1.25, -3.2, 4.4, 5.7, 11),
    # medium and small ones that find the gaps
    (-14.0, 0.6, 5.0, 0.74, -2.9, 1.1, 2.9, 5), (-19.0, 0.2, 1.0, 0.70, -3.7, 0.2, 0.7, 9), (-19.5, -0.8, 2.4, 0.58, -3.2, -1.0, 0.6, 12),
    (-6.0, 7.0, 11.0, 0.72, -1.2, 1.9, 2.9, 10), (7.0, 6.5, 9.5, 0.66, 2.3, 2.0, 1.9, 12), (10.0, 5.0, 6.5, 0.78, 3.6, 1.6, 0.8, 14),
    (-17.0, -2.0, 1.2, 0.42, -2.1, -1.85, 0.42, 11), (-20.0, -2.6, 1.0, 0.33, -3.1, -2.2, 0.33, 14), (-18.0, 1.0, 3.6, 0.50, -4.6, 0.6, 1.9, 13),
    (12.0, 3.6, 4.5, 0.46, 3.0, 0.5, 0.46, 18), (13.5, 3.0, 3.6, 0.60, 5.0, 0.9, 0.6, 19), (-16.0, 2.6, 6.8, 0.40, -1.9, 1.7, 2.35, 15),
    (-21.0, -1.6, 3.0, 0.27, -2.45, -1.45, 0.9, 17), (-12.0, 7.6, 12.5, 0.62, -3.9, 2.5, 4.5, 14), (8.0, 9.0, 12.0, 0.55, 4.2, 2.6, 5.0, 16),
]


def performance(jar_start=(0, 0, 0), jar_mass=7.5, frames=100, shove=1.3, grip=0.95, release=(44, 26), burst=60):
    """The directed shot: rush in, lean on the jar, let it rock back, then scatter as the lid pops."""
    goal = np.array([b[4:7] for b in BEADS], float)
    late = np.array([b[7] for b in BEADS], float)[:, None]
    start = np.array([b[:3] for b in BEADS], float)
    goal[:, 0] += jar_start[0]
    reach = np.linalg.norm(goal - start, axis=1)[:, None]
    push = np.ones_like(late)
    push[:3] = shove

    def flow(t, p):
        d = goal - p
        L = np.linalg.norm(d, axis=1)[:, None]
        go = np.clip((t - late) / 4, 0, 1)
        # rush in, then lean on the jar and relax
        lean = 1 - 0.80 * np.clip((t - release[0]) / release[1], 0, 1)
        speed = np.minimum(reach * 2.6, L * 5.2 * push) * go * lean
        u = d / np.maximum(L, 1e-6) * speed
        if t > burst:
            out = p - np.array([0, 0, 0.4])
            out[:, 2] = np.abs(out[:, 2]) * 0.35
            out /= np.linalg.norm(out, axis=1)[:, None]
            k = np.clip((t - burst) / 5, 0, 1)
            u = u * (1 - k) + out * 26.0 * k
        u += 0.16 * np.sin(t * 0.055 + np.arange(len(p))[:, None] * np.array([1.3, 2.1, 2.9]))
        return u

    return simulate([tuple(b[:4]) for b in BEADS], flow, frames=frames, jar_start=jar_start, jar_mass=jar_mass, grip=grip)
