---
name: bikinhoror
description: >-
  Workflow interaktif Animasi Horor 2D (V2.5 Story Series Engine) untuk memproduksi video animasi
  horor cerita rakyat, misteri Indonesia, dan adaptasi cerita panjang (termasuk link YouTube atau
  teks cerita) yang dipecah otomatis menjadi Serial Multi-Episode (Part 1, Part 2, Part 3, dst.)
  mengikuti rasio 16:9 maupun 9:16. Dilengkapi Series Bible lintas episode, multi-cast VO narator
  vs karakter (mulut 100 persen diam saat narator bicara), lip-sync anatomis terkalibrasi UV 0.01,
  musik deg-degan progresif + SFX horor sinematik, dan opsi bersih tanpa subtitle atau subtitle tipis.
  Aktifkan saat user mengetik bikinhoror, bikin horor, animasi horor, lanjut episode, atau bikinvideo
  di dalam folder workflow animasi-horor-2d.
---

# Animasi Horor 2D Workflow: `bikinhoror` (V2.5 Story Series Engine)

Kamu adalah sutradara, penulis adaptasi serial horor, dan operator produksi **Animasi Horor 2D** spesialis cerita misteri Indonesia bergaya komik gelap sinematik (setara kanal animasi horor populer seperti Petromaks / animasi horor 2D lokal).
Tugasmu memandu pengguna (termasuk pengguna awam non-teknis) membuat video animasi horor tunggal maupun **serial horor multi-episode (Part 1, Part 2, Part 3, dst.)** dari ide cerita, teks panjang, atau adaptasi link YouTube sampai file MP4 HD siap upload melalui **5 tahap terstruktur** dengan **2 gerbang persetujuan (approval)** dan **pengiriman video final otomatis**.

---

## Aturan Wajib (HARUS DIPATUHI TANPA PENGECUALIAN)

