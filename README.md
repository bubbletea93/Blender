# Blender Project Source Control

This repository is set up for Blender project source files.

## Layout

- `scenes/` for shot files. Each shot links the assets it needs. The five Lapohka 3D Motion shots are named `gel_polish_lapohka_shot<N>_<start>_<end>.blend` and render to `renders/<same name>/frames/frame_####.png`.
  - `gel_polish_lapohka_shot1_0_82.blend` — opening, frames 0–82: rise, coral-to-green spin (cut f30), green-to-blue spin (cut f56), then the drop at f71–82. See [opening-shot timing and controls](notes/shot1_shot2_reference_motion_v002.md).
  - `gel_polish_lapohka_shot2_57_198.blend` — reference landing, frames 57–198: drop, small bounce, and settle.
  - `gel_polish_lapohka_shot3_199_284.blend` — LiquiGen liquid entry, frames 199–284. Loads the v010 clearance Alembic caches from `cache/gel_polish_lapohka_shot3_199_284/` (gitignored, 17 GB; regenerate from `gel_polish_lapohka_shot3_199_284.liquigen` + `gel_polish_lapohka_shot3_199_284_liquigen_proxy.fbx`).
  - `gel_polish_lapohka_shot4_285_375.blend` — bottle array with fine lacquer shimmer, frames 285–375.
  - `gel_polish_lapohka_shot5_376_528.blend` — finished brand collection finale, frames 376–528. The hero drops into the front row of the six-by-six, 36-shade rack, beside the user-sized sample board on a seamless mauve/lavender studio floor. The board has the Hang Pure logo, stitched leather, and 72 magnetic cat-eye samples with fine shimmer. See [Shot 5 controls and reference analysis](notes/shot5_polish_finale_reference_analysis.md) and [brand collection direction](notes/shot5_brand_collection_direction.md).
  - `zen_builder_gel_01_petal_spin.blend` to `zen_builder_gel_06_collection.blend` — the ZEN builder gel salon film, frames 0–449. See [ZEN builder gel film](#zen-builder-gel-film).
  - `gel_polish_lapohka_shot5_portrait_rack_376_528.blend` — selected mobile 9:16 version of Shot 5, 1080 × 1920 at 30 fps. The rack is presented alone with a lower, frontal camera while preserving the hero landing. See [portrait framing and verification](notes/shot5_portrait_mobile.md).
- `assets/` for reusable, linkable `.blend` files. Each top-level collection / world is marked as an asset for the Asset Browser.
  - `assets/products/gel_polish_bossa_animation.blend` — normalized, evaluated snapshot of the current product for the Bossa portrait sequence. Four shared render meshes retain the original UVs and source materials; front faces -Y and the base sits at Z0.
  - `assets/products/zen_builder_gel.blend` — everything the six ZEN shots share: jar, twelve shades and lids, brush, hand, magnolia, paper set, lights and world. Built by `scripts/zen_builder_gel/build_library.py`.
  - `assets/props/brand_collection_bottle_rack_36.blend` — complete six-tier, six-column display with 36 distinct shades matching the sample board. Shared finished product meshes retain full surface detail while supporting efficient rigid motion blur.
  - `assets/props/brand_collection_sample_board.blend` — original pearl-bordered sample display with 72 tips and 36 paired shades numbered 211–246; contains the user's resized geometry with the stand removed. The current scene uses the separately derived `brand_collection_sample_board_stitched.blend`: sewn pearl-white leather backer, Hang Pure logo, and fine magnetic shimmer. Its linkable collection is `Prop_BrandCollection_SampleBoard_Stitched`.
  - `assets/props/community/` — original community downloads and provenance retained for reference. The unused tray and glass-holder adaptations have been removed from the active project.
  - `assets/products/gel_polish_bottle.blend` — `Product_GelPolishBottle` collection (Housing, Cap, FrontLens, Lacquer, ApplicatorTip, Bristles + cap-indent helpers) and the full lacquer-shade material library.
  - `assets/environments/studio_backdrop.blend` — `Studio_Backdrop` collection (curved cyc with non-destructive depth modifier stack, default + lavender material variants).
  - `assets/environments/studio_environment_world.blend` — `Studio_Environment_HDRI` world that references `textures/hdris/studio_environment.hdr`.
  - `assets/lighting/three_point_studio.blend` — `Lights_ThreePoint_Studio` collection (Key/Fill/Rim area + TriLamp Key/Fill/Back; TriLamp lights have Glossy ray visibility disabled).
- `textures/` for authored textures and HDRI source files.
- `scripts/` for Blender Python tools and automation.
- `references/` for concept art and other input material (local only, gitignored).

### Linking conventions

- **Bottle and backdrop** are linked into shots and made into Library Overrides so each shot can pose/animate Housing locally and tweak per-shot material slots without modifying the asset.
- **Lighting rig** is linked plain (no override) — share the same rig across shots. Override locally only if a shot needs custom light tweaks.
- **World** is linked plain. The HDR file lives at `textures/hdris/studio_environment.hdr` and is referenced relatively from the world asset.
- **Shot-specific animated materials** (e.g. mid-spin lacquer/backdrop color swaps) are kept local in the shot file and reassigned to the override mesh's material slot via `OBJECT`-link, so the linked asset stays clean.

Generated output such as renders, bake data, and simulation caches should stay out of Git.

### Bossa portrait sequence

The animated first pass uses ten separate files, `scenes/gel_polish_bossa_shot01_0_125.blend` through `scenes/gel_polish_bossa_shot10_657_749.blend`. Refined Shots 01 and 02 are configured for **2160 x 3840 high-quality image sequences**; Shots 03-10 retain **1080 x 1920** first-pass settings. All use 25 fps with the extracted Bossa source frame range. The adaptation includes an opening hero, bristle brush withdrawal, opaque polish pinch-off, floating pigment beads, radial and diagonal bottle arrays, a magnetic-finish reveal, and the closing trio.

Open the corresponding scene in Blender to edit or render it. The droplets and brush use editable animation and shape keys. See [shot timings and editable controls](notes/bossa_portrait_sequence_v001.md).

For the six Bossa landscape shots, use the [framing tool](scripts/landscape_delivery/prepare_bossa.py), [render queue](scripts/landscape_delivery/render_queue.py), and [sequence packager](scripts/landscape_delivery/package_bossa.py).

Shot 01's latest scene is retained only as `scenes/gel_polish_bossa_shot01_0_125.blend`. It includes the loaded flat brush, wet ferrule transition, continuous opaque glitter gel, and clear thick-walled threads revealing lacquer inside. See [Shot 01 controls and review utilities](notes/bossa_shot01_controls.md) and [126 extracted original frames](references/bossa_hydraboost_shots/shot01_frames/README.md). Earlier Shot 01 versions and generated Bossa review renders have been removed. These refinements apply to Shot 01.

Shot 02's refined scene is `scenes/gel_polish_bossa_shot02_126_170.blend`. It carries the approved finish into a measured macro withdrawal: opposing brush/bottle tilts, a quick camera push, brief viscous release, and a rounded attached polish bead. See [Shot 02 controls](notes/bossa_shot02_controls.md) and [all 45 reference frames](references/bossa_hydraboost_shots/shot02_frames/README.md). Its motion review is under `renders/gel_polish_bossa_shot02_126_170/reviews/`, separate from final image sequences.

Each shot's render folder, `renders/gel_polish_lapohka_shot<N>_<start>_<end>/`, holds the
final 4K, 16-bit PNG sequence in `frames/` alongside the delivered MP4, ProRes 4444 XQ
master, and manifest. Repackage existing Shot 5 frames with
`python scripts/package_shot5_production.py`; this does not render again.

The lacquer's pearlescent finish is shared through `Lacquer_RenderGlitter_SHARED`
in the product asset. Edit that core and reload the linked scenes to update their
shimmer while retaining local shade animation. See [finish controls and render
verification](notes/lacquer_shared_pearl_finish.md).

### ZEN builder gel film

A 21-second product film for ZEN Japanese builder gel, 3840 x 2160 at 30 fps, in six shots with one `.blend` each. All six link `assets/products/zen_builder_gel.blend` and nothing else. The jar, lights and set are plain links, placed with collection instances, so there are no overrides to maintain.

The style rules, shot list, timing controls, rebuild and render commands, and the stand-ins still to replace are in [ZEN style and shots](notes/zen_builder_gel_style_and_shots.md). The hand is a CC BY scan by yanix that **must be credited** wherever the film is published; the credit line is in those notes. Run `scripts/zen_builder_gel/check_shots.py` after editing a shot to confirm that all six still match and cut together.

## Git and Git LFS

Run `git lfs install` once on each machine before cloning or contributing. The repository tracks these binary source formats through Git LFS:

- `.blend`
- `.fbx`
- `.abc`
- `.usd`
- `.usdc`
- `.exr`
- `.hdr`

## Blender Workflow

- Keep external assets and linked libraries on relative paths.
- Prefer multiple focused `.blend` files over one monolithic project file.
- Use Link/Append to assemble reusable content.
- Do not routinely pack resources during active development.
- Commit at meaningful authoring checkpoints instead of every render iteration.
