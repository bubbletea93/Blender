# Superstar 008 · Flight cutting references

The Astro Boy abstract flight (`scenes/superstar_008_astro_boy_abstract_flight.blend`) is one 63.5 s chase. The chase camera stays 3.2–3.5 m from the hero at 2–4 m/s, so he barely moves on screen. These references show how to break the flight into short shots that **hold, burst and settle** from different camera positions, while the look stays with *Man on the Moon III*.

The clips are local only, under `references/superstar_008/` (gitignored). Each folder has a README with clip links, stills, 0.5 s frame grids and a measured phase timeline.

| Folder | Clips | Use it for |
|---|---|---|
| `dawn_of_the_apes_2014_opening_hunt/` | Eyes ECU pullback to reveal (one 23.5 s take) | **The opening shot:** a hold on the eyes, then a slow pullback reveal; includes a measured pullback curve |
| `kung_fu_panda_2_inner_peace_final_fight/` | 17 short shots of restrained faces: composure, the set of resolve, the eyes-open trigger back into action, and the calm afterward | **Acting reference for the opening's face:** long still holds, the eyes-open trigger, and a 0.5 s brow-and-lid set that then holds |
| `spider_verse_leap_of_faith/` | Ledge hold to inverted fall · snag and street run · rooftop settle | The closest visual language; the still beat before the peak; the inverted camera |
| `astro_boy_2009_first_flight/` | Fall and first ignition · crouch-hop lift-off · cloud break and hover · meteor streak to sunset hold | Same character; anticipation and hover holds |
| `iron_man_2008_mark2_first_flight/` | Garage launch · climb to the moon · freefall, reignite, low pass | Two-stage launch; the moon as backlight; the stall |
| `httyd_2010_test_drive/` | Climb, apex stall, dive · freefall and catch · spire slalom | Camera variety; a tiny figure in a huge sky |
| `nike_air_max_97_gold_bullet/` | Full 30 s spot (Blender) | Product-spot pacing, about seven cuts in 30 s |

### Shirt fly-through references

For the beat where Astro Boy flies past the three Shaka Wear colourways: a giant shirt fills the frame and he passes through it.

| Folder | Clips | Use it for |
|---|---|---|
| `big_hero_6_2014_first_flight/` | City slalom · floating turbines to sunset | **The key pass:** a giant floating turbine fills the frame and they fly through it (clip 02, 19–22 s) |
| `jacquemus_2023_bambino_bags/` | Three colourways pass the camera | One product per colourway, each sweeping past the lens into a white flash that hides the cut |
| `hero_2002_green_flashback/` | Into the curtain hall · fabric fills the frame | Pushing through billowing cloth; full-frame fabric wipes |
| `panic_room_2002_big_shot/` | Banister · keyhole · coffee-pot handle | Camera through small openings: in at the collar, out at the hem |
| `wall_e_2008_define_dancing/` | Hull glide and engine pass · along the lit hull | The calm approach: tiny figures against a giant object that slowly takes over the frame |

**Built:** `scripts/build_superstar_008_shaka_tee_pass.py` adds collection `05  Shaka Wear pass` to the abstract flight, between Boost (f937) and Turn into the star (f1297). Pink, Yellow and Burgundy pass one after another (markers `Tee pass | … crosses the lens` at f1050, f1155, f1260). Each tee appears far ahead, tumbling with its back turned, and scales in. It pulls up front-on with the side-seam star to the lens and holds about half a second on a diagonal (rolled about 25–30°, top tipped toward the lens). It never stands upright. Then it bursts toward the camera, rolls side-on as it passes Astro Boy, and wipes across the lens showing its back. Burgundy rolls the opposite way to Pink and Yellow.

Pink and Yellow are star-led (`profile="star"`, `STAR_KEYS`). The print sits on the side seam on the wearer's left and faces fully sideways, so those two keep that side turned to the lens while they are in frame. They hold at a star-side three-quarter and pass Astro Boy in frame with the star square to the lens, swinging rather than spinning so the motion stays alive. Like Burgundy's over-the-top exit, they then fly into the lens near its centre (`fly_in`) and leave over the camera's shoulder, instead of sliding off the side of the frame. The landscape camera sits only 2.85 m behind him, so there a `via` waypoint keeps the tee wide of his arms, still in frame, until it is in front of him. Burgundy keeps the original front-on hold and over-the-top exit, where its star reads from the seam wrapping onto the front. Each pass runs about 4.7 s.

