"""
Synthesize crisp 44.1 kHz 16-bit mono WAV SFX clips for Nightcap Hive & Shadowcap Assassin:
- Sfx_FungalTargetLock.wav   (2D Hive select / zombie target lock ping)
- Sfx_FungalBurrowLaunch.wav (2D & 3D Hive launching assassin into earth)
- Sfx_FungalTravelRumble.wav (2D subterranean dirt travel rumble)
- Sfx_FungalSlash.wav        (3D fast left/right sickle swipe)
- Sfx_FungalSlashHeavy.wav   (3D heavy dual top-down rend)
- Sfx_FungalBurrowDive.wav   (3D Shadowcap dive underground invulnerable shimmer)
- Sfx_FungalAmbushErupt.wav  (2D/3D explosive earth & spore ambush eruption)
- Sfx_FungalSporeCloud.wav   (3D Mother Hive lingering poison cloud release)
- Sfx_FungalMotherSwitch.wav (3D POV mind-link transition chime)
"""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 44100
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
OUT_DIR = os.path.join(PROJECT_ROOT, "Assets", "Resources", "Audio")


def save_wav(filename: str, samples):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)

    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.87 / max(peak, 1e-6)
    pcm = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s * scale))
        pcm.extend(struct.pack("<h", int(round(v * 32767.0))))

    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(pcm))

    print(f"GENERATED_SFX: {path} ({len(samples) / SAMPLE_RATE:.2f}s, {len(samples)} samples)")


def make_biquad_bandpass(cutoff_hz: float, q: float):
    w0 = 2.0 * math.pi * max(20.0, min(cutoff_hz, SAMPLE_RATE * 0.45)) / SAMPLE_RATE
    alpha = math.sin(w0) / (2.0 * max(0.2, q))
    b0 = alpha
    b2 = -alpha
    a0 = 1.0 + alpha
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha
    return (b0 / a0, 0.0, b2 / a0, a1 / a0, a2 / a0)


def gen_target_lock():
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    ph1 = ph2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        f1 = 580.0 + 460.0 * min(1.0, u * 3.0)
        f2 = 1160.0 + 620.0 * min(1.0, u * 2.2)
        ph1 += 2.0 * math.pi * f1 / SAMPLE_RATE
        ph2 += 2.0 * math.pi * f2 / SAMPLE_RATE
        env = min(1.0, u * 18.0) * math.exp(-7.5 * u)
        out[i] = env * (0.65 * math.sin(ph1) + 0.35 * math.sin(ph2))
    save_wav("Sfx_FungalTargetLock.wav", out)


def gen_burrow_launch():
    rng = random.Random(301)
    dur = 0.56
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = 950.0 * math.exp(-2.6 * u) + 140.0
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 1.8)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        f_sub = 260.0 * math.exp(-4.2 * u) + 52.0
        ph += 2.0 * math.pi * f_sub / SAMPLE_RATE
        env = min(1.0, u * 22.0) * math.exp(-3.8 * u)
        out[i] = env * (0.62 * math.sin(ph) + 0.72 * y)
    save_wav("Sfx_FungalBurrowLaunch.wav", out)


def gen_travel_rumble():
    rng = random.Random(302)
    dur = 0.90
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = 190.0 + 130.0 * math.sin(u * math.pi * 6.0)
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 1.3)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        ph += 2.0 * math.pi * (68.0 + 18.0 * math.sin(u * math.pi * 5.0)) / SAMPLE_RATE
        env = math.sin(math.pi * u) ** 0.5
        out[i] = env * (0.45 * math.sin(ph) + 0.85 * y)
    save_wav("Sfx_FungalTravelRumble.wav", out)


def gen_slash(heavy: bool):
    rng = random.Random(303 if not heavy else 304)
    dur = 0.24 if not heavy else 0.36
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = (2200.0 if not heavy else 1450.0) * (1.0 - 0.65 * u) + 320.0
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 2.2)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        f_ring = (780.0 if not heavy else 420.0) * math.exp(-2.8 * u) + 180.0
        ph += 2.0 * math.pi * f_ring / SAMPLE_RATE
        env = min(1.0, u * 30.0) * math.exp(-7.2 * u)
        weight_sub = 0.55 * math.sin(ph) if heavy else 0.30 * math.sin(ph)
        out[i] = env * (weight_sub + 0.90 * y)
    save_wav("Sfx_FungalSlashHeavy.wav" if heavy else "Sfx_FungalSlash.wav", out)


def gen_burrow_dive():
    rng = random.Random(305)
    dur = 0.44
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph = ph_ch = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = 1400.0 * math.exp(-3.2 * u) + 150.0
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 1.6)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        ph += 2.0 * math.pi * (380.0 * math.exp(-3.5 * u) + 85.0) / SAMPLE_RATE
        ph_ch += 2.0 * math.pi * (920.0 - 380.0 * u) / SAMPLE_RATE
        env = min(1.0, u * 25.0) * math.exp(-4.6 * u)
        out[i] = env * (0.48 * math.sin(ph) + 0.22 * math.sin(ph_ch) + 0.72 * y)
    save_wav("Sfx_FungalBurrowDive.wav", out)


def gen_ambush_erupt():
    rng = random.Random(306)
    dur = 0.54
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph1 = ph2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = 1900.0 * math.exp(-2.8 * u) + 210.0
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 1.4)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        f_sub = 195.0 * math.exp(-5.0 * u) + 46.0
        f_shing = 960.0 + 420.0 * math.sin(min(1.0, u * 4.0) * math.pi * 0.5)
        ph1 += 2.0 * math.pi * f_sub / SAMPLE_RATE
        ph2 += 2.0 * math.pi * f_shing / SAMPLE_RATE
        env = min(1.0, u * 40.0) * math.exp(-4.5 * u)
        out[i] = env * (0.68 * math.sin(ph1) + 0.30 * math.sin(ph2) + 0.85 * y)
    save_wav("Sfx_FungalAmbushErupt.wav", out)


def gen_spore_cloud():
    rng = random.Random(307)
    dur = 0.78
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    ph = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)
        fc = 1600.0 * math.exp(-1.5 * u) + 520.0
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, 2.0)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, noise, y1, y

        ph += 2.0 * math.pi * (240.0 + 90.0 * math.sin(u * 12.0)) / SAMPLE_RATE
        env = min(1.0, u * 10.0) * math.exp(-2.8 * u)
        out[i] = env * (0.28 * math.sin(ph) + 0.90 * y)
    save_wav("Sfx_FungalSporeCloud.wav", out)


def gen_mother_switch():
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    ph1 = ph2 = ph3 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        f_glide = 310.0 + 340.0 * (u ** 0.7)
        ph1 += 2.0 * math.pi * f_glide / SAMPLE_RATE
        ph2 += 2.0 * math.pi * (f_glide * 1.5) / SAMPLE_RATE
        ph3 += 2.0 * math.pi * (f_glide * 2.0) / SAMPLE_RATE
        env = math.sin(math.pi * u) ** 0.7
        out[i] = env * (0.55 * math.sin(ph1) + 0.30 * math.sin(ph2) + 0.18 * math.sin(ph3))
    save_wav("Sfx_FungalMotherSwitch.wav", out)


if __name__ == "__main__":
    gen_target_lock()
    gen_burrow_launch()
    gen_travel_rumble()
    gen_slash(heavy=False)
    gen_slash(heavy=True)
    gen_burrow_dive()
    gen_ambush_erupt()
    gen_spore_cloud()
    gen_mother_switch()
    print("ALL_FUNGAL_SFX_GENERATED")
