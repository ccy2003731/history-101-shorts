"""Generate royalty-free War Drum & Historical Classical background tracks into assets/music/."""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "music"


def write_wav_and_master_mp3(samples: np.ndarray, wav_path: Path, mp3_path: Path, echo_filter: str) -> None:
    """Normalize stereo float samples, write WAV, and master to warm MP3 via FFmpeg."""
    peak = float(np.max(np.abs(samples))) or 1.0
    norm = np.clip(samples / peak * 0.90, -1.0, 1.0)
    pcm = (norm * 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-af",
            f"{echo_filter},highpass=f=32,lowpass=f=9500,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(mp3_path),
        ],
        check=True,
    )
    wav_path.unlink(missing_ok=True)
    print(f"Generated: {mp3_path} ({mp3_path.stat().st_size / 1024:.1f} KB)")


def synth_war_drum(duration: float, pitch_start: float = 128.0, pitch_end: float = 48.0, accent: float = 1.0) -> np.ndarray:
    """Synthesize a deep resonant taiko / ancient war drum strike."""
    n = int(SR * duration)
    t = np.linspace(0.0, duration, n, endpoint=False)
    # Pitch drop of drum membrane
    freq_t = pitch_end + (pitch_start - pitch_end) * np.exp(-t * 22.0)
    phase = 2.0 * np.pi * np.cumsum(freq_t) / SR
    body = np.sin(phase) * np.exp(-t * 5.2)
    # Shell overtone
    overtone = 0.35 * np.sin(phase * 1.58) * np.exp(-t * 11.0)
    # Mallet impact burst (low-passed noise)
    rng = np.random.default_rng(int(pitch_start * 100 + accent * 37))
    noise = rng.standard_normal(n) * np.exp(-t * 48.0)
    kernel = np.ones(18) / 18.0
    slap = np.convolve(noise, kernel, mode="same") * 0.55
    hit = (body + overtone + slap) * accent
    return np.tanh(hit * 1.35)


def synth_gong(duration: float = 4.5, accent: float = 0.55) -> np.ndarray:
    """Synthesize a distant bronze imperial gong swell."""
    n = int(SR * duration)
    t = np.linspace(0.0, duration, n, endpoint=False)
    partials = [(110.0, 1.0), (168.0, 0.7), (233.0, 0.5), (311.0, 0.35), (419.0, 0.22), (562.0, 0.14)]
    sig = np.zeros(n)
    for f, amp in partials:
        wobble = 1.0 + 0.004 * np.sin(2.0 * np.pi * 2.2 * t)
        sig += amp * np.sin(2.0 * np.pi * f * wobble * t) * np.exp(-t * (0.55 + f / 900.0))
    env = (1.0 - np.exp(-t * 14.0)) * np.exp(-t * 0.45)
    return sig * env * accent * 0.25


def karplus_strong(freq: float, duration: float, decay: float = 0.9965, brightness: float = 0.5, seed: int = 1) -> np.ndarray:
    """Plucked ancient string (guzheng / classical harp) via Karplus-Strong waveguide."""
    n = int(SR * duration)
    period = max(2, int(round(SR / freq)))
    rng = np.random.default_rng(seed)
    # Warm plucked excitation
    buf = rng.uniform(-1.0, 1.0, period)
    buf = np.convolve(buf, np.ones(4) / 4.0, mode="same")
    buf -= np.mean(buf)

    out = np.zeros(n, dtype=np.float64)
    idx = 0
    for i in range(n):
        cur = buf[idx]
        nxt = buf[(idx + 1) % period]
        out[i] = cur
        buf[idx] = decay * (brightness * cur + (1.0 - brightness) * nxt)
        idx = (idx + 1) % period

    # Gentle natural pluck envelope
    t = np.linspace(0.0, duration, n, endpoint=False)
    attack = np.minimum(1.0, t / 0.006)
    release = np.exp(-t * 0.85)
    return out * attack * release


