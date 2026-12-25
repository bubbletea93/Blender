"""Check that the six ZEN shots still share one style and cut together.

    blender -b --factory-startup --python scripts/zen_builder_gel/check_shots.py

Opens every shot read-only and reports anything that drifted: render and colour settings,
frame ranges, links, local copies of shared assets, speed-ramp drivers and the camera on
both sides of each cut. Exits with an error if something is wrong.
"""

import os
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zen_style as z  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scenes = Path(args[0]) if args else z.SCENES          # another folder can be checked by naming it

problems = []
SETTINGS = [
    "render.engine", "render.resolution_x", "render.resolution_y", "render.resolution_percentage", "render.fps", "render.fps_base",
    "render.image_settings.file_format", "render.image_settings.color_mode", "render.image_settings.color_depth",
    "render.use_motion_blur", "render.motion_blur_shutter", "cycles.samples", "cycles.adaptive_threshold", "cycles.use_denoising",
    "cycles.sample_clamp_indirect", "view_settings.view_transform", "view_settings.look", "view_settings.exposure", "view_settings.gamma",
    "unit_settings.scale_length",
]


def fail(shot, text):
    problems.append(text)
    print(f"  FAIL shot {shot}: {text}")


def settings(sc):
    out = {}
    for path in SETTINGS:
        v = sc.path_resolve(path)
        out[path] = round(v, 5) if isinstance(v, float) else v
    return out


def curves(ad):
    """Every F-curve that an ID's own action holds."""
    act = ad.action if ad else None
    for layer in act.layers if act else ():
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            yield from bag.fcurves if bag else ()


def view(cam, anchor):
    """What the camera sees at this frame, relative to the jar if one is given."""
    m = cam.matrix_world.copy()
    if anchor:
        m.translation -= anchor.matrix_world.translation
    return [x for row in m for x in row] + [cam.data.lens]


bpy.ops.wm.read_factory_settings(use_empty=True)
z.apply_style(bpy.context.scene)
want = settings(bpy.context.scene)
ends, after = {}, 0
for n, (slug, first, last) in z.SHOTS.items():
    path = scenes / z.shot_path(n).name
    if not path.exists():
        fail(n, f"{path.name} is missing")
        continue
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    sc = bpy.context.scene
    for k, v in settings(sc).items():
        if v != want[k]:
            fail(n, f"{k} is {v!r}, the style says {want[k]!r}")
    if (sc.frame_start, sc.frame_end) != (first, last) or first != after:
        fail(n, f"frames {sc.frame_start}-{sc.frame_end}, expected {first}-{last} following on from {after}")
    after = last + 1
    if sc.render.filepath.replace("\\", "/") != f"//../renders/{path.stem}/frames/frame_":
        fail(n, f"renders to {sc.render.filepath}")

    # links: one library, relative, present, and nothing shared copied into the shot
    for lib in bpy.data.libraries:
        if not lib.filepath.startswith("//"):
            fail(n, f"library path is not relative: {lib.filepath}")
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            fail(n, f"library not found: {lib.filepath}")
        if os.path.basename(lib.filepath) != z.LIBRARY.name and lib.parent is None:
            fail(n, f"unexpected library {lib.filepath}")
    for kind in ("objects", "collections", "materials", "meshes", "worlds", "lights", "node_groups"):
        for x in getattr(bpy.data, kind):
            if x.is_missing:
                fail(n, f"{kind}: {x.name} is missing from the library")
    for x in [*bpy.data.materials, *bpy.data.worlds, *bpy.data.lights, *bpy.data.images]:
        if x.library is None and x.users and x.name not in ("Render Result", "Viewer Node"):
            fail(n, f"{x.name} is a local copy; the shared one lives in the library")
    names = {c.name for c in sc.collection.children if c.library}
    if not {"ZEN_sweep", "ZEN_light_wide" if n in z.WIDE else "ZEN_light"} <= names or not (sc.world and sc.world.library):
        fail(n, "the shared paper, light or world is not linked in")

    # timing: the ramp plays forward, and every subject channel reads it
    ramp, driven, broken = bpy.data.objects.get("SPEED_RAMP"), 0, 0
    if ramp is None:
        fail(n, "SPEED_RAMP is missing")
    else:
        curve = next(iter(curves(ramp.animation_data)))
        speed = [curve.evaluate(f + 1) - curve.evaluate(f) for f in range(first, last)]
        if min(speed) < -1e-4:
            fail(n, "SPEED_RAMP runs backwards")
        for owner in [*(o for o in bpy.data.objects if o.library is None), *(k for k in bpy.data.shape_keys if k.library is None)]:
            for fc in owner.animation_data.drivers if owner.animation_data else ():
                driven += 1
                broken += not fc.driver.is_valid or not any(t.id == ramp for v in fc.driver.variables for t in v.targets)
        if broken or not driven:
            fail(n, f"{broken} of {driven} drivers do not read SPEED_RAMP")

    jar = next((o for o in bpy.data.objects if o.name == f"JAR {z.HERO:02}"), None) if n in (5, 6) else None
    sc.frame_set(first)
    start = view(sc.camera, jar)
    sc.frame_set(last)
    ends[n] = (start, view(sc.camera, jar))
    print(f"shot {n} {slug:<11} {first:>3}-{last:<3} speed {min(speed):.2f}x to {max(speed):.2f}x, {driven} driven channels, {path.stat().st_size / 1e6:.1f} MB")

for a, b in ((1, 2), (2, 3), (3, 4), (5, 6)):         # 4 to 5 cuts from a drop to a nail, on purpose
    if a in ends and b in ends:
        gap = max(abs(x - y) for x, y in zip(ends[a][1], ends[b][0]))
        if gap > 2e-3:
            fail(b, f"the camera jumps at the cut from shot {a} (by {gap:.3f})")
for extra in sorted(scenes.glob("zen_builder_gel*")):
    if extra.name not in {z.shot_path(n).name for n in z.SHOTS}:
        fail("-", f"extra file {extra.name}: keep one .blend per shot, Git holds the history")
print("CHECK", f"{len(problems)} problem(s)" if problems else "OK: six shots, one style, every cut lines up")
sys.exit(1 if problems else 0)
