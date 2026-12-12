"""voice.py STORY : build bar-locked sing-along / kids storytelling vocals (story/voice.wav)
and word-by-word timestamps + syllable counts (story/timing.json) from story/script.json.

Voice sources (100% free, zero paid APIs):
  1. Custom / Indonesian recording: place story/custom_vo.wav -> aligned automatically with multilingual faster-whisper
     (or bar-locked syllable alignment if Whisper is not installed).
  2. Local Kokoro-82M (default for English): warm kid-friendly presets ('af_heart+af_bella', 'af_nicole', 'am_puck').
  3. Offline OS TTS fallback (Windows System.Speech / macOS say / Linux espeak-ng) or melodic vocal-guide synth
     for quick CI/smoke verification when Kokoro models are not downloaded yet.
"""
import difflib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import wave
import numpy as np

SR = 48000
KIT = os.path.dirname(os.path.abspath(__file__))

_kokoro = None
_whisper = None


def load_env():
    p = os.path.join(KIT, "env.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def count_syllables(word):
    w = re.sub(r"[^a-zA-Z]", "", word.lower())
    if not w:
        return 1
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(1, n)


def clean_word(w):
    return w.strip(".,!?;:\"()[]“”‘’")


def norm_word(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def decode_pcm(ff, wav_path):
    if ff and os.path.exists(ff):
        raw = subprocess.run(
            [ff, "-loglevel", "error", "-i", wav_path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
            capture_output=True,
            check=True,
        ).stdout
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    # Pure Python wave fallback
    with wave.open(wav_path, "rb") as w:
        ch = w.getnchannels()
        sr_in = w.getframerate()
        frames = w.readframes(w.getnframes())
    a = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr_in != SR and len(a) > 1:
        x_old = np.linspace(0.0, 1.0, len(a), endpoint=False)
        x_new = np.linspace(0.0, 1.0, int(round(len(a) * SR / sr_in)), endpoint=False)
        a = np.interp(x_new, x_old, a).astype(np.float32)
    return a


def time_stretch_resample(sig, target_dur):
    """Gentle pitch/speed resample when a spoken line overflows its allocated musical bars."""
    cur_dur = len(sig) / SR
    if cur_dur <= 1e-3 or cur_dur <= target_dur:
        return sig, 1.0
    ratio = max(0.74, target_dur / cur_dur)
    new_len = max(16, int(round(len(sig) * ratio)))
    x_old = np.linspace(0.0, 1.0, len(sig), endpoint=False)
    x_new = np.linspace(0.0, 1.0, new_len, endpoint=False)
    return np.interp(x_new, x_old, sig).astype(np.float32), ratio


def get_kokoro(env):
    global _kokoro
    if _kokoro is None:
        km, kv = env.get("kokoro_model"), env.get("kokoro_voices")
        if not (km and kv and os.path.exists(km) and os.path.exists(kv)):
            raise RuntimeError("Kokoro model files not configured in kit/env.json")
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(km, kv)
    return _kokoro


def kokoro_style(k_inst, name):
    parts = [p.strip() for p in name.split("+")]
    if len(parts) == 1 and ":" not in parts[0]:
        return name
    acc, tot = None, 0.0
    for p in parts:
        n, w = (p.split(":") + ["1"])[:2]
        w = float(w)
        s = k_inst.get_voice_style(n) * w
        acc = s if acc is None else acc + s
        tot += w
    return (acc / tot).astype(np.float32)


def get_whisper(env):
    global _whisper
    if _whisper is None and env.get("whisper") and os.path.exists(env["whisper"]):
        try:
            from faster_whisper import WhisperModel
            _whisper = WhisperModel(env["whisper"], device="cpu", compute_type="int8")
        except Exception:
            _whisper = None
    return _whisper


def offline_tts(text, out_wav):
    tmp_dir = tempfile.mkdtemp()
    txt_file = os.path.join(tmp_dir, "line.txt")
    with open(txt_file, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        if platform.system() == "Windows":
            safe_out = out_wav.replace("'", "''")
            safe_txt = txt_file.replace("'", "''")
            ps = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "foreach ($v in $s.GetInstalledVoices()) { "
                "  if ($v.VoiceInfo.Gender -eq 'Female') { $s.SelectVoice($v.VoiceInfo.Name); break } "
                "}; "
                "$s.Rate = 1; "
                f"$s.SetOutputToWaveFile('{safe_out}'); "
                f"$s.Speak([IO.File]::ReadAllText('{safe_txt}')); "
                "$s.Dispose()"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=45)
            return True
        elif platform.system() == "Darwin":
            subprocess.run(["say", "-r", "175", "-f", txt_file, "-o", out_wav, "--data-format=LEI16@22050"], check=True, timeout=45)
            return True
        else:
            subprocess.run(["espeak-ng", "-s", "155", "-p", "65", "-f", txt_file, "-w", out_wav], check=True, timeout=45)
            return True
    except Exception:
        # Pure-NumPy melodic syllable hum fallback so headless containers without OS TTS still pass timing smoke tests
        words = text.split()
        dur = max(0.8, 0.32 * len(words))
        n = int(SR * dur)
        t = np.arange(n, dtype=np.float32) / SR
        sig = 0.25 * np.sin(2 * np.pi * 293.66 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3.5 * t))
        pcm = np.clip(sig * 32767, -32767, 32767).astype(np.int16)
        with wave.open(out_wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        return False


def estimate_word_bounds(text, sig):
    loud = np.where(np.abs(sig) > 0.015)[0]
    a, b = (loud[0] / SR, loud[-1] / SR) if len(loud) else (0.0, len(sig) / SR)
    words = text.split()
    weights = [count_syllables(w) * 2.2 + len(clean_word(w)) * 0.35 + (1.2 if re.search(r"[.,!?]$", w) else 0.0) for w in words]
    tot = max(1e-3, sum(weights))
    out, cur = [], a
    for w, wt in zip(words, weights):
        d = (b - a) * wt / tot
        cw = clean_word(w)
        out.append({"w": cw, "s": cur, "e": cur + d * 0.92, "syl": count_syllables(cw)})
        cur += d
    return out


def align_words(text, sig, env, lang="en"):
    wh = get_whisper(env)
    sw = text.split()
    if wh is None or not sw:
        return estimate_word_bounds(text, sig)
    try:
        audio_16k = sig[::3].astype(np.float32)
        segs, _ = wh.transcribe(audio_16k, language=lang[:2], word_timestamps=True, beam_size=1, initial_prompt=text)
        heard = [(w.word, float(w.start), float(w.end)) for s in segs for w in (s.words or [])]
        if not heard:
            return estimate_word_bounds(text, sig)
        times = [None] * len(sw)
        sm = difflib.SequenceMatcher(a=[norm_word(w) for w in sw], b=[norm_word(h[0]) for h in heard], autojunk=False)
        for ia, ib, mlen in sm.get_matching_blocks():
            for j in range(mlen):
                times[ia + j] = (heard[ib + j][1], heard[ib + j][2])
        if not any(times):
            return estimate_word_bounds(text, sig)
        end_s = len(sig) / SR
        i = 0
        while i < len(sw):
            if times[i] is None:
                j = i
                while j < len(sw) and times[j] is None:
                    j += 1
                t0 = times[i - 1][1] if i > 0 else 0.0
                t1 = times[j][0] if j < len(sw) else end_s
                wts = [count_syllables(w) + 1.0 for w in sw[i:j]]
                tot = sum(wts)
                cur = t0
                for idx_m, wt in zip(range(i, j), wts):
                    d = max(0.06, (t1 - t0) * wt / tot)
                    times[idx_m] = (cur, cur + d)
                    cur += d
                i = j
            else:
                i += 1
        return [
            {"w": clean_word(w), "s": s, "e": max(s + 0.06, e), "syl": count_syllables(w)}
            for w, (s, e) in zip(sw, times)
        ]
    except Exception:
        return estimate_word_bounds(text, sig)


def trim_silence(sig):
    idx = np.where(np.abs(sig) > 0.010)[0]
    if not len(idx):
        return sig, 0.0
    i0 = max(0, idx[0] - int(0.02 * SR))
    i1 = min(len(sig), idx[-1] + int(0.04 * SR))
    return sig[i0:i1], i0 / SR


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python kit/voice.py STORY_DIR")
    story = os.path.abspath(sys.argv[1])
    env = load_env()
    ff = env.get("ffmpeg", "")

    spec = json.load(open(os.path.join(story, "script.json"), encoding="utf-8"))
    beats_path = os.path.join(story, "beats.json")
    beats = json.load(open(beats_path, encoding="utf-8")) if os.path.exists(beats_path) else None

    lang = spec.get("lang", "en")
    default_voice = spec.get("voice", "af_heart+af_bella")
    default_speed = float(spec.get("speed", 1.04))
    os.makedirs(os.path.join(story, "vo"), exist_ok=True)

    bar_dur = float(beats["bar_dur"]) if beats else 2.0689
    total_dur = float(beats["duration"]) if beats else 0.0

    # Determine engine
    custom_vo = os.path.join(story, "custom_vo.wav")
    if os.path.exists(custom_vo):
        engine = "custom_wav"
    else:
        engine = "kokoro"
        try:
            get_kokoro(env)
        except Exception as e:
            print(f"[voice] Kokoro not loaded ({e}); using offline OS voice for preview/testing.")
            engine = "offline"

    lines_out = []

    if engine == "custom_wav":
        full_sig = decode_pcm(ff, custom_vo)
        total_dur = max(total_dur, round(len(full_sig) / SR + 0.3, 3))
        buf = np.zeros(int(np.ceil(total_dur * SR)), dtype=np.float32)
        buf[: len(full_sig)] = full_sig
        full_text = " ".join(L["text"].strip() for L in spec["lines"])
        all_words = align_words(full_text, full_sig, env, lang=lang)
        cursor_w = 0
        for i, L in enumerate(spec["lines"]):
            cnt = len(L["text"].split())
            chunk = all_words[cursor_w : cursor_w + cnt]
            cursor_w += cnt
            if chunk:
                s0, e0 = round(chunk[0]["s"], 3), round(chunk[-1]["e"], 3)
            else:
                s0, e0 = 0.0, 0.5
            for w in chunk:
                w["s"], w["e"] = round(w["s"], 3), round(w["e"], 3)
            lines_out.append({
                "i": i,
                "who": L.get("who", "narrator"),
                "bar": L.get("bar"),
                "text": L["text"].strip(),
                "start": s0,
                "end": e0,
                "words": chunk,
            })
    else:
        # Synthesize per-line and place cleanly on musical bar timestamps (or sequential cursor if no bars specified)
        placed_clips = []
        cursor = float(spec.get("lead", 0.25))
        for i, L in enumerate(spec["lines"]):
            text = L["text"].strip()
            wav_p = os.path.join(story, "vo", f"line{i:02d}.wav")
            if engine == "kokoro":
                import soundfile as sf
                k_inst = get_kokoro(env)
                v_name = L.get("voice", default_voice)
                sp = float(L.get("speed", default_speed))
                kokoro_lang = "en-us" if lang.startswith("en") else lang
                audio, sr_k = k_inst.create(text, voice=kokoro_style(k_inst, v_name), speed=sp, lang=kokoro_lang)
                sf.write(wav_p, audio, sr_k)
            else:
                offline_tts(text, wav_p)

            sig, _ = trim_silence(decode_pcm(ff, wav_p))

            if "bar" in L:
                start_t = (float(L["bar"]) - 1.0) * bar_dur + float(L.get("beat_offset", 0.0)) * (bar_dur / 4.0)
                alloc_bars = float(L.get("bars", 2.0))
                max_dur = alloc_bars * bar_dur - 0.10
                sig, _ = time_stretch_resample(sig, max_dur)
            elif "at" in L:
                start_t = float(L["at"])
            else:
                start_t = cursor

            words = align_words(text, sig, env, lang=lang)
            dur_l = len(sig) / SR
            shifted_words = [
                {
                    "w": w["w"],
                    "s": round(start_t + w["s"], 3),
                    "e": round(start_t + min(dur_l, w["e"]), 3),
                    "syl": w["syl"],
                }
                for w in words
            ]
            end_t = round(start_t + dur_l, 3)
            cursor = end_t + float(L.get("pause", 0.22))
            placed_clips.append((start_t, sig))
            lines_out.append({
                "i": i,
                "who": L.get("who", "all"),
                "bar": L.get("bar"),
                "text": text,
                "start": round(start_t, 3),
                "end": end_t,
                "words": shifted_words,
            })

        last_voice_end = max((L["end"] for L in lines_out), default=1.0)
        total_dur = max(total_dur, round(last_voice_end + float(spec.get("tail", 0.6)), 3))
        buf = np.zeros(int(np.ceil(total_dur * SR)), dtype=np.float32)
        for st_t, clip in placed_clips:
            i0 = max(0, int(round(st_t * SR)))
            m = min(len(clip), len(buf) - i0)
            if m > 0:
                buf[i0 : i0 + m] += clip[:m]

    peak = max(1e-4, float(np.max(np.abs(buf))))
    if peak > 0.92:
        buf = buf * (0.92 / peak)

    out_wav = os.path.join(story, "voice.wav")
    pcm16 = np.clip(buf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm16.tobytes())

    voice_start = min((L["start"] for L in lines_out), default=0.0)
    voice_end = max((L["end"] for L in lines_out), default=0.0)
    total_words = sum(len(L["words"]) for L in lines_out)
    active_span = max(1.0, sum(L["end"] - L["start"] for L in lines_out))
    sung_wpm = round(total_words / active_span * 60.0)

    timing_data = {
        "title": spec.get("title", "Kids Song"),
        "lang": lang,
        "engine": engine,
        "voice": default_voice,
        "voice_start": round(voice_start, 3),
        "voice_end": round(voice_end, 3),
        "video_end": round(total_dur, 3),
        "total_words": total_words,
        "active_wpm": sung_wpm,
        "lines": lines_out,
    }
    timing_path = os.path.join(story, "timing.json")
    with open(timing_path, "w", encoding="utf-8") as f:
        json.dump(timing_data, f, indent=2)

    print(
        f"VOICE DONE: {total_words} words across {len(lines_out)} lines "
        f"(active pace {sung_wpm} wpm, video {total_dur:.2f} s, engine={engine}) -> {out_wav}"
    )


if __name__ == "__main__":
    main()
