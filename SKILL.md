---
name: melonkids_3d
description: Produce CoComelon-style 3D kids nursery-rhyme or early-learning videos (single 35-180s song OR 15-20 minute 6-chapter daily educational compilations, 16:9 YouTube Kids or 9:16 Shorts) with Blender EEVEE, full 3D Kinderschema chibi toddlers/family/animals, procedural 3D toyetic playset worlds, built-in nursery-rhyme synthesizer and beat grid, bar-locked cheerful vocals (Kokoro-82M or Indonesian/custom WAV + multilingual faster-whisper), and bouncing-ball sing-along karaoke captions. 100% free tools, zero generative AI images.
---

# MelonKids-3D (SKILL.md for Muse AI)

> **15-20 Minute Daily Episode / Compilation Mode:**
> Whenever the user asks for a **15-20 minute daily kids video** (or multi-song educational compilation), read and follow **[MUSE_DAILY_15MIN_GUIDE.md](MUSE_DAILY_15MIN_GUIDE.md)** in full! Build **6 modular 2.5-3.0 min musical chapters (`76-84 bars` each)** sharing `episodes/shared_cast.json`, render via `.github/workflows/render-daily-episode.yml`, and stitch with `python kit/concat.py` + `python kit/check.py <episode_dir> episode_final.mp4 check --episode`.

## Muse adaptations and standing production laws (read first)

- **100% procedural 3D geometry and shaders - zero generative AI images or video.** Unlike `stickman_advanced` (which relied on a fixed AI-drawn raster pack for a 1900 European town), every character, face, outfit, toy, house, bus, tree, and room in `MelonKids-3D` is built in pure 3D Blender Python geometry (`kit/studio.py`). This obeys the standing rule: never use generative AI to create images, characters, environments, or video. Close-ups never blur, and any kids routine or nursery rhyme works cleanly.
- **100% free local tools only. No ElevenLabs, no Cartesia, no paid APIs ever.**
  - English vocals use free local **Kokoro-82M** (`af_heart+af_bella` warm mom/teacher voice, `af_nicole` cheerful kid voice, `am_puck` dad/brother voice).
  - Indonesian (`"lang": "id"`) or custom vocals: place the user's recorded `custom_vo.wav` in `story/custom_vo.wav` (or record per-line wavs in `story/vo/`). `kit/voice.py` aligns words automatically using multilingual `faster-whisper` (`base`, `language="id"`) and uses the exact `script.json` spelling for sing-along captions.
  - Music and sound effects are synthesized locally in pure Python/NumPy by `kit/music.py` (marimba, glockenspiel, ukulele chords, bouncy bass, claps, shaker, and cute toy SFX).
- **Muse VM CPU rule vs GitHub Actions parallel render.** Blender EEVEE uses a GPU when available. On CPU-only Muse VMs (Blender 4.0+, 4 CPUs, software Mesa `llvmpipe`), full 1,500-frame animation renders take hours. Therefore:
  1. **Stills first, always.** Render one still per shot (`--stills auto`), inspect every single frame for framing, cropped heads, floating feet, or dark corners, and score them before committing to a full render.
  2. **Full renders go to GitHub Actions** using `.github/workflows/render-melonkids.yml` (15 parallel Ubuntu matrix jobs + automatic `finish.py` and `check.py`), or run locally only when a GPU is available.
- **Original characters and melodies only.** Apply the visual ergonomics, Kinderschema proportions, high-key pastel lighting, and beat-locked pacing studied from top preschool 3D channels, but NEVER use trademarked character names (`JJ`, `TomTom`, `YoYo`, `Bingo`, `CoComelon`) or copyrighted modern songs. Invent original kid characters (`Bibi`, `Lala`, `Toto`, `Mama`, `Papa`, `Kwek`) and write original nursery melodies or arrange public-domain classics (*Twinkle Twinkle*, *Wheels on the Bus*, *If You Are Happy*, *Row Your Boat*, *Old MacDonald*).
- **No em dash (U+2014) or en dash (U+2013)** anywhere in scripts, lyrics, captions, JSON files, or markdown reports. Use standard hyphens (`-`), commas, or full stops only.
- **Test-only unless explicitly instructed to publish.** Never upload to YouTube or Drive unless the user explicitly asks.

