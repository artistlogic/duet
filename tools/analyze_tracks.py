"""Offline beat / key analysis for DUET original tracks.

Usage:
    python tools/analyze_tracks.py

Writes audio/analysis.json. No third-party packages beyond numpy.
The results are estimates; edit the JSON / timing if you can hear a better
alignment. Beat times are in seconds relative to the start of the audio file.
"""
import json
import math
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC = os.path.join(ROOT, "..", "..", "music")
TRACKS = {
    "glenhaven": "Luminous Glenhaven.wav",
    "lantern": "Lantern Winter Journey.wav",
    "retro": "Retro Funk Algebra.wav",
}
# Bar indices chosen from the bar-level novelty peaks (4 bars per bar here).
SECTION_BARS = {
    "glenhaven": [11, 34, 49, 70],
    "lantern": [4, 43, 75, 93],
    "retro": [8, 33, 52, 89],
}
# Tracks 2 and 3 sit around A minor / E minor; both scales used by the game
# (A minor pentatonic / E minor pentatonic) are safe on either.
KEY_LABELS = {
    "glenhaven": "G major",
    "lantern": "A/E minor",
    "retro": "A/E minor",
}


def load_wav(path, target_sr=24000):
    w = wave.open(path, "rb")
    sr = w.getframerate()
    ch = w.getnchannels()
    raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    x = raw.reshape(-1, ch).mean(axis=1)
    if sr != target_sr:
        # simple linear resample is enough for onset / energy analysis
        n = int(round(len(x) * target_sr / sr))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x, target_sr


def onset_envelope(x, sr, hop_s=0.01, win_s=0.046):
    hop = int(sr * hop_s)
    win = int(sr * win_s)
    frames = 1 + (len(x) - win) // hop
    window = np.hanning(win).astype(np.float32)
    prev = None
    flux = np.zeros(frames)
    for i in range(frames):
        seg = x[i * hop:i * hop + win] * window
        spec = np.abs(np.fft.rfft(seg)).astype(np.float32)
        spec = np.log1p(spec)
        if prev is not None:
            flux[i] = np.maximum(0, spec - prev).sum()
        prev = spec
    times = (np.arange(frames) * hop + win / 2) / sr
    flux = flux - np.median(flux)
    flux = np.maximum(0, flux)
    if flux.max() > 0:
        flux /= flux.max()
    return times, flux


def estimate_bpm(times, flux, lo=72.0, hi=150.0):
    dt = times[1] - times[0]
    x = flux - flux.mean()
    best = []
    for bpm in np.arange(lo, hi + 0.001, 0.1):
        lag = int(round(60.0 / bpm / dt))
        if lag < 2 or lag >= len(x):
            continue
        a, b = x[:-lag], x[lag:]
        den = np.linalg.norm(a) * np.linalg.norm(b) + 1e-9
        score = float(np.dot(a, b) / den)
        best.append((score, float(bpm)))
    best.sort(reverse=True)
    return best


def beat_track(times, flux, bpm, alpha=40.0):
    dt = times[1] - times[0]
    period = 60.0 / bpm
    frames_per_beat = period / dt
    # local frame rate is ~100 Hz
    o = flux.astype(np.float64)
    n = len(o)
    score = np.full(n, -1e18)
    prev = np.full(n, -1, dtype=np.int32)
    for i in range(n):
        if i < int(period * 0.55 / dt):
            score[i] = o[i]
            continue
        best = -1e18
        best_j = -1
        for lag in range(int(round(period * 0.5 / dt)), int(round(period * 2.0 / dt)) + 1):
            j = i - lag
            if j < 0:
                continue
            penalty = alpha * (math.log(lag / frames_per_beat) ** 2)
            val = score[j] - penalty
            if val > best:
                best = val
                best_j = j
        score[i] = o[i] + best
        prev[i] = best_j
    # choose the best last beat in the final two periods
    start = max(0, n - int(period * 2 / dt))
    i = int(np.argmax(score[start:]) + start)
    beats = []
    while i >= 0:
        beats.append(float(times[i]))
        i = int(prev[i])
    beats.reverse()
    # remove beats in the very beginning if the tracking starts in silence
    return beats


def estimate_key(x, sr):
    major = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minor = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    n = 8192
    hop = 4096
    chroma = np.zeros(12)
    for i in range(0, len(x) - n, hop):
        seg = x[i:i + n] * np.hanning(n)
        spec = np.abs(np.fft.rfft(seg))
        freqs = np.fft.rfftfreq(n, 1.0 / sr)
        for k in range(1, len(spec)):
            f = freqs[k]
            if f < 80 or f > 2000:
                continue
            pc = int(round(12 * math.log2(f / 440.0) + 69)) % 12
            chroma[pc] += spec[k]
    chroma /= np.linalg.norm(chroma) + 1e-9
    best = (-1e9, "C", "major")
    for i in range(12):
        for mode, profile in (("major", major), ("minor", minor)):
            sc = float(np.dot(chroma, np.roll(profile, i)))
            if sc > best[0]:
                best = (sc, names[i], mode)
    return best


def main():
    result = {}
    for theme_id, filename in TRACKS.items():
        path = os.path.join(MUSIC, filename)
        x, sr = load_wav(path)
        times, flux = onset_envelope(x, sr)
        cands = estimate_bpm(times, flux)
        bpm = cands[0][1]
        beats = beat_track(times, flux, bpm)
        key = estimate_key(x, sr)
        duration = round(len(x) / sr, 3)
        section_ends = [round(beats[min(4 * b, len(beats) - 1)], 3) for b in SECTION_BARS[theme_id]]
        section_ends.append(duration)
        result[theme_id] = {
            "source": filename,
            "duration": duration,
            "bpm": round(bpm, 3),
            "beats": [round(t, 4) for t in beats],
            "sectionEnds": section_ends,
            "key": KEY_LABELS[theme_id],
            "key_detected": {"tonic": key[1], "mode": key[2], "score": round(key[0], 3)},
            "bpm_candidates": [{"bpm": round(b, 2), "score": round(s, 4)} for s, b in cands[:6]],
        }
        print(theme_id, "bpm", round(bpm, 2), "beats", len(beats),
              "first", round(beats[0], 2) if beats else None,
              "last", round(beats[-1], 2) if beats else None,
              "key", key[1], key[2])
    out = os.path.join(ROOT, "audio", "analysis.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("wrote", out)


if __name__ == "__main__":
    main()
