#!/usr/bin/env python3
"""Place real sound effects on a video from a cue sheet, then mix them under the audio.

Usage:
  python3 sfx.py video.mp4 cues.csv out.mp4
  python3 sfx.py video.mp4 --auto-cuts style.json --kit sounds/whooshes out.mp4

cues.csv columns: time,file,gain_db[,fade_ms][,note]
  0.00,sounds/whoosh_soft.wav,-17,25,opening pull-back
  0.90,sounds/sub_hit.wav,-10,20,hero word

--auto-cuts puts one sound from --kit on every cut in style.json (from
analyze.py run on the user's own edit), pre-lapped so it peaks on the cut, never
repeating a file back to back. The script warns when a file is used twice (the
rule: only the hero hit repeats). Sounds must be real recordings you have the
rights to. Needs ffmpeg and numpy.
"""
import argparse, collections, csv, glob, json, os, subprocess, sys
import numpy as np

SR = 48000


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "csv=p=0", path], capture_output=True, text=True).stdout.strip())


def peak_offset(clip):
    env = np.abs(clip).max(axis=1)
    return int(np.argmax(env))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("cues", nargs="?")
    ap.add_argument("out")
    ap.add_argument("--auto-cuts", help="style.json from analyze.py; one sound per cut")
    ap.add_argument("--kit", help="folder of sounds for --auto-cuts")
    ap.add_argument("--gain", type=float, default=-16, help="default gain for auto cues, dB")
    ap.add_argument("--peak-align", action="store_true", default=True,
                    help="line up each sound's loudest point with its cue time (pre-lap)")
    ap.add_argument("--bed", type=float, default=0.0, help="gain change for the original audio, dB")
    a = ap.parse_args()

    cues = []
    if a.auto_cuts:
        st = json.load(open(a.auto_cuts))
        times = st.get("cuts", {}).get("times_s") or []
        kit = sorted(glob.glob(os.path.join(a.kit or ".", "*.*")))
        kit = [k for k in kit if k.lower().endswith((".wav", ".mp3", ".aif", ".aiff", ".flac", ".ogg", ".m4a"))]
        if not kit:
            sys.exit("--auto-cuts needs --kit with sound files in it")
        for i, t in enumerate(times):
            cues.append((float(t), kit[i % len(kit)], a.gain, 25, "cut"))
    elif a.cues:
        for row in csv.reader(open(a.cues)):
            if not row or row[0].strip().lower() in ("time", "") or row[0].startswith("#"):
                continue
            cues.append((float(row[0]), row[1].strip(), float(row[2]) if len(row) > 2 else -16,
                         float(row[3]) if len(row) > 3 and row[3].strip() else 25, row[4] if len(row) > 4 else ""))
    else:
        sys.exit("Give a cues.csv or --auto-cuts")

    use = collections.Counter(c[1] for c in cues)
    for f, n in use.items():
        if n > 1:
            print(f"Note: {os.path.basename(f)} is used {n} times; only the hero hit should repeat")

    total = duration(a.video)
    track = np.zeros((int(total * SR) + SR, 2), np.float32)
    cache = {}
    for t, f, g, fade, note in cues:
        if f not in cache:
            cache[f] = load(f)
        clip = cache[f].copy()
        fl = max(1, int(fade / 1000 * SR))
        ramp = np.linspace(0, 1, min(fl, len(clip)))[:, None]
        clip[:len(ramp)] *= ramp
        clip[-len(ramp):] *= ramp[::-1]
        clip *= 10 ** (g / 20)
        start = int(t * SR) - (peak_offset(clip) if a.peak_align else 0)
        if start < 0:
            clip, start = clip[-start:], 0
        end = min(len(track), start + len(clip))
        track[start:end] += clip[:end - start]
    pk = np.abs(track).max()
    if pk > 0.95:
        track *= 0.95 / pk
        print(f"Effects track peaked at {20 * np.log10(pk):.1f} dBFS, scaled down")
    tmp = a.out + ".sfx.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", tmp], input=track.tobytes(), check=True)
    has_a = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                 "stream=index", "-of", "csv=p=0", a.video], capture_output=True, text=True).stdout.strip())
    if has_a:
        fc = f"[0:a]volume={a.bed}dB[b];[b][1:a]amix=inputs=2:normalize=0:duration=first[a]"
        maps = ["-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
    else:
        maps = ["-map", "0:v", "-map", "1:a", "-shortest"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-i", tmp, *maps, "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "256k", a.out], check=True)
    os.remove(tmp)
    print(f"Placed {len(cues)} cues -> {a.out}. Master it next: scripts/master.sh")


if __name__ == "__main__":
    main()