---

## Why this style works for toddlers (the CoComelon visual & musical formula)

Every number in this kit comes from studying preschool 3D nursery-rhyme production:

1. **Kinderschema 3D Chibi Proportions (`kit/cast.py` + `kit/studio.py`)**
   - **Toddler hero (`archetype: "toddler"`, height `0.78 m`):** head is `45%` of total body height, chubby rounded cheeks, small button nose, stubby curved limbs, soft mitten hands, signature forehead hair curl or pigtails.
   - **Eyes:** large 3-layer glossy spheres positioned low on the face (`44%` up the head), colored iris disc, dark pupil, **two white specular catchlights** (large upper-left, small lower-right), animated 3D upper/lower eyelids, and expressive 3D eyebrows.
   - **Unambiguous emotions:** toddlers read broad, clear expressions (`happy`, `wonder`, `laugh`, `curious`, `proud`, `surprised`). Mouths open wide on sung vowels with visible baby tooth and tongue.
   - **Older sibling (`"kid"`, `0.96 m`, head `36%`), Parent/Teacher (`"adult"`, `1.46 m`, head `26%`), Cute 3D Animal (`"animal"`, `0.42-0.55 m`):** `duckling`, `puppy`, `bunny`, `teddy`, `melon_buddy`.

2. **Color Ergonomics & High-Key Toyetic Lighting**
   - **Foreground pop vs pastel set:** characters wear clean, solid primary/secondary colors (`#FF3B4E` coral red, `#2997FF` sky blue, `#FFD426` sunny yellow, `#30D158` meadow green, `#FF8A2B` tangerine) or simple 2-color stripes/polka dots, standing inside soft pastel rooms and sunny green parks.
   - **Tactile vinyl/playset materials:** skin and toys use smooth non-metallic shaders (`roughness 0.32-0.45`, gentle subsurface/coat, zero harsh specular metal).
   - **Zero scary shadows:** soft warm sun key + bright pastel hemisphere bounce + gentle rim light + soft ground contact shadow disc under every character. Mean frame brightness stays high (`luma >= 55`); `finish.py` NEVER adds a dark edge vignette.

3. **Beat-Locked Pacing & Toddler Eye-Level Camera**
   - **Tempo:** `108` to `124` BPM in `4/4` time (`1 bar = 1.93 s to 2.22 s`).
   - **Shot duration:** cut every `1` or `2` musical bars (`1.8 s` to `3.6 s`), snapping shot boundaries strictly to `B.bar(n)`.
   - **Camera height & lens:** lowered to toddler eye level (`0.50 m` to `0.95 m`), using a friendly `38 mm` to `45 mm` focal length so round chibi faces never warp. Every shot keeps gentle motion (slow push-in, gentle arc, lateral track, or chorus beat-sway).
   - **Multisensory sync:** characters bounce (`C.bounce_beat`), clap (`C.clap`), waddle (`C.walk`), blink, and sing on the exact beat (`B.beat(n)`).

---

## 1. Setup (once per machine)

Run from the root of `MelonKids-3D/`:

```bash
python kit/setup.py
```

- Use `python kit/setup.py --lite` on machines where you only want to prep scripts, cast sheets, music, and timing without downloading large models.
- `setup.py` writes `kit/env.json` with paths to `python`, `blender` (Blender 4.0 to 5.2 supported), `ffmpeg`, `kokoro_model`, `kokoro_voices`, `whisper` (multilingual `base`), and `font` (`Nunito`).
- Below, `PY` means the `python` path in `kit/env.json`, and `BLENDER` means the `blender` path in `kit/env.json`.

---

