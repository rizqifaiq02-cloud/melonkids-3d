"""music.py STORY : synthesize cheerful multi-instrument nursery-rhyme music (story/music.wav),
cute toy sound effects (story/sfx.wav), and an exact bar/beat choreography grid (story/beats.json)
from story/song.json. 100% pure Python + NumPy (no external audio synths or paid APIs).

Instruments modeled:
  - Wooden Marimba / Xylophone lead melody
  - Sparkling Glockenspiel / Toy Bell chorus shimmer
  - Strummed Ukulele / Acoustic Pluck chords
  - Bouncy Tuba / Soft Synth root-fifth bass
  - Nursery Percussion (woodblock tick, soft shaker, joyful handclaps on beats 2 & 4)
  - 10 Toyetic SFX cues (sparkle, boing, bubble_pop, quack, woof, giggle_pop, horn_beep, slide_up, slide_down, cheer_chime)
"""
import json
import math
import os
import sys
import wave
import numpy as np

SR = 48000

NOTE_SEMI = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
    "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
    "A#": 10, "Bb": 10, "B": 11,
}

SCALE_MAJOR = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17, 19]

# Chord degree -> scale semitone offsets above key root (octave 4)
DEGREE_CHORDS = {
    "I":  ([0, 4, 7, 12], 0),
    "ii": ([2, 5, 9, 14], 2),
    "IV": ([5, 9, 12, 17], 5),
    "V":  ([7, 11, 14, 19], 7),
    "vi": ([9, 12, 16, 21], 9),
}

