"""Fetch and analyze long horror story sources (YouTube URL, text file, or raw text)
for Animasi Horor 2D Story Series Engine.

Features:
  - Extracts Indonesian/English transcripts from YouTube URLs without downloading video
    (Tier 1: youtube_transcript_api v1.x/v0.6, Tier 2: yt-dlp subtitles, Tier 3: graceful fallback).
  - Supports local .txt/.md/.srt/.vtt files or direct --text input.
  - Cleans rolling auto-captions, strips noise tags, groups timestamped paragraphs.
  - Calculates automatic multi-episode split recommendations for BOTH 9:16 and 16:9 ratios.

Usage:
  python fetch_story_source.py --url "https://www.youtube.com/watch?v=..." --out-dir "<DIR>"
  python fetch_story_source.py --file "<cerita.txt>" --out-dir "<DIR>"
  python fetch_story_source.py --text "Isi cerita..." --title "Judul" --out-dir "<DIR>"
"""
import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    import truststore  # type: ignore

    truststore.inject_into_ssl()
except Exception:
    pass


NOISE_TAG_RE = re.compile(
    r"\[(?:musik|music|tepuk tangan|applause|tertawa|laughter|suara|sound|hening|silence)[^\]]*\]",
    re.IGNORECASE,
)


def extract_youtube_id(url_or_id: str) -> str:
    s = (url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    parsed = urllib.parse.urlparse(s)
    host = (parsed.netloc or "").lower().replace("www.", "").replace("m.", "")
    path = parsed.path or ""
    if host == "youtu.be":
        cand = path.strip("/").split("/")[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", cand):
            return cand
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        qs = urllib.parse.parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            cand = qs["v"][0]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", cand):
                return cand
        parts = [p for p in path.split("/") if p]
        for marker in ("shorts", "live", "embed", "v"):
            if marker in parts:
                idx = parts.index(marker)
                if idx + 1 < len(parts) and re.fullmatch(r"[A-Za-z0-9_-]{11}", parts[idx + 1]):
                    return parts[idx + 1]
    return ""


def fmt_mmss(sec: float) -> str:
    sec = max(0, int(round(sec)))
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def clean_caption_text(raw: str) -> str:
    t = html.unescape(raw or "")
    t = re.sub(r"<[^>]+>", " ", t)
    t = NOISE_TAG_RE.sub(" ", t)
    t = t.replace("\u2014", ", ").replace("\u2013", "-")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def fetch_oembed_meta(video_id: str) -> dict:
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return {
                "title": (data.get("title") or "").strip(),
                "channel": (data.get("author_name") or "").strip(),
            }
    except Exception:
        return {}


def fetch_meta_ytdlp(url: str) -> dict:
    try:
        import yt_dlp  # type: ignore

        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if isinstance(info, dict):
                return {
                    "title": (info.get("title") or "").strip(),
                    "channel": (info.get("channel") or info.get("uploader") or "").strip(),
                    "duration_sec": int(info.get("duration") or 0),
                    "upload_date": (info.get("upload_date") or "").strip(),
                    "description_excerpt": ((info.get("description") or "").strip())[:800],
                }
    except Exception:
        pass
    return {}


def fetch_transcript_yta(video_id: str, langs: list[str]) -> tuple[list[dict], str, str]:
    """Tier 1: youtube_transcript_api (supports v1.x instance API and v0.6 static API)."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
    except Exception as exc:
        return [], "", f"youtube_transcript_api_missing: {exc}"

    try:
        if hasattr(YouTubeTranscriptApi, "list"):
            api = YouTubeTranscriptApi()
            tlist = api.list(video_id)
            chosen = None
            for finder in ("find_manually_created_transcript", "find_generated_transcript", "find_transcript"):
                fn = getattr(tlist, finder, None)
                if fn:
                    try:
                        chosen = fn(langs)
                        break
                    except Exception:
                        pass
            if chosen is None:
                for tr in tlist:
                    chosen = tr
                    break
            if chosen is None:
                return [], "", "no_transcript_tracks"
            fetched = chosen.fetch()
            segs = []
            for item in fetched:
                txt = getattr(item, "text", None)
                st = getattr(item, "start", 0.0)
                du = getattr(item, "duration", 0.0)
                if txt is None and isinstance(item, dict):
                    txt = item.get("text", "")
                    st = item.get("start", 0.0)
                    du = item.get("duration", 0.0)
                c = clean_caption_text(str(txt or ""))
                if c:
                    segs.append({"start": float(st or 0.0), "duration": float(du or 0.0), "text": c})
            lang_code = getattr(chosen, "language_code", "unknown")
            kind = "auto" if getattr(chosen, "is_generated", False) else "manual"
            return segs, f"youtube_transcript_api:{lang_code}:{kind}", ""
        else:
            tlist = YouTubeTranscriptApi.list_transcripts(video_id)
            chosen = None
            for finder in ("find_manually_created_transcript", "find_generated_transcript", "find_transcript"):
                fn = getattr(tlist, finder, None)
                if fn:
                    try:
                        chosen = fn(langs)
                        break
                    except Exception:
                        pass
            if chosen is None:
                return [], "", "no_transcript_tracks"
            raw_segs = chosen.fetch()
            segs = []
            for item in raw_segs:
                c = clean_caption_text(str(item.get("text", "")))
                if c:
                    segs.append({
                        "start": float(item.get("start", 0.0)),
                        "duration": float(item.get("duration", 0.0)),
                        "text": c,
                    })
            return segs, f"youtube_transcript_api_legacy:{getattr(chosen, 'language_code', 'unknown')}", ""
    except Exception as exc:
        return [], "", f"youtube_transcript_api_error: {exc}"


def parse_timestamp_to_sec(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
    except ValueError:
        pass
    return 0.0


def parse_vtt_or_srt(content: str) -> list[dict]:
    segs = []
    blocks = re.split(r"\r?\n\s*\r?\n", content)
    ts_re = re.compile(r"(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3})")
    last_text = ""
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = -1
        m = None
        for i, ln in enumerate(lines):
            m = ts_re.search(ln)
            if m:
                ts_idx = i
                break
        if ts_idx < 0 or m is None:
            continue
        st = parse_timestamp_to_sec(m.group(1))
        en = parse_timestamp_to_sec(m.group(2))
        body = clean_caption_text(" ".join(lines[ts_idx + 1 :]))
        if not body:
            continue
        # Deduplicate rolling YouTube auto-caption overlaps
        if body == last_text:
            continue
        if last_text and body.startswith(last_text):
            delta = body[len(last_text) :].strip()
            last_text = body
            if not delta:
                continue
            body = delta
        else:
            last_text = body
        segs.append({"start": st, "duration": max(0.2, en - st), "text": body})
    return segs


def parse_json3(content: str) -> list[dict]:
    segs = []
    try:
        data = json.loads(content)
    except Exception:
        return []
    last_text = ""
    for ev in data.get("events", []):
        raw_parts = ev.get("segs") or []
        txt = clean_caption_text("".join(p.get("utf8", "") for p in raw_parts))
        if not txt or txt == last_text:
            continue
        last_text = txt
        st = float(ev.get("tStartMs", 0)) / 1000.0
        du = float(ev.get("dDurationMs", 0)) / 1000.0
        segs.append({"start": st, "duration": max(0.2, du), "text": txt})
    return segs


def fetch_transcript_ytdlp(url: str, langs: list[str]) -> tuple[list[dict], str, str]:
    """Tier 2: yt-dlp subtitle-only fetch (no video downloaded)."""
    tmp_dir = tempfile.mkdtemp(prefix="horor_subs_")
    try:
        out_tmpl = os.path.join(tmp_dir, "sub.%(ext)s")
        used = False
        try:
            import yt_dlp  # type: ignore

            opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": langs,
                "subtitlesformat": "json3/vtt/srt/best",
                "outtmpl": out_tmpl,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            used = True
        except Exception:
            ytdlp_exe = shutil.which("yt-dlp")
            if ytdlp_exe:
                cmd = [
                    ytdlp_exe,
                    "--skip-download",
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-lang",
                    ",".join(langs),
                    "--sub-format",
                    "json3/vtt/srt/best",
                    "-o",
                    out_tmpl,
                    url,
                ]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                used = True

        if not used:
            return [], "", "yt_dlp_not_available"

        files = sorted(os.listdir(tmp_dir))
        if not files:
            return [], "", "yt_dlp_no_subtitles_found"

        # Prefer Indonesian files over English if multiple downloaded
        def lang_rank(fname: str) -> tuple[int, int]:
            low = fname.lower()
            for idx, lg in enumerate(langs):
                if f".{lg.lower()}." in low:
                    ext_prio = 0 if low.endswith(".json3") else (1 if low.endswith(".vtt") else 2)
                    return (idx, ext_prio)
            return (99, 9)

        files.sort(key=lang_rank)
        chosen = os.path.join(tmp_dir, files[0])
        with open(chosen, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        if chosen.lower().endswith(".json3"):
            segs = parse_json3(raw)
        else:
            segs = parse_vtt_or_srt(raw)
        if not segs:
            return [], "", "yt_dlp_empty_subtitle_parse"
        return segs, f"yt_dlp:{files[0]}", ""
    except Exception as exc:
        return [], "", f"yt_dlp_error: {exc}"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def group_segments_to_paragraphs(segs: list[dict], chunk_sec: float = 48.0) -> str:
    if not segs:
        return ""
    lines = []
    cur_start = segs[0]["start"]
    cur_words = []
    for seg in segs:
        if cur_words and (seg["start"] - cur_start >= chunk_sec or len(" ".join(cur_words)) >= 520):
            lines.append(f"[{fmt_mmss(cur_start)}] " + " ".join(cur_words))
            cur_start = seg["start"]
            cur_words = []
        txt = seg["text"].strip()
        if txt:
            cur_words.append(txt)
    if cur_words:
        lines.append(f"[{fmt_mmss(cur_start)}] " + " ".join(cur_words))
    return "\n\n".join(lines)


def compute_split_recommendations(word_count: int, source_duration_sec: int = 0) -> dict:
    """Compute realistic multi-episode split recommendations for BOTH 9:16 and 16:9.

    Raw oral storytelling (e.g. Nadia Omara) has intro chatter, sponsor/disclaimer, and
    conversational repetition. Dramatic 2D horror adaptation condenses ~65% of raw words
    into tighter visual storytelling + dialogue + silent dread beats.
    """
    effective_words = max(120, int(round(word_count * 0.65)))
    est_source_min = round(source_duration_sec / 60.0, 1) if source_duration_sec > 0 else round(word_count / 145.0, 1)

    # 9:16 Shorts/Reels/TikTok: target 70-105s per ep (~155-215 adapted words, 6-10 shots)
    ep_916_raw = max(1, int(round(effective_words / 185.0)))
    ep_916_rec = min(8, max(2, ep_916_raw)) if word_count >= 320 else 1
    ep_916_min = max(1, ep_916_rec - 1) if ep_916_rec > 1 else 1
    ep_916_max = min(10, ep_916_rec + 2) if word_count >= 320 else 2

    # 16:9 YouTube Horizontal: target 120-240s (2-4 min) per ep (~300-460 adapted words, 10-18 shots)
    ep_169_raw = max(1, int(round(effective_words / 370.0)))
    ep_169_rec = min(5, max(2, ep_169_raw)) if word_count >= 650 else 1
    ep_169_min = max(1, ep_169_rec - 1) if ep_169_rec > 1 else 1
    ep_169_max = min(6, ep_169_rec + 1) if word_count >= 650 else 2

    return {
        "source_word_count": word_count,
        "estimated_source_minutes": est_source_min,
        "estimated_adapted_drama_words": effective_words,
        "9:16": {
            "label": "Vertikal 9:16 (Shorts, Reels, TikTok)",
            "width": 720,
            "height": 1280,
            "target_duration_per_ep_sec": [70, 105],
            "target_words_per_ep": [145, 215],
            "target_shots_per_ep": [6, 10],
            "recommended_episodes": ep_916_rec,
            "range_episodes": [ep_916_min, ep_916_max],
            "pacing_note": "Hook kuat 3 detik pertama, 1 eskalasi teror + 1 momen senyap 4-6 detik + cliffhanger tajam di akhir part.",
        },
        "16:9": {
            "label": "Horizontal 16:9 (YouTube Reguler, gaya Petromaks)",
            "width": 1280,
            "height": 720,
            "target_duration_per_ep_sec": [120, 240],
            "target_words_per_ep": [260, 480],
            "target_shots_per_ep": [10, 18],
            "recommended_episodes": ep_169_rec,
            "range_episodes": [ep_169_min, ep_169_max],
            "pacing_note": "Bangun atmosfer pelan dan mendalam, 2-3 eskalasi teror + 2 momen senyap 5-9 detik + cliffhanger sinematik di akhir episode.",
        },
    }


def main():
    ap = argparse.ArgumentParser(description="Fetch and analyze horror story source for multi-episode adaptation.")
    ap.add_argument("--url", default="", help="YouTube video URL or 11-char video ID.")
    ap.add_argument("--file", default="", help="Local .txt, .md, .srt, or .vtt story file.")
    ap.add_argument("--text", default="", help="Direct story text input.")
    ap.add_argument("--title", default="", help="Optional custom title override.")
    ap.add_argument("--lang", default="id,id-orig,ms,en", help="Comma-separated subtitle language priority.")
    ap.add_argument("--out-dir", required=True, help="Output folder for source_clean.txt and source_meta.json.")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    langs = [x.strip() for x in args.lang.split(",") if x.strip()]

    meta = {
        "source_type": "",
        "source_url": args.url.strip(),
        "video_id": "",
        "title": args.title.strip(),
        "channel": "",
        "duration_sec": 0,
        "fetch_method": "",
        "status": "ok",
        "errors": [],
        "adaptation_rules": (
            "WAJIB adaptasi ulang 100 persen orisinal menjadi naskah drama animasi multi-cast "
            "(Narator + Dialog Tokoh). DILARANG copy-paste transkrip mentah atau memakai audio video sumber. "
            "Boleh menyesuaikan nama tokoh dan detail sensitif agar aman dari klaim hak cipta."
        ),
    }

    clean_text = ""
    segs: list[dict] = []

    if args.url.strip():
        meta["source_type"] = "youtube"
        vid = extract_youtube_id(args.url.strip())
        if not vid:
            meta["status"] = "invalid_url"
            meta["errors"].append("Link YouTube tidak dikenali. Pastikan memakai link youtube.com/watch?v=... atau youtu.be/...")
            print(json.dumps(meta, indent=2, ensure_ascii=False))
            sys.exit(1)

        meta["video_id"] = vid
        canonical_url = f"https://www.youtube.com/watch?v={vid}"
        meta["source_url"] = canonical_url

        yt_meta = fetch_meta_ytdlp(canonical_url)
        if not yt_meta.get("title"):
            oe = fetch_oembed_meta(vid)
            yt_meta.setdefault("title", oe.get("title", ""))
            yt_meta.setdefault("channel", oe.get("channel", ""))
        if not meta["title"]:
            meta["title"] = yt_meta.get("title") or f"Cerita Horor ({vid})"
        meta["channel"] = yt_meta.get("channel", "")
        meta["duration_sec"] = int(yt_meta.get("duration_sec") or 0)
        if yt_meta.get("description_excerpt"):
            meta["description_excerpt"] = yt_meta["description_excerpt"]

        # Tier 1: youtube_transcript_api
        segs, method, err1 = fetch_transcript_yta(vid, langs)
        if err1:
            meta["errors"].append(err1)

        # Tier 2: yt-dlp subtitle fetch
        if not segs:
            segs, method, err2 = fetch_transcript_ytdlp(canonical_url, langs)
            if err2:
                meta["errors"].append(err2)

        if segs:
            meta["fetch_method"] = method
            if meta["duration_sec"] <= 0:
                meta["duration_sec"] = int(round(segs[-1]["start"] + segs[-1]["duration"]))
            clean_text = group_segments_to_paragraphs(segs)
        else:
            meta["status"] = "transcript_unavailable"
            meta["fallback_hint"] = (
                "Video YouTube ini tidak memiliki subtitle/transkrip yang bisa diambil otomatis "
                "atau dibatasi jaringan. Minta user menempelkan ringkasan cerita/transkrip teks manual "
                "(atau jalankan ulang dengan --file / --text)."
            )
            meta_path = os.path.join(args.out_dir, "source_meta.json")
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
            print(json.dumps(meta, indent=2, ensure_ascii=False))
            sys.exit(2)

    elif args.file.strip():
        meta["source_type"] = "file"
        fpath = os.path.abspath(args.file.strip())
        meta["source_file"] = fpath
        if not os.path.isfile(fpath):
            meta["status"] = "file_not_found"
            meta["errors"].append(f"File tidak ditemukan: {fpath}")
            print(json.dumps(meta, indent=2, ensure_ascii=False))
            sys.exit(1)
        if not meta["title"]:
            meta["title"] = os.path.splitext(os.path.basename(fpath))[0].replace("_", " ").replace("-", " ")
        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        low = fpath.lower()
        if low.endswith(".vtt") or low.endswith(".srt"):
            segs = parse_vtt_or_srt(raw)
            clean_text = group_segments_to_paragraphs(segs)
            meta["fetch_method"] = "local_subtitle_file"
            if segs:
                meta["duration_sec"] = int(round(segs[-1]["start"] + segs[-1]["duration"]))
        else:
            paras = [clean_caption_text(p) for p in re.split(r"\r?\n\s*\r?\n", raw) if clean_caption_text(p)]
            clean_text = "\n\n".join(paras)
            meta["fetch_method"] = "local_text_file"

    elif args.text.strip():
        meta["source_type"] = "text"
        if not meta["title"]:
            meta["title"] = "Cerita Horor Adaptasi"
        paras = [clean_caption_text(p) for p in re.split(r"\r?\n\s*\r?\n", args.text) if clean_caption_text(p)]
        clean_text = "\n\n".join(paras)
        meta["fetch_method"] = "direct_text"

    else:
        ap.error("Wajib isi salah satu dari --url, --file, atau --text.")

    plain_words = re.findall(r"[A-Za-z0-9À-ÿ']+", re.sub(r"\[\d{2}:\d{2}(?::\d{2})?\]", " ", clean_text))
    word_count = len(plain_words)

    meta["word_count"] = word_count
    meta["char_count"] = len(clean_text)
    meta["paragraph_count"] = len([p for p in clean_text.split("\n\n") if p.strip()])
    meta["split_recommendation"] = compute_split_recommendations(word_count, meta["duration_sec"])

    clean_path = os.path.join(args.out_dir, "source_clean.txt")
    meta_path = os.path.join(args.out_dir, "source_meta.json")
    with open(clean_path, "w", encoding="utf-8") as f:
        f.write(clean_text + "\n")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    meta["source_clean_path"] = clean_path
    meta["source_meta_path"] = meta_path
    meta["preview_excerpt"] = clean_text[:500]
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