## 2. Plan the Episode & Nursery Song (10 min)

Create a new folder `story/` (for example `stories/brush_teeth/`). Before writing code, pick **one clear toddler routine or early-learning theme**:
- Daily joyful routines: brushing teeth, washing hands, eating colorful fruits/veggies, bath time bubbles, getting dressed, tidy-up toy time, bedtime lullaby.
- Classic discovery & play: riding the yellow school bus, ABC blocks, counting 1-2-3 animals in the park, sharing toys at preschool, animal sounds dance.

Design a **4-part repetitive nursery structure** (`36 s` to `64 s`, `18` to `32` bars at `112-120` BPM):
1. **Intro (`Bars 1-2`):** Immediate visual hook - toddler hero and cute animal buddy already moving/bouncing in a bright 3D set with playful marimba intro and giggle/boing SFX.
2. **Verse 1 (`Bars 3-10`):** Show the routine step by step with concrete physical actions (pick up toothbrush, squeeze paste, brush up and down).
3. **Chorus (`Bars 11-18`):** Catchy repetitive sing-along hook ("Brush, brush, happy teeth! Shine so bright today!"), group dance/clap with sibling or parent, floating 3D music notes or bubbles.
4. **Verse 2 / Payoff & Cheer (`Bars 19-26`):** Hero succeeds by themselves, star burst reward, big proud smile, final musical cadence on the last bar.

---

## 3. Write `story/song.json` and Run `PY kit/music.py story`

`story/song.json` defines the BPM, musical key,aspect ratio, section map, melody style (or custom notes), and cute SFX cues:

```json
{
  "title": "Happy Morning Brush and Play",
  "bpm": 116,
  "beats_per_bar": 4,
  "bars": 20,
  "key": "C",
  "style": "sunny_bounce",
  "aspect": "16:9",
  "sections": [
    {"name": "intro", "start_bar": 1, "bars": 2, "energy": 0.75},
    {"name": "verse1", "start_bar": 3, "bars": 6, "energy": 0.85},
    {"name": "chorus", "start_bar": 9, "bars": 6, "energy": 1.0},
    {"name": "verse2", "start_bar": 15, "bars": 4, "energy": 0.9},
    {"name": "outro", "start_bar": 19, "bars": 2, "energy": 0.8}
  ],
  "sfx": [
    {"bar": 1, "beat": 1.0, "kind": "sparkle"},
    {"bar": 2, "beat": 3.0, "kind": "quack"},
    {"bar": 5, "beat": 1.0, "kind": "bubble_pop"},
    {"bar": 9, "beat": 1.0, "kind": "cheer_chime"},
    {"bar": 18, "beat": 4.0, "kind": "boing"},
    {"bar": 20, "beat": 1.0, "kind": "sparkle"}
  ]
}
```

- **Available `style` presets in `kit/music.py`:**
  - `"sunny_bounce"` (original cheerful C/F/G nursery marimba + ukulele bounce)
  - `"wheels_bus"` (public-domain *Wheels on the Bus* bouncy march)
  - `"twinkle_star"` (public-domain *Twinkle Twinkle / ABC* gentle glockenspiel + marimba)
  - `"happy_clap"` (public-domain *If You Are Happy and You Know It* rhythmic clap groove)
  - `"morning_brush"` (upbeat morning routine melody, *Mulberry Bush* rhythmic meter)
  - `"animal_dance"` (playful farm/park animal bounce)
  - Or provide `"melody": [{"bar": 3, "beat": 1.0, "note": "C5", "dur": 0.5}, ...]` for a 100% custom melody!
- **Available `sfx` kinds:** `"sparkle"`, `"boing"`, `"bubble_pop"`, `"quack"`, `"woof"`, `"giggle_pop"`, `"horn_beep"`, `"slide_up"`, `"slide_down"`, `"cheer_chime"`.
- **`aspect`:** `"16:9"` (`1920x1080` YouTube Kids default) or `"9:16"` (`1080x1920` YouTube Shorts).

