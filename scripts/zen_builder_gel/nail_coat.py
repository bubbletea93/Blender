"""Shot 4's performance: a brush spreads a bead of builder gel over a bare nail, then the gel levels itself.

A small thin-film simulation runs on the nail's own surface. The brush drags gel along and presses
it aside, the gel flows and rounds its own edges, and it settles into the library's finished nail
exactly. Reference: a real builder-gel application (Cactus For You, listed in references/).

Times are performance frames; SPEED_RAMP decides when they are seen. Nail coordinates: x runs
across, y from the cuticle line towards the tip, both in scene units.
"""

from math import cos, exp, pi, radians, sin

import numpy as np
from mathutils import Matrix, Vector

import bristles
from gel_ribbon import curve, smooth

U, V = 48, 28
ROW = V + 1
OFF = (U + 1) * ROW

# (time, x, y, height of the bristle tip above the nail): towards the cuticle, side to side, then one long stroke
TIP = [
    (-22, (2.4, 4.6, 3.6)), (-13, (1.5, 3.3, 2.3)),
    (-6, (0.55, 1.95, 1.05)), (0, (0.34, 1.35, 0.52)), (5, (0.14, 0.86, 0.17)), (8, (0.05, 0.66, 0.050)), (11, (0.02, 0.50, 0.034)),
    (16, (-0.02, 0.27, 0.030)), (20, (-0.07, 0.17, 0.030)), (24, (0.04, 0.20, 0.030)), (28, (0.08, 0.30, 0.030)),
    (33, (-0.04, 0.42, 0.032)), (40, (0.00, 0.62, 0.034)), (47, (0.01, 0.84, 0.038)), (49, (0.01, 0.905, 0.058)),
    (52, (0.025, 1.00, 0.15)), (55, (0.045, 1.065, 0.25)), (60, (0.10, 1.15, 0.405)), (66, (0.30, 1.42, 0.85)), (74, (0.85, 2.30, 1.90)), (84, (2.0, 4.2, 4.0)),
]
TILT = [(-22, 55), (-6, 48), (5, 38), (11, 27), (20, 24), (33, 27), (47, 31), (55, 40), (66, 50), (84, 55)]     # handle above the nail, degrees
TURN = [(-6, 26), (8, 18), (20, 10), (28, 16), (40, 12), (55, 16), (84, 26)]                         # handle swung to the side
PRESS = [(-6, 0), (6, 0), (11, 0.7), (20, 1.0), (47, 0.9), (52, 0.3), (55, 0), (84, 0)]              # how far the bristles bend
TOUCH, LEAVE, SNAP = 8.0, 49.0, 62.0
FALLING = 6.0        # shot 3 shows this much of the fall before the cut
LAND = -20.0         # the drop meets the nail
BEAD = (0.0, 0.47)   # where
BALL, CAP = 0.166, 0.165
SPREAD = (4 * BALL**3 * 1.62 / (3 * CAP)) ** 0.5  # flatten the bead without losing volume
SAMPLES = [0, 2, 4, 6] + list(range(7, 62)) + [63, 65, 68, 71, 75, 80, 86, 93, 100]


