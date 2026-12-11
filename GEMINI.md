# Animasi Horor 2D Workflow Instructions (V2.5 Story Series Engine)

Jika pengguna mengetik `bikinhoror`, `bikinvideo`, `lanjut episode`, atau menyematkan folder `animasi-horor-2d` ini, segera baca dan ikuti seluruh SOP lengkap di `.agents/skills/bikinhoror/SKILL.md`.

Ringkasan wajib:
- **Reset setiap video baru:** Selalu tanya ulang **Rasio Video (`16:9` vs `9:16`)** dan **Opsi Subtitle** lewat `ask_question` di Tahap 1 (termasuk video ke-2, ke-3, atau lanjutan Episode 2/3 dari sebuah Serial di chat yang sama).
- **Mode Serial Multi-Episode & Adaptasi Orisinal:** Dukung adaptasi cerita panjang dari link YouTube (seperti kisah horor panjang gaya Nadia Omara) atau file/teks cerita lewat `fetch_story_source.py` -> tulis ulang 100 persen orisinal menjadi drama animasi multi-cast (dilarang copy-paste transkrip atau audio sumber) -> pecah otomatis jadi beberapa episode sesuai rasio yang dipilih di Tahap 1 (`9:16` = 70 sampai 105 dtk/part; `16:9` = 2 sampai 4 menit/part) dan kunci konsistensi karakter/lokasi/suara lintas episode di `series_bible.json` via `series_manager.py`.
- **VO Google AI Studio:** Wajib salin blok `CRITICAL STOP RULE` ke prompt browser subagent agar berhenti seketika saat pemutar audio + durasi muncul (dilarang keras klik Download otomatis), lalu minta user Play & 1x klik Download manual di Gerbang Approval #2.
- **Proteksi WAV:** Selalu ambil VO lewat `find_latest_vo.py` agar header `byte_rate` WAV Google AI Studio otomatis diperbaiki sebelum diproses.
- **Standar Horor V2.5:** Multi-cast narator (`Algenib`) vs karakter (`Puck`/`Fenrir`/`Vindemiatrix`), mulut karakter 100 persen diam saat narator bicara, kalibrasi UV `0.01` + QA bibir 4-state, musik deg-degan progresif + SFX horor, tanpa kotak AI slop dan tanpa em dash.
- **Tahap 5:** Kirim link `file:///` MP4 final otomatis dalam pesan teks biasa **tanpa `ask_question`**.