- Each tee is a Library Override of `assets/products/superstar_008_shaka_wear_cropped_tee.blend`. The only override edit is the object property `Colorway` (0 Burgundy, 1 Pink, 2 Yellow), so the asset file stays untouched.
- Portrait and Landscape have separate passes (`Tee pass | Portrait`, `Tee pass | Landscape`). Each is excluded from the other scene's view layer. Portrait holds the tee above his head. Landscape holds it beside him, deeper in the frame, and exits Burgundy right rather than over the top, because his raised fist is in the way from that camera.
- Pivots ride on `Flight Path`. Keys are baked from the chase cameras, so **re-run the script after changing the flight path or the cameras**. It is idempotent.
- Two suns (`Shirt pass | Product key`, `Shirt pass | Violet rim`) are light-linked to the tees only, so the hero lighting doesn't change.
- Timing, hold spots, scale and the spin are the tables at the top of the script (`TEES`, `FORMATS`, `KEYS`).

## Measured timing patterns

Motion is measured as frame-to-frame image change (hold < 2.5, burst ≥ 10, on the same scale in every clip).

- **Bursts are short:** 0.3–3 s. Anything longer reads as cruising (the HTTYD freefall's 5–6 s bursts flatten out).
- **Holds before a burst run 1.5–15 s.** Spider-Verse holds 14.6 s before the leap, and Iron Man holds 3.4 s before ignition.
- **Put a still beat between the launch and the peak.** Spider-Verse goes leap → 2.1 s hold → fastest move. HTTYD goes climb → 1.5 s apex stall → dive. Iron Man goes ignition → wobble → corridor blast. The pause makes the peak feel faster.
- **Launches come in two stages:** a 0.3–0.7 s pre-burst (ignition, the hop), then the main burst.
- **Settles are long:** 2.5–7 s holds after the last burst (Astro Boy rooftop 7.2 s, Spider-Verse rooftop 5–6.5 s, the Astro Boy sunset 2.9 s).
- **Shot lengths match MotM3:** the six-beat MotM3 loop runs 2.5–6.3 s per beat, the same range as these shots.

## Keeping the MotM3 abstraction

Take **timing and camera grammar** from the film clips, never their environments. Translate each literal element into the MotM3 vocabulary already in `references/superstar_008/kid_cudi_man_on_the_moon_iii/`:

| Film element | MotM3 equivalent |
|---|---|
| City blocks, rock spires, clouds passing for parallax | Ribbon bands at different depths: wide near bands fast, thin far bands slow (MotM3 shot 02) |
| Iron Man's climb toward the moon, the HUD moon | Silhouette against the white disc backlight (MotM3 shot 04) |
| Tiny figure in a huge frame (Spider-Verse inverted wide, HTTYD apex) | Small moon and thin trail on a mostly dark frame (MotM3 shot 05) |
| White flashes and whiteouts covering cuts (Iron Man garage exit) | MotM3 glitch frames as cut transitions |
| Realistic motion blur | Graphic streaks whose length encodes speed, as in the star tunnel. Spider-Verse does the same |
| Garages, streets, sky blue | Dark field with at least 60% negative space; maroon, violet and blue plus the white disc |

**Frame rate.** Keep 24 fps. MotM3, Spider-Verse, HTTYD and Astro Boy are all 23.976. Switching to 30 fps only made sense for matching Lapohka's delivery, and this look comes from MotM3.

## Proposed shot plan (about 30 s)

The current markers already name the beats. Each shot gets its own camera and one hold → burst → settle.

| # | Beat (current marker) | Pattern from | Camera | Length |
|---|---|---|---|---|
| 1 | Opening: eyes ECU pullback (before f1). **Built:** `scenes/superstar_008_opening_eyes_pullback.blend`, see [its notes](superstar_008_opening_eyes_pullback.md) | Dawn of the Apes 01 | Locked on Astro Boy's eyes in a near-black frame: hold 2–3 s, the eyes snap open (a glint from the white disc), then a slow dolly-back that reveals him bracing; the reveal peaks as he rises into his flight pose. Cut before the launch | 8–10 s |
| 1b | Enter the painted field (f1) | Astro Boy 01 | Locked low wide; he drops into frame against the white disc, ignites, and settles | 4–5 s |
| 2 | Bank below the canopy (f495) | HTTYD 03 | Side-on, ribbons passing at depth; 0.5–1 s bursts | 3–4 s |
| 3 | Clear the folds (f875) | Spider-Verse 01 | Inverted extreme wide; a tiny figure holds for 2 s, then a 1 s burst through the folds | 3–4 s |
| 4 | Boost (f937) | Iron Man 01 | Close on the boots and fist; a 1.5 s hold, a 0.5 s pre-burst and a 1.5–2 s blast; cut on glitch frames | 4 s |
| 5 | Turn into the star (f1297) | Iron Man 02 / Astro Boy 03 | Climb toward the disc; 2 s hover hold, then a burst into the star | 4–5 s |
| 6 | Cross the aperture → Lavender hold (f1452–1474) | Astro Boy 04 / Spider-Verse 03 | A meteor-streak burst across black, then a 3 s settle | 4–5 s |

Start by prototyping shot 4 (Boost) as a separate file, then compare it against `iron_man_2008_mark2_first_flight/shots/shot_01_garage_launch.mp4` and the measured phases.
