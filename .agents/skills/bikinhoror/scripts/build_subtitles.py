"""Build optional zero-box Cinema Horror subtitles synced directly to dialogue/narration turns.

Default authentic Petromaks mode runs with --disable (clean cinema bottom with zero subtitles).
When enabled, generates crisp word-timed zero-drift cues without ugly black AI-slop boxes.

Usage:
  python build_subtitles.py <episode_dir> [--disable] [--max-words 6]
"""
import argparse
import json
import os
import re


def split_chunks(text: str, max_words: int):
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    if not words:
        return []
    chunks = []
    cur = []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or (len(cur) >= 3 and w[-1:] in ".,!?;:"):
            chunks.append(cur)
            cur = []
    if cur:
        if len(cur) == 1 and chunks and len(chunks[-1]) < max_words + 1:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks


def main():
    ap = argparse.ArgumentParser(description="Build optional horror subtitles.json.")
    ap.add_argument("project_dir")
    ap.add_argument("--disable", action="store_true", help="Write disabled empty subtitles.json (clean cinema look).")
    ap.add_argument("--max-words", type=int, default=6)
    args = ap.parse_args()

    proj = os.path.abspath(args.project_dir)
    out_path = os.path.join(proj, "subtitles.json")

    if args.disable:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"enabled": False, "cues": []}, fh, indent=2)
        print(f"SUBTITLES_DISABLED: {out_path}")
        return

    src_json = os.path.join(proj, "timeline_cues.json")
    if not os.path.exists(src_json):
        src_json = os.path.join(proj, "timeline.json")
    data = json.load(open(src_json, encoding="utf-8-sig"))
    turns = data.get("turns", [])

    cues = []
    for tm in turns:
        txt = (tm.get("text") or "").strip()
        if not txt:
            continue
        t0, t1 = float(tm["start"]), float(tm["end"])
        chunks = split_chunks(txt, args.max_words)
        if not chunks:
            continue
        weights = [sum(max(len(w), 2) for w in ch) for ch in chunks]
        total_w = max(sum(weights), 1)
        cur_t = t0
        for ch, w_val in zip(chunks, weights):
            cdur = (t1 - t0) * (w_val / total_w)
            c_end = min(t1, cur_t + cdur)
            word_spans = []
            wt_cur = cur_t
            ch_w = max(sum(max(len(x), 2) for x in ch), 1)
            for w in ch:
                wd = (c_end - cur_t) * (max(len(w), 2) / ch_w)
                word_spans.append({"w": w, "start": round(wt_cur, 3), "end": round(wt_cur + wd, 3)})
                wt_cur += wd
            cues.append({
                "speaker": tm.get("speaker", "narrator"),
                "start": round(cur_t, 3),
                "end": round(c_end, 3),
                "text": " ".join(ch),
                "words": word_spans,
            })
            cur_t = c_end

    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"enabled": True, "cues": cues}, fh, indent=2, ensure_ascii=False)
    print(f"SUBTITLES_READY: {len(cues)} cues -> {out_path}")


if __name__ == "__main__":
    main()
