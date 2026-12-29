#!/usr/bin/env python3
"""Render separate voice, sound-effects and music tracks on the final timeline, plus the mix.

Usage:
  python3 stems.py --length final.mp4 --voice vo.wav [--voice-at 0.4] --cues cues.csv [--music song.mp3 --music-db -18] --out work/stems

Writes 48 kHz 24-bit WAVs, all exactly the video's length and aligned to frame 0:
  voice.wav     the voiceover, cleaned (high-pass, gentle compression)
  sfx.wav       every cue from cues.csv, peak-aligned like sfx.py
  music.wav     the music, ducked under the voice (only if --music is given; no music by default)
  mix.wav       all of the above, effects above music, music under voice
  stems.json    levels of each stem in LUFS, so the balance is on record
Mux the mix back with:  ffmpeg -i final.mp4 -i work/stems/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k out.mp4
"""
import argparse, csv, json, os, re, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sfx import load, peak_offset, SR  # noqa: E402


def length_of(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout.strip())


def write(path, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", path],
                   input=np.ascontiguousarray(x, np.float32).tobytes(), check=True)


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[0-9.]+) LUFS", r)
    return float(m[-1]) if m else None


def filt(src, af, n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-af", af, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    return x


def place(track, clip, at):
    s = int(round(at * SR))
    if s < 0:
        clip, s = clip[-s:], 0
    e = min(len(track), s + len(clip))
    if e > s:
        track[s:e] += clip[: e - s]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--length", required=True, help="the final video, or a duration in seconds")
    ap.add_argument("--voice")
    ap.add_argument("--voice-at", type=float, default=0.0)
    ap.add_argument("--voice-db", type=float, default=0.0)
    ap.add_argument("--cues")
    ap.add_argument("--music")
    ap.add_argument("--music-db", type=float, default=-18)
    ap.add_argument("--duck-db", type=float, default=-9, help="how far music drops under the voice")
    ap.add_argument("--out", default="work/stems")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    total = float(a.length) if re.match(r"^[0-9.]+$", a.length) else length_of(a.length)
    n = int(round(total * SR))
    report = {"length_s": round(total, 3)}

    voice = np.zeros((n, 2), np.float32)
    if a.voice:
        v = filt(a.voice, f"highpass=f=80,acompressor=threshold=0.1:ratio=3:attack=10:release=150,volume={a.voice_db}dB", n)
        place(voice, v, a.voice_at)
        write(os.path.join(a.out, "voice.wav"), voice)

    sfx = np.zeros((n, 2), np.float32)
    used = {}
    if a.cues:
        for row in csv.reader(open(a.cues)):
            if not row or row[0].strip().lower() in ("time", "") or row[0].startswith("#"):
                continue
            t, f = float(row[0]), row[1].strip()
            g = float(row[2]) if len(row) > 2 and row[2].strip() else -16
            fade = float(row[3]) if len(row) > 3 and row[3].strip() else 25
            clip = load(f).copy()
            fl = max(1, min(len(clip) // 2, int(fade / 1000 * SR)))
            ramp = np.linspace(0, 1, fl)[:, None]
            clip[:fl] *= ramp; clip[-fl:] *= ramp[::-1]
            clip *= 10 ** (g / 20)
            place(sfx, clip, t - peak_offset(clip) / SR)
            used[f] = used.get(f, 0) + 1
        write(os.path.join(a.out, "sfx.wav"), sfx)
        report["repeats"] = {os.path.basename(k): v for k, v in used.items() if v > 1}

    music = np.zeros((n, 2), np.float32)
    if a.music:
        m = filt(a.music, f"volume={a.music_db}dB,afade=t=in:d=0.4", n)[:n]
        music[: len(m)] = m
        fo = int(1.5 * SR)
        music[max(0, n - fo):] *= np.linspace(1, 0, min(fo, n))[:, None]
        if a.voice:
            env = np.abs(voice).max(1)
            win = int(0.05 * SR)
            env = np.convolve(env, np.ones(win) / win, "same")
            talking = (env > 0.02).astype(np.float32)
            att, rel = int(0.03 * SR), int(0.35 * SR)
            g = np.empty_like(talking); cur = 0.0
            for i in range(0, len(talking), 64):  # block-wise smoothing, fast enough for minutes of audio
                target = talking[i]
                k = 64 / (att if target > cur else rel)
                cur += (target - cur) * min(1, k)
                g[i:i + 64] = cur
            music *= (10 ** (a.duck_db * g / 20))[:, None]
        write(os.path.join(a.out, "music.wav"), music)

    mix = voice + sfx + music
    pk = np.abs(mix).max()
    if pk > 0.95:
        mix *= 0.95 / pk
    write(os.path.join(a.out, "mix.wav"), mix)
    for name in ("voice", "sfx", "music", "mix"):
        p = os.path.join(a.out, f"{name}.wav")
        if os.path.exists(p):
            report[f"{name}_lufs"] = lufs(p)
    v, s, m = report.get("voice_lufs"), report.get("sfx_lufs"), report.get("music_lufs")
    notes = []
    if v is not None and m is not None and m > v - 12:
        notes.append(f"music is only {v - m:.1f} LU under the voice; aim for 12 or more")
    if v is not None and s is not None and s > v:
        notes.append("effects are louder than the voice overall; pull them down")
    if report.get("repeats"):
        notes.append(f"repeated sounds {report['repeats']}: only the hero hit should repeat")
    report["notes"] = notes
    json.dump(report, open(os.path.join(a.out, "stems.json"), "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
