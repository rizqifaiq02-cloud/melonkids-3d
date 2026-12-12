"""concat.py EPISODE_DIR : stitch 6 rendered musical chapters + animated 3.0s chapter bumpers + outro card
into a complete 15-20 minute CoComelon-style daily kids episode (episode_final.mp4),
plus episode_manifest.json and youtube_metadata.md.

Usage:
    python kit/concat.py episodes/day_01_healthy_habits
    python kit/concat.py episodes/day_01_healthy_habits --out episode_final.mp4 --bumper-sec 3.0
"""
import json
import math
import os
import re
import subprocess
import sys
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

KIT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KIT)
import music as kmusic

ENV = json.load(open(os.path.join(KIT, "env.json"), encoding="utf-8")) if os.path.exists(os.path.join(KIT, "env.json")) else {}
FF = ENV.get("ffmpeg") or "ffmpeg"
FPS = 30
SR = 48000

BUMPER_PALETTES = [
    ("#BEE9FF", "#2997FF", "#FFE135"),
    ("#C6F6D5", "#30D158", "#FF4B6E"),
    ("#FFE6C7", "#FF8811", "#2997FF"),
    ("#FFD6E4", "#FF3B6B", "#FFE135"),
    ("#E4DBFF", "#6C47FF", "#30D158"),
    ("#FFF5BA", "#FFB703", "#2997FF"),
]


def load_font(size):
    cands = [
        ENV.get("font", ""),
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in cands:
        if p and os.path.exists(p):
            try:
                ft = ImageFont.truetype(p, int(size))
                try:
                    axes = ft.get_variation_axes()
                    ft.set_variation_by_axes([
                        min(a["maximum"], 900) if "weight" in str(a.get("name", "")).lower() or a.get("minimum", 0) >= 100 else a["default"]
                        for a in axes
                    ])
                except Exception:
                    pass
                return ft
            except Exception:
                pass
    return ImageFont.load_default()


def hex_rgb(h):
    s = h.lstrip("#")
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))


def probe_video(path):
    res = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True)
    err = res.stderr
    dm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3)) if dm else 0.0
    vm = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
    w, h = (int(vm.group(1)), int(vm.group(2))) if vm else (1920, 1080)
    return dur, w, h


def fmt_ts(sec):
    s = max(0, int(round(sec)))
    m, rem = divmod(s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:d}:{m:02d}:{rem:02d}"
    return f"{m:02d}:{rem:02d}"


def synth_bumper_wav(wav_path, dur_sec, palette_idx=0):
    n = int(round(dur_sec * SR))
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)
    # Cheerful glockenspiel + marimba arpeggio chime scaled cleanly for -14 LUFS
    notes = (72, 76, 79, 84) if palette_idx % 2 == 0 else (74, 78, 81, 86)
    for k, midi in enumerate(notes):
        f = kmusic.midi_to_freq(midi)
        t0 = 0.08 + k * 0.14
        kmusic.mix_into(L, R, t0, kmusic.marimba_note(f * 0.5, 0.55), pan=-0.15, gain=0.26)
        kmusic.mix_into(L, R, t0, kmusic.glock_note(f, 0.75), pan=0.18, gain=0.22)
    # Soft warm pad chord underneath
    kmusic.mix_into(L, R, 0.05, kmusic.tuba_note(kmusic.midi_to_freq(notes[0] - 24), dur_sec * 0.7), pan=0.0, gain=0.14)
    kmusic.save_stereo_wav(wav_path, L, R)


def wrap_text(draw, text, ft, max_w):
    words = text.split()
    lines, cur = [], []
    for w in words:
        cand = " ".join(cur + [w])
        bb = draw.textbbox((0, 0), cand, font=ft)
        if cur and (bb[2] - bb[0]) > max_w:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines


def render_bumper_mp4(out_mp4, tmp_dir, W, H, dur_sec, badge_label, title, subtitle, palette_idx=0):
    bg_hex, accent_hex, pop_hex = BUMPER_PALETTES[palette_idx % len(BUMPER_PALETTES)]
    bg_rgb = hex_rgb(bg_hex)
    acc_rgb = hex_rgb(accent_hex)
    pop_rgb = hex_rgb(pop_hex)

    wav_path = os.path.join(tmp_dir, os.path.splitext(os.path.basename(out_mp4))[0] + ".wav")
    synth_bumper_wav(wav_path, dur_sec, palette_idx=palette_idx)

    is_port = H > W
    ft_badge = load_font(int(H * (0.032 if is_port else 0.044)))
    ft_title = load_font(int(H * (0.046 if is_port else 0.068)))
    ft_sub = load_font(int(H * (0.025 if is_port else 0.034)))

    # Prebuild soft sky gradient base
    grad = np.zeros((H, W, 3), dtype=np.uint8)
    y_norm = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    top_c = np.array([min(255, c + 18) for c in bg_rgb], dtype=np.float32)
    bot_c = np.array([255, 250, 240], dtype=np.float32)
    grad[:] = np.clip(top_c * (1.0 - y_norm) + bot_c * y_norm, 0, 255).astype(np.uint8)
    base_bg = Image.fromarray(grad, mode="RGB")

    n_frames = max(15, int(round(dur_sec * FPS)))
    cmd = [
        FF, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", wav_path,
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
        "-t", f"{dur_sec:.3f}", "-movflags", "+faststart",
        out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    blobs = [
        (0.14, 0.22, 0.09, pop_rgb),
        (0.86, 0.20, 0.08, acc_rgb),
        (0.18, 0.80, 0.07, acc_rgb),
        (0.84, 0.78, 0.10, pop_rgb),
        (0.50, 0.13, 0.05, (255, 255, 255)),
    ]

    for fi in range(n_frames):
        t = fi / FPS
        u_in = min(1.0, t / 0.36)
        # Back-out bounce scale
        c1 = 1.70158
        scale = 1.0 + (c1 + 1.0) * (u_in - 1.0) ** 3 + c1 * (u_in - 1.0) ** 2
        if u_in >= 1.0:
            scale = 1.0 + 0.015 * math.sin(2.0 * math.pi * (t - 0.36) / 1.4)

        im = base_bg.copy()
        d = ImageDraw.Draw(im)

        # Gently drifting pastel circles
        for bi, (bx_f, by_f, br_f, b_col) in enumerate(blobs):
            cx_b = int(W * bx_f + math.sin(t * 2.0 + bi) * 18)
            cy_b = int(H * by_f + math.cos(t * 2.2 + bi * 1.3) * 16)
            r_b = int(min(W, H) * br_f)
            d.ellipse([cx_b - r_b, cy_b - r_b, cx_b + r_b, cy_b + r_b], fill=b_col, outline=(255, 255, 255), width=4)

        # Rounded White Title Card
        cw = int(W * (0.86 if is_port else 0.74) * max(0.25, scale))
        ch = int(H * (0.44 if is_port else 0.50) * max(0.25, scale))
        cx, cy = W // 2, H // 2
        card = [cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2]
        d.rounded_rectangle([card[0] + 6, card[1] + 10, card[2] + 6, card[3] + 10], radius=42, fill=(195, 212, 232))
        d.rounded_rectangle(card, radius=42, fill=(255, 255, 255), outline=acc_rgb, width=8)

        if u_in > 0.25:
            # Pill Badge
            bb_b = d.textbbox((0, 0), badge_label, font=ft_badge)
            bw, bh = bb_b[2] - bb_b[0], bb_b[3] - bb_b[1]
            px, py = 36, 16
            by_top = card[1] + int(ch * 0.14)
            d.rounded_rectangle([cx - bw // 2 - px, by_top, cx + bw // 2 + px, by_top + bh + py * 2], radius=32, fill=acc_rgb)
            d.text((cx - bw // 2 - bb_b[0], by_top + py - bb_b[1]), badge_label, font=ft_badge, fill=(255, 255, 255))

            # Chapter Title
            lines = wrap_text(d, title, ft_title, int(cw * 0.86))
            ty = by_top + bh + py * 2 + int(ch * 0.10)
            for ln_txt in lines[:2]:
                bb_t = d.textbbox((0, 0), ln_txt, font=ft_title)
                tw, th = bb_t[2] - bb_t[0], bb_t[3] - bb_t[1]
                d.text((cx - tw // 2 - bb_t[0], ty - bb_t[1]), ln_txt, font=ft_title, fill=(24, 38, 66))
                ty += th + 16

            # Subtitle
            if subtitle:
                sub_lines = wrap_text(d, subtitle, ft_sub, int(cw * 0.84))
                sy = card[3] - int(ch * 0.22)
                for sl in sub_lines[:2]:
                    bb_s = d.textbbox((0, 0), sl, font=ft_sub)
                    sw_t, sh_t = bb_s[2] - bb_s[0], bb_s[3] - bb_s[1]
                    d.text((cx - sw_t // 2 - bb_s[0], sy - bb_s[1]), sl, font=ft_sub, fill=(85, 105, 135))
                    sy += sh_t + 8

        proc.stdin.write(im.tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit(f"FFmpeg failed creating bumper {out_mp4}")


def main():
    pos = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv and sys.argv.index(k) + 1 < len(sys.argv) else d
    if not pos:
        sys.exit(__doc__)

    ep_dir = os.path.abspath(pos[0])
    ep_json = os.path.join(ep_dir, "episode.json")
    if not os.path.exists(ep_json):
        sys.exit(f"Missing {ep_json}")

    ep = json.load(open(ep_json, encoding="utf-8"))
    allow_missing = "--allow-missing" in flags
    bumper_sec = float(opt("--bumper-sec", ep.get("bumper_sec", 3.0)))
    out_name = opt("--out", "episode_final.mp4")
    out_mp4 = os.path.join(ep_dir, out_name)

    chapters = ep.get("chapters", [])
    if not chapters:
        sys.exit("episode.json has no chapters")

    resolved = []
    for idx, ch in enumerate(chapters):
        cid = ch["id"]
        vid_p = os.path.join(ep_dir, cid, "final.mp4")
        if not os.path.exists(vid_p):
            if allow_missing:
                print(f"[concat] WARNING: skipping missing chapter {vid_p}")
                continue
            sys.exit(f"Missing rendered chapter video: {vid_p}")
        dur_c, w_c, h_c = probe_video(vid_p)
        resolved.append((idx, ch, vid_p, dur_c, w_c, h_c))

    if not resolved:
        sys.exit("No rendered chapters found to concatenate")

    W, H = resolved[0][4], resolved[0][5]
    # libx264/yuv420p requires even dimensions for the bumper encodes.
    W += W % 2
    H += H % 2
    bump_dir = os.path.join(ep_dir, "_bumpers")
    os.makedirs(bump_dir, exist_ok=True)

    is_id = ep.get("lang", "id").startswith("id")
    concat_parts = []
    manifest_chapters = []
    cursor_s = 0.0
    tot_words = 0
    tot_captions = 0
    engines = set()
    wpm_list = []

    for seq_i, (orig_i, ch, vid_p, dur_c, _, _) in enumerate(resolved):
        badge = f"Bagian {seq_i + 1}" if is_id else f"Part {seq_i + 1}"
        bump_mp4 = os.path.join(bump_dir, f"bumper_{seq_i + 1:02d}.mp4")
        render_bumper_mp4(
            bump_mp4,
            bump_dir,
            W,
            H,
            bumper_sec,
            badge,
            ch.get("title", ch["id"]),
            ep.get("title", ""),
            palette_idx=seq_i,
        )
        b_dur, _, _ = probe_video(bump_mp4)
        concat_parts.append(bump_mp4)
        cursor_s += b_dur

        ch_start = cursor_s
        concat_parts.append(vid_p)
        cursor_s += dur_c

        # Aggregate timing & captions metadata from chapter folder
        ch_dir = os.path.join(ep_dir, ch["id"])
        tp = os.path.join(ch_dir, "timing.json")
        cp = os.path.join(ch_dir, "captions.json")
        if os.path.exists(tp):
            tj = json.load(open(tp, encoding="utf-8"))
            tot_words += int(tj.get("total_words", 0))
            engines.add(tj.get("engine", "unknown"))
            if tj.get("active_wpm"):
                wpm_list.append(float(tj["active_wpm"]))
        if os.path.exists(cp):
            tot_captions += len(json.load(open(cp, encoding="utf-8")))

        manifest_chapters.append({
            "index": seq_i + 1,
            "id": ch["id"],
            "title": ch.get("title", ch["id"]),
            "start_sec": round(ch_start, 2),
            "timestamp": fmt_ts(ch_start),
            "duration_sec": round(dur_c, 2),
        })

    # Cheerful Outro Bumper
    outro_mp4 = os.path.join(bump_dir, "outro.mp4")
    outro_badge = "Hebat Sekali!" if is_id else "Great Job!"
    outro_title = "Sampai Jumpa di Video Besok!" if is_id else "See You Tomorrow!"
    render_bumper_mp4(outro_mp4, bump_dir, W, H, 3.5, outro_badge, outro_title, ep.get("title", ""), palette_idx=len(resolved))
    o_dur, _, _ = probe_video(outro_mp4)
    concat_parts.append(outro_mp4)
    cursor_s += o_dur

    list_txt = os.path.join(bump_dir, "concat_list.txt")
    with open(list_txt, "w", encoding="utf-8") as fl:
        for p in concat_parts:
            safe = p.replace("\\", "/").replace("'", "'\\''")
            fl.write(f"file '{safe}'\n")

    cmd_cat = [
        FF, "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", list_txt,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
        "-movflags", "+faststart",
        out_mp4,
    ]
    res = subprocess.run(cmd_cat, capture_output=True, text=True)
    if res.returncode != 0:
        print("[concat] stream copy failed, falling back to full clean H.264 re-encode:", res.stderr)
        cmd_re = [
            FF, "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", list_txt,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
            "-movflags", "+faststart",
            out_mp4,
        ]
        subprocess.run(cmd_re, check=True)

    final_dur, fw, fh = probe_video(out_mp4)
    avg_wpm = round(sum(wpm_list) / len(wpm_list)) if wpm_list else 130
    eng_str = "+".join(sorted(engines)) if engines else "kokoro"

    manifest = {
        "title": ep.get("title", "MelonKids Episode"),
        "day": ep.get("day", 1),
        "video": out_name,
        "resolution": f"{fw}x{fh}",
        "duration_sec": round(final_dur, 2),
        "duration_hms": fmt_ts(final_dur),
        "engine": eng_str,
        "total_words": tot_words,
        "active_wpm": avg_wpm,
        "captions_count": tot_captions,
        "chapters": manifest_chapters,
    }
    man_path = os.path.join(ep_dir, "episode_manifest.json")
    with open(man_path, "w", encoding="utf-8") as fm:
        json.dump(manifest, fm, indent=2)

    # Generate ready-to-upload YouTube Kids metadata
    yt_lines = [
        f"# YouTube Upload Metadata: {ep.get('title', 'MelonKids Episode')}",
        "",
        f"**Title:** {ep.get('title', '')} | Lagu Anak & Edukasi Prasekolah ({fmt_ts(final_dur)})",
        f"**Audience:** Made for Kids (Preschool 1-5 years)",
        f"**Duration:** {fmt_ts(final_dur)} ({final_dur:.1f} s)",
        "",
        "## Description",
        "",
        f"{ep.get('subtitle', '')}",
        "",
        "Ayo bernyanyi, menari, dan belajar kebiasaan baik bersama Bibi, Lala, Toto, Mama, Papa, dan Bebek Kwek!",
        "",
        "### Daftar Lagu / Chapters:",
        "00:00 Pembukaan",
    ]
    for mc in manifest_chapters:
        yt_lines.append(f"{mc['timestamp']} {mc['index']}. {mc['title']}")
    yt_lines += [
        "",
        "## Tags",
        "lagu anak, animasi 3d anak, edukasi anak prasekolah, kebiasaan sehat anak, cocomelon style indonesia, belajar sambil bernyanyi, balita",
    ]
    yt_path = os.path.join(ep_dir, "youtube_metadata.md")
    with open(yt_path, "w", encoding="utf-8") as fy:
        fy.write("\n".join(yt_lines) + "\n")

    print(
        f"CONCAT DONE: {out_mp4} ({fw}x{fh}, {fmt_ts(final_dur)} / {final_dur:.2f} s, "
        f"{len(manifest_chapters)} chapters) -> {man_path}, {yt_path}"
    )


if __name__ == "__main__":
    main()
