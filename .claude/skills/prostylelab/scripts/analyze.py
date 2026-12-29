#!/usr/bin/env python3
"""Measure a video's editing style.

Usage: python3 analyze.py video.mp4 --out work/ref1 [--threshold 0.3]

Writes:
  style.json          numbers: cuts, shot lengths, palette, brightness, motion, loudness, audio hits
  sheet.jpg           one frame per shot, labelled with its start time
  style_card_draft.md the measurable half of a style card, ready to finish by eye
Needs ffmpeg/ffprobe, numpy and Pillow.
"""
import argparse, json, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", path])
    info = json.loads(r.stdout or "{}")
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    num, den = (v.get("r_frame_rate", "30/1").split("/") + ["1"])[:2]
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return dur, int(v.get("width", 0)), int(v.get("height", 0)), fps, has_audio


def scene_cuts(path, threshold):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-an", "-vf",
             f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return sorted(float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr))


def frames(path, fps, size):
    """Yield small RGB frames as numpy arrays at the given fps."""
    w, h = size
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={fps},scale={w}:{h}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.wait()


def kmeans(px, k=6, iters=12):
    rng = np.random.default_rng(0)
    c = px[rng.choice(len(px), k, replace=False)].astype(float)
    for _ in range(iters):
        d = ((px[:, None, :] - c[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for i in range(k):
            m = px[lab == i]
            if len(m):
                c[i] = m.mean(0)
    counts = np.bincount(lab, minlength=k)
    order = counts.argsort()[::-1]
    return [(c[i], counts[i] / len(px)) for i in order]


def hexc(rgb):
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, v))) for v in rgb)


def loudness(path):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[0-9.]+) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[0-9.]+) dBFS", tail)
    lufs = float(i.group(1)) if i else None
    if lufs is None or lufs < -60:  # silent track
        return None, None
    return lufs, float(tp.group(1)) if tp else None


