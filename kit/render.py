"""render.py: execute story/scene.py inside headless Blender (-b) and render preview stills or full frames.

Usage:
  BLENDER -b --factory-startup --python kit/render.py -- STORY --stills auto          one still per shot (50% preview size) -> STORY/stills/
  BLENDER -b --factory-startup --python kit/render.py -- STORY --stills 2.0,8.5       full-size stills at exact seconds
  BLENDER -b --factory-startup --python kit/render.py -- STORY                        full frame sequence -> STORY/frames/0001.jpg ...
  BLENDER -b --factory-startup --python kit/render.py -- STORY --frames 1-150         chunk render (resume-safe; ideal for GitHub Actions matrix)
  Add --preview for 50% size & 8 samples, --aspect 16:9|9:16 to override aspect, --save to save STORY/scene.blend.
"""
import json
import os
import sys
import time
import traceback

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
if not argv:
    sys.exit(__doc__)

STORY = os.path.abspath(argv[0])
KIT = os.path.dirname(os.path.abspath(__file__))
opt = lambda k: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else None

os.environ["STUDIO_STORY"] = STORY
if opt("--aspect"):
    os.environ["STUDIO_ASPECT"] = opt("--aspect")
if "--preview" in argv or (opt("--stills") == "auto" and "--full" not in argv):
    os.environ["STUDIO_PREVIEW"] = "1"

sys.path.insert(0, KIT)
t_start = time.time()

import bpy
import studio

try:
    studio.setup()
    scene_path = os.path.join(STORY, "scene.py")
    code = open(scene_path, encoding="utf-8").read()
    ns = {"__name__": "__scene__", "__file__": scene_path}
    exec(compile(code, scene_path, "exec"), ns)
    studio.finalize()
except Exception:
    traceback.print_exc()
    print("SCENE FAILED: fix story/scene.py (traceback above)", flush=True)
    os._exit(2)

sc = bpy.context.scene
print(
    f"SCENE BUILT in {time.time() - t_start:.1f} s: {len(bpy.data.objects)} objects, "
    f"{sc.render.resolution_x}x{sc.render.resolution_y}, frames {sc.frame_start}-{sc.frame_end}",
    flush=True,
)

# Save shot metadata so finish.py / check.py know exact planned beat-cuts
edit_meta = {
    "aspect": studio.B.aspect,
    "width": sc.render.resolution_x,
    "height": sc.render.resolution_y,
    "fps": studio.FPS,
    "shots": [{"i": s["i"], "t0": round(s["t0"], 3), "t1": round(s["t1"], 3)} for s in studio.shot_list()],
}
with open(os.path.join(STORY, "edit.json"), "w", encoding="utf-8") as f_ed:
    json.dump(edit_meta, f_ed, indent=2)

if "--save" in argv:
    blend_out = os.path.join(STORY, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    print("SAVED BLEND:", blend_out, flush=True)

stills = opt("--stills")
if stills:
    out_dir = os.path.join(STORY, opt("--out") or "stills")
    os.makedirs(out_dir, exist_ok=True)
    if stills == "auto":
        times = [((s["t0"] + s["t1"]) * 0.5, f"shot{i:02d}") for i, s in enumerate(studio.shot_list())]
    else:
        times = [(float(x), f"t{float(x):06.2f}") for x in stills.split(",")]

    sc.render.use_overwrite = True
    all_warns = []
    for t_sec, label in times:
        f = studio.fr(t_sec)
        all_warns += studio.check_framing_at(sc, f, label=f"{label}@{t_sec:.2f}s")
        sc.render.filepath = os.path.join(out_dir, f"{label}.jpg")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"still {label} at {t_sec:.2f} s (frame {f}) rendered in {time.time() - t0:.1f} s", flush=True)
    if all_warns:
        print(f"FRAMING WARNINGS ({len(all_warns)}):")
        for w in all_warns:
            print("  -", w)
    else:
        print("FRAMING CHECK: ALL VISIBLE HEADS & SILHOUETTES INSIDE SAFE BOUNDS.")
    print("STILLS DONE:", out_dir, flush=True)
else:
    frames_arg = opt("--frames")
    if frames_arg:
        a, b = (int(x) for x in frames_arg.split("-"))
        sc.frame_start = max(1, a)
        sc.frame_end = min(sc.frame_end, b)
    out_dir = os.path.join(STORY, opt("--frames-dir") or "frames")
    os.makedirs(out_dir, exist_ok=True)
    sc.render.use_overwrite = False  # Resume-safe: skips frames already rendered
    t0 = time.time()
    rendered = 0
    total = sc.frame_end - sc.frame_start + 1
    for f in range(sc.frame_start, sc.frame_end + 1):
        fp = os.path.join(out_dir, f"{f:04d}.jpg")
        if os.path.exists(fp) and os.path.getsize(fp) > 0:
            continue
        sc.frame_set(f)
        sc.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        rendered += 1
        if rendered % 25 == 0 or f == sc.frame_end:
            print(f"rendered {rendered}/{total} frames (at frame {f})", flush=True)
    print(f"RENDER DONE: {rendered} new frames (range {sc.frame_start}-{sc.frame_end}) in {(time.time() - t0) / 60:.1f} min -> {out_dir}", flush=True)

sys.stdout.flush()
os._exit(0)