Run:
```bash
PY kit/music.py story
```
This generates `story/music.wav`, `story/sfx.wav`, and `story/beats.json`.

---

## 4. Write `story/script.json` and Run `PY kit/voice.py story`

In nursery-rhyme videos, lines do NOT run back-to-back like fast narration - **every lyric line is locked to a musical bar (`"bar"` and `"bars"`)** so the vocals sing/chant in rhythm with `music.wav`!

```json
{
  "title": "Happy Morning Brush and Play",
  "lang": "en",
  "voice": "af_heart+af_bella",
  "speed": 1.02,
  "lines": [
    {"bar": 3, "bars": 2, "who": "mama", "text": "Good morning Bibi, look at the sun!"},
    {"bar": 5, "bars": 2, "who": "bibi", "voice": "af_nicole", "text": "Time to brush teeth, morning is fun!"},
    {"bar": 7, "bars": 2, "who": "lala", "voice": "af_bella", "text": "Up and down, round and round!"},
    {"bar": 9, "bars": 2, "who": "all",  "text": "Brush, brush, happy teeth, shiny and clean!"},
    {"bar": 11, "bars": 2, "who": "all", "text": "Biggest bright smile that you ever have seen!"},
    {"bar": 13, "bars": 2, "who": "bibi", "voice": "af_nicole", "text": "Splash go the bubbles, hooray hooray!"},
    {"bar": 15, "bars": 2, "who": "mama", "text": "Now let us run to the park and play!"},
    {"bar": 17, "bars": 2, "who": "all", "text": "Jump in the sunshine, happy all day!"}
  ]
}
```

Rules for lyrics:
- Simple 2-syllable and 1-syllable early-childhood words, concrete actions, clear rhymes, positive encouragement.
- Keep each 2-bar line between **5 and 10 words** so words stay slow, clear, and easy for toddlers to follow (`110` to `155` WPM inside active bars).
- No em-dashes, no brackets, no complex clauses.
- For Indonesian (`"lang": "id"`): if `story/custom_vo.wav` exists, `kit/voice.py` uses your recording and aligns every word to `script.json` with multilingual Whisper.

Run:
```bash
PY kit/voice.py story
```
This writes `story/voice.wav` and `story/timing.json`.

---

## 5. Define the Cast (`story/cast.json`) and Run `PY kit/cast.py story`

Describe your 3D chibi cast in `story/cast.json`:

```json
{
  "chars": {
    "bibi": {
      "archetype": "toddler",
      "skin": "#FFD6B8",
      "eyes": "#2B6CB0",
      "hair": "jj_curl",
      "hair_color": "#5C3A21",
      "outfit_kind": "onesie",
      "outfit": "#2997FF",
      "trim": "#FFE135",
      "shoes": "#FFFFFF",
      "motif": "star"
    },
    "lala": {
      "archetype": "kid",
      "skin": "#FFD2B2",
      "eyes": "#2F855A",
      "hair": "pigtails",
      "hair_color": "#3B2314",
      "outfit_kind": "striped_tee",
      "outfit": "#FF4B6E",
      "trim": "#FFFFFF",
      "pants": "#4C6EF5",
      "shoes": "#FF4B6E"
    },
    "mama": {
      "archetype": "adult",
      "skin": "#FFD4B5",
      "eyes": "#4A5568",
      "hair": "mom_bun",
      "hair_color": "#4A2E1B",
      "outfit_kind": "cardigan",
      "outfit": "#30D158",
      "trim": "#FFF5D6",
      "pants": "#3B5BDB",
      "shoes": "#FFFFFF"
    }
  },
  "animals": {
    "kwek": {
      "species": "duckling",
      "color": "#FFD426",
      "accent": "#FF8A2B"
    }
  }
}
```

