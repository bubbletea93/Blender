"""Portrait (9:16) cut of scenes/superstar_008_astro_boy_abstract_flight.blend at 30 fps for Instagram.

The flight is animated at 24 fps (keys, the jet-flame drivers, the product passes, the shirt
palettes). Instagram's recommended rate is 30 fps, so the portrait scene renders at 30 fps through
Blender's time remapping (Output > Frame Range > Time Stretching: Old 100 -> New 125). Motion,
drivers and every beat keep their real-time speed; the scene simply has 1.25x as many frames, so its
frame range and markers are rescaled to match (f740 in the action is f925 in the portrait scene).
The landscape scene stays at 24 fps, like the other Superstar 008 shots. Encode the portrait frames
at 30 fps.

Idempotent: the range and markers are rescaled by the factor between the current and the target
remap, so re-running changes nothing. Build scripts that sample the scene go through
build_superstar_008_shaka_tee_pass._scene_frame(), which reads the remap.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/set_superstar_008_flight_instagram_fps.py -- [--save]
"""

import sys

import bpy

SCENE = "Abstract Flight • Portrait"
FPS = 30
SOURCE_FPS = 24
MAP_OLD, MAP_NEW = 100, round(100 * FPS / SOURCE_FPS)   # 100 -> 125


def apply():
    s = bpy.data.scenes[SCENE]
    r = s.render
    k = (MAP_NEW / MAP_OLD) / (r.frame_map_new / r.frame_map_old)
    before = {"fps": r.fps / r.fps_base, "map": (r.frame_map_old, r.frame_map_new), "range": (s.frame_start, s.frame_end)}
    if abs(k - 1.0) > 1e-9:
        start, end = s.frame_start * k, s.frame_end * k
        s.frame_start, s.frame_end = int(start), int(-(-end // 1))     # keep the whole cut
        for m in s.timeline_markers:
            m.frame = round(m.frame * k)
        s.frame_current = round(s.frame_current * k)
    r.fps, r.fps_base = FPS, 1.0
    r.frame_map_old, r.frame_map_new = MAP_OLD, MAP_NEW
    after = {"fps": r.fps, "map": (r.frame_map_old, r.frame_map_new), "range": (s.frame_start, s.frame_end),
             "seconds": round((s.frame_end - s.frame_start + 1) / FPS, 2)}
    return {"before": before, "after": after}


def main(argv):
    result = apply()
    print("INSTAGRAM FPS", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
