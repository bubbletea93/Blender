# Dip powder: style and shots

A 24-second silent film for the salon's horizontal display. It shows one real shade from each of four collections: Pyramid, OPI Powder Perfection, DND DC and MNS Gel USA. There are nine shots, 720 frames at 30 fps, each in its own `.blend`. Finished frames are 3840 × 2160, and the last frame runs into the first, so it loops.

The shots link three asset files. Change something there and every shot that uses it follows.

- [dip_powder.blend](../assets/products/dip_powder.blend): the four jars with their powder, the lights, the background gradient, the lettering's material.
- [dip_powder_motifs.blend](../assets/props/dip_powder_motifs.blend): rose, moon, prayer beads, violet, shell, turquoise, petals.
- [dip_powder_nails.blend](../assets/props/dip_powder_nails.blend): the two hands, the dish of powder, the dusting brush.

## The shades

| Jar | Number and name | Colour on screen (sRGB) | What floats with it | Where the name and colour come from |
| --- | --- | --- | --- | --- |
| Pyramid | 385 Muted Dusty Rose | 200, 150, 148 | A satin rose and its petals | Pyramid sells by number; the name is a shop's. The colour follows that shop's description, not a photo. |
| OPI | DPF009 Midnight Mantra | 62, 81, 147 | A silver moon and a ring of prayer beads | OPI's own product page and photo |
| DND DC | 003 Blue Violet | 180, 170, 206 | A violet of coloured glass | A shop's product photo; the number is also printed on the jar's gold band |
| MNS Gel USA | 082 Turquoise Tide | 0, 124, 162 | A spiral shell and turquoise stones | The name is a shop's, and its web address still says "tropical teal", so it was probably renamed. The colour matches the salon's own photo of a teal jar, which may or may not be 082. |

Measured in the picture, the powders are 0.8 to 3.4 colour steps (CIE76) from these values in their own shots and 1.5 to 4.6 in the group shots. About 2 is the smallest difference an eye can see. No two jars share a colour. Check the numbers against the jars in the salon before the film goes up.

## The style

| Part | Rule |
| --- | --- |
| Set | None. Everything hangs in the air, and nothing ever stands on anything. The jars rise, lean and swing the way the bottle does in our Lapohka shot 1. |
| Background | A mesh gradient: five neighbouring colours melting into each other in soft, slanted folds. Each brand has its own five. It keeps reshaping itself very slowly. |
| Names | The shade's name beside the jar in white, one word per line, set in at different depths. Words drop into place from the last to the first and lift away from the first to the last. Nothing else is written on screen. |
| Lettering | Stack Sans Text at weight 320, a free font (SIL Open Font License) kept in [assets/fonts](../assets/fonts). |
| Light | Large soft lamps light the powder but stay out of every reflection. The metal lids mirror neutral panels instead, so gold stays gold and silver stays silver in front of any colour. Shots 7 and 8 use those panels at half strength: at full strength they draw dark lines on nails and on the dish. |
| The one exception | When time stops in shot 6, the turquoise air turns to deep petrol so the powder stands out. |
| Clear plastic | Light may bounce 16 times. It zigzags inside a thick clear base, and with a lower limit it stops halfway and leaves a black crescent. |
| Powder | Ultrafine, dry and even. Never clumped, never wet: clumps would make the product look bad. For the same reason nothing solid floats near the burst. |
| Colour view | Khronos PBR Neutral, look None, exposure 0. |
| Movement | Slow on the labels and names, fast through the cuts. The powder shots have a fast shutter (0.15 in shot 6, 0.2 in shot 7, 0.4 elsewhere), because motion blur smears loose grains into hairs. |

The numbers live in [dip_style.py](../scripts/dip_powder/dip_style.py).

## The shots

| Shot | Frames | What happens | Into the next shot |
| --- | --- | --- | --- |
| [1 · shade library](../scenes/dip_powder_01_shade_library.blend) | 0–74 | A rose petal clears the lens. The four jars hang in the air together, each in its own colour, then shoot up and away. | The background is already the next shot's |
| [2 · Pyramid](../scenes/dip_powder_02_pyramid.blend) | 75–134 | The jar rises with a rose. *Muted Dusty Rose.* It spins away. | Same turn, same lid rim |
| [3 · OPI](../scenes/dip_powder_03_opi.blend) | 135–194 | The moon and the beads swing round. *Midnight Mantra.* | Same turn, same lid rim |
| [4 · DND DC](../scenes/dip_powder_04_dnd.blend) | 195–254 | The glass violet swings round. *Blue Violet.* | Same turn, same lid rim |
| [5 · MNS twist](../scenes/dip_powder_05_mns_twist.blend) | 255–314 | The shell and stones swing round. *Turquoise Tide.* The camera climbs over the lid as it unscrews. | The same picture, the cap still turning |
| [6 · powder burst](../scenes/dip_powder_06_powder_burst.blend) | 315–464 | The lid flies, the powder bursts and hangs still for four seconds while the camera circles it once. | Dives into the turquoise until it fills the picture |
| [7 · nail dip](../scenes/dip_powder_07_nail_dip.blend) | 465–554 | Out of the turquoise and up from a dish of powder. A nail goes in bare and comes out coated. A tap shakes loose powder off, and a brush clears the skin. | The brush sweeps across the lens |
| [8 · glossy nails](../scenes/dip_powder_08_glossy_nails.blend) | 555–629 | The same nail, finished and glossy. The camera pulls back to four nails, one in each shade. | The jars take the places of the four nails |
| [9 · line-up](../scenes/dip_powder_09_lineup.blend) | 630–719 | The jars spin upright into a row and stop one after another. Light slides across the lids. A rose petal crosses the lens. | Loops into shot 1 |

