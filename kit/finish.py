"""finish.py STORY : combine story/frames/*.jpg + story/voice.wav (+ story/music.wav + story/sfx.wav) -> story/final.mp4

Features tailored to the CoComelon 3D Preschool Formula:
  - Auto-detects 16:9 (1920x1080) or 9:16 (1080x1920).
  - Candy-clean high-key grade: soft highlight bloom, warm sunny lift, +12% clean saturation, ZERO dark edge vignette.
  - Sing-along bouncing-ball karaoke captions: rounded pill backdrop, thick-outlined white words where the active word
    pops in Sunny Yellow (#FFE135) and a cute watermelon-pink/green bouncing ball hops from word to word on the beat.
  - 3-stem audio master (voice + nursery music at -11 dB + toy SFX at -5 dB) normalized to -14 LUFS (-1.5 dBTP).

Options:
  --no-captions, --no-grade, --grade 1.0, --music-db -11, --sfx-db -5, --frames-dir frames, --out final.mp4
"""
import glob
import json
import math
import os
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KIT = os.path.dirname(os.path.abspath(__file__))
ENV = json.load(open(os.path.join(KIT, "env.json"), encoding="utf-8"))
FF = ENV.get("ffmpeg") or "ffmpeg"

argv = sys.argv[1:]
if not argv:
    sys.exit(__doc__)
story = os.path.abspath(argv[0])
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else d

FPS = 30
_FONT_CACHE = {}


