"""
Synthesize crisp 44.1 kHz 16-bit mono WAV SFX clips into Assets/Resources/Audio/:
- Sfx_ZombieFlyLunge.wav  (Normal Zombie airborne lunge wind whoosh)
- Sfx_MoonflowerLaser.wav (Moonflower solar laser shot)
- Sfx_ExplosionSmall.wav  (Small bomb / Bamboo main skillshot explosion)
- Sfx_ExplosionBig.wav    (Big explosion / Bamboo Mortar & Moon Outburst)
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

    # Peak normalize cleanly to -1.2 dBFS (0.87) with smooth DC safety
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
    b1 = 0.0
    b2 = -alpha
    a0 = 1.0 + alpha
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def make_lowpass(cutoff_hz: float):
    rc = 1.0 / (2.0 * math.pi * max(20.0, min(cutoff_hz, SAMPLE_RATE * 0.45)))
    dt = 1.0 / SAMPLE_RATE
    return dt / (rc + dt)


def gen_zombie_fly_lunge():
    rng = random.Random(101)
    dur = 0.72
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n

    # Two cascaded sweeping bandpass state vars + air gust turbulence + subtle low rush growl
    x1 = x2 = y1 = y2 = 0.0
    x1b = x2b = y1b = y2b = 0.0
    lp_turb = 0.0
    growl_phase = 0.0

    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        noise = rng.uniform(-1.0, 1.0)

        # Sweeping wind center frequency: whoosh up quickly, roar mid-flight, tail down
        fc = 240.0 + 1350.0 * math.sin(math.pi * (u ** 0.72))
        b0, b1, b2, a1, a2 = make_biquad_bandpass(fc, q=1.55)
        y = b0 * noise + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1 = x1, noise
        y2, y1 = y1, y

        # Higher airy whistle layer
        b0b, b1b, b2b, a1b, a2b = make_biquad_bandpass(fc * 2.15, q=2.2)
        yb = b0b * noise + b1b * x1b + b2b * x2b - a1b * y1b - a2b * y2b
        x2b, x1b = x1b, noise
        y2b, y1b = y1b, yb

        # Fluttering air turbulence
        lp_turb += make_lowpass(18.0) * (rng.uniform(-1.0, 1.0) - lp_turb)
        turb = 0.78 + 0.28 * lp_turb

        # Subtle beastly pounce breath growl underneath wind
        f_growl = 165.0 - 70.0 * (u ** 0.65)
        growl_phase += 2.0 * math.pi * f_growl / SAMPLE_RATE
        growl = (0.6 * math.sin(growl_phase) + 0.35 * math.sin(growl_phase * 2.0 + 0.4)) * math.exp(-u * 3.8)

        env = min(1.0, t / 0.045) * ((1.0 - u) ** 1.35)
        out[i] = ((y * 1.15 + yb * 0.48) * turb + growl * 0.24) * env

    return out


def gen_moonflower_laser():
    rng = random.Random(202)
    dur = 0.34
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n

    ph1 = 0.0
    ph2 = 0.0
    ph3 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur
        # Crisp crystalline laser downward chirp + luminous solar harmonic overtones
        freq = 360.0 + 1680.0 * math.exp(-t * 14.5)
        ph1 += 2.0 * math.pi * freq / SAMPLE_RATE
        ph2 += 2.0 * math.pi * (freq * 1.995) / SAMPLE_RATE
        ph3 += 2.0 * math.pi * (freq * 3.01) / SAMPLE_RATE

        tone = (
            0.70 * math.sin(ph1)
            + 0.28 * math.sin(ph2) * math.exp(-t * 9.0)
            + 0.14 * math.sin(ph3) * math.exp(-t * 16.0)
        )
        # Sharp snappy laser transient spark in first 16ms
        spark = (rng.uniform(-1.0, 1.0) * 0.35 + math.sin(2.0 * math.pi * 2900.0 * t) * 0.45) * math.exp(-t * 140.0)
        env = min(1.0, t / 0.004) * math.exp(-t * 8.5) * (1.0 - max(0.0, (u - 0.85) / 0.15))
        out[i] = tone * env + spark

    return out


def gen_explosion_small():
    rng = random.Random(303)
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n

    ph_sub = 0.0
    ph_pop = 0.0
    lp1 = 0.0
    lp2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Tight punchy bomb thump (190 Hz -> 42 Hz)
        f_sub = 42.0 + 148.0 * math.exp(-t * 28.0)
        ph_sub += 2.0 * math.pi * f_sub / SAMPLE_RATE
        sub = math.tanh(math.sin(ph_sub) * 1.6) * math.exp(-t * 11.5)

        # Quick bamboo shell pop knock right at impact
        ph_pop += 2.0 * math.pi * (380.0 - 200.0 * min(1.0, t * 22.0)) / SAMPLE_RATE
        pop = math.sin(ph_pop) * math.exp(-t * 65.0) * 0.55

        # Crisp mid-high crackle blast decaying cleanly
        raw = rng.uniform(-1.0, 1.0)
        lp1 += make_lowpass(2400.0 * math.exp(-t * 5.0) + 280.0) * (raw - lp1)
        lp2 += make_lowpass(520.0) * (raw - lp2)
        crackle = (lp1 * 0.85 + lp2 * 0.55) * math.exp(-t * 10.5)

        out[i] = (sub * 0.72 + pop + crackle * 0.85) * min(1.0, t / 0.002) * (1.0 - max(0.0, (t / dur - 0.88) / 0.12))

    return out


def gen_explosion_big():
    rng = random.Random(404)
    dur = 0.96
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n

    ph_sub = 0.0
    lp_bass = 0.0
    lp_mid = 0.0
    lp_hi = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = t / dur

        # Deep concussive seismic wave (128 Hz -> 25 Hz)
        f_sub = 25.0 + 105.0 * math.exp(-t * 14.0)
        ph_sub += 2.0 * math.pi * f_sub / SAMPLE_RATE
        sub = math.tanh(math.sin(ph_sub) * 2.1) * math.exp(-t * 4.2)

        raw = rng.uniform(-1.0, 1.0)
        lp_bass += make_lowpass(180.0) * (raw - lp_bass)
        lp_mid += make_lowpass(950.0 * math.exp(-t * 2.5) + 180.0) * (raw - lp_mid)
        lp_hi += make_lowpass(4200.0) * (raw - lp_hi)

        crack = lp_hi * math.exp(-t * 26.0) * 0.95
        boom_body = lp_mid * math.exp(-t * 4.6) * 1.15
        rumble_tail = lp_bass * (1.0 + 0.35 * math.sin(t * 28.0)) * math.exp(-t * 2.8) * 1.10

        env = min(1.0, t / 0.003) * (1.0 - max(0.0, (u - 0.85) / 0.15))
        out[i] = math.tanh((sub * 0.90 + crack + boom_body + rumble_tail) * 0.95) * env

    return out


def gen_bamboo_reload():
    rng = random.Random(505)
    dur = 0.86
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n

    ph_knock = 0.0
    ph_drop = 0.0
    ph_latch = 0.0
    lp_wood = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE

        # Stage 1 (t=0.04s): Hollow bamboo breech hinge open click + wooden slide
        s1 = 0.0
        if 0.03 <= t <= 0.19:
            u1 = t - 0.03
            ph_knock += 2.0 * math.pi * (420.0 + 180.0 * math.exp(-u1 * 40.0)) / SAMPLE_RATE
            hollow_tap = (math.sin(ph_knock) + 0.45 * math.sin(ph_knock * 1.9)) * math.exp(-u1 * 36.0)
            s1 = hollow_tap * 0.65

        # Stage 2 (t=0.28..0.58s): Bomb drops into bore -> resonant bamboo tube thunk + slide lock
        s2 = 0.0
        if 0.28 <= t <= 0.62:
            u2 = t - 0.28
            f_drop = 155.0 + 135.0 * math.exp(-u2 * 18.0)
            ph_drop += 2.0 * math.pi * f_drop / SAMPLE_RATE
            tube_thump = math.tanh(math.sin(ph_drop) * 1.45) * math.exp(-u2 * 14.0)
            slide_rub = rng.uniform(-1.0, 1.0)
            lp_wood += make_lowpass(1200.0) * (slide_rub - lp_wood)
            s2 = (tube_thump * 0.82 + lp_wood * 0.26 * math.exp(-u2 * 18.0))

        # Stage 3 (t=0.58..0.84s): Crisp brass chamber latch *clack-ring* ready!
        s3 = 0.0
        if t >= 0.58:
            u3 = t - 0.58
            f_latch = 720.0 + 960.0 * math.exp(-u3 * 45.0)
            ph_latch += 2.0 * math.pi * f_latch / SAMPLE_RATE
            metal_snap = (
                0.55 * math.sin(ph_latch)
                + 0.35 * math.sin(ph_latch * 2.45)
                + 0.25 * rng.uniform(-1.0, 1.0) * math.exp(-u3 * 90.0)
            ) * math.exp(-u3 * 22.0)
            s3 = metal_snap * 0.78

        env = 1.0 - max(0.0, (t / dur - 0.90) / 0.10)
        out[i] = (s1 + s2 + s3) * env

    return out


def main():
    save_wav("Sfx_ZombieFlyLunge.wav", gen_zombie_fly_lunge())
    save_wav("Sfx_MoonflowerLaser.wav", gen_moonflower_laser())
    save_wav("Sfx_ExplosionSmall.wav", gen_explosion_small())
    save_wav("Sfx_ExplosionBig.wav", gen_explosion_big())
    save_wav("Sfx_BambooReload.wav", gen_bamboo_reload())


if __name__ == "__main__":
    main()
