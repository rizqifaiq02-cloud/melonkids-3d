# MUSE_DAILY_15MIN_GUIDE.md: Panduan Produksi Video Anak 15-20 Menit/Hari untuk Muse AI

Dokumen ini adalah SOP operasional resmi bagi **Muse AI (`muse.ai`)** untuk memproduksi **1 episode video anak-anak berdurasi 15-20 menit setiap hari** (gaya animasi 3D musikal prasekolah ala CoComelon) menggunakan kit **`MelonKids-3D`**.

> **ATURAN KERAS WAJIB BACA (JANGAN DILANGGAR):**
> 1. **Jangan pernah membuat 1 video 18 menit dalam satu file `scene.py` raksasa** (30.000+ frame akan menghabiskan RAM dan melewati batas waktu GitHub Actions). Gunakan arsitektur **Kompilasi 6 Bab Musikal (`seg_01` s.d. `seg_06`)**: setiap bab berdurasi **2 menit 40 detik s.d. 3 menit 00 detik (`76-84 bar`)**, lalu digabung otomatis dengan *bumper* animasi 3 detik melalui `python kit/concat.py` menjadi **`16 - 18 menit` (`episode_final.mp4`)**.
> 2. **100% Prosedural 3D & Gratis:** dilarang keras memakai ElevenLabs, Cartesia, atau generator gambar/video AI. Gunakan hanya `kit/music.py`, `kit/voice.py` (`Kokoro-82M` untuk Inggris atau `story/custom_vo.wav` + multilingual Whisper untuk Indonesia), dan `kit/studio.py` (Blender EEVEE).
> 3. **Dilarang memakai karakter em-dash (`U+2014`) atau en-dash (`U+2013`)** di seluruh script, lirik, teks layar, metadata, dan laporan. Gunakan tanda hubung biasa (`-`) atau titik dua (`:`).
> 4. **Stills First di VM Muse, Full Render di GitHub Actions:** selalu render `--stills auto` lebih dulu dan periksa log `[framing]` agar 0 kepala terpotong sebelum mengirim full render ke `.github/workflows/render-daily-episode.yml`.

---

## 1. Riset Formula Retensi 15-20 Menit YouTube Kids

Mengapa video kompilasi edukasi dan kesehatan anak berdurasi 15-20 menit sangat efektif menahan atensi balita dan orang tua?

1. **Struktur 6 Bab Tematik (~2m 45s per Bab):** Atensi aktif balita bekerja dalam siklus ~2.5-3 menit per lagu/rutinitas. Pergantian tema + jeda *bumper* pastel 3 detik (*"Bagian 2: Cuci Tangan!"*) me-reset *orienting response* tanpa memutus aliran tontonan.
2. **Formula Interaktif *Call-and-Response* + *Wait Time* 2 Bar:** Jangan biarkan lirik bernyanyi terus tanpa napas. Di akhir setiap 2 baris lirik tanya (*"Mana warna merah? Ayo tunjuk!"*), beri **jeda 2 bar (`~4 detik`)** tanpa vokal sementara karakter memiringkan kepala (`head_tilt`), menunjuk (`point_at`), dan muncul `learning_badge_3d(...)`. Balita di rumah akan ikut menjawab layar!
3. **Konsistensi Tokoh Harian (`episodes/shared_cast.json`):** Gunakan tokoh keluarga tetap dari Hari 1 hingga seterusnya (`Bibi` balita baju biru, `Lala` kakak baju pink bergaris, `Toto` baju oranye, `Mama` baju hijau, `Papa` baju ungu, `Bebek Kwek` kuning, dan `Anjing Boni` cokelat) agar anak membangun keakraban (*parasocial familiarity*).
4. **Pacing Kamera & Warna *High-Key*:** Kamera setinggi mata balita (`lens 38-45 mm`), *cut* setiap **1-2 bar musik (`1.8 - 3.8 detik`)**, kecerahan tinggi (`luma >= 45`), tanpa *vignette* gelap atau sudut ruangan menyeramkan.

---