# Built-in 4-bar loopable nursery melody & chord templates.
# Melody tuples: (beat_offset_from_0_to_16, scale_degree_0_is_root, dur_beats)
PRESETS = {
    "sunny_bounce": {
        "chords": ["I", "IV", "I", "V", "I", "vi", "IV", "V"],  # 8 bars loop
        "melody_8bar": [
            # Bar 1-2: cheerful rising greeting
            (0.0, 0, 0.5), (0.5, 2, 0.5), (1.0, 4, 1.0), (2.0, 5, 0.5), (2.5, 4, 0.5), (3.0, 2, 1.0),
            (4.0, 3, 0.5), (4.5, 5, 0.5), (5.0, 7, 1.0), (6.0, 5, 0.5), (6.5, 4, 0.5), (7.0, 2, 1.0),
            # Bar 3-4
            (8.0, 0, 0.5), (8.5, 2, 0.5), (9.0, 4, 0.75), (9.75, 4, 0.25), (10.0, 7, 1.0), (11.0, 4, 1.0),
            (12.0, 2, 0.5), (12.5, 3, 0.5), (13.0, 4, 0.5), (13.5, 2, 0.5), (14.0, 1, 1.5),
            # Bar 5-6
            (16.0, 4, 0.5), (16.5, 4, 0.5), (17.0, 5, 0.5), (17.5, 7, 0.5), (18.0, 7, 1.0), (19.0, 4, 1.0),
            (20.0, 5, 0.5), (20.5, 4, 0.5), (21.0, 2, 0.5), (21.5, 0, 0.5), (22.0, 2, 1.5),
            # Bar 7-8: joyful cadence
            (24.0, 3, 0.5), (24.5, 4, 0.5), (25.0, 5, 1.0), (26.0, 4, 0.5), (26.5, 2, 0.5), (27.0, 1, 1.0),
            (28.0, 0, 0.5), (28.5, 4, 0.5), (29.0, 7, 1.0), (30.0, 7, 1.5),
        ],
    },
    "morning_brush": {
        "chords": ["I", "I", "V", "I", "IV", "I", "V", "I"],
        "melody_8bar": [
            (0.0, 0, 0.5), (0.5, 0, 0.5), (1.0, 2, 0.5), (1.5, 4, 0.5), (2.0, 4, 0.75), (2.75, 2, 0.25), (3.0, 0, 1.0),
            (4.0, 4, 0.5), (4.5, 4, 0.5), (5.0, 5, 0.5), (5.5, 7, 0.5), (6.0, 7, 1.0), (7.0, 4, 1.0),
            (8.0, 4, 0.5), (8.5, 2, 0.5), (9.0, 1, 0.5), (9.5, 1, 0.5), (10.0, 2, 0.5), (10.5, 1, 0.5), (11.0, 4, 1.0),
            (12.0, 0, 0.5), (12.5, 2, 0.5), (13.0, 4, 1.0), (14.0, 0, 1.5),
            (16.0, 5, 0.5), (16.5, 5, 0.5), (17.0, 5, 0.5), (17.5, 3, 0.5), (18.0, 4, 0.5), (18.5, 4, 0.5), (19.0, 2, 1.0),
            (20.0, 4, 0.5), (20.5, 4, 0.5), (21.0, 2, 0.5), (21.5, 0, 0.5), (22.0, 1, 1.5),
            (24.0, 1, 0.5), (24.5, 2, 0.5), (25.0, 3, 0.5), (25.5, 4, 0.5), (26.0, 5, 0.75), (26.75, 4, 0.25), (27.0, 2, 1.0),
            (28.0, 4, 0.5), (28.5, 2, 0.5), (29.0, 1, 0.5), (29.5, 2, 0.5), (30.0, 0, 1.5),
        ],
    },
    "twinkle_star": {
        "chords": ["I", "IV", "I", "V", "IV", "I", "V", "I"],
        "melody_8bar": [
            (0.0, 0, 1.0), (1.0, 0, 1.0), (2.0, 4, 1.0), (3.0, 4, 1.0),
            (4.0, 5, 1.0), (5.0, 5, 1.0), (6.0, 4, 1.8),
            (8.0, 3, 1.0), (9.0, 3, 1.0), (10.0, 2, 1.0), (11.0, 2, 1.0),
            (12.0, 1, 1.0), (13.0, 1, 1.0), (14.0, 0, 1.8),
            (16.0, 4, 1.0), (17.0, 4, 1.0), (18.0, 3, 1.0), (19.0, 3, 1.0),
            (20.0, 2, 1.0), (21.0, 2, 1.0), (22.0, 1, 1.8),
            (24.0, 0, 1.0), (25.0, 0, 1.0), (26.0, 4, 1.0), (27.0, 4, 1.0),
            (28.0, 5, 1.0), (29.0, 4, 1.0), (30.0, 0, 1.8),
        ],
    },
    "wheels_bus": {
        "chords": ["I", "I", "V", "I", "I", "IV", "V", "I"],
        "melody_8bar": [
            (0.0, 0, 0.5), (0.5, 2, 0.5), (1.0, 4, 0.5), (1.5, 4, 0.5), (2.0, 4, 1.0), (3.0, 2, 0.5), (3.5, 0, 0.5),
            (4.0, 4, 1.0), (5.0, 7, 1.0), (6.0, 4, 1.5),
            (8.0, 1, 0.5), (8.5, 1, 0.5), (9.0, 1, 1.0), (10.0, 2, 0.5), (10.5, 3, 0.5), (11.0, 4, 1.0),
            (12.0, 2, 1.0), (13.0, 0, 1.0), (14.0, 0, 1.5),
            (16.0, 0, 0.5), (16.5, 2, 0.5), (17.0, 4, 0.5), (17.5, 4, 0.5), (18.0, 4, 1.0), (19.0, 5, 1.0),
            (20.0, 5, 1.0), (21.0, 3, 1.0), (22.0, 5, 1.5),
            (24.0, 4, 0.5), (24.5, 2, 0.5), (25.0, 1, 1.0), (26.0, 2, 0.5), (26.5, 4, 0.5), (27.0, 1, 1.0),
            (28.0, 0, 1.0), (29.0, 4, 0.5), (29.5, 2, 0.5), (30.0, 0, 1.5),
        ],
    },
    "happy_clap": {
        "chords": ["I", "I", "V", "V", "IV", "I", "V", "I"],
        "melody_8bar": [
            (0.0, 0, 0.5), (0.5, 0, 0.5), (1.0, 2, 0.5), (1.5, 2, 0.5), (2.0, 2, 0.5), (2.5, 2, 0.5), (3.0, 2, 0.5), (3.5, 1, 0.5),
            (4.0, 2, 0.5), (4.5, 4, 0.5), (5.0, 4, 1.0),
            (8.0, 1, 0.5), (8.5, 1, 0.5), (9.0, 3, 0.5), (9.5, 3, 0.5), (10.0, 3, 0.5), (10.5, 3, 0.5), (11.0, 3, 0.5), (11.5, 2, 0.5),
            (12.0, 3, 0.5), (12.5, 4, 0.5), (13.0, 4, 1.0),
            (16.0, 4, 0.5), (16.5, 4, 0.5), (17.0, 5, 0.5), (17.5, 5, 0.5), (18.0, 5, 1.0), (19.0, 3, 1.0),
            (20.0, 4, 0.5), (20.5, 4, 0.5), (21.0, 2, 1.0), (22.0, 0, 1.0),
            (24.0, 1, 0.5), (24.5, 2, 0.5), (25.0, 3, 0.5), (25.5, 1, 0.5), (26.0, 2, 1.0), (27.0, 4, 1.0),
            (28.0, 0, 1.8),
        ],
    },
}
PRESETS["animal_dance"] = PRESETS["sunny_bounce"]


