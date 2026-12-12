# MelonKids-3D: CoComelon-Style 3D Kids & Nursery-Rhyme Studio Kit for Muse AI

MelonKids-3D is a complete, 100% free, autonomous 3D kids animation production kit built on the same single-folder agent architecture as `Stikman-3D`, re-engineered from the ground up for **bright, musical, toyetic 3D nursery-rhyme and early-childhood videos** (in the visual and rhythmic language of CoComelon).

Drop this repository into **Muse AI** (`muse.ai`) or any coding agent workspace. The agent reads `SKILL.md` and produces a finished 3D animated kids video end-to-end: original nursery song + beat grid, cheerful voiceover with syllable alignment, articulated 3D chibi toddlers/family/animals, colorful 3D playset worlds, beat-locked camera cuts, bouncing-ball sing-along karaoke captions, loudness mastering (-14 LUFS), automated QA (`check.py`), and a blind 8-row critic (`rater/`).

---

## Key Differences from `Stikman-3D`

| Feature | `Stikman-3D` | `MelonKids-3D` (This Kit) |
|---|---|---|
| **Characters** | Flat 2D cut-out stick figures facing camera | **True 3D Chibi Characters** (Kinderschema toddlers, siblings, parents, 3D cute animals) with 3-layer glossy catchlight eyes, eyelids, brows, 3D lip-sync mouth, and squash-and-stretch rigs |
| **Worlds / Sets** | Fixed 1900 European town raster art pack | **100% Procedural 3D Toyetic Sets** (Playroom, Sunny Playground, Family Kitchen, Bathroom Routine, Preschool Classroom, Yellow School Bus Street) - zero AI raster images, sharp at any zoom |
| **Music & Tempo** | None (narration only unless external MP3 provided) | **Built-in Nursery-Rhyme Synthesizer (`kit/music.py`)** generating 104-124 BPM marimba, glockenspiel, ukulele, bouncy bass, claps, toy SFX, and exact `beats.json` bar/beat grid |
| **Voice & Sync** | Fast 215 WPM documentary narrator | **Bar-Locked Sing-Along & Kids Storytelling (`kit/voice.py`)** (free local Kokoro-82M voices or Indonesian/custom WAV + multilingual `faster-whisper`) |
| **Camera & Pacing** | Wide-angle snap-and-creep | **Toddler Eye-Level Camera (38-45mm)**, gentle push/arc motion, 1.8-3.2s shot cuts locked strictly to musical downbeats |
| **Captions & Grade** | 1-3 white words + dark violet shadow vignette | **Sing-Along Bouncing-Ball Karaoke** (active word pops in sunny yellow `#FFE135` with hopping melon/star dot) + **Candy-Clean High-Key Grade** (zero dark vignette) |
| **Aspect Ratios** | 9:16 vertical only | **Both `16:9` (1920x1080 YouTube Kids)** and **`9:16` (1080x1920 Shorts)** |

---

## Repository Structure

- **`SKILL.md`**: Complete production manual and API guide for `muse.ai` (includes Muse VM CPU/Blender 4.0+ rules and GitHub Actions cloud render rules).
- **`MUSE_DAILY_15MIN_GUIDE.md`**: Step-by-step daily SOP + 3-day educational & health curriculum for producing **15-20 minute 6-chapter episodes** every day.
- **`kit/concat.py`**: Stitches 6 rendered chapters with animated 3s pastel bumpers and outro into `episode_final.mp4` + `episode_manifest.json` + `youtube_metadata.md`.
- **`episodes/`**: Shared series family cast (`shared_cast.json`) and pre-planned 3-day blueprints (`day_01_healthy_habits`, `day_02_early_learning`, `day_03_manners_safety`).
- **`.github/workflows/render-daily-episode.yml`**: 24-job parallel cloud renderer for full 15-20 minute daily episodes.
- **`kit/setup.py`**: Zero-key installer/discoverer writing `kit/env.json` (reuses `stickman-studio` caches if present).
- **`kit/cast.py`**: Validates `story/cast.json` chromatic contrast, computes Kinderschema 3D rig specs (`story/cast/meta.json`), and draws `story/cast/lineup.jpg` preview sheet.
- **`kit/music.py`**: Synthesizes multi-instrument nursery rhyme backing track (`story/music.wav`), cute toy SFX (`story/sfx.wav`), and exact bar/beat timestamps (`story/beats.json`) from `story/song.json`.
- **`kit/voice.py`**: Generates bar-locked sing-along / storytelling vocals (`story/voice.wav`) and multilingual word timestamps (`story/timing.json`) from `story/script.json` (or aligns a user-recorded `custom_vo.wav`).
- **`kit/studio.py`**: Full 3D Blender EEVEE engine (compatible with Blender 4.0, 4.2, 4.5, and 5.2) providing `KidsChar`, `AnimalChar`, 6 modular toyetic 3D worlds, 3D educational badges/bubbles/notes, and beat-locked camera choreography.
- **`kit/render.py`**: Headless Blender runner (`--stills auto`, `--stills 2.0,6.5`, `--preview`, `--frames 1-300`, `--save`).
- **`kit/finish.py`**: Mixes voice + nursery music + toy SFX to -14 LUFS, applies candy-clean pastel grade, and renders bouncing-ball sing-along karaoke captions into `story/final.mp4`.
- **`kit/check.py`**: Automated QA gate checking resolution, duration, LUFS, beat-cut cadence, zero frozen stretches, zero dark/scary frames, and writing visual contact sheets (`story/check/`).
- **`kit/rater/`**: Blind 8-row CoComelon-standard critic (`RATER_PROMPT.md` + `rate_prep.py`).
- **`examples/happy_morning/`**: Complete worked example episode (*"Happy Morning Brush & Play!"*) demonstrating multi-set choreography, toddler/family/duckling cast, sing-along lyrics, and beat-locked camera cuts.
- **`.github/workflows/render-melonkids.yml`**: 15-job parallel Ubuntu matrix workflow for rendering full 60s HD episodes on GitHub Actions when working from CPU-only VMs like `muse.ai`.

---

## Quickstart

```bash
# 1. Setup free local tools (use --lite for quick check without large model downloads)
python kit/setup.py

# 2. Build cast sheet, nursery music + beat grid, and bar-locked vocals for the example
python kit/cast.py examples/happy_morning
python kit/music.py examples/happy_morning
python kit/voice.py examples/happy_morning

# 3. Render one preview still per shot (fast look & framing check)
blender -b --factory-startup --python kit/render.py -- examples/happy_morning --stills auto

# 4. Render full animation frames (or use .github/workflows/render-melonkids.yml on GitHub Actions)
blender -b --factory-startup --python kit/render.py -- examples/happy_morning

# 5. Master audio (-14 LUFS), apply candy grade & bouncing sing-along karaoke captions, and verify
python kit/finish.py examples/happy_morning
python kit/check.py examples/happy_morning
python kit/rater/rate_prep.py examples/happy_morning
```