## 2. Kurikulum Ide Topik 3 Hari Pertama (1 Video/Hari, 15-20 Menit)

Blueprint JSON untuk ketiga hari sudah tersedia di folder `episodes/day_01_healthy_habits/`, `episodes/day_02_early_learning/`, dan `episodes/day_03_manners_safety/`.

### Hari 1 (`episodes/day_01_healthy_habits`): Kesehatan, Kebersihan & Rutinitas Tubuh (~17m 20s)
**Judul Episode:** `Bibi Sehat dan Bersih Setiap Hari`

| Bab (`id`) | Topik & Pesan Kesehatan | BPM & Bar | Durasi Target | Set 3D & Tokoh | Aksi & Efek `studio.py` Wajib |
|---|---|---|---|---|---|
| `seg_01_senam_pagi` | **Senam Pagi Kepala Pundak Lutut Kaki**: pemanasan pagi & mengenal anggota tubuh | `116 BPM`, `82 bar` | `~170 s` | `set_playground` (`bibi`, `lala`, `toto`, `mama`, `kwek`) | `bounce_beat`, `jump`, `nod`, `dance("jump_joy")`, `floating_notes` |
| `seg_02_cuci_tangan` | **Cuci Tangan Usir Kuman Nakal**: 4 langkah cuci tangan pakai sabun sebelum makan | `118 BPM`, `84 bar` | `~171 s` | `set_bathroom` (`bibi`, `mama`, `boni`) | `wash_hands`, `bubble_stream`, `learning_badge_3d("20s")`, `star_burst` |
| `seg_03_makan_sayur_buah` | **Piring Warna-Warni Sayur dan Buah**: makan buah & sayur agar badan bertenaga | `114 BPM`, `80 bar` | `~168 s` | `set_kitchen` (`bibi`, `lala`, `mama`, `papa`) | `eat_bite`, `point_at`, `head_tilt`, `expr("wonder")`, `star_burst` |
| `seg_04_sikat_gigi` | **Sikat Gigi Pagi dan Malam Bersinar**: menyikat atas-bawah-bulat agar gigi bebas kuman | `116 BPM`, `82 bar` | `~170 s` | `set_bathroom` (`bibi`, `lala`, `mama`, `kwek`) | `brush_teeth`, `bubble_stream`, `clap`, `floating_notes` |
| `seg_05_mandi_gelembung` | **Mandi Busa Ceria Bersama Bebek Kwek**: menjaga kebersihan badan setelah bermain | `112 BPM`, `80 bar` | `~172 s` | `set_bathroom` (`bibi`, `mama`, `kwek`) | `bubble_stream`, `kwek.flap`, `kwek.hop`, `bibi.laugh` |
| `seg_06_tidur_nyenyak` | **Waktunya Istirahat Agar Tubuh Kuat**: pendinginan sore/malam, berdoa/tidur tepat waktu | `106 BPM`, `76 bar` | `~172 s` | `set_playroom` (`bibi`, `mama`, `papa`, `boni`) | `look("bedtime_pastel")`, `wave`, `nod`, `floating_notes`, `star_burst` |

**Contoh Hook Chorus Hari 1:**
- Bahasa Indonesia: *"Cuci cuci tangan, gosok pakai sabun! Kuman nakal pergi, tangan bersih harum!"*
- English: *"Wash, wash, wash your hands, scrub with bubbly soap! Germs go far away, healthy every day!"*

---

### Hari 2 (`episodes/day_02_early_learning`): Pelajaran Dasar Prasekolah ABC, 123, Warna & Bentuk (~17m 40s)
**Judul Episode:** `Petualangan Belajar ABC, 123, Warna dan Bentuk`

