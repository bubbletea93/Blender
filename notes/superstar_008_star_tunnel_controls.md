# Superstar #008 · Star tunnel flight

`scenes/superstar_008_astro_boy_star_tunnel.blend` restages the motion of reference clip 95, [Star tunnel flight](../references/superstar_008/fortnite_travis_scott_astronomical/shots/shot_95_star_tunnel_flight.mp4), with the project's own jet-flight Astro Boy. The file is generated: rerun `scripts/build_superstar_008_star_tunnel.py` headless rather than hand-editing, then tune.

```
blender -b --factory-startup --python scripts/build_superstar_008_star_tunnel.py
```

The scene is `Star Tunnel • Landscape`. It runs 24 fps over frames 1–490 (20.4 s, the reference length), renders 3840 × 2160 in Cycles and writes frames to `renders/superstar_008_astro_boy_star_tunnel/frames/`.

Cycles settings: 512 adaptive samples on the OptiX GPU, with OIDN denoising. Transparent bounces are raised to 64 so the stacked additive streak cards don't clip near the vanishing point. The procedural FX objects (streaks, backdrop, superstar) have Cycles motion blur turned off: their streak length already encodes speed, and the tunnel's modulo wrap would otherwise smear streaks across the frame. The character keeps its motion blur. EEVEE settings remain in the file for quick look-dev.

## Beats (reference seconds → frames)

| Time | Frames | Beat |
|---|---|---|
| 0–1.0 s | 1–25 | Emerge from the whiteout: exposure +3.2 → 0, the core bloom collapses, the camera settles as the horizon rises |
| 1.0–9.5 s | 25–229 | Cruise: sparse streaks and violet lasers, steady hairline, soft ribbon sweeps at 2.6 s, 7.1 s and 12.6 s |
| 9.5–16.5 s | 229–397 | Accelerate: speed 170 → 360 m/s, density and core bloom ramp, violet rim pulse at 14.1–14.5 s |
| 16.5–20.4 s | 397–490 | Breakthrough: speed 360 → 900 m/s, the camera pitches up and drops, dispersion and exposure push into the whiteout |

## Superstar in place of the reference butterfly

At the vanishing point, the reference shows a butterfly with its wings spread to camera:

- **About 2–9 s:** it reads as a translucent blue, glassy shape. Its upper wings sit above the hairline and smaller lower wings below.
- **About 9.5–13.5 s:** the growing core bloom swallows it.
- **About 14–17.25 s:** it comes back as a white backlit silhouette, about 23% of frame width. Its wings flex roughly once a second, then it dissolves into the whiteout.

`Superstar | tunnel silhouette` takes only the late, white role. It uses `textures/props/screenprint_star.png`, 1,350 m out and centred on the vanishing point. It stays hidden through the cruise, so the shot opens on the tunnel alone.

| Time | Frames | Superstar |
|---|---|---|
| 0–12.5 s | 1–301 | Hidden |
| 12.5–14.5 s | 301–349 | Fades in as a white silhouette out of the core bloom |
| 14.5–18.6 s | 349–447 | Holds and drifts closer (scale 0.9 → 1.3 over 12.5–19.8 s) |
| 18.6–19.8 s | 447–476 | The breakthrough whiteout swallows it |

- The material's `Star presence` value node holds the fade. `Star whiteness` is held at 1. To bring back the reference's early blue-glass phase, key whiteness to 0 and presence on for 2–9 s; the Voronoi facets drive that look.
- The star does not copy the butterfly's wing flex: it keeps its printed proportions.
- Roll wobble is F-curve noise. The approach is keyed on `scale`.
- `STAR_SIZE`, `STAR_DIST` and `STAR_BLUR` (the soft-focus radius) are set at the top of the superstar section of the build script.

## Controls

- **Warp speed** lives on the `Warp streak field` modifier as keyed `Travel` (the integral of speed, keyed every frame) and `Speed` (which stretches each streak). To change pacing, edit `speed_profile()` and rebuild, so `Travel` stays consistent.
- **Density** and **brightness**: each streak object keys `Density` on its modifier. The material's `Streak brightness` value node holds the brightness keys.
- **Streak layers** all share one node group with different inputs:
  - `Warp streaks` is the main field.
  - `Horizon dashes` is the flat floor band.
  - `Warp lasers` are the long violet and magenta lines.
  - `Light ribbons` are the wide soft bands.
- **Keep-out box**: every layer's `Keep-out centre Z` and `Keep-out half size` stop streaks from crossing the character. Move them if the flight pose or the root height changes.
- **Horizon, core and shards**: the `Warp backdrop | horizon light` material sits on one plane 1,500 m out. Its value nodes `Horizon line`, `Horizon halo`, `Vanishing core`, `Crystal shards` and `Shard phase` are keyed.
- **Camera**: `CAM • Star tunnel` pitch and height follow the horizon heights measured from the reference (`HORIZON_TRACK`). The camera drops as it pitches up, so Astro Boy stays parked in frame. Roll and position float come from F-curve noise.
- **Character**: `Astro Boy • Jet flight` is a full library override. The `Base flight pose` track holds the pose; the `Flight gestures` track runs Course check, Slip left/right and Scissor correction. Sway, bob, bank and yaw are noise modifiers on the `Astro Boy` root.
- **Compositor**: `Star tunnel | warp grade` chains Sun Beams (aimed at the vanishing point, following the horizon track), an anamorphic 2-streak Glare, a blue-tinted Bloom, Lens Distortion (dispersion for the end glitch), Exposure and a blue Whiteout mix.

## Known gaps against the reference

- The cruise section averages about 60% of the reference's brightness, and the reference's streak floor is denser.
- The reference costume's flapping cloth has no equivalent here. The boot-jet flames carry the warm, high-frequency motion instead.
- The vanishing-point core is softer and less cyan than the reference's.
- The reference butterfly is a filled shape. The screenprint star is an outline around an inner star, so in the white phase it reads crisper and more graphic than the butterfly.
