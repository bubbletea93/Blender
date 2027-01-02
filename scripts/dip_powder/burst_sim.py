"""Simulate the powder burst for shot 6: air pushed out of the jar carries real-size powder grains.

    <python with torch and CUDA> scripts/dip_powder/burst_sim.py preview <out.jpg>
    <python with torch and CUDA> scripts/dip_powder/burst_sim.py cache

Grains leave the mouth in a few broad plumes and fly with their own inertia, while a smoke solver
(spectral projection, MacCormack advection) moves the air they drag along. Heavier grains draw the long
streaks, finer ones follow the air into veils, the way they do in a real high-speed photo: evenly fine,
with nothing to clump. Units are the film's: one unit is the MNS lid radius.

`cache` writes one PLY per 1/60 s to cache/dip_powder_06_coral_burst/, positions as 16-bit steps inside
the cube CORNER + SPAN (about 4 micrometres each). The shot plays them back with Geometry Nodes. The cap's
path lives in cap_pose(), which the shot file imports, so both always agree.
"""

import math
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CACHE = REPO / "cache/dip_powder_06_coral_burst"
RATE = 60                 # cached frames per second of performance
FREEZE = 0.40             # seconds: the moment that hangs in the air
END = 0.62                # seconds; the film shows up to 0.60
BOX = 7.8                 # side of the simulated cube
LOW = (-4.7, -3.9, 0.75)  # its lowest corner
RIM, SURFACE = 1.600, 1.255        # the MNS jar in jars.py: top of the neck, level of the powder
NECK, MOUTH = 0.875, 0.81          # inner radius of the neck; grains leave from inside this circle
SEAT, UNDER, OVER = 1.53, -0.301, 0.28   # the closed cap: height of its middle, its lower edge and its top from there
CORNER, SPAN = (-5.6, -5.2, 0.0), 10.4   # the cube the cached 16-bit positions live in
GRAINS, CELLS = 14_000_000, 224
SEED = 1


def cap_pose(t):
    """Middle of the cap (x, y, z) and its turn, lean toward the camera and roll, in radians, at time t."""
    out = lambda tau: 1 - math.exp(-t / tau)
    ease = min(t / 0.05, 1.0)
    z = SEAT + 0.30 + 2.95 * out(0.150) * (0.35 + 0.65 * ease)
    x = 2.65 * out(0.26) ** 1.6
    y = -0.10 * out(0.26)
    spin = math.radians(80) + math.radians(318) * out(0.125)      # leaves shot 5 at its speed, hangs with the M upright
    lean = math.radians(44) * out(0.24) ** 1.7
    roll = math.radians(19) * out(0.24) ** 1.7
    return (x, y, z), spin, lean, roll


# Plumes: azimuth and climb of the axis, spread, top speed, share of the grains.
# Azimuth 180 is screen left at the label view, -90 is toward the camera.
PLUMES = (
    (174, 42, 19, 28.0, 0.40),
    (120, 58, 15, 18.5, 0.14),
    (48, 56, 16, 20.0, 0.13),
    (-118, 58, 14, 17.0, 0.12),
    (-30, 60, 12, 13.0, 0.07),
    (0, 0, 0, 12.0, 0.09),       # the crown, all the way round
)
STYLE = dict(silk=1.0, curl=1.6, load=0.035, late=0.20, root=0.68, wander=0.03, dust=0.12, jitter=0.012)