| Bab (`id`) | Topik & Materi Belajar | BPM & Bar | Durasi Target | Set 3D & Tokoh | Aksi & Efek `studio.py` Wajib |
|---|---|---|---|---|---|
| `seg_01_bus_sekolah` | **Roda Bus Sekolah Kuning Berputar**: lagu naik bus ke sekolah & mengenal suara kota | `118 BPM`, `84 bar` | `~171 s` | `set_school_bus` (`bibi`, `lala`, `toto`, `papa`, `boni`) | `animate_bus`, `dance("clap_bounce")`, `wave`, `sfx: horn_beep` |
| `seg_02_huruf_abcde` | **Menyusun Balok Huruf A B C D E**: fonik & pengenalan 5 huruf awal | `112 BPM`, `80 bar` | `~172 s` | `set_classroom` (`bibi`, `lala`, `mama`) | `learning_badge_3d("A")` s.d. `"E"`, `point_at`, `jump`, `star_burst` |
| `seg_03_berhitung_1_10` | **Ayo Berhitung 1 Sampai 10 di Taman**: menghitung bunga, pohon & lompatan | `116 BPM`, `82 bar` | `~170 s` | `set_playground` (`bibi`, `toto`, `kwek`, `boni`) | `learning_badge_3d("1")` s.d. `"10"`, `kwek.hop`, `jump`, `floating_notes` |
| `seg_04_warna_pelangi` | **Berburu Warna Pelangi di Ruang Bermain**: Merah, Kuning, Biru, Hijau & Oranye | `114 BPM`, `80 bar` | `~169 s` | `set_playroom` (`bibi`, `lala`, `mama`) | `point_at` ke balok/kereta warna, `head_tilt`, `expr("wonder")` |
| `seg_05_mengenal_bentuk` | **Kotak, Lingkaran, dan Bintang Bersinar**: mencari bentuk geometri di sekitar kelas | `114 BPM`, `80 bar` | `~169 s` | `set_classroom` (`bibi`, `toto`, `mama`) | `learning_badge_3d("O")`, `star_burst`, `clap`, `bounce_beat` |
| `seg_06_suara_hewan` | **Suara dan Gerak Hewan Sahabat Kita**: bebek *kwek*, anjing *guk*, lompat kelinci | `118 BPM`, `84 bar` | `~171 s` | `set_playground` (`bibi`, `lala`, `kwek`, `boni`) | `kwek.flap`, `kwek.waddle`, `boni.wag`, `boni.hop`, `sfx: quack, woof` |

**Contoh Hook Chorus Hari 2:**
- Bahasa Indonesia: *"Satu dua tiga, ayo ikut hitung! Empat lima enam, lompat tinggi-tinggi!"*
- English: *"One, two, three, four, five! Count and jump with me! Six, seven, eight, nine, ten, let us count again!"*

---

### Hari 3 (`episodes/day_03_manners_safety`): Sopan Santun, Emosi Positif & Keselamatan Anak (~17m 30s)
**Judul Episode:** `Anak Pintar Sopan Santun dan Bermain Aman`

| Bab (`id`) | Topik & Nilai Karakter/Keselamatan | BPM & Bar | Durasi Target | Set 3D & Tokoh | Aksi & Efek `studio.py` Wajib |
|---|---|---|---|---|---|
| `seg_01_tiga_kata_ajaib` | **Tolong, Terima Kasih, dan Maaf**: membiasakan 3 kata ajaib di rumah | `114 BPM`, `80 bar` | `~169 s` | `set_playroom` (`bibi`, `lala`, `mama`) | `head_tilt`, `nod`, `clap`, `star_burst`, `learning_badge_3d("MAAF")` |
| `seg_02_berbagi_mainan` | **Indahnya Berbagi dan Bergantian Mainan**: antre dan bermain balok bersama teman | `116 BPM`, `82 bar` | `~170 s` | `set_classroom` (`bibi`, `toto`, `lala`, `mama`) | `walk`, `point_at`, `dance("happy_sway")`, `floating_notes` |
| `seg_03_aman_di_jalan` | **Lampu Merah Berhenti, Hijau Jalan Aman**: pegang tangan orang tua & tengok kanan-kiri | `114 BPM`, `80 bar` | `~169 s` | `set_school_bus` (`bibi`, `papa`, `lala`) | `animate_bus`, `learning_badge_3d("STOP")`, `head_tilt` (tengok kanan-kiri) |
| `seg_04_aman_di_taman` | **Bermain Aman di Ayunan dan Perosotan**: bergantian naik perosotan tanpa mendorong | `116 BPM`, `82 bar` | `~170 s` | `set_playground` (`bibi`, `toto`, `lala`, `mama`) | `walk`, `nod`, `jump`, `star_burst` |
| `seg_05_mengenal_emosi` | **Senang, Sedih, dan Napas Tenang Bersama**: mencium bunga, meniup lilin saat kesal | `108 BPM`, `76 bar` | `~170 s` | `set_playroom` (`bibi`, `mama`, `boni`) | `expr("curious")`, `expr("happy")`, `boni.wag`, `floating_notes` |
| `seg_06_beres_mainan` | **Ayo Beres-Beres Mainan Sebelum Sore**: kerja sama merapikan balok & kereta mainan | `118 BPM`, `84 bar` | `~171 s` | `set_playroom` (`bibi`, `lala`, `toto`, `mama`, `papa`) | `walk`, `clap`, `dance("jump_joy")`, `star_burst` |