def audio_hits(path, dur):
    """Count sharp energy jumps (cuts, hits, beats) per 10 s from 8 kHz mono audio."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "8000",
                        "-f", "s16le", "-"], capture_output=True)
    a = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
    if len(a) < 8000:
        return None, []
    hop = 400  # 50 ms
    e = np.sqrt(np.convolve(a ** 2, np.ones(hop) / hop, "same")[::hop] + 1e-9)
    db = 20 * np.log10(e)
    rise = np.diff(db, prepend=db[0])
    peaks = [i for i in range(1, len(rise) - 1) if rise[i] > 6 and rise[i] >= rise[i - 1] and rise[i] >= rise[i + 1] and db[i] > db.max() - 30]
    times, last = [], -1
    for i in peaks:
        t = i * hop / 8000
        if t - last > 0.15:
            times.append(round(t, 2)); last = t
    return round(len(times) / max(dur, 1e-6) * 10, 1), times


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default="work")
    ap.add_argument("--threshold", type=float, default=0.3, help="scene-change sensitivity, lower finds more cuts")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    dur, W, H, fps, has_audio = probe(args.video)
    if not dur:
        sys.exit("Could not read the video. Is it a valid file?")

    cuts = [t for t in scene_cuts(args.video, args.threshold) if 0.05 < t < dur - 0.05]
    bounds = [0.0] + cuts + [dur]
    shots = [round(b - a, 3) for a, b in zip(bounds, bounds[1:]) if b - a > 0.02]
    per10 = [sum(1 for c in cuts if s <= c < s + 10) for s in np.arange(0, max(dur - 10, 0) + 0.01, 1.0)] or [len(cuts)]
    fastest_at = float(np.argmax(per10)) if per10 else 0.0
    first3 = sum(1 for c in cuts if c < 3)

    # palette, brightness, saturation, motion from small frames at 2 fps
    sw, sh = (64, max(2, int(64 * H / W) // 2 * 2)) if W else (64, 36)
    pix, bright, sat, motion, prev = [], [], [], [], None
    for f in frames(args.video, 2, (sw, sh)):
        x = f.reshape(-1, 3).astype(float)
        pix.append(x[:: max(1, len(x) // 400)])
        mx, mn = x.max(1), x.min(1)
        bright.append(x.mean() / 255)
        sat.append(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0).mean())
        g = f.mean(2)
        if prev is not None:
            motion.append(np.abs(g - prev).mean() / 255)
        prev = g
    palette = []
    if pix:
        for c, share in kmeans(np.concatenate(pix), 6):
            palette.append({"hex": hexc(c), "share": round(float(share), 3)})

    lufs, tpk = loudness(args.video) if has_audio else (None, None)
    hits10, hit_times = audio_hits(args.video, dur) if (has_audio and lufs is not None) else (None, [])

    # contact sheet: middle frame of each shot (max 48)
    mids = [(a + b) / 2 for a, b in zip(bounds, bounds[1:]) if b - a > 0.02]
    if len(mids) > 48:
        mids = [mids[int(i)] for i in np.linspace(0, len(mids) - 1, 48)]
    tw = 220
    th = int(tw * H / W) if W else 124
    tiles = []
    for i, t in enumerate(mids):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", args.video, "-frames:v", "1",
                            "-vf", f"scale={tw}:{th}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if len(r.stdout) == tw * th * 3:
            im = Image.frombytes("RGB", (tw, th), r.stdout)
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 62, 14], fill=(0, 0, 0))
            d.text((3, 2), f"{i + 1:02d} {t:5.1f}s", fill=(255, 255, 255))
            tiles.append(im)
    if tiles:
        cols = min(8, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * th), "white")
        for i, im in enumerate(tiles):
            sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
        sheet.save(os.path.join(args.out, "sheet.jpg"), quality=85)

    style = {
        "file": os.path.basename(args.video),
        "duration_s": round(dur, 2), "width": W, "height": H, "fps": round(fps, 2),
        "aspect": f"{W}:{H}" if W else None,
        "cuts": {
            "count": len(cuts), "times_s": [round(c, 2) for c in cuts],
            "shots": len(shots),
            "avg_shot_s": round(float(np.mean(shots)), 2) if shots else None,
            "median_shot_s": round(float(np.median(shots)), 2) if shots else None,
            "shortest_s": round(min(shots), 2) if shots else None,
            "longest_s": round(max(shots), 2) if shots else None,
            "per_10s_avg": round(len(cuts) / dur * 10, 1),
            "per_10s_fastest": int(max(per10)) if per10 else 0,
            "fastest_window_starts_s": fastest_at,
            "cuts_in_first_3s": first3,
        },
        "look": {
            "palette": palette,
            "brightness_0_1": round(float(np.mean(bright)), 3) if bright else None,
            "saturation_0_1": round(float(np.mean(sat)), 3) if sat else None,
            "motion_0_1": round(float(np.mean(motion)), 4) if motion else None,
        },
        "audio": {
            "has_audio": has_audio, "integrated_lufs": lufs, "true_peak_dbfs": tpk,
            "hits_per_10s": hits10, "hit_times_s": hit_times[:200],
        },
    }
    with open(os.path.join(args.out, "style.json"), "w") as fh:
        json.dump(style, fh, indent=2)

    c, l, a = style["cuts"], style["look"], style["audio"]
    pal = " · ".join(p["hex"] for p in l["palette"])
    if a["integrated_lufs"] is None:
        sound_lines = "- Silent or no audio track"
    else:
        sound_lines = (f"- Loudness {a['integrated_lufs']} LUFS, true peak {a['true_peak_dbfs']} dBFS\n"
                       f"- About {a['hits_per_10s']} sharp audio hits per 10 s")
    card = f"""# Style card draft: {style['file']}

Measured with scripts/analyze.py. Finish the captions, type, motion and structure sections by eye.

## Format
- {W}x{H} at {fps:.0f} fps, {dur:.1f} s

## Cuts
- {c['shots']} shots, average {c['avg_shot_s']} s, median {c['median_shot_s']} s (shortest {c['shortest_s']} s, longest {c['longest_s']} s)
- {c['per_10s_avg']} cuts per 10 s on average, {c['per_10s_fastest']} in the fastest 10 s (from {c['fastest_window_starts_s']:.0f} s)
- {c['cuts_in_first_3s']} cuts in the first 3 s

## Colour
- Palette by screen share: {pal}
- Brightness {l['brightness_0_1']}, saturation {l['saturation_0_1']}, motion {l['motion_0_1']}

## Sound
{sound_lines}

## Still to fill by eye
Captions, type, signature motion move, transition family, screen mix, structure, 6 to 10 rules.
"""
    with open(os.path.join(args.out, "style_card_draft.md"), "w") as fh:
        fh.write(card)
    print(card)
    print(f"Wrote {args.out}/style.json, sheet.jpg, style_card_draft.md")


if __name__ == "__main__":
    main()
