"""Normalize horror 2D illustration shots to exact target canvas (1280x720 or 720x1280)
and build zoomed 0.01/0.02 UV calibration microgrids for pixel-exact lip-sync & prop placement.

Usage:
  python prep_horror_assets.py --width 1280 --height 720 --assets-dir <EP>/assets
      --shot shot01_warung.jpg="<src>" --shot shot02_cu_tokoh.jpg="<src>"
      --grid-out <EP>/preview/face_microgrid.jpg
      --crop "S2 CU Tokoh|shot02_cu_tokoh.jpg|0.30,0.20,0.70,0.68|0.01"
"""
import argparse
import math
import os
from PIL import Image, ImageDraw


def cover_resize(im: Image.Image, target_w: int, target_h: int) -> Image.Image:
    im = im.convert("RGB")
    sw, sh = im.size
    target_ar = target_w / target_h
    cur_ar = sw / sh
    if abs(cur_ar - target_ar) > 0.01:
        if cur_ar > target_ar:
            nw = int(round(sh * target_ar))
            x0 = (sw - nw) // 2
            im = im.crop((x0, 0, x0 + nw, sh))
        else:
            nh = int(round(sw / target_ar))
            y0 = (sh - nh) // 2
            im = im.crop((0, y0, sw, y0 + nh))
    return im.resize((target_w, target_h), Image.Resampling.LANCZOS)


def make_grid_crop(
    img: Image.Image,
    title: str,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    step: float = 0.01,
    out_w: int = 560,
    out_h: int = 420,
) -> Image.Image:
    w, h = img.size
    x0, y0, x1, y1 = int(u0 * w), int(v0 * h), int(u1 * w), int(v1 * h)
    crop = img.crop((x0, y0, x1, y1)).resize((out_w, out_h), Image.Resampling.LANCZOS)
    dr = ImageDraw.Draw(crop)

    u = (int(u0 / step) + 1) * step
    while u < u1:
        px = int((u - u0) / max(u1 - u0, 1e-6) * out_w)
        major = abs((round(u * 100)) % 5) == 0
        dr.line([(px, 0), (px, out_h)], fill=(255, 220, 60) if major else (90, 230, 240), width=1)
        if major or step >= 0.04:
            dr.rectangle([px + 1, 22, px + 34, 34], fill=(10, 14, 18))
            dr.text((px + 3, 22), f"{u:.2f}", fill=(255, 235, 110))
        u += step

    v = (int(v0 / step) + 1) * step
    while v < v1:
        py = int((v - v0) / max(v1 - v0, 1e-6) * out_h)
        major = abs((round(v * 100)) % 5) == 0
        dr.line([(0, py), (out_w, py)], fill=(255, 220, 60) if major else (90, 230, 240), width=1)
        if major or step >= 0.04:
            dr.rectangle([2, py + 1, 36, py + 13], fill=(10, 14, 18))
            dr.text((4, py + 1), f"{v:.2f}", fill=(255, 235, 110))
        v += step

    dr.rectangle([0, 0, out_w, 20], fill=(10, 14, 20))
    dr.text((8, 4), f"{title} | u:{u0:.2f}-{u1:.2f} v:{v0:.2f}-{v1:.2f}", fill=(245, 235, 210))
    return crop


def main():
    ap = argparse.ArgumentParser(description="Normalize horror 2D shots and build UV calibration microgrid.")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--assets-dir", required=True)
    ap.add_argument("--shot", action="append", default=[], help="Format: dst_name.jpg=/abs/path/to/src.jpg")
    ap.add_argument("--grid-out", default="", help="Output path for UV microgrid contact sheet.")
    ap.add_argument("--crop", action="append", default=[], help="Format: Title|dst_name.jpg|u0,v0,u1,v1|step")
    args = ap.parse_args()

    os.makedirs(args.assets_dir, exist_ok=True)
    loaded = {}
    for item in args.shot:
        dst_name, src_path = item.split("=", 1)
        dst_path = os.path.join(args.assets_dir, dst_name.strip())
        im = cover_resize(Image.open(src_path.strip()), args.width, args.height)
        im.save(dst_path, quality=94)
        loaded[dst_name.strip()] = im
        print(f"NORMALIZED: {dst_name.strip()} ({args.width}x{args.height}) -> {dst_path}")

    if args.grid_out and args.crop:
        tiles = []
        for spec in args.crop:
            parts = spec.split("|")
            title, fname, box_str = parts[0], parts[1], parts[2]
            step = float(parts[3]) if len(parts) > 3 else 0.01
            u0, v0, u1, v1 = [float(x) for x in box_str.split(",")]
            if fname in loaded:
                im = loaded[fname]
            else:
                im = Image.open(os.path.join(args.assets_dir, fname)).convert("RGB")
            tiles.append(make_grid_crop(im, title, u0, v0, u1, v1, step=step))

        cols = 2 if len(tiles) > 1 else 1
        rows = math.ceil(len(tiles) / cols)
        sheet = Image.new("RGB", (560 * cols, 420 * rows), (8, 10, 14))
        for i, tile in enumerate(tiles):
            sheet.paste(tile, ((i % cols) * 560, (i // cols) * 420))
        os.makedirs(os.path.dirname(os.path.abspath(args.grid_out)), exist_ok=True)
        sheet.save(args.grid_out, quality=93)
        print(f"MICROGRID_SAVED: {args.grid_out}")


if __name__ == "__main__":
    main()
