"""Config-driven Cinema Horror V2 Audio Master & 30fps Lip-Sync Compiler.

Reads <episode_dir>/audio_plan.json and builds:
  - <episode_dir>/output/master_audio.wav (48kHz stereo, -14 LUFS, sidechain-ducked)
  - <episode_dir>/lipsync.json (30fps speaker + amplitude; IRONCLAD narrator amp == 0.0)
  - <episode_dir>/timeline_cues.json (exact millisecond timestamps of all dialogue turns & cues)

Usage:
  python build_horror_audio.py <episode_dir>
"""
import argparse
import json
import math
import os
import struct
import subprocess
import wave
import numpy as np

SR = 48000
FPS = 30

ROOM_FX = {
    "narrator": "equalizer=f=115:width_type=o:width=1.3:g=2.8,highpass=f=55,aecho=0.90:0.78:48|105:0.16|0.08",
    "hall":     "highpass=f=70,aecho=0.88:0.80:62|140:0.22|0.12",
    "prayer":   "highpass=f=65,equalizer=f=140:width_type=o:width=1.2:g=2.0,aecho=0.86:0.78:75|168:0.28|0.16",
    "porch":    "highpass=f=75,aecho=0.92:0.84:34:0.10",
    "warung":   "highpass=f=75,aecho=0.92:0.85:28:0.08",
    "outdoor":  "highpass=f=80,aecho=0.94:0.86:24:0.06",
    "dry":      "highpass=f=70",
}


def repair_wav_header(path: str):
    if not path.lower().endswith(".wav") or not os.path.isfile(path):
        return
    try:
        with open(path, "r+b") as f:
            riff = f.read(12)
            if len(riff) < 12 or riff[:4] != b"RIFF" or riff[8:12] != b"WAVE":
                return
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
                    return
                f.seek(pos + csz + (csz & 1))
    except OSError:
        pass


def load_48k_mono(path: str, tmp_dir: str) -> np.ndarray:
    repair_wav_header(path)
    tmp = os.path.join(tmp_dir, "_src48k.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", path, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", tmp, "-loglevel", "error"],
        check=True,
    )
    with wave.open(tmp, "rb") as wf:
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    os.remove(tmp)
    return raw


