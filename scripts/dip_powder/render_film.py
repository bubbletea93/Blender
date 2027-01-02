"""Render the whole dip-powder film and join it. Type one command and walk away. If anything stops it, type the same command again.

    python scripts/dip_powder/render_film.py preview     ->  renders/dip_powder/Dip_powder_preview.mp4
    python scripts/dip_powder/render_film.py final       ->  renders/dip_powder/Dip_powder.mp4     (4K, takes hours)

Ordinary Python on Windows, not Blender. Needs ffmpeg on PATH and Blender 5.3 in its usual place, or the full path of its
blender.exe in the environment variable BLENDER. A log with the name of the film sits next to it.

Each shot is rendered by render.py in a Blender of its own. Only the frames on disk count, because Blender reports success even
after an error. When it crashes or hangs it is started again, and finished frames are never rendered twice.
"""

import contextlib
import ctypes
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter, deque
from pathlib import Path
from unittest.mock import MagicMock

REPO = Path(__file__).resolve().parents[2]
FOLDER = {"preview": "preview", "final": "frames"}
BYTES = {"preview": 1280 * 720 * 3, "final": 3840 * 2160 * 6}      # an uncompressed frame, 50 MB in 4K; as PNG they are 21 to 28 MB
VERSION = "5.3"          # the Blender the shots were made with
HANG = 600               # seconds without a new frame until Blender counts as stuck
TRIES = 5                # starts in a row without a new frame until a shot is given up
CALM = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
NOISE = ("Read blend:", "Read library:", "Saved:", "blendkit", "history step", "HIPEW")      # what Blender always says

mode = sys.argv[1] if len(sys.argv) == 2 else ""
if mode not in FOLDER:
    sys.exit("Say which film to render: preview or final")

# the shot list and what each shot links stay in dip_style.py; it expects Blender's modules, and stand-ins are enough to read it
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
for module in ("bpy", "bmesh", "mathutils", "mathutils.geometry", "numpy"):
    sys.modules[module] = MagicMock()
import dip_style as d

BLENDER = os.environ.get("BLENDER") or os.path.expandvars(rf"%ProgramFiles%\Blender Foundation\Blender {VERSION}\blender.exe")
FILM = REPO / "renders/dip_powder" / f"Dip_powder{'' if mode == 'final' else '_' + mode}.mp4"
LOG = FILM.with_suffix(".log")
TOTAL = sum(last - first + 1 for _, first, last in d.SHOTS.values())
NAME = {n: f"Shot {n} of {len(d.SHOTS)} ({slug.replace('_', ' ')})" for n, (slug, _, _) in d.SHOTS.items()}
FRAMES = {n: REPO / "renders" / d.shot_path(n).stem / FOLDER[mode] for n in d.SHOTS}
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
left, pace, fails = {}, {}, Counter()      # per shot: frames still to render, measured seconds a frame, starts in a row without a new one


def whole(path):
    """A power cut or crash can leave a PNG the right size but filled with zeros, so look at both ends."""
    with open(path, "rb") as f:
        head = f.read(8)
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 12))
        return head == b"\x89PNG\r\n\x1a\n" and f.read()[4:8] == b"IEND"


def missing(n, frames=None):
    """The frames of a shot that still have to be rendered. The rule of encode.py: not there, damaged, or older than the shot or what
    it links."""
    _, first, last = d.SHOTS[n]
    newest = max(p.stat().st_mtime for p in (d.shot_path(n), *d.linked(n)))
    todo = []
    for f in frames or range(first, last + 1):
        path = FRAMES[n] / f"frame_{f:04}.png"
        try:
            if path.stat().st_mtime < newest or not whole(path):
                todo.append(f)
        except OSError:          # not there, or being put in place this very moment
            todo.append(f)
    return todo


def say(text, details=()):
    """A line for the screen and the log. It goes to the disk at once and survives a crash; a log that cannot be written stops nothing."""
    print(f"\r{text:<78}", flush=True)
    with contextlib.suppress(OSError), open(LOG, "a", encoding="utf-8") as f:
        f.write("\n".join([time.strftime("%Y-%m-%d %H:%M:%S  ") + text, *(f"{'':21}| {s[:200]}" for s in details)]) + "\n")
        f.flush()
        os.fsync(f.fileno())