**Contoh Hook Chorus Hari 3:**
- Bahasa Indonesia: *"Bilang tolong saat minta, terima kasih saat diberi! Kalau salah bilang maaf, semua jadi senang lagi!"*
- English: *"Say please when you ask, thank you when you share! Sorry when you bump, showing that you care!"*

---

## 3. SOP Step-by-Step Eksekusi untuk Muse AI (Tahap 1 s.d. Tahap 8)

Setiap kali Anda diminta membuat 1 episode harian (`day_01`, `day_02`, `day_03`, atau hari berikutnya), jalankan **8 tahap ini secara berurutan tanpa melompati tahap Stills Gate**:

### Tahap 1: Siapkan Lingkungan & Cast Keluarga Tetap
1. Pastikan `kit/env.json` sudah ada; jika belum, jalankan:
   ```bash
   python kit/setup.py
   ```
2. Baca `episodes/day_XX_.../episode.json` untuk melihat daftar 6 bab (`seg_01` s.d. `seg_06`), BPM, jumlah bar, `style`, dan set 3D-nya.
3. Salin `episodes/shared_cast.json` ke setiap subfolder bab sebagai `cast.json`, lalu validasi dengan `kit/cast.py`:
   ```bash
   cp episodes/shared_cast.json episodes/day_01_healthy_habits/seg_01_senam_pagi/cast.json
   python kit/cast.py episodes/day_01_healthy_habits/seg_01_senam_pagi
   ```
   Periksa `cast/lineup.jpg` dan pastikan tidak ada `WARNING` kontras warna.

### Tahap 2: Rancang Struktur 80 Bar per Bab (`~2m 45s`)
Setiap bab (`76-84 bar`) dibagi ke dalam pola musikal berikut agar tidak monoton:
- **Bars 1 - 4 (`Intro Hook`, ~8s):** Tokoh utama & hewan sudah melambai/melompat di frame 1, musik masuk ceria + SFX `sparkle` / `quack`.
- **Bars 5 - 20 (`Verse 1`, ~33s):** Mengenalkan konsep/rutinitas dengan 6-8 baris lirik pendek (masing-masing 2 bar).
- **Bars 21 - 36 (`Chorus 1`, ~33s):** Lagu *catchy* yang diulang 2x + gerakan menari/tepuk tangan serempak + `floating_notes`.
- **Bars 37 - 44 (`Interactive Quiz / Call-and-Response`, ~16s):** Pertanyaan interaktif untuk anak + **2 bar *wait time* sunyi vokal** + `learning_badge_3d` + `point_at` + `star_burst` saat jawaban benar!
- **Bars 45 - 60 (`Verse 2`, ~33s):** Variasi adegan kedua (pindah sudut atau lokasi set 3D berbeda).
- **Bars 61 - 76 (`Chorus 2`, ~33s):** Puncak kegembiraan keluarga + hewan peliharaan bersama.
- **Bars 77 - 82 (`Payoff & Outro Bab`, ~12s):** Pujian positif (*"Hebat sekali!"*), lompatan bersama, `star_burst`, dan lambaian penutup.