- **`archetype`:** `"toddler"` (`0.78 m`), `"kid"` (`0.96 m`), `"adult"` (`1.46 m`).
- **`hair`:** `"jj_curl"`, `"tuft"`, `"pigtails"`, `"bob"`, `"short_part"`, `"mom_bun"`, `"dad_wave"`.
- **`outfit_kind`:** `"onesie"`, `"overalls"`, `"striped_tee"`, `"polka_pj"`, `"cardigan"`, `"dress"`, `"tshirt"`.
- **`motif`:** `"none"`, `"star"`, `"heart"`, `"melon"`, `"sun"`.
- **`animals` (`species`):** `"duckling"`, `"puppy"`, `"bunny"`, `"teddy"`, `"melon_buddy"`.
- Give every main human character a **distinct high-saturation outfit color** (`kit/cast.py` checks RGB contrast and warns if two characters look too similar).

Run:
```bash
PY kit/cast.py story
```
Open `story/cast/lineup.jpg` to verify proportions, hair silhouettes, and color separation before opening Blender.

---

## 6. Choreograph the 3D Scene (`story/scene.py`)

`story/scene.py` starts with `from studio import *` and builds the 3D sets, places the cast, animates beat-synced actions and lip-sync, adds floating 3D rewards, and cuts the camera on musical downbeats.

### Complete `kit/studio.py` API Reference

- **Musical Beat & Word Timing (`B` and `T`):**
  - `B.bar(n, beat=1.0)` -> exact time in seconds of Bar `n`, Beat `beat` (1-indexed, just like sheet music!).
  - `B.bars(b0, b1)` -> `(start_sec, end_sec)` from start of bar `b0` to start of bar `b1` (e.g. `B.bars(3, 5)` covers Bars 3 and 4).
  - `B.beat_dur`, `B.bar_dur`, `B.bpm`.
  - `T.line(i)` -> `(start_sec, end_sec)` of lyric line `i`.
  - `T.at("word", after=0.0)` / `T.end("word", after=0.0)` -> exact word timestamp.
  - `T.dur` -> total video duration in seconds.

- **Looks & Lighting:**
  - `look(name, at=0.0)` -> switches high-key lighting preset at time `at`:
    - `"playroom_bright"`, `"bath_clean"`, `"sunny_morning"`, `"park_day"`, `"golden_playtime"`, `"bedtime_pastel"`.

- **6 Ready-Made 3D Toyetic Sets (each returns a dict of key landmark positions!):**
  - `S_play = set_playroom(origin=(0, 0, 0))` -> pastel walls, wainscoting, colorful ABC foam playmat, wooden ABC blocks, toy train, bookshelf, sunny window, plush rug. Landmarks: `S_play["center"]`, `S_play["mat"]`, `S_play["blocks"]`, `S_play["window"]`.
  - `S_bath = set_bathroom(origin=(35, 0, 0))` -> aqua pastel tile wall, mirror, rounded sink, toddler step-stool, colorful cups & giant toothbrush prop, bubble bathtub with rubber ducky. Landmarks: `S_bath["stool_top"]`, `S_bath["sink"]`, `S_bath["tub"]`.
  - `S_park = set_playground(origin=(75, 0, 0))` -> curved green lawn, pastel hills, puffy 3D clouds, toddler slide, swing set, picket fence, lollipop trees, daisy clusters, blue duck pond. Landmarks: `S_park["center"]`, `S_park["slide_foot"]`, `S_park["pond"]`, `S_park["swing"]`.
  - `S_kit = set_kitchen(origin=(120, 0, 0))` -> pastel cabinets, rounded breakfast table, fruit bowl (3D apples, bananas, oranges), milk cups, sunny window. Landmarks: `S_kit["table"]`, `S_kit["front"]`.
  - `S_cls = set_classroom(origin=(160, 0, 0))` -> rainbow circle-time rug, ABC chalkboard easel, colorful cubbies, kid table.
  - `S_bus = set_school_bus(origin=(200, 0, 0))` -> rounded yellow 3D school bus (`S_bus["bus"]`, `animate_bus(S_bus, t0, t1)` spins wheels and swishes wipers!), sidewalk, cute neighborhood houses, trees.

