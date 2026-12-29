#!/usr/bin/env python3
"""Find the tempo, beats, bars and big hits in a song, so cuts land on the music.

Usage:
  python3 beats.py song.mp3 --out work/beats.json
  python3 beats.py song.mp3 --every 2 --start 0 --length 30    # cut points every 2 beats

Writes beats.json: bpm, beats, downbeats (bar starts), hits (the strongest
transients, good for hero cuts and hits), and cut_points if --every is given.
Needs only ffmpeg and numpy.
"""
import argparse, json, subprocess
import numpy as np

SR, HOP, N = 22050, 512, 2048


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def onset_envelope(y):
    frames = 1 + (len(y) - N) // HOP
    idx = np.arange(N)[None, :] + HOP * np.arange(frames)[:, None]
    spec = np.abs(np.fft.rfft(y[idx] * np.hanning(N), axis=1))
    logs = np.log1p(100 * spec)
    flux = np.maximum(0, np.diff(logs, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")  # remove slow loudness drift
    flux = np.maximum(flux, 0)
    return flux / (flux.max() + 1e-9)


def tempo(env, lo=70, hi=180):
    fps = SR / HOP
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    lags = np.arange(len(ac))
    bpm = 60 * fps / np.maximum(lags, 1)
    ok = (bpm >= lo) & (bpm <= hi)
    weight = np.exp(-0.5 * (np.log2(bpm / 120) / 1.0) ** 2)  # prefer near 120 between octaves
    score = np.where(ok, ac * weight, 0)
    lag = int(np.argmax(score))
    return 60 * fps / lag, lag


def track(env, period, tight=100):
    """Dynamic-programming beat tracker (Ellis 2007)."""
    n = len(env)
    score, back = env.copy(), -np.ones(n, int)
    span = np.arange(-2 * period, -period // 2)
    pen = -tight * np.log(-span / period) ** 2
    for i in range(n):
        j = i + span
        ok = j >= 0
        if not ok.any():
            continue
        cand = score[j[ok]] + pen[ok]
        k = int(np.argmax(cand))
        score[i] += cand[k]
        back[i] = j[ok][k]
    i = int(np.argmax(score[-period:])) + n - period
    beats = []
    while i >= 0:
        beats.append(i); i = back[i]
    return np.array(beats[::-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--out", default="beats.json")
    ap.add_argument("--every", type=int, default=0, help="also list cut points every N beats")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--length", type=float, default=0.0, help="only list cut points up to start+length")
    ap.add_argument("--hits", type=int, default=12, help="how many strongest hits to list")
    a = ap.parse_args()

    y = load(a.audio)
    env = onset_envelope(y)
    bpm, period = tempo(env)
    fr = track(env, period)
    t = lambda f: round(float(f) * HOP / SR, 3)
    beats = [t(f) for f in fr]
    # downbeat phase: the beat position (0-3) with the most energy
    phase = int(np.argmax([env[fr[p::4]].sum() for p in range(min(4, len(fr)))])) if len(fr) >= 4 else 0
    downbeats = beats[phase::4]
    peaks = [i for i in range(1, len(env) - 1) if env[i] >= env[i - 1] and env[i] > env[i + 1] and env[i] > 0.3]
    peaks = sorted(peaks, key=lambda i: -env[i])
    hits, last = [], []
    for i in peaks:
        if all(abs(i - j) * HOP / SR > 0.4 for j in last):
            last.append(i)
        if len(last) >= a.hits:
            break
    hits = sorted(t(i) for i in last)
    out = {"bpm": round(bpm, 1), "beat_seconds": round(60 / bpm, 3), "beats": beats,
           "downbeats": downbeats, "hits": hits, "duration": round(len(y) / SR, 2)}
    if a.every:
        end = a.start + a.length if a.length else 1e9
        out["cut_points"] = [b for b in beats[::a.every] if a.start <= b <= end]
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"{out['bpm']} BPM, {len(beats)} beats, {len(downbeats)} bars, strongest hits at {hits[:6]}")
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
