"""Check that the ten dip-powder shots still share one style and cut together.

    blender -b --factory-startup --python scripts/dip_powder/check_shots.py            all ten
    blender -b --factory-startup --python scripts/dip_powder/check_shots.py -- 2 3     only these, and the cuts between them

Opens every shot read-only and reports anything that drifted: render and colour settings, frame ranges, links, what each
cut is matched on (the jars' rims, the turning cap, the brush, nails to jars, the petal on both sides of the gummy code), the
gradient on both sides of a cut, the shade names (spelled as in dip_style.py, whole on screen, long enough to read, with
the label facing the lens), that nothing floating round a jar goes through it or crosses its name, that the finger never
touches the jar, that one powder cloud at a time shows in the burst, and that the gummy code is whole, square to the lens,
sharp and free on every third frame it stays up. Whether phones read it only pictures can tell.
Exits with an error if something is wrong.
"""

import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dip_style as d
from floating import BRAND, LOWER_RIM
from shot_common import SCALE
from worlds import REVIEW

SETTINGS = [
    "render.engine", "render.resolution_x", "render.resolution_y", "render.resolution_percentage", "render.fps", "render.fps_base",
    "render.image_settings.file_format", "render.image_settings.color_mode", "render.image_settings.color_depth",
    "render.use_motion_blur", "render.motion_blur_shutter", "render.use_persistent_data", "cycles.samples", "cycles.adaptive_threshold", "cycles.use_denoising", "cycles.denoising_use_gpu", "cycles.use_light_tree",
    "cycles.max_bounces", "cycles.glossy_bounces", "cycles.transmission_bounces", "cycles.sample_clamp_indirect", "view_settings.view_transform", "view_settings.look", "view_settings.exposure", "view_settings.gamma",
    "unit_settings.scale_length",
]
LIBRARIES = {p.name for n in d.SHOTS for p in d.linked(n)}
MARGIN = 0.03                  # names and the closing row keep this far from the frame edge
TOUCH = 0.06                   # how deep a piece may dip into a jar before it counts: 1 = the radius of a lid, 27.5 mm
LETTERS = 16                   # a second: how fast people read a line on screen. Each name must be up at least that long
END = max(d.SHOTS)             # after this one the film starts again
problems, sides = [], {}       # sides[cut][shot] = what is measured on each side of a cut


def fail(shot, text):
    problems.append(text)
    print(f"  FAIL shot {shot}: {text}")


def settings(sc):
    out = {}
    for path in SETTINGS:
        v = sc.path_resolve(path)
        out[path] = round(v, 5) if isinstance(v, float) else v
    return out


def on_screen(sc, p):
    """Where a point falls: right and up from the middle, in picture heights."""
    q = world_to_camera_view(sc, sc.camera, p)
    return (q.x - 0.5) * sc.render.resolution_x / sc.render.resolution_y, q.y - 0.5


def ring(sc, brand, frame):
    """The rim a cut is matched on, as the lens sees it."""
    sc.frame_set(frame)
    c, r = bpy.data.objects["MATCH lower rim"].matrix_world.translation, LOWER_RIM[brand][1]
    return [on_screen(sc, c + r * Vector((math.cos(i * math.pi / 12), math.sin(i * math.pi / 12), 0))) for i in range(24)]


