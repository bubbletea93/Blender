"""Reshape the rings of the Superstar #008 shirt print.

The tee (assets/products/superstar_008_shaka_wear_cropped_tee.blend) prints
textures/props/superstar_shirt_print_ink.png. This script rebuilds that file
from the untouched flight artwork, textures/props/superstar_aperture_ink.png,
by moving the sprayed edges of the two white rings. Edges are shifted, not
dilated, so the spray grain is kept.

Run with the system Python (Blender's Python has no SciPy):
    C:/Python314/python.exe scripts/reshape_superstar_middle_ring.py --widen-gap 9 --thicken -12 --outer-thicken -13

    --widen-gap N      px wider gap between the outer and middle ring
                       (the middle ring's outside edge moves N px inward)
    --thicken N        px thicker middle ring, grown into the hollow centre
                       (negative = thinner); the gap is not affected
    --outer-thicken N  px thicker outer ring, grown on its outside edge
                       (negative = thinner); the gap is not affected

All values are px on the 1000 px artwork and always start from the original:
outer ring ~65 px thick, middle ring ~49 px, gap ~31 px, hollow centre ~93 px
of room. Keep widen-gap + thicken well under ~60 or the hollow star's points
get stubby.

Then in Blender (tee file open): Image Editor -> pick "Superstar | Shirt print ink"
-> Image > Reload (Alt+R).
"""

import argparse
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(REPO, "textures", "props", "superstar_aperture_ink.png")
DST = os.path.join(REPO, "textures", "props", "superstar_shirt_print_ink.png")


def regions(alpha):
    """Outer ring, middle ring, and the background around them: outside, gap, hollow centre."""
    core = ndi.gaussian_filter(alpha, 4) > 0.45
    lab, _ = ndi.label(core)
    outer_id, mid_id = np.argsort(np.bincount(lab.ravel())[1:])[::-1][:2] + 1
    bl, bn = ndi.label(~core)
    border = set(np.unique(np.concatenate([bl[0], bl[-1], bl[:, 0], bl[:, -1]]))) - {0}
    enclosed = sorted((int((bl == i).sum()), i) for i in range(1, bn + 1) if i not in border)
    return {
        "outer": lab == outer_id,
        "mid": lab == mid_id,
        "outside": np.isin(bl, list(border)),
        "gap": bl == enclosed[-1][1],
        "hollow": bl == enclosed[0][1],
    }


def measure(alpha, ref):
    core = ndi.gaussian_filter(alpha, 4) > 0.45
    lab, _ = ndi.label(core)
    mid = lab == np.bincount(lab[ref["mid"] & core]).argmax()
    outer = lab == np.bincount(lab[ref["outer"] & core]).argmax()

    def thick(m):
        return 2 * np.percentile(ndi.distance_transform_edt(m)[m], 97)

    hollow = ndi.binary_fill_holes(mid) & ~mid
    return {
        "outer ring thickness": thick(outer),
        "middle ring thickness": thick(mid),
        "gap between rings": ndi.distance_transform_edt(~outer)[mid].min(),
        "hollow centre room": ndi.distance_transform_edt(hollow).max(),
    }


def reshape(alpha, edges):
    """edges: {(ring, region): px}. Positive moves that edge of the ring out into the region
    (ring grows), negative moves it back into the ring (ring shrinks)."""
    r = regions(alpha)
    h, w = alpha.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = {k: ndi.distance_transform_edt(~v) for k, v in r.items()}

    def toward(name):
        """Unit vector from each pixel to the nearest pixel of region `name`."""
        _, (iy, ix) = ndi.distance_transform_edt(~r[name], return_indices=True)
        vy, vx = iy - yy, ix - xx
        ln = np.hypot(vy, vx)
        ln = np.where(ln < 1e-6, 1, ln)
        return vy / ln, vx / ln

    own = {"outer": dist["outer"] < dist["mid"]}
    own["mid"] = ~own["outer"]
    sides = {"outer": ("outside", "gap"), "mid": ("gap", "hollow")}
    result = np.zeros_like(alpha)
    for ring, (side_a, side_b) in sides.items():
        ink = np.where(own[ring], alpha, 0)
        new = ink.copy()
        ty, tx = toward(ring)
        for side in (side_a, side_b):
            s = edges.get((ring, side), 0)
            if not s:
                continue
            other = side_b if side == side_a else side_a
            ry, rx = toward(side)
            in_core = r[ring] & (dist[side] <= dist[other])      # ring pixels nearer this edge
            band = r[side] | in_core
            # outward normal across this edge: away from the ring in the background, toward it in the ring
            ny, nx = np.where(r[ring], ry, -ty), np.where(r[ring], rx, -tx)
            moved = ndi.map_coordinates(ink, [yy - ny * s, xx - nx * s], order=1, mode="constant")
            new[band] = (np.maximum(ink, moved) if s > 0 else moved)[band]
        result = np.maximum(result, new)
    return result, r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--widen-gap", type=float, default=9, help="px wider gap between outer and middle ring")
    ap.add_argument("--thicken", type=float, default=-12, help="px thicker middle ring (negative = thinner)")
    ap.add_argument("--outer-thicken", type=float, default=-13, help="px thicker outer ring (negative = thinner)")
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--dst", default=DST)
    args = ap.parse_args()

    rgba = np.array(Image.open(args.src).convert("RGBA")).astype(np.float32) / 255
    before = rgba[..., 3].copy()
    after, ref = reshape(before, {
        ("outer", "outside"): args.outer_thicken,
        ("mid", "gap"): -args.widen_gap,
        ("mid", "hollow"): args.thicken + args.widen_gap,
    })
    rgba[..., 3] = after
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(args.dst)

    m0, m1 = measure(before, ref), measure(after, ref)
    print(f"wrote {os.path.relpath(args.dst, REPO)}")
    for k in m0:
        print(f"  {k:24s} {m0[k]:5.1f} px -> {m1[k]:5.1f} px")


if __name__ == "__main__":
    main()
