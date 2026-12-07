#!/usr/bin/env python3
"""Astral Age Sprint — build the pilot video.

Reads the 8 original stills in frames-src/ (airbrushed 80s New Age space
magic fantasy art generated for this entry), synthesizes an original synth-pad
soundtrack with numpy, and assembles a 60-second vertical 1080x1920 MP4 with
slow Ken Burns motion and crossfades between shots.

Usage: python3 build_video.py   (run from the repository root)
Output: video.mp4 (H.264 + AAC, 1080x1920, 60.0 s) — its path is printed.
Requires: ffmpeg + ffprobe on PATH, numpy, Pillow.
"""

import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(ROOT, "frames-src")
OUT_VIDEO = os.path.join(ROOT, "video.mp4")
OUT_AUDIO = os.path.join(ROOT, "audio.wav")

WIDTH, HEIGHT = 1080, 1920
FPS = 30
SHOT_SECONDS = 8.2
FADE_SECONDS = 0.8
N_SHOTS = 8
DURATION = N_SHOTS * SHOT_SECONDS - (N_SHOTS - 1) * FADE_SECONDS  # 60.0 s
SR = 48000

# Shot order: opening grab -> journey -> sigil -> crystals -> portal ->
# burst -> reaching the star -> the traveller remembered (echo of shot 1).
SHOT_FILES = [
    "media-generation-astral-shot-1-opening-0-d653434f-932e-4a61-ba01-560ac7f5713e.webp",
    "media-generation-astral-shot-2-causeway-0-36debe9c-2acd-4ea9-ae2f-e34f920542b9.webp",
    "media-generation-astral-shot-3-sigil-0-d6709cd5-7377-4b14-8ba6-35cb6adb3714.webp",
    "media-generation-astral-shot-4-crystals-0-85ef9f7b-c261-49c0-b9b1-07c20ce27fb2.webp",
    "media-generation-astral-shot-5-portal-0-991acb43-2c27-4328-8297-d1f49b0e715f.webp",
    "media-generation-astral-shot-6-burst-0-f9aeaa00-b6ec-4f21-9838-cae3366f2bb2.webp",
    "media-generation-astral-shot-7-star-0-c2132c63-a2b7-4b79-b77c-9d178a1b68ef.webp",
    "media-generation-astral-shot-8-return-0-ebce52f5-2478-4e55-b529-17dd7ee10353.webp",
]

# One dreamy chord per shot (frequencies in Hz). Am9 - Fmaj7 - Cmaj7 - Gadd9
# - Am9 - Fmaj7 - Dm9 - Em7: a slow 80s New Age pad progression.
CHORDS = [
    [110.00, 130.81, 164.81, 196.00, 246.94],  # A2 C3 E3 G3 B3  (Am9)
    [87.31, 110.00, 130.81, 164.81],           # F2 A2 C3 E3  (Fmaj7)
    [130.81, 164.81, 196.00, 246.94],          # C3 E3 G3 B3  (Cmaj7)
    [98.00, 123.47, 146.83, 220.00],           # G2 B2 D3 A3  (Gadd9)
    [110.00, 130.81, 164.81, 196.00, 246.94],  # Am9
    [87.31, 110.00, 130.81, 164.81],           # Fmaj7
    [146.83, 174.61, 220.00, 261.63, 329.63],  # D3 F3 A3 C4 E4 (Dm9)
    [164.81, 196.00, 246.94, 293.66],          # E3 G3 B3 D4  (Em7)
]

# Sparse pentatonic sparkle notes (A minor pentatonic, octaves 5-6).
SPARKLE = [880.00, 1046.50, 1174.66, 1318.51, 1567.98, 1760.00, 2093.00]


def note_wave(freq, n, t0, attack=1.8, release=2.0, gain=0.16):
    """One soft pad voice: fundamental + detuned twin + faint octave."""
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / attack)
    env *= np.minimum(1.0, np.maximum(0.0, (n / SR - t) / release))
    env = np.clip(env, 0.0, 1.0)
    w = (np.sin(2 * np.pi * freq * t)
         + 0.6 * np.sin(2 * np.pi * freq * 1.003 * t)
         + 0.25 * np.sin(2 * np.pi * freq * 2.0 * t))
    return gain * env * w


