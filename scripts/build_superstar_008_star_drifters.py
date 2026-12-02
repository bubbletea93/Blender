"""Background doodle-star drifters for scenes/superstar_008_astro_boy_abstract_flight.blend.

Around and between the hero product passes (the Tultex ringers, f740 / f845, and the Shaka Wear
tees, f1050 / f1155 / f1260) hand-drawn doodle stars stream past Astro Boy, so the flight keeps the
moodboard's collage energy and the gap between the ringer and Shaka passes (f849-944) is never empty.
Danh (2026-12-01) first picked background drifters (over a queued procession, a pigment paint-in and an
edge sweep), then asked for them to be doodle stars in the style of moodboard 13 instead of small
shirts. The stars come from assets/props/superstar_008_doodle_stars.blend
(scripts/build_superstar_008_doodle_stars.py), linked, in seven variants and three sizes.

Each drifter is an object parented to "Flight Path" (like the hero pivots) using a linked star's mesh,
keyed in camera space and baked to rig space: it starts deep in the distance (too small to read, so it
never pops in), streams toward the lens on a straight line in camera space, and leaves past the frame
edge. It mostly faces the lens, tilted, and spins in its own plane, so it reads as a flat graphic star
rather than an edge-on card. Paths are chosen by rejection sampling, per format camera, against:
  * Astro Boy: clearance from his evaluated bounds, and never in front of him on screen;
  * the hero shirts: 3D clearance, no crowding one on screen, in front or behind (the keep-out grows
    with the shirt's size on screen), and during a close-up showcase nothing on screen in front of the
    shirt, so the print stays clean;
  * each other: 3D clearance.
Keys are in animation time (24 fps); sampling goes through build_superstar_008_shaka_tee_pass._evaluated
/ _scene_frame, so the 30 fps portrait remap is safe. Run after the pass builders; re-running replaces
the drifters (and removes the earlier shirt drifters, "07  Shirt drifters", if present).

    blender -b scenes/superstar_008_astro_boy_abstract_flight.blend \
        --python scripts/build_superstar_008_star_drifters.py -- [--remove] [--save]
"""

import importlib.util
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, filename):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


shaka = _load("build_superstar_008_shaka_tee_pass", "build_superstar_008_shaka_tee_pass.py")
ringer = _load("build_superstar_008_tultex_tee_pass", "build_superstar_008_tultex_tee_pass.py")
doodles = _load("build_superstar_008_doodle_stars", "build_superstar_008_doodle_stars.py")

ROOT = "07  Star drifters"
PREFIX = "Star drifter | "
OLD = [("07  Shirt drifters", "Drifter | ")]          # earlier builds this replaces
ASSET_REL = "//../assets/props/superstar_008_doodle_stars.blend"
RIG = shaka.RIG
SEED = 8008

# Hero passes: (name, crossing frame, pivot name prefix). On screen from cross-106.
HEROES = [
    ("Navy / Gold", 740, ringer.PREFIX),
    ("Vintage White / Rio Red", 845, ringer.PREFIX),
    ("Pink", 1050, shaka.PREFIX),
    ("Yellow", 1155, shaka.PREFIX),
    ("Burgundy", 1260, shaka.PREFIX),
]
GAP = (849, 944)                      # no hero on screen
SHOW = (-28, 4)                       # close-up showcase window around each crossing
SHOW_MARGIN = 1.5                     # during a showcase nothing on screen nearer than the shirt + this

# Launches (animation frames). Each lives LIFE frames, from START_DEPTH metres away to past the lens;
# denser through the gap. All are gone before "Turn into the star" (f1297).
LAUNCHES = [606, 630, 652, 676, 700, 724, 748, 772, 796, 818, 838, 856, 874, 892, 910, 928, 946,
            972, 1000, 1028, 1056, 1084, 1112, 1140]
