"""Find the base colour that makes a powder show its true shade in one shot.

    blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/match_shade.py -- 4

The objects round a jar colour its light, so the same powder looks different in every shot. This renders a small picture,
compares the powder in it with POWDER in dip_style.py, corrects the base colour and tries again. Copy the last
base colours into PIGMENT_IN and rebuild the shot. The number is how often to correct; 0 only measures. Saves nothing.
"""

import os
import sys
import tempfile

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d

SIZE = (960, 540)
# The frame to look at, and where in it the powder is: left, top, right, bottom. For the two pale shades that is the jar's whole
# front, because reflections soon make them look grey or brown; for the two dark ones it is a patch free of print and reflections.
PATCH = {
    1: (40, {"OPI": (112, 175, 126, 205), "Pyramid": (290, 368, 435, 412), "DND": (525, 165, 678, 200), "MNS": (735, 365, 780, 400)}),
    2: (106, {"Pyramid": (330, 262, 505, 309)}),
    3: (160, {"OPI": (461, 285, 484, 322)}),
    4: (227, {"DND": (320, 252, 510, 318)}),
    5: (277, {"MNS": (480, 255, 517, 322)}),
    6: (345, {"MNS": (484, 450, 540, 480)}),
    9: (684, {"Pyramid": (100, 272, 235, 330), "OPI": (305, 265, 332, 305), "DND": (515, 268, 668, 335), "MNS": (725, 265, 768, 320)}),
}


def lab(rgb):
    """sRGB 0-255 to CIE L*a*b*, in which 2 is about the smallest difference an eye can see."""
    x = np.array(d.linear(rgb)) @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]]) / (0.9505, 1.0, 1.089)
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.array((116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])))


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return tuple(int(round(v)) for v in np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055) * 255)


def tone(area, brand):
    """The powder's colour in a part of the picture. The two pale shades carry dark print, so their darkest third is left out."""
    px = area.reshape(-1, 3)
    light = px.sum(1)
    return np.median(px[light >= np.percentile(light, 35 if brand in ("Pyramid", "DND") else 0)], 0)


def paint(brand):
    """The colour socket of this shot's own powder, or None when the shot uses the jar file's."""
    m = bpy.data.materials.get(f"JAR {brand} powder, true shade here")
    if not m:
        return None
    m.node_tree.animation_data_clear()                      # in shot 6 the colour moves with the light: keep what it is on this frame
    return next(n for n in m.node_tree.nodes if n.type == "VECT_MATH").inputs[0]


def picture(path):
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = np.array(im.pixels[:], np.float32).reshape(SIZE[1], SIZE[0], 4)[::-1, :, :3] * 255
    bpy.data.images.remove(im)
    return px


def main():
    rest = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rounds, sc = int(rest[0]) if rest else 4, bpy.context.scene
    shot = int(sc.name.split("_")[1])
    frame, patches = PATCH[shot]
    d.use_gpu(sc)
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = *SIZE, 100
    r.image_settings.color_depth = "8"                      # 16-bit files would be read back as linear
    sc.cycles.samples = 48
    r.filepath = os.path.join(tempfile.gettempdir(), f"dip_shade_{shot}.png")
    sc.frame_set(frame)
    paints = {b: paint(b) for b in patches}
    for i in range(rounds + 1):
        px = picture(r.filepath)
        for b, (x0, y0, x1, y1) in patches.items():
            seen, want, p = tone(px[y0:y1, x0:x1], b), d.POWDER[b], paints[b]
            base = f"base {srgb(p.default_value)}" if p else "base from the jar file"
            print(f"SHADE shot {shot} {b:8} {base}: seen {tuple(int(round(v)) for v in seen)}, wanted {want}, {np.linalg.norm(lab(seen) - lab(want)):.1f} steps apart", flush=True)
            if p and i < rounds:
                k = np.maximum(d.linear(want), 0.004) / np.maximum(d.linear(seen), 0.004)
                p.default_value = tuple(np.clip(np.array(p.default_value) * np.clip(k, 0.4, 2.0), 0.0005, 0.9))
    os.remove(r.filepath)


main()
