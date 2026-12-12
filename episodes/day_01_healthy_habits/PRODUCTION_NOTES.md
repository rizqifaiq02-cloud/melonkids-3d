# Episode Hari 1: Bibi Sehat dan Bersih Setiap Hari

Status: stills gate passed in VM. Full render not started. Waiting for owner approval.

## Format

- Target: 16 to 18 minutes, 16:9, 1920x1080, 30 fps
- Chapters total: 1026.0 seconds (17.10 minutes)
- With five 3 second bumpers: 1041.0 seconds (17.35 minutes)
- Voice: English Kokoro, group `af_heart+af_bella`, Bibi `af_nicole`
- Music and SFX: synthesized locally by `kit/music.py`, free tools only
- Visuals: 100 percent procedural Blender EEVEE code, no AI image or video generator
- Cast names: Bibi, Lala, Toto, Mama, Papa, Kwek, Boni

## Chapters

| Segment | Title | Bars | BPM | Duration | Shots | SFX | Badge |
|---|---|---:|---:|---:|---:|---:|---|
| seg_01_senam_pagi | Morning Exercise with Bibi | 82 | 116 | 170.3s | 47 | 13 | GO |
| seg_02_cuci_tangan | Wash Your Hands with Bibi | 84 | 118 | 171.5s | 48 | 13 | 20s |
| seg_03_makan_sayur_buah | Rainbow Plate of Veggies and Fruit | 80 | 114 | 169.1s | 46 | 13 | YUM |
| seg_04_sikat_gigi | Brush Your Teeth Morning and Night | 82 | 116 | 170.3s | 47 | 13 | 2min |
| seg_05_mandi_gelembung | Bubble Bath with Kwek | 80 | 112 | 172.1s | 46 | 13 | POP |
| seg_06_tidur_nyenyak | Sleep Tight, Bibi | 76 | 106 | 172.7s | 44 | 12 | Zzz |

Each chapter has 29 lyric lines. Quiz sections leave bars 39 to 40 without vocals for toddler answers, with a 3D learning badge, point, head tilt, and star burst on the answer.

## Stills gate

- Method: `kit/render.py --stills auto` per chapter in the VM at preview size, one still per shot midpoint, 278 stills total.
- Framing log result: zero warnings in all six chapters. No cropped heads, no side edge clips.
- Every still was inspected through per chapter contact sheets.
- Fixes applied during the gate: wider camera distances, lower pitch, tighter cast spread, adults staged behind kids, kitchen cast moved in front of the table, Bibi staged inside the tub, and badge text scaling for three and four character badges.
- Known visual limits: bathroom and kitchen sets are bright and sparse, characters are toy-like procedural primitives, and expressions can look worried in some frames. This is a kit limit, not a framing failure.

## Full render plan after approval

1. Push this project to the GitHub repo chosen by the owner. `.gitignore` already excludes wav files, stills, frames, and `kit/env.json`, so the repo package stays small.
2. Run `.github/workflows/render-daily-episode.yml` with `smoke_test: true` first.
3. Run the same workflow with `smoke_test: false`: 6 chapters x 4 chunks = 24 parallel jobs.
4. Workflow finishes each chapter, joins chapters with 3 second bumpers through `kit/concat.py`, and validates with `kit/check.py --episode`.
5. Download `episode_final.mp4`, run rater prep, then upload the final video to a new folder in the shared Drive folder.

Do not run the full render or upload the final video before owner approval.
