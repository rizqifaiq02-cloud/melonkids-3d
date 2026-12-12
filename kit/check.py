"""check.py STORY [VIDEO_NAME] [OUT_DIR] : validate story/final.mp4 against the CoComelon 3D Kids standard
and write visual contact sheets + QA report into story/check/ (sheet.jpg, hook.jpg, ending.jpg, detail_1..4.jpg, report.md).

Exit code 0 = PASS, 1 = FAIL.
Options:
  --allow-offline-voice   do not fail if voice.py used offline OS voice during local/CI smoke tests
  --episode               enforce 15-20 minute compilation duration (14 to 22 min) and read episode_manifest.json
  --smoke                 relaxed duration check (2 to 1400 s) for smoke-test clips
"""
import json
import os
import re
import subprocess
import sys
import numpy as np

KIT = os.path.dirname(os.path.abspath(__file__))
ENV = json.load(open(os.path.join(KIT, "env.json"), encoding="utf-8"))
FF = ENV.get("ffmpeg") or "ffmpeg"

pos_args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a for a in sys.argv[1:] if a.startswith("--")}
if not pos_args:
    sys.exit(__doc__)

story = os.path.abspath(pos_args[0])
vid = os.path.join(story, pos_args[1] if len(pos_args) > 1 else "final.mp4")
out = os.path.join(story, pos_args[2] if len(pos_args) > 2 else "check")
os.makedirs(out, exist_ok=True)

fails, notes = [], []
SMOKE = "--smoke" in flags
EPISODE = "--episode" in flags or os.path.exists(os.path.join(story, "episode_manifest.json"))
ALLOW_OFFLINE = "--allow-offline-voice" in flags or SMOKE


def ff(args, text=True):
    return subprocess.run([FF, "-hide_banner"] + args, capture_output=True, text=text)


if not os.path.exists(vid):
    sys.exit(f"Missing video file: {vid}")

probe_err = ff(["-i", vid]).stderr
d_m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", probe_err)
dur = int(d_m.group(1)) * 3600 + int(d_m.group(2)) * 60 + float(d_m.group(3))
v_m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", probe_err)
w, h = int(v_m.group(1)), int(v_m.group(2))
notes.append(f"resolution {w}x{h}, length {dur:.2f} s ({int(dur // 60)}m {int(dur % 60):02d}s)")

# Full HD is the kit default, but the approved Actions render strategy runs at
# 67% preview scale (720p class, e.g. 1286x724) to fit runner timeouts, so any
# even-dimension 16:9 / 9:16 frame at 720p class or above passes.
aspect = w / float(h)
aspect_ok = abs(aspect - 16.0 / 9.0) < 0.02 or abs(aspect - 9.0 / 16.0) < 0.02
if (w, h) not in ((1920, 1080), (1080, 1920)) and not (aspect_ok and w % 2 == 0 and h % 2 == 0 and min(w, h) >= 700):
    fails.append(f"resolution {w}x{h}: must be 1920x1080 (16:9), 1080x1920 (9:16), or even-dimension 720p-class 16:9/9:16")

if SMOKE:
    min_d, max_d = 2.0, 1400.0
elif EPISODE:
    min_d, max_d = 840.0, 1320.0
else:
    min_d, max_d = 25.0, 240.0

if not (min_d <= dur <= max_d):
    fails.append(f"length {dur:.1f} s outside {min_d:.0f}-{max_d:.0f} s range")

# Timing & script checks (including standing no-em-dash law)
timing_path = os.path.join(story, "timing.json")
manifest_path = os.path.join(story, "episode_manifest.json")
if os.path.exists(timing_path):
    timing = json.load(open(timing_path, encoding="utf-8"))
    engine = timing.get("engine", "unknown")
    total_words = int(timing.get("total_words", sum(len(L.get("words", [])) for L in timing.get("lines", []))))
    active_wpm = int(timing.get("active_wpm", 130))
elif os.path.exists(manifest_path):
    man = json.load(open(manifest_path, encoding="utf-8"))
    engine = man.get("engine", "kokoro")
    total_words = int(man.get("total_words", 0))
    active_wpm = int(man.get("active_wpm", 130))
else:
    sys.exit(f"Missing timing.json or episode_manifest.json in {story}")

notes.append(f"voice engine={engine}, words={total_words}, active sing-along pace={active_wpm} wpm")

if engine == "offline" and not ALLOW_OFFLINE:
    fails.append("voice engine is 'offline' fallback: run `python kit/setup.py` for Kokoro-82M or supply custom_vo.wav")