class NailCoat:
    def __init__(self, mesh, rays=144, rings=44):
        co = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(float)
        assert len(co) == 2 * OFF, "nail layout changed: update U and V"
        top, low = co[:OFF].reshape(U + 1, ROW, 3), co[OFF:].reshape(U + 1, ROW, 3)
        n = top[U // 2, V // 2] - low[U // 2, V // 2]
        self.n = n / np.linalg.norm(n)
        s = np.sin((np.arange(ROW) / V - 0.5) * pi)
        edge = np.sqrt(np.maximum(0, 1 - s * s))
        self.plate = low + self.n * (0.028 * edge + 0.012)[None, :, None]  # the bare nail's surface
        self.body = np.maximum(0, (top - self.plate) @ self.n)           # gel standing on it when finished
        w = np.linalg.norm(top[:, V] - top[:, 0], axis=1) / 2
        self.W = w.max()
        self.t_rows, self.width = 0.5 - 0.5 * np.cos(pi * np.arange(U + 1) / U), w / self.W
        a, b = self.plate[0, V // 2], self.plate[-1, V // 2]
        self.L = float(np.linalg.norm(b - a))
        self.across = self.plate[U // 2, V] - self.plate[U // 2, 0]
        self.across /= np.linalg.norm(self.across)
        self.along = np.cross(self.n, self.across)
        if self.along @ (b - a) < 0:
            self.along = -self.along
        self.rays, self.rings = rays, rings
        self.film = None

    # ---- the nail's surface
    def half(self, t):
        """Half-width of the nail at length t, 1 at its widest."""
        return np.interp(t, self.t_rows, self.width)

    def lift(self, t, b):
        """The bare nail stands this far above the fitted bed, so skin never shows through it."""
        rho = np.sqrt((1 - np.minimum(1, t / 0.30)) ** 2 + (b * self.half(t)) ** 2)
        u = np.clip((t - 0.14) / 0.22, 0, 1)
        rim = 1 - (1 - u * u * (3 - 2 * u)) * (1 - np.clip((1 - rho) / 0.22, 0, 1))
        return 0.007 * np.maximum(0, 1 - b * b) ** 0.25 * np.minimum(rim, np.minimum(1, np.maximum(0, 1 - t) / 0.05)) ** 0.5

    def at(self, grid, t, b):
        """Sample a (U+1, V+1) grid at length t (0 cuticle, 1 tip) and side b (-1..1)."""
        x = np.clip(np.arccos(np.clip(1 - 2 * t, -1, 1)) / pi * U, 0, U - 1e-6)
        y = np.clip((np.arcsin(np.clip(b, -1, 1)) / pi + 0.5) * V, 0, V - 1e-6)
        i, j = x.astype(int), y.astype(int)
        fx, fy = x - i, y - j
        if grid.ndim == 3:
            fx, fy = fx[..., None], fy[..., None]
        return (grid[i, j] * (1 - fx) + grid[i + 1, j] * fx) * (1 - fy) + (grid[i, j + 1] * (1 - fx) + grid[i + 1, j + 1] * fx) * fy

    def surface(self, x, y):
        """A point on the bare nail, for nail coordinates."""
        t = np.clip(np.asarray(y, float) / self.L, 0, 1)
        b = np.clip(np.asarray(x, float) / (self.W * np.maximum(self.half(t), 0.02)), -1, 1)
        return self.at(self.plate, t, b) + self.n * self.lift(t, b)[..., None]

    # ---- the brush
    def brush_matrix(self, s):
        """Bristle tip and handle. The brush's thin side lies on the nail, its handle points past the fingertip."""
        x, y, h = curve(TIP, s)
        tilt, turn = radians(curve(TILT, s)[0]), radians(curve(TURN, s)[0])
        on = self.surface(np.clip(x, -0.9 * self.W, 0.9 * self.W), np.clip(y, 0, self.L))
        # past the tip or beside the nail the brush carries straight on
        p = on + self.along * max(0.0, y - self.L) + self.across * (x - np.clip(x, -0.9 * self.W, 0.9 * self.W)) + self.n * h
        flat = self.along * cos(turn) + self.across * sin(turn)
        axis = flat * cos(tilt) + self.n * sin(tilt)
        wide = np.cross(self.n, flat)
        m = Matrix((Vector(wide), Vector(np.cross(axis, wide)), Vector(axis))).transposed().to_4x4()
        # pressed hair curls over, so the handle moves to keep the tip where the path says
        m.translation = Vector(p) - m.to_3x3() @ Vector(bristles.TIP_SHIFT * curve(PRESS, s)[0])
        return m

    def tip_point(self, s):
        return np.array(self.brush_matrix(s) @ Vector(bristles.TIP_SHIFT * curve(PRESS, s)[0]))

    def footprint(self, s, X, Y):
        """How firmly the bristles touch each point of the nail, 0 to 1, and where they are."""
        x, y, h = curve(TIP, s)
        turn = radians(curve(TURN, s)[0])
        dx, dy = X - x, Y - y
        run, side = dy * cos(turn) + dx * sin(turn), dx * cos(turn) - dy * sin(turn)
        touch = 1 - smooth(0.05, 0.12, h)
        shape = 1 / (1 + np.exp((np.abs(side) - 0.125) / 0.016)) / (1 + np.exp((np.abs(run - 0.055) - 0.085) / 0.018))
        return touch * shape, (x, y, h)

    # ---- the gel
    def simulate(self, cell=0.0085):
        x, y = np.arange(-self.W - 2 * cell, self.W + 2.5 * cell, cell), np.arange(-2 * cell, self.L + 2.5 * cell, cell)
        X, Y = np.meshgrid(x, y, indexing="ij")
        t = Y / self.L
        room = np.where((t > 0) & (t < 1), self.W * self.half(np.clip(t, 0, 1)), 0)
        inside = (np.abs(X) < room * 0.985) & (t > 0.012) & (t < 0.988)
        b = np.clip(X / np.maximum(room, 1e-3), -1, 1)
        goal = np.where(inside, self.at(self.body, np.clip(t, 0, 1), b), 0)
        volume = goal.sum()
        r2 = ((X - BEAD[0]) ** 2 + (Y - BEAD[1]) ** 2) / SPREAD**2
        h = CAP * np.maximum(0, 1 - r2) ** 0.62
        start = h.sum()
        flow_x, flow_y = inside[1:] & inside[:-1], inside[:, 1:] & inside[:, :-1]
        out, sub = {0: h.copy()}, 170
        want = set(SAMPLES)
        dt = 1.0 / sub
        for step in range(max(SAMPLES) * sub):
            s = step * dt
            foot, (bx, by, _) = self.footprint(s, X, Y)
            ax, ay, _ = curve(TIP, s + 0.5)
            cx, cy, _ = curve(TIP, s - 0.5)
            vx, vy = ax - cx, ay - cy
            # pressure: gel's own weight and skin, plus the bristles pushing down
            p = h + 1.1 * foot * h
            # builder gel barely moves on its own, but loosens where the bristles work it
            runny = (2.2e-4 + 2.8e-4 * smooth(LEAVE - 6, LEAVE + 8, s) + 6.0e-4 * foot) * np.minimum(1.0, h / 0.075) ** 1.6
            runny *= 1 + 5.0 * np.clip((h - 0.21) / 0.08, 0, 1)          # a tall ridge slumps under its own weight
            runny = np.minimum(runny, 0.10 * cell * cell / dt)           # the most this time step can carry
            fx = -0.5 * (runny[1:] + runny[:-1]) * (p[1:] - p[:-1]) / cell
            fy = -0.5 * (runny[:, 1:] + runny[:, :-1]) * (p[:, 1:] - p[:, :-1]) / cell
            # bristles carry gel along with them
            drag = 0.74 * foot * h
            gx, gy = 0.5 * (drag[1:] + drag[:-1]) * vx, 0.5 * (drag[:, 1:] + drag[:, :-1]) * vy
            fx, fy = (fx + gx) * flow_x, (fy + gy) * flow_y
            # never take more than a cell holds
            fx = np.where(fx > 0, np.minimum(fx, 0.2 * h[:-1] * cell / dt), np.maximum(fx, -0.2 * h[1:] * cell / dt))
            fy = np.where(fy > 0, np.minimum(fy, 0.2 * h[:, :-1] * cell / dt), np.maximum(fy, -0.2 * h[:, 1:] * cell / dt))
            h[1:] += fx * dt / cell
            h[:-1] -= fx * dt / cell
            h[:, 1:] += fy * dt / cell
            h[:, :-1] -= fy * dt / cell
            # the bristles give up the gel they carried in
            due = start + (volume - start) * smooth(TOUCH + 2, LEAVE - 3, s)
            if foot.sum() > 1 and h.sum() < due:
                h += foot * (due - h.sum()) / foot.sum() * min(1.0, 0.3 * dt)
            # then it finds its level
            k = 0.16 * smooth(LEAVE - 14, LEAVE + 26, s) ** 1.5
            h += (goal - h) * k * dt
            if (step + 1) % sub == 0 and (step + 1) // sub in want:
                out[(step + 1) // sub] = h.copy()
        self.film = (x, y, out, goal)
        return self.film

    def sample(self, h, X, Y):
        x, y = self.film[0], self.film[1]
        i, j = np.clip((X - x[0]) / (x[1] - x[0]), 0, len(x) - 1.001), np.clip((Y - y[0]) / (y[1] - y[0]), 0, len(y) - 1.001)
        a, b = i.astype(int), j.astype(int)
        u, v = i - a, j - b
        return (h[a, b] * (1 - u) + h[a + 1, b] * u) * (1 - v) + (h[a, b + 1] * (1 - u) + h[a + 1, b + 1] * u) * v

    def fall_height(self, s):
        """Height of the drop's lowest point above the nail before it lands: shot 3's fall, carried on."""
        import gel_ribbon as g

        t = LAND - s
        speed = g.SHOVE + g.PULL * (FALLING + 5)            # the cut comes FALLING frames into the fall, 5 before landing
        return max(0.0, speed * t - 0.5 * g.PULL * t * t)

    def landing(self, s):
        """The drop as it falls, touches, flattens and quivers into the resting bead. Same amount of gel throughout."""
        x, y, out, goal = self.film
        X, Y = np.meshgrid(x, y, indexing="ij")
        tau = max(0.0, s - LAND)
        volume = pi * SPREAD**2 * CAP / 1.62
        # A viscous bead seats once. Leave a small settling motion without a rubbery rebound.
        top = CAP + (2 * BALL - CAP) * (1 + 0.40 * tau) * exp(-0.40 * tau)
        a = (1.62 * volume / (pi * top)) ** 0.5
        a = a + (SPREAD - a) * float(smooth(14, 20, tau))
        r2 = ((X - BEAD[0]) ** 2 + (Y - BEAD[1]) ** 2) / a**2
        cap = self.shape(0, top * np.maximum(0, 1 - r2) ** 0.62)
        round_ = 1 - float(smooth(0, 3.2, tau))
        if round_ <= 0:
            return cap
        n, k = self.rays, self.rings
        th = 2 * pi * np.arange(n) / n
        u = np.sin(0.5 * pi * np.arange(1, k + 1) / (k + 0.5))           # both halves stop just short of the equator
        up = np.array([0, 0, 1.0])
        e_x = self.across - up * (self.across @ up)
        e_x /= np.linalg.norm(e_x)
        e_y = np.cross(up, e_x)
        if e_y @ self.along < 0:
            e_y = -e_y
        t = min(0.0, s - LAND)
        st = 1 + 0.07 * cos(2 * pi * t / 7.5)
        c = self.surface(np.array([BEAD[0]]), np.array([BEAD[1]]))[0] + up * (self.fall_height(s) + BALL * st - 0.55 * BALL * (1 - round_))
        out_ = (np.sin(th)[:, None] * e_x + np.cos(th)[:, None] * e_y) * BALL / st**0.5
        ring, high = u[:, None, None] * out_[None], np.sqrt(np.maximum(0, 1 - u**2))[:, None, None] * up * BALL * st
        ball = np.concatenate([(c + up * BALL * st)[None], (c + ring + high).reshape(-1, 3), (c + ring - high).reshape(-1, 3), (c - up * BALL * st)[None]])
        return ball * round_ + cap * (1 - round_)

    def shape(self, s, h=None):
        """The gel as one closed skin whose rim is the gel's real edge, so it always shades cleanly."""
        x, y, out, goal = self.film
        h = out[s] if h is None else h
        done = float(smooth(LEAVE + 6, 82, s))                           # 1 = the finished library nail
        th = 2 * pi * np.arange(self.rays) / self.rays
        dirs = np.stack([np.sin(th), np.cos(th)], 1)
        wet = h > 0.004
        X, Y = np.meshgrid(x, y, indexing="ij")
        weight = h * wet
        # surface tension: no creases or peaks finer than the gel is deep
        soft = h
        for _ in range(int(round(44 * (1 - done)))):
            soft = np.pad(soft, 1, mode="edge")
            soft = 0.5 * soft[1:-1, 1:-1] + 0.125 * (soft[2:, 1:-1] + soft[:-2, 1:-1] + soft[1:-1, 2:] + soft[1:-1, :-2])
        # Limit the moving ridge as the brush presses the bead down.
        soft = np.where(soft > 0.095, 0.095 + 0.055 * np.tanh((soft - 0.095) / 0.055), soft)
        keep = float(smooth(1, 11, s))                                    # the bead at the cut stays exactly as it lands
        soft = h * (1 - keep) + soft * keep
        c = np.array([(X * weight).sum(), (Y * weight).sum()]) / weight.sum()
        c = c * (1 - done) + np.array([0.0, 0.5 * self.L]) * done
        # how far the gel, and the nail, reach along each ray
        r = np.linspace(0, 1.35 * self.L, 900)
        PX, PY = c[0] + np.outer(dirs[:, 0], r), c[1] + np.outer(dirs[:, 1], r)
        on = self.sample(h, PX, PY) > 0.004
        gel = np.array([r[np.nonzero(row)[0].max()] if row.any() else 0.01 for row in on])
        t = PY / self.L
        plate = (t > 0) & (t < 1) & (np.abs(PX) < self.W * self.half(np.clip(t, 0, 1)))
        edge = np.array([r[np.nonzero(row)[0].max()] for row in plate])
        # Resolve the plate boundary between cells. Even a one-cell step in
        # radius becomes a visible scallop near the rolled edge in the macro.
        hi = edge + r[1]
        for _ in range(7):
            mid = (edge + hi) * 0.5
            tm = (c[1] + dirs[:, 1] * mid) / self.L
            inside = ((tm > 0) & (tm < 1) &
                      (np.abs(c[0] + dirs[:, 0] * mid) < self.W * self.half(np.clip(tm, 0, 1))))
            edge, hi = np.where(inside, mid, edge), np.where(inside, hi, mid)
        for _ in range(6):                                                # a wet edge has no corners
            gel = 0.25 * np.roll(gel, 1) + 0.5 * gel + 0.25 * np.roll(gel, -1)
        gel = np.minimum(gel, edge * 0.992)
        # Carry the wet boundary to the sidewalls in the wake of the stroke. By
        # lift-off the brush has covered the free edge, including the two corners.
        brush_y = curve(TIP, min(s, LEAVE))[1]
        front = brush_y + 0.14 + 0.08 * smooth(44, LEAVE, s)
        along = (c[1] + dirs[:, 1] * edge)
        swept = smooth(26, 44, s) * (1 - smooth(front - 0.16, front, along))
        swept = np.maximum(swept, smooth(46, LEAVE + 1, s))
        reach = gel + (edge - gel) * swept
        u = np.sin(0.5 * pi * np.arange(1, self.rings + 1) / self.rings)  # rings crowd towards the rim
        QX, QY = c[0] + np.outer(u, dirs[:, 0] * reach), c[1] + np.outer(u, dirs[:, 1] * reach)
        tq = np.clip(QY / self.L, 0, 1)
        bq = np.clip(QX / (self.W * np.maximum(self.half(tq), 0.02)), -1, 1)
        film = self.sample(soft, QX, QY)
        # round the rim over like a drop instead of ending on a grid cell
        rim = np.sqrt(np.maximum(0, 1 - u[:, None] ** 10))
        film = film * rim
        # The thin wake already follows the fitted plate. Keep the active ridge
        # ahead of the hairs, then soften the residual crown into one smooth arc.
        wake = smooth(28, 48, s) * (1 - smooth(brush_y - 0.24, brush_y + 0.07, QY))
        relaxed = np.maximum(0.84 * wake, 0.85 * smooth(44, LEAVE + 4, s))
        relaxed += (1 - relaxed) * done
        thick = film * (1 - relaxed) + self.at(self.body, tq, bq) * relaxed
        base = self.at(self.plate, tq, bq) + self.n * (self.lift(tq, bq) * (1 - done))[..., None]
        top = base + self.n * np.maximum(thick, 0)[..., None]
        deep = 0.003 * (1 - done) + 0.012 * done
        low = base - self.n * (deep * np.sqrt(np.maximum(0, 1 - u[:, None] ** 2)) + 0.0005)[..., None]
        t0, b0 = np.clip(c[1] / self.L, 0, 1), np.clip(c[0] / self.W, -1, 1)
        mid = self.at(self.plate, np.array([t0]), np.array([b0])) + self.n * (self.lift(np.array([t0]), np.array([b0])) * (1 - done))[:, None]
        mix = relaxed[0].mean()
        k0 = self.sample(soft, c[:1], c[1:])[0] * (1 - mix) + self.at(self.body, np.array([t0]), np.array([b0]))[0] * mix
        return np.concatenate([mid + self.n * k0, top.reshape(-1, 3), low.reshape(-1, 3), mid - self.n * (deep + 0.0005)])

    def faces(self):
        n, k = self.rays, self.rings
        top = lambda i, j: 1 + i * n + j % n
        low = lambda i, j: 1 + k * n + i * n + j % n
        last, out = 1 + 2 * k * n, []
        for j in range(n):
            out.append((0, top(0, j + 1), top(0, j)))
            out.append((last, low(0, j), low(0, j + 1)))
            for i in range(k - 1):
                out.append((top(i, j), top(i, j + 1), top(i + 1, j + 1), top(i + 1, j)))
                out.append((low(i, j), low(i + 1, j), low(i + 1, j + 1), low(i, j + 1)))
            out.append((top(k - 1, j), top(k - 1, j + 1), low(k - 1, j + 1), low(k - 1, j)))
        return out

    def height(self, s, x, y):
        return float(self.sample(self.film[2][s], np.array([x]), np.array([y]))[0])

    # ---- the bare nail underneath
    def bare(self, fine=(96, 56)):
        """The nail before the gel, a hair smaller than the finished coat. Returns coordinates, faces and length 0..1."""
        fu, fv = fine
        i, j = np.meshgrid(np.arange(fu + 1), np.arange(fv + 1), indexing="ij")
        t1, b1 = 0.5 - 0.5 * np.cos(pi * i / fu), np.sin((j / fv - 0.5) * pi)
        t = 0.5 + (t1 - 0.5) * 0.982
        b = np.clip(b1 * self.half(t1) * 0.982 / np.maximum(self.half(t), 1e-3), -1, 1)
        base = self.at(self.plate, t, b)
        co = np.concatenate([(base + self.n * 0.88 * self.lift(t, b)[..., None]).reshape(-1, 3), (base - self.n * 0.030).reshape(-1, 3)])
        r, off, out = fv + 1, (fu + 1) * (fv + 1), []
        for i in range(fu):
            for j in range(fv):
                a = i * r + j
                out.append((a, a + 1, a + r + 1, a + r))
                out.append((off + a, off + a + r, off + a + r + 1, off + a + 1))
        ring = list(range(r)) + [i * r + fv for i in range(1, fu + 1)] + [fu * r + j for j in range(fv - 1, -1, -1)] + [i * r for i in range(fu - 1, 0, -1)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            out.append((b, a, off + a, off + b))
        return co, out, np.concatenate([t1.ravel(), t1.ravel()])

    # ---- the thread that joins gel and brush as it lifts away
    def thread(self, s, seg=20, rows=40):
        """A wet bridge built from two overlapping halves that can actually separate."""
        # Bury the mouth just under the finished surface and the other end inside
        # the bristle load. A free-standing disc at either end looks like a collar.
        fy = 0.895 * self.L
        rest = self.at(self.body, np.array([0.895]), np.array([0.0]))[0]
        foot = self.surface(0., fy) + self.n * (rest - 0.026)
        m = self.brush_matrix(s)
        axis = np.array(m.to_3x3() @ Vector((0, 0, 1)))
        tip = self.tip_point(s) + axis * 0.023
        if s <= LEAVE or s >= SNAP + 5:
            return np.repeat(np.stack((foot, tip)), [seg * (rows // 2), seg * (rows - rows // 2)], axis=0)

        length = np.linalg.norm(tip - foot)
        pull = float(np.clip((s - LEAVE) / (SNAP - LEAVE), 0, 1))
        # As the film leaves the hairs, the middle narrows before the two wet
        # ends. The small moving minimum keeps the thread from reading as wire.
        thin = 0.0048 + 0.022 * (1 - pull) ** 2.3
        pinch = 0.48 + 0.07 * pull
        sag = min(0.045, length * 0.075)
        th = 2 * pi * np.arange(seg) / seg
        out = []
        for brush_end, count in ((False, rows // 2), (True, rows - rows // 2)):
            # Free ends recoil separately and round over into their own reservoirs.
            release = max(0., s - SNAP)
            u = min(1., release / (4.6 if brush_end else 3.7))
            remaining = (1 - u) ** 2.6
            start = 1.0 if brush_end else 0.0
            join = pinch + (-0.006 if brush_end else 0.006)
            for i in range(count):
                v = i / (count - 1)
                q = start + (join - start) * v * remaining
                bend = 4 * q * (1 - q)
                p = foot * (1 - q) + tip * q - self.n * (sag * bend)
                tangent = tip - foot - self.n * (4 * sag * (1 - 2 * q))
                # Lay the first ring along the nail, so its cap stays inside
                # the wet coat as the brush changes angle.
                tangent += (self.n * length - tangent) * (1.0 - float(smooth(0., 0.16, q)))
                tangent /= max(1e-7, np.linalg.norm(tangent))
                if brush_end:
                    tangent = -tangent
                side = self.across - tangent * (self.across @ tangent)
                side /= max(1e-7, np.linalg.norm(side))
                ring = np.outer(np.cos(th), side) + np.outer(np.sin(th), np.cross(tangent, side))
                # Flares have a fixed physical length, even as the span increases.
                flare = 0.022 * exp(-q * length / 0.027) + 0.015 * exp(-(1 - q) * length / 0.032)
                neck = 1 - 0.85 * float(smooth(SNAP - 2.0, SNAP + 0.15, s)) * exp(-((q - pinch) / 0.115) ** 2)
                radius = (thin + flare) * neck * float(smooth(LEAVE, LEAVE + 1.25, s))
                if release > 0:
                    cap = max(0., 1 - v ** 7) ** 0.5
                    radius = (radius + 0.009 * exp(-((v - 0.83) / 0.2) ** 2)) * cap * (1 - u ** 2)
                out.append(p + ring * radius)
        return np.concatenate(out)

    @staticmethod
    def thread_faces(seg=20, rows=40):
        out = []
        for start, stop in ((0, rows // 2), (rows // 2, rows)):
            out.append(tuple(reversed(range(start * seg, (start + 1) * seg))))
            for i in range(start + 1, stop):
                out += [((i - 1) * seg + k, (i - 1) * seg + (k + 1) % seg, i * seg + (k + 1) % seg, i * seg + k) for k in range(seg)]
            out.append(tuple(range((stop - 1) * seg, stop * seg)))
        return out