def build_imperial_war_drums() -> None:
    """Track 1: Epic Ancient War Drums + Bronze Gong + Low Orchestral D-Minor Brass/Strings."""
    bpm = 90.0
    beat = 60.0 / bpm
    bars = 16
    total_dur = bars * 4 * beat  # ~42.67s
    n = int(SR * total_dur)
    left = np.zeros(n)
    right = np.zeros(n)
    t = np.linspace(0.0, total_dur, n, endpoint=False)

    # Low orchestral string/horn chord progression (4 bars per cycle: Dm -> Bb -> C -> Dm)
    chords = [
        (73.42, 110.00, 174.61),  # D2, A2, F3 (Dm)
        (58.27, 87.31, 146.83),   # Bb1, F2, D3 (Bb)
        (65.41, 98.00, 164.81),   # C2, G2, E3 (C)
        (73.42, 110.00, 146.83),  # D2, A2, D3 (D5)
    ]
    bar_samples = int(4 * beat * SR)
    for bar in range(bars):
        start = bar * bar_samples
        end = min(n, start + bar_samples)
        seg_t = t[start:end] - t[start]
        c = chords[(bar // 2) % len(chords)]
        # Smooth crossfade envelope per 2-bar chord
        env = np.minimum(1.0, seg_t / 0.35) * np.minimum(1.0, (seg_t[-1] - seg_t + 0.05) / 0.35)
        pad_l = np.zeros(end - start)
        pad_r = np.zeros(end - start)
        for idx, f in enumerate(c):
            detune = 1.0 + (idx - 1) * 0.0018
            wave_l = (
                0.55 * np.sin(2 * np.pi * f * seg_t)
                + 0.25 * np.sin(2 * np.pi * f * 2 * seg_t)
                + 0.12 * np.sin(2 * np.pi * f * 3 * seg_t)
            )
            wave_r = (
                0.55 * np.sin(2 * np.pi * f * detune * seg_t)
                + 0.25 * np.sin(2 * np.pi * f * 2 * detune * seg_t)
                + 0.12 * np.sin(2 * np.pi * f * 3 * detune * seg_t)
            )
            pad_l += wave_l * (0.14 if idx == 0 else 0.09)
            pad_r += wave_r * (0.14 if idx == 0 else 0.09)
        swell = 0.78 + 0.22 * np.sin(2 * np.pi * seg_t / (4 * beat))
        left[start:end] += pad_l * env * swell
        right[start:end] += pad_r * env * swell

    # War drum pattern per bar: (beat_offset, pitch_start, pitch_end, accent, pan [-1..1])
    pattern = [
        (0.0, 125.0, 46.0, 1.00, 0.0),   # Massive downbeat taiko
        (0.75, 165.0, 74.0, 0.45, -0.35),
        (1.5, 130.0, 50.0, 0.78, 0.25),
        (2.0, 120.0, 45.0, 0.92, 0.0),   # Heavy beat 3 war drum
        (2.5, 180.0, 82.0, 0.48, 0.40),
        (3.0, 145.0, 58.0, 0.72, -0.25),
        (3.5, 175.0, 78.0, 0.55, 0.30),
        (3.75, 160.0, 68.0, 0.62, -0.20),
    ]

    for bar in range(bars):
        intensity = 0.75 if bar < 2 else (1.0 if bar % 4 != 3 else 1.08)
        for b_off, p1, p2, acc, pan in pattern:
            pos = int((bar * 4 + b_off) * beat * SR)
            hit = synth_war_drum(0.75, p1, p2, acc * intensity)
            end = min(n, pos + len(hit))
            seg = hit[: end - pos]
            left[pos:end] += seg * (0.72 - 0.25 * pan)
            right[pos:end] += seg * (0.72 + 0.25 * pan)

        # Bronze war gong every 4 bars
        if bar % 4 == 0:
            pos = int(bar * 4 * beat * SR)
            gong = synth_gong(4.2, 0.65)
            end = min(n, pos + len(gong))
            left[pos:end] += gong[: end - pos] * 0.9
            right[pos:end] += gong[: end - pos] * 1.0

    stereo = np.stack([left, right], axis=1)
    write_wav_and_master_mp3(
        stereo,
        OUT_DIR / "_tmp_war_drums.wav",
        OUT_DIR / "01_imperial_war_drums.mp3",
        echo_filter="aecho=0.8:0.85:55|110:0.32|0.18",
    )


def build_ancient_historical_classic() -> None:
    """Track 2: Classical Ancient Guzheng/Harp Pentatonic + Warm Chamber Strings + Soft Drum Pulse."""
    bpm = 76.0
    beat = 60.0 / bpm
    bars = 12
    total_dur = bars * 4 * beat  # ~37.9s
    n = int(SR * total_dur)
    left = np.zeros(n)
    right = np.zeros(n)
    t = np.linspace(0.0, total_dur, n, endpoint=False)

    # D minor pentatonic frequencies
    notes = {
        "D3": 146.83, "F3": 174.61, "G3": 196.00, "A3": 220.00, "C4": 261.63,
        "D4": 293.66, "F4": 349.23, "G4": 392.00, "A4": 440.00, "C5": 523.25, "D5": 587.33,
    }

    # Warm bowed chamber cello/strings drone (Dm -> F -> Gm -> Am)
    chords = [
        (73.42, 146.83, 220.00),  # D2, D3, A3
        (87.31, 174.61, 261.63),  # F2, F3, C4
        (98.00, 196.00, 293.66),  # G2, G3, D4
        (110.00, 164.81, 220.00), # A2, E3, A3
    ]
    bar_samples = int(4 * beat * SR)
    for bar in range(bars):
        start = bar * bar_samples
        end = min(n, start + bar_samples)
        seg_t = t[start:end] - t[start]
        c = chords[bar % len(chords)]
        env = np.minimum(1.0, seg_t / 0.45) * np.minimum(1.0, (seg_t[-1] - seg_t + 0.05) / 0.45)
        for idx, f in enumerate(c):
            vib = 1.0 + 0.0025 * np.sin(2 * np.pi * 4.5 * seg_t)
            s = (0.65 * np.sin(2 * np.pi * f * vib * seg_t) + 0.22 * np.sin(4 * np.pi * f * seg_t)) * 0.11
            left[start:end] += s * env * (1.0 if idx != 1 else 0.8)
            right[start:end] += s * env * (0.85 if idx != 1 else 1.0)

    # Evocative ancient historical pentatonic melody (guzheng/harp plucks)
    melody_bars = [
        [(0.0, "D4", 1.0), (1.0, "F4", 0.8), (1.5, "G4", 0.85), (2.0, "A4", 1.0), (3.0, "G4", 0.75)],
        [(0.0, "F4", 0.95), (1.0, "D4", 0.85), (2.0, "C4", 0.9), (2.5, "D4", 0.75), (3.0, "F4", 0.85)],
        [(0.0, "G4", 1.0), (1.0, "A4", 0.85), (1.5, "C5", 0.9), (2.0, "D5", 1.0), (3.0, "C5", 0.8)],
        [(0.0, "A4", 1.0), (1.0, "G4", 0.85), (2.0, "F4", 0.85), (3.0, "D4", 0.9)],
    ]
    arp_bars = [
        ["D3", "A3", "D4", "F4"],
        ["F3", "C4", "F4", "A4"],
        ["G3", "D4", "G4", "A4"],
        ["A3", "D4", "F4", "A4"],
    ]

    seed_counter = 10
    for bar in range(bars):
        # Soft plucked bass/arpeggio accompaniment
        arp = arp_bars[bar % len(arp_bars)]
        for i, note_name in enumerate(arp):
            seed_counter += 1
            pos = int((bar * 4 + i * 1.0) * beat * SR)
            pluck = karplus_strong(notes[note_name], 1.8, decay=0.9968, brightness=0.45, seed=seed_counter) * 0.28
            end = min(n, pos + len(pluck))
            left[pos:end] += pluck[: end - pos] * 0.85
            right[pos:end] += pluck[: end - pos] * 0.65

        # Expressive lead melody
        for b_off, note_name, amp in melody_bars[bar % len(melody_bars)]:
            seed_counter += 1
            pos = int((bar * 4 + b_off) * beat * SR)
            pluck = karplus_strong(notes[note_name], 2.2, decay=0.9972, brightness=0.52, seed=seed_counter) * (0.48 * amp)
            end = min(n, pos + len(pluck))
            left[pos:end] += pluck[: end - pos] * 0.75
            right[pos:end] += pluck[: end - pos] * 0.95

        # Gentle ceremonial frame drum on beats 1 and 3
        for b_off, acc in ((0.0, 0.35), (2.0, 0.25)):
            pos = int((bar * 4 + b_off) * beat * SR)
            drum = synth_war_drum(0.55, 110.0, 52.0, acc)
            end = min(n, pos + len(drum))
            left[pos:end] += drum[: end - pos] * 0.55
            right[pos:end] += drum[: end - pos] * 0.55

    stereo = np.stack([left, right], axis=1)
    write_wav_and_master_mp3(
        stereo,
        OUT_DIR / "_tmp_classic.wav",
        OUT_DIR / "02_ancient_historical_classic.mp3",
        echo_filter="aecho=0.8:0.88:70|140:0.35|0.20",
    )


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_imperial_war_drums()
    build_ancient_historical_classic()