- **3D Chibi Characters (`char`) & Cute Animals (`animal`):**
  - `bibi = char("bibi", at=S_play["mat"], yaw=0)` -> spawns articulated 3D character from `story/cast/meta.json` (automatically adds breathing, anti-twinning idle motion, irregular natural 3D eyelid blinks, and dynamic ground contact shadow!).
  - `bibi.place(t, at=(x, y, z), yaw=0)` -> instant teleport across a hard camera cut to a new set (e.g. moving from playroom to bathroom at `B.bar(5)`!).
  - `bibi.walk(t0, t1, to=(x, y, z), hop=0.035)` -> bouncy toddler waddle-walk with swinging arms and automatic turn toward travel direction.
  - `bibi.turn(t0, t1, yaw=25)` -> smooth turn to face camera or another character.
  - `bibi.bounce_beat(t0, t1, amp=0.045, every_beats=1)` -> signature CoComelon rhythmic knee-squash & head-bob synced to `B.bpm`!
  - `bibi.dance(t0, t1, style="happy_sway" | "clap_bounce" | "jump_joy" | "march")` -> full-body rhythmic nursery choreography.
  - `bibi.clap(t0, t1, every_beats=1)` -> hands clap together in front of chest on the beat.
  - `bibi.wave(t0, t1, hand="R")` -> friendly forward-tilted wave that clears the big chibi head cleanly.
  - `bibi.brush_teeth(t0, t1, color="#FF4B6E")` -> equips a cute 3D toothbrush in the right hand and animates rhythmic brushing back-and-forth on the beat!
  - `bibi.wash_hands(t0, t1)` -> rubs both hands together with soapy white foam bubbles visible during `[t0, t1]`!
  - `bibi.eat_bite(t, color="#FF3B4E", dur=1.1)` -> raises a cute 3D fruit/snack to the mouth, opens mouth, and chews happily!
  - `bibi.jump(t, height=0.20, dur=0.62)` -> squash anticipation -> stretch jump -> landing squash -> settle (contact shadow shrinks while airborne!).
  - `bibi.point_at(t0, t1, target=(x, y, z), hand="R")` -> points arm & turns head slightly toward target.
  - `bibi.head_tilt(t0, t1, deg=10)` / `bibi.nod(t, times=2)`.
  - `bibi.expr(t, kind="happy" | "wonder" | "laugh" | "curious" | "proud" | "surprised")` -> animates 3D eyebrows, eyelids, cheeks, and mouth expression.
  - `bibi.sing(line_idx)` or `bibi.sing_range(t0, t1)` -> automatic 3D jaw/mouth syllable lip-sync matched to `timing.json` words!
  - `kwek = animal("kwek", at=..., yaw=...)` -> methods: `.place(t, at, yaw)`, `.bounce_beat(t0, t1)`, `.waddle(t0, t1, to)`, `.hop(t, height=0.18)`, `.flap(t0, t1)`, `.wag(t0, t1)`.

- **3D Rewards, Props & Particles:**
  - `floating_notes(at, t0, t1, count=6)` -> colorful 3D musical notes rising & swaying during chorus bars.
  - `bubble_stream(at, t0, t1, count=14)` -> shiny translucent 3D soap bubbles floating up (great for bathroom & park!).
  - `star_burst(at, t, count=8)` -> twinkling gold 3D stars popping outward on a milestone/cheer beat.
  - `learning_badge_3d(text, at, t0, t1, color="#FF3B4E")` -> oversized rounded 3D `"A"`, `"B"`, `"C"` or `"1"`, `"2"`, `"3"` pop-in block with bounce overshoot.