def synth_audio():
    """Original synth-pad soundtrack: slow pads + sparkle arpeggio + drone."""
    n_total = int(DURATION * SR)
    mix = np.zeros(n_total)
    rng = np.random.default_rng(19860707)  # fixed seed: deterministic output

    # Pads: one chord per shot, crossfading into the next.
    shot_len = int(SHOT_SECONDS * SR)
    for i, chord in enumerate(CHORDS):
        start = int(i * (SHOT_SECONDS - FADE_SECONDS) * SR)
        seg = np.zeros(shot_len)
        for freq in chord:
            seg += note_wave(freq, shot_len, start)
        # gentle swell inside the shot
        t = np.arange(shot_len) / SR
        swell = 0.75 + 0.25 * np.sin(np.pi * t / SHOT_SECONDS)
        seg *= swell
        end = min(n_total, start + shot_len)
        mix[start:end] += seg[: end - start]

    # Low drone under everything (root of the progression, very soft).
    t_all = np.arange(n_total) / SR
    mix += 0.05 * np.sin(2 * np.pi * 55.0 * t_all)

    # Sparkle arpeggio: soft sine plucks, seeded pattern, denser near the end.
    for i in range(90):
        pos = float(rng.uniform(2.0, DURATION - 3.0))
        freq = float(rng.choice(SPARKLE)) * float(rng.choice([1.0, 1.0, 0.5]))
        dur = float(rng.uniform(0.6, 1.6))
        n = int(dur * SR)
        s = int(pos * SR)
        if s + n > n_total:
            n = n_total - s
        tt = np.arange(n) / SR
        pluck = np.sin(2 * np.pi * freq * tt) * np.exp(-3.0 * tt)
        mix[s:s + n] += 0.05 * pluck

    # Slow stereo widening: left channel slightly delayed detune shimmer.
    left = mix.copy()
    right = np.roll(mix, int(0.012 * SR))
    right[: int(0.012 * SR)] = 0.0
    stereo = np.stack([left, right], axis=1)

    # Master fade in/out + normalize to -3 dB peak.
    fade_in = min(int(2.0 * SR), n_total)
    fade_out = min(int(4.0 * SR), n_total)
    stereo[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    stereo[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    peak = np.max(np.abs(stereo))
    stereo *= 0.7079 / max(peak, 1e-9)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767).astype(np.int16)
    return pcm


def write_wav(pcm, path):
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def prepare_frames(tmpdir):
    """Normalize stills to 1080x1920 JPEGs named shot-1.jpg .. shot-8.jpg."""
    os.makedirs(tmpdir, exist_ok=True)
    out_paths = []
    for i, name in enumerate(SHOT_FILES, start=1):
        src = os.path.join(FRAMES_DIR, name)
        if not os.path.exists(src):
            sys.exit(f"missing frame: {src}")
        img = Image.open(src).convert("RGB")
        img = img.resize((WIDTH, HEIGHT), Image.LANCZOS)
        out = os.path.join(tmpdir, f"shot-{i}.jpg")
        img.save(out, "JPEG", quality=92)
        out_paths.append(out)
    return out_paths


def build_video(frame_paths, audio_path):
    """Ken Burns zoompan per shot + xfade crossfades, 60.0 s, 30 fps."""
    n_frames = int(SHOT_SECONDS * FPS)
    inputs = []
    filters = []
    for i, path in enumerate(frame_paths):
        inputs += ["-loop", "1", "-t", str(SHOT_SECONDS), "-i", path]
        # Alternate slow zoom-in / zoom-out so consecutive shots move differently.
        if i % 2 == 0:
            zoom = "min(zoom+0.00045,1.10)"
        else:
            zoom = "max(1.10-0.00045*on,1.0)"
        filters.append(
            f"[{i}:v]scale=2160:3840,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':"
            f"y='ih/2-(ih/zoom/2)':d={n_frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"format=yuv420p[v{i}]"
        )
    # Chain the xfade crossfades.
    filters_chain = []
    prev = "v0"
    offset = SHOT_SECONDS
    for i in range(1, N_SHOTS):
        out = f"x{i}" if i < N_SHOTS - 1 else "vout"
        filters_chain.append(
            f"[{prev}][v{i}]xfade=transition=fade:duration={FADE_SECONDS}:"
            f"offset={offset - FADE_SECONDS:.2f}[{out}]"
        )
        prev = out
        offset += SHOT_SECONDS - FADE_SECONDS
    filtergraph = ";".join(filters + filters_chain)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        *inputs,
        "-i", audio_path,
        "-filter_complex", filtergraph,
        "-map", "[vout]", "-map", f"{N_SHOTS}:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k",
        "-t", f"{DURATION:.1f}",
        "-movflags", "+faststart",
        OUT_VIDEO,
    ]
    subprocess.run(cmd, check=True)


def main():
    print(f"duration: {DURATION:.1f} s, {N_SHOTS} shots x {SHOT_SECONDS} s")
    pcm = synth_audio()
    write_wav(pcm, OUT_AUDIO)
    print(f"wrote {OUT_AUDIO}")
    tmpdir = os.path.join(ROOT, ".build-frames")
    frame_paths = prepare_frames(tmpdir)
    build_video(frame_paths, OUT_AUDIO)
    print(OUT_VIDEO)


if __name__ == "__main__":
    main()
