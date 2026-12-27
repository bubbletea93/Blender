# Dip powder: style and shots

A 24-second silent film for the salon's horizontal display. It shows four collections: Pyramid, OPI Powder Perfection, DND DC and MNS Gel USA. There are nine shots, 720 frames at 30 fps, each in its own `.blend`. Finished frames are 3840 × 2160, and the last frame runs into the first, so it loops.

Every shot links one library, [dip_powder.blend](../assets/products/dip_powder.blend), which holds the four jars, the swatch tips, the studio and the lights. Change something there and all nine shots follow.

## The style

| Part | Rule |
| --- | --- |
| Set | A seamless blush studio with a satin finish. Shots 5 and 6 use the same studio closed into a circle, matte, so the camera can go all the way round. |
| Light | Late sun through a paned window, drawn as soft diagonal bars, plus softboxes left and right. One moving strip of light per shot glides across the lids. |
| Metal | Gold stays gold and silver stays silver. In a pink room a mirror-bright cap would turn pink, so the jars stand among neutral flats with soft dark bands that only reflections see. They fade out before the burst, where the cap mirrors the room again. |
| Clear plastic | Light may bounce 16 times. It zigzags inside a thick clear base, and with a lower limit it stops halfway and leaves a black crescent. |
| Colour | A blush room. The powders carry the colour: dusty rose, blush, violet, coral. |
| The one exception | When time stops in shot 6, the room turns from blush to berry so the coral stands out. |
| Powder | Ultrafine, dry and even. Never clumped, never wet: clumps would make the product look bad. |
| Words | None on screen. The only lettering is what is printed on the jars. |
| Colour view | Khronos PBR Neutral, look None, exposure 0. |
| Lenses | 45 to 110 mm. The f-stop numbers look tiny because 1 Blender unit is 27.5 mm, the radius of the MNS lid. |
| Movement | Slow on the labels, fast through the cuts. Loose grains stay soft or out of sight while the camera moves fast, because motion blur smears them into hairs. For the same reason the powder shots have a fast shutter: 0.15 in shot 6 and 0.2 in shot 7, instead of 0.4. |

The numbers live in [dip_style.py](../scripts/dip_powder/dip_style.py).

## The shots

| Shot | Frames | What happens | Into the next shot |
| --- | --- | --- | --- |
| [1 · shade library](../scenes/dip_powder_01_shade_library.blend) | 0–74 | A coral tip clears the lens on a field of jars, edge to edge. A reflection crosses the lids. | Pushes in on the Pyramid lid |
| [2 · Pyramid](../scenes/dip_powder_02_pyramid.blend) | 75–134 | Settles on the label, then spins away. | Same turn, same lid rim |
| [3 · OPI](../scenes/dip_powder_03_opi.blend) | 135–194 | Spins in, rests, spins on. | Same turn, same lid rim |
| [4 · DND DC](../scenes/dip_powder_04_dnd.blend) | 195–254 | The numbered band comes round and stops at the front. The camera rises over the gold lid. | Same turn, gold lid to silver lid |
| [5 · MNS twist](../scenes/dip_powder_05_mns_twist.blend) | 255–314 | Light slides across the silver M. The cap unscrews and the thread shows. | The same cap, still turning |
| [6 · coral burst](../scenes/dip_powder_06_coral_burst.blend) | 315–464 | The cap flies, the powder bursts and hangs still for four seconds while the camera circles it once. The cap hangs with its M upright to the lens. | Dives into the coral until it fills the frame |
| [7 · powder to gloss](../scenes/dip_powder_07_powder_to_gloss.blend) | 465–524 | The coral becomes a glossy tip. As the camera slows, a thin dusting of the same powder settles around it. | One continuous camera move |
| [8 · swatch fan](../scenes/dip_powder_08_swatch_fan.blend) | 525–584 | Four tips fan out, one per collection. | Tips stand where the jars will stand |
| [9 · line-up](../scenes/dip_powder_09_lineup.blend) | 585–719 | The four jars take the places of the four tips, spinning, and stop one after another with the label to the front. The camera drops to eye level and glides round them while light slides across the lids. The coral tip crosses the lens. | Loops into shot 1 |

