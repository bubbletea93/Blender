# ZEN builder gel: style and shots

A 21-second salon film for ZEN Japanese builder gel. It uses the black jar and shade #06, Yoshino Cherry. There are six shots, 630 frames at 30 fps, each in its own `.blend`. The finished frames are 3840 × 2160.

Every shot links one library, [zen_builder_gel.blend](../assets/products/zen_builder_gel.blend), which holds the jar, the twelve shades, the brush, the hand, the flowers, the paper set and the lights. Change something there and all six shots follow.

## The style

Taken from the brand's own product photos. Keep these the same in every shot.

| Part | Rule |
| --- | --- |
| Set | Ivory and blush paper meeting on a 60° diagonal. Nothing else in the background except magnolia. |
| Light | Hard, warm morning sun from the front left, with a soft fill. Magnolia branches between the sun and the set cast slow, swaying shadows. Their petals let some light through, so overlaps show, and nearer branches draw sharper shadows. Shot 4 uses `ZEN_light_wide`: the cool edge light stands outside the wider set and one more branch comes in from the left. Shot 6 uses `ZEN_light_rows`: the same without the far branch, which would shade the hero jar at the cut. |
| Highlight | A 3 × 2 paper window reflected in everything glossy. This is what makes the gel look wet. |
| Colour | Black lacquer, copper foil, coral gel. The gel is the most saturated thing in frame. |
| Gel | Milky and glossy. Thick gel in the jar scatters light. Thin coats and small drops do not, because their edges turn grey. |
| Colour view | Khronos PBR Neutral, look None, exposure 0. AgX turned the ivory paper grey. |
| Lenses | 34 to 78 mm with a shallow focus. The f-stop numbers look tiny because 1 Blender unit is 2 cm. |
| Movement | Fast in, slow through the interesting part, fast out. The camera keeps drifting through the slow parts. |
| Cuts | Circle to circle: lid, gel pool, drop, bead on the nail, gel pool, collection. |

The numbers live in [zen_style.py](../scripts/zen_builder_gel/zen_style.py). Shade colours were measured from the brand's jar and swatch photos.

## The shots

| Shot | Frames | What happens | Reference |
| --- | --- | --- | --- |
| [1 · petal spin](../scenes/zen_builder_gel_01_petal_spin.blend) | 0–89 | A magnolia bud unfolds, outer petals first, then bursts open on the jar. It hangs in slow motion with the lid readable, then spins down and lands. | A, Lapohka |
| [2 · gel nudge](../scenes/zen_builder_gel_02_gel_nudge.blend) | 90–149 | Clear, bubbly beads of gel flood in and tip the jar. The lid spins off past the camera. | E |
| [3 · brush lift](../scenes/zen_builder_gel_03_brush_lift.blend) | 150–254 | The brush dips and pulls a ribbon that thins and snaps. The gel levels itself. | B, using the new B1 clip |
| [4 · tones](../scenes/zen_builder_gel_04_tones.blend) | 255–344 | Twelve drops, one per shade, land around the jar and wobble. The camera dives to #06. | C |
| [5 · nail](../scenes/zen_builder_gel_05_nail.blend) | 345–494 | A brush nudges a bead up to the cuticle, works it side to side and strokes it to the tip. The gel thread snaps, the coat levels, the hand turns slightly and the camera travels to the open jar. | G |
| [6 · collection](../scenes/zen_builder_gel_06_collection.blend) | 495–629 | A wave of lids lifts off. All twelve shades and names hold from frame 547 while magnolia petals drift down around them. | F |

Timeline markers name the beats inside each shot.

## Changing the timing

Each shot has one object called `SPEED_RAMP`. Open its `source_frame` curve in the Graph Editor. **The slope is the speed**: steep is fast, shallow is slow motion. Everything the subject does follows that curve. The camera does not, so its move stays smooth while the action changes speed.

| Shot | Slowest | Fastest |
| --- | --- | --- |
| 1 | 0.15× or more while the jar hangs | 3.4× as it drops |
| 2 | 0.4× as the jar tips | 3.2× as the lid flies off |
| 3 | 0.2× before the ribbon snaps | 2.5× into the dip |
| 4 | nearly still as the drops settle | 2.9× into the dive |
| 5 | 0.4× as the brush reaches the cuticle | 1.1× |
| 6 | 0.1× as the lids hang in the air | 1.9× as the last lids land |

## Changing the camera

