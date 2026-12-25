"""Shot 5's performance: a bead of builder gel spreads over a bare nail and levels into its apex.

Reads the library's finished middle nail (hand.nail_mesh lays it out as a top grid and a
bottom grid) and works backwards from it, so the last shape is exactly the library nail.
"""

from math import pi

import numpy as np

U, V = 48, 28
ROW = V + 1
OFF = (U + 1) * ROW


class NailCoat:
    def __init__(self, mesh, fine=(96, 56)):
        co = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(float)
        assert len(co) == 2 * OFF, "nail layout changed: update U and V"
        top, low = co[:OFF].reshape(U + 1, ROW, 3), co[OFF:].reshape(U + 1, ROW, 3)
        n = top[U // 2, V // 2] - low[U // 2, V // 2]
        self.n = n / np.linalg.norm(n)
        self.gap = ((top - low) @ self.n)                                # finished thickness, both skins
        s = np.sin((np.arange(ROW) / V - 0.5) * pi)
        edge = np.sqrt(np.maximum(0, 1 - s * s))
        self.plate = low + self.n * (0.028 * edge + 0.012)[None, :, None]  # the bare nail's surface
        self.body = np.maximum(0, (top - self.plate) @ self.n)           # gel standing on the plate
        self.fu, self.fv = fine
        w = np.linalg.norm(top[:, V] - top[:, 0], axis=1) / 2
        self.t_rows, self.width = 0.5 - 0.5 * np.cos(pi * np.arange(U + 1) / U), w / w.max()
        i, j = np.meshgrid(np.arange(self.fu + 1), np.arange(self.fv + 1), indexing="ij")
        self.t1, self.b1 = 0.5 - 0.5 * np.cos(pi * i / self.fu), np.sin((j / self.fv - 0.5) * pi)

    def half(self, t):
        """Half-width of the almond at length t, 1 at its widest."""
        return np.interp(t, self.t_rows, self.width)

    def lift(self, t, b):
        """The bare nail stands this far above the fitted bed, so skin never shows through it."""
        rho = np.sqrt((1 - np.minimum(1, t / 0.30)) ** 2 + (b * self.half(t)) ** 2)      # 1 on the rounded cuticle line
        u = np.clip((t - 0.14) / 0.22, 0, 1)
        rim = 1 - (1 - u * u * (3 - 2 * u)) * (1 - np.clip((1 - rho) / 0.22, 0, 1))
        return 0.011 * np.maximum(0, 1 - b * b) ** 0.25 * np.minimum(rim, np.minimum(1, np.maximum(0, 1 - t) / 0.05)) ** 0.5

    def at(self, grid, t, b):
        """Sample a (U+1, V+1) grid at length t (0 cuticle, 1 tip) and side b (-1..1)."""
        x = np.clip(np.arccos(np.clip(1 - 2 * t, -1, 1)) / pi * U, 0, U - 1e-6)
        y = np.clip((np.arcsin(np.clip(b, -1, 1)) / pi + 0.5) * V, 0, V - 1e-6)
        i, j = x.astype(int), y.astype(int)
        fx, fy = x - i, y - j
        if grid.ndim == 3:
            fx, fy = fx[..., None], fy[..., None]
        return (grid[i, j] * (1 - fx) + grid[i + 1, j] * fx) * (1 - fy) + (grid[i, j + 1] * (1 - fx) + grid[i + 1, j + 1] * fx) * fy

    def shape(self, spread, heap, centre=0.42):
        """spread 0..1 = how far the gel has run out; heap = extra height still standing in the middle."""
        t1, b1 = self.t1, self.b1
        # the outline starts as a round bead and grows into the nail's own almond
        round_ = np.sqrt(np.maximum(0, 1 - (2 * t1 - 1) ** 2))
        outline = round_ * (1 - spread) + self.half(t1) * spread
        t = centre + (t1 - centre) * (0.36 + 0.64 * spread)
        reach = outline * (0.66 + 0.34 * min(1.0, spread * 1.2))
        # it stays just inside the bare nail's edge while it runs, then wraps over that edge all at once
        wrap = min(1.0, max(0.0, (spread - 0.93) / 0.07))
        wrap = wrap * wrap * (3 - 2 * wrap)
        room = self.half(t) * (0.965 + 0.035 * wrap)
        k = 0.05 * (1 - wrap) + 1e-4                                      # soft minimum of reach and room
        h = np.clip(0.5 + 0.5 * (room - reach) / k, 0, 1)
        x = b1 * np.maximum(0, room * (1 - h) + reach * h - k * h * (1 - h))
        b = np.clip(x / np.maximum(self.half(t), 1e-3), -1, 1)
        base = self.at(self.plate, t, b) + self.n * self.lift(t, b)[..., None]
        rho2 = np.clip((2 * t1 - 1) ** 2 + b1**2 * (1 - (2 * t1 - 1) ** 2), 0, 1)
        thick = self.at(self.body, t1, b1) * (0.35 + 0.65 * spread) + heap * (1 - rho2) ** 0.62
        top = base + self.n * thick[..., None]
        depth = 0.002 + 0.010 * np.maximum(np.sqrt(1 - rho2), wrap)       # no side wall while it stands on the nail
        low = base - self.n * depth[..., None]
        return np.concatenate([top.reshape(-1, 3), low.reshape(-1, 3)])

    def bare(self):
        """The nail before the gel, a hair smaller than the finished coat."""
        t = 0.5 + (self.t1 - 0.5) * 0.982
        b = np.clip(self.b1 * self.half(self.t1) * 0.982 / np.maximum(self.half(t), 1e-3), -1, 1)
        base = self.at(self.plate, t, b)
        return np.concatenate([(base + self.n * 0.88 * self.lift(t, b)[..., None]).reshape(-1, 3), (base - self.n * 0.030).reshape(-1, 3)])

    def faces(self):
        r, off, out = self.fv + 1, (self.fu + 1) * (self.fv + 1), []
        for i in range(self.fu):
            for j in range(self.fv):
                a = i * r + j
                out.append((a, a + 1, a + r + 1, a + r))
                out.append((off + a, off + a + r, off + a + r + 1, off + a + 1))
        ring = list(range(r)) + [i * r + self.fv for i in range(1, self.fu + 1)] + [self.fu * r + j for j in range(self.fv - 1, -1, -1)] + [i * r for i in range(self.fu - 1, 0, -1)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            out.append((b, a, off + a, off + b))
        return out