def time_left():
    """From how long the frames of each shot really took. A shot that is not measured yet counts like the average of the others."""
    if not pace:
        return "measuring the time left"
    usual = sum(pace.values()) / len(pace)
    minutes = max(1, round(sum(len(left[n]) * pace.get(n, usual) for n in left if fails[n] < TRIES) / 60))
    return "about " + (f"{minutes // 60} h " if minutes >= 60 else "") + f"{minutes % 60} min left"


def progress(n):
    """The one line on the screen that keeps changing."""
    print(f"\r{f'{NAME[n]}: {TOTAL - sum(map(len, left.values()))} of {TOTAL} frames done, {time_left()}':<78}", end="", flush=True)


def run(command, watch=lambda: True):
    """Run a program until it ends, or until watch(), asked every second, says no. Returns its exit code, None if it was ended here,
    and its last words."""
    with tempfile.TemporaryFile() as output:          # a pipe could fill up and block it
        program = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, creationflags=CALM)
        try:
            while watch() and program.poll() is None:
                time.sleep(1)
            code = program.poll()
        finally:
            if program.poll() is None:                # by its number, never by name: the user may have a Blender of their own open
                subprocess.run(["taskkill", "/PID", str(program.pid), "/T", "/F"], capture_output=True, creationflags=CALM)
                program.wait(60)
        output.seek(0)
        lines = output.read().decode("utf-8", "replace").splitlines()
        return code, [s for s in lines if s.strip() and not any(word in s for word in NOISE)][-6:]


def render(n, frames):
    """One Blender for these frames of a shot. Keeps left, pace and fails up to date and tells what went wrong."""
    before, todo, began, arrived = len(left[n]), list(frames), time.monotonic(), []

    def watch():
        while todo and not missing(n, todo[:1]):
            left[n].remove(todo.pop(0))
            arrived.append(time.monotonic())
            if len(arrived) > 1:                      # the first frame of a start also holds the loading of the shot
                pace[n] = (arrived[-1] - arrived[0]) / (len(arrived) - 1)
            progress(n)
        return time.monotonic() - (arrived or [began])[-1] < (HANG if todo else 60)      # after the last frame it only has to close

    progress(n)
    try:
        code, words = run([BLENDER, "-t", "8", "-b", d.shot_path(n), "--python-exit-code", "1",
                           "--python", Path(__file__).with_name("render.py"), "--", mode, str(todo[0]), str(todo[-1])], watch)
    finally:
        for p in FRAMES[n].glob("part_*"):            # what it was still writing
            with contextlib.suppress(OSError):        # held by a virus scanner, say; the next start clears it away
                p.unlink()
    left[n] = missing(n)
    new = max(0, before - len(left[n]))
    fails[n] = 0 if new else fails[n] + 1
    if any(f in left[n] for f in todo):
        why = f"no new frame for {HANG // 60} minutes, so Blender was ended" if code is None else f"Blender stopped, exit code {code}"
        say(f"{NAME[n]}: {why}. New frames: {new}, still missing: {len(left[n])}. Its last words are in the log.", words)
    elif not left[n]:
        say(f"{NAME[n]} is finished" + (f", {pace[n]:.1f} s a frame" if n in pace else ""))