### Tahap 3: Buat `song.json` dan Bangun Musik + Beat Grid (`kit/music.py`)
Di dalam folder bab (mis. `episodes/day_01_healthy_habits/seg_01_senam_pagi/song.json`), tulis `song.json` dengan `bars` antara `76` sampai `84`, `aspect: "16:9"`, array `sections` (`intro`, `verse1`, `chorus1`, `quiz`, `verse2`, `chorus2`, `outro`), dan `8-16` SFX mainan (`sparkle`, `boing`, `bubble_pop`, `quack`, `woof`, `giggle_pop`, `horn_beep`, `cheer_chime`).
Jalankan:
```bash
python kit/music.py episodes/day_01_healthy_habits/seg_01_senam_pagi
```
Verifikasi bahwa durasi `beats.json` berada di kisaran `160 - 180 s`.

### Tahap 4: Buat `script.json` dan Bangun Vokal + Word Timing (`kit/voice.py`)
Tulis `script.json` dengan `24-32` baris lirik pendek (`5-10 kata` per 2 bar, terikat ke `"bar"` dan `"bars": 2`), meninggalkan bar jeda interaksi tanpa lirik pada bagian `quiz` (misal Bar 39-40 dan Bar 43-44).
- **Jika Bahasa Inggris (`"lang": "en"`):** jalankan langsung `python kit/voice.py <folder_bab>` (memakai Kokoro-82M lokal).
- **Jika Bahasa Indonesia (`"lang": "id"`):** gunakan file rekaman suara pengguna `custom_vo.wav` di dalam folder bab, lalu jalankan `python kit/voice.py <folder_bab>` agar multilingual Whisper menyelaraskan waktu kata untuk karaoke bola-pantul. (Jangan pernah memakai ElevenLabs/Cartesia!).

### Tahap 5: Tulis Koreografi 3D `scene.py` (`40-48 Shot` per Bab)
Di dalam `<folder_bab>/scene.py` (`from studio import *`):
1. Bangun 1-2 set 3D dari `studio.py` (`set_playground`, `set_bathroom`, `set_kitchen`, `set_playroom`, `set_classroom`, `set_school_bus`).
2. Spawn cast dari `cast/meta.json` (`char(...)`, `animal(...)`).
3. Terapkan koreografi per bar: sinkronkan `sing(line_idx)`, `bounce_beat`, `dance`, `wash_hands`, `brush_teeth`, `eat_bite`, `walk`, `jump`, `point_at`, `head_tilt`, `nod`, `learning_badge_3d`, `bubble_stream`, `floating_notes`, dan `star_burst`.
4. **Aturan Kamera Wajib:** buat `40-48` panggilan `shot(...)` berdurasi **1 atau 2 bar (`1.8 s - 4.2 s`)**. Tidak boleh ada shot lebih lama dari `4.5 s`, tidak boleh ada kamera diam tanpa `yaw_to`/`dist_to`/`sway`, dan gunakan `lens=38` s.d. `44`.

### Tahap 6: Wajib Stills Gate di VM Muse (Sebelum Full Render!)
Jalankan pemeriksaan *stills* di setiap bab sebelum menyalakan render penuh:
```bash
blender -b --factory-startup --python kit/render.py -- episodes/day_01_healthy_habits/seg_01_senam_pagi --stills auto
```
Periksa setiap gambar `stills/shot*.jpg` dan output terminal `[framing]`:
- Pastikan **0 peringatan `WARN_HEAD_CROPPED_TOP`** (semua `hy` di atas `0.05` dan kaki di atas zona karaoke bawah).
- Pastikan tidak ada karakter melayang atau menembus furnitur. Jika ada yang janggal, perbaiki `scene.py` lalu ulangi `--stills auto` sampai 100% bersih.

