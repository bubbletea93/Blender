"""Render one dip-powder shot, frame by frame.

    blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- preview
    blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- final
    blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- still 88 108 134

draft    640 x 360, 8-bit, 16 samples   ->  renders/<shot>/draft/frame_####.png     (for judging motion)
preview  1280 x 720, 8-bit, 48 samples  ->  renders/<shot>/preview/frame_####.png
final    exactly as saved in the shot   ->  renders/<shot>/frames/frame_####.png
still    960 x 540, the frames listed   ->  renders/dip_powder_stills/<shot>_####.png
Add two numbers after draft, preview or final to render only that range.

A frame is skipped when it is undamaged and newer than the shot and everything it links, so an interrupted
render picks up where it stopped and an edited shot renders again. Frames are written under a temporary
name and flushed to disk before they get their final name.
"""

import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d


def whole(path):
    """A power cut or crash can leave a PNG the right size but filled with zeros, so look at both ends."""
    with open(path, "rb") as f:
        head = f.read(8)
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 12))
        return head == b"\x89PNG\r\n\x1a\n" and f.read()[4:8] == b"IEND"


args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["preview"]
mode, numbers = args[0], [int(a) for a in args[1:]]
scene = bpy.context.scene
r = scene.render
d.use_gpu(scene)
shot = bpy.data.filepath
stem = os.path.splitext(os.path.basename(shot))[0]
renders = os.path.join(str(d.REPO), "renders")
frames = range(numbers[0], numbers[1] + 1) if len(numbers) > 1 else range(scene.frame_start, scene.frame_end + 1)
if mode == "still":
    frames, out = numbers, os.path.join(renders, "dip_powder_stills")
    r.resolution_x, r.resolution_y, scene.cycles.samples, scene.cycles.adaptive_threshold = 960, 540, 48, 0.03
elif mode == "draft":
    out = os.path.join(renders, stem, "draft")
    r.resolution_x, r.resolution_y, scene.cycles.samples, scene.cycles.adaptive_threshold = 640, 360, 16, 0.08
elif mode == "preview":
    out = os.path.join(renders, stem, "preview")
    r.resolution_x, r.resolution_y, scene.cycles.samples, scene.cycles.adaptive_threshold = 1280, 720, 48, 0.03
elif mode == "final":
    out = os.path.join(renders, stem, "frames")
else:
    sys.exit(f"RENDER unknown mode {mode!r}: use draft, preview, final or still")
if mode != "final":
    r.image_settings.color_depth = "8"
os.makedirs(out, exist_ok=True)
newest = max(os.path.getmtime(p) for p in (shot, *map(str, d.linked(int(stem.split("_")[2])))))
done, began = 0, time.time()
for frame in frames:
    name = f"{stem}_{frame:04}.png" if mode == "still" else f"frame_{frame:04}.png"
    path, part = os.path.join(out, name), os.path.join(out, "part_" + name)
    if mode != "still" and os.path.exists(path) and os.path.getmtime(path) > newest and whole(path):
        continue
    scene.frame_set(frame)
    r.filepath = part
    bpy.ops.render.render(write_still=True)
    with open(part, "r+b") as f:
        os.fsync(f.fileno())
    os.replace(part, path)
    done += 1
print(f"RENDER DONE {stem} {mode}: {done} new, {len(frames) - done} kept, {time.time() - began:.0f} s", flush=True)