Timeline markers name the beats inside each shot.

## Changing things

- **A name:** every word is a normal text object. Click it, press Tab and type. `LINE 1`, `LINE 2` and so on set how far each word is set in, and `SHADE NAME` moves them all.
- **A background:** select the object `Mesh gradient` and open its material. The node with the same name holds the five colours, the seed (another number gives other folds) and how strong the folds are.
- **A powder colour:** in [dip_style.py](../scripts/dip_powder/dip_style.py), `POWDER` is the colour to see on screen, `PIGMENT` the slightly different base colour that gets there, and `POLISH` the same for the nails. Change them, then rebuild. Colours changed on linked materials inside a shot are lost on saving.
- **Camera:** `CAM_EYE` is where it sits, `CAM_AIM` is what it looks at, `CAM_FOCUS` is what is sharp. Leave the first and last few frames of a shot alone unless you change its neighbour too: both sides of a cut share one move.
- **A jar:** in shots 2 to 5, `FLOAT travel` lifts it, `FLOAT lean` tilts it, `JAR …` turns it and `LID …` turns the cap. In shots 1 and 9 each jar has one control, `FLOAT` and its brand, for both.
- **What circles it:** each piece has a `… orbit` control for its place round the jar and a `… arm` for its distance.
- **The dip:** move `HAND` in shot 7 and the powder makes way by itself. `Finger feeler` is the invisible stand-in it reacts to. The dish is as wide as a jar's mouth so the finger never touches it; the checks measure that. `Powder on skin`, a custom property of `Dip hand`, sets how much powder clings to the finger.
- **Burst speed:** in shot 6, open the `source_frame` curve of `SPEED_RAMP`. The slope is the speed; the flat part is the freeze. The powder, the cap and the motion blur all follow it. On frames 332 to 449 a still copy of the cloud, `BURST, frozen`, takes the place of `BURST`, because it renders more than twice as fast. If you move the freeze, move the visibility keys of both; the checks say so when they disagree.

## The powder burst

[burst_sim.py](../scripts/dip_powder/burst_sim.py) simulates 14 million separate grains with real inertia, carried by the air the jar pushes out. It writes 38 files to `cache/dip_powder_06_coral_burst/` (3 GB, not in Git; the folder keeps the name of the first version's colour). Shot 6 needs that folder. To make it again takes about 15 seconds on the RTX 4090:

```
C:\Users\danht\whisper-ui\venv\Scripts\python.exe -B scripts/dip_powder/burst_sim.py cache
```

`SEED` picks the shape of the burst, `PLUMES` its directions and speeds. The cap's flight is `cap_pose()` in the same file, so cap and powder always agree. In the shot itself, `LOOSE` in [powder_cloud.py](../scripts/dip_powder/powder_cloud.py) frays the plumes into dry, ragged powder, and `RUSH` widens the cloud when time starts again. Neither needs a new simulation.

## Rebuilding

**This overwrites the files, including anything changed by hand in Blender**, so commit first.

```
blender -b --python scripts/dip_powder/build_library.py
blender -b --python scripts/dip_powder/build_motifs.py
blender -b --python scripts/dip_powder/build_nails.py
blender -b --python scripts/dip_powder/build_shots.py -- all
blender -b --factory-startup --python scripts/dip_powder/check_shots.py
```

Name shot numbers instead of `all` to rebuild only those. The last command confirms that all nine shots share the same settings, that every cut and the loop match, that each name is spelled right, stays up long enough to read and is never covered by the jar, that the finger never touches the dish, and that exactly one powder cloud shows on every frame. Run it after hand edits too.

## Rendering

```
blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- preview
blender -b scenes/dip_powder_02_pyramid.blend --python scripts/dip_powder/render.py -- final
python scripts/dip_powder/encode.py preview
```

Render one shot at a time. On the RTX 4090 the whole film takes about 20 minutes as a preview and about two hours in 4K: 6 to 9 seconds a frame in most shots, 12 to 27 in shots 6 and 7. The graphics card also removes the noise; with `denoising_use_gpu` off, 4K takes about twice as long for the same picture. An interrupted render picks up where it stopped. Films land in `renders/dip_powder/`.

The shot files keep Blender's *Persistent Data* off on purpose. It would save about half a second per frame, but a jar can then flash black for one frame when it stops turning.

## Credits

- The hands are made from "Female Hand" by yanix, licensed CC BY 4.0. Name the author wherever the film is published.
- The lettering is Stack Sans Text, SIL Open Font License 1.1.

## How close the jars are

The jars were modelled from the salon's own photos and retailer photos, then rendered through the same camera angles and laid beside them ([match_photos.py](../scripts/dip_powder/match_photos.py)).

The MNS jar follows the teal product photo, `references/dip_powder/salon_photos/mns_06_front_teal.png`: slim clear walls (about 6% of the jar's radius), a thick clear base, a domed chrome cap and a raised silver logo. The raised M on the cap, the screw thread and the small print on the back don't show in that photo, so they come from the salon's own photos of an older jar with thicker walls and a flat cap.

Two details are on purpose. OPI really prints "PROUDRE" on its jar. The MNS logo leaves no shadow or mirror image on its powder, because both looked like a second, smudged logo.

Still open:

- OPI's lid top is assumed to be plain, because no photo shows it from above.
- The jars' sizes relative to each other are estimates. One measured diameter would settle them.
- Part of the small print on the back of the MNS jar is unreadable in the photos.

## The first version

The first film (a pink studio, a coral burst, swatch sticks, no names) is in Git at `d4e730d`. Its shots 6, 7 and 8 had other names: `06_coral_burst`, `07_powder_to_gloss` and `08_swatch_fan`.