def note_to_freq(note_str):
    note_str = note_str.strip()
    if note_str.upper() == "REST":
        return 0.0
    if len(note_str) >= 3 and note_str[1] in ("#", "b"):
        nm, octv = note_str[:2], int(note_str[2:])
    else:
        nm, octv = note_str[:1], int(note_str[1:])
    midi = 12 * (octv + 1) + NOTE_SEMI[nm]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def key_root_midi(key_name, octave=4):
    k = key_name.strip().split("_")[0]
    return 12 * (octave + 1) + NOTE_SEMI.get(k, 0)


def midi_to_freq(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def mix_into(buf_L, buf_R, start_sec, sig, pan=0.0, gain=1.0):
    i0 = max(0, int(round(start_sec * SR)))
    if i0 >= len(buf_L):
        return
    n = min(len(sig), len(buf_L) - i0)
    if n <= 0:
        return
    gL = gain * math.sqrt(0.5 * (1.0 - max(-1.0, min(1.0, pan))))
    gR = gain * math.sqrt(0.5 * (1.0 + max(-1.0, min(1.0, pan))))
    buf_L[i0 : i0 + n] += sig[:n] * gL
    buf_R[i0 : i0 + n] += sig[:n] * gR


def marimba_note(freq, dur):
    n = max(64, int(SR * min(dur + 0.25, 1.4)))
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.004)
    body = np.sin(2 * np.pi * freq * t) * np.exp(-t * 5.2)
    wood_hit = 0.32 * np.sin(2 * np.pi * (freq * 3.98) * t) * np.exp(-t * 28.0)
    oct_warm = 0.16 * np.sin(2 * np.pi * (freq * 2.0) * t) * np.exp(-t * 11.0)
    return (att * (body + wood_hit + oct_warm)).astype(np.float32)


def glock_note(freq, dur):
    n = max(64, int(SR * min(dur + 0.45, 1.6)))
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.002)
    s = (
        0.70 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 3.4)
        + 0.22 * np.sin(2 * np.pi * freq * 2.756 * t) * np.exp(-t * 9.5)
        + 0.10 * np.sin(2 * np.pi * freq * 5.404 * t) * np.exp(-t * 18.0)
    )
    return (att * s).astype(np.float32)


def uke_pluck(freq, dur):
    n = max(64, int(SR * min(dur + 0.15, 0.9)))
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.003)
    s = (
        0.72 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 6.8)
        + 0.24 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 11.0)
        + 0.09 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 17.0)
    )
    return (att * s).astype(np.float32)