def film():
    """Render what is missing, then join it. Returns True if there is a film."""
    say(f"---- {mode}: {TOTAL - sum(map(len, left.values()))} of {TOTAL} frames are there. Ctrl+C stops, the same command goes on.")
    # Two frames from the middle of every shot come first. Some shots are five times slower than others, so only this tells how
    # long the night will be, and a shot that cannot be rendered at all shows while somebody is still there.
    for n in left:
        if left[n]:
            middle = max(0, len(left[n]) // 2 - 1)
            render(n, left[n][middle:middle + 2])
    turns = deque(n for n in left if left[n])
    if turns:
        say(f"Every shot has been tried. Now the rest, {time_left()}.")
    while turns:
        n = turns.popleft()
        render(n, left[n])
        if left[n] and fails[n] < TRIES:
            (turns.append if fails[n] else turns.appendleft)(n)      # without a new frame it goes to the back of the line
    lost = [n for n in left if left[n]]
    for n in lost:
        say(f"{NAME[n]} was given up after {TRIES} starts without a new frame. Missing: {len(left[n])}, the first is frame {left[n][0]}.")
    if lost:
        say("So there is no film yet. Restart the computer and type the same command again: it renders only what is missing. "
            "If a shot fails again, open it in Blender, go to its first missing frame and press F12 to see what is wrong.")
        return False
    say(f"All {TOTAL} frames are there. Joining them into the film, this takes a few minutes.")
    kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(0xFF))      # ffmpeg uses every core it sees, so show it eight
    began, code = time.time(), None
    try:
        code, words = run([sys.executable, Path(__file__).with_name("encode.py"), mode])
    finally:
        if code != 0 and FILM.exists() and FILM.stat().st_mtime >= began:
            FILM.unlink()                             # half a film looks like a whole one until somebody watches it to the end
    say("The film could not be joined, the log says why. Type the same command again." if code else f"The film is ready: {FILM}", words)
    return not code


def check():
    """Look for everything that could spoil the hours to come, and end with a plain message if there is something."""
    if not Path(BLENDER).is_file():
        sys.exit(f"Blender {VERSION} is not at {BLENDER}. Install it, or put the full path of blender.exe in the variable BLENDER.")
    if f"Blender {VERSION}" not in subprocess.run([BLENDER, "--version"], capture_output=True, text=True, creationflags=CALM).stdout:
        sys.exit(f"{BLENDER} is not Blender {VERSION}, the version the shots were made with.")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not on PATH, and without it the frames cannot be joined into a film. Install it first.")
    gone = [p for n in d.SHOTS for p in (d.shot_path(n), *d.linked(n)) if not p.exists()]
    if gone:
        sys.exit(f"{gone[0]} is missing. Get it back from Git first.")
    kernel32.CreateMutexW(None, False, "dip powder render_film")      # a name for one program only; Windows frees it even after a crash
    if ctypes.get_last_error() == 183:
        sys.exit("This is already running in another window. Leave it alone, or stop it there with Ctrl+C first.")
    left.update((n, missing(n)) for n in d.SHOTS)
    need, free = sum(map(len, left.values())) * BYTES[mode] / 1e9 + 5, shutil.disk_usage(REPO).free / 1e9
    if free < need:
        sys.exit(f"The disk is too full: up to {need:.0f} GB are needed and {free:.0f} GB are free. Make room first.")


def leash():
    """Put this script and all it starts into a Windows job that ends with it. Otherwise Blender would go on alone when the window
    is closed, and get in the way of the next start."""
    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel32.CreateJobObjectW(None, None))
    limits = (ctypes.c_uint32 * 36)()                 # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    limits[4] = 0x2000                                # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    kernel32.SetInformationJobObject(job, 9, limits, ctypes.sizeof(limits))
    kernel32.AssignProcessToJobObject(job, ctypes.c_void_p(-1))       # -1 is this script


def stop(*_):
    signal.signal(signal.SIGINT, signal.SIG_IGN)      # an impatient second Ctrl+C must not interrupt the cleaning up
    raise KeyboardInterrupt


signal.signal(signal.SIGINT, stop)
done = False
try:
    check()
    leash()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    kernel32.SetThreadExecutionState(0x80000001)      # keep Windows awake; the screen may go dark
    done = film()
except KeyboardInterrupt:
    say(f"Stopped. Finished frames are kept. To go on, type the same command again:  python scripts/dip_powder/render_film.py {mode}")
except subprocess.TimeoutExpired:
    say("Blender is stuck and cannot be ended. Restart the computer, then type the same command again.")
finally:
    kernel32.SetThreadExecutionState(0x80000000)
sys.exit(not done)
