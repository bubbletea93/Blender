"""Render one ZEN shot, frame by frame.

    blender -b scenes/zen_builder_gel_01_petal_spin.blend --python scripts/zen_builder_gel/render.py -- preview
    blender -b scenes/zen_builder_gel_01_petal_spin.blend --python scripts/zen_builder_gel/render.py -- final

preview  1280 x 720, 8-bit, 64 samples  ->  renders/<shot>/preview/frame_####.png
final    exactly as saved in the shot   ->  renders/<shot>/frames/frame_####.png
Add two numbers to render only that range: `-- preview 130 145`.

A frame is skipped when it is undamaged and newer than both the shot and the library, so an
interrupted render picks up where it stopped and an edited shot renders again. Frames are
written under a temporary name and flushed to disk before they get their final name.
"""

import os
import sys
import time

import bpy

def whole(path):
    """A power cut or crash can leave a PNG the right size but filled with zeros, so look at both ends."""
    with open(path, "rb") as f:
        head = f.read(8)
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 12))
        return head == b"\x89PNG\r\n\x1a\n" and f.read()[4:8] == b"IEND"


args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
mode = args[0] if args else "preview"
if mode not in ("preview", "final"):
    sys.exit(f"RENDER unknown mode {mode!r}: use preview or final")

scene = bpy.context.scene
r = scene.render
first, last = (int(args[1]), int(args[2])) if len(args) > 2 else (scene.frame_start, scene.frame_end)

prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == kind
        scene.cycles.device = "GPU"
        break

shot = bpy.data.filepath
root = os.path.dirname(os.path.dirname(shot))
stem = os.path.splitext(os.path.basename(shot))[0]
library = os.path.join(root, "assets", "products", "zen_builder_gel.blend")
out = os.path.join(root, "renders", stem, "preview" if mode == "preview" else "frames")
os.makedirs(out, exist_ok=True)
if mode == "preview":
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
    r.image_settings.color_depth = "8"
    scene.cycles.samples = 64
    scene.cycles.adaptive_threshold = 0.02
newest = max(os.path.getmtime(shot), os.path.getmtime(library))

done, began = 0, time.time()
for frame in range(first, last + 1):
    path = os.path.join(out, f"frame_{frame:04}.png")
    if os.path.exists(path) and os.path.getmtime(path) > newest and whole(path):
        continue
    part = os.path.join(out, f"part_{frame:04}.png")
    scene.frame_set(frame)
    r.filepath = part
    bpy.ops.render.render(write_still=True)
    with open(part, "r+b") as f:
        os.fsync(f.fileno())
    os.replace(part, path)
    done += 1
print(f"RENDER DONE {stem} {mode} {first}-{last}: {done} new, {last - first + 1 - done} kept, {time.time() - began:.0f} s")