def tuba_note(freq, dur):
    n = max(64, int(SR * max(0.08, dur * 0.88)))
    t = np.arange(n, dtype=np.float32) / SR
    att = np.minimum(1.0, t / 0.015)
    rel = np.minimum(1.0, (n / SR - t) / 0.03)
    s = (
        0.75 * np.sin(2 * np.pi * freq * t)
        + 0.28 * np.sin(2 * np.pi * freq * 2.0 * t)
        + 0.10 * np.sin(2 * np.pi * freq * 3.0 * t)
    ) * np.exp(-t * 2.5)
    return (att * rel * s).astype(np.float32)


def woodblock_tick(high=False):
    f = 980.0 if high else 730.0
    n = int(SR * 0.055)
    t = np.arange(n, dtype=np.float32) / SR
    return (np.minimum(1.0, t / 0.0015) * np.sin(2 * np.pi * f * t) * np.exp(-t * 65.0)).astype(np.float32)


def shaker_hit(rng):
    n = int(SR * 0.045)
    t = np.arange(n, dtype=np.float32) / SR
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    # High-frequency difference filter = crisp crisp maraca/shaker
    hp = np.diff(noise, prepend=0.0)
    env = np.sin(np.pi * np.minimum(1.0, t / 0.045)) ** 1.8
    return (hp * env * 0.25).astype(np.float32)


def handclap_hit(rng):
    n = int(SR * 0.11)
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for delay in (0.0, 0.009, 0.017, 0.025):
        i0 = int(delay * SR)
        m = n - i0
        tt = t[:m]
        burst = rng.normal(0.0, 1.0, m).astype(np.float32)
        # Band-shape around ~1.3 kHz clap resonance
        mod = np.sin(2 * np.pi * 1250.0 * tt) * 0.55 + 0.45
        out[i0:] += burst * mod * np.exp(-tt * 48.0) * 0.35
    return out


