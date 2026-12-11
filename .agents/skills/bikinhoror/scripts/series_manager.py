"""Multi-Episode Story Series Manager for Animasi Horor 2D.

Manages persistent Series Bibles (output/series/<slug>/series_bible.json),
shared character/location visual consistency across episodes, cliffhanger handoffs,
and per-episode ratio/subtitle overrides (supporting BOTH 9:16 and 16:9).

Subcommands:
  init            Create a new horror series from a JSON blueprint file.
  status          List all series or inspect one series and its next pending episode.
  prepare-episode Prepare episode N folder and emit full locked Visual/Audio/Recap context.
  mark-episode    Update episode N status (planned | in_progress | done) and final MP4 path.

Usage:
  python series_manager.py init --root "<HOROR_ROOT>" --spec "<spec.json>"
  python series_manager.py status --root "<HOROR_ROOT>" [--slug "<slug>"]
  python series_manager.py prepare-episode --root "<HOROR_ROOT>" --slug "<slug>" --episode 1 --ratio 9:16 --subtitle off
  python series_manager.py mark-episode --root "<HOROR_ROOT>" --slug "<slug>" --episode 1 --status done --video "<mp4>" --duration 92.4
"""
import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


RATIO_SPECS = {
    "16:9": {
        "width": 1280,
        "height": 720,
        "target_duration_sec": [120, 240],
        "target_shots": [10, 18],
        "label": "Horizontal 16:9 (YouTube Reguler)",
    },
    "9:16": {
        "width": 720,
        "height": 1280,
        "target_duration_sec": [70, 105],
        "target_shots": [6, 10],
        "label": "Vertikal 9:16 (Shorts, Reels, TikTok)",
    },
}


def slugify(text: str) -> str:
    s = (text or "").lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:48] or "seri-horor"


def now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def get_series_root(root: str) -> str:
    return os.path.join(os.path.abspath(root), "output", "series")


def get_bible_path(root: str, slug: str) -> str:
    return os.path.join(get_series_root(root), slug, "series_bible.json")


def load_bible(root: str, slug: str) -> dict:
    bp = get_bible_path(root, slug)
    if not os.path.isfile(bp):
        raise FileNotFoundError(f"Series bible tidak ditemukan: {bp}")
    with open(bp, "r", encoding="utf-8") as f:
        return json.load(f)