LIFE = (112, 150)
START_DEPTH = (34.0, 42.0)
SCALE = (0.85, 1.3)                   # x the asset star (0.6-1.6 m across)
SPIN = (0.010, 0.040)                 # radians per frame, in the star's own plane
TILT = (12.0, 40.0)                   # degrees the face turns away from the lens
BAKE_STEP = 6
CLEAR_ASTRO = 0.9                     # metres between a star's bounding circle and his bounds
CLEAR_HERO = 2.0
CLEAR_EACH = 1.4


# --------------------------------------------------------------------------------------- clean-up

def remove():
    n = 0
    for root_name, prefix in [(ROOT, PREFIX)] + OLD:
        root = bpy.data.collections.get(root_name)
        if root:
            colls = [root] + list(root.children_recursive)
            for o in set(root.all_objects):
                bpy.data.objects.remove(o, do_unlink=True)
                n += 1
            for c in reversed(colls):
                bpy.data.collections.remove(c)
        for a in [a for a in bpy.data.actions if a.name.startswith(prefix)]:
            bpy.data.actions.remove(a)
    return n


# --------------------------------------------------------------------------------------- sampling

def _linked_stars():
    names = [f"{doodles.PREFIX}{n}" for n in doodles.STARS]
    path = os.path.normcase(bpy.path.abspath(ASSET_REL))
    have = {o.name: o for o in bpy.data.objects
            if o.library and os.path.normcase(bpy.path.abspath(o.library.filepath)) == path}
    missing = [n for n in names if n not in have]
    if missing:
        with bpy.data.libraries.load(ASSET_REL, link=True, relative=True) as (src, dst):
            dst.objects = missing
        for o in dst.objects:
            have[o.name] = o
    return [have[n] for n in names]


def _astro_meshes():
    coll = next(c for c in bpy.data.collections if c.name.startswith("01") and "Astro Boy" in c.name)
    return [o for o in coll.all_objects if o.type == "MESH" and not o.hide_render]


def _cache(scene, cam, rig, frames, fname):
    """Per frame: camera, rig, Astro Boy bounds (camera space), visible hero centres (camera space)."""
    astro = _astro_meshes()
    pivots = [(h, bpy.data.objects.get(f"{h[2]}{h[0]} • {fname} | Pivot")) for h in HEROES]
    out = {}
    for f in frames:
        shaka._evaluated(scene, f)                       # frame_set in the scene's own time
        dg = scene.view_layers[0].depsgraph
        cam_m = cam.evaluated_get(dg).matrix_world.copy()
        inv = cam_m.inverted()
        lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        for o in astro:
            oe = o.evaluated_get(dg)
            for c in oe.bound_box:
                p = inv @ (oe.matrix_world @ Vector(c))
                lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
        heroes = []
        for h, piv in pivots:
            if piv is None:
                continue
            pe = piv.evaluated_get(dg)
            if pe.matrix_world.to_scale().x > 0.05:
                heroes.append((h, inv @ pe.matrix_world.translation))
        out[f] = dict(cam=cam_m, rig=rig.evaluated_get(dg).matrix_world.copy(), astro=(lo, hi), heroes=heroes)
    return out


def _screen(scene, cam, p):
    """Camera-space point -> (sx, sy) in 0..1 across the frame, or None behind the lens."""
    if p.z > -0.05:
        return None
    corners = [Vector(v) for v in cam.data.view_frame(scene=scene)]
    d0 = -corners[0].z
    xs, ys = [v.x for v in corners], [v.y for v in corners]
    x, y = p.x * d0 / -p.z, p.y * d0 / -p.z
    return ((x - min(xs)) / (max(xs) - min(xs)), (y - min(ys)) / (max(ys) - min(ys)))


def _box_distance(p, lo, hi):
    q = Vector((min(max(p.x, lo.x), hi.x), min(max(p.y, lo.y), hi.y), min(max(p.z, lo.z), hi.z)))
    return (p - q).length


