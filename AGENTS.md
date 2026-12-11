# Animasi Horor 2D Workflow Instructions (V2.5 Story Series Engine)

Folder ini adalah paket workflow produksi video **Animasi Horor 2D** (ilustrasi komik horor Indonesia gelap sinematik, **Story Series Engine** untuk mengadaptasi cerita panjang / link YouTube menjadi serial multi-episode Part 1, 2, 3 dengan konsistensi Visual Bible lintas episode, multi-cast VO narator vs karakter dengan mulut 100 persen diam saat narator bicara, lip-sync anatomis in-scene terkalibrasi UV 0.01, musik deg-degan progresif plus SFX sinematik, mendukung otomatis `16:9` maupun `9:16` bersih tanpa subtitle atau subtitle tipis).

## Aturan Aktivasi Otomatis

Jika pengguna mengetik `bikinhoror`, `bikin horor`, `animasi horor`, `lanjut episode`, `bikinvideo`, atau menyematkan folder `animasi-horor-2d` ini untuk memulai produksi video baru atau melanjutkan serial:

1. **WAJIB baca dan ikuti seluruh prosedur di:**
   `.agents/skills/bikinhoror/SKILL.md`
2. **RESET STATE DI SETIAP VIDEO BARU (Video #1, #2, #3, atau Episode #2, #3, dst.):**
   Jangan pernah mengasumsikan atau membawa otomatis rasio video (`16:9` / `9:16`) atau opsi subtitle dari video sebelumnya. Meskipun user sudah menempelkan link YouTube, menyebut judul ceritanya, atau mengetik *"lanjut episode 2"*, **WAJIB tetap panggil `ask_question` di Tahap 1 untuk mengonfirmasi Rasio Video dan Opsi Subtitle** sebelum menulis skrip.
3. **MODE SERIAL MULTI-EPISODE & ADAPTASI ORISINAL (ANTI KLAIM HAK CIPTA):**
   Saat mengadaptasi cerita panjang dari link YouTube atau teks via `fetch_story_source.py`, dilarang copy-paste transkrip mentah atau memakai audio sumber. Wajib tulis ulang total 100 persen orisinal menjadi naskah drama animasi multi-cast, pecah jumlah episode secara otomatis mengikuti rasio Tahap 1 (`9:16`: 70 sampai 105 detik/part; `16:9`: 2 sampai 4 menit/part), dan simpan konsistensi karakter, lokasi, suara VO, serta cliffhanger lintas episode lewat `series_manager.py` (`output/series/<slug>/series_bible.json`).
4. **LARANGAN MUTLAK BROWSER SUBAGENT KLIK DOWNLOAD VO:**
   Subagent `browser` tidak boleh mencoba mengklik tombol Download (`↓`) pada Google AI Studio TTS. Wajib salin blok `CRITICAL STOP RULE` dari `SKILL.md` ke `Prompt` subagent browser agar berhenti otomatis begitu pemutar audio & durasi muncul, lalu segera tampilkan Gerbang Approval #2 meminta user Play & 1x klik Download manual.
5. **Proteksi Header WAV & Anti Media Corrupt:**
   Selalu ambil VO melalui `find_latest_vo.py` (otomatis memperbaiki bug header `byte_rate` WAV Google AI Studio) dan analisa jeda via `analyze_vo.py` (`-ss` selalu setelah `-i` + validasi `ffprobe`). Jangan pernah memanggil `read_file` pada klip audio/video potongan sebelum tervalidasi `ffprobe`.
6. **Standar Kualitas Horor V2.5:**
   - Bedakan suara Narator (`Algenib`) dan karakter dialog (`Puck`/`Fenrir`/`Vindemiatrix`); mulut karakter wajib **100 persen diam** saat narator berbicara.
   - Wajib kalibrasi UV `0.01` dan verifikasi `lipsync_qa.jpg` 4-state sebelum render MP4 penuh agar gerakan bibir alami dan tidak absurd.
   - Bebas kotak AI slop, tanpa watermark/header judul di pojok atas, tanpa cover/thumbnail otomatis, dan tanpa tanda em dash di mana pun.
7. **Pengiriman Otomatis Tahap 5:** Selesaikan `update_steps` lebih dulu sendirian, lalu kirim link `file:///` MP4 final dalam pesan teks biasa **tanpa `ask_question`**. Gunakan bahasa Indonesia yang ramah, jelas, dan mudah dipahami orang awam.