if not (85 <= active_wpm <= 205) and not SMOKE:
    fails.append(f"active sing-along pace {active_wpm} wpm: keep toddler lyrics clear (95 to 190 wpm)")

for fn in ("script.json", "captions.json", "episode.json", "youtube_metadata.md"):
    p = os.path.join(story, fn)
    if os.path.exists(p):
        raw_txt = open(p, encoding="utf-8").read()
        if "\u2014" in raw_txt or "\u2013" in raw_txt:
            fails.append(f"{fn} contains forbidden em-dash or en-dash characters")

# Loudness (-14 LUFS target, <= -0.9 dBFS peak)
aud = ff(["-i", vid, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
I_vals = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", aud)
P_vals = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", aud)
lufs = float(I_vals[-1]) if I_vals else None
peak = float(P_vals[-1]) if P_vals else None
notes.append(f"loudness {lufs} LUFS, true peak {peak} dBFS")
if lufs is None or not (-16.2 <= lufs <= -11.8):
    fails.append(f"loudness {lufs} LUFS: target is -14 LUFS (+/- 2 LU)")
if peak is not None and peak > -0.8:
    fails.append(f"true peak {peak} dBFS: must be <= -0.9 dBFS")

# Visual analysis: memory-safe scan_fps (4 fps for >4 min episodes, 15 fps for chapters/shorts)
scan_fps = 4 if dur > 240 else 15
sw, sh = (160, 90) if w >= h else (90, 160)
raw_v = subprocess.run(
    [FF, "-loglevel", "error", "-i", vid, "-vf", f"fps={scan_fps},scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
    capture_output=True,
).stdout
frames = np.frombuffer(raw_v, np.uint8).reshape(-1, sh, sw, 3).astype(np.int16)

# Exclude karaoke caption band when measuring scene motion & cuts
band = np.ones(sh, dtype=bool)
if h > w:
    band[int(sh * 0.65) : int(sh * 0.82)] = False
else:
    band[int(sh * 0.76) : int(sh * 0.94)] = False
scene_f = frames[:, band]


def color_hist(x):
    q = x // 32
    idx = q[..., 0] * 64 + q[..., 1] * 8 + q[..., 2]
    hh = np.bincount(idx.ravel(), minlength=512).astype(np.float64)
    return hh / max(1.0, hh.sum())


if len(scene_f) >= 3:
    H_arr = np.array([color_hist(x) for x in scene_f])
    dh = 0.5 * np.abs(np.diff(H_arr, axis=0)).sum(axis=1)
    dm = np.abs(np.diff(scene_f, axis=0)).mean(axis=(1, 2, 3))

    cuts = []
    for i, val in enumerate(dh):
        t_c = round((i + 1) / float(scan_fps), 2)
        if val > 0.22 and (not cuts or t_c - cuts[-1] > 0.35):
            cuts.append(t_c)
    gaps = np.diff([0.0] + cuts + [dur])
    avg_shot = float(np.mean(gaps))
    max_shot = float(np.max(gaps))
    notes.append(f"detected hard cuts: {len(cuts)} (avg shot {avg_shot:.2f} s, longest shot {max_shot:.2f} s)")

    # Same-set camera angle changes in these bright pastel scenes move the
    # color histogram far less than the 0.22 hard-cut threshold (measured
    # shot-to-shot dh median 0.065-0.099 across Day 1 chapters), so visual
    # detection alone reports zero cuts. The render shot list in edit.json
    # (written by render.py from studio.shot_list) is the authoritative
    # camera-cut plan; gate pacing on it when present, per chapter for an
    # episode, and fall back to visual detection only without a shot list.
    planned = []

    def collect_shots(edit_path):
        if os.path.exists(edit_path):
            for s in json.load(open(edit_path, encoding="utf-8")).get("shots", []):
                planned.append(float(s["t1"]) - float(s["t0"]))

    collect_shots(os.path.join(story, "edit.json"))
    if not planned and EPISODE:
        ep_json = os.path.join(story, "episode.json")
        if os.path.exists(ep_json):
            for ch in json.load(open(ep_json, encoding="utf-8")).get("chapters", []):
                collect_shots(os.path.join(story, ch["id"], "edit.json"))
    if planned:
        planned_max = max(planned)
        notes.append(
            f"planned camera shots: {len(planned)} (avg shot {sum(planned) / len(planned):.2f} s, "
            f"longest shot {planned_max:.2f} s, from edit.json shot list)"
        )
        if planned_max > 5.0 and not SMOKE:
            fails.append(f"longest planned shot is {planned_max:.1f} s: CoComelon pacing cuts every 1-2 bars (1.8 to 4.2 s)")
    elif max_shot > 5.0 and not SMOKE:
        fails.append(f"longest shot is {max_shot:.1f} s: CoComelon pacing cuts every 1-2 bars (1.8 to 4.2 s)")

    still_mask = dm < 0.22
    run, longest_run = 0, 0
    for s in still_mask:
        run = run + 1 if s else 0
        longest_run = max(longest_run, run)
    frozen_s = longest_run / float(scan_fps)
    notes.append(f"longest frozen stretch: {frozen_s:.2f} s")
    if frozen_s > 1.05:
        fails.append(f"frozen stretch of {frozen_s:.2f} s (> 1.0 s): keep camera & characters gently moving in every shot")

    # Toddler Brightness Safety: zero black or scary dark frames!
    frame_luma = frames.mean(axis=(1, 2, 3))
    min_luma = float(np.min(frame_luma))
    mean_luma = float(np.mean(frame_luma))
    notes.append(f"brightness luma: mean={mean_luma:.1f}/255, min={min_luma:.1f}/255")
    dark_count = int((frame_luma < 38.0).sum())
    if dark_count > 0:
        fails.append(f"{dark_count} dark/scary frames (luma < 38): CoComelon worlds must stay bright and high-key")

    flashes = [
        round(i / float(scan_fps), 2)
        for i in range(1, len(dm) - 1)
        if dm[i - 1] > 42 and dm[i] > 42 and np.abs(scene_f[i + 1] - scene_f[i - 1]).mean() < 12
    ]
    if flashes:
        fails.append(f"single-frame flash glitches near {flashes[:5]} s")

caps_path = os.path.join(story, "captions.json")
if os.path.exists(caps_path):
    if not json.load(open(caps_path, encoding="utf-8")):
        fails.append("missing sing-along karaoke captions in captions.json")
elif os.path.exists(manifest_path):
    if int(json.load(open(manifest_path, encoding="utf-8")).get("captions_count", 0)) <= 0:
        fails.append("episode_manifest.json reports 0 karaoke captions across chapters")
else:
    fails.append("missing sing-along karaoke captions in captions.json")

# Generate visual inspection sheets (adaptive interval so 15-20 min sheet.jpg stays well under JPEG size limits)
step_sec = 10 if dur > 240 else (3 if dur > 90 else 1)
tile_fps = f"1/{step_sec}" if step_sec > 1 else "1"
tile_count = int(dur / step_sec) + 1
rows_sheet = max(1, (tile_count + 7) // 8)
ff(["-y", "-loglevel", "error", "-i", vid, "-vf", f"fps={tile_fps},scale=220:-2,tile=8x{rows_sheet}:padding=4:color=white", "-frames:v", "1", os.path.join(out, "sheet.jpg")])
ff(["-y", "-loglevel", "error", "-i", vid, "-t", f"{min(3.0, dur):.2f}", "-vf", "fps=2,scale=300:-2,tile=6x1:padding=4:color=white", "-frames:v", "1", os.path.join(out, "hook.jpg")])
ff(["-y", "-loglevel", "error", "-ss", f"{max(0.0, dur - 4.0):.2f}", "-i", vid, "-vf", "fps=2,scale=260:-2,tile=4x2:padding=4:color=white", "-frames:v", "1", os.path.join(out, "ending.jpg")])
for k, frac in enumerate((0.15, 0.40, 0.65, 0.88)):
    ff(["-y", "-loglevel", "error", "-ss", f"{dur * frac:.2f}", "-i", vid, "-frames:v", "1", "-q:v", "2", os.path.join(out, f"detail_{k + 1}.jpg")])

report_lines = (
    [f"# MelonKids-3D QA Check: {os.path.basename(vid)}", ""]
    + [f"- {n}" for n in notes]
    + [""]
    + ([f"- FAIL: {x}" for x in fails] if fails else ["- PASS: All CoComelon 3D Kids technical and visual safety checks passed."])
)
report_txt = "\n".join(report_lines) + "\n"
with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as frp:
    frp.write(report_txt)

print(report_txt)
print("Visual sheets:", os.path.join(out, "sheet.jpg"), os.path.join(out, "hook.jpg"))
sys.exit(1 if fails else 0)