def save_bible(root: str, slug: str, data: dict):
    bp = get_bible_path(root, slug)
    os.makedirs(os.path.dirname(bp), exist_ok=True)
    data["updated_at"] = now_iso()
    with open(bp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def check_em_dash(obj) -> list[str]:
    hits = []
    if isinstance(obj, str):
        if "\u2014" in obj or "\u2013" in obj:
            hits.append(obj[:80])
    elif isinstance(obj, dict):
        for v in obj.values():
            hits.extend(check_em_dash(v))
    elif isinstance(obj, list):
        for v in obj:
            hits.extend(check_em_dash(v))
    return hits


def cmd_init(args):
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)

    title = (spec.get("series_title") or "Serial Horor 2D").strip()
    slug = slugify(spec.get("series_slug") or title)
    ratio = spec.get("default_ratio", "16:9")
    if ratio not in RATIO_SPECS:
        raise ValueError(f"Rasio tidak valid: {ratio}. Pilih '16:9' atau '9:16'.")

    sdir = os.path.join(get_series_root(args.root), slug)
    os.makedirs(os.path.join(sdir, "source"), exist_ok=True)
    os.makedirs(os.path.join(sdir, "shared_refs"), exist_ok=True)
    os.makedirs(os.path.join(sdir, "episodes"), exist_ok=True)

    episodes = []
    for idx, ep in enumerate(spec.get("episodes") or [], start=1):
        ep_num = int(ep.get("episode_number") or idx)
        ep_title = (ep.get("title") or f"Episode {ep_num}").strip()
        ep_slug = f"ep{ep_num:02d}_{slugify(ep_title)}"
        episodes.append({
            "episode_number": ep_num,
            "episode_slug": ep_slug,
            "title": ep_title,
            "status": ep.get("status", "planned"),
            "ratio": ep.get("ratio", ratio),
            "subtitle_enabled": bool(ep.get("subtitle_enabled", spec.get("default_subtitle_enabled", False))),
            "recap_from_previous": (ep.get("recap_from_previous") or "").strip(),
            "opening_hook": (ep.get("opening_hook") or "").strip(),
            "story_beats": ep.get("story_beats") or [],
            "silent_dread_moment": (ep.get("silent_dread_moment") or "").strip(),
            "climax_or_jumpscare": (ep.get("climax_or_jumpscare") or "").strip(),
            "ending_cliffhanger": (ep.get("ending_cliffhanger") or "").strip(),
            "video_path": ep.get("video_path", ""),
            "duration_sec": float(ep.get("duration_sec", 0.0)),
            "updated_at": now_iso(),
        })

    if not episodes:
        raise ValueError("Daftar 'episodes' pada spec minimal berisi 1 episode.")

    bible = {
        "schema_version": "2.5",
        "series_slug": slug,
        "series_title": title,
        "logline": (spec.get("logline") or "").strip(),
        "default_ratio": ratio,
        "default_subtitle_enabled": bool(spec.get("default_subtitle_enabled", False)),
        "source_inspiration": spec.get("source_inspiration") or {
            "mode": "original_adaptation",
            "source_url": "",
            "source_title": "",
            "source_channel": "",
            "names_changed": True,
            "rewrite_note": "Adaptasi ulang 100 persen orisinal menjadi naskah drama animasi multi-cast.",
        },
        "visual_style": spec.get("visual_style") or {
            "preset": "Komik Horor Petromaks 2D",
            "prompt_style_anchor": (
                "2D Indonesian horror comic book animation still, bold clean hand-drawn dark ink outlines, "
                "cel-shaded moody atmospheric lighting, eerie dark teal and deep shadow palette, "
                "cinematic framing, NO text, NO speech bubbles, NO captions, NO watermarks"
            ),
            "palette": "Dark teal malam, bayangan tinta pekat, aksen lampu hangat kuning-amber hanya di area aman.",
        },
        "characters": spec.get("characters") or [],
        "locations": spec.get("locations") or [],
        "voice_cast": spec.get("voice_cast") or {
            "narrator": {"voice": "Algenib", "role": "Narator misteri malam (bass gelap, lambat, mencekam)"},
            "characters": {},
        },
        "episodes": episodes,
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }

    dash_hits = check_em_dash(bible)
    save_bible(args.root, slug, bible)
    out = {
        "status": "initialized",
        "series_slug": slug,
        "series_dir": sdir,
        "bible_path": get_bible_path(args.root, slug),
        "total_episodes": len(episodes),
        "default_ratio": ratio,
        "em_dash_warnings": dash_hits,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


def summarize_series(sdir: str, bible: dict) -> dict:
    eps = bible.get("episodes") or []
    done_eps = [e for e in eps if e.get("status") == "done"]
    next_ep = next((e for e in eps if e.get("status") != "done"), None)
    return {
        "series_slug": bible.get("series_slug"),
        "series_title": bible.get("series_title"),
        "series_dir": sdir,
        "default_ratio": bible.get("default_ratio"),
        "default_subtitle_enabled": bible.get("default_subtitle_enabled", False),
        "total_episodes": len(eps),
        "completed_episodes": len(done_eps),
        "next_episode": {
            "episode_number": next_ep["episode_number"],
            "title": next_ep["title"],
            "status": next_ep["status"],
        } if next_ep else None,
        "episodes": [
            {
                "episode_number": e["episode_number"],
                "title": e["title"],
                "status": e["status"],
                "ratio": e.get("ratio", bible.get("default_ratio")),
                "duration_sec": e.get("duration_sec", 0.0),
                "video_path": e.get("video_path", ""),
            }
            for e in eps
        ],
    }


def cmd_status(args):
    sroot = get_series_root(args.root)
    if args.slug:
        bible = load_bible(args.root, args.slug)
        sdir = os.path.join(sroot, args.slug)
        print(json.dumps(summarize_series(sdir, bible), indent=2, ensure_ascii=False))
        return

    items = []
    if os.path.isdir(sroot):
        for name in sorted(os.listdir(sroot)):
            bp = os.path.join(sroot, name, "series_bible.json")
            if os.path.isfile(bp):
                with open(bp, "r", encoding="utf-8") as f:
                    bible = json.load(f)
                items.append(summarize_series(os.path.join(sroot, name), bible))
    print(json.dumps({"series_count": len(items), "series": items}, indent=2, ensure_ascii=False))


def cmd_prepare_episode(args):
    bible = load_bible(args.root, args.slug)
    eps = bible.get("episodes") or []
    target = next((e for e in eps if int(e["episode_number"]) == int(args.episode)), None)
    if not target:
        raise ValueError(f"Episode {args.episode} tidak ditemukan pada seri '{args.slug}'.")

    ratio = args.ratio or target.get("ratio") or bible.get("default_ratio", "16:9")
    if ratio not in RATIO_SPECS:
        raise ValueError(f"Rasio tidak valid: {ratio}")
    rspec = RATIO_SPECS[ratio]

    if args.subtitle == "on":
        sub_enabled = True
    elif args.subtitle == "off":
        sub_enabled = False
    else:
        sub_enabled = bool(target.get("subtitle_enabled", bible.get("default_subtitle_enabled", False)))

    target["ratio"] = ratio
    target["subtitle_enabled"] = sub_enabled
    if target.get("status") == "planned":
        target["status"] = "in_progress"
    target["updated_at"] = now_iso()

    sdir = os.path.join(get_series_root(args.root), args.slug)
    ep_dir = os.path.join(sdir, "episodes", target["episode_slug"])
    os.makedirs(os.path.join(ep_dir, "assets"), exist_ok=True)
    os.makedirs(os.path.join(ep_dir, "preview"), exist_ok=True)
    os.makedirs(os.path.join(ep_dir, "output"), exist_ok=True)

    shared_dir = os.path.join(sdir, "shared_refs")
    shared_refs = []
    if os.path.isdir(shared_dir):
        for fn in sorted(os.listdir(shared_dir)):
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                shared_refs.append(os.path.join(shared_dir, fn))

    prev_ep = next((e for e in eps if int(e["episode_number"]) == int(args.episode) - 1), None)
    next_ep = next((e for e in eps if int(e["episode_number"]) == int(args.episode) + 1), None)

    save_bible(args.root, args.slug, bible)

    ctx = {
        "status": "episode_ready",
        "series_slug": bible["series_slug"],
        "series_title": bible["series_title"],
        "episode_number": target["episode_number"],
        "total_episodes": len(eps),
        "episode_title": target["title"],
        "ep_dir": ep_dir,
        "shared_refs_dir": shared_dir,
        "shared_refs": shared_refs,
        "episode_ratio": ratio,
        "width": rspec["width"],
        "height": rspec["height"],
        "subtitle_enabled": sub_enabled,
        "target_duration_sec": rspec["target_duration_sec"],
        "target_shots": rspec["target_shots"],
        "visual_style": bible.get("visual_style", {}),
        "characters": bible.get("characters", []),
        "locations": bible.get("locations", []),
        "voice_cast": bible.get("voice_cast", {}),
        "previous_episode_handoff": {
            "episode_number": prev_ep["episode_number"],
            "title": prev_ep["title"],
            "ending_cliffhanger": prev_ep.get("ending_cliffhanger", ""),
            "status": prev_ep.get("status", ""),
        } if prev_ep else None,
        "current_episode_brief": target,
        "next_episode_preview": {
            "episode_number": next_ep["episode_number"],
            "title": next_ep["title"],
            "opening_hook": next_ep.get("opening_hook", ""),
        } if next_ep else None,
    }
    print(json.dumps(ctx, indent=2, ensure_ascii=False))


def cmd_mark_episode(args):
    bible = load_bible(args.root, args.slug)
    eps = bible.get("episodes") or []
    target = next((e for e in eps if int(e["episode_number"]) == int(args.episode)), None)
    if not target:
        raise ValueError(f"Episode {args.episode} tidak ditemukan pada seri '{args.slug}'.")

    target["status"] = args.status
    if args.video:
        target["video_path"] = os.path.abspath(args.video)
    if args.duration is not None:
        target["duration_sec"] = round(float(args.duration), 2)
    if args.cliffhanger:
        target["ending_cliffhanger"] = args.cliffhanger.strip()
    target["updated_at"] = now_iso()

    # Auto-sync cliffhanger to next episode's recap hint if empty
    if args.cliffhanger:
        next_ep = next((e for e in eps if int(e["episode_number"]) == int(args.episode) + 1), None)
        if next_ep and not next_ep.get("recap_from_previous"):
            next_ep["recap_from_previous"] = args.cliffhanger.strip()

    save_bible(args.root, args.slug, bible)
    sdir = os.path.join(get_series_root(args.root), args.slug)
    print(json.dumps(summarize_series(sdir, bible), indent=2, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description="Manage multi-episode horror series for Animasi Horor 2D.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize a new horror series bible.")
    p_init.add_argument("--root", required=True, help="Workflow root folder (animasi-horor-2d).")
    p_init.add_argument("--spec", required=True, help="Path to series blueprint JSON file.")
    p_init.set_defaults(func=cmd_init)

    p_st = sub.add_parser("status", help="Show series status and next pending episode.")
    p_st.add_argument("--root", required=True, help="Workflow root folder (animasi-horor-2d).")
    p_st.add_argument("--slug", default="", help="Optional specific series slug.")
    p_st.set_defaults(func=cmd_status)

    p_prep = sub.add_parser("prepare-episode", help="Prepare episode folder and emit locked Series Bible context.")
    p_prep.add_argument("--root", required=True, help="Workflow root folder (animasi-horor-2d).")
    p_prep.add_argument("--slug", required=True, help="Series slug.")
    p_prep.add_argument("--episode", type=int, required=True, help="Episode number (1, 2, 3, ...).")
    p_prep.add_argument("--ratio", choices=["16:9", "9:16"], default=None, help="Confirmed ratio for this episode.")
    p_prep.add_argument("--subtitle", choices=["on", "off"], default=None, help="Confirmed subtitle flag for this episode.")
    p_prep.set_defaults(func=cmd_prepare_episode)

    p_mark = sub.add_parser("mark-episode", help="Mark episode status after render/delivery.")
    p_mark.add_argument("--root", required=True, help="Workflow root folder (animasi-horor-2d).")
    p_mark.add_argument("--slug", required=True, help="Series slug.")
    p_mark.add_argument("--episode", type=int, required=True, help="Episode number.")
    p_mark.add_argument("--status", choices=["planned", "in_progress", "done"], required=True)
    p_mark.add_argument("--video", default="", help="Final MP4 path.")
    p_mark.add_argument("--duration", type=float, default=None, help="Final duration in seconds.")
    p_mark.add_argument("--cliffhanger", default="", help="Optional updated cliffhanger summary.")
    p_mark.set_defaults(func=cmd_mark_episode)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
