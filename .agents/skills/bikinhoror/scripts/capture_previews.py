"""Capture BOTH multi-moment story preview sheet AND 4-state close-up lip-sync QA sheet.

Reads <episode_dir>/timeline.json (width, height, previewMoments, lipsyncQaCases) and scene.html.
Outputs:
  - <episode_dir>/preview/preview_sheet.jpg
  - <episode_dir>/preview/lipsync_qa.jpg (if lipsyncQaCases is present)

Usage:
  python capture_previews.py <episode_dir>
"""
import argparse
import functools
import http.server
import json
import math
import os
import socketserver
import threading
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright


def start_server(root: Path):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    ap = argparse.ArgumentParser(description="Capture Animasi Horor 2D QA sheets.")
    ap.add_argument("project_dir")
    args = ap.parse_args()

    proj = Path(args.project_dir).resolve()
    prev_dir = proj / "preview"
    prev_dir.mkdir(parents=True, exist_ok=True)
    tl = json.loads((proj / "timeline.json").read_text(encoding="utf-8-sig"))

    w, h = int(tl["width"]), int(tl["height"])
    dur = float(tl["duration"])
    moments = tl.get("previewMoments") or [
        {"label": f"Momen {i + 1}", "time": round(dur * (i + 0.5) / 8, 2)}
        for i in range(8)
    ]
    lip_cases = tl.get("lipsyncQaCases") or []

    srv, port = start_server(proj)
    url = f"http://127.0.0.1:{port}/scene.html?capture=1"
    errors = []
    tiles = []
    face_rows = []

    try:
        with sync_playwright() as p:
            launch_args = ["--ignore-gpu-blocklist", "--no-sandbox"]
            browser = p.chromium.launch(headless=True, args=launch_args)
            page = browser.new_page(viewport={"width": w, "height": h})
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("window.SCENE_READY === true", timeout=20000)

            tw = 320 if h > w else 426
            th = int(round(tw * h / w))
            for m in moments:
                ts = float(m["time"])
                lbl = m.get("label", f"{ts:.1f}s")
                page.evaluate(f"window.DEBUG_LIP_STATE = null; window.renderAtTime({ts:.4f});")
                raw = page.screenshot(type="jpeg", quality=92)
                im = Image.open(BytesIO(raw)).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                dr = ImageDraw.Draw(im)
                dr.rectangle([0, 0, tw, 24], fill=(10, 14, 20))
                dr.text((8, 5), f"{lbl} ({ts:.1f}s)", fill=(242, 232, 206))
                tiles.append(im)

            amps = [0.0, 0.25, 0.55, 0.88]
            for case in lip_cases:
                fname = case["label"]
                ts = float(case["time"])
                spk = case["speaker"]
                box = tuple(int(v) for v in case["cropBox"])
                row = []
                for st in (0, 1, 2, 3):
                    page.evaluate(
                        "([st, amp, spk, ts]) => { window.DEBUG_LIP_STATE = { state: st, amp, speaker: spk }; window.renderAtTime(ts); }",
                        [st, amps[st], spk, ts],
                    )
                    raw = page.screenshot(type="png")
                    im = Image.open(BytesIO(raw)).convert("RGB").crop(box).resize((260, 232), Image.Resampling.LANCZOS)
                    dr = ImageDraw.Draw(im)
                    dr.rectangle([0, 0, 260, 22], fill=(10, 14, 20))
                    dr.text((6, 4), f"{fname} | State {st}", fill=(242, 232, 206))
                    row.append(im)
                face_rows.append(row)

            browser.close()
    finally:
        srv.shutdown()

    cols = 4 if h > w else 3
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (tw * cols, th * rows), (8, 10, 14))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    out_prev = prev_dir / "preview_sheet.jpg"
    sheet.save(out_prev, quality=92)
    print(f"PREVIEW_SAVED: {out_prev}")

    if face_rows:
        fsheet = Image.new("RGB", (260 * 4, 232 * len(face_rows)), (8, 10, 14))
        for r, row in enumerate(face_rows):
            for c_i, im in enumerate(row):
                fsheet.paste(im, (c_i * 260, r * 232))
        out_lip = prev_dir / "lipsync_qa.jpg"
        fsheet.save(out_lip, quality=94)
        print(f"LIPSYNC_QA_SAVED: {out_lip}")

    if errors:
        print("PAGE_ERRORS:", errors)
        raise SystemExit(1)
    print("QA_STATUS: OK (0 page errors)")


if __name__ == "__main__":
    main()
