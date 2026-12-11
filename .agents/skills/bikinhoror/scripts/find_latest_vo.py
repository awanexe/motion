"""Locate newest VO audio file downloaded manually by the user, copy it to assets,
and automatically repair Google AI Studio's buggy WAV byte_rate header (e.g. 96000 -> 48000).

Usage:
  python find_latest_vo.py [--since-minutes 25] [--copy-to path/to/vo_narator_raw.wav] [--index 0]
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time

AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}


def candidate_dirs():
    home = os.path.expanduser("~")
    dirs = [os.path.join(home, "Downloads"), os.path.join(home, "Desktop")]
    onedrive = os.environ.get("OneDrive") or os.environ.get("OneDriveConsumer")
    if onedrive:
        dirs.append(os.path.join(onedrive, "Downloads"))
    return [d for d in dict.fromkeys(dirs) if os.path.isdir(d)]


def find_newest_audio(since_minutes):
    cutoff = time.time() - (since_minutes * 60.0) if since_minutes > 0 else 0.0
    matches = []
    for folder in candidate_dirs():
        try:
            for name in os.listdir(folder):
                if os.path.splitext(name)[1].lower() not in AUDIO_EXTS:
                    continue
                full = os.path.join(folder, name)
                if not os.path.isfile(full):
                    continue
                st = os.stat(full)
                if st.st_size >= 4096 and st.st_mtime >= cutoff:
                    matches.append((st.st_mtime, st.st_size, full))
        except OSError:
            continue
    matches.sort(key=lambda item: item[0], reverse=True)
    return matches


def repair_wav_header(path: str) -> dict:
    """Fix mismatched PCM byte_rate/block_align in RIFF/WAVE fmt chunk in-place."""
    info = {"checked": False, "fixed": False, "detail": ""}
    if not path.lower().endswith(".wav") or not os.path.isfile(path):
        return info
    try:
        with open(path, "r+b") as f:
            riff = f.read(12)
            if len(riff) < 12 or riff[:4] != b"RIFF" or riff[8:12] != b"WAVE":
                return info
            while True:
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid, csz = struct.unpack("<4sI", ch)
                pos = f.tell()
                if cid == b"fmt " and csz >= 16:
                    fmt_data = f.read(csz)
                    afmt, chans, sr, br, ba, bps = struct.unpack("<HHIIHH", fmt_data[:16])
                    info["checked"] = True
                    exp_br = sr * chans * bps // 8
                    exp_ba = chans * bps // 8
                    if afmt == 1 and exp_br > 0 and (br != exp_br or ba != exp_ba):
                        f.seek(pos + 8)
                        f.write(struct.pack("<IH", exp_br, exp_ba))
                        info["fixed"] = True
                        info["detail"] = f"byte_rate {br}->{exp_br}, block_align {ba}->{exp_ba}"
                    else:
                        info["detail"] = f"ok (ch={chans}, sr={sr}, br={br}, bps={bps})"
                    break
                f.seek(pos + csz + (csz & 1))
    except OSError as exc:
        info["detail"] = f"error: {exc}"
    return info


def probe_duration(path: str) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return round(float(out), 3)
    except Exception:
        return -1.0


def main():
    ap = argparse.ArgumentParser(description="Find newest downloaded VO audio file and repair WAV header.")
    ap.add_argument("--since-minutes", type=float, default=25.0)
    ap.add_argument("--index", type=int, default=0, help="0 = newest, 1 = second newest, etc.")
    ap.add_argument("--copy-to", default="")
    args = ap.parse_args()

    matches = find_newest_audio(args.since_minutes)
    if not matches or args.index >= len(matches):
        print(json.dumps({"found": False, "searched_dirs": candidate_dirs(), "match_count": len(matches)}, indent=2))
        sys.exit(1)

    mtime, size_bytes, best_path = matches[args.index]
    copied_to = ""
    wav_fix = {"checked": False, "fixed": False, "detail": ""}
    dur_sec = -1.0

    if args.copy_to:
        dst = os.path.abspath(args.copy_to)
        src_ext = os.path.splitext(best_path)[1].lower()
        dst_base, dst_ext = os.path.splitext(dst)
        if dst_ext.lower() != src_ext:
            dst = dst_base + src_ext
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(best_path, dst)
        copied_to = dst
        wav_fix = repair_wav_header(dst)
        dur_sec = probe_duration(dst)
    else:
        dur_sec = probe_duration(best_path)

    print(json.dumps({
        "found": True,
        "source_path": best_path,
        "size_bytes": size_bytes,
        "duration_sec": dur_sec,
        "age_seconds": round(max(0.0, time.time() - mtime), 1),
        "copied_to": copied_to,
        "wav_header": wav_fix,
        "other_recent": [m[2] for m in matches[1:6]],
    }, indent=2))


if __name__ == "__main__":
    main()