Timeline markers name the beats inside each shot.

## Changing things

- **Camera:** `CAM_EYE` is where it sits, `CAM_AIM` is what it looks at, `CAM_FOCUS` is what is sharp. Leave the first and last few frames of a shot alone unless you change its neighbour too: both sides of a cut share one move. `MATCH …` marks the circle a cut is framed on.
- **Jar spins:** `JAR …` turns the whole jar and `LID …` turns the cap. The shared turns are in `TURN` at the top of [build_shots.py](../scripts/dip_powder/build_shots.py).
- **Burst speed:** in shot 6, open the `source_frame` curve of `SPEED_RAMP`. The slope is the speed; the flat part is the freeze. The powder, the cap and the motion blur all follow it.
- **Lid reflections:** `Neutral flats` in shots 1 to 5 and 9. Turn the object to slide the dark bands round the caps. Its custom property `amount` (0 to 1) sets how strongly they show. Keep the hollow under a clear jar above z = 0.02, where this sheet lies, or the jar's base turns grey.
- **Room colour:** the material `Room colour` in shot 6 is local to that shot.

## The powder burst

[burst_sim.py](../scripts/dip_powder/burst_sim.py) simulates 14 million separate grains with real inertia, carried by the air the jar pushes out. It writes 38 files to `cache/dip_powder_06_coral_burst/` (3 GB, not in Git). Shot 6 needs that folder. To make it again takes about 15 seconds on the RTX 4090:

```
C:\Users\danht\whisper-ui\venv\Scripts\python.exe -B scripts/dip_powder/burst_sim.py cache
```

`SEED` picks the shape of the burst, `PLUMES` its directions and speeds. The cap's flight is `cap_pose()` in the same file, so cap and powder always agree.

## Rebuilding

**This overwrites the files, including anything changed by hand in Blender**, so commit first.

```
blender -b --python scripts/dip_powder/build_library.py
blender -b --python scripts/dip_powder/build_shots.py -- all
blender -b --factory-startup --python scripts/dip_powder/check_shots.py
```

Name shot numbers instead of `all` to rebuild only those. The last command confirms that all nine shots share the same settings, links, cuts and loop. Run it after hand edits too.

## Rendering

```
blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- preview
blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- final
python scripts/dip_powder/encode.py preview
```

Render one shot at a time. A 4K frame takes 16 to 32 seconds on the RTX 4090, so the whole film needs about four and a half hours and 22 GB of disk space. An interrupted render picks up where it stopped. Films land in `renders/dip_powder/`.

The shot files keep Blender's *Persistent Data* off on purpose. It would save about half a second per frame, but a jar can then flash black for one frame when it stops turning.

## How close the jars are

The jars were modelled from the salon's own photos and retailer photos, then rendered through the same camera angles and laid beside them ([match_photos.py](../scripts/dip_powder/match_photos.py)).

The MNS jar follows the teal product photo, `references/dip_powder/salon_photos/mns_06_front_teal.png`: slim clear walls (about 6% of the jar's radius), a thick clear base, a domed chrome cap and a raised silver logo. The raised M on the cap, the screw thread and the small print on the back don't show in that photo, so they come from the salon's own photos of an older jar with thicker walls and a flat cap.

Two details are on purpose. OPI really prints "PROUDRE" on its jar. The MNS logo leaves no shadow or mirror image on its powder, because both looked like a second, smudged logo.

Still open:

- OPI's lid top is assumed to be plain, because no photo shows it from above.
- The jars' sizes relative to each other are estimates. One measured diameter would settle them.
- Part of the small print on the back of the MNS jar is unreadable in the photos.
