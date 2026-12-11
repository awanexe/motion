"""Render deterministic 30fps HD MP4 (16:9 1280x720 or 9:16 720x1280) piped directly from Playwright into FFmpeg.

Also supports --verify-clips to extract safe ffprobe-validated review clips (-ss after -i)
so the agent can watch and ear-check final audio-visual sync before delivering to the user.

Usage:
  python render_video.py <episode_dir> [--out-name custom.mp4] [--verify-clips]
"""
import argparse
import functools
import http.server
import json
import os
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright


def start_server(root: Path):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def probe_mp4(path: Path) -> str:
    pr = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if pr.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {pr.stderr}")
    return pr.stdout.strip()


def export_verify_clips(out_mp4: Path, dur: float, out_dir: Path, is_portrait: bool):
    vdir = out_dir / "_verify"
    vdir.mkdir(parents=True, exist_ok=True)
    scale_f = "scale=360:640" if is_portrait else "scale=640:360"
    # Extract 3 safe review clips covering opening, mid jumpscare/dialogue, and climax ending
    spans = [
        ("clip1_opening.mp4", 0.0, min(14.0, dur)),
        ("clip2_mid.mp4", max(0.0, dur * 0.45), min(16.0, max(1.0, dur - dur * 0.45))),
        ("clip3_climax.mp4", max(0.0, dur - 18.0), min(18.0, dur)),
    ]
    for name, ss, cdur in spans:
        dst = vdir / name
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(out_mp4),
                "-ss", f"{ss:.2f}", "-t", f"{cdur:.2f}",
                "-vf", scale_f, "-r", "15",
                "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                str(dst), "-loglevel", "error",
            ],
            check=True,
        )
        if dst.stat().st_size < 4096:
            raise RuntimeError(f"Verify clip too small: {dst}")
        print(f"VERIFY_CLIP_READY: {dst} ({dst.stat().st_size:,} bytes)")


def main():
    ap = argparse.ArgumentParser(description="Render Animasi Horor 2D HD MP4.")
    ap.add_argument("project_dir")
    ap.add_argument("--out-name", default="")
    ap.add_argument("--verify-clips", action="store_true", help="Also export 3 lightweight review clips for QA.")
    args = ap.parse_args()

    proj = Path(args.project_dir).resolve()
    out = proj / "output"
    out.mkdir(parents=True, exist_ok=True)
    tl = json.loads((proj / "timeline.json").read_text(encoding="utf-8-sig"))
    w, h, fps, dur = int(tl["width"]), int(tl["height"]), int(tl.get("fps", 30)), float(tl["duration"])

    ratio_tag = "9x16" if h > w else "16x9"
    out_name = args.out_name or f"{proj.name}_{ratio_tag}.mp4"
    out_mp4 = out / out_name
    audio_wav = out / "master_audio.wav"
    if not audio_wav.exists():
        raise FileNotFoundError(f"Master audio missing: {audio_wav} (run build_horror_audio.py first)")

    srv, port = start_server(proj)
    url = f"http://127.0.0.1:{port}/scene.html?capture=1"
    try:
        with sync_playwright() as p:
            launch_args = ["--ignore-gpu-blocklist", "--no-sandbox"]
            browser = p.chromium.launch(headless=True, args=launch_args)
            page = browser.new_page(viewport={"width": w, "height": h})
            page.on("pageerror", lambda err: print("PAGE_ERROR:", err, flush=True))
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("window.SCENE_READY === true", timeout=20000)
            page.evaluate("window.DEBUG_LIP_STATE = null;")

            total_frames = int(round(dur * fps))
            cmd = [
                "ffmpeg", "-y",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
                "-i", str(audio_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", "-shortest",
                str(out_mp4),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            t0 = time.time()
            for f in range(total_frames):
                ts = f / fps
                page.evaluate(f"window.renderAtTime({ts:.5f});")
                proc.stdin.write(page.screenshot(type="jpeg", quality=92))
                if f > 0 and (f % 300 == 0 or f == total_frames - 1):
                    el = time.time() - t0
                    rate = (f + 1) / max(el, 0.01)
                    eta = (total_frames - f - 1) / max(rate, 0.01)
                    print(f"Frame {f + 1}/{total_frames} ({100 * (f + 1) / total_frames:.1f}%) | {rate:.1f} fps | ETA {eta:.0f}s", flush=True)
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("FFmpeg render failed")
            browser.close()
    finally:
        srv.shutdown()

    print(f"VIDEO_READY: {out_mp4} ({time.time() - t0:.1f}s)")
    print("=== FFPROBE ===")
    print(probe_mp4(out_mp4))
    if args.verify_clips:
        export_verify_clips(out_mp4, dur, out, is_portrait=(h > w))


if __name__ == "__main__":
    main()