def gradient(sc, frame):
    """Every setting of the mesh gradient behind the shot."""
    sc.frame_set(frame)
    card = next((o for o in sc.objects if o.name == "Mesh gradient"), None)
    if not card:
        return None
    m = card.data.materials[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = []
    for q in m.node_tree.nodes["Mesh gradient"].inputs:
        if hasattr(q, "default_value"):
            out += list(q.default_value) if hasattr(q.default_value, "__len__") else [q.default_value]
    return out


def petal(sc, frame):
    """The petal that covers the picture on this cut: its path past the lens, and how soft the lens draws it. A shot between two cuts has two of them."""
    sc.frame_set(frame)
    seen = lambda o: (sc.camera.matrix_world.inverted() @ o.matrix_world).translation
    rig, path = min((o for o in sc.objects if o.name.startswith("LENS WIPE")), key=lambda o: seen(o).to_2d().length), []
    for f in (-6, -1, 0, 6):
        sc.frame_set(frame + f)
        x, y, z = seen(rig)
        path.append((x, y, z * 70 / sc.camera.data.lens))   # same place on screen when depth follows the lens
    sc.frame_set(frame)
    return path, blur(sc, rig.matrix_world.translation)


def blur(sc, p):
    """How wide the lens draws a point, in picture heights."""
    lens, view = sc.camera.data, sc.camera.matrix_world.inverted()
    sharp = (view @ lens.dof.focus_object.matrix_world.translation).z
    return lens.lens**2 / (20250 * lens.dof.aperture_fstop * -sharp) * abs(1 - sharp / (view @ Vector(p)).z)


def nails_and_jars(sc, n, frame):
    """Middle and lean of the four nails (shot 8) or jars (shot 9)."""
    sc.frame_set(frame)
    out = {}
    if n == 8:
        from nail_done import nails

        out = nails()
    else:
        for brand in SCALE:
            m = bpy.data.objects[f"LEAN {brand}"].matrix_world
            out[brand] = m.translation.copy(), m.to_3x3() @ Vector((0, 0, -1))
    for brand, (p, way) in out.items():
        a, b = on_screen(sc, p), on_screen(sc, p + way * 0.2)
        out[brand] = *a, math.degrees(math.atan2(b[0] - a[0], a[1] - b[1]))
    return out


def company(sc, n, frame):
    """The pieces in the picture round the nails (shot 8) or the row (shot 9): where, how big, how soft and which way up, as the lens sees them."""
    sc.frame_set(frame)
    lens, view, out = sc.camera.data, sc.camera.matrix_world.inverted(), {}
    for o in bpy.data.collections["COMPANY" if n == 8 else "WORLD"].objects:
        if o.type != "EMPTY" or o.hide_render or o.matrix_world.to_scale().x < 0.002:      # a sparkle between two flashes
            continue
        parts = [(o.matrix_world @ m.matrix_world, m) for m in o.instance_collection.all_objects] if o.instance_collection else [(m.matrix_world, m) for m in o.children]
        box = [on_screen(sc, m @ Vector(c)) for m, part in parts if part.type == "MESH" for c in part.bound_box]
        xs, ys = zip(*box)
        if min(xs) > 8 / 9 or max(xs) < -8 / 9 or min(ys) > 0.5 or max(ys) < -0.5:
            continue
        p = view @ o.matrix_world.translation
        size = o.matrix_world.to_scale().x * lens.lens / 20.25 / -p.z
        out[o.name] = on_screen(sc, o.matrix_world.translation), size, blur(sc, o.matrix_world.translation), (view.to_3x3() @ o.matrix_world.to_3x3()).normalized().to_quaternion()
    return out


def standing(sc):
    """Shot 8's last second: from which frame on the four finished nails stand sharp and almost still in the picture, and that nothing gets in front of the hand or touches it."""
    from nail_done import nails

    hand, last, since, wrong = bpy.data.objects["Feeler"], {}, None, []
    for f in range(sc.frame_end - 48, sc.frame_end + 1):
        sc.frame_set(f)
        now = {b: on_screen(sc, p) for b, (p, way) in nails().items()}
        calm = last and max(math.dist(now[b], last[b]) for b in now) < 0.006 and all(abs(x) < 8 / 9 - MARGIN and abs(y) < 0.5 - MARGIN for x, y in now.values())
        since, last = (since or f) if calm else None, now
        pieces_ = [o for o in bpy.data.collections["COMPANY"].objects if o.type == "MESH" and not o.parent.hide_render]
        if f % 3 or not pieces_:
            continue
        skin = hand.evaluated_get(bpy.context.evaluated_depsgraph_get())
        tree = BVHTree.FromPolygons([skin.matrix_world @ v.co for v in skin.data.vertices], [p.vertices for p in skin.data.polygons])
        eye = sc.camera.matrix_world.translation
        for o in pieces_:
            for i in range(0, len(o.data.vertices), max(1, len(o.data.vertices) // 250)):
                p = o.matrix_world @ o.data.vertices[i].co
                x, y = on_screen(sc, p)
                if abs(x) > 1 or abs(y) > 0.6:
                    continue
                if tree.find_nearest(p, 0.10)[0]:
                    wrong.append(f"{o.parent.name} comes closer than 3 mm to the hand at frame {f}")
                    break
                if tree.ray_cast(p, p - eye)[0]:             # the hand is behind it
                    wrong.append(f"{o.parent.name} is in front of the hand at frame {f}")
                    break
    if since is None or sc.frame_end + 1 - since < 24:
        wrong.append(f"the finished nails stand still for {0 if since is None else sc.frame_end + 1 - since} frames, 24 are the least")
    return f"the finished nails stand almost still for the last {(sc.frame_end + 1 - (since or sc.frame_end + 1)) / 30:.1f} s", wrong


def outline(brand):
    """Points all over the jar and its cap, each list with the object that carries it."""
    out, rng = [], np.random.default_rng(1)
    for part in ("glass", "cap"):
        o = bpy.data.objects[f"JAR {brand} {part}"]
        shell = max((c for c in o.instance_collection.all_objects if c.type == "MESH"), key=lambda c: c.dimensions.length)
        v = shell.data.vertices
        out.append((o, [shell.matrix_world @ v[int(i)].co for i in rng.choice(len(v), 400, replace=False)]))
    return out


def clouds(sc):
    """While time stands still, a copy that nothing animates replaces the burst. Says what is wrong if the two disagree."""
    burst, still = bpy.data.objects["BURST"], bpy.data.objects["BURST, frozen"]
    m, clock = still.modifiers[0], d.fcurve_of(bpy.data.objects["SPEED_RAMP"], '["source_frame"]')
    moment = next(getattr(m.properties.inputs, q.identifier).value for q in m.node_group.interface.items_tree if q.in_out == "INPUT" and q.name == "Moment")
    for f in range(sc.frame_start, sc.frame_end + 1):
        shown = [o for o in (burst, still) if not d.fcurve_of(o, "hide_render").evaluate(f)]
        if len(shown) != 1:
            return f"{len(shown)} powder clouds show at frame {f}: BURST and its still copy must take turns"
        if shown == [still] and max(abs(clock.evaluate(f + k) - moment) for k in (-0.1, 0, 0.1)) > 0.02:      # the shutter is open that long
            return f"the still cloud shows at frame {f}, but time is moving there"


def names(sc, n):
    """The shade's name beside the jar."""
    texts = [o for o in sc.objects if o.type == "FONT"]
    if n not in BRAND:
        for o in texts:
            fail(n, f"{o.name}: only the four brand shots carry a shade name")
        return
    code, shade = d.SHADE[BRAND[n]]
    lines = sorted(texts, key=lambda o: o.parent.name)
    if " ".join(o.data.body for o in lines) != shade:
        fail(n, f"the name reads {' '.join(o.data.body for o in lines)!r}, dip_style.py says {shade!r}")
    font = lines[0].data.font
    if not font.filepath.startswith("//") or not os.path.samefile(bpy.path.abspath(font.filepath), d.FONT):
        fail(n, f"the lettering uses {font.filepath}")
    still, low, label = 0, 1.0, 0.0
    shell, covered = outline(BRAND[n]), {}
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        up = [o for o in lines if o.color[3] > 0.02]
        jar = [on_screen(sc, o.matrix_world @ p) for o, points in shell for p in points] if up else ()
        for o in up:
            box = [on_screen(sc, o.matrix_world @ Vector(c)) for c in o.bound_box]
            (x0, x1), (y0, y1) = ((min(v) - 0.006, max(v) + 0.006) for v in zip(*box))
            if any(x0 < x < x1 and y0 < y < y1 for x, y in jar):
                covered.setdefault(o.data.body, []).append(f)
        if any(o.color[3] < 0.97 or abs(o.location.y) > 0.003 for o in lines):      # landed to within a tenth of a letter, and solid
            continue
        still += 1
        if still % 6 == 1:
            for o in lines:
                for c in o.bound_box:
                    x, y = on_screen(sc, o.matrix_world @ Vector(c))
                    low = min(low, 0.5 - abs(x) * 9 / 16, 0.5 - abs(y))
            jar = bpy.data.objects[f"JAR {BRAND[n]}"].matrix_world
            face, eye = (jar.to_3x3() @ Vector((0, -1, 0))).to_2d(), (sc.camera.matrix_world.translation - jar.translation).to_2d()
            label = max(label, abs(math.degrees(face.angle_signed(eye))))
    for word, hit in covered.items():
        fail(n, f"the jar touches the word {word!r} at frames {hit[0]}-{hit[-1]}")
    if still / 30 < len(shade) / LETTERS:
        fail(n, f"the name can be read for {still / 30:.2f} s, it needs {len(shade) / LETTERS:.2f} s")
    if low < MARGIN:
        fail(n, f"the name comes within {low * 100:.1f}% of the frame edge")
    if label > 35:
        fail(n, f"the label is turned {label:.0f} degrees away from the lens while the name is up")
    return f"{shade!r} readable for {still / 30:.1f} s, {low * 100:.0f}% clear of the edge, label within {label:.0f} deg of the lens"


def points(collection, most=4000):
    """Points all over the meshes of a collection, hair left out."""
    out, rng = [], np.random.default_rng(3)
    for o in collection.all_objects:
        if o.type == "MESH" and len(o.data.vertices):
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            out.append(moved(o.matrix_world, v[rng.choice(len(v), min(len(v), most), replace=False)]))
    return np.concatenate(out) if out else np.zeros((0, 3))


def moved(m, p):
    m = np.array(m)
    return p @ m[:3, :3].T + m[:3, 3]


def cluster(sc, n):
    """What floats round the jars: no piece may go through a jar where the lens sees it, or cross the name while it stands."""
    sc.frame_set(REVIEW.get(n, sc.frame_start))                 # here every jar is closed
    jars = []
    for brand in [BRAND[n]] if n in BRAND else SCALE:
        jar = bpy.data.objects[f"JAR {brand}"]
        inside = jar.matrix_world.inverted()
        shell = np.concatenate([moved(inside, moved(o.matrix_world, points(o.instance_collection, 60000))) for o in (bpy.data.objects[f"{jar.name} {part}"] for part in ("glass", "cap"))])
        level, radius = np.linspace(shell[:, 2].min(), shell[:, 2].max(), 80), np.hypot(shell[:, 0], shell[:, 1])
        wide = np.array([radius[np.abs(shell[:, 2] - z) < 0.03].max(initial=0) for z in level])      # the closed jar's outline
        jars.append((jar, level, np.where(wide > 0.5, wide, np.interp(level, level[wide > 0.5], wide[wide > 0.5]))))
    pieces = [(o, points(o.instance_collection)) for o in bpy.data.collections["WORLD"].objects if o.instance_collection]
    words, through, crossed = [o for o in sc.objects if o.type == "FONT"], {}, {}
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        cam, zoom = sc.camera.matrix_world.inverted(), sc.camera.data.lens / 36

        def screen(p):
            q = moved(cam, p)
            away = np.maximum(-q[:, 2], 1e-3)
            return np.c_[q[:, 0] / away * zoom, q[:, 1] / away * zoom]              # in picture widths from the middle

        boxes = [(o.data.body, screen(moved(o.matrix_world, np.array(o.bound_box)))) for o in words if o.color[3] > 0.97 and abs(o.location.y) < 0.003]
        homes = [(jar.name, jar.matrix_world.inverted(), level, wide) for jar, level, wide in jars]
        for o, p in pieces:
            if not len(p) or o.matrix_world.to_scale().x < 0.02:      # a sparkle between two flashes
                continue
            p = moved(o.matrix_world, p)
            at = screen(p)
            shown = (np.abs(at[:, 0]) < 0.5) & (np.abs(at[:, 1]) < 9 / 32)
            for name, home, level, wide in homes:
                q, eye = moved(home, p), np.array(home @ sc.camera.matrix_world.translation)[:2]
                r = np.hypot(q[:, 0], q[:, 1])
                deep = np.minimum(np.interp(q[:, 2], level, wide) - r, np.minimum(q[:, 2] - level[0], level[-1] - q[:, 2]))
                seen = deep[shown & (q[:, :2] @ eye > -0.15 * r * np.hypot(*eye))].max(initial=0)      # on the lens's side of the jar, or at its outline
                if seen > TOUCH:
                    through.setdefault((o.name, name), []).append((float(seen), f))
            for word, box in boxes:
                if ((at > box.min(0)) & (at < box.max(0))).all(1).any():
                    crossed.setdefault((o.name, word), []).append(f)
    for (name, jar), hits in through.items():
        fail(n, f"{name} goes {max(hits)[0]:.2f} into {jar} at frame {max(hits)[1]} ({len(hits)} frames)")
    for (name, word), hit in crossed.items():
        fail(n, f"{name} crosses the word {word!r} at frames {hit[0]}-{hit[-1]}")
    return None if through or crossed else f"{len(pieces)} pieces keep clear of {'jar and name' if words else 'the jars'}"


def gummies(sc):
    """Shot 10, from the last sweet's landing until the petal comes back: every sweet lies in its cell, the code is big, square to the lens and sharp,
    and nothing stands before it or its quiet zone, the four cells of plain tile all round."""
    from gummy_code import COMPLETE, COVERED
    from world_code import CELLS, CODE, MODULE

    n, tile, wrong, covers = len(CELLS), bpy.data.objects["TILE"], [], {}
    eyes = {(3, 3), (3, n - 4), (n - 4, 3)}
    want = {(r, c, "Gummy") for r, c in np.argwhere(CELLS).tolist() if not any(abs(r - a) < 4 and abs(c - b) < 4 for a, b in eyes)} | {(r, c, kind) for r, c in eyes for kind in ("Eye ring", "Eye ball")}
    free, frames, off, sizes, tall, middle, angle, soft = CODE / 2 + 4 * MODULE, range(COMPLETE, COVERED, 3), 0.0, [], [], 0.0, 0.0, 0.0
    for f in frames:
        sc.frame_set(f)
        inside, there, size = tile.matrix_world.inverted(), set(), []
        eye = np.array(inside @ sc.camera.matrix_world.translation)
        for i in bpy.context.evaluated_depsgraph_get().object_instances:
            o = i.object
            if o.type != "MESH" or not o.visible_camera or o.name == "Tile":
                continue
            m = inside @ i.matrix_world
            if i.is_instance and i.parent.name == "Code":
                r, c = n / 2 - m.translation.z / MODULE - 0.5, n / 2 + m.translation.x / MODULE - 0.5
                there.add((round(r), round(c), o.name))
                off = max(off, math.hypot(r - round(r), c - round(c)))
                size.append(max(m.col[0].length, m.col[2].length))
                continue
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            q = moved(m, v.reshape(-1, 3)[:: max(1, len(v) // 12000)])
            q = q[(q[:, 1] < -0.002) & (q[:, 1] > eye[1])]          # before the tile; now where the lens sees it on the tile
            q = eye + (q - eye) * (eye[1] / (eye[1] - q[:, 1:2]))
            if (np.abs(q[:, ::2]) < free).all(1).any():
                covers.setdefault(i.parent.name if i.is_instance else o.name, []).append(f)
        if there != want:
            wrong.append(f"{len(want - there)} sweets are missing or out of place at frame {f}, {len(there - want)} lie where none belongs")
        sizes.append(size)
        box = [on_screen(sc, tile.matrix_world @ Vector((x, 0, z))) for x in (-CODE / 2, CODE / 2) for z in (-CODE / 2, CODE / 2)]
        tall += [box[1][1] - box[0][1], box[3][1] - box[2][1]]
        middle = max(middle, math.hypot(*np.mean(box, 0)))
        angle = max(angle, math.degrees(math.atan2(math.hypot(eye[0], eye[2]), -eye[1])))
        soft = max(soft, *(blur(sc, tile.matrix_world @ Vector((x, 0, z))) * n / tall[-1] for x in (-CODE / 2, CODE / 2) for z in (-CODE / 2, CODE / 2)))
    grown = (np.array(sizes) / np.median(sizes, 0)).max() - 1 if not wrong else 0.0
    wrong = wrong[:1] + [f"{name} stands before the code or its quiet zone at frames {hit[0]}-{hit[-1]}" for name, hit in covers.items()]
    for bad, text in ((off > 0.12, f"a sweet slides {off:.2f} of a cell off its place"), (grown > 0.05, f"a sweet grows by {grown:.0%}"), (min(tall) < 0.55 or max(tall) > 0.61, f"the code is {min(tall):.0%} to {max(tall):.0%} of the picture's height, not 56 to 60%"),
                      (middle > 0.03, f"the code is {middle:.0%} of the picture's height off its middle"), (angle > 8, f"the tile is turned {angle:.0f} degrees away from the lens"), (soft > 0.12, f"the lens blurs the code by {soft:.2f} of a cell"),
                      (len(frames) < 60, f"the code is up for {len(frames) / 10:.1f} s, people need at least 6 s to get a phone out")):
        if bad:
            wrong.append(text)
    return f"{len(want)} sweets lie within {off:.0%} of a cell and grow {grown:.0%}, the code is {min(tall):.0%}-{max(tall):.0%} of the height, within {angle:.0f} deg of the lens, free and complete for {len(frames) / 10:.1f} s", wrong


bpy.ops.wm.read_factory_settings(use_empty=True)
only = [int(a) for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else list(d.SHOTS)
want = {}
for n in d.SHOTS:
    d.apply_style(bpy.context.scene, n)
    want[n] = settings(bpy.context.scene)
for n, (slug, first, last) in d.SHOTS.items():
    if n not in only:
        continue
    path = d.shot_path(n)
    if not path.exists():
        fail(n, f"{path.name} is missing")
        continue
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    sc = bpy.context.scene
    for k, v in settings(sc).items():
        if v != want[n][k]:
            fail(n, f"{k} is {v!r}, the style says {want[n][k]!r}")
    if (sc.frame_start, sc.frame_end) != (first, last):
        fail(n, f"frames {sc.frame_start}-{sc.frame_end}, expected {first}-{last}")
    if sc.render.filepath.replace("\\", "/") != f"//../renders/{path.stem}/frames/frame_":
        fail(n, f"renders to {sc.render.filepath}")
    for lib in bpy.data.libraries:
        if not lib.filepath.startswith("//"):
            fail(n, f"library path is not relative: {lib.filepath}")
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            fail(n, f"library not found: {lib.filepath}")
        if os.path.basename(lib.filepath) not in LIBRARIES:
            fail(n, f"unexpected library {lib.filepath}")
    for kind in ("objects", "collections", "materials", "meshes", "worlds", "lights", "node_groups", "images"):
        for x in getattr(bpy.data, kind):
            if x.is_missing:
                fail(n, f"{kind}: {x.name} is missing from the library")
    if not (sc.world and sc.world.library):
        fail(n, "the shared soft light (world) is not linked in")
    notes = [names(sc, n), cluster(sc, n) if n in BRAND or n in (1, 9) else None]

    for cut, frame in ((n - 1 or END, first), (n, last + 1)):      # every file carries its moves past the cut, so the frame after a shot's last must be the next shot's first
        side = sides.setdefault(cut, {})[n] = {}
        if cut in (2, 3, 4) and n in BRAND:
            side["rim"] = [ring(sc, BRAND[n], frame + k) for k in (-1, 0, 1)]
        if cut == 5:
            sc.frame_set(frame)
            m = bpy.data.objects["LID MNS"].matrix_world
            side["cap"] = m.translation.z, math.degrees(m.to_euler().z) % 360
            side["jar"] = [on_screen(sc, bpy.data.objects["JAR MNS"].matrix_world @ Vector((math.cos(i * math.pi / 6), math.sin(i * math.pi / 6), z))) for i in range(12) for z in (0.0, 1.229)]
        if cut == 7:
            side["brush"] = []
            for f in (frame - 1, frame):
                sc.frame_set(f)
                side["brush"].append((sc.camera.matrix_world.inverted() @ bpy.data.objects["BRUSH"].matrix_world))
        if cut == 8:
            side["row"] = nails_and_jars(sc, n, frame)
            side["company"] = [company(sc, n, frame + k) for k in (-1, 0, 1)]
        if cut in (1, 5, 8, 9, 10):
            side["sky"] = gradient(sc, frame)
        if cut in (9, 10):
            side["petal"] = petal(sc, frame)
    if n == 6:
        worst = 0
        for f in (331, 340, 450):                  # where the hanging lid faces the lens
            sc.frame_set(f)
            m = bpy.data.objects["LID MNS"].matrix_world
            o, right = (on_screen(sc, m @ Vector(v)) for v in ((0, 0, 0.3), (0.6, 0, 0.3)))
            worst = max(worst, abs(math.degrees(math.atan2(right[1] - o[1], right[0] - o[0]))))
        notes.append(f"the M hangs upright, within {worst:.0f} deg of level")
        if worst > 20:
            fail(n, f"the M on the hanging lid is turned {worst:.0f} degrees off level")
        wrong = clouds(sc)
        if wrong:
            fail(n, wrong)
    if n == 7:
        from nail_dip import check

        note, wrong = check(sc)
        notes.append(note)
        for text in wrong:
            fail(n, text)
    if n == 8:
        note, wrong = standing(sc)
        notes.append(note)
        for text in wrong:
            fail(n, text)
    if n == 10:
        note, wrong = gummies(sc)
        notes.append(note)
        for text in wrong:
            fail(n, text)
    if n in (1, 9):
        low, turned = 1.0, 0.0
        for f in range(12, 52, 6) if n == 1 else range(630, 720, 6):
            sc.frame_set(f)
            for b in SCALE:
                m = bpy.data.objects[f"JAR {b}"].matrix_world
                for i in range(12):
                    x, y = SCALE[b] * math.cos(i * math.pi / 6), SCALE[b] * math.sin(i * math.pi / 6)
                    for z in (0, 1.90):                 # the tallest lid, DND
                        p = on_screen(sc, m @ Vector((x, y, z)))
                        low = min(low, 0.5 - abs(p[0]) * 9 / 16, 0.5 - abs(p[1]))
                if n == 9 and 668 <= f <= 704:
                    face, eye = (m.to_3x3() @ Vector((0, -1, 0))).to_2d(), (sc.camera.matrix_world.translation - m.translation).to_2d()
                    turned = max(turned, abs(math.degrees(face.angle_signed(eye))))
        notes.append(f"the four jars stay {low * 100:.0f}% clear of the frame edge" + (f", labels within {turned:.0f} deg of the lens for 1.2 s" if n == 9 else ""))
        if low < MARGIN:
            fail(n, f"a jar comes within {low * 100:.1f}% of the frame edge")
        if turned > 20:
            fail(n, f"a label is turned {turned:.0f} degrees away while the row rests")
    print(f"shot {n} {slug:<14} {first:>3}-{last:<3} {(last - first + 1) / 30:>4.1f} s  {path.stat().st_size / 1e3:.0f} KB  {'; '.join(x for x in notes if x)}")

for cut, pair in sorted(sides.items()):
    a, b = cut, cut % END + 1
    if a not in pair or b not in pair:
        continue
    a, b, said = pair[a], pair[b], []
    if "rim" in a:
        gap = max(math.dist(p, q) for p, q in zip(a["rim"][1], b["rim"][1])) * 100
        speed = max(math.dist(p, q) for p, q in zip(a["rim"][0], a["rim"][1])) * 100
        said.append(f"rim within {gap:.2f}% of the frame height, moving {speed:.1f}% a frame")
        if gap > 0.5:
            fail(cut + 1, f"the matched rim jumps {gap:.1f}% of the frame height")
    if "cap" in a:
        dz, da = abs(a["cap"][0] - b["cap"][0]), abs((a["cap"][1] - b["cap"][1] + 180) % 360 - 180)
        said.append(f"cap within {dz * 27.5:.2f} mm and {da:.1f} deg")
        if dz > 0.01 or da > 3:
            fail(6, "the MNS cap jumps")
        gap = max(math.dist(p, q) for p, q in zip(a["jar"], b["jar"])) * 100
        said.append(f"jar within {gap:.1f}% of the frame height")
        if gap > 2:
            fail(6, f"the MNS jar jumps {gap:.1f}% of the frame height")
    if "brush" in a:
        before, gap = ((p.translation - q.translation).length for p, q in zip(a["brush"], b["brush"]))
        said.append(f"brush within {gap * 27.5:.2f} mm, {before * 27.5:.1f} mm the frame before")
        if gap > 0.03 or before > 0.15:
            fail(8, f"the brush jumps {gap * 27.5:.1f} mm")
    if "row" in a:
        gap = max(math.dist(a["row"][k][:2], b["row"][k][:2]) for k in SCALE) * 100
        lean = max(abs(a["row"][k][2] - b["row"][k][2]) for k in SCALE)
        said.append(f"each jar within {gap:.1f}% of the frame height and {lean:.1f} deg of its nail")
        if gap > 2 or lean > 4:
            fail(9, f"the jars miss the nails by {gap:.1f}% and {lean:.1f} degrees")
    if "company" in a:
        one, two = a["company"][1], b["company"][1]
        for name in sorted(set(one) ^ set(two)):
            fail(9, f"{name} is in the picture on one side of the cut only")
        both = sorted(set(one) & set(two))
        speed = lambda side, k: [(side[2].get(k, side[1][k])[0][i] - side[0].get(k, side[1][k])[0][i]) / 2 for i in (0, 1)]
        gap = max(math.dist(one[k][0], two[k][0]) for k in both) * 100
        size = max(abs(one[k][1] / two[k][1] - 1) for k in both) * 100
        soft = max(abs(one[k][2] - two[k][2]) for k in both) * 100
        turned = max(math.degrees(one[k][3].rotation_difference(two[k][3]).angle) for k in both)
        pace = max(math.dist(speed(a["company"], k), speed(b["company"], k)) for k in both) * 100
        said.append(f"{len(both)} pieces stay: within {gap:.2f}% of the frame height, {size:.1f}% of their size, {soft:.2f}% of blur and {turned:.1f} deg, their speed within {pace:.2f}% a frame")
        if gap > 0.5 or size > 1.5 or soft > 0.15 or turned > 1.5 or pace > 0.6:
            fail(9, "the pieces round the nails jump on the cut")
    if a.get("sky") and b.get("sky"):
        gap = max(abs(p - q) for p, q in zip(a["sky"], b["sky"]))
        said.append(f"same gradient within {gap:.4f}")
        if gap > 0.004:
            fail(cut % END + 1, f"the gradient jumps by {gap:.3f}")
    if "petal" in a:
        gap, soft = max(math.dist(p, q) for p, q in zip(a["petal"][0], b["petal"][0])), abs(a["petal"][1] / b["petal"][1] - 1) * 100
        said.append(f"petal within {gap:.4f} and {soft:.1f}% of its blur")
        if gap > 0.01 or soft > 5:
            fail(cut % END + 1, "the petal jumps on the cut")
    if said:
        print(f"cut {cut}>{cut % END + 1}: {', '.join(said)}")
for extra in sorted(d.shot_path(1).parent.glob("dip_powder*")):
    if extra.name not in {d.shot_path(n).name for n in d.SHOTS}:
        fail("-", f"extra file {extra.name}: keep one .blend per shot, Git holds the history")
print("CHECK", f"{len(problems)} problem(s)" if problems else f"OK: {len(only)} shots checked")
sys.exit(1 if problems else 0)
