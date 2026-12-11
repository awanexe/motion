"""Repair WAV header if needed, normalize VO track to 48kHz mono PCM, detect all speech segments
and silence gaps, and optionally slice safe ffprobe-verified QA MP3 clips (always -ss after -i).

Usage:
  python analyze_vo.py <input_audio> [--out-wav clean_48k.wav] [--out-json analysis.json]
                       [--min-gap 0.35] [--slice-dir assets/_verify]
"""
import argparse
import json
import os
import struct
import subprocess
import wave
import numpy as np


def repair_wav_header(path: str) -> bool:
    if not path.lower().endswith(".wav") or not os.path.isfile(path):
        return False
    try:
        with open(path, "r+b") as f:
            riff = f.read(12)
            if len(riff) < 12 or riff[:4] != b"RIFF" or riff[8:12] != b"WAVE":
                return False
            while True:
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid, csz = struct.unpack("<4sI", ch)
                pos = f.tell()
                if cid == b"fmt " and csz >= 16:
                    fmt_data = f.read(csz)
                    afmt, chans, sr, br, ba, bps = struct.unpack("<HHIIHH", fmt_data[:16])
                    exp_br = sr * chans * bps // 8
                    exp_ba = chans * bps // 8
                    if afmt == 1 and exp_br > 0 and (br != exp_br or ba != exp_ba):
                        f.seek(pos + 8)
                        f.write(struct.pack("<IH", exp_br, exp_ba))
                        return True
                    return False
                f.seek(pos + csz + (csz & 1))
    except OSError:
        return False
    return False


def probe_valid_mp3(path: str) -> bool:
    if not os.path.isfile(path) or os.path.getsize(path) < 2048:
        return False
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True,
        text=True,
    )
    if pr.returncode != 0:
        return False
    try:
        return float(pr.stdout.strip()) >= 0.15
    except ValueError:
        return False


def main():
    ap = argparse.ArgumentParser(description="Analyze horror VO track and find clean dialogue/narration split boundaries.")
    ap.add_argument("input_audio")
    ap.add_argument("--out-wav", default="")
    ap.add_argument("--out-json", default="")
    ap.add_argument("--min-gap", type=float, default=0.35, help="Minimum silence duration (sec) to split utterances.")
    ap.add_argument("--rms-thresh", type=float, default=0.012)
    ap.add_argument("--slice-dir", default="", help="Optional folder to save safe ffprobe-verified QA MP3 boundary clips.")
    args = ap.parse_args()

    inp = os.path.abspath(args.input_audio)
    header_fixed = repair_wav_header(inp)

    sr = 48000
    out_wav = os.path.abspath(args.out_wav) if args.out_wav else inp + ".48k.tmp.wav"
    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", inp, "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", out_wav, "-loglevel", "error"],
        check=True,
    )

    with wave.open(out_wav, "rb") as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    dur = len(pcm) / sr

    win = int(sr * 0.02)
    nw = len(pcm) // win
    rms = np.sqrt(np.mean(pcm[: nw * win].reshape(nw, win) ** 2, axis=1)) if nw > 0 else np.zeros(0)
    active = rms > args.rms_thresh

    # Merge micro-gaps shorter than min_gap
    min_gap_frames = max(1, int(round(args.min_gap / 0.02)))
    segments = []
    in_seg = False
    s_start = 0
    for i, a in enumerate(active):
        if a and not in_seg:
            s_start = i
            in_seg = True
        elif not a and in_seg:
            segments.append([s_start, i])
            in_seg = False
    if in_seg:
        segments.append([s_start, nw])

    merged = []
    for seg in segments:
        if not merged or (seg[0] - merged[-1][1]) >= min_gap_frames:
            merged.append(seg)
        else:
            merged[-1][1] = seg[1]

    utterances = []
    silences = []
    for idx, (f0, f1) in enumerate(merged):
        t0 = round(f0 * 0.02, 3)
        t1 = round(f1 * 0.02, 3)
        utterances.append({"index": idx + 1, "start": t0, "end": t1, "duration": round(t1 - t0, 3)})
        if idx > 0:
            prev_end = round(merged[idx - 1][1] * 0.02, 3)
            mid = round((prev_end + t0) * 0.5, 3)
            silences.append({"after_utterance": idx, "gap_start": prev_end, "gap_end": t0, "midpoint": mid, "gap_sec": round(t0 - prev_end, 3)})

    qa_clips = []
    if args.slice_dir and silences:
        os.makedirs(args.slice_dir, exist_ok=True)
        for j, sil in enumerate(silences, 1):
            ss = max(0.0, sil["midpoint"] - 1.6)
            clip_dur = min(3.2, max(0.4, dur - ss))
            dst_mp3 = os.path.join(args.slice_dir, f"cut_{j:02d}_{sil['midpoint']:.2f}s.mp3")
            # SAFE SEEK: always put -ss AFTER -i so WAV header anomalies can never skip past EOF!
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", out_wav,
                    "-ss", f"{ss:.3f}", "-t", f"{clip_dur:.3f}",
                    "-b:a", "128k", dst_mp3, "-loglevel", "error",
                ],
                check=True,
            )
            if probe_valid_mp3(dst_mp3):
                qa_clips.append(dst_mp3)
            else:
                if os.path.exists(dst_mp3):
                    os.remove(dst_mp3)

    if not args.out_wav and os.path.exists(out_wav):
        os.remove(out_wav)

    result = {
        "input": inp,
        "wav_header_repaired": header_fixed,
        "duration_sec": round(dur, 3),
        "utterance_count": len(utterances),
        "utterances": utterances,
        "silence_boundaries": silences,
        "qa_clips": qa_clips,
    }
    if args.out_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.out_json)), exist_ok=True)
        with open(args.out_json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