def synth_sfx(kind, rng):
    if kind == "sparkle":
        out = np.zeros(int(SR * 0.75), dtype=np.float32)
        for i, midi in enumerate((84, 88, 91, 96, 100)):
            g = glock_note(midi_to_freq(midi), 0.25)
            i0 = int(i * 0.055 * SR)
            m = min(len(g), len(out) - i0)
            out[i0 : i0 + m] += g[:m] * 0.55
        return out
    if kind == "boing":
        n = int(SR * 0.45)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 190.0 + 240.0 * (t / 0.45) + 38.0 * np.sin(2 * np.pi * 15.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        return ((0.7 * np.sin(phase) + 0.25 * np.sin(2 * phase)) * np.exp(-t * 4.5)).astype(np.float32)
    if kind == "bubble_pop":
        out = np.zeros(int(SR * 0.36), dtype=np.float32)
        for delay, f0 in ((0.0, 520.0), (0.09, 680.0), (0.17, 860.0)):
            n = int(SR * 0.08)
            t = np.arange(n, dtype=np.float32) / SR
            f = f0 * (1.0 + 1.4 * (t / 0.08) ** 2)
            ph = 2 * np.pi * np.cumsum(f) / SR
            sig = np.sin(ph) * np.sin(np.pi * t / 0.08)
            i0 = int(delay * SR)
            out[i0 : i0 + n] += sig * 0.65
        return out
    if kind == "quack":
        out = np.zeros(int(SR * 0.42), dtype=np.float32)
        for delay in (0.0, 0.18):
            n = int(SR * 0.14)
            t = np.arange(n, dtype=np.float32) / SR
            f0 = 340.0 - 95.0 * (t / 0.14)
            ph = 2 * np.pi * np.cumsum(f0) / SR
            # Nasal duck harmonics
            sig = sum((0.6 / k) * np.sin(k * ph) for k in range(1, 6))
            env = np.sin(np.pi * t / 0.14) ** 0.7
            i0 = int(delay * SR)
            out[i0 : i0 + n] += (sig * env * 0.55).astype(np.float32)
        return out
    if kind == "woof":
        out = np.zeros(int(SR * 0.38), dtype=np.float32)
        for delay, f0 in ((0.0, 260.0), (0.16, 290.0)):
            n = int(SR * 0.12)
            t = np.arange(n, dtype=np.float32) / SR
            f = f0 * np.exp(-t * 5.0)
            ph = 2 * np.pi * np.cumsum(f) / SR
            sig = (0.7 * np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.15 * rng.normal(0, 1, n)) * np.exp(-t * 18.0)
            i0 = int(delay * SR)
            out[i0 : i0 + n] += sig.astype(np.float32) * 0.6
        return out
    if kind == "horn_beep":
        out = np.zeros(int(SR * 0.44), dtype=np.float32)
        for delay in (0.0, 0.19):
            n = int(SR * 0.14)
            t = np.arange(n, dtype=np.float32) / SR
            sig = (0.5 * np.sin(2 * np.pi * 440 * t) + 0.5 * np.sin(2 * np.pi * 554.37 * t) + 0.25 * np.sin(2 * np.pi * 880 * t))
            env = np.minimum(1.0, t / 0.01) * np.minimum(1.0, (0.14 - t) / 0.02)
            i0 = int(delay * SR)
            out[i0 : i0 + n] += (sig * env * 0.55).astype(np.float32)
        return out
    if kind in ("slide_up", "slide_down"):
        n = int(SR * 0.45)
        t = np.arange(n, dtype=np.float32) / SR
        f = (420.0 + 760.0 * (t / 0.45)) if kind == "slide_up" else (1180.0 - 760.0 * (t / 0.45))
        ph = 2 * np.pi * np.cumsum(f) / SR
        return (np.sin(ph) * np.sin(np.pi * t / 0.45) * 0.55).astype(np.float32)
    if kind == "giggle_pop":
        out = np.zeros(int(SR * 0.48), dtype=np.float32)
        for i, midi in enumerate((76, 79, 81, 84)):
            m_sig = marimba_note(midi_to_freq(midi), 0.12)
            i0 = int(i * 0.075 * SR)
            k = min(len(m_sig), len(out) - i0)
            out[i0 : i0 + k] += m_sig[:k] * 0.6
        return out
    # Default: cheer_chime
    out = np.zeros(int(SR * 0.9), dtype=np.float32)
    for i, midi in enumerate((72, 76, 79, 84, 86)):
        g = glock_note(midi_to_freq(midi), 0.5)
        i0 = int(i * 0.04 * SR)
        k = min(len(g), len(out) - i0)
        out[i0 : i0 + k] += g[:k] * 0.45
    return out


def save_stereo_wav(path, L, R):
    peak = max(1e-4, float(max(np.max(np.abs(L)), np.max(np.abs(R)))))
    if peak > 0.92:
        L = L * (0.92 / peak)
        R = R * (0.92 / peak)
    st = np.empty((len(L) * 2,), dtype=np.int16)
    st[0::2] = np.clip(L * 32767.0, -32767, 32767).astype(np.int16)
    st[1::2] = np.clip(R * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(st.tobytes())


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python kit/music.py STORY_DIR")
    story = os.path.abspath(sys.argv[1])
    song_path = os.path.join(story, "song.json")
    if not os.path.exists(song_path):
        sys.exit(f"Missing {song_path}")

    spec = json.load(open(song_path, encoding="utf-8"))
    bpm = float(spec.get("bpm", 116.0))
    bpb = int(spec.get("beats_per_bar", 4))
    bars = int(spec.get("bars", 20))
    key_name = spec.get("key", "C")
    style_name = spec.get("style", "sunny_bounce")
    preset = PRESETS.get(style_name, PRESETS["sunny_bounce"])
    aspect = spec.get("aspect", "16:9")

    beat_dur = 60.0 / bpm
    bar_dur = beat_dur * bpb
    tail_sec = 0.65
    total_dur = round(bars * bar_dur + tail_sec, 3)
    total_samples = int(math.ceil(total_dur * SR))

    mus_L = np.zeros(total_samples, dtype=np.float32)
    mus_R = np.zeros(total_samples, dtype=np.float32)
    sfx_L = np.zeros(total_samples, dtype=np.float32)
    sfx_R = np.zeros(total_samples, dtype=np.float32)

    rng = np.random.default_rng(42)
    root4 = key_root_midi(key_name, octave=4)
    root2 = key_root_midi(key_name, octave=2)

    # Map bar -> section energy (1-indexed bars)
    bar_energy = {b: 0.85 for b in range(1, bars + 1)}
    bar_section = {b: "main" for b in range(1, bars + 1)}
    for sec in spec.get("sections", []):
        sb = int(sec["start_bar"])
        nb = int(sec["bars"])
        en = float(sec.get("energy", 0.9))
        for b in range(sb, min(bars + 1, sb + nb)):
            bar_energy[b] = en
            bar_section[b] = sec.get("name", "main")

    chords = spec.get("chords") or preset["chords"]

    # 1. Accompaniment: Tuba Bass + Ukulele Strums + Nursery Percussion per bar
    for b_idx in range(bars):
        bar_num = b_idx + 1
        t_bar = b_idx * bar_dur
        en = bar_energy[bar_num]
        sec_nm = bar_section[bar_num]
        deg = chords[b_idx % len(chords)]
        # Final bar always resolves cleanly on I!
        if bar_num == bars:
            deg = "I"
        chord_offsets, bass_off = DEGREE_CHORDS.get(deg, DEGREE_CHORDS["I"])

        # Bouncy root-fifth tuba bass on beats 1 and 3 (final bar holds root on beat 1)
        b_root = midi_to_freq(root2 + bass_off)
        b_fifth = midi_to_freq(root2 + bass_off + 7)
        if bar_num == bars:
            mix_into(mus_L, mus_R, t_bar, tuba_note(b_root, beat_dur * 2.2), pan=0.0, gain=0.34 * en)
        else:
            mix_into(mus_L, mus_R, t_bar + 0 * beat_dur, tuba_note(b_root, beat_dur * 0.9), pan=0.0, gain=0.33 * en)
            mix_into(mus_L, mus_R, t_bar + 2 * beat_dur, tuba_note(b_fifth, beat_dur * 0.9), pan=0.0, gain=0.30 * en)

        # Ukulele bright strums on beats 1, 2, 3, 4 (plus joyful off-beat skip on chorus)
        strum_beats = [0.0] if bar_num == bars else ([0.0, 1.0, 1.5, 2.0, 3.0, 3.5] if en >= 0.95 else [0.0, 1.0, 2.0, 3.0])
        for sb in strum_beats:
            gain_u = (0.16 if sb % 1.0 == 0 else 0.10) * en
            for s_i, semi in enumerate(chord_offsets):
                f_str = midi_to_freq(root4 + semi)
                mix_into(mus_L, mus_R, t_bar + sb * beat_dur + s_i * 0.011, uke_pluck(f_str, beat_dur * 0.8), pan=-0.22, gain=gain_u)

        # Percussion: woodblock tick, 8th-note shaker, and cheerful handclaps on 2 & 4
        if bar_num < bars:
            for bt in range(bpb):
                t_bt = t_bar + bt * beat_dur
                mix_into(mus_L, mus_R, t_bt, woodblock_tick(high=(bt == 0)), pan=0.18, gain=0.14 * en)
                mix_into(mus_L, mus_R, t_bt, shaker_hit(rng), pan=0.28, gain=0.18 * en)
                mix_into(mus_L, mus_R, t_bt + 0.5 * beat_dur, shaker_hit(rng), pan=-0.25, gain=0.12 * en)
                if bt in (1, 3) and ("chorus" in sec_nm or en >= 0.92):
                    mix_into(mus_L, mus_R, t_bt, handclap_hit(rng), pan=0.10, gain=0.22 * en)

    # 2. Lead Melody: Marimba + Glockenspiel shimmer on high-energy / chorus bars
    if spec.get("melody"):
        for item in spec["melody"]:
            bar_n = int(item["bar"])
            bt = float(item.get("beat", 1.0)) - 1.0
            f = note_to_freq(item["note"])
            dur_s = float(item.get("dur", 0.5)) * beat_dur
            if f > 0:
                t_note = (bar_n - 1) * bar_dur + bt * beat_dur
                en = bar_energy.get(bar_n, 0.9)
                mix_into(mus_L, mus_R, t_note, marimba_note(f, dur_s), pan=0.12, gain=0.32 * en)
                if en >= 0.95:
                    mix_into(mus_L, mus_R, t_note, glock_note(f * 2.0, dur_s), pan=-0.15, gain=0.13 * en)
    else:
        # Tile the 8-bar (32-beat) preset melody cleanly across the song
        mel8 = preset["melody_8bar"]
        total_beats = bars * bpb
        for block_start in range(0, total_beats, 32):
            for bt_off, deg_idx, dur_b in mel8:
                g_beat = block_start + bt_off
                if g_beat >= (bars - 1) * bpb + 0.5:
                    continue
                bar_n = int(g_beat // bpb) + 1
                en = bar_energy.get(bar_n, 0.88)
                semi = SCALE_MAJOR[max(0, min(len(SCALE_MAJOR) - 1, deg_idx))]
                f = midi_to_freq(root4 + 12 + semi)  # Octave 5 bright kid-friendly register
                t_note = g_beat * beat_dur
                dur_s = dur_b * beat_dur
                mix_into(mus_L, mus_R, t_note, marimba_note(f, dur_s), pan=0.12, gain=0.30 * en)
                if en >= 0.95 or bar_n <= 2:
                    mix_into(mus_L, mus_R, t_note, glock_note(f, dur_s), pan=-0.16, gain=0.15 * en)
        # Final bar tonic marimba + glockenspiel bell chord
        t_end_bar = (bars - 1) * bar_dur
        for semi in (0, 4, 7, 12):
            f = midi_to_freq(root4 + 12 + semi)
            mix_into(mus_L, mus_R, t_end_bar, marimba_note(f, beat_dur * 2.0), pan=0.0, gain=0.22)
            mix_into(mus_L, mus_R, t_end_bar, glock_note(f, beat_dur * 2.4), pan=0.0, gain=0.14)

    # 3. Toy Sound Effects stem (story/sfx.wav)
    sfx_events = []
    for ev in spec.get("sfx", []):
        bar_n = int(ev.get("bar", 1))
        bt = float(ev.get("beat", 1.0)) - 1.0
        t_ev = float(ev["at"]) if "at" in ev else ((bar_n - 1) * bar_dur + bt * beat_dur)
        kind = ev.get("kind", "sparkle")
        gain = float(ev.get("gain", 0.75))
        sig = synth_sfx(kind, rng)
        mix_into(sfx_L, sfx_R, t_ev, sig, pan=0.0, gain=gain)
        sfx_events.append({"t": round(t_ev, 3), "kind": kind})

    music_wav = os.path.join(story, "music.wav")
    sfx_wav = os.path.join(story, "sfx.wav")
    save_stereo_wav(music_wav, mus_L, mus_R)
    save_stereo_wav(sfx_wav, sfx_L, sfx_R)

    beats_data = {
        "title": spec.get("title", "Kids Song"),
        "bpm": bpm,
        "beats_per_bar": bpb,
        "bars": bars,
        "key": key_name,
        "style": style_name,
        "aspect": aspect,
        "beat_dur": round(beat_dur, 5),
        "bar_dur": round(bar_dur, 5),
        "duration": total_dur,
        "sections": spec.get("sections", []),
        "bar_times": {str(b): round((b - 1) * bar_dur, 4) for b in range(1, bars + 2)},
        "beat_times": [round(i * beat_dur, 4) for i in range(bars * bpb + 1)],
        "sfx": sfx_events,
    }
    beats_path = os.path.join(story, "beats.json")
    with open(beats_path, "w", encoding="utf-8") as f:
        json.dump(beats_data, f, indent=2)

    print(f"MUSIC DONE: {total_dur:.2f} s ({bars} bars @ {bpm:.0f} BPM, style={style_name}, {len(sfx_events)} SFX) -> {music_wav}")


if __name__ == "__main__":
    main()
