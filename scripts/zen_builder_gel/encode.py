"""Join the six rendered ZEN shots into one MP4. Run with ordinary Python, not Blender.

    python scripts/zen_builder_gel/encode.py preview     ->  renders/zen_builder_gel/ZEN_builder_gel_preview.mp4
    python scripts/zen_builder_gel/encode.py final       ->  renders/zen_builder_gel/ZEN_builder_gel.mp4

Needs ffmpeg on PATH. It stops if any of the 720 frames is missing, damaged, or older than its shot
or the library, so a half-rendered or out-of-date film never slips through.
H.264, 8-bit, 30 fps, no sound: plays on phones, computers and salon TVs.
"""

import re
import subprocess
import sys
from pathlib import Path

def whole(path):
    """A power cut or crash can leave a PNG the right size but filled with zeros, so look at both ends."""
    with open(path, "rb") as f:
        head = f.read(8)
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 12))
        return head == b"\x89PNG\r\n\x1a\n" and f.read()[4:8] == b"IEND"


REPO = Path(__file__).resolve().parents[2]
mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
if mode not in ("preview", "final"):
    sys.exit("Say which film to join: preview or final")

# the shot list stays in zen_style.py; it is read as text because that module needs Blender
style = (Path(__file__).parent / "zen_style.py").read_text(encoding="utf-8")
shots = [(int(n), slug, int(a), int(b)) for n, slug, a, b in re.findall(r'^\s+(\d): \("(\w+)", (\d+), (\d+)\),$', style, re.M)]
if [n for n, *_ in shots] != [1, 2, 3, 4, 5, 6]:
    sys.exit("Could not read the shot list from zen_style.py")

library = (REPO / "assets/products/zen_builder_gel.blend").stat().st_mtime
frames, missing, stale, damaged = [], [], [], []
for n, slug, first, last in shots:
    stem = f"zen_builder_gel_{n:02}_{slug}"
    newest = max(library, (REPO / f"scenes/{stem}.blend").stat().st_mtime)
    for f in range(first, last + 1):
        p = REPO / "renders" / stem / ("preview" if mode == "preview" else "frames") / f"frame_{f:04}.png"
        if not p.exists():
            missing.append(f)
        elif p.stat().st_mtime < newest:
            stale.append(f)
        elif not whole(p):
            damaged.append(f)
        frames.append(p)
for what, which in (("missing", missing), ("older than the shot or library", stale), ("damaged", damaged)):
    if which:
        sys.exit(f"{len(which)} frames are {what}, starting at {which[0]}. Render them first with render.py -- {mode}")

out = REPO / "renders/zen_builder_gel" / f"ZEN_builder_gel{'_preview' if mode == 'preview' else ''}.mp4"
out.parent.mkdir(parents=True, exist_ok=True)
command = [
    "ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", "30", "-c:v", "png", "-i", "-",
    "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
    "-c:v", "libx264", "-preset", "slow", "-crf", "16" if mode == "preview" else "14",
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