def _path(rnd, scene, cam, aspect_wide):
    """A candidate straight camera-space path: far, roughly in frame -> outside an edge -> past the lens."""
    corners = [Vector(v) for v in cam.data.view_frame(scene=scene)]
    d0 = -corners[0].z
    half_w = (max(v.x for v in corners) - min(v.x for v in corners)) / 2 / d0
    half_h = (max(v.y for v in corners) - min(v.y for v in corners)) / 2 / d0
    depth0 = rnd.uniform(*START_DEPTH)
    sx0, sy0 = rnd.uniform(-0.75, 0.75), rnd.uniform(-0.55, 0.8)
    p0 = Vector((sx0 * half_w * depth0, sy0 * half_h * depth0, -depth0))
    if aspect_wide or rnd.random() < 0.6:       # out past a side edge (portrait: also top / bottom)
        side = 1 if sx0 > 0 else -1
        if rnd.random() < 0.2:
            side = -side
        ex, ey = side * rnd.uniform(1.15, 1.6), rnd.uniform(-0.6, 0.9)
    else:
        top = 1 if sy0 > 0.1 else -1
        ex, ey = rnd.uniform(-0.8, 0.8), top * rnd.uniform(1.15, 1.5)
    exit_depth = rnd.uniform(4.5, 8.0)          # deeper than Astro Boy: out of frame before it reaches him
    p_exit = Vector((ex * half_w * exit_depth, ey * half_h * exit_depth, -exit_depth))
    p1 = p_exit + (p_exit - p0).normalized() * rnd.uniform(4.0, 6.0)
    return p0, p1


def _valid(scene, cam, cache, f0, life, p0, p1, radius, placed):
    for f in range(f0, f0 + life + 1, 2):
        if f not in cache:
            continue
        p = p0.lerp(p1, (f - f0) / life)
        c = cache[f]
        lo, hi = c["astro"]
        if _box_distance(p, lo, hi) < radius + CLEAR_ASTRO:
            return False
        s = _screen(scene, cam, p)
        on_screen = s is not None and -0.05 <= s[0] <= 1.05 and -0.05 <= s[1] <= 1.05
        if on_screen:
            sa = _screen(scene, cam, (lo + hi) / 2)
            if sa and p.z > hi.z - 0.3 and math.dist(s, sa) < 0.2:      # in front of Astro Boy
                return False
        for h, hp in c["heroes"]:
            if (p - hp).length < radius + CLEAR_HERO:
                return False
            if on_screen:
                sh = _screen(scene, cam, hp)
                keep_out = min(max(1.3 / max(-hp.z, 0.5), 0.06), 0.35)     # ~ the shirt's size on screen
                if sh and math.dist(s, sh) < (keep_out if p.z > hp.z else 0.75 * keep_out):
                    return False                                           # crowding a hero shirt
                if h[1] + SHOW[0] <= f <= h[1] + SHOW[1] and -p.z < -hp.z + SHOW_MARGIN:
                    return False                                           # keep the close-up clean
        for (g0, glife, q0, q1, grad) in placed:
            if g0 <= f <= g0 + glife:
                q = q0.lerp(q1, (f - g0) / glife)
                if (p - q).length < radius + grad + CLEAR_EACH:
                    return False
    return True


# --------------------------------------------------------------------------------------- build

