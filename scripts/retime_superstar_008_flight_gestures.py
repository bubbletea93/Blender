"""Re-time Astro Boy's flight gestures for the trimmed cut of scenes/superstar_008_astro_boy_abstract_flight.blend.

Danh (2026-12-02) trimmed the flight to start just before the first ringer pass (Landscape f648,
Portrait f810 = animation f648) and asked for the gestures that lived in the cut opening (Course check,
Slip left, Slip right, Scissor correction, all from assets/characters/animations/astro_boy_flight_actions.blend)
to come back into what remains, so Astro Boy has more motion of his own.

AstroBoy_Rig's "Flight gestures" NLA track (COMBINE strips over the base pose and the chase banking) is
rebuilt from f648 on per GESTURES; strips that end before the cut are kept, and the one the cut runs
through (Canopy tuck) is shortened to end before it, easing out over TUCK_EASE frames so the frames
before the cut (the seamless loop's preroll) flow into it. The later beats hold:
  * Throttle punch keeps its "Boost" / "Right fist leads" beat at f937 (action frame ~44), now at 1.1x
    instead of a 1.83x slow-motion, so the Air brake before it and a Scissor correction after it fit;
  * Slip right, Axial roll and Lunar reach ("Turn into the star", f1297) keep their frames.
The "Lead fist • upper body" track (f876-1074) is untouched. Frames are animation frames (24 fps);
the Portrait time remap maps them like everything else.

Afterwards re-run scripts/build_superstar_008_star_drifters.py: its paths keep clear of Astro Boy's
evaluated bounds, which the gestures change.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/retime_superstar_008_flight_gestures.py -- [--save]
"""

import sys

import bpy

RIG = "AstroBoy_Rig"
TRACK = "Flight gestures"
CUT = 648
TUCK_EASE = 42            # frames over which the cut-through gesture eases out before CUT
# (strip name, action, start frame, scale) from the cut on; each plays its whole action.
GESTURES = [
    ("Course check.002", "Astro Boy • Course check", 648, 1.0),        # back from the cut opening
    ("Slip left.001", "Astro Boy • Slip left", 723, 0.7),             # back from the cut opening
    ("Air brake", "Astro Boy • Air brake", 787, 1.0),
    ("Throttle punch", "Astro Boy • Throttle punch", 889, 1.1),       # boost beat stays at f937
    ("Scissor correction.001", "Astro Boy • Scissor correction", 1049, 0.75),   # back from the cut opening
    ("Slip right.002", "Astro Boy • Slip right", 1124, 0.7),
    ("Axial roll", "Astro Boy • Axial roll", 1189, 1.0),
    ("Lunar reach", "Astro Boy • Lunar reach", 1301, 1.326),
]


def retime():
    rig = bpy.data.objects[RIG]
    track = rig.animation_data.nla_tracks[TRACK]
    for s in [s for s in track.strips if s.frame_start >= CUT - 1]:
        track.strips.remove(s)
    for s in track.strips:                                   # the strip the cut runs through
        if s.frame_end >= CUT:
            s.action_frame_end = s.action_frame_start + (CUT - 1 - s.frame_start) / s.scale
            # ...eases out (S-curve influence) to nothing by the cut: the loop's preroll plays the
            # frames before CUT, and a gesture cut off mid-move snapped the pose at CUT
            s.blend_out = 0.0
            s.use_animated_influence = True
            fc = s.fcurves.find("influence")
            fc.keyframe_points.clear()
            fc.keyframe_points.add(2)
            for k, (x, y) in zip(fc.keyframe_points, ((CUT - 1 - TUCK_EASE, 1.0), (CUT - 1, 0.0))):
                k.co = (x, y)
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
            fc.update()
    for name, action_name, start, scale in GESTURES:
        action = bpy.data.actions[action_name]
        s = track.strips.new(name, start, action)
        s.blend_type = "COMBINE"
        s.extrapolation = "NOTHING"
        s.use_auto_blend = False
        s.blend_in = s.blend_out = 0.0
        s.scale = scale
    return [(s.name, round(s.frame_start), round(s.frame_end), round(s.scale, 3)) for s in track.strips
            if s.frame_end >= CUT - 100]


def main(argv):
    result = retime()
    print("FLIGHT GESTURES", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
