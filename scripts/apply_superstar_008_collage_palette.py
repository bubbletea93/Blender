"""Collage palette for the ribbons and fragments of scenes/superstar_008_astro_boy_abstract_flight.blend.

Danh (2026-12-02): recolour the ribbons / fragments with the palette of the Superstar moodboard collage
(references/superstar_008/instagram_lwky_brand/2026-09-17_superstar_moodboard/13_overlapping_star_collage.jpg),
the same inks as the doodle-star drifters: sky blue, bubblegum pink, sunny yellow, red-orange, cream,
leaf green (with brown and black outlines).

Every colour stop of the marbled currents, ink ribbons, fine trails, passage fragments and suspended
pigment is recoloured; the stops' lightness structure (the painted banding and the dark night bands)
is kept. How:
  * each collage ink is a shading ramp in OKLab, illustration style: its shadows run warmer / deeper
    (yellow through orange into brown, sky blue through cobalt into deep navy), its lights to a tint;
  * each material maps the hue families of its current stops (magenta, warm, green, cyan, blue,
    violet, and "base" for the dark, low-chroma night bands) to collage inks, so the palette is spread
    over the scene rather than one swap everywhere (MAPS);
  * a stop takes its ink's shade at its own lightness; stops brighter than LIFT_FROM are lifted
    toward the pure ink (LIFT), so the bright bands read as the collage's flat poster colours;
  * neutral greys (the pigment's alpha ramps) are left alone.

The original colours are stored on each material ("Collage palette originals"); --remove restores
them exactly. Re-running replaces the palette.

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/apply_superstar_008_collage_palette.py -- [--remove] [--save]
or main([...]) from the open file.
"""

import json
import math
import sys

import bpy

ORIGINALS = "Collage palette originals"
PREFIXES = ("Ink |", "Marbled current", "Marbled horizon", "Fine trail", "Passage |", "Suspended pigment |")
LIFT_FROM = 0.40
LIFT = 0.55
NEUTRAL_C = 0.012

# Paper mode (set PAPER = True before apply(); scripts/apply_superstar_008_white_background.py does):
# on the white background nothing may read grey or black, so every stop runs between its ink's deepest
# saturated key (PAPER_DEEP, e.g. cobalt, not navy) and the collage ink itself, never toward black or
# a pale tint; chroma is boosted (PAPER_CHROMA) against AgX's desaturation, and cream, which reads
# grey-beige on white, becomes yellow.
PAPER = False
PAPER_DEEP = {"sky blue": "#1F5CA6", "bubblegum pink": "#C64F7D", "sunny yellow": "#DC861A",
              "red-orange": "#AB3013", "leaf green": "#3D7B34"}
PAPER_CHROMA = 1.25
PAPER_SWAP = {"cream": "sunny yellow"}

# Ink shading ramps, darkest to lightest (sRGB keys; the number is a label of the key's rough OKLab
# lightness - interpolation uses each key's true lightness). One key is the collage ink itself.
INKS = {
    "sky blue": [(0.10, "#060C1C"), (0.22, "#0E2342"), (0.45, "#1F5CA6"), (0.69, "#36A6E6"), (0.90, "#C2E8FB")],
    "bubblegum pink": [(0.10, "#14060E"), (0.24, "#3C1029"), (0.52, "#C64F7D"), (0.78, "#F497B4"), (0.94, "#FDDDE7")],
    "sunny yellow": [(0.10, "#120804"), (0.25, "#3D1F0C"), (0.58, "#DC861A"), (0.85, "#FDC52C"), (0.97, "#FFF2C4")],
    "red-orange": [(0.10, "#140504"), (0.24, "#3E1009"), (0.47, "#AB3013"), (0.64, "#EE4F24"), (0.86, "#FAA583")],
    "cream": [(0.10, "#0F0C0A"), (0.28, "#3B3128"), (0.62, "#BBA98F"), (0.96, "#FBF1DF")],
    "leaf green": [(0.10, "#050D05"), (0.22, "#112B13"), (0.46, "#3D7B34"), (0.64, "#5A9E4B"), (0.86, "#BADDA7")],
}

# Per material (by name prefix): hue family -> ink. "base" = the dark, low-chroma night bands.
DEFAULT = {"base": "sky blue", "magenta": "bubblegum pink", "warm": "sunny yellow", "green": "leaf green",
           "cyan": "sky blue", "blue": "sky blue", "violet": "bubblegum pink"}
MAPS = {
    "Marbled current | Carmine and apricot": {"magenta": "bubblegum pink", "violet": "red-orange", "warm": "sunny yellow"},
    "Marbled horizon | Carmine and apricot": {"magenta": "bubblegum pink", "violet": "red-orange", "warm": "sunny yellow"},
    "Marbled current | Cobalt underprint": {"magenta": "bubblegum pink", "violet": "sunny yellow"},
    "Marbled horizon | Cobalt underprint": {"magenta": "bubblegum pink", "violet": "sunny yellow"},
    "Marbled current | Mulberry and lilac": {"violet": "bubblegum pink", "magenta": "red-orange", "blue": "sky blue"},
    "Marbled horizon | Mulberry and lilac": {"violet": "bubblegum pink", "magenta": "red-orange", "blue": "sky blue"},
    "Ink | lapis and ultraviolet": {"violet": "bubblegum pink", "magenta": "bubblegum pink"},
    "Ink | lilac and teal": {"violet": "bubblegum pink", "cyan": "leaf green", "green": "leaf green", "base": "leaf green"},
    "Ink | poppy and magenta": {"magenta": "red-orange", "warm": "sunny yellow", "violet": "red-orange", "base": "red-orange"},
    "Ink | violet shadow": {"violet": "sky blue", "magenta": "bubblegum pink"},
    "Fine trail | electric blue": {"blue": "sky blue", "violet": "sky blue"},
    "Fine trail | rose": {"magenta": "bubblegum pink"},
    "Fine trail | tangerine": {"warm": "sunny yellow"},
    # passage fragments: one ink each
    "Passage | bleached lavender": "cream",
    "Passage | blue misregistration": "sky blue",
    "Passage | carmine ink": "red-orange",
    "Passage | coral window": "bubblegum pink",
    "Passage | indigo glass": "sky blue",
    "Passage | lapis print": "sky blue",
    "Passage | periwinkle grain": "sunny yellow",
    "Passage | rooflit violet": "leaf green",
    "Passage | vermilion wash": "red-orange",
    "Passage | violet shadow": "sky blue",
    "Suspended pigment | Amber": "sunny yellow",
    "Suspended pigment | Cobalt": "sky blue",
    "Suspended pigment | Heather": "bubblegum pink",
    "Suspended pigment | Sea glass": "leaf green",
    "Suspended pigment | Ultraviolet": "red-orange",
}


