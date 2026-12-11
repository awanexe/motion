"""Animasi Horor 2D environment checker and auto-setup helper (.venv).

Checks Python, numpy, Pillow (PIL), playwright, ffmpeg/ffprobe, Chromium,
and optional YouTube story transcript helpers (youtube-transcript-api / yt-dlp).
Usage:
  python check_env.py [--install]
"""
import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKFLOW_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "..", ".."))
VENV_DIR = os.path.join(WORKFLOW_ROOT, ".venv")


def get_venv_python():
    if os.name == "nt":
        return os.path.join(VENV_DIR, "Scripts", "python.exe")
    return os.path.join(VENV_DIR, "bin", "python")


def get_ram_gb():
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return round(stat.ullTotalPhys / (1024 ** 3), 1)
    except Exception:
        pass
    return 8.0


def check_py_modules(python_bin):
    code = (
        "import importlib.util, json; "
        "print(json.dumps({"
        "'numpy': bool(importlib.util.find_spec('numpy')), "
        "'PIL': bool(importlib.util.find_spec('PIL')), "
        "'playwright': bool(importlib.util.find_spec('playwright'))"
        "}))"
    )
    try:
        out = subprocess.check_output([python_bin, "-c", code], text=True, stderr=subprocess.DEVNULL)
        return json.loads(out.strip())
    except Exception:
        return {"numpy": False, "PIL": False, "playwright": False}


def pick_active_python():
    venv_py = get_venv_python()
    if os.path.exists(venv_py):
        mods = check_py_modules(venv_py)
        if all(mods.values()):
            return venv_py, mods
    sys_mods = check_py_modules(sys.executable)
    if all(sys_mods.values()):
        return sys.executable, sys_mods
    if os.path.exists(venv_py):
        return venv_py, check_py_modules(venv_py)
    return sys.executable, sys_mods


def check_story_tools(python_bin):
    code = (
        "import importlib.util, json; "
        "print(json.dumps({"
        "'youtube_transcript_api': bool(importlib.util.find_spec('youtube_transcript_api')), "
        "'yt_dlp': bool(importlib.util.find_spec('yt_dlp'))"
        "}))"
    )
    try:
        out = subprocess.check_output([python_bin, "-c", code], text=True, stderr=subprocess.DEVNULL)
        res = json.loads(out.strip())
    except Exception:
        res = {"youtube_transcript_api": False, "yt_dlp": False}
    res["yt_dlp_cli"] = bool(shutil.which("yt-dlp"))
    return res


def install_local_venv():
    venv_py = get_venv_python()
    if not os.path.exists(venv_py):
        subprocess.run([sys.executable, "-m", "venv", VENV_DIR], check=True)
    subprocess.run([venv_py, "-m", "pip", "install", "--quiet", "--upgrade", "pip"], check=False)
    subprocess.run([venv_py, "-m", "pip", "install", "--quiet", "numpy", "pillow", "playwright"], check=True)
    subprocess.run([venv_py, "-m", "pip", "install", "--quiet", "youtube-transcript-api", "truststore"], check=False)
    subprocess.run([venv_py, "-m", "playwright", "install", "chromium"], check=True)
    return venv_py


def main():
    ap = argparse.ArgumentParser(description="Check Animasi Horor 2D runtime prerequisites.")
    ap.add_argument("--install", action="store_true", help="Create local .venv and install missing packages.")
    args = ap.parse_args()

    py_bin, mods = pick_active_python()
    if args.install and not all(mods.values()):
        py_bin = install_local_venv()
        mods = check_py_modules(py_bin)

    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    missing = [f"python:{k}" for k, ok in mods.items() if not ok]
    if not ffmpeg_path or not ffprobe_path:
        missing.append("ffmpeg")

    story_tools = check_story_tools(py_bin)
    report = {
        "os": platform.system(),
        "python_bin": py_bin,
        "python_version": platform.python_version(),
        "modules": mods,
        "story_tools": story_tools,
        "ffmpeg_ok": bool(ffmpeg_path and ffprobe_path),
        "ffmpeg_path": ffmpeg_path or "",
        "ram_gb": get_ram_gb(),
        "cpu_count": os.cpu_count() or 4,
        "missing": missing,
        "ready": len(missing) == 0,
    }
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["ready"] else 1)


if __name__ == "__main__":
    main()
