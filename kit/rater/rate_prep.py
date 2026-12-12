"""rate_prep.py STORY [VIDEO_NAME] : extract blind-critic inspection sheets and metrics.md into STORY/rate/
so RATER_PROMPT.md can score the finished episode objectively.
"""
import json
import os
import re
import subprocess
import sys
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
KIT = _PARENT if os.path.exists(os.path.join(_PARENT, "env.json")) else os.path.join(_PARENT, "kit")
ENV = json.load(open(os.path.join(KIT, "env.json"), encoding="utf-8")) if os.path.exists(os.path.join(KIT, "env.json")) else {}
FF = ENV.get("ffmpeg") or "ffmpeg"

if len(sys.argv) < 2:
    sys.exit("Usage: python kit/rater/rate_prep.py STORY_DIR [final.mp4]")

story = os.path.abspath(sys.argv[1])
vid = os.path.join(story, sys.argv[2] if len(sys.argv) > 2 else "final.mp4")
out = os.path.join(story, "rate")
os.makedirs(out, exist_ok=True)


def ff(args):
    return subprocess.run([FF, "-hide_banner"] + args, capture_output=True, text=True)


err = ff(["-i", vid]).stderr
dm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
vm = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
w, h = int(vm.group(1)), int(vm.group(2))

aud = ff(["-i", vid, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
I_vals = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", aud)
P_vals = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", aud)
lufs = float(I_vals[-1]) if I_vals else None
peak = float(P_vals[-1]) if P_vals else None

scan_fps = 4 if dur > 240 else 15
sw, sh = (160, 90) if w >= h else (90, 160)
raw = subprocess.run(
    [FF, "-loglevel", "error", "-i", vid, "-vf", f"fps={scan_fps},scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
    capture_output=True,
).stdout
f = np.frombuffer(raw, np.uint8).reshape(-1, sh, sw, 3).astype(np.int16)
luma = f.mean(axis=(1, 2, 3))
dm_f = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2, 3)) if len(f) > 1 else np.zeros(1)
run = longest = 0
for s in (dm_f < 0.22):
    run = run + 1 if s else 0
    longest = max(longest, run)

beats = json.load(open(os.path.join(story, "beats.json"), encoding="utf-8")) if os.path.exists(os.path.join(story, "beats.json")) else {}
timing = json.load(open(os.path.join(story, "timing.json"), encoding="utf-8")) if os.path.exists(os.path.join(story, "timing.json")) else {}
edit = json.load(open(os.path.join(story, "edit.json"), encoding="utf-8")) if os.path.exists(os.path.join(story, "edit.json")) else {}

# Extract critic images
ff(["-y", "-loglevel", "error", "-i", vid, "-frames:v", "1", "-q:v", "2", os.path.join(out, "first_frame.jpg")])
ff(["-y", "-loglevel", "error", "-i", vid, "-t", "1", "-vf", "fps=4,scale=320:-2,tile=4x1:padding=4:color=white", "-frames:v", "1", os.path.join(out, "hook_1s.jpg")])
ff(["-y", "-loglevel", "error", "-i", vid, "-t", f"{min(3.0, dur):.2f}", "-vf", "fps=2,scale=300:-2,tile=6x1:padding=4:color=white", "-frames:v", "1", os.path.join(out, "hook.jpg")])
step_sec = 10 if dur > 240 else (3 if dur > 90 else 1)
tile_fps = f"1/{step_sec}" if step_sec > 1 else "1"
rows = max(1, (int(dur / step_sec) + 8) // 8)
ff(["-y", "-loglevel", "error", "-i", vid, "-vf", f"fps={tile_fps},scale=220:-2,tile=8x{rows}:padding=4:color=white", "-frames:v", "1", os.path.join(out, "sheet.jpg")])
ff(["-y", "-loglevel", "error", "-ss", f"{max(0.0, dur - 4.0):.2f}", "-i", vid, "-vf", "fps=2,scale=260:-2,tile=4x2:padding=4:color=white", "-frames:v", "1", os.path.join(out, "ending.jpg")])
for k, frac in enumerate((0.15, 0.40, 0.65, 0.88)):
    ff(["-y", "-loglevel", "error", "-ss", f"{dur * frac:.2f}", "-i", vid, "-frames:v", "1", "-q:v", "2", os.path.join(out, f"detail_{k + 1}.jpg")])

lines_md = [
    "# Episode Metrics for Blind Rater",
    "",
    f"- Resolution: {w}x{h}",
    f"- Duration: {dur:.2f} s",
    f"- Musical Grid: {beats.get('bpm', 'n/a')} BPM, {beats.get('bars', 'n/a')} bars, style `{beats.get('style', 'n/a')}`, SFX count: {len(beats.get('sfx', []))}",
    f"- Planned Shots: {len(edit.get('shots', []))}",
    f"- Longest Frozen Stretch: {longest / float(scan_fps):.2f} s",
    f"- Brightness Luma (0-255): mean={float(luma.mean()):.1f}, min={float(luma.min()):.1f}",
    f"- Integrated Loudness: {lufs} LUFS, True Peak: {peak} dBFS",
    f"- Voice Engine: {timing.get('engine', 'n/a')}, Active Sing-Along WPM: {timing.get('active_wpm', 'n/a')}",
    "",
    "## Timed Sing-Along Transcript",
    "",
]
for L in timing.get("lines", []):
    lines_md.append(f"- [{L['start']:.2f}s - {L['end']:.2f}s] ({L.get('who', 'all')}, bar {L.get('bar', '?')}): {L['text']}")

metrics_path = os.path.join(out, "metrics.md")
with open(metrics_path, "w", encoding="utf-8") as fm:
    fm.write("\n".join(lines_md) + "\n")

print("RATE PREP DONE:", out)