- **Beat-Locked Toddler Eye-Level Camera (`shot`):**
  ```python
  shot(
      t0, t1,
      target=(x, y, z),          # look-at point (aim at character chest/chin height ~0.48-0.62m for toddlers!)
      yaw=0, yaw_to=12,          # horizontal orbit angle in degrees ( camera moves gently in EVERY shot )
      pitch=6, pitch_to=4,       # gentle downward angle (4 to 10 deg = warm toddler eye level)
      dist=2.4, dist_to=2.05,    # distance in meters (push-in from 2.4m to 2.05m)
      lens=40,                   # 38 to 45 mm friendly portrait lens (never < 28 mm!)
      sway=0.02,                 # gentle musical camera sway on chorus shots
      look_name="playroom_bright"
  )
  ```
  - **Framing rules (critical!):**
    - For a single toddler (`0.78 m` tall), aim `target` at `char_pos + V(0, 0, 0.46)` with `dist=2.0-2.4` (`16:9`) or `dist=2.6-3.2` (`9:16`).
    - For toddler + adult together, aim `target` at `mid_pos + V(0, 0, 0.72)` with `dist=3.2-3.8` (`16:9`) or `dist=4.0-4.6` (`9:16`).
    - Never leave a shot longer than `4.0 s` (`2 bars`), and never freeze `yaw == yaw_to and dist == dist_to and target == target_to` without `sway > 0`.

---

## 7. Render Stills First, Inspect Every Shot, Then Render Full Video

1. **Render one preview still per shot (fast check):**
   ```bash
   BLENDER -b --factory-startup --python kit/render.py -- story --stills auto
   ```
   Open every `story/stills/shot*.jpg`! `render.py` also prints `[framing]` diagnostics listing every visible character's feet and head top in screen coordinates (`0..1`). Verify:
   - Head top `hy` is safely inside `0.08 .. 0.85` (never cropped at top edge `hy < 0.04`!).
   - Feet/body are above the bottom karaoke caption band (`y < 0.82`).
   - Background is rich and toyetic (no empty grey void, no character clipping inside furniture).

2. **Render full frames:**
   - Local GPU:
     ```bash
     BLENDER -b --factory-startup --python kit/render.py -- story
     ```
   - Muse VM (CPU-only): stage `story/` and run `.github/workflows/render-melonkids.yml` on GitHub Actions (run `smoke_test=true` on a branch first for frames 1-10, then run the 15-job parallel render).

---

## 8. Master Audio, Sing-Along Karaoke & QA (`finish.py`, `check.py`, `rater/`)

```bash
PY kit/finish.py story
PY kit/check.py story
PY kit/rater/rate_prep.py story
```

- `finish.py` mixes `voice.wav` + `music.wav` (`-11 dB` under vocals so melody supports sing-along clearly!) + `sfx.wav` (`-6 dB`), normalizes loudness to **`-14 LUFS`** (`-1.5 dBTP`), applies the bright candy-clean CoComelon pastel grade, and draws **bouncing-ball sing-along karaoke captions** (`story/final.mp4`).
- `check.py` verifies dimensions, duration (`25-240 s` per song/chapter, or `14-22 min` with `--episode`), LUFS, true peak, shot cut cadence (`1.5-4.2 s`), zero frozen stretches (`> 1.0 s`), **zero dark/scary frames (`luma < 38`)**, zero single-frame flashes, and writes `story/check/sheet.jpg`, `hook.jpg`, `ending.jpg`, `detail_1..4.jpg`, and `report.md`.
- For **15-20 minute multi-chapter episodes**, run `PY kit/concat.py episodes/day_XX` to generate animated 3s chapter bumpers, stitch all 6 chapters into `episode_final.mp4`, and emit `episode_manifest.json` + `youtube_metadata.md`. Then run `PY kit/check.py episodes/day_XX episode_final.mp4 check --episode`.
- Score the output against `kit/rater/RATER_PROMPT.md` (must achieve `>= 7/10` on all 8 rows and `>= 60/80` total for `GOOD`). If any row is `< 7`, fix `scene.py` and re-render before delivering!