### Tahap 7: Render Paralel di GitHub Actions & Mastering per Bab
Setelah seluruh 6 bab lulus Stills Gate:
1. Commit/push folder `episodes/day_XX_.../` ke GitHub.
2. Jalankan workflow **`.github/workflows/render-daily-episode.yml`** dengan `smoke_test=true` terlebih dahulu untuk memverifikasi frame 1-10 lolos di runner Ubuntu + Mesa GL.
3. Setelah *smoke test* hijau, jalankan workflow yang sama dengan `smoke_test=false` (24 job paralel merender seluruh 6 bab x 4 chunk).
   *(Jika merender lokal dengan PC ber-GPU, jalankan `render.py`, `finish.py`, dan `check.py` untuk masing-masing bab `seg_01` s.d. `seg_06`.)*

### Tahap 8: Penggabungan Episode 15-20 Menit & QA Akhir
Workflow GitHub Actions sudah menjalankan langkah ini otomatis, atau jalankan manual bila merender lokal:
```bash
python kit/concat.py episodes/day_01_healthy_habits
python kit/check.py episodes/day_01_healthy_habits episode_final.mp4 check --episode
python kit/rater/rate_prep.py episodes/day_01_healthy_habits episode_final.mp4
```
Pastikan:
- Durasi `episode_final.mp4` berada di rentang `15-20 menit` (`900 - 1200 s`), `1920x1080`, `30 fps`, `-14 LUFS`, `min_luma >= 45`, `0` frame beku, `0` em-dash.
- Skor menggunakan `kit/rater/RATER_PROMPT.md` mencapai **GOOD (`>= 60/80` dan setiap baris `>= 7`)**.
- Gunakan `episodes/day_XX_.../youtube_metadata.md` untuk mengunggah ke YouTube (set **Made for Kids**).

---

## 4. Prompt Siap Pakai untuk Dikirim ke Muse AI

Salin dan kirim prompt di bawah ini ke `muse.ai` satu hari sekali setelah `MelonKids-3D` dibuka:

**Prompt Hari 1:**
```text
Pelajari SKILL.md dan MUSE_DAILY_15MIN_GUIDE.md di repo MelonKids-3D ini.
Hari ini kita produksi Episode Hari 1 (episodes/day_01_healthy_habits/episode.json) berdurasi 15-20 menit tentang Kesehatan dan Kebersihan Anak.
Ikuti SOP Tahap 1 sampai Tahap 6 di MUSE_DAILY_15MIN_GUIDE.md untuk seluruh 6 bab (seg_01_senam_pagi sampai seg_06_tidur_nyenyak):
gunakan episodes/shared_cast.json, buat song.json (76-84 bar), script.json (dengan jeda interaktif 2 bar), dan scene.py (40-48 shot beat-locked).
Jalankan kit/cast.py, kit/music.py, kit/voice.py, dan wajib jalankan render.py --stills auto untuk tiap bab lalu laporkan hasil [framing] sebelum full render di GitHub Actions.
```

**Prompt Hari 2:**
```text
Ikuti SKILL.md dan MUSE_DAILY_15MIN_GUIDE.md untuk memproduksi Episode Hari 2 (episodes/day_02_early_learning/episode.json) berdurasi 15-20 menit tentang Pelajaran Prasekolah (Bus Sekolah, Huruf ABCDE, Angka 1-10, Warna Pelangi, Bentuk, dan Suara Hewan).
Pastikan memakai learning_badge_3d(), jeda interaktif 2 bar agar balita ikut menebak, serta wajib lulus Stills Gate (--stills auto) untuk ke-6 bab sebelum full render.
```

**Prompt Hari 3:**
```text
Ikuti SKILL.md dan MUSE_DAILY_15MIN_GUIDE.md untuk memproduksi Episode Hari 3 (episodes/day_03_manners_safety/episode.json) berdurasi 15-20 menit tentang Sopan Santun, Berbagi, Keselamatan Jalan & Taman, Mengenal Emosi, dan Beres-Beres.
Pastikan memakai head_tilt(), nod(), animate_bus(), serta wajib lulus Stills Gate (--stills auto) untuk ke-6 bab sebelum full render dan penggabungan kit/concat.py.
```