def save_mono(path: str, x: np.ndarray):
    pcm = (np.clip(x, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def fx_voice(seg: np.ndarray, filter_str: str, tmp_dir: str) -> np.ndarray:
    if not filter_str:
        return seg
    tin = os.path.join(tmp_dir, "_vfx_in.wav")
    tout = os.path.join(tmp_dir, "_vfx_out.wav")
    save_mono(tin, seg)
    subprocess.run(
        ["ffmpeg", "-y", "-i", tin, "-af", filter_str, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", tout, "-loglevel", "error"],
        check=True,
    )
    with wave.open(tout, "rb") as wf:
        out = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    os.remove(tin)
    os.remove(tout)
    return out


def trim_norm(seg: np.ndarray, target_rms: float = 0.158) -> np.ndarray:
    win = int(SR * 0.01)
    nw = len(seg) // win
    if nw > 0:
        rms = np.sqrt(np.mean(seg[: nw * win].reshape(nw, win) ** 2, axis=1))
        nz = np.where(rms > 0.011)[0]
        if len(nz) > 0:
            pad = int(0.04 * SR)
            i0 = max(0, int(nz[0] * win) - pad)
            i1 = min(len(seg), int((nz[-1] + 1) * win) + pad)
            seg = seg[i0:i1].copy()
    fl = min(int(0.012 * SR), len(seg) // 4)
    if fl > 1:
        r = np.linspace(0, 1, fl, dtype=np.float32)
        seg[:fl] *= r
        seg[-fl:] *= r[::-1]
    nw2 = len(seg) // (win * 2)
    if nw2 > 0:
        r2 = np.sqrt(np.mean(seg[: nw2 * win * 2].reshape(nw2, win * 2) ** 2, axis=1))
        act = r2[r2 > 0.016]
        cur = float(np.sqrt(np.mean(act ** 2))) if len(act) > 0 else 0.10
        if cur > 1e-5:
            seg = seg * min(target_rms / cur, 2.8)
            pk = float(np.max(np.abs(seg)))
            if pk > 0.92:
                seg *= 0.92 / pk
    return seg


def fast_bp(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    n = len(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(x)
    hp = 1.0 / np.sqrt(1.0 + (lo / np.maximum(f, 1.0)) ** 4)
    lp = 1.0 / np.sqrt(1.0 + (f / max(hi, 10.0)) ** 4)
    return np.fft.irfft(spec * hp * lp, n=n).astype(np.float32)


def add_stereo(L, R, t0, sig, gL, gR=None):
    if gR is None:
        gR = gL
    i0 = int(round(t0 * SR))
    if i0 >= len(L):
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    i1 = min(len(L), i0 + len(sig))
    L[i0:i1] += sig[: i1 - i0] * gL
    R[i0:i1] += sig[: i1 - i0] * gR


# ================================================================
# PROCEDURAL INDONESIAN CINEMA HORROR SYNTH LIBRARY
# ================================================================

def synth_heartbeat(intensity: float = 1.0) -> np.ndarray:
    dur = 0.55
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    f1 = 58.0 * np.exp(-t * 6.0) + 34.0
    b1 = np.sin(2 * np.pi * np.cumsum(f1) / SR) * np.exp(-t * 14.0) * np.minimum(1.0, t / 0.008)
    t2 = np.maximum(0.0, t - 0.175)
    m2 = (t >= 0.175).astype(np.float32)
    f2 = 52.0 * np.exp(-t2 * 7.0) + 30.0
    b2 = np.sin(2 * np.pi * np.cumsum(f2) / SR) * np.exp(-t2 * 16.0) * m2 * 0.82
    return ((b1 + b2) * 0.68 * intensity).astype(np.float32)


def synth_pelog_bell(freq: float, dur: float = 3.0) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    env = np.minimum(1.0, t / 0.008) * np.exp(-t * 1.15)
    vib = 1.0 + 0.004 * np.sin(2 * np.pi * 4.2 * t)
    s = (
        0.55 * np.sin(2 * np.pi * freq * vib * t)
        + 0.28 * np.sin(2 * np.pi * freq * 2.012 * t) * np.exp(-t * 1.4)
        + 0.16 * np.sin(2 * np.pi * freq * 2.985 * t) * np.exp(-t * 2.2)
        + 0.10 * np.sin(2 * np.pi * freq * 4.240 * t) * np.exp(-t * 3.5)
    )
    return (s * env * 0.24).astype(np.float32)


def synth_gong_stinger(rng, dur: float = 3.8, screech_gain: float = 0.44, pitch_mult: float = 1.0) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    pm = max(0.5, min(2.0, float(pitch_mult)))
    fsub = (110.0 * pm) * np.exp(-t * 3.2) + 32.0
    sub = np.sin(2 * np.pi * np.cumsum(fsub) / SR) * np.exp(-t * 0.95) * np.minimum(1.0, t / 0.010)
    gong = (
        0.40 * np.sin(2 * np.pi * 65.4 * pm * t) * np.exp(-t * 0.7)
        + 0.35 * np.sin(2 * np.pi * 102.0 * pm * t + 0.6 * np.sin(t * 9.0)) * np.exp(-t * 0.95)
        + 0.25 * np.sin(2 * np.pi * 158.0 * pm * t) * np.exp(-t * 1.3)
        + 0.18 * np.sin(2 * np.pi * 244.0 * pm * t) * np.exp(-t * 1.9)
    ) * np.minimum(1.0, t / 0.015)
    s_env = np.minimum(1.0, t / 0.10) * np.exp(-t * 0.85)
    bow = (
        0.38 * np.sin(2 * np.pi * 830.6 * pm * t + 2.6 * np.sin(t * 8.2))
        + 0.38 * np.sin(2 * np.pi * 880.0 * pm * t + 2.1 * np.sin(t * 7.1))
        + 0.28 * np.sin(2 * np.pi * 1318.5 * pm * t)
    ) * s_env
    impact = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 90, 3200) * np.exp(-t * 4.5) * 0.48
    return np.tanh((0.68 * sub + 0.45 * gong + screech_gain * bow + impact) * 1.15).astype(np.float32)


def synth_cold_chill_sting(rng, dur: float = 2.6) -> np.ndarray:
    """Eerie icy sting for supernatural cold touch: bowed waterphone slide + frozen shimmer + soft sub chill."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    # Soft deep chill sub sweep (no harsh slam)
    f_sub = 74.0 * np.exp(-t * 1.6) + 34.0
    sub = np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * np.minimum(1.0, t / 0.04) * np.exp(-t * 1.35) * 0.56
    # Bowed waterphone metallic pitch bend (spooky glass/bronze rod glide)
    wp_f1 = 1180.0 - 240.0 * np.sin(np.pi * np.clip(t / dur, 0, 1)) + 18.0 * np.sin(2 * np.pi * 6.2 * t)
    wp_f2 = 1795.0 + 190.0 * (t / dur) + 14.0 * np.sin(2 * np.pi * 5.1 * t)
    wp = (
        0.48 * np.sin(2 * np.pi * np.cumsum(wp_f1) / SR)
        + 0.32 * np.sin(2 * np.pi * np.cumsum(wp_f2) / SR)
        + 0.20 * np.sin(2 * np.pi * np.cumsum(wp_f1 * 1.498) / SR)
    ) * np.minimum(1.0, t / 0.06) * np.exp(-t * 1.05) * 0.34
    # Sudden icy breath rush (skin-crawling high air hiss)
    icy_air = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 1800, 6200) * np.minimum(1.0, t / 0.03) * np.exp(-t * 2.4) * 0.46
    return np.tanh((sub + wp + icy_air) * 1.15).astype(np.float32)


def synth_mirror_violin_screech(rng, dur: float = 3.0) -> np.ndarray:
    """Psycho/Insidious dissonant bowed violin cluster rip + sharp ceramic thump for sudden mirror/reflection reveals."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    # Sharp tight chest impact (punchy mid-low transient, distinct from a bell/gong)
    f_hit = 148.0 * np.exp(-t * 9.5) + 42.0
    hit = np.sin(2 * np.pi * np.cumsum(f_hit) / SR) * np.exp(-t * 4.2) * np.minimum(1.0, t / 0.004) * 0.85
    crack = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 450, 4800) * np.exp(-t * 13.0) * 0.62
    # Dissonant bowed string cluster (minor-second + tritone screech with sawtooth rosin grit)
    freqs = [740.0, 784.0, 1108.7, 1174.7, 1568.0]
    strings = np.zeros_like(t)
    for idx, f0 in enumerate(freqs):
        # Pitch glides slightly sharp then drops ominously
        f_inst = f0 * (1.0 + 0.035 * np.exp(-t * 3.5) - 0.045 * (t / dur) + 0.012 * np.sin(2 * np.pi * (8.5 + idx * 1.7) * t))
        ph = 2 * np.pi * np.cumsum(f_inst) / SR
        # Sawtooth-like bowed harmonic stack
        saw = 0.55 * np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph) + 0.10 * np.sin(4 * ph)
        strings += saw * (0.24 if idx < 3 else 0.16)
    s_env = np.minimum(1.0, t / 0.018) * np.exp(-t * 1.15)
    rosin = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 1400, 5400) * s_env * 0.28
    # Subtle short metallic echo tail
    raw = hit + crack + (strings + rosin) * s_env * 0.78
    d1 = int(0.11 * SR)
    echo = raw.copy()
    echo[d1:] += raw[:-d1] * 0.30
    return np.tanh(echo * 1.25).astype(np.float32)


def synth_jumpscare_slam(rng, dur: float = 3.8) -> np.ndarray:
    """Triple-layer Conjuring/Pengabdi-Setan climax jumpscare: 0.18s reverse suction -> distorted brass braaam + slammed sub detonation + banshee string shriek."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    hit_t = 0.18
    # Layer 0: 0.18s violent reverse air suction leading straight into the slam
    m_pre = t < hit_t
    u_pre = np.clip(t / hit_t, 0.0, 1.0)
    suck = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 280, 4600) * (u_pre ** 2.6) * m_pre * 0.65

    # Post-impact time
    dt = np.maximum(0.0, t - hit_t)
    m_post = (t >= hit_t).astype(np.float32)

    # Layer 1: Massive saturated sub-bass + iron door slam (audible on phone speakers!)
    f_sub = 135.0 * np.exp(-dt * 6.5) + 28.0
    sub = np.tanh(np.sin(2 * np.pi * np.cumsum(f_sub) / SR) * 2.2) * np.exp(-dt * 1.15) * np.minimum(1.0, dt / 0.003) * m_post * 0.88
    door = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 120, 3800) * np.exp(-dt * 9.0) * m_post * 0.82

    # Layer 2: Distorted dark horror brass BRAAAM (low sawtooth chord with grit)
    braam = np.zeros_like(t)
    for bf in (55.0, 58.27, 110.0, 116.54, 164.81):
        ph = 2 * np.pi * bf * dt + 0.35 * np.sin(2 * np.pi * 6.5 * dt)
        braam += (0.50 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.20 * np.sin(3 * ph)) * 0.22
    braam = np.tanh(braam * 2.4) * np.minimum(1.0, dt / 0.012) * np.exp(-dt * 0.88) * m_post * 0.62

    # Layer 3: Banshee metallic screech + falling pitch terror shriek
    f_sh1 = 1480.0 * np.exp(-dt * 0.55) + 620.0 + 35.0 * np.sin(2 * np.pi * 15.0 * dt)
    f_sh2 = 1568.0 * np.exp(-dt * 0.45) + 659.0 + 28.0 * np.sin(2 * np.pi * 13.0 * dt)
    shriek = (
        0.48 * np.sin(2 * np.pi * np.cumsum(f_sh1) / SR)
        + 0.48 * np.sin(2 * np.pi * np.cumsum(f_sh2) / SR)
        + 0.28 * fast_bp(rng.standard_normal(len(t)).astype(np.float32), 1800, 6000)
    ) * np.minimum(1.0, dt / 0.008) * np.exp(-dt * 1.25) * m_post * 0.56

    raw = suck + sub + door + braam + shriek
    # Haunting hall slapback echo
    d1, d2 = int(0.16 * SR), int(0.37 * SR)
    out = raw.copy()
    out[d1:] += raw[:-d1] * 0.34
    out[d2:] += raw[:-d2] * 0.18
    return np.tanh(out * 1.15).astype(np.float32)


def synth_sub_drop_boom(rng, dur: float = 3.6) -> np.ndarray:
    """Heavy dark cinema trailer bass drop + hollow wood door thud + grim low cello sustain for cliffhanger endings."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    f_drop = 92.0 * np.exp(-t * 2.1) + 27.5
    sub = np.tanh(np.sin(2 * np.pi * np.cumsum(f_drop) / SR) * 1.7) * np.minimum(1.0, t / 0.005) * np.exp(-t * 0.72) * 0.85
    thud = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 70, 520) * np.exp(-t * 8.5) * 0.75
    # Dark cello fifth + minor-second sustain
    cello = (
        0.45 * np.sin(2 * np.pi * 65.41 * t)
        + 0.32 * np.sin(2 * np.pi * 98.00 * t)
        + 0.26 * np.sin(2 * np.pi * 103.83 * t + 0.5 * np.sin(t * 4.5))
    ) * np.minimum(1.0, t / 0.08) * np.exp(-t * 0.62) * 0.38
    return np.tanh((sub + thud + cello) * 1.1).astype(np.float32)


def synth_waterphone_eerie(rng, dur: float = 3.8) -> np.ndarray:
    """Creepy metallic waterphone glide for silent suspense / ghostly presence."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    u = t / max(dur, 0.2)
    env = np.sin(np.pi * u) ** 0.75
    f1 = 680.0 + 360.0 * np.sin(np.pi * u * 1.35) + 12.0 * np.sin(2 * np.pi * 5.4 * t)
    f2 = 1045.0 - 210.0 * np.cos(np.pi * u) + 16.0 * np.sin(2 * np.pi * 4.3 * t)
    f3 = 1920.0 + 260.0 * u
    rods = (
        0.45 * np.sin(2 * np.pi * np.cumsum(f1) / SR)
        + 0.35 * np.sin(2 * np.pi * np.cumsum(f2) / SR)
        + 0.20 * np.sin(2 * np.pi * np.cumsum(f3) / SR)
    )
    air = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 900, 3400) * 0.14
    return ((rods + air) * env * 0.34).astype(np.float32)


def synth_reverse_riser(rng, dur: float = 4.2) -> np.ndarray:
    """Accelerating dark metallic air-suck + low cello tremolo swell that cuts abruptly at peak for vacuum jumpscare setup."""
    t = np.arange(int(max(dur, 0.5) * SR), dtype=np.float32) / SR
    u = t / max(dur, 0.5)
    # Steep exponential crescendo with razor-sharp cutoff at end
    env = (u ** 2.1) * np.clip((dur - t) / 0.035, 0.0, 1.0)
    # Rising band-swept metallic noise (like reverse cymbal + wind tunnel)
    n_lo = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 200, 1200) * (1.0 - 0.4 * u)
    n_hi = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 1400, 6200) * (u ** 1.3)
    # Accelerating dark tremolo pulse (4 Hz -> 18 Hz)
    trem_f = 4.0 + 14.0 * (u ** 1.6)
    trem = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(trem_f) / SR)
    # Rising dissonant dark sub/cello pressure
    f1 = 73.4 * (2.0 ** (u * 0.45))
    f2 = 77.8 * (2.0 ** (u * 0.52))
    drone = (0.55 * np.sin(2 * np.pi * np.cumsum(f1) / SR) + 0.45 * np.sin(2 * np.pi * np.cumsum(f2) / SR)) * trem
    return np.tanh(((n_lo * 0.45 + n_hi * 0.55 + drone * 0.72) * env) * 1.15).astype(np.float32)


def synth_binaural_whisper(rng, dur: float = 2.6) -> tuple[np.ndarray, np.ndarray]:
    """Creepy stereo-sweeping ghostly breath whisper (sweeps Left -> Right across headphones)."""
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    u = t / max(dur, 0.2)
    # Two eerie breath syllables ("Raaa... niii..." breath texture)
    env = (
        np.exp(-((u - 0.30) / 0.17) ** 2) * 0.92
        + np.exp(-((u - 0.70) / 0.19) ** 2) * 1.0
    )
    noise = rng.standard_normal(len(t)).astype(np.float32)
    f1 = fast_bp(noise, 550, 1050) * 0.55
    f2 = fast_bp(noise, 1450, 2400) * 0.45
    f3 = fast_bp(noise, 2900, 4800) * 0.32
    trem = 0.65 + 0.35 * np.sin(2 * np.pi * 9.5 * t + 1.2 * np.sin(t * 3.1))
    mono = (f1 + f2 + f3) * env * trem * 0.52
    # Smooth stereo pan from Left to Right
    panR = np.clip(0.15 + 0.75 * u, 0.0, 1.0)
    panL = np.sqrt(1.0 - panR * panR)
    panR = np.sqrt(panR)
    return (mono * panL).astype(np.float32), (mono * panR).astype(np.float32)


def synth_tension_riser(rng, dur: float = 5.0) -> np.ndarray:
    t = np.arange(int(max(dur, 0.5) * SR), dtype=np.float32) / SR
    u = t / max(dur, 0.5)
    env = (u ** 1.4) * np.clip((dur - t) / 0.12, 0.0, 1.0)
    f1 = 440.0 * (2.0 ** (u * 0.85))
    f2 = 466.16 * (2.0 ** (u * 0.92))
    ph1 = 2 * np.pi * np.cumsum(f1) / SR
    ph2 = 2 * np.pi * np.cumsum(f2) / SR
    bow = (
        0.42 * np.sin(ph1 + 1.8 * np.sin(t * 11.0))
        + 0.42 * np.sin(ph2 + 1.6 * np.sin(t * 12.5))
        + 0.25 * np.sin(2.01 * ph1)
    )
    whoosh = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 250, 3800) * 0.32
    return ((bow * 0.65 + whoosh) * env * 0.42).astype(np.float32)


def synth_child_giggle(rng) -> np.ndarray:
    dur = 1.65
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    out = np.zeros_like(t)
    for idx, (bt, f0) in enumerate([(0.05, 860.0), (0.34, 810.0), (0.62, 760.0), (0.94, 710.0)]):
        dt = t - bt
        m = (dt >= 0) & (dt < 0.24)
        tt = np.where(m, dt, 0.0)
        e = (np.maximum(0.0, np.sin(np.pi * np.clip(tt / 0.22, 0, 1))) ** 1.4) * m
        f_drop = f0 * (1.0 - 0.14 * (tt / 0.22))
        ph = 2 * np.pi * np.cumsum(f_drop) / SR
        v = (0.55 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * e
        breath = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 900, 3200) * e * 0.35
        out += (v + breath) * (0.9 - idx * 0.14)
    d1, d2 = int(0.18 * SR), int(0.36 * SR)
    echo = out.copy()
    echo[d1:] += out[:-d1] * 0.42
    echo[d2:] += out[:-d2] * 0.22
    return fast_bp(echo, 450.0, 3400.0) * 0.30


def synth_crash(rng) -> np.ndarray:
    dur = 1.3
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    thud = np.sin(2 * np.pi * 66.0 * np.exp(-t * 4.2) * t) * np.exp(-t * 8.0) * 0.92
    wood = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 150, 2600) * np.exp(-t * 10.5) * 0.72
    t2 = np.maximum(0.0, t - 0.19)
    clatter = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 320, 3400) * np.exp(-t2 * 15.0) * (t >= 0.19) * 0.50
    return (thud + wood + clatter).astype(np.float32)


def synth_thunder(rng, dur: float = 3.6) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    crack = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 180, 4200) * np.exp(-t * 7.5) * 0.92
    boom_f = 95.0 * np.exp(-t * 2.4) + 32.0
    boom = np.sin(2 * np.pi * np.cumsum(boom_f) / SR) * np.exp(-t * 1.15) * 0.72
    rumble_mod = 0.65 + 0.35 * np.sin(2 * np.pi * 2.7 * t + 0.8 * np.sin(t * 7.1))
    rumble = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 38, 220) * np.exp(-t * 0.85) * rumble_mod * 0.95
    return (crack + boom + rumble).astype(np.float32)


def synth_wood_rattle(rng) -> np.ndarray:
    dur = 0.68
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    scrape = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 340, 2100) * np.minimum(1.0, t / 0.03) * np.exp(-t * 5.2) * 0.45
    t2 = np.maximum(0.0, t - 0.18)
    knock = (
        np.sin(2 * np.pi * 165.0 * np.exp(-t2 * 12.0) * t2) * np.exp(-t2 * 22.0)
        + fast_bp(rng.standard_normal(len(t)).astype(np.float32), 220, 1800) * np.exp(-t2 * 18.0) * 0.55
    ) * (t >= 0.18)
    return (scrape + knock * 0.78).astype(np.float32)


def synth_creak(rng, dur: float = 1.45, f_start: float = 520.0, f_end: float = 650.0) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    out = np.zeros_like(t)
    for st, d, f0, f1 in [(0.05, dur * 0.40, f_start, f_end), (dur * 0.52, dur * 0.40, f_end * 0.92, f_start * 0.86)]:
        dt = t - st
        m = (dt >= 0) & (dt < d)
        tt = np.where(m, dt, 0.0)
        u = np.clip(tt / max(d, 0.05), 0.0, 1.0)
        e = (np.maximum(0.0, np.sin(np.pi * u)) ** 0.85) * m
        freq = f0 + (f1 - f0) * u + 22.0 * np.sin(2 * np.pi * 18.0 * tt)
        ph = 2 * np.pi * np.cumsum(freq) / SR
        squeak = (0.50 * np.sin(ph) + 0.35 * np.sin(2.03 * ph) + 0.22 * np.sin(3.09 * ph)) * e
        grit = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 900, 3200) * e * 0.18
        out += squeak + grit
    return fast_bp(out, 340.0, 3400.0) * 0.25


def synth_footsteps(rng, count: int = 4, step_gap: float = 0.62) -> np.ndarray:
    dur = count * step_gap + 0.5
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    out = np.zeros_like(t)
    for i in range(count):
        st = 0.05 + i * step_gap
        dt = t - st
        m = (dt >= 0) & (dt < 0.25)
        tt = np.where(m, dt, 0.0)
        thud = np.sin(2 * np.pi * 82.0 * np.exp(-tt * 14.0) * tt) * np.exp(-tt * 18.0) * m
        creak = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 260, 1400) * np.exp(-tt * 16.0) * m * 0.35
        out += (thud * 0.72 + creak) * (0.85 + 0.15 * (i % 2))
    return out.astype(np.float32)


def synth_crickets(rng, dur: float = 8.0) -> np.ndarray:
    t = np.arange(int(max(dur, 0.5) * SR), dtype=np.float32) / SR
    pulse = np.maximum(0.0, np.sin(2 * np.pi * 3.1 * t)) ** 4 * (0.5 + 0.5 * np.sin(2 * np.pi * 24.0 * t))
    sig = (0.65 * np.sin(2 * np.pi * 4180.0 * t) + 0.35 * np.sin(2 * np.pi * 4240.0 * t)) * pulse
    env = np.minimum(1.0, t / 0.8) * np.clip((dur - t) / 0.8, 0.0, 1.0)
    return (sig * env * 0.038).astype(np.float32)


def synth_motorbike(rng, dur: float = 9.0, brake_t: float = 3.1, rev_t: float = 7.3) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    rpm = np.full_like(t, 42.0)
    m_idle = (t >= brake_t) & (t < rev_t)
    rpm[m_idle] = 26.0 + 3.0 * np.sin(2 * np.pi * 1.4 * t[m_idle])
    m_rev = t >= rev_t
    rt = t[m_rev] - rev_t
    rpm[m_rev] = 30.0 + 68.0 * np.clip(rt / 1.1, 0.0, 1.0) - 18.0 * np.clip((rt - 1.4) / 1.2, 0.0, 1.0)
    ph = 2 * np.pi * np.cumsum(rpm) / SR
    putter = 0.52 * np.sin(ph) + 0.34 * np.sin(2 * ph) + 0.22 * np.sin(3 * ph) + 0.14 * np.sin(4 * ph)
    chug = 0.65 + 0.35 * np.sin(ph * 0.5)
    exhaust = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 90, 620) * (0.14 + 0.16 * (rpm / 90.0))
    env = np.minimum(1.0, t / 0.55) * np.clip((dur - t) / 0.9, 0.0, 1.0)
    gain = np.where(m_rev, 0.42, np.where(m_idle, 0.16, 0.26))
    return fast_bp((putter * chug + exhaust) * gain * env, 55.0, 950.0).astype(np.float32)


def synth_whisper_whoosh(rng, dur: float = 1.8) -> np.ndarray:
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    u = t / max(dur, 0.2)
    env = (np.sin(np.pi * u) ** 1.3)
    breath = fast_bp(rng.standard_normal(len(t)).astype(np.float32), 650, 3600)
    mod = 0.55 + 0.45 * np.sin(2 * np.pi * 6.5 * t + 1.5 * np.sin(t * 2.2))
    return (breath * env * mod * 0.36).astype(np.float32)


def synth_sfx(kind: str, rng, params: dict):
    if kind == "gong_stinger":
        return synth_gong_stinger(
            rng,
            float(params.get("dur", 3.8)),
            float(params.get("screech", 0.44)),
            float(params.get("pitch_mult", 1.0)),
        )
    if kind == "cold_chill_sting":
        return synth_cold_chill_sting(rng, float(params.get("dur", 2.6)))
    if kind == "mirror_violin_screech":
        return synth_mirror_violin_screech(rng, float(params.get("dur", 3.0)))
    if kind == "jumpscare_slam":
        return synth_jumpscare_slam(rng, float(params.get("dur", 3.8)))
    if kind == "sub_drop_boom":
        return synth_sub_drop_boom(rng, float(params.get("dur", 3.6)))
    if kind == "waterphone_eerie":
        return synth_waterphone_eerie(rng, float(params.get("dur", 3.8)))
    if kind == "reverse_riser":
        return synth_reverse_riser(rng, float(params.get("dur", 4.2)))
    if kind == "binaural_whisper":
        return synth_binaural_whisper(rng, float(params.get("dur", 2.6)))
    if kind == "tension_riser":
        return synth_tension_riser(rng, float(params.get("dur", 5.0)))
    if kind == "child_giggle":
        return synth_child_giggle(rng)
    if kind == "crash":
        return synth_crash(rng)
    if kind == "thunder":
        return synth_thunder(rng, float(params.get("dur", 3.6)))
    if kind == "wood_rattle":
        return synth_wood_rattle(rng)
    if kind in ("swing_creak", "door_creak"):
        return synth_creak(rng, float(params.get("dur", 1.45)), float(params.get("f0", 520.0)), float(params.get("f1", 650.0)))
    if kind == "footsteps":
        return synth_footsteps(rng, int(params.get("count", 4)), float(params.get("gap", 0.62)))
    if kind == "crickets":
        return synth_crickets(rng, float(params.get("dur", 8.0)))
    if kind == "motorbike":
        return synth_motorbike(rng, float(params.get("dur", 9.0)), float(params.get("brake_t", 3.1)), float(params.get("rev_t", 7.3)))
    if kind == "whisper_whoosh":
        return synth_whisper_whoosh(rng, float(params.get("dur", 1.8)))
    raise ValueError(f"Unknown SFX kind: {kind}")


def main():
    ap = argparse.ArgumentParser(description="Build Cinema Horror V2 master audio & 30fps lipsync.json.")
    ap.add_argument("project_dir")
    args = ap.parse_args()

    proj = os.path.abspath(args.project_dir)
    assets_dir = os.path.join(proj, "assets")
    out_dir = os.path.join(proj, "output")
    os.makedirs(out_dir, exist_ok=True)

    plan_path = os.path.join(proj, "audio_plan.json")
    plan = json.load(open(plan_path, encoding="utf-8-sig"))

    # 1. Load source voice tracks (48kHz mono, WAV headers auto-repaired!)
    tracks = {}
    for key, rel_path in plan["sources"].items():
        full_p = rel_path if os.path.isabs(rel_path) else os.path.join(assets_dir, rel_path)
        tracks[key] = load_48k_mono(full_p, out_dir)

    # 2. Slice, normalize, apply room acoustics, and assemble chronological VO sequence
    vo_chunks = []
    cur_t = 0.0
    turns = []

    def push_sil(sec: float):
        nonlocal cur_t
        n = int(round(max(0.0, sec) * SR))
        if n > 0:
            vo_chunks.append(np.zeros(n, dtype=np.float32))
            cur_t += n / SR

    for item in plan["sequence"]:
        push_sil(float(item.get("gap_before", 0.0)))
        src = tracks[item["source"]]
        s0 = int(round(float(item["src_start"]) * SR))
        s1 = int(round(float(item["src_end"]) * SR)) if item.get("src_end") is not None else len(src)
        seg = src[max(0, s0):min(len(src), s1)].copy()
        seg = trim_norm(seg, float(item.get("target_rms", 0.158)))
        room = item.get("room", "narrator" if item["speaker"] == "narrator" else "hall")
        fx_str = ROOM_FX.get(room, room)
        seg = fx_voice(seg, fx_str, out_dir)
        t0 = cur_t
        vo_chunks.append(seg)
        cur_t += len(seg) / SR
        turns.append({
            "id": item["id"],
            "scene": item.get("scene", ""),
            "speaker": item["speaker"],
            "start": round(t0, 3),
            "end": round(cur_t, 3),
            "text": item.get("text", ""),
        })

    push_sil(float(plan.get("tail_silence", 4.0)))
    vo = np.concatenate(vo_chunks) if vo_chunks else np.zeros(SR * 5, dtype=np.float32)
    dur = len(vo) / SR
    tmap = {x["id"]: x for x in turns}

    # Resolve symbolic anchors ("turn_id:start+offset" or "turn_id:end+offset" or float seconds)
    def resolve_time(val) -> float:
        if isinstance(val, (int, float)):
            return float(val)
        s = str(val).strip()
        if s == "END":
            return dur
        offset = 0.0
        if "+" in s:
            s, off_s = s.split("+", 1)
            offset = float(off_s)
        elif "-" in s and ":" in s:
            s, off_s = s.rsplit("-", 1)
            offset = -float(off_s)
        if ":" in s:
            tid, edge = s.split(":", 1)
            return float(tmap[tid][edge]) + offset
        return float(s) + offset

    named_cues = {}
    for k, v in plan.get("cues", {}).items():
        named_cues[k] = round(resolve_time(v), 3)

    # 3. Build 30fps lipsync.json (IRONCLAD: narrator ALWAYS amp == 0.0!)
    n_frames = int(math.ceil(dur * FPS))
    spk_f = ["none"] * n_frames
    amp_f = [0.0] * n_frames
    for tm in turns:
        for f in range(max(0, int(tm["start"] * FPS)), min(n_frames, int(math.ceil(tm["end"] * FPS)))):
            spk_f[f] = tm["speaker"]

    ws = int(SR / FPS)
    raw_rms = np.zeros(n_frames, dtype=np.float32)
    for f in range(n_frames):
        i0 = f * ws
        i1 = min(len(vo), i0 + ws)
        if i1 > i0:
            raw_rms[f] = float(np.sqrt(np.mean(vo[i0:i1] ** 2)))

    speakers = sorted({tm["speaker"] for tm in turns if tm["speaker"] not in ("none", "narrator")})
    for sp in speakers:
        idxs = [f for f in range(n_frames) if spk_f[f] == sp]
        if not idxs:
            continue
        p95 = float(np.percentile(raw_rms[idxs], 95))
        sc = max(p95, 0.06)
        for f in idxs:
            amp_f[f] = round(min(1.0, max(0.0, (float(raw_rms[f]) - 0.012) / (sc - 0.012))), 3)

    assert sum(1 for f in range(n_frames) if spk_f[f] == "narrator" and amp_f[f] != 0.0) == 0

    with open(os.path.join(proj, "lipsync.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": FPS, "frames": n_frames, "speaker": spk_f, "amp": amp_f}, fh)
    with open(os.path.join(proj, "timeline_cues.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": FPS, "duration": round(dur, 3), "frames": n_frames, "cues": named_cues, "turns": turns}, fh, indent=2, ensure_ascii=False)

    # 4. Compose Continuous Heart-Pounding Horror Score + SFX
    rng = np.random.default_rng(int(plan.get("seed", 666)))
    n = len(vo)
    t = np.arange(n, dtype=np.float32) / SR
    bedL = np.zeros(n, dtype=np.float32)
    bedR = np.zeros(n, dtype=np.float32)

    score_cfg = plan.get("score", {})
    t_dread = resolve_time(score_cfg.get("dread_start", 2.0))
    t_pelog = resolve_time(score_cfg.get("pelog_start", t_dread + 1.0))

    # Ambient haunted wind draft
    bedL += fast_bp(rng.standard_normal(n).astype(np.float32), 150, 1350) * 0.036
    bedR += fast_bp(rng.standard_normal(n).astype(np.float32), 175, 1280) * 0.036

    # Oppressive minor-second cello/sub drone
    dread = np.clip((t - t_dread) / 0.8, 0.0, 1.0) * (1.0 - 0.65 * np.clip((t - (dur - 2.6)) / 2.6, 0.0, 1.0))
    trem = 0.78 + 0.22 * np.sin(2 * np.pi * 5.8 * t)
    bedL += (0.58 * np.sin(2 * np.pi * 43.65 * t) + 0.34 * np.sin(2 * np.pi * 73.42 * t) + 0.24 * np.sin(2 * np.pi * 77.78 * t) * trem) * dread * 0.095
    bedR += (0.58 * np.sin(2 * np.pi * 44.05 * t) + 0.34 * np.sin(2 * np.pi * 73.85 * t) + 0.24 * np.sin(2 * np.pi * 78.20 * t) * trem) * dread * 0.095

    # High ghostly string shimmer
    hi_m = np.clip((t - t_pelog) / 2.0, 0.0, 1.0) * (1.0 - np.clip((t - (dur - 2.4)) / 2.4, 0.0, 1.0))
    hi_shimmer = (0.50 * np.sin(2 * np.pi * 622.25 * t + 1.2 * np.sin(t * 4.5)) + 0.45 * np.sin(2 * np.pi * 659.25 * t + 1.0 * np.sin(t * 3.9))) * hi_m * 0.022
    bedL += hi_shimmer * 0.85
    bedR += hi_shimmer * 1.15

    # Progressive Heartbeat Zones
    hb_zones = []
    for z in score_cfg.get("heartbeat_zones", []):
        hb_zones.append((
            resolve_time(z["start"]),
            resolve_time(z["end"]),
            float(z.get("bpm_start", 78.0)),
            float(z.get("bpm_end", z.get("bpm_start", 78.0))),
            float(z.get("amp_start", 0.55)),
            float(z.get("amp_end", z.get("amp_start", 0.55))),
        ))
    if not hb_zones:
        hb_zones = [(t_dread + 0.8, dur - 2.6, 74.0, 114.0, 0.52, 0.88)]

    hb_t = min(z[0] for z in hb_zones)
    hb_end_max = max(z[1] for z in hb_zones)
    while hb_t < min(dur - 2.4, hb_end_max):
        bpm, amp = 76.0, 0.52
        in_any = False
        for zs, ze, b0, b1, a0, a1 in hb_zones:
            if zs <= hb_t < ze:
                prog = (hb_t - zs) / max(ze - zs, 0.1)
                bpm = b0 + (b1 - b0) * prog
                amp = a0 + (a1 - a0) * prog
                in_any = True
                break
        if in_any:
            add_stereo(bedL, bedR, hb_t, synth_heartbeat(amp), 0.72, 0.72)
        hb_t += 60.0 / max(bpm, 40.0)

    # Haunting Indonesian Pelog Metallophone Ostinato
    if score_cfg.get("pelog_enabled", True):
        pelog_seq = [293.66, 311.13, 392.00, 311.13, 440.00, 466.16, 392.00, 311.13, 293.66, 233.08, 293.66, 311.13]
        deep_from = resolve_time(score_cfg["pelog_deep_from"]) if "pelog_deep_from" in score_cfg else dur
        note_t = t_pelog + 0.35
        ni = 0
        while note_t < dur - 2.8:
            nf = pelog_seq[ni % len(pelog_seq)] * (0.5 if note_t >= deep_from else 1.0)
            bn = synth_pelog_bell(nf, dur=2.8)
            gL = 0.54 if ni % 2 == 0 else 0.34
            gR = 0.34 if ni % 2 == 0 else 0.54
            add_stereo(bedL, bedR, note_t, bn, gL, gR)
            note_t += 0.82
            ni += 1

    # Pre-jumpscare vacuum silence drops (cut music/drone/heartbeat dead right before a major scare!)
    for drop in score_cfg.get("silence_drops", []):
        ds = resolve_time(drop["start"])
        de = resolve_time(drop["end"])
        floor = float(drop.get("floor", 0.04))
        if de > ds:
            fade = min(0.06, (de - ds) * 0.25)
            d_in = np.clip((t - ds) / max(fade, 1e-4), 0.0, 1.0)
            d_out = np.clip((de - t) / max(fade, 1e-4), 0.0, 1.0)
            drop_mask = 1.0 - (1.0 - floor) * np.minimum(d_in, d_out) * ((t >= ds) & (t <= de))
            bedL *= drop_mask
            bedR *= drop_mask

    # Dedicated punchy SFX Bus (so shock stingers aren't crushed under VO sidechain ducking)
    sfxL = np.zeros(n, dtype=np.float32)
    sfxR = np.zeros(n, dtype=np.float32)
    PUNCH_TYPES = {
        "gong_stinger", "cold_chill_sting", "mirror_violin_screech",
        "jumpscare_slam", "sub_drop_boom", "crash", "thunder",
    }
    for ev in plan.get("sfx", []):
        et = resolve_time(ev["at"])
        sig = synth_sfx(ev["type"], rng, ev)
        gL = float(ev.get("gain_l", ev.get("gain", 0.88)))
        gR = float(ev.get("gain_r", ev.get("gain", 0.88)))
        tgtL, tgtR = (sfxL, sfxR) if ev["type"] in PUNCH_TYPES else (bedL, bedR)
        if isinstance(sig, tuple):
            add_stereo(tgtL, tgtR, et, sig[0], gL, 0.0)
            add_stereo(tgtL, tgtR, et, sig[1], 0.0, gR)
        else:
            add_stereo(tgtL, tgtR, et, sig, gL, gR)

    # Smart sidechain ducking (-5.5 dB on music bed under VO; gentle -2 dB on shock SFX bus)
    w50 = int(0.05 * SR)
    nw = n // w50
    vr = np.sqrt(np.mean(vo[: nw * w50].reshape(nw, w50) ** 2, axis=1))
    dw = np.where(vr > 0.014, 0.52, 1.0).astype(np.float32)
    sd = np.empty_like(dw)
    acc = 1.0
    for i in range(len(dw)):
        acc += (0.45 if dw[i] < acc else 0.16) * (float(dw[i]) - acc)
        sd[i] = acc
    duck = np.interp(np.arange(n), np.arange(nw) * w50, sd).astype(np.float32)
    sfx_duck = 0.78 + 0.22 * duck

    mixL = np.tanh(vo * 0.94 + bedL * duck * 0.94 + sfxL * sfx_duck * 0.96)
    mixR = np.tanh(vo * 0.94 + bedR * duck * 0.94 + sfxR * sfx_duck * 0.96)
    fi, fo = int(0.35 * SR), int(2.4 * SR)
    mixL[:fi] *= np.linspace(0, 1, fi)
    mixR[:fi] *= np.linspace(0, 1, fi)
    mixL[-fo:] *= np.linspace(1, 0, fo)
    mixR[-fo:] *= np.linspace(1, 0, fo)

    tmp_mix = os.path.join(out_dir, "_mix_raw.wav")
    inter = np.empty((n * 2,), dtype=np.int16)
    inter[0::2] = (np.clip(mixL, -0.98, 0.98) * 32767).astype(np.int16)
    inter[1::2] = (np.clip(mixR, -0.98, 0.98) * 32767).astype(np.int16)
    with wave.open(tmp_mix, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(inter.tobytes())

    out_wav = os.path.join(out_dir, "master_audio.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", tmp_mix, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ac", "2", "-ar", str(SR), "-sample_fmt", "s16", out_wav, "-loglevel", "error"],
        check=True,
    )
    os.remove(tmp_mix)
    print(f"MASTER_HORROR_AUDIO_READY: dur={dur:.2f}s ({n_frames} frames) -> {out_wav}")


if __name__ == "__main__":
    main()
