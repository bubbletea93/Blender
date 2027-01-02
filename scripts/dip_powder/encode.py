"""Join the ten rendered dip-powder shots into one MP4. Run with ordinary Python, not Blender.

    python scripts/dip_powder/encode.py preview     ->  renders/dip_powder/Dip_powder_preview.mp4
    python scripts/dip_powder/encode.py final       ->  renders/dip_powder/Dip_powder.mp4

Needs ffmpeg on PATH. It stops if any frame is missing, damaged, or older than its shot
or the assets it links, so a half-rendered or out-of-date film never slips through.
H.264, 8-bit, 30 fps, no sound: plays on phones, computers and salon TVs, and loops without a seam.
"""

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock


def whole(path):
    """A power cut or crash can leave a PNG the right size but filled with zeros, so look at both ends."""
    with open(path, "rb") as f:
        head = f.read(8)
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 12))
        return head == b"\x89PNG\r\n\x1a\n" and f.read()[4:8] == b"IEND"


REPO = Path(__file__).resolve().parents[2]
FOLDER = {"draft": "draft", "preview": "preview", "final": "frames"}
mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
if mode not in FOLDER:
    sys.exit("Say which film to join: draft, preview or final")

# the shot list and what each shot links stay in dip_style.py; it expects Blender's modules, and stand-ins are enough to read it
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
for module in ("bpy", "bmesh", "mathutils", "mathutils.geometry", "numpy"):
    sys.modules[module] = MagicMock()
import dip_style as d

frames, missing, stale, damaged = [], [], [], []
for n, (slug, first, last) in d.SHOTS.items():
    stem = f"dip_powder_{n:02}_{slug}"
    newest = max(p.stat().st_mtime for p in (REPO / f"scenes/{stem}.blend", *d.linked(n)))
    for f in range(first, last + 1):
        p = REPO / "renders" / stem / FOLDER[mode] / f"frame_{f:04}.png"
        if not p.exists():
            missing.append((n, f))
        elif p.stat().st_mtime < newest:
            stale.append((n, f))
        elif not whole(p):
            damaged.append((n, f))
        frames.append(p)
for what, which in (("missing", missing), ("older than the shot or its assets", stale), ("damaged", damaged)):
    if which:
        sys.exit(f"{len(which)} frames are {what}, the first is shot {which[0][0]}, frame {which[0][1]}. Render them first with render.py -- {mode}")

out = REPO / "renders/dip_powder" / f"Dip_powder{'' if mode == 'final' else '_' + mode}.mp4"
out.parent.mkdir(parents=True, exist_ok=True)
command = [
    "ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", "30", "-c:v", "png", "-i", "-",
    "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
    "-c:v", "libx264", "-preset", "slow", "-crf", "14" if mode == "final" else "16",
    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
    "-movflags", "+faststart", str(out),
]
job = subprocess.Popen(command, stdin=subprocess.PIPE)
for p in frames:
    job.stdin.write(p.read_bytes())
job.stdin.close()
if job.wait():
    sys.exit("ffmpeg failed")
print(f"{out}  {len(frames)} frames, {len(frames) / 30:.1f} s, {out.stat().st_size / 1e6:.1f} MB")