- `CAM_EYE` is where the camera sits, `CAM_AIM` is what it looks at, and `CAM_FOCUS` is what is sharp.
- Lens and f-stop are keyed on the camera itself. Roll is the camera's own Z rotation.
- Leave the first and last few frames of a shot alone unless you change its neighbour too. The framing on both sides of a cut is shared: see `CUT_1_2` and the others at the top of [build_shots.py](../scripts/zen_builder_gel/build_shots.py).

## What to edit in each shot

| Shot | Objects | Notes |
| --- | --- | --- |
| 1 | `JAR 06`, `BLOOM INNER 1–6`, `BLOOM OUTER 1–6`, `LOOSE PETAL 1–10` | The petal shapes are shape keys, so they need no cache. |
| 2 | `BEAD 01–32`, `JAR 06`, `LID 06` | Beads flatten against each other through Geometry Nodes. Move or scale a bead and the contact follows. The jar's tilt comes from a small physics simulation in [bead_sim.py](../scripts/zen_builder_gel/bead_sim.py). |
| 3 | `BRUSH`, `GEL 06 / ribbon` | The ribbon is generated by [gel_ribbon.py](../scripts/zen_builder_gel/gel_ribbon.py). Where the gel stops among the hairs comes from [bristles.py](../scripts/zen_builder_gel/bristles.py). `SNAP` sets when it parts and `PINCH` sets where. |
| 4 | `DROP 01–12` | `OVAL` sets the ring. Every drop keeps the same volume as it wobbles. |
| 5 | `HAND`, `BRUSH`, `GEL 06 / on the nail`, `GEL 06 / last thread` | [nail_coat.py](../scripts/zen_builder_gel/nail_coat.py) simulates the gel as a thin film that the brush pushes about. `TIP` is the brush's path and `PRESS` bends its hair. Change either and rebuild; moving the brush by hand does not move the gel. |
| 6 | `JAR 01–12`, `LID 01–12`, `FALLEN PETAL 01–14`, `DRIFTING PETAL 1–7` | The wave starts at #06 and spreads by distance. Drifting petals come in over the edges, so they never cross a name. |

LiquiGen was not needed. The gel is hand-shaped geometry, so it loads instantly, has no cache and stays editable.

## Rebuilding

The library and shots can be rebuilt from the scripts. **This overwrites the files, including anything changed by hand in Blender**, so commit first.

```
blender -b --factory-startup --python scripts/zen_builder_gel/build_library.py
blender -b --factory-startup --python scripts/zen_builder_gel/build_shots.py -- 1 2 3 4 5 6
blender -b --factory-startup --python scripts/zen_builder_gel/check_shots.py
```

- The last command confirms that all six shots share the same settings, links and cut framing. Run it after hand edits too.
- To rebuild one shot, name only that number.
- To star another shade, change `HERO` in `zen_style.py` and rebuild everything.
- Keep one `.blend` per shot. Git holds the history.

## Rendering

```
blender -b scenes/zen_builder_gel_03_brush_lift.blend --python scripts/zen_builder_gel/render.py -- preview
blender -b scenes/zen_builder_gel_03_brush_lift.blend --python scripts/zen_builder_gel/render.py -- final
```

- `preview` is 1280 × 720 with 64 samples and goes to `renders/<shot>/preview/`.
- `final` is 3840 × 2160, 16-bit PNG with 256 samples and goes to `renders/<shot>/frames/`.
- Frames that are already up to date are skipped, so a stopped render picks up where it left off. Frames damaged by a crash are rendered again.

Then join the six shots into one film, with ordinary Python:

```
python scripts/zen_builder_gel/encode.py preview
python scripts/zen_builder_gel/encode.py final
```

It writes an MP4 to `renders/zen_builder_gel/`, and stops if a frame is missing, damaged or out of date.

## Credit that must appear

The hand is a real 3D scan under CC Attribution. Commercial use is fine, but the author must be credited wherever the film is published, for example in the post or video description:

> Hand model: "Female Hand" by yanix (sketchfab.com), CC BY 4.0, modified.

Details are in [provenance.json](../assets/props/community/female_hand_scan/provenance.json). The nails and skin material are built by [hand.py](../scripts/zen_builder_gel/hand.py).

## Stand-ins to replace

- **Label artwork.** The lid prints and side label were rebuilt from the brand's public product photos. They hold up in the preview, but the lid textures are only 1024 pixels wide. For the final render, ask the brand for print files and save them over the images in [textures/products/zen_builder_gel](../textures/products/zen_builder_gel). The alpha channel marks the copper foil.
- **Side label.** The front text is reset in similar fonts and the flowers are traced from two photos. A narrow strip at the back is plain black because no photo shows it.
- **The gel's behaviour.** The stretch, snap and levelling follow reference videos of another brand's gel. Compare them with the real product before calling it accurate.