def get_font(size):
    size = max(14, int(size))
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    candidates = [
        ENV.get("font", ""),
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if p and os.path.exists(p):
            try:
                ft = ImageFont.truetype(p, size)
                try:
                    axes = ft.get_variation_axes()
                    ft.set_variation_by_axes([
                        min(a["maximum"], 900) if "weight" in str(a.get("name", "")).lower() or a.get("minimum", 0) >= 100 else a["default"]
                        for a in axes
                    ])
                except Exception:
                    pass
                _FONT_CACHE[size] = ft
                return ft
            except Exception:
                pass
    ft = ImageFont.load_default()
    _FONT_CACHE[size] = ft
    return ft


def build_karaoke_phrases(timing, is_portrait=False):
    """Split lyric lines into toddler-friendly sing-along phrases with per-word timestamps."""
    max_words = 3 if is_portrait else 6
    max_chars = 18 if is_portrait else 36
    phrases = []

    for L in timing.get("lines", []):
        words = L.get("words", [])
        cur = []
        for w in words:
            txt = str(w["w"]).strip()
            if not txt:
                continue
            cand_len = len(" ".join(x["w"] for x in cur + [w]))
            if cur and (len(cur) >= max_words or cand_len > max_chars):
                phrases.append({
                    "text": " ".join(x["w"] for x in cur),
                    "s": round(float(cur[0]["s"]), 3),
                    "e": round(float(cur[-1]["e"]) + 0.28, 3),
                    "words": cur,
                })
                cur = []
            cur.append({"w": txt, "s": float(w["s"]), "e": float(w["e"])})
        if cur:
            phrases.append({
                "text": " ".join(x["w"] for x in cur),
                "s": round(float(cur[0]["s"]), 3),
                "e": round(float(cur[-1]["e"]) + 0.35, 3),
                "words": cur,
            })

    # Prevent overlap with next phrase
    for i in range(len(phrases) - 1):
        if phrases[i]["e"] > phrases[i + 1]["s"]:
            phrases[i]["e"] = phrases[i + 1]["s"]
    return phrases


def candy_grade(im, k=1.0):
    """Bright CoComelon candy-pastel finish grade: soft highlight bloom, sunny lift, +12% clean saturation, NO dark vignette."""
    a = np.asarray(im, dtype=np.float32) / 255.0
    h, w, _ = a.shape
    luma_w = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum = a @ luma_w

    # Soft toyetic highlight glow
    hi = np.clip((lum - 0.74) / 0.26, 0.0, 1.0)[..., None] * a
    small = Image.fromarray((hi * 255.0).astype(np.uint8)).resize((max(16, w // 6), max(16, h // 6)), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(7))
    bloom = np.asarray(small.resize((w, h), Image.BILINEAR), dtype=np.float32) / 255.0
    a = a + 0.16 * k * bloom * (1.0 - a)

    # Gentle pastel shadow lift (keeps darks friendly) + warm sun kiss on highlights
    l3 = lum[..., None]
    sh = np.clip(1.0 - l3 / 0.40, 0.0, 1.0)
    hl = np.clip((l3 - 0.55) / 0.45, 0.0, 1.0)
    a = a + k * (
        sh * np.array([0.014, 0.018, 0.026], dtype=np.float32)
        + hl * np.array([0.018, 0.010, -0.008], dtype=np.float32)
    )

    # Clean +12% saturation + soft contrast
    l2 = (a @ luma_w)[..., None]
    a = np.clip(l2 + (a - l2) * (1.0 + 0.12 * k), 0.0, 1.0)
    a = a + 0.10 * k * (a * a * (3.0 - 2.0 * a) - a)
    return Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8))


def draw_karaoke_overlay(base_im, phrase, t, W, H):
    """Draw sing-along phrase pill, active sunny-yellow popping word, and parabolic bouncing melon ball!"""
    is_portrait = H > W
    base_px = int(H * (0.040 if is_portrait else 0.062))
    stroke = max(4, int(base_px * 0.11))
    ft = get_font(base_px)

    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    space_w = int(base_px * 0.34)
    words = phrase["words"]

    # Measure word widths, shrinking font slightly if phrase is very wide
    while True:
        boxes = [dummy.textbbox((0, 0), w["w"], font=ft, stroke_width=stroke) for w in words]
        widths = [b[2] - b[0] for b in boxes]
        heights = [b[3] - b[1] for b in boxes]
        total_w = sum(widths) + space_w * max(0, len(words) - 1)
        if total_w <= W * 0.86 or base_px <= 30:
            break
        base_px -= 4
        stroke = max(3, int(base_px * 0.11))
        ft = get_font(base_px)

    max_h = max(heights) if heights else base_px
    cy = int(H * (0.73 if is_portrait else 0.855))
    x0 = int((W - total_w) // 2)

    # Allocate only the compact karaoke banner strip (10x faster than full-frame RGBA composite!)
    pad_x, pad_y = int(base_px * 0.52), int(base_px * 0.34)
    hop_headroom = int(base_px * 1.15)
    bx0 = max(0, x0 - pad_x - 16)
    by0 = max(0, cy - max_h // 2 - pad_y - hop_headroom)
    bx1 = min(W, x0 + total_w + pad_x + 16)
    by1 = min(H, cy + max_h // 2 + pad_y + 16)
    bw_strip, bh_strip = max(16, bx1 - bx0), max(16, by1 - by0)

    overlay = Image.new("RGBA", (bw_strip, bh_strip), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    pill_box = [
        x0 - pad_x - bx0,
        cy - max_h // 2 - pad_y - by0,
        x0 + total_w + pad_x - bx0,
        cy + max_h // 2 + pad_y - by0,
    ]
    d.rounded_rectangle(pill_box, radius=int(max_h * 0.65), fill=(18, 32, 58, 118), outline=(255, 255, 255, 90), width=3)

    # Compute word center X positions and active word index
    centers = []
    cur_x = x0 - bx0
    cy_loc = cy - by0
    active_idx = -1
    for idx, (w, bw, bb) in enumerate(zip(words, widths, boxes)):
        cx_w = cur_x + bw // 2
        centers.append(cx_w)
        if w["s"] - 0.04 <= t <= w["e"] + 0.06:
            active_idx = idx

        is_active = (idx == active_idx)
        y_off = -int(base_px * 0.10) if is_active else 0
        fill_c = (255, 225, 53, 255) if is_active else (255, 255, 255, 255)
        tx = cur_x - bb[0]
        ty = cy_loc - max_h // 2 - bb[1] + y_off

        # Drop shadow + thick navy outline
        d.text((tx + 2, ty + 4), w["w"], font=ft, fill=(0, 0, 0, 120), stroke_width=stroke, stroke_fill=(0, 0, 0, 120))
        d.text((tx, ty), w["w"], font=ft, fill=fill_c, stroke_width=stroke, stroke_fill=(16, 26, 48, 255))
        cur_x += bw + space_w

    # Parabolic Bouncing CoComelon Ball hopping across words!
    if words and centers:
        ball_top_base = cy_loc - max_h // 2 - int(base_px * 0.36)
        hop_h = int(base_px * 0.58)
        bx, by = centers[0], ball_top_base
        if t <= words[0]["s"]:
            bx, by = centers[0], ball_top_base
        elif t >= words[-1]["e"]:
            bx, by = centers[-1], ball_top_base
        else:
            for idx, w in enumerate(words):
                if t <= w["e"]:
                    u = max(0.0, min(1.0, (t - w["s"]) / max(0.06, w["e"] - w["s"])))
                    next_cx = centers[min(len(centers) - 1, idx + 1)]
                    glide = max(0.0, (u - 0.45) / 0.55) if idx + 1 < len(centers) else 0.0
                    bx = int(centers[idx] + (next_cx - centers[idx]) * glide)
                    by = int(ball_top_base - math.sin(u * math.pi) * hop_h)
                    break
                if idx + 1 < len(words) and w["e"] < t < words[idx + 1]["s"]:
                    u = (t - w["e"]) / max(0.02, words[idx + 1]["s"] - w["e"])
                    bx = int(centers[idx] + (centers[idx + 1] - centers[idx]) * u)
                    by = int(ball_top_base - math.sin(u * math.pi) * hop_h * 0.6)
                    break

        br = max(10, int(base_px * 0.24))
        d.ellipse([bx - br - 3, by - br - 3, bx + br + 3, by + br + 3], fill=(48, 209, 88, 255), outline=(16, 26, 48, 255), width=3)
        d.ellipse([bx - br + 2, by - br + 2, bx + br - 2, by + br - 2], fill=(255, 75, 110, 255))
        sr = max(3, br // 3)
        d.ellipse([bx - br // 2, by - br // 2, bx - br // 2 + sr, by - br // 2 + sr], fill=(255, 255, 255, 245))

    base_im.paste(overlay, (bx0, by0), overlay)
    return base_im


def main():
    frames_dir = os.path.join(story, opt("--frames-dir", "frames"))
    frames = sorted(glob.glob(os.path.join(frames_dir, "*.jpg"))) + sorted(glob.glob(os.path.join(frames_dir, "*.png")))
    if not frames:
        sys.exit(f"No rendered frames found in {frames_dir}: run kit/render.py first")

    first_im = Image.open(frames[0]).convert("RGB")
    edit_path = os.path.join(story, "edit.json")
    beats_path = os.path.join(story, "beats.json")
    if os.path.exists(edit_path):
        W, H = first_im.size
    elif os.path.exists(beats_path) and json.load(open(beats_path, encoding="utf-8")).get("aspect") == "9:16":
        W, H = 1080, 1920
    else:
        W, H = (1080, 1920) if first_im.height > first_im.width else (1920, 1080)
    # libx264/yuv420p requires even dimensions; rendered frames can be odd
    # (e.g. 1286x723 at 720p), so round up to the nearest even size.
    W += W % 2
    H += H % 2

    timing = json.load(open(os.path.join(story, "timing.json"), encoding="utf-8"))
    phrases = [] if "--no-captions" in argv else build_karaoke_phrases(timing, is_portrait=(H > W))
    with open(os.path.join(story, "captions.json"), "w", encoding="utf-8") as fc:
        json.dump(phrases, fc, indent=2)

    n = len(frames)
    dur = n / FPS
    out_mp4 = os.path.join(story, opt("--out", "final.mp4"))

    voice_wav = os.path.join(story, "voice.wav")
    music_wav = next(iter(sorted(glob.glob(os.path.join(story, "music.*")))), None)
    sfx_wav = os.path.join(story, "sfx.wav")
    if sfx_wav and not os.path.exists(sfx_wav):
        sfx_wav = None

    music_db = float(opt("--music-db", "-11"))
    sfx_db = float(opt("--sfx-db", "-5"))

    def build_audio_filter(v_idx, m_idx, s_idx, tail):
        lim = "alimiter=limit=0.35:attack=2:release=50:level=disabled"
        parts = []
        mix_ins = [f"[{v_idx}:a]"]
        if m_idx is not None:
            parts.append(f"[{m_idx}:a]volume={music_db}dB,afade=t=out:st={max(0.0, dur - 1.4):.2f}:d=1.4,atrim=0:{dur:.3f}[mus]")
            mix_ins.append("[mus]")
        if s_idx is not None:
            parts.append(f"[{s_idx}:a]volume={sfx_db}dB,atrim=0:{dur:.3f}[sfx]")
            mix_ins.append("[sfx]")
        if len(mix_ins) > 1:
            parts.append(f"{''.join(mix_ins)}amix=inputs={len(mix_ins)}:duration=first:normalize=0,{lim},{tail}")
        else:
            parts.append(f"[{v_idx}:a]{lim},{tail}")
        return ";".join(parts)

    # Pass 1: EBU R128 loudness measurement
    ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    m_inputs = ["-i", voice_wav]
    m_idx = s_idx = None
    cur_in = 1
    if music_wav:
        m_inputs += ["-stream_loop", "-1", "-i", music_wav]
        m_idx = cur_in
        cur_in += 1
    if sfx_wav:
        m_inputs += ["-i", sfx_wav]
        s_idx = cur_in
        cur_in += 1

    mcmd = [FF, "-hide_banner", "-nostats"] + m_inputs + [
        "-filter_complex", build_audio_filter(0, m_idx, s_idx, ln + ":print_format=json"),
        "-t", f"{dur:.3f}", "-f", "null", "-",
    ]
    err = subprocess.run(mcmd, capture_output=True, text=True).stderr
    try:
        js = json.loads(err[err.rindex("{") : err.rindex("}") + 1])
        ln += (
            f":measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}"
            f":measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true"
        )
    except Exception as e:
        print("[finish] one-pass loudnorm fallback:", e)

    # Pass 2: Pipe graded + karaoke-captioned RGB frames into H.264 + AAC MP4
    cmd = [
        FF, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", voice_wav,
    ]
    m2_idx = s2_idx = None
    cur_in2 = 2
    if music_wav:
        cmd += ["-stream_loop", "-1", "-i", music_wav]
        m2_idx = cur_in2
        cur_in2 += 1
    if sfx_wav:
        cmd += ["-i", sfx_wav]
        s2_idx = cur_in2
        cur_in2 += 1

    af = build_audio_filter(1, m2_idx, s2_idx, ln + ",aresample=48000[aout]")
    cmd += [
        "-filter_complex", af,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000", "-t", f"{dur:.3f}", "-movflags", "+faststart",
        out_mp4,
    ]

    gk = 0.0 if "--no-grade" in argv else float(opt("--grade", "1.0"))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    pi = 0
    for i, fp in enumerate(frames):
        t = i / FPS
        im = Image.open(fp).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
        if gk > 0.0:
            im = candy_grade(im, gk)

        while pi < len(phrases) and t >= phrases[pi]["e"]:
            pi += 1
        if pi < len(phrases) and phrases[pi]["s"] <= t < phrases[pi]["e"]:
            im = draw_karaoke_overlay(im, phrases[pi], t, W, H)

        proc.stdin.write(im.tobytes())
        if i % 150 == 0 or i == n - 1:
            print(f"[finish] frame {i + 1}/{n}", flush=True)

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit("FFmpeg failed during final MP4 encode")

    print(
        f"FINISH DONE: {out_mp4} ({W}x{H}, {dur:.2f} s, {len(phrases)} karaoke phrases, "
        f"music={os.path.basename(music_wav) if music_wav else 'none'}, sfx={'yes' if sfx_wav else 'none'})"
    )


if __name__ == "__main__":
    main()