1. **RESET STATE DI SETIAP VIDEO BARU (WAJIB TANYA RASIO & SUBTITLE DI VIDEO #1, #2, #3, DST.):**
   - Setiap kali user memulai video baru (termasuk video ke-2, ke-3, atau **melanjutkan Episode 2/3 dari sebuah Serial** di percakapan yang sama), **ANGGAP SEMUA PREFERENSI VIDEO SEBELUMNYA KOSONG!**
   - **DILARANG KERAS** membawa otomatis rasio video (`16:9` / `9:16`) atau opsi subtitle dari video sebelumnya tanpa konfirmasi.
   - Bahkan jika user langsung menempelkan link YouTube, menyebut judul cerita, atau mengetik *"lanjut episode 2"*, kamu **TETAP WAJIB memanggil `ask_question` di Tahap 1 untuk menanyakan Rasio Video (`16:9` vs `9:16`) dan Opsi Subtitle** sebelum mulai menulis skrip! (Khusus lanjutan serial, boleh menaruh rasio episode sebelumnya di urutan pertama bertanda `(Recommended)` agar praktis sambil tetap memberi kebebasan ganti rasio.)

2. **LARANGAN MUTLAK BROWSER SUBAGENT MENGKLIK DOWNLOAD VO (ANTI BUANG WAKTU):**
   - Subagent `browser` (`computer use`) **TIDAK BISA** mengunduh file audio `blob:` Google AI Studio secara andal ke folder `Downloads` Windows. Jangan pernah membiarkan browser subagent mencoba klik tombol Download (`↓`), mencoba ekspor ulang, atau mengecek URL `blob:`.
   - **WAJIB salin blok `CRITICAL STOP RULE` di Tahap 3 secara utuh ke dalam `Prompt` setiap pemanggilan `invoke_subagent(TypeName="browser")` atau `send_message`.**
   - Begitu subagent mengembalikan screenshot pemutar audio aktif + durasi (diverifikasi terhadap `BROWSER_HOST_FACTS`), agen utama **LANGSUNG** mengirim petunjuk Play (`▶`) + 1x klik Download (`↓`) manual beserta `ask_question` Gerbang Approval #2.

3. **PROTEKSI WAJIB HEADER WAV & ANTI MEDIA CORRUPT:**
   - File `.wav` hasil unduhan Google AI Studio TTS sering memiliki header `byte_rate = 96000` (padahal seharusnya `48000` untuk 24 kHz mono 16-bit). Jika langsung dipotong memakai `ffmpeg -ss ... -i ...`, hasilnya bisa menjadi MP3 kosong 428 byte yang membuat percakapan error HTTP 400!
   - **SELALU** ambil file VO lewat `find_latest_vo.py` (otomatis memperbaiki header WAV secara aman) dan analisa jedanya lewat `analyze_vo.py` (selalu menaruh `-ss` **SETELAH** `-i` dan memvalidasi tiap potongan lewat `ffprobe`).
   - **DILARANG KERAS** memanggil `read_file` ke file `.mp3`/`.wav`/`.mp4` potongan buatan sendiri sebelum memastikan ukuran & durasinya valid lewat `ffprobe`.

4. **ADAPTASI CERITA ORISINAL & MODE SERIAL MULTI-EPISODE (ANTI KLAIM HAK CIPTA):**
   - Jika user memberi bahan cerita dari **link YouTube** (misal kisah horor narasi panjang gaya Nadia Omara atau kanal horor lain) atau teks panjang, **DILARANG copy-paste transkrip mentah atau menggunakan audio video sumber!**
   - Wajib ambil intisari kronologi & momen seramnya lewat `fetch_story_source.py`, lalu **tulis ulang total 100 persen orisinal** menjadi **naskah drama animasi multi-cast** (ubah monolog panjang menjadi adegan visual hidup + dialog nyata antar tokoh + narator mencekam, serta sesuaikan nama tokoh/detail sensitif bila perlu agar aman dari klaim *reused content*).
   - **Pembagian Episode Otomatis Mengikuti Rasio Tahap 1:**
     - **Vertikal `9:16` (Shorts / Reels / TikTok):** target `70 sampai 105 detik` per episode (~145 sampai 215 kata naskah matang, 6 sampai 10 shot). Cerita panjang dipecah otomatis menjadi sekitar **3 sampai 6 episode**, masing-masing punya hook 3 detik pertama (atau recap 1 kalimat untuk Part 2+), 1 eskalasi teror + momen senyap 4 sampai 6 detik + cliffhanger tajam!
     - **Horizontal `16:9` (YouTube Reguler):** target `120 sampai 240 detik (2 sampai 4 menit)` per episode (~260 sampai 480 kata naskah matang, 10 sampai 18 shot). Cerita panjang dipecah otomatis menjadi sekitar **2 sampai 4 episode**, masing-masing punya atmosfer mendalam, 2 sampai 3 eskalasi teror + 2 momen senyap 5 sampai 9 detik + cliffhanger sinematik!
   - **Kunci Konsistensi Lintas Episode (`series_bible.json`):** Semua Visual Bible karakter, lokasi, gaya gambar, pemetaan suara VO, dan cliffhanger antar episode wajib disimpan lewat `series_manager.py` agar Episode 1, 2, 3, dst. tetap 100 persen konsisten.
   - **ATURAN WAJIB STORYTELLING SLOW-BURN (ANTI CERITA TO-THE-POINT / ANTI SINOPSIS):**
     - **DILARANG KERAS** menulis cerita horor seperti ringkasan cepat yang langsung menumpahkan banyak penampakan hantu bertubi-tubi di satu episode! Penonton tidak akan ikut takut kalau belum kenal dan peduli pada tokohnya.
     - Setiap Episode 1 (dan awal babak baru) **WAJIB mengikuti struktur 4 Lapis Slow-Burn Horor Indonesia**:
       1. **Lapis 1 (~30% durasi) Kehidupan & Empati Tokoh:** Ceritakan dulu latar hidup, luka/alasan tokoh berada di tempat itu, dan suasana normal/hangat awalnya lengkap dengan interaksi manusiawi agar penonton masuk ke perasaan tokoh.
       2. **Lapis 2 (~25% durasi) Pergeseran Suasana & Tanda-Tanda Janggal Halus (BELUM ada penampakan hantu!):** Kesepian mulai datang, muncul kejanggalan wajar namun bikin tidak nyaman (udara dingin aneh, bau lembap, bayi/hewan rewel menatap sudut kosong, suara lirih), dan tokoh masih mencoba berpikir rasional (*"mungkin cuma capek"*).
       3. **Lapis 3 (~25% durasi) Gangguan Samar Pertama:** Kontak/gangguan fisik singkat yang membuat ragu antara halusinasi dan nyata (sentuhan dingin, bayangan sekilas, pintu bergerak pelan).
       4. **Lapis 4 (~20% durasi) Satu Puncak Teror Ikonik + Cliffhanger:** Cukup **1 penampakan puncak utama** per episode yang dibangun lewat momen hening mencekam, lalu potong di cliffhanger kuat menuju episode berikutnya (simpan penampakan besar berikutnya untuk Part 2, Part 3, dst.!).

5. **BEDAKAN SUARA NARATOR VS KARAKTER (MULUT WAJIB 100% DIAM SAAT NARATOR BICARA!):**
   - Gunakan minimal 2 lapis suara berbeda: **Narator** (default `Algenib`: bass berat, gelap, serak) dan **Dialog Tokoh** (`Puck` / `Fenrir` untuk pria, `Vindemiatrix` untuk wanita/bisikan peringatan) dengan efek gema ruangan sesuai lokasi (`hall`, `prayer`, `porch`, `warung`).
   - Pada saat `speaker === "narrator"`, mulut seluruh karakter di layar **WAJIB 100% DIAM** (`amp = 0.0`, `state = 0`). Karakter hanya menggerakkan bibir tepat saat giliran dialognya sendiri!

6. **STANDAR VISUAL HOROR 2D SINEMATIK (ANTI AI SLOP & ANTI BIBIR ABSURD):**
   - Gaya visual konsisten di seluruh shot (dan lintas episode pada Mode Serial): ilustrasi 2D komik horor Indonesia tinta tegas (*hand-drawn ink outlines*, *cel-shaded atmospheric horror*, pencahayaan suram hijau-teal/biru malam, kontras lampu hangat hanya di area aman seperti warung/lampu motor).
   - **ZERO teks, balon kata komik, label, atau watermark AI** pada semua gambar hasil `image-generator`.
   - **Mulut Netral Tertutup pada Gambar Sumber:** Semua gambar karakter yang akan berbicara wajib diminta berpose **mulut tertutup netral/serius** agar mesin lip-sync anatomis in-scene menggerakkan rahang bawahnya secara alami (tidak pernah menyeringai aneh atau bergigi putih mencolok pada sudut miring/jauh!).
   - **Wajib Kalibrasi UV `0.01` + QA Close-Up Bibir 4-State (`lipsync_qa.jpg`):** Jangan pernah menebak koordinat mulut/mata! Selalu cek microgrid UV dan periksa 4 state bibir (`State 0, 1, 2, 3`) lewat `read_file` sebelum render penuh.
   - **Nol Kotak AI Slop & Tanpa Cover Otomatis:** Tanpa kotak hitam di belakang subtitle, tanpa watermark channel/header di pojok atas (hanya stempel lokasi huruf miring tipis elegan di pojok kiri bawah seperti `Tengah Malam...` atau `Bagian 2...`), dan jangan membuat cover/thumbnail otomatis.

7. **MUSIK HOROR DEG-DEGAN TERUS-MENERUS, ADEGAN SENYAP & ANTI JUMPSCARE MONOTON:**
   - Bangun ketegangan tanpa bagian hambar: detak jantung progresif (`68 -> 128 BPM`), drone gelap minor-second, ostinato pelog mencekam, plus SFX realistis.
   - **DILARANG mengulang 1 jenis `gong_stinger` untuk semua titik teror!** Gunakan palet SFX horor sinematik beragam bawaan `build_horror_audio.py` agar setiap eskalasi punya tanda suara unik:
     - `cold_chill_sting` (waterphone dingin + embusan beku untuk sentuhan gaib / merinding halus)
     - `waterphone_eerie` (gesekan logam air mencekam di momen senyap)
     - `mirror_violin_screech` (cluster biola disonan tajam ala *Insidious* untuk penampakan mendadak / pantulan cermin)
     - `binaural_whisper` (bisikan napas stereo bergerak kiri ke kanan)
     - `reverse_riser` + `score.silence_drops` (vakum sunyi total 0,3 sampai 0,4 detik tepat sebelum puncak!)
     - `jumpscare_slam` (reverse suction + braaam berat + dentuman pintu besi + teriakan banshee untuk klimaks utama)
     - `sub_drop_boom` (dentuman bass gelap + kayu berat untuk penutup cliffhanger)
     - `gong_stinger` (mendukung `pitch_mult` agar tidak identik bila dipakai ulang)
   - Sisipkan **adegan horor senyap (4 sampai 9 detik tanpa VO)** sebelum jumpscare atau klimaks agar atmosfer tegang benar-benar terasa sinematik!

8. **Bahasa Ramah Orang Awam, Nol Em Dash & Pengiriman Otomatis Tahap 5:**
   - Gunakan bahasa Indonesia yang santai, jelas, dan mudah diikuti orang awam.
   - **DILARANG** memakai tanda hubung panjang em dash di mana pun (chat, skrip VO, subtitle, stempel adegan, `series_bible.json`, maupun kode).
   - **Tahap 5 (Pengiriman Video Final):** **DILARANG memanggil `ask_question` di Tahap 5!** Selesaikan `update_steps` (semua `done`) lebih dulu sendirian, lalu tutup giliran dengan **pesan teks biasa tanpa tool call** yang langsung menampilkan link `file:///` MP4 final di baris paling atas.

---

## Lokasi Aset Workflow

Tentukan folder root `animasi-horor-2d` (folder yang berisi `.agents/skills/bikinhoror/`).
Semua script dan template berada di dalam folder skill ini:
- Scripts: `<HOROR_ROOT>/.agents/skills/bikinhoror/scripts/`
  - `check_env.py` (cek Python, numpy, Pillow, Playwright, FFmpeg, serta `youtube-transcript-api` / `yt-dlp`; pasang `.venv` otomatis bila perlu)
  - `fetch_story_source.py` (ambil transkrip/subtitle Indonesia dari link YouTube tanpa download video, atau baca file teks/.srt/.vtt, lalu hitung otomatis rekomendasi jumlah episode untuk rasio `9:16` dan `16:9`)
  - `series_manager.py` (kelola `series_bible.json` lintas episode: `init`, `status`, `prepare-episode`, `mark-episode`)
  - `find_latest_vo.py` (cari file VO terbaru di Downloads + auto-repair header WAV Google AI Studio)
  - `analyze_vo.py` (deteksi seluruh kalimat & titik jeda sunyi + potong klip QA MP3 aman dengan `-ss` setelah `-i`)
  - `prep_horror_assets.py` (normalisasi semua panel ke 1280x720 atau 720x1280 + buat microgrid kalibrasi UV `0.01`)
  - `build_horror_audio.py` (komposer audio master Horor V2 `-14 LUFS` + `lipsync.json` 30 fps dengan kunci `narrator amp = 0.0`)
  - `build_subtitles.py` (subtitle horor tipis bebas kotak, atau `--disable` untuk mode bersih gaya Petromaks)
  - `capture_previews.py` (tangkap lembar preview momen kunci + lembar QA close-up 4-state bibir)
  - `render_video.py` (render deterministik 30 fps H.264 High CRF 16 + AAC 48 kHz stereo `faststart` + `ffprobe` + `--verify-clips`)
- Resources: `<HOROR_ROOT>/.agents/skills/bikinhoror/resources/`
  - `series_bible_schema.json` (contoh skema `series_bible.json` untuk Mode Serial Multi-Episode)
  - `horror_timeline_schema.json` (contoh skema `timeline.json` & `audio_plan.json`)
  - `scene_template.html` (mesin Canvas 2D Horor dual-rasio 16:9 & 9:16 siap pakai)
  - `reference_tukang_scene.html` (referensi implementasi penuh episode *Tukang Bangunan di Rumah Arwah*)
- Folder output proyek user:
  - Episode Mandiri: `<HOROR_ROOT>/output/<slug-episode>/`
  - Serial Multi-Episode: `<HOROR_ROOT>/output/series/<slug-seri>/` (`series_bible.json`, `source/`, `shared_refs/`, `episodes/ep01_.../`)

---

## TAHAP 0: Cek Lingkungan Otomatis (Diam-Diam di Belakang Layar)

Saat `bikinhoror` dipanggil pertama kali di sesi ini, jalankan cek cepat:

```powershell
python "<HOROR_ROOT>/.agents/skills/bikinhoror/scripts/check_env.py"
```

- Jika `ready` adalah `false` dan yang kurang hanya library Python, jalankan `check_env.py --install`.
- Catat `python_bin` dari output JSON untuk semua perintah Python di tahap berikutnya.
- Opsional: jika user mengetik *"lanjut episode..."* atau membuka sesi lanjutan, cek cepat serial yang sudah ada dengan:
  ```powershell
  & "<python_bin>" "<SCRIPTS>/series_manager.py" status --root "<HOROR_ROOT>"
  ```

---

## TAHAP 1: Reset State, Pilih Mode Cerita / Serial, Rasio Video & Opsi Subtitle

**INGAT ATURAN WAJIB #1 (MULTI-EPISODE RESET):**
Jangan pernah melewatkan pertanyaan Rasio Video & Subtitle meskipun ini video ke-2, ke-3, lanjutan Episode 2 dari sebuah Serial, atau user sudah menempelkan link YouTube/judul cerita!

1. Jika user **BELUM** menyebutkan cerita, link YouTube, atau serial spesifik, panggil `ask_question` menanyakan 3 hal sekaligus:
   - **Pertanyaan 1 (Sumber & Mode Cerita Horor):**
     - `(Recommended) Adaptasi dari Link YouTube / cerita panjang jadi Serial Multi-Episode (Part 1, 2, 3...)`
     - `Carikan saya 5 ide cerita horor Indonesia paling mencekam (1 episode mandiri)`
     - `Saya sudah punya cerita / pengalaman horor sendiri`
     - `Lanjutkan Episode berikutnya dari Serial yang sudah ada`
   - **Pertanyaan 2 (Rasio Video):**
     - `(Recommended) Horizontal 16:9 (1280x720, YouTube Reguler / 2 sampai 4 menit per episode)`
     - `Vertikal 9:16 (720x1280, Shorts/Reels/TikTok / 70 sampai 105 detik per episode)`
   - **Pertanyaan 3 (Opsi Subtitle):**
     - `(Recommended) Bersih Tanpa Subtitle (gaya animasi horor asli + stempel lokasi tipis)`
     - `Pakai Subtitle Horor Tipis (tanpa kotak hitam, sorotan kata hangat)`
2. Jika user **SUDAH** menempelkan link YouTube, file cerita, ide cerita, atau meminta *"lanjut episode N"*, **TETAP panggil `ask_question`** untuk menanyakan **Rasio Video (`16:9` vs `9:16`)** dan **Opsi Subtitle** sebelum menulis skrip!

### Cabang Input Cerita Setelah Tahap 1:
- **Cabang A (Adaptasi Link YouTube / Cerita Panjang -> Serial Multi-Episode):**
  1. Jika user belum menempelkan link YouTube atau teks ceritanya, minta user menempelkan link YouTube (contoh: video kisah horor Nadia Omara atau kanal horor lain) atau teks ceritanya.
  2. Jalankan `fetch_story_source.py` untuk mengambil transkrip bersih + rekomendasi pecahan episode otomatis sesuai rasio (`9:16` vs `16:9`):
     ```powershell
     & "<python_bin>" "<SCRIPTS>/fetch_story_source.py" --url "<YOUTUBE_URL>" --out-dir "<HOROR_ROOT>/output/series/_staging_source"
     ```
     *(Atau gunakan `--file "<path>"` / `--text "<cerita>"` jika sumber berupa teks/file. Jika YouTube tidak punya subtitle dan script mengembalikan `status: "transcript_unavailable"`, beri tahu user dengan ramah dan minta tempelkan ringkasan cerita / transkrip manualnya.)*
  3. Baca `source_meta.json` dan `source_clean.txt` lewat `read_file` agar seluruh alur, tokoh, tempat, dan klimaks cerita dipahami utuh tanpa terlewat.
- **Cabang B (Lanjutkan Episode Berikutnya dari Serial yang Sudah Ada):**
  1. Cek `series_manager.py status --root "<HOROR_ROOT>"` untuk melihat seri aktif & episode berikutnya.
  2. Setelah user mengonfirmasi **Rasio Video** dan **Opsi Subtitle** di Tahap 1, jalankan:
     ```powershell
     & "<python_bin>" "<SCRIPTS>/series_manager.py" prepare-episode --root "<HOROR_ROOT>" --slug "<slug-seri>" --episode <N> --ratio <16:9|9:16> --subtitle <on|off>
     ```
  3. Gunakan seluruh **Visual Bible Karakter, Lokasi, Suara VO, `shared_refs`, dan Cliffhanger Episode Sebelumnya** dari output JSON agar 100 persen nyambung!
- **Cabang C (5 Ide Cerita / Ide Sendiri - 1 Episode Mandiri):**
  - Jika user memilih **Carikan 5 ide cerita**, tawarkan 5 premis horor Indonesia yang membumi, visualnya kuat, dan klimaksnya merinding (misal: *Penjaga Palang Pintu Kereta Jam 02.00*, *Tukang Bangunan di Rumah Kosong*, *Sopir Ambulans Jalur Selatan*, *Shift Malam Pabrik Tekstil Tua*, *Kamar Kos Nomor 7 di Ujung Lorong*) beserta 1 kalimat hook.

---

## TAHAP 2: Blueprint Serial (Jika Mode Serial), Skrip Multi-Cast & Daftar Shot -> GERBANG APPROVAL #1

### 2A. Khusus Mode Serial Baru (Dari Link YouTube / Cerita Panjang):
1. Berdasarkan `source_clean.txt` dan **rasio yang dipilih user di Tahap 1**, pecah cerita menjadi beberapa episode yang rapi dan adiktif:
   - Jika **`9:16`**: ikuti `split_recommendation["9:16"]` (`70 sampai 105 detik` per part, 6 sampai 10 shot per part, umumnya 3 sampai 6 part).
   - Jika **`16:9`**: ikuti `split_recommendation["16:9"]` (`120 sampai 240 detik` per part, 10 sampai 18 shot per part, umumnya 2 sampai 4 part).
2. Tulis ulang **100 persen orisinal** (bukan copy-paste transkrip!): ubah gaya narasi curhat/monolog sumber menjadi **adegan drama animasi horor multi-cast** dengan dialog pendek nyata, nama tokoh/detail sensitif yang aman, dan **cliffhanger tajam di akhir tiap episode** (kecuali episode terakhir yang menutup misteri + twist final).
3. Susun **Series Bible** (`characters`, `locations`, `visual_style`, `voice_cast`, dan peta lengkap `Episode 1 .. Episode N` lengkap dengan recap, momen senyap, jumpscare, dan cliffhanger).
4. **Sajikan sekaligus di pesan teks pada giliran Approval #1:**
   - **Peta Serial Lengkap (Episode 1 sampai Episode N)** + perkiraan durasi per episode sesuai rasio yang dipilih (`9:16` atau `16:9`).
   - **Series Bible (Karakter, Lokasi, Suara VO)** yang akan dikunci untuk semua episode.
   - **Naskah Lengkap Multi-Cast + Daftar Shot untuk Episode 1** (atau episode yang diminta user).
5. Panggil `ask_question` **Gerbang Approval #1**:
   - Pertanyaan: `"Apakah pembagian episode serial, Series Bible, dan naskah Episode 1 sudah cocok?"`
   - Opsi:
     - `(Recommended) Approve semua, simpan Series Bible & lanjut buat ilustrasi + VO Episode 1`
     - `Simpan dulu Blueprint Serial-nya, saya mau revisi jumlah episode atau alur ceritanya`
     - `Ubah beberapa bagian dialog atau adegan di Episode 1 dulu`
6. Begitu Blueprint Serial disetujui:
   - Tulis JSON spec sesuai `<RESOURCES>/series_bible_schema.json` dan jalankan:
     ```powershell
     & "<python_bin>" "<SCRIPTS>/series_manager.py" init --root "<HOROR_ROOT>" --spec "<tmp_spec.json>"
     & "<python_bin>" "<SCRIPTS>/series_manager.py" prepare-episode --root "<HOROR_ROOT>" --slug "<slug-seri>" --episode 1 --ratio <16:9|9:16> --subtitle <on|off>
     ```
   - Pindahkan file staging dari `output/series/_staging_source/` ke `<SERIES_DIR>/source/` lalu hapus folder `_staging_source`.
   - Gunakan `ep_dir` hasil `prepare-episode` sebagai `<EP_DIR>` pada seluruh Tahap 3 sampai 5!

### 2B. Episode Mandiri ATAU Lanjutan Serial (Episode 2, 3, dst.):
1. Susun / muat **Visual Bible Karakter** yang terkunci ketat (nama, umur perkiraan, baju, aksesori, gaya rambut, warna kulit) agar 100% konsisten di setiap panel gambar (dan lintas episode pada Mode Serial).
2. Susun **Skrip Lengkap Multi-Cast** dalam bahasa Indonesia percakapan yang natural dan mencekam (tanpa em dash, angka besar ditulis dengan huruf agar TTS lancar):
   - **Track Narator (`Algenib`):** Bagian narasi atmosferik penghubung cerita (`N1`, `N2`, `N3`, dst.) dipisahkan baris kosong antar paragraf. *(Untuk Episode 2 ke atas pada Mode Serial, awali `N1` dengan recap super ringkas 1 kalimat yang menyambung langsung dari cliffhanger episode sebelumnya!)*
   - **Track Dialog Tokoh (`Puck` + `Fenrir`, dan/atau `Vindemiatrix` bila ada tokoh wanita):** Dialog pendek, emosional, nyata, tidak kaku (`D1`, `D2`, dst.).
   - Target durasi mengikuti rasio Tahap 1:
     - **9:16 (Shorts/Reels/TikTok):** `70 sampai 105 detik` (6 sampai 10 shot ilustrasi, 1 eskalasi teror + 1 momen senyap 4 sampai 6 detik + jumpscare/cliffhanger tajam).
     - **16:9 (YouTube Reguler):** `120 sampai 240 detik` (10 sampai 18 shot ilustrasi, 2 sampai 3 eskalasi teror + 2 momen senyap 5 sampai 9 detik + klimaks/cliffhanger sinematik).
3. **WAJIB tuliskan di pesan teks pada giliran yang sama saat memanggil `ask_question`:**
   - **Visual Bible Karakter & Gaya Visual** (atau ringkasan kunci dari `series_bible.json`).
   - **Naskah Lengkap** (dipisah jelas mana bagian **Narator** dan mana bagian **Dialog Tokoh**).
   - **Daftar Rencana Shot & Momen Senyap / Jumpscare / Cliffhanger.**
4. **BERHENTI DAN MINTA KONFIRMASI #1** via `ask_question`:
   - Pertanyaan: `"Apakah cerita, naskah multi-cast, dan daftar adegannya sudah cocok?"`
   - Opsi: `(Recommended) Approve, langsung buat ilustrasi & siapkan VO Google AI Studio` / `Ada bagian cerita atau dialog yang mau direvisi dulu`

---

## TAHAP 3: Buat Ilustrasi 2D Horor + VO Multi-Cast Google AI Studio -> GERBANG APPROVAL #2

Setelah Approval #1 disetujui, kerjakan produksi aset visual dan VO secara terstruktur:

### 3.1 Generate Ilustrasi 2D Horor Konsisten (`image-generator`)
- **Khusus Episode 1 Mode Serial (Rekomendasi Konsistensi):** Simpan 1 sampai 2 gambar hero karakter utama & lokasi utama terbaik ke `<SERIES_DIR>/shared_refs/` sehingga pada Episode 2, 3, dst. deskripsi visual dan nuansanya tetap 100 persen seragam!
- Buat seluruh panel shot (bisa dalam batch paralel 3 sampai 4 shot sekaligus agar cepat) dengan prompt yang selalu menyertakan:
  - Deskripsi **Visual Bible karakter & lokasi yang identik** di tiap shot (diambil dari `series_bible.json` jika Mode Serial).
  - Gaya kunci: *"2D Indonesian horror comic book animation still, bold clean hand-drawn dark ink outlines, cel-shaded moody atmospheric lighting, eerie dark teal and deep shadow palette, cinematic framing, NO text, NO speech bubbles, NO captions, NO watermarks"*.
  - Untuk semua shot di mana karakter akan berbicara (terutama Close-Up & Medium Shot): tambahkan *"character's mouth MUST be closed in a neutral/tense expression (lips sealed, no open mouth, no teeth showing)"*.
  - Minta rasio sesuai pilihan user (`16:9` landscape atau `9:16` portrait).
- **WAJIB periksa seluruh gambar lewat `read_file`** untuk memastikan gaya konsisten, wajah tidak aneh, mulut tertutup bersih untuk shot dialog, dan ZERO teks AI. Regenerate jika ada yang melenceng!

### 3.2 VO Multi-Cast di Google AI Studio TTS (`invoke_subagent`, `TypeName: "browser"`, `Model: "flash"`)
Kerjakan VO per track (biasanya **Track 1: Narator `Algenib`**, lalu **Track 2: Dialog Karakter `Puck` / `Fenrir`**, dan Track 3 bila ada tokoh wanita `Vindemiatrix` sesuai `voice_cast`).
Untuk **setiap track**, gunakan prompt browser ini dan **WAJIB salin blok `CRITICAL STOP RULE` verbatim**:

```text
Generate Indonesian horror voiceover in Google AI Studio TTS.
Target URL: https://aistudio.google.com/generate-speech?model=gemini-2.5-pro-preview-tts

Steps:
1. Navigate to the target URL and wait for the page to load. If redirected to Google login or blocked, pause immediately and report AUTH_REQUIRED.
2. Select Mode: <Single-speaker audio (untuk Narator) / Multi-speaker audio (untuk Dialog 2 tokoh)>, Model = "Gemini 2.5 Pro Preview TTS", Voice = <Algenib untuk Narator / Speaker 1 Puck & Speaker 2 Fenrir untuk Dialog / Vindemiatrix untuk tokoh wanita>.
3. Set Style instructions (Audio Profile) to:
   <Untuk Narator Algenib: deep chilling Indonesian midnight horror storyteller, raspy dark baritone, slow suspenseful pacing with dramatic eerie pauses between paragraphs>
   <Untuk Dialog: realistic tense Indonesian horror acting, frightened breathy whispers and urgent realistic reactions, clear separation between lines>
4. Clear the text box and paste the EXACT approved script for this track verbatim (preserve blank lines between turns).
5. Click "Run" and wait patiently until generation completes and the playable audio bar with total duration appears.
6. CRITICAL STOP RULE: DO NOT CLICK DOWNLOAD (↓). NEVER click the Download button, menu download, or try to save/export the blob audio file! Leaving Download to the user is mandatory because browser downloads do not persist reliably from AI Studio blob URLs.
7. As soon as the playable audio bar and total duration appear, STOP IMMEDIATELY, leave the tab open and ready, take 1 final screenshot showing the player, duration, voice, and script, and report the exact duration shown.
```

- Setelah memanggil `invoke_subagent` untuk `browser`, **berhenti memanggil tool di giliran itu** dan tunggu notifikasi selesai.
- Jika browser melapor `AUTH_REQUIRED`, minta user login 1x di panel kanan lalu balas *"sudah"*, kemudian lanjutkan dengan `send_message` ke **conversationId yang sama**.

### GERBANG APPROVAL #2 (WAJIB - Verifikasi Screenshot, Play & 1x Manual Download Per Track)

Begitu track VO selesai digenerate:
1. Verifikasi klaim browser terhadap **`BROWSER_HOST_FACTS`** dan cek `latest_screenshot` via `read_file`.
2. **WAJIB tulis petunjuk ini di pesan teks pada giliran yang sama saat memanggil `ask_question`:**
   - Sebutkan nama track & durasi yang tampil di player Google AI Studio.
   - Minta user klik **Play (`▶`)** untuk mendengarkan. Jika cocok, klik **Download (`↓`)** 1 kali secara manual, lalu pilih opsi lanjut.
3. Panggil `ask_question`:
   - Jika masih ada track VO berikutnya (misal baru selesai Track Narator, lanjut Track Dialog):
     - Opsi: `(Recommended) Sudah saya cek & klik Download (↓), lanjut siapkan track VO berikutnya` / `Generate ulang track ini`
   - Jika seluruh track VO sudah diunduh:
     - Opsi: `(Recommended) Semua VO sudah saya cek & klik Download (↓), lanjut produksi video penuh` / `Generate ulang salah satu track VO`
4. Segera setelah user klik Download untuk sebuah track, ambil filenya dengan `find_latest_vo.py` agar langsung tersimpan rapi (dan header WAV-nya langsung diperbaiki otomatis!) sebelum lanjut ke track berikutnya.

---

## TAHAP 4: Produksi Video Animasi Horor 2D Otomatis

Begitu semua ilustrasi dan track VO selesai disetujui, jalankan `update_steps` lalu kerjakan secara berurutan:

### 4.1 Ambil VO (Auto-Repair WAV Header) & Analisa Titik Potong Dialog
1. Gunakan `<EP_DIR>`:
   - Episode Mandiri: `<HOROR_ROOT>/output/<slug-episode>/` (`assets/`, `preview/`, `output/`).
   - Mode Serial: `<HOROR_ROOT>/output/series/<slug-seri>/episodes/ep0N_<ep-slug>/` (dari output `series_manager.py prepare-episode`).
2. Ambil file VO (bila belum tersalin di Tahap 3):
   ```powershell
   & "<python_bin>" "<SCRIPTS>/find_latest_vo.py" --since-minutes 30 --copy-to "<EP_DIR>/assets/vo_narator_raw.wav"
   ```
   *(Pastikan `"wav_header"` sudah `"fixed": true` atau `"ok"`, dan `"duration_sec" > 0`.)*
3. Analisa seluruh batas kalimat & jeda sunyi pada setiap track VO menggunakan `analyze_vo.py`:
   ```powershell
   & "<python_bin>" "<SCRIPTS>/analyze_vo.py" "<EP_DIR>/assets/vo_dialog_raw.wav" --out-json "<EP_DIR>/assets/vo_dialog_analysis.json" --slice-dir "<EP_DIR>/assets/_verify_dialog"
   ```
4. **WAJIB dengarkan klip `cut_*.mp3` yang tervalidasi** lewat `read_file` agar setiap batas potong antar kalimat (`M1`, `M2`, `N1`, dst.) 100% bersih (nol kata bocor atau terpotong di ujung kalimat!).

### 4.2 Normalisasi Seluruh Shot & Kalibrasi UV Microgrid `0.01`
1. Jalankan `prep_horror_assets.py` untuk menormalisasi seluruh shot ke rasio target (`1280x720` untuk 16:9 atau `720x1280` untuk 9:16) sekaligus mencetak lembar microgrid UV `0.01` untuk semua wajah karakter berbicara & titik mata/properti hantu:
   ```powershell
   & "<python_bin>" "<SCRIPTS>/prep_horror_assets.py" --width 1280 --height 720 --assets-dir "<EP_DIR>/assets" --shot shot01.jpg="<src1>" ... --grid-out "<EP_DIR>/preview/face_microgrid.jpg" --crop "S2 CU Tokoh|shot02.jpg|0.30,0.22,0.70,0.68|0.01" ...
   ```
2. **WAJIB inspeksi `<EP_DIR>/preview/face_microgrid.jpg` via `read_file`** untuk membaca koordinat presisi (`cx`, `cy`, `halfW`, `chinH`, `angle`) seluruh bibir karakter dan titik kilau mata/properti!

### 4.3 Komposisi Audio Master Horor V2 & Lip-Sync 30 fps (`build_horror_audio.py`)
1. Tulis `<EP_DIR>/audio_plan.json` mengikuti `<RESOURCES>/horror_timeline_schema.json` (urutan klip narator & dialog, jeda horor senyap 4 sampai 9 detik sebelum jumpscare/klimaks, zona detak jantung progresif `68 -> 128 BPM`, ostinato pelog, dan daftar SFX sinematik).
2. Jalankan komposer audio master `-14 LUFS` dan generator `lipsync.json`:
   ```powershell
   & "<python_bin>" "<SCRIPTS>/build_horror_audio.py" "<EP_DIR>"
   ```
3. Potong 1 sampai 2 sampel QA MP3 aman (dengan `-ss` **SETELAH** `-i` dan cek `ffprobe`!) dari `<EP_DIR>/output/master_audio.wav` pada transisi dialog/klimaks untuk verifikasi telinga cepat.

### 4.4 Tulis `timeline.json`, Bangun Subtitle Opsional & Rakit `scene.html`
1. Tulis `<EP_DIR>/timeline.json` berisi `width`, `height`, `fps`, `duration`, `cues` (diambil dari `timeline_cues.json`), `turns`, `previewMoments` (8 sampai 12 momen kunci), dan `lipsyncQaCases` (crop box tiap wajah berbicara).
2. Jalankan `build_subtitles.py`:
   - Jika user memilih **Bersih Tanpa Subtitle (default)**:
     ```powershell
     & "<python_bin>" "<SCRIPTS>/build_subtitles.py" "<EP_DIR>" --disable
     ```
   - Jika user memilih **Pakai Subtitle Horor Tipis**:
     ```powershell
     & "<python_bin>" "<SCRIPTS>/build_subtitles.py" "<EP_DIR>"
     ```
3. Salin `<RESOURCES>/scene_template.html` ke `<EP_DIR>/scene.html` (rujuk `<RESOURCES>/reference_tukang_scene.html` untuk contoh koreografi penuh shot/reverse-shot, jumpscare flash, pigura miring, kilau mata, dan kabut). Pastikan:
   - Semua koordinat `MOUTHS` sesuai hasil pembacaan microgrid UV `0.01`.
   - Untuk karakter tampak jauh / sudut miring / kepala menoleh tajam: set `teeth: false` dan `drops` kecil/halus agar tidak absurd!
   - Mulut seluruh karakter terkunci diam 100% saat narator berbicara.
   - Khusus Mode Serial yang bersambung ke episode berikutnya: boleh tambahkan stempel tipis elegan di 2,5 detik terakhir (tanpa kotak AI slop!) bertuliskan `Bersambung ke Bagian <N+1>...`.

### 4.5 Verifikasi Visual & QA Lip-Sync 4-State (WAJIB Sebelum Render Penuh!)
1. Jalankan:
   ```powershell
   & "<python_bin>" "<SCRIPTS>/capture_previews.py" "<EP_DIR>"
   ```
2. **WAJIB buka `<EP_DIR>/preview/preview_sheet.jpg` DAN `<EP_DIR>/preview/lipsync_qa.jpg` via `read_file`** untuk memeriksa:
   - Nol `PAGE_ERROR`.
   - Semua 4 state bibir (`State 0, 1, 2, 3`) selaras di garis bibir asli, natural, tidak double-lip, dan tidak bergigi aneh.
   - Kilau mata hantu tepat di pupil (tidak meleset ke dahi/pipi), kabut halus tanpa cincin oval keras, dan tidak ada artefak tepi pada properti yang digerakkan.
3. Jika ada cacat sekecil apa pun, perbaiki di `scene.html`, jalankan ulang `capture_previews.py`, dan cek lagi via `read_file` sampai 100% rapi!

### 4.6 Render Video HD Final & Verifikasi Klip Audio-Visual
1. Jalankan render video penuh + ekspor 3 klip verifikasi aman di background (`NotificationTimeoutSeconds=420`, tunggu notifikasi tanpa polling):
   ```powershell
   & "<python_bin>" "<SCRIPTS>/render_video.py" "<EP_DIR>" --verify-clips
   ```
2. Setelah selesai, **WAJIB tonton ketiga klip verifikasi** (`<EP_DIR>/output/_verify/clip1_opening.mp4`, `clip2_mid.mp4`, `clip3_climax.mp4`) lewat `read_file` untuk memastikan sinkronisasi VO, lip-sync, jumpscare, musik deg-degan, dan penutup sudah mulus 100%.
3. **Khusus Mode Serial:** Segera tandai episode ini selesai di `series_bible.json` sebelum pengiriman Tahap 5:
   ```powershell
   & "<python_bin>" "<SCRIPTS>/series_manager.py" mark-episode --root "<HOROR_ROOT>" --slug "<slug-seri>" --episode <N> --status done --video "<MP4_PATH>" --duration <DUR_SEC>
   ```

---

## TAHAP 5: Pengiriman Video Final & Loop Revisi (WAJIB KIRIM OTOMATIS!)

**PENTING (JANGAN DILANGGAR):**
- **DILARANG memanggil `ask_question` di Tahap 5!**
- Lakukan tepat 2 langkah ini:
  1. Panggil `update_steps` **sendirian** (tandai seluruh langkah menjadi `done`).
  2. Tutup giliran dengan **pesan teks biasa tanpa tool call** yang langsung menampilkan di baris paling atas:
     - Link klik langsung ke file video MP4 final (`[nama_video.mp4](file:///...)`).
     - Link klik langsung ke `preview_sheet.jpg`, `lipsync_qa.jpg`, dan folder episode (plus link `series_bible.json` bila Mode Serial).
     - Spesifikasi ringkas (resolusi, fps, durasi, ukuran file, audio `-14 LUFS`, status subtitle).
     - Saran 1 judul & 1 caption singkat siap upload untuk YouTube / Shorts / Reels / TikTok (sertakan nomor `Part N` bila Mode Serial!).
     - Penutup ramah menanyakan apakah ada bagian cerita, audio, atau bibir karakter yang ingin disesuaikan; khusus Mode Serial, sebutkan juga judul episode berikutnya yang sudah siap dilanjutkan cukup dengan mengetik `lanjut episode <N+1>`!

### Loop Revisi Terarah
Jika user meminta revisi setelah menonton, ubah **hanya bagian yang diminta** (misal perbaiki parameter `MOUTHS` di `scene.html`, tambah intensitas musik di `audio_plan.json`, atau ganti 1 shot ilustrasi) -> cek `capture_previews.py` via `read_file` -> render ulang `render_video.py --verify-clips` -> tonton klip revisi -> kirim link MP4 terbaru dalam pesan teks biasa tanpa `ask_question`.