def simulate(n, grains, on_frame, dt=1 / 240, seed=SEED, until=None, **style):
    style = {**STYLE, **style}
    import torch
    import torch.nn.functional as F

    dev = "cuda"
    torch.manual_seed(seed)
    # everything that shapes the burst is drawn here on the CPU, so previews and the final share one design
    art = torch.Generator().manual_seed(seed)
    waves_of = lambda f, m: (f, F.normalize(torch.randn(m, 3, generator=art), dim=1).to(dev), (2 * math.pi * torch.rand(m, generator=art)).to(dev))
    strands = [waves_of(f, 7) for f in (5.0, 11.0, 24.0, 52.0, 110.0)]
    fingers = [(*waves_of(f, 5), amp) for f, amp in ((3.0, 1.0), (7.0, 0.7), (17.0, 0.45))]
    stir = torch.randn(1, 3, 40, 40, 40, generator=art).to(dev)
    rand = lambda *q: torch.rand(*q, device=dev)
    h = BOX / n
    low = torch.tensor(LOW, device=dev)
    ax = [LOW[i] + h * (torch.arange(n, device=dev) + 0.5) for i in range(3)]
    X, Y, Z = torch.meshgrid(*ax, indexing="ij")
    R = torch.hypot(X, Y)
    k = 2 * math.pi * torch.fft.fftfreq(n, h, device=dev)
    kz = 2 * math.pi * torch.fft.rfftfreq(n, h, device=dev)
    KX, KY, KZ = torch.meshgrid(k, k, kz, indexing="ij")
    K2 = KX**2 + KY**2 + KZ**2
    K2[0, 0, 0] = 1
    soft = lambda q: torch.sigmoid(q / (0.6 * h))

    def project(u, div):
        a, b, c = (torch.fft.rfftn(q) for q in u)
        p = (KX * a + KY * b + KZ * c + 1j * torch.fft.rfftn(div - div.mean())) / K2
        p[0, 0, 0] = 0
        return torch.stack([torch.fft.irfftn(q - K * p, s=(n, n, n)) for q, K in ((a, KX), (b, KY), (c, KZ))])

    def sample(f, P):
        """Trilinear lookup of f (c, n, n, n) at world points P (..., 3)."""
        g = ((P - low) / BOX * 2 - 1).flip(-1)
        s = g.shape[:-1]
        return F.grid_sample(f[None], g.reshape(1, 1, 1, -1, 3), mode="bilinear", padding_mode="border", align_corners=False).reshape(f.shape[0], *s)

    grid = torch.stack([X, Y, Z], -1)

    def advect(f, u, sign):
        P = grid - sign * 0.5 * dt * u.permute(1, 2, 3, 0)
        return sample(f, grid - sign * dt * sample(u, P).permute(1, 2, 3, 0))

    wall = soft(R - NECK) * soft(0.955 - R) * soft(RIM - Z)       # a little thicker than the plastic, or air leaks through the grid
    jar = torch.clamp(wall + soft(1.215 - Z) * soft(1.0 - R), 0, 1)
    inside = soft(NECK - 0.04 - R) * soft(Z - (SURFACE - 0.10)) * soft(SURFACE + 0.16 - Z)
    volume = inside.sum() * h**3

    # large, smooth air movement so the veils never look mirrored
    noise = F.interpolate(F.avg_pool3d(stir, 3, 1, 1), (n, n, n), mode="trilinear")[0]
    K = torch.sqrt(K2)
    spec = torch.exp(-((K - 2.4) / 1.3) ** 2) + 0.35 * torch.exp(-((K - 6.0) / 2.5) ** 2)
    noise = torch.stack([torch.fft.irfftn(torch.fft.rfftn(q) * spec, s=(n, n, n)) for q in noise])
    noise = project(noise / noise.std(), torch.zeros_like(X))
    u = style["curl"] * noise

    # ---- the grains: a birth moment, a throw, and how strongly the air holds them
    N = grains
    table = torch.tensor(PLUMES, device=dev, dtype=torch.float32)
    # Directions pass through fine ridged noise, so grains leave in strands: that is what reads as silk.
    def ridges(v, f, D, ph):
        q = sum(torch.sin(f * (v @ D[i]) + ph[i]) for i in range(len(D))) / len(D) ** 0.5
        return torch.exp(-((q / 0.42) ** 2))

    got = []
    while sum(len(q[0]) for q in got) < N:
        m_ = 4_000_000
        pick = torch.multinomial(table[:, 4] / table[:, 4].sum(), m_, replacement=True)
        az, el, spread, top = torch.deg2rad(table[pick, 0]), torch.deg2rad(table[pick, 1]), torch.deg2rad(table[pick, 2]), table[pick, 3]
        crown = pick == len(PLUMES) - 1
        az = torch.where(crown, 2 * math.pi * rand(m_), az)
        el = torch.where(crown, torch.deg2rad(34 + 38 * rand(m_)), el)
        axis = torch.stack([torch.cos(el) * torch.cos(az), torch.cos(el) * torch.sin(az), torch.sin(el)], 1)
        side = torch.stack([-torch.sin(az), torch.cos(az), torch.zeros_like(az)], 1)
        up = torch.cross(axis, side, dim=1)
        v = axis + torch.tan((torch.randn(m_, device=dev) * spread).clamp(-1, 1))[:, None] * side + torch.tan((torch.randn(m_, device=dev) * spread).clamp(-1, 1))[:, None] * up
        v = F.normalize(v, dim=1)
        keep = torch.ones(m_, device=dev)
        for (f, D, ph), depth in zip(strands, (0.55, 0.80, 0.88, 0.80, 0.60)):
            d_ = depth * style["silk"]
            keep *= 1 - d_ + d_ * ridges(v, f, D, ph)
        ok = (rand(m_) < keep * 1.6) & (v[:, 2] > 0.12)
        got.append((v[ok], top[ok], az[ok]))
    aim, top, az = (torch.cat([q[i] for q in got])[:N] for i in range(3))
    del got
    # neighbouring strands share a reach, so the front breaks into long soft fingers
    reach = torch.zeros(N, device=dev)
    for f, D, ph, amp in fingers:
        reach += amp * sum(torch.sin(f * (aim @ D[i]) + ph[i]) for i in range(5)) / 5**0.5
    reach = torch.sigmoid(1.5 * reach)
    # the push fades, and fewer grains leave as it does, so a strand is evenly dense along its length
    born = -style["late"] * torch.log(1 - rand(N) * (1 - math.exp(-0.36 / style["late"])))
    speed = top * (0.50 + 0.50 * reach) * torch.exp(-born / style["late"]) + 0.8
    fine = rand(N) < style["dust"]
    speed *= torch.where(fine, 0.35 + 0.65 * rand(N) ** 0.7, 1 + style["jitter"] * torch.randn(N, device=dev))
    hold = torch.where(fine, 0.05 + 0.05 * rand(N), 0.17 + 0.03 * rand(N))    # seconds to give in to the air
    aim = F.normalize(aim + 0.004 * torch.randn_like(aim), dim=1)
    # a strand's place in the mouth follows its direction, so strands fan out instead of crossing
    flat = aim[:, :2] / aim[:, 2:].clamp_min(0.35)
    spot = flat / (1 + flat.norm(dim=1, keepdim=True) ** 2) ** 0.5 * style["root"]
    r0, a0 = style["wander"] * torch.sqrt(rand(N)), 2 * math.pi * rand(N)
    spot = spot + torch.stack([r0 * torch.cos(a0), r0 * torch.sin(a0)], 1)
    spot = spot * (MOUTH / spot.norm(dim=1, keepdim=True)).clamp_max(1.0)
    P = torch.cat([spot, SURFACE - 0.02 - 0.05 * rand(N, 1)], 1)
    V = torch.zeros_like(P)
    thrown = torch.zeros(N, dtype=torch.bool, device=dev)
    load = style["load"] * 160**3 / N * (n / 160) ** 3        # how hard a cell of grains pulls on its air
    del r0, a0, flat, spot, reach, az, top
    edge = torch.minimum(torch.minimum(X - LOW[0], LOW[0] + BOX - X), torch.minimum(Y - LOW[1], LOW[1] + BOX - Y))
    sponge = soft((edge - 0.25) * 0.5) * soft((LOW[2] + BOX - Z - 0.25) * 0.5)

    steps, every = round(END / dt), round(1 / RATE / dt)
    began = time.time()
    for s in range(steps + 1):
        t = s * dt
        if s % every == 0:
            on_frame(s // every, P, t)
            if s == steps or (until and t >= until):
                break
        # --- the cap, as a moving solid
        (cx, cy, cz), spin, lean, roll = cap_pose(t + dt / 2)
        (x1, y1, z1), s1, _, _ = cap_pose(t + dt)
        (x2, y2, z2), s2, _, _ = cap_pose(t)
        cl, sl, cr, sr = math.cos(lean), math.sin(lean), math.cos(roll), math.sin(roll)
        m = torch.tensor([[cr, 0, sr], [sl * sr, cl, -sl * cr], [-cl * sr, sl, cl * cr]], device=dev)   # columns: the cap's axes
        rel = [X - cx, Y - cy, Z - cz]
        lx, ly, lz = (m[0, i] * rel[0] + m[1, i] * rel[1] + m[2, i] * rel[2] for i in range(3))
        cap = soft(1.0 - torch.hypot(lx, ly)) * soft(OVER - lz) * soft(lz - UNDER)
        vc = torch.tensor([(x1 - x2) / dt, (y1 - y2) / dt, (z1 - z2) / dt], device=dev)
        w, axis = (s1 - s2) / dt, m[:, 2]
        us = torch.stack([vc[0] + w * (axis[1] * rel[2] - axis[2] * rel[1]), vc[1] + w * (axis[2] * rel[0] - axis[0] * rel[2]), vc[2] + w * (axis[0] * rel[1] - axis[1] * rel[0])])
        div = inside * 9.0 * math.exp(-((t - 0.04) / 0.06) ** 2) / volume
        turn = 3.2 * math.exp(-t / 0.18) * math.exp(-0) * (1 - math.exp(-dt / 0.03))
        ring = soft(1.5 - R) * soft(Z - RIM) * soft(3.4 - Z)
        u[0] += ring * turn * (-Y)
        u[1] += ring * turn * X

        # --- grains: leave the bed, get their throw at the mouth, then trade speed with the air
        mass, mom = torch.zeros(n**3, device=dev), torch.zeros(3, n**3, device=dev)
        for a in range(0, N, 6_000_000):
            q = slice(a, a + 6_000_000)
            p, v = P[q], V[q]
            on = born[q] <= t
            rising = on & ~thrown[q]
            v[rising] = torch.stack([0 * speed[q][rising], 0 * speed[q][rising], 3.0 + 0.45 * speed[q][rising]], 1)
            leave = rising & (p[:, 2] > RIM - 0.05 - 0.10 * (1 - torch.hypot(p[:, 0], p[:, 1]) / MOUTH))
            v[leave] = (aim[q] * speed[q][:, None])[leave]
            thrown[q] |= leave
            fly = thrown[q]
            air = sample(u, p).T
            keep = torch.exp(-dt / hold[q])[:, None]
            new = air + (v - air) * keep
            new[:, 2] -= 1.6 * dt * (~fine[q])
            v = torch.where(fly[:, None], new, v)
            p = p + dt * v * on[:, None] + fly[:, None] * 0.0007 * torch.randn_like(p)
            # nothing passes through the cap
            rel_ = p - torch.tensor([cx, cy, cz], device=dev)
            loc = rel_ @ m
            lr = torch.hypot(loc[:, 0], loc[:, 1])
            hit = (lr < 1.0) & (loc[:, 2] > UNDER) & (loc[:, 2] < OVER) & on
            below = hit & (loc[:, 2] < 0.12)
            loc[:, 2] = torch.where(below, torch.full_like(lr, UNDER - 0.002), loc[:, 2])
            out = hit & ~below
            f = torch.where(out, 1.004 / lr.clamp_min(1e-3), torch.ones_like(lr))
            loc[:, 0], loc[:, 1] = loc[:, 0] * f, loc[:, 1] * f
            p = torch.where(hit[:, None], loc @ m.T + torch.tensor([cx, cy, cz], device=dev), p)
            v = torch.where(hit[:, None], 0.55 * v + 0.45 * vc, v)
            P[q], V[q] = p, v
            c = ((p - low) / h).long()
            ok = fly & ((c >= 0) & (c < n)).all(1)
            idx = (c[ok, 0] * n + c[ok, 1]) * n + c[ok, 2]
            mass += torch.bincount(idx, minlength=n**3)
            for i in range(3):
                mom[i] += torch.bincount(idx, weights=v[ok, i], minlength=n**3).float()
        blur = lambda q: F.avg_pool3d(q.reshape(1, 1, n, n, n), 3, 1, 1)[0, 0]
        mass = load * dt / 0.05 * blur(mass)
        mom = torch.stack([load * dt / 0.05 * blur(q) for q in mom])
        u = (u + mom) / (1 + mass)
        for _ in range(2):
            u = u * (1 - jar)
            u = u * (1 - cap) + us * cap
            u = project(u, div)
        # --- the air carries itself (MacCormack with limiting)
        f1 = advect(u, u, 1)
        f0 = advect(f1, u, -1)
        new = f1 + 0.5 * (u - f0)
        lo = -F.max_pool3d(-f1[None], 3, 1, 1)[0]
        hi = F.max_pool3d(f1[None], 3, 1, 1)[0]
        u = torch.maximum(torch.minimum(new, hi), lo) * (0.1 + 0.9 * sponge) * math.exp(-dt / 1.2)
        del f1, f0, new, lo, hi
    torch.cuda.synchronize()
    print(f"SIM {n}^3, {N / 1e6:.0f}M grains, {steps} steps, {time.time() - began:.0f} s, peak {torch.cuda.max_memory_allocated() / 2**30:.1f} GB", flush=True)


# ---------------------------------------------------------------- quick look
def picture(P, view, t, w=520, n=300, thick=1.0):
    """A quick lit drawing: grains as a cloud with one key light, its own shadow, the jar and the cap."""
    import torch
    import torch.nn.functional as F
    from PIL import Image, ImageDraw

    dev = P.device
    mid = torch.tensor([LOW[i] + BOX / 2 for i in range(3)], device=dev)
    c = ((P - mid) / BOX + 0.5).mul(n).long()
    ok = ((c >= 0) & (c < n)).all(1)
    D = torch.bincount((c[ok, 0] * n + c[ok, 1]) * n + c[ok, 2], minlength=n**3).float().reshape(1, 1, n, n, n)
    D = D * (thick * 27e6 / len(P) * (n / 300) ** 2 * 4.5e-6 / (BOX / n) ** 2)      # optical depth of one cell

    def turned(G, right, up, toward):
        """Resample so the axes of the result are (right, up, toward)."""
        q = torch.linspace(-1, 1, n, device=dev)
        A, B, C = torch.meshgrid(q, q, q, indexing="ij")
        W = A[..., None] * right + B[..., None] * up + C[..., None] * toward
        return F.grid_sample(G, W.flip(-1)[None], align_corners=True, padding_mode="zeros")

    def frame(d):
        d = F.normalize(torch.tensor(d, device=dev, dtype=torch.float32), dim=0)
        r = F.normalize(torch.linalg.cross(torch.tensor([0.0, 0, 1], device=dev), d), dim=0)
        return r, torch.linalg.cross(d, r), d

    r, up, d = frame((-0.75, -0.45, 0.75))                       # key light, upper left
    L = turned(D, r, up, d)
    T = torch.exp(-0.55 * torch.flip(torch.cumsum(torch.flip(L, [4]), 4), [4]))
    back = torch.stack([r, up, d], 1)                            # world axes seen from the light's frame
    T = turned(T, back[0], back[1], back[2])
    a = math.radians(view)
    r, up, d = frame((math.sin(a), -math.cos(a), 0.10))
    G = turned(torch.cat([D, T], 1), r, up, d)[0]
    S = torch.flip(torch.cumsum(torch.flip(G[0], [2]), 2), [2])  # depth between here and the lens
    seen = torch.exp(-S) * (1 - torch.exp(-G[0]))
    A = seen.sum(2)
    light = (seen * (0.30 + 0.85 * G[1])).sum(2)
    img = torch.stack([0.93 * (1 - A) + 0.99 * light, 0.74 * (1 - A) + 0.36 * light ** 1.05, 0.71 * (1 - A) + 0.35 * light ** 1.05], 2)
    img = F.interpolate(img.permute(2, 1, 0).flip(1)[None], (w, w), mode="bilinear")[0].permute(1, 2, 0)
    im = Image.fromarray((img.clamp(0, 1) * 255).byte().cpu().numpy())
    g = ImageDraw.Draw(im)
    s = w / BOX
    cx0 = mid[0].item() * math.cos(a) + mid[1].item() * math.sin(a)
    q = lambda X, Z: ((X - cx0) * s + w / 2, (LOW[2] + BOX - Z) * s)
    g.line([q(-1, 0.75), q(-1, 1.20), q(-0.91, 1.22), q(-0.91, RIM), q(0.91, RIM), q(0.91, 1.22), q(1, 1.20), q(1, 0.75)], fill=(120, 60, 60))
    (cx, cy, cz), _, lean, roll = cap_pose(t)
    cl, sl, cr, sr = math.cos(lean), math.sin(lean), math.cos(roll), math.sin(roll)
    M = ((cr, 0, sr), (sl * sr, cl, -sl * cr), (-cl * sr, sl, cl * cr))
    for zz in (UNDER, OVER):
        ring = []
        for b in range(49):
            v = (math.cos(b * math.pi / 24), math.sin(b * math.pi / 24), zz)
            p = [c + sum(M[r][k] * v[k] for k in range(3)) for r, c in enumerate((cx, cy, cz))]
            ring.append(q(p[0] * math.cos(a) + p[1] * math.sin(a), p[2]))
        g.line(ring, fill=(70, 70, 80), width=2)
    return im


def main():
    mode = sys.argv[1]
    if mode == "seeds":
        from PIL import Image

        picks = [int(q) for q in sys.argv[3:]]
        sheet = Image.new("RGB", (4 * 404, len(picks) * 404), "white")
        for r, pick in enumerate(picks):

            def look(i, P, t):
                if i == round(FREEZE * RATE):
                    for c, v in enumerate((0, 90, 180, 270)):
                        sheet.paste(picture(P, v, t, 400, 240), (c * 404, r * 404))

            simulate(144, 4_000_000, look, seed=pick, until=FREEZE)
        sheet.save(sys.argv[2], quality=92)
    elif mode == "preview":
        from PIL import Image

        rows = []
        styles = [eval(f"dict({q})") for q in sys.argv[4:]] or [{}]
        for style in styles:
            tiles, views = [], []

            def look(i, P, t):
                if i in (7, 13, round(FREEZE * RATE), 40):
                    tiles.append(picture(P, 0, t, 520))
                if i == round(FREEZE * RATE):
                    views.extend(picture(P, v, t, 520) for v in (90, 180, 270))

            simulate(int(sys.argv[3]) if len(sys.argv) > 3 else 192, 6_000_000, look, **style)
            rows.append([tiles[0], tiles[1], tiles[2], tiles[3], *views])
        sheet = Image.new("RGB", (4 * 524, 2 * len(rows) * 524), "white")
        for r, row in enumerate(rows):
            for i, im in enumerate(row):
                sheet.paste(im, ((i % 4) * 524, (2 * r + i // 4) * 524))
        sheet.save(sys.argv[2], quality=93)
    elif mode in ("cache", "freeze"):
        import torch

        # `freeze <folder> <seed> [dust=.2,jitter=.02]` writes only the frozen moment, for look tests
        folder, seed, until = (CACHE, SEED, None) if mode == "cache" else (Path(sys.argv[2]), int(sys.argv[3]), FREEZE)
        style = eval(f"dict({sys.argv[4]})") if mode == "freeze" and len(sys.argv) > 4 else {}
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("grains_*.ply"):
            old.unlink()

        def write(i, P, t):
            if until and i != round(FREEZE * RATE):
                return
            q = ((P - torch.tensor(CORNER, device=P.device)) / SPAN * 65535).round().clamp(0, 65535).to(torch.int32).cpu().numpy().astype("<u2")
            head = f"ply\nformat binary_little_endian 1.0\nelement vertex {len(q)}\nproperty ushort x\nproperty ushort y\nproperty ushort z\nend_header\n"
            with open(folder / f"grains_{i:04}.ply", "wb") as f:
                f.write(head.encode())
                q.tofile(f)
            if i == round(FREEZE * RATE):
                picture(P, 0, t, 900).save(folder / "freeze.jpg", quality=93)

        simulate(CELLS, GRAINS, write, seed=seed, until=until, **style)


if __name__ == "__main__":
    main()