# ---------------------------------------------------------------------------------- colour

def _s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    return tuple(_s2l(int(h[k:k + 2], 16) / 255) for k in (1, 3, 5))


def lin_to_oklab(r, g, b):
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (max(x, 0.0) ** (1 / 3) for x in (l, m, s))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def oklab_to_lin(L, a, b):
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return tuple(min(max(v, 0.0), 1.0) for v in (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s))


_RAMPS = {ink: [lin_to_oklab(*hex_lin(h)) for _, h in keys] for ink, keys in INKS.items()}
# the collage inks themselves (the lift target)
COLLAGE = {"sky blue": "#36A6E6", "bubblegum pink": "#F497B4", "sunny yellow": "#FDC52C", "red-orange": "#EE4F24",
           "cream": "#FBF1DF", "leaf green": "#5A9E4B"}
_INK_L = {ink: lin_to_oklab(*hex_lin(h))[0] for ink, h in COLLAGE.items()}


def family(L, C, h):
    if C < 0.045 and L < 0.3:
        return "base"
    if 330 <= h or h < 20:
        return "magenta"
    if 20 <= h < 100:
        return "warm"
    if 100 <= h < 180:
        return "green"
    if 180 <= h < 235:
        return "cyan"
    if 235 <= h < 285:
        return "blue"
    return "violet"


def shade(ink, L):
    """The ink's colour (OKLab) at lightness L, along its shading ramp (keys at their own lightness)."""
    keys = _RAMPS[ink]
    if L <= keys[0][0]:
        return (L, keys[0][1] * L / keys[0][0], keys[0][2] * L / keys[0][0])
    for a, b in zip(keys, keys[1:]):
        if L <= b[0]:
            t = (L - a[0]) / (b[0] - a[0])
            return tuple(x + (y - x) * t for x, y in zip(a, b))
    return keys[-1]


def recolour(rgb, material_name):
    L, a, b = lin_to_oklab(*rgb)
    C, h = math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360
    if C < NEUTRAL_C:
        return tuple(rgb)                                    # greys stay grey
    rule = MAPS.get(material_name, {})
    ink = rule if isinstance(rule, str) else rule.get(family(L, C, h), DEFAULT[family(L, C, h)])
    if PAPER:
        ink = PAPER_SWAP.get(ink, ink)
        deep = lin_to_oklab(*hex_lin(PAPER_DEEP[ink]))[0]
        t = min(max((L - 0.1) / 0.75, 0.0), 1.0)
        Lp, a2, b2 = shade(ink, deep + t * (_INK_L[ink] - deep))
        return oklab_to_lin(Lp, a2 * PAPER_CHROMA, b2 * PAPER_CHROMA)
    if L > LIFT_FROM and _INK_L[ink] > L:
        L += LIFT * (_INK_L[ink] - L)
    return oklab_to_lin(*shade(ink, L))


# ---------------------------------------------------------------------------------- slots

def colour_slots(m):
    slots = []
    for nd in m.node_tree.nodes:
        if nd.bl_idname == "ShaderNodeValToRGB":
            for i, e in enumerate(nd.color_ramp.elements):
                slots.append((e, "color", f'nodes["{nd.name}"].color_ramp.elements[{i}].color'))
        if nd.bl_idname in ("ShaderNodeEmission", "ShaderNodeBsdfPrincipled"):
            for name in ("Color", "Emission Color", "Base Color"):
                if name in nd.inputs and not nd.inputs[name].is_linked:
                    sock = nd.inputs[name]
                    slots.append((sock, "default_value", f'nodes["{nd.name}"].inputs[{list(nd.inputs).index(sock)}].default_value'))
    return slots


def remove():
    restored = 0
    for m in bpy.data.materials:
        if ORIGINALS not in m:
            continue
        originals = json.loads(m[ORIGINALS])
        for owner, prop, path in colour_slots(m):
            if path in originals:
                setattr(owner, prop, originals[path])
                restored += 1
        del m[ORIGINALS]
    return restored


def apply():
    remove()
    count, mats = 0, 0
    for m in bpy.data.materials:
        if not m.name.startswith(PREFIXES) or not m.node_tree:
            continue
        slots = colour_slots(m)
        originals = {path: list(getattr(owner, prop)) for owner, prop, path in slots}
        m[ORIGINALS] = json.dumps(originals)
        for owner, prop, path in slots:
            o = originals[path]
            setattr(owner, prop, (*recolour(tuple(o[:3]), m.name), o[3]))
            count += 1
        mats += 1
    return {"materials": mats, "colour_slots": count}


def main(argv):
    result = {"removed": remove()} if "--remove" in argv else apply()
    print("COLLAGE PALETTE", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