def build():
    removed = remove()
    rig = bpy.data.objects[RIG]
    stars = _linked_stars()

    root = bpy.data.collections.new(ROOT)
    root["Built by"] = "scripts/build_superstar_008_star_drifters.py"
    format_colls = {}
    for fname, fmt in shaka.FORMATS.items():
        bpy.data.scenes[fmt["scene"]].collection.children.link(root)
        fc = bpy.data.collections.new(f"{PREFIX}{fname}")
        root.children.link(fc)
        format_colls[fname] = fc

    report = {"removed": removed}
    first, last = min(LAUNCHES), max(LAUNCHES) + LIFE[1] + 2
    frames = list(range(first - first % 2, last + 1, 2))
    for fname, fmt in shaka.FORMATS.items():
        scene = bpy.data.scenes[fmt["scene"]]
        cam = bpy.data.objects[fmt["camera"]]
        keep = scene.frame_current
        cache = _cache(scene, cam, rig, frames, fname)
        corners = [Vector(v) for v in cam.data.view_frame(scene=scene)]
        wide = (max(v.x for v in corners) - min(v.x for v in corners)) > (max(v.y for v in corners) - min(v.y for v in corners))
        rnd = random.Random(f"{SEED}-{fname}")
        placed, made, skipped = [], [], []
        deck = []
        for k, f0 in enumerate(LAUNCHES):
            if not deck:                                   # deal every variant before repeating one
                deck = list(stars)
                rnd.shuffle(deck)
            star = deck.pop()
            life = rnd.randint(*LIFE)
            sc = rnd.uniform(*SCALE)
            radius = star["Doodle radius"] * sc
            for _attempt in range(160):
                p0, p1 = _path(rnd, scene, cam, wide)
                if _valid(scene, cam, cache, f0, life, p0, p1, radius, placed):
                    break
            else:
                skipped.append(f0)
                deck.append(star)
                continue
            placed.append((f0, life, p0, p1, radius))
            variant = star.name[len(doodles.PREFIX):]
            ob = bpy.data.objects.new(f"{PREFIX}{fname} | {k + 1:02d} {variant}", star.data)
            format_colls[fname].objects.link(ob)
            ob.parent = rig
            ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.rotation_mode = "QUATERNION"
            ob.animation_data_create()
            ob.animation_data.action = bpy.data.actions.new(f"{ob.name} | Drift")

            # face the lens, tilted about a random in-plane axis that slowly swings, spinning in plane
            spin0, spin = rnd.uniform(0, 2 * math.pi), rnd.choice((-1, 1)) * rnd.uniform(*SPIN)
            tilt, tilt_axis0, swing = math.radians(rnd.uniform(*TILT)), rnd.uniform(0, 2 * math.pi), rnd.uniform(-0.012, 0.012)
            bake = sorted(set(list(range(f0, f0 + life, BAKE_STEP)) + [f0 + life]))
            prev = None
            for f in bake:
                t = (f - f0) / life
                c = cache.get(f) or cache[f - 1]
                p_cam = p0.lerp(p1, t)
                rig_inv = c["rig"].inverted()
                ob.location = rig_inv @ (c["cam"] @ p_cam)
                to_lens = (rig_inv.to_3x3() @ (c["cam"].to_3x3() @ (-p_cam))).normalized()
                face = to_lens.to_track_quat("-Y", "Z")
                a = tilt_axis0 + swing * (f - f0)
                q = face @ Quaternion(Vector((math.cos(a), 0.0, math.sin(a))), tilt) @ Quaternion((0, 1, 0), spin0 + spin * (f - f0))
                if prev is not None and prev.dot(q) < 0:
                    q.negate()                             # keep the quaternion path continuous
                prev = q.copy()
                ob.rotation_quaternion = q
                grow = min(1.0, (f - f0) / 18.0)
                s = 0.0 if f == f0 or f == f0 + life else sc * (grow * grow * (3 - 2 * grow))
                ob.scale = (s,) * 3
                for path in ("location", "rotation_quaternion", "scale"):
                    ob.keyframe_insert(path, frame=f)
            for fcu in shaka._fcurves(ob):
                fcu.extrapolation = "CONSTANT"
                for kp in fcu.keyframe_points:
                    kp.interpolation = "LINEAR"
            made.append((f0, life, variant))
        scene.frame_set(keep)
        report[fname] = {"stars": len(made), "skipped_launches": skipped,
                         "in_gap": sum(1 for f0, life, _ in made if f0 < GAP[1] and f0 + life > GAP[0]),
                         "variants": len({v for *_, v in made})}

    for fname, fmt in shaka.FORMATS.items():       # each scene sees only its own format's stars
        scene = bpy.data.scenes[fmt["scene"]]
        for vl in scene.view_layers:
            root_lc = vl.layer_collection.children[ROOT]
            for other, fc in format_colls.items():
                root_lc.children[fc.name].exclude = other != fname
    return report


def main(argv):
    result = {"removed": remove()} if "--remove" in argv else build()
    print("STAR DRIFTERS", result)
    if "--save" in argv:
        bpy.ops.wm.save_mainfile()
    return result


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
